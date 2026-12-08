# Self-Assessing Your Ability to Read and Explain an Unfamiliar Build Project

When taking over a Gradle repository you have never worked with, the first goal is not to memorize every file or run every task right away. The goal is to construct an accurate enough mental model of how the project is configured, how dependencies flow across projects, which tasks produce outputs, and which commands are used in CI.

A capable build reader can answer practical questions:

- Is this a single Gradle build or a multi-project build?
- Which Gradle and JVM versions are required?
- Where do plugins and build logic come from?
- Which source sets, dependencies, and variants form the compile/runtime classpaths?
- Which steps make up the task graph of the primary build command?
- Where are outputs created and which task owns those outputs?
- How are testing, packaging, publishing, and deployment organized?
- Which conclusions have been confirmed by files or commands, and which points remain hypotheses?

This lesson presents a practical method for reading an unfamiliar build project, from orienting in the repository to explaining the entire build flow with evidence. At the end is a simulated exercise and a self-assessment rubric to identify solid skills and areas needing practice.

## 1. Reading a Build as a Layered System

A Gradle project often has multiple configuration layers. Reading files in random order makes it easy to miss relationships between them.

Investigation can be broken into layers:

1. **Entry point:** Wrapper, Gradle version, JVM, and build commands.
2. **Build structure:** settings, root project, subprojects, and included builds.
3. **Build logic:** plugins, convention plugins, version catalogs, and `buildSrc`.
4. **Project model:** source sets, configurations, dependencies, and variants.
5. **Task model:** task registrations, task graph, inputs/outputs, and ordering.
6. **Deliverables:** classes, JAR/WAR, distributions, reports, and publications.
7. **Automation:** CI workflows, caches, artifact handoffs, and release processes.

~~~text
Developer / CI command
         |
         v
Gradle Wrapper + JVM
         |
         v
Settings and build structure
         |
         v
Plugins and convention build logic
         |
         v
Projects, source sets, configurations
         |
         v
Dependency and variant resolution
         |
         v
Task graph
         |
         v
Task inputs --> Task actions --> Task outputs
         |
         v
Tests / archives / reports / publications
         |
         v
CI artifacts and release
~~~

Each layer answers a set of questions. For example, `settings` tells which projects belong to the build; build scripts and plugins configure projects; dependency declarations shape classpaths; the task graph shows selected steps; task outputs and publications define final products.

Do not infer the entire build from a single `build.gradle` file. Build logic may reside in settings, convention plugins, included builds, or external plugins.

## 2. Starting from the Repository and Wrapper

Before reading detailed logic, identify the repository root and files directing how the build runs.

Common indicators:

~~~text
repository/
  gradlew
  gradlew.bat
  gradle/
    wrapper/
      gradle-wrapper.jar
      gradle-wrapper.properties
  settings.gradle
  build.gradle
  gradle.properties
  gradle/
    libs.versions.toml
~~~

Not every repository has all of the files above. Kotlin DSL uses `settings.gradle.kts` and `build.gradle.kts`. Some projects lack a version catalog or root build script.

### The Wrapper Tells Which Gradle Distribution Is Selected

Open `gradle/wrapper/gradle-wrapper.properties` and locate `distributionUrl`.

Example:

~~~~properties
distributionUrl=https\://services.gradle.org/distributions/gradle-8.10.2-bin.zip
~~~~

This value tells which Gradle distribution the Wrapper uses. It is critical evidence when reading plugin APIs, syntax, and compatibility.

Prefer the Wrapper when running repository builds:

~~~~shell
./gradlew --version
~~~~

On Windows:

~~~~powershell
.\gradlew.bat --version
~~~~

The output identifies the Gradle version and actual JVM used for that run. Do not assume a globally installed Gradle version matches the project's version.

### Distinguishing the Wrapper from the JVM

The Wrapper selects the Gradle distribution. The JVM running Gradle must satisfy that Gradle version's requirements. A Java toolchain can select a different JDK for compiling or testing.

When reading a project, record separately:

- Gradle Wrapper version.
- JVM running the Gradle daemon.
- Java toolchain configured for compile/test.
- Minimum JDK the project claims to support.
- JVM used by the IDE or CI runner.

A single Java version line in the terminal does not prove Gradle uses the same JDK. Check Wrapper output and relevant configuration.

### Do Not Run the Build Before Understanding the Environment

If the project requires credentials, services, or internal properties, a full build command might fail due to missing environment conditions. First read the `README` or repository instructions, then choose appropriate inspection commands.

## 3. Identifying the Root Project and Build Structure

The `settings.gradle` or `settings.gradle.kts` file is the starting point for understanding which projects belong to the build.

Example:

~~~~groovy
rootProject.name = 'commerce-platform'

include 'domain'
include 'service'
include 'application'
include 'integration-tests'
~~~~

Directory layout might correspond as:

~~~~text
commerce-platform/
  settings.gradle
  build.gradle
  domain/
    build.gradle
  service/
    build.gradle
  application/
    build.gradle
  integration-tests/
    build.gradle
~~~~

From here, initial hypotheses can be formed:

- `domain` holds core models or APIs.
- `service` depends on `domain`.
- `application` combines components to run the application.
- `integration-tests` tests integration.

However, project names do not prove actual responsibilities. Confirm via build scripts, source trees, dependency declarations, and tasks.

### Using the projects Command

~~~~shell
./gradlew projects
~~~~

This command lists the root project and subprojects recognized by Gradle. It is useful when directories do not directly reflect project paths or settings use custom `projectDir` mappings.

For example, settings might map:

~~~~groovy
include 'domain'
project(':domain').projectDir = file('modules/core-domain')
~~~~

The project path is `:domain`, even though the actual directory is `modules/core-domain`.

### Included Builds and Composite Builds

Settings can include another build:

