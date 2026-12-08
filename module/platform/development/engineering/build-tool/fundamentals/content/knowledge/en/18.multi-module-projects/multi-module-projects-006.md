# Building a Module Along with Its Required Internal Inputs

In a multi-module project, each module can be developed and built individually, yet the output of one module is often an input to another. For example, the `app` application uses the `domain` library, and `domain` uses `common`. When you only want to build `app`, the build tool still needs the necessary internal modules in order to compile, test, or package the exact version currently present in the same checkout.

What matters is distinguishing **the module requested to be built** from **the modules that must be built to supply inputs to it**. You can request a specific task or module, and Gradle or Maven uses the declared dependency relationships to determine the required work. If internal relationships are missing, the build tool may accidentally pull an outdated artifact from the local repository or fail to know which inputs must be produced first.

This lesson explains how to build a module with internal dependencies in a Gradle multi-project build and a Maven reactor, how to verify execution scope, how to handle generated/custom inputs, and common pitfalls.

## 1. Multi-Module Project Model

Suppose a sales system is divided into three modules:

```text
shop/
├── settings.gradle
├── build.gradle
├── gradlew
├── app/
│   ├── build.gradle
│   └── src/main/java/...
├── domain/
│   ├── build.gradle
│   └── src/main/java/...
└── common/
    ├── build.gradle
    └── src/main/java/...
```

Usage relationships:

```mermaid
flowchart TD
    APP["app"] --> DOMAIN["domain"]
    DOMAIN --> COMMON["common"]
```

`app` needs the API of `domain`; `domain` needs the API of `common`. When building `app`, the required inputs can include the compiled outputs of both `domain` and `common`.

In a multi-module build, modules can have their own build scripts, source sets, dependencies, and tasks. The root project or aggregator project organizes them into a unified build. The build tool needs to know both the module structure and the dependency relationships to choose the right order and scope of work.

## 2. Modules, Dependencies, and Internal Inputs

An **internal module dependency** is a relationship in which one module uses an artifact or output of another module within the same build or source repository.

For example:

- `app` uses the `OrderService` class provided by `domain`.
- `domain` uses the `Money` class provided by `common`.
- `app` may need resources or generated classes produced by another module.
- A module may need an internal build plugin or convention to configure its tasks.

These relationships must be expressed using mechanisms the build tool understands. With Gradle, you typically use project dependencies or variant-aware dependencies. With Maven, you use dependencies between projects in the reactor and declare modules in the aggregator POM.

Do not rely merely on module directories sitting next to each other. A build tool cannot automatically infer every relationship from directory names or from one module importing packages of another if the dependency has not been declared.

## 3. Gradle: Declaring Projects in the Build

A Gradle multi-project build usually declares modules in `settings.gradle` or `settings.gradle.kts`.

Groovy DSL example:

```groovy
// settings.gradle
rootProject.name = 'shop'

include 'app', 'domain', 'common'
```

Gradle recognizes the projects with project paths:

```text
:           root project
:app        project app
:domain     project domain
:common     project common
```

A project path is the project's identifier in the build. With nested structures, paths can be `:services:orders` or `:libraries:common`. Project paths let you target the exact task to run.

If the physical directory differs from the project path name, `settings.gradle` can map the project to another directory via `projectDir`. That does not change the rule: the build tool requires projects to be declared in settings before their tasks can be selected.

### 3.1. Declaring Dependencies Between Gradle Projects

In `app/build.gradle`:

```groovy
plugins {
    id 'application'
}

dependencies {
    implementation project(':domain')
}
```

In `domain/build.gradle`:

```groovy
plugins {
    id 'java-library'
}

dependencies {
    api project(':common')
}
```

Here, `app` depends on `domain`, and `domain` exposes the `common` dependency via the `api` configuration. Gradle can use project dependency relationships to resolve variants and place the necessary outputs of those modules onto the consumer's classpath.

With the Java Library plugin, `api` is typically used when a dependency is part of the API that consumers need to see on their compile classpath; `implementation` is used for internal module dependencies that do not need to be exposed directly via the compile API. Choosing the right configuration prevents making downstream module classpaths broader than necessary.

If `domain` only uses `common` inside its implementation, you can declare:

```groovy
dependencies {
    implementation project(':common')
}
```

Choose `api` or `implementation` based on how the module's API is used, not merely to make a single module build pass.

