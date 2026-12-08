# Actionable Tasks and Lifecycle Tasks for Grouping Work in Gradle

## 1. Objective: Distinguishing "Doing Work" from "Orchestrating Work"

A Gradle build can contain dozens or thousands of tasks. When you enter `./gradlew build`, Gradle does not run one giant command block named `build`: it finds the **requested task**, expands dependency relationships into a **task graph**, and then executes the required tasks in a valid order.

There are two important roles:

- **Actionable task:** actually performs a piece of work such as generating a file, compiling Java, running tests, checking formatting, or packaging a JAR. The work can be provided by a `doFirst`/`doLast` action, a method annotated with `@TaskAction`, or the implementation of a task type/plugin.
- **Lifecycle task (orchestration task):** serves as an **entry point for grouping work** and typically **has no action of its own**. This task uses `dependsOn` to require other tasks. For example, the Base plugin provides `check`, `assemble`, and `build`.

**Key takeaway:** the two types above are **role-based classifications**, not two completely separate Java/Groovy classes. A `Task` can have zero or many actions; if you attach `doLast` to a lifecycle task, it now has an action and is no longer a pure lifecycle task. Naming a task `buildAll` does not automatically make it an orchestration task.

After this lesson, you will know how to create actionable tasks, create aggregator tasks, read `dependsOn` relationships, distinguish dependencies from ordering, use task providers for lazy configuration, and wire outputs/verification into standard lifecycle tasks.

**Context:** the examples use **Gradle Groovy DSL** (`build.gradle`), executed with the Gradle Wrapper. On Linux/macOS: `./gradlew`. On Windows PowerShell: `.\gradlew.bat`. Pure Groovy demo tasks do not require Java sources; the sections relating to the Java plugin use Java 17+.

## 2. What Components Does a Task Have?

A task can have:

| Component | Purpose |
| --- | --- |
| **Identity** | Its `name` and `path`, such as `:verifyCode` or `:app:test` |
| **Type** | For example `DefaultTask`, `Test`, `JavaCompile`, `Jar`, `Copy`, `Delete`; the type can provide behavior |
| **Configuration** | `group`, `description`, inputs/outputs, execution conditions, relationships with other tasks |
| **Actions** | Work executed during the execution phase, such as a `doLast` closure or a `@TaskAction` method |
| **Dependencies** | Tasks that **must complete before** this task, declared via `dependsOn` or input/output relationships inferred by Gradle |
| **Ordering/finalization** | `mustRunAfter`, `shouldRunAfter`, `finalizedBy`; each mechanism has a distinct meaning |

Read the following snippet:

~~~groovy
tasks.register('hello') {
    group = 'demo'
    description = 'Print a greeting when the task runs'

    doLast {
        println 'Hello from the hello task'
    }
}
~~~

- `tasks.register('hello')` **registers the task lazily** and returns a `TaskProvider`.
- `group` and `description` are **configuration** metadata so the task is easy to find via `tasks`.
- `doLast { ... }` attaches an **action**; the `println` code runs **when the task executes**, not immediately when Gradle reads every line in the script.
- `./gradlew hello --quiet` prints a single line from the action:

~~~text
Hello from the hello task
~~~

A task registered as follows, on the other hand, is a task **with no action of its own**:

~~~groovy
tasks.register('allChecks') {
    group = 'verification'
    description = 'Entry point for grouping checks'
    dependsOn tasks.named('hello')
}
~~~

`allChecks` requires `hello` to run, yet prints nothing by itself. The name `allChecks` is an example and has no special effect unless you declare relationships. In this section, `hello` must be registered beforehand so that `tasks.named('hello')` can find it.

## 3. What Is an Action? `doFirst`, `doLast`, `@TaskAction`

### 3.1. Actions Run in the Execution Phase

In Groovy DSL, two common ways to add actions to a task are:

~~~groovy
tasks.register('actionOrder') {
    doLast {
        println 'last-A'
    }
    doFirst {
        println 'first-A'
    }
    doFirst {
        println 'first-B'
    }
    doLast {
        println 'last-B'
    }
}
~~~

Run:

~~~bash
./gradlew actionOrder --quiet
~~~

**Stdout from the task:**

~~~text
first-B
first-A
last-A
last-B
~~~

`doFirst` inserts an action at the **beginning** of the action list, so when called twice, the `first-B` action is inserted ahead of `first-A`. `doLast` appends an action to the **end**, so `last-A` runs before `last-B`.

This is the order of **actions within a single task**. Do not apply that rule to infer ordering between independent tasks: task order depends on the **task graph**.

### 3.2. Actions in a Task Type

Plugins typically provide task types that already have behavior, such as `JavaCompile` (compiling Java), `Test` (running tests), `Jar` (creating a JAR), and `Copy` (copying files). When writing a custom task type, you can define a `@TaskAction` method instead of only attaching `doLast`.

Example class illustrating how to write a custom task type (used in full in section 7):

~~~groovy
abstract class PrintMessage extends DefaultTask {
    @Input
    abstract Property<String> getMessage()

    @TaskAction
    void printIt() {
        println message.get()
    }
}
~~~

This snippet is **part of a script**; it needs imports for `DefaultTask`, `Property`, `Input`, and `TaskAction`, as well as registering a task instance elsewhere. `@Input` declares data that affects the result; `@TaskAction` marks the method that runs when the task executes. A task type can contain multiple actions, though you should only add actions that truly belong to the same unit of work.

### 3.3. Common Mistake: Placing Side Effects in Configuration

An example you **should not write** if you only want to create a file when the task runs:

~~~groovy
tasks.register('wrongWrite') {
    def file = layout.buildDirectory.file('wrong.txt').get().asFile
    file.parentFile.mkdirs()
    file.text = 'wrong phase'
}
~~~

The file-writing code sits inside the task's **configuration closure**. It can run when the task is realized/configured, not necessarily when `wrongWrite` is executed. With lazy task registration, when it runs becomes even harder to predict if you rely on it as an action.

The right approach:

~~~groovy
def outputFile = layout.buildDirectory.file('demo/correct.txt')

tasks.register('writeFile') {
    outputs.file(outputFile)

    doLast {
        def target = outputFile.get().asFile
        target.parentFile.mkdirs()
        target.setText('Right phase\n', 'UTF-8')
        println 'wrote=' + target.name
    }
}
~~~

`outputs.file` tells Gradle about the task's output. This example uses a closure to illustrate the difference between configuration and action; for tasks that produce files repeatedly, section 7 demonstrates a stronger approach: **typed task properties + `@Input`/`@OutputFile` + `@TaskAction`**.

## 4. Lifecycle Tasks: Grouping Work Without Doing Work Themselves

A well-designed lifecycle task only describes **what must finish** before a milestone is considered reached. For example:

~~~text
                      releaseReady
                      /          \
                 packageApp    qualityGate
                     |              |
                 makeArchive      runChecks

(actionable)          ^              ^
                       \____________/
                       lifecycle tasks grouping branches of work
~~~

The diagram is for illustration only: names like `releaseReady`, `packageApp`, and `qualityGate` are chosen by the build author; they do not exist automatically in Gradle. If you want `releaseReady` to aggregate branches of work, create `dependsOn` relationships.

Benefits:
- **A single stable command** for learners or CI: `./gradlew releaseReady`.
- Avoids forcing runners to memorize a long sequence of shell commands.
- Allows adding new plugins/tasks to the group without changing the main interface.
- Leverages Gradle's mechanisms to run only necessary tasks and reuse outputs when valid.
- Keeps verification milestones (`check`) separate from artifact-building milestones (`assemble`).

**Note:** a lifecycle task does not guarantee that all related work appears automatically. If you forget to wire a check into `check`, `./gradlew check` can still report success even though that check never ran.

## 5. Lab 1: Creating Actionable Tasks and Aggregator Tasks Yourself

This lab **runs standalone** with the Base plugin, requiring no Java sources or external dependencies.

### 5.1. Structure

~~~text
task-graph-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
└── gradle/wrapper/
    ├── gradle-wrapper.jar
    └── gradle-wrapper.properties
