# `onlyIf`, `enabled`, Skip Conditions, and Task Failure Handling in Gradle

## 1. Lesson Objectives

A Gradle task can be **selected into the task graph** without executing its own work. Conversely, when a task encounters an error, Gradle can stop the build, run a cleanup task, or continue independent tasks as requested. The two questions "should it run?" and "if it fails, how should it be handled?" must be addressed separately.

This lesson belongs to the **Tasks and Graph** topic, focusing on:

- Using **`onlyIf { ... }`** to set task execution conditions; understanding evaluation timing and the **`SKIPPED`** status.
- Using **`enabled = false`** to disable a task and understanding how it differs from **`onlyIf`**.
- Distinguishing **`SKIPPED`**, **`UP-TO-DATE`**, **`FROM-CACHE`**, **`NO-SOURCE`**, **`FAILED`**, and tasks not included in the graph.
- Understanding the impact on **`dependsOn`**, **`mustRunAfter`**, **`finalizedBy`**, and tasks consuming outputs of a skipped task.
- Distinguishing **`StopActionException`**, **`StopExecutionException`**, real errors, and the **`--continue`** option.
- Building a runnable Java 17 and Gradle Groovy DSL example, testing each case, and explaining stdout/exit status.
- Applying practical rules for unit tests, CI, and releases without masking failures.

## 2. The Task Graph Is Determined Before Evaluating Many Skip Conditions

Gradle reads settings/build scripts, receives the requested tasks, and constructs the **dependency graph** (task graph). Each task can have relationships:

- **`dependsOn(X)`**: the current task requires X to finish first.
- **`mustRunAfter(X)`**: when both tasks are present in the graph, the current task must run after X; this relationship **does not** pull X into the graph automatically.
- **`shouldRunAfter(X)`**: soft ordering preference when feasible; creates no dependency and may not be applied in some situations.
- **`finalizedBy(X)`**: adds task X to perform finalization work when the main task is scheduled, useful for resource cleanup.

Example:

~~~groovy
def prepare = tasks.register('prepare') {
    doLast { println 'PREPARED' }
}

tasks.register('packageReport') {
    dependsOn(prepare)
    doLast { println 'PACKAGED' }
}
~~~

When running **`./gradlew -q packageReport`**, Gradle runs **`prepare`** before **`packageReport`**:

~~~text
PREPARED
PACKAGED
~~~

Adding **`onlyIf { false }`** to **`packageReport`** skips the actions of that task when its turn comes for evaluation; the fact that **`prepare`** was already added to the graph via **`dependsOn`** does not disappear automatically. Task execution conditions differ from **graph construction** conditions. This is a source of much confusion: "I skipped the target task, why did its dependency still run?".

Conceptual model:

~~~text
Request packageReport
        |
        v
Graph contains prepare -> packageReport
        |
        v
prepare is processed
        |
        v
Turn reaches packageReport
        |
        +-- onlyIf false / enabled=false --> SKIPPED, skip actions
        |
        +-- condition allows --> evaluate input/output state, execute if needed
~~~

The diagram omits Gradle's internal optimizations and task-specific checks. **Key point:** skip conditions are not a mechanism that rebuilds the graph to strip out all selected dependencies.

## 3. `onlyIf`: Execution Condition Evaluated When the Task's Turn Arrives

### 3.1. Basic Syntax

**`onlyIf`** is an API on a task that accepts a predicate. When the predicate returns **`true`**, the task is allowed to proceed; when it returns **`false`**, the task's actions do not run and the outcome may display **`SKIPPED`**.

~~~groovy
tasks.register('conditionalReport') {
    onlyIf { false }
    doLast {
        println 'REPORT'
    }
}
~~~

Run:

~~~bash
./gradlew conditionalReport
~~~

Expect to see a status line similar to:

~~~text
> Task :conditionalReport SKIPPED
~~~

**`REPORT`** does not appear because the action was not executed. The build can still finish successfully because this is an intentional skip decision, not a task failure.

The predicate is checked by Gradle **right before the task needs to execute**, not immediately upon registration in the configuration phase. Therefore it fits the decision "should this task actually do its work in the current run?".

### 3.2. Providing a Reason to `onlyIf`

In modern Gradle, you can pass a descriptive reason string:

~~~groovy
tasks.register('report') {
    onlyIf('Only generate report when demo.report=true') {
        true
    }
    doLast {
        println 'REPORT GENERATED'
    }
}
~~~

Here the predicate is always true, merely illustrating the API signature. A realistic conditional example:

~~~groovy
def reportFlag = providers.gradleProperty('demo.report').map { raw ->
    if (raw != 'true' && raw != 'false') {
        throw new GradleException('demo.report only accepts true or false')
    }
    raw == 'true'
}.orElse(false)

tasks.register('report') {
    onlyIf('demo.report must equal true') {
        reportFlag.get()
    }
    doLast {
        println 'REPORT GENERATED'
    }
}
~~~

