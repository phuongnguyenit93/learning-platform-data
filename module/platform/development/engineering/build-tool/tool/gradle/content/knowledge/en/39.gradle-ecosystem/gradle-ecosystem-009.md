# Distinguishing Gradle Core APIs from Capabilities Provided by Ecosystem Plugins

## Objectives and Overall Picture

Gradle is not a fixed set of commands that only knows `compileJava`, `compileKotlin`, `assembleDebug`, `bootJar`, or `shadowJar`. Above all, Gradle is a **build engine providing a model for `Project`, `Task`, dependency resolution, configurations, `Provider`, build lifecycle, and a plugin mechanism**. Capabilities specific to Java, Kotlin, Android, Spring Boot, publishing, or fat-JAR packaging are typically contributed to a project by a **plugin**.

A crucial distinction is that there are **two uses of the word "core" that are easily confused**:

1. **Gradle core API / infrastructure**: the interfaces, services, and engine mechanisms such as `Project`, `Settings`, `Task`, `TaskContainer`, `Provider`, `Property`, `Configuration`, `DependencyHandler`, `PluginManager`, and the task graph. These are used to **express, configure, schedule, execute, and cache** work.
2. **Gradle core plugins**: plugins **bundled inside the Gradle distribution**, such as `java`, `java-library`, `application`, `base`, `maven-publish`, `signing`, and `jacoco`. Even though built-in plugins do not need downloading from the Plugin Portal, **a plugin's capabilities still must be applied to the appropriate project**.

Beyond those, there are **external/community plugins** such as JetBrains Kotlin Gradle Plugin, Android Gradle Plugin, Spring Boot plugin, Spotless/Shadow, and **custom/convention plugins** written by development teams. All of them build on Gradle's plugin mechanism, yet each contributes its own domain model, task types, tasks, configurations, extensions, and conventions.

After this lesson, you will be able to:
- Identify whether a name in `build.gradle` belongs to the **Gradle API**, a **core plugin**, an **external plugin**, **project code**, or a **convention plugin**.
- Explain why `tasks.register` works in any build script while `compileJava`, `implementation`, `java {}`, `android {}`, or `bootJar` do not exist on every project.
- Understand how **having a class in the Gradle API** differs from **having an instance/task/extension registered in a project**.
- Read `plugins {}`, `pluginManagement {}`, `repositories {}`, `dependencies {}`, extension DSLs, and tasks in their proper roles.
- Investigate "Could not find method", "Task not found", unresolved plugin IDs, and version compatibility errors.
- Build a **Java 17 multi-project lab** with a root task registered via core APIs, a `java-library` library, and an `application` app.
- Add a **custom binary plugin in `buildSrc`** and verify the new task exists only after the plugin is applied.
- Work properly with `PluginManager`, `TaskProvider`, lazy configuration, plugin callbacks, scopes, and multi-project builds.
- Read the comparison matrix across Java/Kotlin/Android/Spring/publishing and select the right plugins.
- Apply a checklist when designing projects or migrating builds from another ecosystem to Gradle.

This lesson uses **Groovy DSL** for the main lab, alongside Kotlin DSL and Java 17 code. Examples involving Android/Kotlin/Spring may be **illustrative fragments**, because running them for real requires their own SDKs, plugin versions, repositories, and compatibility setups. The main Java lab requires no Maven dependencies outside the Gradle Wrapper and JDK.

---

## 1. Architectural Mindset: The Engine Is the Foundation; Plugins Define Build Domain Logic

Picture Gradle as a machine for organizing work:

~~~text
                           Gradle Build Engine
          +--------------------------------------------------+
          | Project / Settings / Gradle / Task graph         |
          | Providers / Properties / dependency resolution   |
          | Repositories / Configurations / execution        |
          | Incremental build / Build Cache / lifecycle      |
          | PluginManager / ExtensionContainer / logging     |
          +------------------------+-------------------------+
                                   |
                 plugin mechanism: apply plugin
                                   |
                 +-----------------+-------------------+
                 |                 |                   |
           Core Plugins      External Plugins    Team Plugins
           java, base,       Kotlin, AGP,        convention,
           application,      Spring, Shadow      custom binary
           maven-publish     Spotless, etc.      or script
                 |                 |                   |
                 +-----------------+-------------------+
                                   |
                         Project-specific model
                  tasks / extensions / configurations
                         conventions / outputs
~~~

Gradle provides **the mechanism to register a task**. However, `compileJava` is typically registered by the Java plugin; `bootJar` is created/configured by the Spring Boot plugin; `assembleDebug` arises from the Android variants model of the Android Gradle Plugin (AGP) when the app/variant fits.

Therefore:

- **"Gradle has a Task API"** does not mean **"every project has `compileJava`"**.
- **"The Gradle distribution includes the Java plugin"** does not mean **"a project does not need to apply the Java plugin"**.
- **"Gradle understands dependency configurations"** does not mean **"every project has an `implementation` configuration"**.
- **"The build file uses Groovy/Kotlin DSL"** does not mean **"the project compiles Groovy/Kotlin sources"**.
- **"A plugin ID is in the catalog"** does not mean **"the plugin has been applied"**.

### 1.1. How to Trace the Origin of a Capability

For any expression, ask:

1. Is it an **API already on `Project`/`Settings`/`Task`** or an extension/task registered by a plugin?
2. Which plugin **directly or transitively** creates it?
3. Is that plugin **core bundled** or an external one with a version to resolve?
4. In **which project** was the plugin applied?
5. Is the capability a **task instance**, **task type**, **configuration**, **extension**, or **convention**?
6. Does it take effect during the **configuration phase** or run an action only during the **execution phase**?
7. If the plugin or its version changes, could its name or behavior change?

---

## 2. Gradle Core APIs: Key Objects

| API or Mechanism | Responsibility | Example |
| --- | --- | --- |
| `Project` | Models a single build project and its containers/services | `project.name`, `project.path`, `project.layout` |
| `Settings` | Defines build layout, subprojects, plugin management | `include 'app'`, `pluginManagement {}` |
| `Gradle` | Accesses build runtime/lifecycle services | `gradle.gradleVersion` |
| `Task` | Unit of work, actions, inputs/outputs, dependencies | `doLast`, `dependsOn` |
| `TaskContainer` | Registers/finds/configures project tasks | `tasks.register('hello')` |
| `TaskProvider<T>` | Lazy handle to configure/reference a task | `tasks.named('jar')`, `dependsOn` |
| `Provider<T>` | Lazily computed value with dependency semantics | `providers.gradleProperty('mode')` |
| `Property<T>` | Mutable lazy property with conventions and finalization | `Property<String>` |
| `ProjectLayout` | File/Directory Providers and build paths | `layout.buildDirectory.file('x.txt')` |
| `ConfigurationContainer` | Manages dependency configurations | `configurations.create('myBucket')` |
| `DependencyHandler` | Declares dependencies between modules/artifacts | `dependencies { ... }` |
| `RepositoryHandler` | Declares sources for resolving dependencies | `repositories { mavenCentral() }` |
| `PluginManager` | Applies/checks/reacts when plugins are present | `pluginManager.hasPlugin('java')` |
| `ExtensionContainer` | Holds extension objects created by plugins/projects | `extensions.findByName('java')` |
| `ObjectFactory` | Instantiates Gradle managed objects/`Property` | `objects.property(String)` |
| Gradle build lifecycle | Initialization, configuration, execution | tasks registered then executed |

These APIs provide **build modeling capabilities**. For instance, `tasks.register('hello')` works on a plain project even without the Java plugin. Yet to build Java with conventions like `src/main/java`, `compileJava`, `test`, and `jar`, you need the corresponding plugin.