## 4. Gradle: Building One Module Using Its Project Path

When you want to build `app` alone, from the root directory of the build, run:

```bash
./gradlew :app:build
```

On Windows:

```powershell
.\gradlew.bat :app:build
```

The task path `:app:build` specifies the `build` task of project `:app`. It avoids confusion with `build` tasks of the same name at the root or in other projects.

Some narrower commands:

```bash
# Compile only app's main code
./gradlew :app:compileJava

# Run app's tests
./gradlew :app:test

# Create app's artifact
./gradlew :app:assemble

# Run the full verification and packaging suite for app
./gradlew :app:build
```

### 4.1. Gradle Automatically Pulls Required Project Dependencies into the Task Graph

When `app` declares `implementation project(':domain')`, Gradle knows `domain`'s output is an input to `app`. When running `:app:build`, Gradle adds the tasks that produce `domain`'s required output to the task graph. If `domain` depends on `common`, the tasks needed to produce `common`'s output are also added to the graph.

Conceptual illustration:

```text
Request: :app:build

Project dependency inputs:
  :app
    └── :domain
          └── :common

Required outputs:
  :common:classes
      ↓
  :domain:compileJava / :domain:classes
      ↓
  :app:compileJava / :app:classes
      ↓
  :app:test, :app:jar, ...
```

This is a conceptual diagram. Exact tasks depend on applied plugins, selected variants, configurations, and the artifact types the consumer requires. Gradle does not necessarily run the entire `build` task of every upstream project simply because another module depends on it.

### 4.2. Building Module Dependencies Does Not Mean Full Builds of Every Upstream Module

This distinction is critical when interpreting results:

- `:app:build` requests the aggregate build task of `app`.
- To produce the classpath/outputs for `app`, Gradle runs the necessary producer tasks of `domain` and `common`.
- The tests or standalone verification tasks of `domain` and `common` do not necessarily run just because `app` uses their outputs.

For example, Gradle may run `:domain:compileJava` and `:domain:processResources` to produce the outputs needed by `app`, yet not run `:domain:test` if `app`'s task graph does not declare a dependency on that test task.

If policy requires all upstream module tests to pass before building `app`, the task graph or pipeline must explicitly request those verification tasks. Do not assume that a project dependency automatically pulls in the full `build` of every module.

### 4.3. Running Multiple Selected Modules

You can request multiple task paths in the same invocation:

```bash
./gradlew :domain:build :app:build
```

Gradle merges the requested tasks into a single task graph and runs each needed task only once per invocation. If two modules both depend on `common`, `common`'s producer tasks do not need to run repeatedly just because there are two dependency branches.

## 5. Why Project Dependencies Matter More Than Declaring a JAR File Path

A less clear approach is referencing another module's output file path:

```groovy
dependencies {
    implementation files('../domain/build/libs/domain.jar')
}
```

A file dependency only states that `app` needs a file at that path. It does not express that Gradle must build project `:domain` to produce the file. If the JAR does not exist yet or is outdated, `app` may fail or use a stale artifact.

With a project dependency:

```groovy
dependencies {
    implementation project(':domain')
}
```

Gradle understands the relationship between projects, can select the matching output variant, and wires the producer tasks into the graph.

| Declaration | What does the build tool understand? | Risk |
|---|---|---|
| `implementation project(':domain')` | Dependency between two projects in the same Gradle build. | Requires declaring the project in settings and configuring suitable variants/plugins. |
| `implementation files('../domain/build/libs/domain.jar')` | A file dependency at a specific path. | Does not automatically create a task dependency on the producing project; may use a stale or missing file. |
| `implementation 'com.example:domain:1.0'` | A module resolved from a repository. | May use a published/local-cached version instead of the source in the current checkout. |

File dependencies still have their place in special situations, but should not replace project dependencies when both modules belong to the same multi-project build.

## 6. Internal Inputs Beyond Project Dependencies

Not every internal input is a library project. A module may need:

- Sources or resources generated from a schema in another module.
- Configuration files or data produced by an internal task.
- Shared convention plugins or build logic.
- Artifacts created in another project that are not modeled as a library dependency.
- Generated sources, generated resources, or metadata required before compile/package.

The build tool only schedules work automatically when input/output relationships are declared clearly. Two directories sitting in the same repository does not automatically create a dependency between tasks.