Without **`-Pdemo.report=true`**, the action does not run. With **`-Pdemo.report=true`**, the action runs. **`reportFlag`** is a **`Provider<Boolean>`**, declared at configuration and read when the predicate is evaluated.

In the logs, run:

~~~bash
./gradlew report --info
~~~

When the predicate is false, Gradle can print the reason matching the **`onlyIf`** description string, helping distinguish an intentional skip from other input issues.

### 3.3. Multiple `onlyIf` Calls Combine with AND

A task can be configured with multiple predicates across separate **`onlyIf`** calls:

~~~groovy
tasks.register('protectedTask') {
    onlyIf { true }
    onlyIf { false }
    doLast { println 'NEVER' }
}
~~~

Gradle allows the task to run only if **all predicates are satisfied**. A single predicate returning false causes the task to be skipped. This rule is useful when multiple plugins/conventions attach conditions, yet it can also make debugging harder if you look only at the nearest condition.

If a task is unexpectedly **`SKIPPED`**, inspect every place that configures **`onlyIf`**, not just the block in the current **`build.gradle`**. A plugin or convention plugin may have attached an extra condition.

### 3.4. Conditions Should Be Small, Clear, and Side-Effect-Free

A predicate should express a boolean decision, such as "report flag is enabled" or "environment supports this tool". Avoid putting file deletions, network calls, artifact publishing, or mutations to other tasks inside a predicate. A predicate with side effects can break reruns or configuration cache compatibility.

For conditions read from Gradle properties, parse **`String`** values explicitly. For example, **`-Pdemo.report=false`** produces the string **`'false'`**, which is a non-empty string and evaluated as truthy in Groovy truthiness checks; do not write:

~~~groovy
onlyIf {
    providers.gradleProperty('demo.report').get() // String 'false' is still truthy
}
~~~

Convert to a proper boolean such as **`raw == 'true'`** or validate both choices as shown above.

**If a condition must be resolved before constructing the task graph**, using **`onlyIf`** alone is insufficient. In that case, explicitly design lifecycle tasks/graph wiring or conditional task creation at configuration time while keeping configuration cache and task selection under control.

## 4. `enabled`: Turning an Entire Task On or Off

Every `Task` has an **`enabled`** property, defaulting to true. Setting **`enabled = false`** tells Gradle not to run the task's actions; the task is recorded as **`SKIPPED`** when selected.

~~~groovy
tasks.register('disabledReport') {
    enabled = false
    doLast {
        println 'THIS MUST NOT APPEAR'
    }
}
~~~

Running **`./gradlew disabledReport`**:

~~~text
> Task :disabledReport SKIPPED
~~~

Differences compared to **`onlyIf`**:

| Aspect | **`onlyIf { predicate }`** | **`enabled = false`** |
| --- | --- | --- |
| Purpose | Conditional execution via a predicate | Disabling a task |
| Decision style | Boolean evaluated when the task's turn arrives | Status property on `Task`, usually set during configuration |
| Reason description | Has **`onlyIf('reason') { ... }`** overload, observable via **`--info`** | No built-in predicate reason; document at the assignment site |
| Outcome when selected | **`SKIPPED`** if predicate is false | **`SKIPPED`** when disabled |
| Impact on dependencies | Does not automatically strip all task dependencies from the graph | Also not a way to prune the entire graph |
| Best suited for | Optional jobs with explicit runtime/policy conditions | Disabling a task not used in a specific build |

In practice, use **`onlyIf`** for a valid task that only executes in certain environments; use **`enabled = false`** when turning off a plugin-provided task outright, for instance because a module has no need for that task. Before disabling a default task from Java/QA/publishing plugins, check whether other tasks depend on its outputs.

Example configuring a plugin-created task:

~~~groovy
plugins {
    id 'java'
}

tasks.named('jar', Jar) {
    enabled = false
}
~~~

This is an **intentional illustration**: disabling **`jar`** can break workflows depending on the module's artifact. Do not apply it indiscriminately in a project that needs to publish a JAR. Treat **`enabled`** as a policy to disable a specific task, not an unconditional build-speedup trick.

## 5. `SKIPPED` Differs from Other Non-Executing Outcomes

When reading Gradle output, distinguish these statuses:

| Status | General Meaning | Investigation Direction |
| --- | --- | --- |
| **`EXECUTED`** or no label | Task ran its actions normally | Inspect stdout, outputs, reports |
| **`SKIPPED`** | Task was included in the graph yet actions did not run due to condition/disabled/other skip mechanism | Check **`onlyIf`**, **`enabled`**, **`--info`** |
| **`UP-TO-DATE`** | Gradle determined the task does not need to redo work because input/output state matches | Check input/output declarations, incremental build |
| **`FROM-CACHE`** | Eligible task output was reused from the build cache | Check build cache and input/output correctness |
| **`NO-SOURCE`** | Task takes source inputs to process yet found no matching sources | Check source sets, include/exclude, paths |
| **`FAILED`** | Task encountered an error, exception, or failed mandatory check | Read the first error, stacktrace, and report |
| **Absent from graph** | Task was not selected, not a required dependency/finalizer, or excluded from the graph | Check task path, task graph, **`-x`**, and lifecycle |

