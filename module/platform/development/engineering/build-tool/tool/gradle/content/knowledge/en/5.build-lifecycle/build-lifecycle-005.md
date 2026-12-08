# Task Graph and When Execution Order Is Determined in Gradle

## 1. Lesson objectives

A Gradle invocation typically requests one task, yet many other tasks execute before it. For example, when requesting to package an application, Gradle may have to generate source code, compile, process resources, run checks, and build artifacts. The **Gradle Task Graph** describes the tasks that must participate in that build and the ordering relationships among them.

After this lesson, you should be able to explain and practice:

1. What a task graph is; why **registering a task** differs from **including a task in the execution graph**.
2. **When** Gradle determines the set of tasks and ordering constraints across the three phases of the build lifecycle.
3. Distinguishing **dependsOn**, **mustRunAfter**, **shouldRunAfter**, and **finalizedBy**.
4. Predicting which orderings are **guaranteed** and which remain unspecified between independent tasks.
5. Using Gradle Wrapper and **--dry-run** to inspect the execution plan before performing actual actions.
6. Understanding the effects of lazy configuration, configuration cache, up-to-date checks, skipped tasks, and parallel execution.
7. Avoiding common mistakes when trying to modify the task graph too late.

This lesson belongs to the **Build Lifecycle** group of the Gradle Build Tool, focusing on the temporal relationship between **declaring tasks → building the task graph → scheduling and execution**.

## 2. Concept: The Task Graph is a DAG

A **task** is a unit of work provided by Gradle or a plugin. A task has a name, path, configuration, inputs/outputs, constraints, and potentially actions that run when selected.

The **task graph** is the graph of tasks Gradle constructs for **a specific execution**:

- **Nodes:** the tasks to consider in the plan.
- **Edges:** work dependencies, ordering constraints, or relationships that cause another task to be added to the plan.
- **DAG — Directed Acyclic Graph:** mandatory dependencies must not form cycles; if A depends on B and B depends on A, Gradle cannot resolve a valid order.
- **Computed on demand:** running task X can produce a different graph than running task Y even though both are in the same repository.

Example of a constraint chain:

~~~text
prepare -> compileDemo -> packageDemo -> deliver
~~~

Arrows in this diagram mean **the left step must complete before the right step**. In `build.gradle`, the actual relationship is declared from the consuming task back to its prerequisite task: **compileDemo.dependsOn(prepare)**, **packageDemo.dependsOn(compileDemo)**, etc.

With independent branches:

~~~text
             +--> compileApi ----+
prepareData -+                    +--> bundle
             +--> renderDocs ----+
~~~

- **prepareData** must finish before both **compileApi** and **renderDocs**.
- **bundle** must wait for both.
- **There is no mandatory edge between compileApi and renderDocs**, so you must not rely on one task always running before the other. Depending on the Gradle version, parallel options, resources, and the scheduler, they may be ordered differently or run concurrently when supported.

The task graph **differs** from the library dependency graph (such as Maven coordinates inside a Gradle configuration). One manages **units of work**, while the other manages **components/artifacts to resolve**. Tasks may use artifacts after resolving dependencies, but the two graphs are not the same structure.

## 3. When order is determined: the three build lifecycle phases

A Gradle build has three logical phases:

| Phase | What does Gradle do? | Relation to the task graph |
| --- | --- | --- |
| **1. Initialization** | Reads `settings.gradle` or `settings.gradle.kts`, determines the root project and participating projects | Knows the build structure and project scope |
| **2. Configuration** | Reads/applies build logic and plugins; registers/configures required tasks; analyzes dependencies and constraints | **Computes the task graph for the current request before executing tasks** |
| **3. Execution** | Checks which tasks are ready, inspects status, executes or skips tasks in the plan | **Uses the computed task graph** to schedule and run actions |

You can visualize it as:

~~~text
Command: ./gradlew deliver
          |
          v
Initialization: determine projects
          |
          v
Configuration: declare tasks + relationships;
               Gradle computes task set and ordering constraints
          |
          v
Execution: prerequisite task ready -> next task -> deliver
~~~

**Decisive point:** Gradle finishes determining the execution graph **before starting task execution**. Ordering is based on declared dependencies and constraints; Gradle does not execute `build.gradle` line by line sequentially like a shell script.