### 6.1. Gradle: Declaring Task Dependencies for Generated Inputs

Suppose `app` needs a schema file generated by task `:schema:generateSchema`. If an `app` task reads this file, declare the producer's output and connect that output as the consumer's input using the Provider/task output API.

Illustrative example in appropriate build scripts:

```groovy
// In project :schema
def generatedSchema = layout.buildDirectory.file('generated/schema/orders.json')

tasks.register('generateSchema') {
    outputs.file(generatedSchema)
    doLast {
        def file = generatedSchema.get().asFile
        file.parentFile.mkdirs()
        file.text = '{"schemaVersion": 1}'
    }
}
```

In `app`, if using that output as a task input:

```groovy
def schemaFile = project(':schema').tasks.named('generateSchema').map {
    it.outputs.files.singleFile
}

tasks.register('validateSchema') {
    inputs.file(schemaFile)
    doLast {
        println "Validating ${schemaFile.get().asFile.name}"
    }
}
```

This is a conceptual example showing producer output wired to consumer input; in a real build, define a task type with `RegularFileProperty`/`DirectoryProperty` properties and expose the output provider cleanly. Avoid accessing `outputs.files.singleFile` in complex build logic when a task has multiple outputs or outputs are not yet stably declared.

When a consumer task receives a `TaskProvider` or a producer's output Provider as an input, Gradle can infer the required relationship and order the task graph. If you only hard-code `schema/build/generated/schema/orders.json`, Gradle cannot always tell which task must create that file first.

### 6.2. Gradle: Using Project Dependencies for Internal Artifacts

If the internal input is a Java library, prefer project dependencies and variants. For example:

```groovy
dependencies {
    implementation project(':schema-model')
}
```

If the input is a non-Java artifact or has multiple variants, consider Gradle's outgoing configurations and internal artifact publications. Declare suitable attributes, artifacts, and producer tasks so consumers receive the right output.

### 6.3. Build Logic and Convention Plugins

A build may have `buildSrc` or an included build containing convention plugins. These are inputs to the build configuration phase, distinct from application project dependencies.

For example, a convention plugin applies the Java toolchain, test logging, and repository policy across modules. When build logic resides in `buildSrc` or an included build, Gradle processes it during configuration. When an internal plugin changes, projects applying that plugin may need to be reconfigured or rebuilt according to build logic dependencies.

Do not confuse `buildSrc` with a runtime library used by the application. Code in build logic serves Gradle and is not automatically packaged into the app's artifact.

## 7. Maven: Aggregator and Reactor Structure

A Maven multi-module build typically uses a root POM with `pom` packaging to list child modules.

For example:

```text
shop/
├── pom.xml
├── app/
│   └── pom.xml
├── domain/
│   └── pom.xml
└── common/
    └── pom.xml
```

Root POM:

```xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example.shop</groupId>
    <artifactId>shop-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>common</module>
        <module>domain</module>
        <module>app</module>
    </modules>
</project>
```

The Maven reactor collects the projects in the build and orders them by their dependency relationships so they build in the proper order. The declaration order of `<modules>` is not the sole determinant of order when dependencies exist; the reactor can order modules based on relationships between them.

In `domain/pom.xml`, declare the internal dependency:

```xml
<dependencies>
    <dependency>
        <groupId>com.example.shop</groupId>
        <artifactId>common</artifactId>
        <version>${project.version}</version>
    </dependency>
</dependencies>
```

In `app/pom.xml`:

```xml
<dependencies>
    <dependency>
        <groupId>com.example.shop</groupId>
        <artifactId>domain</artifactId>
        <version>${project.version}</version>
    </dependency>
</dependencies>
```

When the root aggregator and the modules belong to the same reactor, Maven can use the current projects in the reactor to satisfy internal dependencies in the right order, rather than requiring developers to install each module into the local repository beforehand.

## 8. Maven: Selecting Modules with `-pl` and Including Dependencies with `-am`

To build the `app` module along with the reactor modules that `app` needs, run from the directory containing the root aggregator POM:

```bash
./mvnw -pl app -am verify
```

Meaning:

- `-pl app` (`--projects app`) selects project `app` in the reactor.
- `-am` (`--also-make`) instructs Maven to also include the reactor projects that the selected project depends on.
- `verify` runs the lifecycle for the selected and included projects through the `verify` phase.

