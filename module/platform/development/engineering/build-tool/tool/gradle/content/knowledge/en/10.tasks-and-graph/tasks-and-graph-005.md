# `dependsOn`, `mustRunAfter`, `shouldRunAfter`, and `finalizedBy` in Gradle

## 1. Objectives and Real-World Scenarios

In Gradle, the **task graph** determines which tasks must be included in a run, which tasks must finish before others, and which tasks clean up after the main work. Four APIs are very easy to confuse:

- `dependsOn` — **task A needs task B**: selecting A causes Gradle to include B in the graph and run B before A.
- `mustRunAfter` — **if both A and B are selected, A must run after B**; however, selecting A **does not automatically select B**.
- `shouldRunAfter` — **if both are selected, prefers A after B**; a soft ordering that Gradle may ignore under defined conditions.
- `finalizedBy` — **when task A is scheduled, adds task F to finalize/clean up after A**; F still executes in cases where A fails or is `UP-TO-DATE`.

These four APIs are not equivalent to writing four sequential commands in a shell script. Gradle builds a **directed graph**, resolves dependencies, rejects invalid cycles, schedules tasks in parallel when possible, and then executes tasks or skips tasks that are already `UP-TO-DATE`.

After this lesson, you will know how to declare relationships for the right purpose, predict the selected task set and resulting order, recognize graph cycle errors, and use `tasks.register` / `TaskProvider` to avoid eager task configuration.

## 2. Distinguishing Two Kinds of Edges in the Task Graph

Imagine two tasks, `prepare` and `packageDemo`. If packaging **actually needs** the preparation result, the graph needs a dependency edge:

```text
Run packageDemo
      |
      v
  prepare  --->  packageDemo
 (required)      (requested)
```

Whereas two tasks `audit` and `publishDemo` can be run independently, yet if the user selects both, `audit` must go first:

```text
When ONLY publishDemo is selected:    publishDemo

When BOTH are selected:
    audit  - - - ->  publishDemo
          ordering only
```

The second edge does not create a dependency. That is the most important difference between `dependsOn` and `mustRunAfter`/`shouldRunAfter`.

| API on Task A | Adds Task B to Run When Only A Is Selected? | Ordering Constraint | When to Use |
| --- | --- | --- | --- |
| `A.dependsOn(B)` | **Yes** | B before A, once B has completed validly | A needs B's output/work |
| `A.mustRunAfter(B)` | **No** | B before A if both are selected | Two independent tasks requiring strict ordering |
| `A.shouldRunAfter(B)` | **No** | Prefers B before A; may be ignored when needed | Desired ordering that is not essential |
| `A.finalizedBy(F)` | **Yes**, F is added when A is scheduled | F runs after A to finalize/clean up | Releasing resources, shutting down services, cleanup |

**Relationship strength:** Gradle calls `dependsOn` and `finalizedBy` **strong relationships** because they can bring the related task into the graph. `mustRunAfter` and `shouldRunAfter` are **soft relationships** in the sense that they do not force the other task to be selected/configured solely for ordering; however, the two ordering rules differ in strictness. "Soft relationship" does not mean `mustRunAfter` is optional.

**Do not confuse task dependencies with library dependencies:** `dependsOn(tasks.named("prepare"))` only controls the **Gradle task graph**. `dependencies { implementation("...") }` or `implementation(project(":lib"))` controls **code/artifact dependencies**; they may lead to indirect task dependencies, yet they are different APIs and models.

## 3. Complete Demo: One `build.gradle.kts`, Four Relationship Types

A minimal project using **Gradle Kotlin DSL**, requiring no Java sources or external plugins. Create a directory with these files:

```text
task-graph-demo/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
└── gradle/
    └── wrapper/
        ├── gradle-wrapper.jar
        └── gradle-wrapper.properties
```

If you already have a repository with a Wrapper, reuse the existing Wrapper and create the two scripts in a separate demo project. If not, you need a temporary Gradle installation to initialize the Wrapper (`gradle wrapper`), then commit all four Wrapper files when pushing to Git.

`settings.gradle.kts`:

```kotlin
rootProject.name = "task-graph-demo"
```

`build.gradle.kts` — **complete, replacing all separate snippets below if you want to run the entire demo**:

```kotlin
// 1. Two tasks with a real dependency:
val prepare = tasks.register("prepare") {
    group = "learning"
    doLast { println("prepare") }
}

tasks.register("packageDemo") {
    group = "learning"
    dependsOn(prepare)
    doLast { println("packageDemo") }
}

// 2. Two tasks that can run independently yet require ordering:
val audit = tasks.register("audit") {
    group = "learning"
    doLast { println("audit") }
}

tasks.register("publishDemo") {
    group = "learning"
    mustRunAfter(audit)
    doLast { println("publishDemo") }
}

// 3. Two independent test tasks with only an ordering preference:
val quickTest = tasks.register("quickTest") {
    group = "learning"
    doLast { println("quickTest") }
}

val slowTest = tasks.register("slowTest") {
    group = "learning"
    shouldRunAfter(quickTest)
    doLast { println("slowTest") }
}

tasks.register("checkAll") {
    group = "learning"
    dependsOn(quickTest, slowTest)
    doLast { println("checkAll") }
}

// 4. A task with an allocation step and a cleanup step:
val acquireResource = tasks.register("acquireResource") {
    group = "learning"
    doLast { println("acquireResource") }
}

val releaseResource = tasks.register("releaseResource") {
    group = "learning"
    doLast { println("releaseResource") }
}

tasks.register("runScenario") {
    group = "learning"
    dependsOn(acquireResource)
    finalizedBy(releaseResource)
    doLast { println("runScenario") }
}
```

**Important lines:**

- `tasks.register("name")` returns a `TaskProvider` for **lazy task registration**; the code avoids `tasks.getByName` or `tasks.create`.
- `dependsOn(prepare)` and `mustRunAfter(audit)` accept providers, avoiding `prepare.get()` which would force-realize the task.
- `checkAll` actively selects **both test tasks**, while `shouldRunAfter` only provides ordering advice between them.
- `runScenario` both **depends** on resource acquisition and has a **finalizer** to release resources after itself runs.
- Only `doLast` task actions print to stdout; registering relationships during configuration **does not run these actions**.

The tasks `packageDemo`, `publishDemo`, and `runScenario` are string-printing examples; they do not actually package, publish, or open services. This intentionally helps isolate **task scheduling** without needing network, credentials, or external resources.

**Command convention:** Linux/macOS use `./gradlew`; Windows PowerShell uses `.\gradlew.bat`; Command Prompt uses `gradlew.bat`. Commands run from the demo root. `-q` reduces Gradle logs; stdout lines described below are those produced by task `println` calls, not necessarily the entire console output if the environment emits warnings.

## 4. `dependsOn` — Mandatory Work Constraint

### 4.1. When Selecting A, Gradle Also Selects B

Command:

```bash
./gradlew -q packageDemo
```

With section 3's `build.gradle.kts`, stdout printed by the tasks **in exact order**:

```text
prepare
packageDemo
```

Because `packageDemo.dependsOn(prepare)`, Gradle must put `prepare` into the graph and finish `prepare` before `packageDemo`. If you run only:

```bash
./gradlew -q prepare
```

Then you only see:

```text
prepare
```

Dependencies are directional: A depending on B does not mean B depends on A.

### 4.2. Transitive Dependencies

When:

```kotlin
val cleanInput = tasks.register("cleanInput") {
    doLast { println("cleanInput") }
}

val generateData = tasks.register("generateData") {
    dependsOn(cleanInput)
    doLast { println("generateData") }
}

tasks.register("consumeData") {
    dependsOn(generateData)
    doLast { println("consumeData") }
}
```

This is a **separate Kotlin DSL snippet** to add to the demo. If you invoke `./gradlew -q consumeData`, Gradle includes all three tasks in the graph and relevant stdout in order is:

```text
cleanInput
generateData
consumeData
```

You do not need to write `consumeData.dependsOn(cleanInput)` because the dependency edge through `generateData` already constrains the order.

### 4.3. Multiple Dependencies Have No Default Sibling Order

If you write:

```kotlin
tasks.register("assembleDocs") {
    dependsOn("generateHtml", "generatePdf")
}
```

Then both `generateHtml` and `generatePdf` must finish before `assembleDocs`. **The order between `generateHtml` and `generatePdf` is not automatically guaranteed** merely because their names appear first/second inside `dependsOn(...)`. If the two tasks are independent, Gradle may run them in a different order or in parallel. If you genuinely need `generateHtml` before `generatePdf`, express that relationship separately via a dependency or `mustRunAfter`, depending on whether one **needs data** from the other or only ordering.

`dependsOn` is where you place **relationships necessary for a correct result**. Do not substitute `mustRunAfter` when B's output is a mandatory input of A.

### 4.4. Do Not Confuse `dependsOn` with Data Flow

