# Mapping Ant Targets to Maven Lifecycles or Gradle Tasks

When migrating a Java project from **Apache Ant** to **Apache Maven** or **Gradle**, the most important question is not "what do we rename each target to?", but rather **what stage does that target's work belong to, what inputs does it need, what outputs does it produce, and when is it triggered**. Ant allows authors to define almost the entire workflow with targets and `depends` relationships. Maven provides a lifecycle with standardized phase ordering; Gradle provides a task graph in which many tasks are created by plugins and support input/output tracking.

This lesson explains how to read an existing `build.xml`, identify functional equivalents in Maven or Gradle, map compilation, testing, packaging, and release targets, and handle custom work outside standard Java workflows.

## 1. Three Build Models: Target, Phase, and Task

### Ant: Explicitly Defining Targets and Dependencies

In Ant, a target can contain multiple tasks in XML order; targets are connected via `depends`:

```xml
<project name="catalog" default="dist">
    <target name="init">
        <mkdir dir="build/classes"/>
    </target>

    <target name="compile" depends="init">
        <javac srcdir="src"
               destdir="build/classes"
               includeantruntime="false"/>
    </target>

    <target name="jar" depends="compile">
        <jar destfile="dist/catalog.jar"
             basedir="build/classes"/>
    </target>

    <target name="dist" depends="jar"/>
</project>
```

Running `ant -f build.xml dist` makes Ant execute `init → compile → jar → dist`. Names like `compile` or `dist` are chosen by the project; Ant does not attach standardized semantics to them as Maven does. A target named `test` might run JUnit, invoke a script, or simply print a message: you must **read the target body** to know the actual work performed.

### Maven: Selecting Phases in a Lifecycle

Maven defines three main lifecycles:

- `default`: steps for building and distributing the artifact.
- `clean`: cleans build outputs.
- `site`: generates project documentation/site.

Common phases in the `default` lifecycle include:

```text
validate
   ↓
generate-sources
   ↓
process-resources
   ↓
compile
   ↓
test-compile
   ↓
test
   ↓
package
   ↓
integration-test
   ↓
verify
   ↓
install
   ↓
deploy
```

The diagram shows common milestones; several finer-grained phases sit between them. When you invoke `mvn package`, Maven runs the required phases from the start of the `default` lifecycle through `package`; plugin goals bound to those phases perform the corresponding work. `mvn clean package` runs the `clean` lifecycle before packaging.

**Phases are not arbitrary targets**: users do not create a phase named `my-dist` the way they create `<target name="my-dist">` in Ant. Instead, bind plugin goals to appropriate phases or introduce a dedicated plugin/module for that role.

### Gradle: Task Graph and Plugins

Gradle has tasks similar to Ant targets, but plugins pre-provide tasks and dependency wiring:

```text
build
 ├── assemble
 │    └── jar
 │         └── classes
 │              ├── compileJava
 │              └── processResources
 └── check
      └── test
           └── testClasses
                ├── compileTestJava
                └── processTestResources
```

This is an illustrative structure when applying the `java` plugin; additional tasks or plugins modify the concrete graph. Running `./gradlew build` lets Gradle determine required tasks from the graph rather than executing every line in `build.gradle` sequentially.

Accordingly:

| Concept | Ant | Maven | Gradle |
| --- | --- | --- | --- |
| Unit of work | `target` containing Ant tasks | Plugin goal executing in a phase | `task` |
| Dependency ordering | `depends` between targets | Phase order and goal bindings | `dependsOn`, inputs/outputs, task relationships |
| Common entry points | `ant dist` | `mvn package`, `mvn verify` | `gradlew build` |
| Task naming | Usually author-defined | Mostly standard lifecycle names | From plugins and custom tasks |
| Reusability | Targets, `macrodef`, antlib | Plugins, parent POM, modules | Plugins, convention plugins, tasks |
| Input/output description | Task-dependent, often manual | Plugin- and convention-driven | Tasks can declare them for incremental/cache support |

A successful migration **preserves required behavior** while leveraging the conventions and built-in capabilities of the target system.

## 2. Map Ant Targets Before Migrating

Do not start by translating XML syntax into Groovy/Kotlin or adding Maven plugins wholesale. Build a table for every target invoked from CLI, IDE, and CI:

| What to Record | Guiding Questions |
| --- | --- |
| Name and trigger | Is the target invoked directly, as default, or via `depends`? |
| Actual work | Compilation, resource copying, testing, JAR creation, codegen, or deployment? |
| Dependencies | Which targets must run first? Are any targets solely creating directories? |
| Inputs | Which `src`, `resources`, properties files, `lib` libraries, or env vars are read? |
| Outputs | Which `build/classes`, `dist/*.jar`, test reports, or temporary files are produced? |
| Conditions | `if`/`unless`, `-D` properties, OS, profiles, or environment flags? |
| External effects | Does it delete data, write over the network, publish to a repo, or deploy apps? |
| Consumers | Which CI/scripts invoke the target name, or which tools depend on output paths? |

A quick approach is to start from the default target in `<project default="...">`, follow `depends` to see the main build chain, and then inspect standalone targets such as `clean`, `test`, and `deploy`. Also read `<import>`, `<include>`, `<antcall>`, `<ant>`, `<subant>`, and CI configurations if they participate in the workflow. A target declared in a file is not guaranteed to run under current Ant commands.

Example inventory table:

| Ant Target | Actual Role | Output | Replacement Direction |
| --- | --- | --- | --- |
| `init` | Create `build/classes` directory | Empty directory | Maven/Gradle usually create output directories automatically |
| `compile` | Compile Java sources | `.class` | Maven `compile`; Gradle `compileJava` |
| `copy-resources` | Place resources on classpath | Copied resources | Maven `process-resources`; Gradle `processResources` |
| `test` | Compile and run unit tests | Test reports | Maven `test`; Gradle `test` |
| `jar` | Package bytecode and resources | `.jar` | Maven `package`; Gradle `jar` |
| `dist` | Create distribution directory | ZIP, JAR, scripts | Maven packaging/assembly plugin; Gradle distribution task |
| `publish` | Push artifact to repository | Artifact in repository | Maven `deploy`; Gradle `publish` with appropriate plugin |

The table above reflects **common semantic mappings**, not mechanical rules. If Ant's `test` target actually runs integration tests or `dist` deploys directly to production, the mapping changes accordingly.

## 3. Common Mapping Table: Ant → Maven → Gradle

| Purpose | Typical Ant | Maven | Gradle (with appropriate plugins) |
| --- | --- | --- | --- |
| Validate input configuration | Custom `validate` | `validate` phase, validation goal via plugin | Custom validation task; wire `dependsOn` from dependent tasks |
| Delete outputs | `<delete>` in `clean` | `mvn clean` | `gradlew clean` |
| Create output directories | `<mkdir>` in `init` | Created by plugins during execution | Created by tasks/plugins as needed |
| Generate Java sources | Custom `generate-sources` | Goal bound to `generate-sources` | Generator task before `compileJava` |
| Copy resources | `<copy>` | `process-resources` | `processResources` |
| Compile main code | `<javac>` | `compile` | `compileJava` |
| Compile tests | `<javac>` for tests | `test-compile` | `compileTestJava` |
| Unit tests | `<junit>` or `<java>` | `test`, typically Surefire | `test` |
| Integration tests | Custom target | Failsafe goals in `integration-test` and `verify` | Integration test task/source set or plugin |
| Create JAR | `<jar>` | `package` with `jar` packaging | `jar`; `assemble` depends on artifacts |
| Package ZIP/distribution | `<zip>`, `<tar>` | Assembly plugin or suitable plugin | `Zip`/`Tar` task, `distribution` plugin |
| Aggregate verification | Custom `verify` | `verify` | `check`; `build` combines `check` and `assemble` |
| Install artifact to local repo | `copy` or custom upload | `install` | `publishToMavenLocal` with `maven-publish` |
| Push artifact to remote repo | Custom upload target | `deploy` | `publish` with `maven-publish` and repository |
| Deploy app to server | `<exec>`/`<scp>`/script | Dedicated deployment plugin, not equivalent to Maven `deploy` | Dedicated deployment task/plugin |

**Crucial distinction:** `mvn deploy` normally means **uploading an artifact to a remote artifact repository**, not deploying a running application onto a server by default. If Ant's `deploy` target updates a website or restarts a service, design a separate deployment step.

## 4. Baseline Example: A Java Build in Ant

Suppose an existing Java repository has the following structure:

```text
catalog/
├── build.xml
├── src/
│   └── org/example/catalog/Main.java
├── resources/
│   └── catalog.properties
├── test/
│   └── org/example/catalog/MainTest.java
├── lib/
│   └── ...
├── build/
└── dist/
```

