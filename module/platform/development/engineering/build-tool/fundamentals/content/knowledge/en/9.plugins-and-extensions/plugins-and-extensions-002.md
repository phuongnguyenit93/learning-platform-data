# How Plugins Provide Tasks, Conventions, and Configuration

Gradle and Maven provide build orchestration mechanisms, but the build engine itself does not need to know the details of every technology a project might use. A Java project might need to compile source code, process resources, run tests, package JARs/WARs, generate documentation, run quality checks, or build container images. **Plugins** add that specialized knowledge and behavior to the build tool.

A plugin typically does three related things: it registers units of work (tasks or goals), applies conventions so the project has a predictable default structure and behavior, and exposes configuration so users can customize that behavior. As a result, build scripts can describe what the project needs at a higher level rather than rewriting the entire command chain for every type of task.

## 1. What Is a Plugin and Why Do Build Tools Need Plugins?

The build engine is responsible for reading configuration, planning, and executing work. However, it cannot assume every project is a Java application, a Kotlin library, a Spring Boot service, or a frontend project. A plugin is an extension that adds rules for a specific kind of work or technology.

For example, in Gradle:

- The `java` plugin adds Java source sets and tasks such as `compileJava`, `processResources`, `test`, `jar`, `check`, `assemble`, and `build`.
- The `application` plugin adds configuration for a Java application with a main class, along with tasks for running and distributing the application.
- The Spring Boot plugin adds configuration and tasks for packaging and running Spring Boot applications, such as `bootJar` and `bootRun` when the plugin and corresponding conditions are applied.
- A quality-checking plugin can add source analysis, style checking, or reporting tasks.

In Maven, plugins provide goals and bind them to lifecycle phases. For example, the Maven Compiler Plugin compiles source code, the Surefire Plugin runs unit tests, and the Maven JAR Plugin builds the JAR in the `package` phase according to default lifecycle bindings or project configuration.

Plugins allow reusing packaged practices. A team can use the same plugin across multiple modules and only configure the necessary differences. When the plugin is updated, modules can receive bug fixes or new behavior without copying build logic into each file.

### 1.1. Plugins Add Capabilities to the Build

You can visualize the relationship as follows:

```mermaid
flowchart TD
    A["Build engine: Gradle / Maven"] --> B["Read configuration and orchestrate build"]
    C["Java Plugin"] --> D["Source sets, compile, test, JAR"]
    E["Spring Boot Plugin"] --> F["bootJar, bootRun, and Boot configuration"]
    G["Quality Plugin"] --> H["Analysis, checks, reports"]
    C --> A
    E --> A
    G --> A
    B --> I["Task graph or lifecycle execution"]
    D --> I
    F --> I
    H --> I
    I --> J["Artifacts and reports"]
```

This diagram illustrates the general concept. A plugin can register tasks, configure tasks created by other plugins, add dependency configurations, or provide extensions. Not every plugin performs all of these actions.

### 1.2. Plugins Are Not Application Dependencies

Both plugins and application libraries can be downloaded from repositories, but they serve different phases and purposes:

| Component | Purpose | Examples |
|---|---|---|
| Build plugin | Extends how the build is configured or executed | Gradle Java plugin, Spring Boot Gradle plugin |
| Application dependency | Provides classes/APIs for application source code or runtime | Jackson, Spring Web, JDBC driver |
| Build tool | Orchestrates build configuration and execution | Gradle, Maven |
| JDK/toolchain | Provides the compiler and Java environment | JDK 17, JDK 21 |

In Gradle, `plugins { ... }` applies plugins to the build. The `dependencies { ... }` block declares libraries on configurations such as `implementation` or `testImplementation`. These two blocks are not interchangeable.

In Maven, application dependencies are typically declared under `<dependencies>`, whereas build plugins reside under `<build><plugins>`. A plugin can have its own dependencies to run the plugin itself; those dependencies do not automatically become runtime libraries of the application.

## 2. Three Core Capabilities: Tasks, Conventions, and Configuration

### 2.1. Tasks or Goals: Executable Work

Plugins provide units of work that the build tool can execute.

In Gradle, the unit of work is a **task**. For example, the Java plugin registers tasks for compilation, resource processing, testing, and packaging. Tasks have inputs, outputs, and dependency relationships. When a user runs `./gradlew build`, Gradle constructs the task graph from the requested task and configured relationships.

