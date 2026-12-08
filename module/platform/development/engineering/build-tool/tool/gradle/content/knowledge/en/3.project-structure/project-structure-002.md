# Roles of settings.gradle, build.gradle, and .kts Variants

In a Gradle project, the two most commonly confused groups of files are **`settings.gradle` / `settings.gradle.kts`** and **`build.gradle` / `build.gradle.kts`**. Both are Gradle configuration scripts, but they execute in **different contexts** and answer **different questions**:

- **Settings script**: *Which projects belong to this build, where are they located, and how are shared plugin/dependency resolution sources configured?*
- **Build script**: *Which plugins does each project apply, which dependencies does it need, which tasks does it define, and how is it compiled/tested/packaged?*
- **`.gradle` vs. `.gradle.kts` extension**: indicates only the **DSL language** used to write the corresponding scripts—Groovy DSL and Kotlin DSL, respectively. Changing the file extension does not change the file's role.

This lesson focuses on Java/Gradle project structure, configuration evaluation lifecycle, the two DSLs, and a runnable example. The concepts apply to Gradle in general; the examples use **Java 17** and standard **Gradle 8.5+** syntax.

## 1. Quick Map: Which File Does What?

| File | Scope | Typical Responsibilities | Example Command/Config |
| --- | --- | --- | --- |
| `settings.gradle` | Entire **build**; Groovy DSL | Names the root project, registers subprojects, configures settings-level plugin/dependency repositories, includes composite builds when needed. | `rootProject.name = 'demo'`, `include 'app', 'core'` |
| `settings.gradle.kts` | Entire **build**; Kotlin DSL | Same as `settings.gradle`, differing in syntax and Kotlin DSL compilation/type checking support. | `rootProject.name = "demo"`, `include("app", "core")` |
| `build.gradle` | **One project**; Groovy DSL | Applies plugins, declares dependencies, tasks, Java/toolchain settings, tests, and artifacts. | `plugins { id 'java' }` |
| `build.gradle.kts` | **One project**; Kotlin DSL | Same as `build.gradle`, differing in DSL syntax. | `plugins { id("java") }` |
| `gradle.properties` | Build/project-level or Gradle user home properties, depending on location | Contains `key=value` pairs to configure Gradle or supply properties to the build. | `org.gradle.parallel=true` |
| `gradle/wrapper/gradle-wrapper.properties` | Build Wrapper | Selects the Gradle distribution that `gradlew` downloads and runs. | `distributionUrl=...` |
| `gradle/libs.versions.toml` | Default version catalog, if present | Declares dependency and plugin aliases/versions for build scripts. | `[libraries]` and `[plugins]` |

**Do not equate "build" with "project".** A single Gradle invocation can manage a **multi-project build** consisting of a root project and multiple subprojects. In that setup, there is typically **one** settings script at the root of the build, while **each project may have** its own build script. Both the root build script and a module's build script are **project build scripts**, not settings scripts.

Example:

```text
shop/
├── settings.gradle.kts            ← defines the structure of the entire build
├── build.gradle.kts               ← configuration specific to the root project (often minimal)
├── gradle.properties              ← Gradle properties, if needed
├── gradlew                        ← Gradle Wrapper on Linux/macOS
├── gradlew.bat                    ← Gradle Wrapper on Windows
├── gradle/
│   ├── wrapper/
│   │   ├── gradle-wrapper.jar
│   │   └── gradle-wrapper.properties
│   └── libs.versions.toml         ← optional
├── app/
│   ├── build.gradle.kts           ← configuration specific to :app
│   └── src/main/java/...
└── core/
    ├── build.gradle.kts           ← configuration specific to :core
    └── src/main/java/...
```

For a single-project build, there may only be a settings script at the root and a single build script at the root. In certain cases Gradle accepts a single-project build without a settings script, but declaring `rootProject.name` explicitly is a better choice for a long-lived managed project.

## 2. `settings.gradle` or `settings.gradle.kts`: Defining the Build's Components

**The settings script is evaluated by Gradle during the initialization phase.** It configures the `Settings` object, constructs the model of projects belonging to the build, and sets build-wide policies before Gradle configures individual projects.

### 2.1. Naming the Root Project

Groovy DSL:

```groovy
// settings.gradle
rootProject.name = 'shop'
```

Kotlin DSL:

```kotlin
// settings.gradle.kts
rootProject.name = "shop"
```

This name is used to identify the root project and in Gradle display output. It does not automatically set `group`, `version`, Java package names, or the `main` class name. Those values are separate configurations.

### 2.2. Registering Subprojects with `include`

Groovy:

```groovy
rootProject.name = 'shop'
include 'app', 'core'
```

Kotlin:

```kotlin
rootProject.name = "shop"
include("app", "core")
```

Gradle creates the project paths **`:`** (root), **`:app`**, and **`:core`**. From there, you can target specific tasks with `./gradlew :app:build` or declare internal dependencies with `implementation(project(":core"))`.

Calling `include` **registers the project**; it does not automatically apply the Java plugin, generate source files, or execute tasks. The corresponding directory must exist and match the layout expected by the Gradle version in use; a module without the Java plugin applied will not yet have the Java tasks you might expect.

**Logical paths and physical directories can differ.** By default, `:app` maps to the `app/` directory, but settings can remap the directory:

```kotlin
// settings.gradle.kts
rootProject.name = "shop"
include("app")
project(":app").projectDir = file("services/application")
```

Here, the logical project remains `:app`, while its script and sources live under `services/application/`. This is useful in monorepos, though you should not remap paths just to make folder names look nicer; everyone on the team must understand this mapping.

### 2.3. Separating Plugin Repositories and Library Repositories

A settings script can centralize where Gradle searches for **plugins** and **dependencies**.

```kotlin
// settings.gradle.kts
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}

rootProject.name = "shop"
include("app", "core")
```

- `pluginManagement.repositories`: where Gradle looks for plugins requested via the Plugin DSL when external plugin resolution is required. Built-in plugins such as `java`, `application`, and `java-library` do not need to be downloaded from the plugin portal.
- `dependencyResolutionManagement.repositories`: where Gradle searches for **project libraries**, such as JUnit or Jackson. By default, this is not the repository for plugins.
- `rootProject.name` and `include`: declare the build structure.

**Syntax ordering:** if `pluginManagement { ... }` is present in the settings script, place it at the top of the script as required by Gradle. Do not place arbitrary statements before this block and expect Gradle to process them normally.

In Gradle, you can also configure `repositoriesMode` to prefer or forbid project-level repositories. When `FAIL_ON_PROJECT_REPOS` is active, declaring disallowed `repositories { ... }` blocks in a build script causes an error. Therefore, check the settings policy before "quick-fixing" a dependency download error by adding a repository inside a build script.

### 2.4. Other Capabilities of Settings

Settings scripts can also declare `includeBuild("...")` to compose **composite builds**, configure version catalogs, and apply certain `Settings`-scoped plugins. Note the difference:

- `include("core")` adds a **subproject to the same multi-project build**; its path is typically `:core`.
- `includeBuild("../shared-build")` connects an **independent build** into a composite build; that build has its own settings and project tree and does not simply become `:shared-build`.

This is an architectural choice. For an application with tightly related modules, `include` is usually the clearer starting point. Use composite builds only when you genuinely need relationships across independent builds.

## 3. `build.gradle` or `build.gradle.kts`: Defining How Each Project Is Built

**A build script configures a `Project` object.** The root project has its own build script; each declared subproject can also have its own build script. Typical configurations include:

1. **Plugins:** add conventions, extensions, configurations, and tasks—such as `java`, `java-library`, and `application`.
2. **Dependencies:** declare external libraries or relationships with other projects.
3. **Compilation/toolchain:** configure Java version, encoding, and compiler options.
4. **Testing:** select test engines/frameworks and configure the `test` task.
5. **Tasks/outputs:** register tasks such as generating reports, running the application, or packaging artifacts.

Kotlin DSL example in **`app/build.gradle.kts`**:

```kotlin
plugins {
    id("application")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation(project(":core"))
}

application {
    mainClass.set("demo.app.App")
}
```

This example is **only `:app`'s build script**; it cannot register `:core`. For `project(":core")` to exist, the settings script must `include("core")` (or use an equivalent configuration mechanism). Writing `include("core")` directly inside the app's build script is the wrong API scope.

