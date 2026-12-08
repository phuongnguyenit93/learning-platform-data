# Aggregate Tasks vs. Tasks That Actually Produce Outputs

When running a build command, you often only type a single task name such as `build`, `check`, `assemble`, or a lifecycle phase such as `package`. However, the final result is usually produced by many smaller steps: compiling source code, processing resources, running tests, generating reports, and packaging a JAR. To understand what a build command actually does, you need to distinguish **aggregate tasks** from **tasks that perform work and produce outputs**.

An aggregate task is a convenient entry point to request a group of related work. It typically declares dependency relationships on other tasks and does not produce a separate artifact of its own. Downstream tasks perform specific work, such as compiling `.java` into `.class`, copying resources, generating test reports, or packaging a JAR.

```text
User requests: build
          |
          v
     build task
    (aggregate)
          |
          +-------------------+
          |                   |
          v                   v
      check               assemble
   (aggregate)           (aggregate)
          |                   |
          v                   v
        test                 jar
     (testing)           (packaging)
          |                   |
          v                   v
    Test result          Application/library
      reports                 JAR file
```

The diagram is a high-level model of the Gradle Java plugin. An actual task tree may include additional compilation, resource processing, plugin, and project-declared dependency steps.

## 1. What Is a Task in a Build Tool?

In Gradle, a task is a named unit of work. A task can read inputs, execute one or more actions, and produce outputs. For example:

- `compileJava` compiles Java source code into bytecode.
- `processResources` processes and copies resources into the output directory.
- `test` runs automated tests and records results.
- `jar` packages classes and resources into a JAR file.
- `clean` deletes the project's output directory according to configuration.

A task does not necessarily have actions of its own. There are tasks created mainly to group other tasks into a meaningful set. They are often called *lifecycle tasks* or *aggregate tasks*.

For example, when using the Gradle Java plugin, you can invoke:

```shell
./gradlew build
```

On Windows:

```powershell
.\gradlew.bat build
```

This command asks Gradle to execute the `build` task. The standard `build` task acts as an aggregate: it depends on the verification and packaging groups. Creating classes, running tests, and building the JAR are handled by the corresponding tasks.

Do not assume every task name typed in the terminal corresponds to an output file of the same name. A task name is the name of a unit of work in the build graph; the files produced depend on that task's actions and configuration.

## 2. How Do Aggregate Tasks and Output-Producing Tasks Differ?

### Aggregate tasks

Aggregate tasks typically have the following characteristics:

- Represent a large goal or a stage of the build pipeline.
- Declare `dependsOn` to the required tasks.
- Usually have no processing actions of their own and declare no output artifacts of their own.
- Help users invoke one short command instead of listing many child tasks.

In the Gradle Java plugin, familiar examples are:

| Task | Aggregate role |
|---|---|
| `build` | Aggregates verification and application packaging work. |
| `assemble` | Aggregates archive/artifact creation work. |
| `check` | Aggregates verification work such as testing. |

`build`, `assemble`, and `check` are conventional entry points provided by the plugin. Other plugins can add dependent tasks or create additional lifecycle tasks.

### Tasks that perform work and produce outputs

Tasks that perform specific work usually have actions and produce identifiable results:

| Example task | Work | Common output |
|---|---|---|
| `compileJava` | Compiles application source code | `.class` files in `build/classes/java/main/` |
| `processResources` | Copies/processes application resources | Files in `build/resources/main/` |
| `compileTestJava` | Compiles test source code | `.class` files in `build/classes/java/test/` |
| `test` | Runs tests | Test results and reports in `build/test-results/`, `build/reports/` |
| `jar` | Packages classes and resources | JAR in `build/libs/` |
| `bootJar` | Packages a runnable Spring Boot application | Executable JAR in `build/libs/` when the Spring Boot plugin is applied |

The paths above are common default locations. Projects can reconfigure the build directory, source sets, or plugin outputs. `bootJar` is also not a built-in task in every Gradle project; it is provided by the appropriate Spring Boot plugin.

### Distinguishing via simple questions

