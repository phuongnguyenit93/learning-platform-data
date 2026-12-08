# Distinguishing Task Configuration Code from Task Execution Actions in Gradle

## 1. The problem: sitting in the same task block yet running at different times

A common question when learning Gradle: why does a `println` inside `tasks.register { ... }` sometimes appear while Gradle is preparing the build, while a `println` inside `doLast { ... }` only appears when the task runs? These two pieces serve **two different responsibilities**:

- **Task configuration code** describes what the task will do, what inputs/outputs it takes, which tasks it depends on, and what properties and execution rules it has. It builds the build model so Gradle can construct the plan.
- **Task execution actions** perform the actual work when the task is selected and allowed to run: generating files, compiling, copying data, running tests, printing work-related messages, etc.

You cannot conclude that "every line inside the braces of `tasks.register { ... }` is a task action". You must check whether the code sits directly in configuration or inside an action such as `doFirst { ... }` / `doLast { ... }`.

Small example in Kotlin DSL:

~~~kotlin
tasks.register("chao") {
    println("CONFIG: dang cau hinh task chao")

    doLast {
        println("ACTION: xin chao!")
    }
}
~~~

The `CONFIG` line runs when Gradle **actually configures/realizes task `chao`**. The `ACTION` line belongs to an execution action, running **when the task is executed** and not skipped. The two lines do not share the same timing and do not share the same execution guarantee.

## 2. Connection to the three build lifecycle phases

In a typical invocation, Gradle has three conceptual phases:

| Phase | What does Gradle do? | Examples of related code |
| --- | --- | --- |
| **Initialization** | Identifies settings, which projects participate in the build, and the initial environment | `settings.gradle` / `settings.gradle.kts` |
| **Configuration** | Evaluates build scripts, applies plugins, registers and configures the task model, determines the task graph to run | `plugins { }`, `dependencies { }`, `tasks.register(...)`, `group`/`description` values, `dependsOn(...)` |
| **Execution** | Executes the selected tasks according to dependencies and conditions; runs actions as needed | `doFirst { }`, `doLast { }`, actions of task types like `JavaCompile` or `Copy` |

General sequence:

~~~text
Run ./gradlew <task-name>
        |
        v
[Initialization]
  read settings, determine projects
        |
        v
[Configuration]
  read build scripts, register tasks
  configure realized tasks when needed
  determine dependencies/execution graph
        |
        v
[Execution]
  task selected + conditions met?
       |             |
      Yes            No
       |             |
  execute action   UP-TO-DATE / FROM-CACHE /
       |           SKIPPED / NO-SOURCE ...
  write outputs
~~~

**Two notes to read the diagram correctly:**

1. With *configuration avoidance*, `tasks.register` only performs **lazy registration**. The configuration block passed to `register` does not necessarily run right at the registration line. It runs **when Gradle realizes the task**, usually when the task needs to enter the graph or code requests it early. Thus, "task configuration code" names the **role** of the code, not a guarantee that the block runs as soon as the script file is read.
2. When **Configuration Cache** can reuse the configuration from a previous run, Gradle may not re-evaluate build scripts as usual. Therefore, running Gradle does not guarantee that configuration-time `println` lines are printed again. In the experiments below, use `--no-configuration-cache` to clearly observe the standard behavior.

## 3. How to identify configuration code and actions directly in a build script

Complete Groovy DSL example, `build.gradle`:

~~~groovy
println 'CONFIG SCRIPT: dang danh gia build.gradle'

tasks.register('chao') {
    group = 'learning'
    description = 'Minh hoa config va action'

    println 'CONFIG TASK: dang cau hinh chao'

    doFirst {
        println 'ACTION FIRST: truoc cac action tiep theo'
    }

    doLast {
        println 'ACTION LAST: xin chao Gradle'
    }
}
~~~

Equivalent Kotlin DSL version, `build.gradle.kts`:

~~~kotlin
println("CONFIG SCRIPT: dang danh gia build.gradle.kts")

tasks.register("chao") {
    group = "learning"
    description = "Minh hoa config va action"

    println("CONFIG TASK: dang cau hinh chao")

    doFirst {
        println("ACTION FIRST: truoc cac action tiep theo")
    }

    doLast {
        println("ACTION LAST: xin chao Gradle")
    }
}
~~~