The `application` plugin adds the `application` extension and tasks such as `run`; `implementation(project(":core"))` puts `:core` on the dependency classpath. `JavaCompile` uses the compiler selected via the JDK/toolchain to compile sources. **The build script describes build behavior; the file itself is neither the compiler nor the Java application.**

In `core/build.gradle.kts`, you can use `java-library` instead of `application` because `:core` provides library code and does not necessarily need a `main` method. Plugin selection determines which tasks and DSL extensions are available; for example, `application { ... }` is only meaningful when the corresponding plugin is applied.

### How Does the Root Build Script Differ from the Settings Script?

A `build.gradle.kts` at the root configures the **root project**. It can register shared tasks or configure conventions, but merely being at the root does not make it the place to declare module membership. Example:

```kotlin
// build.gradle.kts at the root
tasks.register("aboutBuild") {
    doLast {
        println("Build: " + rootProject.name)
    }
}
```

This task belongs to the root project. It runs only when requested or depended upon by another task; the `doLast` block does not execute immediately when Gradle evaluates the script.

You do not have to dump all dependencies of `:app` and `:core` into the root script. In large projects, convention plugins can share consistent configuration while preserving module boundaries.

## 4. The `.kts` Extension: Kotlin DSL vs. Groovy DSL

Gradle offers two primary DSLs over the same `Settings`/`Project` model:

| Intent | Groovy DSL (`.gradle`) | Kotlin DSL (`.gradle.kts`) |
| --- | --- | --- |
| Name the build | `rootProject.name = 'demo'` | `rootProject.name = "demo"` |
| Include projects | `include 'app', 'core'` | `include("app", "core")` |
| Apply Java plugin | `id 'java'` inside `plugins` | `id("java")` inside `plugins` |
| Library dependency | `implementation 'com.example:lib:1.0'` | `implementation("com.example:lib:1.0")` |
| Project dependency | `implementation project(':core')` | `implementation(project(":core"))` |
| Register a task | `tasks.register('hello') { ... }` | `tasks.register("hello") { ... }` |
| Java 17 toolchain | `languageVersion = JavaLanguageVersion.of(17)` | `languageVersion.set(JavaLanguageVersion.of(17))` |

In the table, lines such as `id` and `implementation` are snippets **inside** their respective blocks, not standalone programs.

**Groovy DSL** has concise, flexible syntax and appears in many older projects. **Kotlin DSL** provides compile-time type checking of scripts and generally offers stronger IDE autocompletion and refactoring support. Because types and access patterns differ, you cannot simply rename `build.gradle` to `build.gradle.kts` while keeping all Groovy syntax unchanged.

Equivalent task example:

```groovy
// build.gradle
tasks.register('hello') {
    doLast {
        println 'Hello from Gradle'
    }
}
```

```kotlin
// build.gradle.kts
tasks.register("hello") {
    doLast {
        println("Hello from Gradle")
    }
}
```

Running `./gradlew -q hello` with either configuration prints:

```text
Hello from Gradle
```

**DSLs can be mixed across projects:** for instance, settings can use Groovy while `:app` uses Kotlin DSL. Each file is processed according to its own extension. However, for team maintainability, adopt a clear convention. **Avoid keeping both `build.gradle` and `build.gradle.kts` for the same role in one directory** and expecting both to configure the same project; the same applies to having two settings scripts. Migrate deliberately and verify which file Gradle actually uses.

Specifically, the exact filenames for Kotlin DSL are **`settings.gradle.kts`** and **`build.gradle.kts`**, not `settings.kts` or `build.kts`.

### Why Does Kotlin DSL Sometimes Report `Unresolved reference`?

Kotlin DSL generates **type-safe accessors** for many plugin-declared extensions and configurations. They are generated based on plugins known during script configuration, especially when declared in `plugins { ... }`.

Example:

```kotlin
plugins {
    id("java")
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
}
```

If you remove the `java` plugin, the `testImplementation` accessor in the example may no longer exist. Therefore, verify whether the **plugin has been applied in the appropriate script/phase**, rather than assuming `.kts` does not support dependency declarations. For dynamically applied plugins such as `apply(plugin = "...")`, certain static accessors do not appear the way they do with the `plugins` DSL; in that case, use explicit configuration APIs as needed.

