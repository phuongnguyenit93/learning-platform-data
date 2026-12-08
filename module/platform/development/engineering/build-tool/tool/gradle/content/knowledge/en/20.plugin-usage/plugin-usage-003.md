# Plugins DSL, Plugin IDs, Versions, and `apply false` in Gradle

## 1. Why Must You Understand the Plugin DSL Properly?

Gradle organizes most of its build features through **plugins**. A plugin can create tasks, extensions, configurations, source sets, models, and conventions. For instance, `java` creates `compileJava`/`test`; `application` creates `run`; external plugins can provide tasks that check dependency versions.

In **Gradle Kotlin DSL** (`build.gradle.kts`), a typical example is:

~~~kotlin
plugins {
    application
    id("io.github.ben-manes.versions") version "0.66.0"
}
~~~

How to read this:

- `plugins { }` is the **Plugin DSL**. Gradle receives plugin requests early, resolves the plugin classpath, applies plugins, and generates type-safe DSL accessors.
- `application` is a **core Gradle plugin**, which can also be written `id("application")`. It has no separate version because its implementation is bundled with the Gradle distribution.
- `io.github.ben-manes.versions` is a **plugin ID** published on the Gradle Plugin Portal; it is not the Maven coordinate of an app JAR.
- `version "0.66.0"` selects the **plugin version**. This is a real-world example version, not a guarantee that the plugin is compatible with every Gradle/JDK version.
- Without `apply false`, a requested plugin is normally **applied to the very project** containing this block.

This lesson explains the relationship between **plugin ID, version, and where a plugin is applied**. After learning it, you will know when to use root `apply false`, Settings `pluginManagement`, plugin aliases from a catalog, or convention plugins; how to distinguish project dependencies from plugin dependencies; how to verify an applied plugin via the task list; and how to troubleshoot plugin resolution/classpath errors.

The main examples use Java 17+, Kotlin DSL, and the Gradle Wrapper. Aside from external plugins that must be downloaded from a repository (if not cached), the sample Java program requires no third-party libraries.

## 2. Plugin IDs Differ from Class Names, Dependency Coordinates, and Task Names

A **Plugin ID** is an identifier string used to ask Gradle to apply a plugin. Several core plugins are bundled:

| Plugin ID | Purpose | Kotlin DSL |
| --- | --- | --- |
| `java` | Java source sets, compilation, testing. | `plugins { java }` |
| `java-library` | Java library, `api`/`implementation` scopes. | `plugins { id("java-library") }` |
| `application` | Run/distribute a JVM application. | `plugins { application }` |
| `maven-publish` | Publish artifacts in Maven format. | `plugins { id("maven-publish") }` |
| `jacoco` | Coverage for Java tests. | `plugins { jacoco }` |
| `checkstyle` | Checkstyle tasks. | `plugins { checkstyle }` |

Kotlin DSL also allows backtick accessors, such as `plugins { `java-library` }`. Backticks are Kotlin syntax for identifiers containing hyphens. `id("java-library")` is often easier to read in documentation with many symbols.

External plugins usually have a namespace, for example:

~~~kotlin
plugins {
    id("io.github.ben-manes.versions") version "0.66.0"
}
~~~

This is the Gradle Versions Plugin; it provides the `dependencyUpdates` task to check for dependency updates. A **plugin ID** can map to an implementation class with a different name via metadata/plugin markers. Do not treat `io.github.ben-manes.versions` as a Java package that the app can import.

### Difference from Java Source Dependencies

~~~kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
~~~

`application` is a Gradle plugin: it affects **build logic**. `commons-lang3` is a Java library dependency: it goes onto the program's **compile/runtime classpath** as appropriate. `implementation("some.plugin:...")` **does not apply** a plugin. Conversely, `id("plugin.id")` does not mean the app's Java code will have the plugin implementation on runtimeClasspath.

Names like `:app` (project path), `run` (task), `java` (plugin ID), and `org.apache.commons:commons-lang3:3.14.0` (module coordinate) serve distinct purposes; they are not interchangeable.

## 3. Why Must `plugins { }` Use Static Syntax?

Gradle needs to determine plugin requests **before evaluating** the regular project configuration. That way Kotlin DSL knows which extensions/tasks plugins create and can generate strong accessors like:

~~~kotlin
plugins {
    application
}

application {
    mainClass.set("example.App")
}
~~~

Here `application { ... }` works because the plugin was applied early. If a plugin is applied later inside the script body, the corresponding type-safe accessor might not be generated when the body is compiled.

