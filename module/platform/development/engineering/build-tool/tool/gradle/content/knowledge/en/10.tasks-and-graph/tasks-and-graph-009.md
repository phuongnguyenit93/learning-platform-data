# Detecting Cycles and Diagnosing Unexpectedly Running Tasks in Gradle

A command like `./gradlew :app:build` can pull in dozens of tasks across multiple projects. Most of the time this is correct behavior: Gradle builds a **task graph** from dependency relationships to ensure inputs are ready before consuming tasks run. When misconfigured, however, a build can fail due to a **dependency cycle** (*circular task dependency*) or schedule tasks the build author never intended.

To resolve these accurately, you must answer **two distinct questions**:

1. **Why is this task in the graph?** Because the user requested it directly, `dependsOn`, input/output wiring, `finalizedBy`, a lifecycle task, or a plugin?
2. **Did the task actually execute its actions?** A **selected** task can still be `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, or `SKIPPED`; it appears in the log without running actions.

This lesson applies to both Gradle Groovy and Kotlin DSLs, uses **Kotlin DSL (`build.gradle.kts`)** examples, and highlights diagnostic tools across Gradle versions.

## 1. The Task Graph: Reading Dependency Direction Correctly

Suppose `packageApp` **depends on** `compileCode`, and `compileCode` **depends on** `generateSource`:

```text
generateSource ──> compileCode ──> packageApp
   completes          completes       completes
     first              first
```

In Gradle Kotlin DSL:

```kotlin
tasks.register("generateSource")
tasks.register("compileCode") {
    dependsOn("generateSource")
}
tasks.register("packageApp") {
    dependsOn("compileCode")
}
```

When `packageApp` is requested, Gradle selects both `compileCode` and `generateSource` while those relationships remain active. That is the **task dependency graph** — a directed graph Gradle must arrange in a valid order.

- An edge expressing `A.dependsOn(B)` means **B must be processed before A**.
- Tasks with no mandatory ordering relationship between them can run in different orders; if configuration permits, Gradle can process them in parallel.
- A task may be reached multiple times along different dependency paths, yet normally appears as **one task node** in a single build's graph, without running its actions twice just because two tasks depend on it.
- Tasks **registered** in a build script are not **selected** for execution by default. Only CLI-selected tasks and relevant relationships determine which nodes are included.

**The task graph is not the library dependency graph.** For example, `implementation("org.example:library:1.0")` defines classpath dependencies; the task graph can be influenced by how plugins perform dependency resolution or project artifact wiring, yet the two graphs have separate purposes and diagnostic tools.

### What Is a Cycle?

A cycle forms when a task ends up waiting on itself through a chain of edges:

```text
A dependsOn B
B dependsOn C
C dependsOn A

Request A:
A needs B → B needs C → C needs A again → no valid starting point
```

In a "B runs before A" diagram, this corresponds to a closed loop:

```text
A → C → B → A
```

There is no way to order three nodes so that all "must run before" constraints hold. Gradle constructs the graph before running actions and **reports an error**; it does not silently break the cycle by picking an arbitrary node.

## 2. Relationships That Easily Cause Confusion

| Relationship / API | Automatically Adds Other Task to Graph When Source Task Is Selected? | Primary Meaning | Impact on Investigation |
| --- | --- | --- | --- |
| `dependsOn(B)` on task A | **Yes**, adds B | B is a prerequisite of A | Trace edge A -> B, including transitive dependencies |
| Wiring A's input from B's output via `Provider` | **Can do so**, Gradle infers dependency B | A consumes an artifact produced by B | Trace provenance of the input property/provider |
| `finalizedBy(B)` on A | **Yes**, adds B when A is scheduled | B runs after A to clean up/finalize | Task B can appear even without `dependsOn(B)` |
| `mustRunAfter(B)` on A | **Does not** pull B in | If both A and B are selected, A must follow B | Strict ordering constraint; can participate in ordering conflicts |
| `shouldRunAfter(B)` on A | **Does not** pull B in | Prefers A after B when possible | Gradle can ignore it if it causes an ordering cycle or delays parallel execution |
| Lifecycle tasks `build`, `check`, `assemble` | Selected task pulls in declared dependencies | Combine multiple build stages | Individual tasks appear because they belong to a lifecycle |
| A single CLI invocation selecting multiple tasks | **Yes**, because the user requested them directly | One invocation can list several tasks | Inspect the full CLI/IDE invocation, not just the first task name |

**Key point:** `mustRunAfter` and `shouldRunAfter` are **ordering rules**, not dependencies. If you run only `A`, having `A.mustRunAfter(B)` does not cause `B` to run. By contrast, `finalizedBy` is a strong relationship: the finalizer can be added to the graph whenever the source task is scheduled, even if the source task eventually fails or is `UP-TO-DATE`.

### Illustrative Example Distinguishing Three Types

Here is a minimal `build.gradle.kts`:

```kotlin
val prepare = tasks.register("prepare") {
    doLast { println("prepare") }
}