~~~~groovy
includeBuild('build-logic')
~~~~

An included build has its own lifecycle and settings. It is commonly used to develop convention plugins or shared build logic.

When seeing `includeBuild`, determine:

- Path of the included build.
- Purpose of that build.
- Whether it provides plugins, dependency substitutions, or components.
- Whether it is used in the main build or only in plugin management.

Do not confuse an included build with a subproject. Subprojects belong to the same Gradle build; an included build is a separate build connected to the current build.

### Building a Project Map

After reading settings and checking `projects` output, create a temporary table:

| Project path | Directory | Expected Role | Evidence to Find |
|---|---|---|---|
| `:domain` | `domain/` | Core API/model | Plugins, sources, public types |
| `:service` | `service/` | Business logic | Dependency on domain, tasks |
| `:application` | `application/` | Runnable application | Application plugin, main class |
| `:integration-tests` | `integration-tests/` | Integration testing | Test source sets, runtime dependencies |

This map guides reading, not final conclusions.

## 4. Finding Shared Build Logic

In large projects, individual module `build.gradle` files can be very short because most logic lives in plugins or convention plugins.

Places to look:

- `buildSrc/`
- `build-logic/`
- `gradle/`
- `settings.gradle(.kts)`
- `pluginManagement` in settings
- `plugins` block in each project
- Included builds declared in settings

### buildSrc

`buildSrc` is a special build automatically recognized by Gradle to supply build logic to the main build. It can contain plugins, task types, extensions, and helper code.

Example:

~~~~text
buildSrc/
  build.gradle.kts
  src/
    main/
      kotlin/
        JavaLibraryConventionPlugin.kt
~~~~

If a project uses:

~~~~kotlin
plugins {
    id("acme.java-library")
}
~~~~

yet that plugin is absent from the plugin portal or plugin repositories, look inside `buildSrc` or included builds.

### Convention Plugins

Convention plugins encapsulate shared configuration, such as:

- Java toolchain and compiler options.
- Test frameworks.
- Dependency constraints.
- Checkstyle or static analysis.
- Publication metadata.
- Source set conventions.
- Cache or reproducibility settings.

Example convention plugin:

~~~~kotlin
class AcmeJavaLibraryPlugin : Plugin<Project> {
    override fun apply(project: Project) {
        project.pluginManager.apply("java-library")

        project.extensions.configure<JavaPluginExtension> {
            toolchain.languageVersion.set(
                JavaLanguageVersion.of(21)
            )
        }

        project.tasks.withType<JavaCompile>().configureEach {
            options.encoding = "UTF-8"
        }
    }
}
~~~~

When a project applies this plugin, part of the configuration does not reside in the project's `build.gradle`. Therefore, explaining compile behavior requires tracing into the plugin implementation.

### Version Catalog

`gradle/libs.versions.toml` can centralize versions and dependency aliases.

Example:

~~~~toml
[versions]
junit = "5.11.0"
slf4j = "2.0.16"

[libraries]
junit-jupiter = { module = "org.junit.jupiter:junit-jupiter", version.ref = "junit" }
slf4j-api = { module = "org.slf4j:slf4j-api", version.ref = "slf4j" }

[plugins]
spring-boot = { id = "org.springframework.boot", version = "3.3.5" }
~~~~

Build scripts can use aliases:

~~~~kotlin
dependencies {
    testImplementation(libs.junit.jupiter)
    implementation(libs.slf4j.api)
}
~~~~

When seeing an alias, trace back to the version catalog to determine actual coordinates and versions. If versions are managed via platforms, constraints, or plugin logic, continue tracing to those sources.

### Finding Where Versions Are Configured

Not every version resides in `libs.versions.toml`. Also check:

- Plugin versions in settings or `plugins` blocks.
- `gradle.properties`.
- Build logic conventions.
- Platforms/BOMs.
- Dependency constraints.
- Dependency locking files.
- Versions passed from CI via `-P` or environment variables.

The goal is identifying the final resolved version, not merely stopping at the first version string spotted.

## 5. Reading Plugins to Understand Each Project's Capabilities

Plugins shape many parts of the project model and lifecycle tasks.

Common plugins:

| Plugin | What It Usually Provides |
|---|---|
| `java` | Java source sets, compile/test/JAR tasks |
| `java-library` | Java library component and `api`/`implementation` configurations |
| `application` | Main class configuration and distribution/application tasks |
| `war` | WAR packaging |
| `maven-publish` | Publications and publish tasks |
| `java-gradle-plugin` | Gradle plugin development structure |
| `jacoco` | Coverage instrumentation/report tasks |
| `checkstyle` | Static analysis tasks |
| `org.springframework.boot` | Spring Boot packaging and boot tasks |
| `base` | Lifecycle tasks such as `clean`, `assemble`, `check` |

Third-party plugins can add their own extensions, configurations, and tasks.

### Distinguishing Directly Applied Plugins from Convention-Applied Plugins

Example:

~~~~kotlin
plugins {
    id("acme.java-library")
}
~~~~

The project does not write `id("java-library")`, yet the convention plugin may apply it. Then tasks `compileJava`, `test`, and `jar` still appear.

To understand the project, read the convention plugin's implementation or corresponding internal docs. Do not conclude a project lacks the Java plugin just because `build.gradle` does not declare it directly.

### Finding Plugin Resolution

The Plugin DSL can use repositories configured in settings:

~~~~kotlin
pluginManagement {
    repositories {
        gradlePluginPortal()
        mavenCentral()
    }
}
~~~~

If a plugin is not found, inspect `pluginManagement` and versions first. Project dependency repositories do not automatically substitute for plugin repositories.

## 6. Reading Source Trees and Source Sets

After understanding project structure and plugins, determine where code is compiled from.

With the Java plugin, the default layout is usually:

~~~~text
src/
  main/
    java/
    resources/
  test/
    java/
    resources/
~~~~

Additional source sets can be created:

~~~~text
src/
  integrationTest/
    java/
    resources/
  functionalTest/
    java/
    resources/
~~~~

Source sets affect compile tasks, runtime classpaths, and output directories.

### Default Source Sets

| Source Set | Sources | Common Tasks |
|---|---|---|
| `main` | `src/main/java`, `src/main/resources` | `compileJava`, `processResources`, `classes` |
| `test` | `src/test/java`, `src/test/resources` | `compileTestJava`, `processTestResources`, `testClasses`, `test` |

Names and tasks can vary by plugin or custom configuration.

### Additional Source Sets

A project can declare integration tests:

~~~~groovy
sourceSets {
    integrationTest {
        java.srcDir 'src/integrationTest/java'
        resources.srcDir 'src/integrationTest/resources'

        compileClasspath += sourceSets.main.output
        runtimeClasspath += output + compileClasspath
    }
}
~~~~

This is only part of configuring a source set. To run integration tests properly, the project also needs dependency configurations, a `Test` task, and corresponding lifecycle wiring.

When reading an additional source set, look for:

- Source directories.
- Compile classpath.
- Runtime classpath.
- Dependency configurations.
- Generated compile/test tasks.
- Which tasks attach to `check` or `build`.
- Output directories and report locations.

### Generated Sources

Source code may be produced by generator tasks instead of sitting in the repository.

Look for:

- `sourceSets` or `java.srcDir`.
- Generator's `outputDirectory`.
- `TaskProvider` outputs wired into source sets.
- Annotation processors.
- Code generation plugins.
- `build/generated` directory.

If generated sources reside inside the build directory, find the task creating them. Do not assume files pre-exist in the checkout.

## 7. Understanding Dependency Configurations

Dependency declarations are only the starting point. You must know whether a dependency serves compile, runtime, test, or another purpose.

With the Java Library plugin, common configurations include:

| Configuration | General Role |
|---|---|
| `api` | Dependency belonging to the API published to consumers |
| `implementation` | Dependency serving implementation |
| `compileOnly` | Needed at compile time yet excluded from runtime classpath normally |
| `runtimeOnly` | Needed only at runtime |
| `testImplementation` | Dependency for test compile/runtime |
| `testRuntimeOnly` | Dependency needed only when running tests |
| `annotationProcessor` | Processor running during compilation |

Example:

~~~~kotlin
dependencies {
    api(project(":domain-api"))
    implementation(libs.slf4j.api)
    runtimeOnly(libs.postgresql)
    testImplementation(libs.junit.jupiter)
}
~~~~

To explain classpaths, know the exact configuration rather than just reading library names.

### api and implementation

If a library's public API uses types from another dependency, that dependency may need declaring with `api`. `implementation` is for internal dependencies that consumers do not need to see on their compile API.

Choosing configurations affects both consumer compilation and publication metadata.

### Dependency Graph

Use:

~~~~shell
./gradlew :application:dependencies --configuration runtimeClasspath
~~~~

Or:

~~~~shell
./gradlew :application:dependencies --configuration compileClasspath
~~~~

The `dependencies` command shows the dependency tree of the selected configuration.

When needing to understand why a version was selected:

~~~~shell
./gradlew :application:dependencyInsight --dependency jackson-databind --configuration runtimeClasspath
~~~~

Dependency insight can reveal:

- Where the dependency is requested from.
- Which version was selected.
- Conflict resolution.
- Influencing constraints or rules.
- Why a version was upgraded or downgraded.

Do not dump the entire dependency graph upfront. Pick the configuration relevant to the question being investigated.

### Project Dependencies

In multi-project builds:

~~~~kotlin
dependencies {
    implementation(project(":domain"))
}
~~~~

This creates a component relationship between consumer and producer projects. Gradle picks the matching variant and wires tasks needed to build component outputs.

A project dependency differs from directly calling another project's task or reading files out of another project's build directory.

## 8. Understanding Variants and Attributes at the Needed Level

Gradle components can expose multiple variants. Each variant describes how the component is used, such as compile or runtime, along with attributes and artifacts.

Common attributes:

- Usage: `java-api` or `java-runtime`.
- Category: `library`, `platform`, `documentation`.
- LibraryElements: `jar`, `classes`, or other forms.
- Target JVM version.
- Bundling or custom attributes.

For example, a Java library project can provide an API variant and a runtime variant. Compile consumers pick the API variant; runtime picks the runtime variant.

If encountering a "no matching variant" error, inspect both consumer and producer sides:

1. Which attributes does the consumer configuration request?
2. Which variants does the producer have?
3. Which attributes are incompatible?
4. Does the target JVM match?
5. Is the consumer requesting a library, platform, or documentation?

Do not resolve a variant mismatch by immediately adding a raw JAR file path. Doing so bypasses component metadata and dependency semantics.

## 9. Reading the Task Model and Task Graph

After understanding projects, plugins, source sets, and dependencies, determine what graph the main build command constructs.

List tasks:

~~~~shell
./gradlew :application:tasks --all
~~~~

Inspect task info:

~~~~shell
./gradlew help --task test
~~~~

View planned graph:

~~~~shell
./gradlew :application:build --dry-run
~~~~

The task graph is built from requested tasks and their dependencies. Registering a task does not mean the task always runs.

### Key Task Relationships

| Mechanism | Meaning |
|---|---|
| `dependsOn` | Adds producer/prerequisite task to graph |
| Output Provider wired to input | Consumer receives data and can infer producer |
| `mustRunAfter` | Constrains order only when both tasks are selected |
| `shouldRunAfter` | Ordering hint, can be ignored |
| `finalizedBy` | Adds finalizer task after finalized task |
| `builtBy` | Attaches producer to file collection |