For example, when **`./gradlew build`** shows **`:compileJava NO-SOURCE`**, that does not mean an **`onlyIf`** predicate refused to run it. Seeing **`:test UP-TO-DATE`** is likewise not equivalent to the test task being disabled. For CI, **`SKIPPED`** and **`UP-TO-DATE`** have different quality meanings; inspect test/report evidence rather than looking only at **`BUILD SUCCESSFUL`**.

### 5.1. Why Is `-x test` Different from `onlyIf`?

The command:

~~~bash
./gradlew build -x test
~~~

actively **excludes the `test` task from the set of tasks to run** via the task-exclusion mechanism. The **`test`** task and dependencies needed solely by it may be omitted from the graph altogether. By contrast, a task with **`onlyIf { false }`** can still be scheduled along with its dependencies before being recorded as **`SKIPPED`**.

This explains why **`-x test`** can be faster in a different way, yet also riskier: it can cut out quality checks or outputs expected by other tasks. Gradle recommends designing proper lifecycle tasks rather than routinely using **`-x`** to bypass important checks.

### 5.2. `--rerun-tasks` Does Not Override a False Condition

~~~bash
./gradlew report --rerun-tasks
~~~

**`--rerun-tasks`** asks Gradle to re-execute eligible tasks by bypassing up-to-date checks; it **does not turn a false `onlyIf` predicate into true**. If a task remains `SKIPPED`, do not keep clearing caches or running `clean`; inspect its execution conditions.

## 6. Impact on Dependencies, Consumers, and the Graph

### 6.1. A Task's Dependencies Can Run Even When the Target Task Is Skipped

Example:

~~~groovy
def prepare = tasks.register('prepareData') {
    doLast { println 'PREPARE DATA' }
}

tasks.register('publishData') {
    dependsOn(prepare)
    onlyIf { false }
    doLast { println 'PUBLISH DATA' }
}
~~~

When invoking **`./gradlew -q publishData`**, the line printed by the actions is:

~~~text
PREPARE DATA
~~~

**`PUBLISH DATA`** is not printed. This is normal: Gradle built the graph containing **`prepareData`** because **`publishData`** depends on it, and only afterward evaluated the target task's skip condition.

### 6.2. A Consumer Task Can Fail If Its Producer Is Skipped

Suppose **`generateFile`** creates **`build/generated/config.json`**, and **`processFile`** depends on that file. If **`generateFile`** is skipped while the consumer still tries to read the file, possible behaviors include:

- The consumer fails reporting the file does not exist.
- The consumer accidentally reads a stale file left over from a previous run.
- The consumer uses an uncontrolled fallback, producing wrong results.

**Do not treat `SKIPPED` as proof an output was created.** If two tasks are only valid when the same feature is enabled, apply consistent conditions to both tasks or design the consumer with an optional input and check file state via proper APIs. Better yet, use **`RegularFileProperty`/`Provider`** to model producer-consumer relationships, declaring inputs/outputs and dependencies; do not read output files in the configuration phase.

If a producer task does not do its work, you must decide **whether the consumer should run**. Gradle cannot infer all application business rules from **`onlyIf false`**.

### 6.3. `mustRunAfter` Is Not `dependsOn`

~~~groovy
def first = tasks.register('first') {
    doLast { println 'FIRST' }
}

tasks.register('second') {
    mustRunAfter(first)
    doLast { println 'SECOND' }
}
~~~

Running **`./gradlew -q second`** only prints **`SECOND`**; **`first`** is not added to the graph by **`mustRunAfter`**. When both are selected, Gradle respects the order **`FIRST`** before **`SECOND`**.

In cleanup or mandatory-data scenarios, use **`dependsOn`** or **`finalizedBy`** when the other task truly must participate; do not use **`mustRunAfter`** as a substitute for a dependency.

## 7. `StopActionException` and `StopExecutionException`: Skipping Once a Task Has Started

Gradle provides two special exceptions for task action sequences:

- **`StopActionException`**: stops the current action and proceeds to the next action of the **same task**.
- **`StopExecutionException`**: stops the current action, skips remaining actions of the **current task**, and continues with other tasks in the graph.

These are specialized control-flow mechanisms, **different from `GradleException` or a regular Java error**. Use **`onlyIf`** whenever the condition can be expressed before execution; only use these exceptions when a decision must be made mid-action, or when interrupting built-in actions of a plugin task.

### 7.1. `StopActionException`

Groovy DSL illustration:

~~~groovy
tasks.register('partialAction') {
    doFirst {
        println 'ACTION 1'
        throw new StopActionException()
    }
    doLast {
        println 'ACTION 2'
    }
}
~~~