In a project `plugins` block, standard form:

~~~kotlin
plugins {
    id("java")
    id("io.github.ben-manes.versions") version "0.66.0"
}
~~~

IDs and versions usually must be **literal strings** or special expressions supported by the Plugin DSL such as `alias(libs.plugins.versions.check)`. The following snippet is a **syntax counterexample**:

~~~kotlin
// Do not use arbitrary variables as plugin IDs in a project plugins block.
val pluginId = "io.github.ben-manes.versions"

plugins {
    id(pluginId) version "0.66.0"
}
~~~

Also do not place `plugins { }` inside a loop, `if` branch, or function. It must be at a top-level position allowed by Gradle, before regular configuration. If a version needs to be read from a properties file, use `pluginManagement` in Settings. If you want to share rules across modules, use a **convention plugin** instead of putting dynamic logic in the Plugin DSL.

**Point to remember:** `plugins { }` is an early plugin declaration mechanism, not an arbitrary Kotlin function that can be called anywhere.

## 4. Core Plugins Have No Independent External Version

~~~kotlin
plugins {
    java
    application
}
~~~

Core plugins ship with Gradle. Their runtime version is tied to the **Gradle Wrapper**; they are not fetched from a Maven repository with an arbitrary version:

~~~kotlin
// Wrong: do not set an external plugin version on the core Java plugin.
plugins {
    id("java") version "1.0"
}
~~~

Similarly, the following is not a supported strategy to reserve the Java plugin for subprojects:

~~~kotlin
// Wrong/discouraged: core plugins are already on the Gradle classpath.
plugins {
    id("java") apply false
}
~~~

Gradle may report that the core plugin is already available, making `apply false` a no-op or invalid. If root only coordinates a multi-project build and **is not a Java project**, do not declare `java` at root. In each subproject that needs Java, write `plugins { java }`.

External plugins are different: a version must be chosen because the implementation is not in the Gradle distribution. That is why root `apply false` is common for **external plugins** but unnecessary for `java`, `application`, or `maven-publish`.

## 5. Exact Meaning of `apply false`

~~~kotlin
plugins {
    id("io.github.ben-manes.versions") version "0.66.0" apply false
}
~~~

`apply false` means: **do not apply the plugin to the project containing this declaration**. The plugin request may still be resolved and its implementation prepared on the appropriate classpath. It does not mean "do not download the plugin, do not check ID/version, do not use the network".

Comparison:

| Configuration | Can the plugin be resolved? | Is the plugin applied to the project with the block? | Are tasks/extensions created at that project? |
| --- | --- | --- | --- |
| `id("x") version "v"` | Yes. | **Yes.** | Yes, if the plugin creates them. |
| `id("x") version "v" apply false` | Yes. | **No.** | **Not from this declaration alone.** |
| `id("x")` in subproject with root external `apply false` | Yes, from the matching root version/classpath. | **Yes, at the subproject.** | Yes, at the subproject. |
| `id("java")` | Core is built-in. | **Yes, at the project.** | Has Java model/tasks. |
| `id("java") apply false` | Core is built-in; invalid use case. | Should not be used. | Not used for version management. |

`apply false` is not equivalent to a Task's `enabled = false`, `-x test` on the command line, or a task action's `onlyIf { ... }`. Those APIs control **task execution**, whereas `apply false` controls **plugin application** at a project.

### Root `apply false` Does Not Automatically Create Extensions/Tasks

If you only write:

~~~kotlin
plugins {
    id("io.github.ben-manes.versions") version "0.66.0" apply false
}
~~~

at root, root **does not have the `dependencyUpdates` task created by this plugin** and does not have extensions registered on apply. Only a project that actually applies the plugin gets them.

Do not configure root as if the plugin were already applied:

~~~kotlin
// Counterexample: the task may not exist at root.
// tasks.named("dependencyUpdates") { ... }
~~~

The comment illustrates a missing-task error in the wrong project. If you want `dependencyUpdates` at root, you must apply the plugin at root; if you only need it in `:app`, apply it in `:app`.

## 6. Complete Lab: Multi-Project Java 17

Goal: root manages **one external plugin version** using `apply false`; application `:app` applies the plugin; module `:core` does not apply the plugin. A Java main method prints a fixed stdout string.

### 6.1. Structure

~~~text
gradle-plugin-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── app/
│   ├── build.gradle.kts
│   └── src/main/java/example/App.java
└── core/
    └── build.gradle.kts
~~~