### 2.1. Root Project Differs from Settings

`settings.gradle` or `settings.gradle.kts` holds `rootProject.name`, `include`, and `pluginManagement`. `build.gradle` or `.kts` configures a **Project** and its tasks. You cannot copy `settings { include(...) }` directly into `build.gradle` like a plugin extension.

`settings.gradle`:

~~~groovy
rootProject.name = 'capability-lab'
include 'library', 'app'
~~~

`build.gradle`:

~~~groovy
tasks.register('coreHello') {
    doLast {
        println 'CORE_TASK_OK'
    }
}
~~~

`include` belongs to `Settings`, whereas `tasks` is `TaskContainer` on `Project`. Both belong to the Gradle core model, but in **different scopes**.

### 2.2. Task Registration Differs from Task Execution

~~~groovy
tasks.register('hello') {
    group = 'learning'
    description = 'Print a message'

    doLast {
        println 'HELLO_FROM_TASK'
    }
}
~~~

- `tasks.register` **registers** a task (usually lazily).
- During the configuration phase, Gradle builds the needed model.
- `doLast` is an action executed when the task is selected into the task graph and runs.
- Only `./gradlew hello` requests that action to run; `./gradlew help` does not execute `hello`.
- A task can be skipped/`UP-TO-DATE` depending on inputs/outputs and build semantics.

**`Task` is a core API; the task name `hello` is registered by the build author.**

### 2.3. `Provider` and `Property` Are Not Just for the Java Plugin

~~~groovy
def mode = providers.gradleProperty('mode')
    .orElse('local')

tasks.register('showMode') {
    def selectedMode = mode
    doLast {
        println "MODE=${selectedMode.get()}"
    }
}
~~~

In a Groovy script, `providers` is a service on Gradle `Project`. This snippet needs no Java plugin. However, with configuration cache enabled, avoid capturing `Project`/script objects inside task actions; a convention plugin with a typed task input is a more solid structure for production. The snippet above solely illustrates the `Provider` concept.

### 2.4. Core Dependency Resolution Does Not Dictate Configuration Names

Gradle knows how to create and resolve `Configuration` objects. However, `implementation`, `api`, and `testImplementation` are not "global built-in constants" of Gradle:
- `java` creates configurations per Java conventions.
- `java-library` adds `api` and separates API vs implementation.
- The Kotlin plugin adds models/configurations per targets.
- The Android plugin designs build types, flavors/variants, and classpaths.

**`Configuration` is the mechanism; the names and semantics of most configurations come from plugins.**

---

## 3. Core Plugins Are Plugins, Not the Whole Core API

"Core plugin" in Gradle docs means a plugin **bundled inside the Gradle distribution**, normally applied by ID without a version in `plugins {}`:

~~~groovy
plugins {
    id 'java-library'
}
~~~

No `version` is needed because the plugin ships with the Gradle Wrapper. That **does not** turn `java-library` into a global API automatically active in every project.

### 3.1. Notable Core Plugins

| Plugin ID | Typical Contributions | Notes |
| --- | --- | --- |
| `base` | `clean`, `assemble`, `check`, `build` lifecycle tasks | Lifecycle conventions created by plugin |
| `java` | Source sets, `JavaCompile`/`Test`/`Jar` tasks, Java dependency configurations | `compileJava`, `test`, `jar`, `java {}` |
| `java-library` | Extends `java` with `api` vs `implementation` | For reusable Java libraries |
| `application` | `run`, `startScripts`, `installDist`, `distZip`, `distTar`, `application {}` | Applies Java/Distribution support |
| `maven-publish` | `publishing {}`, `MavenPublication`, and publish tasks | Not every project publishes |
| `signing` | `signing {}`, sign tasks, and signature artifacts | Does not supply keys automatically |
| `jacoco` | Coverage tasks and report integrations | Coverage verification gates need setup |
| `java-platform` | Platform/constraints/BOM-style publishing | Does not compile Java sources |
| `groovy` | Compiles Groovy, Groovydoc, Groovy configurations | Core plugin, distinct from Groovy DSL scripts |
| `java-gradle-plugin` | Aids authoring/publishing Gradle plugins and descriptors | Used in plugin development |

**Important:** `java`/`java-library` are built-in plugins, yet `implementation` exists only when the corresponding JVM Java model is applied. `maven-publish` is a core plugin, yet `publishing {}` is not a default `Project` method in every project.

### 3.2. `assemble` and `build` Also Come from a Plugin

These lifecycle tasks are introduced by the `base` plugin, commonly applied transitively by JVM/application plugins. A root `Project` **applying no plugins** can still register tasks manually, but must not assume those lifecycle tasks exist there.

### 3.3. `java-library` Differs from `java`

`java-library` applies Java functionality and adds API/implementation separation:
- `api` for dependencies exposed on consumers' compile classpaths.
- `implementation` for internal library dependencies.
- Compilation/test/JAR conventions from the Java model.

Do not confuse Gradle's **core API** (Gradle's set of interfaces) with the **`api` dependency configuration** introduced by the Java Library plugin. The two share a name but are unrelated concepts.

### 3.4. `application` Differs from `java`

`java` provides Java compilation, tests, and JAR packaging. `application` adds the ability to **run the application**, specify `mainClass`, and build distributions with start scripts/dependencies. If a project applies only `java`, `:app:run` and `:app:distZip` do not exist by default; `application` or an equivalent plugin is needed.

---

## 4. External Plugins: Each Ecosystem Adds Its Own Model

External/community plugins are published outside the Gradle distribution, usually requiring both a plugin ID **and a version**, plus an appropriate plugin repository.

### 4.1. Ecosystem Matrix

| Ecosystem | Example Plugin | Typical DSL/Tasks | Not Gradle Core Default |
| --- | --- | --- | --- |
| Kotlin JVM | `org.jetbrains.kotlin.jvm` | `kotlin {}`, `compileKotlin`, `compileTestKotlin`, Kotlin compiler options | Kotlin compilation |
| Kotlin Multiplatform | `org.jetbrains.kotlin.multiplatform` | `kotlin { targets/sourceSets }`, per-target tasks | KMP targets/variants |
| Android application | `com.android.application` | `android {}`, `assembleDebug`, Android variant tasks | Android SDK model |
| Android library | `com.android.library` | Android library variants/AAR packaging | AAR model |
| Spring Boot | `org.springframework.boot` | `bootJar`, `bootRun` when plugin/Java context fits | Spring Boot packaging |
| Shadow | Shadow plugin | `shadowJar`, dependency bundling | Fat/uber-JAR conventions |
| Spotless | `com.diffplug.spotless` | `spotlessApply`, `spotlessCheck` | Formatting policies |
| Protobuf | Protobuf Gradle plugin | Proto source sets/generation/compile wiring | `protoc` integration |
| Other frameworks | Appropriate plugin | Custom extensions/tasks/variants | Framework-specific work |

The tasks in the table are **typical**, not guaranteed to have identical names across every plugin version and setup. Android tasks vary with build variants; the Spring Boot plugin interacts with Java/War/application plugins; the Shadow plugin ID has changed across generations. Always verify documentation and the **actual plugin version**.

### 4.2. Kotlin JVM Is an External Plugin

Example Kotlin JVM build script fragment:

~~~groovy
plugins {
    id 'org.jetbrains.kotlin.jvm' version '2.4.21'
}
~~~

The JetBrains Kotlin plugin is resolved via plugin repositories and compatibility rules. When applied, it supplies Kotlin compilation tasks and its own DSL/model. **Gradle can use Kotlin DSL to write `build.gradle.kts` without applying the Kotlin JVM plugin**; Kotlin DSL is the build script language, whereas KGP is the compiler/build integration for `.kt` sources in the project.