Run **`./gradlew -q partialAction`**. Lines printed by the example:

~~~text
ACTION 1
ACTION 2
~~~

The exception stopped the rest of the first action, yet the second action still ran. If the first action had statements after the `throw`, those statements would not execute.

### 7.2. `StopExecutionException`

~~~groovy
tasks.register('stopCurrentTask') {
    doFirst {
        println 'CHECK'
        throw new StopExecutionException()
    }
    doLast {
        println 'NOT EXECUTED'
    }
}

tasks.register('nextTask') {
    dependsOn('stopCurrentTask')
    doLast {
        println 'NEXT TASK'
    }
}
~~~

Run **`./gradlew -q nextTask`**. Lines printed by the two tasks:

~~~text
CHECK
NEXT TASK
~~~

**`NOT EXECUTED`** does not appear because the remaining actions of **`stopCurrentTask`** are skipped. The build can continue without treating this special exception itself as a build failure.

Note: **`StopExecutionException` does not roll back work already performed** before the throw. If the action already created files or modified external state, those changes are not automatically undone. For simple conditions, placing **`onlyIf`** before actions avoids half-finished work.

## 8. Real Task Failures: Errors, Exit Status, and `--continue`

### 8.1. Regular Exceptions Mark a Task `FAILED`

~~~groovy
tasks.register('failingDemo') {
    doLast {
        println 'START FAILING TASK'
        throw new GradleException('Intentional demo error')
    }
}
~~~

When invoking **`./gradlew failingDemo`**, the task fails and Gradle reports **`BUILD FAILED`** with a non-zero exit code. This is the right result: we threw a normal **`GradleException`**, not a skip control-flow exception.

In the Java plugin, compilation errors, test failures, or artifact-processing errors can also fail tasks. Do not turn **`FAILED`** into **`SKIPPED`** just to make a pipeline green; read the root cause.

### 8.2. `--continue` Runs Additional Independent Tasks, Yet the Build Still Fails (`FAILED`)

When encountering a failing task, the default behavior is stopping downstream work along affected execution paths. The option:

~~~bash
./gradlew failingDemo unrelatedDemo --continue
~~~

allows Gradle to proceed with tasks whose **mandatory dependencies have all completed successfully**. Tasks with a failed dependency are **not allowed to run** merely because **`--continue`** is passed. In the end, Gradle still aggregates errors and returns build status **`FAILED`** if any error remains unresolved.

**`--continue`** is useful in CI for collecting multiple independent failures in a single pass, such as testing multiple modules. It is not "ignore errors" or a switch forcing all tasks to run regardless of valid data.

### 8.3. `finalizedBy` to Run Cleanup When the Main Task Fails

Example using a finalizer task:

~~~groovy
def cleanup = tasks.register('cleanupDemo') {
    doLast {
        println 'CLEANUP'
    }
}

tasks.register('failingDemo') {
    finalizedBy(cleanup)
    doLast {
        println 'FAIL START'
        throw new GradleException('FAIL_DEMO')
    }
}
~~~

Run **`./gradlew failingDemo`**: the main task prints **`FAIL START`** then fails; the finalizer runs and prints **`CLEANUP`**, yet the final build status remains **`FAILED`**. Gradle also runs the finalizer if the task finishes in **`UP-TO-DATE`** state according to finalizer rules.

Use a finalizer when you need to **shut down test servers, release resources, or clean environments** even if integration tests fail. Do not use a finalizer to delete failure evidence (logs/reports) that CI still needs.

### 8.4. Tasks Must Not Arbitrarily Swallow Errors

An anti-pattern:

~~~groovy
tasks.register('deploy') {
    doLast {
        try {
            throw new GradleException('deploy failed')
        } catch (Exception ignored) {
            println 'DEPLOY OK'
        }
    }
}
~~~

This snippet is intentionally wrong in business logic: it swallows the error and prints **`DEPLOY OK`**, causing CI to think deployment succeeded even though it failed. When an error should fail the build, let the exception propagate or throw a **`GradleException`** with clear context. Only catch an error when there is a **proper, demonstrable recovery path**.

For production environments, separate **`build`**, **`test`**, **`publish`**, and **`deploy`** states. Do not use **`onlyIf`** or **`enabled=false`** as a way to make a failed release "disappear".

## 9. Handling Test Failures: `ignoreFailures`, `failFast`, and Quality Gates

Tasks of type **`Test`** in Gradle have dedicated properties:

- **`ignoreFailures`** (default false in the Java plugin): when true, tests can fail without the task blocking the entire build; test reports still need to be inspected.
- **`failFast`**: stops test execution early after encountering a test failure, useful when saving time matters.
- **`onlyIf`** on the `Test` task: can conditionally skip **the entire test execution**.
- **`enabled = false`** on the `Test` task: disables the configured test task.
- **`--continue`**: keeps test failures as failures while continuing other eligible independent tasks.

