# The Three Phases of Initialization, Configuration, and Execution in Gradle

## 1. Why understand the build lifecycle?

When running a command like `gradle build` or `./gradlew :app:test`, Gradle does not simply execute the lines in the `build.gradle` file sequentially. It must **determine which projects participate**, **configure the build model and select the task graph**, and then **execute the necessary tasks**.

The three main *build phases*:

1. **Initialization:** determines the build, root project, subprojects, and included builds.
2. **Configuration:** applies plugins, evaluates the necessary build scripts, configures projects/tasks, and builds the work graph.
3. **Execution:** runs task actions in the selected graph according to dependency relationships, with mechanisms to skip or restore results when valid.

Mental model:

~~~text
Command: gradle :app:build
         |
         v
+-----------------------------------------+
| 1. INITIALIZATION                       |
| Find/evaluate settings.gradle(.kts)     |
| Determine root, subprojects, included   |
| builds                                  |
+-----------------------------------------+
         |
         v
+-----------------------------------------+
| 2. CONFIGURATION                        |
| Evaluate build.gradle(.kts), apply      |
| plugins, register/configure tasks,      |
| build DAG                               |
+-----------------------------------------+
         |
         v
+-----------------------------------------+
| 3. EXECUTION                            |
| Select tasks + dependencies, check      |
| state, execute actions that need to run |
+-----------------------------------------+
         |
         v
  Build result, reports, artifacts
~~~

**Especially important:** In a build script, task configuration statements and code inside `doLast { ... }` do not belong to the same point in time. Configuration code creates the *plan*; a task action is the part that performs the work.

## 2. Comparing the three phases

| Phase | Question to answer | Typically involved components | Main result |
| --- | --- | --- | --- |
| Initialization | "Which projects belong to this build?" | Init scripts (if any), `settings.gradle` / `settings.gradle.kts`, `include(...)`, `includeBuild(...)` | Build identity, root project, and the corresponding Project/Settings objects |
| Configuration | "How are the projects and tasks configured, and which tasks must run?" | `build.gradle` / `build.gradle.kts`, `plugins`, `dependencies`, `tasks.register(...)`, task relationships | Project/task model and task execution graph |
| Execution | "Which tasks must actually do work and under what ordering constraints?" | Task actions (`doFirst`, `doLast`, `@TaskAction`), inputs/outputs, up-to-date checks, build cache | Compiled files, test results, JARs, reports, and build status |

**Terminology distinction:** "Build lifecycle" here refers to the lifecycle **of a single Gradle run**. It is not a fixed phase sequence `compile → test → package` like Maven. In Gradle, `compileJava`, `test`, `jar`, and `build` are tasks provided by plugins; the actual order is formed from the task graph.

The three-phase model is a conceptual model. Optimization mechanisms such as **Configuration Cache** can reuse configuration results, changing which code is re-evaluated in subsequent runs. Therefore, you should not claim that every configuration file will be re-executed on **every** Gradle invocation.

## 3. Phase 1 — Initialization

### 3.1. Gradle determines the build scope

Gradle determines the requested build and processes the settings file at the root, usually:

- `settings.gradle`: Groovy DSL.
- `settings.gradle.kts`: Kotlin DSL.

Example structure:

~~~text
online-store/
├── settings.gradle
├── build.gradle
├── app/
│   └── build.gradle
└── library/
    └── build.gradle
~~~

Contents of `settings.gradle`:

~~~groovy
rootProject.name = 'online-store'
include(':app', ':library')
~~~

During initialization, Gradle understands that the root project has project path `:` and two subprojects `:app` and `:library`. This is the list of build *members*, not a command to compile those projects yet.

The `settings.gradle` file can additionally configure `pluginManagement { ... }`, `dependencyResolutionManagement { ... }`, or `includeBuild(...)` to organize the build. They are used in setting up the build structure/configuration; do not confuse `includeBuild` (attaching an independent build) with `include` (declaring a subproject of the same build).