~~~

If you do not have the Wrapper yet, use an installed Gradle version to run `gradle wrapper` once, then keep the Wrapper files in the repository.

**`settings.gradle`:**

~~~groovy
rootProject.name = 'task-graph-lab'
~~~

**`build.gradle` (entire file):**

~~~groovy
plugins {
    id 'base'
}

def prepareTask = tasks.register('prepareMessage') {
    group = 'lab'
    description = 'Prepare before processing'

    doLast {
        println '1. prepare'
    }
}

def processTask = tasks.register('processMessage') {
    group = 'lab'
    description = 'Process after prepareMessage'
    dependsOn prepareTask

    doFirst {
        println '2. process starts'
    }
    doLast {
        println '3. process completes'
    }
}

def verifyTask = tasks.register('verifyMessage') {
    group = 'verification'
    description = 'Verify after processMessage'
    dependsOn processTask

    doLast {
        println '4. verify'
    }
}

tasks.register('lessonPipeline') {
    group = 'lab'
    description = 'Task grouping prepare, process, and verify'
    dependsOn verifyTask
}
~~~

### 5.2. Running and Understanding the Output

~~~bash
./gradlew tasks
./gradlew lessonPipeline --dry-run
./gradlew lessonPipeline --quiet
~~~

When running `lessonPipeline --quiet`, the **stdout lines from the actions** are:

~~~text
1. prepare
2. process starts
3. process completes
4. verify
~~~

This is output printed by the script; Gradle may produce additional logs if you omit `--quiet`.

Explanation of each relationship:

~~~text
:lessonPipeline
      |
      v dependsOn
:verifyMessage     (action: "4. verify")
      |
      v dependsOn
:processMessage    (actions: "2. process starts" and "3. process completes")
      |
      v dependsOn
:prepareMessage    (action: "1. prepare")
~~~

Arrows indicate **"the upper task depends on the lower task"**. Gradle executes in **bottom-up order from the leaves**: prepare -> process -> verify -> lifecycle task finishes.

`lessonPipeline` has no `doLast`, so it **produces no stdout of its own**. `--dry-run` only builds the task list and may display `SKIPPED` due to simulation; it **does not execute actions**, so it does not print `1. prepare`...`4. verify`.

**Try modifying it yourself:** Add a `documentMessage` task with a `doLast`, then wire it into `lessonPipeline` using `dependsOn`. If `documentMessage` does not depend on `verifyMessage`, do not write assertions expecting a single fixed log order: two independent branches have no enforced order.

## 6. Reading the Graph: Dependencies vs. Ordering and Finalization

### 6.1. `dependsOn`: Requiring Another Task to Run

~~~groovy
def taskA = tasks.register('taskA') {
    doLast { println 'A' }
}

tasks.register('taskB') {
    dependsOn taskA
    doLast { println 'B' }
}
~~~

`./gradlew taskB --quiet` prints `A` then `B`. `taskA` is required even though you only invoked `taskB`. `dependsOn` expresses a **strong dependency**, so the related tasks must be included in the graph.

If a task depends on two independent tasks:

~~~groovy
tasks.register('taskC') {
    doLast { println 'C' }
}

tasks.register('allWork') {
    dependsOn tasks.named('taskA'), tasks.named('taskC')
}
~~~

`allWork` needs both `taskA` and `taskC`, but there is **no guarantee of "A before C"** just because you listed A before C. Gradle can choose any valid order based on the graph, parallelism, and scheduling metadata.

### 6.2. `mustRunAfter` and `shouldRunAfter`: Enforcing/Preferring Order Without Pulling Tasks into the Graph

~~~groovy
tasks.named('taskC') {
    mustRunAfter tasks.named('taskA')
}
~~~

If a command requests **both** `taskA` and `taskC`, `mustRunAfter` forces `taskA` to finish before `taskC`. However, `./gradlew taskC` **does not automatically run `taskA`**, because `mustRunAfter` does not mean `dependsOn`.

`shouldRunAfter` only suggests an order and may be ignored by Gradle if needed to avoid graph/scheduling issues. It also does not pull other tasks into the graph. If there is a **real input** from task A to task C, use `dependsOn` or proper output-to-input wiring rather than relying solely on ordering.

