# Adding Actions with `doFirst` and `doLast`, and Controlling Task Ordering in Gradle

## 1. Lesson Objectives

Gradle organizes work into **tasks**. Each task can contain one or more **actions**; Gradle uses a **task graph** to determine which tasks must run and the ordering constraints between them. These two levels of ordering are easy to confuse:

1. **Inside a single task:** `doFirst { ... }` prepends an action to the **beginning** of the action list; `doLast { ... }` appends an action to the **end** of the list.
2. **Between tasks:** `dependsOn(...)`, `mustRunAfter(...)`, `shouldRunAfter(...)`, and `finalizedBy(...)` describe different relationships in the task graph.

For example, `:app:run` may require `:app:classes` to run first due to the dependency graph, and `:app:run` itself may have a `doFirst` action, a Java execution action, and a `doLast` action. Therefore, **task ordering** and **action ordering** are two distinct concerns.

After this lesson, you will:

- Understand task structure, actions, configuration, and execution.
- Add `doFirst` and `doLast` at the right positions and predict the output order of multiple actions.
- Register and configure tasks in Kotlin DSL and Groovy DSL without accidentally executing code during configuration.
- Choose the right relationship among `dependsOn`, `mustRunAfter`, `shouldRunAfter`, or `finalizedBy`.
- Know when ordering between independent tasks cannot be predicted.
- Practice with a runnable Java 17 project, inspect outputs, and troubleshoot common issues.

## 2. What Are Tasks, Task Actions, and the Task Graph?

### 2.1. A Task Is a Unit of Work in Gradle

A task has a **name**, and can have a **description**, **inputs**, **outputs**, **task dependencies**, **ordering rules**, and an **action list**. For example, the Java plugin provides `compileJava`, `test`, `jar`, and `build`; the Application plugin adds `run`. Not every task has actions: a *lifecycle task* like `build` mainly depends on tasks that do the actual work.

In `build.gradle.kts`:

~~~kotlin
tasks.register("hello") {
    group = "learning"
    description = "Print greeting"

    doLast {
        println("Hello from Gradle")
    }
}
~~~

Running `gradle --quiet hello` produces stdout from the action:

~~~text
Hello from Gradle
~~~

**This does not mean** the `println` line runs immediately when Gradle evaluates `build.gradle.kts`. Calling `tasks.register(...)` declares the task; the action in `doLast` only gets a chance to run in the **execution phase** when the task is selected and not skipped.

### 2.2. A Task Can Contain Multiple Actions

Example task performing three operations:

~~~kotlin
tasks.register("threeSteps") {
    doLast { println("Step A") }
    doLast { println("Step B") }
    doLast { println("Step C") }
}
~~~

The command `gradle --quiet threeSteps` prints:

~~~text
Step A
Step B
Step C
~~~

These are **three actions of the same task**, not three independent tasks. Gradle executes a task's actions sequentially following its action list; it does not create separate task graph nodes for each `doLast`.

### 2.3. The Task Graph Represents Relationships Between Tasks

Suppose:

~~~text
:prepare  --->  :verify  --->  :publish
~~~

The arrows here represent that the downstream work depends on the upstream work. When `:publish` is requested, Gradle must resolve and process `:prepare` and `:verify` before `:publish` according to `dependsOn` relationships. Within each task, Gradle proceeds to run that task's own action list.

**Remember three identifier forms:**

- `publish`: task name within a project.
- `:publish`: absolute task path belonging to the root project.
- `:app:publish`: absolute task path belonging to project `:app`; `:app` is the project path.

Task paths use `:`, not filesystem path separators. Multiple projects can have a task with the same name `test` yet different paths, such as `:app:test` and `:library:test`.

## 3. Exact Syntax and Mechanics of `doFirst` and `doLast`

### 3.1. `doFirst` Prepends to the Front, `doLast` Appends to the End

When configuring a task:

~~~kotlin
tasks.register("actionOrder") {
    doLast  { println("last-1") }
    doFirst { println("first-1") }
    doLast  { println("last-2") }
    doFirst { println("first-2") }
}
~~~

Run:

~~~bash
gradle --quiet actionOrder
~~~

Exact stdout:

~~~text
first-2
first-1
last-1
last-2
~~~

Step-by-step explanation of each addition:

| Call | Action List After Addition |
| --- | --- |
| `doLast { last-1 }` | `last-1` |
| `doFirst { first-1 }` | `first-1 -> last-1` |
| `doLast { last-2 }` | `first-1 -> last-1 -> last-2` |
| `doFirst { first-2 }` | `first-2 -> first-1 -> last-1 -> last-2` |

**Important pitfall:** If you call `doFirst` multiple times, an action added **later** runs **before** an action added earlier. Multiple `doLast` calls are appended sequentially in the order they are added. This mechanism applies to **the action list of a single task**.

### 3.2. Actions Can Be Added After Registration

~~~kotlin
tasks.register("welcome") {
    doLast {
        println("Hello Earth")
    }
}

tasks.named("welcome") {
    doFirst {
        println("Hello Venus")
    }
}

tasks.named("welcome") {
    doLast {
        println("Hello Mars")
    }
}
~~~

Running `gradle --quiet welcome`:

~~~text
Hello Venus
Hello Earth
Hello Mars
~~~

