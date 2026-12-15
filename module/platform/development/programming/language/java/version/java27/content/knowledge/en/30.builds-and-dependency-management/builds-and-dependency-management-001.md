# Maven, Gradle, and Build Lifecycle Structure

> **Scope:** Java 27 — **Builds and Dependency Management** chapter. This lesson compares how Maven and Gradle organize projects, resolve dependencies, compile, test, package, and publish; it explains how **Maven lifecycles/phases/plugin goals** differ from **Gradle initialization/configuration/execution phases and the task dependency graph**. Examples use official Java 27 without requiring preview features or deprecated build approaches. Tool and plugin versions should be verified and pinned per project; at the time of writing, Gradle documentation notes that **starting from Gradle 9.8.0, Java 27 is supported for running Gradle and as a toolchain**.

## 1. What Does Building Mean in a Java Project?

Writing `.java` source code is only part of the software lifecycle. For an application to be verifiable and releasable, the build process typically has to:

1. Determine the project structure, JDK, and related configuration.
2. Download or select the right **dependencies** (libraries) and **build plugins**.
3. Generate sources/resources when the project actually has a code generation step.
4. Compile Java source code into `.class` files.
5. Compile and run unit tests; run other quality checks.
6. Package a JAR/WAR or appropriate application distribution.
7. Verify the packaged artifact and, when authorized, publish it to a repository.
8. Save logs, reports, and metadata to reproduce the build on CI.

Conceptual diagram:

~~~text
Source code + build declarations + JDK/toolchain
                      │
                      ▼
              Dependency resolution
                      │
                      ▼
       Compile → Test → Package → Verify
                      │
                      ▼
        Artifact: JAR / WAR / distribution
                      │
                      ▼
          Publish / Deploy (when needed)
~~~

The sequence above expresses **goals**. Maven and Gradle **do not** organize these steps using the same mechanism:

- Maven uses **lifecycles** with **ordered phases** and **plugin goals bound** to phases.
- Gradle uses a **task graph**: the user requests a task, Gradle determines the dependent tasks that need to run, and can skip `UP-TO-DATE` tasks or retrieve outputs from cache; Gradle's three **phases** describe **how Gradle configures and executes a build**, not a mandatory compile/test/package sequence like Maven.

### 1.1. A Build Tool Is Not a Java Compiler

| Component | Primary Responsibility |
| --- | --- |
| `javac` | Compiles Java source code into class files |
| `java` | Launches the program on the JVM |
| `jar` | Creates/inspects JAR archives |
| Maven | Manages the project model/POM, dependencies, plugins, and lifecycle |
| Gradle | Executes the task graph, dependency configurations, and build logic |
| JDK toolchain | Selects the actual JDK used for compile/test/javadoc |
| Repository | Stores artifacts/plugins along with metadata; **not** a runtime class loader |

Maven/Gradle can invoke `javac` and other tools on your behalf, but that does not mean running `java` will automatically download libraries from Maven Central. Packaging and runtime classpath must be configured properly.

## 2. Choosing Maven or Gradle?

| Aspect | Maven | Gradle |
| --- | --- | --- |
| Build declaration | Primarily `pom.xml` following the Maven project model | `build.gradle.kts` (Kotlin DSL) or `build.gradle` (Groovy DSL) |
| Core mechanism | Lifecycles → phases → plugin goals | Tasks and dependency graph |
| Build conventions | Standard conventions and plugin bindings by packaging | Plugins provide conventions and task graph |
| Multi-module configuration | Parent/aggregator POM, reactor | Multi-project build, `settings.gradle(.kts)`, project dependencies |
| Dependency scope | `compile`, `runtime`, `provided`, `test`... | `api`, `implementation`, `runtimeOnly`, `testImplementation`... |
| Customization | Plugin goals, executions, profiles, extensions | Tasks, plugins, convention plugins, build logic |
| Speedups | Incremental behavior depends on compiler/plugins; Maven extensions/caching depend on setup | Incremental tasks, up-to-date checks, build cache, configuration cache |
| Default output directory | `target/` | `build/` |
| Consistent CI execution | Maven Wrapper `mvnw`, pin plugins/toolchain | Gradle Wrapper `gradlew`, pin distribution/toolchain |

**No single tool wins for every project.** A team with established Maven conventions and a stable plugin ecosystem generally does not need to switch to Gradle just because Gradle has a task graph. Conversely, a system requiring custom build logic, multi-project plugin setups, or fine-tuned caching can benefit from Gradle.

**An important criterion:** a newcomer should be able to run and understand the entire process **on CI** without needing to know which tool version is installed on the author's machine.

## 3. Standard Java Source Structure

Both Maven and Gradle Java plugins support the common layout:

~~~text
hello-build/
├── pom.xml                  # Maven, if Maven is chosen
│   or build.gradle.kts      # Gradle, if Gradle is chosen
├── src/
│   ├── main/
│   │   ├── java/
│   │   │   └── com/example/app/Main.java
│   │   └── resources/
│   │       └── application.properties
│   └── test/
│       ├── java/
│       │   └── com/example/app/...
│       └── resources/
└── ... tool/Wrapper files according to choice
~~~

With this structure, you **do not need** to manually write commands to find each `.java` file. Compiler plugins/tasks are configured to read source sets and resources by convention.

### 3.1. A Sample Program That Works for Both Build Systems

File `src/main/java/com/example/app/Main.java`:

~~~java
package com.example.app;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(greet("Java 27"));
    }

    public static String greet(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return "Xin chào, " + name;
    }
}
~~~

All POM/Gradle examples in this lesson use the same class above. The source requires no JUnit or external dependency, so you can verify **compile/package/run** before adding a test framework. Running on a proper JDK 27 will output:

~~~text
Xin chào, Java 27
~~~

### 3.2. Output and Source Locations Differ

| Content | Maven Default | Gradle Java/Application Plugin Default |
| --- | --- | --- |
| Main sources | `src/main/java/` | `src/main/java/` |
| Test sources | `src/test/java/` | `src/test/java/` |
| Resources | `src/main/resources/` | `src/main/resources/` |
| Compiled main classes | `target/classes/` | `build/classes/java/main/` |
| Test results/reports | `target/surefire-reports/` when using Surefire | `build/test-results/test/` and `build/reports/tests/test/` |
| JAR | `target/<artifactId>-<version>.jar` | `build/libs/<project-name>-<version>.jar` |

Paths are **default conventions** and can be customized by plugins. Do not treat these paths as immutable if the project has configured different outputs.

## 4. Maven: The POM Model and Three Build Lifecycles

A Maven project typically has a `pom.xml` (*Project Object Model*). It declares `groupId`, `artifactId`, `version`, `packaging`, dependencies, build plugins, and other configuration.

Maven has **three independent built-in lifecycles**:

| Lifecycle | Purpose | Typical Phases |
| --- | --- | --- |
| **default** | Build, test, package, verify, install, deploy | `validate`, `compile`, `test`, `package`, `verify`, `install`, `deploy` |
| **clean** | Cleans previous build outputs | `pre-clean`, `clean`, `post-clean` |
| **site** | Generates and publishes the project website/documentation | `pre-site`, `site`, `post-site`, `site-deploy` |

