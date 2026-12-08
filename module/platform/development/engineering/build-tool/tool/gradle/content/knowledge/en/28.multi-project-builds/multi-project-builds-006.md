# Moving Shared Conventions into a Convention Plugin Instead of Cross-Project Configuration in Gradle

## 1. The Problem: Multiple Java Projects Share Configuration That Is Hard to Maintain

Suppose a repository has several Gradle subprojects:

~~~text
workspace/
├── api/
├── core/
├── app/
└── settings.gradle.kts
~~~

Every module needs Java 17, UTF-8 encoding, certain `JavaCompile` settings, test logging configuration, and possibly Checkstyle, JaCoCo, or Maven publishing. Development teams usually start in one of two ways:

1. Copy the same configuration into `api/build.gradle.kts`, `core/build.gradle.kts`, and `app/build.gradle.kts`.
2. Put one huge `subprojects { ... }` or `allprojects { ... }` block in the **root** `build.gradle.kts` to configure every module automatically.

Approach 1 duplicates configuration. Approach 2 looks centralized, but causes the **root project to reach directly into the mutable state of other projects**. As the module count grows, cross-project configuration becomes hard to trace, creates configuration-time coupling, and can conflict with features like Configuration on Demand or **Isolated Projects**.

**The preferred solution:** package shared conventions into a **convention plugin**, then let **each subproject apply the plugin itself** via `plugins { id("...") }`. Each module's unique parts stay in its own build script.

This lesson belongs to the **Multi-Project Builds** section of the Build Tool Gradle module, focusing on **replacing cross-project configuration with a convention plugin**, not just writing a plugin for its own sake. It includes a runnable multi-module Java 17 project, a step-by-step migration guide from `subprojects`, diagnostics, and practice exercises.

### 1.1. Learning outcomes

After this lesson, you will be able to:

- Explain **cross-project configuration**, mutable `Project` state, and why `subprojects`/`allprojects` can cause hidden configuration.
- Distinguish **a convention plugin** from Gradle core plugins, external plugins, version catalogs, `buildSrc`, and included builds (`build-logic`).
- Create a **precompiled Kotlin DSL script plugin** in `build-logic/src/main/kotlin`.
- Register the plugin so modules can find it via `pluginManagement { includeBuild("build-logic") }`.
- Apply the plugin in **each module** via `plugins { id("acme.java-conventions") }`.
- Configure Java toolchain, compiler release, encoding, and test tasks inside the plugin without cross-configuring from root.
- Keep `api`/`implementation`, application `mainClass`, and module-specific dependencies in the right projects.
- Run a Java 17 project consisting of `:api`, `:core`, and `:app` with no third-party runtime dependencies and verify exact stdout.
- Know when to use `kotlin-dsl`, `buildSrc`, an included build, or a binary plugin.
- Distinguish **Configuration Cache**, **Isolated Projects**, parallel execution, and build performance.
- Verify plugin discovery, task configuration, and post-migration behavior.

## 2. Understanding Gradle Builds and Projects Before Refactoring

### 2.1. One build contains multiple projects

`settings.gradle.kts` is where the structure of a multi-project build is declared:

~~~kotlin
rootProject.name = "multi-project-demo"

include(":api", ":core", ":app")
~~~

Gradle then has the project paths:

~~~text
:
:api
:core
:app
~~~

`:api:compileJava` is task `compileJava` inside project `:api`, distinct from `:core:compileJava` and `:app:compileJava`.

- **Project**: has its own plugins, extensions, tasks, configurations, dependencies, repositories, and properties.
- **Root project**: is one project within the same build, not an “owner permitted to arbitrarily mutate every project without coupling”.
- **Included build**: is another build participating in a composite build; distinct from a subproject added via `include(...)`.
- **Build logic**: code configuring Gradle, which can reside in build scripts or be packaged into plugins.

A project's configuration should happen **inside that project** via the plugins or build script it applies.

### 2.2. The configuration phase is where cross-project coupling originates

A Gradle build has initialization, configuration, and execution phases. `subprojects { ... }` in the root build script executes during configuration to mutate child projects.

If the root script writes:

~~~kotlin
subprojects {
    tasks.withType<JavaCompile>().configureEach {
        options.encoding = "UTF-8"
    }
}
~~~

then the root build script is configuring **tasks belonging to other projects**. The snippet above is an **anti-pattern example**—it may require importing `JavaCompile` and may still work in ordinary builds. The issue is not merely syntax, but **who mutates whose state**.

A developer opening `core/build.gradle.kts` will not see all the logic root “injected” into it. Configuration can end up depending on plugin application order, callbacks, and state from other projects.

## 3. Why Stop Using `subprojects`/`allprojects` for Conventions?

### 3.1. Pre-migration example

An older root `build.gradle.kts` might look like:

~~~kotlin
import org.gradle.api.plugins.JavaPluginExtension
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.api.tasks.testing.Test

subprojects {
    apply(plugin = "java")

    extensions.configure<JavaPluginExtension> {
        toolchain.languageVersion.set(JavaLanguageVersion.of(17))
    }

    tasks.withType<JavaCompile>().configureEach {
        options.release.set(17)
        options.encoding = "UTF-8"
    }

    tasks.withType<Test>().configureEach {
        maxHeapSize = "512m"
    }
}
~~~

This is an **old pattern to analyze and replace**, not configuration to copy into the final lab. It forces the Java plugin and rules onto every subproject, including future non-Java modules.

### 3.2. Practical problems

| Problem | Consequence |
| --- | --- |
| **Hidden configuration** | Reading `core/build.gradle.kts` does not reveal what configuration came from root |
| **No explicit opt-in** | New modules get Java rules even if they are docs/tooling/native projects |
| **Configuration-time coupling** | Root references/mutates child state, making configuration hard to decouple |
| **Plugin/apply ordering** | May require `plugins.withId`/`afterEvaluate` to wait for other plugins |
| **Hard to reuse** | Copying the root block to another repo still depends on project structure |
| **Hard to test independently** | Build logic has no clear plugin ID or test entrypoint |
| **Unclear ownership** | Module teams do not know which of their tasks root is modifying |
| **Isolated Projects** | Cross-project mutable state access violates this mode's constraints |
| **Configuration avoidance** | Poorly written eager lookups/callbacks can force early task configuration |

A small `subprojects { }` block will not always cause a standard build to **fail**. Gradle still supports the syntax. The recommendation is **not to use it as the mechanism for sharing conventions**, because of implicit coupling and optimization limits.

### 3.3. How does `allprojects` differ from `subprojects`?

- `allprojects { ... }` affects the root project **and** subprojects.
- `subprojects { ... }` affects descendants to which the callback applies.
- Both configure a broad scope from an owning project.
- Using `allprojects` “for uniformity” is not automatically better than `subprojects`.

If root itself has no Java sources, forcing `java` onto root creates unneeded tasks and clutters `tasks`/`build`/`check`. Convention plugins let **only the modules that need it opt in**.

## 4. What Is a Convention Plugin?

A **convention plugin** is a Gradle plugin encapsulating an organization's or build's shared decisions, defaults, and conventions. It can:

- Apply core plugins like `java`, `java-library`, `application`, or external plugins.
- Set Java toolchain/release/encoding.
- Configure JUnit/Test, JaCoCo/Checkstyle, archives, and compiler options.
- Configure valid default dependencies or version constraints.
- Add tasks, checks, or extensions supporting build policies.
- Wire task outputs and verification logic into lifecycle tasks.

When a subproject writes:

~~~kotlin
plugins {
    id("acme.java-conventions")
}
~~~

it **explicitly requests** the conventions. The build script makes clear which policies the module applies. The plugin mutates only the state of the **project that applied it**, without root calling `project(":core").tasks...` to alter another module.