val compile = tasks.register("compileSample") {
    dependsOn(prepare)
    doLast { println("compileSample") }
}

val cleanUp = tasks.register("cleanUp") {
    doLast { println("cleanUp") }
}

tasks.register("packageSample") {
    dependsOn(compile)
    finalizedBy(cleanUp)
    doLast { println("packageSample") }
}

tasks.register("audit") {
    mustRunAfter(compile)
    doLast { println("audit") }
}
```

Run from the root of a valid Gradle build:

```bash
./gradlew packageSample --no-configuration-cache --console=plain -q
```

When task actions execute the first time, stdout is:

```text
prepare
compileSample
packageSample
cleanUp
```

`audit` is **not** in the graph because `mustRunAfter(compile)` does not pull it in, while `cleanUp` is added by `finalizedBy`. If you run `./gradlew audit -q` on its own, only `audit` is requested and `compileSample` is not forced to run.

The `doLast` lines for `prepare` and `compileSample` only execute during the **Execution** phase. If a task is written with outputs/inputs and later marked `UP-TO-DATE`, its action may stop printing; that does not change the dependency relationship.

## 3. Reproducing a Real Cycle

Create `settings.gradle.kts` in a test Gradle project:

```kotlin
rootProject.name = "task-cycle-demo"
```

Create `build.gradle.kts`:

```kotlin
tasks.register("alpha") {
    dependsOn("beta")
    doLast { println("alpha executed") }
}

tasks.register("beta") {
    dependsOn("gamma")
    doLast { println("beta executed") }
}

tasks.register("gamma") {
    dependsOn("alpha")
    doLast { println("gamma executed") }
}
```

Run with the project's Gradle Wrapper:

```bash
./gradlew alpha --dry-run --console=plain
```

Gradle must build the graph to determine which tasks to select. It sees:

```text
:alpha → :beta → :gamma → :alpha
```

Thus **the build fails before running any `doLast`**. The error message usually looks similar to:

```text
Circular dependency between the following tasks:
:alpha
\--- :beta
     \--- :gamma
          \--- :alpha (*)
```

This **illustrates how to read the error**, not a guarantee that every box-drawing character or indent matches every Gradle version. The `(*)` marker can indicate a repeated node. The definite outcome of the example is that **none** of `alpha executed`, `beta executed`, or `gamma executed` appears in task action stdout, because the graph is invalid.

**Why does `--dry-run` still fail?** `--dry-run` skips task actions, yet Gradle **still must configure, resolve, and validate the graph**. It cannot "dry-run" an impossible graph.

### Fixing the Root Cause

Determine which task genuinely needs data from which task. In this example, assume `alpha` needs `beta`, `beta` needs `gamma`, and `gamma` does not need `alpha`; remove the reverse edge `gamma.dependsOn("alpha")`.

Fixed `build.gradle.kts`:

```kotlin
tasks.register("alpha") {
    dependsOn("beta")
    doLast { println("alpha executed") }
}

tasks.register("beta") {
    dependsOn("gamma")
    doLast { println("beta executed") }
}