### 4.3. Android Gradle Plugin (AGP)

Example fragment in an Android app project (not this Java 17 lab):

~~~groovy
plugins {
    id 'com.android.application' version '9.3.1'
}

android {
    namespace 'org.example.demo'
    compileSdk 36

    defaultConfig {
        applicationId 'org.example.demo'
        minSdk 23
        targetSdk 36
    }
}
~~~

This is **DSL illustration**, requiring the right Android SDK, AGP/Gradle/JDK compatibility, and plugin resolution repositories (typically Google Maven). It cannot run with just a JDK and Gradle Wrapper if the Android SDK is absent. **`android {}` is contributed by AGP**, not a built-in Gradle `Project` extension. Android build variants and the task graph also come from AGP's model, not global Gradle task names.

### 4.4. Spring Boot

The Spring Boot plugin can contribute `bootJar`, `bootRun`, executable archive configurations, and build image integrations depending on version and co-applied plugins. A Java project **applying only `java`** does not automatically get `bootJar`; having a `spring-boot-starter` **dependency** is also not the same as **applying the Spring Boot Gradle plugin**.

### 4.5. A Dependency Is Not a Plugin

Compare:

~~~groovy
plugins {
    id 'java-library'
}

dependencies {
    implementation 'org.example:utility:1.0.0'
}
~~~

The `plugins` line **executes plugin code that configures the build**. The `implementation` line **adds a library artifact to the classpath/runtime graph** through the configuration created by the Java plugin. Adding a Maven dependency to `implementation` never applies a Gradle plugin, unless another plugin explicitly inspects that configuration.

### 4.6. Do Not Copy DSL from Another Project Without Copying Its Plugin

An `android { compileSdk 36 }` block only makes sense in a project with an Android plugin. `kotlin { jvmToolchain(17) }` requires an appropriate Kotlin plugin. `publishing {}` requires `maven-publish`; `application {}` requires `application`. Before using any DSL block, identify the **plugin ID, version, scope, and source repository**.

---

## 5. How Are Plugins Applied?

### 5.1. Project Plugins in `plugins {}`

Groovy DSL:

~~~groovy
plugins {
    id 'java'
}
~~~

Kotlin DSL:

~~~kotlin
plugins {
    java
}
~~~

Core plugin IDs are bundled in the Gradle distribution. External plugins normally declare a version:

~~~groovy
plugins {
    id 'org.jetbrains.kotlin.jvm' version '2.4.21'
}
~~~

Do not pick a version just from an old blog post; consult the compatibility matrix for your actual Gradle Wrapper/JDK/plugin versions.

### 5.2. `pluginManagement` Differs from `repositories`

`pluginManagement { repositories { ... } }` in **`settings.gradle`** defines where to look up **plugin markers/artifacts** for the `plugins` DSL; `repositories { ... }` in a `Project` defines where to resolve **project dependencies**.

Example settings fragment:

~~~groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
        google()
    }
}
~~~

Android may need Google Maven; enterprises may use approved internal mirrors. Do not assume adding `mavenCentral()` to project dependencies guarantees plugin resolution works.

### 5.3. `apply false` Resolves/Declares Without Applying the Plugin to the Project

In a multi-project root build:

~~~groovy
plugins {
    id 'org.jetbrains.kotlin.jvm' version '2.4.21' apply false
}
~~~

This brings the plugin into the resolution mechanism/classpath without **applying** it to the root project. Root does not gain `compileKotlin`. Subprojects apply:

~~~groovy
plugins {
    id 'org.jetbrains.kotlin.jvm'
}
~~~

This style depends on your Gradle/plugin management setup and is unnecessary for the core Java plugin lab. In particular, with `alias(libs.plugins.example) apply false`, the catalog alias **does not automatically apply the plugin**.

### 5.4. Plugin Application Scope Is Per-Project

~~~text
rootProject
  |
  +-- :library (java-library)
  |
  +-- :app (application)
~~~

`:library` and `:app` have different sets of plugins. Root knowing about `:app` does not give root `application {}` or `run`. A plugin applied to `:app` is not automatically applied to `:library`.

### 5.5. Plugins Can Apply Other Plugins

`application` applies Java/Distribution functionality; `java-library` applies the Java model. Thus:

- One plugin can be the **indirect creator** of a task.
- `plugins.hasPlugin('java')` can be `true` even if the build script only says `id 'application'`.
- Do not infer the entire plugin graph by reading only a single line in `plugins {}`.

### 5.6. Plugin Order and Callbacks

When a convention plugin needs to configure Java only if the Java plugin is present, use:

~~~groovy
pluginManager.withPlugin('java') {
    tasks.named('compileJava') {
        // Configure the Java task once the plugin is present.
    }
}
~~~

This is a **configuration fragment** inside project build logic/convention plugins; never put `withPlugin` inside a task action. Callbacks prevent accessing tasks/extensions too early, though you should verify behavior for your plugin/Gradle version and avoid using `afterEvaluate` as a catch-all hammer.

---

## 6. Task Types and Task Instances Differ

### 6.1. Task Type Is the Class; Task Name Is the Instance

Gradle has a `Task` API and many task types. A plugin might use `JavaCompile` as the type for task `compileJava`, `Test` for task `test`, and `Jar` for `jar`. **Having a supported class type** does not mean **a task instance with that name is registered**.

For instance, `tasks.register('customArchive', Zip)` registers a `Zip` task using Gradle's task class/API:

~~~groovy
tasks.register('customArchive', Zip) {
    destinationDirectory = layout.buildDirectory.dir('archives')
    archiveFileName = 'custom.zip'
    from('public-files')
}
~~~

**Fragment only**: `public-files` must exist if you want content in the archive. This task is registered by you, not `distZip` from the Application plugin. Both tasks use Zip technology, yet their origins differ.

### 6.2. `tasks.named` Succeeds Only When the Task Is Already Registered

~~~groovy
tasks.named('compileJava') {
    // Valid only when a plugin creates compileJava in this project.
}
~~~

If no Java-related plugin has been applied, this fails immediately during configuration with an unknown task error. Apply the plugin first or use a plugin callback to configure the task when it appears.

### 6.3. `tasks.register` and `tasks.named` Enable Configuration Avoidance

~~~groovy
def reportTask = tasks.register('makeReport') {
    doLast {
        println 'REPORT_TASK_OK'
    }
}

tasks.register('verifyReport') {
    dependsOn reportTask
    doLast {
        println 'VERIFY_REPORT_OK'
    }
}
~~~

`TaskProvider` lets you wire dependencies without calling `get()` eagerly. In production, prefer declaring inputs/outputs via typed task properties so Gradle incremental builds/caching work properly. The snippet above only illustrates the relationship.

### 6.4. Avoid `tasks.all` and Eager Realization

A plugin eagerly configuring thousands of tasks can slow down even `help`. Prefer `tasks.register`, `tasks.named`, and `tasks.withType(...).configureEach` over eager patterns whenever possible. Lazy configuration is a Gradle core mechanism; plugins directly affect how much configuration work is performed.

---

## 7. Configuration, Extension, and Convention: Three Easily Confused Concepts

### 7.1. Configuration

A `Configuration` organizes dependencies/variants; for example, the Java Library plugin creates `api`, `implementation`, `compileClasspath`, and `runtimeClasspath` in declarable/resolvable/consumable roles. Never try resolving every configuration alike; many exist strictly as dependency declaration buckets or consumable publications.

### 7.2. Extension

