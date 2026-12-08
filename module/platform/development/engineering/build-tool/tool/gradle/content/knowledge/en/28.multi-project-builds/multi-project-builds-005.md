# Sharing Configuration with `allprojects`, `subprojects`, and Their Limitations in Gradle

## 1. Why Does a Multi-Project Build Need to Share Configuration?

A Java application can be split into multiple modules: `:core` holding the domain model, `:app` holding the main program, `:data` accessing the database. Modules often share several common conventions: `group`, `version`, Java release, repositories, and test configuration. Copying an identical configuration block into every `build.gradle` increases the risk of version drift, makes bulk edits difficult, and easily causes errors when adding new modules.

Gradle provides long-standing APIs for configuring multiple `Project`s from a single place:

- **`allprojects { ... }`**: applies an action to the **receiving `Project`** and **every subproject beneath it**.
- **`subprojects { ... }`**: applies an action to **subprojects beneath the receiving `Project`**, **excluding** that `Project` itself.

This is a form of **cross-project configuration** (configuring one `Project` from another). It is convenient for small projects and for reading legacy build scripts, yet carries **limitations regarding coupling, configuration order, reusability, Isolated Projects, and scalability**. Current Gradle documentation **prefers convention plugins** over `allprojects`/`subprojects` blocks for long-term build logic sharing.

**Learning outcomes:** after this lesson, you will be able to distinguish the scope of the two APIs; run a multi-project Gradle Java 17+ build with `:core` and `:app`; know when a plugin callback is necessary; explain why `repositories` or `implementation` cannot simply be injected indiscriminately into every project; identify cross-project errors; and migrate configuration into a reusable **precompiled convention plugin in Groovy DSL**.

> This lesson uses Gradle Groovy DSL (`settings.gradle`, `build.gradle`), Java 17+, and the Gradle Wrapper. Fragments labeled “alternative option” must not be pasted on top of the main example. To keep the example self-contained, the Java baseline requires no external libraries.

## 2. Understanding Project Structure Before Discussing `allprojects`

A **Gradle build** has a root project and subprojects declared via `include` in `settings.gradle`. For example:

```groovy
rootProject.name = 'sharing-config-lab'
include 'core', 'app'
```

Logical project graph:

```text
:                 root project: sharing-config-lab
├── :core         child project
└── :app          child project
```

The **project paths** are `:`, `:core`, and `:app`. They are **different** from task paths, such as `:core:compileJava` or `:app:run`.

The root project is not “a global configuration without a project”. It also has a `Project`, `build.gradle`, tasks, extensions, and can have source code; however, many multi-project builds use root solely for coordination and do not compile Java at root.

### 2.1. Exact scope

Suppose the block is placed in **root `build.gradle`**:

| API | Root `:` | `:core` | `:app` |
| --- | --- | --- | --- |
| `allprojects { ... }` | Yes | Yes | Yes |
| `subprojects { ... }` | No | Yes | Yes |
| Direct configuration outside any block | Yes | No | No |

If you only have a **single-project build** with no subprojects, `allprojects` still runs for the current project; `subprojects` has no projects to apply to.

**Note:** this is scoped to the **receiving `Project`**. Calling `subprojects { ... }` from an intermediate project selects only descendants of that project, not sibling branches or root. The `childProjects` property returns **direct children**, unlike `subprojects` (all subprojects beneath the project in question).

### 2.2. With nested projects

```groovy
rootProject.name = 'nested-example'
include 'services:api', 'services:worker', 'libraries:common'
```

Part of the project tree:

```text
:
├── :services
│   ├── :services:api
│   └── :services:worker
└── :libraries
    └── :libraries:common
```

From root, `subprojects` includes all projects beneath it, including intermediate project `:services` and deep project `:services:api`; root `:` is excluded. `allprojects` adds root as well. Do not equate folder names with `Project` relationships if `projectDir` has been remapped.

### 2.3. Multi-project build vs. composite build

`include 'core', 'app'` creates subprojects within one build. Meanwhile, `includeBuild('build-logic')` or `includeBuild('../shared-lib')` brings in a separate **included build**. An `allprojects { ... }` block in the root build **does not automatically propagate into projects of an included build**, because they belong to a different build boundary.

This is an important distinction when a team extracts build logic into `build-logic`: shared configuration must be packaged as a plugin and applied, rather than expecting root `subprojects` to reach into the included build.

## 3. The `allprojects` API: Root and All Descendants

Example in root `build.gradle`:

```groovy
allprojects {
    group = 'org.example.school'
    version = '1.0.0'
}
```

Gradle sets `group` and `version` on **root** and **every subproject** in the build tree under root. This is a “short and runnable” example suitable for learning the API.

**Each closure executes with the target project as its delegate/target.** Here `group = ...` assigns a property on the project currently being configured, not a global variable and not always the root group.

When a subproject overrides it:

```groovy
// File: app/build.gradle, after root has set the convention.
version = '2.0.0'
```

`:app` can have its own version. However, mutating logic spread across multiple project scripts easily causes confusion over ordering and ownership. Establish a clear policy: whether shared values are **defaults** or **mandatory**, which modules may override them, and where.

### 3.1. `allprojects` does not know which plugins belong where

An anti-pattern:

```groovy
// ANTI-PATTERN: applies Java to root and every module.
allprojects {
    apply plugin: 'java'
}
```

This gives root (even if it only acts as an aggregator) `compileJava`, `jar`, `test`, etc.; a docs-only `:docs` module also gets turned into a Java module. The build ends up with unnecessary tasks and outputs.

**Distinction:** `allprojects` only determines **scope**. It does **not** filter module kinds; if `apply plugin: 'java'` is inside it, Gradle applies that plugin to every target project.