A typical buildfile, temporarily illustrating only main code packaging:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="catalog" default="dist" basedir=".">
    <property name="src.dir" location="src"/>
    <property name="resources.dir" location="resources"/>
    <property name="build.dir" location="build"/>
    <property name="dist.dir" location="dist"/>

    <target name="clean">
        <delete dir="${build.dir}"/>
        <delete dir="${dist.dir}"/>
    </target>

    <target name="init">
        <mkdir dir="${build.dir}/classes"/>
        <mkdir dir="${dist.dir}"/>
    </target>

    <target name="compile" depends="init">
        <javac srcdir="${src.dir}"
               destdir="${build.dir}/classes"
               encoding="UTF-8"
               includeantruntime="false"/>
    </target>

    <target name="copy-resources" depends="init">
        <copy todir="${build.dir}/classes">
            <fileset dir="${resources.dir}" includes="**/*"/>
        </copy>
    </target>

    <target name="jar" depends="compile,copy-resources">
        <jar destfile="${dist.dir}/catalog.jar"
             basedir="${build.dir}/classes"/>
    </target>

    <target name="dist" depends="jar">
        <echo message="Artifact: ${dist.dir}/catalog.jar"/>
    </target>
</project>
```

Command:

```bash
ant -f build.xml clean dist
```

This creates `dist/catalog.jar` from compiled classes and `resources`. In a real build, you must also inventory tests, dependencies, manifests, file filtering, signing, and custom scripts before migrating. Never assume that merely having a `jar` target means the produced JAR contains all runtime libraries.

## 5. Maven Approach: Moving to Conventions and Lifecycles

### 5.1. Standard Maven Directory Layout

Maven uses a standard directory layout:

```text
catalog/
├── pom.xml
├── src/
│   ├── main/
│   │   ├── java/
│   │   │   └── org/example/catalog/Main.java
│   │   └── resources/
│   │       └── catalog.properties
│   └── test/
│       ├── java/
│       │   └── org/example/catalog/MainTest.java
│       └── resources/
└── target/
```

If sources cannot be relocated yet, Maven can still configure custom source paths, though adopting the default layout generally reduces configuration and makes plugins easier to apply. `target/` is Maven's default output directory; do not confuse it with `<target>` in Ant.

### 5.2. Simple POM for a Java JAR

`pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example</groupId>
    <artifactId>catalog</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>
</project>
```

With `jar` packaging and the corresponding default plugins, typical phases include:

- `process-resources`: copies `src/main/resources` into the output classes directory.
- `compile`: compiles `src/main/java`.
- `test-compile` and `test`: compiles/runs tests with the configured test plugin.
- `package`: builds the JAR at `target/catalog-1.0.0.jar`.

Commands:

```bash
mvn clean package
mvn verify
mvn install
```

`mvn clean package` matches the **clean-build-and-package goal** of many `ant clean dist` sequences, though file locations, artifact names, test execution, and resource copying may differ. `mvn verify` runs through the `verify` phase, commonly used for additional checks; `mvn install` also installs the artifact into the local Maven repository for other projects to consume.

If the project requires JUnit unit tests, declare test dependencies and configure a plugin/version compatible with the JUnit version in use. Do not assume simply adding a `*Test.java` file causes Maven to auto-detect every test framework without configuration.

### 5.3. Replacing Each Ant Target with a Phase or Plugin Goal

In the baseline example:

```text
Ant                          Maven
clean ---------------------> clean lifecycle
init ----------------------> plugins prepare target/classes automatically
copy-resources ------------> process-resources
compile -------------------> compile
jar -----------------------> package (jar packaging)
dist ----------------------> package or assembly plugin depending on output
```

Maven **does not need a separate `init` target** just to create the classes directory: the compiler/resource plugins create needed directories. Nor do you need to write a custom `jar` task if Maven's standard JAR satisfies requirements.

If `dist` additionally creates a ZIP containing the JAR, scripts, README, and configs, the `package` phase with `maven-assembly-plugin` (or an appropriate packaging plugin) is closer in functionality than `jar` packaging alone. Model the distribution contents explicitly instead of renaming `dist` to `package` and dropping components.

### 5.4. Binding Custom Work to the Right Phase

Suppose Ant runs `generate-sources` before `compile`:

```xml
<target name="generate-sources">
    <!-- call generator to create Java sources -->
</target>
<target name="compile" depends="generate-sources">
    <!-- javac -->
</target>
```

In Maven, select an appropriate generator plugin and bind its goal to the `generate-sources` phase, ensuring the output directory is registered as a source root if the plugin does not do so automatically. Avoid using `exec-maven-plugin` for everything just because it can execute shell commands; prefer purpose-built plugins with explicit input/output declarations.

Conceptual structure:

```xml
<build>
    <plugins>
        <plugin>
            <groupId>org.example</groupId>
            <artifactId>example-generator-maven-plugin</artifactId>
            <version>PLUGIN_VERSION</version>
            <executions>
                <execution>
                    <id>generate-catalog-sources</id>
                    <phase>generate-sources</phase>
                    <goals>
                        <goal>generate</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