Plugins can register an object in `ExtensionContainer`. For example:
- Java plugin registers the Java model for `java {}`.
- Application plugin registers the application model for `application {}`.
- Maven Publish plugin registers the publishing model for `publishing {}`.
- Android Gradle Plugin registers the Android model for `android {}`.
- Kotlin Gradle Plugin registers the Kotlin model for `kotlin {}`.

Do not think `java {}` is a built-in function on Gradle's base `Project`. That DSL block is exposed via Groovy/Kotlin script accessors for the **extension provided by the plugin**.

### 7.3. Convention

A convention is a plugin's **default value or pattern**, not an immutable law of the engine:
- The Java plugin defaults to `src/main/java` and `src/test/java`.
- The `jar` task follows Java plugin conventions.
- The Application plugin creates start scripts and distributions.
- The Android plugin defines a variant graph from build types/flavors.
- The Kotlin plugin defines conventions for Kotlin source sets/compilations.

You can override conventions when APIs permit, while preserving task inputs/outputs, dependency graphs, and configuration-cache compatibility.

### 7.4. `implementation` Is Not an Extension

In:

~~~groovy
dependencies {
    implementation project(':library')
}
~~~

`implementation` is a **dependency configuration name** created by the Java model, not a method every `Project` has. Groovy DSL makes it look like a method call, while Kotlin DSL generates type-safe accessors from the plugin model. Consult the relevant configuration docs rather than guessing from similar syntax.

---

## 8. Java 17 Lab: Same Engine, Two Plugin Sets

The lab has a root `Project` registering a task via the core Task API, subproject `:library` using the core **java-library plugin**, and subproject `:app` using the core **application plugin**. No Kotlin/Android SDK, Maven dependencies, or third-party plugins are needed.

### 8.1. Project Structure

~~~text
gradle-capability-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/
│   └── wrapper/
│       ├── gradle-wrapper.jar
│       └── gradle-wrapper.properties
├── library/
│   ├── build.gradle
│   └── src/main/java/lab/library/Message.java
└── app/
    ├── build.gradle
    └── src/main/java/lab/app/Main.java
~~~

The Gradle Wrapper must be generated from a trusted Gradle distribution or copied from a committed project of the right version. Never hand-craft `gradle-wrapper.jar`. **JDK 17** and a Java 17-compatible Gradle Wrapper are required.

### 8.2. `settings.gradle`

~~~groovy
rootProject.name = 'gradle-capability-lab'
include 'library', 'app'
~~~

The Settings API defines the root and two subprojects. It **does not** apply the Java plugin to the entire build.

### 8.3. Root `build.gradle` — Using Only the Core Task API

~~~groovy
tasks.register('coreHello') {
    group = 'learning'
    description = 'Task registered by Gradle core Task API'

    doLast {
        println 'CORE_TASK_OK'
    }
}
~~~

**There is no `plugins` block** in root. Registering a task still works because `TaskContainer` is part of the core `Project` API. Do not assume root automatically has Java's `compileJava` or Application's `distZip`.

### 8.4. `library/build.gradle`

~~~groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
    options.encoding = 'UTF-8'
}
~~~

`java {}` and `JavaCompile` configuration are valid because `java-library` applies the Java plugin. `java-library` adds `api`/`implementation` configuration semantics for Java library consumers.

### 8.5. `library/src/main/java/lab/library/Message.java`

~~~java
package lab.library;

public final class Message {
    private Message() {
    }

    public static String text() {
        return "LIBRARY_READY";
    }
}
~~~

Java 17 class needing no external libraries. `:library`'s `compileJava` is created by the plugin, not written manually in `build.gradle`.

### 8.6. `app/build.gradle`

~~~groovy
plugins {
    id 'application'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
    options.encoding = 'UTF-8'
}

dependencies {
    implementation project(':library')
}

application {
    mainClass = 'lab.app.Main'
}
~~~

- The `application` plugin contributes `run`, `startScripts`, `distZip`, and `application {}`.
- This plugin applies the Java model transitively, giving you `java {}` and `implementation`.
- `implementation project(':library')` uses Gradle's project dependency mechanism with the configuration registered by the Java plugin model.
- You do not need a manual shell task to build `:library` before `:app`; Gradle infers task dependencies from the `Project` dependency.

### 8.7. `app/src/main/java/lab/app/Main.java`

~~~java
package lab.app;

import lab.library.Message;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(
                "PLUGIN_APP_OK: " + Message.text()
        );
    }
}
~~~

### 8.8. Running the Root Task

Linux/macOS:

~~~bash
./gradlew :coreHello
~~~

Windows PowerShell:

~~~powershell
.\gradlew.bat :coreHello
~~~

**Exact stdout line printed by the task:**

~~~text
CORE_TASK_OK
~~~

Gradle also prints task logs and `BUILD SUCCESSFUL`. This task is registered directly via the core Task API without needing Java or Application plugins at root.

### 8.9. Running the Application Plugin Task

Linux/macOS:

~~~bash
./gradlew :app:run
~~~

PowerShell:

~~~powershell
.\gradlew.bat :app:run
~~~

**Exact stdout line printed by Java `main`:**

~~~text
PLUGIN_APP_OK: LIBRARY_READY
~~~

This proves `:app:run` is supplied by the `application` plugin and `:library` is built through the project dependency graph.

### 8.10. Building Both Modules

~~~bash
./gradlew :library:jar :app:distZip
~~~

`:library:jar` comes from the Java plugin model applied by `java-library`; `:app:distZip` is contributed by the application/distribution model. Gradle produces the JAR and distribution archive per plugin conventions.

Typical outputs:

~~~text
library/build/libs/library.jar
app/build/distributions/app.zip
~~~

Actual archive names can include a project version depending on config; because the lab omits an explicit `version`, filename conventions may vary across Gradle versions. Never hardcode artifact names in production when provenance/versioning is needed.

### 8.11. Comparing Task Lists

~~~bash
./gradlew :tasks --all
./gradlew :library:tasks --all
./gradlew :app:tasks --all
~~~

Observations:
- Root has `coreHello`, not `:app:run` as a root task.
- `:library` has `compileJava`, `jar`, `test`, and related Java lifecycle tasks.
- `:app` has `run`, `startScripts`, and `distZip` in addition to Java tasks.
- Root `:tasks --all` may show subproject tasks depending on CLI/view; use **fully qualified task paths** to avoid misattributing task origin.

**Important:** When a Java project has no test sources/framework, the `test` task can report `NO-SOURCE` or execute zero tests. Having a `test` task does not prove unit tests actually ran and passed.

### 8.12. Testing a Task Outside Its Scope

~~~bash
./gradlew :library:distZip
~~~

With the exact lab above, `java-library` does not create `distZip`, so this command is expected to **fail because the task does not exist**. This is an intentional negative test: Gradle's core API knows the `Zip` type, while `distZip` is a task instance created by the distribution plugin model.

Do not put this command in normal CI success paths. If Gradle suggests another task, check the specific task path rather than assuming `distZip` is a global feature.

### 8.13. Running Java Standalone Without Gradle

Linux/macOS:

~~~bash
mkdir -p out/lib out/app

javac --release 17 -encoding UTF-8 \
    -d out/lib \
    library/src/main/java/lab/library/Message.java

javac --release 17 -encoding UTF-8 \
    -cp out/lib \
    -d out/app \
    app/src/main/java/lab/app/Main.java

java -cp out/app:out/lib lab.app.Main
~~~

Exact stdout:

~~~text
PLUGIN_APP_OK: LIBRARY_READY
~~~

Windows PowerShell:

~~~powershell
New-Item -ItemType Directory -Force out\lib,out\app | Out-Null