### 3.2. Conditional configuration based on plugins

To affect `JavaCompile` only where the **Java plugin is already present**:

```groovy
allprojects {
    plugins.withId('java') {
        tasks.withType(JavaCompile).configureEach {
            options.release = 17
        }
    }
}
```

`plugins.withId('java')` runs the callback when the `java` plugin is applied, including transitively via `application` or `java-library`. That avoids assuming the `java` extension/tasks exist before the plugin is applied.

However, **even with a callback**, the block remains **cross-project configuration** when root configures subprojects. It addresses **plugin-order** risk, yet does **not** remove coupling or automatically make the code compatible with **Isolated Projects**.

## 4. The `subprojects` API: All Subprojects Excluding Root

Example placed in root `build.gradle`:

```groovy
subprojects {
    repositories {
        mavenCentral()
    }

    plugins.withId('java') {
        tasks.withType(JavaCompile).configureEach {
            options.release = 17
        }
    }
}
```

Only `:core` and `:app` receive the configuration if the build has those two modules. Root does not receive the repository or `JavaCompile` rules from this block.

**Pros when first learning:** easy to see the difference between root and subprojects; less syntactic repetition for a small build. **Trade-off:** each module has to know what rules root injected, so reading a module's own build script no longer reveals its full behavior.

### 4.1. Do not force every module to use the same plugins

An easy-to-write root script with consequences:

```groovy
// ANTI-PATTERN when modules have different roles.
subprojects {
    apply plugin: 'java'
    apply plugin: 'maven-publish'
}
```

Behavior:

- Modules using `application` or `java-library` have the Java plugin applied redundantly (Gradle plugin application is idempotent at the plugin level), yet root is still **moving plugin decisions elsewhere**.
- Docs-only, Gradle platform/BOM, native, or custom-plugin modules gain unneeded capabilities.
- Publishing modules may get unintended publications configured or logic triggered prematurely.
- Which plugin applied first or which callback fired first becomes a debugging problem.

**Recommendation:** let each subproject **declare its own plugins** inside `plugins { }`, or use a clearly named convention plugin applied in the appropriate modules. Root does not need to implicitly control every plugin.

### 4.2. `plugins { }` syntax vs. `apply plugin`

In `app/build.gradle`:

```groovy
plugins {
    id 'application'
}
```

This is the **Plugins DSL**, which runs in the Gradle-designated section of the script. You **cannot** arbitrarily place `plugins { id 'java' }` inside root `subprojects { }` and expect it to behave like a top-level plugins block.

In root cross-project configuration, the imperative syntax commonly seen is:

```groovy
subprojects {
    apply plugin: 'java'
}
```

Yet this injection is precisely what this lesson examines the limitations of—not the default pattern for long-term projects.

## 5. Complete Lab: Root Sharing Configuration with `core` and `app`

This is a multi-project build **runnable on Java 17+**. Root **does not** apply the Java plugin; `core` uses `java-library`, and `app` uses `application`. Each module explicitly declares its plugin; root sets `group`/`version`/`repositories` and Java release for modules that have applied the Java plugin.

### 5.1. Directory tree

```text
sharing-config-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── core/
│   ├── build.gradle
│   └── src/main/java/example/core/Greeting.java
└── app/
    ├── build.gradle
    └── src/main/java/example/app/Main.java
```

`gradlew`/`gradlew.bat` and `gradle/wrapper/...` must exist from project initialization or be generated via `gradle wrapper` with a compatible Gradle version; they are not auto-created merely by writing `settings.gradle`. Use the pinned Gradle Wrapper for the team/CI and a JDK 17+ supporting that Gradle version.

### 5.2. Root `settings.gradle`

```groovy
rootProject.name = 'sharing-config-lab'
include 'core', 'app'
```

`include` **defines build membership**. It is **different** from `subprojects { }`: a block in `build.gradle` will not create `:core` if settings has not included that project.

### 5.3. Root `build.gradle`

```groovy
allprojects {
    group = 'org.example.school'
    version = '1.0.0'
}

subprojects {
    repositories {
        mavenCentral()
    }

    plugins.withId('java') {
        tasks.withType(JavaCompile).configureEach {
            options.release = 17
        }
    }
}
```

This is the **complete root `build.gradle`** for the lab:

- `allprojects` sets `group`/`version` for root, `core`, and `app`.
- `subprojects` gives `mavenCentral()` to `core` and `app`, not to root.
- `plugins.withId('java')` configures `JavaCompile` **only after the Java plugin is present**, avoiding premature task/extension access.
- `tasks.withType(JavaCompile).configureEach` lazily configures `JavaCompile` tasks in the target project, including `main`/`test` source sets if present.
- `options.release=17` targets Java 17 language level, bytecode, and exposed Java SE APIs; it **does not provision JDK 17 by itself**, so a compiler new enough to understand `--release 17` is required.
- There is no `plugins { id 'java' }` at root: root does not get `:jar` or `:compileJava`.

Because this lab has no external Maven libraries, the Maven Central configuration is not used to download external JARs yet; it still accurately illustrates where repositories apply.

### 5.4. `core/build.gradle`

```groovy
plugins {
    id 'java-library'
}
```

`java-library` brings in the Java plugin; thus root's `plugins.withId('java')` callback configures `:core`'s `JavaCompile` tasks. Core is a library, has no `main()`, and does not need the Application plugin.

### 5.5. `core/src/main/java/example/core/Greeting.java`

```java
package example.core;

public record Greeting(String recipient) {
    public String text() {
        return "Hello, " + recipient + "!";
    }
}
```

`record` is an official feature since Java 16, valid on Java 17. Place the file in the standard `src/main/java` source root so `:core:compileJava` generates bytecode `example/core/Greeting.class`.