With `app -> domain -> common`, Maven can select `common`, `domain`, and `app`, then build them in dependency order. As a result, internal dependencies are taken from the current checkout.

On Windows, the Maven Wrapper uses similar syntax in PowerShell:

```powershell
.\mvnw.cmd -pl app -am verify
```

The wrapper script name can be `mvnw` or `mvnw.cmd` depending on the repository and operating system.

### 8.1. Commonly Used Reactor Options

| Option | Meaning | Use Case |
|---|---|---|
| `-pl` / `--projects` | Selects a project or list of projects in the reactor. | Building one or a few specific modules. |
| `-am` / `--also-make` | Includes projects that the selected project depends on. | Building a module along with its upstream internal dependencies. |
| `-amd` / `--also-make-dependents` | Includes projects that depend on the selected project. | Checking the impact of a library on downstream modules. |
| `-N` / `--non-recursive` | Does not recurse into child modules. | Running only on the aggregator/root project. |
| `-rf` / `--resume-from` | Resumes the reactor from the specified project. | Continuing after fixing an error in a prior module, under suitable conditions. |

Examples:

```bash
# Select only app; do not automatically include upstream modules
./mvnw -pl app verify

# Select app and include required internal dependencies
./mvnw -pl app -am verify

# Select common and include downstream modules depending on it
./mvnw -pl common -amd verify

# Build starting from a specific module onward in the reactor
./mvnw -rf app verify
```

`-rf` is not a substitute for `-am`. It resumes the reactor from a specified position, so you must ensure preceding modules have already built successfully and their artifacts are available.

### 8.2. Selecting Modules by Path or Coordinates

`-pl` can take a module path relative to the aggregator or a project identifier supported by Maven. For example:

```bash
./mvnw -pl app -am verify
```

or selecting by artifact ID:

```bash
./mvnw -pl :app -am verify
```

For nested modules, you can use a relative path such as `services/orders`. When projects have duplicate artifact IDs or a complex layout, explicit paths avoid selecting the wrong module.

## 9. Why `-pl app` Alone May Not Be Enough

If you only run:

```bash
./mvnw -pl app verify
```

Maven selects only `app` and the projects configured by the selection. It does not request upstream modules in the reactor like `-am` does.

If `app` depends on `domain`, Maven may resolve `domain` from the local repository or configured repositories. If the local repository contains an older `domain` build with the same version, the build may succeed without using the latest `domain` source code from the current checkout.

This is a common source of confusion:

```text
Current checkout:
  domain version 1.0.0 (code modified)

Local Maven repository:
  domain version 1.0.0 (stale artifact)

Command -pl app does not add domain to reactor:
  app may resolve the previously installed artifact.
```

Using:

```bash
./mvnw -pl app -am verify
```

causes Maven to bring internal dependencies present in the reactor into the build and use outputs from the current checkout.

`-pl app` does not always fail. It can succeed if the dependency already exists in the local/remote repository. What you must check is where the dependency was resolved from and whether it is the intended revision.

## 10. Key Differences Between Gradle and Maven When Building One Module

Both tools can build a module along with its internal inputs, but their work selection mechanisms and upstream task scopes differ.

| Aspect | Gradle multi-project | Maven reactor |
|---|---|---|
| Selecting a module | Task path such as `:app:build`. | `-pl app` or `-pl :app`. |
| Declaring internal dependencies | `implementation project(':domain')`. | GAV dependency pointing to a module in the same reactor. |
| Including upstream inputs | Producer tasks required by project dependencies are added to the task graph. | `-am` adds required upstream projects to the reactor selection. |
| Upstream scope | Typically only tasks producing variants/outputs the consumer needs; does not automatically run the full `build` of upstream modules. | With `-am verify`, Maven runs the lifecycle up to `verify` for included upstream projects. |
| Verifying the dependency graph | `dependencies`, `dependencyInsight`. | `dependency:tree`, reactor summary/logs. |
| Risk of stale artifacts | Using file dependencies or repository modules instead of project dependencies. | Using `-pl` without `-am` and resolving dependencies from the local repository. |

For example, `./gradlew :app:build` may compile `domain` and `common` to build the classpath for `app`, without necessarily running tests of those two upstream modules. Conversely, `./mvnw -pl app -am verify` instructs Maven to run the lifecycle up to `verify` for upstream modules added to the reactor, so their tests generally execute according to plugin configuration.

