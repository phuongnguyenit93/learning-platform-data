# When Configuration Is Loaded and When Work Executes

In Gradle, a build command does not execute an entire build script in a "do work line by line as it reads" fashion. Gradle divides a build invocation into phases with distinct responsibilities. First, Gradle determines which projects belong to the build; next, it loads and configures build logic to know which tasks exist and how they relate; finally, Gradle executes the selected tasks.

This distinction is critical when writing `build.gradle` or plugins. A line of code placed directly at the top level of a build script usually runs during the configuration phase. Code inside `doLast` or a `@TaskAction` method is the task's actual work when execution occurs. Putting an operation in the wrong phase can slow down the build, cause unwanted side effects, read data too early, or prevent Gradle from utilizing caching.

This lesson explains when configuration is loaded, when tasks are created and configured, when the task graph is determined, and when actions actually run.

## 1. Three Main Phases of a Build

Gradle organizes the build lifecycle into three main phases:

1. **Initialization:** determines the build and participating projects.
2. **Configuration:** loads build scripts, applies plugins, creates/configures tasks, and determines relationships between them.
3. **Execution:** runs the required tasks according to the determined task graph.

~~~mermaid
flowchart TD
    A["Gradle Wrapper / Gradle CLI"] --> B["Initialization"]
    B --> C["Read settings and identify projects"]
    C --> D["Configuration"]
    D --> E["Load build scripts and plugins"]
    E --> F["Register and configure tasks"]
    F --> G["Determine task graph"]
    G --> H["Execution"]
    H --> I["Run task actions"]
    I --> J["Build result, outputs, and reports"]
~~~

You can remember the three phases with three questions:

| Phase | Question to Answer |
|---|---|
| Initialization | Which projects belong to the build? |
| Configuration | Which tasks are needed and how do they depend on each other? |
| Execution | What work do the selected tasks need to perform? |

For example, when running:

~~~bash
./gradlew :orders-service:build
~~~

Gradle needs to know where the `orders-service` project lives, which plugins apply to that project, which tasks the `build` task connects to, and finally execute the required tasks such as compile, test, or assemble under the active configuration.

Not every line of code in a build script is build work performed during the Execution phase. Many lines only describe or configure work for tasks that will run later.

## 2. Initialization: Gradle Determines the Build and Projects

The Initialization phase begins before Gradle configures projects. Gradle locates the build root, reads the settings script, and constructs the project model.

Key files involved in this phase typically include:

- `settings.gradle` or `settings.gradle.kts`.
- Plugin management and plugin repository settings.
- `include` or `includeBuild` statements declaring related projects/builds.
- Init scripts configured for the Gradle environment, if any.

Example settings script:

~~~groovy
rootProject.name = 'commerce-platform'

include 'orders-service'
include 'catalog-service'
include 'shared-library'
~~~

This declares the root project name and subprojects. It does not compile Java, run tests, or create JARs. It lets Gradle know the build structure so it can proceed with configuration.

With composite builds, `includeBuild` brings another standalone build into coordination with the current build. This is also structural build information, not an immediate request to execute every task in the included build.

### 2.1. Initialization Is Not the Place for Task Logic

A settings script may contain logic to select projects, configure plugin resolution, or adjust build structure. However, do not turn the settings script into a place to compile, read/write application data, or run operations with per-task side effects.

For example, the following belongs to build structure responsibility:

~~~groovy
include 'orders-service'
include 'shared-library'
~~~

Meanwhile, compiling sources belongs to the compile task in the appropriate project. Separating responsibilities properly helps Gradle understand the build structure before determining what work needs to run.

## 3. Configuration: Loading Build Logic and Describing Work

After Initialization, Gradle moves to Configuration. This is when Gradle evaluates build scripts for projects that need configuration, applies plugins, creates extensions, registers tasks, sets up dependencies, and establishes other rules.

Example:

~~~groovy
plugins {
    id 'java'
}

group = 'com.example'
version = '1.0.0'

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.0'
}

tasks.test {
    useJUnitPlatform()
}
~~~

These lines describe how the project is configured:

- Apply the Java plugin.
- Set group and version.
- Declare the repository.
- Declare dependencies.
- Configure the `test` task to use JUnit Platform.

They do not immediately run all tests at the declaration site. They prepare the model so Gradle knows what configuration the `test` task must use when it executes.