When encountering an unfamiliar task, ask:

1. Does this task represent a broad goal and depend on other tasks, or does it directly perform a piece of work?
2. Does it declare specific inputs, outputs, or actions?
3. After running it, where should the results be found?

A task named `prepareRelease` might be a project-defined aggregate task. A task named `generateVersionFile` might be a file-generating task. Names only suggest intent; you need to read the task configuration to determine actual behavior.

## 3. The Task Graph

Build tools do not simply run a list of commands in the order you look at them. Gradle builds a graph of tasks based on the requested task and its dependency relationships. This graph is commonly called the *task graph*.

A graph has:

- **Nodes:** specific tasks, such as `build`, `compileJava`, or `jar`.
- **Dependency edges:** relationships indicating that one task needs another task to complete before executing.
- **Requested task:** the task invoked directly by the user from the terminal or requested by another task.

When you run `build`, Gradle starts from that task, follows dependency relationships, and brings the necessary tasks into the graph. Indirect (transitive) dependencies are included as well. Thus, a task can run even if you did not type its name in the terminal command.

Simplified example:

```text
                         build
                        /     \
                       v       v
                    check   assemble
                      |        |
                      v        v
                     test     jar
                      |        |
                      v        v
                 testClasses  classes
                    /   \      /   \
                   v     v    v     v
            compileTest  process  compileJava process
                Java    TestRes              Resources
```

The diagram only illustrates main dependency relationships in an easy-to-read layout; the detailed graph created by Gradle also depends on source set configuration, classpath, plugins, and custom tasks.

Test code usually uses application classes on the compile classpath. Gradle tracks the relationships that produce those classes to bring the required tasks into the graph, so the test branch can pull in `main` outputs even though the simplified diagram does not draw every edge.

### Gradle decides which tasks need to be included in the graph

Suppose you request:

```shell
./gradlew jar
```

Gradle does not just immediately run a ZIP/JAR creation operation. The `jar` task needs compiled classes and processed resources, so the corresponding dependency tasks are brought into the graph as well. If compilation outputs do not yet exist or are stale, the compilation task may have to run. If the outputs are still valid, Gradle can skip that task's actions.

If you request:

```shell
./gradlew build
```

the graph is broader because `build` requires both the verification and packaging branches. As a result, `build` can run tests and create a JAR even though you did not directly invoke `test` or `jar`.

### Ordering and parallelism

Dependency relationships ensure that a dependent task only executes after its required dependencies finish. However, independent dependencies can be run in parallel by Gradle if configuration and resources allow.

For example, two tasks that do not depend on each other can run concurrently. Do not rely on accidental ordering in logs if the build script has not declared the needed relationship. If task B truly needs task A's output, declare the data dependency or appropriate `dependsOn`.

## 4. `dependsOn`: Declaring Real Dependencies

`dependsOn` is a common way to state that a task needs other tasks to finish before it can execute itself.

With the Gradle Java plugin, the standard `build` task is pre-configured to depend on `check` and `assemble`. Therefore, when running `build`, you do not need to add those dependencies again yourself.

You can create your own aggregate task for a release workflow:

```groovy
plugins {
    id 'java'
}

tasks.register('prepareRelease') {
    group = 'build'
    description = 'Prepares the required outputs for a release.'

    dependsOn tasks.named('jar')
    dependsOn tasks.named('test')
}
```

In the example, `prepareRelease` does not compile source code itself, does not run tests, and does not create a JAR. It tells Gradle to execute `jar` and `test`. Those tasks in turn pull in their required dependencies.

You can also declare multiple dependencies at once:

```groovy
tasks.register('prepareRelease') {
    dependsOn tasks.named('jar'), tasks.named('test')
}
```

`tasks.named(...)` obtains a reference to the task in a way that supports lazy configuration. This fits Gradle's task configuration avoidance model and avoids forcing tasks to be created/configured earlier than necessary.

### Indirect dependencies

If `prepareRelease` depends on `jar`, and `jar` depends on `classes`, then `classes` is an indirect dependency of `prepareRelease`. You do not need to manually re-declare the entire dependency tree.

