# Registering Tasks with `tasks.register` and Retrieving References with `tasks.named` in Gradle

## 1. Why Does Gradle Have `register` and `named`?

In Gradle, a **Task** is a unit of work that can be selected to run: compiling Java, testing, copying files, packaging, or printing a report. A multi-module project can have hundreds or thousands of tasks, yet when running `./gradlew :app:test`, Gradle does not need to fully configure every other task.

Two key APIs for avoiding unnecessary configuration work are:

- **`tasks.register("name")`:** registers a **new task** in the project's `TaskContainer`. It returns a `TaskProvider<Task>` or `TaskProvider<T>` for a specific task type, allowing Gradle to defer creating/configuring the instance.
- **`tasks.named("name")`:** retrieves a **reference to an already existing/registered task** in that container. It returns a `TaskProvider` for further configuration or passing to other APIs without forcing task realization.
- **`TaskProvider<T>`:** a *lazy handle* to a task of type `T`; usable with `dependsOn`, `configure`, and many related APIs.

Point to memorize: **`register` = define a new task; `named` = look up a known task; both return a provider, rather than running the task immediately.** This is the foundation of *Task Configuration Avoidance*, a Gradle-recommended practice.

After this lesson, you will be able to write `tasks.register` for custom tasks, configure plugin-provided tasks with `tasks.named`, wire tasks via `TaskProvider`, understand what runs at configuration vs. execution, and avoid eager task-creation APIs.

## 2. The Model: `Project` -> `TaskContainer` -> `TaskProvider` -> `Task`

Each `Project` owns a `TaskContainer`. Task names are unique **within each project**; two different projects can both have a `test` task.

```text
Gradle build
├── Project :                       (root)
│   └── tasks: TaskContainer
│       ├── register("prepare")     → TaskProvider for :prepare
│       └── named("prepare")        → provider for the same :prepare
└── Project :app
    └── tasks: TaskContainer
        └── register("prepare")     → provider for :app:prepare
```

A *task path* includes the project path: `:prepare` is different from `:app:prepare`. When calling `tasks.named("prepare")` from `app/build.gradle.kts`, the API looks up in `:app`'s task container, not automatically searching for `:prepare` at root.

There are three milestones that are very easy to confuse:

1. **Registration:** Gradle records the task's name, type, and prospective configuration actions; the `TaskProvider` can already be passed around.
2. **Realization/configuration:** when the task is actually needed, Gradle creates the `Task` instance and applies the registered configuration actions.
3. **Execution:** when the task is in the execution graph and eligible to run, Gradle invokes task actions such as `doFirst`/`doLast` or `@TaskAction`.

A task can be **realized** without ever being **executed**. Running `tasks --all` or another plugin accessing the task can cause realization; therefore, you should not assume that tasks outside the graph have definitely never been configured.

## 3. `tasks.register`: Registering a New Task

### 3.1. Groovy DSL Syntax

In `build.gradle`:

```groovy
tasks.register('hello') {
    group = 'learning'
    description = 'Print greeting'

    doLast {
        println 'Hello from Gradle'
    }
}
```

Here `'hello'` is the task name; `group` and `description` are metadata making it easy to find in `./gradlew tasks`; `doLast` attaches an action to the task.

### 3.2. Kotlin DSL Syntax

In `build.gradle.kts`:

```kotlin
tasks.register("hello") {
    group = "learning"
    description = "Print greeting"

    doLast {
        println("Hello from Gradle")
    }
}
```

Groovy allows single quotes and calling `println` without parentheses; Kotlin uses double-quoted strings and `println(...)`. Despite the syntactic differences, the Gradle API and task registration semantics are identical.

Running `./gradlew -q hello` (macOS/Linux) or `gradlew.bat -q hello` (Windows) produces the task's stdout line:

```text
Hello from Gradle
```

To run this, the project must have a Gradle Wrapper and a compatible Gradle/JDK. If working from a learning directory without a wrapper yet, use an installed Gradle to run `gradle wrapper` once at the root and then use the generated wrapper.

### 3.3. The Return Value Is a `TaskProvider`

**Groovy:**

```groovy
def helloProvider = tasks.register('hello') {
    doLast { println 'Hello' }
}
```

**Kotlin:**

```kotlin
val helloProvider = tasks.register("hello") {
    doLast { println("Hello") }
}
```

`helloProvider` is a **`TaskProvider`**, not an immediately instantiated `Task` instance. Holding onto the provider lets you configure tasks and build the graph without forcing tasks to be realized.