### 4.1. Convention does not mean “forbidden to override”

The word “convention” typically conveys **adjustable defaults**. However, a plugin can also enforce a policy if the team requires it—for example, mandating that tests run on JDK 17.

Distinguish:

- **Default**: supplies a fallback and lets modules override via `Property.convention(...)`.
- **Enforced rule**: configuration or validation designed to reject invalid overrides.
- **Per-module decision**: non-shared details, such as an application's main class or module-specific dependencies, belong in the module.

Do not cram everything into a convention plugin and lock down the entire build. The goal is **reducing duplication while keeping architecture readable**.

### 4.2. Convention plugin vs. version catalog

`gradle/libs.versions.toml` stores **aliases and versions** of libraries/plugins, for example:

~~~toml
[versions]
junit = "5.11.4"

[libraries]
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
~~~

A version catalog **does not automatically apply plugins or dependencies to every subproject**. It lets build scripts say “which dependency and which version”; a convention plugin says “when a module is a Java library, apply these configurations”.

The two mechanisms complement each other:

~~~text
Version catalog: standardized, published names/versions
Convention plugin: how a project is configured
Subproject: decides which plugins to apply + module-specific dependencies
~~~

### 4.3. Convention plugin vs. binary plugin

- **Precompiled script plugin**: a `*.gradle.kts` or `*.gradle` file compiled by Gradle into a plugin; great for moderate DSL conventions.
- **Binary plugin**: a `Plugin<Project>` class in Java/Kotlin/Groovy; useful when logic is complex with custom task types, APIs, tests, and publishing.
- **External plugin**: a plugin from a plugin repository; can be applied **inside a convention plugin** if placed properly on its dependency classpath.
- **Core plugin**: `java`, `java-library`, `application` built into the Gradle distribution.

The lab uses a **precompiled Kotlin DSL script plugin** because it is concise, clear, and widely used for consolidating shared build logic.

## 5. Choosing `buildSrc` vs. Included Build `build-logic`

There are two common places to keep convention plugins.

| Characteristic | `buildSrc` | Included Build `build-logic` |
| --- | --- | --- |
| Mechanism | Gradle auto-recognizes a special directory at root | Root build registers a composite/included plugin build |
| Own build file | `buildSrc/build.gradle.kts` | `build-logic/build.gradle.kts` |
| Plugin sources | `buildSrc/src/main/kotlin/*.gradle.kts` | `build-logic/src/main/kotlin/*.gradle.kts` |
| Adding to main build | Automatic, no `includeBuild` needed | Uses `pluginManagement { includeBuild("build-logic") }` to resolve plugin IDs |
| Classpath | Build-logic classes broadly placed on main buildscript classpath | Plugins resolved as requested from the included plugin build |
| Modularity | Easy to start, minimal setup | Clearer boundary for isolated build logic |
| Editing build logic | Can invalidate configuration of many scripts | Also incurs rebuild/cache invalidation; easier to modularize |
| When to use | Small/learning projects | Large multi-projects, multiple convention plugins |

**Neither choice is absolute.** A small project can use `buildSrc` effectively. For a lesson on “replacing cross-project configuration in multi-project builds”, `build-logic` serves as the primary example because it shows an explicit separate build, clear plugin IDs, and no need for root to touch subproject state.

### 5.1. An included build is not a subproject

~~~kotlin
pluginManagement {
    includeBuild("build-logic")
}
~~~

This registers the plugin-containing build so Gradle **resolves plugin IDs** in `plugins { }`. It is **different from**:

~~~kotlin
include(":build-logic")
~~~

The second line turns `build-logic` into a subproject of the main build, which is **not** the recommended setup for plugin compilation/publishing in this example.

Because `build-logic` is a separate build, it has its own `settings.gradle.kts`/`build.gradle.kts`, classpath, and dependency resolution. Do not assume root's catalogs/repositories are automatically shared into the included build.

## 6. Target Architecture of the Practice Lab

We will create:

~~~text
convention-plugin-lab/
├── settings.gradle.kts
├── build-logic/
│   ├── settings.gradle.kts
│   ├── build.gradle.kts
│   └── src/
│       └── main/
│           └── kotlin/
│               └── acme.java-conventions.gradle.kts
├── api/
│   ├── build.gradle.kts
│   └── src/main/java/demo/api/Message.java
├── core/
│   ├── build.gradle.kts
│   └── src/main/java/demo/core/Greeter.java
└── app/
    ├── build.gradle.kts
    └── src/main/java/demo/app/Main.java
~~~

**Design intent of the example:**

- `build-logic` is an included build producing a plugin **`acme.java-conventions`**.
- `:api`, `:core`, and `:app` each apply that plugin themselves.
- `:api` and `:core` are Java libraries, applying `java-library` individually.
- `:app` is an application, applying `application` individually and setting `mainClass`.
- All three modules share Java 17 toolchain, `options.release=17`, UTF-8, and Test-task defaults from the plugin.
- Main build uses only **project dependencies**; no Maven Central needed for application runtime.
- `:core` declares `api(project(":api"))` because its public return type uses `Message`.
- `:app` needs only `implementation(project(":core"))`.
- No root `subprojects`/`allprojects` blocks.
- Runnable Java `main` with exact stdout.

## 7. `settings.gradle.kts` of the Root Build

Create `settings.gradle.kts` at root:

~~~kotlin
pluginManagement {
    includeBuild("build-logic")
}

rootProject.name = "convention-plugin-lab"

include(":api", ":core", ":app")
~~~

Explanation:

1. `pluginManagement` is declared at the top of settings so Gradle knows where to resolve plugins.
2. `includeBuild("build-logic")` exposes plugins from the included build to plugin resolution.
3. `rootProject.name` names the root.
4. `include(...)` registers exactly three **subprojects** of the main build.
5. No `apply(plugin=...)` forces Java conventions onto every project; each module opts in.

For external plugins, `pluginManagement.repositories` may need `gradlePluginPortal()` or a corporate mirror. In this lab, `acme.java-conventions` comes from the included build and Java plugins are built-in core plugins.

### 7.1. Is root `build.gradle.kts` needed?

For this lab, **no**. Root only owns settings and topology; each subproject applies its own plugins and dependencies. You can create an empty `build.gradle.kts` if repository conventions expect one, but never force cross-project configuration logic into root.

Root is no longer the sole holder of “shared configuration”; **shared configuration now lives in plugin code**, while root settings defines topology.

## 8. Included Build: `build-logic/settings.gradle.kts`

Create:

~~~kotlin
rootProject.name = "build-logic"
~~~

Naming the build helps identify it in logs and tooling. It has its own lifecycle/configuration and does not turn `build-logic` into `:build-logic` of the main build.

### 8.1. Plugin repository for the included build

An included build may need repositories for its own plugin/tooling dependencies. `build-logic/build.gradle.kts` includes `gradlePluginPortal()`, even when the main application has no external runtime dependencies.

If your organization restricts Internet access, configure plugin repository mirrors/caches for your internal environment. Do not assume “no library dependencies” means **Gradle distribution / Kotlin DSL tooling** never needs resolution or is pre-cached on every machine.

## 9. `build-logic/build.gradle.kts`

Create the file:

~~~kotlin
plugins {
    `kotlin-dsl`
}

repositories {
    gradlePluginPortal()
}
~~~

**Special syntax:** `` `kotlin-dsl` `` here is the Kotlin DSL backtick plugin accessor. In the rendered Markdown code block, it must appear with backticks around `kotlin-dsl` (not quotes or a string `"kotlin-dsl"`).

The `kotlin-dsl` plugin adds support for compiling **precompiled Kotlin script plugins** from `src/main/kotlin`. Gradle compiles those scripts into plugin classes and derives plugin IDs from filenames.