Distinguish three points in time:

- **Task registration:** `tasks.register('name')` tells Gradle a task can exist; it does not mean the task has executed.
- **Task configuration/realization:** Gradle creates and configures the `Task` object when needed; this can happen lazily during configuration.
- **Action execution:** `doFirst`/`doLast` or `@TaskAction` runs in the execution phase, if the task is not skipped.

With **Configuration Cache** enabled and a valid cache hit, Gradle can **restore the saved task plan**, avoiding re-running the corresponding configuration work. In that case, do not assume every invocation re-evaluates lines in `build.gradle`. The three logical roles still hold: a valid plan exists before tasks run.

## 4. Runnable example: a dependency chain

Prepare a minimal Gradle project with Gradle Wrapper. At the project root:

**settings.gradle**

~~~groovy
rootProject.name = 'task-graph-demo'
~~~

**build.gradle** (Groovy DSL):

~~~groovy
def prepare = tasks.register('prepare') {
    doLast {
        println 'prepare'
    }
}

def compileDemo = tasks.register('compileDemo') {
    dependsOn(prepare)
    doLast {
        println 'compileDemo'
    }
}

def packageDemo = tasks.register('packageDemo') {
    dependsOn(compileDemo)
    doLast {
        println 'packageDemo'
    }
}

tasks.register('deliver') {
    dependsOn(packageDemo)
    doLast {
        println 'deliver'
    }
}
~~~

On macOS/Linux:

~~~bash
./gradlew -q deliver
~~~

On Windows PowerShell:

~~~powershell
.\gradlew.bat -q deliver
~~~

**Exact stdout printed by these tasks when running successfully without other interference:**

~~~text
prepare
compileDemo
packageDemo
deliver
~~~

**Explanation:**

- The CLI command only requests **deliver**, yet Gradle walks backward along `dependsOn` edges to pull the three prerequisite tasks into the graph.
- **dependsOn(prepare)** requires `prepare` to complete before `compileDemo`.
- **-q** (quiet) hides most Gradle logs so the illustrative output is easy to observe.
- **tasks.register** creates tasks lazily; referencing the provider name does not run the task immediately.
- If you run **./gradlew -q prepare**, only task `prepare` is requested by this example, so it does not automatically pull in `compileDemo`, `packageDemo`, or `deliver`.

In this practice exercise, the declared tasks only print text, requiring no Java plugin or Java source files. If the directory lacks a Wrapper, generate or restore the Wrapper according to standard project workflow; do not assume `./gradlew` is always pre-present.

### 4.1. Predicting the graph by selected task

| Command | Tasks in the chain that may be selected |
| --- | --- |
| `./gradlew prepare` | `prepare` |
| `./gradlew compileDemo` | `prepare` → `compileDemo` |
| `./gradlew packageDemo` | `prepare` → `compileDemo` → `packageDemo` |
| `./gradlew deliver` | `prepare` → `compileDemo` → `packageDemo` → `deliver` |

In a real build, plugins may add other tasks and dependencies. The table above holds for the **minimal example** declared here and is not intended to describe every Gradle build.

## 5. Viewing the plan with `--dry-run`

You do not need a real run to inspect which tasks Gradle intends to place in the graph. Use:

~~~bash
./gradlew deliver --dry-run --console=plain
~~~

Or PowerShell:

~~~powershell
.\gradlew.bat deliver --dry-run --console=plain
~~~

A typical portion of the output:

~~~text
:prepare SKIPPED
:compileDemo SKIPPED
:packageDemo SKIPPED
:deliver SKIPPED
~~~

Gradle versions and console modes may format logs differently. The key data is **the task paths appearing according to constraints**. The word **SKIPPED** in dry-run is a simulated outcome; it does not mean the corresponding task was skipped due to an error or condition in a real build.

**Note:** `--dry-run` skips **actual task actions**, yet Gradle must still process build configuration sufficiently to build the plan. A build script with side effects directly inside configuration (writing files, making network calls, etc.) can still cause effects even during dry-run. Therefore, place side-effecting work in appropriate task actions rather than running it arbitrarily in configuration.

When wanting to see the planned task order, **--dry-run** is usually a simpler and safer tool than attaching deep listeners to Gradle internals.

