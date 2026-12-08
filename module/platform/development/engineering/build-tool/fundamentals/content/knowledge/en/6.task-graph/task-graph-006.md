# From Command-Line Targets to the Set of Tasks to Run

When invoking a build command, developers typically only specify a single target such as **build**, **test**, or **run**. The build tool must translate that request into a concrete set of work: identifying the requested task, finding dependent tasks, applying ordering constraints, and executing the tasks eligible to run.

Therefore, a command like **gradlew build** does not simply mean running a single task named `build`. In a Gradle project, the `build` task is usually an aggregate task that depends on many other tasks. Gradle constructs a task graph from the command-line target and the relationships declared in the project configuration. Understanding this process helps read logs, predict what will run, and find causes when a task appears or is skipped unexpectedly.

## 1. The Command-Line Target Is the Starting Point

When running the Gradle Wrapper, arguments after the wrapper name usually specify the task or group of tasks the user wants to execute.

Examples:

    ./gradlew build
    ./gradlew test
    ./gradlew clean build

On Windows:

    gradlew.bat build
    gradlew.bat test
    gradlew.bat clean build

In the commands above:

- **build** asks Gradle to execute the project's `build` task.
- **test** asks to execute the corresponding testing task.
- **clean build** requests both `clean` and `build`. Gradle examines dependencies and required ordering between these tasks.

The task name on the command line is the starting point for selecting work. It does not yet describe everything that will run. One task can depend on many other tasks, and dependent tasks can have their own dependencies.

If no task is specified, Gradle may run default tasks configured by the project using **defaultTasks**. If the project does not configure default tasks, invoking the wrapper without a task selector does not automatically mean running `build`. You can view the list of tasks with:

    ./gradlew tasks

This command helps discover tasks exposed in the project. To view details of a task:

    ./gradlew help --task build

## 2. The Requested Task Can Be an Aggregate Task

In Gradle, a task can depend on other tasks. An aggregate task usually groups multiple steps into an easy-to-invoke target.

Simplified example:

    tasks.register('preparePackage') {
        dependsOn 'compileJava', 'processResources'
    }

    tasks.register('assembleApp') {
        dependsOn 'preparePackage', 'jar'
    }

When **assembleApp** is requested, Gradle must bring its dependent tasks into the graph. If **preparePackage** depends on **compileJava** and **processResources**, those tasks are also brought into the set of work to perform.

The dependency relationship can be visualized as follows:

    assembleApp
       |----> preparePackage
       |          |----> compileJava
       |          +----> processResources
       |
       +----> jar

The diagram shows how one command-line target can expand into multiple tasks. In real projects, Java, Application, War, or other plugins automatically create many standard tasks and dependencies. Developers do not have to manually declare that entire standard graph themselves.

## 3. Gradle Forms the Task Graph

Processing a Gradle command can be divided into three major phases:

1. **Initialization:** Gradle determines which builds participate, reads the project structure, and reads the necessary settings files.
2. **Configuration:** Gradle evaluates build scripts, creates and configures projects/tasks, and records dependencies and related conditions.
3. **Execution:** Gradle executes tasks in the selected graph according to valid dependencies and ordering constraints.

For example, when running **./gradlew build**, Gradle needs to know which projects exist in the build, where the `build` task is located, which tasks it depends on, and whether those tasks have further dependencies. After configuration, Gradle determines the set of tasks to execute and the appropriate execution order.

The key point is that Gradle does not run every task just because it is declared in the build script. A task can exist in the project without being placed into the graph of the current command. A task only participates when it is directly requested, pulled in via a dependency relationship, added as an appropriate finalizer, or selected by another build mechanism.

## 4. The Dependency Graph Determines Which Tasks Are Selected

The task graph represents tasks and the relationships between them. With a **dependsOn** relationship, the requested task pulls its dependent tasks into the graph.

Example:

    tasks.register('compileDomain') {
        dependsOn 'compileJava'
    }

    tasks.register('verifyApp') {
        dependsOn 'test', 'checkstyleMain'
    }

If you run:

    ./gradlew verifyApp

Gradle needs to execute **verifyApp**, **test**, and **checkstyleMain**, along with their dependencies. If **test** depends on **testClasses**, and **testClasses** depends on **compileTestJava**, those tasks are also placed in the graph.

An example diagram:

    verifyApp
       |----> test
       |        |----> testClasses
       |        |        +----> compileTestJava
       |        +----> test runtime dependencies
       |
       +----> checkstyleMain

The graph does not have to be a tree. Two tasks can depend on the same task. For example, both **test** and **jar** may need **classes**. In that case, the shared task only needs to execute once within a single build invocation, after its dependency conditions are met.

## 5. Requesting Multiple Tasks on the Command Line

Users can request multiple task selectors in the same command:

    ./gradlew clean test

Or:

    ./gradlew test jar

Gradle merges the requests into a single shared graph. If two targets both need a dependent task, that task is not run repeatedly just because it is referenced from two branches.