### 5.6. `app/build.gradle`

```groovy
plugins {
    id 'application'
}

dependencies {
    implementation project(':core')
}

application {
    mainClass = 'example.app.Main'
}
```

`implementation project(':core')` is a **dependency between Gradle projects**. It exposes `:core`'s classes/artifacts to `:app` at compile/runtime, and Gradle knows which tasks to run per the dependency graph. This is the right way to **link modules**, without needing root to force task order via `evaluationDependsOn`.

### 5.7. `app/src/main/java/example/app/Main.java`

```java
package example.app;

import example.core.Greeting;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        String who = args.length == 0 ? "Gradle" : args[0];
        System.out.println(new Greeting(who).text());
    }
}
```

App uses `Greeting` from core via the declared project dependency. The code **does not depend on `build/` output paths** or root running first. It uses Java classes from the classpath assembled by Gradle.

### 5.8. Build commands and stdout

Linux/macOS:

```bash
./gradlew projects --console=plain
./gradlew :core:compileJava --console=plain
./gradlew :app:run --quiet
./gradlew :app:run --args="Team" --quiet
./gradlew :app:build --console=plain
```

Windows PowerShell:

```powershell
.\gradlew.bat projects --console=plain
.\gradlew.bat :core:compileJava --console=plain
.\gradlew.bat :app:run --quiet
.\gradlew.bat :app:run --args="Team" --quiet
.\gradlew.bat :app:build --console=plain
```

**Exact stdout of the Java program when running the two `:app:run` commands separately:**

With no arguments:

```text
Hello, Gradle!
```

With `--args="Team"`:

```text
Hello, Team!
```

Those are **two separate runs**, not one run printing two lines. The `projects` command lists the project structure; `:app:build` and `:core:compileJava` print Gradle task logs depending on version/caches, with no Java stdout of their own.

**Run prerequisites:** valid Gradle Wrapper, compiler JDK supporting `--release 17`, accurate file/package layout. If Gradle runs on JDK 17 or a newer supported version, the lab needs no Maven dependencies and can even run offline once the Wrapper distribution is ready.

### 5.9. Verifying application scope

- Run `./gradlew :app:tasks`: because of the Application plugin, `run` is present.
- Run `./gradlew :core:tasks`: has `java-library` tasks, **not** `run`.
- Run `./gradlew :tasks` at root: no root `:run` or `:jar` because root does not apply the Java or Application plugin.
- `allprojects` sets `group='org.example.school'` and `version='1.0.0'` on all three projects, yet each module's Java outputs remain under `core/build` or `app/build`, not aggregated at root.
- `:app:run` automatically uses the `:core` project dependency, not because `subprojects` created a dependency.

A metadata-printing snippet for learning can be **temporarily** added to root `build.gradle`:

```groovy
tasks.register('showRootCoordinates') {
    def rootGroup = project.group.toString()
    def rootVersion = project.version.toString()
    doLast {
        println "root: " + rootGroup + ":" + rootVersion
    }
}
```

Command `./gradlew -q showRootCoordinates` prints:

```text
root: org.example.school:1.0.0
```

The task uses only **two Strings captured during configuration** inside the action; it does not access `project`/`rootProject` inside `doLast`. This fragment is an **independent extension for observation**, unnecessary for the two Java runs.

## 6. Common Misconception: Task Selectors Are Not the `subprojects` API

From root, the command:

```bash
./gradlew test
```

selects the `test` task in subprojects that have that task, following Gradle's **task selector rules**. This does not happen because root `subprojects { }` created a test task; the Java plugins inside the subprojects created `test`.

When targeting a specific module:

```bash
./gradlew :core:test
./gradlew :app:test
./gradlew :app:run
```

`./gradlew :app:run` still pulls required core tasks via **task dependencies**, without gratuitously running every task in core. `./gradlew :core:build` does not build app simply because app depends on core; the dependency direction is `app → core`, not the reverse.

Do not use `subprojects { task 'test' ... }` just to run all tests: Java plugins already define test tasks, and Gradle task selectors/lifecycles let you choose the right scope.

## 7. Limitation 1: Project Coupling and Cross-Project Configuration

**Project coupling** occurs when one project's configuration reads or mutates the build model state of another project instead of letting each project define itself. Root injecting:

```groovy
subprojects {
    repositories {
        mavenCentral()
    }
}
```

is a mild form of coupling: `:core`'s logic actually lives in root. As projects grow, riskier examples emerge:

```groovy
// ANTI-PATTERN: root configures tasks of a specific project.
project(':app') {
    tasks.named('run') {
        // Hard to trace when plugin is not applied yet / task does not exist.
    }
}
```

The issue is not that every cross-project operation is always broken or forbidden by Gradle in traditional mode. The issue is that they create **implicit dependencies** between root evaluation timing, child plugin application, subproject scripts, and other callbacks. Projects stop being truly independent.

Consequences:

1. **Hard-to-read build scripts:** reading `app/build.gradle` alone misses rules affecting app.
2. **Hard-to-localize edits:** changing root forces all subprojects to reconfigure and can break unrelated modules.
3. **Hard to switch plugins by module type:** a large block full of `if (project.name == ...)` quickly becomes name-based special-casing.
4. **Reduced optimization potential:** Gradle struggles to configure projects in parallel and isolate them in modern build modes.
5. **Hard-to-test build logic:** logic depends on root/other projects rather than being a standalone plugin you can test, version, and reuse.

### 7.1. Do not read another project's data inside a task action

An anti-pattern risky for **Configuration Cache**:

```groovy
// ANTI-PATTERN: task action captures/reads live Project state.
tasks.register('showOtherVersion') {
    doLast {
        println project(':core').version
    }
}
```