Assume the project has a working **Gradle Wrapper** and JDK 17. Resolving `io.github.ben-manes.versions` for the first time requires access to the Plugin Portal or an adequate cache/mirror. Plugin version `0.66.0` actually exists, though you should still verify compatibility with your current Gradle Wrapper before production use.

### 6.2. `settings.gradle.kts`

~~~kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

rootProject.name = "gradle-plugin-lab"
include("app", "core")
~~~

`pluginManagement` appears **at the top of the Settings script**, determining where Gradle looks for plugin markers/implementations. `include(...)` creates two project paths. `mavenCentral()` is not needed for the Java app in this lesson because the Java main source uses no external libraries.

### 6.3. Root `build.gradle.kts`

~~~kotlin
plugins {
    id("io.github.ben-manes.versions") version "0.66.0" apply false
}
~~~

Root only standardizes the external plugin version. **Root does not apply** the versions plugin, so no `dependencyUpdates` task is generated at root from the declaration above.

### 6.4. `app/build.gradle.kts`

~~~kotlin
plugins {
    application
    id("io.github.ben-manes.versions")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("example.App")
}
~~~

Here the external plugin uses its ID **without a version** because root already supplies the version/classpath. `application` is a core plugin and automatically creates `run`, Java source sets, and tasks. `java.toolchain` targets JDK 17 for compilation.

### 6.5. `app/src/main/java/example/App.java`

~~~java
package example;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println("PLUGIN_DSL_OK");
    }
}
~~~

Compiles on Java 17 with no external dependencies.

### 6.6. `core/build.gradle.kts`

~~~kotlin
plugins {
    java
}
~~~

`:core` only applies the core Java plugin, **without the external versions plugin**. This does not prevent `:app` from applying the external plugin declared at root.

### 6.7. Verification Commands

~~~bash
./gradlew --version
./gradlew :app:help
./gradlew :app:tasks --all
./gradlew :core:tasks --all
./gradlew :tasks --all
./gradlew -q :app:run
~~~

Stdout **printed by `App.main`**:

~~~text
PLUGIN_DSL_OK
~~~

Other lines from Gradle/daemon/network may vary by machine; the Java program prints the single line above when built and run successfully.

Check the task lists:
1. `:app:tasks --all` has the `dependencyUpdates` task created by the external plugin.
2. `:core:tasks --all` does not have that plugin task because core did not apply it.
3. Root `:tasks --all` does not have that task **from `apply false` alone**.
4. `:app:run` exists thanks to the Application plugin.

You do not need to run `:app:dependencyUpdates` to prove plugin application, because that task may check dependency versions over the network. `:app:tasks` is sufficient to verify scope.

### 6.8. Checking Java Source Independently of Plugin Resolution

Because the Java code uses no external libraries, on Linux/macOS you can compile it standalone from root:

~~~bash
mkdir -p build/manual-classes
javac -encoding UTF-8 -d build/manual-classes app/src/main/java/example/App.java
java -cp build/manual-classes example.App
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force build/manual-classes | Out-Null
javac -encoding UTF-8 -d build/manual-classes app/src/main/java/example/App.java
java -cp build/manual-classes example.App
~~~

Both print:

~~~text
PLUGIN_DSL_OK
~~~

This proves the **Java code is valid**, not that Gradle has resolved the external plugin. To verify the plugin, you must run `:app:tasks --all` or a task registered by the plugin.

## 7. Why Must Each Subproject Request the Plugin Separately?

A multi-project Gradle build consists of multiple Project objects, each with its own tasks/plugins:

~~~text
root ":":
  id("io.github.ben-manes.versions") version "0.66.0" apply false
  -> plugin not applied at root

:app:
  application
  id("io.github.ben-manes.versions")
  -> has run and dependencyUpdates

:core:
  java
  -> has Java compile/test tasks, no dependencyUpdates
~~~

`apply false` at root does not automatically apply the plugin to `subprojects`; it only makes the plugin/version available. Applying to each project is an **independent decision**.

If root removes `apply false`:

~~~kotlin
plugins {
    id("io.github.ben-manes.versions") version "0.66.0"
}
~~~

then the plugin applies to root and creates tasks/extensions at root. It **still does not mean** the plugin automatically applies to every subproject. So there is no "one declaration auto-applies to all" via `plugins { }` alone.

## 8. `pluginManagement.repositories` Differs from Project `repositories`

Two different mechanisms:

~~~kotlin
// settings.gradle.kts
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
~~~

These are **plugin repositories**, used to find markers and implementations of Gradle plugins.

~~~kotlin
// app/build.gradle.kts
repositories {
    mavenCentral()
}

dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
~~~

These are **dependency repositories** for Java compile/runtime libraries. Settings also has `dependencyResolutionManagement.repositories` to manage repositories for project dependencies, which is **different** from `pluginManagement.repositories`.

If you get "Plugin [id: 'x', version: 'v'] was not found", adding `mavenCentral()` in `app/build.gradle.kts` **will not fix** plugin resolution. Conversely, having only `gradlePluginPortal()` in Settings **does not guarantee** every Java library in `implementation(...)` will resolve.

### Plugin Marker Artifact

The Gradle Plugin DSL normally looks for a marker artifact with coordinates:

~~~text
plugin.id:plugin.id.gradle.plugin:plugin.version

One-line example:
io.github.ben-manes.versions:io.github.ben-manes.versions.gradle.plugin:0.66.0
~~~

The marker points to the real implementation artifact. A plugin ID can differ from the Java implementation class and implementation Maven module. `java-gradle-plugin` supports publishing markers when plugin authors build plugins.

If an internal plugin lacks a marker, `pluginManagement.resolutionStrategy.eachPlugin` can map the ID to the implementation module:

~~~kotlin
pluginManagement {
    repositories {
        maven {
            url = uri("https://repo.example.org/gradle-plugins")
        }
    }

    resolutionStrategy {
        eachPlugin {
            if (requested.id.id == "org.example.internal") {
                useModule("org.example.build:internal-plugin:1.0")
            }
        }
    }
}
~~~

This is **illustrative syntax with a hypothetical repository/module**, and will not run if the server/artifact does not exist. `useModule` must point to a module that genuinely provides an implementation for the requested ID; do not abuse it to turn a Java library into a Gradle plugin.

## 9. Managing Versions in `pluginManagement.plugins`

Instead of root `apply false`, you can use **Settings** as the single source of plugin versions.

`settings.gradle.kts`:

~~~kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
    }

    plugins {
        id("io.github.ben-manes.versions") version "0.66.0"
    }
}

rootProject.name = "settings-version-lab"
include("app")
~~~

`app/build.gradle.kts`:

~~~kotlin
plugins {
    application
    id("io.github.ben-manes.versions")
}
~~~

This is an **alternative** to the root `apply false` lab. `pluginManagement.plugins` only sets the **default plugin version** for requests; it **does not apply** the plugin to projects. `:app` must still include `id(...)`. This approach avoids forcing root to put the plugin on its classpath just to declare a version when root itself does not need it.

### Version from Gradle Properties in Settings

In Settings plugin management, you can read a property:

~~~kotlin
pluginManagement {
    val selectedVersion =
        providers.gradleProperty("versionsPluginVersion").get()

    repositories {
        gradlePluginPortal()
    }
    plugins {
        id("io.github.ben-manes.versions") version selectedVersion
    }
}
~~~

`gradle.properties`:

~~~properties
versionsPluginVersion=0.66.0
~~~

This is an **alternative** to a Settings version literal; do not paste multiple Settings files with duplicate `pluginManagement` blocks. `get()` requires the property to have a value; an intentional default can be provided via `orElse(...)`.

**Difference:** in the project Plugin DSL, `id(myVariable)` is invalid under normal static syntax, whereas `pluginManagement` is designed to allow more flexible version management options.

## 10. Version Catalog Plugin Aliases

`gradle/libs.versions.toml`:

~~~toml
[versions]
versionsPlugin = "0.66.0"

[plugins]
versions-check = { id = "io.github.ben-manes.versions", version.ref = "versionsPlugin" }
~~~

Root `build.gradle.kts`:

~~~kotlin
plugins {
    alias(libs.plugins.versions.check) apply false
}
~~~

`app/build.gradle.kts`:

~~~kotlin
plugins {
    application
    alias(libs.plugins.versions.check)
}
~~~

This is a **version catalog approach** replacing the root literal version in the Section 6 lab. The alias `versions-check` generates the accessor `libs.plugins.versions.check`. `alias(...)` creates a plugin request with ID and version from `[plugins]`, while `apply false` at root still prevents applying the plugin to root.

### Do Not Confuse Plugins with Libraries in the Catalog

~~~toml
[libraries]
commons-lang3 = { module = "org.apache.commons:commons-lang3", version = "3.14.0" }

[plugins]
versions-check = { id = "io.github.ben-manes.versions", version = "0.66.0" }
~~~

