# Avoiding Side Effects and Heavy Work During the Configuration Phase

A Gradle invocation passes through distinct phases before task actions actually execute. During the configuration phase, Gradle reads settings and build scripts, applies plugins, creates the project model, registers and configures tasks, and determines the task graph for the current request. Only afterward, during the execution phase, does Gradle run the actions of the selected tasks.

If a build script downloads data, scans thousands of files, launches external processes, or writes files during configuration, that work may occur even when the relevant task was not requested. This slows down the build, creates unpredictable changes, and blocks use of the configuration cache.

The guiding principle is: **the configuration phase is for describing work; task actions are for performing work**. Keep configuration lightweight, declare inputs and outputs explicitly, use Gradle's lazy APIs, and move time-consuming or side-effecting operations into appropriate tasks.

## 1. Distinguishing the Phases of a Gradle Run

A Gradle run generally consists of three main phases:

1. **Initialization**: Gradle reads settings and identifies the root project, subprojects, and included builds participating in the run.
2. **Configuration**: Gradle evaluates build scripts, applies plugins, creates and configures the task model, and builds the graph for the requested tasks.
3. **Execution**: Gradle executes task actions in the graph according to valid dependencies and ordering constraints.

You can visualize the processing flow as follows:

~~~text
Command ./gradlew build
        |
        v
Initialization
  - Read settings.gradle(.kts)
  - Identify projects
        |
        v
Configuration
  - Evaluate build.gradle(.kts)
  - Apply plugins
  - Register and configure tasks
  - Build task graph
        |
        v
Execution
  - Check inputs/outputs
  - Run required task actions
  - Write build results
~~~

Build scripts are evaluated during the configuration phase. Consequently, a Kotlin or Groovy statement placed directly at the top level of a build script can run every time Gradle needs to configure the build, even when the task the author intended to support is not in the task graph.

Example:

~~~kotlin
println("Configuring project")

tasks.register("hello") {
    doLast {
        println("Executing hello")
    }
}
~~~

When running a different task in the project, **Configuring project** can still appear because it sits at the configuration level. **Executing hello** appears only when the **hello** task is selected and its action executes.

Distinguish Gradle creating or configuring a task from that task performing work. Registering tasks during configuration is normal; running programs, downloading files, or writing results during configuration is what to avoid.

## 2. What Are Side Effects During the Configuration Phase?

A side effect is any external change or activity outside the configuration model produced by a build script. Examples include:

- Writing, deleting, renaming, or modifying files in the source tree.
- Calling HTTP APIs, querying databases, or fetching metadata from a server.
- Launching external programs, invoking shells, or executing OS commands.
- Scanning a large directory tree and reading all file contents.
- Opening network connections or sockets, starting threads, or holding long-lived resources.
- Mutating environment variables, system properties, or shared cross-project state.
- Performing heavy computations or large data parsing even though the relevant task was not requested.

Not every read operation is harmful. Reading a Gradle property or creating a `Provider` is usually very cheap. The problem is doing expensive work or mutating state while Gradle is configuring the project, rather than assigning that work to a task with explicit inputs, outputs, and execution timing.

Examples that should not sit at the top level of a build script:

~~~kotlin
// Avoid: writing a file during configuration.
file("build-info.txt").writeText("Build started")

// Avoid: eagerly resolving a full file list during configuration.
val allReports = fileTree("reports").files

// Avoid: running an external program during configuration.
exec {
    commandLine("python", "scripts/generate.py")
}
~~~

These statements are not attached to a task action. They can execute simply because Gradle is configuring the project, even when the user only wants to inspect tasks or run an unrelated task.

## 3. Why Is Heavy Work During Configuration Harmful?

### Slows Down Commands That Do Not Need That Work

Suppose a project has build script code that scans 20,000 files to build a report, yet the report is only needed when running **generateReport**. If the scan sits at the top level, commands like **help**, **tasks**, or **test** may still pay the file-scanning cost during project configuration.

Moving the scan into a task ensures Gradle only processes it when that task is selected and needs to run.

### Reduces Configuration Cache Effectiveness

The configuration cache stores configuration results so Gradle can reuse them in matching subsequent runs. If a build script depends on undeclared external state or performs improper side effects, Gradle cannot safely guarantee that the cached configuration can be reused.

### Creates Unpredictable Behavior

A build script that writes files or calls external services during configuration can produce varying results across developer workstations, CI, and consecutive runs. The work can also execute repeatedly when Gradle configures multiple projects.