In Maven, the unit of plugin execution is a **goal**. A goal can be invoked directly or bound to a lifecycle phase. For example, the `compiler:compile` goal of the Maven Compiler Plugin typically runs in the `compile` phase of the default lifecycle; the `surefire:test` goal runs unit tests in the `test` phase.

Plugins allow users to invoke work using meaningful names. Developers do not need to manually write `javac` commands, scan `.java` files, construct classpaths, and package JARs for every project.

### 2.2. Conventions: Sensible Defaults for a Project Type

Conventions are default choices applied by a plugin so projects can follow a common structure.

For example, Gradle's Java plugin uses familiar source sets such as `main` and `test`, along with default directories:

```text
src/
├── main/
│   ├── java/
│   └── resources/
└── test/
    ├── java/
    └── resources/
```

When using the default layout, the build script does not need to list every source file. The plugin recognizes `src/main/java` as the main source location and `src/test/java` as the test source location according to the Java plugin's conventions.

Plugins can also establish default task relationships. For example, the Java plugin's `build` task groups assembly and verification work; `check` groups verification steps. As a result, users only need to invoke lifecycle tasks instead of listing every individual component task.

Conventions reduce repetitive configuration, though not every project must keep all defaults unchanged. When a project structure differs, you can configure the corresponding source sets or extensions. Make changes via the APIs provided by the plugin rather than assuming every plugin follows identical rules.

### 2.3. Extensions or Configuration Parameters: Customizing Behavior

Plugins typically expose a configuration point so users can adjust default behavior.

In Gradle, an **extension** is a configuration object added to the project by a plugin. The Java plugin provides a `java` extension for configuring the toolchain and Java-related settings. The Spring Boot plugin provides its own extension to configure its features.

Example:

```groovy
plugins {
    id 'java'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

The Java plugin provides the `java` extension; the build script configures the toolchain through this extension. If neither the Java plugin nor another plugin creating that extension is applied, the `java { ... }` block will have no configuration object to target.

In Maven, plugins typically provide parameters for each goal. Users configure parameters inside the plugin's `<configuration>`, or supply values via properties supported by the plugin. Maven does not use Gradle's extension model; instead, it uses the POM, plugin parameters, executions, and lifecycle bindings.

## 3. How Are Gradle Plugins Applied?

Gradle has core plugins and external (community or third-party) plugins. Core plugins are distributed with Gradle; external plugins are typically fetched from a plugin repository or a configured plugin resolution mechanism.

### 3.1. Applying Core Plugins

A simple example:

```groovy
plugins {
    id 'java'
}
```

When Gradle applies the `java` plugin, the plugin adds Java components to the project. You can inspect provided tasks with:

```bash
./gradlew tasks --all
```

Common tasks visible after applying the Java plugin include:

| Task | Role |
|---|---|
| `compileJava` | Compiles main Java source code |
| `processResources` | Processes main resources |
| `classes` | Aggregates outputs required for the main source set |
| `compileTestJava` | Compiles test source code |
| `test` | Runs tests belonging to the test source set |
| `jar` | Builds the project's JAR |
| `check` | Runs verification steps attached to the lifecycle |
| `assemble` | Assembles artifacts |
| `build` | Lifecycle task combining verification and assembly |

The actual list of tasks depends on the plugins, Gradle version, and project configuration. Running `tasks --all` helps discover available tasks, though it is not a full report of the task graph for a specific build invocation.

### 3.2. Applying External Plugins via the Plugins DSL

External plugins are normally declared with an ID and version:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.3.5'
}
```

The example uses the Spring Boot Gradle plugin to demonstrate syntax. Real projects must select a plugin version compatible with their Gradle, JDK, and Spring Boot versions. The Plugins DSL enables Gradle to identify plugins right during the build configuration phase.

For external plugins, Gradle needs to know where to resolve them. Repositories can be declared in `settings.gradle`:

```groovy
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
```

`pluginManagement` is where plugin discovery is configured and where plugin versions can be managed for the build. Repositories used to resolve plugins are not synonymous with `repositories { ... }` used to resolve application dependencies.

### 3.3. Centralizing Plugin Version Management

In multi-module builds, each module should not independently pick a different plugin version if the whole system needs to share the same version. Versions can be managed in settings or the root build.

Example in `settings.gradle`:

```groovy
pluginManagement {
    plugins {
        id 'org.springframework.boot' version '3.3.5'
    }
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
```

The root `build.gradle` can declare a plugin so it is available to subprojects without applying it to the root:

```groovy
plugins {
    id 'org.springframework.boot' version '3.3.5' apply false
}
```

Subprojects apply the plugin when needed:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot'
}
```

`apply false` means the plugin is brought into the build's plugin resolution scope without being applied to the current project. Only modules that need the capability apply the plugin. This organization standardizes versions and avoids enabling a plugin with unnecessary behavior on every project.

For large projects, a version catalog can also manage plugin aliases in `gradle/libs.versions.toml`, which are then referenced inside `plugins { ... }`. Choose one consistent version management mechanism to prevent the same plugin from being declared in multiple places with different versions.

### 3.4. How Gradle Plugins Modify a Project

At the implementation level, a Gradle plugin typically implements the `Plugin<Project>` interface and defines its behavior in the `apply` method.

A simple model:

```groovy
class GreetingPlugin implements Plugin<Project> {
    void apply(Project project) {
        project.tasks.register('greet') {
            group = 'example'
            description = 'Prints a greeting.'
            doLast {
                println 'Hello from a Gradle plugin'
            }
        }
    }
}
```

This snippet illustrates the concept of implementing a plugin in Groovy; a plugin can be packaged in dedicated build logic and requires metadata so Gradle can locate it by ID. In production plugins, use strongly typed task classes, declare inputs/outputs, and avoid running heavy work during the configuration phase.

When `apply` is called, a plugin can:

- Add extensions to `project.extensions` for user configuration.
- Register tasks via `project.tasks.register(...)`.
- Create dependency configurations to resolve libraries needed by the plugin or tasks.
- Configure tasks created by other plugins.
- Register callbacks to react when another plugin is applied.
- Establish source set, compiler, test, or artifact conventions.

A plugin should not perform compilation, testing, or large downloads directly inside `apply`. Doing so slows down the configuration phase and forces even commands that merely list tasks to execute unnecessary work. Instead, the plugin registers tasks; Gradle only executes a task when it enters the graph.

## 4. Plugins Register Tasks and Wire the Task Graph

Tasks provided by a plugin still participate in the task graph under the same rules as user-written tasks. The plugin determines which tasks exist and their default prerequisites; users can further customize them through supported APIs.

### 4.1. Tasks Have Names, Groups, and Descriptions

A registered task typically has a name for command-line invocation, a group for display in task listings, and a description so users understand its purpose.

```groovy
tasks.register('printBuildInfo') {
    group = 'help'
    description = 'Prints basic information about this build.'

    doLast {
        println "Project: ${project.name}"
        println "Version: ${project.version}"
    }
}
```

Once registered, it can be invoked:

```bash
./gradlew printBuildInfo
```

Plugins can create similar tasks, though they usually use dedicated task types to explicitly model inputs, outputs, and behavior.

### 4.2. Task Types and Task Configuration

A task type describes a reusable kind of work. For instance, the Java plugin provides a task type for compiling Java; a style-checking plugin can provide a task type for analyzing source code. Plugins often register multiple tasks of the same type with different configurations.

Users can configure tasks created by a plugin:

```groovy
tasks.named('test') {
    useJUnitPlatform()
}
```

Here, `test` is a task created by the Java plugin or a related plugin; the build script configures how tests are run. `tasks.named(...)` obtains a reference to an already-registered task without creating a new one.

Do not assume a task name always exists in every project. If a plugin creates a task conditionally or has not been applied yet, `tasks.named('test')` may fail to find the task. Identify which plugin is responsible for creating the task and apply it before configuring the task.

### 4.3. Plugins Attach Tasks to the Lifecycle

A plugin typically does not just create standalone tasks; it wires them into the lifecycle so users can invoke them via standard commands.

For example, the Java plugin connects compile, test, and archive tasks to lifecycle tasks. A quality plugin might attach an analysis task to `check` so `./gradlew check` runs both tests and quality checks if plugin configuration requires it.

```mermaid
flowchart TD
    A["compileJava"] --> C["classes"]
    B["processResources"] --> C
    C --> D["jar"]
    C --> E["test"]
    D --> F["assemble"]
    E --> G["check"]
    F --> H["build"]
    G --> H
    I["qualityCheck"] --> G