tasks.register("gamma") {
    doLast { println("gamma executed") }
}
```

Run:

```bash
./gradlew alpha --no-configuration-cache --console=plain -q
```

Exact stdout of the actions in this example:

```text
gamma executed
beta executed
alpha executed
```

**Principle for fixing:** only remove or change an edge when the actual input/output relationships truly allow it. If `gamma` needs output from `alpha`, you must not delete the dependency just to make the build run. In that case, **redesign the pipeline**: extract a shared preparation step, split producer/consumer, or eliminate the cyclic relationship in the generated artifacts.

## 4. Cycles from Indirect Wiring and Plugins

Cycles in real builds are rarely as obvious as three adjacent `dependsOn` lines. They can emerge when different components modify the task graph together:

```text
Project :api
   :api:generateSpec
        dependsOn :core:compileJava

Project :core
   :core:compileJava
        needs generated code from :api:generateSpec

⇒ :api:generateSpec → :core:compileJava → :api:generateSpec
```

This is a **hypothetical diagram**, not a claim that Gradle's Java plugin creates such a relationship by default. It illustrates how two modules can form opposing dependencies through generated sources and classpaths.

Sources of edges to trace:

- Direct `dependsOn` in `build.gradle(.kts)`, root scripts, or convention plugins.
- Tasks registered and automatically wired by Java, Kotlin, Spring, code generation, packaging, publishing, or quality check plugins.
- Task inputs pointing to **another task's output provider**, e.g., `consumer.inputFile.set(producer.flatMap { it.outputFile })`.
- `ConfigurableFileCollection.from(taskProvider)`, `builtBy`, or `Configuration`s containing artifacts generated by another task.
- `finalizedBy` along with related dependencies/ordering constraints.
- Cross-project configurations, tasks like `:lib:jar`, `:app:compileJava`, or artifact transform tasks.

**Note:** Not every relationship above causes a cycle on its own, yet these are the places to inspect when Gradle reports an unexpected edge.

### Pitfall: Reading Outputs via String Paths Loses Dependencies

The following is a common design mistake:

```kotlin
// Incomplete example, purely illustrating the wrong approach:
val guessedPath = layout.buildDirectory.file("generated/spec.json")
tasks.register("readSpec") {
    doLast {
        println(guessedPath.get().asFile.readText())
    }
}
```

`readSpec` knows the **path**, yet is never wired to the task that **actually produces** that file. It can run before the file exists or read stale data. Gradle does not automatically infer a relationship simply because a path matches another task's output.

If the producer declares `@OutputFile abstract val specFile: RegularFileProperty` and the consumer declares `@InputFile abstract val inputFile: RegularFileProperty`, wire them as:

```kotlin
// Inside the configuration closure of a consumer task type having inputFile:
inputFile.set(producer.flatMap { it.specFile })
```

This is an **API snippet**, not a standalone `build.gradle.kts` file since the task types are not declared here. Wiring the output provider lets Gradle infer the task dependency. Guessing a path and manually adding `dependsOn` fails to express **which file** creates the dependency.

## 5. Situations That Look Like Cycles Yet Are Ordering Rules

`mustRunAfter` and `shouldRunAfter` do not pull other tasks into the graph. When two tasks **are already selected**, they adjust ordering:

```kotlin
val lint = tasks.register("lintSample") {
    doLast { println("lint") }
}

