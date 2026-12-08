# Build Lifecycle and Its Relationship with Concrete Tasks

A single build typically consists of multiple sequential or interdependent tasks: preparing configuration, resolving libraries, processing resources, compiling main code, compiling test code, running tests, and packaging artifacts. Build tools organize those tasks into a process that can be re-run via commands or automated on CI.

To understand a build process, it is necessary to distinguish two usages of the concept **build lifecycle**. At the software process level, the lifecycle describes the stages from source code to a verified or released artifact. At the tool level, Gradle has phases for processing a build invocation and a task graph; Maven has lifecycles with phases bound to plugin goals. These concepts are related, though not synonymous.

## 1. The Build Lifecycle at the Process Level

A typical Java build process can be described as follows:

```mermaid
flowchart TD
    A["Source code, resources, and configuration"] --> B["Prepare environment and dependencies"]
    B --> C["Generate code and process resources"]
    C --> D["Compile main code"]
    D --> E["Compile test code"]
    E --> F["Run tests and checks"]
    F --> G["Package artifact"]
    G --> H["Verify and store/release"]
```

This is a generalized model. A project may skip the code generation step, or add static analysis, security checks, integration tests, or produce multiple types of artifacts. Certain tasks can run in parallel when they do not depend on one another.

| Stage | Common tasks | Expected output |
|---|---|---|
| Preparation | Read configuration, select JDK, resolve plugins and dependencies | Ready environment and classpath |
| Code generation and resource processing | Generate sources from schemas, copy or process resources | Input sources and resources for subsequent steps |
| Main code compilation | Invoke the Java compiler with sources, classpath, and compiler options | Bytecode of the application or library |
| Test code compilation | Compile test sources with the test classpath | Test bytecode |
| Testing and checks | Run unit tests, integration tests, code analysis, or configuration checks | Reports and check statuses |
| Packaging | Bundle bytecode, resources, and metadata | JAR, WAR, or another artifact |
| Verification and release | Inspect artifacts, install to a repository, or publish | Artifact accepted for the next step |

Not every build command runs through the entire process. For instance, a command that only compiles main code can stop after the compile step. An aggregate build command typically requests more groups of tasks. Therefore, when reading a command, identify precisely which steps it requests.

## 2. The Lifecycle of a Gradle Build Run

Gradle processes a build invocation through three main phases: **initialization**, **configuration**, and **execution**. These are the phases Gradle uses to understand the build and perform the requested tasks.

```mermaid
flowchart TD
    CMD["User invokes ./gradlew build"] --> INIT["1. Initialization"]
    INIT --> SETTINGS["Read settings and identify projects"]
    SETTINGS --> CONFIG["2. Configuration"]
    CONFIG --> SCRIPTS["Evaluate build scripts, plugins, and configuration"]
    SCRIPTS --> GRAPH["Build the task graph to execute"]
    GRAPH --> EXEC["3. Execution"]
    EXEC --> TASKS["Execute tasks according to dependencies and ordering"]
    TASKS --> RESULT["Build result, logs, and artifacts"]
```

### 2.1. Initialization — Identifying the Build and Projects

During initialization, Gradle determines which build is being run and which projects participate in the build. It reads the settings script (`settings.gradle` or `settings.gradle.kts`) to learn the root project, subprojects, and build-level settings.

For example, a multi-project build might declare:

```groovy
rootProject.name = 'shop'

include 'app', 'domain', 'infrastructure'
```

Gradle identifies the root project `shop` and three subprojects `:app`, `:domain`, and `:infrastructure`. If settings map a project path to a different physical directory, Gradle also resolves that location during this process.

Initialization neither compiles Java nor runs tests. It establishes the build scope so Gradle knows which projects need to be configured.

### 2.2. Configuration — Configuring Projects and Building the Task Graph

During configuration, Gradle evaluates the build scripts of the projects that need to be configured, applies plugins, creates extensions, and declares tasks along with the relationships between them. Afterward, Gradle determines the task graph to execute for the current request.

For example, the build script:

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.3'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

When configuring the project, Gradle applies the Java plugin, sets up the plugin's configurations and tasks, reads dependency declarations, and configures tests. Dependency resolution may take place when information or artifacts are needed for a configuration/task; one should not assume that every dependency is always downloaded completely right as configuration begins.

The task graph is a directed graph representing the tasks that must be included in the run and the ordering constraints among them. Gradle uses this graph to know which task must run before which task. If two tasks are independent, they can be executed in parallel when build configuration and execution conditions permit.