One of the key questions when reading a build is: if invoking the final task directly, does Gradle automatically pull input-producing steps into the graph?

If the answer relies on developers running another shell command beforehand, the build model may not fully describe its relationships.

### Lifecycle Tasks

With the Java plugin, tasks like `check`, `assemble`, and `build` aggregate multiple steps:

- `check` usually aggregates verification steps.
- `assemble` aggregates artifacts.
- `build` combines verification and `assemble`.
- `clean` deletes project build outputs.

Projects can attach custom tasks to lifecycles:

~~~~groovy
tasks.named('check') {
    dependsOn tasks.named('verifySchema')
}
~~~~

When seeing a custom task, check whether it is wired into a lifecycle or only runs when invoked directly.

### Reading Task Outputs

Look for annotations or configurations:

- `@Input`, `@InputFile`, `@InputFiles`, `@InputDirectory`.
- `@OutputFile`, `@OutputDirectory`.
- Task output properties.
- Provider wiring.
- `builtBy`.
- `destinationDirectory` and archive properties.

These declarations clarify which data a task consumes, where outputs reside, and which producers must run.

## 10. Tracing a Build Command End to End

Do not merely say "the build runs compile then test". Pick an actual command and trace specific steps.

Example command:

~~~~shell
./gradlew :application:build
~~~~

One way to investigate:

1. Verify Wrapper and JVM.
2. Identify project path `:application`.
3. Read plugins applied directly or via convention plugins.
4. Identify source sets and dependency configurations.
5. Use `--dry-run` to inspect the planned graph.
6. Use `--info` to observe task outcomes and resolution.
7. Identify which task creates the JAR or distribution.
8. Read output paths and publication configuration if present.
9. Identify which CI job calls the command and which artifacts are uploaded.

~~~text
:application:build
        |
        +--> :application:check
        |        |
        |        +--> :application:test
        |        +--> :application:checkstyleMain
        |        +--> :application:verifySchema
        |
        +--> :application:assemble
                 |
                 +--> :application:classes
                 |        |
                 |        +--> :application:compileJava
                 |        +--> :application:processResources
                 |
                 +--> :application:jar
~~~

The diagram is an illustrative example. Actual graphs must be confirmed from the task list, `--dry-run`, or build logs of the repository being read.

### Distinguishing Task Graph from Execution Outcomes

`--dry-run` shows the task graph and planned order, without running actions. In an actual build, a task can be:

- `SUCCESS`: executed successfully.
- `UP-TO-DATE`: existing outputs remain valid.
- `FROM-CACHE`: outputs restored from build cache.
- `NO-SOURCE`: no matching sources.
- `SKIPPED`: skipped due to conditions.
- `FAILED`: execution failed.

A task appearing in the graph does not mean its action always runs.

## 11. Tracing Inputs and Outputs of a Key Task

Pick a representative task such as `compileJava`, `generateSources`, `test`, or `jar`. Investigate:

- Which files does it read?
- Which configuration/classpath does it receive?
- Which toolchain does it use?
- Where does it write outputs?
- Which task creates auto-generated inputs?
- Which task consumes its outputs?
- Are inputs/outputs declared for Gradle to track?

### compileJava Example

With the Java plugin, `compileJava` typically uses:

- Source files in the `main` source set.
- Compile classpath.
- Compiler options.
- Java toolchain/compiler.
- Annotation processor path if any.

Outputs normally reside in:

~~~~text
build/classes/java/main/
~~~~

The `jar` task then uses classes and resources to build the JAR:

~~~~text
build/libs/<archive-name>.jar
~~~~

These are common default output paths; projects may alter destination or archive naming.

### Generator Task Example

If `compileJava` needs generated sources, find the task producing generated sources and how the source set receives the output provider.

A proper model typically looks like:

~~~text
schema files
     |
     v
generateSources
     |
     v
generated source directory
     |
     v
compileJava
     |
     v
class files
~~~

If the generator was only invoked beforehand via a shell script without being wired into the Gradle graph, invoking `compileJava` directly can fail.

## 12. Understanding the Test Strategy

A project can have multiple types of tests:

- Unit tests.
- Integration tests.
- Functional tests.
- Contract tests.
- End-to-end tests.
- Tests running across multiple JDKs or OSes.

Inspect source sets, `Test` tasks, test frameworks, and lifecycle wiring.

### Default Test Task

With the Java plugin, `test` normally uses the `test` source set and runs on the test runtime classpath.

Can be run individually:

~~~~shell
./gradlew :application:test
~~~~

Test reports are usually viewed at:

~~~~text
build/reports/tests/test/
build/test-results/test/
~~~~

Exact paths may be customized.

### Separate Integration Tests

If the project has `integrationTest`, look for:

- Integration test source set.
- Dependency configurations.
- Separate `Test` task.
- Runtime classpath.
- Whether the test task is wired to `check`.
- Required services or containers.
- System properties and environment variables.

Do not assume a source directory named `integrationTest` runs automatically. Look for tasks and lifecycle relationships.

### Tests May Depend on the Environment

An integration test might require a database, message broker, or endpoint. When a build fails, distinguish assertion/code bugs from failures to start services.

Read `Test` task configuration, test logs, and CI service declarations to understand execution conditions.

## 13. Finding Deliverables and Publications

A successful project build can create many output types:

- JAR/WAR.
- ZIP/TAR distribution.
- Executables.
- Generated sources.
- Test reports.
- Coverage reports.
- POM/Gradle Module Metadata.
- Container images.
- SBOMs or checksums.

Find the plugins and tasks creating them. Examples:

| Output | Clues to Look For |
|---|---|
| JAR | Java plugin, `jar` task |
| WAR | War plugin, `war` task |
| Executable Spring Boot JAR | Spring Boot plugin, `bootJar` |
| Distribution ZIP/TAR | Application plugin, `distZip`/`distTar` |
| Test report | `Test` task, `reports` configuration |
| Coverage | JaCoCo plugin, `jacocoTestReport` |
| Maven publication | `maven-publish`, `publishing` block |
| Gradle plugin | `java-gradle-plugin`, plugin marker publication |

### Publication Is Not Synonymous with Local Artifacts

If seeing `maven-publish`, read:

- Publication name.
- Published component or artifacts.
- Group, artifact, version.
- Target repository.
- Credential source.
- Publish task.
- Signing or metadata configuration if present.

The `jar` build task creates files in the workspace. The publish task transfers publications to repositories. These are two separate steps.

### Finding Actual Output Paths

Do not rely solely on default conventions. Search for:

- `destinationDirectory`.
- `archiveFileName`.
- `archiveBaseName`.
- `archiveVersion`.
- `archiveClassifier`.
- `outputFile`/`outputDirectory` of custom tasks.
- `buildDir` or `layout.buildDirectory` overrides.

A project may alter output paths to fit packaging or CI.

## 14. Reading CI to Learn How the Build Is Used

CI workflows show which commands actually run in automated environments.

Look for files in common locations:

~~~text
.github/workflows/
.gitlab-ci.yml
Jenkinsfile
azure-pipelines.yml
.circleci/
buildkite/
~~~

Not every project uses the same platform.

### Questions to Answer

- Which OS/image does CI run on?
- Which JDK is installed and selected?
- Does it use the Wrapper or pre-installed Gradle?
- What is the primary build command?
- Are project properties or environment variables passed?
- Which caches are restored/saved?
- Which tests run?
- Which artifacts are uploaded?
- Is there publishing/deploying?
- Do releases have approvals or branch/tag conditions?

### Distinguishing Cache from Artifacts

CI caches typically speed up runs, such as keeping Gradle dependency caches. CI artifacts hand over specific files between jobs or store results of a pipeline run.

If a deploy job needs a JAR, look for artifact upload/download or package repositories. Do not assume the deploy job will find the JAR inside the Gradle cache.

### Tracing Job Dependencies

Example workflow:

~~~text
build
  |
  v
upload application.jar
  |
  +----------+
  |          |
  v          v
integration  package-scan
test         |
  |          |
  +----+-----+
       |
       v
   release gate
       |
       v
     deploy
~~~

This is an illustrative model. Actual job graphs must be read from workflow configurations.

## 15. Reading Properties and Environment Required by the Build

Build scripts can read properties:

~~~~groovy
def target = providers.gradleProperty('targetEnvironment')
    .orElse('local')
~~~~

CI may pass:

~~~~shell
./gradlew build -PtargetEnvironment=staging
~~~~

Look for properties in:

- Repository's `gradle.properties`.
- Gradle User Home properties.
- CI workflow variables.
- Environment variables.
- Command-line `-P`.
- Convention plugins.
- Settings scripts.

Do not read or print secrets to logs. When needing to understand credentials, identify only variable names and where they are supplied, without exposing values.

### Distinguishing Project Properties and Environment Variables

Project properties are typically read via `providers.gradleProperty` or `project.findProperty`. Environment variables are read via `providers.environmentVariable` or `System.getenv`.

The two types have different scopes and supply mechanisms. If a build runs only in CI, locate corresponding workflow variables before assuming default values.

## 16. Checking Repository Configuration and Dependency Resolution

A project can use multiple repositories for different purposes:

- Plugin repositories in `pluginManagement`.
- Dependency repositories in `dependencyResolutionManagement` or `repositories`.
- Legacy `buildscript` repositories.
- Publishing repositories.
- Internal repositories.

When dependency resolution fails, identify the exact configuration and right repository type.

### Reading Repository Declarations

Example:

~~~~kotlin
dependencyResolutionManagement {
    repositories {
        mavenCentral()
        maven {
            url = uri("https://repo.example.internal/releases")
        }
    }
}
~~~~

Settings can control repositories across projects. If `repositoriesMode` is configured, project-declared repositories may be restricted or rejected.

### Do Not Confuse Resolution Repositories with Publishing Repositories

~~~~groovy
repositories {
    mavenCentral()
}
~~~~

is used to resolve dependencies in the project.

~~~~groovy
publishing {
    repositories {
        maven {
            url = uri("https://repo.example.internal/releases")
        }
    }
}
~~~~

is used to publish artifacts.

A repository appearing in `publishing` does not automatically become a dependency repository and vice versa.

## 17. Checking Caching and Reproducibility

When reading an unfamiliar build, understand at which layer caching is used:

- Dependency cache: dependency metadata and artifacts.
- Up-to-date checking: existing task outputs when inputs are unchanged.
- Build cache: task outputs stored by cache key.
- Configuration cache: build configuration results.

Look for:

- `org.gradle.caching`.
- `org.gradle.configuration-cache`.
- `buildCache` in settings.
- CI cache keys and paths.
- Task cacheability annotations.
- Input/output declarations.

Do not conclude a build is reproducible merely because build caching exists. Reproducibility depends on complete inputs, toolchains, dependency versions, environment, and task behavior.

### Useful Commands

~~~~shell
./gradlew build --info
./gradlew build --build-cache --info
./gradlew build --no-build-cache
./gradlew build --offline
~~~~

Choose commands according to the question. Do not run flags that alter behavior without understanding their impact on the environment or outputs.

## 18. Reading Errors by Stage

When trying a command and the build fails, identify the stage before fixing.