This is a **structural configuration template**, not a real plugin to copy and run directly: replace coordinates, goal, and version with the actual code-generation tool. When the goal is purely Java compilation, the minimal POM above already suffices for lifecycle structure.

### 5.5. Maven Unit Tests vs. Integration Tests

In Ant, a `test` target may run unit tests or integration tests. Maven typically separates them:

- `test`: unit tests using the Surefire plugin and its test-discovery conventions.
- `integration-test` + `verify`: integration tests typically using Failsafe, with verification of results occurring in `verify`.

Inspect actual test contents and naming. If Ant's `test` target starts a database, container, or HTTP service, replacing it with plain `mvn test` may omit setup/cleanup steps. Conversely, placing integration tests in the unit-test phase can slow down builds and complicate environment control.

## 6. Gradle Approach: Using Plugins and the Task Graph

### 6.1. Source Organization

Gradle's `java` plugin uses the familiar layout by default:

```text
catalog/
├── settings.gradle.kts
├── build.gradle.kts
├── src/
│   ├── main/
│   │   ├── java/
│   │   └── resources/
│   └── test/
│       ├── java/
│       └── resources/
└── build/
```

Example `settings.gradle.kts`:

```kotlin
rootProject.name = "catalog"
```

Example `build.gradle.kts`:

```kotlin
plugins {
    java
}

group = "org.example"
version = "1.0.0"

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

repositories {
    mavenCentral()
}
```

Applying the Java plugin causes Gradle to create tasks such as `compileJava`, `processResources`, `classes`, `compileTestJava`, `test`, `jar`, `assemble`, `check`, `build`, and `clean`. With the standard layout, main sources and resources are picked up from `src/main/java` and `src/main/resources`.

Run:

```bash
./gradlew clean build
./gradlew jar
./gradlew tasks
```

On Windows, typically use `gradlew.bat` (when the project includes the Gradle Wrapper). Examples using `./gradlew` assume the wrapper has been generated and committed to the repository. The wrapper keeps the Gradle version consistent across environments.

The `jar` task typically generates `build/libs/catalog-1.0.0.jar` per the declared metadata. `assemble` aggregates assembleable artifacts; `check` aggregates verification tasks; `build` depends on both `assemble` and `check`. Which checks are actually attached to `check` depends on the project's plugins and configuration.

### 6.2. Replacing `dist` with a Custom Task

If Ant's `dist` simply takes the newly built JAR and places it in a dedicated release folder, a Gradle `Copy` task expresses this directly:

```kotlin
tasks.register<Copy>("stageDistribution") {
    dependsOn(tasks.named("jar"))

    from(tasks.named("jar"))
    into(layout.buildDirectory.dir("distribution"))
}
```

This task consumes the `jar` task's output and copies it into `build/distribution`:

```bash
./gradlew clean stageDistribution
```

Using `from(tasks.named("jar"))` expresses the relationship with the JAR task's output. When one task consumes another task's output, link them using providers or task references rather than hardcoding path strings and hoping the file remains from a previous build.

For multi-file distributions or ZIP/TAR packaging, use `Zip`/`Tar` tasks or the `distribution` plugin. For example, creating a ZIP containing the JAR and a scripts directory:

```kotlin
tasks.register<Zip>("bundleDistribution") {
    dependsOn(tasks.named("jar"))

    archiveBaseName.set("catalog-distribution")
    destinationDirectory.set(layout.buildDirectory.dir("distributions"))

    from(tasks.named("jar")) {
        into("lib")
    }
    from("scripts") {
        into("bin")
    }
}
```

This example assumes the repository contains a suitable `scripts` directory. If scripts require executable permissions, specific line endings, or file filtering, configure those according to environment requirements. The task does not automatically turn a library JAR into a runnable application distribution if a manifest/main class or runtime dependencies are missing.

### 6.3. Writing Custom Tasks and Wiring Dependencies Properly

Suppose Ant has a `checkMetadata` target that must finish before packaging:

```xml
<target name="jar" depends="compile,checkMetadata">
    <!-- create jar -->
</target>
```

In Gradle, you can register a dedicated task and wire the dependency:

```kotlin
val validateMetadata by tasks.registering {
    doLast {
        val metadataFile = file("metadata/release.properties")
        require(metadataFile.isFile) {
            "Missing metadata/release.properties"
        }
    }
}

tasks.named("jar") {
    dependsOn(validateMetadata)
}
```