- `libs.commons.lang3` is used in `dependencies { implementation(libs.commons.lang3) }`.
- `libs.plugins.versions.check` is used in `plugins { alias(libs.plugins.versions.check) }`.
- A version catalog **does not auto-apply** plugins; only a project that invokes the alias requests the plugin.
- Do not call `implementation(libs.plugins.versions.check)` to apply a plugin; that is the wrong dependency type.

### Catalog Limitation in Settings

Gradle documents that **plugins declared in a version catalog cannot be used to apply settings plugins in a Settings file** the way `alias(libs.plugins...)` is used in project scripts. `pluginManagement` is processed before project version catalogs. When you need a version for a settings plugin, use `pluginManagement.plugins` or appropriate Settings APIs instead of copying the alias into settings.

## 11. One Version Source Is Enough: Avoiding Classpath Conflicts

Common version sources:
1. Literal version in project `plugins { id(...) version "..." }`.
2. Root `plugins { ... apply false }`, with subprojects writing only the ID.
3. `pluginManagement.plugins` in Settings.
4. Catalog `[plugins]` and `alias(...)`.

You do not need to repeat every plugin version in all four places simultaneously. For example, if root declares:

~~~kotlin
plugins {
    id("io.github.ben-manes.versions") version "0.66.0" apply false
}
~~~

then child should write:

~~~kotlin
plugins {
    id("io.github.ben-manes.versions")
}
~~~

instead of repeating the version with the same ID in child. In some situations, a versioned request for a plugin already on the classpath causes errors like **"already on the classpath with an unknown version"** or **"plugin request must not include a version"**, especially when the plugin is brought in via `buildSrc`/`buildscript`/included build. Exact messages depend on Gradle version/classpath, but the troubleshooting approach is to establish **one unified classpath/version source**.

A `Gradle Version Catalog` is not a "version constraint" that automatically forces all external plugins to the alias version; the alias must be used to create the request. Keep plugin version management separate from library dependency conflict resolution on `runtimeClasspath`.

## 12. With `apply false` Alone, Root Lacks the Plugin Model

Root:

~~~kotlin
plugins {
    id("io.github.ben-manes.versions") version "0.66.0" apply false
}

// Counterexample if you assume the task already exists at root:
// tasks.named("dependencyUpdates") { ... }
~~~

`tasks.named("dependencyUpdates")` will fail if the task was not registered by any plugin at root. Place the configuration in app where it was applied:

~~~kotlin
// app/build.gradle.kts
plugins {
    id("io.github.ben-manes.versions")
}

// The versions plugin's task is registered for :app:
// tasks.named("dependencyUpdates") { ... }
~~~

Similarly, extensions created by a plugin **only exist after apply**, not after `apply false`. In Kotlin DSL, type-safe accessors usually appear when the plugin is applied early in the `plugins` block; applying late via `apply(plugin = "...")` inside the script body may prevent accessors from existing when the body is compiled.

When you need to configure a plugin only after another plugin is present:

~~~kotlin
pluginManager.withPlugin("java") {
    // Configuration integrating with the Java plugin once applied.
}
~~~

This is a **project/plugin logic snippet**, not a full build script. `withPlugin` is better than relying on unclear plugin application order or waiting with `afterEvaluate`.

## 13. Legacy `apply(plugin = "...")` and `buildscript`

Gradle still supports:

~~~kotlin
apply(plugin = "java")
~~~

However, for new projects, prefer:

~~~kotlin
plugins {
    java
}
~~~

For external plugins, the legacy mechanism may require a buildscript classpath:

~~~kotlin
buildscript {
    repositories {
        gradlePluginPortal()
    }
    dependencies {
        classpath(
            "io.github.ben-manes.versions:" +
                "io.github.ben-manes.versions.gradle.plugin:0.66.0"
        )
    }
}

apply(plugin = "io.github.ben-manes.versions")
~~~

This is a **standalone legacy pattern**; do not mix it with `plugins { id(...) version ... }` for the same plugin. `buildscript.dependencies.classpath` downloads **plugin code for the build**, not dependencies for the Java app. Legacy apply may be necessary when a plugin cannot use the Plugin DSL or in special script plugins, but the Plugin DSL gives clearer early declaration and model visibility.

`apply(from = "shared.gradle.kts")` applies a **script plugin from a file**, and is not shorthand for `id("binary.plugin")`. When build logic is shared long-term, design a **convention plugin** instead of maintaining scattered script applies.

## 14. Cross-Project Apply and Convention Plugins

Root could apply Java to every subproject:

~~~kotlin
subprojects {
    plugins.apply("java")
}
~~~

