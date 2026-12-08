# Roles of Settings, Project, and Gradle in Each Phase of the Build Lifecycle

When running `./gradlew build`, Gradle **does not immediately compile Java code**. First, Gradle determines which projects comprise the build; next, it configures each project and computes the tasks that need to run; finally, it executes the selected tasks. These three phases are, in order, **Initialization**, **Configuration**, and **Execution**.

To understand the mechanism properly, you need to distinguish three objects in the Gradle API:

- **`Settings`**: describes **the structure of a build**, specifically the root project, subprojects, and included builds.
- **`Project`**: the model of **each project** in the build, containing plugins, dependencies, tasks, and configuration properties.
- **`Gradle`**: the object representing **a Gradle build invocation**, providing orchestration context and *lifecycle hooks* during execution.

These three objects are closely related, yet **not synonymous with the three phases**. `Gradle` participates in orchestrating the entire build, `Settings` is prominent in Initialization, and `Project` is created after loading settings and configured in Configuration. During Execution, Gradle runs **tasks**, rather than "re-running `build.gradle`".

## 1. Overview: which object does what?

| Object | How many in a typical build? | Where typically configured/accessed | Primary responsibilities |
| --- | --- | --- | --- |
| `Gradle` (`org.gradle.api.invocation.Gradle`) | One object representing the current build | `gradle` variable in settings/build scripts, init scripts, or plugins | Orchestrating the lifecycle, holding execution parameters (`startParameter`), root project once created, lifecycle callbacks |
| `Settings` (`org.gradle.api.initialization.Settings`) | One per settings script/build | `settings.gradle` or `settings.gradle.kts` | Setting root name, `include` subprojects, `includeBuild`, plugin management, repository policies |
| `Project` (`org.gradle.api.Project`) | One for **each project** in the build: root and every subproject | That project's `build.gradle` or `build.gradle.kts`; project plugins | Applying plugins, declaring dependencies, registering/configuring tasks, setting group/version/Java toolchain and project-specific configuration |

For example, if `settings.gradle` has `include 'app', 'lib'`, then the build has **three Project objects**: root `:`, `:app`, and `:lib`. It does not have three `Settings` objects. Each project can have its own `build.gradle`, though this file is not strictly required to exist for Gradle to create a `Project`.

**Scope note:** in a **composite build** using `includeBuild`, each included build has its own settings and set of projects. Do not sum all projects across included builds and assume they belong to a single `Settings`.

### Data flow diagram

```text
CLI / Gradle Wrapper: ./gradlew :app:run
              |
              v
        Gradle build invocation
              |
   [1] INITIALIZATION
        init scripts (if any)
        Settings: settings.gradle(.kts)
          - rootProject.name
          - include(':app', ':lib')
          - includeBuild(...) if any
              |
              v
        Project descriptors
              |
              v
        Project(:), Project(:app), Project(:lib)
              |
   [2] CONFIGURATION
        evaluate build.gradle(.kts) / apply plugins
        -> register/configure tasks, dependencies, extensions
        -> select tasks and build task execution graph
              |
   [3] EXECUTION
        run task actions in the graph when needed
        -> outputs, reports, artifacts, tests...
```

The **project graph** in Initialization (the `:`, `:app`, `:lib` structure) is **different from the task graph** in Configuration (for example, `:lib:jar` must come before `:app:compileJava` if appropriate dependency relationships exist). These are two different kinds of relationships.

## 2. Phase 1 — Initialization: Settings declares "who is in this build?"

When launched, Gradle parses CLI arguments, locates the build/settings, and runs applicable init scripts (if any). Gradle creates a `Settings` instance and evaluates `settings.gradle` or `settings.gradle.kts`. Statements in the settings script declare the project tree; Gradle uses this description to create `Project` objects.

Groovy DSL example in `settings.gradle`:

```groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}

rootProject.name = 'shop'
include 'app', 'domain', 'infra'
```

