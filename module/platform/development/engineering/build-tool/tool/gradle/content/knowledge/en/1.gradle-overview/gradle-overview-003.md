# Gradle: The Project, Task, Plugin, and Dependency Model and Their Relationships

## 1. The Big Picture

Gradle is a build automation tool. When you run a command like `./gradlew :app:build`, Gradle does not simply execute a script top-to-bottom; it constructs a build model, determines which work needs to run, and executes tasks according to their dependency relationships.

| Component | Question Answered | Primary Role | Example |
| --- | --- | --- | --- |
| **Project** | What part is being configured and built? | Organizational unit in a build; holds configuration, plugins, tasks, and dependencies. | Root project `:`; subprojects `:core`, `:app`. |
| **Plugin** | What build capabilities does this project have? | Adds conventions, tasks, extensions, and configurations to a Project. | `java-library`, `application`. |
| **Task** | What work needs to be performed? | Gradle's unit of execution; can have actions, inputs/outputs, and relationships with other tasks. | `:app:compileJava`, `:app:run`, `:app:build`. |
| **Dependency** | What components does the code need to compile/run? | Declares libraries, modules, projects, or files used on classpaths or other configurations. | `implementation project(':core')`, `implementation 'group:name:version'`. |

**Core relationship:** a build has one or more Projects; Plugins are applied to a Project and create/configure the Project's elements; a Project owns its Tasks; Dependencies live inside the Project's configurations; Gradle selects and orders the Tasks to execute in order to provide artifacts, compile, test, and package.

```text
Build (settings.gradle)
  ├── Project :
  ├── Project :core
  │     ├── Plugin: java-library
  │     ├── Task: compileJava, jar, build, ...
  │     └── Dependency configurations: api, implementation, ...
  └── Project :app
        ├── Plugin: application
        ├── Task: compileJava, run, build, ...
        └── Dependency: implementation project(':core')

Task graph: tasks connected via dependsOn and artifact production requirements.
Dependency graph: modules/artifacts connected via dependency declarations.
```

These two graphs are **related but not identical**: `implementation project(':core')` describes a code/library dependency; `dependsOn tasks.named('check')` describes an execution relationship between tasks.

## 2. Project — The Unit of Build Organization

A `Project` object represents a component in a Gradle build. Each project has a logical path, such as `:` (root), `:core`, `:app`, and typically has its own build file (`build.gradle` using Groovy DSL or `build.gradle.kts` using Kotlin DSL). `settings.gradle`/`settings.gradle.kts` defines the build structure, especially which projects are included via `include`.

```groovy
// settings.gradle
rootProject.name = 'gradle-model-demo'
include 'core', 'app'
```

With this configuration, `:core` and `:app` are two subprojects belonging to the same build; the names in `include` are project paths, not Java class names. The root project still exists even if it contains no Java source code. Subprojects usually map to directories, though Gradle also allows mapping `projectDir` to another directory.

Inside `build.gradle`, blocks such as `plugins`, `repositories`, `dependencies`, `tasks`, and plugin extensions all configure the **current project**. Therefore `:app:build` refers to the task named `build` in project `:app`, while `:core:build` is a separate task. A multi-project build shares a single Gradle invocation, but that does not mean every project uses the same plugins or libraries.

## 3. Plugin — Adding Capabilities and Conventions

A plugin is configuration code applied to a Project. For example:

```groovy
plugins {
    id 'java-library'
}
```

The `java-library` plugin supports building Java libraries: it integrates the Java plugin's features, adds tasks for compilation, packaging, and testing, along with configurations such as `api`, `implementation`, and `testImplementation`. The `application` plugin adds a way to specify the main class and a `run` task to launch the Java application.

A plugin is **not a task executed on every build**. It participates in configuring the Project; tasks created by the plugin only run when they are part of the requested task graph. A plugin can contribute the following elements:

- **Tasks** (for example `compileJava`, `test`, `jar`, `run`) and relationships between them.
- **Extensions** so users can provide configuration, such as `application { mainClass = 'demo.app.Main' }`.
- **Configurations** to declare, resolve, or expose dependencies, such as `implementation` and `runtimeClasspath`.
- **Conventions** for source paths (`src/main/java`), artifacts, tests, and related properties.

