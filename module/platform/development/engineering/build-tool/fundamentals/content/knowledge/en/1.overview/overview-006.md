# Tasks, Lifecycle, Plugins, Dependencies, and Artifacts: A Terminology Map

A build tool automates the work required to transform a project's source code and resources into testable, packageable, or distributable outputs. In Gradle, common concepts relate to each other: plugins add capabilities to a project; plugins create or configure tasks and configurations; configurations receive dependency declarations; tasks read inputs, perform work, and produce outputs; some outputs are packaged into artifacts.

The overall flow can be visualized as follows:

~~~text
Gradle command
    |
    v
Build lifecycle
(initialization -> configuration -> execution)
    |
    v
Task graph
(tasks and dependency/ordering relationships)
    |
    v
Task actions
(read inputs -> process -> write outputs)
    |
    v
Artifact
(JAR, WAR, ZIP, ...)
~~~

This is a terminology map for foundational concepts. Examples use Gradle and Java for illustration; actual task names, configurations, and artifact types depend on the plugins and structure of each project.

## 1. Units That Make Up a Gradle Build

| Term | Meaning | How to Recognize |
|---|---|---|
| Build | A single Gradle run along with all related projects and configuration | Commands like `./gradlew build` |
| Project | A unit of configuration and work in a build; usually corresponds to a directory | Root project or subproject |
| Root project | The top-level project of the build | Usually has `settings.gradle` and `build.gradle` in the root directory |
| Subproject | A child project declared in settings | For example `:app`, `:library` |
| Included build | An independent Gradle build connected into the current build, commonly used in composite builds | Declared using `includeBuild(...)` |
| Settings script | File defining the build structure and how to locate plugins | `settings.gradle` or `settings.gradle.kts` |
| Build script | File configuring a project | `build.gradle` or `build.gradle.kts` |
| Gradle Wrapper | Set of scripts and configuration to run the exact Gradle version chosen for the repository | `gradlew`, `gradlew.bat`, `gradle/wrapper` directory |
| Plugin | Extension adding conventions, configuration, and behavior to a build | `java` plugin, Spring Boot plugin, or convention plugin |
| Task | A unit of work that Gradle can place into the task graph and execute | `compileJava`, `test`, `jar` |
| Configuration | A group of dependency declarations or a view for resolving/providing dependencies | `implementation`, `runtimeClasspath` |
| Dependency | A component that a project needs to compile, run, test, or perform another task | Maven library or another project |
| Artifact | An output file created or supplied by a build | JAR, WAR, ZIP |

A build can contain multiple projects. Each project can apply multiple plugins and declare multiple tasks and configurations. The task graph is formed from requested tasks and the relationships between them; it is not a fixed list applied identically to every project.

### Settings Script and Build Script Do Two Different Jobs

The settings script is used to determine which projects belong to the build, where projects are located, and whether other builds are connected. For example:

~~~groovy
rootProject.name = 'sample-build'
include 'app', 'library'
~~~

This configuration snippet names the build and declares two subprojects. Their project paths are `:app` and `:library`, respectively.

The build script configures a specific project, such as applying plugins and declaring dependencies:

~~~groovy
plugins {
    id 'java'
}

dependencies {
    implementation 'org.apache.commons:commons-lang3:3.17.0'
}
~~~

The Gradle Wrapper ensures everyone on the team runs the same Gradle version selected by the repository. When working in a repository with a Wrapper, it is generally best to use `./gradlew` on macOS/Linux or `gradlew.bat` on Windows rather than relying on a machine-wide Gradle installation.

## 2. Tasks and Relationships in the Task Graph

A **task** is a unit of work managed by Gradle. A task can compile code, run tests, copy files, create a JAR, or perform a custom operation.

Three concepts should be distinguished:

- **Task type** describes the kind of behavior and properties a task has. For example, `JavaCompile` is the Java compilation task type.
- **Task instance** is a specific task registered in a project. For example, `compileJava` is a task instance typically of type `JavaCompile`.
- **Task path** identifies a task across the entire build. `:compileJava` is a task in the root project; `:app:compileJava` is a task in the `app` subproject.

A task can have actions. For custom tasks written in Groovy, `doFirst` and `doLast` add actions that run before or after other actions:

~~~groovy
tasks.register('showBuildMessage') {
    doLast {
        println 'Build task executed'
    }
}
~~~

Registering tasks via `tasks.register(...)` allows Gradle to defer creating the task until needed. This is part of the configuration avoidance mechanism. When merely referencing an already registered task, `tasks.named(...)` is usually preferable to forcing Gradle to instantiate the task immediately.

### Types of Relationships Between Tasks

| Relationship | Meaning | Automatically pulls the referenced task into the graph? |
|---|---|---|
| `dependsOn` | The current task needs another task to finish before running | Yes |
| `mustRunAfter` | If both tasks are selected, the current task must run after the other task | No |
| `shouldRunAfter` | Suggests ordering when both tasks are selected; Gradle can ignore soft constraints to resolve the graph | No |
| `finalizedBy` | Registers a task to run after the specified task, commonly used for cleanup or summary | Yes, when the finalized task executes |

For example, the `packageApp` task depends on the `compileJava` task:

~~~groovy
tasks.register('packageApp') {
    dependsOn tasks.named('compileJava')
}
~~~

When requesting to run `packageApp`, Gradle adds `compileJava` to the graph and ensures it finishes before `packageApp`.

Conversely, `mustRunAfter` only adjusts ordering if both tasks were already selected. If only task A is requested, declaring that A runs after B does not mean B will automatically run. This is an important distinction between an **execution dependency relationship** and an **ordering constraint**.

The task graph is typically a directed acyclic graph (DAG). Edges represent relationships needed to schedule execution. Gradle can run independent tasks in parallel when build configuration and resources permit; therefore, do not infer that all tasks always run sequentially in a single list.

### Inputs, Outputs, and Task Outcomes

Gradle needs to know which data a task reads and which data it produces. Properly declared input/output properties help Gradle decide whether a task needs to re-execute or whether results can be reused.

- **Input** is data affecting the result, such as source files, configuration, or option values.
- **Output** is data the task creates, such as class files, test reports, or JARs.
- **Up-to-date check** compares input and output state with the previous run. If inputs have not changed and outputs remain valid, the task can be marked `UP-TO-DATE`.
- **Build cache** can restore previously produced outputs when cache conditions match, instead of re-running actions. Tasks must declare inputs/outputs accurately and satisfy caching requirements to use this mechanism safely.
- **Incremental task** can process only changed inputs rather than reprocessing all data.
- **Configuration cache** stores the configuration model to reduce configuration time on subsequent runs. It differs from the build cache, which focuses on task outputs.
- **Dependency cache** stores metadata and downloaded/resolved dependency components. It also differs from the two caches above.

Common outcome labels seen in logs are `SUCCESS`, `UP-TO-DATE`, `FROM-CACHE`, `NO-SOURCE`, `SKIPPED`, and `FAILED`. They describe a task's execution result; `UP-TO-DATE` or `FROM-CACHE` does not mean a task failed or was accidentally omitted.

## 3. Gradle Build Lifecycle

Gradle processes a build through three main phases. This is the **build lifecycle**, distinct from an application's business lifecycle and also distinct from a plugin's task list.

| Phase | What does Gradle do? | Examples of what happens |
|---|---|---|
| Initialization | Determines the build and participating projects | Reads settings script, locates root project and subprojects, connects included builds |
| Configuration | Evaluates configuration of relevant projects and prepares the task graph | Applies plugins, configures tasks, reads dependency declarations, and determines tasks to run |
| Execution | Executes tasks in the graph according to dependency relationships and ordering | Compiles Java, runs tests, creates JAR |

A key point to remember is that build scripts are evaluated during the **configuration** phase, whereas task actions run during the **execution** phase. Registering a task does not mean that task will run. A task only executes when requested directly or pulled into the graph through appropriate relationships.

For example:

~~~shell
./gradlew :app:test
~~~

Gradle initializes the build, configures necessary projects, identifies the `test` task in project `app` along with dependent tasks, and then executes that graph. Compilation and test-preparation tasks usually appear in the graph because `test` needs them.

You can preview the planned graph without executing actions using:

~~~shell
./gradlew :app:test --dry-run
~~~