### 3.2. Init scripts differ from settings scripts

Gradle also supports **init scripts** — for example, enterprise environment configuration scripts shared across multiple builds. When an init script is present, it can be processed before settings. However, **a normal Gradle project does not require you to create an init script yourself**; the most observable starting point is still `settings.gradle(.kts)`.

At a simple level:

~~~text
Init script (if any)
          |
          v
Evaluate settings.gradle(.kts)
          |
          v
Determine root / subprojects / included builds
          |
          v
Ready to configure projects
~~~

### 3.3. What initialization does not do

Initialization **does not mean** Gradle has compiled `.java` files, run JUnit, or created `.jar` files. It answers the question about build structure. If you only create a directory and a `build.gradle` file without declaring the subproject in the root settings, that directory does not automatically become a subproject of the build.

This is also why an error like `Project with path ':library' could not be found` usually requires checking `settings.gradle` and the project path first, rather than starting by fixing `javac` or the classpath.

## 4. Phase 2 — Configuration

### 4.1. Building the project and task model

After identifying the projects, Gradle evaluates the corresponding build configuration. The `build.gradle` or `build.gradle.kts` file is where you typically:

- Apply plugins, such as `id 'java'`, `id 'java-library'`, `id 'application'`.
- Declare `repositories`, `dependencies`, Java toolchain, test framework, and artifact options.
- Register or configure tasks, and specify which tasks depend on which.
- Provide configuration for computing the task graph, selecting the requested tasks and their dependencies.

Example `build.gradle`:

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

tasks.named('test') {
    useJUnitPlatform()
}
~~~

This is a **configuration snippet**, not a standalone Java program. The `java` plugin provides tasks such as `compileJava`, `processResources`, `classes`, `jar`, `test`, and `build`; the `java` block and `tasks.named('test')` configure behavior. `useJUnitPlatform()` specifies how to run tests if the project has the corresponding JUnit engine in its dependencies; calling it alone does not download JUnit.

**A common pitfall:** Top-level statements in `build.gradle` are code that runs when the configuration script is evaluated. For example, `println("Configuring project")` may run even if you only invoke `gradle help`, because it is not inside a task action.

### 4.2. Registering a task does not mean running the task

Example:

~~~groovy
tasks.register('hello') {
    doLast {
        println 'Hello from task'
    }
}
~~~

`tasks.register('hello')` registers a task with Gradle. Meanwhile, `println` inside `doLast` is a **task action**, which only has a chance to be invoked during execution when the task is in the graph and not skipped.

If the `hello` task is not requested and no requested task depends on it, the line `println 'Hello from task'` does not run.

### 4.3. Laziness in task registration

`tasks.register('hello')` returns a `TaskProvider`, allowing Gradle to defer **creating and fully configuring the task object** until needed. This differs from eager APIs like `tasks.create('hello')`: with eager creation, Gradle must realize the task immediately.

Example:

~~~groovy
tasks.register('lazyTask') {
    println '[CONFIG TASK] lazyTask realized'
    doLast {
        println '[EXEC] lazyTask running'
    }
}
~~~

The two `println` statements here belong to two different points in time:

- The `println` directly inside the `register` closure is **task configuration logic**. This closure may be evaluated lazily when the task is *realized* to build the graph, or not evaluated at all if the task is not needed.
- The `println` inside `doLast` is **execution logic**, which only runs when the task is actually executed.

Therefore, do not equate "a closure inside `tasks.register { ... }`" with "the entire closure runs at execution". Only task actions (or the equivalent execution work of a task type) represent runtime work.

Preferred APIs:

~~~groovy
def prepare = tasks.register('prepare') {
    doLast {
        println 'Prepare'
    }
}

tasks.register('deliver') {
    dependsOn(prepare)
    doLast {
        println 'Deliver'
    }
}
~~~