### Hinders Parallelism and Project Isolation

Shared mutable state can make projects depend on configuration order or cause parallel builds to interfere with each other. When a build needs to support the configuration cache or project isolation mechanisms, arbitrary state access quickly becomes problematic.

### Distorts Timing Measurements

If a heavy operation lives in configuration, configuration time rises even when task actions themselves are fast. Developers may mistakenly think a task is slow when the real culprit is the build script doing too much work before the task even begins.

## 4. Moving Work into Task Execution

The standard approach is declaring tasks during configuration while performing operations only when tasks execute.

For instance, suppose you want to run a script to generate documentation. Do not invoke the script directly in the build script:

~~~kotlin
// Avoid: script runs immediately when configuring the project.
exec {
    commandLine("python", "scripts/generate_docs.py")
}
~~~

Register a task instead:

~~~kotlin
tasks.register<Exec>("generateDocs") {
    workingDir(layout.projectDirectory)
    commandLine(
        "python",
        "scripts/generate_docs.py",
        "docs",
        "build/generated/docs"
    )
    inputs.dir("docs")
    outputs.dir(layout.buildDirectory.dir("generated/docs"))
}
~~~

When Gradle configures the project, it only registers the task and describes the command to run. The Python process is launched only if **generateDocs** is selected in the task graph and Gradle decides to execute it.

When documentation needs to be generated:

~~~bash
./gradlew generateDocs
~~~

When running an unrelated task, such as:

~~~bash
./gradlew help
~~~

Gradle does not need to run the documentation script.

In the example, **inputs.dir** and **outputs.dir** describe the data the task reads and the results it produces. These declarations let Gradle track the work better and enable up-to-date checks. In real tasks, declare all inputs and outputs that affect the result.

The **Exec** task type is suitable for invoking external tools. For complex Java or Kotlin logic, create a custom task type and put processing inside a method annotated with **@TaskAction**. Avoid calling heavy processing functions directly in build scripts.

## 5. Use Lazy Tasks Instead of Creating and Configuring Everything Eagerly

Gradle provides lazy APIs to defer creating and configuring tasks until needed. This is one of the most important ways to reduce work during the configuration phase.

### Registering Tasks with `tasks.register`

Do not create tasks immediately unless there is a reason requiring immediate realization:

~~~kotlin
// Eager: task is created immediately.
tasks.create("makeReport") {
    doLast {
        println("Report generated")
    }
}
~~~

Use the lazy API:

~~~kotlin
// Lazy: registers a provider; task is created when needed.
val makeReport = tasks.register("makeReport") {
    doLast {
        println("Report generated")
    }
}
~~~

**tasks.register** returns a **TaskProvider**. Gradle knows the task exists without immediately instantiating the task object and running its entire configuration.

Task registration still occurs in the configuration phase, while task configuration is deferred until the task is requested or accessed in a way that requires realization.

### Referencing Tasks with `tasks.named`

To configure a task already registered by a plugin, prefer **tasks.named**:

~~~kotlin
tasks.named<Jar>("jar") {
    archiveFileName.set("application.jar")
}
~~~

This obtains a provider for the task named **jar** and adds configuration lazily.

Avoid calling **tasks.getByName** merely to configure a task when immediate realization is unnecessary:

~~~kotlin
// Can force the task to be realized early.
tasks.getByName("jar") {
    // ...
}
~~~

### Configuring Task Groups with `configureEach`

To apply configuration to all tasks of a given type, use **configureEach**:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
~~~

Common eager pattern:

~~~kotlin
tasks.withType<JavaCompile>().all {
    options.encoding = "UTF-8"
}
~~~

**configureEach** defers applying configuration until each individual task is realized. This prevents Gradle from configuring tasks that are never used in the build invocation.

| API | How It Works | Recommendation |
|---|---|---|
| **tasks.register** | Registers a task lazily | Prefer when creating new tasks |
| **tasks.named** | Retrieves a provider for an already-registered task | Prefer when configuring a specific task |
| **tasks.withType(...).configureEach** | Lazily configures tasks of a given type | Prefer when applying rules by type |
| **tasks.create** | Creates a task immediately | Avoid unless immediate realization is required |
| **tasks.getByName** | Retrieves a task by realizing it | Avoid when only a lazy reference is needed |
| **tasks.withType(...).all** | Applies actions eagerly | Prefer replacing with `configureEach` |