## 6. Four relationship types to master

| Configuration | Adds related task to graph when main task is selected? | Ordering constraint | When to use? |
| --- | --- | --- | --- |
| **dependsOn(A)** on B | **Yes**, A is a prerequisite of B | A before B | B needs A's output/work |
| **mustRunAfter(A)** on B | **No**, applies only if both A and B are in the graph | A before B, strong constraint | Two tasks need ordering without wanting one to pull in the other |
| **shouldRunAfter(A)** on B | **No** | A before B if feasible; may be ignored in some situations | Soft preference to optimize order |
| **finalizedBy(C)** on B | **Yes**, C is scheduled as a finalizer when B is scheduled | C after B | Resource cleanup or trailing work after B |

These four relationships are **not synonymous**. Two common conceptual errors are thinking `mustRunAfter` automatically invokes task A, or thinking `finalizedBy` is merely an ordering hint and does not add a task.

### 6.1. `dependsOn`: work that must complete beforehand

In the example from Section 4:

~~~groovy
tasks.register('deliver') {
    dependsOn(packageDemo)
    doLast {
        println 'deliver'
    }
}
~~~

If `deliver` is requested, Gradle must consider `packageDemo` and `packageDemo`'s prerequisites. **Dependency is a relationship carrying work semantics**. If a producer creates an artifact that a consumer needs, declare proper inputs/outputs or dependencies rather than merely hoping the CLI runs the producer first.

A task can depend on multiple tasks:

~~~groovy
tasks.register('bundle') {
    dependsOn('compileApi', 'renderDocs')
}
~~~

The declaration above requires both prerequisites before `bundle`, yet **does not dictate that `compileApi` runs before `renderDocs` or vice versa**.

### 6.2. `mustRunAfter`: strong ordering without pulling tasks in

You can try the following **standalone** example in `build.gradle` of a test project:

~~~groovy
def fastCheck = tasks.register('fastCheck') {
    doLast {
        println 'fast'
    }
}

tasks.register('slowCheck') {
    mustRunAfter(fastCheck)
    doLast {
        println 'slow'
    }
}
~~~

Run **only `slowCheck`**:

~~~bash
./gradlew -q slowCheck
~~~

Stdout:

~~~text
slow
~~~

**`fastCheck` is not invoked** because `mustRunAfter` does not create a dependency.

Run both:

~~~bash
./gradlew -q slowCheck fastCheck
~~~

Stdout:

~~~text
fast
slow
~~~

Even though the CLI lists `slowCheck` first, the `mustRunAfter` constraint forces `slowCheck` after `fastCheck` when both are selected. The preceding task **does not necessarily have to succeed** for the subsequent task to be allowed to run when using continuation mechanisms like `--continue`; `mustRunAfter` is solely an ordering constraint, not an outcome dependency.

**Do not use `mustRunAfter` to replace `dependsOn`** when the later task truly needs the product of the earlier task.

### 6.3. `shouldRunAfter`: soft ordering preference

Another example:

~~~groovy
def quickValidation = tasks.register('quickValidation') {
    doLast {
        println 'quick'
    }
}

tasks.register('longValidation') {
    shouldRunAfter(quickValidation)
    doLast {
        println 'long'
    }
}
~~~

If both are requested and there are no conflicting constraints, Gradle normally executes `quickValidation` before `longValidation`. However, **`shouldRunAfter` provides no absolute guarantee**:

1. Gradle can ignore the soft preference if it would introduce an ordering cycle.
2. In some parallel execution scenarios, Gradle may execute a ready task even if the task it should wait for has not finished.

Use `shouldRunAfter` when ordering is merely a **preference**, such as wanting quick checks first for early feedback. If ordering is a correctness requirement, use `mustRunAfter`; if the later task needs the earlier task's result, use `dependsOn`.

### 6.4. `finalizedBy`: adding a trailing task

**Standalone** example:

~~~groovy
def useResource = tasks.register('useResource') {
    doLast {
        println 'using resource'
    }
}

tasks.register('cleanupResource') {
    doLast {
        println 'cleanup resource'
    }
}

useResource.configure {
    finalizedBy('cleanupResource')
}
~~~

Command:

~~~bash
./gradlew -q useResource
~~~

Stdout:

~~~text
using resource
cleanup resource
~~~

When `useResource` is in the plan, `cleanupResource` is also added to the task graph as a finalizer. Gradle attempts to run the finalizer **even if the finalized task fails or is `UP-TO-DATE`**. This is an appropriate mechanism for reclaiming build-managed resources, though it should not promise cleanup if the OS kills the process, power is lost, or the runtime terminates abruptly.

## 7. Advanced exercise: branching graphs and non-deterministic order

Consider another **standalone** `build.gradle`:

~~~groovy
def fetchSchema = tasks.register('fetchSchema') {
    doLast {
        println 'fetch schema'
    }
}

def compileApi = tasks.register('compileApi') {
    dependsOn(fetchSchema)
    doLast {
        println 'compile API'
    }
}

def renderDocs = tasks.register('renderDocs') {
    dependsOn(fetchSchema)
    doLast {
        println 'render docs'
    }
}

tasks.register('bundle') {
    dependsOn(compileApi, renderDocs)
    doLast {
        println 'bundle'
    }
}
~~~

Command:

~~~bash
./gradlew -q bundle
~~~

**Guarantees from the graph:**

- `fetchSchema` must happen before `compileApi` and `renderDocs`.
- `bundle` runs only after `compileApi` and `renderDocs`.
- There is no guarantee which of **`compileApi`/`renderDocs`** runs before the other.

One valid order is:

~~~text
fetch schema
compile API
render docs
bundle
~~~

Another valid order is:

~~~text
fetch schema
render docs
compile API
bundle
~~~

Do not treat either order above as **fixed Gradle stdout** across all versions and environments. Ordering between unconstrained tasks is up to the scheduler. If in practice `renderDocs` must come after `compileApi`, express the appropriate relationship; if `renderDocs` consumes `compileApi`'s output, declare dependency/inputs/outputs.

### 7.1. Using `mustRunAfter` to order branches

If you only want `compileApi` to precede `renderDocs` when both tasks are selected:

~~~groovy
renderDocs.configure {
    mustRunAfter(compileApi)
}
~~~

This snippet is only an **addition** to the branching example's `build.gradle` above, after the two `TaskProvider` variables `compileApi` and `renderDocs` have been declared. It does not form a complete build file on its own.

Because `bundle` depends on both, `bundle`'s graph includes both `compileApi` and `renderDocs` and the strong ordering takes effect. If you invoke `renderDocs` alone, `mustRunAfter` does not automatically add `compileApi`, though `renderDocs` still depends on `fetchSchema` per its existing configuration.

### 7.2. Why not use `sleep` to control ordering?

A `sleep` statement inside an action does not express a data dependency; it only slows down a task. Similarly, listing tasks in order on the command line does not replace the dependency graph, especially with parallel builds or plugins adding other tasks. **dependsOn/input-output/mustRunAfter** relationships convey true requirements to the Gradle scheduler.

## 8. Implicit dependencies from task inputs/outputs

Gradle supports two ways to link work:

**Explicit dependency:** task B calls **dependsOn(A)**.

**Implicit dependency via data:** B's input is wired to **an output declared by task A** via a `Provider`/`FileCollection` carrying producer metadata. Gradle can infer that producer A must be added to the graph before consumer B. This is an important approach in complex builds, because the relationship is directly tied to the actual data the consumer uses.

Conceptual example:

~~~text
generateSources: output = build/generated/sources
compileGenerated: input = output provider of generateSources
~~~

When `compileGenerated` directly consumes a provider carrying producer information and Gradle recognizes the input–output connection, the graph can add `generateSources` before `compileGenerated`.

**Distinction needed:** assigning a static path string (such as `'build/generated/sources'`) to an input does not automatically tell Gradle which task produced that path. Losing `Provider`/`TaskProvider` metadata can cause Gradle to report an implicit dependency validation error or execute in the wrong order. Wire the output provider properly or declare an explicit `dependsOn`.

A task **does not need to depend on every compilation task in the repository**; it only needs the producers that actually supply its inputs. Properly modeling input/output relationships both eliminates unnecessary tasks and enables incremental builds and caching.

## 9. When is the graph formed and when can it change?

### 9.1. Timing model

During the configuration phase, plugins and build scripts:

1. Declare and register `TaskProvider`s.
2. Declare `dependsOn`, `finalizedBy`, `mustRunAfter`, `shouldRunAfter`, and input/output relationships.
3. Gradle identifies the tasks requested from CLI and expands required relationships.
4. Gradle creates/realizes required tasks and computes the graph before execution.

**Important:** Not every registered task is necessarily realized or configured. **tasks.register** and **tasks.named** represent the lazy approach; Gradle configures a task only when it is actually needed.

During the execution phase, Gradle processes the tasks already in the plan; placing new dependency configuration inside `doLast` is generally **too late** to alter the graph of the current build run. If an ordering is a system requirement, declare it during configuration.

### 9.2. Practice distinguishing configuration and execution

A **standalone** `build.gradle`:

~~~groovy
println 'CONFIG: evaluate build.gradle'

tasks.register('phaseDemo') {
    println 'CONFIG: configure phaseDemo'

    doLast {
        println 'EXECUTE: phaseDemo'
    }
}
~~~

Run:

~~~bash
./gradlew -q phaseDemo --no-configuration-cache
~~~

Stdout from the example above:

~~~text
CONFIG: evaluate build.gradle
CONFIG: configure phaseDemo
EXECUTE: phaseDemo
~~~

Explanation:

- The line in the top-level body of `build.gradle` executes when Gradle evaluates the build file.
- The line inside task configuration executes when the task **is realized/configured**; in this example `phaseDemo` was requested, so that happens.
- The line inside **`doLast`** only runs when `phaseDemo`'s action executes.

The **--no-configuration-cache** flag is used in this example to force Gradle through configuration rather than potentially restoring a cached graph. Simply registering another task without running it does not mean that task's configuration closure is always executed. By contrast, with **tasks.create**, the task is created immediately, increasing the likelihood of unnecessary configuration work.

### 9.3. Does Configuration Cache change the meaning of ordering?

When running the same set of tasks with unchanged configuration inputs, Gradle can restore the saved graph from Configuration Cache. This reduces configuration cost; **`dependsOn` and other relationships are still respected** in the restored plan.

Do not write build logic assuming a callback registered in configuration must re-run on every build. Listeners/hooks like **gradle.taskGraph.whenReady**, **gradle.taskGraph.afterTask**, or similar listeners have Configuration Cache compatibility limitations and should not be the default choice for controlling work dependencies. Prefer declaring task dependencies/inputs/outputs directly. For observing build results, look for build service or flow action APIs appropriate for your Gradle version.

## 10. A task in the graph does not guarantee its action runs

The task graph indicates which tasks Gradle **intends to consider** and their ordering relationships. When its turn comes, Gradle may still decide **not to run** a task's action for several reasons:

| Status or condition | Key takeaway |
| --- | --- |
| **UP-TO-DATE** | Inputs/outputs are unchanged according to Gradle's checks; action may not run |
| **FROM-CACHE** | Results can be restored from the build cache; action does not necessarily execute |
| **NO-SOURCE** | Task requires input sources but has none to process |
| **SKIPPED / onlyIf false** | Task run condition is not met; action is skipped |
| **Disabled** | Task is disabled via configuration; normal action does not execute |
| **--dry-run** | Task is listed in simulation, but action does not run |

Therefore:

- **A task being in the graph** does not mean **`println` inside `doLast` ran**.
- A work dependency does not force a task that is already `UP-TO-DATE` to redo its action.
- Graph membership and execution status must be inspected separately when investigating why a "task did not run".

When a task is in the graph yet does not run its action, inspect the console status label, task inputs/outputs, `onlyIf`, `enabled`, exclusions, or cache; do not jump to concluding a dependency is missing.

## 11. Graph, parallel execution, and failures

### 11.1. Only constraints create mandatory ordering

If **B dependsOn A**, B is only considered after A per the dependency constraint. If **C** is independent of A and B, the scheduler may place C in multiple valid positions. With parallel execution capabilities supported in the current Gradle version and configuration, A and C can execute concurrently; B must still wait for A.

The **--parallel** flag lets Gradle exploit independent work branches according to the version and build capabilities. Do not write tasks that modify a shared file without declaring appropriate relationships or coordination mechanisms, as parallel execution can cause race conditions.

