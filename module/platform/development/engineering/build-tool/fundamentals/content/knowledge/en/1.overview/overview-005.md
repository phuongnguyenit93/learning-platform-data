# Build Automation and Dependency Management: Two Core Responsibilities

A Java project may consist of only a few classes, yet turning source code into a runnable application still requires multiple steps: fetching needed libraries, compiling, processing resources, compiling and running tests, packaging, and preparing the product for a deployment environment. As the project grows, these steps must be executed consistently across multiple developers' machines and CI servers.

A build tool solves that work through two closely related groups of responsibilities:

- **Build automation:** describing and orchestrating the tasks needed to verify, compile, and produce outputs from source code.
- **Dependency management:** identifying the libraries a project needs, locating them in repositories, resolving versions, and supplying the right classpath for each task.

These two responsibilities often appear in the same configuration file, yet they answer two different questions. Build automation answers *what work needs to be done and in what order?* Dependency management answers *which components are needed to perform that work?*

## 1. Why Does a Project Need a Build Tool?

In theory, one could use `javac` to compile each file, manually find JAR files, assemble them into a classpath, invoke a testing tool, and use `jar` to package. This manual approach quickly becomes unmanageable:

- A forgotten step can leave the artifact missing resources or required classes.
- Different machines might use different library versions or command invocations.
- When a file changes, it is hard to know exactly which steps need to be re-run.
- A multi-module project can have hundreds of relationships between build steps and libraries.
- CI machines need an automated workflow that does not rely on manual developer actions.

A build tool puts the workflow into readable configuration, divides work into tasks or phases, manages dependency relationships between them, and executes them under unified rules. It can also download libraries from repositories and construct classpaths for each group of tasks.

```mermaid
flowchart TD
    A["Source code and resources"] --> B["Build automation"]
    C["Dependency declarations"] --> D["Dependency resolution"]
    E["Repositories"] --> D
    D --> F["Dependency graph and classpath"]
    F --> B
    B --> G["Compile"]
    G --> H["Test"]
    H --> I["Package"]
    I --> J["JAR / WAR / artifact"]
```

The diagram shows where the two responsibilities meet at execution time: build tasks require resolved libraries to compile or run tests.

## 2. First Responsibility: Build Automation

### 2.1. A Build Is a Multi-Task Workflow

A build is the process of turning project inputs into testable or distributable outputs. For a typical Java application, tasks generally include:

1. Validating configuration and preparing the build environment.
2. Compiling main source code.
3. Copying or processing resources such as configuration files, templates, and static files.
4. Compiling test source code.
5. Running automated tests.
6. Packaging classes and resources into a JAR or WAR.
7. Performing additional steps such as code quality checks, documentation generation, or creating distribution artifacts.

Not every project needs all steps. A build tool enables a project to describe the tasks appropriate for its structure and goals.

### 2.2. Tasks and Relationships Between Tasks

In Gradle, a **task** is a named unit of work, such as `compileJava`, `test`, or `jar`. A task can declare inputs, outputs, and tasks that must finish before it. The build tool uses those relationships to construct a task graph.

For example, the `test` task requires compiled test classes and the application's main classes. Thus, when asked to run `test`, Gradle can execute the necessary prerequisite tasks before running the test suite. The user does not have to manually invoke individual commands in order.

```mermaid
flowchart TD
    A["compileJava"] --> C["classes"]
    B["processResources"] --> C
    C --> D["compileTestJava"]
    E["processTestResources"] --> F["testClasses"]
    D --> F
    F --> G["test"]
    C --> H["jar"]
```

This illustrates typical relationships of the Java plugin. The actual task graph is constructed by Gradle from the project's plugins and configuration; do not assume every project has the exact same graph.

The task graph also helps the build tool avoid unnecessary work. If a task's inputs and outputs remain valid, the task can be marked `UP-TO-DATE`. Some tasks can also use the build cache to reuse outputs previously generated from the same set of inputs. This mechanism speeds up builds, though it is only reliable when tasks declare inputs and outputs accurately.

### 2.3. Plugins Provide Ready-Made Build Workflows

Build tools do not require developers to define every task from scratch. Plugins package common conventions and tasks so projects can reuse them.

For example, the Gradle Java plugin provides familiar tasks and configurations such as:

| Task | Role |
|---|---|
| `compileJava` | Compiles main Java source code |
| `processResources` | Processes and copies main resources |
| `classes` | Aggregates necessary outputs of the main source code |
| `compileTestJava` | Compiles test source code |
| `test` | Runs automated tests |
| `jar` | Packages classes and resources into a JAR |
| `build` | Combines verification and main artifact creation steps of the Java plugin |