**Illustrative snippet**, only for projects that already apply the Java plugin:

~~~groovy
plugins {
    id 'java'
}

tasks.named('test', Test) {
    ignoreFailures = false
    failFast = false
}
~~~

For JUnit 5, appropriate test dependencies and **`useJUnitPlatform()`** are also needed. Do not set **`ignoreFailures = true`** in CI config merely to publish reports after test failures: you can usually use **`--continue`**, **`finalizedBy`**, or CI's artifact-archiving rules while keeping the quality gate outcome as failed.

### 9.1. Practical CI Scenario

Suppose two modules **`:core:test`** and **`:api:test`** are independent. Run:

~~~bash
./gradlew :core:test :api:test --continue
~~~

If **`:core:test`** fails while **`:api:test`** does not depend on that failing task, Gradle can proceed with testing **`:api`** and ultimately still report **`BUILD FAILED`**. For a release, this result must block publishing if tests are a mandatory quality gate.

Conversely, if **`ignoreFailures = true`** is used on the `Test` task, the pipeline might complete as successful even though reports record failed tests. Only use this option in explicitly designed scenarios for collecting or observing non-blocking tests, and surface the risk of that outcome clearly.

## 10. Standalone Java 17 Hands-On Lab: Skip, Enable, Error, Cleanup

The following example can be recreated with the listed files. It uses **Gradle Groovy DSL** with the **`application`** plugin and a pure Java program, adding tasks to test conditions and failures. Failure tasks are intentionally kept separate so they do not break default build commands.

### 10.1. Directory Structure

~~~text
task-conditions-lab/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
└── src/main/java/demo/TaskConditionsApp.java
~~~

Wrapper files can be generated once using **`gradle wrapper`** if a compatible Gradle is installed on the machine, then committed and invoked via **`./gradlew`** or **`.\gradlew.bat`**. You need a JDK compatible with the chosen Gradle version and a Java 17 toolchain available or configured for provisioning.

**`settings.gradle`**:

~~~groovy
rootProject.name = 'task-conditions-lab'
~~~

**`build.gradle`**:

~~~groovy
plugins {
    id 'application'
}

group = 'com.example.learning'
version = '1.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'demo.TaskConditionsApp'
}

def reportFlag = providers.gradleProperty('demo.report').map { raw ->
    if (raw != 'true' && raw != 'false') {
        throw new GradleException('demo.report only accepts true or false')
    }
    raw == 'true'
}.orElse(false)

def prepare = tasks.register('prepareReport') {
    group = 'demo'
    doLast {
        println 'PREPARE'
    }
}

tasks.register('generateReport') {
    group = 'demo'
    dependsOn(prepare)
    onlyIf('demo.report must equal true') {
        reportFlag.get()
    }
    doLast {
        println 'GENERATE'
    }
}

tasks.register('disabledDemo') {
    group = 'demo'
    enabled = false
    doLast {
        println 'SHOULD NOT PRINT'
    }
}

tasks.register('partialAction') {
    group = 'demo'
    doFirst {
        println 'FIRST ACTION'
        throw new StopActionException()
    }
    doLast {
        println 'SECOND ACTION'
    }
}

tasks.register('stoppedTask') {
    group = 'demo'
    doFirst {
        println 'BEFORE STOP'
        throw new StopExecutionException()
    }
    doLast {
        println 'AFTER STOP'
    }
}

tasks.register('afterStoppedTask') {
    group = 'demo'
    dependsOn('stoppedTask')
    doLast {
        println 'NEXT'
    }
}

def cleanup = tasks.register('cleanupDemo') {
    group = 'demo'
    doLast {
        println 'CLEANUP'
    }
}

tasks.register('failingDemo') {
    group = 'demo'
    finalizedBy(cleanup)
    doLast {
        println 'FAIL START'
        throw new GradleException('DEMO_FAIL')
    }
}

tasks.register('unrelatedDemo') {
    group = 'demo'
    doLast {
        println 'UNRELATED'
    }
}
~~~

**`src/main/java/demo/TaskConditionsApp.java`**:

~~~java
package demo;

public final class TaskConditionsApp {
    private TaskConditionsApp() {
    }

    public static void main(String[] args) {
        System.out.println("Java 17: task demo OK");
    }
}
~~~

Design notes:

1. **`application`** creates the Java **`run`** task and sets the main class.
2. **`reportFlag`** is a `Provider` with strict boolean parsing: only **`true`** or **`false`**, defaulting to false.
3. **`generateReport`** has **`dependsOn(prepare)`**, so **`prepareReport`** runs even when **`generateReport`** is `SKIPPED`.
4. **`disabledDemo`** is always disabled.
5. **`partialAction`** lets the second action run after **`StopActionException`**.
6. **`stoppedTask`** halts the rest of itself via **`StopExecutionException`**, yet **`afterStoppedTask`** can still run.
7. **`failingDemo`** always throws a normal error; **`cleanupDemo`** is attached via **`finalizedBy`**.
8. **`unrelatedDemo`** does not depend on the failing task, so it can run when using **`--continue`**.