javac --release 17 -encoding UTF-8 -d out\lib library\src\main\java\lab\library\Message.java

javac --release 17 -encoding UTF-8 -cp out\lib -d out\app app\src\main\java\lab\app\Main.java

java -cp "out\app;out\lib" lab.app.Main
~~~

Using `javac` proves the Java program works independently. It **does not recreate Gradle's source sets, tasks, or model**, nor does it replace CI Gradle tests.

---

## 9. Extending the Lab: Custom Plugin in `buildSrc`

A Gradle plugin can be **authored by your team** while still relying on core APIs. To prove plugins genuinely **contribute tasks**, add an optional `buildSrc` plugin. This is an **extension step after Lab 8 already runs**, unnecessary for the Java app itself to work.

### 9.1. Additional Directory Tree

~~~text
gradle-capability-lab/
└── buildSrc/
    ├── build.gradle
    └── src/main/java/lab/build/GreetingPlugin.java
~~~

`buildSrc` is an auxiliary build processed by Gradle to put build logic onto the main build's classpath. It has its own `build.gradle`; applying `java-gradle-plugin` uses a **core Gradle plugin dedicated to plugin authoring**.

### 9.2. `buildSrc/build.gradle`

~~~groovy
plugins {
    id 'java-gradle-plugin'
}

gradlePlugin {
    plugins {
        greeting {
            id = 'lab.greeting'
            implementationClass = 'lab.build.GreetingPlugin'
        }
    }
}
~~~

`gradlePlugin {}` is not a global Gradle DSL. It exists because of **`java-gradle-plugin`**. This block defines the **plugin ID** and **implementation class** being packaged.

### 9.3. `buildSrc/src/main/java/lab/build/GreetingPlugin.java`

~~~java
package lab.build;

import org.gradle.api.Plugin;
import org.gradle.api.Project;

public final class GreetingPlugin
        implements Plugin<Project> {

    @Override
    public void apply(Project project) {
        project.getTasks().register(
                "pluginGreeting",
                task -> {
                    task.setGroup("learning");
                    task.setDescription(
                            "Task contributed by the custom plugin"
                    );
                    task.doLast(ignored ->
                            System.out.println("CUSTOM_PLUGIN_OK")
                    );
                }
        );
    }
}
~~~

The code uses the **Gradle `Plugin<Project>` API** and `project.getTasks().register`, needing no Kotlin/Android/Spring internals. `@Override apply` runs when the plugin is applied to a `Project`; the task action prints only when the task executes.

### 9.4. Updating Root `build.gradle` to Apply the Custom Plugin

Once `buildSrc` files are created, use the following **complete** root `build.gradle` (replacing the root file in Section 8.3):

~~~groovy
plugins {
    id 'lab.greeting'
}

tasks.register('coreHello') {
    group = 'learning'
    description = 'Task manually registered with Gradle core API'

    doLast {
        println 'CORE_TASK_OK'
    }
}
~~~

These two tasks have **different origins**:
- `coreHello`: registered directly by root `build.gradle` via the core API.
- `pluginGreeting`: registered by the `lab.greeting` plugin inside `apply(Project)`.

### 9.5. Verification Run

~~~bash
./gradlew :coreHello :pluginGreeting
~~~

Two lines printed by the actions (Gradle also prints task logs):

~~~text
CORE_TASK_OK
CUSTOM_PLUGIN_OK
~~~

**If you remove `id 'lab.greeting'` from the `plugins` block**, the project loses `:pluginGreeting` even though `GreetingPlugin` still exists in `buildSrc`. That proves a plugin implementation **being on the build classpath** does not mean the plugin **has been applied**.

### 9.6. Why `buildSrc` Is Not the Only Place to Author Plugins

You can use:
- `buildSrc` for local build logic.
- An included build `build-logic` via `pluginManagement.includeBuild(...)` for convention plugins.
- Binary plugins published to a plugin repository.
- Precompiled script plugins (`.gradle(.kts)`) for conventions.

All use the same Gradle plugin model while differing in source resolution, compilation, isolation, and reuse. In large monorepos, convention plugins in a dedicated included build typically manage build logic more cleanly.

---

## 10. Plugins Do More Than Register Tasks: Extensions and Configurations

A plugin can:
- Register tasks.
- Create an `Extension` exposing DSL blocks.
- Create dependency `Configuration`s.
- Apply other plugins.
- Add conventions for file paths, compiler options, and source sets.
- Register artifact variants/attributes.
- Wire task dependencies, inputs, and outputs.
- Add services, artifact transforms, and build lifecycle listeners.

### 10.1. Custom Extension Example in Java Plugin Code (Fragment)

~~~java
import org.gradle.api.Plugin;
import org.gradle.api.Project;

public final class ExampleExtensionPlugin
        implements Plugin<Project> {

    @Override
    public void apply(Project project) {
        project.getExtensions().add(
                "exampleInfo",
                new ExampleInfo("hello")
        );
    }

    public static final class ExampleInfo {
        private final String message;

        public ExampleInfo(String message) {
            this.message = message;
        }

        public String getMessage() {
            return message;
        }
    }
}
~~~

This is an **illustrative code fragment**, lacking a plugin ID/descriptor and therefore not standalone. It demonstrates that `ExtensionContainer` is a core API, whereas the `exampleInfo` object is added to the `Project` by the plugin; before applying it, there is no `exampleInfo` DSL.

In production, use Gradle managed objects, `Property<T>`, and `ObjectFactory` to support lazy conventions and the configuration cache properly.

### 10.2. Plugin Conventions Differ from Public APIs

For instance, the Java plugin defaults to code in `src/main/java`; yet `SourceSet` is a domain model introduced by the JVM plugin. The Gradle engine does not require every project to have `src/main/java`; Android/Kotlin/native plugins use different layouts.

### 10.3. The Task Graph Is Built from Declarations

When `:app` depends on `:library`, producer tasks like `compileJava`/`classes`/`jar` are connected automatically via variant/project dependencies. You never need shell scripts like `cd library && gradle jar` then `cd app && gradle compileJava`. Gradle's core graph execution combined with the plugin model produces the right build behavior.

---

## 11. Source, Plugin ID, Plugin Version, and Repository Are Four Different Things

### 11.1. Plugin ID

`java-library` is a core plugin ID. `org.jetbrains.kotlin.jvm` is an external plugin ID. `lab.greeting` is a local custom ID in the lab. They are not Maven dependency coordinates.

### 11.2. Plugin Version

Core plugins are versioned with the Gradle distribution and need no `version '...'` in the `plugins` DSL. External plugins typically require a version via the `plugins` block, `settings` `pluginManagement`, a version catalog, or a plugin resolution strategy.

### 11.3. Plugin Repository

Gradle Plugin Portal, Google Maven, Maven Central, or an internal mirror can resolve plugin markers/artifacts. `repositories` in a `Project` serve project libraries and do not automatically cover plugin resolution.

### 11.4. Dependency Coordinates

`org.example:utility:1.0.0` in `implementation` is a library dependency coordinate. It does not apply a Gradle plugin. Plugin marker resolution and project dependency resolution are two separate graphs that can use different repositories.

### 11.5. Version Catalog Aliases Do Not Apply Plugins Automatically

TOML plugin alias:

~~~toml
[plugins]
kotlin-jvm = { id = "org.jetbrains.kotlin.jvm", version = "2.4.21" }
~~~

This is **metadata**. Only when used inside a `Project` `plugins` block:

~~~kotlin
plugins {
    alias(libs.plugins.kotlin.jvm)
}
~~~

is the plugin applied. Furthermore, `apply false` still does not apply it to the current project.