Reading `project(':core')` from an execution-time task action accesses the live Gradle `Project` model and violates how Gradle Configuration Cache serializes/restores task state. If a task needs version info, model the input with `Property` / `Provider` or capture an immutable `String` during configuration—never use a `Project` object inside a task action.

In the section 5 lab, `showRootCoordinates` captures Strings before `doLast` specifically to avoid this mistake.

### 7.2. Subproject dependencies are not that kind of bad coupling

```groovy
dependencies {
    implementation project(':core')
}
```

is a **declared project dependency**, completely distinct from root directly mutating `:core`'s tasks or extensions. It gives Gradle the facts needed to construct classpaths and task ordering; that is the recommended multi-project model. **Do not remove declared project dependencies just to avoid cross-project configuration.**

## 8. Limitation 2: Plugin Lifecycle and Evaluation Order

### 8.1. The `java` extension does not exist if the plugin has not been applied

Anti-pattern:

```groovy
// ANTI-PATTERN: does not guarantee every module has the Java extension.
subprojects {
    java {
        toolchain {
            languageVersion = JavaLanguageVersion.of(17)
        }
    }
}
```

If a `:docs` module does not apply the Java plugin, or if the root action executes before the Java extension is created, this fails with an error such as `Could not find method java()` or a missing extension.

**Short-term fix while keeping cross-project configuration:**

```groovy
subprojects {
    plugins.withId('java') {
        java {
            toolchain {
                languageVersion =
                    JavaLanguageVersion.of(17)
            }
        }
    }
}
```

The callback waits for the Java plugin, so the Java extension is present. However, this configuration actually requires a **JDK 17 toolchain** for modules with the Java plugin; without a matching JDK and provisioning source, the build can fail. It is an **alternative** to the lab's `options.release = 17`, not automatically identical to the Java release option.

### 8.2. `afterEvaluate` is usually not a good fix

Some older builds write:

```groovy
// ANTI-PATTERN: deferring everything to dodge plugin order.
subprojects {
    afterEvaluate {
        tasks.named('compileJava') {
            options.release = 17
        }
    }
}
```

If a project has no `compileJava`, the task lookup fails. If projects evaluate in a different order, callbacks may register too late. With Configuration Cache/Isolated Projects, listeners/callbacks depending on build-wide state introduce extra risk and cost.

Prefer:

- `plugins.withId('java')` when you genuinely need to configure after a plugin is applied.
- `tasks.withType(JavaCompile).configureEach` to configure lazily by task type.
- A **convention plugin** applied in the target project to both declare the plugin dependency clearly and avoid root injecting state.

### 8.3. Plugins DSL is not an arbitrary imperative statement

In `app/build.gradle`, `plugins { id 'application' }` is a top-level plugin declaration. Inside root `subprojects { ... }`, you **cannot** write a top-level `plugins { }` block per child. Choose project plugins by declaring them in each build script or applying a dedicated convention plugin there.

## 9. Limitation 3: Configuration Cache Is Not Isolated Projects

This is frequently oversimplified. **Configuration Cache** and **Isolated Projects** are related, yet they are not the same feature.

| Aspect | Configuration Cache | Isolated Projects |
| --- | --- | --- |
| Goal | Store/reuse the configured task graph across builds to skip the configuration phase. | Isolate `Project` state, enabling safer and parallel configuration of multiple projects. |
| Common violations | Task actions capturing `Project`/`Gradle`/`Settings` or live mutable state; incompatible build listeners. | Project A mutating/reading mutable state of Project B, e.g., root `allprojects`/`subprojects` injection. |
| Cross-project config | **Do not assume every such block is always rejected by standard Configuration Cache.** Test the actual build logic. | Root injection into child projects is **incompatible** with project isolation requirements. |
| Preferred fix | Lazy Providers/Properties, task inputs/outputs, avoid capturing `Project` at execution. | Convention plugins applied at each target project; state-isolating lifecycle callbacks for special cases. |

Gradle documentation on **Isolated Projects** explicitly states that root `allprojects { ... }` or `subprojects { ... }` blocks configuring subprojects are invalid under that model. Replacing them with convention plugins solves this because **each project applies the plugin to itself**.

**Do not claim “enabling `--configuration-cache` breaks every `allprojects` block”**: verify with the actual command and error report. Even when Configuration Cache succeeds, root injection still carries coupling and scalability drawbacks.

### 9.1. Testing Configuration Cache

In the lab:

```bash
./gradlew :app:run --configuration-cache --quiet
./gradlew :app:run --configuration-cache --quiet
```

Both runs print `Hello, Gradle!` if Gradle and the task plugins support Configuration Cache. On the first run, Gradle computes/stores the cache entry; on the second, it can reuse it if inputs have not changed. A cache hit is not an “absolute guarantee” across every environment or Gradle version.

If errors/warnings appear, read Gradle's report; do not “fix” it by blindly changing warning modes or disabling safeguards when CI intends to rely on Configuration Cache.

### 9.2. Isolated Projects requires a different structure

This is an **architectural description**, not advice to flip that flag on the cross-project lab and expect a PASS by default. Gradle docs note:

- Root `allprojects` / `subprojects` configuring child projects causes isolation violations.
- Default solution: **package logic into a project convention plugin** and apply it from each module's own `build.gradle`.
- Certain settings-level injection cases can use `gradle.lifecycle.beforeProject` **state-isolating callbacks** instead of root config, though plugin resolution/classpath and Gradle-version specifics must be understood.
- Isolated Projects still has its own implementation limitations; do not assume every third-party plugin supports it yet.

Therefore, migrating to convention plugins is a **long-term design decision**, not just a workaround for a new flag.

## 10. Limitation 4: Repositories and Dependency Management

### 10.1. Project repositories are not plugin repositories