`dependsOn(prepare)` accepts a `TaskProvider` directly. There is no need to call `prepare.get()` just to create a dependency; `get()` can cause the task to be realized early.

For tasks registered by a plugin, use `tasks.named('test') { ... }` to configure by name, or `tasks.withType(JavaCompile).configureEach { ... }` for multiple tasks of the same type. Avoid iterating over all tasks or using `tasks.all { ... }` unnecessarily, as this can defeat the benefits of deferred configuration.

### 4.4. The task graph is determined from relationships

Gradle inspects the requested task, strong dependency relationships like `dependsOn`, and ordering constraints to build a **directed acyclic graph (DAG)**.

Example:

~~~text
:compileJava ----+
                 |
:processResources+--> :classes --> :jar --> :assemble
~~~

This is a conceptual diagram of task relationships provided by the Java plugin; exact connections also depend on plugins and configuration. The `:jar` task is not simply "the next line of code" after `:classes` in the build script; it has dependency relationships expressed through the graph.

Gradle must detect unschedulable cycles, such as A depending on B and B depending on A. As a result, adding `dependsOn` indiscriminately can cause the build to fail right while building the graph.

## 5. Phase 3 — Execution

Execution is when Gradle runs the **task actions** in the computed graph. Depending on the plugin, this may be Java compilation, testing, copying resources, packaging a JAR, generating reports, or custom tasks.

In Groovy DSL, custom-written tasks typically have `doFirst { ... }` and `doLast { ... }`. For custom task types written in Java/Kotlin, the work may reside in a method annotated with `@TaskAction`.

Example:

~~~groovy
tasks.register('sayHello') {
    doLast {
        println 'Hello, execution phase!'
    }
}
~~~

If you run `gradle sayHello`, the action can be executed. If you run `gradle help`, the action of `sayHello` does not run. If you run `gradle sayHello --dry-run`, Gradle plans the tasks but skips executing the task actions.

### 5.1. A selected task does not necessarily need to redo all work

A task in the graph does not automatically re-execute all its actions:

- If **inputs/outputs** are properly declared and unchanged, Gradle can report `UP-TO-DATE`.
- With **build cache** enabled, eligible cacheable tasks can retrieve results from the cache (`FROM-CACHE`), depending on cache state and policy.
- A task may be skipped by an `onlyIf` condition or because it has no sources to process (`NO-SOURCE`), depending on the task type.
- A simple task with only `doLast { println(...) }` and no declared outputs will usually re-run whenever requested; do not use it to demonstrate up-to-date checks.

These statuses are **execution-time decisions**; they do not mean the tool skipped the entire initialization/configuration phases in every build.

### 5.2. Dependency relationships are not the same as ordering relationships

| Configuration | Meaning |
| --- | --- |
| `taskA.dependsOn(taskB)` | When running A, Gradle must ensure B is included in the graph and executed as needed before A |
| `taskA.mustRunAfter(taskB)` | If both A and B are selected, A must run after B; does not pull B into the graph by itself |
| `taskA.shouldRunAfter(taskB)` | Soft ordering preference when both are present; may not be preserved in some cases |
| `taskA.finalizedBy(taskB)` | When A is executed, B is a related cleanup/finalization task under the finalizer mechanism |

Do not use `mustRunAfter` instead of `dependsOn` when A **needs an artifact** produced by B. Conversely, do not use `dependsOn` solely to enforce ordering between two otherwise independent tasks if you want to allow running each task separately.

Gradle can run eligible **independent** tasks in parallel when parallel execution and the environment allow. Thus, log output from independent branches may interleave; stable ordering should only be inferred from actual constraint relationships.

## 6. Runnable experiment: observing the three phases via stdout

This experiment uses **Groovy DSL** and requires no external plugins, Java code, network repositories, or JUnit. You need a compatible Gradle installation or a pre-prepared Gradle Wrapper for the project. Use a new directory:

~~~text
gradle-phase-lab/
├── settings.gradle
└── build.gradle
~~~