Syntax differs between Kotlin DSL and Groovy DSL, while the principles stay the same. In Groovy DSL, you can write:

~~~groovy
tasks.register('makeReport') {
    doLast {
        println 'Report generated'
    }
}

tasks.named('jar') {
    archiveFileName = 'application.jar'
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
}
~~~

## 6. Avoid Reading Provider Data Too Early

Gradle includes the Provider API to represent values that can be determined later. Providers keep data lazy and wire values into task properties without computing them immediately during configuration.

For example, reading a version from a Gradle property:

~~~kotlin
val releaseVersion = providers
    .gradleProperty("releaseVersion")
    .orElse("1.0.0")

tasks.named<Jar>("jar") {
    archiveVersion.set(releaseVersion)
}
~~~

A value can be supplied at runtime:

~~~bash
./gradlew jar -PreleaseVersion=2.4.0
~~~

Here, the task receives a `Provider` as the source for its version property. There is no need to read config files or query external services when the build script is evaluated.

A common mistake is calling **get()** too early:

~~~kotlin
// Forces the Provider to resolve immediately during configuration.
val version = providers.gradleProperty("releaseVersion")
    .orElse("1.0.0")
    .get()

tasks.named<Jar>("jar") {
    archiveVersion.set(version)
}
~~~

If a value can be passed directly to a property accepting a `Provider`, keep it as a `Provider` instead of calling **get()** during configuration.

Common Provider sources:

- **providers.gradleProperty("name")**: reads a Gradle property.
- **providers.environmentVariable("NAME")**: reads an environment variable.
- **layout.projectDirectory**: references the project directory.
- **layout.buildDirectory**: references the build directory.
- **Provider.map** and **Provider.flatMap**: transform or chain lazy values.

Example combining a property and an output path:

~~~kotlin
val reportName = providers
    .gradleProperty("reportName")
    .orElse("summary.txt")

val reportFile = layout.buildDirectory.file(reportName)

tasks.register("showReportLocation") {
    doLast {
        println(reportFile.get().asFile.absolutePath)
    }
}
~~~

The path `Provider` is created during configuration; the value is resolved inside the task action. In custom task types, use Gradle properties like **RegularFileProperty**, **DirectoryProperty**, and **Property<T>** to model inputs, outputs, and parameters.

Not every **get()** call is automatically wrong. Some static, lightweight values must be known during configuration. However, if a `Provider` could trigger file reads, tool invocations, or nontrivial computation, avoid resolving it early and design the build so Gradle only fetches the value when truly needed.

## 7. Do Not Scan and Read All Files During Configuration

A large project can contain thousands of files. Calling **.files** and iterating over the entire collection at the top level forces file enumeration during configuration.

Example to avoid:

~~~kotlin
val reportFiles = fileTree("reports") {
    include("**/*.xml")
}.files

tasks.register("packageReports") {
    doLast {
        reportFiles.forEach {
            println(it.name)
        }
    }
}
~~~

The **reportFiles** list is resolved before the task runs. Thus, even if **packageReports** is not selected, Gradle still has to perform file enumeration during configuration.

If the goal is packaging report files, use an appropriate task type and keep the file collection lazy:

~~~kotlin
tasks.register<Zip>("packageReports") {
    from(fileTree("reports") {
        include("**/*.xml")
    })
    archiveFileName.set("reports.zip")
    destinationDirectory.set(layout.buildDirectory.dir("archives"))
}
~~~

The **Zip** task declares the source directory and where to write the ZIP file. Gradle can track inputs and outputs and only perform packaging when the task is requested.

When writing custom task types, read the file collection inside **@TaskAction**, after the task has entered execution. Also annotate the collection with **@InputFiles** or an appropriate input annotation so Gradle can snapshot the data and determine when the task needs to re-run.

## 8. Do Not Make Network or External Service Calls During Configuration

A build script sometimes needs the latest library version, release metadata, or API information. Making network calls during configuration forces every Gradle command to wait on the network and depend on external service state.

Example to avoid:

~~~kotlin
// Illustrates an operation that should not run at the configuration level.
val remoteMetadata = java.net.URL("https://repo.example.org/metadata").readText()

tasks.register("publishMetadata") {
    doLast {
        println(remoteMetadata)
    }
}
~~~

Even when **publishMetadata** is not selected, the **readText()** call still executes when the build script is evaluated.

You can move downloading or querying into a dedicated task. That task should declare:

- Parameters or source URL as inputs.
- Version, checksum, or data identifier so results are reproducible.
- The output file or directory produced by the task.
- Appropriate error handling, timeouts, and authentication.
- Mechanisms to avoid re-downloading when inputs have not changed.

If remote data determines dependency selection or configuration, consider Gradle's dependency resolution and metadata mechanisms instead of writing custom HTTP requests in build scripts. Gradle has repository, module metadata, and dependency version management designed for this purpose.

For unstable external data, do not assume a URL always returns identical content. Pin specific versions or checksums so build outcomes remain controllable. Never put secrets such as access tokens directly in build scripts or logs.

## 9. Avoid Running Processes and OS Commands During Configuration

Commands like **git**, **python**, **node**, **curl**, compilers, or shell scripts are typically execution work, not configuration. Invoking them directly at the top level of a build script can spawn a new process on every configuration.

If you only need a simple value from a Gradle property or environment variable, use the Provider API. If you must run a tool to generate outputs, model it with a task such as **Exec** or a custom task type.

Example:

~~~kotlin
tasks.register<Exec>("compileSchema") {
    workingDir(layout.projectDirectory)
    commandLine(
        "python",
        "scripts/compile_schema.py",
        "schema",
        "build/generated/schema"
    )
    inputs.dir("schema")
    outputs.dir(layout.buildDirectory.dir("generated/schema"))
}
~~~

The Python command only runs when **compileSchema** executes. Source and target paths are also described so Gradle can track them.

Do not use **doLast** as a way to hide arbitrary work without declaring inputs and outputs. The task may run at the right time, yet remain unable to perform up-to-date checks, reuse outputs, or benefit from the build cache. For file-producing work, declare inputs/outputs or use a task type with matching properties.

## 10. Use Task Types with Explicit Inputs and Outputs

When processing logic does not fit a built-in task like **Copy**, **Zip**, or **Exec**, create a custom task type. The task type should model data using Gradle properties and process data only inside the task action.

Illustrative Kotlin example:

~~~kotlin
abstract class GenerateFileList : DefaultTask() {
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val sourceFiles: ConfigurableFileCollection

    @get:OutputFile
    abstract val outputFile: RegularFileProperty

    @TaskAction
    fun generate() {
        val names = sourceFiles.files
            .filter { it.isFile }
            .map { it.name }
            .sorted()

        val target = outputFile.get().asFile
        target.parentFile.mkdirs()
        target.writeText(names.joinToString(System.lineSeparator()))
    }
}

tasks.register<GenerateFileList>("generateFileList") {
    sourceFiles.from(fileTree("src") {
        include("**/*.java")
    })
    outputFile.set(layout.buildDirectory.file("reports/source-files.txt"))
}
~~~

Key points to note:

- **@InputFiles** declares the files the task reads.
- **@PathSensitive(PathSensitivity.RELATIVE)** specifies how input paths contribute to the task's fingerprint.
- **@OutputFile** declares the file the task produces.
- **@TaskAction** marks the method executed during the execution phase.
- **sourceFiles.files** is accessed only inside the task action, so resolving the file list for processing occurs when the task actually executes.
- **outputFile** is a Gradle-managed `RegularFileProperty`, rather than a path computed and written immediately in the build script.

This example focuses on separating configuration time from execution time. To enable the build cache for a custom task, add **@CacheableTask** only when outputs are completely determined by declared inputs, the task is deterministic, and it produces no external side effects. If the task depends on current time, network state, or undeclared data, redesign inputs or do not mark the task cacheable.

In real projects, task types are typically placed in convention plugins or dedicated plugins so each module's build script contains only data declarations and task wiring.

## 11. Limit Broad Configuration Across All Projects

Broad configuration blocks like **allprojects**, **subprojects**, or loops accessing tasks across many projects can make build scripts hard to understand and create unnecessary configuration work.

Example:

~~~kotlin
subprojects {
    tasks.all {
        // Applies configuration eagerly to many tasks.
    }
}
~~~

This approach can introduce configuration coupling between projects, causing a small change to affect many modules and hindering the configuration cache or parallel configuration.

A better organization is putting shared rules into convention plugins and applying them only to the projects that need them. For instance, a convention plugin can configure encoding for Java compile tasks:

~~~kotlin
tasks.withType<JavaCompile>().configureEach {
    options.encoding = "UTF-8"
}
~~~

Each module then applies the appropriate convention plugin. This keeps configuration close to the project owning the tasks, reduces cross-project access, and makes build rules easier to reuse.

