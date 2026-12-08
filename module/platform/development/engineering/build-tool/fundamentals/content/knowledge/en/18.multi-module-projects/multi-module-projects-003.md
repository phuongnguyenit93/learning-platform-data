# Distinguishing Module Aggregation from Configuration Inheritance

In a multi-module Gradle project, modules often need to be built together, share certain conventions, and depend on one another's outputs. These needs easily lead beginners to mistakenly believe that child modules automatically inherit all configuration from the root project. In reality, bringing projects into the same build, wiring tasks to aggregate work, and sharing configuration are distinct relationships.

Gradle uses the settings file to determine which projects belong to a multi-project build. Task dependencies and project dependencies describe work or artifacts needed across projects. Shared configuration can be applied via convention plugins or multi-project configuration blocks. Meanwhile, `Configuration.extendsFrom` describes dependency inheritance relationships between configurations within the same dependency model. Understanding each mechanism clearly keeps the build well-structured and avoids implicit dependencies.

## 1. What Does a Multi-Project Build Consist Of?

A Gradle multi-project build is a build consisting of a root project and one or more subprojects. The settings file defines the build name and which projects participate.

Example structure:

```text
shop-platform/
├── settings.gradle
├── build.gradle
├── app/
│   └── build.gradle
├── catalog/
│   └── build.gradle
└── pricing/
    └── build.gradle
```

`settings.gradle`:

```groovy
rootProject.name = 'shop-platform'

include 'app', 'catalog', 'pricing'
```

The `include` declaration makes `:app`, `:catalog`, and `:pricing` members of the build. Gradle creates a project hierarchy:

```mermaid
flowchart TD
    R[Root project :shop-platform]
    R --> A[:app]
    R --> C[:catalog]
    R --> P[:pricing]
```

A project path is an identifier within the build. The root project has path `:`, while subprojects have paths such as `:app` or `:catalog`. You can view the projects using the `projects` task:

```bash
./gradlew projects
```

Calling `include` on a project only declares that the project belongs to the build. It does not automatically create dependency relationships between projects, automatically wire all tasks together, or mean that the root's build script is inherited verbatim by every subproject.

## 2. What Is Module Aggregation?

Module aggregation is organizing multiple projects into a build that can be orchestrated from a common point. The root project is typically where build-level tasks live, such as running overall checks, generating consolidated reports, or invoking build tasks across modules.

For example, suppose a team wants a `buildAll` task to build every module:

```groovy
// build.gradle in the root project
tasks.register('buildAll') {
    group = 'build'
    description = 'Builds all application modules.'
    dependsOn(':app:build', ':catalog:build', ':pricing:build')
}
```

When running:

```bash
./gradlew buildAll
```

Gradle adds the `build` tasks of the listed projects to the task graph. Each of those tasks in turn pulls in the task dependencies of its respective module, such as compiling, testing, and assembling according to the plugins applied.

An aggregate task can coordinate multiple kinds of work:

```groovy
tasks.register('verifyAllModules') {
    group = 'verification'
    description = 'Runs verification for all modules.'
    dependsOn(':app:check', ':catalog:check', ':pricing:check')
}
```

An aggregate task usually does not need to compile code or process files itself. Its role is to wire existing tasks into a common entry point. If a module does not have a `check` task because it has not applied a suitable plugin, that task path must be adjusted to match the actual structure.

### 2.1. Aggregation Does Not Mean Project Dependency

There are two different needs:

- **Aggregation:** wanting a single command to invoke multiple tasks across multiple modules.
- **Project dependency:** one module needing to consume an artifact or output produced by another module.

For example, `app` uses code from `catalog`:

```groovy
// app/build.gradle
dependencies {
    implementation project(':catalog')
    implementation project(':pricing')
}
```

This relationship tells Gradle that `app` needs components provided by `catalog` and `pricing`. Gradle selects the appropriate variants and wires the necessary producer tasks into the graph to generate the consumed artifacts.

This does not mean `app` depends on every task in `catalog`. It depends on the required components/variants. For example, to compile `app`, Gradle needs the corresponding output from `catalog`; it does not necessarily have to run every verification, documentation, or publishing task in `catalog`.