### 6.1. The `settings.gradle` file — initialization message

~~~groovy
rootProject.name = 'gradle-phase-lab'
println '[INIT] settings.gradle'
~~~

The `[INIT]` message is printed when Gradle evaluates the settings script during initialization, on a run that does not reuse a cached configuration.

### 6.2. The `build.gradle` file — separating configuration and execution

~~~groovy
println '[CONFIG] build.gradle'

def prepareTask = tasks.register('prepare') {
    doLast {
        println '[EXEC] prepare'
    }
}

tasks.register('finish') {
    dependsOn(prepareTask)

    doLast {
        println '[EXEC] finish'
    }
}
~~~

Observe:

- `println '[CONFIG] build.gradle'` is directly in the script, so it runs when evaluating project configuration.
- `tasks.register` declares two tasks; task `finish` has a dependency on `prepare`.
- `doLast` blocks are not executed just because Gradle reads the file. They run during execution when the task is actually selected.

### 6.3. Run the command and predict stdout

From the `gradle-phase-lab` directory:

~~~bash
gradle --no-configuration-cache --console=plain --quiet finish
~~~

The stdout from this example's `println` statements is:

~~~text
[INIT] settings.gradle
[CONFIG] build.gradle
[EXEC] prepare
[EXEC] finish
~~~

Exact order explanation:

1. Gradle processes `settings.gradle`, printing the `INIT` line.
2. Gradle evaluates `build.gradle`, printing the `CONFIG` line.
3. The graph for `finish` requires task `prepare`, so `prepare`'s action runs first and prints the first `EXEC` line.
4. `finish`'s action runs afterward and prints the final `EXEC` line.

In this example, `--quiet` hides most Gradle logs so the `println` lines are clearly visible. `--no-configuration-cache` eliminates differences caused by a saved Configuration Cache. If init scripts or environment logic actively print additional information, the terminal may still show other lines; the four lines above are the **stdout produced by the example itself**.

### 6.4. Change the requested task

Run:

~~~bash
gradle --no-configuration-cache --console=plain --quiet prepare
~~~

The example's `println` statements produce:

~~~text
[INIT] settings.gradle
[CONFIG] build.gradle
[EXEC] prepare
~~~

There is no `[EXEC] finish` because `prepare` does not depend on `finish`. The direction of `dependsOn` matters: running `finish` requires `prepare`, but running `prepare` does not require `finish`.

### 6.5. View the plan without running actions

~~~bash
gradle --no-configuration-cache --console=plain --dry-run finish
~~~

Gradle still performs the necessary processing to build the plan. In the output, the corresponding tasks will be shown as skipped from execution (typically like `:prepare SKIPPED` and `:finish SKIPPED` during a dry-run), while the `println` statements inside `doLast` **do not appear**. Do not treat `--dry-run` as a correctness test of file outputs or tests; it only lets you observe which tasks are planned to run.

### 6.6. Try an unrequested task

Append to the end of `build.gradle`:

~~~groovy
tasks.register('unused') {
    println '[CONFIG TASK] unused'
    doLast {
        println '[EXEC] unused'
    }
}
~~~

With the command `gradle --no-configuration-cache --console=plain --quiet finish` and no code realizing `unused`, both lines from `unused` **do not appear**. Gradle only registers the task and avoids detailed configuration for a task that is not yet needed. If you change the command to `gradle --no-configuration-cache --console=plain --quiet unused`, you will see:

~~~text
[INIT] settings.gradle
[CONFIG] build.gradle
[CONFIG TASK] unused
[EXEC] unused
~~~

This shows that **configuration of a deferred task** is still configuration, not execution. The `CONFIG TASK` line is inside the `tasks.register` closure but outside `doLast`. When the task is realized to build the graph, the configuration closure runs before the action.

## 7. Extension: the three phases in a multi-project build

When there are multiple projects, the three phases are still **the lifecycle of the build**, not three lifecycles forced to run independently for each project.