The order of task names on the command line is not always a complete description of execution order. Dependencies and ordering constraints in the graph determine valid execution order. If you need to guarantee that one task runs before another, declare the appropriate relationship instead of relying on the order typed on the command line.

For example, if **clean** and **build** are requested together, the project should have clear relationships so outputs are cleaned before `build` recreates them. For independently invoked tasks, do not assume Gradle will always run them in the exact order they appear in the command.

## 6. Task Paths in Multi-Module Projects

A Gradle build can consist of multiple subprojects. In that case, the same task name can exist in multiple projects. Task paths identify the exact project and task.

Example structure:

    product-app/
      settings.gradle
      build.gradle
      app/
        build.gradle
      domain/
        build.gradle

Some task paths might be:

    :
    :app:build
    :app:test
    :domain:build
    :domain:test

The leading colon represents the root project. **:app:test** requests the `test` task of project `app`; **:domain:build** requests the `build` task of project `domain`.

You can run a task in a specific module:

    ./gradlew :app:test

Or request multiple modules:

    ./gradlew :app:build :domain:test

When a task in one module depends on a task in another module, the project dependency relationship can cause required tasks in the other module to also be brought into the graph. For example, if `app` depends on `domain`, compiling `app` requires the appropriate outputs from `domain`.

If you type only a task name without a task path in a multi-module build, Gradle may select tasks matching that name according to task selector rules. To avoid ambiguity, use the full task path when targeting a specific project precisely.

## 7. Distinguishing `dependsOn` from Ordering Constraints

Not every relationship between tasks causes the other task to be selected to run. Gradle has several different mechanisms, each with its own meaning.

### dependsOn

**dependsOn** expresses that one task needs another task as dependent work. The dependent task is placed in the graph when the main task is requested.

    tasks.register('verifyRelease') {
        dependsOn 'test'
    }

Running **verifyRelease** pulls **test** into the set of tasks to run.

### mustRunAfter

**mustRunAfter** specifies an order if both tasks have already been placed in the graph. It does not automatically select the mentioned task to run.

    tasks.named('publish') {
        mustRunAfter 'test'
    }

If you only run **publish**, the **test** task is not automatically added just because of **mustRunAfter**. If both **test** and **publish** are selected, Gradle will try to place `test` before `publish` according to this constraint.

### shouldRunAfter

**shouldRunAfter** is a soft ordering constraint. Gradle tries to follow it when possible, but may ignore it if the constraint conflicts with other requirements or makes the graph impossible to order validly.

It also does not automatically add the mentioned task to the graph.

### finalizedBy

**finalizedBy** registers a finalizer task that needs to run after the finalized task. The finalizer can be brought into the graph when the finalized task is selected.

    tasks.register('integrationTest') {
        finalizedBy 'collectTestReport'
    }

    tasks.register('collectTestReport') {
        doLast {
            println 'Collecting integration test report'
        }
    }

When **integrationTest** is selected, **collectTestReport** is added as a completion task. Finalizers are useful for collecting reports or cleaning up resources after a task. Design carefully so the finalizer does not delete data that another task still needs.

| Mechanism | Automatically adds related task to graph? | Main meaning |
| --- | --- | --- |
| **dependsOn** | Yes | Selects dependent work |
| **mustRunAfter** | No | Enforces ordering when both are selected |
| **shouldRunAfter** | No | Suggests ordering when possible |
| **finalizedBy** | Yes, as a completion task | Runs finalizer task after finalized task |

This is an important distinction when analyzing why a task appears or does not appear in the graph.

## 8. Execution Conditions and Task Exclusion

After the set of tasks has been determined, there are still reasons a task may not perform its work.

### The onlyIf condition

A task can declare a condition to run only when the condition evaluates to true:

    tasks.register('publishSnapshot') {
        onlyIf {
            project.hasProperty('snapshot')
        }
        doLast {
            println 'Publishing snapshot'
        }
    }

If the **onlyIf** condition returns false, the task is skipped at execution time. The task was selected into the graph, yet it does not perform its main action. This differs from the task not being selected in the first place.

### Excluding with -x

You can exclude a task using the **-x** option:

    ./gradlew build -x test

This command requests `build` while excluding the `test` task by selector. Be cautious because other tasks might assume tests were executed. Excluding a task can change the meaning of the build target and reduce verification of the result.

### Disabled tasks or no sources

A task can be disabled via the **enabled** property. Some tasks processing empty file collections may also show **NO-SOURCE** because there are no matching source inputs to process.

These statuses must be distinguished from a task not existing or not being selected into the graph.

## 9. Being in the Task Graph Does Not Mean Every Task Will Execute

There are three concepts to keep separate:

1. **Selected task:** a task requested directly or included via dependencies, finalizers, or other selection mechanisms.
2. **Task in the graph:** a task belonging to the set of work Gradle planned for the current invocation.
3. **Task actually executing actions:** a task may run its actions, be marked up-to-date, take outputs from cache, be skipped by a condition, or have no sources to process.