This is a simple file-check example. For real custom Gradle tasks that generate files or validate data, declare appropriate inputs and outputs so Gradle knows when to re-run, skip, or cache them. Use `dependsOn` to enforce ordering only when a genuine task dependency exists; if only ordering is needed without forcing execution, consider `mustRunAfter`/`shouldRunAfter` per their semantics.

### 6.4. Testing in Gradle

The Java plugin provides the `test` task, but the specific test framework must be configured. With JUnit Jupiter, an example:

```kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test {
    useJUnitPlatform()
}
```

The version above is illustrative and should be managed consistently per the project's dependency policy. Run `./gradlew test` to execute unit tests; `./gradlew check` runs verification checks wired into the plugin's verification lifecycle. If Ant previously had separate integration tests, create a dedicated source set/task or use an appropriate plugin instead of crowding every test into the default `test` task.

## 7. Items That Cannot Be Mapped One-to-One by Name

### `ant all` or `ant dist`

In many projects, `all`/`dist` is an **aggregate target**. With Maven, pick the phase matching the desired final output (often `package` or `verify`) and add plugins for specialized outputs. With Gradle, use `build`, `assemble`, or an aggregate task that `dependsOn` the required tasks.

You do not necessarily need to create a Gradle `dist` task just to preserve the name if users and CI are ready to use `assemble` or `build`. However, if external scripts still call `dist`, an intentional transition alias can reduce simultaneous churn.

### `ant clean`

An Ant `clean` target may delete `build`, `dist`, cache folders, or generated source files. Maven `clean` by default focuses on configured build output directories; Gradle `clean` by default deletes the build directory. Before treating them as equivalent, inventory **every path Ant deletes** and decide whether those paths should move under standard output directories or require separate cleanup steps.

Do not copy an arbitrary `delete` command that sweeps arbitrary paths into the target build. Deletion paths must be controlled and confined to authorized output areas.

### `ant init`

`init` often just creates directories or sets properties. Maven and Gradle create output directories automatically; keeping an empty `init` step is unnecessary. However, if `init` downloads tools, generates configuration files, or creates test fixtures, assign that work to appropriate plugin goals or tasks.

### `ant deploy`

Determine whether `deploy` targets an **artifact repository** or a **runtime environment**:

| What Does Ant `deploy` Do? | Maven | Gradle |
| --- | --- | --- |
| Upload JAR/POM to a repository for other projects to fetch | `mvn deploy` with `distributionManagement` and credentials | `publish` via `maven-publish`/repository |
| Copy WAR to an application server | Dedicated deployment plugin/tool | Dedicated deployment task/plugin |
| Run SSH, restart containers or services | Separately managed deployment tool | Dedicated deployment task/plugin or pipeline |
| Create a release with tags and changelog | Release plugin / CI workflow | Release plugin / CI workflow |

Matching names do not guarantee matching behavior. For production environments, changing the build tool must not silently drop approval gates, environment checks, or credential restrictions.

## 8. Distinguishing Ant `depends` from Maven Lifecycles and Gradle Task Graphs

Suppose Ant defines:

```xml
<target name="prepare"/>
<target name="generate" depends="prepare"/>
<target name="compile" depends="generate"/>
<target name="test" depends="compile"/>
<target name="package" depends="test"/>
```

Execution order:

```text
prepare → generate → compile → test → package
```

In Maven, standard tasks are bound to appropriate phases; invoking `mvn package` executes from the start of the lifecycle through `package`. A generator plugin bound to `generate-sources` runs before the compiler when configured properly. Users do not manually list `depends` between phases.

In Gradle, the corresponding relationships are dependencies between tasks:

```kotlin
val generateSource by tasks.registering {
    // Source-generation action goes here.
}

tasks.named("compileJava") {
    dependsOn(generateSource)
}
```

This is only an **ordering pattern**. A real generator task must specify inputs/outputs and register the generated source folder as a source directory for Java compilation. Adding `dependsOn` alone without informing the compiler where generated sources live may leave the new outputs uncompiled.

Gradle does not execute tasks in declaration order within the script. Use `dependsOn` when one task **must run** before another. `mustRunAfter` constrains order **when both tasks are present in the graph**, without causing the preceding task to run on its own.

## 9. Migrating Library and Classpath Configuration

Ant often manages dependencies manually:

```xml
<path id="compile.classpath">
    <fileset dir="lib" includes="**/*.jar"/>
</path>

<javac srcdir="src"
       destdir="build/classes"
       includeantruntime="false">
    <classpath refid="compile.classpath"/>
</javac>
```

