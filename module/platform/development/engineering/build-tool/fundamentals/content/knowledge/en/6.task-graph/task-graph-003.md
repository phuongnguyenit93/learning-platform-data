# Distinguishing Task Dependencies from Library Dependencies

In a Java project, the word "dependency" often appears in multiple contexts. We can say an application depends on a library to call an API, while at the same time a compilation task depends on a code-generation task to have all input files. Both relationships relate to the build process, yet they describe two different problems.

A **library dependency** describes a component required for source code to compile, the application to run, or tests to execute. A **task dependency** describes a piece of build work that must execute before another piece of work, usually because the later task needs the output of the earlier one.

Confusing the two types of relationships makes it easy to add a dependency in the wrong place, create unnecessary task ordering, miss libraries at runtime, or misunderstand why another module is built first. This lesson explains both types of dependencies in Gradle and Maven, how they affect the build, and how to inspect each one.

## 1. Two Types of Dependencies Answer Two Different Questions

Consider an application `shop-app` that uses the `domain` library and the external library `jackson-databind`. Before packaging the application, the build tool needs to compile source code, process resources, run tests, and create a JAR.

There are two separate questions:

- **Which libraries does the application need?** `shop-app` needs classes from `domain` and Jackson APIs. This is a library dependency relationship.
- **Which work needs to run first?** The compilation task needs source code and appropriate dependencies; the packaging task needs compiled classes and resources. This is a task dependency relationship.

You can visualize the two graphs as follows:

```text
LIBRARY DEPENDENCY GRAPH

shop-app
  ├── domain
  └── jackson-databind
        └── jackson-core


TASK DEPENDENCY GRAPH

compileJava
      |
      v
classes
      |
      v
jar
      |
      v
assemble
```

The library graph describes relationships between modules/artifacts and is used to resolve the classpath or module path. The task graph describes the tasks that need to execute and their execution order. A real task graph can have multiple branches: compiling main code, processing resources, compiling tests, running tests, verifying, and packaging.

The two graphs can connect. For example, a Gradle project dependency pointing to an artifact produced by another project can cause Gradle to infer that the task producing that artifact needs to run. However, the two relationships themselves still have different meanings: one says which artifacts the application needs, while the other says which work must be performed to produce the artifacts.

## 2. What Is a Library Dependency?

A library dependency is a library or module that a project needs to use. The library may contain classes, interfaces, annotations, resources, or metadata that source code needs during compile, runtime, or test.

A dependency is typically identified by artifact coordinates. For example, in Maven:

```text
com.fasterxml.jackson.core:jackson-databind:2.17.2
```

The three main components are:

- `groupId`: the group or organization publishing the artifact.
- `artifactId`: the artifact name.
- `version`: the version to use.

In Gradle, external dependencies can be declared with similar coordinates. In multi-module projects, a dependency can also point to another project within the same build.

### 2.1. How do dependencies affect the classpath?

When the compiler compiles a class with an import statement or reference to a library type, the compiler must find the definition of that type. Appropriate dependencies are placed on the compile classpath.

When the application runs, the JVM also needs to find the classes the application uses. Dependencies needed at runtime must be on the runtime classpath or module path, or packaged according to the application's distribution mechanism.

Therefore, a library may be needed for compile, runtime, both, or only for tests. The build tool uses configurations/scopes to know which stage a dependency is used in and whether it is exposed transitively to consumers.

### 2.2. Common dependency configurations in Gradle

With the Gradle Java plugin, some common configurations are:

| Configuration | General meaning |
|---|---|
| `implementation` | Dependency needed for the project's implementation; present on the project's compile/runtime classpath, but not exposed as a compile API to consumers under Java Library semantics |
| `api` | Dependency belonging to the API that consumers need to see at compile time; commonly used with the Java Library plugin |
| `compileOnly` | Needed at compile time but not automatically placed on the regular runtime classpath |
| `runtimeOnly` | Needed at runtime but not needed to compile main source code |
| `testImplementation` | Needed to compile and run test source code |
| `testRuntimeOnly` | Only needed when running tests |

Example `build.gradle.kts`:

```kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

dependencies {
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.2")
    compileOnly("org.projectlombok:lombok:1.18.34")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.11.0")
}

tasks.test {
    useJUnitPlatform()
}
```

These configurations describe **libraries required for each classpath**, not task names. Declaring `implementation(...)` is not equivalent to `dependsOn(...)`.

### 2.3. Dependencies between Gradle projects

In a multi-project build, one project can use an artifact from another project:

```kotlin
dependencies {
    implementation(project(":domain"))
}
```

Suppose `:app` uses public classes from `:domain`. The declaration above brings the appropriate artifact/variant of `:domain` into `:app`'s dependency graph.

When Gradle resolves a project dependency, it knows which project produces that artifact and can infer the producer tasks needed to provide the artifact. For example, `:domain`'s compilation or packaging task may be brought into the task graph when an `:app` task needs the corresponding artifact. Specific producer tasks selected depend on variants and plugin configuration.

The key point: `implementation(project(":domain"))` expresses that `:app` needs the `:domain` library/module. Gradle uses that relationship to resolve the artifact and connect the tasks producing the artifact when needed. It is not an arbitrary syntax declaring that every task in `:domain` must run before every task in `:app`.

## 3. What Is a Task Dependency?

A task dependency describes that to complete one task, Gradle needs to execute another task first. A task depends on the output or result of the other task's work.

For example:

```text
generateSources
       |
       v
compileJava
       |
       v
jar
```

If `compileJava` needs Java files generated by `generateSources`, the code-generation task must be brought into the graph and finish before the compiler runs.

In Gradle, this relationship can be declared using `dependsOn`:

```kotlin
tasks.register("generateSources") {
    doLast {
        println("Generating source files")
    }
}

tasks.register("prepareCompilation") {
    dependsOn("generateSources")
    doLast {
        println("Compilation prerequisites are ready")
    }
}
```

When `prepareCompilation` is requested, Gradle also brings `generateSources` into the task graph and executes it first. If you only request a task that does not depend on the two tasks above, `generateSources` does not run on its own.

### 3.1. `dependsOn` creates an execution relationship

`dependsOn` means the current task requires the specified tasks to execute first. You can pass a task name, task object, task provider, or dependency notations supported by Gradle.

Example with a task provider in Kotlin DSL:

```kotlin
val generateReport = tasks.register("generateReport") {
    val reportFile = layout.buildDirectory.file("generated/report.txt")
    outputs.file(reportFile)

    doLast {
        val file = reportFile.get().asFile
        file.parentFile.mkdirs()
        file.writeText("Build report")
    }
}

tasks.register("verifyReport") {
    dependsOn(generateReport)
    val reportFile = layout.buildDirectory.file("generated/report.txt")
    inputs.file(reportFile)

    doLast {
        check(reportFile.get().asFile.exists())
        println("Report exists")
    }
}
```

When `verifyReport` runs, Gradle runs `generateReport` first. The report-generating task declares an output; the verification task declares an input and the dependency relationship. The example is simplified to illustrate the task graph; in real builds, you should use task types with strongly typed inputs/outputs and avoid writing file logic directly in the build script when possible.

### 3.2. Task ordering is not the same as a task dependency

Gradle provides APIs related to task ordering. They do not have the same meaning as `dependsOn`.

| API | Meaning | Automatically brings the mentioned task into the graph? |
|---|---|---|
| `dependsOn` | The current task needs the other task to complete first | Yes |
| `mustRunAfter` | If both tasks are selected, the current task must run after the other task | No |
| `shouldRunAfter` | Suggests ordering if possible; Gradle may ignore it to avoid deadlocks/cycles or when running in parallel | No |
| `finalizedBy` | Registers a finalizer task to run after the finalized task when that task executes | Yes, the finalizer is brought into the graph by this relationship |

Example:

```kotlin
tasks.named("integrationTest") {
    mustRunAfter("test")
}
```

If you only run `integrationTest`, the `test` task does not run automatically. `mustRunAfter` only constrains ordering when both tasks have already been brought into the graph for another reason.