For example, **compileJava** can be in the graph yet show **UP-TO-DATE** because inputs and outputs did not change. It was selected and checked, yet compilation did not need to run again.

Another task might show **FROM-CACHE** because matching outputs were restored from the build cache. The task is processed in the graph, yet the work does not need to re-run on the current machine.

Therefore, when reading logs, do not conclude a task is outside the graph just because it did not print a message inside **doLast**. Distinguish task status from the actions the task executes.

## 10. Previewing the Task Set with Dry-Run

Gradle has the **--dry-run** option to show which tasks would execute without running task actions:

    ./gradlew build --dry-run

On Windows:

    gradlew.bat build --dry-run

This option is useful for observing selected tasks and planned execution order. Gradle still needs to initialize and configure the build to determine the graph, so build scripts and configuration logic may still be evaluated. Dry-run is not a sandbox environment for testing every side effect of configuration.

You can combine dry-run with a task path:

    ./gradlew :app:build --dry-run

When you need to find out why a task was selected, inspect **dependsOn** relationships, finalizers, and plugin configurations. When a task is not selected, check whether any task actually pulls it into the graph.

## 11. Reading Logs and Finding Why a Task Appears

The **--info** option provides additional information during the build:

    ./gradlew build --info

The **--console=plain** option can make logs easier to read in a terminal or when saving to a file:

    ./gradlew build --console=plain --info

When reading logs, identify:

- Which task selectors were passed on the command line.
- Which task paths were selected in each project.
- Which tasks were pulled in via dependencies.
- Which tasks have ordering constraints or finalizers.
- Which tasks executed, were up-to-date, from-cache, skipped, or no-source.
- Whether any error caused execution to stop.

If a build has multiple modules, a full name like **:app:compileJava** is easier to identify than **compileJava** on its own. Task paths pinpoint the exact project owning the task.

## 12. Combined Example: From Build Command to Graph

Suppose a Java project has the tasks:

    build
      |----> check
      |        |----> test
      |        |        +----> testClasses
      |        |                  +----> compileTestJava
      |        |
      |        +----> checkstyleMain
      |
      +----> assemble
               +----> jar
                        +----> classes
                                  |----> compileJava
                                  +----> processResources

When running:

    ./gradlew build

Gradle starts from the `build` task, expands dependency relationships, brings required tasks into the graph, and orders them according to valid relationships. If **compileJava** and **processResources** are already up-to-date, Gradle can skip their actions while still using existing outputs to run **jar**.

If running:

    ./gradlew :app:test

Gradle selects the `test` task in the `app` project and the tasks needed for testing. The overall `build` task and unrelated branches are not necessarily selected.

If running:

    ./gradlew build -x test

Gradle still selects `build` and remaining dependencies per configuration, while excluding the `test` task. This can change the set of work executed compared to a normal build.

These examples show that a command-line target name is only the starting point. The actual set of tasks depends on project structure, plugins, dependencies, selectors, command-line options, and configuration conditions.

## 13. How to Design an Understandable Task Graph

A good graph clearly expresses work and data relationships between steps:

- Use tasks with clear names representing a specific piece of work.
- Use **dependsOn** when a task genuinely needs outputs or work from another task.
- Use ordering constraints for order requirements without creating data dependencies.
- Use finalizers for work that needs to run after a main task, such as collecting reports.
- Avoid creating circular dependencies between tasks.
- Let standard plugins manage compilation, testing, and packaging tasks when possible.
- Use explicit task paths when working with multi-module builds.

Circular dependencies prevent Gradle from ordering the graph into a valid execution sequence, causing the build to fail with an error. If two tasks depend on each other, review task boundaries: you may need to extract a shared step into a third task or change how inputs are produced.

Do not add **dependsOn** just to force logs to appear to run in a desired order. Dependencies should reflect real work relationships. If you only need to order two already-selected tasks, use an appropriate ordering mechanism.

## 14. Practical Workflow When Analyzing a Build Command

When you want to know what a command-line target will do, follow this sequence:

1. Read the full command, including wrapper, task selectors, task paths, and options like **-x**, **--continue**, or **--dry-run**.
2. Identify the requested project and task. In multi-module builds, check task paths.
3. View task descriptions with **help --task** and task lists with **tasks** if you do not yet know the task selectors.
4. Look up relevant **dependsOn**, **finalizedBy**, **mustRunAfter**, and **shouldRunAfter** relationships.
5. Run dry-run to observe the set of tasks and planned order.
6. Run with **--info** when you need execution statuses or reasons a task was skipped.
7. Cross-check results with task inputs, outputs, and configuration if the set of work is unexpected.

A build command is not a fixed list of operations executed identically in all circumstances. It is a request resolved based on the project's configuration and graph at build time. When you understand how selectors expand into a task graph, you can predict more accurately which parts of the work need to run and explain why a task is included, excluded, or does not need to execute.