The `--dry-run` option is helpful when you want to understand which tasks will be scheduled. It does not replace running a real build to verify results.

### Build Lifecycle Tasks

Plugins commonly provide aggregate tasks to group related work. With the Java plugin, familiar names include:

- `clean`: deletes the project's build output directory.
- `classes`: groups tasks that produce main classes and process resources.
- `test`: compiles and runs tests according to project configuration.
- `jar`: packages classes and resources into a JAR.
- `assemble`: groups artifact creation tasks.
- `check`: groups verification tasks, usually including tests.
- `build`: aggregate task typically combining `assemble` and `check`.

These are common conventions provided by plugins, not guarantees that every project has the exact same tasks. Other plugins can add to or alter the graph. For example, a Spring Boot application commonly has a `bootJar` task to create an executable JAR following the Spring Boot plugin's packaging layout.

The command:

~~~shell
./gradlew clean build
~~~

asks Gradle to run `clean` and `build` in the order requested on the command line. `clean` removes old outputs; `build` then performs the work needed to create artifacts and run checks wired into the graph. `build` itself is not a single compilation command.

## 4. Plugins, Extensions, and Conventions

A **plugin** adds a set of capabilities to a build or project. When applying a plugin, Gradle can create tasks, create configurations, provide extensions, establish conventions, and wire pieces together.

For example, the Java plugin provides familiar tasks and configurations to compile, test, and package Java. The Spring Boot plugin adds a Spring Boot application packaging workflow, including the `bootJar` task when appropriate.

Commonly used plugins DSL syntax:

~~~groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.3.5'
}
~~~

Plugins can be found via plugin repositories configured in the settings script, typically in the `pluginManagement` block. How versions and repositories are declared for plugins belongs to the plugin resolution mechanism; it is related to, yet distinct from, repositories used to resolve project libraries.

Some plugin categories:

- **Core plugins** provided by Gradle, such as `java`, `java-library`.
- **Community or third-party plugins** provided externally, such as the Spring Boot plugin.
- **Script plugins** are scripts applied to share configuration; they typically lack the packaging and version management of binary plugins.
- **Binary plugins** are plugins packaged as reusable components.
- **Convention plugins** package shared conventions across multiple projects, such as Java version, testing rules, or code quality configuration.

Three commonly confused terms:

| Term | Role |
|---|---|
| Plugin | Adds capabilities and conventions to a build/project |
| Extension | Configuration object provided by a plugin so users can adjust behavior |
| Task | Concrete work that can be added to the graph and executed |

For example, a plugin may provide an extension to configure the Java version while also registering a compilation task. The extension holds configuration; the task uses that configuration when performing work.

## 5. Dependencies, Configurations, and Repositories

A **dependency** is a component that a project needs. For Java, dependencies are usually external libraries or another project in the same build. Project dependencies must be distinguished from task dependencies:

- Project/module dependencies answer the question: which libraries/projects does the source code or runtime need?
- Task dependencies answer the question: which task must finish before which other task?

A library declared in a dependency configuration does not automatically mean a specific task will run. Conversely, `dependsOn` between two tasks is not a way to declare a Java library.

### Dependency Configurations

In Gradle, dependencies are usually declared into a **configuration**. A configuration describes a group of dependencies and how they are used or exposed. With the Java plugin, common names include:

| Configuration | General Purpose |
|---|---|
| `implementation` | Dependencies needed for internal compilation and running of the project |
| `api` | Dependencies exposed on the compile API of consumers; commonly used with the Java Library plugin |
| `compileOnly` | Present on the compile classpath but not placed on the runtime classpath in the normal way |
| `runtimeOnly` | Needed at runtime but not needed on the compile classpath |
| `testImplementation` | Dependencies used to compile tests |
| `testRuntimeOnly` | Dependencies needed only when running tests |
| `compileClasspath` | Resolved classpath for compilation; typically a resolvable configuration |
| `runtimeClasspath` | Resolved classpath for running; typically a resolvable configuration |

Declarable configurations like `implementation` and `testImplementation` are normally where dependencies are added. Configurations like `compileClasspath` and `runtimeClasspath` represent resolved sets for a specific purpose. Do not arbitrarily add dependencies to configurations intended only for resolution or consumption by downstream consumers.

