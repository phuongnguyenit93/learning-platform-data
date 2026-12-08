# Reading Execution Plans and Explaining Why a Task Was Selected

When running a Gradle command such as **./gradlew build**, Gradle does not execute every task in the project. First, it determines the tasks needed to satisfy the request, expands dependency relationships, applies ordering constraints, and builds a **task graph**. Gradle then executes the tasks in the graph in a valid order.

Reading an execution plan helps answer three important questions: which tasks will run, why a task was included in the plan, and why a task appears in the log without executing its actions. This is a valuable skill when builds are unusually slow, a task does not run as expected, or a change in one module triggers work in another module.

## 1. What Is a Task Graph?

In Gradle, a **task** is a unit of work that can be executed during a build. For example, a Java project may have tasks to compile source code, copy resources, run tests, create a JAR, and check code quality.

A task graph is a directed graph describing the tasks selected for a single build run and the required relationships between them. Each node is a task. Dependency relationships indicate which task must finish before which task.

Part of the graph can be visualized as follows:

~~~text
build
├── check
│   └── test
│       └── testClasses
│           ├── compileTestJava
│           └── processTestResources
└── assemble
    └── jar
        └── classes
            ├── compileJava
            └── processResources
~~~

The diagram illustrates common relationships when using the Java plugin. This is a condensed representation for explanation: the **build** task depends on the lifecycle tasks **check** and **assemble**; **check** leads to testing; **assemble** leads to creating a JAR; those tasks in turn need compilation or resource processing work.

In a dependency relationship, the upper task needs the lower tasks to complete first. Thus, when **build** is requested, Gradle brings the required dependencies into the graph. A task can appear in the graph even if the user did not type that task's name directly on the command line.

A task graph is typically a Directed Acyclic Graph (DAG). One task can be a dependency of multiple other tasks, yet within the same build run, Gradle does not need to execute that task repeatedly just because multiple branches depend on it.

## 2. Where Does Gradle Select Tasks From?

The starting point of the graph is the tasks requested in the Gradle command. For example:

~~~bash
./gradlew test
~~~

This command requests the **test** task. Gradle continues finding the tasks that **test** depends on, and then the dependencies of those tasks, until the graph contains all required work.

If multiple tasks are requested:

~~~bash
./gradlew clean build
~~~

both **clean** and **build** are requested root tasks. Gradle combines their dependency branches into a single graph. If multiple branches need the same task, that task has only one node in the graph for that build run.

Besides directly requested tasks, the graph can include tasks added by:

- **dependsOn** relationships declared in build scripts or plugins.
- Lifecycle tasks provided by plugins, such as **build**, **check**, **assemble**.
- **finalizedBy** relationships, used to specify a task that needs to run after another task as a completion step.
- Dependencies derived from project configuration, such as a module's task depending on outputs from another module.

Therefore, to explain why a task was selected, trace backward from that task to the root task of the command, then identify the dependency chain or rule that brought it into the graph.

## 3. Distinguishing Dependency Relationships from Ordering Relationships

This is the most important point when reading a graph. Gradle has mechanisms related to task order, yet they do not share the same meaning.

### dependsOn: dependency and pulling tasks into the graph

When declaring:

~~~kotlin
tasks.register("report") {
    dependsOn("test")
}
~~~

the **report** task depends on **test**. When running **report**, Gradle also selects **test** and **test**'s dependencies. The depended-on task must execute before the task depending on it.

This is the direct relationship explaining why a task is selected even though its name does not appear in the command invocation.

### mustRunAfter: ordering constraint between already-selected tasks

~~~kotlin
tasks.named("report") {
    mustRunAfter("test")
}
~~~

This rule requires **report** to run after **test** if both tasks are already in the graph. **mustRunAfter** itself does not cause **test** to be selected when only **report** is run.

If you run:

~~~bash
./gradlew report
~~~

only **report** and its dependencies are selected. If **test** is not selected via another path, the ordering constraint does not automatically add **test** to the graph.