### 6.3. `finalizedBy`: Follow-Up Work, Typically for Cleanup

~~~groovy
tasks.register('removeTemporaryMarker') {
    doLast { println 'cleanup' }
}

tasks.register('runSession') {
    doLast { println 'session' }
    finalizedBy tasks.named('removeTemporaryMarker')
}
~~~

When running `./gradlew runSession --quiet`, the output of the two actions is:

~~~text
session
cleanup
~~~

`finalizedBy` attaches a **finalizer task** after the main task. This is not a way to declare "cleanup must run before runSession", nor does it replace `dependsOn` for preparing inputs. Gradle uses finalizers for post-task cleanup work, including some cases where the task completes with a failure. Do not use a finalizer to disguise a verification step that is supposed to block a build before release.

### 6.4. `onlyIf` and `enabled`: Execution Conditions Separate from Dependencies

~~~groovy
tasks.register('optionalReport') {
    onlyIf { providers.gradleProperty('reportEnabled').orElse('false').get() == 'true' }
    doLast { println 'report generated' }
}
~~~

`./gradlew optionalReport` does not print the report line without `-PreportEnabled=true`, yet skipping a task **does not imply all of its dependencies will automatically be skipped**. The task graph may already have been built and those dependencies can still run. This is why you should not attach unnecessary side effects to a branch that merely "looks like it won't run".

Do not confuse `onlyIf` with conditionally registering a task via `if (...) { tasks.register(...) }`: the latter alters the **task graph structure** at configuration time.

## 7. Lab 2: Tasks That Create Real Files and Verification Lifecycle Tasks

The example in section 5 uses `println` for illustration. In real projects, tasks should have **explicit inputs/outputs** so Gradle can perform up-to-date checks, re-run when needed, and potentially use the build cache when supported.

### 7.1. A Base Plugin Project with a Custom Task Type

Create a `task-artifact-lab` directory containing `settings.gradle` and `build.gradle`, using the Wrapper as in section 5.

**`settings.gradle`:**

~~~groovy
rootProject.name = 'task-artifact-lab'
~~~

**`build.gradle` — full Groovy DSL script:**

~~~groovy
import org.gradle.api.DefaultTask
import org.gradle.api.GradleException
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction

plugins {
    id 'base'
}

abstract class GenerateSummary extends DefaultTask {
    @Input
    abstract Property<String> getSummaryText()

    @OutputFile
    abstract RegularFileProperty getDestination()

    @TaskAction
    void generate() {
        File file = destination.get().asFile
        file.parentFile.mkdirs()
        file.setText(summaryText.get() + '\n', 'UTF-8')
        println 'generated=' + file.name
    }
}

def reportFile = layout.buildDirectory.file('reports/lesson-status.txt')

def generateTask = tasks.register('generateSummary', GenerateSummary) {
    group = 'distribution'
    description = 'Generate a text artifact from a typed task'
    summaryText.set('ready')
    destination.set(reportFile)
}

def verifyTask = tasks.register('verifySummary') {
    group = 'verification'
    description = 'Verify the content of the generated artifact'
    dependsOn generateTask
    inputs.file(reportFile)

    doLast {
        File file = reportFile.get().asFile
        if (file.getText('UTF-8') != 'ready\n') {
            throw new GradleException('Report content mismatch')
        }
        println 'verified=OK'
    }
}

tasks.named('assemble') {
    dependsOn generateTask
}

tasks.named('check') {
    dependsOn verifyTask
}
~~~

**Why is this the right model?**