Do not say "the Maven lifecycle is `clean → compile → test → package`." `clean` belongs to a **separate lifecycle**; `mvn clean verify` requests running the clean lifecycle up to the `clean` phase, and then the default lifecycle up to the `verify` phase.

### 4.1. Phases of the Default Lifecycle

~~~text
validate
   │
initialize
   │
generate-sources / process-sources
   │
generate-resources / process-resources
   │
compile
   │
process-test-resources / test-compile
   │
test
   │
package
   │
pre-integration-test → integration-test → post-integration-test
   │
verify
   │
install
   │
deploy
~~~

The diagram omits several intermediate phases for readability; it is **not** a complete list of every phase. Each phase only executes the plugin goals bound to it according to packaging and project configuration.

| Phase | Practical Meaning |
| --- | --- |
| `validate` | Validates configuration and initial conditions |
| `compile` | Compiles production classes |
| `test` | Runs unit tests via the test plugin according to build rules |
| `package` | Creates the artifact, e.g., JAR/WAR |
| `integration-test` | Step intended for integration, when appropriate plugin bindings exist |
| `verify` | Verifies the artifact and results of configured integration tests/checks |
| `install` | Installs the artifact into the **local Maven repository** for use by other projects on the machine |
| `deploy` | Pushes the artifact to the configured **remote repository** |

**Do not** assume `mvn integration-test` is the complete way to run integration tests: setup/teardown and verification steps are typically bound to `pre-integration-test`/`post-integration-test`/`verify`; use `mvn verify` to traverse the fully configured lifecycle.

### 4.2. Running a Phase Runs All Preceding Phases

~~~bash
mvn compile
mvn test
mvn package
mvn verify
mvn install
mvn deploy
~~~

- `mvn test` runs phases prior to `test`, including `compile`.
- `mvn package` also runs `test` if test goals are bound and not skipped.
- `mvn verify` includes packaging and all configured verification steps up to the `verify` phase.
- `mvn install` places the artifact into the local repository **after** the preceding phases.
- `mvn deploy` is the action of **publishing an artifact** to a remote repository; it **does not** mean deploying an application to a production server.

For standard CI quality checks, `mvn verify` is a good starting point; publishing requires a separate pipeline and credentials.

### 4.3. A Phase Is Different from a Plugin Goal

A **phase** such as `compile` is a position in the lifecycle; a **plugin goal** such as `compiler:compile` is the actual action executed by a plugin.

For example, with `jar` packaging, common bindings include:

| Phase | Commonly Bound Plugin Goal |
| --- | --- |
| `process-resources` | `resources:resources` |
| `compile` | `compiler:compile` |
| `process-test-resources` | `resources:testResources` |
| `test-compile` | `compiler:testCompile` |
| `test` | `surefire:test` |
| `package` | `jar:jar` |

When you run `mvn compiler:compile`, you invoke the **goal directly**, without asking Maven to run the entire default lifecycle up to `compile`. For normal build goals, **choosing a phase** is more predictable; invoking a goal directly is useful for diagnostics or special workflows.

### 4.4. Packaging Affects Lifecycle Bindings

`<packaging>jar</packaging>` uses different goals than `war` or `pom`. `pom` packaging is typically used for parent/aggregator models and does not package classes into a JAR like `jar`.

That explains why two POMs both running `mvn package` can produce different artifacts. **A phase is not a rigid script**; it is a hook point for plugin goals.

## 5. Maven: Minimal POM for Java 27

File `pom.xml` for the sample project:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>hello-build</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>27</maven.compiler.release>
    </properties>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.16.0</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Key points:

- `groupId:artifactId:version` are the project's artifact coordinates.
- `packaging=jar` selects JAR packaging bindings.
- `maven.compiler.release=27` tells the compiler to apply Java 27 source/API/class-file target rules via `--release 27`.
- `maven-compiler-plugin` is declared with a **specific version** (3.16.0 per the referenced official documentation), rather than relying on a plugin version implicitly chosen by Maven.
- The build requires **JDK 27** (or a suitable compiler toolchain); declaring `release=27` does not automatically install a JDK 27 compiler.
- This POM **does not yet have a test framework**, so you cannot expect Maven to automatically run JUnit tests. For a real production build, you also need to manage versions of test/packaging/quality plugins according to project policy.

The example above uses POM model `4.0.0` following common Maven structure; it does not require projects to immediately migrate to a Maven 4-specific model just to learn the lifecycle.

### 5.1. Verifying Tools, Building, and Running

~~~bash
java -version
mvn -version
mvn clean verify
java --class-path target/hello-build-1.0.0.jar com.example.app.Main
~~~

Output from `main()`:

~~~text
Xin chào, Java 27
~~~

This is a **regular library/application JAR**, so it is run by specifying the main class via the classpath. Do not use `java -jar target/hello-build-1.0.0.jar` unless there is a `Main-Class` manifest entry and appropriate dependency packaging; by default a JAR is not necessarily executable.

On Windows PowerShell, the commands above work similarly if Maven is on `PATH`. If the repository provides Maven Wrapper, prefer `./mvnw` (Unix) or `.\mvnw.cmd` (Windows) to use the project-managed Maven version.

### 5.2. Directories Created by Maven

~~~text
target/
├── classes/
│   └── com/example/app/Main.class
├── maven-status/           # metadata of some plugins
├── ...                     # build/test results depending on plugins
└── hello-build-1.0.0.jar
~~~

The `target/` directory is build output and is normally not committed to source control. If a pipeline needs to store artifacts, upload/register the artifact separately; do not treat `target/` on a developer machine as a remote release repository.

### 5.3. Running clean Is Not Mandatory Every Time

`mvn clean verify` is suitable when you want to ensure previous outputs are removed. However, running `clean` every time can forfeit the incremental build/cache benefits of some tools and increase build times. Choose clean vs. incremental based on reliability and CI goals; do not treat `clean` by default as a cure for every dependency issue.

## 6. Maven Dependency Declarations and Scopes

Direct dependencies are typically declared under `<dependencies>`:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.slf4j</groupId>
        <artifactId>slf4j-api</artifactId>
        <version>2.0.17</version>
    </dependency>
</dependencies>
~~~

This is an **example of released library coordinates**, not advice to use that exact version for every Java 27 project. In production, verify currently supported releases, security advisories, licenses, and compatibility, then pin a specific version.

Important scopes:

| Maven Scope | On Compile Classpath? | On Runtime Classpath? | Purpose |
| --- | --- | --- | --- |
| `compile` (default) | Yes | Yes | Primary libraries used at compile time and runtime |
| `provided` | Yes | No | Runtime/container provides the library by contract |
| `runtime` | No | Yes | Driver/implementation only needed at runtime |
| `test` | Test only | Test only | Test frameworks/test helpers |
| `import` | Only used in `dependencyManagement` with dependency type `pom` | Not directly | Imports dependency-management entries from a BOM |

