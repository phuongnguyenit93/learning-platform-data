# Identifying Source Code, Resources, and Configuration as Build Inputs

A build can only produce reliable results when Gradle knows which data participates in creating those results. For a Java project, this data typically includes source code, resources, configuration files, dependencies, tool versions, and certain environment values. If an input is missed, the build may fail to re-run when data changes, produce stale artifacts, or yield different results between a developer's machine and CI.

Therefore, before optimizing a build or writing a custom task, it is necessary to properly identify **build inputs**. These are the data that affect how Gradle configures the build, executes tasks, or produces artifacts. Each type of input has a different location, role, and tracking mechanism.

## 1. What Are Build Inputs?

Build inputs are the data that the build process reads or uses to decide what work needs to be performed and to produce outputs. They can be divided into two broad groups:

- **Build configuration inputs:** affect how Gradle configures the project, registers tasks, constructs the task graph, and selects plugins, dependencies, toolchains, or build rules.
- **Task inputs:** data that a specific task reads to perform its work and produce outputs.

The two groups are related, though not entirely identical. For example, `build.gradle` can configure the `compileJava` task, source sets, and dependencies. That is a configuration input. The `.java` files in the source directory are direct inputs of the compilation task. Gradle needs to track both configuration and source data to determine what the build must do.

A simple example:

```text
Java source code ─────────────┐
Resources ────────────────────┤
Dependencies ─────────────────┤
JDK / compiler options ───────┼──> Gradle tasks ───> class files / JAR
Build scripts / properties ───┤
Gradle and plugin versions ───┘
```

Inputs are not just files located inside `src/`. A configuration value, a declared dependency, a JDK version, or an environment variable can also affect the build result.

## 2. Source Code as a Direct Input to Compilation

In a typical Java project, main source code resides in `src/main/java`, while test source code resides in `src/test/java`.

```text
project/
├── src/
│   ├── main/
│   │   └── java/
│   │       └── com/example/
│   │           └── App.java
│   └── test/
│       └── java/
│           └── com/example/
│               └── AppTest.java
├── build.gradle
└── settings.gradle
```

The Java Plugin creates default source sets:

- `main` contains the source code and resources used to build the main application or library.
- `test` contains the source code and resources for testing, while using the appropriate outputs and dependencies of the main source set.

The `.java` files in a source directory are inputs to the corresponding compilation task. When a source file changes, Gradle can determine that the compilation task needs to re-run. With incremental compilation, the compiler and Gradle can limit the scope of recompilation depending on the kind of change and relationships between classes.

Not every file in a repository is Java source code. Markdown, images, application configuration files, or SQL are usually resources or other data. Placing files in the right source directory helps plugins apply the appropriate processing.

### Custom Source Sets

A project may have additional source code for integration tests, internal tools, or an application variant. In that case, the team can define a separate source set rather than placing every file into `src/main/java`.

Groovy DSL example:

```groovy
sourceSets {
    integrationTest {
        java.srcDir 'src/integrationTest/java'
        resources.srcDir 'src/integrationTest/resources'
        compileClasspath += sourceSets.main.output
        runtimeClasspath += output + compileClasspath
    }
}
```

This configuration declares a source set named `integrationTest` with its own source and resource locations. The corresponding compilation, resource processing, and classpath configurations are created according to the Java Plugin's conventions. Projects typically also need to configure dependencies and a test task to execute this source set.

When identifying source code, inspect the project's actual source sets. Do not assume all source code lives in the two default directories if the build has extended the structure.

## 3. Resources as Parallel Inputs Alongside Source Code

Resources are files that the application needs to use at runtime or build time, but which are not compiled like Java code. Examples include:

- `application.yml`, `application.properties`, and default configuration files packaged with the application.
- `.sql` files used to initialize schemas or seed data.
- HTML templates, email templates, and content files.
- Images, fonts, icons, JSON, or XML files.
- Metadata files and other resources that the application reads at runtime.

With the Java Plugin, main resources typically live in `src/main/resources`, and test resources live in `src/test/resources`.

```text
src/
├── main/
│   ├── java/
│   └── resources/
│       ├── application.yml
│       ├── schema.sql
│       └── templates/
│           └── welcome.html
└── test/
    ├── java/
    └── resources/
        └── fixtures/
            └── sample.json
```