### 3.1. Top-Level Code in a Build Script Runs During Configuration

Consider the example:

~~~groovy
println 'Evaluating orders-service build script'

tasks.register('showMessage') {
    doLast {
        println 'Hello from task execution'
    }
}

println 'Finished configuring orders-service'
~~~

When the project is configured and the `showMessage` task is run, the general order can be observed:

~~~text
Evaluating orders-service build script
Finished configuring orders-service
Hello from task execution
~~~

The two top-level `println` calls are build script code, so they run when the script is evaluated during Configuration. The `println` inside `doLast` is a task action, so it runs during Execution if the task is selected and not skipped.

This is the core distinction:

| Code Location | Typical Execution Time | Role |
|---|---|---|
| Code directly at top level of build script | Configuration | Sets up project/build model |
| Configuration content inside plugin or extension | Configuration | Describes build behavior |
| Task configuration closure | When the task is configured/realized | Configures the task |
| `doFirst` / `doLast` | Execution | Performs task action |
| `@TaskAction` method | Execution | Performs main logic of a custom task |

A task configuration closure does not automatically equate to a task action. Content inside a configuration closure sets task properties, inputs, outputs, or actions. To perform work when the task runs, place code in an appropriate action.

### 3.2. Configuring Dependencies Does Not Mean Dependencies Are Immediately Used

The declaration:

~~~groovy
dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
~~~

adds the dependency into Gradle's configuration model. Resolving a configuration and downloading artifacts may occur when that configuration is consumed by a task or other logic. Do not assume that merely declaring a dependency in the build script means all libraries have already been downloaded and placed on every classpath.

Gradle uses dependency configurations to separate purposes such as compile, runtime, and test. Tasks consuming the appropriate configuration determine which dependencies are needed for their work.

## 4. Execution: When Tasks Actually Do Work

After Configuration, Gradle determines the task graph for the current build request. The task graph consists of directly requested tasks and those required through dependency relationships.

Example:

~~~bash
./gradlew :orders-service:build
~~~

The `build` task is the requested task. With the Java plugin, the `build` lifecycle task typically links to verification and assembly steps. The task graph may contain tasks such as:

~~~text
:orders-service:compileJava
:orders-service:processResources
:orders-service:classes
:orders-service:compileTestJava
:orders-service:processTestResources
:orders-service:test
:orders-service:jar
:orders-service:check
:orders-service:assemble
:orders-service:build
~~~

The actual list depends on plugins and configuration. Gradle orders them according to dependency relationships and ordering constraints.

During Execution, Gradle checks task status and runs necessary actions. A task may:

- Execute its action because outputs need to be created or updated.
- Be marked `UP-TO-DATE` because inputs/outputs have not changed according to the task model.
- Restore outputs from the build cache (`FROM-CACHE`).
- Be skipped due to a condition.
- Have no matching sources (`NO-SOURCE`).
- Fail (`FAILED`).

Therefore, Execution does not mean every task in the graph runs its action. Gradle may determine that outputs are already valid and skip re-execution.

### 4.1. Where Do Task Actions Run?

For tasks written in the DSL, actions can be declared as:

~~~groovy
tasks.register('generateGreeting') {
    doLast {
        println 'Generating greeting...'
        def output = layout.buildDirectory.file('generated/greeting.txt').get().asFile
        output.parentFile.mkdirs()
        output.text = 'Hello Gradle'
    }
}
~~~

The closure inside `doLast` is the work executed when the task runs. If the task is not selected, this closure does not run. If the task is skipped or outputs are reused through an appropriate mechanism, the action may also not be invoked.

A task can have multiple actions. `doFirst` adds an action that runs before existing actions, while `doLast` adds an action at the end. Both are task actions in Execution, distinct from configuration code outside.

### 4.2. Custom Tasks with `@TaskAction`

When you need to encapsulate build logic into a task with clear inputs/outputs, you can define a task type:

~~~groovy
abstract class GenerateGreeting extends DefaultTask {
    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @Input
    abstract Property<String> getMessage()

    @TaskAction
    void generate() {
        def file = outputFile.get().asFile
        file.parentFile.mkdirs()
        file.text = message.get()
    }
}

tasks.register('generateGreeting', GenerateGreeting) {
    outputFile.set(layout.buildDirectory.file('generated/greeting.txt'))
    message.set('Hello from a custom task')
}
~~~