`dependsOn(B)` only says B must complete before A. It **does not declare which file A reads** from B's outputs, how files should be fingerprinted, or which task can be `UP-TO-DATE`. When writing tasks that produce/consume files, wire the producer's and consumer's **`RegularFileProperty`/`DirectoryProperty`/`Provider`**, along with appropriate `@OutputFile` and `@InputFile` annotations.

A `Provider` of a task output typically creates an **inferred task dependency** when passed to another task's input, letting Gradle understand both data flow and ordering. Avoid passing matching string paths hoping Gradle will guess the producer. If a task must run earlier because of a side effect not represented by a file/provider, an explicit `dependsOn` is more appropriate than an ordering rule.

## 5. `mustRunAfter` — Hard Ordering Without Pulling Tasks into the Graph

In the demo:

```kotlin
val audit = tasks.register("audit") {
    doLast { println("audit") }
}

tasks.register("publishDemo") {
    mustRunAfter(audit)
    doLast { println("publishDemo") }
}
```

This is an **excerpt from the main configuration**; do not paste it again if you are already using section 3's file.

### 5.1. Running Only the Downstream Task

```bash
./gradlew -q publishDemo
```

Stdout:

```text
publishDemo
```

**No** `audit` appears, because `mustRunAfter` does not instruct Gradle to add `audit` automatically.

### 5.2. Selecting Both, Regardless of Command-Line Order

```bash
./gradlew -q publishDemo audit
```

Stdout:

```text
audit
publishDemo
```

Even though `publishDemo` was typed first, `audit` must complete before `publishDemo`. If typed in reverse:

```bash
./gradlew -q audit publishDemo
```

Task output remains the same.

**Appropriate usage:** ensuring verification task `audit` runs before `publishDemo` **when both are requested**, while still allowing each task to be invoked standalone. If a release **must never occur without verification**, `mustRunAfter(audit)` alone is insufficient: declare `dependsOn(audit)` or design a workflow/policy that blocks release when results are missing.

### 5.3. Difference When the Preceding Task Fails

Ordering does not create a success/failure dependency. With `--continue`, Gradle can proceed with tasks **that do not depend on the failed task** after a task ordered earlier via `mustRunAfter` fails.

Suppose you add two separate tasks:

```kotlin
val deliberateFailure = tasks.register("deliberateFailure") {
    doLast {
        println("deliberateFailure")
        throw GradleException("Demo error")
    }
}

tasks.register("afterFailure") {
    mustRunAfter(deliberateFailure)
    doLast { println("afterFailure") }
}
```

When running:

```bash
./gradlew -q --continue afterFailure deliberateFailure
```

`deliberateFailure` prints `deliberateFailure` and throws an error. With `--continue`, `afterFailure` may still run and print `afterFailure` because the two tasks **have no `dependsOn` relationship**. The overall build **still FAILS**; `--continue` does not turn failure into success. Never use `mustRunAfter` to mask a mandatory release condition.

## 6. `shouldRunAfter` — Soft Ordering with Exceptions

Demo example:

```kotlin
val quickTest = tasks.register("quickTest") {
    doLast { println("quickTest") }
}

val slowTest = tasks.register("slowTest") {
    shouldRunAfter(quickTest)
    doLast { println("slowTest") }
}
```

Invoking `slowTest` alone:

```bash
./gradlew -q slowTest
```

Stdout:

```text
slowTest
```

Invoking both:

```bash
./gradlew -q slowTest quickTest
```

In a simple build with no parallel execution and no cycles, Gradle prefers `quickTest` before `slowTest`:

```text
quickTest
slowTest
```

**Two important exceptions according to Gradle:**

1. If obeying `shouldRunAfter` would create an **ordering cycle**, Gradle may ignore the soft relationship in order to resolve the graph.
2. During **parallel execution**, if all mandatory dependencies are satisfied and waiting on a soft relationship would waste an execution opportunity, Gradle may run the task **without waiting** for the `shouldRunAfter` task.

Hence `shouldRunAfter` is only suitable for **advisory preferences**, such as wanting fast tests to run before slow tests for quicker feedback. It is not a mechanism for synchronizing access to shared resources or guaranteeing one step finishes before the next.

If `slowTest` needs an artifact produced by `quickTest`, use `dependsOn` or input/output providers; do not use `shouldRunAfter`.

## 7. `finalizedBy` — Cleanup Task Accompanying the Main Task