**Choose only one of the two files** to run the experiment in a Gradle project that has the Wrapper; this example requires no Java sources, has no external repository dependencies, and aligns with modern Gradle task usage.

Line-by-line breakdown:

| Line / block | Classification | When does it run or take effect? |
| --- | --- | --- |
| `println` at top of build script | Build-script-level configuration code | When the script is actually evaluated; not an action of `chao` |
| `tasks.register("chao")` | Task registration | When the script is evaluated, returns a `TaskProvider`; does not execute the task itself |
| `group = ...`, `description = ...` | Task property configuration | When the task is realized and its configuration block is applied |
| `println("CONFIG TASK...")` | Task configuration code | Runs when the configuration block is applied; **not** an action |
| `doFirst { ... }` | Declaring/prepending an action at the start of the action list | The closure/lambda body runs when the task actually executes |
| `doLast { ... }` | Declaring/appending an action at the end of the action list | The body runs after preceding actions when the task actually executes |
| The `println` body inside `doFirst` / `doLast` | Action work | Does not run merely because Gradle is building the task graph |

**Common source of confusion:** when executing the call `doLast { ... }` during configuration, Gradle only **attaches an action** to the task. It does not immediately execute the statements **inside** that closure/lambda.

## 4. Testing individual commands and observing the results

From the directory containing the Wrapper: use `./gradlew` on Linux/macOS or `.\gradlew.bat` on Windows. If the project uses the Groovy or Kotlin script from Section 3, run:

~~~bash
# Linux/macOS
./gradlew -q help --no-configuration-cache
./gradlew -q chao --no-configuration-cache
./gradlew chao --dry-run --no-configuration-cache --console=plain
~~~

~~~powershell
# Windows PowerShell
.\gradlew.bat -q help --no-configuration-cache
.\gradlew.bat -q chao --no-configuration-cache
.\gradlew.bat chao --dry-run --no-configuration-cache --console=plain
~~~

### 4.1. Running `help`: configures the build without running `chao`'s actions

With the standalone script from Section 3, running `help` normally evaluates the project-level script, so it prints the `CONFIG SCRIPT` line in addition to the `help` task output. Because `chao` is registered lazily and is not needed to execute `help`, the `CONFIG TASK` block is usually **not realized**, and there are certainly **no ACTION lines from `chao`**.

Note that other tools, plugins, or task inspection methods can proactively realize tasks, causing the `CONFIG TASK` block to run even though the task is not executed. Therefore, do not use the appearance of a config line to prove that a task action ran.

### 4.2. Running `chao`: configuration first, actions after

With the Groovy script from Section 3, when running `./gradlew -q chao --no-configuration-cache` in a simple project without extra plugins or scripts, the lines printed by **the example code itself** in order are:

~~~text
CONFIG SCRIPT: dang danh gia build.gradle
CONFIG TASK: dang cau hinh chao
ACTION FIRST: truoc cac action tiep theo
ACTION LAST: xin chao Gradle
~~~

With the Kotlin version, the order and contents are identical except the first line names `build.gradle.kts`:

~~~text
CONFIG SCRIPT: dang danh gia build.gradle.kts
CONFIG TASK: dang cau hinh chao
ACTION FIRST: truoc cac action tiep theo
ACTION LAST: xin chao Gradle
~~~

`-q` (quiet) reduces Gradle logs; Gradle/Wrapper may still display environment information or separate warnings. The order to remember is: script evaluation → task configuration when the task is realized → execution of registered actions in order.

### 4.3. Running `--dry-run`: builds the plan without executing actions

The command `./gradlew chao --dry-run --no-configuration-cache` still needs to prepare the task graph; configuration code may run. However, Gradle **does not execute task actions**. Therefore, the `ACTION FIRST` and `ACTION LAST` lines from the example do not appear. The output may contain lines describing tasks with `SKIPPED` printed by Gradle.

This is a simple way to check whether a `println` statement or API call resides in configuration or in an action: if it still happens under `--dry-run`, it is very likely behavior during configuration/initialization (or from another plugin), not a task action executed by Gradle.

## 5. Registered, realized, and executed are three distinct states

Three related but non-identical concepts:

1. **Registered:** Gradle knows a task exists by name and how to create/configure it when needed. `tasks.register("a") { ... }` returns a `TaskProvider`; registration alone **does not run the task**.
2. **Realized/configured:** the task object has been created and its configuration applied. At this point, a `println` directly inside task configuration can run, even if the task is subsequently not selected for execution.
3. **Executed:** the task is in the execution graph and Gradle actually runs its necessary actions. If skipped/up-to-date/cache hit, the actions may not run.

Kotlin DSL example:

~~~kotlin
val taskA = tasks.register("taskA") {
    println("CONFIG: taskA was realized")
    doLast {
        println("ACTION: taskA")
    }
}

tasks.named("taskA") {
    description = "Dang ky va cau hinh lazy"
}
~~~

- `tasks.register` creates a *provider* so Gradle can defer creating the task.
- `tasks.named("taskA") { ... }` adds configuration **to an already-registered task**, generally remaining lazy; it does not necessarily run the configuration block immediately.
- Calling `taskA.get()` elsewhere forces the provider to supply the task object and can cause the task to be realized early. In real build scripts, only call `get()` when there is a clear need.
- `tasks.create(...)` and many direct task lookups like `tasks.getByName(...)` are more eager; avoid using them merely to configure a task that can be configured via a provider.

Remember: **configuration avoidance** optimizes away configuring unrelated tasks. It allows the timing of `CONFIG TASK` to vary. However, when a task's action executes, that task has already been appropriately realized/configured before the action begins.

## 6. Task configuration is more than just group and description

Configuration also defines dependency relationships, inputs/outputs, execution conditions, and values that actions will use. Full Kotlin DSL example:

~~~kotlin
tasks.register("chuanBi") {
    group = "learning"
    doLast {
        println("ACTION: chuanBi")
    }
}

tasks.register("dongGoi") {
    group = "learning"
    dependsOn("chuanBi")

    println("CONFIG: dongGoi depends on chuanBi")

    doLast {
        println("ACTION: dongGoi")
    }
}
~~~

Groovy DSL version:

~~~groovy
tasks.register('chuanBi') {
    group = 'learning'
    doLast {
        println 'ACTION: chuanBi'
    }
}

tasks.register('dongGoi') {
    group = 'learning'
    dependsOn 'chuanBi'

    println 'CONFIG: dongGoi depends on chuanBi'

    doLast {
        println 'ACTION: dongGoi'
    }
}
~~~

Run `./gradlew -q dongGoi --no-configuration-cache` in a test project. The line `CONFIG: dongGoi depends on chuanBi` belongs to configuration; Gradle uses `dependsOn` to place `chuanBi` in the graph before `dongGoi`. When both are allowed to execute, the two action lines appear in order:

~~~text
ACTION: chuanBi
ACTION: dongGoi
~~~

The configuration line of `dongGoi` may print before both lines above; you cannot infer configuration order across different tasks solely from action order. `dependsOn` determines **execution order** by dependency, not a guarantee of the order in which tasks are realized/configured.

### 6.1. Tasks with "hidden" actions inside the task type

Not every task displays its main work in `doFirst` or `doLast` inside the build script. Gradle plugins and task types can define built-in actions, such as `JavaCompile` compiling Java, `Test` running tests, and `Copy` copying files. When you configure:

~~~kotlin
tasks.register<Copy>("saoChep") {
    from("src/docs")
    into(layout.buildDirectory.dir("copied-docs"))
}
~~~

the `from(...)` and `into(...)` calls set the source/destination **during configuration**. The actual copy work is performed by the action defined by the `Copy` task type when `saoChep` runs. If the source directory contains no files, the result may be `NO-SOURCE` or no outputs needing creation, depending on how the task is defined and the actual state.

The same applies to Groovy DSL:

~~~groovy
tasks.register('saoChep', Copy) {
    from 'src/docs'
    into layout.buildDirectory.dir('copied-docs')
}
~~~

Thus, the right question for classification is: **"Is this line configuring the task model, or is it inside an action called by Gradle at execution time?"** Do not judge solely by whether a method name sounds like an action (such as `from` or `into`).

## 7. How do build outcomes and skip mechanisms affect actions?