tasks.register("packageSample") {
    mustRunAfter(lint)
    doLast { println("package") }
}
```

Running `./gradlew packageSample -q` executes only `packageSample`; `lintSample` does not automatically run. Running both `./gradlew packageSample lintSample -q` makes Gradle respect `lintSample` before `packageSample`.

**`shouldRunAfter` is softer than `mustRunAfter`.** Gradle can ignore `shouldRunAfter` if it creates an ordering cycle or during parallel execution when other dependencies are already satisfied and the task would wait unnecessarily on a soft ordering preference. Therefore:

- Use `dependsOn` or provider wiring when **A genuinely needs B to be produced/executed**.
- Use `mustRunAfter` when only strict ordering is needed **if both tasks are selected**.
- Use `shouldRunAfter` when it is strictly a preference, not a mandatory requirement.

Never "fix" a required dependency by changing `dependsOn` to `shouldRunAfter` just to dodge a cycle: doing so can starve the task of inputs or cause it to run against stale data.

### A Case Where `shouldRunAfter` Is Ignored

```kotlin
tasks.register("a") { dependsOn("b") }
tasks.register("b") { dependsOn("c") }
tasks.register("c") { shouldRunAfter("a") }
```

To run `a`, the mandatory dependency order is `c`, then `b`, then `a`. The constraint `c.shouldRunAfter(a)` conflicts with that order, so Gradle **can ignore** this soft preference rather than treating it as a hard `dependsOn` and reporting a cycle. This is why you must inspect the edge type in the DSL before jumping to conclusions.

## 6. "Unexpected" Tasks: First Determine Whether They Actually Ran

When the console shows:

```text
> Task :app:compileJava UP-TO-DATE
> Task :app:processResources NO-SOURCE
> Task :app:classes
> Task :app:jar
> Task :app:test FROM-CACHE
> Task :app:check
```

There are several distinct outcomes:

| Task Outcome | Common Meaning | Did Actions Necessarily Run? |
| --- | --- | --- |
| No label or `EXECUTED` | Gradle executed the actions (if the task has actions) | Yes, when the task actually has actions |
| `UP-TO-DATE` | Inputs/outputs unchanged per Gradle's tracking | Usually **did not** run actions |
| `FROM-CACHE` | Output was restored from the build cache | **Did not** run normal actions |
| `NO-SOURCE` | Task designed to process sources found no matching sources | Usually performed no work |
| `SKIPPED` | Task skipped due to `onlyIf`, disabled, `--dry-run`, or another rule | **Did not** execute corresponding actions |
| `FAILED` | Task or build action failed | Inspect stacktrace/logs for the cause |

Lifecycle tasks like `build`, `assemble`, and `check` often **have no actions of their own**; they exist to aggregate dependencies. Seeing `:app:check` in the console does not mean Gradle ran an independent check outside the tasks wired into it.

**Do not use `> Task` line counts as a measure of "tasks actually executed".** Distinguish *selected/scheduled* from *action executed*.

## 7. Initial CLI Diagnostics

First determine the **Gradle Wrapper version**, project location, and the exact command invoked by IDE/CI/terminal. The commands below use Linux/macOS; on Windows PowerShell, replace `./gradlew` with `.\gradlew.bat`.

```bash
./gradlew --version
./gradlew projects
./gradlew :app:tasks --all
./gradlew help --task :app:build
./gradlew :app:build --dry-run --console=plain
./gradlew :app:build --info --console=plain
```

How to interpret them:

1. `--version` tells you which Gradle version is running so you know which flags are supported.
2. `projects` prints the project tree, confirming `:app` exists and its path is right.
3. `:app:tasks --all` lists tasks registered/provided for the project—**not** the entire task graph of `:app:build`.
4. `help --task :app:build` inspects task metadata, group, and description when supplied by plugins.
5. `--dry-run` shows **which tasks are scheduled**, in the order Gradle intends to use, while skipping task actions. It still configures/resolves the graph, so it can catch cycles before expensive work runs.
6. `--info` provides more detail on configuration, task selection, up-to-date reasons, or why tasks were skipped. Only enable `--debug` when truly needed since logs are huge and may expose sensitive data.

Starting in **Gradle 9.1**, the CLI also provides `--task-graph`, which prints the **task dependency graph** while disabling task actions:

```bash
# Applicable only when the Wrapper uses Gradle 9.1 or newer
./gradlew :app:build --task-graph --console=plain
```

On older Gradle versions (e.g., 8.x), `--task-graph` **does not exist yet**; rely on `--dry-run`, `--info` logs, and inspecting task configuration. Do not treat `./gradlew dependencies` as printing the task graph: the `dependencies` task primarily displays the project's **dependency configurations/libraries**.

### `--dry-run` Does Not Prove the Origin of Every Edge

Example output (actual task set depends on plugins):

```text
:app:compileJava SKIPPED
:app:classes SKIPPED
:app:jar SKIPPED
:app:assemble SKIPPED
:app:check SKIPPED
:app:build SKIPPED
```

It tells you `compileJava` is in the execution schedule, yet does not directly answer **which edge** pulled `compileJava` in. On Gradle versions supporting `--task-graph`, inspect the graph; otherwise, search `dependsOn`, task outputs, and plugin wiring. `SKIPPED` in `--dry-run` means actions were intentionally disabled, not proof that a real build would skip that task.

## 8. Task Selectors in Multi-Project Builds: A Very Common Cause

Suppose a build has:

```text
root
├── :api
├── :web
└── :worker
```

And all three subprojects have a `test` task. From root, the command:

```bash
./gradlew test
```

can select **every task named `test` in the project tree at or below the working location**, because Gradle supports **name-based task selectors** in multi-project builds. If you only want to test `:api`, specify the full path:

```bash
./gradlew :api:test
```

Distinguish:

| CLI | Intent and Scope |
| --- | --- |
| `./gradlew test` from root | Selects matching `test` tasks according to project-tree task selection rules |
| `./gradlew :api:test` | Targets specifically `:api:test` (along with its dependencies) |
| `./gradlew :api:build` | Selects `:api`'s `build` task and **its required prerequisites**, which may involve other projects |
| `./gradlew :test` | Absolute path of task `test` in the **root `Project`**; different from bare selector `test` |

Certain diagnostic tasks (`help`, `dependencies`) have their own scoping rules. Always verify exact CLI arguments, `Project` paths, and Gradle version before concluding a bug. Using fully qualified `:module:task` names usually eliminates ambiguity when reproducing issues.

**Important distinction:** specifying `:api:build` does not guarantee every scheduled task belongs to project `:api`. If `:api:compileJava` needs an artifact built by `:core:jar`, Gradle can still pull `:core` tasks into the graph due to real dependencies.

## 9. Plugins and Lifecycle Tasks Can Add Work You Did Not Declare Directly

Example project using the Java plugin:

```kotlin
plugins {
    java
}
```

The plugin creates many tasks and standard relationships such as:

- `classes` relates to Java compilation and resource-processing steps.
- `jar` packages the main source set output.
- `test` runs the default test source set and requires test classes.
- `assemble` aggregates configured artifacts.
- `check` aggregates appropriate verification tasks.
- `build` aggregates `assemble` and `check`.

Additional plugins can add tasks for linting, coverage, integration tests, resource generation, publishing, code quality, etc., via `dependsOn` or task properties. Thus a task can appear **purely by plugin contract** even with no `dependsOn` keyword inside `app/build.gradle.kts`.

An example adding work to a lifecycle task:

```kotlin
plugins {
    java
}

