# Tracing a Build Command Through the Entire Gradle Lifecycle

## 1. Objective: understanding what Gradle does from receiving a command to returning a result

When running `./gradlew build`, the screen typically displays a series of tasks like `compileJava`, `test`, and `jar`. Yet those tasks are only the **most visible part**. Before executing a single task, Gradle determines which build is running, which projects participate, their plugins and configuration, which tasks match the user's request, and which ordering constraints must be respected.

A useful way to trace a build command is to ask six questions in order:

1. **Which command starts Gradle?** Using the Wrapper or a locally installed Gradle? What are the requested tasks and flags?
2. **Which build/projects is Gradle working on?** What does `settings.gradle` say about the build's name and structure?
3. **How is the build configured?** Which tasks, dependencies, and properties do `build.gradle` and plugins create/configure?
4. **Which tasks are selected?** What was requested directly and which dependency tasks were added to the plan?
5. **What did the tasks do?** Did task actions execute, or did Gradle skip them due to no sources / up-to-date / restored from cache?
6. **Where are the results and did it succeed?** Output files, reports, exit code, and which phase caused any failure?

This lesson walks through that exact flow with a **runnable** example, then compares it with `build` on a realistic Java project.

## 2. Three phases and a preparation step before them

Gradle's basic lifecycle model is:

```text
User: ./gradlew build
              |
              v
[Environment Prep] Wrapper / Gradle / JVM / arguments
              |
              v
[1. INITIALIZATION] Identify build, read settings, determine projects
              |
              v
[2. CONFIGURATION] Evaluate required config, apply plugins,
                   register/configure tasks and relationships
              |
              v
[TASK SELECTION / TASK GRAPH] Determine task set for current request
              |
              v
[3. EXECUTION] Schedule and process tasks by dependency relationships
              |
              v
[RESULT] BUILD SUCCESSFUL / BUILD FAILED; outputs, reports
```

**Initialization:** Gradle identifies the build and participating projects. The `settings.gradle` (or `settings.gradle.kts`) file typically sets `rootProject.name`, `include`s child projects, and configures plugin management and settings-level dependency repositories if applicable.