**No duplicate registrations:** within the same `Project`, calling `tasks.register("hello")` a second time fails because a task with the same name already exists. If you want to add configuration, use `tasks.named("hello")` or `helloProvider.configure { ... }`.

### 3.4. Typed Tasks

Gradle provides task types such as `Copy`, `Zip`, and (with relevant plugins) `JavaCompile` and `Test`.

**Groovy:**

```groovy
tasks.register('copyDocs', Copy) {
    from 'docs'
    into layout.buildDirectory.dir('copied-docs')
}
```

**Kotlin:**

```kotlin
tasks.register<Copy>("copyDocs") {
    from("docs")
    into(layout.buildDirectory.dir("copied-docs"))
}
```

In Groovy, `Copy` is a class parameter; in Kotlin, `<Copy>` is a generic type parameter. Both tell Gradle this task is a copy task that exposes the `from` and `into` APIs. `TaskProvider<Copy>` provides a typed reference.

This copy example is a configuration snippet; if the `docs` directory has no files, there are no input files to copy. When building real tasks, declare appropriate inputs/outputs so Gradle evaluates up-to-date and caching according to the task type.

## 4. `tasks.named`: Getting a Reference and Configuring an Existing Task

Suppose task `hello` has already been registered:

**Groovy DSL:**

```groovy
tasks.register('hello') {
    doLast { println 'Hello' }
}

tasks.named('hello') {
    group = 'learning'
    description = 'Existing task, additionally configured'
}
```

**Kotlin DSL:**

```kotlin
tasks.register("hello") {
    doLast { println("Hello") }
}

tasks.named("hello") {
    group = "learning"
    description = "Existing task, additionally configured"
}
```

`tasks.named` **does not create a new task**. It obtains a provider for the task named `hello` and registers a configuration action. `group`/`description` are applied when the task needs to be realized. `named` does not execute the `doLast` action.

You can also store the provider and configure it:

**Groovy:**

```groovy
def hello = tasks.named('hello')
hello.configure {
    description = 'Configured via TaskProvider'
}
```

**Kotlin:**

```kotlin
val hello = tasks.named("hello")
hello.configure {
    description = "Configured via TaskProvider"
}
```

`named` requires the **task to already be known at lookup time**. If the task does not exist, it throws an error; it does not silently create a new task and does not automatically wait for an unapplied plugin. When configuring plugin-provided tasks, apply the appropriate plugin first.

### 4.1. Direct Comparison

| Goal | Use | Condition and Result |
| --- | --- | --- |
| Create a new `report` task | `tasks.register("report")` | Name must not exist yet; returns `TaskProvider`. |
| Configure an already registered `report` task | `tasks.named("report") { ... }` | Task must exist; does not create a new task. |
| Configure plugin task `test` | `tasks.named<Test>("test") { ... }` (Kotlin) | Plugin provides `test` task with matching type. |
| Reference the newly registered task to wire another task | Keep the provider returned by `register` | No need to look up by name again. |
| Obtain the `Task` instance because an API strictly requires it | `tasks.named("report").get()` | Can force realization; avoid when unnecessary. |

### 4.2. Calling `named` Multiple Times Still Configures the Same Task

**Kotlin:**

```kotlin
tasks.register("greet") {
    doLast { println("Hello Earth") }
}

tasks.named("greet") {
    doFirst { println("Hello Venus") }
}

tasks.named("greet") {
    doLast { println("Hello Mars") }
}

tasks.named("greet") {
    doLast { println("Hello Jupiter") }
}
```

When running `./gradlew -q greet`, the actions produce stdout:

```text
Hello Venus
Hello Earth
Hello Mars
Hello Jupiter
```

`doFirst` places an action at the front; `doLast` appends to the end of the action list. These `named` calls add configuration to the same registered task; they do not run the task when invoked.

## 5. Configuration Avoidance: What Does Truly Lazy Mean?

Older APIs like `tasks.create("x")` or Groovy syntax `task x { ... }` create tasks *eagerly* during configuration. In large builds, that forces Gradle to instantiate and configure tasks that are never run.

`register` defers instantiating the object until the `Task` is requested. Situations that typically cause a task to be realized include a user selecting the task, a strong task dependency on it in the graph, or build logic calling APIs requiring the `Task` instance such as `get()`/`getByName()`.