## 5. In Which Phase Does Gradle Read Each File?

The standard model of a Gradle invocation has three phases:

```mermaid
flowchart TD
    Start["Run ./gradlew :app:run"] --> Init["Initialization"]
    Init --> Settings["Evaluate settings.gradle or settings.gradle.kts"]
    Settings --> Projects["Determine root and subprojects"]
    Projects --> Config["Configuration"]
    Config --> BuildScripts["Evaluate required build scripts; apply plugins; configure tasks"]
    BuildScripts --> Graph["Build task graph for the request"]
    Graph --> Exec["Execution"]
    Exec --> Tasks["Execute required tasks: compileJava, classes, run, ..."]
```

1. **Initialization:** Gradle identifies the build, evaluates the settings script, and determines the project list. Plugins and policies declared in settings are processed within their scope.
2. **Configuration:** Gradle configures the relevant projects, applies plugins, and evaluates build scripts. This phase primarily **creates and configures tasks** rather than running task actions.
3. **Execution:** Gradle executes the tasks in the task graph, taking into account task dependencies, up-to-date checks, and caching where applicable.

Depending on the Gradle version, configuration, and features such as configuration cache or isolated projects, the scope of configuration work may be optimized. This is a conceptual model of responsibilities, not a guarantee that Gradle always reads every script in the exact same order.

Distinguish clearly:

- `tasks.register("hello") { doLast { println("Hi") } }`: **registers** a task during configuration; the `println` inside `doLast` runs only when the task executes.
- `println("Configuring")` placed directly at the top level of a build script: runs during configuration whenever the script is evaluated; not a good way to define cacheable/reproducible build work.
- `include("app")` in settings: makes Gradle aware of project `:app`; it does not instruct Gradle to build that project immediately.

## 6. Complete Kotlin DSL Example: An Application Depending on an Internal Library

Goal: the root has two projects, **`:core`** (a Java library) and **`:app`** (a Java application). Running `:app:run` calls a class in `:core` and prints a fixed line.

Structure:

```text
gradle-structure-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── core/
│   ├── build.gradle.kts
│   └── src/main/java/demo/core/Message.java
└── app/
    ├── build.gradle.kts
    └── src/main/java/demo/app/App.java
```

To make the example reproducible across machines, add Wrapper files using `gradle wrapper --gradle-version 8.5` when a compatible Gradle installation is available, then commit the Wrapper scripts, JAR, and properties. Ensure a JDK 17 compatible with the declared toolchain is available. The commands below assume the Wrapper already exists.

**File 1 — `settings.gradle.kts` at the root:**

```kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}

rootProject.name = "gradle-structure-demo"
include("core", "app")
```

This is where the project tree is declared. Even though this demo downloads no external libraries, `mavenCentral()` shows where dependencies can be resolved if the project grows. The `java-library` and `application` plugins are built-in.

**File 2 — `build.gradle.kts` at the root:**

```kotlin
tasks.register("aboutBuild") {
    doLast {
        println("Build: " + rootProject.name)
    }
}
```

The root itself carries no Java sources, so there is no need to apply the Java plugin solely to have an `aboutBuild` task.

**File 3 — `core/build.gradle.kts`:**

```kotlin
plugins {
    id("java-library")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
```

**File 4 — `app/build.gradle.kts`:**

```kotlin
plugins {
    id("application")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

dependencies {
    implementation(project(":core"))
}

application {
    mainClass.set("demo.app.App")
}
```

**File 5 — `core/src/main/java/demo/core/Message.java`:**

```java
package demo.core;

public final class Message {
    private Message() {
    }

    public static String text() {
        return "Hello from core";
    }
}
```

**File 6 — `app/src/main/java/demo/app/App.java`:**

```java
package demo.app;

import demo.core.Message;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println(Message.text());
    }
}
```

These two Java files form a complete program. `App` compiles with `:core` on its classpath because of `implementation(project(":core"))`. When running the application with the `run` task, the `application` plugin sets up the appropriate runtime classpath.

From the root directory, on Linux/macOS:

```bash
./gradlew -q aboutBuild
./gradlew projects
./gradlew :app:run
./gradlew :core:jar
```