### 10.2. Running the Successful Cases

**Linux/macOS:**

~~~bash
./gradlew -q run
./gradlew generateReport
./gradlew -q generateReport -Pdemo.report=true
./gradlew disabledDemo
./gradlew -q partialAction
./gradlew -q afterStoppedTask
~~~

**Windows PowerShell:**

~~~powershell
.\gradlew.bat -q run
.\gradlew.bat generateReport
.\gradlew.bat -q generateReport -Pdemo.report=true
.\gradlew.bat disabledDemo
.\gradlew.bat -q partialAction
.\gradlew.bat -q afterStoppedTask
~~~

Expected results **only for lines actively printed by the code/tasks**, excluding Gradle logs:

| Command | Stdout Lines Printed by the Example | Observation |
| --- | --- | --- |
| **`run`** | **`Java 17: task demo OK`** | Java main class runs properly |
| **`generateReport`** without flag | **`PREPARE`** | **`generateReport SKIPPED`**, dependency still ran |
| **`generateReport -Pdemo.report=true`** | **`PREPARE`**, then **`GENERATE`** | Predicate true, action runs |
| **`disabledDemo`** | No lines from action | Task reports **`SKIPPED`** in normal log |
| **`partialAction`** | **`FIRST ACTION`**, then **`SECOND ACTION`** | `StopActionException` only stops current action |
| **`afterStoppedTask`** | **`BEFORE STOP`**, then **`NEXT`** | `StopExecutionException` skips remaining actions of `stoppedTask` |

Without the report flag, run:

~~~bash
./gradlew generateReport --info
~~~

Read the log lines related to **`onlyIf`**. If you pass an invalid value:

~~~bash
./gradlew generateReport -Pdemo.report=maybe
~~~

The `Provider` throws a `GradleException` with the message **`demo.report only accepts true or false`** when the condition is read. This is an invalid parameter configuration error and should not be turned into a silent skip.

### 10.3. Trying Failing Tasks and Cleanup

**Linux/macOS:**

~~~bash
./gradlew failingDemo
./gradlew failingDemo unrelatedDemo --continue
~~~

**Windows PowerShell:**

~~~powershell
.\gradlew.bat failingDemo
.\gradlew.bat failingDemo unrelatedDemo --continue
~~~

Both commands are **designed to fail** and report **`BUILD FAILED`**. On the first one, lines printed by the example include **`FAIL START`** and **`CLEANUP`**. On the second, **`--continue`** allows the independent task **`unrelatedDemo`** to run, so **`UNRELATED`** also appears. Absolute log ordering can vary by task scheduling, yet the finalizer must run after the main task.

In CI shell scripts, non-zero exit codes from these commands are expected while learning; **do not invoke `failingDemo`** in production build lifecycles. The failing task was separated on purpose.

### 10.4. Verifying Java Independently with `javac`/`java`

The Java code has no dependency on the Gradle API, so it can be verified standalone:

**Linux/macOS:**

~~~bash
mkdir -p out
javac --release 17 -d out src/main/java/demo/TaskConditionsApp.java
java -cp out demo.TaskConditionsApp
~~~

**Windows PowerShell:**

~~~powershell
New-Item -ItemType Directory -Force out
javac --release 17 -d out src\main\java\demo\TaskConditionsApp.java
java -cp out demo.TaskConditionsApp
~~~

Exact stdout line from the Java program:

~~~text
Java 17: task demo OK
~~~

Compiling with **`javac`** verifies the Java source; running the **`gradlew`** commands verifies how Gradle handles the task graph, predicates, `SKIPPED` status, and failures.

## 11. Scenarios That Easily Cause False-Green CI Builds

### 11.1. Disabling the `test` Task While Still Running `build`

~~~groovy
tasks.named('test', Test) {
    enabled = false
}
~~~

When `test` is disabled, the tests in that task **do not run**. If other steps succeed, the build can display **`BUILD SUCCESSFUL`**, yet that does not prove tests passed. Expose such conditions explicitly in the pipeline rather than equating build success with quality when tests did not execute.

### 11.2. Skipping Because a File Already Exists

A condition like:

~~~groovy
onlyIf {
    file('build/output.txt').exists()
}
~~~

can create inverted logic: the output file does not exist yet, so the task meant to generate it gets skipped. Furthermore, accessing **`Project.file`** inside a task execution-time predicate may be incompatible with configuration cache. If a task produces output, declare **`inputs`/`outputs`** so Gradle uses up-to-date checks. If you want optional input-file checks, obtain paths via an appropriate provider, define an explicit policy for missing inputs, and consider configuration cache implications.

### 11.3. Skipping When Dependencies Fail to Download