This can work, but creates **cross-project configuration**: subprojects do not explicitly show which plugins they apply, and projects that do not need Java still receive Java tasks/configurations. Gradle recommends using **convention plugins** when sharing configuration across multiple modules.

A subproject can declare its own convention plugin:

~~~kotlin
plugins {
    id("company.java-conventions")
}
~~~

This is a **hypothetical snippet assuming an internal plugin with that ID already exists**. A convention plugin can apply core `java-library`, select the toolchain, configure JUnit, code style, and publishing policy in one place.

### Included Build `build-logic`

In the main build's Settings:

~~~kotlin
pluginManagement {
    includeBuild("build-logic")
}

rootProject.name = "company-project"
include("app", "library")
~~~

Condition: the `build-logic` directory must be a valid Gradle build containing plugin implementations/precompiled script plugins. `pluginManagement.includeBuild` serves **plugin resolution**, unlike `include("build-logic")`, which creates a regular subproject.

### Precompiled Script Plugin Using an External Plugin

An external plugin inside a precompiled script plugin normally requires a dependency on **build-logic's** classpath:

~~~kotlin
// build-logic/build.gradle.kts — config snippet
plugins {
    `kotlin-dsl`
}

repositories {
    gradlePluginPortal()
}

dependencies {
    implementation(
        "io.github.ben-manes.versions:" +
            "io.github.ben-manes.versions.gradle.plugin:0.66.0"
    )
}
~~~

A precompiled script file:

~~~kotlin
// build-logic/src/main/kotlin/company.versions.gradle.kts
plugins {
    id("io.github.ben-manes.versions")
}
~~~

These are **two files of an included build**, not two blocks in app. Do not put `version "0.66.0"` directly in the precompiled script plugin's `plugins`; the implementation must be supplied in **build-logic dependencies**. Root `apply false` of the main build does not implicitly configure the included build's separate classpath.

`buildSrc` is also a way to supply custom/convention plugins to a build; keep in mind it has its own build logic/classpath and lifecycle. Across many modules, convention plugins avoid applying a plugin at root just to "spread" configuration into subprojects.

## 15. Settings Plugins and Project Plugins Have Different Targets

`settings.gradle.kts` can have a `plugins { }` block for **Settings plugins**, such as plugins that configure the whole build. It is not the usual place to apply `java`/`application` for `:app`.

~~~kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

// Settings plugins, if any, are placed in the Settings plugins block.
// Example internal plugin only if it already exists:
// plugins {
//     id("org.example.settings-plugin") version "1.0"
// }

rootProject.name = "settings-lab"
include("app")
~~~

This is a **placement example**; the ID in the comment is not a published external plugin. Do not put `plugins { java }` into Settings and expect `:app:compileJava`; the Java plugin targets `Project` and must be applied in the app build script or a convention.

`pluginManagement` only sets up plugin repositories/version defaults/resolution and does not apply plugins automatically. `plugins` in a project build script controls plugins on the project. `plugins` in Settings is for plugins targeting Settings. Version catalog plugin aliases from a project cannot be used as settings plugin aliases according to documented Gradle rules.

## 16. Common Plugin DSL Errors

| Error / Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `Plugin [id: 'x', version: 'v'] was not found` | Wrong ID/version, repository lacks marker, network/proxy or auth issue. | Check Plugin Portal, `pluginManagement.repositories`, marker coordinates. |
| Missing external plugin version | No version in project/root/settings/catalog and plugin is not on classpath. | Specify the version in one controlled source. |
| `Plugin already on classpath ... version` | Duplicate/conflicting version or plugin supplied via buildSrc/other classpath. | Remove repeated version in child, unify plugin implementation source. |
| `id("java") apply false` errors | Core plugin is already on the Gradle classpath. | Do not use core `apply false`; apply directly in subprojects. |
| Root lacks `dependencyUpdates` | Root only used `apply false`, did not apply plugin. | Expected behavior; apply to the project needing the task. |
| App has `dependencyUpdates` but core does not | Only app applied the external plugin. | Expected by design; inspect separate task lists. |
| `Unresolved reference` for an extension | Plugin not applied or applied late; accessor not generated. | Prefer project `plugins`, or typed extension API when needed. |
| `libs.plugins.*` does not resolve | Wrong TOML alias, file in wrong place, accessor not generated. | Check `gradle/libs.versions.toml` and `[plugins]`. |
| Plugin alias fails in Settings | Settings does not support project plugin catalog aliases. | Use `pluginManagement.plugins`. |
| `plugins` rejects variables/`if` | Static syntax restrictions. | Use literals, catalog aliases, or Settings plugin management. |
| Plugin incompatible with Java/Gradle | Plugin requires different Gradle API/JDK; sometimes "No matching variant". | Check release notes, Wrapper, and JVM. |
| External plugin not found via app's Maven Central | Using project dependency repository instead of plugin repository. | Configure `pluginManagement.repositories`. |
| Precompiled convention plugin missing plugin implementation | Build-logic lacks classpath dependency. | Add marker/implementation to build-logic, use unversioned ID in precompiled script. |
| Plugin applied to too many modules | Root `subprojects { plugins.apply(...) }` or overly broad convention. | Apply explicitly per project and split conventions. |
| Plugin task appears but Java app fails to compile | Plugin application does not guarantee valid libraries/sources. | Check Java sources, toolchain, application.mainClass, and runtime dependencies. |