Example:

~~~text
workspace/
├── settings.gradle
├── build.gradle
└── app/
    └── build.gradle
~~~

`settings.gradle`:

~~~groovy
rootProject.name = 'workspace'
include(':app')
println '[INIT] discovered root and app'
~~~

Root `build.gradle`:

~~~groovy
println '[CONFIG] root'

tasks.register('rootInfo') {
    doLast {
        println '[EXEC] rootInfo'
    }
}
~~~

`app/build.gradle`:

~~~groovy
println '[CONFIG] app'

tasks.register('appInfo') {
    doLast {
        println '[EXEC] appInfo'
    }
}
~~~

Run:

~~~bash
gradle --no-configuration-cache --console=plain --quiet :app:appInfo
~~~

In a normal build without optimizations that configure only a subset of projects, the key messages are:

~~~text
[INIT] discovered root and app
[CONFIG] root
[CONFIG] app
[EXEC] appInfo
~~~

**Reading the result correctly:** Settings evaluates the build tree first; the two build scripts configure the projects; `:app:appInfo`'s action runs afterward. The `:rootInfo` task is not selected, so its action does not run. With mechanisms such as configuration-on-demand, isolated projects, or configuration cache, the scope/files re-evaluated may differ; therefore, do not use the number of `CONFIG` lines to deduce with certainty how many projects exist.

The project path `:app` here is only the logical address of the project. `:app:appInfo` is a specific **task path**. When running from the root, using absolute task paths avoids confusing tasks with the same name across multiple subprojects.

## 8. Java 17 example: where do compile/test tasks actually live?

For a Java application, the distinction between phases remains the same as in the `println` experiment. Minimal Java 17 example:

~~~text
java-phase-demo/
├── settings.gradle
├── build.gradle
└── src/
    └── main/
        └── java/
            └── example/
                └── Main.java
~~~

`settings.gradle`:

~~~groovy
rootProject.name = 'java-phase-demo'
~~~

`build.gradle`:

~~~groovy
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
~~~

`src/main/java/example/Main.java`:

~~~java
package example;

public final class Main {
    public static void main(String[] args) {
        System.out.println("Java 17 application");
    }
}
~~~

Run from the root with a compatible Gradle version and JDK 17 available:

~~~bash
gradle --no-configuration-cache --console=plain --quiet run
~~~

Stdout **of the Java program**:

~~~text
Java 17 application
~~~

Lifecycle mapping:

- **Initialization:** Gradle identifies the root project `java-phase-demo` from settings.
- **Configuration:** the `application` plugin is applied; the related Java plugin provides tasks `compileJava`, `processResources`, `classes`, and `run`; `mainClass` and the toolchain are configured.
- **Execution:** when `run` is requested, the required dependency tasks are processed, such as compiling sources before running the application; finally, Java main is invoked and prints the line above.

If you run `gradle --no-configuration-cache --console=plain --quiet classes`, Gradle prepares classes/resources but **does not run `Main.main(...)`** because `classes` and `run` are two different tasks. If you run `gradle tasks`, Gradle can list `run` without ever running the program.

This Java example is complete and runnable. If Gradle reports that it cannot find a Java 17 toolchain, install JDK 17 or configure a toolchain provisioning mechanism; do not assume it is a bug in the execution phase or in the `mainClass` syntax.

## 9. Distinguishing the build lifecycle from the task lifecycle

A task has its own lifecycle: it is **registered**, **configured when needed**, **selected into the task graph**, and then may **run its action**, or be skipped.

~~~text
tasks.register('example')
         |
         v
TaskProvider (no need to create Task instance yet)
         |
         v
Task is realized/configured if needed
         |
         v
Task is selected into graph (requested / depended on)
         |
         v
Check conditions, cache, inputs/outputs
         |
         +--> EXECUTE action
         |
         +--> UP-TO-DATE / FROM-CACHE / SKIPPED / NO-SOURCE