Maven also has the `system` scope for compatibility reasons, but **you should not choose it for new dependencies** because it relies on fixed local file paths, which are hard to reproduce and manage. Choose repository dependencies or properly published internal modules.

**Scope is not JPMS `requires`.** Maven resolves artifacts/classpaths at the build level; when a project has `module-info.java`, the Java compiler/runtime still enforces module readability and exports per JPMS.

### 6.1. Transitive Dependencies and Version Conflicts

If A depends on B and B depends on C, Maven can bring C into the graph **transitively**. However, if A's source **directly imports classes from C**, consider declaring C as a **direct dependency** so the contract is explicit rather than relying on an implementation detail of B.

Maven uses dependency version selection rules (including **nearest definition**, and declaration order at the same depth) when the graph has multiple conflicting versions. Do not assume the same `groupId:artifactId` coordinates can simultaneously have multiple effective versions just because two libraries depend on different ones.

Inspect the graph using the Maven Dependency Plugin:

~~~bash
mvn dependency:tree
~~~

The command above requires the dependency plugin to be resolved; the output itself may vary by plugin and project version. For important projects, pin the dependency-plugin version and save the graph in build logs or reports for comparison during updates.

### 6.2. dependencyManagement Does Not Add Dependencies Automatically

A POM snippet:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.slf4j</groupId>
            <artifactId>slf4j-api</artifactId>
            <version>2.0.17</version>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

It **manages dependency version/policy** when the dependency appears, but **does not automatically add SLF4J to the classpath**. To use the library, the project still needs to declare the dependency in `<dependencies>` (or have it brought in via the graph through the normal mechanism).

**Difference from pluginManagement:** `<pluginManagement>` manages plugin versions/configuration; it does not mean every plugin listed there will execute. A goal must have a valid binding via packaging or an appropriate execution/usage declaration.

### 6.3. BOM and import Scope

A BOM (Bill of Materials) in Maven is typically a POM containing `dependencyManagement`. A project can import it:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>com.example.platform</groupId>
            <artifactId>platform-bom</artifactId>
            <version>1.2.3</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

These are **hypothetical illustrative coordinates** to explain the syntax, not a BOM downloadable from Maven Central. Replace them with a real BOM published and verified by your organization or framework. A BOM helps keep versions consistent across a group of libraries, but does not automatically verify whether actual dependencies are API-, JPMS-, and runtime-compatible.

## 7. Gradle: Lifecycle Consisting of Initialization, Configuration, and Execution

Gradle does not use Maven's `compile`, `test`, `package` phases as a rigid timeline. **A single Gradle run** consists of three phases:

~~~text
     ./gradlew build
            │
            ▼
   1. INITIALIZATION
   - reads settings.gradle(.kts)
   - identifies root/subprojects/included builds
            │
            ▼
   2. CONFIGURATION
   - applies plugins
   - evaluates build scripts as needed
   - registers/configures tasks
   - constructs the task dependency graph
            │
            ▼
   3. EXECUTION
   - runs required tasks according to the graph
   - checks UP-TO-DATE / FROM-CACHE / SKIPPED
   - can run in parallel when independent
            │
            ▼
     Build result + outputs
~~~

Detailed steps can change with **configuration cache** and **isolated projects**; the three-phase model remains the foundation for understanding builds.

### 7.1. Initialization: Selecting Participating Projects

File `settings.gradle.kts`:

~~~kotlin
rootProject.name = "hello-build"
~~~

For a multi-project build:

~~~kotlin
rootProject.name = "platform"
include(":core", ":api", ":app")
~~~

Gradle determines which projects exist in the build. It **does not** treat every arbitrary directory under root as a subproject just because the directory contains Java files.

### 7.2. Configuration: Plugins and Task Registration

`build.gradle.kts` expresses tasks, dependencies, and toolchains. Configuration-level statements are evaluated before task actions run, except when Gradle optimizes/restores from configuration cache per contract.

Example:

~~~kotlin
tasks.register("hello") {
    doLast {
        println("Xin chào từ Gradle task")
    }
}
~~~

`tasks.register` **registers the task lazily**; it does not mean `doLast` has already executed. When invoking:

~~~bash
./gradlew hello
~~~

Gradle selects the `hello` task and executes the `doLast` action during the execution phase.

### 7.3. Execution: Running a DAG Rather Than Textual Order

Example:

~~~kotlin
tasks.register("compileSpecial") {
    doLast { println("Compile special files") }
}
tasks.register("packageSpecial") {
    dependsOn("compileSpecial")
    doLast { println("Package special files") }
}
~~~

The command:

~~~bash
./gradlew packageSpecial
~~~

will select `packageSpecial` along with its `compileSpecial` dependency. Not because `compileSpecial` is placed earlier in the file, but because **`dependsOn` creates a dependency edge**.

~~~text
compileSpecial ─────▶ packageSpecial
       │                     │
       └── must finish first ┘
~~~

**Do not** rely on declaration order in `build.gradle.kts` to assume task A must run before B. Declare proper task relationships using task inputs/outputs, `dependsOn`, and other dependency contracts.

### 7.4. Configuration Cache Is Different from Build Cache

- **Configuration cache**: avoids reconfiguring the entire build when relevant inputs/configuration have not changed; has constraints on cacheable build logic.
- **Build cache**: reuses outputs of tasks with matching inputs and cache keys.
- **Up-to-date checks**: skips a task when Gradle determines current outputs already reflect inputs.
- **Daemon**: a long-lived Gradle process that reduces startup cost; not an artifact version cache.

Do not equate `UP-TO-DATE` with `FROM-CACHE`; the first may reuse existing local outputs, whereas the second fetches outputs from a cache. Both require tasks to declare inputs/outputs accurately to ensure correctness.

## 8. Gradle: Java 27 Example with Kotlin DSL

Using the same `src/main/java/com/example/app/Main.java` file from section 3, we create a Gradle **application** project.

File `settings.gradle.kts`:

~~~kotlin
rootProject.name = "hello-build"
~~~

File `build.gradle.kts`:

~~~kotlin
plugins {
    application
}

group = "com.example"
version = "1.0.0"

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(27)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 27
}

application {
    mainClass = "com.example.app.Main"
}
~~~

This is a **Kotlin DSL** (`.gradle.kts`) example, not Groovy DSL. The blocks follow the conventions of the Gradle `application` plugin:

- `application` applies the Java plugin and adds tasks for running and packaging the application.
- `mavenCentral()` specifies a repository source for external dependencies **when declared**; it does not force the current application to need external libraries.
- `java.toolchain.languageVersion=27` requests JDK 27 for Java work that supports toolchains.
- `options.release=27` configures the compiler `--release 27`, verifying corresponding Java language/API/classfile targets.
- `mainClass` specifies the FQN of the class with the entry point.
- `JavaCompile` is the task type recognized by Kotlin DSL via the Gradle API; run with a Gradle version that supports Java 27.
- The ability to **auto-download a JDK toolchain** when the machine lacks JDK 27 depends on the environment's toolchain download repositories/auto-provisioning configuration. **Declaring a toolchain does not guarantee every offline machine automatically has JDK 27.**