Exact error messages vary by Gradle version; do not blindly wipe caches without understanding the cause. Distinguish **plugin resolution**, **plugin application**, and **project task configuration**.

## 17. Step-by-Step Debugging Procedure

1. Identify whether the error is in **Settings**, root, `:app`, `:core`, `buildSrc`, or an included build.
2. Identify whether the plugin ID is core or external, and whether it targets Settings or Project.
3. Locate the version source: local project, root `apply false`, `pluginManagement`, or catalog.
4. Check whether the ID was renamed/deprecated and whether the version is actually published.
5. Check plugin marker/implementation in `pluginManagement.repositories` and auth/network.
6. Verify plugin/version compatibility with the current Gradle version and JDK.
7. Verify whether the plugin was **applied** to the project needing tasks or only `apply false` at root.
8. If tasks/extensions are missing, inspect `:app:tasks --all` and compare with `:core:tasks --all`.
9. For Kotlin DSL `Unresolved reference`, move plugin application to project `plugins` early or use typed extension APIs.
10. If the plugin is already on the classpath, avoid requesting another version from a child project.
11. With multiple subprojects, check for unclear cross-configuration from root.
12. Re-run small tasks like `help`/`tasks` before `build`, then verify Java main stdout.

Diagnostic commands:

~~~bash
./gradlew --version
./gradlew help --stacktrace
./gradlew :app:help --info
./gradlew :app:tasks --all
./gradlew :core:tasks --all
./gradlew -q :app:run
~~~

`--stacktrace` shows where the error occurred, `--info` provides configuration details. Avoid posting uncontrolled `--debug` logs publicly as they can be very long and contain sensitive information.

### Checking Applied Plugins

In `app/build.gradle.kts`, if you need a temporary diagnostic task:

~~~kotlin
tasks.register("checkPluginApplication") {
    val isApplied =
        pluginManager.hasPlugin("io.github.ben-manes.versions")
    doLast {
        println("VERSIONS_PLUGIN_APPLIED=" + isApplied)
    }
}
~~~

This is a **script snippet placed after `plugins`** in app. The Boolean is read during configuration and captured into the task action, avoiding accessing Project/PluginManager directly from the action when using Configuration Cache. When the plugin is applied, the task prints:

~~~text
VERSIONS_PLUGIN_APPLIED=true
~~~

Do not rely on a top-level build script `println` as proof of running every time, because Configuration Cache can skip evaluation on a cache hit.

## 18. Security and Reproducibility Considerations

Plugins can execute code with the permissions of the Gradle process. Useful rules:

- Pin external plugin versions; do not use dynamic versions without a controlled policy.
- Pin the Gradle Wrapper and check JDK/Gradle/plugin compatibility.
- Control repositories, mirrors/credentials, and only use plugins from trusted sources.
- Do not write secrets directly in `build.gradle.kts` or print them in logs.
- Do not add `apply false` for plugins nobody uses: they may still need to be resolved/downloaded.
- Do not apply unnecessary plugins to root just for "convenience".
- Avoid hidden `subprojects`/`allprojects` mutations; prefer convention plugins.
- Test plugin upgrades with `help`, `tasks`, `test`, `build`, and check Configuration Cache if the project uses it.
- Do not confuse plugin version management with dependency locking of **project module dependencies**.
- When a plugin changes its ID or drops support for older Gradle/JDK versions, read official announcements before changing aliases/versions.

## 19. Code Review Checklist