`finalizedBy` creates a **main task -> finalizer** link. When the main task is scheduled, Gradle also adds the finalizer to the graph and runs it **after the main task**.

In the demo:

```kotlin
val acquireResource = tasks.register("acquireResource") {
    doLast { println("acquireResource") }
}

val releaseResource = tasks.register("releaseResource") {
    doLast { println("releaseResource") }
}

tasks.register("runScenario") {
    dependsOn(acquireResource)
    finalizedBy(releaseResource)
    doLast { println("runScenario") }
}
```

Run:

```bash
./gradlew -q runScenario
```

Stdout printed by tasks:

```text
acquireResource
runScenario
releaseResource
```

Meaning:

- `acquireResource` is pulled in by `dependsOn` and runs before `runScenario`.
- `releaseResource` is pulled in by `finalizedBy` and runs after `runScenario`.
- If you only run `./gradlew -q acquireResource`, Gradle **does not automatically invoke** `runScenario` or `releaseResource`, because the finalizer is attached to `runScenario`, not `acquireResource`.
- `releaseResource` can still be run standalone if requested; the finalizer relationship does not forbid that.

### 7.1. When the Main Task Fails

According to Gradle, the finalizer still runs when **the finalized task itself executes and then fails**. You can add the following snippet to the demo's `build.gradle.kts`:

```kotlin
tasks.register("runScenarioFails") {
    finalizedBy(tasks.named("releaseResource"))
    doLast {
        println("runScenarioFails")
        throw GradleException("Intentional error to test cleanup")
    }
}
```

Run:

```bash
./gradlew -q runScenarioFails
```

Lines printed by the tasks in order:

```text
runScenarioFails
releaseResource
```

Gradle also prints the error, reports `BUILD FAILED`, and returns a **non-zero exit code**. Running the finalizer **does not make the main task's failure disappear**.

### 7.2. When the Main Task Is `UP-TO-DATE`

If the main task has valid inputs/outputs and is marked `UP-TO-DATE`, Gradle can still execute the attached finalizer. Reason: cleanup work is not skipped just because the main task's artifact was already present. In the `println`-only example, the tasks declare no outputs, so this example cannot be used to test `UP-TO-DATE`; to test that behavior, use tasks that actually declare outputs and leave inputs unchanged between two runs.

**Limitation warning:** `finalizedBy` is **not** an OS/transactional guarantee. It does not run in every situation: if the main task never started because a dependency failed and Gradle stopped earlier, or the process/host is killed, or the runner loses power, you must not assume cleanup ran. For external resources, add timeouts, standalone cleanup logic, idempotency, and `finally`/resource-management **inside the task action** when needed.

### 7.3. Do Not Use `finalizedBy` for Every Post-Processing Step

- If `publish` strictly needs the package file first, use `dependsOn(package)`.
- If you want to clean up `integrationTest` resources even when tests fail, `integrationTest.finalizedBy(stopServer)` is a sound design.
- If `report` should only be generated when tests **succeed**, do not blindly use `test.finalizedBy(report)` because the finalizer also runs when tests fail. Typically test reports are generated by the test task/plugin itself, or through appropriate task orchestration.
- If there are **multiple finalizers**, do not assume an order among the finalizers unless explicitly declared.

## 8. Visual Graph: Four Cases Side by Side

```text
(A) Dependency
    prepare ----> packageDemo
    Select packageDemo: runs prepare, then packageDemo.

(B) Hard ordering
    audit - - -> publishDemo
    Select publishDemo: ONLY publishDemo.
    Select both audit, publishDemo: audit first.

(C) Soft ordering
    quickTest - ~ -> slowTest
    Select slowTest: ONLY slowTest.
    Select both: prefers quickTest first; exceptions apply.

(D) Finalizer
    acquireResource ----> runScenario =====> releaseResource
            dependsOn         finalizedBy
    Select runScenario: all three present, cleanup after runScenario.
```

The `---->` notation in (A) represents dependency-driven order, `- - ->` indicates non-pulling ordering, `- ~ ->` is soft ordering, and `=====>` symbolizes a finalizer. This is a conceptual diagram, not an official Gradle graph format.

## 9. Strong/Soft Relationships and Configuration Cost

In large builds, tasks can be registered **lazily**:

```kotlin
val compile = tasks.register("compileDemo") {
    doLast { println("compileDemo") }
}

tasks.register("packageArchive") {
    dependsOn(compile)
    doLast { println("packageArchive") }
}
```

Avoid:

```kotlin
// Anti-pattern example when only a reference is needed:
val compile = tasks.getByName("compileDemo")
```

`getByName` fetches the task object directly and can force early task realization. `tasks.register`, `tasks.named`, `TaskProvider`, and `configureEach` help configuration avoid unnecessary work.

**How Gradle distinguishes relationships during graph construction:**

- `dependsOn` and `finalizedBy` are **strong**: if the main task is selected, the related task must be resolved/realized to build the graph (subject to other build conditions).
- `mustRunAfter` and `shouldRunAfter` are **soft** in the sense that they do not make Gradle pull the other task into the graph solely to enforce ordering.
- Relationships do not require `TaskProvider.get()` to declare; passing the provider directly keeps configuration lazy.

**Important point:** `mustRunAfter` is strict about **execution ordering**, yet soft about **pulling additional tasks**. The terms "strong/soft relationship" in task configuration avoidance refer to forcing the related task to be created/selected; that differs from "hard/soft" used to distinguish `mustRunAfter` and `shouldRunAfter`.

## 10. Cycles in the Task Graph and How to Handle Them

### 10.1. Dependency Cycles Are Real Errors

```kotlin
val alpha = tasks.register("alpha")
val beta = tasks.register("beta")

alpha.configure {
    dependsOn(beta)
}
beta.configure {
    dependsOn(alpha)
}
```

This snippet **illustrates an error; do not add it to the main demo**. When Gradle tries to build the graph to run `alpha` or `beta`, the edges form a cycle: `alpha -> beta -> alpha`. Gradle reports a circular dependency error rather than picking an arbitrary order.

You must fix the **business model**: extract shared data, split tasks into smaller steps, remove the erroneous dependency, or convert one edge into an ordering rule **only if** the tasks do not truly need each other's outputs. Never use `shouldRunAfter` to paper over a circular dependency that actually has a cyclic data need.

### 10.2. Soft Ordering Cycles Can Be Ignored

```kotlin
val one = tasks.register("one")
val two = tasks.register("two")
val three = tasks.register("three")

one.configure { dependsOn(two) }
two.configure { dependsOn(three) }
three.configure { shouldRunAfter(one) }
```

In the mandatory chain `three -> two -> one`, `three.shouldRunAfter(one)` creates a reverse cycle. Gradle can **ignore `shouldRunAfter`** to satisfy the dependencies instead of failing the build. Actions still require the three tasks in dependency order when properly selected. If replaced with `mustRunAfter`, you have placed conflicting hard constraints, and Gradle may report an unresolvable graph.

**Lesson:** use `shouldRunAfter` when breaking the ordering preference remains **data-correct**. Do not use it for a task that needs a file produced by another task.

## 11. How Do `--parallel`, `--continue`, and `UP-TO-DATE` Affect Behavior?

### 11.1. Parallel Execution

```bash
./gradlew checkAll --parallel
```

In a **single-project build** like the demo, `--parallel` does not necessarily parallelize custom tasks: Gradle primarily leverages parallel scheduling across multiple projects, and tasks within a single project should not be assumed to run in parallel by default. Parallelism varies by version, features, and build setup. Even so:

- `dependsOn` must ensure prerequisites finish before dependents.
- `mustRunAfter` enforces ordering if both tasks appear.
- `shouldRunAfter` may be ignored to avoid losing parallelism.
- `finalizedBy` ensures the finalizer is scheduled after the task it finalizes, according to Gradle rules.

Do not rely on `shouldRunAfter` or command-line ordering to lock a shared file/port; if a shared resource exists, use proper dependencies, a Gradle Build Service with `maxParallelUsages`, or proper task inputs/outputs/locking.

### 11.2. `--continue`

When a task fails, Gradle normally stops unstarted work along affected paths and reports failure. `--continue` lets Gradle attempt tasks **not blocked by a failed dependency**, to collect multiple failures in one run:

```bash
./gradlew test integrationTest --continue
```

The command above is only valid when the build actually has `test` and `integrationTest` (not core tasks present in every build). If `integrationTest.dependsOn(test)` and `test` fails, `integrationTest` cannot treat its prerequisite as succeeded. If only `integrationTest.mustRunAfter(test)` is set, `integrationTest` may still run under `--continue`. This is why you must choose a **dependency** for mandatory preconditions.

### 11.3. Up-to-Date, Skip, and Cache

`dependsOn` places the prerequisite in the graph; it **does not guarantee every `doLast` re-executes**. A task with valid outputs can be `UP-TO-DATE` or restored from the build cache. What is guaranteed is that **result/input conditions are satisfied**, not how many times a log prints.