`tasks.named("welcome") { ... }` **configures an existing task**; it does not create a new task. If `welcome` does not exist yet, `tasks.register("welcome")` or a plugin must register the task first.

Using `tasks.register` and `tasks.named` lets Gradle defer configuring tasks that are not yet needed. Do not default to `tasks.create` when immediate realization is unnecessary.

### 3.3. Tasks with Actions Defined by a Plugin or Task Type

For Java/Application plugin tasks, the core work (compiling, running Java, testing) typically comes from the task type or plugin. When you add:

~~~kotlin
tasks.named("run") {
    doFirst {
        println("Before running the application")
    }
    doLast {
        println("After running the application")
    }
}
~~~

`doFirst` is inserted before existing actions, and `doLast` is appended after them. If the project applies the `application` plugin and configures a valid `mainClass`, `run` executes the Java application between those two additions.

This snippet **does not run standalone** without the Application plugin and a main class; section 8 provides a complete runnable project.

Note: plugins can also add multiple actions or reconfigure tasks. When multiple plugins modify the same action list, verify the actual order with examples and plugin docs rather than assuming every plugin adds exactly one action.

## 4. Configuration Code vs. Execution Actions

Across Gradle's three phases—initialization, configuration, execution:

1. Initialization reads settings and determines projects.
2. Configuration applies plugins, registers/configures tasks, and computes graph relationships.
3. Execution runs requested tasks/actions along with their dependencies.

Consider:

~~~kotlin
println("[CONFIG] build script")

tasks.register("demo") {
    println("[CONFIG TASK] configuring demo")

    doFirst {
        println("[ACTION] first")
    }

    doLast {
        println("[ACTION] last")
    }
}
~~~

When running `gradle --no-configuration-cache --quiet demo` in a fresh project, the lines produced by this code are:

~~~text
[CONFIG] build script
[CONFIG TASK] configuring demo
[ACTION] first
[ACTION] last
~~~

The first two lines come from **configuration**, and the latter two from **execution**. Closures placed directly inside `tasks.register { ... }` are task configuration logic; closures inside `doFirst`/`doLast` create actions. With lazy task registration, the `CONFIG TASK` line might **not** appear when running an unrelated task, because `demo` does not need to be realized.

If Configuration Cache is enabled and a run reuses cached configuration state, some configuration log lines might no longer appear. Use `--no-configuration-cache` to observe clearly in experiments; do not assume every real build re-evaluates the entire script from scratch.

**Do not place artifact-creating work at the top level of a build script** just because you want it to "run first"; that is a configuration-time side effect and can happen even when invoking `gradle help`. Put real work inside actions of tasks with proper inputs/outputs.

## 5. Four Ways to Control Task Relationships You Must Distinguish

| API | Adds Related Task to the Graph? | Practical Meaning | Typical Use Case |
| --- | --- | --- | --- |
| `dependsOn(other)` | **Yes**, when current task is requested and dependency applies | Current task needs `other` to finish first | Generate sources before compiling, prepare artifacts before publishing |
| `mustRunAfter(other)` | **No** | If both are scheduled, current task **must** run after `other` | Enforce order between two tasks that can be invoked independently |
| `shouldRunAfter(other)` | **No** | If both are present, **prefers** current task after `other`; soft constraint may be ignored in certain situations | Ordering hint when a hard dependency is undesirable |
| `finalizedBy(other)` | **Yes**, when current task is scheduled and finalizer applies | Adds a cleanup/finalizing task after current task, including many cases where the main task fails | Release resources, close sessions/temporary cleanup |

These are relationships **between two tasks**, not action positions inside a task's action list. `doFirst`/`doLast` do not cause another task to run. Conversely, `dependsOn` does not add before/after logging around individual actions of a task.

`mustRunAfter` and `shouldRunAfter` **only affect ordering if both tasks are already selected**. They do not pull the other task into the graph and do not guarantee that outputs a task needs have been built.

## 6. `dependsOn`: Guaranteeing Prerequisite Tasks

### 6.1. Linear Example with Deterministic Stdout

~~~kotlin
val prepare = tasks.register("prepare") {
    doLast { println("1. prepare") }
}

val verify = tasks.register("verify") {
    dependsOn(prepare)
    doLast { println("2. verify") }
}

tasks.register("deliver") {
    dependsOn(verify)
    doLast { println("3. deliver") }
}
~~~

Command:

~~~bash
gradle --quiet deliver
~~~

Stdout:

~~~text
1. prepare
2. verify
3. deliver
~~~

Because `deliver -> verify -> prepare` are `dependsOn` relationships, Gradle schedules **prepare before verify before deliver**.

Running `gradle --quiet prepare` by itself runs only `prepare` and does not pull `verify` or `deliver` back into the graph.

### 6.2. Using `TaskProvider` Instead of Early Realization

`tasks.register("prepare")` returns a `TaskProvider<Task>`. `dependsOn(prepare)` uses this provider directly; there is no need for `prepare.get()` just to obtain the task object. Using providers consistently helps Gradle avoid configuring unneeded tasks.

In Groovy DSL:

~~~groovy
def prepare = tasks.register('prepare') {
    doLast { println 'prepare' }
}

tasks.register('deliver') {
    dependsOn(prepare)
    doLast { println 'deliver' }
}
~~~

Both DSLs share the same meaning. Kotlin uses `val`, double quotes, and `dependsOn(...)`; Groovy commonly uses `def` and allows shorter syntax.