- [ ] Plugin ID is correct and not confused with Java dependency coordinates.
- [ ] Core plugins do not specify external versions or use `apply false`.
- [ ] External plugin versions are pinned and come from a single authoritative source.
- [ ] Root `apply false` is only used when root does not want to apply the plugin.
- [ ] Each subproject requests the plugins it needs.
- [ ] `pluginManagement.repositories` is accurate and distinct from `repositories` for Java libraries.
- [ ] Project `plugins` only uses static/literal syntax or valid catalog aliases.
- [ ] `[plugins]` catalog entries are not misused in place of `[libraries]`.
- [ ] No attempt to use project plugin catalog aliases in Settings.
- [ ] No configuration of root tasks/extensions for plugins not applied at root.
- [ ] External plugin versions are not repeated in child when root already provides them.
- [ ] Precompiled conventions have plugin implementations on the build-logic classpath.
- [ ] Uncontrolled cross-project plugin application is avoided.
- [ ] Tasks inspected at root, `:app`, `:core`, and Java 17 demo verified.
- [ ] Gradle Wrapper/JDK/plugin version compatibility verified.
- [ ] Repositories controlled and plugin upgrades follow a proper process.

## 20. Self-Check Questions

1. **What does `plugins { application }` do?** Applies the core Application plugin to the project containing the block.
2. **How does a Plugin ID differ from a library GAV?** The ID is for Gradle plugin application; the library GAV is for the application module classpath.
3. **Does core `java` need `version "1.0"`?** No; it ships with the Gradle distribution.
4. **Does `apply false` stop Gradle from resolving the plugin?** No; it only prevents applying it to the current target.
5. **Does root `apply false` automatically apply an external plugin to every subproject?** No, children must request the ID.
6. **Does root get plugin tasks after `apply false`?** Not from that declaration alone.
7. **Why shouldn't `id("java") apply false` be used?** Core plugins are already built-in, so requesting not to apply them is meaningless/invalid.
8. **Should a child repeat an external plugin version already declared by root?** Usually no.
9. **Does `pluginManagement.plugins` automatically apply plugins?** No, it only sets default versions.
10. **Will a Java project's `mavenCentral()` fix "Plugin not found"?** No, plugin repositories are required.
11. **Where do catalog plugin aliases belong?** `[plugins]` in `gradle/libs.versions.toml`, used via `alias(libs.plugins.*)`.
12. **Are catalog plugin aliases available in Settings?** Not the way project scripts use them.
13. **What is a marker artifact?** Conventional coordinates mapping a plugin ID/version to the plugin implementation.
14. **If root lacks `dependencyUpdates` while `:app` has it, is that a bug?** No, that matches root `apply false`/app apply.
15. **Why doesn't running Java main with `javac` prove an external plugin was applied?** Java source does not depend on plugin resolution; you must inspect the Gradle project's tasks.
16. **How does `apply(plugin = "...")` differ from the Plugin DSL?** Legacy apply can run after Kotlin DSL accessors are computed; the Plugin DSL supports early resolution/application.
17. **Where does a precompiled script convention plugin specify an external plugin's version?** In build-logic dependencies, not in the precompiled `plugins` block.
18. **When should you use a convention plugin?** When multiple modules share build rules and you want to avoid copy-paste/cross-project mutation.
19. **What is the first step when encountering a plugin version conflict?** Identify all places contributing to the plugin classpath and unify the version.
20. **Which command checks actual tasks in app?** `./gradlew :app:tasks --all`.

## Official Gradle Documentation

- [Gradle — Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html): Plugin DSL, external/core plugins, `apply false`, pluginManagement, plugin markers, multi-project.
- [Gradle — PluginDependenciesSpec](https://docs.gradle.org/current/dsl/org.gradle.plugin.use.PluginDependenciesSpec.html): `id`, `version`, `apply`, and syntax constraints.
- [Gradle — PluginManagementSpec](https://docs.gradle.org/current/javadoc/org/gradle/plugin/management/PluginManagementSpec.html): `repositories`, `plugins`, `resolutionStrategy`, `includeBuild`.
- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html): plugin aliases, `[plugins]`, settings limitations.
- [Gradle — Sharing Build Logic](https://docs.gradle.org/current/userguide/sharing_build_logic_between_subprojects.html): `buildSrc`, included build/convention plugins, `subprojects` alternatives.
- [Gradle — Kotlin DSL](https://docs.gradle.org/current/userguide/kotlin_dsl.html): type-safe accessors and plugin application timing.
- [Gradle Plugin Portal — Versions Plugin](https://plugins.gradle.org/search?term=ben): ID `io.github.ben-manes.versions` and real releases.
- [Gradle — Custom Plugins](https://docs.gradle.org/current/userguide/custom_plugins.html): plugin IDs and Gradle plugin marker publishing.