tasks.register("generateDocs") {
    doLast {
        println("generateDocs")
    }
}

tasks.named("check") {
    dependsOn("generateDocs")
}
```

When running `./gradlew check`, `generateDocs` is included because `dependsOn` extends `check`. If teammates only look at the `check` command, they might think `generateDocs` "ran on its own"; in reality, it is a dependency configured by the build script.

**Do not remove a plugin by default just because you saw an unfamiliar task.** Identify which plugin or convention added the task, why it is needed, and what artifacts or policies it enforces before changing wiring appropriately.

## 10. Tracking Down Unexpected Tasks: A 7-Step Workflow

Suppose `:web:build` is requested yet logs contain `:worker:publish`. Systematic investigation:

1. **Record the exact invocation**: Wrapper version, full CLI command, working directory, profiles, `-P` properties, environment variables, Gradle flags, and IDE/CI invocation.
2. **Use an explicit path** `:web:build`; run `--dry-run --console=plain` to reproduce the graph without running actions.
3. **Inspect the graph** with `--task-graph` if on Gradle 9.1+, or read `--info` and search task relationships in build code.
4. **Classify the unexpected task**: requested via CLI; `dependsOn`; input/output provider; finalizer; plugin/lifecycle; multi-project task selector.
5. **Trace backwards from the unexpected task to the target task**: "Who pulled task B in? Which task pulled A in?". A chain can span multiple hops and projects.
6. **Check execution outcomes**: `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, `SKIPPED`, or actions actually running. For `finalizedBy`, check whether the source task was scheduled and the finalizer triggered per contract.
7. **Fix the responsible edge/wiring**, then re-run `--dry-run` and relevant tasks/tests in a suitable environment, checking outputs. Do not delete a dependency just because it is slow if another task genuinely needs its output.