Traditional root injection:

```groovy
subprojects {
    repositories {
        mavenCentral()
    }
}
```

adds a **repository for subproject dependencies**. It **does not** replace `pluginManagement.repositories` used for `plugins { }`, does not alter repositories of included builds, and does not add Maven Central to root.

If an organization wants every module to share the same repository list **and forbid local repository additions**, Gradle supports **settings-level** `dependencyResolutionManagement`.

**Alternative replacing root repository injection**:

```groovy
// settings.gradle
dependencyResolutionManagement {
    repositoriesMode.set(
        org.gradle.api.initialization.resolve.RepositoriesMode.FAIL_ON_PROJECT_REPOS
    )
    repositories {
        mavenCentral()
    }
}
```

Here the snippet goes into `settings.gradle` (keeping the existing `include` and `rootProject.name` lines) while **removing** `repositories { mavenCentral() }` from root's `subprojects` block. Keeping both triggers an error under `FAIL_ON_PROJECT_REPOS` when a project/plugin adds a repository—which is the intended enforcement.

Other `RepositoriesMode` options prioritize settings or project repositories differently; choose according to policy rather than assuming every build should behave identically. **Do not treat `dependencyResolutionManagement` as a way to distribute `implementation` dependencies to all modules**: it only specifies where to fetch dependencies, not which libraries to declare.

### 10.2. Do not inject `implementation` into every project

Anti-pattern:

```groovy
// ANTI-PATTERN: not every module needs the same library.
subprojects {
    dependencies {
        implementation 'com.google.guava:guava:33.3.1-jre'
    }
}
```

This creates at least two issues:

1. The `implementation` configuration **exists only when an appropriate plugin** creates it; docs-only or Java-platform modules may not have it.
2. Even when the configuration exists, forcing a dependency onto every module bloats classpaths, obscures which modules actually use the library, and increases coupling.

Better approaches:

- Dependencies needed by **module role** belong in the corresponding convention plugin (e.g., `java-library-conventions`, `application-conventions`).
- Module-specific dependencies are declared directly in `app/build.gradle` or `core/build.gradle`.
- Consistent versions are managed via **version catalogs** or dependency constraints/platforms/BOMs; version alignment **does not require** injecting the dependency into every project.

## 11. Limitation 5: Modifying Project Configuration Is Not How You Control the Task Graph

Some try to create a root task to “build all subprojects” by looking up tasks during configuration or invoking other tasks inside `doLast`. That is brittle in multi-module builds.

Avoid:

```groovy
// ANTI-PATTERN: manually invoking tasks/Gradle builds inside a task action.
tasks.register('runEverything') {
    doLast {
        // Never invoke the Gradle task graph by calling another task's action.
    }
}
```

Use **declared dependencies / lifecycle tasks**. For instance, to aggregate builds across Java modules, the Gradle task selector from root:

```bash
./gradlew build --console=plain
```

selects `build` across eligible projects in selector scope. Or run explicitly:

```bash
./gradlew :core:build :app:build --console=plain
```

If you need a uniquely named root aggregate task, declare dependencies using **task paths** at root:

```groovy
tasks.register('assembleProduct') {
    group = 'build'
    description = 'Builds core and app artifacts.'
    dependsOn ':core:assemble', ':app:assemble'
}
```

This is an **extension** for the lab, not a source of shared configuration. It creates explicit task dependencies without requiring root to directly read or mutate subproject tasks. When running `:assembleProduct`, Gradle executes required tasks via the graph, not because subprojects sit in a loop.

**Note:** `dependsOn` does not guarantee a fixed sibling ordering between `core` and `app` if no graph dependency exists between them. In the lab, `:app` already declares `implementation project(':core')`, so artifacts needed from `core` are wired properly.

## 12. The Modern Solution: Convention Plugins Instead of Root Injection

For a group of Java modules, create a **convention plugin** so each project **explicitly applies** shared rules. Official Gradle documentation recommends convention plugins over `allprojects`/`subprojects` for organizing shared build logic.

Two common locations:

- `buildSrc/`: simple, automatically placed on the build classpath; edits here can invalidate many project configurations.
- An **included build** `build-logic/`: suited for larger multi-project builds, offering a cleaner build logic boundary and splitting into reusable plugins.

The next example is a **complete migration** from the section 5 lab to `build-logic` using a **precompiled Groovy script plugin**, requiring no external Java library module.

### 12.1. Post-migration structure

```text
sharing-config-lab/
├── settings.gradle
├── build.gradle                   (root: no more injection)
├── gradlew
├── gradle/wrapper/...
├── build-logic/
│   ├── settings.gradle
│   ├── build.gradle
│   └── src/main/groovy/
│       └── java-conventions.gradle
├── core/
│   ├── build.gradle
│   └── src/main/java/example/core/Greeting.java
└── app/
    ├── build.gradle
    └── src/main/java/example/app/Main.java
```

Keep **both Java files** from sections 5.5 and 5.7 unchanged. After migrating, build scripts must be **replaced in place**—do not layer old root injection on top of the new convention plugin, or it becomes hard to tell which rule takes effect.

### 12.2. Replace root `settings.gradle`

```groovy
pluginManagement {
    includeBuild('build-logic')
}

rootProject.name = 'sharing-config-lab'
include 'core', 'app'
```

`pluginManagement.includeBuild('build-logic')` makes plugins provided by the included build available via `plugins { id '...' }` in subprojects. It **does not** turn `build-logic` into subproject `:build-logic` and does not let root `allprojects` configure the included build.

### 12.3. `build-logic/settings.gradle`

```groovy
rootProject.name = 'build-logic'
```

### 12.4. `build-logic/build.gradle`