### 2.2. The Root Project Is Not Automatically an Aggregator for Everything

The root project is the top-level project in the build structure. Which aggregate tasks it has depends on the applied plugins and build logic. You can define dedicated tasks to clearly express the aggregation scope instead of relying on matching task names.

Gradle supports absolute task paths like `:catalog:test` to invoke a task precisely in one project. When running a task name without a path, Gradle uses task name matching across the project hierarchy, which can select tasks with the same name in multiple projects. However, task name matching does not replace an aggregate task with clear domain meaning. For pipelines that need a stable contract, define aggregate tasks using explicit dependencies or convention plugins.

## 3. Configuration Inheritance Does Not Arise Automatically from Project Hierarchy

A common misconception is that because `:app` and `:catalog` sit under the root project, they automatically receive `repositories`, `dependencies`, plugins, or every property from the root's `build.gradle`.

Gradle does not apply parent-POM-style build script inheritance merely because a project is a subproject. Each project has its own build script and plugins. Root configuration only affects subprojects if build logic actively applies or configures it.

For example:

```groovy
// Root build.gradle
plugins {
    id 'base'
}

repositories {
    mavenCentral()
}
```

The `repositories` block above only configures the root project's repository handler. It does not automatically declare repositories for each subproject. Similarly, the `base` plugin applied at the root does not automatically apply the Java Plugin to `:app`, `:catalog`, or `:pricing`.

If you want to share configuration, you must choose an appropriate mechanism and make its scope explicit.

## 4. Sharing Configuration with `allprojects` and `subprojects`

Gradle provides convenience blocks in the root build script:

- `allprojects { ... }` configures the root project and all subprojects.
- `subprojects { ... }` configures all subprojects, excluding the root project.

For example:

```groovy
allprojects {
    group = 'com.example.shop'
    version = '1.0.0'
}

subprojects {
    repositories {
        mavenCentral()
    }
}
```

Here, every project receives the same `group` and `version`; every subproject is configured with the Maven Central repository. This is configuration applied by the root build script onto other projects, not subprojects inheriting the root's build script through an automatic parent-child relationship.

### 4.1. Applying Configuration Conditionally by Plugin

Not every subproject is a Java project. You can configure projects only after they apply the Java Plugin:

```groovy
subprojects {
    plugins.withId('java') {
        tasks.withType(JavaCompile).configureEach {
            options.encoding = 'UTF-8'
        }
    }
}
```

`plugins.withId` registers configuration once the corresponding plugin has been applied. This avoids assuming every subproject has a `JavaCompile` task or the Java extension.

### 4.2. Limitations of Cross-Project Configuration

`allprojects` and `subprojects` can be useful for small builds or simple settings. As projects grow, they easily introduce several issues:

- The root build script knows too many details about each subproject.
- Configuration becomes scattered between the root and modules, making it hard to tell where a value is set.
- A module accidentally receives configuration inappropriate for its role.
- The order in which plugins and configuration are applied can make logic hard to read.
- Cross-project configuration can hinder the configuration cache and maintainability.

Therefore, for long-lived shared conventions, convention plugins are usually a clearer choice.

## 5. Convention Plugins for Shared Configuration

A convention plugin packages an organization's or repository's build conventions into a reusable plugin. A module simply applies the plugin to receive standardized configuration.

A common structure:

```text
shop-platform/
├── settings.gradle
├── build.gradle
├── build-logic/
│   ├── settings.gradle
│   └── build.gradle
├── app/
│   └── build.gradle
├── catalog/
│   └── build.gradle
└── pricing/
    └── build.gradle
```

Root settings can bring `build-logic` into the build as an included build:

```groovy
// settings.gradle
pluginManagement {
    includeBuild('build-logic')
}

rootProject.name = 'shop-platform'
include 'app', 'catalog', 'pricing'
```

In `build-logic/build.gradle`:

```groovy
plugins {
    id 'groovy-gradle-plugin'
}
```

A convention plugin can be placed in `build-logic/src/main/groovy`, for example `shop.java-conventions.gradle`:

```groovy
plugins {
    id 'java-library'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.encoding = 'UTF-8'
    options.release = 17
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.0'
}
```

Modules that want these conventions simply apply:

```groovy
plugins {
    id 'shop.java-conventions'
}
```

Thus, the Java toolchain, encoding, release target, and test setup are encapsulated in one place. When upgrading the Java version or changing test rules, the team updates the convention plugin instead of editing every module.

### 5.1. Splitting Conventions by Module Role

Do not force every module to use the same convention if they play different roles. You can define:

- `shop.java-library-conventions` for libraries using `java-library`.
- `shop.application-conventions` for applications with a main class and the application plugin.
- `shop.integration-test-conventions` for integration test source sets/tasks.
- `shop.publishing-conventions` for modules that need to publish artifacts.

The `catalog` module can apply the library convention; the `app` module applies the application convention; a module containing only configuration or documentation does not need to apply a Java convention.

## 6. Distinguishing Three Types of Relationships Between Modules

In Gradle, a multi-module build can contain several relationships simultaneously. Name them accurately to avoid overly broad configuration.

| Relationship | Common Mechanism | Purpose |
|---|---|---|
| Member of the same build | `include` in settings | Declares that a project belongs to the multi-project build. |
| Module consuming another module | `implementation project(':catalog')`, `api project(':shared')` | Uses artifacts/variants of another project and wires required producer tasks. |
| Coordinating multiple modules | Root aggregate task with `dependsOn` | Runs a set of tasks across multiple projects from one entry point. |
| Sharing build conventions | Convention plugins, or `subprojects`/`allprojects` | Applies consistent build configuration across a group of modules. |
| Dependency inheritance between configurations | `extendsFrom` | One configuration inherits dependencies declared in another configuration. |

These relationships can work together, but they do not replace one another. For instance, `include 'catalog'` does not automatically give `app` a dependency on `catalog`; `implementation project(':catalog')` does not turn `app` into an aggregator for every task in `catalog`; a convention plugin does not automatically add project dependencies unless the plugin declares them.

## 7. What Is a Configuration in Gradle?

A configuration is a set of dependencies and properties used for a specific resolution purpose. For example, the Java Plugin creates configurations such as `implementation`, `compileClasspath`, `runtimeClasspath`, `testImplementation`, and `testRuntimeOnly`.

Configurations can have dependency inheritance relationships via `extendsFrom`. When configuration A extends configuration B, dependencies declared in B are also considered in A according to configuration rules. This is dependency inheritance between configurations, not project or build script inheritance.

Example creating configurations for integration tests:

```groovy
sourceSets {
    integrationTest {
        java.srcDir file('src/integrationTest/java')
        resources.srcDir file('src/integrationTest/resources')
    }
}

configurations {
    integrationTestImplementation.extendsFrom testImplementation
    integrationTestRuntimeOnly.extendsFrom testRuntimeOnly
}
```

The `integrationTest` source set creates the corresponding configurations. `integrationTestImplementation` receives dependencies declared in `testImplementation`; `integrationTestRuntimeOnly` receives dependencies from `testRuntimeOnly`. This lets integration tests reuse JUnit or test libraries without redeclaring each dependency.

### 7.1. `extendsFrom` Does Not Copy All Task Configuration

`extendsFrom` affects configuration dependencies. It does not automatically copy:

- Applied plugins.
- Tasks and task actions.
- Java toolchains or compiler options.
- A project's repository handler.
- Task dependencies or project hierarchy.
- Arbitrary properties in a build script.

If you want integration tests to use the same encoding or compiler options as main/test, configure the corresponding tasks or convention plugin. If you want other modules to share dependency policy, use a platform, version catalog, convention plugin, or suitable dependency management mechanism.

### 7.2. The `extendsFrom` Relationship Is Directional

When `integrationTestImplementation.extendsFrom(testImplementation)`, dependencies of `testImplementation` are inherited into `integrationTestImplementation`. That does not mean dependencies present only in `integrationTestImplementation` flow backward into `testImplementation`.

```mermaid
flowchart TD
    A[testImplementation] -->|inherited dependencies| B[integrationTestImplementation]
    C[testRuntimeOnly] -->|inherited dependencies| D[integrationTestRuntimeOnly]
```

