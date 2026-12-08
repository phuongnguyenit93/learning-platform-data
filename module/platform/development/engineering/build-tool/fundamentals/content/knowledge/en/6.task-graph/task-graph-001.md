# What a Build Task Is and How to Identify a Unit of Work

In Gradle, a **task** is a unit of work that the build can select, order, and execute. A task can compile source code, run tests, copy files, create a JAR, generate documentation, or orchestrate multiple other tasks. When reading a build script or log, properly identifying a task helps answer three questions: what work is being requested, which project the specific task belongs to, and what conditions cause that task to run.

Tasks are the central concept of build execution, but not every task processes files directly. Some tasks perform actual work; others are aggregate tasks that simply connect other tasks into an easy-to-invoke target such as **build**, **check**, or **assemble**.

## 1. A Task Is a Unit of Work Managed by Gradle

A task is an object in the Gradle model. A task has a name, belongs to a project, may have a group and description, has actions to perform work, and can also declare inputs, outputs, and relationships with other tasks.

For example, when a project applies the Java plugin, Gradle typically provides tasks such as:

| Task | Main work |
|---|---|
| **compileJava** | Compiles main Java source code |
| **processResources** | Processes and copies main resources |
| **classes** | Aggregates tasks that produce main classes |
| **compileTestJava** | Compiles test source code |
| **test** | Runs tests |
| **jar** | Packages classes and resources into a JAR |
| **assemble** | Aggregates tasks that produce artifacts |
| **check** | Aggregates verification tasks |
| **build** | Aggregate build target, typically combining packaging and verification |

Specific task names and tasks depend on the applied plugins. A project that does not apply the Java plugin may not have `compileJava` or `jar`. Other plugins can create additional custom tasks; for example, the Spring Boot plugin provides `bootJar` for an executable JAR.

You can visualize a task using the following structure:

~~~text
Task
 |
 +-- Identity
 |    +-- project path
 |    +-- task name
 |
 +-- Configuration
 |    +-- group / description
 |    +-- task properties
 |    +-- input / output
 |
 +-- Actions
 |    +-- action running before
 |    +-- main action
 |    +-- action running after
 |
 +-- Relationships
      +-- dependsOn
      +-- ordering constraints
      +-- finalizers
~~~

This is a conceptual model. The task type and plugin determine the actual properties, actions, and relationships of a task.

### Tasks Can Perform Work or Orchestrate

There are two common groups of roles:

- **Tasks that perform work**: directly compile, verify, copy, generate files, or package.
- **Lifecycle/aggregate tasks**: represent a larger goal by depending on multiple other tasks.

For example, `compileJava` performs Java compilation. Meanwhile, `classes` typically aggregates the tasks needed to produce main classes. `build` is an aggregate task that connects packaging and verification tasks.

Therefore, invoking `build` is still invoking a task, even though most of the actual work is performed by other tasks in the graph. An aggregate task may have no actions of its own to process data.

## 2. Distinguishing Task Type, Task Instance, and Task Path

These three terms help identify a unit of work precisely.

### Task type

A **task type** is the class that describes the behavior and properties of a kind of task. For example:

| Task type | Role |
|---|---|
| **DefaultTask** | Base task type commonly used for custom tasks |
| **Copy** | Copies files according to configuration |
| **JavaCompile** | Compiles Java |
| **Test** | Runs tests |
| **Jar** | Creates a JAR |
| **Delete** | Deletes files or directories according to configuration |

The task type defines what a task can do and what properties it can use. Plugins typically register task instances based on these types.

### Task instance

A **task instance** is a specific task registered in a project. For example, a Java project may have a task named `compileJava` of type `JavaCompile`.

One type can be used to create multiple instances. For example, a build with multiple source sets or multiple projects can have multiple different compilation tasks.

You can read the relationship as follows:

~~~text
Task type: JavaCompile
       |
       +--> :app:compileJava
       |
       +--> :app:compileTestJava
       |
       +--> :library:compileJava
~~~

The tasks above may all use the `JavaCompile` type, yet they are different instances. Each instance has its own configuration, inputs, outputs, and position in the build.

### Task path

A **task path** is the identifier of a task across the entire build. It combines the project path with the task name.

| Task path | Meaning |
|---|---|
| **:compileJava** | The `compileJava` task in the root project |
| **:app:compileJava** | The `compileJava` task in the `app` project |
| **:library:compileJava** | The `compileJava` task in the `library` project |
| **:app:test** | The `test` task in the `app` project |