Plugins can be applied via `plugins { id '...' }` or via `apply plugin: '...'` in appropriate situations. Community plugins usually require a version and plugin repository; the two built-in plugins in this example (`java-library`, `application`) do not need explicit versions. Declaring a plugin in one project does not automatically apply it to all subprojects.

## 4. Task — Execution Unit and Work Graph

A task is a named piece of Gradle work belonging to a Project and may contain actions that execute at runtime. A task can also be a lifecycle task (`build`, `check`) that merely coordinates other tasks instead of processing files itself.

```groovy
// app/build.gradle
tasks.register('sayHello') {
    group = 'learning'
    description = 'Print a greeting when the task runs'
    doLast {
        println 'Xin chào từ task Gradle'
    }
}

tasks.register('prepareDemo') {
    group = 'learning'
    dependsOn tasks.named('sayHello')
    doLast {
        println 'Đã chuẩn bị xong'
    }
}
```

`tasks.register` registers a task lazily (configuration avoidance): Gradle does not have to realize unrelated tasks. `doLast` is the action executed when the task runs; the surrounding configuration block is evaluated by Gradle to construct the model. Running `:app:prepareDemo` requires `:app:sayHello` to run first.

**Distinguishing task relationships:**

- `dependsOn`: the target task genuinely depends on another task; Gradle adds the dependency task to the graph and runs it before the target task can complete.
- `mustRunAfter`: enforces ordering if **both** tasks are already selected; by itself it does not force the other task into the graph.
- `shouldRunAfter`: a weaker ordering hint, which also does not pull the other task into the graph.
- `finalizedBy`: schedules a cleanup/finalizer task to run after the task to which the finalizer is attached, commonly used for cleanup.

In Java plugins, the `build` task normally depends on `assemble` and `check`; `assemble` depends on tasks producing required artifacts; `check` wires up verification steps. The graph is ordered by constraints, not necessarily matching the declaration order in `build.gradle`. Gradle can run tasks without ordering constraints in parallel (when appropriately configured). Circular dependencies between tasks are a configuration error.

To help Gradle decide whether a task needs to rerun, plugins/tasks can declare inputs, outputs, or cacheability. When inputs/outputs have not changed, Gradle can report `UP-TO-DATE` or reuse cached results (when conditions allow). A custom task with only `doLast { println ... }` as above does not naturally have output files for up-to-date checks.

## 5. Dependency — Library and Classpath Model

A dependency is an input a project needs to build, test, or run the program. Declarations belong to a **configuration** provided by a plugin or defined by the user. Three common forms are:

```groovy
dependencies {
    implementation project(':core')               // another project in the same build
    implementation 'org.apache.commons:commons-lang3:3.17.0' // external module
    // implementation files('libs/local-library.jar')       // local JAR file
}
```

The snippet above only illustrates declaration forms: if external libraries are used, a repository like `repositories { mavenCentral() }` must be declared, and the machine needs access to or cached copies of the artifacts. The runnable example in section 7 uses only `project(':core')`, so downloading external libraries is not required.

In Java projects, commonly used configurations have distinct meanings:

| Configuration | Typical Meaning |
| --- | --- |
| `implementation` | Needed to compile the project's code and at runtime; with `java-library`, does not leak that implementation dependency onto the compile classpath of consuming projects. |
| `api` | Provided by the `java-library` plugin; the dependency is part of the library's public API and is exposed on the compile classpath of consuming projects. |
| `compileOnly` | Needed at compile time but not automatically included on the runtime classpath. |
| `runtimeOnly` | Needed only at runtime, not present on the main compile classpath. |
| `testImplementation` | Used to compile/run the project's tests; not automatically a dependency of the published artifact. |
| `testRuntimeOnly` | Needed only at test runtime. |

For example, if a public method in `:core` returns a type from library `X`, consumers of `:core` may need `X` on their compile classpath: in `java-library`, consider `api 'group:x:version'`. If `X` is only used internally inside `:core`'s implementation, use `implementation` to avoid leaking implementation details. Do not assign `api` to every library out of habit.

Gradle distinguishes **declarable configurations** for declaring dependencies (such as `implementation`) from **resolvable configurations** for resolving classpaths (such as `compileClasspath`, `runtimeClasspath`) and consumable configurations that expose artifacts/variants. Plugins wire these together. When a classpath is actually needed, Gradle resolves modules, versions, transitive dependencies, and appropriate variants.