**Do not use** `id("org.jetbrains.kotlin.jvm")` alone just to author a Java convention plugin; `kotlin-dsl` is the right plugin for Gradle Kotlin DSL build logic.

### 9.1. Is a `gradlePlugin` block needed?

**No** for this precompiled script plugin example. With `kotlin-dsl`, Gradle generates the plugin implementation and ID from `acme.java-conventions.gradle.kts`. For hand-written binary plugins, you may need `gradlePlugin { plugins { ... } }` or equivalent registration; that is a different workflow.

### 9.2. Why are there no external dependencies yet?

This lesson's convention plugin only applies the **core Java plugin** and standard Gradle APIs, so it needs no `implementation("some.external.plugin:...")`. If you later apply an external Gradle plugin inside a precompiled script, that plugin's implementation artifact must be on `build-logic`'s classpath; see section 20.

## 10. Convention Plugin: `acme.java-conventions.gradle.kts`

The file path must be exact:

~~~text
build-logic/src/main/kotlin/acme.java-conventions.gradle.kts
~~~

**Complete** content:

~~~kotlin
import org.gradle.api.tasks.compile.JavaCompile
import org.gradle.api.tasks.testing.Test
import org.gradle.api.tasks.testing.logging.TestExceptionFormat
import org.gradle.api.tasks.testing.logging.TestLogEvent

plugins {
    id("java")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
    options.encoding = "UTF-8"
}

tasks.withType<Test>().configureEach {
    maxHeapSize = "512m"

    testLogging {
        events(TestLogEvent.FAILED, TestLogEvent.SKIPPED)
        exceptionFormat = TestExceptionFormat.FULL
    }
}
~~~

This is a **precompiled script plugin** targeting **Project** (suffix `.gradle.kts`, not `.settings.gradle.kts`). It:

1. Applies the core Gradle `java` plugin to **the project applying the convention**.
2. Sets the Java 17 toolchain.
3. Sets `JavaCompile.options.release` to 17 to control Java source/JDK API targets and class major version 61.
4. Sets source encoding to UTF-8 for `JavaCompile`.
5. Configures every `Test` task in the project with a 512 MiB heap and logs only FAILED/SKIPPED events with full stacktrace format.
6. Uses `tasks.withType<...>().configureEach` to avoid eager iteration and cover `Test` tasks added later.
7. Never references root or other subprojects.
8. Does not inject test frameworks/dependencies into every project; modules that actually have JUnit tests declare JUnit and `useJUnitPlatform()` where appropriate, or use a separate test convention plugin.

### 10.1. Plugin ID comes from the filename

Because the file is named:

~~~text
acme.java-conventions.gradle.kts
~~~

and has **no `package` declaration**, Gradle generates the plugin ID:

~~~text
acme.java-conventions
~~~

If the file were named simply `java-conventions.gradle.kts`, the plugin ID would be `java-conventions`. Adding a `package` declaration changes the ID prefix according to the package. In the lab, keep the filename and plugin ID consistent across all three modules.

### 10.2. Which project does the plugin apply to?

When `:core` has:

~~~kotlin
plugins {
    id("acme.java-conventions")
}
~~~

the script executes with **Project `:core` as its target**; `tasks`, `java`, and `plugins` inside it belong to `:core`. Applying the same plugin in `:api` runs it with Project `:api` as target. That is the core difference from root iterating over all subprojects and mutating their state from outside.

### 10.3. Why apply the core Java plugin here?

The convention configures Java toolchains and tasks, so it explicitly declares `plugins { id("java") }`. Modules can then apply specialized plugins:

- `java-library` when there are API consumers.
- `application` when there is a `mainClass`/distribution.
- Or just the Java plugin if a module is a plain Java project needing neither library nor application features.

Specialized plugins apply Java support per Gradle's model, and applying `java` once more does not create duplicate Java task suites. Importantly, **each module states its role clearly** in its own `plugins` block.

### 10.4. Do not apply the Java convention to `build-logic`

`build-logic` is a build holding plugins and uses `kotlin-dsl`. Do not use `allprojects { apply(plugin="acme.java-conventions") }` to force Java conventions onto it. `build-logic` has its own Gradle plugin compilation toolchain and requirements.

## 11. `api/build.gradle.kts` and the Java Record

Create `api/build.gradle.kts`:

~~~kotlin
plugins {
    id("acme.java-conventions")
    id("java-library")
}
~~~

No repetition of `java.toolchain`, `options.release`, `options.encoding`, or test logging.

Create `api/src/main/java/demo/api/Message.java`:

~~~java
package demo.api;

public record Message(String value) {
}
~~~

`record` is a Java feature valid on JDK 17. Project `:api` is a simple library exposing the public type `Message`.

**No external dependencies are needed**, so `api/build.gradle.kts` omits `repositories` and `dependencies`. When a library has real dependencies, declare only module-specific dependencies here.

### 11.1. Why apply both `java-library` and the convention?

`java-library` says **this module is a Java library** with `api` and `implementation` scopes plus outgoing compile/runtime variants. `acme.java-conventions` says **every Java module adopting the convention gets the team's defaults**. Do not turn an application module into a `java-library` just to share compiler options.

## 12. `core/build.gradle.kts` and Java Code

Create `core/build.gradle.kts`:

~~~kotlin
plugins {
    id("acme.java-conventions")
    id("java-library")
}

dependencies {
    api(project(":api"))
}
~~~

`api(project(":api"))` declares that `:core`'s public API exposes the `Message` type from `:api`. Do not use `implementation` just to keep all dependencies “hidden”; consumers compiling against it must see that public type.

Create `core/src/main/java/demo/core/Greeter.java`:

~~~java
package demo.core;

import demo.api.Message;

public final class Greeter {
    private Greeter() {
    }

    public static Message greetingFor(String name) {
        return new Message("Hello, " + name + "!");
    }
}
~~~

With this setup:

- `:core:compileJava` uses the Java 17 toolchain and `--release 17` from the convention.
- `:core`'s compile classpath includes `:api` via the declared dependency.
- Public return type `Message` makes `api(project(":api"))` appropriate.
- No root build script intervention in `:core` is needed.

### 12.1. What if `:core` used `implementation` instead?

If you change it to:

~~~kotlin
dependencies {
    implementation(project(":api"))
}
~~~

`core` still compiles, yet consumer `:app` may not see `Message` on its compile classpath even though it calls `Greeter`'s public API. That is a **dependency graph/contract** error, not a convention plugin bug. A convention plugin should not guess and turn every project dependency into `api`.

## 13. `app/build.gradle.kts` and `Main.java`

Create `app/build.gradle.kts`:

~~~kotlin
plugins {
    id("acme.java-conventions")
    id("application")
}

dependencies {
    implementation(project(":core"))
}

application {
    mainClass.set("demo.app.Main")
}
~~~

Module-specific parts of `:app` remain inside the module itself:

- It is an application, not a library.
- It depends on `:core`.
- It defines entry point `demo.app.Main`.
- It applies the Java 17 convention itself; root does not configure it on its behalf.

Create `app/src/main/java/demo/app/Main.java`:

~~~java
package demo.app;

import demo.api.Message;
import demo.core.Greeter;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        Message message = Greeter.greetingFor("Gradle");
        System.out.println(message.value());
    }
}
~~~

`Message` comes from `:api`, yet app declares only `implementation(project(":core"))`: app compilation receives the API dependency via `:core` because core uses `api(project(":api"))`.

### 13.1. No version catalog or Maven Central needed for the demo

`:app`, `:core`, and `:api` have only project dependencies. Therefore, the main build **does not** require `mavenCentral()` to resolve Java library JARs. However, running `kotlin-dsl` build logic for the first time may require Gradle distribution/tooling dependencies from the plugin portal or cache.