The `processResources` task processes and copies the resources of the main source set to its corresponding output; `processTestResources` does the same for test resources. When packaging a JAR, main resources are typically included in the archive alongside class files.

For example, if `application.yml` changes but the packaging task does not recognize that file as an input, the application may continue to be packaged with stale configuration. For standard source sets, the Java Plugin already wires the necessary relationships between resource processing and downstream tasks that consume its output. For custom tasks or custom source sets, the build author must ensure that the proper file collections and input/output relationships are declared.

### Filtered or Transformed Resources

Some projects substitute placeholders in resources during the build, such as injecting the application version into a metadata file. In that case, both the original file and the replacement values affect the output.

Example:

```groovy
tasks.named('processResources') {
    filesMatching('build-info.properties') {
        expand(version: project.version)
    }
}
```

In this example, both the contents of `build-info.properties` and the value of `project.version` affect the processed file. If filtering is used, identify which values actually alter the output and ensure they are provided consistently and transparently. Never place passwords or tokens into packaged resources.

## 4. Build Configuration Files Determine How Gradle Works

Build configuration files are not necessarily included in the JAR, but they can alter the task graph or task outputs. This is a critical group of configuration inputs.

### `settings.gradle` or `settings.gradle.kts`

The settings file defines the build structure, the root project name, subprojects, and build-level settings such as plugin management and plugin repositories.

Example:

```groovy
rootProject.name = 'inventory-system'

include 'inventory-api'
include 'inventory-core'
```

If included projects or the build layout change, Gradle may configure a different set of projects and relationships. Therefore, the settings file is a configuration input for the entire build.

### `build.gradle` or `build.gradle.kts`

Build scripts declare plugins, dependencies, repositories, source sets, tasks, compiler options, and many other rules.

```groovy
plugins {
    id 'java'
}

group = 'com.example'
version = '1.2.0'

repositories {
    mavenCentral()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
}

tasks.named('test') {
    useJUnitPlatform()
}
```

Changing plugins, dependency versions, compiler options, or test configuration can change the task graph, classpath, or build results. Build scripts and applied scripts/plugins should be managed as configuration code that affects the build.

### `gradle.properties`

This file can contain Gradle properties or project properties, for example:

```properties
org.gradle.parallel=true
org.gradle.caching=true
org.gradle.jvmargs=-Xmx2g
appProfile=local
```

Properties can affect performance, configuration behavior, or build logic if build scripts read them. Distinguish between properties that control Gradle itself and project properties read by build scripts. A value only affects a task's output when the relevant task or configuration actually reads that value.

Do not place passwords, access tokens, or secrets directly into a committed `gradle.properties`. Use an appropriate secret management mechanism for developer machines or CI.

### Version Catalogs and Dependency Configuration

A version catalog is typically stored in `gradle/libs.versions.toml`. It centralizes plugin and dependency aliases so build scripts can reference them consistently.

```toml
[versions]
junit = "5.10.2"

[libraries]
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
```

When the version catalog changes, the selected dependencies or plugins may change. Dependency lockfiles and dependency verification metadata (if used by the project) are also important inputs for determining locked versions and verifying downloaded artifacts.

## 5. Dependencies and Repositories Also Affect the Build

Source code often references classes from external libraries. Those libraries are declared in dependency configurations and resolved by Gradle from repositories.

```groovy
repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.springframework:spring-context:6.1.8'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
}
```

Dependencies affect the compiler, runtime, and test classpaths. Changing a version can change available APIs, library behavior, or packaged contents.

When inspecting dependencies, check:

- Dependency coordinates such as group, artifact, and version.
- The configuration in which the dependency is declared, such as `implementation`, `runtimeOnly`, or `testImplementation`.
- The repositories used to resolve dependencies.
- Transitive dependencies pulled in by other libraries.
- Version catalogs, dependency constraints, lockfiles, and verification metadata if present.

A dynamic version declaration such as `1.+` or `latest.release` can resolve to different versions at different times. This makes builds difficult to reproduce. For builds requiring stability, use explicit deterministic versions and consider dependency locking and dependency verification.

Repository URLs and the state of external services can affect dependency resolution. However, once a dependency has been resolved and cached, Gradle may not need to download it again on every build. The dependency download cache is not a substitute for declaring versions and verifying dependency origins.