An external dependency is not a task either: `implementation 'group:name:version'` does not create a task named `name`. Conversely, `dependsOn` does not provide a Java classpath. With `implementation project(':core')`, Gradle both selects the artifact/variant provided by `:core` and establishes relationships with the producer tasks that build the required artifact; do not mechanically add `dependsOn(':core:build')` in place of a project dependency.

## 6. How Do the Components Work Together?

Consider the command `./gradlew :app:run`:

1. `settings.gradle` identifies that the build contains `:core` and `:app` (Project objects).
2. Gradle configures the necessary projects, applying `java-library` to `:core` and `application` to `:app` (Plugins). The plugins create tasks, configurations, and extensions.
3. `:app` declares `implementation project(':core')` (Dependency). When `:app` needs its compile/runtime classpath, Gradle selects the appropriate outputs from `:core` and related dependencies.
4. The `:app:run` task requires compiled classes and a runtime classpath. Gradle builds the task graph with the tasks that produce the required data, such as the compilation tasks of `:core` and `:app`.
5. Gradle executes tasks according to constraints. The Java program in `:app` invokes classes from `:core` through the resolved classpath.

```text
Project :app
  application plugin
       | creates/configures
       v
  Task :app:run  ----------> needs classes + runtimeClasspath
                                   |
                                   v
                           Dependency project(':core')
                                   |
                                   v
                            Project :core
                              java-library plugin
                              tasks producing classes/JAR
```

**Key point:** The dependency graph determines *which software components need to be supplied*; the task graph determines *which work, and in what order, produces and consumes those components*. The two graphs are connected via task inputs/outputs, artifacts, and Gradle's variant-aware dependency resolution.

## 7. Complete Runnable Example with Java 17+ (Groovy DSL)

The example consists of the `core` library and the `app` application. We do not need external dependencies to verify the linking mechanism between the two projects.

```text
gradle-model-demo/
├── settings.gradle
├── core/
│   ├── build.gradle
│   └── src/main/java/demo/core/Greeting.java
└── app/
    ├── build.gradle
    └── src/main/java/demo/app/Main.java
```

**File `settings.gradle` — declares the Project model:**

```groovy
rootProject.name = 'gradle-model-demo'
include 'core', 'app'
```

**File `core/build.gradle` — Java library:**

```groovy
plugins {
    id 'java-library'
}
```

**File `core/src/main/java/demo/core/Greeting.java`:**

```java
package demo.core;

public final class Greeting {
    private Greeting() {
    }

    public static String message() {
        return "Xin chào từ core";
    }
}
```

**File `app/build.gradle` — application with a project dependency and custom tasks:**

```groovy
plugins {
    id 'application'
}

application {
    mainClass = 'demo.app.Main'
}

dependencies {
    implementation project(':core')
}

tasks.register('sayHello') {
    group = 'learning'
    description = 'Illustrates a user-declared task'
    doLast {
        println 'Xin chào từ task Gradle'
    }
}

tasks.register('prepareDemo') {
    group = 'learning'
    dependsOn tasks.named('sayHello')
    doLast {
        println 'Đã chuẩn bị xong'
    }
}
```

**File `app/src/main/java/demo/app/Main.java`:**

```java
package demo.app;

import demo.core.Greeting;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(Greeting.message());
    }
}
```

Prerequisites to run: install JDK 17+ and use a Gradle version compatible with that JDK. If the project already has a Gradle Wrapper, use the existing wrapper; if not, run `gradle wrapper` once from the root directory on a machine with Gradle installed. The Wrapper generates `gradlew`, `gradlew.bat`, and `gradle/wrapper/...`, helping the team use a consistent configured Gradle version.

```bash
# macOS/Linux, in the gradle-model-demo directory
./gradlew projects
./gradlew :app:run
./gradlew :app:prepareDemo
./gradlew :app:tasks --all
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew :app:prepareDemo --dry-run
```

On Windows, use the corresponding `gradlew.bat`, for example `gradlew.bat :app:run` in the root directory.

The Java program output of `:app:run` prints the following line (Gradle may also print task/build status lines):