```

This is a conceptual graph. The actual task graph also depends on applied plugins and how they wire tasks together. When a task is attached to the lifecycle, invoking the lifecycle command pulls that task into the graph via dependency relationships.

### 4.4. Configuration Avoidance

Gradle recommends registering tasks with `tasks.register(...)` and referencing them with `tasks.named(...)`. This defers task configuration until needed, reducing overhead when a build defines many tasks but only executes a small subset.

Example:

```groovy
def reportTask = tasks.register('createReport') {
    group = 'reporting'
    description = 'Creates a project report.'
    // Declare task inputs/outputs and action.
}

tasks.register('verifyReport') {
    dependsOn(reportTask)
}
```

Keeping a `TaskProvider` when wiring tasks allows Gradle to manage deferred configuration. Avoid calling `.get()` or eagerly accessing every task prematurely when unnecessary. Well-designed plugins should support configuration avoidance so large builds still configure efficiently.

## 5. Extensions and Conventions Enable High-Level Configuration

If a plugin only created tasks, users would still have to adjust numerous properties directly on individual tasks. Extensions group related choices into a single readable configuration block.

### 5.1. Extensions Are a Plugin's Configuration API

Consider a hypothetical source-analysis plugin providing a `quality` extension:

```groovy
quality {
    toolVersion = '1.2.3'
    configFile = layout.projectDirectory.file('config/quality.yml')
    ignoreFailures = false
}
```

This syntax illustrates a hypothetical plugin; actual extension and property names must follow the documentation of the plugin being used. Users configure goals and policies in one place, and the plugin translates those values into configuration for the corresponding tasks.

### 5.2. An Extension Can Configure Multiple Tasks

Suppose the extension defines `toolVersion`, `configFile`, and `ignoreFailures`. The plugin can create one or more tasks and map extension values into those tasks. When the user changes `configFile`, the analysis or check tasks can all receive the same configuration path.

Model:

```mermaid
flowchart TD
    A["quality extension"] --> B["qualityMain task"]
    A --> C["qualityTest task"]
    A --> D["qualityReport task"]
    B --> E["Analysis results"]
    C --> E
    D --> E
```

Through extensions, users avoid repeating shared values across multiple tasks. Plugins can also set default conventions while still allowing users to override them as needed.

### 5.3. Conventions and Overrides

A plugin usually chooses defaults suited to the project type. For example:

- Default source directory is `src/main/java`.
- Default encoding follows build/plugin configuration or toolchain settings.
- The `test` task reads the `test` source set.
- Archive tasks take the version from the project.
- Reports are written to the build output directory.

Users can change defaults via extensions or task APIs. When overriding, use the official APIs supported by the plugin. Directly mutating internal properties or relying on undocumented configuration ordering can make the build fragile when upgrading plugin versions.

### 5.4. Convention Plugins for Organizational Standards

In multi-module repositories, a team can create internal plugins to share build rules. For example, a `company.java-library` plugin can apply the Java Library plugin and set the toolchain, encoding, test framework, and shared quality checks.

Modules then only need:

```groovy
plugins {
    id 'company.java-library'
}
```

Internal plugins package organizational conventions. If the Java baseline or test execution approach changes, the team updates the shared plugin instead of editing dozens of build scripts. Design plugins clearly by project type; avoid creating a monolithic plugin that forces every rule onto every module regardless of whether the module uses them.

## 6. Plugins Can Add Dependency Configurations and Repositories

Some plugins need libraries to carry out their work. For example, a code-generation plugin might need a compiler or generator runtime; a quality plugin might need an analysis engine. A plugin can create dedicated configurations to resolve these dependencies.

In Gradle, distinguish between:

- Dependencies of the plugin/build logic.
- Dependencies needed by a task to execute its work.
- Application dependencies on the compile/runtime/test classpath.

Not every library downloaded by a plugin gets included in the application artifact. A plugin can use a separate classpath to run a generator or analysis tool without causing that dependency to appear in the product's runtime.

Example of configuring application dependencies:

```groovy
dependencies {
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
}
```

These are application dependencies. The Java plugin creates configurations such as `implementation` and `testImplementation` so Gradle understands their usage scope. Without applying a plugin that defines those configurations, the build script may not recognize them.

In Maven, plugin dependencies are declared inside the plugin configuration, separate from project-level dependencies:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.2.5</version>
            <configuration>
                <useModulePath>false</useModulePath>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This example illustrates configuring the Surefire plugin; actual versions and parameters must fit the project. Application dependencies remain in their own `<dependencies>` section.

## 7. Maven Plugins: Goals, Parameters, Executions, and Lifecycle

Maven also uses plugins to extend builds, but its primary model centers on plugin goals bound to lifecycle phases.

### 7.1. Goals Are Work Provided by Plugins

A Maven plugin can provide multiple goals. For example:

- `maven-compiler-plugin:compile` compiles main source code.
- `maven-compiler-plugin:testCompile` compiles test source code.
- `maven-surefire-plugin:test` runs unit tests.
- `maven-jar-plugin:jar` builds the JAR.
- `maven-clean-plugin:clean` deletes build outputs.

A goal can be invoked directly using `plugin-prefix:goal` syntax if Maven recognizes the prefix:

```bash
./mvnw compiler:compile
```

In normal workflows, developers usually invoke lifecycle phases such as `compile`, `test`, `package`, or `verify` rather than calling individual goals. Maven runs the goals bound to preceding phases up to the requested phase.

### 7.2. Lifecycle Binding

Maven has lifecycles. For the `default` lifecycle, the packaging type such as `jar` or `war` defines which default plugin goals are bound to which phases. Therefore, when running:

```bash
./mvnw package
```

Maven executes phases before `package` and the goals bound to them, such as compile and test according to the packaging type's lifecycle bindings.

A plugin can be bound to a specific phase using `<execution>`:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-checkstyle-plugin</artifactId>
            <version>3.3.1</version>
            <executions>
                <execution>
                    <id>check-source-style</id>
                    <phase>verify</phase>
                    <goals>
                        <goal>check</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

This example binds the `check` goal to the `verify` phase. Running `mvn verify` executes this goal during the lifecycle. If you only run `mvn package`, the `verify` phase is not reached, so the goal bound there does not run.

### 7.3. Configuring Plugin Parameters

Maven plugins usually expose parameters for their goals. They can be configured in the POM:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <version>3.13.0</version>
    <configuration>
        <release>17</release>
        <encoding>UTF-8</encoding>
    </configuration>
</plugin>
```