1. `GenerateSummary` is an **actionable task type** with `@TaskAction`.
2. `summaryText` is a `Property<String>` annotated with `@Input`, and `destination` is a `RegularFileProperty` annotated with `@OutputFile`. Gradle knows which inputs and outputs to track.
3. `layout.buildDirectory.file(...)` returns a provider pointing to a file in the build directory; the script does not write the file itself during configuration.
4. `tasks.register('generateSummary', GenerateSummary)` returns a `TaskProvider`, avoiding eager task instantiation.
5. `verifySummary` has a verification action. `dependsOn generateTask` ensures the artifact to verify is produced first; `inputs.file(reportFile)` describes the input the task reads.
6. `assemble` is the artifact-producing lifecycle task: it depends on `generateSummary`.
7. `check` is the verification lifecycle task: it depends on `verifySummary`.
8. `build` is already configured by the Base plugin to depend on both `assemble` and `check`, so there is **no need** to add `dependsOn` directly to `build`.

### 7.2. Verification Commands and Output

Run from the project root:

~~~bash
./gradlew clean build --quiet
~~~

Under default conditions, the two lines of **stdout from the task actions** are:

~~~text
generated=lesson-status.txt
verified=OK
~~~

After running, `build/reports/lesson-status.txt` contains a single line `ready` followed by a newline character. `--quiet` suppresses most regular Gradle logs; if you omit `--quiet`, you will also see task/status information.

Try next:

~~~bash
./gradlew assemble
./gradlew check
./gradlew build
~~~

- `assemble` only requests the artifact-producing branch (`generateSummary`). It **does not** automatically request `verifySummary`.
- `check` requests the verification branch; because `verifySummary` depends on `generateSummary`, this branch also requires the output to exist.
- `build` aggregates both. If outputs have not changed, `generateSummary` may be `UP-TO-DATE`, so it **will not necessarily reprint `generated=...` on every run**.
- `verifySummary` is a verification task that does not declare its own output, so in this example its verification action runs each time it is requested (unless skipped for another reason).
- If you change `summaryText.set('ready')` to `summaryText.set('changed')` without updating the verification condition, the next build will re-run file generation and then **fail at `verifySummary`**.

**Reliability clarification:** The example uses `@Input`/`@OutputFile` so Gradle knows when the artifact-producing action can be skipped because the output is valid. That is **different** from claiming every task is build-cacheable. To cache results across workspaces/machines, you need an appropriate task type, caching enabled, deterministic inputs/outputs, and no undeclared side effects; the `@CacheableTask` annotation should only be used when the task genuinely satisfies the caching contract.

### 7.3. Why Not Put All Actions Inside `build { doLast { ... } }`?

~~~groovy
tasks.named('build') {
    doLast {
        println 'A very late action'
    }
}
~~~

The snippet above is syntactically valid, but is **usually poor design** for organizing a build:
- `build` turns from an aggregator task into a task **with its own action**, blurring responsibilities.
- An action placed here cannot be run standalone via a task whose name describes its function.
- The inputs/outputs of that piece of work are harder to inspect if you do not create a dedicated task type.
- `assemble` and `check` will **not** invoke that action when run independently.

Better: create `generateSummary` and `verifySummary` by responsibility and attach them to the appropriate lifecycle tasks. This allows building an accurate graph and running only what is needed.

## 8. Which Plugins Provide Standard Lifecycle Tasks?

The Base plugin serves as the foundation for lifecycle tasks used by many other plugins:

| Task | Standard Role | Main Relationships |
| --- | --- | --- |
| `clean` | A `Delete` task that removes the project's build directory (by default `build/`) | An actionable deletion task, not a pure lifecycle aggregator |
| `assemble` | Aggregates tasks that produce usable artifacts/outputs | With the Java plugin, typically depends on `jar` |
| `check` | Aggregates checking/verification tasks | With the Java plugin, typically depends on `test` |
| `build` | Top-level combined build entry point | **`dependsOn check, assemble`** |

This is why **`clean` is not part of `build` by default**. If you want to delete outputs and then build, run `./gradlew clean build`; normal `./gradlew build` leverages up-to-date checks to avoid repeating unnecessary work.

### 8.1. When Applying Only the Base Plugin

~~~groovy
plugins {
    id 'base'
}
~~~

The project has `clean`, `assemble`, `check`, and `build`. However, the Base plugin **does not automatically add `compileJava`, `test`, or `jar`**. Therefore `./gradlew build` can succeed while doing virtually no useful work if you have not added plugins or actionable tasks. `BUILD SUCCESSFUL` only means the requested tasks completed validly.