The difference between `implementation` and `api` matters most when building libraries. `implementation` keeps a dependency inside the library's implementation; `api` makes that dependency appear on the compile API visible to projects consuming the library. For a typical Java application, `implementation` is a sensible default for most libraries used by application code.

Example declaration:

~~~groovy
dependencies {
    implementation 'org.slf4j:slf4j-api:2.0.16'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.0'
    runtimeOnly 'com.h2database:h2:2.3.232'
}
~~~

### Dependency Coordinates and Dependency Types

A Maven dependency is usually identified by coordinates:

~~~text
group:name:version
~~~

For example, `org.slf4j:slf4j-api:2.0.16` has group `org.slf4j`, module name `slf4j-api`, and version `2.0.16`.

Common declaration types:

- **External module dependency**: a library distributed via a repository, usually using group/name/version coordinates.
- **Project dependency**: depends on another project in the same build, e.g., `implementation project(':library')`.
- **File dependency**: references a JAR file directly. This approach provides less metadata than repository-managed dependencies and does not automatically supply full transitive dependency information.

Transitive dependencies are dependencies that a library itself depends on. Gradle builds a dependency graph from direct declarations and the metadata of related modules. If multiple branches request different versions, Gradle applies version resolution rules and metadata to select the appropriate component. When repeatability across builds is needed, versions can be centrally managed and dependency locking can be used.

### Repositories Used to Locate Dependencies

A repository is where Gradle searches for dependency metadata and files. For example:

~~~groovy
repositories {
    mavenCentral()
}
~~~

Declaring dependencies tells Gradle which components the project needs; declaring repositories tells Gradle where those components can be found. Declaring dependencies without an appropriate repository can lead to module-not-found errors.

A few distinctions:

- `mavenCentral()` is a commonly used public repository for fetching Maven libraries.
- `mavenLocal()` searches in the local Maven repository on the running machine; results can differ across machines.
- Plugin repositories in `pluginManagement` serve plugin resolution.
- Repositories in a project's `repositories` block serve project dependency resolution.

**Dependency resolution** is the process by which Gradle locates modules, reads metadata, selects versions/variants, and downloads needed components. It occurs when a configuration needs to be resolved, typically when a task requires the corresponding classpath.

### Variants and Capabilities

A module can provide multiple variants, such as variants for compile, runtime, a specific platform, or a library flavor. Gradle uses attributes and metadata to pick the variant matching a consumer's needs. Capabilities help describe the capability a component provides and assist in detecting conflicts when multiple components provide the same capability.

At a basic level, just remember that a dependency is not always a single JAR chosen solely by name and version; a module's metadata can also determine which variant fits the configuration being resolved.

## 6. Artifacts and the Packaging Process

An **artifact** is a file created or supplied as an output of a build. In a Java project, an artifact is usually a JAR; a web application can produce a WAR; a distribution workflow can also produce a ZIP containing documentation or multiple files.

Some related terms:

- **Output** is the result produced by a task. An output can be one file, multiple files, or a directory.
- **Archive** is a file packaging multiple contents, such as JAR, WAR, or ZIP.
- **Archive task** is a task that creates an archive; for example, `jar` creates a JAR per the Java plugin configuration.
- **Classifier** distinguishes artifact variants sharing the same name and version, such as `sources` or `javadoc`.
- **Publication** describes what will be published, including artifacts and required metadata.
- **Artifact repository** is where published artifacts are stored for consumers to download.

Typically, a project's archive outputs reside under the `build/` directory, such as `build/libs/`. This is a conventional location, not a guarantee for every task. Inspect task outputs or archive configuration when you need to determine the exact path.

For example, the Java plugin has a `jar` task. The Spring Boot plugin can provide `bootJar` to package a Spring Boot application in an executable JAR format. The two artifacts have different purposes and packaged contents; which task exists and is used depends on plugins and project configuration.

Three steps should be distinguished:

1. **Creating the artifact**: tasks like `jar` or `bootJar` produce the file.
2. **Including the artifact in a publication**: publication configuration specifies the artifact and metadata to publish.
3. **Publishing the artifact**: a publish task transfers the publication to the target repository.