If you want `test` to actually run before `integrationTest`, you can use:

```kotlin
tasks.named("integrationTest") {
    dependsOn("test")
}
```

`finalizedBy` is useful for cleanup or result-collection tasks that need to run after a task, even if the main task ends in failure under Gradle's finalizer rules:

```kotlin
tasks.named("integrationTest") {
    finalizedBy("collectTestLogs")
}
```

Do not use `mustRunAfter` as a substitute for `dependsOn` when the current task genuinely needs the output of the other task. Doing so can cause the consuming task to run when the input-producing task has not run at all.

## 4. Gradle Connects Tasks via Inputs and Outputs

Tasks often have inputs and outputs. When task A produces a file that task B uses, the data relationship between them needs to be described so Gradle knows when task A must run and when task B can execute.

```text
Task A
  outputs.file("build/generated/config.json")
             |
             | generated file
             v
Task B
  inputs.file("build/generated/config.json")
```

Simply declaring the same file path on two tasks may not be enough for Gradle to infer the producer task in every configuration style. You should pass outputs via `Provider`/`TaskProvider`, or use `builtBy`/an appropriate task dependency to preserve producer information and avoid manual reliance on disconnected paths.

Conceptual example with a task output referenced via a task provider:

```kotlin
val generateConfig = tasks.register("generateConfig") {
    val outputFile = layout.buildDirectory.file("generated/config.json")
    outputs.file(outputFile)

    doLast {
        val file = outputFile.get().asFile
        file.parentFile.mkdirs()
        file.writeText("{\"mode\":\"demo\"}")
    }
}

tasks.register("consumeConfig") {
    dependsOn(generateConfig)
    val inputFile = layout.buildDirectory.file("generated/config.json")
    inputs.file(inputFile)

    doLast {
        println(inputFile.get().asFile.readText())
    }
}
```

Here `dependsOn` clearly expresses the producer/consumer order. In specialized Gradle task types and APIs, outputs can be passed directly using providers so task relationships are inferred automatically. For example, `JavaCompile`, `Jar`, `Copy`, and many standard plugin tasks already declare inputs/outputs according to this model.

Declaring inputs/outputs also helps Gradle:

- Determine whether a task needs to run again.
- Skip a task when outputs are still valid and inputs are unchanged (`UP-TO-DATE`).
- Use the build cache for cacheable tasks.
- Schedule tasks according to producer/consumer relationships.
- Support parallel execution when tasks do not conflict and can run independently.

Do not add `dependsOn` between two tasks just because you want them to run in an arbitrary order. First determine whether the later task truly needs the earlier task or its output. If you only need an ordering constraint when both are already selected, an ordering API is more accurate.

## 5. A Gradle Example Combining Both Types of Dependencies

Suppose a project has two projects, `:domain` and `:app`. The application needs classes from `:domain`, the Jackson library, and needs to generate additional sources before compiling.

In `app/build.gradle.kts`:

```kotlin
plugins {
    java
}

dependencies {
    implementation(project(":domain"))
    implementation("com.fasterxml.jackson.core:jackson-databind:2.17.2")
}

val generateSources = tasks.register("generateSources") {
    val generatedDir = layout.buildDirectory.dir("generated/sources/demo")
    outputs.dir(generatedDir)

    doLast {
        val dir = generatedDir.get().asFile
        dir.mkdirs()
        dir.resolve("GeneratedMarker.java").writeText(
            "package demo; public class GeneratedMarker {}"
        )
    }
}

tasks.named("compileJava") {
    dependsOn(generateSources)
}
```

In this example:

- `implementation(project(":domain"))` is a project/artifact dependency. It makes `:domain`'s artifact a dependency of `:app`.
- `implementation("...jackson-databind...")` is an external library dependency. It affects `:app`'s classpath.
- `dependsOn(generateSources)` is a task relationship. It requires the source-generation task to execute before `compileJava`.
- `outputs.dir(...)` declares the output of the source-generation task. A real project needs to integrate the generated source directory into the compiler's source set/Java sources, for example via `source(...)` or appropriate source set configuration. Declaring `dependsOn` alone only ensures the task runs first; it does not automatically make the compiler recognize every newly generated directory.