### 2.3. Execution — Executing the Selected Tasks

Once the task graph is determined, Gradle executes the tasks according to dependency and ordering relationships. A task may invoke the compiler, copy resources, run a test framework, create a JAR, or perform a custom piece of work.

During this phase, Gradle also evaluates task states based on inputs/outputs and incremental build or build cache mechanisms. Depending on conditions, a task may execute, be skipped because it has no sources, be marked up-to-date, or have its results retrieved from cache.

If a task fails, Gradle records the failure and decides whether to continue or stop related tasks based on configuration and relationships in the graph. Tasks that are no longer eligible to run may be skipped. The final outcome indicates whether the build succeeded or failed and provides logs for investigation.

## 3. A Task Is Gradle's Unit of Work

In Gradle, a **task** is a unit of work that can be requested for execution. For example, `compileJava` compiles main code, `processResources` processes resources, `test` runs tests, and `jar` packages a JAR.

A task can have:

- **Inputs**: source code, configuration files, classpath, compiler options, or other data affecting the outcome.
- **Outputs**: bytecode, reports, processed resource files, JARs, or generated files.
- **Actions**: the actual actions performed when the task runs.
- **Dependencies and ordering rules**: relationships with other tasks.

Not every task has the same structure. An aggregate task may primarily pull other tasks into the graph without producing files itself. A compilation task has explicit inputs and outputs. A custom task can be written to generate code or produce reports.

### 3.1. The `dependsOn` Relationship

`dependsOn` declares that this task requires another task to finish before it can execute. This relationship also pulls the dependent task into the graph if the target task is requested.

For example:

```groovy
tasks.register('prepareReport') {
    doLast {
        println 'Preparing report input'
    }
}

tasks.register('generateReport') {
    dependsOn 'prepareReport'

    doLast {
        println 'Generating report'
    }
}
```

When invoking:

```bash
./gradlew generateReport
```

Gradle includes both `prepareReport` and `generateReport` in the graph. `prepareReport` must complete before `generateReport` because this is a true dependency.

### 3.2. `mustRunAfter` and `shouldRunAfter`

Ordering rules specify relative order when the related tasks have already been included in the graph. They do not have the same meaning as `dependsOn`.

```groovy
tasks.named('publishReport') {
    mustRunAfter 'generateReport'
}
```

If both `generateReport` and `publishReport` are requested in the same run, `mustRunAfter` requires `generateReport` to precede `publishReport`. However, invoking `publishReport` alone does not automatically pull `generateReport` into the graph.

`shouldRunAfter` also suggests an order when both tasks are scheduled, but it is a soft constraint and can be ignored in certain cases, such as to avoid cycles or during parallel execution.

| Mechanism | Pulls the other task into the graph? | Meaning |
|---|---|---|
| `dependsOn` | Yes | The dependency task must execute before the current task. |
| `mustRunAfter` | No | If both are already scheduled, the current task must run after the named task. |
| `shouldRunAfter` | No | If possible, prefer running the current task after the named task. |
| `finalizedBy` | Yes, as a finalizer | Schedules a cleanup or completion task after the finalized task. |

### 3.3. `finalizedBy` — Work After a Task Completes

Some work needs to run after a main task, such as cleaning up temporary resources or stopping a test service. A finalizer can be used:

```groovy
tasks.register('stopTestService') {
    doLast {
        println 'Stopping test service'
    }
}

tasks.named('integrationTest') {
    finalizedBy 'stopTestService'
}
```

When `integrationTest` is scheduled, Gradle also schedules the corresponding finalizer. The finalizer runs after the finalized task, even when the main task finishes with an error in situations where Gradle can still run the finalizer. This is a useful cleanup mechanism, but cleanup logic needs to be designed to be safe when the main task partially fails.

## 4. Common Tasks of the Gradle Java Plugin

When the Java plugin is applied, Gradle creates a standard set of source sets, configurations, and tasks. These tasks are wired together to form a compilation, testing, and packaging workflow.

| Task | Role |
|---|---|
| `compileJava` | Compiles Java code in the `main` source set. |
| `processResources` | Copies and processes resources of the `main` source set. |
| `classes` | Aggregates the work needed to produce main code outputs, typically depending on `compileJava` and `processResources`. |
| `compileTestJava` | Compiles Java code of the `test` source set. |
| `processTestResources` | Processes test resources. |
| `testClasses` | Prepares test code and resource outputs. |
| `test` | Runs configured tests. |
| `jar` | Packages main code outputs into a JAR. |
| `check` | Groups quality verification tasks, including `test` in the default Java plugin configuration. |
| `assemble` | Groups tasks that produce distributable artifacts, typically including `jar`. |
| `build` | Aggregate task connecting the verification group (`check`) and artifact creation (`assemble`). |