### 13.2. Java source paths and package names must match

The project will not compile if `Main.java` is placed in `demo/main/Main.java` while declaring `package demo.app` with mismatched path/script conventions. The standard Java path in the example is `src/main/java/demo/app/Main.java`, and `application.mainClass` is `demo.app.Main`.

## 14. Running the Complete Project

Stand at the `convention-plugin-lab` root and use a Gradle version **compatible with JDK 17 and Kotlin DSL**.

If a new project **lacks a Wrapper**, use installed Gradle:

~~~bash
gradle :app:run --quiet
~~~

**Exact stdout of the Java application:**

~~~text
Hello, Gradle!
~~~

This is the output of `demo.app.Main`, excluding task logs. The `application` plugin configures `run` with the main runtime classpath containing classes from `:app`, `:core`, and `:api`.

### 14.1. Useful commands

~~~bash
gradle :api:compileJava
gradle :core:compileJava
gradle :app:compileJava
gradle :app:run
gradle :app:build
~~~

`:app:compileJava` does not require you to run `:core:compileJava` manually first: Gradle derives task dependencies from the project dependency graph.

`:app:build` runs `jar`/`test`/`check` tasks as applicable; since the demo **has no `src/test`**, the `Test` task reports `NO-SOURCE`. That does not mean “logic has been tested with JUnit”.

### 14.2. Using the Wrapper if the repo already has one

Linux/macOS:

~~~bash
./gradlew --version
./gradlew :app:run --quiet
~~~

Windows:

~~~bat
gradlew.bat --version
gradlew.bat :app:run --quiet
~~~

If the repo **does not yet have `gradlew`/`gradlew.bat`**, generate the Wrapper with installed Gradle and commit all Wrapper files. Do not run `./gradlew` and blame the plugin when the script simply does not exist yet.

### 14.3. Inspecting actual Gradle configuration

~~~bash
gradle :api:tasks --all
gradle :core:tasks --all
gradle :app:tasks --all
gradle -q javaToolchains
~~~

The `javaToolchains` task reports JDKs discovered by Gradle. If `java.toolchain.languageVersion=17` finds no matching JDK and provisioning is not configured, Gradle reports **no matching toolchain found**, not an invalid plugin ID.

### 14.4. Inspecting bytecode

~~~bash
gradle :app:classes
javap -verbose -classpath app/build/classes/java/main demo.app.Main
~~~

Look for:

~~~text
minor version: 0
major version: 61
~~~

`options.release.set(17)` from the convention plugin instructs `javac` to emit class major version 61. `javap -verbose` prints extensive metadata, so the snippet above is **not the full stdout**. Check the `javac`/JDK version and tasks if bytecode major version is not 61.

### 14.5. Inspecting the dependency graph

~~~bash
gradle :core:dependencies --configuration compileClasspath
gradle :app:dependencies --configuration compileClasspath
gradle :app:dependencies --configuration runtimeClasspath
~~~

Logically you should see:

~~~text
:core compileClasspath
    project :api

:app compileClasspath
    project :core
       project :api (transitive API dependency)

:app runtimeClasspath
    project :core
       project :api
~~~

This is a **conceptual diagram**, not character-for-character Gradle output. Key point: the dependency graph is still modeled via `project(":...")`, **not** by reading another project's tasks/configurations to splice classpaths together manually.

## 15. Running Java 17 Independently with `javac` and `java`

The following commands check the Java source code independently of Gradle. They **do not prove the Gradle convention plugin was applied properly**; to verify the plugin, run `gradle :app:run` and Gradle diagnostics.

### 15.1. Linux/macOS

~~~bash
mkdir -p out/api out/core out/app

javac --release 17 -d out/api \
  api/src/main/java/demo/api/Message.java

javac --release 17 -cp out/api -d out/core \
  core/src/main/java/demo/core/Greeter.java

javac --release 17 -cp out/api:out/core -d out/app \
  app/src/main/java/demo/app/Main.java

java -cp out/api:out/core:out/app demo.app.Main
~~~

Exact stdout:

~~~text
Hello, Gradle!
~~~

### 15.2. Windows PowerShell

~~~powershell
New-Item -ItemType Directory -Force -Path out\api,out\core,out\app |
    Out-Null

javac --release 17 -d out\api api\src\main\java\demo\api\Message.java

javac --release 17 -cp out\api -d out\core core\src\main\java\demo\core\Greeter.java

javac --release 17 -cp "out\api;out\core" -d out\app app\src\main\java\demo\app\Main.java

java -cp "out\api;out\core;out\app" demo.app.Main
~~~

Corresponding stdout:

~~~text
Hello, Gradle!
~~~

`javac --release 17` requires a JDK 17+ compiler supporting release 17. The Windows classpath separator is `;`, whereas Linux/macOS uses `:`.

### 15.3. Why not run `java -jar` on app right away?

The `application` plugin provides the `run` task and distribution tasks. A plain `jar` neither generates an executable `Main-Class` manifest attribute by default nor bundles all runtime dependencies into one JAR. To test the binary distribution, use `installDist`/`distZip` and run the generated start script:

~~~bash
gradle :app:installDist
./app/build/install/app/bin/app
~~~

Paths reflect the default application distribution. If a module changes `applicationName` or paths, inspect the actual output before running. `java -jar app/build/libs/app.jar` **will not necessarily run** like `:app:run`—that is a packaging difference, not a broken convention plugin.

## 16. Before/After: What Actually Changed?

### 16.1. Before migration

~~~text
root/build.gradle.kts
   |
   +-- subprojects { apply java; set toolchain17; configure Test... }
           |
           +-- changes :api project
           +-- changes :core project
           +-- changes :app project
~~~

Module scripts do not reveal how policies are applied.

### 16.2. After migration

~~~text
root/settings.gradle.kts
       |
       +-- pluginManagement.includeBuild("build-logic")
                       |
                       +-- acme.java-conventions plugin
                               |
                  +------------+------------+
                  |            |            |
             :api apply    :core apply   :app apply
                  |            |            |
            java-library  java-library  application
                  |            |            |
             API source   core source    mainClass
~~~

Plugin code **does not** run once to configure all three projects. It is applied to **each project that opts in**, within that project's own target context.

### 16.3. Comparison table

| Aspect | Cross-Project Config from Root | Convention Plugin |
| --- | --- | --- |
| Where shared logic lives | Root `build.gradle.kts` | `build-logic/src/main/kotlin/*.gradle.kts` |
| Where module opt-in is decided | Root iterates project collection | `plugins { id("...") }` in each module |
| Target `Project` modified | Child projects, from root script | The project that applied the plugin |
| Reading module script | Policy may be hidden | Plugin ID clearly visible |
| Testing logic | Root build integration | Plugin/consumer functional tests |
| Reuse across builds | Copy root block or script plugin | Included build or published plugin |
| Isolated Projects | Cross-project mutations can violate constraints | Local target plugin fits better |
| Customizations | Many `if`/path conditionals in root | Module-specific config next to plugin application |

### 16.4. What belongs in a convention?

Should include:

- Shared Java toolchain/release/encoding policy.
- Test JVM options, logging defaults, and JUnit setup if sharing a test framework.
- Checkstyle/SpotBugs/JaCoCo, license/formatting conventions (with proper plugins/deps).
- Suitable archive reproducibility/copy defaults.
- Shared task types and verification hooks.

Should NOT include:

- A shared `application.mainClass` for every Java module.
- Module-specific project dependencies unrelated to all modules.
- API dependencies of just one library.
- Hard-coded secret credentials.
- Local filesystem paths of a single developer.
- Logic reading mutable state of `project(":other")` to mutate another project's tasks.