If build sources can be searched via terminal, keywords to check across **relevant build scripts and convention plugins**:

```text
dependsOn
finalizedBy
mustRunAfter
shouldRunAfter
builtBy
tasks.named(...)
tasks.register(...)
tasks.withType(...)
@InputFile / @OutputFile / @InputFiles / @OutputDirectory
```

Do not search only for `dependsOn`. Task wiring can live in a convention plugin, `buildSrc`, an included build `build-logic`, root project configuration, or a binary plugin. If `--task-graph` shows a relationship whose source is unclear, trace the producer's output property and the consumer's input.

## 11. Finding Cycle-Causing Edges and Fixing the Underlying Design

An error message like:

```text
Circular dependency between the following tasks:
:api:generateClient
:core:compileJava
:api:generateClient (*)
```

indicates a cycle to investigate—**do not jump to blaming a specific task**. There can be multiple ways the design broke; choose the fix based on real data flow.

### Case A: Redundant Edge

Task `:api:generateClient` does not need `:core:compileJava`'s output, yet a build script accidentally added `dependsOn` from copy-pasting configuration. Remove the **redundant edge** if it does not break any input contract. Re-run `--dry-run` to confirm a valid graph.

### Case B: Two Tasks Need Each Other's Data

If A needs B's output and B also needs A's output, no valid order exists to build both from scratch. You must **extract a shared input**, adjust the producer/consumer architecture, or split into directional steps:

```text
sharedSchema
    ├──> generateClient
    └──> compileCore
              └──> assemble
```

The diagram above is an example design option. What must be preserved is that **each step's inputs already exist before producing outputs**. Never convert a edge to `mustRunAfter` to dodge the error when the two tasks genuinely depend on each other's outputs.

### Case C: Finalizer Causing a Reverse Relationship

Task `runIntegration` has `finalizedBy(stopService)`, yet a plugin adds `stopService.dependsOn(runIntegration)` or incompatible orderings, forming a logical cycle. Review the intent: cleanup tasks typically run **after** the service-using task, whereas start/setup tasks run **before**. Express them with properly directed relationships; avoid making cleanup a prerequisite of the task it cleans up.

### Case D: Implicit Dependency Wired Backwards

Task A declares an output and B consumes A's output; another plugin configures A to consume B's output. Both providers are valid individually, yet the combined graph is nonsensical. Choose one producer -> consumer direction; if feedback results are needed, design separate stages with distinct artifacts.

### Case E: Incompatible Ordering Constraints

If it is `shouldRunAfter`, Gradle can ignore it to break an ordering cycle. If it is `mustRunAfter` or hard ordering constraints, inspect why the ordering was added and align it with dependencies. A step that already **depends on** B naturally waits for B; do not simultaneously require B to run after it.

## 12. Useful CLI Flags and Their Limitations

| Command / Flag | Purpose | Limitation / Caveat |
| --- | --- | --- |
| `--dry-run` (`-m`) | Preview selected tasks while skipping actions | Still builds graph; does not reveal the source of every edge |
| `--task-graph` | Print graph and skip actions | **Gradle 9.1+ only**; unavailable on 8.x Wrappers |
| `--info` | View diagnostic logs for execution, skips, configuration | Verbose output; not a tree of task dependencies |
| `--stacktrace` | View details where an error was thrown | Helpful when cycle/validation errors lack context |
| `tasks --all` | List tasks available in the project | Does not show which tasks will run for a given invocation |
| `projects` | Inspect multi-project structure | Does not display task edges |
| `help --task <path>` | Inspect task metadata | Available detail depends on task and version |
| `--continue` | Continue eligible independent tasks after one fails | **Does not resolve cycles**; does not retry failed tasks |
| `--rerun-tasks` | Force Gradle not to use normal up-to-date outcomes | **Does not alter the graph**; can be slow |
| `--exclude-task <name>` (`-x`) | Temporarily omit a task to isolate issues, when appropriate | Can produce an incomplete build; never use as a permanent fix |
| `--scan` | Build analysis report when infrastructure permits | May require consent to share/upload build data; check team policy first |