### 11.2. `--continue` does not turn dependencies into soft ordering

By default, when a task fails, Gradle stops build work according to its failure policy. With **--continue**, Gradle attempts to continue **independent tasks** that can still run, while collecting and reporting all failures.

However, a task that **depends on a failed task** is generally ineligible to run normally because its prerequisite did not succeed. By contrast, **mustRunAfter** is only ordering; after a failed task, another task with only a `mustRunAfter` relationship may continue in some `--continue` cases. Finalizers have their own cleanup behavior.

Avoid using `--continue` to "work around" broken dependencies; this flag is meant to collect multiple independent failures in a single run.

### 11.3. Cycles are configuration errors

Invalid dependency example:

~~~groovy
tasks.register('taskA') {
    dependsOn('taskB')
}

tasks.register('taskB') {
    dependsOn('taskA')
}
~~~

If Gradle needs to run these tasks, no order exists that satisfies both **taskA after taskB** and **taskB after taskA**. Gradle reports a circular dependency error instead of picking an arbitrary order.

The fix is to inspect the actual **data relationships**: extract common preparation into a separate prerequisite task, remove unnecessary edges, or adjust task responsibilities. Do not use `shouldRunAfter` to mask a mandatory dependency cycle.

## 12. Task graph in a multi-project build

In a multi-module project, full paths identify tasks precisely:

~~~text
:lib:compileJava
:lib:jar
:app:compileJava
:app:jar
~~~

Command (assuming those tasks and projects exist):

~~~bash
./gradlew :app:jar --dry-run --console=plain
~~~

Gradle can bring tasks from **:lib** into the graph if project dependency configuration requires `lib`'s output for `app`. Do not infer that every task in `lib` runs just because `app` depends on `lib`; the graph consists of the steps required by actual build and plugin relationships.

A task in another project can be referenced by full task path, though for dependencies between outputs of two projects, configure project dependencies and related `Provider`/outputs using Gradle mechanisms rather than crafting manual task chains reliant on accidental ordering.

## 13. How to inspect the task graph when troubleshooting

Run using the **project's Gradle Wrapper version**:

1. Identify the final invoked task and its path (e.g., `:app:jar`).
2. Run **--dry-run --console=plain** with the exact arguments to inspect planned tasks and actual constraints.
3. Check **dependsOn/finalizedBy** relationships in build logic and input/output relationships from plugins.
4. If a task appears yet its action does not run, inspect **UP-TO-DATE, FROM-CACHE, NO-SOURCE, SKIPPED** status or `onlyIf` conditions.
5. If the order between two tasks is unexpected, ask: **do the two tasks actually depend on each other's work, or is running one before the other merely a preference?**
6. If local terminal and CI behave differently, compare Wrapper, plugins, CLI options, environment, Configuration Cache, and parallel execution settings.
7. When inspecting a build with a cache hit, remember configuration `println` lines may not appear as they do on a cache miss.

Example investigation commands:

~~~bash
./gradlew :app:jar --dry-run --console=plain
./gradlew :app:jar --info --console=plain
~~~

On PowerShell:

~~~powershell
.\gradlew.bat :app:jar --dry-run --console=plain
.\gradlew.bat :app:jar --info --console=plain
~~~

**--info** provides more detail about tasks and the environment, though it can produce long logs. Do not rely on the order of a few log lines from independent tasks to establish a stable constraint. To learn why a task was skipped or fetched from cache, inspect the status/task-inputs explanation in the log.

## 14. Common design mistakes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Using only `mustRunAfter` when B actually needs A's output | Running B alone does not bring A into the graph | Declare input/output wiring via `Provider` or `dependsOn` |
| Writing `dependsOn` inside `doLast` | When actions start, the task graph for the run is already computed | Declare dependencies during configuration |
| Using `shouldRunAfter` for a mandatory ordering requirement | Soft rules can be ignored | Use `mustRunAfter` or `dependsOn` depending on nature |
| Treating CLI task order as the sole ordering | The graph has its own dependencies and scheduler | Rely on declared relationships and verify with dry-run |
| Assuming a registered task will run | `tasks.register` does not mean the task is selected | Invoke the corresponding task or create proper dependency relationships |
| Assuming a task in the graph executed its action | It could be `UP-TO-DATE`, `FROM-CACHE`, or skipped | Check execution status and inputs/outputs |
| Performing I/O or external API calls in `build.gradle` configuration | Runs even when the task action is not selected; slows builds and hurts caching | Move work into task actions and model inputs/outputs |
| Using static file paths and dropping producer metadata | Gradle cannot infer which task produces the file | Connect output `Provider` or declare an explicit dependency |
| Overusing `gradle.taskGraph.whenReady` to mutate tasks | Late, hard to reproduce, and has Configuration Cache limitations | Declare relationships at configuration time |
| Cross-dependencies forming a cycle | No valid topological order exists | Split responsibilities and eliminate the cycle |
| Using `sleep` or reading/writing a shared file unsynchronized | Fails to model constraints; prone to races under parallel execution | Use dependencies and proper resource management |