Maven and Gradle favor describing dependencies using artifact coordinates and repositories:

Maven:

```xml
<dependencies>
    <dependency>
        <groupId>org.slf4j</groupId>
        <artifactId>slf4j-api</artifactId>
        <version>2.0.16</version>
    </dependency>
</dependencies>
```

Gradle Kotlin DSL:

```kotlin
repositories {
    mavenCentral()
}
dependencies {
    implementation("org.slf4j:slf4j-api:2.0.16")
}
```

The versions above illustrate syntax only; projects must select and manage appropriate versions. During migration, inventory:

1. **Compile-time, runtime, and test libraries**: a single `lib` folder may mix all three.
2. **Required transitive dependencies**: Maven/Gradle normally resolve dependencies transitively, unlike selecting every JAR via a FileSet.
3. **Internal JARs**: are they already in a repository or do they need publishing first? A private artifact repository may be required.
4. **Version conflicts**: the previous Ant build might have accidentally depended on JAR ordering on the classpath.
5. **Packaged application JARs**: a standard JAR is not automatically a "fat JAR"; if the application needs bundled runtime dependencies, redesign packaging accordingly.

Avoid migrating `lib/**/*` wholesale as a broad `fileTree` dependency without inspecting its contents. That hides unused dependencies and version conflicts; explicit coordinates establish proper long-term dependency management.

## 10. Inputs, Outputs, Configuration, and Conditions

### Ant Properties

Ant commonly uses:

```bash
ant -Denv=staging -Drelease.version=1.2.3 dist
```

Properties can affect targets through `if`/`unless` or `${...}` interpolation. During migration, do not keep identical property names and assume they have the same scope or precedence in Maven/Gradle.

### Maven

Maven has POM properties, profiles, and `-D` command-line parameters:

```bash
mvn -Prelease -Drelease.version=1.2.3 verify
```

`-Prelease` activates a profile named `release` if defined in the project; `-Drelease.version` supplies a property usable by plugins/POMs. Profiles are not directly equivalent to Ant targets: a profile can alter dependencies, plugin executions, repositories, or other settings.

### Gradle

Gradle commonly uses project properties via `-P`, accessed in tasks/scripts via the Provider API:

```bash
./gradlew build -PbuildMode=staging
```

Kotlin DSL example:

```kotlin
val buildMode = providers.gradleProperty("buildMode")
    .orElse("development")

tasks.register("showBuildMode") {
    doLast {
        println("Build mode: ${buildMode.get()}")
    }
}
```

`-P` passes a project property; Gradle's `-D` typically sets a JVM system property, so do not treat the two mechanisms as identical. In custom Gradle tasks, prefer the Provider API and explicit input/output declarations rather than reading environment variables uncontrolled at configuration time.

### Target Conditions and Operation Control

If Ant has:

```xml
<target name="publish" if="release.enabled">
    <!-- upload -->
</target>
```

Ant's target `if` checks **whether the property is set**, not necessarily whether its value is `true`. Maven profiles and Gradle's `onlyIf` have their own semantics. Redesign conditions around real requirements: when publishing is permitted, to which target, with what permissions, and which guards block writing or deletion.

Never fold a release operation into default `package` or `build` if Ant previously released only when a dedicated target was invoked. Automated PR builds should never unexpectedly publish artifacts to a production repository.

## 11. Migrating Custom Work: Choosing Solutions by Level

Legacy builds may contain `<exec>` shell calls, `<replace>` file edits, custom `<javac>`, specialized `<zip>`, or Antlib tasks. For each case, evaluate:

| Work Type | Maven | Gradle |
| --- | --- | --- |
| Standard Java compile, resources, tests, JAR | Use standard lifecycle/plugins | Use Java plugin and standard tasks |
| Code generation from schemas | Generator plugin bound to `generate-sources` | Generator task + source directory + dependency |
| Custom resource packaging | Assembly/packaging plugins | `Copy`, `Zip`, `Tar` tasks or `distribution` plugin |
| Metadata validation | Validator/enforcer plugin or suitable goal | Validation task wired into `check`/related task |
| Repository publishing | Deploy plugin and target repo configuration | `maven-publish` + repository |
| Legacy Ant task hard to replace immediately | Temporary `maven-antrun-plugin` | Invoke Ant task via `ant` in Gradle |

Keeping part of Ant temporarily can be a practical stepping stone for highly specialized behavior. However, know precisely what Ant still manages versus what the new lifecycle/tasks orchestrate, and avoid having **two sources of truth** for the same compilation or packaging step.