## 17. Step-by-Step Migration Process Without Breaking Large Builds

### 17.1. Step 1: inventory, do not copy the root block verbatim

Inspect root `subprojects { }` / `allprojects { }` and categorize every operation:

| Operation Kind | Where Should It Move? |
| --- | --- |
| Shared Java compile/test policy | `java-conventions` plugin |
| Library API/publishing policy | `java-library-conventions` plugin |
| Application runtime/distribution policy | `application-conventions` plugin |
| Repository resolution policy | `settings.gradle.kts`/`dependencyResolutionManagement` |
| Version aliases | Version catalog |
| Cross-module dependencies | `dependencies { api/implementation(project(":...")) }` in consumer |
| Aggregate metadata/reports | Explicitly modeled root aggregate task / variant artifact collection |
| CI secret credentials | CI secrets + Providers, never hard-coded |
| Single-module exception | Inside that module's build script/extension |

Do not dump all logic into one plugin if you have diverse module types. **Slice by responsibility** instead of merely relocating a giant block.

### 17.2. Step 2: create the included build

Create `build-logic/settings.gradle.kts`, `build-logic/build.gradle.kts`, and `src/main/kotlin/...gradle.kts`.

### 17.3. Step 3: register plugin resolution

In root `settings.gradle.kts`, add `pluginManagement { includeBuild("build-logic") }`. Do not use `include(":build-logic")` instead.

### 17.4. Step 4: apply the plugin in a pilot module

Migrate a small module like `:api` to:

~~~kotlin
plugins {
    id("acme.java-conventions")
    id("java-library")
}
~~~

Verify:

~~~bash
gradle :api:compileJava --stacktrace
gradle :api:tasks --all
~~~

Then compare compiler target, Java toolchain, and `Test` task defaults against pre-migration behavior. Do not simultaneously change Gradle Wrapper, JDK, or plugin versions unnecessarily.

### 17.5. Step 5: migrate remaining modules

Migrate `:core` and `:app`. After each step, compile/run the module's tasks; if app uses APIs from libraries, verify consumer compilation.

### 17.6. Step 6: remove old cross-project configuration

**Only after modules apply the plugin**, delete the equivalent root `subprojects`/`allprojects` rules. Keeping both lets root override the plugin or configure task options twice, making debugging very hard.

Do not write another `allprojects` block to “automatically apply the convention plugin” and claim coupling has been removed. The apply decision should live in each module, or in a well-designed isolated lifecycle mechanism that properly supports plugin resolution.

### 17.7. Step 7: run a regression build

~~~bash
gradle clean :app:build
gradle :app:run --quiet
gradle :app:dependencies --configuration compileClasspath
~~~

Compare critical properties before and after: Java release, dependencies, tasks, artifact contents, smoke tests, test reports, and build warnings. Build success alone **does not prove** policy stayed identical; inspect the actual outputs.

### 17.8. Step 8: check Configuration Cache and Isolated Projects where applicable

~~~bash
gradle :app:run --configuration-cache
gradle :app:run --configuration-cache
~~~

The second invocation can reuse configuration if inputs have not changed, plugins/tasks satisfy constraints, and the Gradle version supports it. There is **no guarantee** every build becomes cacheable merely by moving logic into a convention plugin.

On a Gradle release supporting Isolated Projects:

~~~bash
gradle help --isolated-projects
~~~

**Isolated Projects** remains incubating in modern Gradle releases; check documentation/limitations for **your exact version**. If errors come from external plugins or module scripts, inspect the report and fix each violation. Do not pass flags unsupported by your Gradle version.

## 18. How Do Configuration Cache and Isolated Projects Differ?

### 18.1. Configuration Cache

**Configuration Cache** stores the configured task graph when inputs permit so subsequent builds can reuse it and skip repeating configuration work.

A convention plugin can be Configuration-Cache-friendly when:

- Task properties use Providers/typed properties properly.
- Task execution does not improperly read `Project`/`Gradle`/script objects.
- Task actions do not capture mutable configuration state.
- Inputs and outputs are declared explicitly.

However, **merely moving code into a plugin does not make every custom task cache-compatible**. If the plugin still misuses `doLast { project... }`, the error remains.

### 18.2. Isolated Projects

**Isolated Projects** isolates mutable configuration state between `Project`s to enable parallel configuration and large-scale caching optimizations. Accesses like:

~~~kotlin
project(":core").tasks.named("compileJava") {
    // Root is mutating :core's tasks from another context.
}
~~~

are cross-project mutable state accesses to avoid. In the local-plugin model, logic runs on the project applying the plugin, with no need to touch sibling `Project` objects.

Note: Isolated Projects is distinct from Configuration Cache. A build may pass Configuration Cache under certain conditions yet still fail stricter isolation constraints. Gradle documentation and APIs may evolve across releases while the feature is incubating.

### 18.3. Dependency relationships are not cross-project mutation

Configuration:

~~~kotlin
dependencies {
    implementation(project(":core"))
}
~~~

is a **valid dependency declaration**. It differs from reading or mutating:

~~~kotlin
project(":core").tasks.configureEach {
    // Mutating another project's mutable tasks.
}
~~~

Do not strip out project dependencies to “achieve isolation”; the goal is using Gradle's dependency/variant model instead of direct mutations via `Project` references.

### 18.4. Prefer `Provider` and task outputs

Instead of one project reading an absolute path from `otherProject.buildDir`:

- Use a project dependency with an outgoing variant/artifact when consuming binaries.
- Use a typed task input wired to an output provider within the same target project.
- For shared data or aggregate reports, design artifact variants or a dedicated aggregation task instead of reaching into sibling internal tasks.
- If shared external state is needed, look into Build Services and properly scoped providers.

Do not read `rootProject.version` from a subproject just to centralize version policy if Isolated Projects forbids reading mutable `Project` state. Use a version catalog, `gradle.properties`/provider, or a file input defined in the right scope.

## 19. Conventions for Libraries, Applications, and Tests

### 19.1. One general plugin is not enough for every role

The lab uses a single `acme.java-conventions` as a **base**. In a real repository, you might create three plugins:

~~~text
build-logic/src/main/kotlin/
├── acme.java-conventions.gradle.kts
├── acme.java-library-conventions.gradle.kts
└── acme.java-application-conventions.gradle.kts
~~~

Roles:

- `acme.java-conventions`: Java toolchain, compile/release, Test defaults.
- `acme.java-library-conventions`: applies `java-library`, library publication/ABI policies.
- `acme.java-application-conventions`: applies `application`, distribution/runnable app defaults.

Precompiled script plugins can be **composed**. Composition designs should be tested via a consumer build, especially when mixing external plugins.

### 19.2. Library plugin example (illustrative fragment)

Create `acme.java-library-conventions.gradle.kts` in `build-logic/src/main/kotlin`:

~~~kotlin
plugins {
    id("acme.java-conventions")
    id("java-library")
}
~~~

When both plugin IDs live in the same plugin build, composition lets each library module apply only the library convention:

~~~kotlin
plugins {
    id("acme.java-library-conventions")
}
~~~

**Scope note:** This is an extension example **replacing the two separate plugin applications** in the lab project. Do not switch `:api` to the library convention while still leaving a root cross-project block active; when migrating, only one source should own shared responsibilities.

### 19.3. Application convention (illustrative fragment)

~~~kotlin
plugins {
    id("acme.java-conventions")
    id("application")
}
~~~

`acme.java-application-conventions.gradle.kts` generates the corresponding plugin ID. App should still keep:

~~~kotlin
application {
    mainClass.set("demo.app.Main")
}
~~~

inside `app/build.gradle.kts`, unless all apps share the exact same entry point—which is rare.