### 8.1. Gradle Version Requirements to Run Java 27

According to the **Gradle Compatibility Matrix** checked at the time of writing, Java **27** support is announced starting from:

| Requirement | Documented Gradle Release |
| --- | --- |
| Using Java 27 as a **toolchain** to compile/test | **9.8.0 and later** |
| Using Java 27 as the JVM **running Gradle/daemon** | **9.8.0 and later** |

Gradle **9.9.2** can be used as an example of an officially announced compatible release. **Do not** assume "installing JDK 27" is enough for any old Gradle version to run on JDK 27; consult the compatibility matrix of the actual Gradle version.

To check Gradle's runtime:

~~~bash
./gradlew --version
~~~

The output displays the Gradle version, Launcher JVM, Daemon JVM, and environment details depending on the release. Compiling a project with toolchain 27 **does not force** the Gradle daemon to always run on the same JDK if the Gradle version supports such configuration. However, if you want the Gradle daemon to **run** on JDK 27, a compatible Gradle version must be used.

### 8.2. Using the Gradle Wrapper

For a project that already has the Wrapper:

~~~bash
./gradlew clean build
./gradlew run
~~~

On Windows PowerShell:

~~~powershell
.\gradlew.bat clean build
.\gradlew.bat run
~~~

The Wrapper determines the Gradle version via `gradle/wrapper/gradle-wrapper.properties`. For a **new project without a Wrapper**, generate it from a suitable installed Gradle version:

~~~bash
gradle :wrapper --gradle-version 9.9.2
~~~

The command generates or updates files such as:

~~~text
gradlew
gradlew.bat
gradle/wrapper/gradle-wrapper.jar
gradle/wrapper/gradle-wrapper.properties
~~~

Commit the **valid tool-generated Wrapper files** so the team and CI use the same Gradle version, and consider configuring distribution checksum verification when required by supply-chain policy. **Do not** download an untrusted `gradle-wrapper.jar` and commit it, or manually copy an arbitrary JAR named like the Wrapper.

### 8.3. Running the Program and Viewing Output

~~~bash
./gradlew run
~~~

The `run` task comes from the Application plugin; it runs the main class with the runtime classpath configured by Gradle. Output from the application:

~~~text
Xin chào, Java 27
~~~

To create the JAR and verify via the task graph:

~~~bash
./gradlew build
~~~

Typical JAR output:

~~~text
build/libs/hello-build-1.0.0.jar
~~~

This is normally a **thin JAR** containing the project's classes/resources. It **does not automatically embed all external runtime dependencies**. With the Application plugin, distribution tasks like `distZip`/`installDist` can package scripts and dependencies per plugin conventions; that is a better choice than assuming the JAR is a "fat JAR".

Running with `java -cp build/libs/hello-build-1.0.0.jar com.example.app.Main` works for this sample because it has no external dependencies. When adding dependencies, you must provide a proper runtime classpath or distribution.

### 8.4. Java/Application Plugin Task Graph Diagram

~~~text
compileJava ──┐
processResources ──▶ classes ──▶ jar ──┐
                                        │
compileTestJava ──▶ testClasses ──▶ test ──▶ check
                                        │    │
                                        └────┼──▶ build
                                             │
                          jar ──▶ assemble ──┘
~~~

This is a **conceptual diagram and does not list all edges/tasks**; specific relationships may include test runtime dependencies and tasks added by other plugins.

| Task | Role |
| --- | --- |
| `compileJava` | Compiles `main` sources |
| `processResources` | Processes/copies resources |
| `classes` | Aggregate task for compiled classes/resources |
| `compileTestJava`, `testClasses` | Prepares test classes |
| `test` | Runs configured tests via the test framework |
| `jar` | Packages the project's JAR |
| `assemble` | Aggregates output artifact tasks |
| `check` | Aggregates verification tasks, including tests when configured |
| `build` | Lifecycle task depending on `assemble` and `check` |
| `clean` | Cleans build outputs per Gradle setup |
| `run` | Runs the entry point when the Application plugin is present |

Do not assume `./gradlew assemble` automatically runs unit tests; it is primarily for artifact assembly. `./gradlew build` includes verification via `check` per Java plugin conventions.

## 9. Maven Lifecycle vs. Gradle Task Graph: Command Comparison

| Goal | Maven | Gradle (Java/Application) |
| --- | --- | --- |
| Check tool version | `mvn -version` | `./gradlew --version` |
| Compile production code only | `mvn compile` | `./gradlew classes` or `compileJava` |
| Run configured unit tests | `mvn test` | `./gradlew test` |
| Create artifact | `mvn package` | `./gradlew assemble` or `jar` |
| Full verification build | `mvn verify` | `./gradlew build` |
| Fresh verification build | `mvn clean verify` | `./gradlew clean build` |
| Publish to local Maven repo | `mvn install` | Requires `maven-publish` and an appropriate publish-to-Maven-local task |
| Publish to remote repository | `mvn deploy` | Requires publishing plugin, credentials, and repository task/config |
| Inspect dependency graph | `mvn dependency:tree` | `./gradlew dependencies` |
| Inspect why a version was chosen | Dependency tree/effective POM | `./gradlew dependencyInsight --dependency <name> --configuration runtimeClasspath` |
| Run application main | `java -cp target/...jar ...` (or appropriate plugin) | `./gradlew run` if `application` plugin is applied |

**This is a goal-based mapping**, not a claim that each pair of commands has identical semantics:

- `mvn package` traverses Maven phases up to package, typically including unit tests.
- `./gradlew assemble` is not strictly equivalent to Maven `package` regarding running tests.
- `mvn verify` only runs bound verification goals; `./gradlew build` only runs verification tasks present in the graph.
- `mvn deploy` is artifact repository publication; deploying an application to the cloud/Kubernetes requires different pipelines/plugins.

## 10. Gradle Dependencies, Configurations, and Java Library API

In Gradle, dependencies are declared in **configurations**:

~~~kotlin
dependencies {
    implementation("org.slf4j:slf4j-api:2.0.17")
    // Only add the following line if the project actually uses an SLF4J backend:
    // runtimeOnly("org.slf4j:slf4j-simple:<version-da-xac-minh>")
}
~~~

Illustrative coordinates and `version` must be updated according to the project's dependency policy; `<version-da-xac-minh>` is inside a comment, **not a resolvable version syntax**.

Common configurations:

| Gradle Configuration | Meaning |
| --- | --- |
| `implementation` | Library used for project compile and runtime; not exposed as compile API to consumers via the Java Library plugin |
| `api` | Dependency present in the API contract of the **`java-library` plugin** so consumers can compile |
| `compileOnly` | Needed only at compile time, not automatically present at runtime |
| `runtimeOnly` | Needed only at runtime |
| `testImplementation` | Needed for test compilation/execution |
| `testRuntimeOnly` | Needed only for test runtime |
| `annotationProcessor` | Tools run during annotation processing, do not automatically become application runtime dependencies |