A JAR sitting in `build/libs/` does not mean it has been published to a Maven repository. Similarly, a dependency downloaded from a Maven repository is an artifact supplied by another module, not an output just produced by the current build.

## 7. Putting the Concepts Together into a Real Flow

Suppose a Java project has source code in `src/main/java`, tests in `src/test/java`, and applies the Java plugin. When running:

~~~shell
./gradlew clean build
~~~

The process can be read across these layers:

1. **Wrapper and build**: the Wrapper selects the repository's Gradle version and launches the build.
2. **Initialization**: Gradle reads the settings script to identify the root project and subprojects.
3. **Configuration**: the Java plugin is applied; the plugin provides tasks such as `compileJava`, `test`, `jar`, `assemble`, `check`, and dependency configurations. Gradle reads dependency declarations and prepares the task graph needed for `build`.
4. **Dependency resolution**: when a task needs the compile classpath or runtime classpath, Gradle resolves the corresponding configuration from declared repositories.
5. **Execution**: tasks for compiling source code, processing resources, compiling/running tests, and packaging execute according to the graph. Independent tasks can run in parallel if conditions permit.
6. **Outputs and artifacts**: class files, test reports, and the JAR are created in the build directory per configuration. The JAR is an artifact that can be used in a subsequent step or included in a publication.

A simple graph can be visualized as follows; the actual graph is determined by the project's plugins and configuration:

~~~text
                         build
                        /     \
                   assemble   check
                      |         |
                     jar       test
                      |         |
                    classes  testClasses
                      |         |
                compileJava  compileTestJava
~~~

The diagram highlights only high-level relationships. The actual graph may also include tasks for processing resources, additional checks, code generation, formatting checks, or tasks added by other plugins.

## 8. Common Confusions

| Easily Confused | Accurate Understanding |
|---|---|
| `build` is a compile command | `build` is usually an aggregate task connecting packaging and verification work |
| Every task runs every time Gradle is invoked | Tasks only run when selected into the graph; some tasks may be `UP-TO-DATE`, from cache, or skipped |
| `mustRunAfter` is the same as `dependsOn` | `mustRunAfter` only orders two already-selected tasks; `dependsOn` creates a dependency and pulls the needed task into the graph |
| A plugin is a task | A plugin adds capabilities; a plugin can create multiple tasks and configurations |
| An extension is where work executes | An extension is a configuration model; tasks perform work |
| `implementation` is a task | It is a configuration used to declare dependencies |
| Library dependencies are the same as task dependencies | One connects components; the other connects units of work in the task graph |
| Repository and artifact are the same thing | A repository is a storage/distribution location; an artifact is a file stored or consumed |
| A JAR in `build/libs` is already published | Creating a file and publishing a file are two separate steps |
| The build lifecycle is a fixed order of tasks | The build lifecycle consists of initialization, configuration, and execution; the task graph varies by request and plugins |

When encountering a term in logs or build scripts, place it into the right layer: does it describe build structure, processing phase, work item, relationship between work items, input library, or output file? Identifying the right layer usually helps locate the exact place to read or configure.

## 9. Quick Reference Map

| If the question is... | Look at... |
|---|---|
| Which projects are in the build? | `settings.gradle`, `include`, `includeBuild` |
| Which capabilities does the project apply? | The `plugins` block and applied plugins |
| Which tasks will run? | Requested task, `dependsOn`, task graph, `--dry-run` |
| Why does a task run before/after another task? | `dependsOn`, `mustRunAfter`, `shouldRunAfter`, `finalizedBy` |
| Why didn't a task re-run? | Inputs/outputs, up-to-date check, build cache |
| Which libraries does the project need? | The `dependencies` block |
| Where does Gradle look for libraries? | The `repositories` block and `pluginManagement` |
| Which version/variant is selected? | Dependency graph, metadata, constraints, and attributes |
| Which files are created? | Task outputs and the `build/` directory |
| How is the artifact distributed? | Publication and artifact repository |

When reading a build script, you can trace the chain: plugins provide conventions and capabilities; configurations receive dependencies; tasks use source code, resources, and dependencies to produce outputs; the task graph together with the build lifecycle decides when work is configured and executed; an artifact is one of the outputs that can be stored or distributed.
