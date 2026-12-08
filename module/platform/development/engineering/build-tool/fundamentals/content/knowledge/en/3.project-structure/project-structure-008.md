# Identifying the Boundaries of a Build and a Module

When opening a Java repository, we often see directories such as `app`, `domain`, `common`, `infrastructure`, `build-logic`, or `service`. These directories may represent different parts of the system, yet directory names by themselves do not tell you where build boundaries lie. A directory might be a subproject inside the same build, an independent build integrated via a composite build, a source package, or simply a folder holding resources.

In Build Tool Fundamentals, you need to clearly distinguish a **build** from a **project/module** to know which scope Gradle is configuring, which project owns a task, and how dependencies connect different parts of the system.

- **Build:** a unit of configuration and execution of the build tool. It can contain one project or multiple projects.
- **Project** in Gradle: a unit of configuration inside a build, with its own plugins, tasks, dependency configurations, source sets, and outputs.
- **Subproject:** a child project declared in a multi-project build.
- **Module:** a word with multiple meanings depending on context. In Gradle, it is often used to refer to a subproject; in the Java Platform Module System (JPMS), it is a module unit at the language/runtime level. These two usages are not synonymous.

## 1. Starting from the Build Boundary

A typical Gradle build has a root directory, usually containing `settings.gradle` or `settings.gradle.kts`. The settings file identifies the build name, root project, and subprojects participating in the build. For a simple single-project build, Gradle can also use an implicit settings configuration when no settings file is present; therefore, look at how the build is actually initialized rather than relying on a single file in isolation.

Example of a simple Gradle build:

```text
hello-build/
├── settings.gradle
├── build.gradle
└── src/
    ├── main/
    │   └── java/
    └── test/
        └── java/
```

`hello-build` is the root directory of the build as well as the directory of the root project. This build has only one project. `build.gradle` describes the project configuration; source code resides in source sets following Java plugin conventions.

Example content of `settings.gradle`:

```groovy
rootProject.name = 'hello-build'
```

`rootProject.name` sets the logical name of the root project. This logical name does not have to match the directory name on disk. When reading configurations, distinguish the project name from the physical directory path.

A build can have multiple projects. In that case, the settings file plays a key role because it declares which subprojects belong to the build.

## 2. One Build Can Contain Multiple Projects

Gradle calls a structure with one root project and multiple subprojects a **multi-project build**. Each subproject can take responsibility for a functional area or a reusable component of the system.

Example:

```text
shop/
├── settings.gradle
├── build.gradle
├── app/
│   └── build.gradle
├── domain/
│   └── build.gradle
└── infrastructure/
    └── build.gradle
```

The `settings.gradle` file declares the subprojects:

```groovy
rootProject.name = 'shop'

include 'app', 'domain', 'infrastructure'
```

After this declaration, the build has four projects:

| Project path | Default directory | Illustrative role |
|---|---|---|
| `:` | `shop/` | Root project, containing shared build configuration |
| `:app` | `shop/app/` | Application with entry point |
| `:domain` | `shop/domain/` | Business rules and domain models |
| `:infrastructure` | `shop/infrastructure/` | Infrastructure integration components |

A project path is an identifier within the build. A standalone `:` represents the root project; `:app` is the subproject named `app`. When there are nested structures, the path expresses each level, such as `:services:orders`.

`include` tells Gradle to recognize subprojects in the build. By default, Gradle maps path `:app` to the `app` directory beneath the root directory. If the directory layout differs from convention, you can map a project to a different directory using `projectDir` in settings:

```groovy
include 'services:orders'
project(':services:orders').projectDir = file('backend/order-service')
```

Thus, the project path and directory name do not necessarily have to match. When investigating a project, inspect both declarations in settings and any custom `projectDir` mappings.

## 3. What Do Project Boundaries Represent?

Each Gradle project has its own configuration scope. A project can apply different plugins, declare different dependencies, define its own tasks, and produce separate outputs. In Java projects, plugins usually create corresponding source sets and tasks for main source and test source.

Example:

- `:app` may apply the Application plugin to produce an application with an entry point.
- `:domain` may apply the Java Library plugin to package domain logic as a library.
- `:infrastructure` may apply the Java Library plugin and declare libraries used to connect to external systems.