In this example:

- The task class defines input and output properties.
- The closure in `tasks.register` configures the task.
- The `generate()` method is annotated with `@TaskAction`.
- Gradle calls that method when the task actually executes.

Declaring inputs/outputs helps Gradle understand what data the task reads and which files it produces. This is the foundation for incremental builds and the build cache to work correctly.

## 5. Task Registration, Task Configuration, and Task Execution Are Three Different Things

When reading a Gradle build script, distinguish three activities:

1. **Registration:** informing Gradle that a task with a specific name and type exists.
2. **Configuration:** setting up the task's properties and behavior.
3. **Execution:** running the task's actions when the task is selected and needs to execute.

Example:

~~~groovy
def greetingTask = tasks.register('greet') {
    group = 'help'
    description = 'Prints a greeting'
    doLast {
        println 'Hello'
    }
}
~~~

`tasks.register` registers a task lazily. Gradle returns a `TaskProvider` to reference the task without necessarily creating/realizing the task object at registration time.

A task only runs when it is included in the task graph and needs execution. Registering a task does not mean the task has run.

### 5.1. `tasks.register` and `tasks.create`

These two APIs behave differently:

| API | Behavior | When Appropriate |
|---|---|---|
| `tasks.register("name")` | Registers the task lazily via `TaskProvider` | Preferred approach in modern build logic |
| `tasks.create("name")` | Creates and realizes the task immediately | Only used when eager creation is needed or for legacy API compatibility |

Lazy example:

~~~groovy
def packageTask = tasks.register('packageDistribution') {
    doLast {
        println 'Packaging distribution'
    }
}
~~~

Eager example:

~~~groovy
def packageTask = tasks.create('packageDistribution') {
    doLast {
        println 'Packaging distribution'
    }
}
~~~

Both examples define an action; neither executes the action immediately merely because the task was registered/created. The difference lies in when the task object is realized and the configuration cost.

In builds with many projects and many tasks, lazy registration helps Gradle avoid configuring unnecessary tasks when they are not used. This is an important part of configuration avoidance.

### 5.2. `tasks.named` References an Already-Registered Task

If a task already exists, it can be configured via `tasks.named`:

~~~groovy
tasks.named('test') {
    useJUnitPlatform()
}
~~~

This obtains a lazy reference to the task named `test`. It is generally preferred over retrieving the task object directly when the goal is simply to configure the task.

For newly registered tasks, you can use `TaskProvider` to wire relationships or configure further:

~~~groovy
def generateTask = tasks.register('generateMetadata') {
    doLast {
        println 'Generate metadata'
    }
}

tasks.register('packageMetadata') {
    dependsOn(generateTask)
    doLast {
        println 'Package metadata'
    }
}
~~~

The `packageMetadata` task depends on `generateMetadata`. When running the package task, Gradle includes the metadata generation task in the graph and ensures the dependency runs first according to the task relationship.

## 6. The Task Graph Is Determined Before Execution

The task graph is the set of tasks to execute for the current invocation along with their dependency and ordering relationships. Gradle must know the graph before starting to run task actions.

Example:

~~~groovy
tasks.register('prepare') {
    doLast {
        println 'Prepare inputs'
    }
}

tasks.register('compileCustom') {
    dependsOn('prepare')
    doLast {
        println 'Compile custom sources'
    }
}

tasks.register('packageCustom') {
    dependsOn('compileCustom')
    doLast {
        println 'Package custom output'
    }
}
~~~

If we invoke:

~~~bash
./gradlew packageCustom
~~~

Gradle determines a graph containing `prepare`, `compileCustom`, and `packageCustom`. The `dependsOn` relationship brings the depended-on task into the graph and ensures it executes before the task that depends on it.

Three concepts should be distinguished:

- `dependsOn` creates a dependency relationship: the target task must participate in the graph.
- `mustRunAfter` enforces ordering if both tasks are already in the graph, but by itself does not add a missing task.
- `shouldRunAfter` provides a soft ordering hint when appropriate; it also does not add tasks to the graph.

Example:

~~~groovy
tasks.named('packageCustom') {
    mustRunAfter('verifyCustom')
}
~~~