**TOML does not automatically add `compileKotlin`, create source sets, or generate the `kotlin {}` extension.**

---

## 12. Troubleshooting: Reading Errors at the Right Layer

### 12.1. "Could not find method `implementation()`"

Possibilities:
- Project has not applied a Java/Kotlin/Android plugin defining `implementation`.
- `implementation` was placed outside `dependencies {}`.
- Wrong project scope (root vs subproject).
- Groovy/Kotlin DSL syntax error or different dependency configuration name for the plugin.

Check `plugins {}`, task/dependency configurations, and project path rather than adding random Maven repositories.

### 12.2. "Could not find method `android()`"

`android {}` is an extension contributed by the Android Gradle Plugin. Check:
- Is `com.android.application` or `com.android.library` applied?
- AGP version and Gradle/JDK/SDK compatibility?
- Do plugin repositories include Google Maven?
- Are you editing the Android module rather than the root Java project?

Never assume Gradle core includes `android {}`.

### 12.3. "Unresolved reference: `kotlin`" in Kotlin DSL

The Kotlin DSL script language and the Kotlin source plugin are separate. You may not have applied KGP, may be in the wrong project scope, or the type-safe DSL accessor was not generated. Check plugin ID, version, source repositories, and DSL APIs for your KGP version.

### 12.4. "Task `bootJar` not found"

The Spring Boot plugin / Java plugin interplay is not configured; `bootJar` is not a core Java plugin task. Check plugin ID, version, task-creation conditions, task path, and docs.

### 12.5. "Task `assembleDebug` not found"

`assembleDebug` is a typical Android variant task, not a generic Gradle task. Check the Android module, build types/flavors, AGP version, Android SDK, and exact variant. Java-only projects do not have this task.

### 12.6. "Task `shadowJar` not found"

The Shadow plugin may not be applied, its ID/version may have changed, the project scope may be wrong, or the plugin may be incompatible. Never manually create a task named `shadowJar` hoping for shaded-JAR logic; use the real plugin or a proper custom archive implementation.

### 12.7. "Plugin not found" Differs from "Task not found"

- **Plugin not found**: fails during plugin resolution/application; check plugin ID/version/repositories, network, marker artifacts.
- **Task not found**: plugin may have resolved yet was not applied to the target `Project`, or the version/feature does not create that task.
- **Extension not found**: DSL block does not exist yet, wrong scope/timing, or plugin not applied.
- **No matching variant**: mismatch in variant attributes/capabilities/toolchain/configurations, not merely a missing repository URL.

---

## 13. How to Discover What Capabilities a Build Actually Has

Run in the right project root:

~~~bash
./gradlew projects
./gradlew :tasks
./gradlew :tasks --all
./gradlew :library:tasks --all
./gradlew :app:tasks --all
./gradlew :app:dependencies
./gradlew :app:properties
~~~

Meaning:
- `projects` shows the build structure.
- `tasks --all` lists registered/available tasks in view.
- `dependencies` displays the dependency graph/configurations.
- `properties` displays project properties (be careful if environment variables contain secrets).
- `help` checks basic build configuration.
- `--dry-run` checks task selection and dependency ordering without executing task actions.

**Security note:** Do not run `properties`/`--debug` and share logs publicly when the build holds real credentials; Gradle diagnostics can expose sensitive info depending on plugins.

### 13.1. Fully Qualified Task Paths

Use `:app:run`, `:library:jar`, `:coreHello` instead of short task names in multi-module monorepos. Bare `./gradlew test` can match tasks across multiple projects via Gradle task name selection; do not assume all matched tasks come from the same plugin.

### 13.2. Reading Task Type, Group, and Description

`tasks --all` usually displays group/description, yet does not always show which plugin ID "created the task". To trace origin, cross-check applied plugin IDs, Gradle docs, and plugin source code, or use a reviewed internal build diagnostic task.

### 13.3. Do Not Validate by Simple Task Count

A plugin might register tasks only when a matching extension/configuration/variant exists. Another plugin might register dozens of tasks on a large module. **Task count** does not directly measure build correctness, performance, or plugin compatibility.

---

## 14. Multi-Project Builds and Convention Plugins

### 14.1. Where to Apply Plugins?

A team with 100 JVM modules can use a **convention plugin** to standardize Java toolchain/test configs rather than repeating 100 `java {}` blocks. A convention plugin can apply the Java plugin and lazily configure tasks.

Example Groovy precompiled script convention plugin fragment:

~~~groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}
~~~

Placed in an appropriate convention build, this plugin encapsulates shared conventions. This is a **fragment** and will not run standalone in the lab without a plugin build setup.

### 14.2. Why Avoid Blanket `allprojects` Configuration?

Eager cross-project configuration increases configuration overhead, reduces project isolation, and can interfere with configuration cache / isolated projects. Prefer per-project plugins/conventions and lazy `tasks.register`/`configureEach`.

### 14.3. `withPlugin` for Application-Order Compatibility

A company plugin can add Java options only when a project applies the Java plugin:

~~~groovy
pluginManager.withPlugin('java') {
    tasks.withType(JavaCompile).configureEach {
        options.encoding = 'UTF-8'
    }
}
~~~

Inside a Java binary plugin implementation, use `project.getPluginManager().withPlugin("java", applied -> { ... })` alongside appropriate Gradle APIs. Avoid reaching for `afterEvaluate` for everything.

### 14.4. Plugin IDs Do Not Mean "System-Wide Features"

A convention plugin affects only the `Project`s where it is applied. Applying a convention plugin at root does not automatically push it to subprojects unless explicit build logic or plugin management does so. Always check **the scope** of every plugin and task path.

---

## 15. Build Lifecycle: When Does Plugin Code Run?

Gradle has three conceptual phases:

1. **Initialization:** evaluates settings, determines build/project structure and plugin management.
2. **Configuration:** evaluates build scripts, applies plugins, registers/configures tasks, extensions, and conventions.
3. **Execution:** runs actions of tasks in the selected task graph.

When applying a plugin:

~~~groovy
plugins {
    id 'application'
}
~~~

Gradle resolves/loads the plugin and executes its configuration logic at the appropriate point, typically during the **configuration phase** for a `Project` plugin. However, **the `run` task does not execute simply because the plugin was applied**. It is only registered; `./gradlew :app:run` executes its action.

### 15.1. Performance: Applying Plugins Also Has a Cost

A plugin can register hundreds of tasks lazily, resolve dependencies eagerly, or perform I/O during `apply`. That affects every invocation, including `help`. Gradle core provides configuration avoidance, Providers, and Configuration Cache; plugins determine how well a build takes advantage of them.

### 15.2. Configuration Cache Compatibility

Custom plugins must avoid capturing `Project`/`Gradle` instances inside serialized task actions under Configuration Cache, declare inputs/outputs cleanly, and use the Provider API and Services properly. A plugin whose tasks run correctly yet breaks Configuration Cache still needs improvement if the team enables caching.

### 15.3. Task API and TestKit

The core `java-gradle-plugin` plugin assists with plugin development and testing. **Gradle TestKit** lets you test plugins against a real build fixture using `GradleRunner` rather than only unit-testing `apply`. Production plugins should test:
- Does applying the plugin register the expected tasks/extensions?
- Does running the task produce exact expected outputs?
- Does missing configuration yield clear diagnostics?
- Compatibility across Gradle Wrapper/JDK/plugin versions?
- Configuration Cache and incremental outputs?
- Are build failures propagated properly?

---

## 16. Comparing Three Ways to Implement the Same Capability

### 16.1. Script Registers a Task Directly with the Gradle API

~~~groovy
tasks.register('generateReport') {
    doLast {
        println 'REPORT_OK'
    }
}
~~~