```text
Gradle evaluates build script
    |
    +--> tasks.register("a")  ----> TaskProvider a
    +--> tasks.register("b")  ----> TaskProvider b
    +--> tasks.named("a")     ----> same provider for a
    |
User requests: ./gradlew a
    |
    +--> Gradle computes graph and realizes required tasks
    +--> Configures a
    +--> Executes action of a if eligible
    |
    +--> b may still remain unrealized
```

**"May" is important:** another plugin or eager API can still cause `b` to be realized. Configuration avoidance reduces unnecessary work; it does not guarantee that every unexecuted task was never instantiated.

### 5.1. Configuration Actions vs. Execution Actions

**Kotlin DSL:**

```kotlin
tasks.register("probe") {
    println("CONFIGURE probe")

    doLast {
        println("EXECUTE probe")
    }
}
```

**Groovy DSL:**

```groovy
tasks.register('probe') {
    println 'CONFIGURE probe'

    doLast {
        println 'EXECUTE probe'
    }
}
```

- `println("CONFIGURE probe")` is in task configuration; it runs when Gradle realizes/configures the task, **not necessarily** right when the `register` statement is read.
- `println("EXECUTE probe")` is in `doLast`; it only runs when the action executes.
- Calling `tasks.named("probe")` by itself does not run either `println` line.
- Calling `tasks.named("probe").get()` requests the `Task` instance, which can trigger the `CONFIGURE` line, yet **does not** execute the `EXECUTE` action.

In this minimal example, `./gradlew -q probe` prints `CONFIGURE probe` and `EXECUTE probe` in order. Do not place business operations such as file writes or network calls inside a configuration action just because Gradle allows code to run there.

### 5.2. Why Avoid `.get()`?

`TaskProvider.get()` returns the `Task` instance, so using it can realize the task prematurely. APIs like `dependsOn` accept a provider directly, so `.get()` is usually **unnecessary**.

Example to avoid when the goal is only declaring a dependency:

```kotlin
val compile = tasks.register("prepare")
tasks.register("report") {
    dependsOn(compile.get())    // Forces fetching the prepare instance
}
```

Proper provider-based version:

```kotlin
val prepare = tasks.register("prepare")
tasks.register("report") {
    dependsOn(prepare)
}
```

When you genuinely need a `Task` instance for an API that only accepts `Task`, `.get()` remains valid; understand the realization cost and do not call it as a reflex after `register` or `named`.

## 6. Complete Runnable Groovy/Kotlin Examples

This exercise uses the **base plugin** built into Gradle and requires no external downloaded dependencies. Use **only one** of the two build files matching your chosen DSL; do not keep `build.gradle` and `build.gradle.kts` together as two active configurations in one project.

### 6.1. Project Name in Settings

If choosing Groovy, create `settings.gradle`:

```groovy
rootProject.name = 'task-provider-lab'
```

If choosing Kotlin, create `settings.gradle.kts`:

```kotlin
rootProject.name = "task-provider-lab"
```

### 6.2. Groovy Configuration — `build.gradle`

```groovy
plugins {
    id 'base'
}

// Register a task and keep the TaskProvider.
def prepareData = tasks.register('prepareData') {
    group = 'learning'
    description = 'Prepare data'
    doLast {
        println 'prepareData: ready'
    }
}

// This task will need prepareData before running.
tasks.register('showReport') {
    group = 'learning'
    dependsOn prepareData
    doLast {
        println 'showReport: done'
    }
}

// Look up the TaskProvider for showReport to add configuration.
tasks.named('showReport') {
    description = 'Print report after preparation step'
    doFirst {
        println 'showReport: start'
    }
}

// A task not in showReport's graph.
tasks.register('unusedTask') {
    group = 'learning'
    doLast {
        println 'unusedTask: executed'
    }
}
```

### 6.3. Kotlin Configuration — `build.gradle.kts`

```kotlin
plugins {
    id("base")
}

val prepareData = tasks.register("prepareData") {
    group = "learning"
    description = "Prepare data"
    doLast {
        println("prepareData: ready")
    }
}

tasks.register("showReport") {
    group = "learning"
    dependsOn(prepareData)
    doLast {
        println("showReport: done")
    }
}

tasks.named("showReport") {
    description = "Print report after preparation step"
    doFirst {
        println("showReport: start")
    }
}

tasks.register("unusedTask") {
    group = "learning"
    doLast {
        println("unusedTask: executed")
    }
}
```

### 6.4. Running and Reading Stdout

In the project directory with the Gradle Wrapper:

```bash
./gradlew -q showReport
```