### shouldRunAfter: ordering hint

~~~kotlin
tasks.named("report") {
    shouldRunAfter("test")
}
~~~

**shouldRunAfter** also affects order only when both tasks are already selected. It is a soft ordering hint; Gradle may ignore it if applying it creates a conflict or cycle with other constraints.

### finalizedBy: adding a finalizer task

~~~kotlin
tasks.named("test") {
    finalizedBy("testReport")
}
~~~

When **test** is selected, the **testReport** task is placed in the plan as a finalizer task. This mechanism is commonly used to generate reports, clean up, or perform work that must run after the main task.

You can remember the differences as follows:

| Mechanism | Automatically brings related task into graph? | Role |
|---|---|---|
| **dependsOn** | Yes | Declares a dependency that must execute |
| **mustRunAfter** | No | Enforces order if both tasks are already selected |
| **shouldRunAfter** | No | Suggests order if both tasks are already selected |
| **finalizedBy** | Yes, when the finalized task is selected | Places a completion task into the plan |

When investigating an unexpectedly appearing task, first look for **dependsOn** or **finalizedBy**. Seeing only **mustRunAfter** or **shouldRunAfter** in a build script is not enough to conclude the task was selected by that rule.

## 4. Example: Why Does Running `build` Select Many Tasks?

When using the Java plugin, Gradle provides lifecycle tasks to group common work:

- **classes** aggregates main source compilation and main resource processing work.
- **test** executes tests and needs compiled test classes.
- **check** aggregates verification tasks, typically including **test**.
- **jar** creates a JAR from the outputs of the main source set.
- **assemble** aggregates build artifact creation tasks, typically including **jar**.
- **build** is the high-level lifecycle task combining **check** and **assemble**.

Thus, when running:

~~~bash
./gradlew build
~~~

Gradle selects the tasks needed for the verification branch and the artifact creation branch. Part of the plan can be illustrated as follows:

~~~text
build
├── check
│   └── test
│       └── testClasses
│           ├── compileTestJava
│           └── processTestResources
└── assemble
    └── jar
        └── classes
            ├── compileJava
            └── processResources
~~~

If you only run:

~~~bash
./gradlew jar
~~~

the goal is to create the JAR. Gradle needs main output creation tasks like **classes**, but does not need to run the test branch just because the **test** task exists in the project.

Similarly, running:

~~~bash
./gradlew test
~~~

does not mean Gradle must run every task belonging to **assemble**. Tasks are selected based on the dependencies of the root task, not based on whether the task is defined in the project.

Specific names and dependencies can vary by plugin, source set configuration, and Gradle version. When explaining a real project, inspect that project's own graph and build scripts rather than relying solely on a general diagram.

## 5. Viewing the Plan with `--dry-run`

The direct way to see which tasks are in the plan is to run Gradle with the **--dry-run** option:

~~~bash
./gradlew build --dry-run
~~~

On Windows using the Gradle Wrapper:

~~~powershell
.\gradlew.bat build --dry-run
~~~

Gradle still performs the steps needed to configure the build and determine the task graph, without executing the actions of tasks in the plan. The output usually shows each task with the **SKIPPED** status because it is in dry-run mode.

Illustrative example output:

~~~text
> Task :compileJava SKIPPED
> Task :processResources SKIPPED
> Task :classes SKIPPED
> Task :compileTestJava SKIPPED
> Task :processTestResources SKIPPED
> Task :testClasses SKIPPED
> Task :test SKIPPED
> Task :check SKIPPED
> Task :jar SKIPPED
> Task :assemble SKIPPED
> Task :build SKIPPED

BUILD SUCCESSFUL
~~~

Actual task names and order depend on the project. The purpose of the example is to show which tasks are selected, not to claim every project has this exact list.

Read the output as follows:

1. A **> Task :...** line indicates that task is in the plan for this run.
2. The task path identifies the project and task name. For example, **:app:test** is the **test** task of the **app** project.
3. The **SKIPPED** suffix in dry-run mode indicates actions were not executed because the plan is being previewed.
4. If a task does not appear, that task is not part of the printed graph for the current command.

**Note:** **SKIPPED** in dry-run output does not mean the task would be skipped due to an **onlyIf** condition, nor does it indicate whether the task will be **UP-TO-DATE** or **FROM-CACHE** in a real run. Dry-run intentionally skips executing task actions, so you cannot use its output to conclude actual execution statuses.

You can combine it with plain console mode to make logs easier to read:

~~~bash
./gradlew build --dry-run --console=plain
~~~

For multi-module projects, try the full task path to inspect only the branch under investigation:

~~~bash
./gradlew :app:test --dry-run --console=plain
~~~

## 6. Using Logs to Understand Why a Task Was Selected or Skipped

Dry-run answers which tasks are in the graph. When deeper causes are needed, you can enable **--info** level logs:

~~~bash
./gradlew build --info --console=plain
~~~

This log level provides additional information about configuration, tasks, and execution decisions. Depending on the case, logs can indicate a task did not need to re-run because inputs and outputs did not change, or a condition caused the task to be skipped.

You can run just the task under investigation to reduce log volume:

~~~bash
./gradlew :app:test --info --console=plain
~~~

Some other helpful options:

| Command or option | Purpose |
|---|---|
| **./gradlew tasks --all** | Lists invocable tasks, including many tasks that do not appear in the default list |
| **./gradlew help --task test** | Displays help information about a task |
| **--dry-run** | Views tasks in the plan without running task actions |
| **--info** | Displays additional information to diagnose Gradle's decisions |
| **--console=plain** | Uses plain console output, convenient when reading or saving logs |

Do not confuse **./gradlew tasks --all** with the execution plan. That command lists tasks registered in the project; it does not mean all those tasks will run in the next build. To see which tasks are selected for a specific request, use **--dry-run** with the exact command you want to check.

The **--debug** level produces very detailed logs and is usually only needed when **--info** is insufficient. Debug logs can contain extensive internal build environment details; be careful when sharing logs from machines or pipelines that contain sensitive information.

## 7. Reading Task Statuses in a Real Run

After inspecting the graph, you can run the command normally to observe actual statuses:

~~~bash
./gradlew build --console=plain
~~~

Gradle can display various statuses. They help distinguish a task that was selected without needing to execute actions from a task not in the graph.

| Status | Meaning |
|---|---|
| No special suffix | The task ran its required actions and completed |
| **UP-TO-DATE** | Gradle determined the task's inputs and outputs have not changed in a way requiring re-execution |
| **FROM-CACHE** | Matching outputs were restored from the build cache |
| **SKIPPED** | The task was selected, yet actions were skipped, e.g. due to an unsatisfied execution condition |
| **NO-SOURCE** | The task was selected, yet there are no matching source files to process |
| **FAILED** | Task execution failed |

Example:

~~~text
> Task :compileJava UP-TO-DATE
> Task :processResources NO-SOURCE
> Task :test
> Task :jar
~~~

This can be interpreted as follows:

- **compileJava** was still a selected task, yet Gradle did not need to recompile because the results are still valid.
- **processResources** was selected, yet there were no matching resource sources to process.
- **test** executed.
- **jar** executed to produce the artifact.

This is an important distinction:

- **Not selected:** the task is not in the task graph of the current command.
- **Selected but actions did not run:** the task is in the graph, yet Gradle decided not to execute actions due to a specific status or condition.

An **UP-TO-DATE** task is not a forgotten or unselected task. It was evaluated in the graph and Gradle determined that the work did not need to be performed again.

## 8. Common Reasons a Selected Task Is Skipped

### Inputs and outputs have not changed

Gradle tracks a task's inputs and outputs. If a task has valid outputs and Gradle determines its inputs have not changed, the task can receive the **UP-TO-DATE** status.

For example, if Java source code did not change between two builds, the compilation task may not need to run again.