### 6.3. One Task Depending on Two Independent Tasks

~~~kotlin
val compileDocs = tasks.register("compileDocs") {
    doLast { println("Compile docs") }
}

val compileAssets = tasks.register("compileAssets") {
    doLast { println("Compile assets") }
}

tasks.register("assembleSite") {
    dependsOn(compileDocs, compileAssets)
    doLast { println("Assemble site") }
}
~~~

Running `gradle --quiet assembleSite` guarantees **both compile tasks are processed before `assembleSite`**. However, there is **no guarantee** that `compileDocs` always runs before `compileAssets`, or vice versa, because they are independent. Gradle may choose a different order depending on the graph and parallel execution.

**Do not write tests that accept only one log order for two independent branches.** If they truly must be sequential, add the appropriate relationship, and if one task needs the other's result, use an actual dependency.

## 7. `mustRunAfter`: Enforced Ordering Without Creating a Dependency

~~~kotlin
val audit = tasks.register("audit") {
    doLast { println("audit") }
}

tasks.register("publish") {
    mustRunAfter(audit)
    doLast { println("publish") }
}
~~~

Running **only**:

~~~bash
gradle --quiet publish
~~~

Stdout:

~~~text
publish
~~~

Task `audit` **does not run**, because `mustRunAfter(audit)` does not automatically add it to the graph.

When requesting **both**:

~~~bash
gradle --quiet publish audit
~~~

Stdout of the two actions:

~~~text
audit
publish
~~~

Even though `publish` was typed first on the command line, the `mustRunAfter` constraint puts `audit` before `publish` when both appear.

If the business intent is "every publish **must run audit**", use:

~~~kotlin
tasks.named("publish") {
    dependsOn(audit)
}
~~~

instead of only `mustRunAfter`. This change creates an actual dependency; the snippet is an **addition** to the configuration above and should not be used to prove `mustRunAfter` does not pull tasks into the graph once `dependsOn` has been added.

A useful scenario for `mustRunAfter` is controlling order when the user selects two independent tasks manually, while still allowing each task to run on its own without pulling in the other.

## 8. `shouldRunAfter`: Soft Preference, Not a Hard Commitment

~~~kotlin
val lint = tasks.register("lint") {
    doLast { println("lint") }
}

tasks.register("inspect") {
    shouldRunAfter(lint)
    doLast { println("inspect") }
}
~~~

When both tasks are requested, Gradle **tries** to run `lint` before `inspect`. If only `inspect` is requested, `lint` does not run automatically.

In particular, `shouldRunAfter` is a **soft ordering constraint**. Gradle can ignore a soft constraint if it introduces a cycle or deadlock in the graph; you should not design algorithms relying on an order merely suggested by `shouldRunAfter`.

Quick comparison:

- **Task needs data from another task:** `dependsOn` or input/output wiring so Gradle infers the dependency.
- **Both tasks will run and must obey an order:** `mustRunAfter`.
- **Ordering is only a preference:** `shouldRunAfter`.
- **Need post-processing / cleanup work:** `finalizedBy`.

An example of what **not to do** is using `shouldRunAfter` expecting a file produced by `lint` to already exist before `inspect`. If `inspect` reads that file, model the file as an explicit dependency/output and use `dependsOn` if needed.

## 9. `finalizedBy`: Finalization / Cleanup Tasks

In Gradle, `finalizedBy` establishes a "main task has a finalizer" relationship. It differs from `doLast`:

- `doLast` appends an **action** to the end of the **same task's** action list. If an earlier action fails, subsequent actions in that same task normally do not run.
- `finalizedBy` registers a **separate task** for post-execution handling. The finalizer usually still runs when the main task fails during execution, provided Gradle scheduled it and conditions permit running the finalizer.

Example:

~~~kotlin
val cleanup = tasks.register("cleanup") {
    doLast {
        println("[cleanup] release temporary resources")
    }
}

tasks.register("temporaryWork") {
    finalizedBy(cleanup)

    doLast {
        println("[work] temporary operation")
    }
}
~~~

Command:

~~~bash
gradle --quiet temporaryWork
~~~

Stdout:

~~~text
[work] temporary operation
[cleanup] release temporary resources
~~~

Running `gradle --quiet cleanup` on its own runs only cleanup. Running an unrelated task does not automatically trigger `temporaryWork` or `cleanup`.

### 9.1. What If the Main Action Throws an Error?

**Intentional failure illustration**, not to be added to production projects:

~~~kotlin
tasks.register("failingWork") {
    finalizedBy(cleanup)
    doLast {
        println("[work] failing")
        throw GradleException("Simulated failure")
    }
}
~~~

Assuming `cleanup` is declared as above and Gradle scheduled `failingWork`, the `cleanup` finalizer normally still has a chance to run even though `failingWork` throws an error. The build still **fails**; the finalizer does not turn a failed task into a success. Do not predict the exact full stdout/stderr of this command since logs and stacktraces depend on Gradle/flags.

**Limitation:** `finalizedBy` does not guarantee "cleanup always runs under all circumstances": if Gradle fails to start, an error occurs before building the task graph, the process is killed, or the machine loses power, the finalizer cannot execute. For critical resources, design additional system-level safe reclamation mechanisms.