Stdout printed by the task actions **in exact order**:

```text
prepareData: ready
showReport: start
showReport: done
```

Explanation:

1. `showReport` has `dependsOn(prepareData)`. Therefore Gradle must execute `prepareData` before `showReport`.
2. `showReport`'s `doFirst` prints `showReport: start` before `doLast` prints `showReport: done`.
3. `unusedTask` is registered, but is neither selected nor a dependency of `showReport`, so its action does not appear.

You can verify this yourself:

```bash
./gradlew tasks --all
./gradlew showReport --dry-run
./gradlew -q unusedTask
```

`tasks --all` lists tasks and descriptions (if present). `--dry-run` shows which tasks are selected in the graph, yet **does not execute task actions**; therefore do not expect the three action output lines when using `--dry-run`. The last command prints `unusedTask: executed`. Status lines printed by Gradle itself may vary by version and log flags, while the behavioral stdout of the example is explained above.

On Windows, use `gradlew.bat` instead of `./gradlew`. If you are in a new directory without a Wrapper yet, run `gradle wrapper` using an installed Gradle first.

**Example limitation:** these tasks only print text; they do not define input/output files. Do not infer that they automatically gain incremental build, up-to-date checks, or build caching like real compilation tasks.

## 7. Connecting Tasks via `TaskProvider`: Understanding the Task Graph Properly

### 7.1. Linking with a Provider Kept from `register`

**Groovy DSL:**

```groovy
def generate = tasks.register('generate') {
    doLast { println 'generate' }
}

tasks.register('publishResult') {
    dependsOn generate
    doLast { println 'publishResult' }
}
```

**Kotlin DSL:**

```kotlin
val generate = tasks.register("generate") {
    doLast { println("generate") }
}

tasks.register("publishResult") {
    dependsOn(generate)
    doLast { println("publishResult") }
}
```

When running `publishResult`, `generate`'s action runs first. The provider lets Gradle know the task dependency without forcing the user to call `generate.get()`.

### 7.2. Obtaining a Provider with `named` and Using `dependsOn`

If `generate` was already registered elsewhere in the same project:

```kotlin
tasks.register("publishResult") {
    dependsOn(tasks.named("generate"))
    doLast {
        println("publishResult")
    }
}
```

`named` looks up an existing task. If the task does not exist, the lookup may fail; do not call `register("generate")` a second time to mask the error. For code in the same scope, prefer using the provider variable returned by `register` to avoid relying on string names.

### 7.3. Strong and Soft Relationships

| API | Meaning for the Task Graph |
| --- | --- |
| `dependsOn(otherProvider)` | Selects the other task as a prerequisite and executes it before the current task. |
| `finalizedBy(otherProvider)` | Attaches a finalizer task to run after the current task according to Gradle rules. |
| `mustRunAfter(otherProvider)` | Enforces order when both tasks are selected; **does not pull** the other task into the graph. |
| `shouldRunAfter(otherProvider)` | Weaker ordering hint; also does not pull the other task into the graph. |

Ordering relationships belong to the **Task graph**. They differ from library declarations in `dependencies { implementation(project(":core")) }`, which describe **software/classpath dependencies**. For Java projects using code from another project, declare proper project dependencies rather than mechanically substituting `dependsOn(":core:build")`.

## 8. Avoiding the Mistake of Configuring Another Task Inside a Configuration Action

A characteristic risk of lazy APIs is that a configuration action may run immediately, late, or not at all during a given build. Therefore, **only mutate the task currently being configured inside its own action**—never modify another task from inside this task's closure.

**Kotlin — error-prone approach:**

```kotlin
val check = tasks.register("checkCustom")

tasks.register("verifyCustom") {
    // Configuring verifyCustom, yet mutating checkCustom.
    check.get().dependsOn(this)
}
```

The snippet above both forces realization of `checkCustom` via `get()` and only establishes the dependency when `verifyCustom` gets realized. If `checkCustom` runs before `verifyCustom` ever needs realization, the relationship configuration will not behave as expected.

**Kotlin — proper approach:**

```kotlin
val verify = tasks.register("verifyCustom") {
    doLast {
        println("verifyCustom")
    }
}

tasks.register("checkCustom") {
    dependsOn(verify)
}
```

If `checkCustom` was already registered earlier:

```kotlin
val check = tasks.register("checkCustom")
val verify = tasks.register("verifyCustom")

check.configure {
    dependsOn(verify)
}
```