```groovy
plugins {
    id 'groovy-gradle-plugin'
}

repositories {
    gradlePluginPortal()
    mavenCentral()
}
```

`groovy-gradle-plugin` supports **precompiled Groovy script plugins**. The file `java-conventions.gradle` inside `src/main/groovy/` compiles into a plugin with ID **`java-conventions`**. For core Gradle plugins, no extra plugin dependency is required in `build-logic`.

If the convention needs a **third-party plugin**, add the plugin artifact to `build-logic`'s dependencies and apply it inside the precompiled plugin per Gradle docs; do not just drop a versioned `plugins { id ... version ... }` into a precompiled script.

### 12.5. `build-logic/src/main/groovy/java-conventions.gradle`

```groovy
plugins {
    id 'java'
}

group = 'org.example.school'
version = '1.0.0'

repositories {
    mavenCentral()
}

tasks.withType(JavaCompile).configureEach {
    options.release = 17
}
```

This is the **complete content** of the precompiled convention plugin for the lab:

- It applies the **Java plugin** to whichever project **explicitly applies `java-conventions`**.
- It sets `group`/`version` on that project.
- It adds Maven Central to that project, without touching root or mutating other projects' configs.
- It sets Java release on that project's `JavaCompile` tasks via lazy `configureEach`.
- It avoids `rootProject { }`, `subprojects { }`, reading `project(':core')`, or cross-project callbacks.

If you later adopt `dependencyResolutionManagement { repositoriesMode = FAIL_ON_PROJECT_REPOS }` in settings, **remove the `repositories { mavenCentral() }` block from the convention plugin** and declare repositories once in settings. These are **two different repository management choices** and must not be combined in strict mode.

### 12.6. Replace root `build.gradle`

The root build script no longer contains `allprojects`/`subprojects` blocks. It can remain empty (just a comment line) or hold root-only lifecycle tasks. For example:

```groovy
// Root project intentionally has no cross-project configuration.
```

Root now receives no `group`/`version` from the convention plugin. If publishing a root artifact genuinely requires those values, configure root separately or create a root-specific plugin. Do not assume replacing injection keeps every piece of root metadata intact.

### 12.7. Replace `core/build.gradle`

```groovy
plugins {
    id 'java-library'
    id 'java-conventions'
}
```

`java-library` adds library-specific behavior (such as the `api` dependency bucket), while `java-conventions` applies shared Java conventions. Applying `java` via the convention while `java-library` already applies Java does not create two Java compilers; Gradle plugin application is idempotent.

### 12.8. Replace `app/build.gradle`

```groovy
plugins {
    id 'application'
    id 'java-conventions'
}

dependencies {
    implementation project(':core')
}

application {
    mainClass = 'example.app.Main'
}
```

App retains its project dependency and entry point, while shared Java release/repositories/coordinates come from the convention plugin. Each module applies only the plugins it needs. If a `:docs` module without Java is added, simply **omit `java-conventions`** and it will not be “Java-ized”.

### 12.9. Run and verify output after migration

```bash
./gradlew :app:run --quiet
./gradlew :app:run --args="Team" --quiet
./gradlew :core:compileJava --console=plain
./gradlew :app:build --console=plain
```

The output of the two `:app:run` commands remains respectively:

```text
Hello, Gradle!
Hello, Team!
```

When configured properly, application behavior is unchanged, while build logic is now **applied per module**. Additional items to QA during migration: project `group`/`version`, repository policy, task flags, and CI compatibility. Do not claim every migration preserves behavior if the original config relied on ordering or root-specific settings.

## 13. When Are `allprojects`/`subprojects` Still Used?

Not every `allprojects`/`subprojects` block in an existing build must be deleted immediately. They are useful when:

- Reading or maintaining a legacy multi-project build before planning a migration.
- Quickly testing a temporary change in a small build with understood scope and no Isolated Projects requirement.
- Setting a couple of simple immutable coordinates/defaults with one clear owner, where plugin setup cost temporarily outweighs benefits.

However, consider migrating when:

- There are multiple module types (Java libraries, applications, platforms, Android, Kotlin, docs, etc.).
- Blocks begin accumulating `project.name` conditionals, `afterEvaluate`, cross-task lookups, or per-module dependencies.
- A module cannot be understood by reading its own build script to see which plugins/compilers it uses.
- You want reusable, versioned, testable build logic.
- You need Isolated Projects or want to optimize multi-project configuration.
- Repository/security policy requires settings-level enforcement.
- IDE/CI repeatedly hits plugin-order or invalid task/extension errors.

**Pragmatic rule:** brief, clear shared defaults can serve as a starting point; long-lived logic should become an explicitly applied plugin. Avoid creating “one-line micro-plugins” purely for form, yet never let root become a thousand-line script silently steering every module.

## 14. Comparison of Options

| Criterion | `allprojects` | `subprojects` | Convention Plugin |
| --- | --- | --- | --- |
| Does root receive config? | Yes, if called from root. | No, if called from root. | Only if root applies it itself. |
| Which modules receive logic? | Every project in scope. | All descendants in scope. | Projects that apply the plugin. |
| Ease of getting started? | Very easy. | Very easy. | Requires setting up `build-logic`/`buildSrc` first. |
| Clear separation of concerns? | Low as rules grow. | Low as rules grow. | High; plugin name expresses capability. |
| Supports diverse module types? | Must write conditionals manually. | Must write conditionals manually. | Can split Java/application/publishing conventions. |
| Coupling between `Project` models? | Yes, when root injects children. | Yes, when root injects children. | Not required; plugin configures the target project itself. |
| Isolated Projects | Root injection into children is incompatible. | Root injection into children is incompatible. | Gradle-recommended approach. |
| Reuse across builds | Root script hard to reuse as-is. | Root script hard to reuse as-is. | Plugins can live in an included build and be reused. |
| Testing build logic | Hard to isolate. | Hard to isolate. | Logic can be tested/versioned as a plugin. |
| Plugin-order risk | Easy to hit if accessing extensions early. | Easy to hit if accessing extensions early. | Usually clearer when plugin applies its own dependencies. |