Plugins help projects follow a familiar workflow. Projects can still add custom tasks or reconfigure behavior when specific needs arise.

### 2.4. How Does Gradle Execute a Build?

Gradle generally processes a build run across three phases:

- **Initialization:** determines the build and participating projects.
- **Configuration:** reads build scripts, applies plugins, configures projects, and determines relevant tasks.
- **Execution:** executes the tasks in the determined task graph.

This division matters when writing build scripts. Configuration actions should describe the work to be done; they should not arbitrarily read many files, call external services, or perform heavy work directly during the configuration phase. If every run performs those operations, even when running only a small task, build startup time can increase significantly.

### 2.5. Running the Build Workflow

With the Gradle Wrapper, common commands are:

```bash
# List runnable tasks
./gradlew tasks --all

# Run tests; Gradle automatically runs necessary prerequisite tasks
./gradlew test

# Run main build steps provided by plugins
./gradlew build

# Delete old build outputs and then build again
./gradlew clean build
```

On Windows, `gradlew.bat` can be used instead of `./gradlew`. The wrapper allows the project to specify the Gradle version to use, so developers and CI do not have to rely on a globally installed Gradle version that may differ.

The `build` command is not a generic name for every imaginable operation. It is a task defined by a plugin or build script. With the Java plugin, this task combines verification and artifact creation steps according to plugin conventions.

## 3. Second Responsibility: Dependency Management

### 3.1. What Is a Dependency?

A dependency is a component a project needs to compile, run, test, or perform another task. That component can be:

- An external library distributed as a JAR.
- Another module within the same build system.
- A plugin or tool serving the build process.
- A library needed only when running tests or only at runtime.

If managed manually, developers must find JAR files themselves, download the right versions, store them, and assemble them into the appropriate classpath. That approach scales poorly and easily leads to machines using different sets of libraries.

Dependency management allows declaring needs at the level of coordinates and rules. The build tool is responsible for locating artifacts, reading metadata, resolving the dependency tree, and supplying the necessary files to the build.

### 3.2. Coordinates of a Library

In the Maven ecosystem, an artifact is usually identified by three main components:

```text
group : artifact : version
```

For example:

```text
org.slf4j : slf4j-api : 2.0.13
```

- `group` identifies the publishing group or organization.
- `artifact` is the component name.
- `version` specifies the exact version.

Coordinates tell the build tool exactly which artifact to look for in a repository. Metadata accompanying an artifact can also describe other dependencies, version info, and how that component should be consumed.

### 3.3. A Repository Is Where Artifacts Are Stored

A repository is a storage location for artifacts and metadata. A Java project can use a public repository like Maven Central, an organization's private repository, or a development team's internal repository.

When resolving dependencies, the build tool searches for artifacts by coordinates in the configured repositories. If an artifact does not exist in an accessible location, or if there are network or credential issues, the resolution step fails.

Repositories declared for application dependencies must also be distinguished from locations distributing build plugins. In Gradle, `repositories` in `build.gradle` typically declares where to find libraries for the project; `pluginManagement.repositories` in `settings.gradle` controls where to find plugins declared in the `plugins` block.

### 3.4. Dependency Configurations Define Usage Scope

Not every library needs to appear on every classpath. A library may only be needed at compile time, only at runtime, or only for testing. Gradle uses **configurations** to represent those scopes.

With the Java plugin, some common configurations are:

| Configuration | Purpose |
|---|---|
| `implementation` | Libraries serving main source code and needed for application runtime |
| `compileOnly` | Libraries needed for compilation but not placed on the runtime classpath by this configuration |
| `runtimeOnly` | Libraries needed at runtime but not needed to compile main source code |
| `testImplementation` | Libraries serving test compilation and execution |
| `testRuntimeOnly` | Libraries needed only when running tests |
| `annotationProcessor` | Annotation processors used during compilation |

For example, source code may reference an API at compile time, while the implementation of that API is supplied when the application runs. If declared in the wrong scope, a build may compile successfully yet fail at startup due to a missing class at runtime; or conversely, an unnecessary library may end up on the compile classpath.

With the `java-library` plugin, there is also the `api` configuration to represent dependencies belonging to the public API that the module must expose to consuming modules. Only use `api` when the dependency is genuinely part of the API that module consumers must see; ordinary internal dependencies should be declared with `implementation`.