This example shows three things that can appear together in one build yet should not all be lumped together as a single kind of dependency.

## 6. Library Dependencies in Maven

Maven declares project dependencies in `pom.xml`. Each dependency has artifact coordinates and may have a scope.

Example:

```xml
<dependencies>
    <dependency>
        <groupId>com.fasterxml.jackson.core</groupId>
        <artifactId>jackson-databind</artifactId>
        <version>2.17.2</version>
    </dependency>

    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.0</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Common scopes:

| Scope | Compile classpath | Runtime classpath | Test classpath | Propagates transitively according to scope rules? |
|---|---|---|---|---|
| `compile` (default) | Yes | Yes | Yes | Yes, according to Maven's transitive rules |
| `provided` | Yes | Not on the project's regular runtime classpath | Yes | Does not propagate like a regular compile dependency |
| `runtime` | Not for compiling main sources | Yes | Yes | Yes, according to scope rules |
| `test` | No | No | Yes | Does not propagate to regular consumers |
| `system` | Yes | Yes | Yes | Discouraged; uses a local path and is not resolved from repositories like regular dependencies |
| `import` | Used in `dependencyManagement` with POM type to import a BOM | Not a direct classpath scope | Not a direct classpath scope | Used to manage dependency versions |

Dependencies default to `compile` scope if no scope is declared. Maven also supports transitive dependencies: dependencies declared by a direct library can be pulled into the project's dependency graph according to scope rules and exclusions.

Scope is an attribute of a library dependency relationship. It does not specify which Maven plugin goals run or which task runs before which task.

## 7. How Does Maven Organize Build Work?

Maven uses **build lifecycles**, consisting of ordered phases. Plugins provide goals, and goals can be bound to a phase. When invoking a phase, Maven executes the preceding phases in the corresponding lifecycle and the goals bound to them.

Example command:

```bash
./mvnw clean package
```

Maven executes the `clean` lifecycle to delete old outputs, then walks through the phases of the default lifecycle up to `package`. Plugins may execute goals in phases such as `compile`, `test`, and `package`.

Some familiar phases in the default lifecycle:

| Phase | General purpose |
|---|---|
| `validate` | Checks that the project has all necessary information |
| `compile` | Compiles main source code |
| `test` | Runs unit tests |
| `package` | Packages the artifact |
| `verify` | Runs additional checks to verify the package is valid |
| `install` | Installs the artifact into the local repository |
| `deploy` | Uploads the artifact to a remote repository |

Maven does not provide a customizable task graph using the same task model as Gradle. Work ordering is typically expressed through lifecycle phases, plugin goals bound to phases, and module ordering in the reactor. Therefore, when talking about Maven, distinguish artifact dependencies in the POM from the execution order of build lifecycle phases/goals.

### 7.1. A plugin goal is not an application library dependency

Plugins perform build work. For example, the Maven Compiler Plugin compiles source code, the Maven Surefire Plugin runs tests, and the Maven JAR Plugin packages JARs.

A plugin configuration might look like this:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <release>21</release>
            </configuration>
        </plugin>
    </plugins>
</build>
```

This plugin is a build tool invoked by Maven. It is not a library that the application needs to import to run. Plugin dependencies, if any, serve the plugin execution environment; they are also distinct from project dependencies in `<dependencies>`.

### 7.2. Dependencies between Maven modules affect reactor order

In a Maven multi-module build, if the `app` module declares a dependency on the artifact produced by the `domain` module and both belong to the reactor, Maven can order `domain` before `app` based on the project dependency relationship.

Example POM of `app`:

```xml
<dependencies>
    <dependency>
        <groupId>com.example</groupId>
        <artifactId>domain</artifactId>
        <version>${project.version}</version>
    </dependency>
</dependencies>
```

The root aggregator may declare the modules:

```xml
<packaging>pom</packaging>

<modules>
    <module>domain</module>
    <module>app</module>
</modules>
```