This means:

- `rootProject.name = 'shop'` sets the **name** of the root project. The **Gradle path** of the root remains `:`.
- `include 'app', 'domain', 'infra'` declares three subprojects with paths `:app`, `:domain`, `:infra`. By default, the corresponding directories are `app/`, `domain/`, `infra/`.
- `pluginManagement.repositories` tells Gradle where to **find plugins**; it is not equivalent to `repositories` for resolving regular dependencies for application code.

At the time the settings script executes, `Settings` can manipulate `ProjectDescriptor` — the project **descriptor**, containing name, path, projectDir, and buildFileName — but **not yet a `Project` configured from a build script**.

The following example is valid in `settings.gradle`:

```groovy
include 'app'
project(':app').projectDir = file('applications/mobile-app')
```

Here `project(':app')` belongs to the **Settings API**, so it returns a **`ProjectDescriptor`** and the statement sets the directory location for the project. Inside a `build.gradle`, calling `project(':app')` is in the **Project API** context and refers to a project in the build. Same surface syntax, but different objects and usage timings.

Starting from Gradle 9, a project directory declared via `include` must exist and be writable; older versions may handle missing directories differently. Make sure the directory structure matches settings when creating a multi-project build.

### What else does Settings manage?

| Configuration in settings | Effect |
| --- | --- |
| `rootProject.name` | Sets the root project name of the build |
| `include('app', 'lib')` | Creates subprojects **within the same build** |
| `project(':app').projectDir` | Specifies the physical directory of a subproject |
| `includeBuild('build-logic')` | Attaches **another build** to a composite build; does not create a regular subproject in the current build |
| `pluginManagement { ... }` | Configures where/how to resolve plugins, including plugin versions or plugin builds |
| `dependencyResolutionManagement { ... }` | Manages repositories and resolution rules for projects |

`Settings` **is not the right place to write `tasks.register('compile')` for `:app`**: tasks belong to `Project`, declared in build scripts or plugins applied to projects. `Settings` can apply *Settings plugins*, which differ from *Project plugins*.

**A build always has a root project.** Even without `include` for child projects, Gradle still has the root project `:`. The root name can be inferred from the directory name if not explicitly set, but setting `rootProject.name` keeps the build structure stable when moving directories.

## 3. Phase 2 — Configuration: Project determines "what can each project do?"

After Initialization, Gradle knows the project tree and creates `Project` instances. During Configuration, Gradle evaluates the corresponding build script (if present) and the plugins applied to the project to construct the **build model**.

Example `app/build.gradle`:

```groovy
plugins {
    id 'java'
}

group = 'com.example'
version = '1.0.0'

repositories {
    mavenCentral()
}

dependencies {
    implementation project(':domain')
}

tasks.register('sayHello') {
    doLast {
        println 'Hello from :app:sayHello'
    }
}
```

During Configuration:

1. Gradle evaluates the plugin declaration and applies the Java plugin to **Project `:app`**; the plugin may register additional tasks such as `compileJava`, `test`, and `jar`.
2. Project properties are set (`group`, `version`); dependencies and repositories are declared.
3. `tasks.register('sayHello')` **registers** the task lazily via a `TaskProvider`.
4. The `doLast { ... }` closure only describes an **action to run later**; it does not execute the `println` inside immediately while reading the build script.

An important detail: the closure passed to `tasks.register('sayHello')` is a **task configuration closure**, which may only run when Gradle needs to *realize* the task, not necessarily right at the registration line. By contrast, the `doLast` closure is a **task action**, running in Execution if the task is scheduled and actually performs its action.

### What belongs to Project

- **`project.path`**: identifier in the build tree, e.g., `:`, `:app`, `:domain`.
- **`project.name`**, **`project.projectDir`**, **`project.rootProject`**, **`project.parent`**: name, directory, root, and parent of the project.
- **`project.plugins`**, **`project.extensions`**: plugins and DSL extensions, such as `java { ... }`.
- **`project.configurations`**, **`project.dependencies`**: configurations and the dependency model.
- **`project.tasks`**: the task container of **that project**.