The leading colon represents the root of the build; subsequent segments identify the project and the task. In a multi-project build, a task name can repeat across multiple projects. The task path distinguishes them.

For example, two projects `app` and `library` both have a `test` task. Running:

~~~shell
./gradlew :app:test
~~~

selects the `test` task of the `app` project. Running:

~~~shell
./gradlew :library:test
~~~

selects the corresponding task in the `library` project.

If you invoke only the task name without a project path, Gradle may select tasks with the same name across multiple projects according to task selection rules. When you need to target a single unit of work precisely, use the full task path.

## 3. How to Find and Identify Tasks in a Build

When taking over an unfamiliar build, do not guess tasks based on file names or plugin names. Use Gradle to list tasks, inspect their details, and determine task paths.

### Listing the tasks of a build

~~~shell
./gradlew tasks
~~~

This command displays the tasks that are grouped and exposed to users in the build. Tasks are typically organized by groups such as Build, Verification, Help, or Documentation.

To view tasks that do not belong to the groups displayed by default as well:

~~~shell
./gradlew tasks --all
~~~

In a multi-project build, you can list the tasks of a specific project:

~~~shell
./gradlew :app:tasks --all
~~~

This command narrows the list down to the `app` project.

### Viewing details of a task

Once you know a task name, use the `help` task:

~~~shell
./gradlew help --task test
~~~

For a specific project:

~~~shell
./gradlew :app:help --task test
~~~

This information usually helps identify the task type, group, description, path, and usage. The displayed content depends on the task and Gradle version.

### Viewing the planned task graph

Use **--dry-run** to ask Gradle to display the tasks that will be scheduled without executing their normal actions:

~~~shell
./gradlew :app:test --dry-run
~~~

This is a useful way to see which dependent tasks a task pulls in. For example, requesting `:app:test` may bring tasks for compiling main source code, processing resources, compiling tests, and preparing the classpath into the graph.

`--dry-run` shows the planned graph under the current configuration; it does not prove that the tasks will succeed during actual execution.

### Using logs to understand running tasks

~~~shell
./gradlew :app:test --info
~~~

`--info` level logs provide additional information about configuration and execution. When you need a concise view of the output, you can use:

~~~shell
./gradlew :app:test --console=plain
~~~

Several questions should be answered when looking up a task:

1. Does the task belong to the root project or a subproject?
2. Which plugin created the task?
3. What is the task type?
4. Does the task have a group and description?
5. Does the task have its own actions or mainly orchestrate other tasks?
6. Which tasks does the task depend on?
7. What inputs does the task read and what outputs does it produce?
8. Is the task selected into the graph when running the current command?

It is not always necessary to answer all eight questions. For a familiar task like `test`, the task path and task graph may be enough. For a custom task or a failing task, you need to inspect its type, properties, and actions as well.

## 4. When Is a Task Configured and Executed?

A task participates in the Gradle build lifecycle, but **registration**, **configuration**, and **execution** are different activities.

### Task registration

Registering a task makes the task appear in the project's model. For example:

~~~groovy
tasks.register('sayHello') {
    group = 'help'
    description = 'Prints a greeting'
    doLast {
        println 'Hello from Gradle'
    }
}
~~~

This snippet registers a task named `sayHello`. The task has a group and description so it is easy to find in the task list. The action that prints the greeting is only performed when the task is selected into the graph and runs.

Registering a task does not mean the task runs immediately when the build script is read.

### Task configuration

Configuring a task means setting its properties, inputs, outputs, group, description, and behavior. For example:

~~~groovy
tasks.named('sayHello') {
    description = 'Prints a greeting from the build'
}
~~~

`tasks.named(...)` retrieves a provider for the already-registered task to configure it. This approach supports Gradle's deferred realization mechanism.

### Task execution

Only when a task is selected into the graph and Gradle enters the execution phase are the task's actions executed in order.

For example:

~~~shell
./gradlew sayHello
~~~

If you only run:

~~~shell
./gradlew tasks
~~~

the `sayHello` task may be listed, but the action that prints the greeting does not run. The `tasks` command only requests the task that lists tasks.

### Three milestones to distinguish

| Milestone | What happens | Does it run the main work? |
|---|---|---|
| Registration | The task is registered in the project | No |
| Configuration | The task's properties and behavior are set | Typically no |
| Execution | Task actions are executed when the task is in the graph | Yes, unless the task is skipped or has no actions to run |