### 3.5. Transitive Dependencies Form a Graph

A library can depend on other libraries. When a project declares library A, the build tool may need to also download B and C because A's metadata declares them. These are **transitive dependencies**.

Illustrative example:

```text
Application
└── Library A
    ├── Library B
    │   └── Library D
    └── Library C
```

The application directly declares A, yet the post-resolution classpath may include A, B, C, and D. Thanks to transitive dependencies, library consumers do not need to re-declare every foundational component that a library already publishes.

However, transitive dependencies can also pull an unexpected library into the project. Therefore, it is important to know how to inspect the dependency graph and trace why a library appears.

### 3.6. Handling Multiple Version Requests

A dependency graph may request multiple versions of the same module. For instance, the application declares library X version 2, while library A requests X version 1.

The build tool needs to apply conflict resolution rules to decide which version is used. Specific rules depend on the build tool, metadata, and project configuration. Do not assume that merely adding a dependency line guarantees the desired version will be chosen.

Common ways to manage versions include:

- Declaring explicit versions for direct dependencies.
- Using a **platform/BOM** to centrally manage a set of compatible versions.
- Using version constraints to describe allowed or preferred versions.
- Using dependency locking to record resolved versions for locked configurations.
- Inspecting the dependency graph when a library has an unexpected version.

With Gradle, do not casually use dynamic versions like `1.+` or `latest.release` for builds that need to be reproducible. Resolution results can change depending on when the build runs as new versions appear in the repository. If a project needs to update proactively, perform controlled updates and record the chosen versions.

### 3.7. Direct and Transitive Dependencies Should Be Distinguished

A direct dependency is one declared by the project itself. A transitive dependency appears because another dependency's metadata requests it.

When an application directly uses an API, the library providing that API should be declared directly in the project. Do not rely on another library accidentally pulling it in via a transitive dependency. If the intermediate dependency changes its metadata or is removed, the application's source code may no longer compile.

Conversely, there is no need to redundantly declare every transitive dependency that the application does not directly use. Let library metadata describe the components it needs, and inspect the graph when investigation is necessary.

## 4. Two Responsibilities Collaborating in a Build

Build automation and dependency management can be visualized as two sequential parts:

1. The build script describes tasks to run and relationships between them.
2. Dependencies are declared in appropriate configurations.
3. The build tool resolves dependencies from repositories and builds classpaths for each configuration.
4. When a task needing that classpath executes, the build tool supplies the resolved artifacts.
5. Compilation, testing, and packaging tasks produce the project's outputs.

Example with Gradle Groovy DSL:

```groovy
plugins {
    id 'java'
}

group = 'com.example'
version = '1.0.0'

repositories {
    mavenCentral()
}

dependencies {
    // Used in main source code and when the application runs
    implementation 'org.slf4j:slf4j-api:2.0.13'

    // Used to compile and run tests
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.3'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

In this example:

- `plugins` applies the Java plugin, providing standard tasks and configurations for a Java project.
- `repositories` declares where Gradle looks for artifacts.
- `dependencies` declares libraries and the configuration each library belongs to.
- `tasks.named('test')` configures how the test task runs.
- When calling `./gradlew test`, Gradle constructs the needed task graph, resolves dependencies for compile/test, and then executes the tasks.

A single command can clearly reveal both responsibilities:

```bash
./gradlew clean test
```

`clean` and `test` belong to the task workflow of build automation. Downloading JUnit, resolving its version, and placing JUnit on the test classpath belong to dependency management. The `test` task uses the resolved dependency to execute tests.

## 5. Same Idea in Gradle and Maven

Both Gradle and Maven support build automation and dependency management, though they describe the workflow differently.

| Aspect | Gradle | Maven |
|---|---|---|
| Common configuration | `build.gradle` or `build.gradle.kts` | `pom.xml` |
| Build description | Tasks and task graph | Lifecycle phases and plugin goals |
| Dependency declaration | `dependencies` block with configuration | `dependencies` block with scope |
| Repository declaration | `repositories` block | `repositories` block |
| Running builds | Gradle Wrapper, e.g., `./gradlew build` | Maven Wrapper, e.g., `./mvnw package` |

In Maven, a dependency can be declared as follows:

```xml
<dependencies>
    <dependency>
        <groupId>org.slf4j</groupId>
        <artifactId>slf4j-api</artifactId>
        <version>2.0.13</version>
    </dependency>