```text
prepareRelease
      |
      v
     jar
      |
      v
   classes
      |
      +------> compileJava
      |
      +------> processResources
```

The dependency graph is the mechanism that tells the build tool the steps needed to produce results. When a task needs a file created by another task, declare that relationship instead of assuming the other task already ran beforehand.

## 5. Distinguishing `dependsOn`, `mustRunAfter`, and `shouldRunAfter`

These three mechanisms are often confused because all relate to task ordering, yet their meanings differ.

| Mechanism | Meaning | Automatically adds the other task to the graph? |
|---|---|---|
| `dependsOn` | The current task needs the dependency to finish first. | Yes. |
| `mustRunAfter` | If both tasks are already selected, the current task must run after the other task. | No. |
| `shouldRunAfter` | If both tasks are already selected, prefers running the current task after the other task when possible. | No. |
| `finalizedBy` | Registers a task to run after the finalized task, even if the main task fails. | Yes, when the main task is included in the graph. |

Example:

```groovy
tasks.register('publishReport') {
    mustRunAfter tasks.named('test')
}
```

This declaration does not mean that simply running `publishReport` makes Gradle automatically run `test`. It only specifies the order when both `test` and `publishReport` have been selected into the same graph.

If you want `publishReport` to always require test results to be generated first, use a dependency:

```groovy
tasks.register('publishReport') {
    dependsOn tasks.named('test')
}
```

Example of a finalizer:

```groovy
tasks.register('stopTestService') {
    doLast {
        println 'Stopping test service.'
    }
}

tasks.named('test') {
    finalizedBy tasks.named('stopTestService')
}
```

When the `test` task is selected, the finalizer task is also included in the graph to run after `test`, even when `test` fails. This mechanism is useful for cleanup work or terminating initialized resources. Finalizers must be designed safely because they may run after a failed test run.

Do not use `mustRunAfter` instead of `dependsOn` when a task actually needs another task's output. An ordering constraint does not automatically guarantee that the needed output has been produced.

## 6. Standard Tasks of the Gradle Java Plugin

The Gradle Java plugin provides a conventional set of tasks. Understanding their roles helps you trace the graph when running `build`.

### Compilation and resource processing group

| Task | Role |
|---|---|
| `compileJava` | Compiles Java source code of the `main` source set. |
| `processResources` | Copies or processes resources of `main`. |
| `classes` | Task aggregating main outputs: depends on compilation and resource processing. |
| `compileTestJava` | Compiles Java source code of the `test` source set. |
| `processTestResources` | Processes test resources. |
| `testClasses` | Aggregates outputs needed to have test classes. |

`classes` and `testClasses` are aggregate tasks within the compilation pipeline. They let downstream tasks request a group of outputs using a single unified name.

### Testing group

`test` runs the tests of the `test` source set. It needs the corresponding test classes and application classes. In standard configuration, this task generates test result data and reports, typically under `build/test-results/test/` and `build/reports/tests/test/`.

`check` is the aggregate task for verification steps. It depends on `test` and can receive additional dependencies from code quality plugins or project-declared verification tasks.

### Packaging group

`jar` packages classes and resources of the `main` source set into a JAR. It needs `classes` outputs, so compilation and resource processing steps execute beforehand if needed.

`assemble` is the aggregate task for assembleable/distributable outputs. With the Java plugin, it depends on archive tasks such as `jar`. Other plugins can add other archive tasks to `assemble`.

### The `build` task

`build` is the high-level aggregate entry point of the Java plugin. It combines two major groups:

- `check`: verifies quality and runs tests.
- `assemble`: creates archives/artifacts.

Therefore, a successful `build` run indicates that all required tasks in the graph completed in a succeeded, validly skipped, or appropriately reused state. It does not mean a file named `build` exists or that the `build` task itself created the JAR.

## 7. Example of a Project-Written Aggregate Task and File-Producing Task

To see the difference clearly, let's create a task that writes the release version to a file and an aggregate task that requires both the JAR and the version file.