Values inside `<configuration>` are mapped to parameters supported by the plugin. The plugin uses them when the corresponding goal executes. Misspelling a parameter name or placing it in the wrong scope may cause Maven to ignore it, report an error, or fail to produce the intended behavior depending on the plugin.

### 7.4. `pluginManagement` and `plugins`

In a Maven parent POM, `<pluginManagement>` is typically used to manage plugin versions and default configurations across modules. Listing a plugin in `pluginManagement` does not by itself cause its goals to run automatically. The plugin must be declared/applied in the project's `<build><plugins>` or bound by the default lifecycle.

Example parent POM managing the version:

```xml
<build>
    <pluginManagement>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>17</release>
                </configuration>
            </plugin>
        </plugins>
    </pluginManagement>
</build>
```

A module declares the plugin in `<build><plugins>` to use the managed configuration:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
        </plugin>
    </plugins>
</build>
```

In practice, some plugins are already bound by the default lifecycle according to the packaging type, but explicit version and configuration management still makes the build more predictable.

## 8. Comparing How Gradle and Maven Use Plugins

Both tools share the goal of extending builds, though their representations differ:

| Aspect | Gradle | Maven |
|---|---|---|
| Unit of work | Task | Goal |
| Wiring work together | Task graph and dependency/ordering relationships | Goals bound to lifecycle phases or invoked directly |
| Applying plugins | `plugins { id ... }` or appropriate apply mechanism | Declared in `<build><plugins>` or default lifecycle bindings |
| Configuration point | Extensions and task properties | POM properties and plugin `<configuration>` parameters |
| Conventions | Plugins can create source sets, tasks, and conventions | Packaging/lifecycle/plugins provide default structure and goal bindings |
| Shared config management | `pluginManagement`, version catalog, convention plugins | Parent POM and `<pluginManagement>` |
| Running high-level work | Invoke tasks like `build`, `check`, `assemble` | Invoke phases like `package`, `verify`, `install` |

Avoid translating `task` one-to-one into `phase` or `extension` into Maven property. When moving between Gradle and Maven, understand the underlying work to be performed and locate the equivalent mechanism in the other tool.

## 9. External Plugins and Managing Supply Sources

External plugins are typically distributed through repositories. Because plugins can execute code during the build, plugin source and version selection affect build reliability, stability, and security.

### 9.1. Choosing the Right Plugin

Before adding a plugin, determine:

- What problem does the plugin solve, and is it truly necessary?
- Which Gradle/Maven and JDK versions does the plugin support?
- Is the plugin actively maintained with clear documentation and APIs?
- Does the plugin create tasks or alter the lifecycle in ways that affect the existing build?
- What network access, credentials, or external tools does the plugin require?
- Can the plugin be configured centrally across modules?

Avoid adding multiple overlapping plugins that perform the same job if they could create duplicate tasks, conflicting configurations, or run quality gates twice.

### 9.2. Pinning Versions and Controlling Changes

Specify plugin versions explicitly and manage them centrally. Using dynamic or uncontrolled versions can cause builds to pick up different plugin releases at different times. When upgrading a plugin, read release notes, check compatibility requirements, and re-run critical tasks.

In Gradle, `pluginManagement` can govern repositories and versions. In Maven, `<pluginManagement>` in the parent POM can manage plugin versions. CI should use the same Wrapper and source-controlled plugin versions as local environments.

### 9.3. Plugins Can Affect the Entire Build

A plugin is not merely a standalone command. Once applied, it can alter the task graph, create configurations, add dependencies, configure compilers, or change packaging. A plugin version bump can change which tasks execute or modify artifact contents.

Therefore, when a new task appears in `build`, trace which plugin created it and how the plugin wired it into the lifecycle. Use `./gradlew tasks --all` to discover task names, then consult documentation or build scripts to understand their relationships.

## 10. Creating Internal Plugins When Conventions Repeat

If multiple modules copy the same build script snippet to configure toolchains, tests, compilers, or quality checks, that is often a sign to package those conventions into a convention plugin.

### 10.1. When Should You Create a Plugin?

Internal plugins are useful when:

- Multiple projects share the same configuration and must be updated together.
- A team wants to clearly define project types such as Java library, Spring Boot service, or integration-test module.
- Module build scripts begin duplicating substantial configuration logic.
- The organization needs a single place to enforce quality gates or packaging rules.

If a configuration snippet is used only once and is very small, creating a dedicated plugin may add more complexity than value. Only package conventions once they are stable and have a clear scope of use.

### 10.2. Plugins in `buildSrc` or Included Builds

Gradle supports multiple ways to organize shared build logic. `buildSrc` is a special build automatically recognized and compiled by Gradle to supply logic to the main build. For larger systems, an included build such as `build-logic` can organize convention plugins separately with more independent dependency and version management.

Example layout:

```text
repository/
├── settings.gradle
├── build.gradle
├── build-logic/
│   ├── settings.gradle
│   └── convention/
│       ├── build.gradle
│       └── src/main/groovy/
│           └── company.java-library.gradle
└── modules/
    ├── domain/
    │   └── build.gradle
    └── service/
        └── build.gradle