### 8.2. When Using the Java Plugin

~~~groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}
~~~

The Java plugin adds tasks such as `compileJava`, `test`, and `jar` and wires them into the lifecycle tasks: `check` requires `test`, `assemble` requires `jar`, and `build` aggregates both. Compile and test tasks also have the dependencies needed for valid classpaths and outputs.

Standalone Java 17 example, located at **`src/main/java/demo/Hello.java`**:

~~~java
package demo;

public final class Hello {
    private Hello() {
    }

    public static void main(String[] args) {
        System.out.println("Hello Gradle");
    }
}
~~~

Using the `plugins { id 'java' }` build script and Java 17 toolchain above, run:

~~~bash
./gradlew assemble
java -cp build/classes/java/main demo.Hello
~~~

**Exact stdout of the Java application:**

~~~text
Hello Gradle
~~~

`assemble` invokes the tasks needed to produce the JAR/classes, yet **does not automatically run `main`**. To get a `run` task, you need the Application plugin and an appropriate `mainClass` configuration. `build` does not automatically mean "run the program".

### 8.3. When Using the Application Plugin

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
    mainClass = 'demo.Hello'
}
~~~

This is an **alternative `build.gradle`** for the Java plugin example above (keeping `Hello.java`). The Application plugin applies the Java and Distribution plugins, adding `run` and distribution tasks such as `distZip` and `distTar`. `assemble` can require the distribution tasks alongside the JAR, while `check` still aggregates verification. `build` remains the common entry point. `run` is an actionable task of its own and is not automatically a dependency of `build`.

## 9. Adding Project Tasks to `check` or `assemble` According to Purpose

Practical principles:

- **Artifact-producing tasks** (files, archives, distributions): attach to `assemble` when the output should be part of the standard bundle.
- **Verification tasks** (unit tests, lint, metadata/contract checks): attach to `check` when CI must reject the build if they fail.
- **Deployment tasks** (deploy/publish to external systems): usually named targets requiring explicit conditions/permissions; do not add them to `build` just because you want "everything to run".
- **Cleanup tasks**: use a dedicated task like `clean` or an appropriate `finalizedBy`; avoid deleting data inside configuration closures.

Example added to a **project that already applies the Java plugin**:

~~~groovy
def verifySourceLayout = tasks.register('verifySourceLayout') {
    group = 'verification'
    description = 'Verify that the main Java source directory exists'

    doLast {
        println 'source-layout-check'
    }
}

tasks.named('check') {
    dependsOn verifySourceLayout
}
~~~

This is a **graph-wiring demo snippet**; the action only prints a marker and **does not yet inspect an actual directory**. In a real project, replace it with a verification task that has inputs, checking logic, and concrete error messages. After wiring, both `./gradlew check` and `./gradlew build` require `verifySourceLayout`; `./gradlew assemble` does not automatically require that verification task.

When writing convention plugins across multiple projects, the approach is the same: create a dedicated task, then register it with the appropriate lifecycle task using a `TaskProvider`.

## 10. Multi-Project Builds: Task Selectors and Paths

Suppose a build's `settings.gradle` contains:

~~~groovy
rootProject.name = 'multi-task-demo'
include 'core', 'app'
~~~

`:core` uses `java-library`; `:app` uses `application` and has a code dependency on `:core`.

~~~bash
./gradlew projects
./gradlew build
./gradlew :core:check
./gradlew :app:assemble
./gradlew :app:build
./gradlew :app:clean
~~~

Explanation:
- `build` (without a full path) is a **task selector**: from root, it can select tasks named `build` in the root and relevant subprojects.
- `:core:check` specifically targets the `check` lifecycle of project `core`, along with its required dependencies.
- `:app:assemble` builds `app`'s artifacts and the task dependencies needed to produce them; it does **not** mean running all tests across every project.
- `:app:build` requires `:app:check` and `:app:assemble`. If `app` has `implementation project(':core')`, Gradle builds the `:core` tasks needed for compilation/packaging **but does not automatically run `:core:check` merely because of a code dependency**.
- `:app:clean` cleans only `app`'s build directory. Running the `clean` task selector from root can select `clean` across multiple subprojects.