```text
Xin chào từ core
```

When running `:app:prepareDemo`, the actions of the two custom tasks print in exact order:

```text
Xin chào từ task Gradle
Đã chuẩn bị xong
```

Here `:app:prepareDemo` runs `sayHello` first thanks to `dependsOn`; it does not need to compile `core` or `app` because these two custom tasks themselves do not consume Java classes. By contrast, `:app:run` needs the classpath and pulls into the graph the tasks that produce the required outputs. Use `--dry-run` to see selected tasks and ordering constraints without executing actions; use `dependencies` to inspect the dependency graph of `runtimeClasspath`. Specific tasks and `UP-TO-DATE`/`FROM-CACHE` states may vary with Gradle version and build state.

## 8. The Gradle Lifecycle and Where the Four Components Fit

Gradle typically describes three logical phases:

1. **Initialization:** determines settings, the build, and participating projects.
2. **Configuration:** reads/configures build scripts, applies plugins, declares dependencies, and registers/configures needed tasks. `tasks.register` helps avoid realizing unrelated tasks; dependencies are usually only resolved when a classpath is actually requested.
3. **Execution:** builds and executes the selected task graph according to constraints, input/output checks, caching, and incremental work.

Distinguishing configuration from execution through an example:

```groovy
tasks.register('explain') {
    println 'Configuring task when the task is realized'
    doLast {
        println 'Running task action'
    }
}
```

The `println` directly inside the registration block runs **when task configuration is realized**, not every time the action runs; `doLast` runs during the execution phase if the task is selected and not skipped. Because `register` defers realization, do not assume every task configuration line runs immediately when Gradle reads the script.

## 9. Common Misconceptions and How to Verify

| Misconception | Correct Understanding / Action |
| --- | --- |
| "A `build.gradle` is a task." | `build.gradle` is a Project configuration script; one Project can have many tasks. |
| "Applying a plugin runs all of the plugin's tasks." | A plugin adds capabilities; only tasks requested or required as dependencies in the task graph run. |
| "`implementation` is the same as `dependsOn`." | `implementation` describes a software/classpath dependency; `dependsOn` describes a task execution relationship. |
| "Declaring a project dependency requires `dependsOn(':core:build')`." | Use `project(':core')` so Gradle determines outputs/producer tasks; only add manual task relationships for specific reasons. |
| "`api` and `implementation` work the same way." | With `java-library`, `api` exposes the dependency to consumers' compile classpaths; `implementation` hides implementation details from consumers' compile classpaths. |
| "Tasks run in the order they are written." | Tasks run according to the dependency graph and ordering constraints; they can run in parallel when allowed. |
| "Custom task is missing because Gradle is broken." | Check that the plugin is applied to the right project, use the right path `:app:taskName`, and run `./gradlew :app:tasks --all`. |
| "`project(':core')` still cannot be found." | Check that `settings.gradle` includes `include 'core'`, verify the exact logical path, and ensure `:core` provides a compatible artifact/variant. |
| "Added an external library but Gradle cannot download it." | Check repositories, `group:name:version` coordinates, network/offline mode, and artifact compatibility. |

**How to verify a real build yourself:**

- Use `./gradlew projects` to inspect Projects and project paths.
- Use `./gradlew :app:tasks --all` to see Tasks provided by plugins/scripts.
- Use `./gradlew :app:help --task run` to read details on a task if it exists.
- Use `./gradlew :app:dependencies --configuration runtimeClasspath` to inspect the dependency graph.
- Use `./gradlew :app:compileJava --dry-run` to preview the tasks Gradle plans to run; this is an inspection tool, not proof that all artifacts built successfully.

## 10. Remembering the Model

**Project** defines *the scope of configuration*; **Plugin** adds *capabilities and conventions*; **Dependency** describes *what must be provided to compile/run*; **Task** performs *concrete work* according to a graph. When reading a Gradle build, trace from `settings.gradle` → each project's plugins → configurations/dependencies → the tasks and execution relationships triggered by the user's command.

Official documentation for deeper reading: [Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html), [Plugins](https://docs.gradle.org/current/userguide/plugins.html), [Declaring Dependencies](https://docs.gradle.org/current/userguide/declaring_dependencies.html), [Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html), and [Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html).