### 9.2. A Finalizer Is Not a Way to Hide Dependencies

`finalizedBy` is for post-execution cleanup; do not use it to ensure resources are prepared **before** the main task. When preparation is needed, use `dependsOn`; when post-execution cleanup is wanted, consider `finalizedBy`.

## 10. Complete Java 17 Hands-On Lab: Task Graph and Action Order

The following project uses **Gradle Kotlin DSL** to configure a **Java 17** application. It includes custom tasks, the `run` task provided by the Application plugin, graph relationships, and two actions wrapping the application execution action.

### 10.1. Requirements and Structure

You need JDK 17 and a compatible Gradle version, or a prepared project Gradle Wrapper. Create:

~~~text
task-order-lab/
├── settings.gradle.kts
├── build.gradle.kts
└── src/
    └── main/
        └── java/
            └── demo/
                └── Main.java
~~~

The commands below assume you are inside the `task-order-lab` directory. If using the wrapper, replace `gradle` with `./gradlew` on macOS/Linux or `gradlew.bat` on Windows.

### 10.2. `settings.gradle.kts`

~~~kotlin
rootProject.name = "task-order-lab"
~~~

### 10.3. Complete `build.gradle.kts`

~~~kotlin
import org.gradle.api.tasks.JavaExec

plugins {
    id("application")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("demo.Main")
}

val prepare = tasks.register("prepare") {
    group = "learning"
    doLast {
        println("[prepare] ready")
    }
}

val verify = tasks.register("verify") {
    group = "learning"
    dependsOn(prepare)
    doLast {
        println("[verify] passed")
    }
}

val audit = tasks.register("audit") {
    group = "learning"
    doLast {
        println("[audit] inspected")
    }
}

tasks.named<JavaExec>("run") {
    dependsOn(verify)
    mustRunAfter(audit)

    doFirst {
        println("[run:doFirst] before JavaExec")
    }

    doLast {
        println("[run:doLast] after JavaExec")
    }
}

tasks.register("actionOrder") {
    group = "learning"

    doLast  { println("last-1") }
    doFirst { println("first-1") }
    doLast  { println("last-2") }
    doFirst { println("first-2") }
}

val cleanup = tasks.register("cleanup") {
    group = "learning"
    doLast {
        println("[cleanup] finished")
    }
}

tasks.register("temporaryWork") {
    group = "learning"
    finalizedBy(cleanup)
    doLast {
        println("[work] temporary")
    }
}
~~~

How to read this:

- The `application` plugin creates the `run` task of type `JavaExec`.
- `prepare`, `verify`, `audit`, `actionOrder`, `cleanup`, and `temporaryWork` are registered with the lazy API `tasks.register`.
- `verify` depends on `prepare`; `run` depends on `verify`, forming the chain `prepare -> verify -> run`.
- `run.mustRunAfter(audit)` only takes effect when `audit` is also selected. Running `run` alone **does not** automatically invoke `audit`.
- `run`'s `doFirst` and `doLast` surround the Java execution action provided by the plugin/task type.
- `actionOrder` is standalone for experimenting with multiple `doFirst`/`doLast` calls.
- `temporaryWork.finalizedBy(cleanup)` creates a separate post-execution step.

### 10.4. `Main.java` Runnable on Java 17

File `src/main/java/demo/Main.java`:

~~~java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println("Hello from Java 17");
    }
}
~~~

Package `demo` and class name `Main` produce the fully qualified name `demo.Main`, matching `application.mainClass`. This is valid standalone Java code; task graphs are configured in Kotlin DSL.

### 10.5. Running the `run` Task and Reading Line by Line

~~~bash
gradle --console=plain --quiet run
~~~

Stdout **produced by the example actions and Java program**, in a normal environment with no extra logs:

~~~text
[prepare] ready
[verify] passed
[run:doFirst] before JavaExec
Hello from Java 17
[run:doLast] after JavaExec
~~~

Why is this the exact order?

1. `run` needs `verify`; `verify` needs `prepare`, so Gradle executes `prepare` then `verify`.
2. `run` begins: the `doFirst` action was inserted before the `JavaExec` action.
3. The `JavaExec` action launches `demo.Main` and prints `Hello from Java 17`.
4. Upon success, `run`'s `doLast` action runs afterward and prints the final message.
5. `audit` does not appear because `mustRunAfter` does not pull `audit` into the graph.

Because `run`'s logging actions are placed before and after `JavaExec`, the example does not require you to modify `Main.java` to inspect action ordering.

### 10.6. Invoking `verify` Alone

~~~bash
gradle --console=plain --quiet verify
~~~

Stdout:

~~~text
[prepare] ready
[verify] passed
~~~

`run` is not selected because `verify` does not reverse-depend on `run`. This illustrates the difference between the dependency graph and simply defining tasks in the same build script.

### 10.7. Trying Multiple `doFirst` and `doLast` Calls

~~~bash
gradle --console=plain --quiet actionOrder
~~~

Stdout:

~~~text
first-2
first-1
last-1
last-2
~~~

You can reorder the `doFirst`/`doLast` calls in the script and re-run to observe: `doFirst` prepends to the front and `doLast` appends to the end **at the time each action is added**.

### 10.8. Running `audit` Alone and Together with `run`

~~~bash
gradle --console=plain --quiet audit
~~~

Stdout:

~~~text
[audit] inspected
~~~