A simplified graph can be visualized as follows:

```text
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
```

These are the generalized relationships of the standard Java plugin, not an exhaustive list of every task in a project. Other plugins, additional source sets, or custom configurations can add tasks and dependencies. Some tasks are shared by multiple branches yet only need to execute once within the same graph.

### 4.1. Aggregate Tasks and Tasks That Perform Work

`build`, `check`, and `assemble` are typically regarded as aggregate tasks because they connect groups of work. `compileJava`, `test`, and `jar` perform more specific work.

This separation allows users to choose the scope to run:

```bash
# Compile main code only
./gradlew compileJava

# Run tests
./gradlew test

# Create artifacts
./gradlew assemble

# Run configured checks
./gradlew check

# Execute the aggregate build process
./gradlew build
```

An aggregate task does not necessarily perform all the work itself. It may primarily depend on subtasks. Therefore, when you want to know what `build` does in a specific project, inspect the task graph and applied plugins.

### 4.2. `clean` Is Not Automatically Part of `build`

The Java plugin provides the `clean` task through related foundational plugins. This task deletes build outputs according to configuration. When invoked on its own:

```bash
./gradlew clean
```

Gradle clears old build results. Calling:

```bash
./gradlew build
```

does not mean `clean` always runs beforehand. If you need to request cleaning outputs and rebuilding in the same run, the commonly used command is:

```bash
./gradlew clean build
```

Observe the task execution log or a dry run to confirm the order and which tasks are actually scheduled. In custom configurations, additional ordering rules and dependencies can affect the graph.

## 5. Maven Lifecycle: Phases and Plugin Goals

Maven organizes the build process using **lifecycles** with a defined order of phases. Each phase can have one or more plugin goals bound to it. When invoking a phase, Maven runs the phases preceding it in the same lifecycle and then executes the bound goals.

Maven has common built-in lifecycles:

- `default`: handles validating, compiling, testing, packaging, verifying, installing, and deploying artifacts.
- `clean`: clears outputs from a previous build.
- `site`: generates a project site or documentation.

### 5.1. Representative Phases of the Default Lifecycle

Commonly encountered phases in order:

| Phase | General meaning |
|---|---|
| `validate` | Checks that the project is valid and has all necessary information. |
| `initialize` | Initializes state or properties needed for the build. |
| `generate-sources` | Generates source code if configured by the project. |
| `process-sources` | Processes source code prior to compilation. |
| `generate-resources` | Generates resources. |
| `process-resources` | Processes and copies main resources. |
| `compile` | Compiles main source code. |
| `process-classes` | Processes bytecode after compilation if configured. |
| `generate-test-sources` | Generates test code if needed. |
| `process-test-sources` | Processes test source code. |
| `generate-test-resources` | Generates test resources. |
| `process-test-resources` | Processes test resources. |
| `test-compile` | Compiles test code. |
| `process-test-classes` | Processes test outputs after compilation. |
| `test` | Runs unit tests according to configuration. |
| `prepare-package` | Prepares before packaging. |
| `package` | Packages the artifact, such as a JAR or WAR. |
| `pre-integration-test` | Prepares the environment for integration tests. |
| `integration-test` | Runs integration tests according to configuration. |
| `post-integration-test` | Cleans up or tears down the integration test environment. |
| `verify` | Runs verification checks on the artifact and build results. |
| `install` | Installs the artifact into the local Maven repository. |
| `deploy` | Uploads the artifact to a remote repository according to configuration. |

The list above focuses on the key phases in the default lifecycle. Maven also has other phases interspersed between these. A phase does not necessarily have a concrete action by default if no plugin goal is bound to it.

### 5.2. How Does a Phase Differ from a Goal?

A **phase** is a stage in a lifecycle, such as `compile` or `package`. A **goal** is an operation provided by a plugin, such as `compiler:compile` or `surefire:test`.

This can be visualized as:

```text
Maven lifecycle phase
       |
       +--> plugin goal A
       +--> plugin goal B
       +--> plugin goal C
```