`api` **is not available** in every Java project: to declare `api(...)`, apply the `java-library` plugin (or a plugin that provides the corresponding configuration).

Library public API example:

~~~kotlin
plugins {
    `java-library`
}

dependencies {
    api("org.slf4j:slf4j-api:2.0.17")
}
~~~

In a real library, only use `api` if types from the dependency appear in the **public API** that consumers must compile against. If the dependency is only used internally in the implementation, keep it in `implementation` to reduce compile classpath coupling.

### 10.1. Gradle Dependency Resolution and Variant-Aware Selection

Gradle uses metadata/configurations/attributes to select the appropriate **variant** for a dependency (e.g., API vs. runtime elements). In a multi-project build with `java-library`:

- The consumer compile classpath can use the library's `apiElements`.
- The runtime classpath requires `runtimeElements` and the appropriate implementation dependencies.
- An implementation-only dependency does not necessarily get exposed on the consumer's compile classpath.

This differs from thinking "every transitive JAR appears identically at compile time and runtime." When a dependency is missing only at runtime, inspect **which configuration is actually resolved**, not just the dependency declaration.

### 10.2. Debugging Dependency Graphs

View all dependencies:

~~~bash
./gradlew dependencies
~~~

Select a specific configuration:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Explain why a module was selected:

~~~bash
./gradlew dependencyInsight --dependency slf4j-api --configuration runtimeClasspath
~~~

When there is a version conflict, `dependencyInsight` output is useful to inspect requested versions, constraints, and selection reasons. Gradle has **conflict resolution/constraints/platforms** mechanisms that differ from Maven nearest-definition; do not mechanically apply Maven rules to Gradle.

### 10.3. Gradle Platforms and Version Catalogs

For multi-module projects, Gradle supports:

- **Platform/BOM** to manage version constraints for a group of dependencies.
- **Version catalogs** (typically `gradle/libs.versions.toml`) to centrally declare aliases and versions.
- **Dependency constraints** to control allowed/preferred/strict versions.
- **Dependency locking** to record resolved dependency versions for reproducible builds.

A version catalog can contain:

~~~toml
[versions]
slf4j = "2.0.17"

[libraries]
slf4j-api = { module = "org.slf4j:slf4j-api", version.ref = "slf4j" }
~~~

Used from Gradle Kotlin DSL:

~~~kotlin
dependencies {
    implementation(libs.slf4j.api)
}
~~~

**A version catalog is not a lock file**: aliases and requested versions do not guarantee every transitive version is pinned. When stronger reproducibility is needed, add appropriate locking/verification.

## 11. Unit Tests, Integration Tests, and Build Conventions

A build succeeding only after compilation **does not** prove the application has correct business logic. Conversely, writing test sources in `src/test/java` is **not enough** if the project has not declared an appropriate test framework and task/plugin.

### 11.1. Maven: Surefire and Failsafe Have Different Roles

A common Maven setup:

- **Surefire**: runs unit tests in the `test` phase.
- **Failsafe**: runs integration tests via goals bound to `integration-test` and `verify`.
- Class naming/test framework conventions must match the exact plugin version and test engine.

Example **illustrative** block for plugin boundaries (pin versions verified in the project):

~~~xml
<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.5</version>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-failsafe-plugin</artifactId>
            <version>3.5.5</version>
            <executions>
                <execution>
                    <goals>
                        <goal>integration-test</goal>
                        <goal>verify</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
~~~

The snippet above is **a block to integrate into a valid POM**, not a complete `pom.xml` file. Before using in production, verify plugin versions exist/are supported, the test framework provider, and test discovery patterns for that plugin version. Adding plugins **does not automatically create integration tests** if no test sources/engine exist yet.

### 11.2. Gradle: The test Task Is a Task in the Graph

When using the Java plugin, Gradle provides the `test` task. With JUnit Platform:

~~~kotlin
tasks.test {
    useJUnitPlatform()
}
~~~

Simply adding `useJUnitPlatform()` **does not automatically add JUnit libraries** to the classpath. You must declare the JUnit API/engine (or appropriate library suite) with verified versions; JUnit versions can change over time.

You can create a separate integration test task in Gradle using a source set/JVM test suite plugin, then attach this task to `check` if you want it part of a full build. **Do not** assume `./gradlew build` automatically finds every `*IT.java` in the repository without configuration.

### 11.3. How to Try a Test Class?

Assuming JUnit Jupiter and a suitable test engine are available, a simple unit test for `Main.greet()` might be:

~~~java
package com.example.app;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class MainTest {
    @Test
    void greetsNonBlankName() {
        assertEquals("Xin chào, An", Main.greet("An"));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(IllegalArgumentException.class,
                () -> Main.greet(" "));
    }
}
~~~

Place the file at `src/test/java/com/example/app/MainTest.java`. **Dependency note**: this example will not run with just the two minimal build files from sections 5 and 8 because JUnit has not been declared yet; you must add a compatible dependency and runner first. This clearly illustrates the difference between **source layout conventions** and **dependency/plugin configuration**.

## 12. Multi-Module Maven and Multi-Project Gradle

### 12.1. Maven Reactor and Parent/Aggregator POM

Example repository:

~~~text
platform/
├── pom.xml                 # parent/aggregator
├── core/
│   └── pom.xml
├── api/
│   └── pom.xml
└── app/
    └── pom.xml
~~~

The parent/aggregator POM can declare:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example</groupId>
    <artifactId>platform-parent</artifactId>
    <version>1.0.0</version>
    <packaging>pom</packaging>
    <modules>
        <module>core</module>
        <module>api</module>
        <module>app</module>
    </modules>
</project>
~~~

The snippet is an illustrative parent/aggregator POM; `core/pom.xml`, `api/pom.xml`, and `app/pom.xml` must declare appropriate coordinates/parent/dependencies to form a complete build.

Key points:

- **Aggregation:** `<modules>` allows the Maven reactor to identify member projects in a build.
- **Inheritance:** `<parent>` in child POMs allows inheriting certain configuration/version policies.
- A POM can act as an aggregator without necessarily being the parent of every module; these are **two different relationships**.
- **Inter-module dependencies** are declared via dependency coordinates; they are not generated automatically just by having `<module>api</module>`.

Example from root:

~~~bash
mvn -pl app -am verify
~~~

`-pl app` selects the `app` project; `-am` also builds reactor projects required by the selected module. Correct artifact dependencies/child POMs are required for Maven to form a valid graph.

### 12.2. Gradle Multi-Project and Project Dependencies

File `settings.gradle.kts`:

~~~kotlin
rootProject.name = "platform"

include(":core", ":api", ":app")
~~~

Example `app/build.gradle.kts`:

~~~kotlin
plugins {
    application
}

dependencies {
    implementation(project(":api"))
    implementation(project(":core"))
}
~~~