Next:

~~~bash
gradle --console=plain --quiet run audit
~~~

When both tasks are selected, **`audit` must execute before `run`** because of `run.mustRunAfter(audit)`. At the same time, `prepare` precedes `verify` and `verify` precedes `run`. However, there is **no direct constraint between `audit` and `prepare`**, so you should not claim a single completely fixed stdout sequence for this command when Gradle has multiple valid topological schedules.

If `audit` must run on every `run`, replace `mustRunAfter(audit)` with `dependsOn(audit)` (or add an appropriate real dependency); the semantics then change: `audit` becomes required work even when the CLI only selects `run`.

### 10.9. Trying `finalizedBy`

~~~bash
gradle --console=plain --quiet temporaryWork
~~~

Stdout:

~~~text
[work] temporary
[cleanup] finished
~~~

Task `cleanup` is a separate task triggered by the finalizer relationship, not a `doLast` on `temporaryWork`.

### 10.10. Verifying Java Independently Without Gradle

From the project directory, using JDK 17:

~~~bash
javac -d out src/main/java/demo/Main.java
java -cp out demo.Main
~~~

Exact stdout:

~~~text
Hello from Java 17
~~~

These two commands verify the validity of the **Java code**, but do not check `build.gradle.kts` or the task graph. To verify the Gradle build, you still must run the corresponding tasks through Gradle.

## 11. Equivalent Syntax in Groovy DSL

If using `build.gradle` instead of `build.gradle.kts`, the same APIs are written in Groovy style. Small standalone Gradle-only example without needing the Java plugin:

~~~groovy
def prepare = tasks.register('prepare') {
    doLast {
        println 'Prepare'
    }
}

def audit = tasks.register('audit') {
    doLast {
        println 'Audit'
    }
}

tasks.register('deliver') {
    dependsOn(prepare)
    mustRunAfter(audit)

    doFirst {
        println 'Before deliver'
    }

    doLast {
        println 'Deliver'
    }
}
~~~

Running only `gradle --quiet deliver`:

~~~text
Prepare
Before deliver
Deliver
~~~

`Audit` does not print because `mustRunAfter` does not put `audit` into the graph. When invoking both `audit` and `deliver`, `audit` must run before `deliver`; `prepare` must still run before `deliver`, though `audit` and `prepare` have no ordering constraint relative to each other.

Comparison table:

| Purpose | Kotlin DSL (`build.gradle.kts`) | Groovy DSL (`build.gradle`) |
| --- | --- | --- |
| Register task | `tasks.register("x") { ... }` | `tasks.register('x') { ... }` |
| Configure existing task | `tasks.named("x") { ... }` | `tasks.named('x') { ... }` |
| Prepend action | `doFirst { println("A") }` | `doFirst { println 'A' }` |
| Append action | `doLast { println("B") }` | `doLast { println 'B' }` |
| Task dependency | `dependsOn(other)` | `dependsOn(other)` |
| Hard ordering | `mustRunAfter(other)` | `mustRunAfter(other)` |
| Soft ordering | `shouldRunAfter(other)` | `shouldRunAfter(other)` |
| Finalizer | `finalizedBy(cleanup)` | `finalizedBy(cleanup)` |

Do not copy Groovy syntax `println 'A'` verbatim into Kotlin DSL; Kotlin requires `println("A")`. Task relationships have identical semantics across both DSLs even though string/lambda expressions differ.

## 12. Ordering Is Not Always Linear

### 12.1. DAG and Parallel Branches

Consider:

~~~text
             +--> :compileJava -----+
:prepare ----|                      +--> :assemble
             +--> :processResources +
~~~

Gradle enforces `:prepare` before tasks that need it and both branches before `:assemble` if the graph is declared properly. However, there is **not necessarily** an order between `:compileJava` and `:processResources` when they are independent.

Gradle builds a **directed acyclic graph (DAG)**, not a sequential list based on declaration order in `build.gradle`. When parallel execution is supported and enabled (especially across projects), independent tasks can execute concurrently. In output tests or CI, only rely on orderings that are explicitly constrained.

### 12.2. Do Not Rely on File Declaration Order

~~~kotlin
tasks.register("first") {
    doLast { println("first") }
}

tasks.register("second") {
    doLast { println("second") }
}
~~~

Just because `first` is declared before `second` does not mean every build command will run `first` before `second`. A task must request or depend on them, and if order matters, the proper relationship must be declared.

Similarly, the line order of two calls `dependsOn(a)` and `dependsOn(b)` **does not guarantee** `a` precedes `b`. It only states that the current task needs both `a` and `b`.

### 12.3. Ordering Rules Do Not Solve Missing Files

Suppose `packageArtifact` **reads a file** produced by `generateArtifact`. Do not use:

~~~kotlin
tasks.named("packageArtifact") {
    mustRunAfter("generateArtifact")
}
~~~

and believe `generateArtifact` will always run first. If only `packageArtifact` is selected, Gradle will not automatically run `generateArtifact`. Declare a real dependency or wire the input directly to the generating task's output provider so Gradle can infer the dependency.

### 12.4. Circular Dependencies

If A depends on B and B depends on A:

~~~kotlin
tasks.register("a") {
    dependsOn("b")
}

tasks.register("b") {
    dependsOn("a")
}
~~~