This difference is important to remember when comparing build times or test coverage between the two tools.

## 11. Building from the Module Directory or from the Root?

With Gradle, the wrapper is usually placed at the build root. The clearest approach is to run the wrapper from the root using a full task path:

```bash
./gradlew :app:build
```

If you need to specify the project directory, you can use `-p`:

```bash
./gradlew -p /path/to/shop :app:build
```

With Maven, run from the root aggregator so Maven sees the entire reactor:

```bash
./mvnw -pl app -am verify
```

If you run directly from `app/pom.xml`, Maven may not collect sibling modules into the reactor as it does from the root. Sibling dependencies may then be pulled from the local repository or external repositories.

If a module has a parent POM in the same checkout, running from the root aggregator also helps Maven handle parent/module relationships within the reactor. Ensure that the parent POM and modules are declared properly.

## 12. Internal Dependencies Not in the Reactor/Build

A module may depend on an internal library managed in a separate repository rather than in the same multi-module build. In that case, it cannot be built automatically by `:app:build` or `-pl app -am` alone.

For example:

```text
shop build:
  app -> domain -> company-security-sdk:2.5.0

company-security-sdk:
  released from a separate repository, not in the shop checkout
```

Gradle/Maven must resolve `company-security-sdk` from a configured repository. If the artifact has not been published or the repository is unreachable, the build will fail.

Distinguish:

- **Modules in the same build/reactor:** the build tool can produce outputs from current sources when dependencies are declared.
- **Internal artifacts published to a repository:** the build tool downloads artifacts by coordinates and metadata.
- **Custom internal files:** require explicit input/output and task dependency declarations or an appropriate integration mechanism.

If a dependency is managed in another build, you can use a Gradle composite build or publish/install the artifact according to project workflow. Maven typically uses the reactor when modules share an aggregator; otherwise, the dependency must exist in a repository/local repository.

## 13. Gradle Composite Builds and Included Builds

A Gradle composite build allows one build to use projects from another build via `includeBuild`. This is a way of connecting independent builds, distinct from subprojects declared via `include` in settings.

For example:

```groovy
// settings.gradle of shop
rootProject.name = 'shop'

include 'app'
includeBuild('../shared-libraries')
```

If the included build provides a module whose coordinates match a requested dependency, Gradle can substitute the repository module with the project in the included build via dependency substitution.

Example dependency in `app`:

```groovy
dependencies {
    implementation 'com.example.shared:validation:1.2.0'
}
```

If `shared-libraries` publishes a project with matching group/name/version, the composite build can use the source project instead of the published artifact. This is useful when developing across multiple repositories in parallel.

Composite builds have their own rules for substitution, project identity, and tasks. Check `dependencyInsight` and logs to confirm whether the dependency comes from the included build or a repository.

## 14. Running the Right Module Test Suites

When requesting a module build, distinguish compilation/packaging goals from verifying upstream modules.

### 14.1. Gradle

```bash
# Full build of app
./gradlew :app:build

# Full build of domain and app
./gradlew :domain:build :app:build

# Run tests of specified modules
./gradlew :common:test :domain:test :app:test
```

If you want `:app:build` to always require tests of `domain` and `common`, add explicit task relationships or create a higher-level task/pipeline requesting those tasks. Avoid accidentally attaching test dependencies to every compile task, as that can create dependency cycles or needlessly increase build time.

### 14.2. Maven

```bash
# Build app along with upstream dependencies through verify
./mvnw -pl app -am verify

# Build app along with upstream dependencies while skipping test execution
./mvnw -pl app -am -DskipTests package
```

`-DskipTests` usually skips running tests while still compiling test sources. `-Dmaven.test.skip=true` can skip both compiling and running tests, so their scopes differ. Do not use skip flags in quality gates or releases without clear reason and policy.

## 15. Diagnosing Build Scope in Gradle

Before modifying build scripts, observe the project and task graphs.

### 15.1. Listing Projects

```bash
./gradlew projects
```

This command shows which projects belong to the build and their project paths.

### 15.2. Viewing Module Tasks

```bash
./gradlew :app:tasks --all
```

This command lists tasks for project `:app`. You can use `:domain:tasks` to inspect tasks of an upstream module.

### 15.3. Viewing the Dependency Graph

```bash
./gradlew :app:dependencies --configuration compileClasspath
./gradlew :app:dependencies --configuration runtimeClasspath
```