~~~

Do not infer "task does not appear in output = Gradle does not know that task": a task may have been registered but not realized or not selected to run.

Conversely, a task **present** in the graph and marked `UP-TO-DATE` does not mean Gradle skipped initialization and configuration of the entire build. Task execution status and configuration caching belong to two different layers of mechanisms.

## 10. Configuration Cache, build cache, and up-to-date checks

Three features that are easily confused:

| Mechanism | What is optimized | Benefits and conditions |
| --- | --- | --- |
| **Configuration Cache** | Results of the configuration/task graph model and required data | On a valid cache hit, Gradle can avoid re-evaluating configuration and reuse the task graph; requires build logic/plugins to comply with compatibility constraints |
| **Build Cache** | Outputs of cacheable tasks | Can reuse precomputed outputs when inputs, configuration, and cache conditions match; supports local/remote caches |
| **Up-to-date checks** | Task and existing outputs | When inputs/outputs and state match, the task may not need to re-run its action |

For example, two invocations of the same `gradle build` can differ significantly: the first configures everything and runs tasks, while the next may use the configuration cache to reduce configuration work; some tasks may be `UP-TO-DATE` or `FROM-CACHE`. Those phenomena should not be treated as a single type of cache.

**Important when learning and debugging:** For the `println` observation exercise in Section 6, using `--no-configuration-cache` makes it easy to see the phases via logs. In real systems, keeping configuration cache enabled when appropriate is a valuable optimization; only disable it temporarily in experiments or for diagnostics.

Do not write logic that depends on `build.gradle` being re-evaluated on every build. When using Configuration Cache, Gradle may use stored configuration results instead of re-invoking some configuration code.

## 11. What belongs in configuration and what belongs in execution?

Ask: **"Does this statement describe the build or produce build output?"**

| Work | Better place | Why |
| --- | --- | --- |
| Applying `java`/`application` plugins | Configuration | Defines project capabilities and tasks |
| Declaring repositories, dependencies, toolchain | Configuration | Provides information for Gradle to resolve the build model |
| Registering tasks, declaring `dependsOn` | Configuration | Provides graph structure |
| Setting `inputs.file(...)`, `outputs.file(...)` | Configuration | Helps Gradle track task inputs/outputs |
| Writing generated code files | Task execution | Has trackable output, runs only when the task is needed |
| Compiling Java, running tests, creating JARs | Task execution | Is the actual work that produces results |
| Printing messages to demonstrate phases | Can be in script or action, depending on learning goal | Must distinguish configuration-time logs from execution-time logs |

### 11.1. What not to do: creating a file directly in the build script

~~~groovy
// DO NOT: run I/O operations while configuring the project.
def output = file("$buildDir/generated/message.txt")
output.parentFile.mkdirs()
output.text = 'hello'
~~~

This snippet writes the file **as soon as the build script is evaluated**, even if you only run `gradle help` or `gradle tasks`. It makes the build unpredictable, causes side effects during configuration, and interacts poorly with build optimizations. In practice, you should also avoid the legacy `buildDir` API when the appropriate Provider API is available.

### 11.2. Better approach: declare output and write in a task action

~~~groovy
def generatedMessage = layout.buildDirectory.file('generated/message.txt')

tasks.register('generateMessage') {
    outputs.file(generatedMessage)

    doLast {
        def target = generatedMessage.get().asFile
        target.parentFile.mkdirs()
        target.setText('hello', 'UTF-8')
    }
}
~~~

This is an example of a **task in a Groovy build script**, not a Java file. It uses `layout.buildDirectory.file(...)` to create a provider for the output, declares `outputs.file(...)` so Gradle knows the artifact the task produces, and writes the file only inside `doLast`. First run:

~~~bash
gradle --console=plain generateMessage
~~~