These components form the **configuration model**. For instance, `implementation project(':domain')` declares a dependency between projects; from it, Gradle or plugins build the necessary artifact/classpath/task relationships. It does not mean this statement immediately compiles `:domain`.

### Projects are configured first, tasks execute later

```groovy
// build.gradle — short demonstration
println '[CONFIG] evaluating root project'

tasks.register('demo') {
    println '[TASK CONFIG] configuring demo'

    doLast {
        println '[EXEC] running demo'
    }
}
```

If you run `./gradlew demo --no-configuration-cache -q`, all three corresponding lines appear: the first when the build script is evaluated; the second when task `demo` is realized/configured; the third when `demo` is executed. With `./gradlew help --no-configuration-cache -q`, the `[CONFIG]` line appears, but **`[TASK CONFIG]` does not necessarily appear** because task `demo` was not requested, and **there is no `[EXEC] running demo`**.

This is why you should prefer `tasks.register` and avoid forcing tasks to be created/configured early when unnecessary. Configuring heavy work in the build script slows down even `help` or `tasks`.

### What selects tasks?

A CLI request like `./gradlew :app:build` specifies the target task. Gradle combines that request with task definitions and dependencies (`dependsOn`, plugin wiring, implicit input/output dependencies, etc.) to compute the **task execution graph**.

```text
Project :domain    -> task :domain:compileJava
                                      |
                                      v
Project :app       -> task :app:compileJava
                                      |
                                      v
                         task :app:classes
                                      |
                                      v
                         task :app:jar  (if in the graph)
```

The diagram illustrates relationships that may arise; the actual task graph depends on plugins, the requested task, and project dependency/artifact wiring. **Do not infer that every task in every project runs** simply because it is registered.

## 4. Phase 3 — Execution: Gradle orchestrates task actions

During Execution, Gradle takes the computed task graph and processes the required tasks according to dependency relationships and runtime conditions.

A task can:

- Run `doFirst`, `doLast`, or plugin-provided actions (e.g., `JavaCompile`).
- Be marked **`UP-TO-DATE`** if its inputs/outputs already match.
- Retrieve outputs from the **build cache** (`FROM-CACHE`) when configured and eligible.
- Be skipped (`SKIPPED`, `NO-SOURCE`) depending on conditions and task type.
- Fail, causing the build to fail (barring appropriate failure-handling policies).

`Project` remains the model owning the tasks, but it **does not run all source code in the project like a program**. A task like `compileJava` invokes the compiler; `test` runs tests; custom tasks execute the logic inside their task actions.

**Dependency relationships guarantee necessary ordering**, not a global linear order across all tasks. Two independent tasks may execute in parallel depending on Gradle capabilities and configuration. If build output requires ordering, it must be expressed using dependencies or appropriate task relationships rather than relying on "which statement was declared first in `build.gradle`".

### Distinguishing task registration from task execution

```groovy
tasks.register('prepare') {
    doLast {
        println 'prepare executed'
    }
}

tasks.register('publishLocal') {
    dependsOn 'prepare'
    doLast {
        println 'publishLocal executed'
    }
}
```

Run:

```bash
./gradlew publishLocal --no-configuration-cache -q
```

In an example project with only these two tasks and no extra print logic, the stdout of the **task actions** is:

```text
prepare executed
publishLocal executed
```

If you run `./gradlew prepare --no-configuration-cache -q`, task `publishLocal` does not execute, even though it was registered. Running `./gradlew publishLocal --dry-run` lets you view the selected tasks and planned order without executing actions; the output of `--dry-run` may include different console statuses depending on the Gradle version.

## 5. Specific role of the Gradle object across the phases