## 15. Troubleshooting: Common Errors and Fixes

| Symptom | Possible Cause | How to Verify and Fix |
| --- | --- | --- |
| Root has unexpected `:jar` | Placed `apply plugin: 'java'` in `allprojects`. | Configure Java only on appropriate subprojects; do not apply to root if unnecessary. |
| `Could not find method java()` | `java` extension not created yet or module lacks Java plugin. | Ensure plugin is applied; use `plugins.withId('java')` or a convention plugin. |
| `Could not find method implementation()` | Dependency bucket not created by a plugin or wrong module type. | Stop injecting into every module; declare proper scope after plugin application. |
| Task `compileJava` does not exist | Module does not apply the Java plugin. | Check `:module:tasks`; do not make assumptions at root. |
| `allprojects` gives docs module Java tasks | Applied Java plugin too broadly. | Switch to an opt-in convention plugin. |
| New module does not receive config | Missing `include` in settings, or lives in a separate included build. | Run `./gradlew projects` and check build boundaries. |
| `:app` fails importing `Greeting` | Missing `implementation project(':core')` or wrong file/package. | Check `app/build.gradle`, source layout, `:core:compileJava`. |
| `--release 17 not supported` | Compiler is too old. | Use a newer JDK or configure valid toolchain/resolver. |
| `repositoriesMode FAIL_ON_PROJECT_REPOS` fails | Root/subproject/convention plugin still adds project repositories. | Move repositories to settings and remove injection. |
| Build fails with `--configuration-cache` | Task action captures live `Project`, listeners, or unsupported plugins. | Read report, fix specific incompatibility; do not assume it's only `allprojects`. |
| Isolated Projects reports coupling | Root touches child state via `subprojects`/`allprojects`. | Use convention plugins or supported state-isolating callbacks. |
| `java-conventions` plugin not found | Missing `pluginManagement.includeBuild('build-logic')`, wrong file path/ID, uncompiled `build-logic`. | Check section 12 layout, plugin ID from filename, settings. |
| `groovy-gradle-plugin` produces no plugin | File placed outside `src/main/groovy` or `build-logic` is not an included plugin build. | Fix file path and plugins block, re-run Gradle. |
| App `run` works yet build fails on JDK | Java release/toolchain differs across modules. | Check convention plugin, `options.release`, toolchain, and actual compiler. |
| Root `group`/`version` changed after migration | Previously `allprojects` set root metadata; convention applies only to children. | Set root metadata explicitly if tasks need it. |
| Gradle configures all modules slowly | Root cross-config/`afterEvaluate`/eager task realization and heavy plugins. | Measure profile/build scan; migrate logic, use `configureEach`, Providers. |
| Included build misses root repo/version | Included build has its own settings/projects. | Configure the included build or apply conventions at the right boundary. |
| Matching versions yet different dependencies | Shared `group`/`version` does not manage dependency graphs. | Use version catalogs, platforms/BOMs, constraints; declare explicit dependencies. |

### 15.1. Purposeful debug commands

```bash
./gradlew projects --console=plain
./gradlew :core:tasks --all --console=plain
./gradlew :app:tasks --all --console=plain
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:run --info --console=plain
./gradlew :app:run --configuration-cache --quiet
```

- `projects` confirms which modules are actually included.
- `:module:tasks` verifies which tasks plugins created; do not infer from folder names.
- `dependencies` checks the `:core` project dependency in app's graph.
- `--info` helps investigate Java compiler/runtime classpaths and the task graph on errors.
- `--configuration-cache` tests the real configuration; read the report if incompatibilities exist.
- Do not use `--offline` as a way to “test isolation”; it only affects external resolution/caches.

## 16. Practice Exercises and Answers

**Exercise 1 — Scope.** The lab has root, core, and app. Root `allprojects { version='1.0.0' }` applies to how many projects? **Three**: root, core, app.

**Exercise 2 — Excluding root.** Replace `allprojects` with `subprojects` for `group/version`. Which project is not assigned metadata by the new block? **Root**.

**Exercise 3 — Java plugin.** Put `allprojects { apply plugin: 'java' }` and compare root `./gradlew :tasks`. Why are root `jar`/`compile` tasks present? **Because the Java plugin was applied to root**.

**Exercise 4 — Java plugin timing.** Add a `:docs` module without applying Java. Why does `subprojects { java { ... } }` fail easily? **Because the Java extension does not exist on that module.** Fix with a plugin callback or a convention plugin applied only on Java modules.

**Exercise 5 — CLI.** Run `./gradlew :app:run --args="Alice" --quiet`. Stdout? **Hello, Alice!**. Why can `:core:compileJava` run before app? **Declared project dependency**.

**Exercise 6 — Build boundary.** Does `includeBuild('build-logic')` make root's `subprojects` configure the plugin build? **No**, the included build has its own `Project` tree.

**Exercise 7 — Plugins DSL.** Why should core's `plugins { id 'java-library' }` live in `core/build.gradle` itself instead of root injecting a plugin to every module? **Because module capabilities stay explicit and plugins are not forced onto docs/root.**

**Exercise 8 — Cache vs. isolation.** A build with root `subprojects { ... }` passes Configuration Cache. Can you conclude it is compatible with Isolated Projects? **No**; those are two different constraint sets, and root injection remains cross-project coupling.