`finalizedBy` is designed by Gradle to still execute the finalizer even when the main task is `UP-TO-DATE`, though the finalizer itself can have its own skip/up-to-date logic if configured. The demo tasks declare no output files, so their re-execution/skip behavior differs from Java compilation tasks.

`--dry-run` (or `-m`) lets you **preview which tasks are planned in the graph and their expected order** without running actions:

```bash
./gradlew packageDemo --dry-run
./gradlew publishDemo audit --dry-run
./gradlew runScenario --dry-run
```

During dry-run, Gradle still **configures the build**, loads plugins, and checks some configuration inputs; it does not prove task actions will succeed. Do not use `--dry-run` to test actual cleanup, because cleanup actions do not run.

## 12. Impact on Multi-Project Builds

Full task paths take the form `:project:task`, such as `:app:test` or `:lib:jar`. A short task name like `test` can select identically named tasks across multiple projects; when relating two modules, you must know which project owns which task.

Example **pattern**:

```text
:lib:generateSchema -> :app:verifySchema -> :app:publish
```

If `:app:verifySchema` needs a file produced by `:lib:generateSchema`, the right approach is **exposing the artifact/`Provider` via Gradle's model** or declaring an appropriate project dependency. Referencing another project's task directly by path can solve small cases, yet overusing cross-project configuration hinders Isolated Projects and the configuration cache.

In `:app`'s Groovy DSL script, when a specific task path is needed, you may see:

```groovy
tasks.named('verifySchema') {
    dependsOn(':lib:generateSchema')
}
```

This is an **illustrative snippet in a build that has all corresponding projects/tasks**, not a standalone demo. Use an absolute path from root to avoid confusing `:app`'s tasks with `:lib`'s. However, if the goal is **consuming typed outputs**, prefer producer/consumer relationships and artifact modeling rather than hardcoded path strings across modules.

When multiple differently named tasks share an output, do not merely add `mustRunAfter` to "patch" a file race. Fix the design so outputs do not overlap and task inputs/outputs are declared; ordering might hide bugs on some runs yet still produce an uncacheable, non-reproducible build.

## 13. Kotlin DSL and Groovy DSL: Same Meaning, Different Syntax

Kotlin DSL in `build.gradle.kts`:

```kotlin
val scan = tasks.register("scan") {
    doLast { println("scan") }
}
val report = tasks.register("report") {
    dependsOn(scan)
    doLast { println("report") }
}
```

Groovy DSL in `build.gradle`, **as a replacement file**, not pasted together with `build.gradle.kts`:

```groovy
def scan = tasks.register('scan') {
    doLast { println 'scan' }
}
def report = tasks.register('report') {
    dependsOn(scan)
    doLast { println 'report' }
}
```

Both express that `report` needs `scan`. For the remaining methods:

| Kotlin DSL | Groovy DSL |
| --- | --- |
| `dependsOn(otherTask)` | `dependsOn(otherTask)` |
| `mustRunAfter(otherTask)` | `mustRunAfter(otherTask)` |
| `shouldRunAfter(otherTask)` | `shouldRunAfter(otherTask)` |
| `finalizedBy(cleanupTask)` | `finalizedBy(cleanupTask)` |
| `tasks.named("test") { ... }` | `tasks.named('test') { ... }` |

Groovy permits parentheseless syntax in the DSL, yet consistently using **parentheses** makes reading and converting between the two DSLs easier. The lesson's examples do not require applying the Java plugin since tasks are created via `tasks.register`; `test`, `jar`, and `build` in real projects depend on applied plugins.

## 14. Decision Scenarios: Which API Should You Choose?

### Scenario A — Generating Sources Before Compiling

Task `compileGeneratedSources` **needs** sources produced by `generateSources`. Use `dependsOn` (even better, wire the output `Provider` into source inputs so Gradle infers the dependency). `mustRunAfter` is insufficient because invoking compile alone will not automatically select generate.

### Scenario B — Unit Tests Should Run Before Integration Tests for Fast Feedback

Two independent test suites; CI wants early feedback without forcing one to pull in the other. Use `integrationTest.shouldRunAfter(test)`. If integration tests **strictly** need a database snapshot from a setup task, that setup must be in a separate `dependsOn`.

### Scenario C — Migration Must Not Run Concurrently with Import, Yet Each Can Run Standalone