A task that **has already been configured** may still skip running its actions if Gradle decides the work is unnecessary or invalid to run:

| State / scenario | Task configuration | Execution action |
| --- | --- | --- |
| Task selected, needs normal execution | Configured as needed | Runs |
| Task determined `UP-TO-DATE` by Gradle | Task has enough model info to evaluate status | Action is usually skipped |
| Task restored `FROM-CACHE` | Necessary configuration is present | Action does not run to recompute output; output is restored from Build Cache |
| Task `SKIPPED` because `onlyIf` returns false or task is disabled | May have been configured | Does not run |
| Task `NO-SOURCE` | May have been configured | Main work is skipped because there are no sources |
| `--dry-run` | Still determines the task graph | Actions are not executed |
| Configuration Cache reused | Script evaluation/configuration may be skipped via saved state | Task action still runs if the task actually needs to execute |

These labels are common outcomes, though not all task types have identical input/output or caching mechanisms. A task with no declared outputs (such as a task that only calls `println`) usually continues running its action every time it is requested, unless another skip condition applies. Hence, experimenting with `chao` from Section 3 is better for observing actions than picking a task that already has `UP-TO-DATE` outputs.

Also distinguish:

- **Build Cache** reuses *task results* when a task is cacheable and inputs and conditions match sufficiently.
- **Configuration Cache** reuses the *build configuration model* and related state, reducing re-execution of configuration code.
- **Incremental build / up-to-date checks** use input/output information to decide whether a task needs to execute.

These are three distinct mechanisms. In particular, **not seeing a CONFIG line** on a run with Configuration Cache does not mean task actions did not run; and **not seeing an ACTION line** can be caused by the task not being in the graph, being skipped, hitting cache, or `--dry-run`.

## 8. Where should I/O, side effects, and heavy logic go?

Configuration should primarily **describe** work, not perform that work. Anti-pattern example in Kotlin DSL:

~~~kotlin
tasks.register("taoBaoCao") {
    // DO NOT: run I/O inside task configuration.
    val inputText = file("data/source.txt").readText()
    println("Da doc du lieu: " + inputText.length)

    doLast {
        println("Xu ly: " + inputText)
    }
}
~~~

The problem is that the file is read as soon as the task is realized, without waiting for the action to execute. It could be read merely when inspecting tasks, slowing down configuration, creating implicit dependencies, failing if the file has not yet been generated, or making it difficult for Configuration Cache to track. The input data is only read once at configuration time, whereas learners usually intend to read the data at execution time.

A cleaner demonstration, using an action to process data in the project (Kotlin DSL):

~~~kotlin
val inputFile = layout.projectDirectory.file("data/source.txt")

tasks.register("taoBaoCao") {
    group = "learning"
    description = "Doc noi dung cua mot file khi task thuc thi"

    inputs.file(inputFile)

    doLast {
        val text = inputFile.asFile.readText()
        println("Noi dung dau vao: " + text.trim())
    }
}
~~~

The second snippet assumes `data/source.txt` exists, and because `inputs.file(inputFile)` is declared, Gradle knows the file is a task input. If the file does not exist, Gradle may report an input validation error; create the file before running or adjust the declaration if a missing file is valid. For tasks with real outputs, also declare `outputs.file(...)`/`outputs.dir(...)` (or use a custom task type with input/output annotations) so up-to-date checks and caching work accurately.

**Be cautious with Configuration Cache:** using `doLast` puts work into execution, but `doLast` itself **does not automatically guarantee** the action is Configuration Cache-compatible. Actions must not depend on `Project`, script instances, undeclared internal services, or non-serializable state at execution time. For larger build logic, define a **custom task type** using `Property`/`RegularFileProperty`/`DirectoryProperty` properties, declare `@Input`/`@InputFile`/`@OutputFile`, and place the work in a `@TaskAction` method.

### 8.1. Custom task type template to show a clear boundary

Kotlin DSL example in `build.gradle.kts`, showing a minimal task type compatible with standard Gradle Kotlin DSL:

~~~kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.TaskAction
import org.gradle.api.provider.Property

abstract class BaoTinTask : DefaultTask() {
    @get:Input
    abstract val loiChao: Property<String>