When a repo-wide lifecycle step must ensure both `app` and `core` are verified, run the `check` task selector from root or build an aggregator entry point at root with explicit dependencies on the appropriate task paths.

## 11. Inspecting the Graph Instead of Guessing by Name

Useful commands:

| Command | Used For |
| --- | --- |
| `./gradlew tasks` | Viewing tasks grouped by `group`/`description` in the current project |
| `./gradlew tasks --all` | Viewing less prominent tasks and plugin tasks as well |
| `./gradlew help --task lessonPipeline` | Viewing a task's description by name (when the task exists) |
| `./gradlew lessonPipeline --dry-run` | Checking selected tasks and simulated order without running actions |
| `./gradlew build --info` | Viewing more detail on task selection and input/up-to-date checks |
| `./gradlew generateSummary --rerun-tasks` | Forcing a task to re-run even if outputs might be up-to-date |
| `./gradlew clean build` | Deleting outputs and performing a fresh build when genuinely needed |
| `./gradlew :app:check` | Targeting the `check` task of project `app` specifically |

**Statuses to understand:**

| Status | Meaning |
| --- | --- |
| `UP-TO-DATE` | Gradle detected valid inputs/outputs and skipped the action — **not a failure** |
| `FROM-CACHE` | Output was restored from the build cache instead of re-running the action |
| `NO-SOURCE` | A source-processing task found no matching sources |
| `SKIPPED` | The task/action was skipped due to a condition or mode, such as dry-run |
| `FAILED` | A task failed; read the task path and that task's exception |
| `BUILD SUCCESSFUL` | Requested tasks completed validly — **does not prove checks outside the graph ran** |

### Scenario: "Why Did the Lifecycle Task Do Nothing?"

1. Only the Base plugin is applied, and `check` has not been wired to any verification task.
2. A plugin or script creates an actionable task without attaching it to `check`/`assemble`.
3. You ran the lifecycle task in a **different project** from where the action was defined.
4. The verification task was skipped by an `onlyIf` condition or `enabled = false`.
5. The task was already `UP-TO-DATE` or its output was taken from cache.
6. You only ran `--dry-run`, so no actions executed.
7. The task ran but did not produce the output/log you expected.

How to find the cause: verify plugins and tasks with `tasks --all` -> inspect the graph with `--dry-run` -> inspect `--info` on a real run -> check the task path, inputs/outputs, and execution conditions. Do not add `doLast` to a lifecycle task just to "see a log line".

## 12. Design Mistakes and How to Fix Them

| Misconception / Wrong Approach | Why It Is Wrong | Appropriate Approach |
| --- | --- | --- |
| "Naming a task `release` makes Gradle automatically know to build/test first" | Names do not create dependencies | Use `dependsOn` or explicit input/output wiring |
| "In `dependsOn A, B`, A always runs before B" | A and B are independent branches if there is no edge between them | Declare an actual dependency or ordering rule if both are selected |
| "`mustRunAfter` automatically runs the referenced task" | It only constrains order; it does not require the task to appear | Use `dependsOn` when the other work is mandatory |
| "Writing `println` inside `tasks.register {}` runs when the task runs" | That may be **configuration** code | Put execution behavior in `doLast`/`doFirst`/`@TaskAction` |
| "Every task is configured immediately when Gradle reads the script" | `tasks.register` and `named` are lazy APIs | Keep `TaskProvider` references and avoid unnecessary `.get()` calls |
| "A file-producing task without declared outputs still caches properly" | Gradle lacks enough input/output metadata to decide cache/up-to-date | Declare `@Input`/`@OutputFile` or use the inputs/outputs API |
| "`assemble` always runs unit tests" | It aggregates artifacts; the Java plugin wires tests into `check` | Run `check` or `build` for verification |
| "`build` automatically runs every custom task in the project" | Only tasks in the graph are requested | Wire new tasks into `check`/`assemble` or an explicit workflow |
| "`build` automatically calls `clean`" | `clean` is an independent task | Invoke `clean build` when outputs need clearing |
| "Attaching a deployment action to `build` is enough" | Mixes build and external side effects, hard to control | Use a separate publish/deploy task with appropriate permissions and conditions |
| "`:app:build` naturally tests every project dependency" | Artifact dependency differs from requesting verification runs | Invoke root `check` or an aggregator checking the whole project |
| "`BUILD SUCCESSFUL` proves the artifact was thoroughly tested" | Lifecycle tasks only group tasks that are properly wired | Inspect the graph, test results, reports, and CI policies |