### 19.4. Test conventions should not force JUnit onto every module

If the whole team uses JUnit Jupiter, you can create a separate `acme.java-test-conventions` applying `useJUnitPlatform()` and adding JUnit dependencies/platform versions per policy. However, if some modules have no tests or use TestNG/JUnit 4, forcing JUnit Platform everywhere can cause discovery/engine issues.

Good practice:

- Base plugin sets JDK/compiler defaults.
- Test plugin sets JUnit/coverage where needed.
- Library plugin defines API/publishing.
- Application plugin defines distribution/run.
- Each subproject applies the convention plugins **matching its role**.

### 19.5. Keep per-project dependencies local

Do not put:

~~~kotlin
dependencies {
    api(project(":api"))
}
~~~

into a base convention plugin applied by every module. The plugin would force every project to depend on `:api`, risking circular dependencies or forcing `app` to need `java-library` for the `api` bucket.

Module dependencies belong where **the actual consumer** needs them.

## 20. External Plugins Inside Precompiled Script Plugins

Suppose you want to include Checkstyle, SpotBugs, or Shadow in a convention.

### 20.1. Core plugins need no external implementation dependencies

`java`, `java-library`, `application`, `checkstyle`, and `jacoco` are core Gradle plugins. Inside a precompiled script plugin:

~~~kotlin
plugins {
    id("java-library")
    id("jacoco")
}
~~~

You do not declare a separate version for core plugins.

### 20.2. External plugins require a dependency in the plugin build

For an external plugin—illustrated with `com.example.quality` (a **fictional** name, not claiming a real artifact exists)—**do not** write directly:

~~~kotlin
plugins {
    id("com.example.quality") version "1.2.3"
}
~~~

inside a precompiled script plugin. Precompiled script plugins do not support `version` syntax inside `plugins { }`; the version must come from **`build-logic`'s dependency classpath**.

Correct design:

~~~kotlin
// build-logic/build.gradle.kts — syntax illustration
dependencies {
    implementation("com.example:quality-gradle-plugin:1.2.3")
}
~~~

And inside the precompiled script plugin:

~~~kotlin
plugins {
    id("com.example.quality")
}
~~~

**The two coordinates above are illustrative placeholders.** Do not try to run them: they demonstrate the pattern, not real artifacts in this lab. In production, substitute exact plugin artifacts/IDs from official documentation, pin versions, and check the plugin's Gradle compatibility.

### 20.3. Why distinguish plugin markers from implementation artifacts?

The Plugin Portal resolves plugin marker modules, whereas `build-logic` `dependencies { implementation(...) }` typically requires the plugin's actual **implementation artifact coordinates**. Do not assume marker coordinates and implementation coordinates are always identical.

Gradle can report:

~~~text
Plugin [id: 'com.example.quality'] was not found
~~~

even when the plugin dependency you added looks right by name. Check the JAR/plugin descriptors and plugin documentation.

## 21. Version Catalogs in an Included Build: Scope Caveat

A layout with:

~~~text
gradle/libs.versions.toml
build-logic/settings.gradle.kts
build-logic/build.gradle.kts
~~~

does not mean the included build `build-logic` **automatically sees** the root build's `libs` version catalog. It is a separate build.

To share the catalog file, register it **explicitly** in `build-logic/settings.gradle.kts`:

~~~kotlin
dependencyResolutionManagement {
    versionCatalogs {
        create("libs") {
            from(files("../gradle/libs.versions.toml"))
        }
    }
}
~~~

This is an **advanced snippet**, applicable only when the TOML file actually exists; it is absent from the runnable project in sections 6–14.

### 21.1. Precompiled plugins and plugin aliases

Do not assume `alias(libs.plugins.somePlugin)` works directly inside `plugins { }` of a precompiled script plugin identically to a consumer build script. Plugin IDs in precompiled scripts require an implementation classpath and appropriate resolution mechanism.

To use catalog versions for external Gradle plugin dependencies, handle them in `build-logic/build.gradle.kts` or custom plugin registration per Gradle/Kotlin DSL documentation. Never place `version` inside `plugins { }` of a precompiled script plugin.

### 21.2. Centralized repository policy

`dependencyResolutionManagement.repositories` in main settings manages **module dependencies of the main build**. Included build `build-logic` has its own repositories for fetching plugin implementation dependencies. If CI blocks network access, configure mirrors/caches appropriately for both scopes.

Avoid conflicting configurations that combine `dependencyResolutionManagement.repositoriesMode=FAIL_ON_PROJECT_REPOS` with a convention plugin that adds `repositories { mavenCentral() }` to every subproject. When repositories are centralized in settings, conventions must not add project-level repos.

## 22. Defaults, Overrides, and Clear Policy

### 22.1. Why can `set(17)` be overridden by a module?

In the lab:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}
~~~

This is an explicit assignment. Another module could alter the Java toolchain in a script running afterward, depending on how extensions/properties are configured. If the **team mandates** that every module target 17, enforce policy/validation checks rather than relying solely on a single assignment.

### 22.2. Exposing customizable values via an extension

In a precompiled script plugin, you can declare a managed extension:

~~~kotlin
import org.gradle.api.provider.Property

interface TeamQualityExtension {
    val testHeap: Property<String>
}

val teamQuality = extensions.create<TeamQualityExtension>(
    "teamQuality"
)
teamQuality.testHeap.convention("512m")

tasks.withType<Test>().configureEach {
    maxHeapSize = teamQuality.testHeap.get()
}
~~~

**This is an advanced fragment**, not a standalone project. It assumes the Java plugin has created `Test` tasks and `Test` is imported properly.

A module can override it:

~~~kotlin
teamQuality {
    testHeap.set("768m")
}
~~~

This is far better than hardcoding `if (project.name=="integration") ...` across projects inside the plugin. While `Property.convention(...)` supplies a clear default, watch when `.get()` is called; avoid snapshotting the value too early before the consumer has a chance to configure it.

### 22.3. Do not turn conventions into a “per-project-name exception table”

Anti-pattern:

~~~kotlin
when (project.name) {
    "api" -> { /* policy A */ }
    "app" -> { /* policy B */ }
    else -> { /* policy C */ }
}
~~~

This is a non-standalone illustrative snippet. As branches multiply, create **role-specific plugins** or expose appropriate extensions. Branching on hardcoded project names makes plugins brittle when modules are renamed.

## 23. Testing Convention Plugins: Unit, Functional, Consumer

### 23.1. Verify via a real consumer project

The sample project in sections 6–14 already acts as a natural consumer integration test:

~~~bash
gradle :api:compileJava
gradle :core:compileJava
gradle :app:run --quiet
~~~

If `:app:run` prints `Hello, Gradle!` and `javap` reports major 61, we have verified:

- The plugin ID resolves via the included build.
- The convention applies the Java toolchain/compiler release to the modules.
- Module-specific `java-library`/`application` plugins still work.
- Project dependencies compile and run properly.
- Java 17 sources execute cleanly.

### 23.2. Verify the plugin “applies only where intended”

Inspect the source scripts:

~~~text
api/build.gradle.kts  -> acme.java-conventions + java-library
core/build.gradle.kts -> acme.java-conventions + java-library
app/build.gradle.kts  -> acme.java-conventions + application
~~~

This provides clear **opt-in evidence**; another module that does not apply the plugin is not “injected” with configuration by root.

### 23.3. Gradle TestKit

For long-lived convention plugins, you can write **functional tests using Gradle TestKit**:

1. Create a temporary consumer build.
2. Write `settings.gradle.kts`/`build.gradle.kts` applying the plugin.
3. Run `GradleRunner` to test plugin resolution and configuration.
4. Assert task outputs, compiler settings, and expected failures.
5. Run tests with Configuration Cache when supported by the plugin.
6. Test both a module that applies the convention and one that does not.
7. When integrating external plugins, pin supported Gradle and JDK versions.