These two commands identify project/module and external dependencies on `app`'s compile/runtime classpaths.

To trace why a module is brought into the graph:

```bash
./gradlew :app:dependencyInsight \
    --dependency domain \
    --configuration compileClasspath
```

The `dependencyInsight` task is useful when you need the version, path, and reason a dependency was selected.

### 15.4. Viewing the Task Graph Before Execution

```bash
./gradlew :app:build --dry-run
```

`--dry-run` displays the tasks that will be executed without running task actions. Use it to verify whether Gradle includes producer tasks from internal modules in the graph.

If more detailed logs are needed:

```bash
./gradlew :app:build --info
```

The `--info` log helps determine which tasks are up-to-date, which run, and which dependencies are resolved. Do not share unreviewed logs if they contain internal paths, URLs, or sensitive information.

## 16. Diagnosing the Maven Reactor

### 16.1. Viewing Modules Selected by Maven

Run:

```bash
./mvnw -pl app -am validate
```

Observe the reactor order in the log. Maven typically prints the list of modules and build status for each. If `common` or `domain` does not appear even though `app` needs them, check:

- Are the modules declared in the aggregator's `<modules>`?
- Do the dependency GAV coordinates match the `groupId`, `artifactId`, and `version` of the internal module?
- Is the dependency declared in `<dependencies>` rather than only in `dependencyManagement`?
- Are you running from the right root aggregator?

### 16.2. Viewing the Dependency Tree

```bash
./mvnw -pl app dependency:tree
```

This command displays the dependencies `app` receives. To filter for a specific artifact:

```bash
./mvnw -pl app dependency:tree -Dincludes=com.example.shop:domain
```

### 16.3. Distinguishing Reactor Dependencies from Local Repository Dependencies

If `-pl app` succeeds yet `-am` additionally builds `domain`, that may indicate `app` previously resolved the artifact from the local/remote repository. Check the version and source of the artifact, as it may not reflect the output of current sources.

To verify a change in the checkout, it is common to run:

```bash
./mvnw -pl app -am clean verify
```

This command selects `app` and its upstream dependencies in the reactor, cleans outputs, and runs through `verify` for the selected projects. This is a reliable way to avoid relying on stale outputs in `target/`.

## 17. Building a Module with Generated Sources or Internal Tasks

Project dependencies do not automatically solve every generated input. For example, `app` may need sources generated from a schema in `schema-tools`. Identify the type of relationship:

| Input | Appropriate Modeling |
|---|---|
| Java library from another module | Gradle project dependency or Maven project dependency in the reactor. |
| Generated source in the same module | Wire generator task to compile task and register output source directory. |
| Generated resource | Wire generator to `processResources` and declare outputs/inputs. |
| Artifact created by another project | Expose output via configuration/variant or task output provider; avoid hard-coding paths. |
| Build convention/plugin | Place in build logic such as `buildSrc` or an included build per Gradle conventions. |
| Published internal dependency | Declare coordinates and repository; manage versions explicitly. |

If a consumer needs a file produced by a producer task, the task graph must reflect the producer/consumer relationship. Otherwise, a build on a developer machine with stale outputs may pass while a clean CI build fails.

## 18. Common Mistakes When Building a Single Module

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Gradle reports project path not found | Project not included or wrong path | Check `settings.gradle` and run `gradlew projects`. |
| `:app:compileJava` cannot find `domain` classes | Missing project dependency or wrong configuration | Check `dependencies` and `compileClasspath`. |
| Gradle uses an old JAR of an internal module | Used a file or repository dependency instead of a project dependency | Declare `implementation project(':domain')` if in the same build. |
| Generator task does not run before compile | Output path hard-coded without task relationship | Declare task inputs/outputs and proper dependency/provider. |
| `:app:build` passes yet `domain` tests did not run | Project dependency only pulls in needed producer tasks | Request `:domain:test` or create a suitable verification task/pipeline. |
| Maven cannot find sibling module | Module not in reactor or aggregator not used | Run from root POM and use `-pl app -am`. |
| Maven uses stale local artifact | Selected `-pl app` without adding upstream modules to reactor | Use `-am` and clean build. |
| Maven module not selected by `-pl` | Wrong module path/artifact ID or not listed in aggregator | Check `<modules>` and use exact selector. |
| Maven dependency not built despite being in `dependencyManagement` | `dependencyManagement` only manages metadata/versions, not dependencies | Declare the dependency in `<dependencies>` of the consuming module. |
| Building module from subdirectory fails | Root aggregator or wrapper not used; parent/module context missing | Run from build root with appropriate project path or `-pl`. |
| CI builds module differently from local | Different JDK, profile, property, environment, or artifact cache | Compare commands, toolchains, active profiles, properties, and dependency sources. |