## 6. Tool Versions and the Build Environment

Even when source code and configuration are identical, build results can still differ if different tool versions or environments are used.

Components that commonly need to be identified include:

- **Gradle Wrapper:** `gradlew`, `gradlew.bat`, and `gradle/wrapper/gradle-wrapper.properties` determine how the project selects its Gradle version.
- **JDK / Java toolchain:** the Java version used to run Gradle and the compiler/runtime version selected for tasks.
- **Plugin versions:** Gradle plugins can change how tasks, compilation, packaging, or verification are configured.
- **Compiler options:** source/target compatibility, release level, encoding, and compiler flags.
- **Operating system and external tools:** can affect tasks that invoke native executables, shell scripts, Docker, or resource-processing tools.

Example Java toolchain configuration:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

Toolchains allow a project to explicitly declare the Java version required for compatible Java tasks. This does not mean every operation in the build runs in the same JVM or on the same OS; plugins and external tools may have their own requirements.

To keep builds more consistent between local machines and CI, commit the Gradle Wrapper, pin plugin and dependency versions appropriately, and declare a toolchain. At the same time, document any external tools required in the build environment.

## 7. Environment Variables and Command-Line Parameters

Build scripts can read project properties, system properties, or environment variables. For example:

```groovy
def targetEnvironment = providers.gradleProperty('targetEnvironment')
    .orElse('local')

tasks.register('printTargetEnvironment') {
    inputs.property('targetEnvironment', targetEnvironment)
    doLast {
        println "Target environment: ${targetEnvironment.get()}"
    }
}
```

A value can be passed at execution time:

```bash
./gradlew printTargetEnvironment -PtargetEnvironment=staging
```

If a property changes output content, the task must declare that property as an input. If a build script reads an environment variable to choose configuration, clearly identify which build configuration or task output that variable affects.

Example of reading an environment variable:

```groovy
def deploymentRegion = providers.environmentVariable('DEPLOYMENT_REGION')
    .orElse('local')
```

Avoid reading environment variables ad hoc inside a task action without modeling them as inputs. When data affects output without being declared, Gradle may treat stale output as still valid even though the actual value has changed.

Credentials are a special case that must be handled carefully. Tokens and passwords typically only grant access to repositories or services; they should not be written to logs, artifacts, shared caches, or build files. If a secret actually alters output content, reconsider the design to avoid making output depend on secrets. For upload operations, credentials are usually needed for authentication, but secret values should never become published data.

## 8. Distinguishing Configuration Inputs from Task Inputs

To know whether a change can trigger a rebuild, determine which layer the change affects.

| Data | Typical role | Example |
|---|---|---|
| `settings.gradle` | Build configuration input | Project includes, plugin management |
| `build.gradle` | Project and task configuration input | Plugins, dependencies, task configuration |
| `gradle.properties` | Gradle/project configuration | Project properties, JVM args |
| `src/main/java/**/*.java` | Compilation task input | Main Java classes |
| `src/main/resources/**` | Resource processing task input | YAML, SQL, templates |
| `src/test/java/**/*.java` | Test compilation task input | Unit tests, integration tests if in source set |
| Resolved dependencies | Classpath/runtime input | JARs from a Maven repository |
| Java toolchain | Task execution tool configuration | JDK 21 |
| Project property used by a task | Task value input | `-PtargetEnvironment=staging` |
| Environment variable used by a task | Environment input | `DEPLOYMENT_REGION` |

Not every configuration file needs to be manually added to `inputs` on every task. Standard Gradle plugins already declare inputs and outputs for the tasks they manage. Custom task authors must declare the data that the task action actually reads. For build configuration, Gradle also has mechanisms that track configuration files and scripts to decide when the build needs to be reconfigured.

An important pitfall to avoid is confusing "a file exists in the repository" with "the file is an input to every task." For instance, a README may sit in the repository without affecting `compileJava`. If a documentation-generation task reads the README, then the README is an input to that documentation task.

## 9. Declaring Inputs for Custom Tasks

When writing a custom task, clearly describe the data the task reads using appropriate properties. Gradle uses this information for task up-to-date checks, incremental builds, and the build cache when other conditions are also met.

Example of a task that generates a list of resource names from a directory:

```groovy
abstract class ListResourcesTask extends DefaultTask {
    @InputDirectory
    @PathSensitive(PathSensitivity.RELATIVE)
    abstract DirectoryProperty getResourceDirectory()

    @Input
    abstract Property<String> getApplicationName()

    @OutputFile
    abstract RegularFileProperty getOutputFile()

    @TaskAction
    void generate() {
        def directory = resourceDirectory.get().asFile
        def output = outputFile.get().asFile
        output.parentFile.mkdirs()

        def names = []
        directory.eachFileRecurse { file ->
            if (file.isFile()) {
                names << directory.toPath()
                    .relativize(file.toPath())
                    .toString()
            }
        }
        names.sort()

        output.text = "${applicationName.get()}\n" + names.join('\n')
    }
}

tasks.register('listMainResources', ListResourcesTask) {
    resourceDirectory.set(layout.projectDirectory.dir('src/main/resources'))
    applicationName.set('inventory-service')
    outputFile.set(layout.buildDirectory.file('reports/main-resources.txt'))
}
```

In this example:

- The resources directory is a directory input.
- `applicationName` is a scalar value input.
- The report file is the task output.
- If the application name or directory contents change, Gradle has the information needed to determine that the task must re-run.

This example illustrates how to model inputs and outputs; in real builds, prefer appropriate Gradle APIs to avoid reading arbitrary project state inside a task action. For cacheable tasks, ensure the action is deterministic, declare all inputs and outputs, and satisfy cacheability requirements.

Common annotations:

| Annotation / property | Purpose |
|---|---|
| `@Input` | Scalar value affecting the output |
| `@InputFile` | A single input file |
| `@InputFiles` | A collection of input files |
| `@InputDirectory` | An input directory |
| `@Classpath` | Classpath file collection, with classpath-appropriate normalization |
| `@CompileClasspath` | Input classpath normalized for compilation purposes |
| `@Nested` | Nested group of properties with declared inputs |
| `@OutputFile` | A single output file |
| `@OutputDirectory` | An output directory |

Choose annotations based on the nature of the data. Never declare an output directory as an input just to force a task to run; accurately describe the data flow and relationships between tasks.

## 10. Implicit Inputs and the Consequences of Missing Declarations

An **implicit (undeclared) input** is data a task uses that Gradle does not know about or properly track. Examples:

- A task reads a JSON file via a hardcoded path in its action without declaring it as an input.
- A task calls `System.getenv('APP_VERSION')` to write a version into the output without declaring that value.
- A task runs an external tool whose version changes without the build controlling the tool version.
- A task downloads the latest data from an unpinned URL without verifying a checksum or version.
- A task depends on the current working directory, system clock, or machine locale without modeling its effect.

When an implicit input changes, Gradle may fail to recognize that the output needs to be regenerated. This causes symptoms such as:

- The build reports `UP-TO-DATE` even though the output should have changed.
- A local machine produces a different artifact than CI from the same commit.
- The build cache returns output incompatible with the current environment or data.
- A build step only works when someone remembers to run a manual step beforehand.

Not every environmental factor needs to be fed into every task. Only data that genuinely affects a task's result is an input to that task. However, whenever a value affects the output, it must be declared or controlled through an appropriate mechanism.

## 11. Building Reproducible Builds

A reproducible build aims to ensure that the same controlled set of inputs produces equivalent results regardless of which machine runs the build across supported environments.

Practices that help achieve this goal include:

1. Use the Gradle Wrapper to standardize the Gradle version.
2. Explicitly declare the Java toolchain and plugin versions.
3. Use deterministic dependency versions; consider dependency locking and verification.
4. Commit build scripts, version catalogs, and required configuration metadata.
5. Place source code and resources in proper source sets; avoid undeclared dependencies on files outside the repository.
6. Fully declare inputs and outputs for custom tasks.
7. Avoid relying on time-varying data or local machine state unless intentional.
8. Control encoding, locale, timezone, and external tools when they can affect outputs.
9. Never write credentials into source code, artifacts, or logs.
10. Verify outputs on CI in a well-defined environment.

Reproducibility is not just running the same command again. It requires identifying and controlling the dataset that affects the outcome. If a dependency or external tool is silently updated, two builds can differ even though the source code has not changed.