For instance, once the Maven compiler compiles sources, do not also call Ant's `compile` target from Antrun without clear justification; compiling twice may use different classpaths or output directories.

## 12. Multi-Module Projects: Model Dependencies Instead of Running `subant`

Ant may use `<subant>` or `<ant antfile="...">` to build modules sequentially. When migrating, model inter-module dependencies explicitly:

```text
common
   ↑
service
   ↑
web
```

Maven supports a reactor with a parent/aggregator POM listing `modules` and artifact dependencies between modules. Gradle supports multi-project builds with `settings.gradle.kts` containing `include("common", "service", "web")` and project dependencies such as `implementation(project(":common"))`.

If the old model ran `common` before `service` via target order, but Gradle/Maven omits the dependency declaration between those two modules, builds might only succeed while stale artifacts sit on disk. Therefore, model dependencies using the new tool's native module mechanism.

In CI, instead of invoking sub-builds manually, you can leverage the reactor or task graph to build only required modules and their dependencies as appropriate. Also verify how versions, dependency management, plugin configurations, and publications are shared across modules.

## 13. Preserving Behavioral Equivalence During Migration

When replacing `ant clean dist` with `mvn clean package` or `./gradlew clean build`, the two commands **do not guarantee identical outputs**. Common differences include:

- **Artifact name and location**: Ant may produce `dist/app.jar`; Maven typically produces `target/artifactId-version.jar`; Gradle typically produces `build/libs/name-version.jar`.
- **Manifest**: Ant `jar` may declare `Main-Class` or other attributes; Maven/Gradle need equivalent configuration if the app is launched directly.
- **Resource filtering**: Ant `copy` with `filterset` can substitute tokens; Maven resources plugin or Gradle `processResources` requires explicit filtering rules.
- **Classpath and dependencies**: external JARs, test libraries, plugins, or internal JARs must be declared in the new dependency model.
- **Test suite executed**: test name patterns, frameworks, integration tests, and environment setup may differ.
- **Packaged files**: includes/excludes, stray files, permissions, and archive structure must be reviewed.
- **Creation timestamps and metadata**: ZIP/JAR files can differ byte-for-byte due to timestamps, entry ordering, or metadata even when functionally equivalent.
- **Delete/write/publish behavior**: normal build steps must never accidentally delete out-of-scope files or publish to live systems.

To reduce coupling to legacy file paths, it is best to update downstream scripts/CI to read from the new paths. If compatibility with external systems must be preserved, add an explicit staging/copy task or configure the artifact name in the new tool, documenting why compatibility is needed.

## 14. Phased Migration Workflow

### Phase A: Identify Existing Ant Behavior

1. List targets and dependencies from `build.xml` and imported files.
2. Categorize targets into compile, resources, test, package, distribution, publish, and custom tasks.
3. List source, resource, test, library, config variable, and output paths.
4. Record commands executed by developers and CI, especially default targets and targets with external side effects.

### Phase B: Choose Mappings in the Target Tool

With Maven, start from the standard layout and `compile`/`test`/`package` phases; add plugins only for missing functionality. With Gradle, apply the `java` plugin and standard tasks, adding custom tasks only when genuinely needed.

Specifically avoid **recreating every Ant target as a new Gradle task** if plugins already provide them. For example, do not rewrite `compileJava` using `Exec` calling `javac` when the Java plugin already handles compiler invocation, classpaths, and incremental inputs.

### Phase C: Wire Missing Capabilities

Migrate code generation, code quality checks, distribution packaging, integration tests, and publishing to purpose-built plugins/tasks. Ensure classpaths, generated sources, and artifacts follow the new tool's conventions rather than depending on leftovers from previous runs.

### Phase D: Update Entry Points and CI

| Before with Ant | After with Maven (if applicable) | After with Gradle (if applicable) |
| --- | --- | --- |
| `ant clean compile` | `mvn clean compile` | `./gradlew clean compileJava` |
| `ant test` | `mvn test` | `./gradlew test` |
| `ant clean dist` | `mvn clean package` or assembly goal | `./gradlew clean build` or distribution task |
| `ant verify` | `mvn verify` | `./gradlew check` or `build` |
| `ant publish` | `mvn deploy` if targeting an artifact repo | `./gradlew publish` if plugin configured |

Changing the CI command is only part of the work: update artifact paths, test report paths, cache directories, dependency credentials, Java/Gradle/Maven versions, and publish conditions. A CI system should not keep running both Ant and Maven/Gradle for the same job merely because old commands were never removed.

### Phase E: Compare Outputs and Remove Unused Ant Parts