Not all multi-project configuration is wrong. Some projects need shared root configuration. However, avoid iterating over and realizing every task merely to change a simple property; use plugins, lazy APIs, and `Provider`s to bound the scope of work.

## 12. Use the Configuration Cache Properly

The configuration cache stores the results of the configuration phase and the task graph for a qualifying Gradle invocation. When a subsequent run has the same request and relevant configuration inputs are unchanged, Gradle can reuse those results and skip most configuration work.

Enable the configuration cache with:

~~~bash
./gradlew build --configuration-cache
~~~

Re-run the same command:

~~~bash
./gradlew build --configuration-cache
~~~

On the second run, if Gradle can reuse a matching entry, the output reports that the configuration cache was reused. The first run normally has to configure and store the entry, so it may not be faster yet. Benefits become clear on repeated runs.

The configuration cache encourages cleanly structured build scripts free of configuration-time side effects. Legacy patterns may be incompatible because they retain references to **Project**, access models outside allowed scopes, or depend on undeclared state. Gradle reports diagnostics when attempting to store or reuse the configuration cache; fix them by passing data to task actions through properties or supported services.

The configuration cache does not replace declaring task inputs and outputs. It stores configuration results, while Gradle still must determine whether tasks need to re-run or can reuse existing outputs.

### Distinguishing Configuration Cache from Build Cache

| Mechanism | What Does It Store? | What Work Can It Avoid? |
|---|---|---|
| Configuration cache | Configuration results and task graph for matching requests | Re-evaluating build scripts and configuring projects when reusable |
| Build cache | Outputs of cacheable tasks | Re-executing task actions when matching outputs are found |
| Up-to-date checking | Input/output state of tasks in the workspace | Re-running actions when inputs are unchanged and outputs remain valid |

A build can reuse the configuration cache and still have to run some tasks. Conversely, tasks can be **UP-TO-DATE** or restored from the build cache while configuration still runs.

Therefore, enabling the build cache does not fix a build script that downloads data or scans files during configuration. To cut configuration time, reduce work during configuration and design the build to be configuration-cache compatible.

## 13. Measuring Time to Determine Whether Configuration Is Too Heavy

Before optimizing, measure timing to see where time is actually spent. You can use Gradle's built-in profiler via **--profile**:

~~~bash
./gradlew build --profile
~~~

Gradle writes a profile report inside the build's reports directory, usually under **build/reports/profile/**. The report helps observe configuration time and task execution time.

You can compare two runs:

1. First run the build with **--profile** to see initial configuration cost.
2. Next run with **--configuration-cache** to observe configuration reuse.
3. Try running a small task like **help** or **tasks** to see whether configuration is heavy even when no primary build work runs.
4. Use **--info** when more detail on tasks and execution decisions is needed.

Example:

~~~bash
./gradlew help --profile
./gradlew build --configuration-cache --profile
~~~

When analyzing reports, separate configuration time, task execution time, and time waiting on external processes. If **help** also takes a long time, the cause may lie in build configuration, plugins, or project-level scripts. If only a specific task is slow, inspect that task's action, inputs, and tools it invokes.

Do not optimize based on a single isolated run. Timings are also affected by the daemon, caches, disk, network, and machine state. Compare multiple runs under similar conditions and note whether the configuration cache was used.

## 14. Patterns to Avoid and Their Replacements

| Problematic Pattern | Why Avoid | Replacement |
|---|---|---|
| Calling **file.writeText()** at top level | Writes files during configuration even when the task does not run | Move the write into a task action and declare outputs |
| Calling **exec { ... }** at project level | Launches processes during configuration | Register an **Exec** task or custom task type |
| Making HTTP calls or reading network metadata at top level | Every configuration waits on the network and gets non-deterministic results | Use dependency resolution or a task with explicit inputs/outputs |
| Calling **fileTree(...).files** eagerly | Enumerates files during configuration | Keep `FileCollection`/`FileTree` lazy and access data in task actions |
| Using **tasks.create** for every task | Realizes tasks eagerly | Use **tasks.register** |
| Using **tasks.getByName** just to configure | Can force immediate task realization | Use **tasks.named** |
| Using **tasks.withType(...).all** | Applies configuration eagerly to tasks of that type | Use **configureEach** |
| Using **afterEvaluate** to defer heavy work | Work still runs during configuration and depends on evaluation order | Use `Provider`s, appropriate plugin callbacks, or task actions |
| Holding shared mutable state across projects | Creates hidden dependencies and hinders isolation | Pass data via properties, task inputs, or an appropriate Build Service |