If both tasks are selected in one build and have a strict ordering requirement, use `importTask.mustRunAfter(migrationTask)`. **Insufficient** if locking is needed between two **separate builds** running concurrently on two CI runners: use a database lock/transaction or external orchestration, not just Gradle task ordering.

### Scenario D — Server Must Stop After Integration Tests

`integrationTest.dependsOn(startServer)` and `integrationTest.finalizedBy(stopServer)`. The finalizer design ensures cleanup even when the test task fails. When server startup might fail before tests start, add cleanup in the server launcher or CI's `always()` equivalent; a finalizer attached to `test` may not run if `test` is never reached.

### Scenario E — Release Must Pass Through a Security Scan

If a release is only valid after a security scan, use `release.dependsOn(securityScan)`, not `release.mustRunAfter(securityScan)`. The latter lets someone invoke `release` alone and skip the scan entirely.

### Scenario F — Generating a Final Report After a Failing Task

If `summarizeFailures` must run **regardless** of whether the test task fails in order to read existing results, you can use `test.finalizedBy(summarizeFailures)`. However, if the report logic **cannot handle test failures**, do not use a finalizer as a "catch all"; ensure the report task has proper inputs/outputs and handles missing files. End-of-pipeline reporting in CI may also require `if: always()` or an equivalent mechanism.

### Scenario G — Two Tasks Share One Output Directory

Do not arbitrarily pick `mustRunAfter` to make shared outputs "safe". Gradle may misunderstand task inputs/outputs, making build cache and incremental builds unreliable. Refactor tasks to write separate outputs, declare file properties and data-flow dependencies; only add ordering if an unavoidable shared resource remains.

## 15. Common Errors and Investigation Guide

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Running `publishDemo` does not run `audit` | Only `mustRunAfter` was declared | If `audit` is mandatory, change to `dependsOn`; if independent, this is expected behavior |
| Running `slowTest` does not run `quickTest` | `shouldRunAfter` does not pull tasks into the graph | Select both via CLI/aggregator task, or switch to a dependency if mandatory |
| Running an aggregate task reverses prerequisite order | `dependsOn(A, B)` does not define an A/B order | If strict order is needed, declare a dependency or `mustRunAfter` appropriately |
| `shouldRunAfter` order flips under `--parallel` | Soft ordering may be ignored for parallel scheduling | If flipping is unacceptable, use `mustRunAfter` (order) or `dependsOn` (required run) |
| Gradle reports a circular dependency | Cyclic `dependsOn` or conflicting hard ordering rules | Draw a small graph, remove the wrong edge, split tasks, wire output providers cleanly |
| Cleanup task does not run when setup task fails | Finalized task never executed because prerequisite failed | Place cleanup on the actual resource owner; design launcher/CI cleanup |
| Cleanup runs when tests are `UP-TO-DATE` | `finalizedBy` still invokes the finalizer | This can be valid; check if the finalizer has side effects that need guarding |
| Task is `UP-TO-DATE`, not printing logs like the first run | Task action skipped because outputs/inputs are valid | Check Gradle task outcomes; do not use action logs as proof of graph dependencies |
| Tasks A and B both run yet B sees missing files | Only ordering was set, lacking dependency/typed input | Wire producer's output into consumer's input; declare annotations |
| Tasks become slow during configuration | Using `getByName`, `create`, calling `TaskProvider.get()` | Use `register`, `named`, `configureEach`; avoid early realization |
| CLI invocation `:test` fails | Root does not own a `test` task | Run `./gradlew projects` and `:app:tasks --all` to find the real path |
| Mutating task relationships inside `taskGraph.whenReady` is unstable | Modifying graph after Gradle planned execution | Declare `dependsOn`/ordering/`finalizedBy` during configuration |
| Running `--dry-run` and assuming cleanup succeeds | Dry-run only shows planned graph | Test real actions in a sandbox; avoid production resources |
| Build with `--continue` still FAILS | `--continue` only attempts additional independent work | Inspect failed tasks and fix errors; do not treat `--continue` as ignoring errors |

## 16. Verification Process for the Task Graph Before Merging into CI

**Step 1 — Identify who needs to run.** Write down each task clearly: inputs/outputs, side effects, prerequisites, and whether it can be selected standalone. Distinguish mandatory data requirements from desired ordering.

**Step 2 — Choose strong vs. soft relationships.** For mandatory inputs, use `dependsOn` or inferred dependencies. For ordering without forcing execution, choose `mustRunAfter` or `shouldRunAfter` depending on strictness. For post-task cleanup, choose `finalizedBy`.