### Outputs restored from the build cache

If a task is eligible for the build cache and Gradle finds a matching output, the status can be **FROM-CACHE**. The task is still selected because the dependency graph requires it, yet Gradle uses saved results instead of re-running actions.

### No sources to process

A resource-processing or compilation task may be selected yet have no matching input files. Gradle can mark the task as **NO-SOURCE**.

### Unsatisfied `onlyIf` condition

A task can declare an execution condition via **onlyIf**:

~~~kotlin
tasks.register("publishReport") {
    onlyIf {
        providers.gradleProperty("publishReport").orNull == "true"
    }
    doLast {
        println("Publishing report")
    }
}
~~~

When the condition returns **false**, the task can still be in the graph, yet its actions are skipped. To run the task with this condition, you can invoke:

~~~bash
./gradlew publishReport -PpublishReport=true
~~~

### Disabled task

A task can be configured with **enabled = false**:

~~~kotlin
tasks.named("publishReport") {
    enabled = false
}
~~~

A disabled task will not execute actions. When reading logs, distinguish this case from a task not being selected in the first place.

## 9. Analyzing Why a Task Does Not Appear in the Plan

When expecting a task to run yet not seeing it in dry-run output, check causes in order:

1. **Was the task requested directly?** Verify the exact Gradle command, task name, and project path.
2. **Is there a dependency leading to that task?** Look for **dependsOn** declarations on the root task or intermediate tasks.
3. **Does the task belong to the right project?** In multi-module projects, **test** and **:app:test** may refer to different scopes. Use the full task path when needed.
4. **Are you confusing an ordering relationship with a dependency?** **mustRunAfter** and **shouldRunAfter** do not automatically put a task in the graph.
5. **Is the task added via a plugin or finalizer?** Check plugin configuration and **finalizedBy**.
6. **Is the task actually registered under the current configuration?** Use **tasks --all** to verify whether the task exists in that configuration pass.

For example, if you have:

~~~kotlin
tasks.register("integrationTest") {
    // Configure integration testing task
}

tasks.named("check") {
    dependsOn("integrationTest")
}
~~~

then running **check** pulls **integrationTest** into the graph via **dependsOn**.

If instead you have:

~~~kotlin
tasks.named("integrationTest") {
    shouldRunAfter("test")
}
~~~

then running **test** does not automatically select **integrationTest**. The rule above only matters if both tasks are already selected via other paths.

When a task does not appear, trace dependencies from the root task. Merely seeing the task in **tasks --all** does not prove that task belongs to the execution plan.

## 10. Multi-Module Projects and Task Paths

In a multi-module Gradle project, task names can be identical across multiple projects. For example, both the root project and subprojects may have a **test** task.

Task paths pinpoint the exact location:

- **:test**: the **test** task in the root project.
- **:app:test**: the **test** task in the **app** subproject.
- **:service:test**: the **test** task in the **service** subproject.

To view the plan for a specific module:

~~~bash
./gradlew :app:build --dry-run --console=plain
~~~

If running a task at the root project, inter-project dependencies can pull additional tasks from other modules into the graph. For instance, one module needs outputs of a library module, so building the application module may require running compilation or packaging tasks in the library module first.

When reading output, pay attention to the project path prefix before the task name. If the log has **:core:compileJava**, that is the compilation task of the **core** project, not of the root project or **app** project.

## 11. Why Is Display Order Not Always a Fixed Sequence?

A task graph expresses ordering constraints, not necessarily a single linear list. If two tasks do not depend on each other and have no ordering constraints, Gradle may execute them in different orders. When parallel execution is enabled, logs may also interleave between tasks.

For example, resource processing and compilation tasks might both be dependencies of an aggregate task. If there is no mandatory relationship between them, do not infer that a task appearing earlier in the log is a dependency of a task appearing later.

Read dependency relationships in the graph:

- If **A dependsOn B**, B must finish before A.
- If A and B are just two independent dependencies of the same task, they can run in different orders.
- If **mustRunAfter** or **shouldRunAfter** exists, consider the additional ordering constraints between already-selected tasks.
- If **finalizedBy** exists, the finalizer task is placed in the plan to run after the finalized task.

Thus, console output is useful for seeing selected tasks and their statuses, while the dependency graph and configuration explain relationships between tasks.

## 12. Practical Workflow: Explaining Why a Task Was Selected

Suppose a teammate asks: "Why does Gradle run **compileTestJava** when running **build**?"

You can investigate using the following workflow.

**Step 1: Confirm the root command**

~~~bash
./gradlew build --dry-run --console=plain
~~~

Confirm that **compileTestJava** actually appears in the graph of this command.

**Step 2: Trace lifecycle tasks**

With the Java plugin, **build** includes the **check** branch. The **check** branch requires **test**; the **test** task requires prepared test classes, which includes **compileTestJava**.

You can describe the high-level dependency path:

~~~text
build
  -> check
     -> test
        -> testClasses
           -> compileTestJava
~~~

**Step 3: Confirm actual configuration**

If the project has custom plugins or build scripts, use logs and inspect task configuration to confirm actual dependencies. Do not assume every project's graph is identical to the default Java plugin graph.

**Step 4: Distinguish selection from execution**

If dry-run displays:

~~~text
> Task :compileTestJava SKIPPED
~~~

that indicates the task is in the graph, yet actions did not run because it is in dry-run mode. In a real run, the task may execute, be **UP-TO-DATE**, or be restored from cache.

**Step 5: Present the explanation**

A complete explanation should state:

- The requested root task is **build**.
- **build** needs **check**.
- **check** needs **test**.
- The testing branch needs test source code compiled, so **compileTestJava** is placed in the graph.
- The actual execution status of the task must be read from a real run, not inferred from dry-run.

This explanation shows both why the task was selected and its execution status.

## 13. Execution Plan Reading Checklist

When examining a task graph or Gradle log, ask yourself:

- Which command initiated the build run?
- Which task was requested directly?
- Which tasks were pulled in via **dependsOn**?
- Were any completion tasks added with **finalizedBy**?
- Are there **mustRunAfter** or **shouldRunAfter** rules affecting order?
- Which project does the task path indicate the task belongs to?
- Is the task missing because it was not selected, or present with a status indicating actions did not run?
- Is the output you are reading from **--dry-run** or from a real execution?
- If the task did not need to re-run, is the status **UP-TO-DATE**, **FROM-CACHE**, **NO-SOURCE**, or **SKIPPED**?

A good answer to "Why was task X selected?" should show the path from the root task to X through dependencies or task-addition mechanisms. A good answer to "Why didn't task X execute?" needs to state whether the task is in the graph, and then explain the corresponding execution status.

## 14. Principles to Remember

- Gradle only selects tasks needed for the requested tasks and related relationships; tasks defined in the project do not run automatically.
- The task graph describes the set of selected tasks and the constraints between them.
- **dependsOn** creates a dependency and brings required tasks into the graph.
- **mustRunAfter** and **shouldRunAfter** adjust ordering between tasks already selected; they do not select tasks themselves.
- **finalizedBy** adds a finalizer task when the finalized task is selected.
- **--dry-run** is a fast way to preview the plan without executing task actions.
- **tasks --all** lists invocable tasks, not the plan of a specific build command.
- **UP-TO-DATE**, **FROM-CACHE**, **NO-SOURCE**, and **SKIPPED** describe cases where a task was evaluated yet did not execute actions in the usual way.
- Log order does not always prove dependency relationships, especially when there are independent tasks or parallel builds.
- In multi-module projects, use full task paths to identify the right project.

Once you understand how Gradle forms the task graph and can read task statuses, you can clearly explain why a task was selected, why a task did not appear, and why a task is in the plan yet did not run its actions. This is the foundation for diagnosing builds effectively and understanding how plugins coordinate within a large build pipeline.