Gradle cannot construct a valid execution order because it forms a cycle. Requesting either task fails the build with a circular dependency error. This is an **error illustration snippet**; do not put it into the working lab project in section 10.

With the soft constraint `shouldRunAfter`, Gradle can ignore the rule to avoid a cycle; with `dependsOn`, however, you must fix the task model.

## 13. Do Task Actions Run When a Task Is Skipped or Up-to-Date?

**Being selected into the graph does not mean every action executes.** Some cases:

- `--dry-run`: Gradle computes/schedules tasks yet skips task actions.
- Task marked `UP-TO-DATE`: inputs/outputs have not changed, so Gradle may skip running actions.
- Task restored from build cache (`FROM-CACHE`): the task action does not need to run to regenerate the output on this run.
- An `onlyIf { ... }` condition returns false or the task is disabled: Gradle can skip task actions.
- Task has no sources to process (`NO-SOURCE`) depending on task type: may not execute the work portion.
- When an action throws an error: subsequent actions **in the same task** normally do not run; do not treat `doLast` as an always-executed `finally` block.

Example conditional task:

~~~kotlin
tasks.register("optional") {
    onlyIf {
        providers.gradleProperty("runOptional")
            .map { it.equals("true", ignoreCase = true) }
            .orElse(false)
            .get()
    }

    doFirst {
        println("optional: first")
    }

    doLast {
        println("optional: last")
    }
}
~~~

Without `-PrunOptional=true`, this task is skipped and neither action line prints. When running:

~~~bash
gradle -PrunOptional=true --quiet optional
~~~

Stdout:

~~~text
optional: first
optional: last
~~~

`onlyIf` is used by Gradle to decide whether the task executes; it differs from `doFirst` because it does not add a normal action to the work list. In production builds, if logic is complex, declare explicit inputs and consider a custom task type; avoid calling `Project` APIs inside task actions when using Configuration Cache.

## 14. `doFirst`/`doLast` with Tasks That Have Inputs and Outputs

With `println`-only examples, there are no output files, so Gradle typically runs actions every time the task is requested. For artifact-producing tasks, declare outputs so Gradle evaluates up-to-date/caching and dependencies properly.

A simple illustrative task in `build.gradle.kts`:

~~~kotlin
val outputFile = layout.buildDirectory.file("generated/message.txt")

val generateMessage = tasks.register("generateMessage") {
    outputs.file(outputFile)

    doFirst {
        println("[generate] start")
    }

    doLast {
        val target = outputFile.get().asFile
        target.parentFile.mkdirs()
        target.writeText("hello", Charsets.UTF_8)
        println("[generate] wrote message")
    }
}

tasks.register("readMessage") {
    dependsOn(generateMessage)
    inputs.file(outputFile)

    doLast {
        println(outputFile.get().asFile.readText(Charsets.UTF_8))
    }
}
~~~

Assuming the output does not yet exist and no cache is used, run:

~~~bash
gradle --quiet readMessage
~~~

Stdout:

~~~text
[generate] start
[generate] wrote message
hello
~~~

The file `build/generated/message.txt` contains the exact string `hello` (with no trailing newline). Explanations:

- `outputs.file(outputFile)` tells Gradle which file `generateMessage` creates.
- `dependsOn(generateMessage)` ensures the producer is processed before the consumer.
- `inputs.file(outputFile)` tells Gradle that `readMessage` uses the file as an input.
- `doFirst` logs before the work; `doLast` creates the file and logs afterward.
- On a subsequent run, `generateMessage` may be marked `UP-TO-DATE` if the output and state match; in that case, the producer's two log lines might **not** appear. The consumer task in this example has no tracked output, so it normally still prints `hello`.

This example uses simple declarations to demonstrate relationships. For long-lived build logic, use typed tasks with `@Input`, `@OutputFile`, `@TaskAction`, and appropriate `Property`/`Provider` types; you can wire the producer's output to the consumer's input so Gradle infers the task dependency automatically. Do not use `doFirst` or `doLast` as a way to "bypass" declaring task inputs/outputs.

## 15. How Do `doFirst`/`doLast` Differ from `@TaskAction`?

`doFirst` and `doLast` are **ways to attach actions dynamically** onto a `Task` object. For custom logic with clear inputs/outputs, Gradle also supports creating a **custom task type** with a method annotated `@TaskAction`.

Example in Kotlin DSL:

~~~kotlin
import org.gradle.api.DefaultTask
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.TaskAction

abstract class GreetingTask : DefaultTask() {
    @get:Input
    abstract val name: Property<String>

    @TaskAction
    fun greet() {
        println("Hello, " + name.get())
    }
}

tasks.register<GreetingTask>("typedGreeting") {
    name.set("Gradle")

    doFirst {
        println("Before typed action")
    }

    doLast {
        println("After typed action")
    }
}
~~~

Running `gradle --quiet typedGreeting`:

~~~text
Before typed action
Hello, Gradle
After typed action
~~~

In this example:

1. `@TaskAction` describes the core work of the task type.
2. `doFirst` adds an action before the core work.
3. `doLast` adds an action after the core work.
4. `@get:Input` declares data affecting the outcome, helping Gradle track the task's input.
5. This task still only prints to stdout and declares no outputs, so do not expect `UP-TO-DATE` merely because `name` stays the same.