The project packaging type and plugin configuration determine which goals are bound to which phases. For example, with `jar` packaging, Maven has default bindings for compiling code, running tests, and packaging. A project can add or alter bindings in `pom.xml`.

When invoking a goal directly such as `mvn compiler:compile`, you are requesting that specific goal to run. When invoking a phase such as `mvn compile`, Maven progresses along the lifecycle up to the `compile` phase and executes the goals bound to the traversed phases.

### 5.3. Maven Commands and Work Scope

```bash
# Clear old outputs
./mvnw clean

# Run phases up to compile
./mvnw compile

# Run phases up to test
./mvnw test

# Package the artifact after preceding phases
./mvnw package

# Run the process up to the verification step
./mvnw verify

# Install the artifact into the local repository
./mvnw install
```

When invoking `verify`, Maven executes the preceding phases of the default lifecycle, including validate, compile, test, and package, followed by verify. Similarly, `install` traverses the preceding phases before installing the artifact into the local repository.

`clean` belongs to a separate clean lifecycle. The commonly used command:

```bash
./mvnw clean verify
```

instructs Maven to run the clean lifecycle and then run the default lifecycle up to verify. This is a common way to verify a build from clean outputs.

## 6. Gradle Tasks and Maven Phases Are Not the Same Model

Both Gradle and Maven can create a workflow from compilation to packaging, but their orchestration models differ.

| Aspect | Gradle | Maven |
|---|---|---|
| Orchestration unit | Task | Lifecycle phase and plugin goal |
| Execution relationship | Task dependencies and ordering rules form a task graph | Phases are ordered; plugin goals are bound to phases |
| Scope selection | Request one or more tasks, e.g., `test`, `build` | Request a phase, e.g., `test`, `package`, `verify` |
| Extending work | Plugins register tasks, configurations, and conventions | Plugins provide goals and lifecycle bindings |
| Common configuration | `build.gradle` / `build.gradle.kts`, `settings.gradle` | `pom.xml` |
| Output cleanup | `clean` task | Clean lifecycle, typically invoked with `mvn clean` |

One should not mechanically map `gradle build` to `mvn package` or assume `gradle test` and `mvn test` have completely identical behavior. Plugins, task graphs, phase bindings, and project configuration can cause the actual scope to differ.

## 7. Multi-Project Builds and Task Scope

In a Gradle multi-project build, each project can have its own tasks. A full task path identifies both the project and the task, such as `:app:build` or `:domain:test`.

Example structure:

```text
shop/
├── settings.gradle
├── app/
│   └── build.gradle
├── domain/
│   └── build.gradle
└── infrastructure/
    └── build.gradle
```

Some illustrative commands:

```bash
# View tasks in the app project
./gradlew :app:tasks

# Run tests only for app
./gradlew :app:test

# Build only the domain project
./gradlew :domain:build

# Run tasks named test by task selector across the build
./gradlew test
```

A task selector without a project path can select tasks with the same name across multiple projects depending on the build structure and where those tasks exist. When an exact scope is needed, use the full task path.

Inter-project dependencies also affect the task graph. If `:app` depends on `:domain`, compilation or packaging tasks of app may need outputs from domain. Gradle uses project dependencies to pull the required tasks of the depended-on project into the graph.

In a Maven multi-module build, the root `pom.xml` can declare `<modules>`. The Maven reactor identifies the modules and orders the build based on relationships between them along with reactor rules. When invoking a phase from the root, Maven generally applies that phase to the selected modules in the reactor.

## 8. A Task Graph Is Not Synonymous with a Linear Command Sequence

A workflow can be presented as a list of steps for clarity, but a task graph can have parallel branches and shared tasks.

For example:

```mermaid
flowchart TD
    B["build"] --> C["check"]
    B --> A["assemble"]
    C --> T["test"]
    A --> J["jar"]
    T --> TC["testClasses"]
    J --> CL["classes"]
    TC --> CTJ["compileTestJava"]
    TC --> PTR["processTestResources"]
    CL --> CJ["compileJava"]
    CL --> PR["processResources"]
```

The `check` and `assemble` branches can perform certain independent pieces of work. However, `test` needs test classes and `jar` needs classes. If there is a shared dependency, Gradle includes a task in the graph only once per build invocation.

This has three consequences:

1. One should not infer execution order solely from how tasks are written in a build script.
2. A task may not run if its outputs remain valid and Gradle determines the task is up-to-date or can use the cache.
3. Adding unnecessary dependencies can serialize work that could otherwise run in parallel; missing dependencies can cause a task to run before its inputs are ready.