## 15. Comprehension check exercises

Given the configuration:

~~~groovy
def a = tasks.register('a') {
    doLast { println 'A' }
}
def b = tasks.register('b') {
    dependsOn(a)
    doLast { println 'B' }
}
def c = tasks.register('c') {
    mustRunAfter(b)
    doLast { println 'C' }
}
tasks.register('allDemo') {
    dependsOn(b, c)
    doLast { println 'ALL' }
}
~~~

**Question 1.** Running **./gradlew -q b** prints which lines?

Answer: **A, B**. `b` depends on `a`; `c` is not requested.

**Question 2.** Running **./gradlew -q c** prints line B?

Answer: **No**. `c` only has `mustRunAfter(b)`, not `dependsOn(b)`. With this configuration, the task stdout is **C**.

**Question 3.** Running **./gradlew -q allDemo** produces what line order?

Answer: **A, B, C, ALL**. `allDemo` depends on `b` and `c`; `b` depends on `a`; `c` `mustRunAfter` `b`, so the order is completely constrained.

**Question 4.** If `c`'s **mustRunAfter(b)** is changed to **shouldRunAfter(b)**, should you write a test asserting strictly that line B always precedes C under every parallel configuration?

Answer: **No**. `shouldRunAfter` is only a soft preference and can be bypassed in some situations; if C's output actually depends on B, declare a dependency.

**Question 5.** Running **./gradlew allDemo --dry-run** shows the tasks in the plan without showing lines A/B/C/ALL printed by `doLast`?

Answer: **True**. Dry-run displays the task plan without executing those actions.

## 16. Practical conclusion

When writing Gradle build logic, **declare upfront** all relationships and input/output sources during configuration, then let Gradle build the task graph and decide the schedule. To pick the right API, ask yourself:

- **Does B need A to finish so B can do its work?** → **dependsOn** or input/output wiring carrying producer metadata.
- **Must A run before B if both run, while B can still run alone?** → **mustRunAfter**.
- **Only prefer A before B if convenient?** → **shouldRunAfter**.
- **Need cleanup after A?** → **finalizedBy**.
- **Want to view the graph without executing task actions?** → **--dry-run**.
- **Want to distinguish configuration script from task actions?** → use the **phaseDemo** example and observe `CONFIG`/`EXECUTE`.
- **Want to explain why a task printed no output?** → check whether the task is in the graph, then check skip/up-to-date/cache status.

Mastering **when the graph is computed** and **the nature of each relationship** lets you predict builds reliably, catch cycle/missing-dependency errors early, and optimize tasks without relying on accidental ordering.

## 17. Official documentation

- Gradle Build Lifecycle: https://docs.gradle.org/current/userguide/build_lifecycle.html
- Controlling Task Execution (dependsOn, ordering, finalizer, skipping): https://docs.gradle.org/current/userguide/controlling_task_execution.html
- Task Configuration Avoidance (tasks.register, TaskProvider, lazy relationships): https://docs.gradle.org/current/userguide/task_configuration_avoidance.html
- Configuration Cache: https://docs.gradle.org/current/userguide/configuration_cache.html
- Configuration Cache Requirements: https://docs.gradle.org/current/userguide/configuration_cache_requirements.html
- Command-Line Interface: https://docs.gradle.org/current/userguide/command_line_interface.html

When applying to a specific project, consult **the documentation matching your Gradle Wrapper version**, as scheduler details, Configuration Cache, and lifecycle APIs can change across releases.