The root project often holds shared configuration such as plugin version conventions, repositories, quality checks, or convention plugins. However, the root project does not have to contain application source code. A root project that solely coordinates the build is still a valid project.

Project boundaries have several practical consequences:

1. **Tasks are owned by a project.** The `test` task in `:app` and the `test` task in `:domain` are two distinct tasks, even though they share the same name.
2. **Dependencies are declared per project.** `:app` may require `:domain`, while `:domain` needs no knowledge of `:app`.
3. **Outputs are separated by project.** Each project usually has its own build directory, such as `app/build/` and `domain/build/`.
4. **Plugins can differ.** Not every subproject needs the same plugins.
5. **The build can coordinate across projects.** A task in one project can require output from another project through project dependencies.

## 4. Declaring Dependencies Between Projects

In a multi-project build, one project can consume another project's output via a **project dependency**. This is a build-level dependency, distinct from a dependency on an external library downloaded from a Maven repository.

For example, `app` uses classes provided by `domain`:

```groovy
// app/build.gradle
plugins {
    id 'application'
}

dependencies {
    implementation project(':domain')
}
```

The `domain` project can be configured as:

```groovy
// domain/build.gradle
plugins {
    id 'java-library'
}
```

`implementation project(':domain')` tells Gradle that `:app` depends on project `:domain`. Gradle can wire the necessary tasks to compile `:app` once the appropriate outputs of `:domain` are ready. Build authors do not have to hunt for a generated JAR in `build/libs` and configure file paths manually.

Another example is the `infrastructure` project also depending on `domain` to implement interfaces defined by the domain:

```groovy
// infrastructure/build.gradle
plugins {
    id 'java-library'
}

dependencies {
    implementation project(':domain')
}
```

In this design, `app` can depend on `infrastructure` and `domain`; `infrastructure` depends on `domain`. Dependency directions should reflect the architecture chosen by the team. The build tool enforces the declared relationships, but does not decide on its own whether a domain architecture is right or wrong.

Project dependencies offer several advantages over declaring local JAR file paths:

- Gradle knows the source project and can construct the corresponding task graph.
- When the depended-on project's source changes, its output can be regenerated according to build rules.
- The dependency can participate on the compile classpath or runtime classpath depending on the declared configuration.
- There is no need to hardcode a path to a JAR built during a previous run.

To run a specific task in a specific project, use the full task path:

```bash
# List projects in the build
./gradlew projects

# Run build for project app
./gradlew :app:build

# Run tests for project domain
./gradlew :domain:test
```

Task paths prevent ambiguity when multiple projects have tasks with the same name. When determining which project owns a task, use the project path rather than guessing from the task name.

## 5. Not Every Subdirectory Is a Subproject

A common mistake is seeing a subdirectory containing `build.gradle` and assuming it automatically belongs to the multi-project build. In Gradle, subprojects must be recognized in the build's settings configuration, typically via `include`. Having a nested directory or build script alone is not enough to conclude it is a subproject of the current build.

Example:

```text
repository/
├── settings.gradle
├── app/
│   └── build.gradle
├── docs/
│   └── examples/
│       └── build.gradle
└── scripts/
```

If settings only declares `include 'app'`, project `:app` belongs to the current build. `docs/examples` does not automatically become a subproject merely by containing a `build.gradle` file. That directory might be an example, an independent build, or simply files unused by the current build.

A directory with its own `settings.gradle` is usually a sign of an independent build. Still, to be certain, check which build is being executed, which root directory was selected, and that build's `include` configuration.

## 6. Multi-Project Builds and Composite Builds Are Different

Both concepts allow organizing multiple parts within one workspace, but their configuration boundaries differ.

### 6.1. Multi-Project Build

In a multi-project build, subprojects belong to the same build and are declared in the root build's settings:

```groovy
// settings.gradle of the main build
rootProject.name = 'shop'
include 'app', 'domain'
```

The projects share a single build lifecycle and are managed within the same project hierarchy. They still have their own build scripts, tasks, dependencies, and outputs.

### 6.2. Composite Build

A composite build combines multiple independent Gradle builds. Each included build retains its own settings configuration and projects. One build can include another build using `includeBuild`:

```groovy
// settings.gradle of the main build
rootProject.name = 'shop'
include 'app', 'domain'
includeBuild 'build-logic'
```

Example structure:

```text
workspace/
├── shop/
│   ├── settings.gradle
│   ├── app/
│   └── domain/
└── build-logic/
    ├── settings.gradle
    └── src/main/groovy/
```

`shop` is one build; `build-logic` is an independent build combined into the composite. `build-logic` does not become subproject `:build-logic` of `shop`. It keeps its own build boundary and is commonly used for developing convention plugins or reusable build logic.

Composite builds can also support substituting an external module with the corresponding project in an included build, depending on configuration and dependency coordinates. This is useful when developing a library and a consuming application simultaneously without publishing the library after every edit.

| Criterion | Multi-project build | Composite build |
|---|---|---|
| Boundary | One build, multiple projects | Multiple independent builds combined |
| Typical declaration | `include 'app', 'domain'` | `includeBuild 'build-logic'` |
| Settings | Shared root build manages subprojects | Each build has its own settings |
| Project path | Subprojects have paths in the build, e.g. `:app` | Projects in an included build retain identity in their own build |
| Common use case | Splitting one system into tightly related projects | Combining independent builds, developing build logic or libraries in parallel |

Do not use these two terms interchangeably. When reading `settings.gradle`, distinguish `include` from `includeBuild` because they declare two different types of boundaries.

## 7. A Gradle Project Is Not a Java Module

The word *module* also has a distinct meaning in the Java Platform Module System (JPMS), introduced in Java 9. A Java module describes encapsulation and access boundaries at the Java platform level. It can declare a module descriptor `module-info.java` with directives such as `module`, `requires`, and `exports`.

Example:

```java
module com.example.domain {
    exports com.example.domain.model;
}
```

The declaration above defines a Java module named `com.example.domain` and exports the `com.example.domain.model` package to other modules. These are JPMS rules when compiling/running on the module path.

A Gradle project, on the other hand, is a build-tool configuration unit. A Java Gradle project can produce a JAR without `module-info.java`, in which case the JAR is not a JPMS named module. Another project can include `module-info.java` and produce an artifact with a Java module descriptor. The two concepts are related, but one cannot be inferred solely from the other.

| Concept | Boundary Described | Common Indicators |
|---|---|---|
| Gradle build | Configuration and execution unit of Gradle | `settings.gradle` or build initialized at a root directory |
| Gradle project | Configuration unit inside a build | Project path such as `:app`, project build script |
| Gradle subproject | Child project in a multi-project build | `include` declaration in settings |
| Java module (JPMS) | Module unit at the Java platform level | `module-info.java`, `requires`, `exports` |
| Java package | Grouping of types and namespace in source code | `package ...;` statement in a Java file |
| Source set | Group of source code and resources for a build purpose | `main`, `test`, custom source sets |

A project can contain many packages and many source sets. It can also package its source code as a Java module if the project uses JPMS. However, `src/main/java`, packages, or source sets do not create Gradle subprojects by themselves.

## 8. Maven Also Has Project/Module Boundaries

Maven uses a project model described in `pom.xml`. A Maven project can be standalone or participate in a multi-module reactor. A parent/aggregator POM typically declares child modules via the `<modules>` element:

```xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>shop</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>domain</module>
        <module>app</module>
    </modules>
</project>
```

In this structure, the root POM can act as an aggregator so Maven recognizes and coordinates the modules in the reactor. Child POMs describe each subproject.

Do not confuse **aggregator** with **parent**. An aggregator collects modules to participate in the same reactor run via `<modules>`. A parent supplies inherited configuration via the `<parent>` element in child POMs. One POM can act as both parent and aggregator, though the two roles have different meanings and do not always have to appear together.

Similarly, the word *module* in Maven usually refers to a member project of a reactor. It still differs from a JPMS Java module. When switching between Gradle and Maven, compare build/project boundaries according to each tool's mechanism rather than relying only on the word "module".

## 9. Process for Identifying Boundaries in a Repository

When asked to read or modify part of a repository, follow these steps:

1. **Identify the build being executed.** Locate the root directory from which the Gradle Wrapper or Maven Wrapper is invoked; examine the corresponding root settings/POM file.
2. **Read the list of member projects.** In Gradle, check `include` and `includeBuild`; in Maven, check `<modules>` and child POMs.
3. **Determine project paths and physical directories.** Check `projectDir` if Gradle has custom mappings.
4. **Open the build script of the project you need to work on.** Inspect the plugins, tasks, dependency configurations, source sets, and outputs owned by that project.
5. **Trace project dependencies.** Identify which project consumes which project, and whether dependency directions match the intended structure.
6. **Distinguish independent builds from subprojects.** If you see `includeBuild` or a separate settings file, verify the independent build boundary.
7. **Check JPMS when necessary.** If the question involves the Java module path or package access, search for `module-info.java`; do not infer JPMS from Gradle project paths.

Several Gradle commands help with identification:

```bash
# Display projects belonging to the current build
./gradlew projects

# Display tasks in a specific project
./gradlew :app:tasks --all

# Display the dependency graph of a project
./gradlew :app:dependencies

# Run build for a specific project
./gradlew :app:build
```

If commands are invoked from a directory other than the build root, specify the build directory with `-p`/`--project-dir`. Identifying the right build root before interpreting results is critical, because identical project names can appear across different independent builds.

## 10. Comprehensive Example: Analyzing a System's Structure

Suppose a repository has the following structure:

```text
commerce-workspace/
├── commerce/
│   ├── settings.gradle
│   ├── build.gradle
│   ├── api/
│   │   └── build.gradle
│   ├── domain/
│   │   └── build.gradle
│   └── persistence/
│       └── build.gradle
└── build-logic/
    ├── settings.gradle
    └── src/main/groovy/
```

Suppose `commerce/settings.gradle` contains:

```groovy
rootProject.name = 'commerce'
include 'api', 'domain', 'persistence'
includeBuild '../build-logic'
```

We can classify each part as follows:

- `commerce` is the main build, which also has root project `:`.
- `:api`, `:domain`, and `:persistence` are subprojects belonging to the `commerce` build.
- `build-logic` is an independent build included into the composite build.
- Each subproject can have its own `compileJava`, `test`, and `jar` tasks if it applies the appropriate Java plugin.
- If `api` declares `implementation project(':domain')`, that is a project dependency within the `commerce` build.
- If `api` applies a convention plugin provided by `build-logic`, that plugin comes from the included build; `build-logic` does not become subproject `:build-logic` of `commerce`.

If `domain/src/main/java` contains `module-info.java`, that indicates `domain` also declares a JPMS Java module. That detail does not change the fact that `:domain` is a Gradle subproject.

## 11. Common Misunderstandings

| Misunderstanding | Accurate Understanding |
|---|---|
| Every subdirectory is a Gradle project | Subprojects must be recognized in the build's settings; a subdirectory alone is not enough |
| Having `build.gradle` means belonging to the root build | A build script can sit in an independent build or an example directory not included by the root build |
| The root project always contains the main application | The root project may only hold shared configuration and coordinate subprojects |
| `includeBuild` is the same as `include` | `include` declares subprojects; `includeBuild` combines an independent build |
| A Gradle project is a Java module | A Gradle project is a build configuration unit; a Java module is a JPMS boundary described by `module-info.java` |
| Packages or source sets are build modules | Packages and source sets are structures inside a project; they do not create subprojects on their own |
| Two tasks with the same name are the same task | Tasks belong to specific projects; use task paths like `:app:test` to specify clearly |
| Maven parent and aggregator are the same concept | Parent provides configuration inheritance; aggregator groups modules into a reactor |

## 12. Self-Check on Reading Structure

Using the example structure in section 10, try answering:

1. How many projects belong to the main multi-project build, including the root project?
2. Is `build-logic` a subproject or an independent build? Which line in settings proves this?
3. To run tests only for `persistence`, which task path is appropriate?
4. If `domain` has `module-info.java`, does that change the project path `:domain`?
5. If you add a `docs/examples` folder containing `build.gradle` without declaring it in settings, can you conclude it is a subproject of `commerce`?

You can verify the answers regarding projects and tasks using `./gradlew projects` and `./gradlew :persistence:tasks --all` when run from the `commerce` build. For the Java module question, read `module-info.java` and check how the project compiles/runs on the classpath or module path.

Once you have identified the build root, list of member projects, project paths, and included builds, you can locate the exact configuration to read or modify. Distinguishing a Gradle project from a Java module additionally prevents confusing boundaries managed by the build tool with boundaries enforced by the Java platform.