On Windows, use `gradlew.bat` instead of `./gradlew`. Output of **just the `aboutBuild` task** when run with `-q`:

```text
Build: gradle-structure-demo
```

When `./gradlew :app:run` succeeds, **the output line from the Java program** is:

```text
Hello from core
```

Gradle logs, executed task counts, and cache statuses vary by version and environment; do not treat those log lines as fixed stdout. `:core:jar` creates a library JAR under `core/build/libs/` by convention; it does not produce a runnable `java -jar` application.

What this example demonstrates:

- `settings.gradle.kts` **creates the project paths** `:core` and `:app`.
- Root `build.gradle.kts` **declares the root task** `aboutBuild`.
- `core/build.gradle.kts` **selects the library plugin and JDK** for `:core`.
- `app/build.gradle.kts` **selects the application plugin, internal dependency, and main class** for `:app`.
- `./gradlew :app:run` tells Gradle to **execute tasks**; the dependency on `:core` causes Gradle to build the required outputs of `:core` before running `:app`.

If you remove `include("core")` from settings while keeping `implementation(project(":core"))`, Gradle will not recognize `:core` as a project in the build and will report a project dependency resolution error. If you remove the `application` plugin from `:app`, the `:app:run` task and `application` extension in the example will no longer be provided by that plugin.

## 7. The Same Example Using Groovy DSL

You can keep the **two Java files** from Section 6 unchanged and replace only the **four Gradle configuration files** with their corresponding `.gradle` files. Below is an **alternative** configuration set to the Kotlin DSL version, not four extra files placed side by side.

**`settings.gradle`:**

```groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositories {
        mavenCentral()
    }
}

rootProject.name = 'gradle-structure-demo'
include 'core', 'app'
```

**`build.gradle` at the root:**

```groovy
tasks.register('aboutBuild') {
    doLast {
        println 'Build: ' + rootProject.name
    }
}
```

**`core/build.gradle`:**

```groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
```

**`app/build.gradle`:**

```groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation project(':core')
}

application {
    mainClass = 'demo.app.App'
}
```

Running `./gradlew -q aboutBuild` and `./gradlew :app:run` as in Section 6 produces the same functional result. **Gradle is still the same build system**; the difference lies in how the configuration is expressed in Groovy vs. Kotlin DSL.

Note: when converting an existing script, do not merely replace quotes and add parentheses. Property assignments, closures/lambdas, type-safe accessors, plugin methods, task configurations, and custom plugin code may all require adjustment. Convert one file at a time, run the relevant verification tasks, and remove the old file once the result is confirmed.

## 8. Configuration Scope: Where Does Each Setting Belong?

| Requirement | Appropriate Place | Reason |
| --- | --- | --- |
| Rename the root project | Settings script | The `Settings` object manages project names/paths during initialization. |
| Add a `:reports` project | Settings script using `include` | The build must know a project exists before configuring it. |
| Make `:app` use Java 17 | `app/build.gradle(.kts)` | Toolchain belongs to the configuration of the project running Java tasks. |
| Make `:app` depend on `:core` | `app/build.gradle(.kts)` with `implementation(project(":core"))` | This is an inter-project dependency, not a project registration step. |
| Download JUnit 5 from Maven Central | Repository typically centralized in settings; `testImplementation` in the build script of the project using JUnit | Where artifacts come from is separate from declaring which project needs them. |
| Look up plugins from Gradle Plugin Portal | `pluginManagement` in settings | This is the plugin resolution repository/strategy. |
| Select the `application` plugin | `plugins` in the application project's build script | Plugins create tasks and extensions tailored to that project. |
| Set the Gradle version for team/CI | `gradle/wrapper/gradle-wrapper.properties` | The Wrapper manages the Gradle distribution; it is not part of the project tree configuration. |
| Set properties like `org.gradle.caching=true` | Appropriate `gradle.properties` | This is a Gradle property, not a task-configuration DSL setting. |
| Share version aliases | `gradle/libs.versions.toml` or a catalog configured in settings | Catalogs manage names/versions; projects still declare where dependencies are consumed. |

An example when a version catalog exists:

```kotlin
// app/build.gradle.kts
dependencies {
    // 'libs' is the accessor generated for the version catalog.
    // Write the exact alias and configuration scope defined by your project's catalog.
}
```