`Gradle` is not the **JDK**, **Gradle distribution**, or **Gradle Daemon** (the JVM process running the engine). It is the **API object** `org.gradle.api.invocation.Gradle` representing the **currently executing build**.

Some common properties and events:

| API / hook | Tied to which moment? | What is it used for? |
| --- | --- | --- |
| `gradle.startParameter.taskNames` | Input parameters of the build invocation | Inspects the task names requested by the user via CLI; **not yet** the full task graph |
| `gradle.gradleVersion` | Build context | Checks the executing Gradle version |
| `gradle.settingsEvaluated { ... }` | After settings have been evaluated | Observes/adds configuration once `Settings` is complete |
| `gradle.projectsLoaded { ... }` | After the `Project` hierarchy is created | When `Project` instances exist but before build scripts are evaluated |
| `gradle.projectsEvaluated { ... }` | After project scripts have been evaluated | Observes configuration before the graph is finalized |
| `gradle.rootProject` | After the project hierarchy has been created | References the root `Project` of the current build |
| `gradle.lifecycle.beforeProject { ... }` and `afterProject { ... }` | Before/after evaluating a project, on Gradle versions supporting this API | Configuration hooks; apply cautiously regarding compatibility/performance |

Callbacks are time-based hooks and **do not replace** declaring the source of truth in settings and project build scripts. In modern builds, global hooks can often be avoided by implementing convention plugins or using task configuration avoidance.

### Diagnostic-only example tracing a few events

Create `observe.init.gradle` in a test directory (Groovy DSL):

```groovy
gradle.settingsEvaluated { settings ->
    println '[HOOK] settingsEvaluated: ' + settings.rootProject.name
}

gradle.projectsLoaded { currentBuild ->
    println '[HOOK] projectsLoaded: ' + currentBuild.rootProject.path
}

gradle.projectsEvaluated { currentBuild ->
    println '[HOOK] projectsEvaluated: ' + currentBuild.rootProject.path
}
```

Run from the root of a Gradle project that has the Wrapper:

```bash
./gradlew -I observe.init.gradle help --no-configuration-cache -q
```

The lines produced by the callbacks will follow the logical order:

```text
[HOOK] settingsEvaluated: <root-project-name>
[HOOK] projectsLoaded: :
[HOOK] projectsEvaluated: :
```

`<root-project-name>` is a placeholder for the actual name (not literal stdout). In many projects, `projectsLoaded` only indicates that **the `Project` objects exist**, not that each project's `build.gradle` has been evaluated. `projectsEvaluated` runs after the corresponding configuration steps, **before Execution**.

This is an observation technique for experimental environments; you should not unconditionally apply callbacks/listeners to production builds. Some hooks have limitations or do not re-run when using **Configuration Cache**; when developing plugins, consult the API docs and compatibility requirements of the specific Gradle version. The example above intentionally uses `--no-configuration-cache` to illustrate the normal configuration path.

## 6. Complete example: a Gradle build with root, core, and app

This example uses only Gradle Groovy DSL, requiring no external plugins or Java code. The goal is to observe **Settings → Project → Task Execution** with tasks we define ourselves.

### 6.1. Directory structure

```text
lifecycle-demo/
├── settings.gradle
├── build.gradle
├── core/
│   └── build.gradle
├── app/
│   └── build.gradle
├── gradlew                       # use Wrapper if already generated
├── gradlew.bat
└── gradle/wrapper/...            # Wrapper files
```

Use a project that already has Gradle Wrapper or generate a valid Wrapper following official documentation. If the structure lacks a Wrapper, you can run the corresponding commands with an installed `gradle` distribution, though in real repositories the Wrapper should be managed.

### 6.2. `settings.gradle` — build structure

```groovy
rootProject.name = 'lifecycle-demo'
include 'core', 'app'

println '[INIT] Settings declared root/core/app'
println '[INIT] Gradle requested tasks: ' + gradle.startParameter.taskNames
```