When designing custom tasks, declare actual data relationships. If task B reads the output of task A, model that output as an input of B or declare an appropriate dependency so Gradle understands both ordering and result validity.

## 9. Incremental Builds, Caching, and Task Statuses

One reason build tools manage a task graph is to avoid repeating unnecessary work. Gradle can inspect a task's inputs and outputs to decide whether re-execution is needed.

Common statuses seen in Gradle logs include:

| Status | General meaning |
|---|---|
| `SUCCESS` | The task ran and completed successfully. |
| `UP-TO-DATE` | Inputs have not changed under Gradle's tracking model and outputs remain valid, so the task does not need to re-run. |
| `FROM-CACHE` | Gradle retrieved matching outputs from the build cache. |
| `NO-SOURCE` | The task has no matching sources to process. |
| `SKIPPED` | The task was skipped based on conditions or configuration. |
| `FAILED` | The task executed and failed. |

The actual displayed status depends on the task and Gradle version. Not every task can be incremental or cacheable. Custom tasks must declare complete inputs/outputs and avoid inappropriate side effects to participate safely in this mechanism.

For example, the `compileJava` task may need to re-run when source code, compile classpath, or compiler options change. If only a resource file changes, the compiler may not need to re-run; the resource processing task may be the one that needs updating.

If a task always runs even when inputs do not change, check input/output declarations and options that keep the task out-of-date. If a task does not run even when expected, check whether Gradle marked it `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, or `SKIPPED`.

## 10. How to Observe the Lifecycle and Task Graph

Instead of guessing what a command does, ask the build tool to display the information.

### 10.1. With Gradle

```bash
# List projects in the build
./gradlew projects

# List common tasks
./gradlew tasks

# List all tasks including advanced ones
./gradlew tasks --all

# View help for a specific task
./gradlew help --task test

# Display tasks that would be executed without running them
./gradlew build --dry-run

# Run with more detailed logs
./gradlew build --info
```

`--dry-run` is useful when you want to observe the task graph and scheduled tasks without running their actions. In a multi-project build, use a task path such as `:app:build` to narrow the scope.

### 10.2. With Maven

```bash
# View Maven version and the Java version running Maven
./mvnw --version

# Display the effective POM configuration after inheritance
./mvnw help:effective-pom

# Describe a plugin goal
./mvnw help:describe -Dplugin=org.apache.maven.plugins:maven-compiler-plugin