    @TaskAction
    fun thucHien() {
        println("ACTION: " + loiChao.get())
    }
}

tasks.register<BaoTinTask>("baoTin") {
    group = "learning"
    description = "Task type co @TaskAction"
    loiChao.set("Xin chao tu custom task")
}
~~~

The `loiChao.set(...)` part is **input value configuration**. The `thucHien()` method annotated with `@TaskAction` is the **execution action**. This is a clearer organization for complex tasks than stuffing lots of I/O into a configuration closure. This example only prints a message and has no output file, so it does not demonstrate output caching; to cache results, design outputs and declare appropriate cacheability.

## 9. How to read `build.gradle` and `build.gradle.kts` in a real project

When encountering a task, read in this order:

1. **Where is the task declared?** `tasks.register(...)`, `tasks.named(...)`, `tasks.create(...)`, or registered automatically by a plugin? Read the relevant plugin if you do not see the task definition.
2. **What is the task type?** `DefaultTask`, `Copy`, `JavaCompile`, `Test`, custom class... The task type indicates whether Gradle already provides built-in actions.
3. **Which lines set properties?** `group`, `description`, `dependsOn`, `enabled`, `inputs`, `outputs`, `onlyIf`, extension/task-type properties... These are configuration.
4. **Which actions run?** Look for `doFirst`, `doLast`, and `@TaskAction` in the task type/plugin. `doFirst`/`doLast` may appear in a plugin or another configuration block, not necessarily in the exact snippet you are looking at.
5. **Are there lazy providers?** `TaskProvider`, `Provider`, `Property`, and `tasks.named` defer value retrieval/configuration. Do not call `get()` early just "to be sure".
6. **Is the task actually selected?** Check the CLI task name, `dependsOn`, and the execution graph. A defined task that is not selected will not run its actions.
7. **What could cause the action to be skipped?** Up-to-date state, Build Cache, `onlyIf`, `enabled`, `NO-SOURCE`, `--dry-run`, or a custom task condition.

In Groovy DSL:

~~~groovy
tasks.named('test', Test) {
    useJUnitPlatform()
    doFirst {
        println 'ACTION: test sap chay'
    }
}
~~~

In Kotlin DSL:

~~~kotlin
tasks.named<Test>("test") {
    useJUnitPlatform()
    doFirst {
        println("ACTION: test sap chay")
    }
}
~~~

**The two snippets above are only configuration snippets**, not standalone programs: the `java` plugin (or another plugin creating the `test` task) must be applied, with an appropriate `Test` type and necessary test dependencies. `useJUnitPlatform()` configures how the `test` task runs, while `println` inside `doFirst` is an action. If Gradle skips the `test` task because there are no tests or it does not need to run, the action line may not appear.

## 10. Debugging: proving when a line runs

When suspecting code is in the wrong phase, use a small, repeatable procedure:

**Step 1.** Add print statements that clearly distinguish where code runs; use prefixes `CONFIG SCRIPT`, `CONFIG TASK`, and `ACTION` as in Section 3. Avoid flooding every task in the project with logs.

**Step 2.** Run `help` and the target task, disabling Configuration Cache during the experiment:

~~~bash
./gradlew -q help --no-configuration-cache
./gradlew -q chao --no-configuration-cache
~~~

**Step 3.** Try `--dry-run`. If action lines disappear while config lines remain, that matches the split between the two roles. Note that plugins may log elsewhere, so identify your own lines accurately.

**Step 4.** If a task has outputs and is `UP-TO-DATE`/`FROM-CACHE`, inspect status logs:

~~~bash
./gradlew chao --info --console=plain --no-configuration-cache
~~~

For a real task with outputs, you can diagnose a single run with `--rerun-tasks --no-build-cache --no-configuration-cache` when verifying that the action runs under valid input conditions. `--rerun-tasks` bypasses normal up-to-date checks; it does not force actions of disabled tasks, tasks skipped by `onlyIf`, tasks with no sources, or tasks with validation errors.

**Step 5.** If Configuration Cache is enabled in a real project, run the same request again and observe cache reuse messages. Differences in how many times `CONFIG` is printed are not necessarily bugs; check whether the caching mechanism is in effect.