This is the **Settings script**. The `include` call registers two subprojects. Inside the settings script, the `gradle` variable lets you observe the build context and requested tasks; it **does not mean those tasks have run**.

### 6.3. Root `build.gradle` — configuring the root Project

```groovy
println '[CONFIG] Project ' + project.path
```

The root `project.path` is `:`. The `println` line is at the top level of the build script, so it runs when Gradle **evaluates the root Project** during Configuration.

### 6.4. `core/build.gradle` — task of the core Project

```groovy
println '[CONFIG] Project ' + project.path

tasks.register('hello') {
    doLast {
        println '[EXEC] :core:hello'
    }
}
```

`:core:hello` is registered in Project `:core`; the `println` inside `doLast` runs only when the task executes.

### 6.5. `app/build.gradle` — task depending on core's task

```groovy
println '[CONFIG] Project ' + project.path

tasks.register('hello') {
    dependsOn ':core:hello'

    doLast {
        println '[EXEC] :app:hello'
    }
}
```

`dependsOn ':core:hello'` creates a **task-to-task** dependency in this learning example. This differs from declaring `implementation project(':core')` so the application can use core's Java API/artifacts.

### 6.6. Run the example

On Linux/macOS:

```bash
./gradlew :app:hello --no-configuration-cache --console=plain -q
```

On Windows PowerShell:

```powershell
.\gradlew.bat :app:hello --no-configuration-cache --console=plain -q
```

In a standard configuration without configuration-on-demand or isolated-project optimizations enabled, the following groups of lines will appear:

```text
[INIT] Settings declared root/core/app
[INIT] Gradle requested tasks: [:app:hello]
[CONFIG] Project :
[CONFIG] Project :core
[CONFIG] Project :app
[EXEC] :core:hello
[EXEC] :app:hello
```

This is **illustrative output for the run shown above**. The `[CONFIG]` lines and the order/set of configured projects can be affected by version and configuration optimization flags; the important order guaranteed by the example is `[EXEC] :core:hello` **before** `[EXEC] :app:hello` due to `dependsOn`. The line `[INIT] Gradle requested tasks: [:app:hello]` reflects only **the task requested by the user**, so it does not list `:core:hello` even though Gradle will run that task.

You can change the command to:

```bash
./gradlew :core:hello --no-configuration-cache --console=plain -q
```

In that case, **only the action** `[EXEC] :core:hello` runs; `:app:hello` does not run. Gradle still goes through the necessary Initialization and Configuration. If the goal is to observe Gradle events independently of custom tasks, `help` can be used, keeping in mind that plugins and caches can alter the output.

### Takeaways from the example

- **Settings** receives the `include` call and builds the root/core/app structure.
- **Gradle** knows the CLI requested `:app:hello` and orchestrates the progression from configuration to the task graph.
- **Project :core** registers `:core:hello`, while **Project :app** registers `:app:hello` and its dependency relationship.
- **Execution** runs `:core:hello` before `:app:hello`. No task in the example requires Java compilation, because the Java plugin is not applied.

## 7. Comparing statements by execution time

| Code snippet | Placed in which file? | Usually affects which phase? | Correct understanding |
| --- | --- | --- | --- |
| `rootProject.name = 'shop'` | `settings.gradle` | Initialization | Changes the name of the root project descriptor |
| `include 'app'` | `settings.gradle` | Initialization | Adds `:app` to the project hierarchy |
| Top-level `println 'settings'` in Settings script | `settings.gradle` | Initialization | Prints while evaluating Settings |
| Top-level `println 'build'` in build script | `build.gradle` | Configuration | Prints while evaluating that Project |
| `plugins { id 'java' }` | `build.gradle` | Configuration | Applies plugin, adds model/task conventions |
| `tasks.register('x')` | `build.gradle` | Configuration | Registers task lazily; does not execute the task |
| `println` inside task configuration closure | `tasks.register('x') { ... }` | Configuration, when task is realized | May not run if the task does not need to be configured |
| `doLast { println 'x' }` | Task definition | Execution | Prints when the task action actually runs |
| `dependsOn ':core:x'` | Task definition | Declared at configuration; affects task graph | Declares upstream task, does not execute immediately |
| `gradle.projectsLoaded { ... }` | Init/settings script or suitable plugin | After project hierarchy is created | Observes event; project scripts are not necessarily evaluated yet |