The task creates `build/generated/message.txt` containing the exact string `hello`. On the next run, if the output remains intact and other conditions have not changed, Gradle can mark the task `UP-TO-DATE` instead of re-running the action. The example has fixed content and no varying inputs; in a real task, declare inputs explicitly so Gradle detects valid changes.

For long-lived custom logic, prefer a **typed task** with `@Input`/`@OutputFile` and `@TaskAction` instead of relying heavily on closures in the build script; this approach improves testability and clarifies configuration cache compatibility.

## 12. How to observe and debug accurately

### 12.1. Useful commands

~~~bash
# View selected tasks without running task actions.
gradle --dry-run build

# View more information about configuration / task selection.
gradle --info build

# When detailed error analysis is needed.
gradle --stacktrace build

# List tasks available in the project.
gradle tasks --all

# View projects in the build.
gradle projects

# Observe the phase experiment without reusing Configuration Cache.
gradle --no-configuration-cache --quiet finish
~~~

In a real project with Gradle Wrapper, replace `gradle` with `./gradlew` on macOS/Linux or `gradlew.bat` on Windows. The Wrapper keeps the Gradle version consistent between local machines and CI.

### 12.2. Symptoms of errors by phase

| Symptom | What to check first |
| --- | --- |
| Cannot find `settings.gradle` or wrong root/subprojects | Initialization: working directory, settings, `include`, project path |
| Plugin not found / cannot be applied | Configuration or related plugin resolution: plugin repositories, version, `plugins` structure |
| Groovy/Kotlin DSL syntax error in `build.gradle` | Configuration: script and closure placement |
| `Task 'run' not found` | Configuration/task selection: which plugin creates the task, whether project/task path is correct |
| `Circular dependency between the following tasks` | Relationship configuration and when building the task graph |
| `compileJava FAILED` due to Java syntax error | Execution: Java sources, toolchain, classpath |
| `test FAILED` due to failed assertion | Execution: test code and reports |
| Task reports `UP-TO-DATE` or `FROM-CACHE` | Execution/optimization: input/output state and cache |
| Task action prints nothing when using `--dry-run` | Expected: actions are skipped because it is a dry-run |
| Top-level `println` runs even when only calling `help` | Expected when the configuration script is evaluated |

This table only points to initial diagnostic directions and does not assert that every error belongs exclusively to one phase. For example, dependency resolution can be triggered early during configuration by build code forcing artifact reads, or occur at a different time when Configuration Cache is active.

### 12.3. Pitfalls to avoid when observing

- **Do not use log print timing as an absolute model for every task:** across subprojects and independent tasks, Gradle may execute or configure in optimized ways that vary across versions.
- **Do not force a task with `tasks.getByName(...)` if you only need a reference:** this API can realize the task early. Use `tasks.named(...)` or store the `TaskProvider`.
- **Do not put expensive work in top-level script code:** file access, network calls, process execution, or artifact generation in configuration affects even commands that only need `help`.
- **Do not treat `--dry-run` as a successful build:** it skips actions, so it does not prove Java code compiles or tests pass.
- **Do not equate `doLast` with all of execution:** plugins can define work in custom task types; `doLast` is just one way to attach an action.
- **Do not assume "after initialization, every project is configured unconditionally":** configuration optimizations, included builds, task selection, caches, and specialized settings can change the scope evaluated.

## 13. Common misconceptions

1. **"Gradle runs the entire `build.gradle` from top to bottom to build."** Inaccurate. The build script is evaluated to configure; task actions are scheduled separately according to the graph.
2. **"`tasks.register` runs the task immediately."** False. Registration only adds the task to the model; the action runs when the task is selected and needs to execute.
3. **"All code inside `tasks.register { ... }` belongs to execution."** False. The task configuration closure is configuration, whereas `doFirst`/`doLast` are task actions.
4. **"`settings.gradle` is where compilation steps are defined."** Usually false. Settings organizes the build; tasks/plugins operate on the project model.
5. **"Calling `:app:build` runs only a single task."** False. That task may require compilation, testing, packaging, and dependency tasks in other projects.
6. **"A task in the graph is guaranteed to always run its action."** False. Up-to-date checks, caches, and skip conditions can prevent the action from running.
7. **"Configuration Cache and Build Cache are the same thing."** False. One optimizes configuration/the task graph; the other optimizes reusing task outputs.
8. **"`mustRunAfter` is the same as `dependsOn`."** False. An ordering constraint does not automatically add a missing task to the graph.
9. **"Print a message during configuration to know whether a task ran."** Insufficient. Observe task actions/status; configuration logs only show that the configuration block was evaluated.