In Groovy, `check.configure { dependsOn verify }` works similarly. **Only configuring the task to which the current closure belongs** is an essential principle for predictable build results.

## 9. `named` with Plugin-Created Tasks and Typed Tasks

Many plugins create tasks automatically. For example, the Java plugin provides `test`, `compileJava`, and `jar`. If you only want to configure `test`, use `named`—do not call `register("test")` with a duplicate name.

**Groovy DSL:**

```groovy
plugins {
    id 'java'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
```

**Kotlin DSL:**

```kotlin
import org.gradle.api.tasks.testing.Test

plugins {
    id("java")
}

tasks.named<Test>("test") {
    useJUnitPlatform()
}
```

Here `Test` is the type of the test task. In Kotlin, `tasks.named<Test>("test")` lets the compiler recognize `useJUnitPlatform()` on `Test`. This pattern is **configuration**, not a complete test program: to actually run tests, you need test sources and the corresponding test engine/runtime dependencies.

If the task/plugin does not exist yet at the time `named` is called, you will get an error. Apply the plugin to the right project before looking up its tasks. Kotlin DSL may also provide accessors like `tasks.test { ... }` when plugins and schemas allow, though `named<Test>` clearly expresses lookup by name and type.

### Configuring a Group of Tasks: `withType` + `configureEach`

If you want every `JavaCompile` task to use UTF-8:

**Groovy DSL:**

```groovy
plugins {
    id 'java'
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
```

**Kotlin DSL:**

```kotlin
import org.gradle.api.tasks.compile.JavaCompile

plugins {
    id("java")
}

tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
```

`tasks.named("compileJava")` targets **one specific task**; `tasks.withType<JavaCompile>().configureEach` applies lazily to **tasks of the matching type**. Avoid `tasks.all { ... }` and the eager callback form `withType(...) { ... }` if the goal is preserving configuration avoidance.

## 10. Distinguishing Lazy and Eager APIs When Reading Legacy Builds

| API | Typical Effect | Recommendation |
| --- | --- | --- |
| `tasks.register("x")` | Registers a new task, returns a provider. | Prefer when creating tasks. |
| `tasks.named("x")` | Gets a provider for an existing task. | Prefer when referencing/configuring tasks. |
| `task("x")` or Groovy `task x` | Legacy task-creation syntax, usually eager. | Migrate to `register` where appropriate. |
| `tasks.create("x")` | Creates and configures task eagerly. | Avoid in normal configuration. |
| `tasks.getByName("x")` | Gets task instance; can trigger realization. | Use `named` if you only need a reference. |
| `tasks.findByName("x")` | Looks up instance; can also realize task. | Consider lazy APIs or check plugin order. |
| `tasks.named("x").get()` | Forces `TaskProvider` to supply `Task` instance. | Use only when an API strictly requires the instance. |
| `tasks.withType(Type).configureEach { ... }` | Configures each task of the same type when needed. | Prefer for group configuration. |
| `tasks.all { ... }` | Can realize/configure every registered task. | Switch to `configureEach` where appropriate. |

When refactoring legacy build scripts, merely replacing `create` with `register` may **not be enough**: if the rest still calls `getByName`, `all`, or fetches instances early, many tasks still get realized. The benefits come from using lazy APIs throughout the entire path: **creation -> lookup -> configuration -> wiring**.

## 11. Task Paths in Multi-Project Builds

Suppose `settings.gradle` is:

```groovy
rootProject.name = 'demo'
include 'core', 'app'
```

In `core/build.gradle`, `tasks.register('prepare')` creates task `:core:prepare`. In `app/build.gradle`, the same `tasks.register('prepare')` creates task `:app:prepare`.

```bash
./gradlew :core:prepare
./gradlew :app:prepare
```

These two commands invoke two different tasks. `tasks.named("prepare")` inside `app/build.gradle.kts` looks inside `:app`'s task container. When encountering `Task with name ... not found`, verify the **task name and owning `Project`** before creating another task with the same role.

Cross-project relationships should rely on context-appropriate artifact/producer tasks. For instance, the Java plugin's `implementation(project(":core"))` allows Gradle to select the required artifact/producer; it solves a different problem from manually "ensuring `:core:build` runs before `:app:build`". Only create cross-project task relationships if the workflow truly demands it.

## 12. Observation Commands and Practical Verification

Using the example from section 6:

```bash
./gradlew help
./gradlew tasks --all
./gradlew showReport --dry-run
./gradlew -q showReport
./gradlew -q unusedTask
```