This snippet does not guarantee that `verifyCustom` will run when only `packageCustom` is invoked. To require verification to participate in the graph, declare a dependency or use an appropriate lifecycle task.

Finalizer tasks can also be configured with `finalizedBy` to run a task after the finalized task, such as cleaning up test resources. Finalizers have their own rules and should be used carefully to ensure proper cleanup even when the primary task fails.

## 7. Lazy Configuration and the Provider API

Gradle encourages a lazy model so values are only configured and retrieved when needed. APIs such as `TaskProvider` and `Provider` let you describe a value that will be supplied later without resolving it immediately.

Example:

~~~groovy
def targetName = providers.gradleProperty('targetName')
    .orElse('local')

tasks.register('showTarget') {
    doLast {
        println 'Target: ' + targetName.get()
    }
}
~~~

`providers.gradleProperty` creates a `Provider` for a Gradle property. `orElse` provides a default value if the property is not passed. The value is retrieved with `get()` inside the task action, so consuming the value happens when the task runs.

You can invoke:

~~~bash
./gradlew showTarget -PtargetName=staging
~~~

The result will use `staging`. If no property is passed, the default `local` is used.

### 7.1. Reading Values Early Can Defeat Laziness

Consider the example:

~~~groovy
def targetName = providers.gradleProperty('targetName').orElse('local').get()

tasks.register('showTarget') {
    doLast {
        println 'Target: ' + targetName
    }
}
~~~

Here, `get()` is called directly when the build script is evaluated. The value is resolved during Configuration. This can be appropriate if project configuration truly needs to make an immediate decision based on that value, but it should not be done if the value is only needed when the task executes.

Reading values too early can cause build logic to:

- Read data unnecessary for the invoked task.
- Make configuration depend on environment state.
- Create extra work during Configuration.
- Reduce reusability of the configuration cache.
- Make it harder to separate task inputs from external state.

A useful principle: keep values as `Provider` or `Property` as long as practical; only resolve them when there is a clear reason and in the phase where they are needed.

### 7.2. Providers for Environment Variables

Gradle provides an API to read environment variables:

~~~groovy
def deployRegion = providers.environmentVariable('DEPLOY_REGION')
    .orElse('local')

tasks.register('showRegion') {
    doLast {
        println 'Deploy region: ' + deployRegion.get()
    }
}
~~~

The `Provider` describes the value source. Calling `get()` at the top level resolves the value during Configuration. Keeping the `Provider` and consuming it in the task action reads the value when the task action runs.

For tasks that need an environment variable as an input, declare it as a task input property. That lets Gradle know which values affect outputs and supports more accurate up-to-date checking.

Do not read the entire environment and let tasks implicitly depend on many undocumented variables. Identify explicitly which variables are actual inputs.

## 8. Which Operations Belong in Configuration vs. Execution?

A practical division:

| Work | Appropriate Phase | Reason |
|---|---|---|
| Setting project group/version | Configuration | Project metadata |
| Applying plugins | Configuration | Plugins add models and tasks |
| Declaring dependencies | Configuration | Describes the dependency graph |
| Registering tasks and configuring properties | Configuration | Prepares the task model |
| Defining task dependencies | Configuration / task graph | Gradle needs the graph before running |
| Compiling Java | Execution | Work of the compile task |
| Running tests | Execution | Action of the test task |
| Generating output files | Execution | Produces outputs from task inputs |
| Packaging JARs | Execution | Produces artifacts |
| Uploading/publishing artifacts | Execution of appropriate task/job | Has side effects requiring explicit conditions |
| Deleting outputs in `clean` task | Execution | Action of the clean task |

Not every API called during Configuration is wrong. Configuration is specifically where the build is described. The issue is avoiding heavy work or side effects that do not belong to configuration responsibilities during this phase.

### 8.1. Things to Avoid at the Top Level of Build Scripts

Bad example:

~~~groovy
// Running a system command immediately when the build script is evaluated
def result = 'git rev-parse HEAD'.execute().text.trim()

// Reading a large file immediately during Configuration
def schemaText = file('schema.json').text

// Calling a network endpoint immediately during Configuration
def remoteConfig = new URL('https://example.invalid/config').text
~~~

These snippets run processes, read files, or access the network directly during Configuration. They can execute in invocations that do not need the corresponding task, prolong configuration time, make results depend on external state, and hinder the configuration cache.