This is project-local logic requiring no domain-specific plugin. Best for simple, one-off tasks.

### 16.2. Core Plugin Provides the Domain Tasks

~~~groovy
plugins {
    id 'java-library'
}
~~~

The plugin registers `compileJava`, `jar`, `test`, configurations, and `sourceSet` conventions. You do not manually script compiler invocations or task dependency graphs.

### 16.3. Custom/External Plugin Provides the Domain Tasks

~~~groovy
plugins {
    id 'lab.greeting'
}
~~~

With the `buildSrc` plugin defined in Section 9, this ID contributes `pluginGreeting`. The plugin can be reused and versioned without copy-pasting Java plugin implementations into every `build.gradle`.

### 16.4. Which One to Choose?

| Need | Choice |
| --- | --- |
| Small project-specific task | Direct `tasks.register` |
| Java library | Core `java-library` plugin |
| Java CLI application | Core `application` plugin |
| Maven publication | Core `maven-publish` plugin |
| Kotlin JVM compilation | Kotlin Gradle Plugin |
| Android variants/APK/AAB | Android Gradle Plugin |
| Spring Boot executable archive | Spring Boot Gradle Plugin |
| Shared multi-module conventions | Convention plugin |
| Reusable organizational build integration | Binary plugin |

Do not reinvent a major domain plugin using a pile of `Exec` tasks when a reputable plugin already models inputs/outputs, variants, and caching cleanly. Equally, do not apply an external plugin just to print one line; weigh scope, maintenance, and trust.

---

## 17. Plugin Security and Compatibility

### 17.1. Plugins Are Executable Build Code

External plugins can access the filesystem, network, and CI secrets with the build process's privileges. Ensure you:
- Trust the plugin source.
- Pin versions/checksums and plugin repositories.
- Review permissions and trust boundaries.
- Never grant production signing keys to untrusted PR build logic.
- Use dependency verification and appropriate repository policies.
- Test plugin upgrades before releasing.

### 17.2. Gradle Plugin ABI/API Compatibility

A plugin built for a different Gradle version may call deprecated/removed APIs. Compatibility requires checking:
- Gradle Wrapper version.
- JDK running Gradle.
- Java toolchains.
- Kotlin Gradle Plugin version.
- Android Gradle Plugin version and Android SDK.
- Spring Boot plugin version.
- Included build / convention plugin APIs.

**"No such method" does not always mean a missing plugin**: APIs may have changed between versions or the DSL may be in the wrong scope.

### 17.3. Upgrading Layer by Layer

When changing Gradle or plugin versions:
1. Capture a baseline of tasks/plugins.
2. Pin the Wrapper distribution and checksum.
3. Check compatibility matrices.
4. Bump one variable in a controlled way.
5. Run tests, packaging, and reports.
6. Check for changed task names or extension models.
7. Measure configuration and task performance.
8. Review deprecations, warnings, and Configuration Cache behavior.

---

## 18. Common Traps

| Misconception | Corrected Understanding |
| --- | --- |
| Gradle has a Task API so `compileJava` exists everywhere | The Java plugin registers `compileJava` on projects that apply it |
| `java-library` is a Gradle core API | It is a core **plugin**, distinct from core APIs |
| Kotlin DSL means compiling Kotlin code | Build script DSL language differs from the Kotlin JVM plugin |
| `implementation` is a global method | Configuration created by JVM/Android plugins |
| `api` dependency configuration = Gradle API | Two completely different meanings |
| `android {}` is a Gradle built-in | Created by AGP |
| `assembleDebug` is a Gradle core task | Android variant task |
| Having a Spring dependency gives you `bootJar` | The Boot plugin must be applied/configured |
| `maven-publish` is external because it publishes to Maven | It is a bundled core plugin, yet must be applied |
| Having a plugin artifact on classpath means tasks exist | The plugin must be applied to the target `Project` |
| `apply false` means the plugin is active | Not applied to the current project |
| `alias(libs.plugins.foo)` in TOML applies it automatically | Must be invoked via `alias` inside a `plugins` block |
| `repositories` always handles plugin resolution | `settings` `pluginManagement.repositories` is separate |
| Root `Project` has `run` because `:app` has `run` | Task scope is per `Project` |
| `tasks.register` runs the action immediately | Registration happens in configuration; actions run in execution |
| `tasks.named('x')` creates task `x` | It looks up an already-registered task |
| Every version of KGP/AGP/Spring emits identical task names | Tasks vary by plugin/version/variants |
| A plugin creating many tasks must make builds slow | Lazy registration; measure phase/timeline first |
| Having a `test` task proves tests executed | Could be `NO-SOURCE`, `UP-TO-DATE`, or lack tests |
| Plugin version catalog decides selected dependency version | Plugin and dependency graphs have separate semantics |
| `compileJava` is a manual Java CLI command Gradle runs blindly | It is a task/plugin model with inputs/classpath/toolchain |
| Project knows `Zip` type so `distZip` exists by default | The type can exist while the `distZip` instance is registered by a plugin |

---

## 19. Exercises with Answers

### Exercise 1. What category does `tasks.register('hello')` belong to?

**Answer:** Uses the core `TaskContainer` API; the `hello` task is registered by the build author, not the Java plugin.

### Exercise 2. Is `java { toolchain { ... } }` a global Gradle method?

**Answer:** No. The `java` extension is created by Java-related plugins.

### Exercise 3. Are Gradle core APIs and Gradle core plugins the same?

**Answer:** No. APIs are the engine/interfaces; core plugins are bundled plugins that must still be applied to the right project.

### Exercise 4. Does `plugins { id 'java-library' }` require a `version`?

**Answer:** No; core plugins ship with the Gradle distribution and match the Wrapper version.

### Exercise 5. Does `implementation` exist before applying the Java plugin?

**Answer:** Never assume so. That configuration is created by the appropriate domain plugin.

### Exercise 6. Does the `api` dependency configuration mean Gradle API?

**Answer:** No. `api` is a configuration provided by the Java Library plugin.

### Exercise 7. Does `build.gradle.kts` automatically create `compileKotlin`?

**Answer:** No. Kotlin DSL is the script language; `compileKotlin` comes from the Kotlin Gradle Plugin.

### Exercise 8. Where does `android {}` come from?

**Answer:** The Android Gradle Plugin.

### Exercise 9. Is `assembleDebug` a built-in task on Java projects?

**Answer:** No. It belongs to the Android variant/task model when AGP configures matching variants.

### Exercise 10. Which plugin creates `bootJar`?

**Answer:** The Spring Boot Gradle Plugin together with compatible Java integration.

### Exercise 11. Where does `distZip` in the lab come from?

**Answer:** The `application` plugin, via the distribution model applied to `:app`.

### Exercise 12. Why does `:library:distZip` fail?

**Answer:** `java-library` does not create that distribution task. Having the `Zip` task type available does not mean a `distZip` instance exists.

### Exercise 13. Does root `coreHello` need the Java plugin?

**Answer:** No. Root registers it using core APIs.

### Exercise 14. What does `:app:run` print?

**Answer:** The Java output line `PLUGIN_APP_OK: LIBRARY_READY`.

### Exercise 15. What does `:coreHello` print?

**Answer:** `CORE_TASK_OK`.

### Exercise 16. After applying the custom lab plugin, which task exists?

**Answer:** `:pluginGreeting`, printing `CUSTOM_PLUGIN_OK`.

### Exercise 17. If you remove `id 'lab.greeting'` while keeping the `buildSrc` JAR, does the task remain?

**Answer:** No; plugin code being on the classpath does not apply the plugin.