When running:

~~~bash
./gradlew :app:build
~~~

Gradle selects the `build` task in `:app` and the necessary task dependencies in related subprojects. The task path `:app:build` differs from Maven's `install` phase: it does not automatically publish all artifacts to a local repository.

**Do not** equate `include(":api")` in settings with `implementation(project(":api"))` in a project: one defines the project structure, while the other declares code/artifact dependencies between projects.

## 13. Build Reproducibility and Tool Version Management

A build that "works on my machine" is not automatically reproducible on CI. Variable inputs must be controlled:

| Input | Why It Matters | How to Control |
| --- | --- | --- |
| JDK | Syntax/API/class file/annotation processors | Java toolchain, Maven toolchains, `--release` |
| Maven/Gradle distribution | Build engine, plugin resolution, DSL compatibility | Wrapper and version policy |
| Build plugins | Code executing during the build | Pin plugin versions, review changelogs |
| Direct dependencies | Library API and ABI | Explicit version declarations, controlled upgrades |
| Transitive dependencies | Can change via metadata/constraints | BOM/platform, dependency graph, Gradle locking |
| Repository endpoints | Artifact provenance/availability | Repository allowlist, controlled mirror/proxy |
| OS/locale/timezone | Tests/resource processing can depend on environment | Explicit build/test configuration |
| Environment/secrets | Build/publish requires credentials that must not leak | Secret store, CI credentials, never commit secrets |
| Generated artifacts | Code generation can depend on tool versions | Pin generators, test outputs and schemas |

### 13.1. Maven Wrapper and Gradle Wrapper

- Maven Wrapper: `mvnw` / `mvnw.cmd` scripts along with wrapper configuration in the repository. Used to select the project's Maven distribution.
- Gradle Wrapper: `gradlew` / `gradlew.bat`, `gradle-wrapper.jar`, and `gradle-wrapper.properties`.

**Do not** assume the Wrapper automatically installs JDK 27. The Wrapper pins the **build tool version**; the compiler JDK still must be installed or provisioned according to toolchain policy.

### 13.2. Pinning Versions Does Not Mean Artifacts Are Always Immutable

With Maven, non-`-SNAPSHOT` versions generally aim for stable artifacts, but a misconfigured repository or overwritten artifact can return different data for the same coordinates. With Gradle, dynamic versions (`1.+`, ranges) or changing modules cause the dependency graph to fluctuate if uncontrolled.

To improve reproducibility:

- Avoid dynamic versions in release builds.
- Record selected dependency versions.
- Use Gradle dependency locking where appropriate.
- Verify artifact checksums and signatures, especially for build plugins and transitive libraries.
- Use controlled repositories and safe upgrade policies.
- Build the artifact once in the pipeline and **promote the exact tested artifact**, rather than rebuilding in a different environment and assuming they are identical.

### 13.3. Gradle Dependency Locking

Example configuration that can be added to a Gradle build:

~~~kotlin
dependencyLocking {
    lockAllConfigurations()
}
~~~

To generate/update lock state, run tasks that resolve the configurations to lock with the option:

~~~bash
./gradlew dependencies --write-locks
~~~

The lock file is typically named `gradle.lockfile` and should be committed when build policy requires version locking. **Note:** merely enabling locking without a lock state does not lock every transitive artifact; configurations and resolution conditions must be reviewed. Locking also does not prove an artifact was published from a trusted source.

### 13.4. Gradle Dependency Verification

Gradle has an integrity/provenance verification mechanism using checksums and signatures via `gradle/verification-metadata.xml`. Example to generate initial metadata:

~~~bash
./gradlew --write-verification-metadata sha256 help
~~~

Then **review the metadata** and check checksum sources/trusted keys. The bootstrapping command can record **artifacts that were already tampered with beforehand**, so generating the file successfully is not a security guarantee by itself.

### 13.5. Java Toolchain and --release Are Two Different Controls

| Setting | Selects Actual JDK? | Restricts Java SE API to Target? |
| --- | --- | --- |
| Maven `maven.compiler.release=27` | Does not automatically select/install JDK | Yes, with a compiler supporting `--release 27` |
| Maven Toolchains Plugin/Toolchain config | Selects JDK toolchain for compatible plugins | Does not replace `--release` if strict cross-compilation is needed |
| Gradle `java.toolchain.languageVersion=27` | Yes, for toolchain-aware tasks | Selects compiler only; configure `options.release` to target an older API |
| Gradle `JavaCompile.options.release=27` | Does not auto-provision JDK | Yes |
| `JAVA_HOME` | Affects default runtime of tools | Does not block using newer APIs |
| IDE Project SDK | Used for IDE/build integration | Does not guarantee CI matches IDE |

When releasing a library for Java 21 while building on JDK 27, use `--release 21` to restrict syntax/classfile/public Java APIs to Java 21; **do not** only set bytecode target version 21 and assume all Java 27 APIs still run on Java 21.

## 14. CI: Build, Test, Package, and Publish Are Distinct Boundaries

A safe release pipeline should clearly separate:

~~~text
Source checkout
   │
   ▼
Resolve JDK + wrapper + dependencies
   │
   ▼
Compile + unit tests
   │
   ▼
Package
   │
   ▼
Integration tests + static/security checks
   │
   ▼
Verify checksums / produce reports
   │
   ▼
Store immutable artifact
   │
   ▼
Publish to repository (authorized release stage)
   │
   ▼
Deploy application (separate stage, if applicable)
~~~

Illustrative Maven CI:

~~~bash
./mvnw -B --no-transfer-progress verify
~~~

Illustrative Gradle CI:

~~~bash
./gradlew --no-daemon build
~~~

These commands require existing Wrapper files, available JDK/toolchains/dependencies, and a build with configured tests/checks. `--no-daemon` is an option for specific CI environments; it **is not guaranteed to always make Gradle faster or safer**—Gradle has daemon guidelines for CI depending on version and resources.

**Do not publish in regular test jobs** when you only need to verify the build. `mvn deploy` or Gradle `publish` is a side-effect step requiring repository permissions, version/release policy, and credentials. Store artifacts/reports separately from temporary outputs.

## 15. Diagnosing Build Failures

Not every build error is a Java source error. Classifying by the **first failing phase** saves much more time than clearing caches or randomly changing plugin versions.