This is a one-way relationship from a parent configuration to a configuration that extends it. If multiple dependency groups need to be shared, design explicit relationships rather than chaining every configuration together.

## 8. Distinguishing `extendsFrom` from Project Dependencies and Task Dependencies

The following three mechanisms are often confused because all involve the word "dependency":

| Mechanism | Example | What does it connect? |
|---|---|---|
| Configuration inheritance | `integrationTestImplementation.extendsFrom(testImplementation)` | Dependency sets between configurations. |
| Project dependency | `implementation project(':catalog')` | A consumer project with components/variants of a producer project. |
| Task dependency | `dependsOn(':catalog:check')` | The task graph: one task requires another task to finish first. |

For example, `app` may need the `catalog` library to compile:

```groovy
dependencies {
    implementation project(':catalog')
}
```

If the root needs to run checks for all modules:

```groovy
tasks.register('checkAll') {
    dependsOn(':app:check', ':catalog:check', ':pricing:check')
}
```

If integration tests need to inherit test dependencies:

```groovy
configurations {
    integrationTestImplementation.extendsFrom testImplementation
}
```

These three declarations solve three different needs. Using `extendsFrom` to try to connect projects is the wrong layer; using `dependsOn` to share dependencies is also the wrong tool; using a project dependency just to force every task in a producer module to run is overly broad.

## 9. Comprehensive Example: Application, Libraries, and Shared Configuration

Suppose a system has:

- `:app`: runnable application.
- `:catalog`: product catalog library.
- `:pricing`: pricing library.

Settings:

```groovy
rootProject.name = 'shop-platform'
include 'app', 'catalog', 'pricing'
```

In `catalog/build.gradle` and `pricing/build.gradle`, apply the library convention plugin:

```groovy
plugins {
    id 'shop.java-conventions'
}
```

In `app/build.gradle`:

```groovy
plugins {
    id 'shop.application-conventions'
}

dependencies {
    implementation project(':catalog')
    implementation project(':pricing')
}
```

In the root `build.gradle`, define the aggregate task:

```groovy
tasks.register('verifyPlatform') {
    group = 'verification'
    description = 'Verifies all platform modules.'
    dependsOn(':app:check', ':catalog:check', ':pricing:check')
}
```

The relationships can be visualized as:

```mermaid
flowchart TD
    R[Root project]
    R --> V[verifyPlatform]
    V --> AC[:app:check]
    V --> CC[:catalog:check]
    V --> PC[:pricing:check]
    A[:app] -->|project dependency| C[:catalog]
    A -->|project dependency| P[:pricing]
    K[shop.java-conventions] -. applies shared build rules .-> C
    K -. applies shared build rules .-> P
```

When running `verifyPlatform`, the `check` tasks of the three modules are orchestrated. When compiling `app`, project dependencies cause Gradle to build the necessary components of `catalog` and `pricing`. The convention plugin applies Java conventions to the respective modules. None of these three mechanisms replaces the other two.

## 10. Comparison with Maven Aggregator and Parent POMs

If you are familiar with Maven, you can use two Maven concepts to understand this distinction:

- An **Aggregator POM** lists modules in the `<modules>` element so the Maven reactor builds them together.
- A **Parent POM** provides configuration, dependency management, plugin management, or properties for child POMs to inherit when declaring `<parent>`.

A single POM can be both an aggregator and a parent, but the two roles are distinct. Listing a module in `<modules>` is not itself a configuration inheritance mechanism; the `<parent>` element expresses the POM parent-child relationship.

In Gradle, `include` in settings is close to declaring which projects participate in the build/reactor. It does not create a build script inheritance mechanism akin to a parent POM. To share conventions, Gradle typically uses convention plugins, settings plugins, version catalogs, or controlled cross-project configuration.

| Need | Maven | Gradle |
|---|---|---|
| Include modules in the same build | `<modules>` in aggregator POM | `include` in settings. |
| Share configuration from parent | `<parent>` and inherited POM configuration | Convention plugins or deliberately applied configuration. |
| Centralize dependency version management | `dependencyManagement`/BOM | Platform/BOM, dependency constraints, version catalog. |
| Coordinate tasks/modules | Maven reactor and lifecycle | Task graph, project dependencies, and aggregate tasks. |