**Do not infer effects solely from the script filename.** A build script is **evaluated** during Configuration, yet it can **register actions** that run later during Execution. Conversely, configuring tasks in a top-level loop is Configuration work and can slow down the build even when the task is not selected.

## 8. What does Configuration Cache change?

Saying "Gradle always evaluates settings then `build.gradle` on every run" is **inaccurate when Configuration Cache hits**.

Conceptually, the build still has three parts Initialization → Configuration → Execution, but when **Configuration Cache** is enabled:

1. **Cache miss:** Gradle evaluates scripts and computes the required configuration/task graph; configuration data is stored for future reuse.
2. **Cache hit:** Gradle can reload the task graph from cache, **skipping re-evaluation of settings/build scripts and configuration callbacks** for that run.
3. Selected tasks are still executed or skipped/reused according to up-to-date checks and the build cache. Configuration Cache is **different from** Build Cache: one stores **configuration and the task graph**, the other stores **task outputs**.

In this lesson, top-level `println` statements in settings/build scripts serve to observe timing, **not as reliable logging design on cache hits**. Use `--no-configuration-cache` to practice the standard path as shown in the examples, then try enabling the cache on a compatible project to see the difference.

A common Configuration Cache error is a task action referencing the live `Project` during Execution:

```groovy
// Not recommended for Configuration Cache-compatible task actions
tasks.register('badExample') {
    doLast {
        println project.name
    }
}
```

The task action may fail to serialize properly because it captures `Project` in an execution-time closure. For simple needs, you can pre-capture a plain string value during configuration and use that value in the action, or write a custom task with `@Input` and `Property<String>` via the API so Gradle tracks state safely. This is why the complete example above prints fixed strings inside `doLast`.

Additionally, **Configuration on Demand** and **Isolated Projects** can alter which projects are configured and how they are configured. Therefore, rely only on **task dependencies, inputs/outputs, and Gradle contracts**, not on `:core` always being configured before `:app` in every mode.

## 9. Common mistakes when distinguishing Settings, Project, and Gradle

| Symptom or misconception | Cause | Resolution |
| --- | --- | --- |
| "`settings.gradle` can add `tasks.register` for `:app`" | Confusing `Settings` with `Project` | Declare tasks in `app/build.gradle` or a plugin applied to `:app` |
| Adding `include 'app'` inside `build.gradle` | Confusing project tree declaration with project configuration | Move `include` into `settings.gradle` |
| Treating `project(':app')` in Settings as a `Project` that already has tasks | Here the object is a `ProjectDescriptor` | Only modify descriptor fields (`name`/`projectDir`/`buildFileName`); manipulate tasks after `Project` is created |
| Top-level `println` in build script appears even though custom task did not run | Build script runs during Configuration | Move logic that should run with the task into a task action |
| `doLast` prints nothing when running `help` | The task with that action is not in the task execution graph | Request the task directly or via dependencies |
| Expecting all subproject tasks to run in the order listed in settings | `include` defines the project tree, not task ordering | Model the task/dependency graph explicitly |
| Seeing `:app:hello` run after `:core:hello` when CLI only passed `:app:hello` | Task graph automatically expands dependencies | Check `dependsOn`, `--dry-run`, and task info |
| `projectsEvaluated` hook does not run on subsequent build | Configuration Cache hit may skip configuration callbacks | Do not use this callback for behavior required on every execution |
| Build fails when accessing `project` in a task action with cache enabled | Task action holds a reference to `Project`/unsupported state for serialization | Convert needed information into Gradle-managed task inputs/properties |
| Thinking `includeBuild` creates a subproject | Composite builds have separate lifecycles/Settings | Distinguish `include` (subproject) and `includeBuild` (separate build) |