A skipped task will not fix **`Could not resolve dependencies`** errors occurring during configuration or another task. If the error happens **before Gradle evaluates `onlyIf`**, the predicate has no chance to bypass the failure. Fix repositories, proxies, plugin/dependency versions, or isolate configurations needed only when a task is actually used.

### 11.4. Using `--continue` to Mask Failures

**`--continue`** helps gather errors across multiple branches; it does not erase failures. If a pipeline ignores the final exit code, that is a bug in the shell/pipeline or exception handling, not a Gradle guarantee. CI must preserve exit codes and report failed tasks.

### 11.5. Catching Exceptions Silently Inside `doLast`

~~~groovy
tasks.register('badCheck') {
    doLast {
        try {
            throw new IllegalStateException('Failed')
        } catch (Exception ignored) {
            println 'CHECK PASSED'
        }
    }
}
~~~

This is an **anti-pattern illustration** and must never enter a quality gate: an error occurred, yet the task printed a success message. If an error is recoverable, implement genuine recovery, retain evidence, and only report success when business postconditions still hold.

## 12. Diagnostic Workflow for Skipped or Failing Tasks

### 12.1. When a Task Shows `SKIPPED`

1. Re-run the same task with **`--info`** to find the skip reason logged by Gradle.
2. Check **`enabled`** at task declaration, convention plugins, and external plugins.
3. Search for all **`onlyIf`** conditions, including predicates added by other plugins.
4. Verify values from **`-P`**, **`gradle.properties`**, and environment variables are parsed into the right type; the string **`'false'`** is not boolean false.
5. Inspect the task graph to distinguish a task present yet `SKIPPED` from a task never selected.
6. Compare **`UP-TO-DATE`**, **`FROM-CACHE`**, and **`NO-SOURCE`**; do not assume every task with no new output was `SKIPPED`.
7. If dependencies still ran, check whether **`dependsOn`** or **`finalizedBy`** actively included them.

Useful commands:

~~~bash
./gradlew generateReport --info
./gradlew generateReport -Pdemo.report=true --info
./gradlew help --stacktrace
./gradlew tasks --all
~~~

Choose tasks matching your project; **`generateReport`** belongs to the lab example and does not automatically exist in every build.

### 12.2. When a Task Shows `FAILED`

1. Identify the **`Execution failed for task ':...'`** message and the root error from the stacktrace.
2. If the error comes from **`GradleException`**, **Java compilation**, **`Test`**, or process exit, fix the cause in the corresponding layer.
3. Use **`--stacktrace`** when you need detailed error origins, and **`--info`** for task behavior and skip reasons; be cautious with **`--debug`** since logs may contain sensitive environment data.
4. Check whether the failing task has **`finalizedBy`** to ensure resources are cleaned up without destroying logs or reports.
5. If you need to discover additional independent errors in one CI run, use **`--continue`**, while keeping the build status `FAILED`.
6. Evaluate quality: should publish/deploy steps proceed? For mandatory quality gates, the answer is normally **no**.

### 12.3. Quick Diagnostic Table

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| **`Task :x SKIPPED`** | **`onlyIf`** false, **`enabled=false`**, or skip mechanism | **`--info`**, check predicate/flag |
| **`Task :x UP-TO-DATE`** | Inputs/outputs unchanged | Check input/output declarations before touching `onlyIf` |
| **`Task :x FROM-CACHE`** | Output restored from cache | Verify build cache and task inputs |
| **`Task :x NO-SOURCE`** | No matching sources/inputs | Inspect source sets, paths, include/exclude |
| Task absent from logs | Not in graph or excluded via **`-x`** | Check task path, graph, dependencies |
| Target task skipped yet dependencies still ran | **`dependsOn`** builds the graph before skipping | Redesign graph/gate if you want to skip the whole branch |
| Consumer reads stale file when producer skips | Output not regenerated, invalid state | Fix input/output and conditional logic |
| Running **`-Pflag=false`** yet task still runs | Relied on String truthiness | Parse real boolean |
| **`--continue`** yet dependent task did not run | Dependency **`FAILED`** | Expected; only eligible independent tasks run |
| Build green yet tests never ran | **`enabled=false`**, **`onlyIf`** false, **`-x test`**, or `ignoreFailures` | Fix quality gate; record skip reasons explicitly |
| Exception in **`doLast`** causes `BUILD FAILED` | Real task action failure | Read stacktrace, fix root cause, do not catch silently |
| Cleanup did not run when task failed | Not wired as a finalizer, or task never scheduled | Use **`finalizedBy`** for resources needing cleanup |
| Predicate throws exception | Invalid input or buggy predicate logic | Validate and report clear errors; do not treat exceptions as skips |

## 13. Reinforcement Exercises

**Exercise 1 — Observing Skip:** With the lab in section 10, run **`generateReport`** without flags and with **`-Pdemo.report=true`**. Note which task prints **`PREPARE`**, which prints **`GENERATE`**, and why the dependency still runs when the target task is `SKIPPED`.