The example below uses the Groovy DSL in `build.gradle` and assumes the project has already applied the Java plugin:

```groovy
plugins {
    id 'java'
}

def releaseVersion = providers.gradleProperty('releaseVersion').orElse('1.0.0')
def versionFile = layout.buildDirectory.file('generated/version/version.txt')

tasks.register('generateVersionFile') {
    group = 'build'
    description = 'Writes the release version to a file.'

    inputs.property('releaseVersion', releaseVersion)
    outputs.file(versionFile)

    doLast {
        def output = versionFile.get().asFile
        output.parentFile.mkdirs()
        output.text = releaseVersion.get() + '\n'
    }
}

tasks.register('prepareRelease') {
    group = 'build'
    description = 'Prepares the JAR and version file.'

    dependsOn tasks.named('jar')
    dependsOn tasks.named('generateVersionFile')
}
```

In this example:

- `generateVersionFile` has a `doLast` action that writes content to a specific file.
- `inputs.property(...)` declares the version value as an input of the task.
- `outputs.file(...)` declares the created file as an output of the task.
- `prepareRelease` only groups `jar` and `generateVersionFile` using `dependsOn`; it creates no files itself.

Run the aggregate task:

```shell
./gradlew prepareRelease
```

On Windows:

```powershell
.\gradlew.bat prepareRelease
```

After running, the main outputs may include:

```text
build/
├── generated/
│   └── version/
│       └── version.txt
├── classes/
│   └── java/
│       └── main/
└── libs/
    └── project-name-1.0.0.jar
```

`prepareRelease` is a convenient invocation point. `generateVersionFile` and `jar` are the tasks that directly produce the two outputs in the example.

If you want to change the version when running:

```shell
./gradlew prepareRelease -PreleaseVersion=2.1.0
```

The input value changed, so Gradle needs to re-execute the version-file creation task. The `jar` task only re-runs if its own inputs or outputs need updating according to that task's rules.

## 8. Inputs, Outputs, and Task Execution Statuses

Gradle needs to know what data a task depends on and what data it produces in order to evaluate whether it needs to run again. This is the foundation of incremental builds and the build cache.

### Declaring inputs and outputs

For custom tasks, explicitly declare:

- **Inputs:** files, directories, configuration values, or data read by actions.
- **Outputs:** files or directories created/updated by actions.

The task example in the previous section declared the version as an input and `version.txt` as an output. If the version value does not change and the output file remains valid, Gradle can mark the task `UP-TO-DATE` instead of re-running the action.

If a task creates a file without declaring an output, Gradle does not have enough information to compare outputs as desired. The task may have to re-run on subsequent builds and cannot fully leverage status checking or caching mechanisms.

### Statuses commonly seen in logs

| Status | General meaning |
|---|---|
| No special suffix / task executed | Gradle ran the task's actions. |
| `UP-TO-DATE` | Inputs and outputs are considered unchanged; no need to re-run actions. |
| `FROM-CACHE` | Gradle restored the output from a matching build cache entry. |
| `NO-SOURCE` | No matching source files for the task to process. |
| `SKIPPED` | Task was skipped due to a condition or execution mechanism; check log for reason. |
| `FAILED` | Task failed during execution. |