TestKit tests on the plugin build do not replace application integration tests, but they catch regressions whenever plugin logic changes.

### 23.4. Negative-case check

Intentionally create a `docs` module without applying `acme.java-conventions`, or add an unrelated `customTask`. It should not automatically acquire `compileJava` from root cross-project rules.

If it still does, check the root script, init scripts, or other plugins applying Java to that module; the refactoring is not finished yet.

## 24. Performance: Do Not Promise “Switching to Plugins Makes Builds Instantly Faster”

### 24.1. What can improve?

- Module scripts have less duplication and clearer responsibilities.
- Root no longer mutates `Project` objects of all modules during configuration.
- Lazy task configuration (like `configureEach`) is easier to adopt consistently.
- Better alignment with Isolated Projects and configuration optimizations per Gradle release capabilities.
- A single place to review shared defaults.
- Build logic can be tested and versioned independently.

### 24.2. Costs that still remain

- Precompiled script plugins must be **compiled** inside `build-logic`.
- When build logic changes, many consumers may need to reconfigure or recompile scripts.
- External plugin classpaths can enlarge the plugin build.
- Plugins that misuse `tasks.all`/`afterEvaluate`/`Project` accesses still cause configuration overhead.
- Configuration Cache invalidations do not vanish simply by renaming a block to a plugin.

Therefore, benchmark with the same Gradle Wrapper, JDK, tasks, and caches. Do not compare just the first two runs while build-logic compilation is warming up.

### 24.3. `configureEach` vs. `all`

Prefer:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
~~~

over the eager API:

~~~kotlin
tasks.withType<JavaCompile>().all {
    options.encoding = "UTF-8"
}
~~~

`configureEach` defers configuration until a task is realized, aiding task configuration avoidance. Avoid calls like `tasks.getByName(...)`/`tasks.create(...)` where eager behavior is unnecessary.

## 25. Common Errors and How to Fix Them

### Error 1. Plugin ID not found

~~~text
Plugin [id: 'acme.java-conventions'] was not found
~~~

Check `pluginManagement { includeBuild("build-logic") }`, the `src/main/kotlin` path, filename/plugin ID, and `build-logic` compilation logs. Do not add `version "1.0"` to an included build's plugin ID unnecessarily.

### Error 2. Writing `include(":build-logic")`

Wrong model for an included plugin build.

**Fix:** `pluginManagement.includeBuild("build-logic")`; keep `include(":api", ":core", ":app")` for main subprojects.

### Error 3. Forgetting `kotlin-dsl`

`build-logic` has `*.gradle.kts` files in `src/main/kotlin` without configuring the plugin development build.

**Fix:** Apply `` `kotlin-dsl` `` in `build-logic/build.gradle.kts`.

### Error 4. Using a plugin ID different from the filename

File is `acme.java-conventions.gradle.kts`, yet the consumer writes `id("company.java-conventions")`.

**Fix:** Align the ID with the filename/package.

### Error 5. External plugin missing from classpath

Precompiled plugin calls `id("com.vendor.plugin")`, yet `build-logic` dependencies lack the plugin implementation artifact.

**Fix:** Verify the artifact coordinates and add `implementation(...)` to the plugin build with the right version; never put `version` inside `plugins` of a precompiled script.

### Error 6. Toolchain 17 unavailable

~~~text
No matching toolchains found for languageVersion=17
~~~

**Fix:** Install an appropriate JDK 17, configure detection/provisioning properly, or check `javaToolchains`. This is not caused by root lacking `subprojects`.

### Error 7. App lacks the `run` task

`app/build.gradle.kts` applies only the Java convention without `application`.

**Fix:** Apply `id("application")` and set `application.mainClass` in app.

### Error 8. Library does not recognize `api(...)`

`:core` applies only core Java or the convention without `java-library`.

**Fix:** Apply `id("java-library")` in library modules or use a role-specific library convention.

### Error 9. Core compiles, yet app cannot find `Message`

`:core` declared `implementation(project(":api"))` even though its public return type is `Message`.

**Fix:** Use `api(project(":api"))` to expose the proper compile contract.

### Error 10. Leaving the root `subprojects` block in place

After migrating, root still configures `options.release`/Test/Java plugin across modules.

**Fix:** Delete redundant rules after verifying the plugin applies properly; avoid two config sources overriding each other.

### Error 11. Convention references `project(":other").tasks`

Reintroduces cross-project mutable state access.

**Fix:** Configure only the target project; use dependencies/variants/providers to pass artifacts or data.

### Error 12. Reading `rootProject.version` from a subproject

Can violate Isolated Projects by reading mutable state.

**Fix:** Use a Gradle property/provider/file or suitable metadata mechanism instead of accessing another `Project`.

### Error 13. Included build cannot see the `libs` catalog

`build-logic` is a separate build, so root `libs` is not automatically present.

**Fix:** Explicitly import the catalog in `build-logic` settings if needed, and note limitations of precompiled script plugin accessors.

### Error 14. `RepositoriesMode.FAIL_ON_PROJECT_REPOS` conflict

Root settings manages repositories centrally, yet the convention plugin adds `mavenCentral()` to each project.

**Fix:** Put repository policy in settings and avoid project-level repos inside the plugin.

### Error 15. Enabling Isolated Projects causes the build to fail

Other plugins or module scripts still touch mutable state of another project, or the Gradle version does not yet support the flag.

**Fix:** Inspect the version-specific error report and eliminate cross-project accesses; conventions alone do not guarantee the entire build is compatible.

### Error 16. Using `afterEvaluate` for everything

The plugin waits until the end of configuration to modify tasks, causing confusing ordering and hindering task avoidance.

**Fix:** Use `plugins.withId(...)` when reacting to other plugins, plus `tasks.named`/`configureEach`/Provider APIs.

### Error 17. Using `apply(from="...")` assuming it equals a precompiled plugin

Legacy script plugins differ in scope, caching, and testing, and lack plugin IDs, type safety, and classpath workflows.

**Fix:** For long-term shared logic, prefer precompiled or binary convention plugins.

### Error 18. Applying a library convention to an application

Gives the application unneeded publishing/library scopes and muddies roles.

**Fix:** Base Java convention + role-specific plugins.

### Error 19. Putting all dependencies in the base plugin

Every module automatically gets `implementation(project(":api"))` or JUnit unnecessarily, risking circular dependencies.

**Fix:** Keep only genuinely universal dependencies in shared conventions and leave module-specific deps in each module.

### Error 20. Concluding the plugin passes because `gradle help` passed

`gradle help` does not prove compilation, testing, or runtime behavior.

**Fix:** Build consumer modules, inspect bytecode with `javap`, check the dependency graph, and run smoke tests.

### Error 21. Comparing first-run timing and concluding it is slower

The included plugin build had no warm caches yet.

**Fix:** Separate cold builds from warm builds and benchmark under identical conditions.

### Error 22. Upgrading Gradle, JDK, and plugins at the same time

Hard to tell whether a regression came from the migration or version compatibility.

**Fix:** Refactor structure first, pin versions, check for regressions; handle upgrades in a separate step.

## 26. Eighteen Practice Exercises with Answers

### Exercise 1. Identify cross-project configuration

~~~kotlin
subprojects {
    tasks.withType<JavaCompile>().configureEach {
        options.release.set(17)
    }
}
~~~

**Answer:** The root script is configuring mutable tasks of subprojects. The recommended replacement is a convention plugin applied by each module.

### Exercise 2. Scope of the convention

The team wants Java 17 for `:api` and `:core`, but does not want the Java plugin applied to `:docs`.