**Exercise 9 — Settings repositories.** Enable `RepositoriesMode.FAIL_ON_PROJECT_REPOS` while root `subprojects` still adds `mavenCentral()`. Result? **Fails because a project-level repository violates the mode.** Fix by removing the injection and declaring the repo in settings.

**Exercise 10 — Version catalog.** Why doesn't shared `version='1.0.0'` replace a version catalog for dependencies? **Project version and external dependency versions are distinct concepts.**

**Exercise 11 — Migration.** Apply the `build-logic` setup, keep Java sources, remove root injection. Run `:app:run`. Why is stdout unchanged? **Module logic and the project dependency remain valid; shared rules simply moved from root to an applied plugin.**

**Exercise 12 — Plugin opt-in.** Add `:docs` without applying `java-conventions`. Are there `JavaCompile` tasks? **No, unless docs applies another Java plugin itself.**

**Exercise 13 — Task dependencies.** Compare `dependsOn ':core:assemble'` with `evaluationDependsOn(':core')`. Which expresses work that must run to produce artifacts? **`dependsOn`**; `evaluationDependsOn` only constrains project evaluation order.

**Exercise 14 — Gradle 9+.** Why prefer `tasks.withType(JavaCompile).configureEach` over looping via `tasks.all` and configuring immediately? **Lazy task configuration**, avoiding unnecessary task realization.

### Quick self-check

1. Does `allprojects` from root include root? **Yes.**
2. Does `subprojects` from root include root? **No.**
3. Does `subprojects` include only direct children? **No; it includes all descendants in the hierarchy.**
4. What does `settings.gradle` do? **Defines the project structure via `include`.**
5. Does `allprojects` create modules by itself? **No.**
6. Does `allprojects` automatically apply the Java plugin? **No, it only runs whatever code is written inside it.**
7. What is `plugins.withId('java')` for? **Waiting for a plugin to be applied before configuring.**
8. How does `configureEach` help? **Lazily configures tasks by type.**
9. Is `implementation project(':core')` cross-project root-injection configuration? **No, it is a declared project dependency.**
10. Does `rootProject.group` automatically become `app.group`? **Not via automatic inheritance; in the lab `allprojects` assigns the value to each project.**
11. Is `includeBuild` the same as `include`? **No.**
12. Is Configuration Cache the same as Isolated Projects? **No.**
13. Is root `subprojects` injection compatible with Isolated Projects? **No under the current model.**
14. Where must a convention plugin be applied? **On the project that wants to receive the logic.**
15. Does a Groovy convention plugin use `groovy-gradle-plugin`? **Yes.**
16. Which file gives the plugin ID in the lab? **`java-conventions.gradle`.**
17. Which Gradle API does app use to consume core? **`implementation project(':core')`.**
18. Does a coordination-only root need the Java plugin? **No.**
19. Does settings-level repository strict mode allow project-level repositories? **No.**
20. Should you delete all root cross-configuration in an old build immediately? **Assess and migrate with verification; do not edit blindly.**

## 17. Official Documentation Sources

- **Gradle — Project DSL/API:** explains `allprojects`, `subprojects`, `childProjects`, `project()`: https://docs.gradle.org/current/dsl/org.gradle.api.Project.html
- **Gradle — Structuring Multi-Project Builds:** `include`, project paths, root/subprojects, task selectors, and dependencies: https://docs.gradle.org/current/userguide/multi_project_builds_intermediate.html
- **Gradle — Multi-Project Builds:** laying out root and modules, `settings.gradle` ownership: https://docs.gradle.org/current/userguide/multi_project_builds.html
- **Gradle — Configuration on Demand:** decoupled projects, cross-project configuration injection, parallelism: https://docs.gradle.org/current/userguide/configuration_on_demand.html
- **Gradle — Isolated Projects:** why root `allprojects`/`subprojects` cannot be used in this mode, convention plugins, and state-isolating lifecycle callbacks: https://docs.gradle.org/current/userguide/isolated_projects.html
- **Gradle — Configuration Cache:** task state isolation, serialization, and the requirement not to retain `Project` in task actions: https://docs.gradle.org/current/userguide/configuration_cache.html
- **Gradle — Convention Plugins:** Gradle's recommendation for convention plugins over root injection; `buildSrc`/`build-logic`: https://docs.gradle.org/current/userguide/implementing_gradle_plugins_convention.html
- **Gradle — Precompiled Script Plugins:** `groovy-gradle-plugin`, plugin ID from file, plugin DSL/implementation: https://docs.gradle.org/current/userguide/implementing_gradle_plugins_precompiled.html
- **Gradle — Sharing Build Logic Between Subprojects:** examples migrating repeated configuration into reusable plugins: https://docs.gradle.org/current/userguide/sharing_build_logic_between_subprojects.html
- **Gradle — Centralized Repositories:** `dependencyResolutionManagement` and repository modes: https://docs.gradle.org/current/userguide/centralizing_repositories.html
- **Gradle — Lazy Configuration:** `TaskProvider`, `configureEach`, and avoiding eager realization: https://docs.gradle.org/current/userguide/task_configuration_avoidance.html
- **Gradle — Application Plugin:** `application.mainClass` and `run` in the lab: https://docs.gradle.org/current/userguide/application_plugin.html

**Conclusion:** `allprojects { }` configures the **current project and all descendants**; `subprojects { }` configures **descendants excluding the current project**. Both APIs are simple for learning and maintaining tiny builds, yet cross-project configuration introduces coupling, plugin-order risk, and incompatibility with Isolated Projects. As shared logic grows, use **convention plugins** applied per module; let settings manage **project structure and repositories**, let modules declare **specific plugins and dependencies**, and let Gradle's task graph handle **dependencies and execution order**. Good migrations preserve behavior and verify group/version, Java release, dependencies, and runtime outputs rather than merely shuffling code around.