**afterEvaluate** is not a general cure for heavy configuration work. It merely defers a configuration block to the end of project evaluation; the code still runs during the configuration phase and can still cause side effects or break configuration cache reuse.

## 15. Workflow for Refactoring Heavy Build Script Code

When you discover heavy work in a build script, proceed step by step:

**Step 1: Determine when the code runs**

Check whether the code sits at the top level of the build script, inside a task configuration callback, or inside a task action. Calls inside a configuration callback still run during the configuration phase.

**Step 2: Identify the actual work being performed**

For example: scanning files, generating reports, fetching schemas, invoking compilers, or publishing artifacts. Identify which data is read and which results are produced.

**Step 3: Create a task representing the work**

Use built-in tasks like **Copy**, **Zip**, **JavaCompile**, or **Exec** when suitable. For complex custom logic, create a task type.

**Step 4: Declare inputs and outputs**

Model every piece of data affecting results as a task input. Declare generated files or directories as outputs. This enables Gradle to perform up-to-date checks and supports caching when the task meets cacheability requirements.

**Step 5: Register tasks lazily**

Use **tasks.register**, configure existing tasks with **tasks.named**, and apply type-wide rules with **configureEach**. Pass `Provider`s into properties instead of resolving values early.

**Step 6: Connect the task to the graph only when needed**

Use dependencies such as **dependsOn** or wire one task's output to the next task's input. Do not include work in every build when only a specific workflow needs it.

**Step 7: Test configuration cache and re-measure**

Run the build with **--configuration-cache**, observe entry storage and reuse, and compare configuration times before and after. If Gradle reports configuration cache issues, address the cause in state access or task design.

## 16. Comprehensive Example: From an Overloaded Build Script to a Lazy Task

Suppose a project needs to archive XML files in the **reports/** directory into a ZIP file.

Inappropriate approach:

~~~kotlin
// File enumeration runs during configuration.
val reportFiles = fileTree("reports").matching {
    include("**/*.xml")
}.files

// Task is created eagerly.
tasks.create("archiveReports") {
    doLast {
        reportFiles.forEach {
            println("Including " + it.name)
        }
    }
}
~~~

This snippet has two problems: the file list is materialized before knowing whether the task needs to run, and the task is created eagerly during configuration.

Lazier approach:

~~~kotlin
tasks.register<Zip>("archiveReports") {
    from(fileTree("reports") {
        include("**/*.xml")
    })
    archiveFileName.set("reports.zip")
    destinationDirectory.set(layout.buildDirectory.dir("archives"))
}
~~~

With this approach:

- Gradle only registers the task during configuration.
- The file tree stays in the task configuration without resolving the entire list via **.files** at the project level.
- The task declares sources and destination for Gradle to track.
- ZIP creation only happens when the task is selected and needs to execute.

Run the task:

~~~bash
./gradlew archiveReports
~~~

If you run:

~~~bash
./gradlew help
~~~

Gradle does not need to create the ZIP. The task may remain unrealized and the task action does not run.

This is the target model: build scripts describe tasks and data; Gradle decides when to execute based on the task graph; tasks are responsible for performing work with explicit inputs and outputs.

## 17. Key Principles to Remember

- Keep initialization and configuration lightweight; avoid fetching data, spawning processes, writing files, or scanning large data sets at the top level of build scripts.
- Register tasks with **tasks.register**, configure tasks with **tasks.named**, and use **configureEach** for task groups.
- Keep `Provider`s lazy; resolve values only when truly needed.
- Move heavy work into task actions or custom task types.
- Declare complete task inputs and outputs so Gradle can track data, check up-to-date status, and support caching.
- Use built-in task types like **Copy**, **Zip**, or **Exec** when appropriate.
- Avoid using **afterEvaluate** to disguise work that still belongs to the configuration phase.
- Limit cross-project access and shared mutable state; prefer convention plugins and explicit properties.
- Use **--profile** to measure timings and **--configuration-cache** to verify configuration reuse.
- Distinguish the configuration cache from the build cache: one reuses configuration results, while the other reuses task outputs.

When build scripts only describe configuration and tasks, while time-consuming operations run inside proper tasks with explicit inputs and outputs, Gradle can schedule work more accurately, cut configuration time for unrelated commands, and reuse configuration results effectively.