</dependencies>
```

When running `./mvnw package`, Maven walks through the required phases of the `default` lifecycle while resolving dependencies to supply classpaths for plugin goals such as compile and test. With Gradle, users request tasks; with Maven, users typically request lifecycle phases. Both coordinate work orchestration with supplying required libraries.

## 6. Identifying Which Responsibility an Error Belongs To

Understanding the two responsibilities helps isolate errors faster. Some common symptoms:

| Symptom | Where to Check First |
|---|---|
| `Could not resolve ...` or unable to download artifact | Repository, coordinates, version, network, and credentials of dependency management |
| `package ... does not exist` or `cannot find symbol` | Whether the dependency is declared, whether it is on the compile classpath, and whether source code imports it properly |
| Compiles successfully but fails at runtime with `ClassNotFoundException` or `NoClassDefFoundError` | Whether the library is on the runtime classpath or in the deployment artifact |
| Requested task not found | Whether the plugin has been applied, whether the task name is right, and whether the task belongs to the running project |
| Task does not run although output already exists | Check `UP-TO-DATE` status, inputs/outputs, and task relationships |
| Build works on local machine but fails on CI | JDK/Gradle versions, environment configuration, repositories, credentials, and dependency reproducibility |

Do not immediately conclude that every compile error is caused by a missing dependency. A `cannot find symbol` error can also stem from a misspelled class name, wrong package, missing import, or ungenerated source code. Read the error message and identify the failing task before changing the build script.

### 6.1. Inspecting Tasks and the Dependency Graph

Some helpful Gradle commands when investigating:

```bash
# View project tasks
./gradlew tasks --all

# View dependency trees of configurations
./gradlew dependencies

# View why a module was selected in a specific configuration
./gradlew dependencyInsight --dependency slf4j-api --configuration runtimeClasspath

# Run a task with more detailed logs
./gradlew test --info
```

`dependencies` shows which dependencies reside in each configuration's graph. `dependencyInsight` helps trace which dependency brought a module into the graph and why a version was chosen. The configuration name to inspect must match the actual plugins and project.

## 7. Keeping Builds Stable and Reproducible

A useful build needs to give consistent results when run on developer machines and CI. The following practices support that goal:

**Use the Wrapper and standardize the JDK.** Commit the required Gradle Wrapper or Maven Wrapper files. Configure Java toolchains or the CI environment so builds use an agreed-upon JDK version.

**Manage dependency versions intentionally.** Prefer explicit versions, BOMs/platforms, or version catalogs when appropriate. Avoid relying on dynamic versions in workflows requiring stable results.

**Lock and verify dependencies when a project needs high reproducibility.** Dependency locking records resolved versions; dependency verification can check artifact checksums or signatures. These two mechanisms serve different goals: one fixes version selection, while the other verifies artifact integrity.

**Keep configurations within their proper scope.** Use `implementation`, `compileOnly`, `runtimeOnly`, and test configurations for their intended purposes. Proper scoping keeps classpaths clean and prevents accidentally leaking internal dependencies.

**Declare task inputs and outputs accurately.** This helps Gradle determine when a task must re-run and when outputs can be reused. Tasks with side effects that do not declare inputs/outputs completely can cause builds to produce stale results or become hard to reproduce.

**Run the same workflow in CI.** CI should invoke the Wrapper and the tasks/phases agreed upon by the team, such as `./gradlew clean build`. Do not rely on manually downloaded JARs or libraries that exist only in one developer's personal directory.

**Distinguish caching from dependency declarations.** Caching helps avoid re-downloading artifacts or recomputing outputs. Caching does not replace dependency declarations and is not the source of truth for the versions a project intends to use.

## 8. Practice Reading a Build Script

Revisit the Gradle example in section 4 and try answering the following questions after reading it:

1. Which plugin provides Java tasks like `compileJava`, `test`, and `jar`?
2. Where will Gradle look for `slf4j-api` and JUnit?
3. Why is JUnit declared using `testImplementation` instead of `implementation`?
4. When running `./gradlew test`, which tasks must finish before the `test` task?
5. If compilation succeeds but running the application misses an SLF4J class, which configuration and which classpath need to be checked?

You can verify for yourself using `./gradlew tasks --all`, `./gradlew dependencies`, and `./gradlew dependencyInsight`. The goal is to practice separating configuration that describes work from configuration that describes required libraries.

When reading any build script, sequentially identify which plugins create which tasks, how the task graph is wired, which configurations declare dependencies, and which repositories are responsible for supplying artifacts. Grasping these four points helps you understand most of a Java project's build workflow without having to start by reading all of the application's source code.