If that data is genuinely a task input, move the read/processing into a task action and declare the corresponding input. If the data must determine project configuration, consider a well-managed, stable configuration source compatible with the configuration cache.

### 8.2. Do Not Use `afterEvaluate` to Defer Every Problem

`afterEvaluate` registers a callback that runs after the project is evaluated during Configuration. It is still a configuration-phase mechanism, not a task action in Execution.

Example:

~~~groovy
afterEvaluate {
    println 'Project evaluation finished'
}
~~~

This snippet does not wait until tasks run. It simply runs after project evaluation finishes. Overusing `afterEvaluate` can make configuration order hard to follow, create cross-project coupling, and hinder compatibility with the configuration cache or newer configuration models.

In many cases, you can use the Provider API, appropriate plugin callbacks, or lazy configuration instead of relying on global post-evaluation callbacks.

## 9. Task Execution Conditions Also Have Their Own Timing

Some APIs do not decide project configuration, but instead check conditions right before a task action runs.

Example:

~~~groovy
tasks.register('publishArtifact') {
    onlyIf {
        providers.gradleProperty('publish').orNull == 'true'
    }

    doLast {
        println 'Publishing artifact'
    }
}
~~~

`onlyIf` checks the execution condition of the task. If the condition is not satisfied, the task is skipped and the `doLast` action does not run.

Another approach is configuring the task's `enabled` property. Setting `enabled = false` during Configuration disables the task by configuration. Distinguish deciding whether a task is allowed to run from performing the work inside the task.

For complex conditional logic, avoid network access or side effects inside predicates. Design conditions from known, observable inputs compatible with Gradle's requirements.

## 10. How Does the Configuration Cache Affect When Configuration Loads?

The configuration cache allows Gradle to store the results of the configuration phase and reuse them in subsequent invocations when conditions match. When the cache is used, Gradle can skip re-evaluating build scripts, restore the stored model, and proceed directly to Execution.

Example:

~~~bash
./gradlew :orders-service:build --configuration-cache
~~~

On the first run, Gradle performs Configuration and can save the configuration cache if the build logic is compatible. On subsequent runs with the same request and unchanged configuration inputs, Gradle can reuse the cache.

This explains why arbitrary side effects must not be placed at the top level of build scripts. If a build script sends a network request, writes a file, or reads unmanaged state during Configuration, reusing the cached configuration can cause behavior to diverge from expectations.

For better compatibility with the configuration cache:

- Keep build scripts focused on describing projects and tasks.
- Put execution work inside task actions.
- Declare task inputs and outputs explicitly.
- Avoid directly accessing `Gradle` or `Project` objects from task actions in unsupported ways.
- Avoid using mutable global or static state to pass data between tasks.
- Use `Provider`/`Property` and Gradle-supported APIs.
- Inspect configuration cache diagnostics when running builds with the option enabled.

The configuration cache is not the build cache. The configuration cache stores build configuration results; the build cache stores reusable task outputs. The two mechanisms serve different phases.

| Mechanism | What Does It Reuse? | Related Phase |
|---|---|---|
| Configuration cache | Configuration results / task graph for matching invocations | Configuration |
| Build cache | Outputs of cacheable tasks | Execution |
| Up-to-date checking | Existing outputs when inputs/outputs are unchanged | Deciding whether a task needs to run in Execution |

## 11. How to Observe Configuration and Execution Timing

Simple logging can help reveal which phase code runs in.

~~~groovy
println 'CONFIGURATION: build script is being evaluated'

tasks.register('phaseDemo') {
    println 'TASK CONFIGURATION: task is being configured'

    doFirst {
        println 'EXECUTION: first task action'
    }

    doLast {
        println 'EXECUTION: last task action'
    }
}
~~~

The `TASK CONFIGURATION` line only appears when the task is realized and its configuration closure is applied. For lazily registered tasks, this moment may happen later than when the script is evaluated, or the task may not be realized at all if unneeded.

To observe the task graph:

~~~bash
./gradlew :orders-service:build --dry-run
~~~

`--dry-run` displays the planned tasks without running task actions. Gradle still has to perform the steps needed to configure the build and determine the graph. Thus, if top-level build script code prints logs or has side effects, they can still occur during a dry run.

For more detailed logs:

~~~bash
./gradlew :orders-service:build --info
~~~