The Reactor orders projects according to dependency relationships and certain other build relationships so that the dependency-providing project is processed before the consumer when needed. This is ordering between Maven projects in a reactor build, not an arbitrary task dependency declaration syntax like Gradle's `dependsOn`.

## 8. Application Dependencies, Build Tool Dependencies, and Task Dependencies

Beyond the two main kinds, there is another group that is easily confused: **dependencies of the build tool or plugins themselves**.

| Type | Example | What is it used for? |
|---|---|---|
| Project library dependency | Jackson, JUnit, project `:domain` | Provides classes/APIs for compile, runtime, or test |
| Task dependency / build relationship | `compileJava.dependsOn(generateSources)` | Ensures required tasks execute beforehand |
| Build plugin/tool dependency | Gradle plugin, Maven plugin, plugin classpath dependency | Provides tools and logic to configure or execute the build |

In Gradle, plugins can be declared via `plugins {}`; legacy or specialized build logic may use `buildscript { dependencies { classpath(...) } }`. Dependencies on the buildscript classpath are used to run build logic, not as runtime dependencies of the application.

In Maven, plugins are declared in `build/plugins` or managed via `pluginManagement`. Dependencies declared inside a plugin are dependencies serving that plugin. They do not automatically become dependencies of the application.

When looking up a library name in a repository, check which configuration it appears in. The same Maven coordinates can appear in project dependencies, plugin dependencies, or the buildscript classpath with different meanings.

## 9. Comparing Representations Between Gradle and Maven

| Aspect | Gradle | Maven |
|---|---|---|
| Project library declaration | `dependencies { implementation(...) }` | `<dependencies><dependency>...` |
| Classpath classification | Configurations such as `implementation`, `runtimeOnly`, `testImplementation` | Scopes such as `compile`, `runtime`, `test`, `provided` |
| Inter-module dependency | `implementation(project(":domain"))` or appropriate configuration | Dependency on the artifact coordinates of another module |
| Build work orchestration | Task graph | Lifecycle phases and plugin goals |
| Declaring task prerequisite | `dependsOn(...)` | Typically binding goals to phases or using appropriate plugins/lifecycles; no general equivalent to `dependsOn` in a standard POM |
| Task ordering constraints | `mustRunAfter`, `shouldRunAfter` | Phase/goal order and reactor; plugins have their own configuration mechanisms |
| Viewing dependency graph | `dependencies`, `dependencyInsight` | `dependency:tree` |
| Viewing work to be run | `--dry-run` or task graph tooling | Lifecycle/goals, Maven logs, and effective POM |

Do not mechanically translate a configuration from Gradle to Maven or vice versa. Gradle allows defining a flexible task graph; Maven relies on lifecycles and plugin conventions. Both tools solve building software, but their orchestration models are different.

## 10. How to Inspect Both Types of Dependencies

When a build has errors, choose the inspection command based on the question you need to answer.

### 10.1. Inspecting Gradle's dependency graph

View dependencies of a configuration:

```bash
./gradlew :app:dependencies --configuration compileClasspath
```

See which dependency pulls a specific library into the graph:

```bash
./gradlew :app:dependencyInsight \
    --dependency jackson-databind \
    --configuration runtimeClasspath
```

These commands help find selected versions, transitive dependencies, and why a module/artifact appears in a configuration.

### 10.2. Inspecting Gradle's task graph

List available tasks:

```bash
./gradlew :app:tasks --all
```

View tasks scheduled for a build request without executing task actions:

```bash
./gradlew :app:build --dry-run
```

If a task does not appear, check whether the task is directly selected, depended upon by another task, or brought into the graph through a producer/consumer relationship. `--dry-run` helps show the planned execution order, though it does not explain every reason for each dependency; check the build script or appropriate logs.

### 10.3. Inspecting Maven's dependency graph

View the project's dependency tree:

```bash
./mvnw dependency:tree
```

Filter by artifact if needed:

```bash
./mvnw dependency:tree -Dincludes=com.fasterxml.jackson.core:jackson-databind
```

This command shows direct and transitive dependencies along with scopes, helping find where a library is pulled in from.

### 10.4. Inspecting Maven build work