| Symptom | Likely Cause | Priority Check |
| --- | --- | --- |
| `invalid target release: 27` | Compiler JDK in use is lower than 27 | `java -version`, `mvn -version`, Gradle toolchain/JDK settings |
| Gradle fails to run on Java 27 | Gradle distribution is too old | Compatibility Matrix, `./gradlew --version`; use 9.8.0+ |
| `No matching toolchains found` | JDK 27 is missing and no download repository is configured | Installed JDKs, Gradle toolchain provisioning |
| Maven plugin cannot be resolved | Wrong plugin repository/network/credentials/version | POM plugin versions, `mvn -e`, `mvn -X` |
| `Could not resolve dependencies` | Dependency coordinates or repository metadata/credentials error | Repository config, `dependency:tree` / Gradle `dependencies` |
| `NoClassDefFoundError` at runtime | Runtime classpath missing a library or ABI conflict | `runtimeClasspath`, JAR contents, dependency graph |
| `NoSuchMethodError` after library upgrade | Runtime JAR does not match compile ABI | `javap -s` on artifacts, resolved dependencies |
| Unit tests not executed | Missing test engine/provider, test task has no inputs/wrong naming | Surefire/Failsafe/JUnit config or Gradle `useJUnitPlatform()` |
| Integration tests not executed | Missing Failsafe executions or Gradle test suite/task wiring | Actual `verify` or `check` graph |
| Gradle task unexpectedly `UP-TO-DATE` | Incorrectly declared inputs/outputs or task truly unchanged | `--info`, task inputs/outputs, and build logic |
| Gradle configuration cache error | Build logic reads cache-incompatible state | Configuration cache report, refactor task/provider usage |
| Tests pass in IDE but fail on CI | Different JDK/locale/timezone/test dependencies/OS | Wrapper, toolchain, test runtime classpath, and env |
| `module not found` at runtime | Mismatch between module path and `module-info.java` | Module descriptor, packaging, compiler/module run config |
| Publish returns `401/403` or missing repository | Wrong credentials/permissions/target repository | CI secret scopes, publish config, network |

### 15.1. Viewing the Maven Effective POM

A Maven project can inherit a parent POM, BOM, and pluginManagement, making the effective configuration differ from the lines visible in a child POM.

~~~bash
mvn help:effective-pom
mvn dependency:tree
mvn -e verify
~~~

- `help:effective-pom` shows the computed configuration according to the Maven model.
- `dependency:tree` describes the dependency graph.
- `-e` adds exception stack traces; `-X` enables deeper debug logging when needed.

Be careful when sharing `-X` logs or effective POMs: build configurations may contain internal URLs, system properties, and sensitive information. Use masking/redaction before attaching logs to public issues.

### 15.2. Viewing the Gradle Task Graph and Dependency Version Reasons

~~~bash
./gradlew tasks --all
./gradlew help --task build
./gradlew build --dry-run
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency slf4j-api --configuration runtimeClasspath
~~~

`--dry-run` shows the planned tasks in the graph without executing task actions; it does not prove a real build will pass or have the same cache hits as a real run.

When logs are needed:

~~~bash
./gradlew build --info
~~~

`--debug` is even more detailed but can be very large and sensitive. **Do not** use `--refresh-dependencies` or delete all of `~/.gradle` as a knee-jerk reaction when the error is in code/build logic: refreshing can increase network cost, while deleting cache often masks the root cause instead of fixing it.

### 15.3. Distinguishing Network, Cache, and Artifact Integrity

Maven/Gradle usually cache metadata and artifacts to reduce repository load. When offline:

- Maven `-o` or `--offline` requires **all** needed artifacts/plugins to be cached; nothing guarantees a never-downloaded dependency will appear.
- Gradle `--offline` likewise cannot resolve artifacts missing from the appropriate cache.
- If a checksum/signature mismatches, **do not hastily bypass verification**; verify the artifact source and repository.
- A version removed from an upstream repo or changed repository credentials are also valid reasons why an earlier build passed while a new CI run fails.

For builds requiring supply-chain assurance, controlled dependency verification and logging are better than disabling TLS/checksum checks.

## 16. Java 27 and the Module Path When Building with Maven/Gradle

Maven and Gradle manage dependencies **at the build level**, whereas **JPMS** manages readability/exports of Java named modules. The two problems overlap, but are not identical.

If source contains `module-info.java`:

~~~java
module com.example.app {
    requires java.logging;
}
~~~

A build tool can determine the module path to compile/run per JPMS if plugins/tooling are configured compatibly. However:

- A dependency on the Maven/Gradle classpath is not automatically a named module.
- A `requires` name is a **module name**, not necessarily identical to Maven `artifactId` or a Gradle project path.
- Automatic modules derive their names from the manifest or JDK derivation rules and must be verified.
- Packages must be `exports`-ed to the right targets; `public` does not automatically cross JPMS boundaries.
- An application with tests/annotation processors/reflection may need module path configuration or specific `--add-opens`, but you should not open entire modules just to mask configuration errors.

With the Gradle Application plugin, a named-module application also declares:

~~~kotlin
application {
    mainModule = "com.example.app"
    mainClass = "com.example.app.Main"
}
~~~

The module/entrypoint example above is only valid when the real source declares a module and class of those exact names. For an app **without** `module-info.java`, `mainClass` as in section 8 is sufficient.

Separate three steps for diagnosis:

~~~text
Dependency manager selects artifacts/versions
                    │
                    ▼
Java compiler inspects compile classpath/module path
                    │
                    ▼
JVM at runtime inspects the proper classpath/module graph
~~~

Build success does not automatically prove the executable distribution contains all runtime dependencies, especially when packaging a thin JAR. Always inspect the actual released artifact.

## 17. Custom Build Logic: Writing Safe Tasks and Avoiding Configuration Side Effects

One of the biggest differences is that Gradle lets you write flexible build logic in Kotlin/Groovy DSL. Flexibility does not mean you should run work during evaluation of `build.gradle.kts`.

**Anti-pattern example**:

~~~kotlin
// Runs during the configuration phase, even when the user only invokes "tasks":
// println(file("generated/report.txt").readText())
// val output = java.io.File("build/out.txt")
// output.writeText("generated") // side effect during configuration
~~~

Consequences:

- Unnecessary work runs even when no matching task is requested.
- Configuration cache becomes difficult to reuse.
- Lack of clear task inputs/outputs for Gradle to apply up-to-date/build cache checks.
- Script evaluation order and side effects can cause failures across environments.

For work that should run per task, use lazy task registration and declare appropriate outputs/inputs:

~~~kotlin
tasks.register("generateGreeting") {
    val outputFile = layout.buildDirectory.file("generated/greeting.txt")
    outputs.file(outputFile)

    doLast {
        val output = outputFile.get().asFile
        output.parentFile.mkdirs()
        output.writeText("Xin chào từ Gradle", Charsets.UTF_8)
    }
}
~~~

This is a **teaching example for task actions**, not a fully optimized task class for configuration cache and build cache in production. For complex tasks, define a custom task type with `@Input`, `@OutputFile`, `@TaskAction`, and Providers/Property APIs so Gradle understands inputs/outputs and properly supports caching/isolated execution.

With Maven, do not put custom logic into the POM as uncontrolled shell scripts just because the Maven lifecycle can invoke plugins. Use a maintained plugin goal, configure its execution in an appropriate phase, and clearly define which task owns generated sources/resources.

## 18. Common Misconceptions