## 12. Tracing Inputs When Build Results Are Unexpected

When an artifact does not reflect the latest changes, or a CI build differs from a local build, trace the data systematically:

1. Identify the task producing the wrong output, such as `compileJava`, `processResources`, custom code generation, or `jar`.
2. List the files, values, and dependencies that the task reads.
3. Check which data changed since the previous build.
4. Confirm that the task/plugin properly declares those data items as inputs.
5. Inspect relevant build scripts, source sets, toolchains, dependency resolution, and environment variables.
6. Use `--info` or `--scan` (if permitted by your organization) to understand why a task ran, was skipped, or was loaded from cache.
7. Re-run the task under controlled conditions and inspect the generated output.

Typical scenarios:

| Scenario | Inputs to inspect |
|---|---|
| Edited Java file but class files did not change | Source directory, source set, compile task, and incremental state |
| Edited `application.yml` but JAR still contains old config | `src/main/resources`, `processResources`, resource filtering, and packaging task |
| Changed dependency but outcome is unexpected | Dependency configuration, version catalog, lockfile, repositories, and resolved classpath |
| CI uses a different JDK than local machine | Gradle Wrapper, Java toolchain, and CI environment |
| Changed `-PtargetEnvironment` but report did not change | Whether the property is read and declared as an input on the report task |
| Task stays `UP-TO-DATE` even when config file changed | Whether the config file is declared as an input on the custom task |

Running `./gradlew tasks --all` helps identify tasks; `./gradlew <task> --info` provides additional execution details; `--dry-run` shows the task graph without running actions. These commands assist diagnosis, but you still need to read the configuration and inspect outputs to pinpoint missing inputs.

## 13. A Workflow for Identifying Inputs in a Java Project

When onboarding onto a project or designing a new build, you can map out inputs step by step:

1. **Survey the directory layout:** locate `src/main/java`, `src/main/resources`, `src/test/java`, `src/test/resources`, and any custom source sets.
2. **Read settings and build scripts:** identify projects, plugins, tasks, dependencies, repositories, and compiler options.
3. **Read Gradle configuration:** check the Wrapper, `gradle.properties`, version catalog, lockfiles, and verification metadata.
4. **Identify tooling:** Gradle version, JDK/toolchain, and external tools invoked during the build.
5. **Find environment data:** project properties, system properties, and environment variables used in configuration or task actions.
6. **Inspect task by task:** determine what data each task reads, what outputs it produces, and how downstream tasks consume those outputs.
7. **Check for implicit inputs:** look for hardcoded paths, direct file reads, network requests, system time, and undeclared machine state.
8. **Document sources and controls:** record data locations, owners, versions or checksums if needed, and how they are supplied consistently for local and CI builds.

A simple input inventory table might look like this:

| Category | Example | Where declared/controlled | Affected task or phase |
|---|---|---|---|
| Main source code | `src/main/java` | `main` source set | `compileJava` |
| Main resources | `src/main/resources` | `main` source set | `processResources`, `jar` |
| Test source code | `src/test/java` | `test` source set | `compileTestJava`, `test` |
| Test resources | `src/test/resources` | `test` source set | `processTestResources`, `test` |
| Dependencies | Maven coordinates | `dependencies`, repositories, lockfile | Compile, test, runtime, package |
| Build configuration | Settings, build scripts, properties | Gradle configuration | Build configuration and multiple tasks |
| Toolchain | JDK/Gradle/plugin versions | Wrapper, plugin DSL, Java toolchain | Compile, test, plugin tasks |
| Environment | Project properties, environment | CI variables or local config | Tasks that actually read the values |

## 14. Key Principles to Remember

Source code, resources, and configuration can all be build inputs, but they enter the build at different layers. Java code is typically processed by the compiler; resources are typically copied or filtered; build scripts and settings govern how Gradle configures projects and tasks; dependencies supply the classpath; toolchains and environment settings determine the tools and execution conditions.

Whenever a task reads additional data on its own, that data must be modeled as an appropriate input. Whenever one task produces data for another task, connect the output and input through Gradle's mechanisms so the relationship is explicit. Properly identifying inputs enables Gradle to know when work must re-run, supports incremental builds and build caching, and makes results between developer machines and CI far more consistent.