# Run the workflow up to the verify phase
./mvnw verify
```

The effective POM helps identify plugins, versions, and configurations inherited from parents. Maven logs show which phases and goals were executed. If you need to understand a specific goal, use the help plugin to inspect its parameters and goal description.

## 11. Diagnosing Errors by Stage and Task

Identifying the failing task or phase is the first step in isolating the root cause.

| Symptom | Stage or task to inspect | What to check |
|---|---|---|
| Subprojects not recognized properly | Gradle initialization or Maven reactor | `settings.gradle`, `<modules>`, project paths, and repository layout. |
| Build script error or plugin not found | Gradle configuration or Maven plugin resolution | Plugin versions, repositories, syntax, and tool compatibility. |
| Unable to download libraries | Dependency resolution | Repositories, coordinates, versions, proxy, access permissions, and cache. |
| Compilation error | `compileJava` or Maven `compile` | Source code, compile classpath, JDK/toolchain, and compiler options. |
| Missing resources at runtime | `processResources` or Maven `process-resources` | Resource roots, paths on the classpath, and packaging configuration. |
| Tests not executed | Gradle `test` or Maven `test` | Test source set, test engine/provider, filters, and plugin configuration. |
| Artifact not created | Gradle `jar`/`assemble` or Maven `package` | Compile/resource outputs, packaging, and archive configuration. |
| Post-packaging checks fail | Gradle `check` or Maven `verify` | Additional tests, quality checks, artifact inspection, and integration tests. |

Some principles when investigating:

1. Find the first failing task or phase; subsequent errors may merely be downstream consequences.
2. Read the root cause in the log, not just the `BUILD FAILED` or `BUILD FAILURE` summary line.
3. Identify which inputs the task is using: sources, resources, classpath, toolchain, or configuration.
4. Compare wrapper commands, JDKs, dependencies, and plugins between the local machine and CI.
5. Run the smallest scope possible to reproduce the error, then re-run the full workflow once fixed.

## 12. End-to-End Example: Tracing a Java Build

Suppose a project uses the Gradle Java plugin and has a class `OrderService` along with a test `OrderServiceTest`.

When running:

```bash
./gradlew test
```

Gradle initializes the build, identifies the project, and configures the Java plugin and tasks. The task graph pulls `test` along with its required dependencies into the run. `test` depends on test classes; to produce test classes, Gradle needs to compile tests and process test resources. The test compile classpath includes main code outputs and test dependencies. Afterward, Gradle runs the test framework and collects results.

When running:

```bash
./gradlew build
```

Gradle requests the aggregate `build` task. With the standard Java plugin, `build` connects `check` and `assemble`. The `check` branch pulls in tests and configured checks; the `assemble` branch creates artifacts such as a JAR. Compilation and resource tasks can be shared between test and jar.

If you want to verify from clean outputs:

```bash
./gradlew clean build
```

The `clean` task removes old outputs, while `build` requests verification and packaging work. When reading the log, confirm which tasks ran, which were up-to-date or retrieved from cache, and which failed.

In Maven, an equivalent command at the process-goal level is typically:

```bash
./mvnw clean verify
```

Maven runs the clean lifecycle and then the default lifecycle up to the `verify` phase. Plugin goals bound to phases perform resource processing, compilation, testing, packaging, and verification according to the POM configuration.

## 13. Common Misconceptions

### "A build is a single command, so there is only one step"

A single command can request dozens of tasks or plugin goals. The command is the input request; the build tool analyzes configuration and determines the work to perform.

### "Tasks written earlier in a build script always run first"

Declaration position does not dictate order by itself. Gradle uses dependencies and ordering rules. If a task needs output from another task, an appropriate data relationship must be declared.

### "`mustRunAfter` is the same as `dependsOn`"

`mustRunAfter` only adjusts order if both tasks are already scheduled. `dependsOn` pulls the dependency task into the graph and requires it to complete first.

### "`build` always runs `clean` beforehand"

`clean` is a separate task. `build` does not automatically delete old outputs. If you want to request both in the same invocation, explicitly invoke `clean build`.

### "A Maven phase is just another name for a Gradle task"

Gradle orchestrates tasks using a task graph. Maven walks through lifecycle phases and invokes plugin goals bound to those phases. Both tools can create similar workflows, yet they do not use the same model.

### "Invoking `verify` only runs a single verify step"

In Maven, invoking the `verify` phase traverses the preceding phases in the default lifecycle and runs the goals bound to them. Thus, it typically includes compilation, testing, and packaging before reaching verify.

## 14. Practice: Observing Relationships Between Tasks

In a Java project using the Gradle Wrapper, try:

1. Run `./gradlew tasks` to find standard tasks.
2. Run `./gradlew help --task build` to see the aggregate task description.
3. Run `./gradlew build --dry-run` to observe the scheduled tasks.
4. Run `./gradlew test` and identify the test compilation, resource processing, and test execution tasks.
5. Run `./gradlew assemble` to see the group of tasks that produce artifacts.
6. Run `./gradlew clean build` and compare it with the previous build.
7. If the project has multiple modules, run `./gradlew :module-name:build` to see task path scoping.

If using Maven, run `./mvnw help:effective-pom`, `./mvnw test`, `./mvnw package`, and `./mvnw verify`. Observe the logs to distinguish lifecycle phases from executed plugin goals.

After practicing, explain to yourself:

- What does Gradle do during initialization, configuration, and execution?
- Why can `build` pull in `check` and `assemble`?
- What is the difference between `dependsOn` and `mustRunAfter`?
- When can a task be marked `UP-TO-DATE` or `FROM-CACHE`?
- How do Maven phases and plugin goals relate to one another?
- Why does sharing a name like `test` not guarantee that two Gradle and Maven projects have completely identical execution configurations?

## 15. Conclusion

The build lifecycle describes how a project progresses from source code and configuration to compiled, tested, and packaged results. Gradle processes a build invocation through initialization, configuration, and execution, then runs a task graph based on dependencies and ordering rules. The Java plugin provides tasks such as `compileJava`, `test`, `jar`, `check`, `assemble`, and `build` to wire concrete work into a pipeline.

Maven uses ordered lifecycle phases and binds plugin goals to those phases. Invoking a phase such as `verify` runs the phases preceding it in the default lifecycle. Understanding how each tool organizes work helps you choose the right commands, read task graphs or phase logs accurately, pinpoint where errors occur, and configure a build process suited to the project.