**Configuration:** Gradle constructs the project and task model from build scripts, plugins, and related configuration. In `build.gradle`, calling `tasks.register` declares tasks; the `dependencies` block describes libraries; `tasks.named(...)` configures existing tasks. Actions inside `doLast`/**`@TaskAction`** do not run merely because they are defined.

**Execution:** Gradle executes the task plan according to dependencies and ordering relationships. Each task may actually run its actions or be marked with a status indicating actions did not need to or could not run.

The **task graph** is not an independent "fourth phase" in the traditional three-phase model. It is the outcome of task selection and resolving execution relationships based on the configured model. To make learning easier, the diagram separates it as an observation checkpoint between configuration and execution.

Keep in mind: **reading a build script does not mean executing the tasks written in the script sequentially**.

## 3. Starting from the command: Wrapper, current project, and task names

In a directory containing the project's Wrapper files, on Linux/macOS run:

```bash
./gradlew build
```

On Windows PowerShell:

```powershell
.\gradlew.bat build
```

`gradlew` and `gradlew.bat` are the **Gradle Wrapper** scripts. They use the configuration in `gradle/wrapper/gradle-wrapper.properties` to determine the Gradle version the project requires; if that version is missing, the Wrapper can download it. Thus, the Wrapper keeps machines across a team more consistent than invoking a separate globally installed `gradle`, though it still requires a JVM and suitable network/dependency conditions.

Before reading `settings.gradle`, startup also parses command-line options: requested task names, log level, offline mode, cache settings, etc. **The Wrapper is not a task of the Java plugin**; it is how the tool is launched.

These three commands have different meanings:

| Command | Request |
| --- | --- |
| `./gradlew help` | Runs the help task, typically without compiling code |
| `./gradlew test` | Selects the `test` task of the applicable project along with its dependent tasks |
| `./gradlew build` | Selects the build lifecycle cycle defined by the project's plugins and configuration |

In a multi-project build, `./gradlew :app:build` explicitly targets task `build` of project `app`. The leading `:` represents the path from the root project; it is not the `src` source directory name.

Environment note: the Wrapper, Gradle Daemon, and dependency downloads may produce logs before or after traces from build scripts. Therefore, to trace accurately, we will explicitly print **phase labels** from configuration files and **action labels** from tasks.

## 4. A minimal practice project with predictable output

Create a `lifecycle-trace` directory and two files:

```text
lifecycle-trace/
├── settings.gradle
└── build.gradle
```

**`settings.gradle` (Groovy DSL):**

```groovy
println '[INIT] settings.gradle được đánh giá'
rootProject.name = 'lifecycle-trace'
```

**`build.gradle`:**

```groovy
plugins {
    id 'base'
}

println '[CONFIG] build.gradle được đánh giá'

tasks.register('prepareData') {
    group = 'learning'
    description = 'Giả lập bước chuẩn bị dữ liệu cho báo cáo'

    doLast {
        println '[EXEC] prepareData'
    }
}

tasks.register('makeReport') {
    group = 'learning'
    description = 'Giả lập bước tạo báo cáo'
    dependsOn(tasks.named('prepareData'))

    doLast {
        println '[EXEC] makeReport'
    }
}
```

The `base` plugin provides basic lifecycle tasks; the two tasks `prepareData` and `makeReport` are registered by us. They require no Java code and use no external libraries, keeping the example focused entirely on processing order.

If the project **already has a Wrapper** created by a tool/IDE, use the existing Wrapper. For a brand-new directory with only the two files above, a compatible Gradle installation is needed to generate the Wrapper once:

```bash
gradle wrapper
```

This command creates `gradlew`, `gradlew.bat`, and `gradle/wrapper/...`. Generating the Wrapper is also a Gradle invocation, so `[INIT]`/`[CONFIG]` lines may appear during setup.

Now run on Linux/macOS:

```bash
./gradlew --no-configuration-cache --console=plain -q makeReport
```

Or Windows PowerShell:

```powershell
.\gradlew.bat --no-configuration-cache --console=plain -q makeReport
```

The **lines printed by the example itself**, in order, are:

```text
[INIT] settings.gradle được đánh giá
[CONFIG] build.gradle được đánh giá
[EXEC] prepareData
[EXEC] makeReport
```

Here `-q` reduces Gradle logs and `--console=plain` makes logs less dependent on terminal UI. `--no-configuration-cache` makes the experiment easy to repeat even if the machine/project configuration enables configuration cache. Environment notices may appear alongside the four illustrated lines, yet **the order of the four labels in the example** is the basis for checking your mental model.

Read the result along the timeline:

1. `[INIT]` appears when Gradle evaluates settings and identifies the root project.
2. `[CONFIG]` appears while configuring the build, before executing either `doLast` action.
3. `[EXEC] prepareData` appears first because `makeReport` has `dependsOn`.
4. `[EXEC] makeReport` appears after the preparation step completes.

There is no rule saying "tasks written earlier run earlier" in the example. Action order comes from **dependency relationships**, not the position of the two `tasks.register` blocks in the file.

## 5. Tracing initialization: Gradle determines which build is running

In the example, the line:

```groovy
rootProject.name = 'lifecycle-trace'
```

sets the root project name. In a multi-project build, the settings file can declare:

```groovy
rootProject.name = 'shop'
include 'api', 'service'
```

Gradle then knows there is a root project `:` and child projects like `:api` and `:service`. Each project can apply its own plugins and have its own tasks. The concept of a **build** (a group of projects coordinated by settings) is broader than a **task**, and a project is also not synonymous with a Java source set.

Common symptoms of errors during initialization:

- Syntax errors in the settings file or invalid plugin management configuration.
- Declared child project names/paths with mismatched directory configuration.
- Failure to initialize the Gradle environment or resolve configuration during the settings phase.

At this stage, you cannot blame `compileJava` or `test` because they have not run yet. Read **first the message where Gradle states the error file and line**; if it points to `settings.gradle`, the starting point for investigation usually lies in initialization.

**Do not equate** every log line appearing before the first task with initialization: part of it may belong to starting the Daemon, downloading Gradle, checking the JVM, or configuration.

## 6. Tracing configuration: registering tasks differs from running tasks

In the sample `build.gradle`, the statement:

```groovy
tasks.register('prepareData') {
    doLast {
        println '[EXEC] prepareData'
    }
}
```

carries two layers of meaning:

- `tasks.register('prepareData')` registers a task using demand-driven configuration (**configuration avoidance**). Gradle can defer realizing/detailed configuration of the task until needed.
- `doLast { ... }` declares the action to be invoked **when the task executes**. It does not run when Gradle evaluates the script at the top level.

By contrast, the line:

```groovy
println '[CONFIG] build.gradle được đánh giá'
```

sits at the top level of the script and therefore executes when Gradle evaluates the script during configuration. That is why even a command merely viewing help can print `[CONFIG]`.

Try running:

```bash
./gradlew --no-configuration-cache --console=plain -q help
```

Normally you still see the example's `[INIT]` and `[CONFIG]`, but not `[EXEC] prepareData` or `[EXEC] makeReport` because those two tasks were not requested. Gradle still needs the appropriate configuration model to select/handle the `help` target.

**Design lesson:** Do not put file writes, service calls, system commands, or real data mutations at the top level of `build.gradle` just to "make the build work". Such side effects can happen even when users run `help` or commands merely inspecting configuration. Move them into appropriate tasks and declare inputs/outputs whenever possible.

When configuring standard tasks provided by plugins, prefer APIs like `tasks.named('test', Test) { ... }`. When creating new tasks, prefer `tasks.register`. This aligns with configuration avoidance; using eager configuration APIs unnecessarily can slow down large builds.

## 7. From the `makeReport` request to the task graph

The user only requested `makeReport`. Because this task declares:

```groovy
dependsOn(tasks.named('prepareData'))
```

Gradle pulls the prerequisite task into the plan. Visualization:

```text
Direct request: makeReport
          |
          v
Task graph:
:prepareData ---> :makeReport
                 (must follow prepareData)
```

Distinctions to keep clear:

| Relationship in Gradle | Effect | Automatically adds the other task to the plan? |
| --- | --- | --- |
| `dependsOn(x)` | The task under consideration depends on processing `x` first | Yes |
| `mustRunAfter(x)` | If both are selected, the task under consideration must run after `x` | No |
| `shouldRunAfter(x)` | Ordering preference if scheduling permits | No |
| `finalizedBy(x)` | Registers a trailing/cleanup task after the specified task | Yes, via the finalizer mechanism |
| `onlyIf { ... }` | Condition for running the task's actions | Does not create a dependency relationship |

**`dependsOn` expresses necessity, not automatic data passing.** If one task generates files for another task, the consuming task must also declare proper input files, or wire through the producer task's provider/output so Gradle understands data flow and checks inputs/outputs accurately.

Two tasks without dependency/ordering constraints may be processed in any order, especially when build configuration allows parallel execution. Do not rely on file appearance order or an accidental order from one run.

A valid task graph must avoid dependency cycles. If A needs B, B needs C, and C needs A, Gradle cannot establish a valid order and will report an error rather than executing the cycle.

## 8. Observing the task graph without running actions via `--dry-run`

Run:

```bash
./gradlew --no-configuration-cache --console=plain makeReport --dry-run
```

Typically the observable lines include:

```text
[INIT] settings.gradle được đánh giá
[CONFIG] build.gradle được đánh giá
:prepareData SKIPPED
:makeReport SKIPPED
```

The two task lines may appear alongside other build logs. Crucially, there is **no** `[EXEC] prepareData` or `[EXEC] makeReport`. With `--dry-run`, Gradle builds the plan and displays tasks yet **does not run task actions**.

Here, `SKIPPED` is a consequence of **dry-run mode**. It does not prove the task is up-to-date, lacks inputs, or has an `onlyIf` condition returning `false`. To diagnose why a task was skipped in a real run, remove `--dry-run` and inspect the actual outcome.

Compare three experiments:

| Command | Evaluates settings/build script in sample mode? | Runs actions of the two custom tasks? |
| --- | --- | --- |
| `./gradlew -q help --no-configuration-cache` | Yes | No |
| `./gradlew makeReport --dry-run --no-configuration-cache` | Yes | No |
| `./gradlew -q makeReport --no-configuration-cache` | Yes | Yes, sequentially per dependency |

To avoid interference from configuration caching, the commands in the table intentionally disable configuration cache. The action outputs in the example can repeat because the two `doLast` tasks only print messages and **declare no outputs**, so there are no outputs for Gradle to judge up-to-date under normal input/output checks.

## 9. Tracing execution: task actions, statuses, and where outputs live

Once Gradle has a plan, it processes selected tasks according to constraints. However, "task present in the graph" and "task actually runs its action" are not identical.

Common statuses:

| Displayed status | Typical meaning |
| --- | --- |
| No special skip label and task runs action | Gradle performed the task's work |
| `UP-TO-DATE` | Gradle determined current outputs match input/output state per declared task info |
| `FROM-CACHE` | Gradle restored outputs from the build cache for a cacheable task meeting conditions |
| `NO-SOURCE` | Task has no matching sources to process |
| `SKIPPED` | Task was skipped due to a condition/mechanism; with `--dry-run`, all planned actions are skipped |
| `FAILED` | Task or processing step failed |

Specific statuses depend on the task, plugin, and configuration. A task with no Java sources can report `NO-SOURCE` on `compileJava`, while other tasks can still succeed. `UP-TO-DATE` does not mean Gradle skipped the entire build; the task was still in the plan but did not need to perform expensive actions.

**Some easily confused mechanisms:**

- **Up-to-date check:** Relies on declared input/output data and recorded state to decide whether a task needs to re-run.
- **Build cache:** Stores/restores outputs of cacheable tasks. Simply declaring outputs does not guarantee a task is automatically cacheable.
- **Configuration cache:** Stores configuration results so subsequent runs can reuse configuration and the task plan, reducing script evaluation. On a cache hit, `[INIT]`/`[CONFIG]` markers used in the example may not appear as in a cold run.
- **Gradle Daemon:** A Gradle process outliving a single command to reduce startup overhead. It does not make all tasks of a subsequent command count as already run.

Because configuration cache can skip re-evaluating scripts, when the goal is **learning the phase sequence**, use `--no-configuration-cache` as in the example. When the goal is **measuring real performance**, measure with your project's cache configuration rather than disabling all optimizations by default.

## 10. Following the real `build` command of the Java plugin

The small example above had `makeReport` and `prepareData` to make order easy to see. For a project applying the Java plugin:

```groovy
// build.gradle - a separate, minimal example for a Java project
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}
```

A runnable Java file under `src/main/java/demo/Hello.java`:

```java
package demo;

public final class Hello {
    private Hello() {
    }

    public static void main(String[] args) {
        System.out.println("Chào từ Gradle");
    }
}
```

In a new Java project with `settings.gradle` naming the root project, using a suitable JDK 17 and compatible Wrapper, run:

```bash
./gradlew --no-configuration-cache --console=plain build --dry-run
```

Tasks that **typically may appear** under the Java plugin's default configuration include `compileJava`, `processResources`, `classes`, `jar`, `assemble`, `compileTestJava`, `processTestResources`, `testClasses`, `test`, `check`, and `build`. Do not treat the displayed order as fixed across all projects: adding plugins, dependencies, new tasks, new source sets, or configuration changes can alter the graph.

Responsibility model:

```text
                             :build
                              /   \
                             /     \
                     :assemble     :check
                         |            |
                        :jar         :test
                         |            |
                      :classes    :testClasses
                         |            |
                compileJava /     compileTestJava /
                processResources  processTestResources
```

The graph above is a **simplified diagram** to help read task roles. Some relationships come from output/classpath wiring, some tasks may be `NO-SOURCE` when there are no Java tests or resources, and there are additional dependencies not shown in the diagram.

With the example's `Hello.java`, `compileJava` produces corresponding bytecode under `build/classes/java/main` and `jar` typically creates the JAR under `build/libs`. Without test classes, `compileTestJava` or `test` may have no sources to process; that is not an error. To run the program via `java -cp` or through the `application` plugin requires appropriate execution configuration; the Java plugin's `build` task primarily performs verification and packaging, and does not invoke `Hello`'s `main` by default.

To see clearly what tasks actually do:

```bash
./gradlew --no-configuration-cache --console=plain --info build
```

The `--info` log can provide reasons tasks were executed/skipped, source processing details, dependencies, and paths. This is a more useful observation than asserting that every task runs its action on every `build`.

## 11. How to read logs in the right order

When investigating a build with many tasks, proceed step by step:

**Step 1 — note the exact command and project.** Verify you are in the right build directory, which Wrapper is used, whether `build` or `:service:build` was requested, and whether `--offline`, `--parallel`, or `--configuration-cache` is active.

**Step 2 — check settings and configuration.** If the error mentions `settings.gradle`, plugin resolution, or build scripts, investigate those before touching Java sources. A script evaluation error can occur even if you only run `help`.

**Step 3 — inspect the task list/relationships.** Commands:

```bash
./gradlew --console=plain tasks --all
./gradlew --console=plain help --task build
./gradlew --console=plain build --dry-run
```

`tasks --all` helps find task names; `help --task` shows details of a task; `--dry-run` inspects the plan without running actions.

**Step 4 — run for real with an appropriate log level.**

```bash
./gradlew --console=plain --info build
```

`--console=plain` makes logs easy to save/compare, and `--info` adds diagnostic data. Exact details and log ordering depend on Gradle version, plugins, environment, and parallel execution.

**Step 5 — verify outputs.** With the Java plugin, check `build/classes`, `build/resources`, `build/libs`, `build/reports/tests`, and `build/test-results/test` corresponding to the tasks that ran. Simply seeing `:jar` succeed does not prove tests ran; inspect the target, task graph, and `test` results.

**Step 6 — classify the error by phase.** Read the message where Gradle identifies the file, line, task, or cause. If you need a stack trace to find the origin:

```bash
./gradlew --console=plain --stacktrace build
```

There is no fixed rule that the last line of the log is the root cause. Errors usually include a `* What went wrong:` block and a section pointing to the relevant task or script; the stack trace helps dig deeper after identifying the failing part.

## 12. Classifying a failure by lifecycle phase

| Symptom | What to suspect | Check first |
| --- | --- | --- |
| Wrapper fails to launch or cannot find Java | Environment preparation before project lifecycle | JDK, script execute permissions, Wrapper config |
| Syntax or path error in `settings.gradle` | Initialization | Settings file and project declarations |
| Plugin cannot be applied or `build.gradle` fails during evaluation | Configuration or related plugin/dependency resolution | Declaration placement, plugin id/version, repositories |
| Task `foo` not found | Task selection/project model | Task name, plugins, correct project path, `tasks --all` |
| `Circular dependency between ...` | Building task relationships | `dependsOn` cycle or dependencies generated by configuration |
| `Execution failed for task ':compileJava'` | Execution | Java inputs, toolchain, compiler errors |
| `Execution failed for task ':test'` | Execution | Test reports, assertions, test classpath |
| `:compileJava NO-SOURCE` | No sources for that task | Check `src/main/java` and `sourceSets` if code was expected |
| `:jar UP-TO-DATE` | Current outputs still match | Inputs/outputs and task state; do not assume an error by default |

**Do not confuse a failure in one task with a failure of Gradle overall.** Gradle can initialize and configure successfully and then fail on a specific test; the fix is completely different from `settings.gradle` failing to load.

A failed command can leave behind partial outputs from tasks that ran earlier. Therefore, **files appearing in `build` do not prove the entire build succeeded**. Rely on the final command result, exit code, and task reports.

## 13. Why can logs differ between runs?

There are at least five reasons worth remembering:

1. **Different task graphs.** `help`, `test`, and `build` select different targets. Subprojects and plugins also change the graph.
2. **Different input/output state.** After the first build, some tasks can be `UP-TO-DATE`.
3. **Different cache state.** Build cache can produce `FROM-CACHE`; configuration cache can skip re-evaluating many scripts and alter configuration traces.
4. **Different environments.** JVM, OS, permissions, plugins, dependencies, or network connectivity can produce different logs.
5. **Parallel execution.** When Gradle is configured to run independent tasks in parallel, the log line ordering of those tasks is not necessarily identical each time. `dependsOn` relationships must still be respected.

Therefore, **do not compare logs like an immutable text script**. Check invariants that must not change: prerequisite tasks must be processed before consuming tasks; required configuration is set up; task actions run only when selected and not skipped; outputs and final status match requirements.

To investigate performance, besides log levels you can use `--profile` if supported by your Gradle version to generate a local report in the `build` reports area. However, command duration is affected by startup overhead, configuration, dependency handling, and task execution combined. Do not conclude "task X is slow" solely from the total `BUILD SUCCESSFUL` time.

## 14. Pitfalls when observing and designing builds

**Pitfall 1: confusing `println` in a build script with a task action.** Top-level `println` belongs to configuration; `println` inside `doLast` belongs to the action when the task runs. Seeing only `[CONFIG]` after `help` is the expected behavior of the example.

**Pitfall 2: writing file-creation logic during configuration.** This operation can happen when merely listing tasks, wasting time or mutating data unexpectedly. Move real work into tasks and declare inputs/outputs.

**Pitfall 3: replacing `dependsOn` with `mustRunAfter`.** `mustRunAfter` only enforces order when both tasks are already in the plan; it does not automatically select required tasks. If `makeReport` truly needs data produced by `prepareData`, use `dependsOn` or an appropriate provider/output relationship.

**Pitfall 4: concluding `SKIPPED` in `--dry-run` means up-to-date.** In dry-run, task actions are intentionally skipped. A real run is needed to distinguish `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, or skip conditions.

**Pitfall 5: seeing a successful build result and assuming every task ran its action.** A build can succeed with many tasks intentionally skipped. What matters is that the final goal was satisfied, not how many tasks re-ran.

**Pitfall 6: believing configuration always re-executes every script.** With a compatible and enabled configuration cache, Gradle can reuse previous configuration; script-level phase markers in examples then no longer reflect all work Gradle reused. When learning or diagnosing, state explicitly whether caching is enabled/disabled.

**Pitfall 7: relying on task declaration order.** Gradle schedules by constraints; independent tasks have no guaranteed order. To prove ordering, point to a specific dependency edge or ordering constraint.

## 15. Practice verifying each phase yourself

Keep the two files from Section 4 unchanged and perform these experiments:

### Experiment A — comparing configuration and execution

Run:

```bash
./gradlew --no-configuration-cache --console=plain -q help
./gradlew --no-configuration-cache --console=plain -q makeReport
```

Answer: why can both commands print `[INIT]`/`[CONFIG]`, while only the second prints the two `[EXEC]` lines? Answer: Gradle must evaluate configuration to establish the build model; task actions run only for tasks in the execution plan.

### Experiment B — inspecting the task graph

Run:

```bash
./gradlew --no-configuration-cache --console=plain makeReport --dry-run
./gradlew --no-configuration-cache --console=plain prepareData --dry-run
```

Prediction: requesting `makeReport` pulls in `prepareData` as well; requesting `prepareData` alone does not pull in `makeReport`. `--dry-run` does not run the `doLast` lines.

### Experiment C — changing a dependency relationship

In `build.gradle`, try temporarily removing just the line `dependsOn(tasks.named('prepareData'))` and re-run the dry-run command for `makeReport`. Without the dependency, Gradle has no reason to select `prepareData` for that request. Restore the `dependsOn` line to preserve the intended behavior of the exercise.

This is only a mock example of two tasks printing messages. In a real project, deleting a dependency edge that a task needs can produce incorrect results; verify input/output relationships before changing them.

### Experiment D — observing skipped work

Switch to the Java project in Section 10 and run twice:

```bash
./gradlew --no-configuration-cache --console=plain build
./gradlew --no-configuration-cache --console=plain build
```

Observe the task statuses. If inputs and outputs are unchanged, some tasks may report `UP-TO-DATE`; if there are no test directories/files, some test-related tasks may report `NO-SOURCE`. Do not treat these labels as failures when the final command reports `BUILD SUCCESSFUL`.

### Experiment E — locating a failure point

Introduce an intentional syntax error in a copy of `build.gradle` and try `./gradlew help --stacktrace` to see configuration fail before any task action. Then fix the syntax and make a task action throw an exception to compare with the `Execution failed for task ...` message. Experimenting on a copy avoids disrupting the active build.

## 16. Self-check questions

1. When running `./gradlew build`, what does the Wrapper handle before Gradle evaluates settings?
2. What role does `settings.gradle` usually play during initialization?
3. Why can a top-level `println` in `build.gradle` run when only `help` is invoked?
4. How do `tasks.register(...)` and `doLast { ... }` differ in when they take effect?
5. Which tasks are in `makeReport`'s task graph, and why?
6. Can you see tasks in `--dry-run` without any actions running?
7. How do `UP-TO-DATE`, `FROM-CACHE`, and `NO-SOURCE` differ?
8. How does configuration cache affect how we trace script-level log lines?
9. What must a multi-project build do to select the `build` task of project `service`?
10. How do an error in `settings.gradle` and an error in `:test` belong to different stages?

**Key takeaway:** Trace a Gradle command along the chain **invocation → initialization → configuration → task selection/dependency graph → execution → result**. Traces in settings/build scripts show how Gradle constructed the model; task traces show how the plan was processed. Combining `--dry-run`, `--info`, task statuses, and output files helps you find the root cause of a build rather than looking only at the final line.