### Exercise 18. Are a plugin ID and a Maven dependency coordinate the same?

**Answer:** No. A plugin ID is for plugin resolution/application; a library coordinate is for the dependency graph.

### Exercise 19. What is `pluginManagement.repositories` for?

**Answer:** Specifies where to resolve plugin markers/artifacts for the `plugins` DSL.

### Exercise 20. Does `repositories { mavenCentral() }` in a `Project` always resolve plugins?

**Answer:** No. It primarily serves project dependencies; plugin resolution uses `settings` `pluginManagement`.

### Exercise 21. Does `apply false` create `compileKotlin` at root?

**Answer:** No.

### Exercise 22. What is the benefit of `TaskProvider`?

**Answer:** Lazy registration/configuration and wiring dependencies without eagerly realizing tasks.

### Exercise 23. Does `tasks.named` create a task?

**Answer:** No; it only looks up and configures an already-registered task.

### Exercise 24. Do Java applications and Android applications share the same model?

**Answer:** No. The Application plugin builds JVM distributions; AGP builds Android variants and APK/AAB models.

### Exercise 25. Can a plugin apply other plugins?

**Answer:** Yes. The `application` plugin applies Java/Distribution functionality, and `java-library` applies the Java model.

### Exercise 26. Is `java-gradle-plugin` external?

**Answer:** No. It is a Gradle core plugin for authoring plugins, included in the distribution.

### Exercise 27. Is `gradlePlugin {}` available globally?

**Answer:** No; it is contributed when applying `java-gradle-plugin`.

### Exercise 28. What is a plugin's scope in a multi-project build?

**Answer:** Scoped to the individual `Project`/`Settings`/`Gradle` where applied; applying at root does not automatically apply to all subprojects.

### Exercise 29. Does having a `test` task prove test cases exist?

**Answer:** No. It may be `NO-SOURCE`, skipped, or lack a framework/cases.

### Exercise 30. Why shouldn't you use `afterEvaluate` to fix every missing-task error?

**Answer:** It creates lifecycle/timing coupling; usually you should apply the right plugin and use `withPlugin`, `tasks.named`, and the Provider API.

### Exercise 31. Is a plugin ID listed in a version catalog already applied?

**Answer:** No; it must be referenced via `alias` in `plugins {}` on the target `Project`.

### Exercise 32. Is a plugin downloaded from the Portal automatically safe?

**Answer:** No. Plugins execute arbitrary build code; trust sources, pin versions, and restrict CI secrets.

### Exercise 33. What should you do on a Kotlin plugin compatibility error?

**Answer:** Cross-check Kotlin Gradle Plugin, Gradle Wrapper, JDK, and target versions rather than randomly editing syntax.

### Exercise 34. Are task names guaranteed identical across every AGP version?

**Answer:** No; they also depend on build variants and plugin APIs.

### Exercise 35. Can Kotlin DSL compile Java?

**Answer:** Yes, if the project applies the Java plugin; the build script DSL language is independent of the source programming language.

### Exercise 36. Why must you distinguish the `JavaCompile` class from the `compileJava` task?

**Answer:** Having a class/type available does not mean a task instance has been registered in the target `Project`.

---

## 20. Checklist When Reading an Unfamiliar Gradle Project

- [ ] Have you identified root `Settings` and all included projects?
- [ ] Have you distinguished root `build.gradle` from subproject `build.gradle`?
- [ ] Have you listed plugin IDs applied directly and transitively?
- [ ] Have you classified core plugins, external plugins, and custom plugins?
- [ ] Have you checked plugin versions and the repositories resolving them?
- [ ] Have you verified Gradle Wrapper, JDK, and plugin compatibility?
- [ ] Did you avoid confusing Kotlin DSL with the Kotlin compilation plugin?
- [ ] Did you avoid confusing the Java plugin with Gradle's core Task API?
- [ ] Did you avoid confusing library dependencies with Gradle plugins?
- [ ] Have you inspected `sourceSets`, configurations, and extensions created by plugins?
- [ ] Have you checked `implementation`, `api`, and classpath semantics per plugin?
- [ ] Have you run `tasks --all` and checked fully qualified task paths?
- [ ] Do you know which tasks were manually registered via `tasks.register`?
- [ ] Do you know which tasks were registered by applied plugins?
- [ ] Did you distinguish task types from task instances?
- [ ] Did you check plugin callbacks instead of calling `tasks.named` too early?
- [ ] Did you avoid unnecessary `afterEvaluate`?
- [ ] Do you understand `apply false` and version catalog aliases?
- [ ] Did you distinguish `pluginManagement.repositories` from `Project` `repositories`?
- [ ] Are Android tasks/DSLs kept out of Java-only projects?
- [ ] Is Spring Boot packaging kept distinct from ordinary Java JARs?
- [ ] Have you verified that existing `test` tasks actually execute real tests?
- [ ] Are `Provider`/`TaskProvider` and lazy configuration used appropriately?
- [ ] Are build plugins vetted for source trust, pinned versions, secrets access, and security?
- [ ] Are Configuration Cache and task inputs/outputs checked when authoring custom plugins?
- [ ] Does CI invoke the right tasks in the right modules/variants?
- [ ] Is task ownership, plugin boundaries, and lifecycle clearly documented?

## References

- [Gradle — Plugin Basics](https://docs.gradle.org/current/userguide/plugin_basics.html): core infrastructure vs plugin-contributed tasks/configurations/DSL.
- [Gradle — Introduction to Plugins](https://docs.gradle.org/current/userguide/plugins.html): core/community/local plugins and plugin scopes.
- [Gradle — Working with Plugins](https://docs.gradle.org/current/userguide/plugins_intermediate.html): applying plugins and contributing domain objects.
- [Gradle — Plugin Reference](https://docs.gradle.org/current/userguide/plugin_reference.html): catalog of core plugins.
- [Gradle — Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html): initialization/configuration/execution.
- [Gradle — Build File Basics](https://docs.gradle.org/current/userguide/build_file_basics.html): plugins, dependencies, DSL.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html): `api`/`implementation` configurations.
- [Gradle — Java & JVM Projects](https://docs.gradle.org/current/userguide/building_java_projects.html): source sets, `compileJava`, `test`, `jar`.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html): `run`, `startScripts`, `distZip`.
- [Gradle — Java Testing](https://docs.gradle.org/current/userguide/java_testing.html): `Test` tasks and framework integration.
- [Gradle — Custom Plugins](https://docs.gradle.org/current/userguide/custom_plugins.html): `Plugin<Project>`, `buildSrc`, and plugin implementation.
- [Gradle — Lazy Configuration](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `TaskProvider`, `tasks.register`/`configureEach`.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): plugin compatibility.
- [Kotlin — Configure a Gradle Project](https://kotlinlang.org/docs/gradle-configure-project.html): Kotlin Gradle Plugin and `compileKotlin`.
- [Android — Configure your build](https://developer.android.com/build): Android Gradle Plugin and build variants.
- [Spring Boot — Gradle Plugin](https://docs.spring.io/spring-boot/gradle-plugin/): Boot plugin tasks/packaging.

**Conclusion:** Gradle core provides **the engine and APIs to describe a build**; **core plugins** are plugins bundled inside the Gradle distribution, while **external/custom plugins** supply each ecosystem's domain model. `tasks.register` works directly via the core `Project` API, whereas `compileJava`, `application {}`, `android {}`, `compileKotlin`, `bootJar`, and `shadowJar` exist only when the matching plugin is applied to **the right `Project`** and satisfies version/configuration conditions. Tracing the true origin of every task, extension, and configuration lets you debug faster, write reusable build logic, reduce coupling, and keep builds reliable across every environment.