**Step 3 — Run dry-run:**

```bash
./gradlew packageDemo --dry-run
./gradlew publishDemo audit --dry-run
./gradlew runScenario --dry-run
```

Check which tasks appear in the graph and their planned order. Do not confuse `SKIPPED` from dry-run with `UP-TO-DATE` in a real run.

**Step 4 — Run for real in a safe environment:**

```bash
./gradlew -q packageDemo
./gradlew -q publishDemo
./gradlew -q publishDemo audit
./gradlew -q runScenario
```

Cross-check stdout against sections 4, 5, and 7. Focus on the **selected task set** and ordering relationships, not on guessing how many times Gradle evaluates build scripts.

**Step 5 — Test failure paths.** With demos like `runScenarioFails` or `deliberateFailure`, confirm the finalizer runs on failure and `--continue` does not suppress errors. Never use production accounts or repositories for failure testing.

**Step 6 — Verify CI environment constraints.** Task paths must be accurate, independent of CLI typing order, and free of tasks created only on the author's machine. For parallel/multi-module builds, audit shared resources, task outputs, and lazy configuration APIs.

**Step 7 — Verify performance and cacheability.** For artifact-producing tasks, declare `@Input`/`@OutputFile`/`@InputFile`; try a second run to observe `UP-TO-DATE` or build cache hits when eligible. `dependsOn` does not replace this step.

## 17. Self-Check Exercises

1. Given `A.dependsOn(B)`, does invoking A invoke B? **Yes**; B is a prerequisite. Does invoking B invoke A? **No**, dependencies are one-way.
2. Given `A.mustRunAfter(B)`, does invoking A alone invoke B? **No**. What if both A and B are invoked? **B must precede A**.
3. Given `A.shouldRunAfter(B)`, is the order B -> A always absolute? **No**; it can be ignored due to cycles or parallel scheduling.
4. Given `A.finalizedBy(F)`, if A is invoked and fails in its own task action, does F run? **By Gradle's finalizer rules, yes**, even though the overall build still fails.
5. If task B is already `UP-TO-DATE` and A depends on B, must A force B's action to run again? **No**; B is evaluated in the graph and its action can be validly skipped.
6. To make `checkAll` pull both `quickTest` and `slowTest` into the graph, what do you use? **`checkAll.dependsOn(quickTest, slowTest)`**. `slowTest.shouldRunAfter(quickTest)` only prefers ordering.
7. Can `mustRunAfter` be used to force a security scan to run during release? **No**; use a real dependency.
8. Does `finalizedBy` guarantee cleanup when a CI runner is killed abruptly? **No**; independent cleanup infrastructure is also required.
9. When should you use `TaskProvider`? **Immediately when registering/referencing tasks** to avoid forcing realization; `dependsOn(provider)` is valid.
10. If two tasks write to the same file yet always run in the right order, is the build already portable/cacheable? **Not necessarily**; a proper producer/consumer model and explicit inputs/outputs are needed.

## 18. Key Takeaways

- **`dependsOn` = need B to do A**: B is selected and must finish before A.
- **`mustRunAfter` = if both selected, B before A**: does not pull B into the graph.
- **`shouldRunAfter` = prefer B before A**: does not pull B into the graph; exceptions exist for cycles/parallelism.
- **`finalizedBy` = run F after A to clean up/finalize**: the finalizer can run even if A fails or is `UP-TO-DATE`, yet does not replace system-level cleanup.
- **Choose the right relationship from data and business requirements**; never use soft ordering to mask real dependencies.
- Use **`tasks.register` and `TaskProvider`** to wire tasks lazily; use **input/output Providers** when tasks produce and consume data.
- Verify with `--dry-run`, real runs, failure paths, `--continue`, and `UP-TO-DATE` scenarios before moving workflows to CI.

## Official Documentation

- [Gradle — Controlling Task Execution](https://docs.gradle.org/current/userguide/controlling_task_execution.html): dependencies, `mustRunAfter`, `shouldRunAfter`, finalizers, task skipping.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): strong/soft task relationships and using `TaskProvider`.
- [Gradle — Task API (Javadoc)](https://docs.gradle.org/current/javadoc/org/gradle/api/Task.html): signatures and semantics of the four methods.
- [Gradle — Task Basics](https://docs.gradle.org/current/userguide/task_basics.html): task graph and execution order.
- [Gradle — Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html): inputs/outputs, up-to-date, and inferred dependencies.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html): configuration/execution boundary and graph reuse.