## 13. Practice Exercises with Answers

**Exercise 1 — Classification:** What categories do `clean`, `compileJava`, `test`, `assemble`, `check`, and `build` belong to in a Java project?

**Answer:** `clean` is an actionable `Delete` task; `compileJava` and `test` are actionable tasks created by the Java plugin; `assemble`, `check`, and `build` are lifecycle tasks that group work. Their relationships come from plugin configuration, not from similar names.

**Exercise 2 — Action Order:** Within a single task that has two `doFirst` blocks printing A then B, followed by one `doLast` block printing C, what is stdout when the task executes?

**Answer:** B, A, C. `doFirst` calls are inserted at the front of the action sequence.

**Exercise 3 — Task Order:** Task X depends on A and B, with no direct relationship A <-> B. Can you require the output to always be A, B, X?

**Answer:** No. Only that both A and B must complete before X is guaranteed; the order between A and B is not fixed. If B uses an output from A, express a dependency/data wiring B -> A.

**Exercise 4 — Ordering:** Task B has `mustRunAfter A`. Does running only `./gradlew B` automatically run A?

**Answer:** No. Ordering only affects sequence when the related tasks are all selected.

**Exercise 5 — Lifecycle Task with Output:** Based on the script in section 7, must `./gradlew assemble` print `verified=OK`?

**Answer:** No. `assemble` depends on `generateSummary`; `verifySummary` belongs to the `check` branch. Running `./gradlew build` requests both branches.

**Exercise 6 — Why Did `build` Not Print Output the Second Time?** You ran `./gradlew clean build --quiet` successfully, then ran `./gradlew build --quiet` again. The `generated=...` line may be absent while the build still succeeds. Why?

**Answer:** `generateSummary` declares inputs/outputs and Gradle may see that the output is `UP-TO-DATE`, so it does not invoke `@TaskAction` again. Check the task state before treating this as a bug.

**Exercise 7 — Extend It Yourself:** Add a `checkMetadata` task with an action that verifies a configuration file, and wire it into `check` using a `TaskProvider`. Run `check --dry-run` and `build --dry-run` to see the new task in the graph; verify that `assemble --dry-run` does not force this task to run.

**Completion criteria:** You can draw a task graph, place actions in the execution phase, create a lifecycle task with only `dependsOn`, distinguish dependencies/ordering/finalizers, wire checks into `check` and artifacts into `assemble`, and explain why a task does not run because of `UP-TO-DATE` or not being in the graph.

## Official Documentation for Reference

- [Gradle — Organizing Tasks](https://docs.gradle.org/current/userguide/organizing_tasks.html): actionable tasks, lifecycle tasks, and organizing entry points.
- [Gradle — Creating and Registering Tasks](https://docs.gradle.org/current/userguide/writing_tasks.html): creating tasks, task types, actions, inputs/outputs.
- [Gradle — Task Basics](https://docs.gradle.org/current/userguide/task_basics.html): task graph, execution, and task dependencies.
- [Gradle — Understanding Tasks](https://docs.gradle.org/current/userguide/more_about_tasks.html): task categories, plugin/task lifecycle.
- [Gradle — The Base Plugin](https://docs.gradle.org/current/userguide/base_plugin.html): `clean`, `assemble`, `check`, `build` and relationships between them.
- [Gradle — Avoiding Unnecessary Task Configuration](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `register`, `named`, `TaskProvider`, and soft/strong relationships.
- [Gradle — Incremental Builds](https://docs.gradle.org/current/userguide/incremental_build.html): up-to-date checks based on inputs/outputs.