View the effective POM to see the configuration after parent inheritance, profile application, and merging:

```bash
./mvnw help:effective-pom
```

When you need to understand where goals/plugins are invoked, inspect `<build><plugins>`, executions, and phase bindings in the POM/effective POM. You can increase log verbosity:

```bash
./mvnw -X verify
```

`-X` produces very detailed debug logs; use it when investigating and avoid sharing logs if they contain sensitive environment information.

## 11. Common Misconceptions

**Adding `implementation(...)` and expecting a custom task to run automatically.** `implementation` declares a library on the classpath. If a `generateSources` task must run before `compileJava`, you need to describe the task relationship or connect outputs/inputs using Gradle APIs.

**Using `mustRunAfter` instead of `dependsOn`.** `mustRunAfter` does not automatically bring the prerequisite task into the graph. If task B cannot run until task A produces its output, declare a true dependency.

**Assuming a library dependency always makes every task of the providing module run first.** Gradle selects producer tasks corresponding to the consumed artifact/variant. The Maven reactor also orders modules according to required relationships. It does not mean every task of that module must run before every consumer task.

**Assuming a dependency on the compile classpath is definitely present at runtime.** A dependency might be declared as `compileOnly` in Gradle or `provided` in Maven. You must check the appropriate runtime configuration/classpath.

**Assuming a task dependency provides a classpath.** `dependsOn` only establishes an execution relationship. If the compiler needs a library, it must be declared in the appropriate configuration/scope so it is present on the classpath.

**Confusing a Maven plugin with a project library.** Plugins provide build work; dependencies in `<dependencies>` provide libraries for the project. They may use the same artifact repository mechanism, yet they belong to two different scopes.

**Thinking a Maven scope is a phase order.** The `test` scope specifies that a dependency is used on the test classpath. The `test` phase is a step in the lifecycle. Same name, different meanings.

## 12. Reasoning Process When Adding a Dependency

Before editing a build file, identify what you need:

1. If source code needs to call a library's API, add a library dependency to the appropriate configuration/scope.
2. If one module needs an artifact from another module, declare a project/module dependency according to the ecosystem.
3. If a build task needs output produced by another task, declare a task dependency or wire inputs/outputs so the build tool knows the producer.
4. If two tasks just need an ordering when both are already selected, use an appropriate ordering constraint.
5. If you need a tool to perform build work, declare a plugin or build-logic dependency in the proper scope.
6. Afterward, inspect the right graph: the dependency tree for libraries; the task graph/lifecycle and logs for build work.

For example: if the compiler reports `package com.fasterxml.jackson.databind does not exist`, check compile dependencies/classpath. If `compileJava` runs before the code-generation task and cannot find generated files, check task dependencies along with source sets/inputs-outputs. Both errors can appear in the same build run, yet they require fixes to two different relationships.

## 13. Key Takeaways

- Library dependencies answer which artifacts or APIs the project needs at compile, runtime, or test time.
- Task dependencies answer which build work must be performed so another task can complete.
- Gradle represents library dependencies with configurations like `implementation`, `api`, `compileOnly`, `runtimeOnly`, and project dependencies; task dependencies are typically declared with `dependsOn` or inferred via input/output relationships.
- `mustRunAfter` and `shouldRunAfter` constrain ordering without automatically pulling prerequisite tasks into the graph; `finalizedBy` describes work that runs after a finalized task.
- Maven represents library dependencies in `<dependencies>` using scopes; build work is orchestrated through lifecycle phases and plugin goals.
- Dependencies between Maven modules can affect reactor ordering; that is still a project/artifact relationship in a multi-module build.
- Plugin dependencies and the buildscript classpath serve the build tool and do not automatically become application library dependencies.
- Use the dependency tree to investigate libraries and the task graph/lifecycle to investigate work ordering.

Whenever you read a declaration line containing the word "dependency", determine whether it is a project dependency, a plugin/build dependency, or a task dependency. Then inspect the exact graph it affects. Distinguishing these two main kinds of dependencies makes builds clearer, avoids unnecessary relationships, and helps pinpoint the root cause when compilation, testing, or packaging fails.