**Answer:** Only `:api` and `:core` apply `acme.java-conventions`; `:docs` does not apply it unless needed.

### Exercise 3. Plugin ID from filename

The file is `build-logic/src/main/kotlin/acme.java-conventions.gradle.kts`, with no `package` declaration. What is the ID?

**Answer:** `acme.java-conventions`.

### Exercise 4. `includeBuild` or `include`?

Gradle needs to resolve the `acme.java-conventions` plugin from `build-logic`.

**Answer:** `pluginManagement { includeBuild("build-logic") }` in root settings, not `include(":build-logic")`.

### Exercise 5. Which plugin in `build-logic`?

Which plugin must `build-logic/build.gradle.kts` apply to compile precompiled Kotlin DSL scripts?

**Answer:** `` `kotlin-dsl` ``.

### Exercise 6. `api` vs. `implementation`

A public method in `:core` returns `demo.api.Message`. Which dependency scope should it use toward `:api`?

**Answer:** `api(project(":api"))` in the Java Library module.

### Exercise 7. Application plugin

`:app` applies the Java convention and has `Main.java`, yet `:app:run` does not exist.

**Answer:** Apply `id("application")` and configure `mainClass.set("demo.app.Main")`.

### Exercise 8. Java 17 compile target

The plugin has `JavaCompile.options.release.set(17)`. What is the standard class file major version for Java 17?

**Answer:** 61.

### Exercise 9. App stdout

With the runnable project intact, execute:

~~~bash
gradle :app:run --quiet
~~~

**Answer:**

~~~text
Hello, Gradle!
~~~

### Exercise 10. Does the demo's Java source require Internet access?

**Answer:** The main build has only project dependencies, so it needs no application library downloads. However, the Gradle distribution and Kotlin DSL/plugin build may need repositories/caches during initial setup.

### Exercise 11. Shared defaults with overrides

The team wants 512m test heap by default, while app integration tests need 768m.

**Answer:** The convention plugin can expose a `Property<String>` with `convention("512m")`, overridden by app via an extension; or the module can configure the specific task after applying, per team policy.

### Exercise 12. Caching

Does moving a root block into a convention plugin automatically guarantee Configuration Cache passes?

**Answer:** No. Custom tasks/actions must still satisfy Configuration Cache constraints and inputs/outputs; test with `--configuration-cache`.

### Exercise 13. Isolated Projects

A plugin applied in `:app` calls `project(":core").tasks.named(...)` to change compiler options. Is that good?

**Answer:** No. It accesses another project's mutable state; use a convention plugin applied in `:core` or an appropriate dependency/variant model instead.

### Exercise 14. `buildSrc` or `build-logic`?

A small repo has just a few custom build helpers and wants fast setup.

**Answer:** `buildSrc` may be sufficient. A repo with many modules can choose included build `build-logic` for clearer plugin boundaries; measure actual build costs.

### Exercise 15. Version catalog

Does `libs.versions.toml` automatically apply the Java plugin and Test logging to every module?

**Answer:** No. A version catalog manages aliases/versions; a convention plugin performs configuration.

### Exercise 16. Repositories

Root settings uses `FAIL_ON_PROJECT_REPOS`, while the convention plugin adds `mavenCentral()` to projects.

**Answer:** This violates the policy; keep module repositories in `dependencyResolutionManagement` in settings when centralized control is desired.

### Exercise 17. External plugin

A precompiled script plugin writes `id("com.vendor.quality") version "1.0"`. What is wrong?

**Answer:** `version` syntax is unsupported in the `plugins` block of a precompiled script plugin; add the plugin implementation artifact version to `build-logic` dependencies and apply the ID without a version.

### Exercise 18. Is migration complete?

Subprojects already apply `acme.java-conventions`, yet root still keeps `subprojects { apply(plugin="java"); ... }`.

**Answer:** Not yet. Two configuration sources still overlap; delete the old cross-project configuration after checking for regressions.

## 27. Architecture and Release Quality Checklist

| Item | Passing Criterion |
| --- | --- |
| Subproject ownership | Each module applies its own plugins and declares its own dependencies |
| Shared configuration | Convention plugin replaces root `subprojects`/`allprojects` state mutation |
| Plugin discovery | `pluginManagement.includeBuild("build-logic")` is right and plugin ID resolves |
| Build logic layout | `build-logic/settings.gradle.kts`, `build.gradle.kts`, `src/main/kotlin/*.gradle.kts` |
| Precompiled support | `kotlin-dsl` applied and suitable repositories configured |
| Java 17 | Toolchain/release/encoding set in convention and verified |
| Project roles | Libraries use `java-library`, apps use `application` |
| Compile API | `api(project(":api"))` exposes public types properly |
| Dependency graph | `:app` uses `implementation(project(":core"))` and transitive API |
| Source/run test | `:app:run --quiet` produces exact stdout |
| Task laziness | `tasks.withType.configureEach`, no unnecessary eager mutation |
| Configuration Cache | Tested explicitly with `--configuration-cache` |
| Isolated Projects | No accessing mutable `Project` state of other modules, accounting for version limits |
| External plugin deps | Implementation artifacts pinned in `build-logic` when using external plugins |
| Version catalog | Explicit import policy for included build if needed |
| Repositories | No project-level repos added against settings policy |
| Migration | Old rules removed after migrating each module and verifying regressions |
| Tests | Consumer integration/functional tests exist for the convention |
| Large projects | Split base/library/app/test conventions by role, avoiding a giant plugin |

**Conclusion:** In a **Gradle multi-project build**, using `subprojects { }` / `allprojects { }` to apply shared conventions causes hidden configuration and cross-project coupling. Moving shared logic into a **convention plugin** lets each project opt in explicitly while maintaining a single source of truth for Java toolchain/compile/test configuration, paving the way for testability, lazy configuration, and better compatibility with **Isolated Projects**. The complete model: **root settings declares topology and plugin resolution; `build-logic` defines conventions; each module applies its plugins and declares its own dependencies and role**.

## 28. Official Reference Documentation

- [Gradle — Sharing Build Logic Between Subprojects](https://docs.gradle.org/current/userguide/sharing_build_logic_between_subprojects.html) — `buildSrc`/`build-logic` and guidance to avoid `subprojects`/`allprojects`.
- [Gradle — Convention Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_convention.html) — purpose and implementation of conventions.
- [Gradle — Precompiled Script Plugins](https://docs.gradle.org/current/userguide/implementing_gradle_plugins_precompiled.html) — `kotlin-dsl`, plugin IDs from filenames, external plugin classpaths.
- [Gradle — Isolated Projects](https://docs.gradle.org/current/userguide/isolated_projects.html) — constraints, caveats, and migrating away from cross-project access.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html) — task/plugin requirements and checking cache reuse.
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html) — settings `include`, project paths, and dependencies.
- [Gradle — Composite Builds](https://docs.gradle.org/current/userguide/composite_builds.html) — included builds and build-logic boundaries.
- [Gradle — Plugins](https://docs.gradle.org/current/userguide/plugins.html) — core vs. community vs. custom plugins, plugin resolution.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html) — `configureEach` and lazy tasks.
- [Gradle — Java Library Plugin](https://docs.gradle.org/current/userguide/java_library_plugin.html) — API/implementation scopes and consumer variants.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html) — `run`, `mainClass`, distribution tasks.
- [Gradle — Toolchains](https://docs.gradle.org/current/userguide/toolchains.html) — Java `languageVersion` and compiler release.
- [Gradle — Version Catalogs](https://docs.gradle.org/current/userguide/version_catalogs.html) — TOML structure and catalog scopes.
- [Gradle — Testing Plugins](https://docs.gradle.org/current/userguide/testing_gradle_plugins.html) — Gradle TestKit/functional tests.