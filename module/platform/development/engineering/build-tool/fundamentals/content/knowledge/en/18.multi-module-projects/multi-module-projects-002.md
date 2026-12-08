# Root Project, Subprojects, and the Internal Dependency Graph

Gradle allows you to organize a system into multiple projects within a single build. This organization is called a **multi-project build**. Each project can manage its own portion of source code, dependencies, tasks, and artifacts; projects connect to one another via **project dependencies**.

In that structure, the **root project** is the top-level project of the build, while **subprojects** are the projects declared in the settings file. The root project typically manages shared configuration and aggregate tasks. A subproject typically contains a library or a part of an application that can be compiled, tested, and packaged independently.

To understand a multi-module build, you need to grasp three structural layers: settings define which projects belong to the build; each project has its own build script and configuration; project dependencies describe which project requires the outputs of which other project. From those relationships, Gradle resolves dependencies and automatically schedules the tasks that need to run in the right order.

## 1. What Is a Multi-Project Build?

A Gradle build can contain a single project or multiple projects. For small applications, a single project may suffice. As the system grows, a team might split the code into parts such as:

- **domain**: business models and core rules.
- **data**: database or storage access.
- **service**: orchestration of business features.
- **app**: entry point and wiring of components.
- **web**: HTTP interface or REST API.

Each part can become a Gradle subproject. These projects belong to the same build, share the Gradle Wrapper, and are declared in a single settings file.

Example structure:

~~~text
shop-platform/
├── gradlew
├── gradlew.bat
├── settings.gradle.kts
├── build.gradle.kts
├── domain/
│   ├── build.gradle.kts
│   └── src/
├── data/
│   ├── build.gradle.kts
│   └── src/
├── service/
│   ├── build.gradle.kts
│   └── src/
└── app/
    ├── build.gradle.kts
    └── src/
~~~

In this example:

- The **shop-platform/** directory is the root directory of the build.
- The top-level project is called the **root project**.
- The **domain**, **data**, **service**, and **app** projects are subprojects.
- Each subproject can have its own build script.
- Projects can declare dependencies on other projects in the same build.

A multi-project build helps a team separate responsibilities, limit change scope, manage internal dependencies, and run only the necessary tasks.

## 2. Role of the Root Project

The root project is the project whose project path is **:**. It typically corresponds to the directory containing the build's settings file.

Responsibilities commonly placed at the root:

- Naming the build and declaring project structure in settings.
- Declaring plugin versions or shared configuration.
- Managing repositories according to build policy.
- Configuring shared conventions for subprojects.
- Providing aggregate tasks or build documentation.
- Organizing convention plugins and version catalogs.

The root project is not required to contain application source code. In many projects, the root primarily serves as the coordinator for subprojects.

Example settings file:

~~~kotlin
rootProject.name = "shop-platform"

include(":domain")
include(":data")
include(":service")
include(":app")
~~~

After Gradle reads settings, it knows the build has a root project named **shop-platform** and four subprojects with their corresponding project paths.

The root build script can declare foundational plugins or shared configuration:

~~~kotlin
plugins {
    base
}
~~~

The **base** plugin provides several lifecycle tasks such as `assemble`, `check`, and `build` for the current project. Whether a root task aggregates tasks in subprojects depends on how the build's task dependencies are configured. Do not assume that merely because a project is the root, every subproject task is automatically invoked by every command.

## 3. settings.gradle.kts Defines the Build Structure

The **settings.gradle.kts** or **settings.gradle** file is where Gradle determines which projects belong to the build.

With Kotlin DSL:

~~~kotlin
rootProject.name = "shop-platform"

include(":domain", ":data", ":service", ":app")
~~~

With Groovy DSL:

~~~groovy
rootProject.name = 'shop-platform'

include 'domain', 'data', 'service', 'app'
~~~

Each `include` statement declares a project path. Gradle uses the project path to determine the project's default location in the directory tree.

For example:

| Project path | Default directory |
|---|---|
| **:** | Root directory |
| **:domain** | **domain/** |
| **:app** | **app/** |
| **:services:api** | **services/api/** |
| **:services:worker** | **services/worker/** |

A project path always starts with a colon. Subsequent colons separate levels in the project tree.

### Nested Projects

A build can organize subprojects into groups:

~~~kotlin
rootProject.name = "shop-platform"

include(":services:api")
include(":services:worker")
include(":libraries:domain")
include(":libraries:security")
~~~

Default directory structure:

~~~text
shop-platform/
├── settings.gradle.kts
├── services/
│   ├── api/
│   └── worker/
└── libraries/
    ├── domain/
    └── security/
~~~

The project path of the API is **:services:api**, and the project path of domain is **:libraries:domain**. Directory names and project paths correspond by default, though this can be customized if the repository layout requires something different.

## 4. Customizing a Subproject's Directory

Sometimes existing source directories do not match the default structure derived from project paths. You can map a project path to a different directory in the settings file.

For example:

~~~kotlin
rootProject.name = "shop-platform"

include(":domain")
project(":domain").projectDir = file("modules/business-domain")

include(":app")
project(":app").projectDir = file("applications/storefront")
~~~

Then:

- Project **:domain** uses the **modules/business-domain/** directory.
- Project **:app** uses the **applications/storefront/** directory.

A project's default build script is still typically named **build.gradle.kts** or **build.gradle** inside the project directory. You can rename the build file via the **buildFileName** property if there is a clear reason, but keeping the default convention helps readers locate configuration easily.

Do not customize project directories just to build a more complex directory tree. Use mapping when the repository already has an existing layout to preserve or when the team wants to cleanly separate applications and libraries.

## 5. Each Subproject Has Its Own Build Script and Configuration

After being declared in settings, each subproject can have its own build script.

Example `domain` project:

~~~kotlin
plugins {
    id("java-library")
}

group = "com.example.shop"
version = "1.0.0"
~~~

`data` project:

~~~kotlin
plugins {
    id("java-library")
}

dependencies {
    implementation(project(":domain"))
}
~~~

`service` project:

~~~kotlin
plugins {
    id("java-library")
}

dependencies {
    implementation(project(":domain"))
    implementation(project(":data"))
}
~~~

`app` project:

~~~kotlin
plugins {
    application
}

dependencies {
    implementation(project(":service"))
}

application {
    mainClass.set("com.example.shop.app.Main")
}
~~~

Each project can have its own plugins, source sets, dependencies, and tasks. For instance, the `domain` project can be a Java library; the `app` project can use the Application plugin to create a runnable distribution.

An internal project dependency is declared using **project(path)**. In Kotlin DSL, a common example is:

~~~kotlin
implementation(project(":domain"))
~~~

This states that the current project needs the output of the `domain` project on the classpath corresponding to the `implementation` configuration.

## 6. What Is the Internal Dependency Graph?

When a subproject declares a dependency on another project, Gradle forms a **project dependency graph**. Each node is a project; each edge indicates that a project needs the output of another project.

Suppose:

~~~text
app
└── service
    ├── domain
    └── data
        └── domain
~~~

This can be interpreted as:

- `app` needs `service`.
- `service` needs `domain` and `data`.
- `data` also needs `domain`.
- `domain` is a foundational project and does not depend back on `service` or `app`.

A corresponding directed graph:

~~~text
app  -> service
service -> domain
service -> data
data -> domain
~~~

An arrow here means the project on the left declares a dependency on the project on the right. When building `app`, Gradle needs the output of `service`; to produce `service`, Gradle in turn needs `domain` and `data`; to produce `data`, Gradle also needs `domain`.

The internal dependency graph helps answer:

- Which project needs which project?
- Which projects can be affected by a change in a foundational project?
- Why does a build command on `app` pull in tasks from `domain` or `data`?
- Is there a circular dependency preventing projects from being built in a valid order?

## 7. Declaring Project Dependencies Using Project Paths

A project dependency uses a project path to specify the target project.

For example:

~~~kotlin
dependencies {
    implementation(project(":domain"))
}
~~~

If the target project is nested:

~~~kotlin
dependencies {
    implementation(project(":libraries:security"))
}
~~~

The project path must match a project declared in settings. If there is a typo or the project has not been included, Gradle may report that the project cannot be found.

Project dependencies differ from external module dependencies:

~~~kotlin
dependencies {
    // Project dependency within the same build.
    implementation(project(":domain"))

    // External dependency fetched from a repository.
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
~~~

A project dependency points to a project in the same multi-project build. An external dependency is identified by group, module, and version, and is resolved from a repository.

## 8. How Does Gradle Connect Dependencies to Tasks?

When one project depends on the output of another project, Gradle does not merely add a JAR path to the classpath. It also wires up the necessary task dependencies so that the output exists before the consumer uses it.

For example:

~~~text
:app:compileJava
        |
        | needs output of project :service
        v
:service:jar or matching output variant
        |
        | needs output of project :domain
        v
:domain:jar or matching output variant
~~~

The exact task selected depends on the plugins, variants, and configurations being resolved. With the Java plugin, Gradle typically uses the compile or runtime variants of the producer project, then wires the tasks that produce the corresponding outputs into the task graph.

The key takeaway is that a project dependency tells Gradle which outputs need to be produced and sets up task relationships automatically. Typically, you do not need to manually write `dependsOn` for every project dependency compilation step.

Example `app` project:

~~~kotlin
dependencies {
    implementation(project(":service"))
}
~~~

When running the appropriate compilation or packaging task for `app`, Gradle can include the required tasks of `service` and `service`'s dependencies in the task graph.

## 9. Distinguishing the Project Dependency Graph from the Task Graph

The two graphs are related but describe two different levels.

The **project dependency graph** describes relationships between projects or components. For example, `app` needs `service`, and `service` needs `domain`.

The **task graph** describes the concrete tasks selected during a single Gradle invocation. For example, `compileJava`, `processResources`, `jar`, and `test`.

| Graph | Nodes | Question answered |
|---|---|---|
| Project dependency graph | Projects or components | Which project uses which project? |
| Task graph | Gradle tasks | Which tasks must run and in what order? |

For example, `app` depends on `service`. That relationship can cause `service`'s compile tasks to finish before `app`'s compile task. However, the project dependency graph is not a list of tasks; a project has many tasks, and only a subset is selected for a specific command.

A task can also depend on another task within the same project without creating a new project dependency. For instance, the `test` task depends on the `compileTestJava` task within the same project.

When diagnosing a build, identify which level you are asking about:

- If you want to know why `app` needs `domain`, inspect project dependencies.
- If you want to know why `compileJava` runs before `test`, inspect task dependencies.
- If you want to know which tasks are selected when invoking `build`, inspect the task graph for that command.

## 10. Project Dependencies and Variants

Gradle does not treat a target project merely as a directory containing a JAR. When using variant-aware plugins, Gradle selects the output matching the consumer's configuration.

For example, a Java project has different needs:

- The compile classpath needs the API and classes required during compilation.
- The runtime classpath needs dependencies and outputs for execution.
- The test classpath additionally needs outputs and dependencies of the test source set.

The Gradle Java plugin provides matching variants for these purposes. When `app` declares:

~~~kotlin
dependencies {
    implementation(project(":domain"))
}
~~~

Gradle resolves the project dependency using attributes and variants matching the active configuration. As a result, compile tasks can receive the compile variant, while runtime tasks receive the runtime variant.

If the producer project uses the Java Library plugin, it can declare `api` and `implementation` dependencies to control which dependencies are exposed to consumers.

## 11. api and implementation Between Projects

With the **java-library** plugin, two key configurations are **api** and **implementation**.

- **api** is used for dependencies that are part of the library's public API and need to appear on the consumer's compile classpath.
- **implementation** is used for internal dependencies of the library; consumers still receive the required dependencies at runtime but do not need them on their compile classpath just because the library uses them internally.

For example, the `domain` project exposes a public type from another module:

~~~kotlin
plugins {
    id("java-library")
}

dependencies {
    api(project(":shared-model"))
}
~~~

If `domain`'s public API contains a type from `shared-model`, consumers need to read that type during compilation. In that case, `api` may be appropriate.

If `domain` only uses an internal library in its implementation:

~~~kotlin
dependencies {
    implementation("org.apache.commons:commons-lang3:3.14.0")
}
~~~

Consumers of `domain` do not need `commons-lang3` on their compile classpath just because `domain` uses it internally.

For `app`, direct dependencies are normally declared according to how `app` uses them:

~~~kotlin
dependencies {
    implementation(project(":service"))
}
~~~

Do not use `api` everywhere. Exposing too wide an API surface increases coupling and can cause internal changes in one project to ripple out to many consumers.

## 12. The Dependency Graph Should Have a Clear Direction and Avoid Cycles

A healthy dependency graph typically flows from application layers toward foundational layers:

~~~text
app
 |
 v
service
 |       \
 v        v
domain   data
           |
           v
         domain
~~~

A foundational project should not depend back on an application project. For example, if `domain` needs `service` while `service` also needs `domain`, the graph contains a cycle:

~~~text
domain -> service
   ^         |
   |         v
   +---------+
~~~

Project dependency cycles typically lead to task dependency cycles or hard-to-resolve module models. Gradle needs to determine which output must be produced first, yet the projects wait on one another.

Common solutions include:

- Moving shared abstractions or interfaces into a smaller project.
- Separating the API from the implementation.
- Inverting dependency direction using interfaces or dependency injection.
- Merging two tightly coupled parts into a single project if the split boundary does not make sense.
- Placing foundational projects at lower layers and orchestration projects at higher layers.

Example after extracting an interface:

~~~text
app -> service -> domain-api
data -> domain-api
~~~

`service` depends on the abstraction; `data` implements the abstraction. `domain-api` does not depend back on `service` or `data`.

## 13. Root Project, allprojects, and subprojects

Gradle provides configuration blocks to apply settings across multiple projects.

### allprojects

The **allprojects** block applies to the root project and all subprojects in the build:

~~~kotlin
allprojects {
    group = "com.example.shop"
    version = "1.0.0"
}
~~~

This example sets `group` and `version` for all projects in the build.

### subprojects

The **subprojects** block applies only to subprojects:

~~~kotlin
subprojects {
    tasks.withType<Test>().configureEach {
        useJUnitPlatform()
    }
}
~~~

This example configures JUnit Platform for `Test` tasks in subprojects. The root project does not receive that configuration from the `subprojects` block.

### Use Shared Configuration Deliberately

Repositories can be configured at the root or via settings under a centralized repository policy. However, do not cram every configuration for every project into one giant block. As the project evolves, subprojects may need different plugins, test frameworks, or dependencies.

Shared configuration should have a clear scope:

- Group, version, or shared conventions can be managed centrally.
- Repositories can be controlled from settings.
- Plugins and build conventions should be packaged as convention plugins.
- Specific dependencies should still be declared in the projects that actually use them.

## 14. Convention Plugins for Repeated Configuration

If many subprojects share the same Java version, compiler options, test framework, and packaging rules, you can create a convention plugin to avoid duplication.

For example, an internal convention plugin can apply the Java Library plugin and configure the toolchain:

~~~kotlin
plugins {
    id("java-library")
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
~~~

Library subprojects can apply the plugin by its convention name registered in build logic:

~~~kotlin
plugins {
    id("shop.java-library-conventions")
}
~~~

Convention plugins are typically placed in build logic such as `buildSrc` or a dedicated included build for plugins. For large projects, an included build for build logic helps separate plugin development from individual project configuration.

Benefits:

- Shared rules are defined once.
- Projects apply them as needed.
- Subproject build scripts stay short and focused on their own dependencies.
- Changes to compiler/test conventions can be reviewed in a single place.

Do not turn a convention plugin into a dumping ground for every project-specific decision. A plugin should capture stable conventions, while genuine differences should be configured explicitly in the consuming project.

## 15. Version Catalogs and Shared Dependencies

A multi-project build can use a version catalog to manage dependency coordinates and versions centrally.

File **gradle/libs.versions.toml**:

~~~toml
[versions]
junit = "5.10.2"
commonsLang = "3.14.0"

[libraries]
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
commons-lang3 = { module = "org.apache.commons:commons-lang3", version.ref = "commonsLang" }
~~~

In a subproject:

~~~kotlin
dependencies {
    implementation(libs.commons.lang3)
    testImplementation(libs.junit.jupiter)
}
~~~

A version catalog lets projects share aliases and version requests. It does not automatically add dependencies to every subproject. Each project that needs a library declares the corresponding alias in its own `dependencies` block.

Also distinguish version catalogs from dependency locking. A catalog centralizes version declarations; locking records the exact versions resolved for a configuration.

## 16. Running Tasks in a Multi-Project Build

You can run a task in a specific project using its full project path.

For example:

~~~bash
./gradlew :app:build
~~~

Run tests for the `domain` project:

~~~bash
./gradlew :domain:test
~~~

Run a task in a nested project:

~~~bash
./gradlew :services:api:test
~~~

If you invoke a task by name without a project path, Gradle's task name selector can match tasks of the same name across multiple projects in the build. For example:

~~~bash
./gradlew test
~~~

This command typically runs the `test` task in every project that has a task with that name. When you need precise scope control, use a project path such as **:app:test**.

Some useful commands:

| Command | Purpose |
|---|---|
| **./gradlew projects** | List projects in the build |
| **./gradlew tasks** | List tasks of the current project |
| **./gradlew :app:tasks --all** | List tasks of the `app` project |
| **./gradlew :app:build** | Build `app` and its required dependencies |
| **./gradlew :domain:test** | Run tests of the `domain` project |
| **./gradlew :app:dependencies --configuration runtimeClasspath** | View the runtime dependency graph of `app` |
| **./gradlew :app:dependencyInsight --dependency domain --configuration compileClasspath** | Trace the `domain` dependency on the compile classpath |

When a task is invoked on one project, Gradle can pull tasks of project dependencies into the graph to produce required outputs. Therefore, a single command's log can display tasks belonging to multiple project paths.

## 17. Reading the Project Dependency Graph

To see which projects a project needs, you can use the `dependencies` task with the appropriate configuration:

~~~bash
./gradlew :app:dependencies --configuration runtimeClasspath
~~~

The output shows the resolved external modules and project dependencies on the runtime classpath.

Illustrative example:

~~~text
runtimeClasspath
+--- project :service
|    +--- project :domain
|    \--- project :data
|         \--- project :domain
\--- org.apache.commons:commons-lang3:3.14.0
~~~

Reading the output:

- `app` uses project `service`.
- `service` needs `domain` and `data`.
- `data` also needs `domain`.
- `app` also uses `commons-lang3` from a repository.

If you want to focus on a single dependency:

~~~bash
./gradlew :app:dependencyInsight --dependency domain --configuration runtimeClasspath
~~~

This command helps trace what brings the dependency into the graph and which version is selected if it is an external module. For a project dependency, the output shows the project path and related dependency chain.

Distinguish the dependency report output from the task execution plan. The `dependencies` report shows components in a configuration; a dry run shows the tasks selected when executing a command.

## 18. How Does a Multi-Project Build Differ from a Composite Build?

Both models allow coordinating multiple parts of source code, but their structures differ.

A **multi-project build** has a single settings file managing a root project and subprojects:

~~~kotlin
include(":app", ":domain")
~~~

Projects live in the same build and can reference each other using project dependencies:

~~~kotlin
dependencies {
    implementation(project(":domain"))
}
~~~

A **composite build** combines multiple independent builds using included builds:

~~~kotlin
includeBuild("../shared-library")
~~~

An included build has its own settings and configuration. It does not become an ordinary subproject of the root build. Composite builds are commonly useful when developing multiple independent repositories or builds simultaneously—for example, substituting an external module dependency with a local source build.

| Criterion | Multi-project build | Composite build |
|---|---|---|
| Settings file | One main settings file for projects in the build | Each included build has its own configuration |
| Project relationship | Root project and subprojects | Multiple independent builds combined |
| Dependencies | Project dependencies between subprojects | Can substitute external modules with projects from included builds |
| Configuration | Shares build context and shared configuration | Each build retains its own configuration and lifecycle |
| Use case | Splitting one product into modules within the same repository/build | Coordinating multiple independent builds or repositories |

Do not use `includeBuild` just to create a new subproject within the same build. If a module belongs to the same product and needs to be managed as part of the build, `include` is usually more appropriate.

## 19. Process for Designing a Multi-Project Build

When splitting a large project into multiple subprojects, you can follow these steps:

1. Identify parts with independent responsibilities, such as `domain`, `data`, `service`, and `app`.
2. Determine the desired dependency direction: application projects depend on service projects; foundational projects do not depend back on applications.
3. Create directories and separate build scripts for each project.
4. Declare the projects in the settings file using `include`.
5. Choose clear and stable project path names.
6. Declare project dependencies in consumer build scripts using project paths.
7. Use `api` or `implementation` appropriately for the library's public API.
8. Extract repeated configuration into convention plugins when warranted.
9. Inspect the graph using `projects` and `dependencies`.
10. Run tasks by project path to verify builds, tests, and dependency outputs.
11. Check for dependency cycles and extract abstractions if projects depend on each other circularly.
12. Maintain consistent version catalogs, locking, and repository policies across the build.

Splitting projects should reflect responsibility boundaries and directions of change in the codebase. Do not create a separate subproject for every package if those parts always change together and have no clear dependency boundary.

## 20. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Project not found | Not included in settings or wrong project path | Check settings and path name |
| Subproject build script not read | Wrong project directory or build file mapping | Check `projectDir` and location of `build.gradle(.kts)` |
| Class from another project not found | Missing project dependency or wrong configuration chosen | Add the appropriate project dependency |
| Build runs tasks from unexpected projects | Invoked task by unqualified name or dependency pulled in extra projects | Use full task path and inspect task graph |
| Project dependency cycle | Two or more projects depend on each other | Extract API/abstraction and re-orient dependencies |
| Consumer has to declare extra library dependencies | Producer used `implementation` while types appear in its public API | Consider `api` with the `java-library` plugin |
| Root task does not run all subproject tasks as expected | Aggregate task not configured or task selector confused with dependency | Specify task paths and declare aggregate relationships explicitly |
| Version differences across projects | Projects use different version requests or lack alignment rules | Use version catalogs, platforms, constraints, and locking |
| Shared configuration hard to control | Too much logic inside `allprojects`/`subprojects` | Move stable conventions into convention plugins |

## 21. Key Principles to Remember

- The root project is the top-level project of the build; subprojects are projects declared in settings.
- The settings file determines which projects belong to the build and their project paths.
- Project paths start with a colon; nested projects use multiple segments such as **:services:api**.
- Each subproject can have its own build script, plugins, source sets, dependencies, and tasks.
- Project dependencies use **project(":path")** to reference projects in the same build.
- The project dependency graph describes relationships between projects; the task graph describes tasks selected in a single run.
- Gradle automatically wires the task dependencies needed to produce outputs of referenced projects.
- Use **api** when a dependency is part of the public API; use **implementation** for internal dependencies.
- Design a clearly directed dependency graph and avoid cycles.
- Use **allprojects** and **subprojects** deliberately; convention plugins are more suitable as shared rules grow.
- Version catalogs manage aliases and version requests; dependency locking records resolution results.
- Use full project paths when running tasks in a specific project.
- A multi-project build differs from a composite build: subprojects belong to the same build, whereas included builds keep independent settings and lifecycles.

A well-organized multi-project build gives each part of an application clear responsibilities and dependencies. The root project coordinates the build structure, subprojects manage their own code and tasks, and the project dependency graph expresses usage directions between parts. When the graph is designed without cycles and task paths are used clearly, Gradle can build just the necessary projects while keeping build scripts readable and maintainable.