A task being in the graph does not mean its actions always run. A task can be included in the graph yet marked `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, or `SKIPPED` depending on its status.

In particular, aggregate tasks usually have no actions and produce no outputs of their own. Their role is to ensure dependent tasks are requested. Therefore, observe child tasks and their outputs to understand what the build produced.

### The build cache is not a release artifact

The build cache stores results of eligible tasks so they can be reused when corresponding inputs are identical. It is a build-acceleration mechanism. JARs in `build/libs/` or test reports are task outputs; the cache is where Gradle can store and restore some of those outputs. Do not confuse the cache directory with the artifact directory that the development team needs to distribute.

## 9. Inspecting the Task Graph Before Execution

When unsure which tasks a command will invoke, you can ask Gradle to display the planned graph.

### Listing available tasks

```shell
./gradlew tasks
```

To see advanced tasks or tasks not listed in default groups as well:

```shell
./gradlew tasks --all
```

On Windows:

```powershell
.\gradlew.bat tasks --all
```

### Viewing information about a task

```shell
./gradlew help --task build
./gradlew help --task jar
```

This information helps identify tasks available in the project, along with their group and description. It does not replace reading the build script when you need to understand specific dependencies or actions.

### Dry-running the graph with `--dry-run`

```shell
./gradlew build --dry-run
```

`--dry-run` asks Gradle to construct and display the tasks in the graph without executing their actions. Tasks are typically shown with the `SKIPPED` status due to dry-run mode. This is a useful way to see which tasks an aggregate task pulls in before running a real build.

For a multi-module project:

```shell
./gradlew :app:build --dry-run
```

The name `:app:build` specifies the `build` task in the `app` subproject. Task path syntax helps distinguish tasks with the same name across multiple modules.

### Viewing detailed logs

```shell
./gradlew build --info
```

`--info` provides more information about execution, task statuses, and some Gradle decisions. When deeper root-cause investigation is needed, you can use `--stacktrace`; only enable more detailed logging when needed since output can be long.

## 10. Aggregate Tasks in Multi-Module Projects

In a multi-module project, each subproject can declare its own tasks and have its own output directory. An aggregate task in the root project can collect work from multiple modules.

Example structure:

```text
workspace/
├── settings.gradle
├── build.gradle
├── app/
│   └── build.gradle
├── domain/
│   └── build.gradle
└── infrastructure/
    └── build.gradle
```

If you run:

```shell
./gradlew build
```

Gradle may run the `build` task of the root project and subprojects according to the build configuration. Tasks in `app`, `domain`, and `infrastructure` can depend on each other through project dependencies. Gradle determines the dependencies needed for compilation and packaging according to the graph.

You can also target a single module:

```shell
./gradlew :domain:build
```

This command requests the build for the `domain` module. If the module has dependencies on other projects, the needed tasks of those dependencies can be included in the graph. Specifying a single project does not mean Gradle skips every dependency that project needs.

Across modules, distinguish:

- Root aggregate tasks: orchestrate a goal across multiple projects.
- Module aggregate tasks: aggregate work within that module.
- Output-producing tasks in a module: produce `.class` files, resources, reports, or artifacts in the module's build directory.

When looking for a JAR, look in the `build/libs/` directory of the project that produced it, and do not assume every artifact resides at the root.

## 11. Maven: Aggregate Phases and Work-Performing Plugin Goals

Gradle models workflows via a task graph. Maven uses the concepts of lifecycles, phases, and plugin goals. The two tools have different organizational models, yet you can still distinguish high-level entry points from operations that actually produce outputs.

In Maven, `package` is a **lifecycle phase**. When running:

```shell
mvn package
```

Maven executes earlier phases in the default lifecycle up to `package`. The plugin goals bound to those corresponding phases perform the specific work. For a Java project packaged as a JAR, common examples are:

| Phase | Plugin goal typically executed |
|---|---|
| `compile` | Compiler plugin compiles main source code into `target/classes/`. |
| `test-compile` | Compiler plugin compiles test source code into `target/test-classes/`. |
| `test` | Surefire plugin runs unit tests and creates reports. |
| `package` | JAR plugin packages into a `.jar` file in `target/`. |

Specific goals depend on `pom.xml`, packaging, plugin versions, and configuration. A phase is a milestone in the lifecycle; the plugin goal bound to the phase is the unit that performs specific work.

You can invoke a plugin goal directly, for example:

```shell
mvn jar:jar
```

This direct command invokes the `jar` goal of the JAR plugin. When using `mvn package`, Maven walks through the lifecycle and executes the goals bound to the `package` phase according to the project configuration.

Invoking a goal directly does not automatically run all earlier phases of the lifecycle. Therefore, if you invoke `jar:jar` alone, ensure the input classes and resources have already been generated or exist in the right locations.

Do not treat Maven phases and Gradle tasks as completely identical concepts. However, the following way of thinking helps for both: a high-level entry point requests a workflow; specific goals/tasks read inputs, perform actions, and produce outputs.

## 12. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Running `build` means the `build` task itself compiles and creates the JAR | `build` is an aggregate task; dependent tasks like compilation and `jar` perform the specific work. |
| `dependsOn` only orders two already-selected tasks | `dependsOn` also brings the dependency into the graph if it is not yet selected. |
| `mustRunAfter` automatically runs the mentioned task | It only constrains order when both tasks are already in the graph. |
| Every task in the graph executes its actions | A task may be `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, or skipped. |
| `assemble` is an output filename | It is usually an aggregate task for packaging work; specific artifacts are produced by tasks like `jar`. |
| `check` automatically runs every kind of check in every project | It aggregates verification tasks wired into it by plugins or the project. |
| `test` and `build` produce the same kind of output | `test` produces test results/reports; `build` requests verification and packaging groups. |
| Log order is always something to rely on in build scripts | Declare proper dependencies or ordering rules; independent tasks may run in parallel. |
| Maven `package` is a plugin goal | `package` is a lifecycle phase; plugin goals bound to phases perform the work. |