**Distinguishing `--dry-run` and `--task-graph`:** neither executes task actions, yet the latter (Gradle 9.1+) is specifically aimed at displaying the dependency graph structure. For projects on Gradle 8.x, do not document workflows relying on an unsupported flag.

A good sanity check when unsure whether a build has side effects (deploy/publish) is running **`--dry-run`** first and inspecting the graph. Still, Gradle **evaluates configuration**, and poorly written plugins can have configuration-time side effects; dry-run is not an absolute sandbox.

## 13. Why Wrong Fixes Can Mask Real Bugs

Some "quick fixes" look effective yet are dangerous:

### 13.1. Using `-x` to Drop a Cycle-Causing Task

For example, `./gradlew build -x generateSource` may make the graph look clean. Yet if `compileJava` needs sources created by `generateSource`, the build will use stale files, lack sources, or produce non-reproducible results. Only use exclusion when you understand the omitted task and are doing **diagnostics**.

### 13.2. Changing `dependsOn` to `mustRunAfter`

`mustRunAfter` **does not put the prerequisite into the graph**. If task A is run alone, B might not run. This change is only valid when task A **does not need** B's output and ordering is the only requirement to express.

### 13.3. Moving Work from Task Actions to Configuration

Writing file-creation code at the top level of `build.gradle.kts` to "prepare for a task" makes the file exist before the graph is computed, yet strips input/output tracking, breaks Configuration Cache compatibility, and runs even on `help`. The right way is declaring a producer task with an output property and wiring the consumer via provider.

### 13.4. Calling Tasks via Kotlin Code Inside `doLast`

Gradle tasks are graph nodes ordered before Execution. Never call `Task.execute()`, invoke another task's action directly inside `doLast`, or wait until Execution to add `dependsOn`. If there is a prerequisite, declare it during Configuration.

### 13.5. Assuming Seeing a Task Means It Re-Executed

A selected task that is `UP-TO-DATE` may not run its actions. If outputs look unexpected, check input/output declarations and task logic rather than reaching for `--rerun-tasks` as a permanent fix.

## 14. Configuration Cache, Parallel Execution, and CI

**Configuration Cache** can reuse the task graph from a prior run when configuration matches. Thus top-level `println` statements in build scripts or some lifecycle callbacks may not re-fire on cache hits. When creating minimal examples to diagnose configuration from scratch, use `--no-configuration-cache` (if supported by the Wrapper) to observe the standard path:

```bash
./gradlew :app:build --dry-run --no-configuration-cache --console=plain
```

In real builds, distinguish between **configuration events not re-running** and **task actions not running** due to up-to-date/build cache.

**Parallel execution** can change the observed order of independent tasks. Only treat an ordering as a contract when a corresponding dependency or ordering rule exists. If you genuinely need sequential diagnostics for readable output, `--no-parallel` can be used temporarily when appropriate, yet never treat the order produced by `--no-parallel` as an excuse to omit necessary dependencies.

**CI and IDEs** may pass extra tasks, init scripts, or plugins compared to a local terminal. When local runs invoke `:app:build` while CI runs `clean :app:build :app:publish`, "unexpected" tasks may simply be tasks requested by the CI command itself. Always compare the **actual invocation** before editing build scripts.

## 15. Pull Request Investigation Checklist

Before changing task wiring, confirm:

- [ ] Recorded exact Wrapper version and CLI/IDE/CI invocation.
- [ ] Distinguished **selected** tasks from **executed** actions via console outcomes.
- [ ] Used `--dry-run` before running tasks that may publish/deploy.
- [ ] Used `--task-graph` only when supported by Gradle 9.1+.
- [ ] Checked multi-project task selectors and tested exact `:module:task` paths.
- [ ] Traced `dependsOn`, `finalizedBy`, ordering rules, and input/output provider wiring.
- [ ] Inspected plugin/convention task wiring, not just one build script file.
- [ ] Identified cycle-causing edges via **actual data needs**, not merely task names.
- [ ] Removed redundant relationships or restructured producer/consumer on two-way dependencies.
- [ ] Re-verified the graph and relevant tasks/tests, confirming output artifacts are correct.
- [ ] Did not use `-x`, `--continue`, or `--rerun-tasks` as long-term bug-masking workarounds.

## 16. Self-Check Knowledge Quiz

**Q1.** A `dependsOn(B)`, B `dependsOn(C)`, C `dependsOn(A)`. Can `A --dry-run` run?

**Answer:** No. Gradle must still build and validate the task graph during dry-run; the cycle A -> B -> C -> A fails the build before actions run.

**Q2.** A `mustRunAfter(B)`, and only `A` is requested. Does B run automatically?

**Answer:** No. `mustRunAfter` only enforces ordering if both tasks are selected. For B to be a real prerequisite, a dependency or proper output/input wiring is needed.

**Q3.** A `finalizedBy(cleanUp)`. Only A is requested and A fails. Why does `cleanUp` still appear?

**Answer:** `finalizedBy` adds the finalizer to the graph when A is scheduled, allowing cleanup to run after A even when A fails, per Gradle's finalizer mechanism.

**Q4.** `compileJava` appears in logs with `UP-TO-DATE`. Does that mean the compiler recompiled all Java code?

**Answer:** No. It was in the graph, yet Gradle evaluated inputs/outputs as still matching and therefore skipped the task action.

**Q5.** Running `./gradlew test` at root with three subprojects runs three test tasks. What should you check first?

**Answer:** Name-based task selector rules in multi-project builds. To test only one subproject, use `./gradlew :subproject:test` (along with its needed dependencies).

**Q6.** Task B reads a file generated by A. Which wiring is better: `dependsOn(A)` with a manually constructed path, or B's input receiving A's output provider?

**Answer:** When typed properties are available, wire **B's input property** to **A's output provider** so Gradle understands both the data flow and task dependency, reducing hardcoded paths.

**Q7.** `shouldRunAfter` introduces an ordering cycle. Does Gradle always report a circular dependency like with `dependsOn`?

**Answer:** No. This is a soft ordering rule; Gradle can ignore it when it causes an ordering cycle. A cycle of hard dependencies still must be resolved in graph configuration.

**Q8.** Can `--continue` or `--rerun-tasks` break a task cycle?

**Answer:** No. `--continue` governs continuing after failures; `--rerun-tasks` affects reusing prior results—neither modifies graph edges.

**Q9.** Why does `./gradlew dependencies` not immediately show `:app:build -> :lib:jar`?

**Answer:** The `dependencies` task describes dependency configurations/artifacts, not the full **task execution graph**. Use `--dry-run`, `--task-graph` when supported, and inspect how file/task providers are wired.

## Official Documentation

- [Gradle — Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html): Configuration/Execution and the role of the task graph.
- [Gradle — Controlling Task Execution](https://docs.gradle.org/current/userguide/controlling_task_execution.html): `dependsOn`, `mustRunAfter`, `shouldRunAfter`, `finalizedBy`, skipping/excluding.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): task registration and strong/soft task relationships.
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html): `--dry-run`, `--task-graph` (from 9.1), `--continue`, `--rerun-tasks`.
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds_intermediate.html): name-based task selectors and task paths.
- [Gradle — Best Practices for Tasks](https://docs.gradle.org/current/userguide/best_practices_tasks.html): wiring task inputs/outputs instead of raw dependencies.
- [Gradle — Understanding Tasks](https://docs.gradle.org/current/userguide/more_about_tasks.html): `UP-TO-DATE`, `FROM-CACHE`, `SKIPPED`, `NO-SOURCE` outcomes.
- [Gradle — Task API](https://docs.gradle.org/current/javadoc/org/gradle/api/Task.html): contracts of task relationships and task dependencies.