## 14. Self-check exercises

### Exercise 1 — Predict the order

`settings.gradle`:

~~~groovy
rootProject.name = 'quiz'
println 'S'
~~~

`build.gradle`:

~~~groovy
println 'C'

def first = tasks.register('first') {
    doLast { println 'A' }
}

tasks.register('second') {
    dependsOn(first)
    doLast { println 'B' }
}
~~~

Run `gradle --no-configuration-cache --quiet second`. In what order do the lines produced by the example appear?

**Answer:** `S`, `C`, `A`, `B`. `S` belongs to initialization, `C` belongs to configuration, and task `first` is a dependency of `second`, so action A runs before B.

### Exercise 2 — Why didn't it print?

You only run `gradle help` in a build containing:

~~~groovy
tasks.register('special') {
    doLast {
        println 'SPECIAL'
    }
}
~~~

Why is `SPECIAL` not shown?

**Answer:** The `special` task was not requested and the `help` task does not require it. Gradle does not run `special`'s action merely because the task is declared.

### Exercise 3 — Identify side effects

Which snippet should be placed in execution when creating an artifact?

~~~groovy
// A
file('result.txt').text = 'done'

// B
tasks.register('writeResult') {
    doLast {
        file('result.txt').text = 'done'
    }
}
~~~

**Answer:** Regarding when the file is written, B places the effect in a task action, whereas A writes the file immediately when evaluating the script. In a real build, B should be improved with a provider and an `outputs.file(...)` declaration to track paths/inputs/outputs, especially when using configuration cache.

### Exercise 4 — Task graph

Task `publish` depends on `packageApp`, and task `packageApp` depends on `compileJava`. If `publish` is requested, can `publish` run before `compileJava`?

**Answer:** No, because the dependency graph requires `compileJava` before `packageApp` before `publish`. However, individual tasks may have their actions marked skipped or have results retrieved from cache if valid.

### Exercise 5 — Identify caching

On the second build run, the top-level `println` in `build.gradle` does not appear, yet the tasks in the build are still processed. What possibility should be checked?

**Answer:** Configuration Cache may have reused the model/task graph. Check the cache logs or run an experiment with `--no-configuration-cache`. Do not infer that Gradle lacks a configuration phase conceptually.

## 15. Summary

Understand the three phases by their questions:

- **Initialization — "WHICH PROJECTS EXIST?"** Gradle identifies the build and project tree based on settings.
- **Configuration — "WHICH TASKS ARE NEEDED AND HOW DO THEY RELATE?"** Gradle evaluates configuration, plugins, and builds the task graph.
- **Execution — "WHAT WORK IS PERFORMED?"** Gradle processes task actions, tracks inputs/outputs, and applies mechanisms to avoid redoing work when eligible.

When creating custom Gradle tasks, **register and declare dependencies/inputs/outputs in configuration**, then **place result-producing side effects into task execution**. Combining `tasks.register`/`tasks.named`, a clear graph, and appropriate caching mechanisms will make builds easy to understand, easy to debug, and safe to scale.

Official documentation references:

- [Gradle User Manual — Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html)
- [Gradle User Manual — Avoiding Unnecessary Task Configuration](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html)
- [Gradle User Manual — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html)
- [Gradle User Manual — Task Basics](https://docs.gradle.org/current/userguide/task_basics.html)