**Which should you choose?** For demonstration tasks or very short added logging, `doFirst`/`doLast` are easy to understand. For production work with substantial logic that needs testing, caching, and reuse, create a custom task type or plugin to clearly define actions, inputs, outputs, and behavior.

Never write `task.actions.execute(...)` or call task action methods directly to force ordering: let Gradle orchestrate the graph and lifecycle.

## 16. Points to Watch in Multi-Project Builds

In a multi-project build, two projects can both have a `test` or `jar` task. For example:

~~~text
:
├── :app
└── :library
~~~

Task paths can be:

~~~text
:app:compileJava
:app:test
:app:run
:library:compileJava
:library:jar
~~~

The command `gradle :app:run` selects `:app`'s task. However, Gradle may still need tasks from `:library` if `:app` uses a project dependency on the library.

If you want to add a log line to `:app`'s `test` task, put the configuration in `app/build.gradle.kts`:

~~~kotlin
tasks.named("test") {
    doFirst {
        println("Test starts in app")
    }
}
~~~

This snippet is only valid when the Java/Testing plugin has registered `:app`'s `test` task. It does not modify `:library:test`.

When cross-project orchestration is needed, use accurate task paths or (when involving code/artifacts) declare a **project dependency** and wire from outputs instead of adding unnecessary `dependsOn(":library:jar")` strings across projects. Large cross-cutting configuration via `allprojects { ... }` at the root can make configuration, caching, and maintenance harder.

The existence of project `:library` does not imply `:library:jar` exists: that task must be created by a plugin or build script. The existence of `:app:run` likewise depends on the Application plugin and appropriate configuration.

## 17. Inspecting the Task Graph and Troubleshooting

### 17.1. Common Commands

~~~bash
# List available tasks.
gradle tasks --all

# Select tasks without running actions.
gradle --dry-run run

# Run task with more detailed logs.
gradle --info run

# View stacktrace on error.
gradle --stacktrace run

# Select exact task path in a multi-project build.
gradle :app:run

# Observe example without reusing Configuration Cache.
gradle --no-configuration-cache --console=plain --quiet actionOrder
~~~

Use `./gradlew` or `gradlew.bat` instead of `gradle` when the project has a Gradle Wrapper. `--dry-run` is very useful for viewing the planned task graph, yet it **does not verify that Java code compiles or tests pass**, because task actions are not executed.

### 17.2. Diagnosing by Symptom

| Symptom | Common Cause | How to Check / Fix |
| --- | --- | --- |
| `Task 'x' not found` | Task not registered by a plugin yet, or wrong name/path | `gradle tasks --all`, check plugins and `tasks.register("x")` |
| `doLast` prints nothing | Task not requested, skipped/up-to-date/cached/dry-run, or earlier action failed | Check task graph, task status, `--info` logs |
| `doFirst` appears in reverse order | Each call inserts at the **beginning** of the action list | Inspect `doFirst` call order; consider combining actions |
| Running one task does not invoke another | Only `mustRunAfter`/`shouldRunAfter` was used | If the task genuinely needs the other, use `dependsOn` |
| Two independent tasks print logs inconsistently | No ordering relationship | Do not rely on accidental order; declare an actual relationship |
| `Circular dependency` | A depends on B and B depends on A, or chain forms a cycle | Redesign graph into a DAG |
| Cleanup does not run after a failing task | Used `doLast` inside the same task and an earlier action threw | Consider `finalizedBy` and fallback cleanup mechanisms |
| Task shows `UP-TO-DATE` | Inputs/outputs unchanged | This may be a valid optimization; do not rely on action stdout as mandatory proof |
| Configuration log appears yet action does not | Top-level code in build script ran during configuration | Move real work into task actions |
| Build runs slowly due to too many tasks configured | Using eager APIs or broad cross-project configuration | Prefer `register`, `named`, `configureEach` |

### 17.3. What Should You Never Use to Force Ordering?

- Do not use `Thread.sleep(...)` to "wait for another task": it creates no dependency and easily causes race conditions.
- Do not rely on line order in the build script: configuration order is not execution order.
- Do not rely on alphabetical task names: Gradle uses the graph.
- Do not use `mustRunAfter` instead of `dependsOn` when you need another task's output.
- Do not abuse hooks like `gradle.taskGraph.whenReady { ... }` to patch ordering at the last minute: it interacts poorly with lazy configuration/Configuration Cache and is hard to maintain. Declare task relationships at configuration time.
- Do not attach `doLast` to the `build` lifecycle task to install work without declared inputs/outputs; doing so can introduce hard-to-spot side effects.
- Do not print sensitive information inside `doFirst`/`doLast` when debugging; logs may be stored in CI.

## 18. Practice Exercises and Answers

### Exercise 1 — Predicting the Order of Multiple Actions

~~~kotlin
tasks.register("quizA") {
    doLast { println("L1") }
    doFirst { println("F1") }
    doLast { println("L2") }
    doFirst { println("F2") }
}
~~~

What does `gradle --quiet quizA` print?

**Answer:**

~~~text
F2
F1
L1
L2
~~~

Because `doFirst` prepends to the beginning of the action list, while `doLast` appends to the end.

### Exercise 2 — Right Task Relationship Choice?

Task `packageApp` needs a file generated by `generateConfig`. You only write `packageApp.mustRunAfter(generateConfig)`. Is that enough?