This snippet illustrates the **location** of a dependency declaration, not standalone compilable code. Do not confuse `libs.versions.toml` with the dependency manager itself: Gradle still performs resolution and constructs the classpath.

## 9. Diagnosing Errors Using File Boundaries

**Error: Gradle cannot find `:core`.** Check `include("core")`, the project path name, `projectDir` if customized, and the actual directory in settings first. Do not repeatedly add `implementation(project(":core"))` hoping to "create the module".

**Error: `Unresolved reference: implementation` in Kotlin DSL.** Check whether the Java/`application`/`java-library` plugin has been applied in the right build script, as well as how and when it is applied. Also verify that the script is genuinely being compiled as Kotlin DSL.

**Error: `Could not find method include()` or invalid `include` in a build script.** This call belongs to the `Settings` context, not `Project`. Move project registration to `settings.gradle(.kts)`.

**Error: `Plugin ... was not found`.** Check the plugin ID, version, and `pluginManagement.repositories`; distinguish built-in plugins from external ones. Simply adding `mavenCentral()` for library dependencies will not necessarily resolve plugin lookup errors.

**Error: `Could not resolve ...` when downloading a library.** Check dependency repositories, `group:name:version` coordinates, network connectivity, credentials, and `repositoriesMode` policy. Plugin repositories and project dependency repositories may differ.

**Error: `Task 'run' not found in project ':app'`.** Check whether the `application` plugin is actually applied in `app/build.gradle(.kts)`. Merely having `App.java` or `include("app")` in settings does not cause Gradle to add the `run` task.

**Error: IDE shows incorrect configuration after switching `.gradle` to `.gradle.kts`.** Verify file names, valid DSL syntax, compatible plugins/accessors, and reload/sync Gradle; avoid keeping two config files with the same role that cause confusion. When needed, run the Wrapper in a terminal to get the underlying configuration error rather than relying solely on IDE hints.

### Non-Destructive Inspection Commands

```bash
./gradlew projects
./gradlew tasks --all
./gradlew :app:tasks --all
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew help --stacktrace
```

- `projects` checks which projects Gradle recognizes.
- `tasks` shows registered tasks in the requested scope; `:app:tasks` focuses on a single project.
- `dependencies` inspects the dependency graph of a configuration, provided that configuration exists.
- `help --stacktrace` is useful when errors occur during initialization/configuration.

Some commands may need to download plugins/dependencies or populate the Gradle cache if not already present; they should not be used to infer that settings/build files were applied correctly when the log indicates otherwise.

## 10. Practice Exercises and Review Questions

1. Create a single-project build with `settings.gradle.kts` setting `rootProject.name = "my-app"` and `build.gradle.kts` applying `java`. Run `./gradlew projects`; verify that the root project receives the expected name.
2. Add a `utils/` directory and `utils/build.gradle.kts` applying `java-library`. Add `include("utils")` to settings, then run `./gradlew projects` and `./gradlew :utils:tasks`. Explain why simply creating the directory is not enough to register a project.
3. Create `:app` and declare `implementation(project(":utils"))` after applying the appropriate plugin. Identify where **project registration**, **plugin selection**, and **dependency declaration** belong.
4. Rewrite a Groovy DSL `plugins { id 'java' }` block into Kotlin DSL: **`plugins { id("java") }`**. Explain why changing the file extension does not automatically convert syntax.
5. If `./gradlew :app:run` reports that task `run` does not exist, which file do you check first? **`:app`'s build script and the `application` plugin**. If `:app` does not exist, inspect the **settings script**.
6. If an external plugin fails to download while library JAR dependencies download fine, what should you inspect? **`pluginManagement.repositories` and the plugin's declaration/version**, rather than checking only `dependencyResolutionManagement.repositories`.

**Remember the division of responsibilities:** `settings.gradle(.kts)` defines **what belongs to the build and build-wide resolution rules**; `build.gradle(.kts)` defines **how each project is built**; `.gradle` and `.gradle.kts` are **two DSLs expressing those same responsibilities**. Understanding the scope of each file lets you place configuration in the right spot, reason about subproject tasks, and diagnose errors much faster.