## 19. Workflow for Building a Module with Internal Inputs

A workflow applicable to both Gradle and Maven:

1. **Identify the target module.** Find the exact project path or module path/artifact ID.
2. **Read declared dependencies.** Identify direct and transitive internal modules used by the target module.
3. **Confirm they belong to the same build.** For Gradle, check `settings.gradle`; for Maven, check `<modules>` in the aggregator.
4. **Verify dependency relationships.** Use Gradle project dependencies/variants or Maven GAV dependencies.
5. **Identify inputs outside the dependency graph.** Generated files, resources, or custom tasks need explicit producer/consumer relationships.
6. **Choose a command with exact scope.** Gradle uses task paths; Maven uses `-pl` with `-am` when upstream modules are needed.
7. **Inspect the execution plan.** Use Gradle `--dry-run` or the Maven reactor summary/log.
8. **Build from clean outputs when verifying.** Use `clean` to uncover reliance on stale artifacts.
9. **Check upstream test coverage.** Confirm which tests actually run; do not assume compile dependencies trigger test tasks.
10. **Record the build command.** Use the same wrapper and explicit command in documentation or CI so team members can reproduce it.

## 20. Complete Gradle Example

Suppose the structure is:

```text
shop/
├── settings.gradle
├── app/build.gradle
├── domain/build.gradle
└── common/build.gradle
```

`settings.gradle`:

```groovy
rootProject.name = 'shop'
include 'app', 'domain', 'common'
```

`app/build.gradle`:

```groovy
plugins {
    id 'application'
}

dependencies {
    implementation project(':domain')
}

application {
    mainClass = 'com.example.shop.Main'
}
```

`domain/build.gradle`:

```groovy
plugins {
    id 'java-library'
}

dependencies {
    api project(':common')
}
```

`common/build.gradle`:

```groovy
plugins {
    id 'java-library'
}
```

Build only `app`:

```bash
./gradlew :app:build
```

Inspect the task graph:

```bash
./gradlew :app:build --dry-run
```

If you want to run tests of all three modules as well:

```bash
./gradlew :common:test :domain:test :app:test
```

The three commands serve three distinct purposes: building `app`'s artifact along with producer inputs; inspecting the task plan; and requesting tests for each module. Choose the command matching the level of verification needed.

## 21. Complete Maven Example

Root `pom.xml`:

```xml
<project>
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example.shop</groupId>
    <artifactId>shop-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>

    <modules>
        <module>common</module>
        <module>domain</module>
        <module>app</module>
    </modules>
</project>
```

`domain/pom.xml` declares a dependency on `common`, and `app/pom.xml` declares a dependency on `domain` with the appropriate group/version.

Build `app` along with upstream dependencies:

```bash
./mvnw -pl app -am clean verify
```

Maven selects the required modules in the reactor, cleans outputs, and runs the lifecycle through `verify` for each selected module. Inspect the reactor summary to confirm which modules were built.

If you only want to view `app`'s dependency tree:

```bash
./mvnw -pl app dependency:tree
```

If you want to build `app` and downstream modules that depend on a recently modified `common` module:

```bash
./mvnw -pl common -amd verify
```

`-amd` is useful when evaluating the impact of a library change on consuming modules. It can pull many downstream modules into the reactor, so inspect the list of selected projects before running on a large build.

## 22. Organizing Build Commands in CI

Pipelines generally do not need to build the entire repository for every change if affected modules can be determined. However, module selection must account for both upstream and downstream dependencies according to verification goals.

Example policy:

| Change Type | Recommended Build Scope |
|---|---|
| Only `app` module changed | Build `app` along with required upstream internal dependencies. |
| `domain` module changed | Build/test `domain` and affected downstream modules such as `app`. |
| `common` module changed | Build/test `common` and downstream modules depending on it. |
| Root build logic or convention plugin changed | May need to configure/build many or all modules since multiple projects are affected. |
| Shared schema/generator changed | Build the generator and every module consuming the generated output. |