Build scripts are evaluated during the configuration phase. Task actions run during the execution phase. A task can be registered and configured without being selected into the graph of the current command.

## 5. Task Actions: Where the Real Work Happens

A task can have one or more actions. An action is the piece of logic Gradle performs when the task runs.

For tasks declared directly in a build script, you can add actions using **doFirst** and **doLast**:

~~~groovy
tasks.register('showBuildSteps') {
    doFirst {
        println 'Starting task'
    }

    doLast {
        println 'Task work completed'
    }
}
~~~

`doFirst` adds an action to the beginning of the action chain; `doLast` adds an action to the end of the chain. Multiple actions can be added to the same task.

This approach works well for simple tasks, experiments, or short operations. For work with clear inputs/outputs that needs to be reused, you should create a dedicated task type.

### A task may have no actions of its own

An aggregate task may primarily declare `dependsOn` to connect other tasks:

~~~groovy
tasks.register('verifyAndPackage') {
    dependsOn 'test', 'jar'
}
~~~

When `verifyAndPackage` is run, Gradle brings `test` and `jar` along with their dependencies into the graph. The aggregate task acts as a common entry point.

This is still a valid task even though it does not directly read or write files. Its value lies in naming a goal and grouping related work.

### Conditions for skipping a task

A task can be configured not to execute under certain conditions:

~~~groovy
tasks.register('publishPreview') {
    onlyIf {
        project.hasProperty('preview')
    }

    doLast {
        println 'Publishing preview'
    }
}
~~~

In this example, the action only runs when the `preview` project property exists. If the `onlyIf` predicate returns `false`, Gradle skips the task.

In addition, a task can be disabled using the `enabled = false` property, have no sources to process, or be marked up-to-date/reuse outputs from the cache. Therefore, a task appearing in the graph does not mean its actions always run.

## 6. Inputs and Outputs Define a Task's Work

To understand what a task actually does, look at the data the task reads and the data the task produces.

- **Inputs** are data that affect the result, such as source files, configuration, version, or input strings.
- **Outputs** are results produced by the task, such as class files, JARs, reports, or generated directories.
- **Task actions** read inputs, perform processing, and produce outputs.

Example with a copy task:

~~~groovy
tasks.register('copyConfiguration', Copy) {
    from 'src/main/config'
    into layout.buildDirectory.dir('copied-config')
}
~~~

The `copyConfiguration` task has the contents of `src/main/config` as its input and the copied configuration directory under `build/copied-config` as its output.

When inputs/outputs are declared properly, Gradle can determine whether a task needs to run again. If the input data has not changed and the outputs are still valid, the task can be marked `UP-TO-DATE`. If a matching output exists in the build cache and the task meets cacheability requirements, Gradle can restore the output with status `FROM-CACHE`.

A task that does not fully declare its inputs/outputs limits up-to-date checking and safe use of the build cache. Gradle cannot reliably infer every file that arbitrary logic reads or writes.

### Inputs/outputs in a task type

For custom task types, properties can be marked with annotations so Gradle understands their roles:

| Annotation | Meaning |
|---|---|
| **@Input** | Simple input value that affects the result |
| **@InputFile** | A single input file |
| **@InputFiles** | Multiple input files |
| **@InputDirectory** | An input directory |
| **@OutputFile** | A single output file |
| **@OutputDirectory** | An output directory |
| **@Internal** | Internal property that does not participate in input/output fingerprinting |
| **@Optional** | The corresponding input/output may be omitted in supported cases |

Annotations must be placed on the appropriate property/getter of the task type. Declarations must accurately reflect the data that the action actually uses.

## 7. Creating a Simple Custom Task

When you need to add custom work to a project, you can register a task directly using the Gradle DSL.

For example:

~~~groovy
tasks.register('printEnvironment') {
    group = 'help'
    description = 'Prints the selected build environment'

    doLast {
        def environmentName = project.findProperty('environmentName') ?: 'local'
        println 'Build environment: ' + environmentName
    }
}
~~~

Run the task:

~~~shell
./gradlew printEnvironment
~~~

Pass a property:

~~~shell
./gradlew -PenvironmentName=staging printEnvironment
~~~

The build script can read the `environmentName` project property to select the appropriate configuration. For sensitive information, use your CI secret store or an appropriate credential management mechanism, and avoid writing passwords/tokens into source code or logs.

### When should you create a custom task type?

Consider a dedicated task type when:

- The work has many properties or needs to be configured across multiple projects.
- The work has inputs/outputs that need explicit declaration.
- It needs to be reused across multiple build scripts.
- You need control over up-to-date behavior or build caching.
- You want to separate execution logic from build script configuration.
- The work needs to be tested or packaged into a plugin.

A dedicated task type describes a kind of work; each project can register instances with different configurations.

## 8. Creating a Task Type with DefaultTask

With the Groovy DSL, you can define a class extending `DefaultTask`, declare properties, and add a method annotated with `@TaskAction`.

The following example creates a greeting file:

~~~groovy
import org.gradle.api.DefaultTask
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.Property
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.TaskAction

abstract class GenerateGreeting extends DefaultTask {
    @Input
    abstract Property<String> getGreeting()

    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void generate() {
        def destination = outputFile.get().asFile
        destination.parentFile.mkdirs()
        destination.text = greeting.get() + System.lineSeparator()
    }
}

tasks.register('generateGreeting', GenerateGreeting) {
    greeting.set('Hello from a typed Gradle task')
    outputFile.set(layout.buildDirectory.file('generated/greeting.txt'))
}
~~~

When running:

~~~shell
./gradlew generateGreeting
~~~

Gradle performs the following steps:

1. Creates the `generateGreeting` task instance from the `GenerateGreeting` type.
2. Configures the `greeting` property with the content to write.
3. Configures the output file under the build directory.
4. When the task is selected into the graph, invokes the `generate` method annotated with `@TaskAction`.
5. The action creates parent directories if needed and writes the content to the output file.

Here:

- **Property<String>** represents an input value that can be managed by Gradle.
- **RegularFileProperty** represents an output file.
- **@Input** lets Gradle recognize the greeting content as an input.
- **@OutputFile** lets Gradle recognize the generated file as an output.
- **@TaskAction** marks the method containing the execution work.

This is an example illustrating task type structure. In a real plugin, you must consider encoding handling, I/O errors, output determinism, temporary files, and cacheability requirements. Do not let an action depend on external data that is not declared as an input.

### Why use Gradle-managed properties?

Property types such as `Property<T>`, `DirectoryProperty`, and `RegularFileProperty` let Gradle manage values, support providers, defer computation, and connect the output of one task to the input of another.

For example, one task's output can be supplied to the next task via a provider instead of manually concatenating path strings. This makes data relationships clearer and helps Gradle understand dependencies between tasks.

## 9. Lazy Task Registration

Gradle provides two common sets of APIs for working with tasks:

| API | Purpose |
|---|---|
| **tasks.register(name, type)** | Registers a task and returns a `TaskProvider`; the task is created when needed |
| **tasks.named(name)** | Gets a provider for an already-registered task to configure/reference it |
| **tasks.create(name, type)** | Creates the task immediately; an eager approach generally less preferred in modern builds |
| **tasks.getByName(name)** | Gets the task instance and may cause the task to be realized immediately |

Example:

~~~groovy
def reportTask = tasks.register('generateReport') {
    group = 'verification'
    description = 'Generates a local report'

    doLast {
        println 'Report generated'
    }
}

tasks.register('showReportHint') {
    doLast {
        println 'Run generateReport to create the report'
    }
}
~~~

`tasks.register` returns a `TaskProvider`. The provider allows referencing the task without needing to instantiate the task object immediately.

When you need to configure a registered task:

~~~groovy
tasks.named('generateReport') {
    description = 'Generates the verification report'
}
~~~

Lazy registration helps the build avoid creating and configuring unnecessary tasks. This is especially beneficial in multi-project builds or builds with many plugins.

### configureEach

When you need to configure every task of a given type, you can use `configureEach`:

~~~groovy
tasks.withType(Test).configureEach {
    maxParallelForks = 2
}
~~~

This applies configuration to tasks of type `Test` when they are realized, while supporting configuration avoidance. It is usually better than iterating over and forcing creation of every task immediately during the configuration phase.

### Do not execute work during the configuration phase

A common design mistake is placing file reads/writes or external command execution directly inside the configuration block of a build script:

~~~groovy
println 'This runs while the project is being configured'
~~~

Configuration code is evaluated during the configuration phase, even when the task containing it is not selected. Actual work should be placed in a task action so Gradle only executes it when the task needs to run.

This makes builds more predictable, faster, and more compatible with the configuration cache. For custom tasks, avoid storing project state directly or accessing the Gradle model unsafely inside actions; pass needed data through task properties.

## 10. Task Dependencies and Ordering Relationships

Tasks can be linked together to form a task graph.

### dependsOn: execution dependency