| Misconception | Why It Is Incorrect | Correct Understanding |
| --- | --- | --- |
| "Maven and Gradle use the same build lifecycle" | Maven has phases; Gradle has a task graph and three configuration/execution phases | Compare by **goal** rather than forcing identical names |
| "`mvn clean test` is one phase" | `clean` and `test` belong to two lifecycles | Two sequential phase requests in one invocation |
| "`mvn package` only packages the JAR" | It runs preceding phases, including test when bound | Use lifecycle semantics |
| "`mvn deploy` deploys the app to Kubernetes" | Maven's deploy phase publishes the artifact to a repository | Separate artifact publication from application deployment |
| "`pluginManagement` automatically runs every declared goal" | It manages versions/config, not executions | Bind goals or use valid packaging/plugin configuration |
| "`dependencyManagement` automatically adds JARs" | Only governs dependency when used | Declare direct dependencies appropriately |
| "A BOM is a dependency lock file" | A BOM manages constraints, not locking all artifact resolution in all tools | Use locking/verification as needed |
| "`./gradlew assemble` always runs unit tests" | `assemble` focuses on packaging | Use `build`/`check` when verification is needed |
| "A task placed higher runs first" | Gradle executes by dependencies/task graph | Use `dependsOn` and task inputs/outputs |
| "Gradle's configuration phase is when `compileJava` runs" | Compiling is a task action in the execution phase | Distinguish register/configure from execute |
| "Having toolchain 27 lets any old Gradle run on JDK 27" | Gradle versions have a compatibility matrix | Use a Gradle release confirmed to support JDK 27 |
| "Setting `sourceCompatibility=21` alone suffices for Java 21" | Does not block all Java 27 APIs | Use `options.release=21`/`--release 21` |
| "Gradle `implementation` always becomes public API for consumers" | `java-library` distinguishes `api` and `implementation` | Expose only dependencies truly in the API |
| "Using test annotations automatically provides a test engine" | Framework/runner must be on test classpath and configured | Pin test dependency/provider and run the actual task |
| "Adding direct dependencies has no impact" | Larger ABI/supply-chain failure surface | Only add what is actually used and audit regularly |
| "Every JAR with `Main.class` runs with `java -jar`" | JAR needs manifest and proper runtime deps | Check launcher/packaging/distribution |
| "Enabling build cache makes every task cacheable" | Tasks need proper inputs/outputs and cacheability | Inspect task implementations and build outputs |
| "One green CI run proves reproducibility" | Implicit inputs/dynamic versions/remote repos can change | Pin tooling and verify artifacts across environments |

## 19. Java 27 Build Design and Review Checklist

- [ ] Clearly chosen Maven or Gradle as the source of truth for the primary build.
- [ ] Repository has the corresponding Wrapper using a team-verified build tool version.
- [ ] JDK 27/toolchain 27 is available on developer machines and CI.
- [ ] If running Gradle on Java 27, the Gradle version meets the support threshold (9.8.0+ per current Compatibility Matrix).
- [ ] Configured `--release 27` or another target release matching the release contract.
- [ ] Source sets/resources/tests have a consistent layout.
- [ ] Maven POM has explicit versions for compiler/test/packaging plugins actually used.
- [ ] Gradle build scripts separate settings, configuration, and task execution.
- [ ] Each custom task declares reasonable dependencies, inputs/outputs, and side effects.
- [ ] Dependency scopes/configurations reflect true compile/runtime/test usage.
- [ ] Does not implicitly rely on transitive JARs when source directly uses their APIs.
- [ ] Dependency graphs can be inspected via `dependency:tree` or `dependencies`/`dependencyInsight`.
- [ ] BOMs/platforms/version catalogs are used properly and not confused with lock files.
- [ ] Critical versions and plugins are pinned; dynamic versions/SNAPSHOTs are restricted for releases.
- [ ] Dependency integrity/provenance checks exist per organization policy.
- [ ] Build tests/verification actually have a test engine and configured tasks/goals.
- [ ] Integration tests are not skipped merely by running a shorter phase/task.
- [ ] Thin JAR, executable JAR, and full distribution are clearly distinguished.
- [ ] Multi-module/module-path/JPMS builds are tested at both compile time and runtime.
- [ ] CI archives test reports, dependency failures, and artifact metadata as needed.
- [ ] Publishing to remote repositories is separated from regular verification builds.
- [ ] Build logs do not leak tokens, credentials, or internal repository secrets.
- [ ] Reproducible via a few documented commands from a clean checkout.
- [ ] Tools/dependencies are updated periodically under control, comparing build graphs and test results afterward.

## 20. Official Documentation

### Maven

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html) — three lifecycles, phases, and plugin goals.
- [Apache Maven — Running Maven](https://maven.apache.org/run.html) — CLI syntax and choosing phases.
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html) — scopes, transitives, conflict mediation, and dependencyManagement.
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html) — `pom.xml` structure, inheritance, plugins, and project metadata.
- [Apache Maven Compiler Plugin — Setting --release](https://maven.apache.org/components/plugins/maven-compiler-plugin/examples/set-compiler-release.html) — restricting Java language/API/class-file targets with `maven.compiler.release`.
- [Apache Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/) — unit tests, engines/providers, and plugin goals.
- [Apache Maven Failsafe Plugin](https://maven.apache.org/surefire/maven-failsafe-plugin/) — integration tests and `integration-test`/`verify` goals.

### Gradle

- [Gradle — Build Lifecycle](https://docs.gradle.org/current/userguide/build_lifecycle.html) — initialization/configuration/execution and the task graph.
- [Gradle — Java Plugin](https://docs.gradle.org/current/userguide/java_plugin.html) — `compileJava`, `test`, `assemble`, `check`, `build`.
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html) — `run`, `mainClass`, `distZip`, `installDist`.
- [Gradle — Compatibility Matrix](https://docs.gradle.org/current/userguide/compatibility.html) — Java 27 support milestones and Gradle runtime/toolchains.
- [Gradle — Toolchains for JVM Projects](https://docs.gradle.org/current/userguide/toolchains.html) — `java.toolchain` and `options.release`.
- [Gradle — Dependency Configurations](https://docs.gradle.org/current/userguide/dependency_configurations.html) — `api`, `implementation`, `runtimeOnly`, test scopes.
- [Gradle — Gradle Wrapper](https://docs.gradle.org/current/userguide/gradle_wrapper.html) — creating, using, and pinning Gradle distributions.
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html) — reusing configuration state.
- [Gradle — Locking Versions](https://docs.gradle.org/current/userguide/dependency_locking.html) — dependency locking and lock files.
- [Gradle — Dependency Verification](https://docs.gradle.org/current/userguide/dependency_verification.html) — hashes/signatures and supply-chain verification.

**Conclusion:** Both Maven and Gradle help turn Java 27 projects into testable, packageable, and releasable artifacts, but **their build lifecycles are not the same concept**. Maven orchestrates plugin goals across ordered **lifecycle phases**; Gradle builds a **task dependency graph** after **initialization/configuration** and executes the necessary tasks. Understanding the exact model, pinning tool and dependency versions, selecting the right Java 27 toolchain, configuring real tests, and separating building from publishing will keep results consistent between personal machines and CI.