You can enable the configuration cache to observe storing and reusing configuration:

~~~bash
./gradlew :orders-service:build --configuration-cache
~~~

When reading logs, distinguish messages from the build script, messages when tasks are configured, and messages from task actions. They can appear in the same terminal output while belonging to different phases.

## 12. Comprehensive Example: A File-Generating Task

Suppose a project needs to generate a metadata file from a Gradle property. We want:

- A default value of `local`.
- Users to be able to pass another value with `-PtargetName=...`.
- The output file to reside in the build directory.
- The task to create the file only when the task is invoked.
- Gradle to know the inputs and outputs to evaluate the task.

Example task:

~~~groovy
abstract class GenerateTargetMetadata extends DefaultTask {
    @Input
    abstract Property<String> getTargetName()

    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void generate() {
        def output = outputFile.get().asFile
        output.parentFile.mkdirs()
        output.text = 'target=' + targetName.get() + '\n'
        logger.lifecycle('Generated metadata for ' + targetName.get())
    }
}

tasks.register('generateTargetMetadata', GenerateTargetMetadata) {
    targetName.convention(
        providers.gradleProperty('targetName').orElse('local')
    )
    outputFile.set(
        layout.buildDirectory.file('generated/metadata/target.properties')
    )
}
~~~

When running:

~~~bash
./gradlew generateTargetMetadata -PtargetName=staging
~~~

General progression:

1. Initialization identifies the build and projects.
2. Configuration applies plugins and registers the `generateTargetMetadata` task.
3. Gradle builds the task graph from the command-line request.
4. Gradle determines whether the task needs to execute or if outputs can be reused.
5. If the task needs to run, `@TaskAction` performs the file write.
6. The output file appears in the project's build directory.

If another task is run that does not depend on `generateTargetMetadata`, this task does not need to execute. Thanks to lazy registration and declared inputs/outputs, the build does not have to generate the metadata file on every invocation.

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Reading a build script means tasks have run | Build scripts are normally evaluated during Configuration to build the build model |
| Top-level code in `build.gradle` runs when tasks execute | That code normally runs during Configuration |
| The closure of `tasks.register` is a task action | That closure configures the task; actions must live in `doLast`, `doFirst`, or `@TaskAction` |
| Registering a task means the task will run | A task only runs if included in the graph and needing execution |
| `dependsOn` only orders tasks | It creates a dependency relationship and brings required tasks into the graph |
| `mustRunAfter` adds a task to the graph | It only enforces ordering if both tasks are already in the graph |
| `--dry-run` skips Configuration | Gradle still must configure the build and determine the task graph |
| `clean` forces every task to re-execute | The build cache or other mechanisms can still reuse outputs |
| `afterEvaluate` is a way to run logic during Execution | It still belongs to Configuration |
| Configuration cache and build cache are the same | One reuses configuration, the other reuses task outputs |

## 14. Checklist for Determining Execution Timing

When writing or reading build logic, ask yourself:

- [ ] Is this code describing project configuration or performing work?
- [ ] Does top-level code unnecessarily read files, invoke processes, or access the network?
- [ ] Are tasks registered lazily with `tasks.register` where appropriate?
- [ ] Is a task configuration closure being confused with a task action?
- [ ] Is file generation/compilation/testing/packaging placed inside an appropriate task action?
- [ ] Does the task declare inputs/outputs so Gradle understands its effects?
- [ ] Do task relationships use `dependsOn`, `mustRunAfter`, and `finalizedBy` for the right purposes?
- [ ] Are values from Gradle properties or the environment resolved too early?
- [ ] Is the configuration logic compatible with the configuration cache?
- [ ] Have `--dry-run`, `--info`, or `--configuration-cache` been used to observe behavior when needed?

## Conclusion

Gradle loads configuration and executes work in distinct phases. Initialization identifies the build and projects; Configuration evaluates build scripts, applies plugins, registers/configures tasks, and determines the task graph; Execution runs actions of the selected tasks that need to execute.

Top-level code in a build script generally belongs to Configuration. Task configuration closures set properties and behavior; `doFirst`, `doLast`, and `@TaskAction` are where task work actually takes place. Maintaining this boundary makes build logic clearer, task configuration lazily effective, inputs/outputs explicit, and gives the configuration cache a solid chance to work well.