`dependsOn` states that the current task requires other tasks to be executed first:

~~~groovy
tasks.register('packagePreview') {
    dependsOn tasks.named('test')
    dependsOn tasks.named('jar')
}
~~~

When `packagePreview` is requested, Gradle puts `test` and `jar` into the graph along with the tasks they depend on.

This relationship expresses that the required work must complete before the current task can be considered complete.

### mustRunAfter and shouldRunAfter: ordering constraints

`mustRunAfter` and `shouldRunAfter` adjust the order between tasks when both have been selected into the graph. They do not automatically add a missing task to the graph.

For example:

~~~groovy
tasks.named('integrationTest') {
    mustRunAfter tasks.named('test')
}
~~~

If both `test` and `integrationTest` are selected, Gradle schedules `integrationTest` to run after `test`. If only `integrationTest` is requested, this relationship does not automatically bring `test` into the graph.

`shouldRunAfter` is a softer constraint; Gradle may ignore it in some situations to resolve the graph.

### finalizedBy: finalizer task

`finalizedBy` registers a finalizer task that runs after the finalized task when that task executes. It is commonly used for cleanup, summarization, or collecting results:

~~~groovy
tasks.register('cleanupPreview') {
    doLast {
        println 'Cleanup completed'
    }
}

tasks.register('runPreview') {
    doLast {
        println 'Preview work completed'
    }
    finalizedBy 'cleanupPreview'
}
~~~

A finalizer task helps attach post-processing work to a main task. It must be designed carefully to avoid creating cycles or having cleanup delete outputs that need to be preserved.

### Quick comparison

| Relationship | Adds task to graph? | Role |
|---|---|---|
| **dependsOn** | Yes | Expresses execution dependency |
| **mustRunAfter** | No | Enforces ordering if both are selected |
| **shouldRunAfter** | No | Suggests ordering if both are selected |
| **finalizedBy** | Yes, when the finalized task runs | Runs finalization work |

Do not use an ordering relationship in place of a dependency. If task B truly needs the output of task A, express the appropriate data relationship or dependency so Gradle knows A must be executed.

## 11. The Task Graph and How a Unit of Work Is Selected

The **task graph** is the graph of tasks that Gradle needs to execute for a single build invocation. Gradle starts from the requested task, follows the appropriate dependency and finalizer relationships, and then orders the graph according to ordering constraints.

Example:

~~~text
                packagePreview
                 /          \
                v            v
              test           jar
                |             |
                v             v
          testClasses       classes
                |             |
                v             v
         compileTestJava  compileJava
                |
                v
          test dependencies
~~~

This is an illustrative diagram. A real graph may have more branches, such as processing resources, generating source code, formatting checks, or plugin-added tasks.

### From command to graph

Suppose you run:

~~~shell
./gradlew :app:build
~~~

You can trace the steps:

1. Gradle resolves the task path `:app:build`.
2. That task is looked up in the `app` project.
3. Gradle determines the task's dependencies, such as `assemble` and `check`.
4. Gradle continues expanding the graph with the dependencies of child tasks.
5. Ordering constraints and finalizers are applied.
6. Gradle executes eligible tasks according to the graph.

A task not in the graph for this command will not run simply because it exists in the project or is listed by `tasks --all`.

### The task graph is not a list of all tasks

A build may register hundreds of tasks, yet each command selects only a small subset. For example:

- **./gradlew :app:compileJava** selects the work needed to compile `app`'s Java code.
- **./gradlew :app:test** selects the work needed for `app`'s tests, including related compilation tasks.
- **./gradlew :app:build** selects `app`'s aggregate build target.
- **./gradlew tasks --all** lists tasks, which does not mean all of those tasks will execute.

This is why you must distinguish **tasks existing in the project** from **tasks selected into the task graph**.

## 12. Execution Outcomes and Task Statuses

After Gradle processes a task, the log or API may reflect the corresponding status.

| Status | Meaning |
|---|---|
| **Executed / SUCCESS** | The task executed its actions and completed successfully |
| **FAILED** | The task executed but encountered an error |
| **UP-TO-DATE** | Inputs/outputs did not change according to Gradle's checks, so re-running is unnecessary |
| **FROM-CACHE** | Matching output was restored from the build cache |
| **NO-SOURCE** | No input sources exist for the task to process |
| **SKIPPED** | The task was skipped due to a condition or configuration |