This analogy is only meant to orient your mental model. The execution mechanics and configuration models of Maven and Gradle are not identical.

## 11. Common Design Mistakes

### 11.1. Assuming Root Repositories Apply Automatically to Subprojects

The result is that subprojects fail to resolve libraries even though the root build script has `mavenCentral()`. The fix is to configure repositories in each project, or centrally in `dependencyResolutionManagement` in settings according to project policy.

### 11.2. Assuming Plugins at the Root Apply Automatically to All Modules

If you only declare `plugins { id 'java' }` in the root build script, subprojects do not automatically get the Java Plugin. Apply plugins in each module or use appropriate convention plugins.

### 11.3. Using `allprojects` to Force Every Module to Receive Every Dependency

This bloats module classpaths, increases version conflict risk, and blurs module boundaries. Declare dependencies in the modules that actually need them; use a platform or version catalog to align versions, not cross-project configuration to push every library everywhere.

### 11.4. Using `dependsOn` Instead of a Project Dependency

`dependsOn(':catalog:build')` may cause `catalog` to build before `app`, but it does not describe the artifact/variant that `app` consumes. If `app` needs the `catalog` library, declare `implementation project(':catalog')`. If you need to run `catalog`'s checks, use a separate task dependency.

### 11.5. Using `extendsFrom` to Wire Dependencies Between Projects

`extendsFrom` only connects dependencies between configurations within a project's configuration model. It does not replace `implementation project(':catalog')` and does not make one module inherit another module's build script.

### 11.6. Defining Overly Broad Aggregate Tasks

An aggregate task can accidentally invoke `publish`, `deploy`, or side-effecting tasks when the team only wanted compile/test. Name and describe tasks by their intent—for example, `verifyAll` for checks and `publishAll` for releases. Wire only the necessary tasks.

## 12. How to Inspect Structure and Relationships in a Build

Several commands help observe a multi-project build:

```bash
./gradlew projects
./gradlew tasks --all
./gradlew :app:tasks --all
./gradlew :app:dependencies --configuration runtimeClasspath
./gradlew verifyPlatform --dry-run
```

Meaning:

- `projects` displays the project hierarchy and project paths.
- `tasks --all` shows which tasks are registered in the build.
- `:app:tasks --all` focuses on tasks in the `app` project.
- `:app:dependencies` shows the dependency graph of a configuration in `app`.
- `--dry-run` displays the planned task graph for an aggregate task without executing actions.

When an aggregate task does not run an expected module, check the declared dependency paths. When a module does not receive shared configuration, check which plugins are applied, whether convention plugins resolve, and whether `subprojects`/`allprojects` configuration has the right scope. When test dependencies do not appear in integration tests, check the `extendsFrom` relationship on the right configurations.

## 13. Principles for Organizing a Multi-Project Build

- Use `include` to declare member projects in settings.
- Use project dependencies when a module genuinely consumes a component of another module.
- Use task dependencies or aggregate tasks to orchestrate work across multiple modules.
- Use convention plugins to share build conventions and keep configuration aligned with module roles.
- Use `allprojects`/`subprojects` only for simple, clearly scoped cross-project configuration.
- Use `Configuration.extendsFrom` to share dependencies between configurations, such as test and integration test.
- Use platforms/BOMs or version catalogs for centralized version management; do not confuse them with project aggregation.
- Do not assume the root build script is automatically inherited by subprojects.
- Keep aggregate tasks focused on clear goals, avoiding unintended publish/deploy triggers.
- Use full task paths when precise control over project and task is needed.

Module aggregation determines which projects are coordinated within the same build and which tasks are invoked from a common entry point. Configuration inheritance is how conventions or dependencies are shared through a specific mechanism. In Gradle, project hierarchy, project dependencies, task dependencies, convention plugins, and `Configuration.extendsFrom` are distinct tools. When you pick the right tool for each relationship, a multi-project build stays clear, extensible, and less reliant on implicit configuration.