**Answer:** **No.** If only `packageApp` is requested, `generateConfig` is not automatically included in the graph. Use `dependsOn(generateConfig)` or wire `generateConfig`'s output as `packageApp`'s input so Gradle understands the dependency.

### Exercise 3 — Independent Tasks

~~~kotlin
val a = tasks.register("a") {
    doLast { println("A") }
}
val b = tasks.register("b") {
    doLast { println("B") }
}
tasks.register("allWork") {
    dependsOn(a, b)
    doLast { println("ALL") }
}
~~~

Run `allWork`. Is the output guaranteed to be `A` then `B` then `ALL`?

**Answer:** No. `ALL` must come after both A and B, yet between A and B there is no ordering constraint. If you only want a preference, use `shouldRunAfter`; if strict order is required, use `mustRunAfter`; if B actually needs A's result, use `dependsOn(a)` on B.

### Exercise 4 — Does `mustRunAfter` Trigger a Task?

~~~kotlin
val audit = tasks.register("audit") {
    doLast { println("AUDIT") }
}
tasks.register("deploy") {
    mustRunAfter(audit)
    doLast { println("DEPLOY") }
}
~~~

Running only `gradle --quiet deploy`, does it print `AUDIT`?

**Answer:** No. Only `DEPLOY`; `mustRunAfter` does not put `audit` into the graph. If every deploy must require `audit`, add a real dependency.

### Exercise 5 — Using a Finalizer for Cleanup

Task `testService` opens a temporary resource and must attempt cleanup after running even if tests fail. Should you use `doLast` in the same task or `finalizedBy(cleanup)`?

**Answer:** **`finalizedBy(cleanup)`** is better suited because `cleanup` is a separate task scheduled by Gradle for post-execution handling and can run even when the main task's action fails. It should not be treated as a guarantee against failures outside Gradle's control such as process kills.

### Exercise 6 — Configuration or Execution?

~~~kotlin
println("A")

tasks.register("quizF") {
    println("B")
    doFirst { println("C") }
    doLast { println("D") }
}
~~~

When running `gradle --no-configuration-cache --quiet quizF`, what is the order?

**Answer:** `A`, `B`, `C`, `D`. `A` is script configuration, `B` is task configuration when the task is realized, and `C` and `D` are task actions. If only an unrelated task runs, `B` might not appear and `C` and `D` do not execute.

### Exercise 7 — Skipping a Task

A task has `onlyIf { false }` and both `doFirst` and `doLast` log messages. When the task is requested, do the two actions print?

**Answer:** No, because the task is skipped before executing its actions. In real builds there are also other reasons such as `UP-TO-DATE` or `FROM-CACHE` that keep actions from running.

### Exercise 8 — Recognizing Task Paths

Given root project `:` and subproject `:app`, to run task `deploy` only in `:app`, what should you invoke?

**Answer:** `gradle :app:deploy`, assuming the task is registered in project `:app`. Do not confuse `:app:deploy` with a filesystem directory path or the project path of a subproject named `deploy`.

## 19. Quick Cheat Sheet

| You Want to... | Appropriate API |
| --- | --- |
| Add an action to the **beginning** of a task | `doFirst { ... }` |
| Add an action to the **end** of a task | `doLast { ... }` |
| Declare a task lazily | `tasks.register("x") { ... }` |
| Configure an existing task lazily | `tasks.named("x") { ... }` |
| Ensure B is selected and runs before A when A needs B | `A.dependsOn(B)` |
| Run A after B **if both are selected** | `A.mustRunAfter(B)` |
| Prefer A after B without a hard guarantee | `A.shouldRunAfter(B)` |
| Add a cleanup task after A | `A.finalizedBy(cleanup)` |
| Describe core work inside a custom task type | `@TaskAction` |
| Let Gradle track inputs/outputs | `@Input`, `@OutputFile`, or `inputs`/`outputs` |
| Preview task plan without running actions | `gradle --dry-run <task>` |
| Run a specific subproject's task | `gradle :project:task` |

**Conclusion:** `doFirst`/`doLast` govern **action ordering within a single task**; `dependsOn`/`mustRunAfter`/`shouldRunAfter`/`finalizedBy` govern **relationships between tasks**. Only `dependsOn` (or a dependency inferred from inputs/outputs) guarantees a prerequisite task is brought into the graph when the current task needs its result. To keep builds clear and reliable, declare semantically accurate relationships, keep tasks independent when possible, declare inputs/outputs, and avoid relying on accidental log ordering.

## Official Documentation

- [Gradle — Creating and Registering Tasks](https://docs.gradle.org/current/userguide/writing_tasks.html) — task actions, `doFirst`, `doLast`, and task configuration.
- [Gradle — Controlling Task Execution](https://docs.gradle.org/current/userguide/controlling_task_execution.html) — `dependsOn`, `mustRunAfter`, `shouldRunAfter`, `finalizedBy`, skipping.
- [Gradle — Avoiding Unnecessary Task Configuration](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html) — `TaskProvider` and strong/soft task relationships.
- [Gradle — Task API](https://docs.gradle.org/current/javadoc/org/gradle/api/Task.html) — action list and task management methods.
- [Gradle — Implementing Custom Tasks](https://docs.gradle.org/current/userguide/implementing_custom_tasks.html) — `@TaskAction`, inputs, and outputs.