| Symptom | Where to Start Investigating |
|---|---|
| Wrapper fails to download distribution | URL, proxy, TLS, Gradle User Home |
| JVM fails to start | `JAVA_HOME`, Gradle JVM, Gradle version |
| Settings/project path error | `settings.gradle(.kts)`, included builds |
| Plugin not found | `pluginManagement`, plugin ID/version |
| Build script error | DSL, plugin implementation, properties |
| Dependency fails to resolve | Coordinates, repositories, credentials |
| No matching variant | Consumer/producer attributes |
| Compile error | Sources, classpath, toolchain, generated sources |
| Test failure | Test reports, test runtime, service dependencies |
| Task cannot write file | Output path, permissions, file locks |
| Publish failure | Publication, repository, credentials, signing |

Use stacktrace and info logs:

~~~~shell
./gradlew :application:build --stacktrace
./gradlew :application:build --info --stacktrace
~~~~

Read the `What went wrong` section and `Caused by` lines. The task path in logs is where the failure was reported; exceptions pinpoint the cause.

## 19. A Bounded, Evidence-Based Repository Reading Workflow

When receiving a new repository, there is no need to read every file immediately. Follow the question that needs answering.

### Pass 1 — Orientation

1. Identify repository root.
2. Read Wrapper properties.
3. Read settings.
4. List projects using the `projects` command.
5. Locate `buildSrc` and included builds.
6. Identify build scripts of the root and main projects.

Expected result: knowing which parts comprise the build and where build logic lives.

### Pass 2 — Understand Configuration

1. Read plugins of key projects.
2. Trace into convention plugins if present.
3. Read version catalog and properties.
4. Identify source sets.
5. Read dependency configurations.
6. Inspect repositories and variants if needed.

Expected result: knowing which code gets built, which dependencies are used, and where configuration originates.

### Pass 3 — Understand Execution

1. Identify main build commands from README/CI.
2. List relevant tasks.
3. Inspect the task graph with dry-run.
4. Pick key tasks and trace inputs/outputs.
5. Identify tests, packaging, and reports.
6. Check caching/outcomes if needed.

Expected result: able to describe execution order and build outputs.

### Pass 4 — Understand Delivery

1. Identify created artifacts.
2. Locate uploads/downloads across CI jobs.
3. Locate publication/deploy tasks.
4. Identify versioning and commit identity.
5. Locate release conditions and approvals.

Expected result: knowing how binaries travel from source to recipients.

### Recording Evidence

For every conclusion, record the file or command that proved it.

| Conclusion | Evidence |
|---|---|
| Build has 4 subprojects | `settings.gradle` and `projects` output |
| Uses Gradle 8.x | `gradle-wrapper.properties` and `--version` |
| Java toolchain 21 | Convention plugin or Java extension |
| `:app` depends on `:domain` | `:app`'s `build.gradle` and dependency report |
| `check` runs integration tests | Task wiring and dry-run graph |
| JAR uploaded in CI | Workflow `upload-artifact` step |
| Release publishes to Maven repo | `publishing` block and CI publish command |

Clearly distinguish three states:

- **Confirmed:** supported by direct evidence.
- **Reasonable inference:** supported by some clues yet not fully verified.
- **Unknown:** no evidence found yet.

This keeps explanations honest and avoids turning directory names or task names into unverified facts.

## 20. Writing a Project Explanation for Others

After reading, try explaining the project concisely yet informatively.

### A. Overview

- What problem does the project solve?
- What are the root project and main modules?
- Which command invokes the build?
- Which Gradle/JDK versions are required?

### B. Build Logic

- Which plugins are applied?
- Where do convention plugins reside?
- What do the version catalog and properties manage?
- Which repositories resolve plugins/dependencies?

### C. Dependencies and Sources

- What are the main source sets?
- How do modules depend on each other?
- How are compile/runtime/test dependencies declared?
- Are there generated sources or annotation processors?

### D. Task Flow

- Which tasks does the main build command select?
- What branches does the task graph have?
- Where is verification attached?
- Which tasks produce outputs?

### E. Delivery

- Which artifacts are produced?
- Where do files reside?
- Which artifacts does CI upload?
- Under what conditions are publish/deploy triggered?

### F. Risks or Open Points

- Are there dynamic dependency versions?
- Are properties/secrets required from internal environments?
- Do tasks depend on external state?
- Are any modules or plugins not yet understood?

A good explanation conveys both confirmed findings and the boundaries of investigation. There is no need to describe every task unrelated to the main build flow.

## 21. Practice Exercise: Taking Over an Unfamiliar Gradle Repository

Suppose you are handed a repository with structure:

~~~~text
store-platform/
  gradlew
  gradlew.bat
  gradle/
    wrapper/
      gradle-wrapper.properties
    libs.versions.toml
  settings.gradle.kts
  build.gradle.kts
  build-logic/
  domain/
    build.gradle.kts
    src/main/java/
  persistence/
    build.gradle.kts
    src/main/java/
  application/
    build.gradle.kts
    src/main/java/
    src/test/java/
  acceptance-tests/
    build.gradle.kts
    src/acceptanceTest/java/
  .github/workflows/
    build.yml
    release.yml
~~~~

You do not know the project yet. Do not assume module roles solely from names. Complete the following parts.

### Task 1 — Identify Build Structure

Answer:

1. What is the root project's name?
2. How many subprojects exist?
3. Are there any included builds?
4. Which project path maps to which directory?
5. Where does shared build logic reside?

Required evidence: settings file, directory structure, and `projects` output.

### Task 2 — Identify the Environment

Answer:

1. Which version does Gradle Wrapper use?
2. What is the JVM running Gradle?
3. Is a Java toolchain configured?
4. Are there mandatory properties?
5. Which OS/image and JDK does CI use?

Required evidence: Wrapper properties, `--version`, properties/convention plugins, and workflows.

### Task 3 — Construct the Dependency Map

Answer:

1. Which modules does `application` depend on?
2. Does `persistence` depend on `domain`?
3. Which dependencies are `api`, `implementation`, `runtimeOnly`?
4. Where are test frameworks declared?
5. Are any dependencies managed via platforms or version catalogs?

Required evidence: project build scripts, version catalog, and dependency reports.

### Task 4 — Explain the Task Graph

Choose the command:

~~~~shell
./gradlew :application:build
~~~~

Answer:

1. Which compile/test/package tasks are in the task graph?
2. Does `acceptance-tests` run in this command?
3. Which lifecycle are custom verification tasks attached to?
4. If invoking `:application:jar` directly, are required producers included in the graph?
5. Which tasks can be `UP-TO-DATE` or `FROM-CACHE`?

Required evidence: task list, task wiring, dry-run, and build logs.

### Task 5 — Trace Deliverables

Answer:

1. Is the final artifact a JAR, WAR, or distribution?
2. Which task produces it?
3. What are the actual output path and filename?
4. Which files does CI upload?
5. Which exact file does the release workflow fetch to publish/deploy?

Required evidence: archive task configuration, output files, workflows, and publication blocks.

### Task 6 — Write the Explanation

Write an explanation roughly one to two pages long, sufficient for a new developer to know:

- How to start the build.
- Module structure.
- Core dependencies.
- Task flow of the build command.
- Testing and packaging.
- How artifacts are handed over.
- Environment requirements and remaining open points.

Do not guess things lacking evidence. Explicitly list open questions.

## 22. Self-Check Questions After Reading

Answer on your own without looking back at build scripts first. Then open files/commands to verify evidence.

1. Where does the Wrapper fetch the Gradle distribution from?
2. Which project paths does the root build include?
3. How does an included build differ from a subproject?
4. Which convention plugin configures the Java toolchain?
5. Where are dependency versions managed?
6. Which project supplies APIs consumed by `application`?
7. How does the compile classpath differ from the runtime classpath?
8. Which task produces generated sources?
9. Does the final task pull producers into the graph automatically?
10. How does `mustRunAfter` differ from `dependsOn`?
11. What are the inputs and outputs of a key task?
12. Which tests are run by `check`?
13. Which artifact is created and where?
14. Does CI upload that artifact?
15. What data is the cache storing?
16. To which repository does the publish task push artifacts?
17. Which command inspects dependency insight?
18. Which command inspects the task graph?
19. If a build fails only in CI, which environment differences must be compared?
20. Are any conclusions you made guesses rather than backed by evidence?

An answer counts as solid only when you can explain why and point to where to verify it.

## 23. Build-Reading Self-Assessment Rubric

Use a 0–3 scale for each competency:

- **0 — Unable yet:** unsure where to start or unable to explain.
- **1 — Capable with guidance:** finds files/commands after hints.
- **2 — Capable independently:** locates and explains with evidence.
- **3 — Can explain and diagnose:** can guide others, spot false assumptions, and trace failures.

| Competency | Score 0–3 | Expected Evidence |
|---|---|---|
| Reading Wrapper and identifying Gradle/JVM | | Wrapper properties, `--version` |
| Understanding settings and project structure | | settings, `projects` |
| Locating convention plugins/build logic | | `buildSrc`, included builds, plugin source |
| Understanding version catalog and properties | | TOML, `gradle.properties`, CI variables |
| Reading source sets | | source directories, generated sources |
| Understanding dependency configurations | | build scripts, dependency reports |
| Understanding basic variants/attributes | | module metadata or variant errors |
| Explaining the task graph | | task list, dry-run |
| Tracing inputs/outputs | | Task properties, provider wiring |
| Understanding test strategy | | Test tasks, source sets, reports |
| Identifying deliverables | | archive configuration and outputs |
| Reading CI cache/artifact handoffs | | workflow configuration |
| Understanding publication/release | | publishing block and release jobs |
| Diagnosing failures by stage | | stacktrace, info logs, dependency insight |
| Presenting evidence and open unknowns | | explanation with verified sources |

Maximum total score is 45.

### Interpreting Results

| Total Score | Autonomy Level | Meaning |
|---:|---|---|
| 0–14 | Beginner | Needs practice orienting repositories and recognizing core files |
| 15–25 | Developing | Can read individual layers yet cannot connect the whole flow |
| 26–35 | Practical Autonomy | Can explain core builds and investigate many common issues |
| 36–41 | Solid | Can trace complex build logic and present clear evidence |
| 42–45 | Proficient | Can guide others in reading builds, diagnosing, and proposing well-founded changes |

The score is only a learning guide. A high total score does not compensate for a critical gap in an essential competency. For example, if unable to identify the exact deployed artifact, practice the delivery portion even with a good overall score.

## 24. Self-Assessing via a Note-Free Explanation

A helpful test is explaining the build in about ten minutes without opening files while presenting. Afterward, open the repository to verify uncertain points.

You can use this sequence:

1. Describe the root build and modules.
2. State Gradle/JDK versions.
3. Explain plugins and shared build logic.
4. Describe dependencies across modules.
5. Sketch the task graph for the main build command.
6. Point out inputs/outputs of a representative task.
7. Explain testing and packaging.
8. State which artifacts are uploaded/published/deployed.
9. Present one potential risk or failure.
10. Point out evidence and unknowns.

If you only remember task names without explaining which inputs a task takes, which outputs it creates, and who consumes those outputs, you have only memorized surface structure. If you can trace data through the task graph and CI, you understand the build as a system.

## 25. Signs You Are Reading a Build Too Shallowly

Common indicators:

- Reading only the root `build.gradle` and concluding how every module behaves.
- Relying on directory names to assign responsibilities without checking sources/dependencies.
- Not checking Wrapper version and JVM.
- Seeing a dependency alias without tracing back to the version catalog.
- Seeing a registered task and assuming it always runs.
- Seeing `mustRunAfter` and assuming the producer definitely runs.
- Not locating convention plugins and thereby missing primary configuration.
- Not checking additional source sets.
- Merely running the build without inspecting the task graph.
- Seeing a JAR in `build/libs` and assuming it was published.
- Seeing a CI cache and assuming the deploy job uses the cache as an artifact.
- Reading only the last error line while ignoring `Caused by`.
- Presenting hypotheses as confirmed facts.

When noticing these signs, return to the question: which file, task graph, output, or log supports that conclusion?

## 26. Note-Taking Style So Others Can Continue

Build reading notes should be brief enough to look up quickly yet include paths to evidence.

Example:

~~~~markdown
# Build orientation

## Entry point
- Wrapper: Gradle 8.10.2
- Main command: ./gradlew build
- Gradle JVM: Java 21 (confirmed by --version)

## Structure
- Root: commerce-platform
- Projects: :domain, :service, :application
- Shared build logic: build-logic/

## Dependencies
- :service -> :domain
- :application -> :service
- Version aliases: gradle/libs.versions.toml

## Main flow
- :application:compileJava
- :application:test
- :application:jar
- Additional checks: verifySchema

## Deliverables
- JAR: application/build/libs/...
- CI upload: app-package
- Release publication: internal Maven repository

## Open questions
- Does the release job verify the checksum after download?
- Is integrationTest included in the default check lifecycle?
~~~~

This example is a note format, not data from a specific repository. Replace each item with confirmed data.

### Citing Sources for Conclusions

Good notes should include confirming file paths or commands:

- `settings.gradle.kts`: project inclusion.
- `build-logic/src/main/kotlin/...`: convention plugins.
- `application/build.gradle.kts`: project dependencies.
- `--dry-run`: task graph.
- CI workflow: artifact upload.
- `dependencyInsight`: selected versions.

When the build changes, future readers can re-check sources rather than trusting an outdated description.

## 27. When to Dig Deeper and When to Stop?

Not every task requires reading source code implementations. Choose depth by question.

**Orientation only** when needing to know which project holds responsibility and the basic build command.

**Read build logic deeply** when plugins or conventions dictate toolchains, dependencies, source sets, or task behavior.

**Inspect task implementation** when outputs, cacheability, inputs, or side effects are unclear.

**Inspect dependency metadata** when version conflicts, variant mismatches, or publication behavior are central.

**Inspect CI** when local builds differ from CI, artifacts are not handed over, or release gates are unclear.

Stop when you have enough evidence to answer the current question, know what remains open, and can identify the next step to verify. Reading every file in the repository is not the goal; accurately understanding the relevant flow is the goal.

## 28. Practice Path to Increase Autonomy

Skills can be practiced across repositories of increasing complexity:

### Level 1 — A Simple Java Project

Focus:

- Wrapper.
- One build script.
- `main`/`test` source sets.
- `compileJava`, `test`, `jar`.
- Dependency configurations.
- Output directories.

Goal: explain the build command and how the JAR is produced.

### Level 2 — Multi-Project Build

Focus:

- `settings` and project paths.
- Project dependencies.
- `api`/`implementation`.
- Cross-project task graph.
- Basic outgoing variants.

Goal: explain which module supplies components to which module.

### Level 3 — Shared Build Logic

Focus:

- `buildSrc` or included builds.
- Convention plugins.
- Version catalogs.
- Custom task types.
- Provider wiring.

Goal: trace actual configuration even when it does not reside in project build scripts.

### Level 4 — CI and Release

Focus:

- CI job graph.
- Caches and artifacts.
- Test reports.
- Publications.
- Signing/provenance.
- Artifact promotion.

Goal: explain the path from source commit to released binary.

### Level 5 — Diagnosis and Optimization

Focus:

- Stacktraces and `--info`.
- Dependency insight.
- Variant mismatches.
- Up-to-date checking and build cache.
- Configuration cache.
- Parallel execution and task isolation.

Goal: form evidence-backed hypotheses, isolate root causes, and explain change impacts.

## 29. Quick Reference Table

| Question | File or Command to Start With |
|---|---|
| Which Gradle version is used? | `gradle-wrapper.properties`, `--version` |
| Which projects are in the root build? | `settings.gradle(.kts)`, `projects` |
| Where is shared build logic? | `buildSrc`, `build-logic`, `includeBuild` |
| Where are plugins resolved from? | `pluginManagement.repositories` |
| Where are dependency versions? | `libs.versions.toml`, constraints, locking |
| Which sources does the project use? | `sourceSets`, `src/`, generated sources |
| What is the dependency graph? | `dependencies`, `dependencyInsight` |
| Which tasks are selected? | `tasks --all`, `--dry-run` |
| What data do tasks consume and produce? | Task annotations, `Provider`, outputs |
| Which tests run? | `Test` tasks, `check` wiring |
| Where is the JAR/ZIP located? | `jar`/`Zip` task configuration, output files |
| How are artifacts handed over? | CI upload/download steps |
| Where are packages published? | `publishing.repositories` |
| At which stage did an error occur? | `--stacktrace`, `--info`, `Caused by` |
| Does the build use caching? | `gradle.properties`, settings, task outcomes |

## 30. Principles for Self-Assessment

The ability to read an unfamiliar build project is not measured by how many files you opened or how many tasks you ran. It is measured by the ability to build an accurate model and explain that model with evidence.

You need to know where the build starts, how projects are structured, where build logic comes from, how dependencies and sources enter classpaths, how the task graph is constructed, and by what path artifacts reach users.

When you can answer those questions, point to confirming files/commands, and clearly separate known facts from unknowns, you are ready to take over a new Gradle repository proactively. Use the exercise and self-assessment rubric to spot what needs further practice, then repeat the workflow on a differently structured project.