**Exercise 2 — Extending `onlyIf`:** Add a second predicate, e.g., **`onlyIf { false }`**, to **`generateReport`** and run with flag **`true`**. State the combination rule for multiple predicates.

**Exercise 3 — `enabled`:** Change **`disabledDemo`** to **`enabled = true`**, re-run, and compare with its previous state. Then switch it back to disabled and explain when to use this instead of `onlyIf`.

**Exercise 4 — Special Exceptions:** Run **`partialAction`** and **`afterStoppedTask`**. Why does **`SECOND ACTION`** print while **`AFTER STOP`** does not?

**Exercise 5 — Independent Failures:** Run **`failingDemo unrelatedDemo --continue`**. Record **`FAIL START`**, **`CLEANUP`**, **`UNRELATED`**, and the final build status. Try adding a task that depends on **`failingDemo`** to see why it does not run.

**Exercise 6 — CI Quality:** A pipeline uses **`build -x test`** and then publishes a release. Explain the risks and propose how to manage quality gates/test reports so that **test passed**, **test skipped**, and **test failed** can be clearly distinguished.

**Self-Check Questions:**

1. When is **`onlyIf`** evaluated?
2. How does **`enabled = false`** differ in intended use from **`onlyIf false`**?
3. How does **`SKIPPED`** differ from **`UP-TO-DATE`** and **`NO-SOURCE`**?
4. When a task is skipped, are all of its task dependencies automatically skipped?
5. Why is **`-x test`** not equivalent to **`onlyIf false`**?
6. How does **`StopActionException`** differ from **`StopExecutionException`**?
7. How does **`GradleException`** typically affect a task and the build?
8. Does **`--continue`** make a build succeed when a task fails?
9. When is **`finalizedBy`** used, and does it erase the original failure?
10. What release risk does **`ignoreFailures = true`** on `Test` introduce?

**Suggested Answers:** (1) when the task's turn arrives during execution; (2) runtime condition vs. disabling a task; (3) different reasons for not executing; (4) no; (5) `-x` removes the task from the graph; (6) stops current action vs. stops remaining actions of the task; (7) task `FAILED`, build usually `FAILED`; (8) no, only continues independent tasks and still reports failure; (9) cleanup even on task failure, does not turn error into success; (10) tests can fail while the pipeline still reports green unless an extra quality gate exists.

## 14. Checklist for Applying in Real Projects

Before adding skip conditions or failure handling to a task, confirm:

- **Business condition** is stated clearly: which tasks run, which are skipped, and exact rationale.
- **Right mechanism:** choose **`onlyIf`** when a task is valid yet conditional; choose **`enabled`** when explicitly disabling a task; avoid using either arbitrarily.
- **Timing:** predicates have no side effects, do not demand non-existent data, and do not introduce unsafe `Project`-state dependencies for configuration cache.
- **Task graph:** check dependencies, producer/consumer wiring, finalizers, and task order; skipping one task does not resolve the whole graph.
- **Outcomes:** distinguish **`SKIPPED`**, **`UP-TO-DATE`**, **`FROM-CACHE`**, **`NO-SOURCE`**, and **`FAILED`** using actual logs.
- **Failure handling:** never swallow build/test/deploy errors; use **`--continue`** to gather independent failures and **`finalizedBy`** for cleanup when needed.
- **Testing:** exercise both true/false branches, invalid input values, real errors, and cleanup; keep reports as evidence.
- **CI:** quality gates report clear statuses; a skipped test task must be an explicit, visible decision, never silently treated as PASS.

## 15. Official Gradle Documentation

- [Controlling Task Execution](https://docs.gradle.org/current/userguide/controlling_task_execution.html)
- [Task API — `onlyIf`, `enabled`, `finalizedBy`, `StopActionException`, `StopExecutionException`](https://docs.gradle.org/current/javadoc/org/gradle/api/Task.html)
- [Understanding Tasks — Task Outcomes](https://docs.gradle.org/current/userguide/more_about_tasks.html)
- [Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html)
- [Gradle Command-Line Interface — `--continue`, `-x`, `--rerun-tasks`](https://docs.gradle.org/current/userguide/command_line_interface.html)
- [Testing in Java & JVM Projects — `ignoreFailures`, `failFast`, task skipping](https://docs.gradle.org/current/userguide/java_testing.html)
- [Avoiding Unnecessary Task Configuration](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html)
- [Properties and Providers](https://docs.gradle.org/current/userguide/properties_providers.html)

**Conclusion:** **`onlyIf`** and **`enabled`** control execution of a task's actions, not a replacement for task graph design. **`SKIPPED`** is a decision not to perform work; **`FAILED`** signals work did not complete as required. **`--continue`** keeps additional independent tasks running, while **`finalizedBy`** helps ensure cleanup work runs after failures. When used alongside clear input/output relationships and strict quality gates, Gradle builds remain both environment-flexible and trustworthy in their pass/fail signals.