## 13. How to Trace a Build Command When Errors Occur

When an aggregate command fails, do not look only at the high-level task name. Find the specific task causing the error in the logs.

1. Identify the command that was run, e.g. `./gradlew build` or `mvn package`.
2. In Gradle, use `--dry-run` to observe tasks in the graph if dependencies are unclear.
3. Read the log to find the first task with status `FAILED` and the related error message.
4. Identify whether that task is a compilation, resource processing, testing, packaging, or custom task.
5. Check the inputs, outputs, dependencies, and configuration of that exact task.
6. Directly run the failing task or the smallest task that reproduces the error.
7. After fixing, re-run that task and then run the aggregate task to confirm the entire pipeline.

For example, if `./gradlew build` fails at `:app:compileJava`, the issue lies in the compilation step of the `app` module. Re-running `build` repeatedly without fixing the compiler error will not make the aggregate task fix itself. If the error is in `:app:test`, check the test reports. If the error is in `:app:jar`, check the archive configuration and the outputs used by the packaging task.

If `build` succeeds but you cannot find the JAR, verify whether the graph contains the `jar` task or corresponding packaging task. The project might not apply the Java plugin, the artifact might be created by another task, the archive task might be disabled, or the output location might have been customized.

## 14. Practice Exercises

Practice on a Gradle project using the Java plugin. If you are learning Maven, do the lifecycle comparison part at the end.

1. Run `./gradlew tasks --all` and locate the `build`, `assemble`, `check`, `classes`, `test`, and `jar` tasks.
2. Run `./gradlew build --dry-run`. Record the tasks that appear and group aggregate tasks separately from tasks that perform specific work.
3. Run `./gradlew build` and inspect `build/classes/`, `build/resources/`, `build/reports/`, and `build/libs/`.
4. Run `./gradlew test` on its own and observe which tasks are brought into the graph.
5. Create a `generateVersionFile` task whose input is a version and whose output is a file in `build/generated/`.
6. Create an aggregate task `prepareRelease` that depends on `jar` and `generateVersionFile`. Run this task and identify which task directly creates each output.
7. Re-run `prepareRelease` without changing inputs. Observe which tasks are marked `UP-TO-DATE`.
8. Change the version value, run again, and see whether the file-generating task re-executes.
9. Try `mustRunAfter` in a small example, then run each task individually to observe that the ordering constraint does not automatically bring the other task into the graph.
10. Run `mvn package` on a Maven project if available, then identify which phases invoke the compiler, Surefire, and JAR plugin goals.

After the exercises, you should be able to explain why `build` can produce many results even though it creates no artifacts itself, where the task graph comes from, how `dependsOn` differs from ordering constraints, and how to find the task that actually creates a file you need. These are essential skills for reading build scripts, optimizing build pipelines, and pinpointing root causes when an aggregate command fails.