The display name in the console may differ from the representation in the API or across Gradle versions. For example, a succeeded task is typically shown as a task line with no special suffix; `UP-TO-DATE` and `FROM-CACHE` have their own suffixes.

Read the status together with the task path and log:

- **UP-TO-DATE** does not mean Gradle ignored the task. Gradle checked the task and determined the output is still valid.
- **FROM-CACHE** indicates the output was restored from cache rather than executing actions.
- **NO-SOURCE** may be a valid outcome if the task has no source files.
- **SKIPPED** requires inspecting the skip condition or related configuration.
- **FAILED** requires inspecting the exception and task path to identify which work failed.

One task can succeed while the overall build still fails because another task in the graph encountered an error. Therefore, when reading logs, find the first failing task and its relationship to the requested task.

## 13. How to Read a Task from a Build Script

When you see a task in a build script, trace the following components:

~~~groovy
tasks.register('generateIndex') {
    group = 'documentation'
    description = 'Generates an index file'

    inputs.files(fileTree('docs'))
    outputs.file(layout.buildDirectory.file('generated/index.txt'))

    doLast {
        def files = fileTree('docs').files.sort()
        def output = layout.buildDirectory.file('generated/index.txt').get().asFile
        output.parentFile.mkdirs()
        output.text = files.collect { it.name }.join(System.lineSeparator())
    }
}
~~~

You can analyze the `generateIndex` task as follows:

| Component | What to identify |
|---|---|
| Name | `generateIndex` |
| Project | The project containing the task registration snippet |
| Type | Default task when registered with a closure without specifying a type |
| Group | `documentation` |
| Description | Generates an index file |
| Input | Files in the `docs` directory |
| Output | The `build/generated/index.txt` file |
| Action | Gets the file list, sorts names, and writes to output |
| Execution condition | The task must be requested or pulled into the graph by a dependency |

This example illustrates how to identify a unit of work. In a real task, prefer managed input/output properties and explicit declarations; do not read the same input through multiple different mechanisms if you can use a declared property. If the task needs to be cached, ensure every factor affecting the output is accurately declared and the task satisfies cacheability requirements.

## 14. Common Misconceptions

| Common misconception | Correct understanding |
|---|---|
| A task type is the task itself | The type is the class describing behavior; a task instance is a specific unit of work |
| A task name is a globally unique build identifier | Task names can repeat across multiple projects; the task path identifies the exact location |
| Registering a task means the task has run | Registration only puts the task in the model; the task must be selected into the graph to execute |
| Every task directly processes files | Aggregate tasks may only orchestrate other tasks |
| `tasks --all` runs all tasks | This command lists tasks; it does not execute the entire list |
| `mustRunAfter` is equivalent to `dependsOn` | One only orders execution; the other creates an execution dependency |
| A task appearing in the graph always runs its actions | A task can be up-to-date, restored from cache, have no sources, or be skipped |
| All logic should be placed in the build script | Work logic should go in task actions or task types so it only runs when the task is executed |
| `tasks.create` and `tasks.register` are the same in creation timing | `register` supports lazy registration; `create` creates the task immediately |
| A task succeeding means the entire build succeeded | One task can succeed while another task in the graph fails |

## 15. Workflow for Identifying a Unit of Work

When you need to understand or investigate a task, you can follow this practical sequence:

1. **Identify the Gradle command**: which task the command invokes, and whether a project path is passed.
2. **Identify the task path**: find whether the task belongs to the root project or a subproject.
3. **Locate the task definition**: use `tasks --all` and `help --task`; find where the plugin or build script registers the task if needed.
4. **Identify the type**: default task, Gradle-provided task type, or custom task type.
5. **Read the configuration**: group, description, properties, inputs, outputs, and conditions.
6. **Read the actions**: determine the work actually performed.
7. **Trace dependencies**: see which tasks must run before it and which relationships only adjust ordering.
8. **Inspect the graph and status**: use `--dry-run`, `--info`, and task outcomes to understand behavior in a specific build run.

For example, with the command:

~~~shell
./gradlew :app:generateIndex --info
~~~

you need to identify the `generateIndex` task belonging to the `app` project, find where the task is registered, inspect its inputs/outputs and actions, and read the log to see whether the task ran or was marked up-to-date or skipped. If the task depends on other tasks, expand the investigation along the graph.

A unit of work is only fully understood when you know **which task it is, which project it belongs to, which type created it, which inputs/outputs it processes, what actions it has, and how it is brought into the graph**. That information forms the foundation for reading build scripts, predicting Gradle commands, and investigating execution failures.