How to read the results:

- `help` is often a good test to detect build logic configuring unrelated tasks, though it is not absolute proof that zero tasks were realized.
- `tasks --all` shows known tasks and helps inspect names/groups/descriptions; the listing command itself may trigger realization depending on Gradle mechanics.
- `--dry-run` shows the planned graph without **executing task actions**. Configuration actions can still run while Gradle computes the graph.
- `-q showReport` performs a real run with concise Gradle logs, yielding the three stdout lines in section 6.
- `-q unusedTask` runs the task that does not depend on `showReport` and prints `unusedTask: executed`.

To measure **realized task counts** and identify what code forces realization in large projects, use configuration profiling tools / Build Scans when your environment permits. Compare against a baseline; do not rely solely on log line counts or one random run's timing.

## 13. Common Errors and How to Fix Them

| Error / Symptom | Why It Happens | How to Fix |
| --- | --- | --- |
| `Cannot add task 'x' ... already exists` | Called `register("x")` with an existing name. | Use `named("x")` to configure; do not register twice. |
| `Task with name 'x' not found` | `named` ran before task registration, wrong plugin or project. | Check plugin application order, task name, and `:module:tasks --all`. |
| `Unresolved reference: useJUnitPlatform` | Kotlin sees the task as generic `Task`. | Use `tasks.named<Test>("test")` and import `Test`. |
| Tasks configured when running `help` | `get()`, `create`, `getByName`, `all`, or eager plugin queries. | Keep providers; use `register`/`named`/`configureEach`. |
| Task actions do not run with `--dry-run` | Dry-run only builds the graph. | Run the real task and inspect stdout/artifacts. |
| `println` runs while computing the graph | It is in the configuration closure, not `doLast`. | Put execution work inside an action/task type. |
| `checkCustom` misses `verifyCustom` dependency | Modified `check` inside the config action of an unrealized `verify` task. | Configure the relationship on `check` itself with `dependsOn(verifyProvider)`. |
| Task in wrong module | Same name, different `TaskContainer`. | Verify `:core:task` vs. `:app:task`. |
| Confusing `dependsOn` with library dependencies | Task graph differs from software classpath dependencies. | Use `dependencies` with the appropriate plugin/configuration. |
| Task never shows `UP-TO-DATE` | Custom task does not declare appropriate inputs/outputs. | Use a task type and declare inputs/outputs; inspect caching behavior. |
| Still slow after switching to `register` | Another part of the build forces early task realization. | Audit `getByName`, `.get()`, `tasks.all`, eager callbacks, and plugins. |

## 14. Checklist for Writing Tasks Correctly

1. **New or existing task?** New -> `register`; existing -> `named`.
2. **Which Project does it belong to?** Identify the task path and where the plugin is applied.
3. **Which Task type?** Use `register<Copy>` / `named<Test>` in Kotlin when type-specific APIs are needed.
4. **What are the task's dependencies?** Pass providers to `dependsOn`/appropriate APIs; minimize `.get()`.
5. **Configuration or execution?** `group`/`description` in configuration; actual work in `doLast`/task actions.
6. **Modifying another task inside a configuration action?** Move that logic to the configuration action of the task being modified.
7. **Configuring one or many tasks?** `named` for a specific task; `withType(...).configureEach` for a group.
8. **Verified the graph and actions?** Run `tasks --all`, `--dry-run`, then the real task. For artifact-producing tasks, verify inputs/outputs, tests, and caching if applicable.

**Key takeaway:** `register` returns a **`TaskProvider` for a new task**, and `named` returns a **`TaskProvider` for an existing task**. Using providers consistently throughout configuration and relationship wiring helps Gradle avoid instantiating and configuring unneeded tasks, while actions still execute properly according to the task graph when requested by the user.

### Official Documentation

- [Gradle — Avoiding Unnecessary Task Configuration](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html) — configuration avoidance mechanics and lazy/eager APIs.
- [Gradle — Creating and Registering Tasks](https://docs.gradle.org/current/userguide/writing_tasks.html) — examples of `register`, `named`, and task actions.
- [Gradle — TaskContainer API](https://docs.gradle.org/current/javadoc/org/gradle/api/tasks/TaskContainer.html) — method signatures, return types, and duplicate-name errors.
- [Gradle — Task Configuration Avoidance Migration](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html#sec:task_configuration_avoidance_migration) — how to migrate from eager creation/configuration to providers.