```

The main build's `settings.gradle` can declare the included build:

```groovy
pluginManagement {
    includeBuild('build-logic')
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
```

A convention plugin in `build-logic` can apply the Java Library plugin and shared settings. Modules then use the internal plugin ID:

```groovy
plugins {
    id 'company.java-library'
}
```

This is a conceptual model; actual plugin names, plugin marker declarations, and build logic must be configured appropriately for the type of Gradle plugin being authored. Included builds separate build logic from application source code and allow structured development, testing, and dependency management for build logic.

### 10.3. Designing Internal Plugins with Clear Responsibilities

A well-designed convention plugin should:

- Apply the foundational plugins required by that project type.
- Set default conventions with clear rationale.
- Expose extensions when users need deliberate customization.
- Register tasks using APIs that support configuration avoidance.
- Declare accurate inputs/outputs and dependencies.
- Avoid depending on unstable task names or internal APIs of other plugins when public APIs exist.
- Avoid applying runtime or deployment behaviors to all projects if outside the plugin's responsibility.
- Document the plugin ID, configuration options, and tasks it provides.

Do not create a plugin merely to dump lines of configuration without defining responsibility boundaries. If a plugin becomes a catch-all for unrelated rules, users cannot easily tell why a task or dependency appears in a project.

## 11. How to Discover What a Plugin Provides

When joining a project with many plugins, investigate layer by layer.

### Step 1: See Where Plugins Are Applied

Check `plugins { ... }` blocks in `settings.gradle`, root `build.gradle`, and module build scripts. For internal build logic, inspect `buildSrc` or included builds. In Maven, check `<build><plugins>`, `<pluginManagement>` in the parent POM, and configured executions.

### Step 2: List Tasks or Inspect Lifecycle Bindings

Gradle:

```bash
./gradlew tasks --all
```

Maven:

```bash
./mvnw help:effective-pom
```

`help:effective-pom` displays the POM after merging parents, profiles, and inherited configurations. It is useful for seeing the final plugins, versions, and configurations Maven receives. The Maven Help Plugin can also describe goals and parameters for a specific plugin.

### Step 3: Inspect Extensions or Parameters

Read plugin documentation to learn supported extensions, properties, task types, and parameters. In Gradle, search build scripts for plugin configuration blocks and locate where tasks are configured. In Maven, inspect `<configuration>` and `<executions>` in the effective POM.

### Step 4: Identify Where Plugins Attach Tasks/Goals

In Gradle, check whether tasks are wired to `check`, `build`, `assemble`, or other tasks via `dependsOn` or plugin configuration. In Maven, check which phases goals are bound to. This explains why a high-level command triggers work that does not appear to be called directly.

### Step 5: Check Impact When Changing Versions

When upgrading a plugin, compare generated tasks, the task graph, dependencies, output archives, and reports. If the plugin changes default conventions, older configurations may become unsuitable or require migration.

## 12. Common Errors When Using Plugins

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `Plugin with id ... was not found` | Wrong plugin ID, missing repository, non-existent version, or unresolved plugin | Check ID/version and `pluginManagement.repositories` |
| Extension like `java {}` not found | The plugin providing the extension has not been applied | Apply the appropriate plugin before configuring the extension |
| Task not found when using `tasks.named(...)` | The task has not been registered by the plugin or has a different name | Verify the plugin, task list, and task creation conditions |
| Task does not run during lifecycle invocation | The plugin did not attach the task to the lifecycle or it must be invoked separately | Check `dependsOn`/lifecycle bindings or call the specific task |
| Plugin runs twice or configurations conflict | Plugin applied redundantly or multiple plugins configure the same component | Check where plugins are applied and coordination rules |
| Build changes after upgrading a plugin | New version changed conventions, tasks, dependencies, or outputs | Read migration/release notes and inspect graph/artifacts |
| Plugin fails to resolve in CI | Repositories, proxies, network, or credentials differ from local | Compare repositories and access rights; do not print secrets to logs |
| Plugin creates tasks too early or slows configuration | Plugin performs heavy work during the configuration phase | Register tasks lazily and move work into task actions |

A common mistake is applying a plugin in the root project and assuming every subproject automatically receives it. Gradle does not automatically apply all root plugins to every subproject. You can declare the plugin in the root with `apply false` and apply it in each module that needs it, or use convention plugins to define application policies for suitable project groups.

In Maven, a similar mistake is placing a plugin in `<pluginManagement>` and expecting its goals to execute. `pluginManagement` mainly manages versions and default configuration; you must declare the plugin in `<plugins>` or rely on default lifecycle bindings for goals to run.

## 13. Principles for Extending Builds with Plugins

- Use plugins to reuse build behavior with clear responsibilities; do not turn build scripts into containers for application logic.
- Choose plugins based on project type and actual needs.
- Pin plugin versions and manage versions centrally.
- Read documentation on extensions, tasks/goals, default conventions, and lifecycle bindings before overriding defaults.
- Distinguish plugin dependencies from application dependencies.
- Use task providers and configuration avoidance in Gradle when registering or configuring tasks.
- Declare inputs/outputs and prerequisites according to data flow.
- Do not perform compilation, file downloads, or external service calls during the configuration phase if the work belongs to task execution.
- Verify a plugin's impact on the task graph and artifacts when upgrading versions.
- Extract internal convention plugins when multiple modules repeat the same stable configuration.

Plugins are the bridge between a general-purpose build engine and the concrete needs of each project type. Plugins register tasks or goals to perform work, apply conventions to eliminate repetitive configuration, and provide extensions or parameters so users can customize behavior. Understanding these three roles makes it easier to read build scripts, see why tasks appear, configure the right extension points, and organize shared build logic while keeping the task graph and module boundaries clear.