## 10. How to observe the lifecycle yourself via CLI

From a root project with the Wrapper, useful commands include:

```bash
./gradlew projects
./gradlew :app:tasks --all
./gradlew help --task :app:hello
./gradlew :app:hello --dry-run
./gradlew :app:hello --no-configuration-cache --info
```

- **`projects`**: displays the project tree declared by Settings along with relevant build information. Use it to verify whether `:app` appears in the build.
- **`:app:tasks --all`**: lists tasks known to `:app`. A listed task has not necessarily executed.
- **`help --task :app:hello`**: displays task description and details if it exists; formatting and details may vary across Gradle versions.
- **`--dry-run`**: computes the task graph but skips task actions; useful for checking dependency relationships.
- **`--info`**: produces more detailed logs, helping distinguish project configuration, task selection, and task execution.

On Windows PowerShell, replace `./gradlew` with `.\gradlew.bat`.

If a command reports a project/task is not found, check that you are running in the **right root build**, whether `settings.gradle(.kts)` declares the corresponding project, and whether the task was registered by a plugin/build script. Do not assume a task will appear merely because a directory of that name exists.

## 11. Self-check questions

**Question 1.** In `settings.gradle`, does `include 'api'` immediately compile Java in `:api`?

**Answer:** No. It declares the subproject `:api`. Afterward, Gradle creates the `Project`, applies build logic, and compilation occurs only if the corresponding task belongs to the task graph and needs to execute.

**Question 2.** Do `Settings.project(':api')` and `Project.project(':api')` have the same return type?

**Answer:** No. In `Settings`, the call works with a `ProjectDescriptor` describing the project. In the `Project` API, the call targets a `Project` in the build.

**Question 3.** Why can `./gradlew help` still print logs written in `build.gradle`?

**Answer:** Build scripts are evaluated during Configuration, before running the `help` task. However, on a Configuration Cache hit, Gradle can skip script evaluation, so configuration logs do not necessarily appear.

**Question 4.** Is `gradle.startParameter.taskNames` already the complete task graph?

**Answer:** No. It is only the list of requested tasks (or corresponding arguments); Gradle will also add prerequisite tasks through dependencies and plugin wiring.

**Question 5.** Given two projects `:app` and `:lib`, what determines that the library compilation task must run before the app compilation task?

**Answer:** Dependency relationships between project artifacts/compile classpath and task dependencies constructed by Gradle/plugins from configuration; **not** the order of the two names in `include`.

**Question 6.** When `doLast` contains `println`, does that code run when Gradle reads `build.gradle`?

**Answer:** No. It is only executed during Execution when the task is in the graph and its task action runs. The closure used to **configure** the task may run earlier, but the task action is a separate step.

## Official documentation for deeper study

- [Gradle — Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html): the three phases, task graph, and lifecycle callbacks.
- [Gradle — Settings API](https://docs.gradle.org/current/dsl/org.gradle.api.initialization.Settings.html): `Settings`, `ProjectDescriptor`, `include`, multi-project structure.
- [Gradle — Project API](https://docs.gradle.org/current/dsl/org.gradle.api.Project.html): `Project` model and lifecycle.
- [Gradle — Gradle API](https://docs.gradle.org/current/dsl/org.gradle.api.invocation.Gradle.html): `Gradle` instance, `projectsLoaded`, `projectsEvaluated`.
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html): root/subprojects and project dependencies.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): cache hit/miss and why configuration callbacks may not run.
- [Gradle — Configuration Cache Requirements](https://docs.gradle.org/current/userguide/configuration_cache_requirements.html): limitations when task actions capture `Project` or register listeners.