In Gradle, project dependencies and the task graph automatically wire producer tasks, though pipelines still need to decide test/verification scope. In Maven, `-am` and `-amd` assist with selecting upstream/downstream modules in the reactor. Be careful with automated module filters: if a consumer is omitted, the pipeline can pass green even when a change breaks that module.

### 22.1. Build Commands Must Be Reproducible

Keep commands and tool versions alongside the pipeline:

```bash
./gradlew :app:build
```

or:

```bash
./mvnw -pl app -am verify
```

CI should use the repository's wrapper, a pinned JDK/toolchain, and explicit profiles/properties. Avoid using different commands locally and in CI without documenting the difference in scope.

## 23. Common Misconceptions

### "Building one module means running only that module's tasks"

Not entirely. The build tool still must produce or resolve required inputs from other modules. Gradle puts producer tasks of project dependencies into the task graph; Maven `-am` adds upstream modules to the reactor.

### "Gradle `:app:build` automatically runs all tests of every upstream project"

No. Gradle typically runs the tasks that produce outputs `app` needs. Upstream test tasks run only when requested via the task graph or pipeline.

### "Maven `-pl app` always builds sibling dependencies"

No. `-pl` selects modules; `-am` is what requests adding the projects that the selected module needs in the reactor. Without `-am`, Maven may pull an artifact already installed in the local repository.

### "Simply listing a module in settings/POM creates dependencies automatically"

No. Including a module makes it part of the build/reactor. Consumers must still declare dependencies on that module for the build tool to understand the usage relationship.

### "Using an internal JAR path is the same as a project dependency"

No. A file dependency does not automatically create a producer task relationship. It can point to a stale or nonexistent file.

### "Dependencies in `dependencyManagement` are built automatically"

No. Maven `dependencyManagement` manages metadata and versions. Dependencies must be declared in `<dependencies>` to be used.

### "Successfully building the target module means all related modules were tested"

No. Inspect the task graph or reactor execution and verify whether test tasks/phases actually ran.

## 24. Practice: Building a Module with Internal Inputs

In a small multi-module project with three modules `app`, `domain`, and `common`, practice the following:

1. Declare all three modules in Gradle settings or a Maven aggregator POM.
2. Declare `app` depending on `domain`, and `domain` depending on `common`.
3. Run a build command targeting `app`: `./gradlew :app:build` or `./mvnw -pl app -am verify`.
4. Observe which modules and tasks are included in the build.
5. Try running Gradle `:app:build --dry-run` to see the required producer tasks.
6. With Maven, try `-pl app` and compare it with `-pl app -am`; check which artifact comes from the local repository and which modules are in the reactor.
7. Modify a class in `common` and rebuild `app` to verify that internal dependencies update from the current checkout.
8. Check whether `domain` and `common` tests ran. If not, explicitly request their test tasks or use the appropriate Maven lifecycle.
9. Add a generated file as an input to the target module and declare the producer/consumer relationship.
10. Run a build from clean outputs to uncover reliance on stale artifacts.

After practicing, answer for yourself:

- What are Gradle project paths and Maven module paths used for?
- Why is a Gradle project dependency better than hard-coding a JAR path within the same build?
- Which upstream tasks does `:app:build` add to the graph, and why does it not necessarily run upstream tests?
- How do `-pl` and `-am` differ?
- Why can `-pl app` use a stale local artifact?
- When is `-amd` needed?
- How do you declare a producer task for a generated input?
- When a dependency is not in the same build/reactor, where does the build tool obtain the artifact?

## 25. Conclusion

Building one module in a multi-module project still requires the internal inputs that module uses. In Gradle, declare project dependencies and request tasks by project path such as `:app:build`; Gradle will place the necessary producer tasks of dependencies into the task graph. In Maven, run from the root aggregator, select the module with `-pl`, and include upstream dependencies with `-am`, for example `./mvnw -pl app -am verify`.

Distinguish tasks that produce outputs from test tasks in upstream modules: a Gradle project dependency does not automatically run all tests of every depended-upon module. A Maven reactor with `-am verify` can run the lifecycle through `verify` for added modules. For generated files or custom inputs, explicitly declare the producer, output, and consumer input so clean builds on both developer machines and CI remain reproducible. Inspecting the task graph or reactor summary confirms that the build selected the right modules and inputs.