**Step 6.** If a `println` outside `doLast` represents heavy work (file writes/network calls/data processing) occurring in the configuration phase, move the actual logic into a task action or custom task type. At the same time, declare appropriate inputs/outputs and review Configuration Cache compatibility.

### Common cognitive errors

| Misconception | Accurate understanding |
| --- | --- |
| "Code written inside `tasks.register { }` only runs when the task is invoked." | Configuration lines run when the task is realized; **only action bodies** are execution work. |
| "`tasks.register` immediately creates and configures the entire task." | `register` registers lazily; Gradle realizes/configures on demand. |
| "Seeing a `CONFIG` line means the task ran." | A task can be configured due to inspection/graph setup even when not executed. |
| "Having `doLast` means the action always runs on every Gradle call." | Actions can be skipped because the task is not in the graph, skipped, up-to-date, cache hit, dry-run... |
| "`--dry-run` skips the entire Gradle lifecycle." | Gradle still resolves the model and task graph; it only skips running actions. |
| "`--no-build-cache` also disables Configuration Cache." | These are two separate mechanisms with two separate toggle flags. |
| "`from`/`into` in a `Copy` task already performs the copy." | They configure source/destination; the task type's action performs the copy. |
| "Simply moving code into `doLast` makes it optimal and cache-safe." | You must declare inputs/outputs, avoid accessing project state at execution, and follow compatibility rules. |

## 11. Self-check exercises

**Exercise 1 — Classify lines.** Given the Kotlin DSL snippet:

~~~kotlin
tasks.register("kiemTra") {
    group = "learning"
    println("A")
    doLast {
        println("B")
    }
}
~~~

Answer: `group = ...` and `println("A")` belong to **task configuration**. `println("B")` is an **action**. If you call `./gradlew help` and task `kiemTra` is not realized, neither A nor B appears; if the task is realized without executing, A may appear without B.

**Exercise 2 — Choose a verification command.** If you want to see how configuration runs while ensuring task actions do not execute, which command do you use? **`./gradlew kiemTra --dry-run --no-configuration-cache`**. This command lets you observe the planning phase without running actions.

**Exercise 3 — Two tasks with a dependency.** Task `kiemTra` declares `dependsOn("chuanBi")`. Why do you see `chuanBi`'s action first when calling `kiemTra`? Because the **task dependency graph** requires `chuanBi` to run before `kiemTra`; that relationship is declared during configuration, and does not mean `chuanBi`'s configuration block must run before all configuration code of `kiemTra`.

**Exercise 4 — Configuration Cache.** After running a task a second time, `CONFIG SCRIPT` no longer appears, while `ACTION` still appears. Does that make sense? **Yes**, if Gradle reused the Configuration Cache and the task needed to run its action; check the actual build output to confirm.

**Exercise 5 — Inspecting a Copy task.** The script only has `from` and `into` in `tasks.register<Copy>`, without `doLast`. Can the task copy files? **Yes**; the `Copy` task type has its own built-in action.

**Exercise 6 — Propose a fix.** A script reads a large file and sends an HTTP request inside the task configuration block. What should be done? Move the execution code into a task action/custom task type, declare inputs/outputs where appropriate, and review Configuration Cache-compatible APIs. Do not perform expensive I/O merely because Gradle is planning the build.

## 12. Official documentation

- [Gradle Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html): initialization, configuration, execution.
- [Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `register`, `named`, `TaskProvider`, realization, and benefits of lazy configuration.
- [More About Tasks](https://docs.gradle.org/current/userguide/more_about_tasks.html): task actions, `doFirst`, `doLast`, dependencies, and the task model.
- [Incremental Builds and Build Caching](https://docs.gradle.org/current/userguide/incremental_build.html): inputs/outputs, up-to-date checks, and execution conditions.
- [Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): when task outputs can be reused.
- [Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configuration state, reuse, and compatibility requirements.
- [Developing Custom Gradle Task Types](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html): task classes, input/output properties, and `@TaskAction`.

**Target learning outcomes:** read a build script and accurately separate task registration/configuration from task actions; explain why configuration code can run when a task does not run; understand the effect of `tasks.register` and lazy realization; predict the effects of `--dry-run`, up-to-date checks, Build Cache, and Configuration Cache; and finally know how to place I/O and business logic in the proper place within a custom task.