Once the new tool represents the Ant targets' functionality, audit remaining `ant` calls, duplicated work, and dependencies present only on an author's machine. Ant may be retained for unmigrated work, provided boundaries are explicit and both tools do not manage the same output without agreement.

## 15. Illustrative Scenario: `dist` Target Creating an Application ZIP

Suppose Ant has:

```xml
<target name="dist" depends="jar">
    <zip destfile="dist/catalog.zip">
        <fileset dir="dist" includes="catalog.jar"/>
        <fileset dir="scripts" includes="**/*"/>
    </zip>
</target>
```

Simply migrating to `mvn package` and letting Maven produce only a JAR is **incomplete**: the ZIP and scripts are lost. Map accurately by output:

1. Let Maven `package` or Gradle `jar` build the JAR.
2. Configure the Maven assembly plugin or a Gradle `Zip` task to bundle the JAR together with `scripts`.
3. Preserve directory structure, filenames, required script permissions, and archive contents as required.
4. Update CI to collect `catalog.zip` from the new distribution directory or configure matching names/paths.

If the ZIP is a release artifact, allow the pipeline to publish it only after proper bundling and required checks pass. Do not conflate **creating a distribution** with **deploying to production**.

## 16. Choosing Maven or Gradle When Coming from Ant

There is no single mapping ideal for every project. The choice depends on build characteristics:

| Criterion | Maven Is Often Advantageous When | Gradle Is Often Advantageous When |
| --- | --- | --- |
| Standard Java structure | Stable conventions and lifecycle with minimal custom logic are desired | Also well supported via the Java plugin |
| Workflow customization | Suitable plugins exist to bind into phases | Many custom tasks and an explicit task graph are needed |
| Multi-module | Conventional reactor and POMs fit well | Flexible project dependencies and task logic are desired |
| Dependency management | Standard POMs and dependencyManagement are preferred | Plugin-based dependency and variant configuration is preferred |
| Build logic reuse | Parent POMs, plugins/shared configuration | Convention plugins and custom plugins |
| Ant has many custom tasks | Transition plugins like Antrun may be needed | Ant integration can be used during the transition |

Base the decision on the number of custom targets, output types, ecosystem plugins, CI tooling, and team skills. **Maven is not "renaming targets to phases," and Gradle is not "copying `build.xml` verbatim into custom tasks."** Each tool has idiomatic mechanisms to express the same intent.

## 17. Common Mapping Pitfalls

**Mistake 1: Using `mvn deploy` to replace an application-deployment target.** Maven `deploy` normally uploads artifacts to a remote repository. If legacy Ant restarted servers, build a dedicated deployment pipeline.

**Mistake 2: Mapping targets solely by name.** An Ant `package` target might merely copy files, while `test` might run integration tests. Always read the tasks inside and check outputs.

**Mistake 3: Losing source-generation steps.** Maven/Gradle compiles existing sources yet fails to generate new code because the generator was never wired into compilation phases/tasks.

**Mistake 4: Running unit tests while dropping integration tests.** Ant may have run both in a `verify` target, whereas Maven/Gradle by default runs only configured tests and plugins.

**Mistake 5: Hardcoding old JAR names and directories.** The new build produces versioned artifact names; a CI script still expecting `dist/app.jar` will fail despite successful compilation and packaging.

**Mistake 6: Carrying over every Ant shell command.** Maven and Gradle provide native tasks/plugins that reduce reliance on OS-specific `sh`, `cmd`, `cp`, or `rm` invocations.

**Mistake 7: Relying on `dependsOn` or phase ordering as input validation.** Ordering alone does not verify valid versions, tested artifacts, or release authorization. Safety checks still require explicit definitions.

**Mistake 8: Misunderstanding `mvn install` as application installation.** Maven `install` puts the artifact into the local Maven repository; it does not install an OS service.

## 18. Key Takeaways When Mapping Ant to Maven or Gradle

First, **understand the intent and outputs of each Ant target**. Then map:

- Standard Java work to Maven lifecycle phases/goals or built-in Gradle tasks.
- Custom work to suitable plugins/tasks with explicit dependencies and inputs/outputs.
- Aggregate targets like `dist`/`all` to entry points that produce all required artifacts, without assuming `package` or `build` is automatically equivalent.
- Publish/deploy work to mechanisms matching the true destination and safeguarding release permissions.

**The goal of migration is a build with clear, reproducible behavior using the new tool's proper mechanisms**, not preserving the exact target count or names. When compilation, resources, tests, archives, and releases meet existing requirements with clearer configuration, the mapping is on the right track.
