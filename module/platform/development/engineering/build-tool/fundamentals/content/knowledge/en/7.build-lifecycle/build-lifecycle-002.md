# Conceptual Stages: Preparation, Compilation, Testing, and Packaging

A Java project does not become a runnable application merely by saving `.java` files. Source code must be validated, compiled alongside required libraries, tested, and then packaged into an artifact that can be run or distributed. Build tools automate this chain of work so that every build follows a clear, repeatable process on both developer machines and CI runners.

To make the build lifecycle easier to understand, we can divide the process into four conceptual stages: **preparation, compilation, testing, and packaging**. This is a way of grouping tasks by purpose. A specific build tool may break them down into many tasks or phases, add other steps, or order work according to dependency relationships. Therefore, these four stages should not be understood as four mandatory commands or four fixed states with identical names across every tool.

## 1. Overview of the Build Lifecycle

A typical Java build process can be visualized as follows:

```mermaid
flowchart TD
    A["Source code, resources, configuration"] --> B["1. Preparation"]
    B --> C["2. Compilation"]
    C --> D["3. Testing"]
    D --> E["4. Packaging"]
    E --> F["Artifact: JAR / WAR"]
    B -. "Dependencies and toolchain" .-> C
    B -. "Test configuration" .-> D
```

Each stage receives inputs, performs a group of tasks, and produces outputs for the next stage:

| Stage | Key question | Typical outputs |
|---|---|---|
| Preparation | What does the build need and which conditions must be checked? | Resolved configuration, ready dependencies and toolchain, list of work to run |
| Compilation | Is the source code valid and convertible to bytecode? | `.class` files and processed resources |
| Testing | Does the program meet expected behavior? | Test results, reports, and failure details |
| Packaging | Which classes, resources, and metadata need to be distributed? | JAR, WAR, or another artifact |

In practice, build tools may interleave or execute certain tasks based on dependency relationships rather than always running a strict linear sequence. For instance, processing resources and compiling source code can be two independent branches before being combined into a source set's output. A test task requires both compiled main classes and compiled test classes. The four-stage model helps clarify the goal of the workflow, while the tool's task graph or lifecycle phases dictate the concrete execution.

## 2. Stage 1: Preparation

The preparation stage establishes the conditions necessary for the build to take place. If the environment or dependencies are not ready, downstream compilation and testing steps can fail even when the source code itself has no bugs.

### 2.1. Identifying the Project and Build Configuration

The build tool needs to know which projects participate in the build, which plugins are applied, where source code resides, and which tasks are requested. In a multi-module build, the tool must also determine the project structure and inter-module relationships.

In Gradle, a build run is processed through three actual lifecycle phases:

1. **Initialization:** identifies the build and participating projects.
2. **Configuration:** reads build scripts, applies plugins, configures projects, and constructs the necessary task graph information.
3. **Execution:** executes the selected tasks.

These three phases are Gradle's own lifecycle. They are not synonymous with the four conceptual stages of the product workflow. For example, compilation, testing, and packaging are typically tasks executed during Gradle's execution phase; configuration preparation occurs through initialization and configuration, while other preparation tasks may also run during execution.

### 2.2. Checking the JDK and Build Tool Versions

Java source code requires a JDK compatible with the project's configuration. The build also needs a Gradle or Maven version compatible with the plugins and settings in use.

The Gradle Wrapper (`gradlew` or `gradlew.bat`) and Maven Wrapper (`mvnw` or `mvnw.cmd`) allow a project to pin the build tool version. Users and CI run the repository's Wrapper rather than relying on a global installation that might differ.

With Gradle, a Java toolchain can select the Java version required for Java tasks:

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

This configuration requests a Java 21 toolchain for supported tasks. It helps control which compiler/runtime version is selected, though it does not automatically make all external tools outside the build uniform. If the project also invokes Node.js, the Docker CLI, or a custom tool, those versions must also be managed appropriately.

### 2.3. Resolving Dependencies

Application source code may use external libraries such as logging, JSON parsers, database drivers, or frameworks. Test source code may also require JUnit and test support libraries.

During the preparation stage, the build tool uses declared dependencies to resolve artifacts from repositories. With Gradle, for example:

```groovy
repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.slf4j:slf4j-api:2.0.13'
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.3'
}
```

Repositories specify where to find artifacts. Configurations such as `implementation` and `testImplementation` define usage scope. The dependency graph may include transitive dependencies required by direct libraries.

Not every dependency is necessarily downloaded right when the build starts. Gradle may resolve them when a task needs the corresponding configuration. This is an important detail: "preparation" describes the objective to achieve, whereas the actual timing can be deferred to avoid unnecessary work.

### 2.4. Checking Conditions and Inputs

A build may need to verify configuration files, environment variables, credentials, schemas, or source resources. For example, a task generating code from OpenAPI needs an input YAML file; a frontend bundling task may need Node.js; an integration test task may need a database or auxiliary service.

These conditions should be modeled explicitly in configurations and tasks. If a task reads data from the machine environment without declaring it as an input, Gradle may not realize that the data changed. In that case, the task might be marked `UP-TO-DATE` or reuse an old cache entry even though the result should have changed.

Therefore, preparation is not merely "opening the IDE and clicking the build button." It is where the inputs and tools genuinely needed by subsequent steps are established.

### 2.5. Outputs of the Preparation Stage

Once the necessary conditions are established, the build tool has sufficient information to execute work:

- Project structure and plugins are identified.
- Appropriate dependencies can be resolved.
- Toolchain and build options are configured.
- Tasks to execute and their dependency relationships are determined.
- Mandatory conditions or external inputs are checked according to project design.

If preparation fails because dependencies cannot be downloaded, a JDK is missing, or configuration is invalid, the error usually surfaces before the compiler processes application source code.

## 3. Stage 2: Compilation

Compilation translates source code into bytecode that the JVM can load and execute. For a typical Java project, the build tool organizes compiling main source code, processing resources, and compiling test source code into separate tasks.

### 3.1. Compiling Main Source Code

The compiler reads `.java` files, checks syntax and types, resolves required class names on the compile classpath, and then produces `.class` files.

For example:

```java
package com.example;

public class GreetingService {
    public String greet(String name) {
        return "Hello, " + name;
    }
}
```

When compilation succeeds, the compiler generates bytecode corresponding to `GreetingService`. If the program references a class from a dependency, that class must be present on the compile classpath and compatible with the API version used by the source code.

In the Gradle Java plugin, the representative task is `compileJava`. With the Maven Compiler Plugin, main source compilation is bound to the `compile` phase of the default lifecycle.

### 3.2. Processing Resources

A Java application does not consist solely of bytecode. It may also need configuration files, templates, images, static files, or metadata. These resources typically reside under `src/main/resources` by default convention.

The Gradle Java plugin provides the `processResources` task to copy and process main resources into the source set's output directory, usually `build/resources/main`. These files are placed on the classpath at runtime and are typically packaged alongside Java classes.

Example project layout:

```text
src/
├── main/
│   ├── java/
│   │   └── com/example/GreetingService.java
│   └── resources/
│       └── application.properties
└── test/
    ├── java/
    │   └── com/example/GreetingServiceTest.java
    └── resources/
        └── test-data.json
```

`src/main/java` holds main source code; `src/main/resources` holds main resources. The `src/test` section is for test code and resources. This layout is a common convention in the Java plugin and Maven, though a project can configure different source sets or source directories.

### 3.3. Compiling Test Source Code

Test source code typically references main classes and testing libraries. Therefore, it requires an appropriate compile classpath consisting of main source outputs together with test-scoped dependencies.

In the Gradle Java plugin, `compileTestJava` compiles test source code; `processTestResources` processes test resources. Outputs are gathered in the test source set for use by the `test` task.

For example, a test for `GreetingService`:

```java
package com.example;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingServiceTest {
    @Test
    void returnsGreetingForName() {
        GreetingService service = new GreetingService();

        assertEquals("Hello, Lan", service.greet("Lan"));
    }
}
```

This test only compiles when JUnit is on the test compile classpath. This is why test dependencies need to be declared in the proper configuration, such as `testImplementation` in Gradle.

### 3.4. Incremental Compilation

Build tools do not necessarily recompile the entire project on every run. For tasks with accurately declared inputs and outputs, Gradle can inspect state to skip unchanged work (`UP-TO-DATE`) or reuse outputs from the build cache when the task supports that mechanism.

For example, if only one Java file changes, Gradle may recompile only the affected portion rather than reprocessing all sources. The outcome depends on the task, compiler, configuration, and dependency relationships; one should not assume every change affects only a single file.

Incorrect input/output declarations can make incremental builds unreliable. If a task reads an environment variable that affects generated code without declaring that variable, Gradle may retain stale outputs. Conversely, over-declaring values that do not affect the result causes the task to re-run unnecessarily.

### 3.5. Common Errors in the Compilation Stage

| Message or symptom | Possible cause | Where to check |
|---|---|---|
| `';' expected`, `illegal start of expression` | Invalid Java syntax | The source line indicated by the compiler |
| `cannot find symbol` | Class, variable, or method name does not exist in current scope; missing dependency or import | Source code, package, imports, and compile classpath |
| `package ... does not exist` | Dependency containing the package is not on the compile classpath | Dependency declarations, repositories, and configurations |
| `Unsupported class file major version` or bytecode version error | Incompatible JDK/compiler or analysis tool | Java toolchain, active JDK, and related plugins |
| Configuration file missing from classpath | Resource is in the wrong directory or has not been processed | Source sets and `processResources` |

Not every compilation error is a dependency error. Read the compiler message, identify the failing task, and inspect the classpath before adding libraries arbitrarily.

## 4. Stage 3: Testing

Successful compilation only proves that source code can be translated into bytecode against the types and APIs visible to the compiler. It does not prove that the program behaves correctly. Testing executes code to compare actual behavior against expected outcomes.

### 4.1. Unit Testing

Unit tests verify a small unit such as a method or class. Tests typically isolate dependencies to focus on verifying logic.

For example, with `GreetingService`, a test confirms that input `Lan` yields `Hello, Lan`. When logic changes unexpectedly, tests can catch defects before an artifact is packaged or deployed.

Unit tests are usually fast and easy to run frequently. A project may have many tests covering normal cases, boundaries, null values, or invalid data.

### 4.2. Integration Testing

Integration tests verify multiple components working together, such as a service with a database, a controller with the HTTP layer, or an application with a message broker. These tests typically require additional configuration and supporting services.

Not every project organizes integration tests in the same way. Some projects use a separate source set or task; others use dedicated plugins and conventions. Reading the project configuration is necessary to know which task runs unit tests and which runs integration tests.

### 4.3. Test Runtime Classpath

Tests need more than the compile classpath. At runtime, the test framework, engine, supporting libraries, and runtime dependencies must be present on the test runtime classpath.

With Gradle, `testImplementation` typically provides libraries for both compiling and running tests; `testRuntimeOnly` is for libraries needed only when running tests. For example, a test engine might only be needed at execution time. Declaring the wrong scope can allow tests to compile yet fail to find the engine at runtime.

### 4.4. Running Tests and Reading Results

With the Gradle Java plugin:

```bash
# Run the test task and required prerequisite tasks
./gradlew test

# Run tests with more detailed logging
./gradlew test --info
```

With Maven:

```bash
# Run up to the test phase of the default lifecycle
./mvnw test
```

Test results typically include the number of tests run, passed, failed, or skipped, along with detailed reports. The Gradle Java plugin typically writes HTML reports under `build/reports/tests/test/`; Maven Surefire typically writes reports under `target/surefire-reports/`. Paths may differ if the project reconfigures the plugins.

A failing test does not necessarily mean the compiler was wrong. Distinguish among:

- **Test failure:** the program ran, but the result did not match an assertion or expected condition.
- **Test error:** the test could not complete due to an exception or environment error.
- **Test skipped:** the test was skipped due to configuration or execution conditions.
- **No tests found:** the build found no tests matching current discovery rules or filters.

### 4.5. Testing as a Quality Gate Before Packaging

In a typical pipeline, release packaging should depend on test results. If mandatory tests fail, the build should stop before producing an artifact considered valid for release.

This does not mean every packaging task in every tool always automatically depends on all tests. In the Gradle Java plugin, the `build` task depends on verification and assembly tasks per plugin convention; the `jar` task can be invoked independently and does not imply that all tests ran. In Maven, invoking the `package` phase walks through preceding phases of the default lifecycle, including `test`, according to the plugin goals bound to the lifecycle.

Therefore, when selecting a command to run in CI, be clear about whether that task or phase includes testing. If a pipeline only calls `jar`, do not assume by default that tests ran.

## 5. Stage 4: Packaging

After source code and required verification steps are complete, the build tool can package classes, resources, and metadata into an artifact. An artifact is an output product stored, delivered, deployed, or consumed by another project.

### 5.1. JAR Packaging

A JAR (Java ARchive) is a ZIP file following Java conventions, containing bytecode, resources, and metadata. With the Gradle Java plugin, the `jar` task typically packages outputs of the main source set into a JAR file under `build/libs/`.

Example internal layout of a JAR:

```text
sample-app-1.0.0.jar
├── META-INF/
│   └── MANIFEST.MF
├── com/
│   └── example/
│       └── GreetingService.class
└── application.properties
```

A standard library JAR contains classes and resources for another application to use on its classpath. It does not necessarily include all external dependencies. If a standalone runnable JAR containing dependencies is needed, the project must configure an appropriate packaging format, such as an executable/fat JAR via a framework plugin.

### 5.2. WAR Packaging

A WAR (Web Application Archive) is a packaging format for Java web applications. It has a structure and deployment convention suited to servlet containers or platforms supporting WARs.

In Gradle, the `war` plugin provides the `war` task. In Maven, the `war` packaging type along with the corresponding plugin creates a WAR artifact. Not every Java application needs a WAR; choosing JAR or WAR depends on how the application is run and deployed.

### 5.3. Metadata and Accompanying Resources

Packaging is not just compressing `.class` files. An artifact may contain:

- Compiled bytecode.
- Resources such as configuration files, templates, and static content.
- Necessary manifest or metadata.
- Version information and artifact identifiers.
- Additional files required by plugins or build scripts.

Whether external dependencies are embedded inside the artifact depends on the artifact type and packaging configuration. For a standard library JAR, dependencies are typically published via module metadata so consuming projects can resolve them. For executable JARs of certain frameworks, dependencies may be packaged in a specialized structure so the application runs conveniently.

### 5.4. Inspecting the Artifact After Packaging

After packaging, verify where the artifact was created, its name and version, what files it contains, and whether it can be used as intended.

With Gradle:

```bash
# Create a JAR via the Java plugin task
./gradlew jar

# Run the standard full build workflow of the Java plugin
./gradlew build
```

You can inspect JAR contents using the JDK:

```bash
jar tf build/libs/sample-app-1.0.0.jar
```

With Maven:

```bash
# Run the default lifecycle up to the package phase
./mvnw package
```

Maven artifacts typically reside in `target/`. Actual filenames depend on `artifactId`, `version`, packaging, and build configuration.

## 6. How the Four Stages Connect

Consider a small Java application with `GreetingService` and a corresponding test:

| Stage | Work in the example | Expected result |
|---|---|---|
| Preparation | Select JDK, configure Java plugin, resolve JUnit, and check source sets | Environment and dependencies ready |
| Compilation | Compile `GreetingService.java`, process resources, compile tests | `.class` files and resources in the build directory |
| Testing | Run `GreetingServiceTest` using the test runtime classpath | Test report and pass/fail status |
| Packaging | Package main classes and resources into a JAR | Artifact in `build/libs/` |

Primary data flow:

```mermaid
flowchart TD
    A["build.gradle + Wrapper + JDK"] --> B["Prepare configuration and dependencies"]
    B --> C["Compile main source code"]
    B --> D["Process main resources"]
    C --> E["Main outputs"]
    D --> E
    E --> F["Compile tests and process test resources"]
    B --> F
    F --> G["Run unit/integration tests"]
    G -->|"PASS"| H["Package artifact"]
    G -->|"FAIL"| I["Stop pipeline and inspect reports"]
    H --> J["JAR / WAR"]
```

The diagram illustrates an intended pipeline. A real project may have multiple source sets, multiple test suites, quality check steps, code generation, documentation packaging, artifact signing, or publishing to a repository. Those additional tasks are wired into the task graph or lifecycle according to project requirements.

## 7. Representing the Stages in Gradle

Gradle describes work using tasks and inter-task relationships. With the Java plugin, representative tasks include:

| Task | Role in the conceptual model |
|---|---|
| `help`, custom configuration check tasks | Support build preparation and inspection |
| `compileJava` | Compiles main source code |
| `processResources` | Processes main resources |
| `compileTestJava` | Compiles test source code |
| `processTestResources` | Processes test resources |
| `test` | Runs tests |
| `jar` | Packages JAR |
| `check` | Groups verification steps per plugin convention |
| `assemble` | Groups artifact creation steps |
| `build` | Combines verification and assembly steps |

These tasks are connected via dependency relationships. For instance, the `test` task requires the outputs of compilation and relevant resource processing tasks; `jar` requires main outputs for packaging. The Java plugin's `build` task depends on `check` and `assemble`, providing a convenient entry point for a standard build process.

Commonly used commands:

```bash
# View available tasks
./gradlew tasks --all

# Compile only main source code and prerequisite tasks
./gradlew classes

# Run tests
./gradlew test

# Create JAR
./gradlew jar

# Run verification steps
./gradlew check

# Run verification and assembly per Java plugin convention
./gradlew build

# Delete old outputs then rebuild
./gradlew clean build
```

`classes`, `test`, `jar`, `check`, and `build` are task names in the Gradle Java plugin ecosystem. Other plugins can add tasks and alter the task graph. Always use `./gradlew tasks --all` or `./gradlew help --task <task-name>` to inspect the tasks of a specific project.

## 8. Representing the Stages in Maven

Maven describes the process using lifecycles and phases. The default lifecycle has ordered phases such as:

```text
validate
   |
   v
compile
   |
   v
test
   |
   v
package
   |
   v
verify
   |
   v
install
   |
   v
deploy
```

This is a subset of the default lifecycle; many other phases exist before, between, and after the illustrated ones. Plugin goals are bound to phases to perform concrete work.

| Phase | Typical role |
|---|---|
| `validate` | Checks that the project has required information and is valid |
| `compile` | Compiles main source code |
| `test` | Runs unit tests using the configured test framework/plugin |
| `package` | Packages the artifact according to packaging type, e.g., JAR or WAR |
| `verify` | Runs additional checks to verify the artifact meets requirements |
| `install` | Installs the artifact into the local Maven repository so other projects on the machine can use it |
| `deploy` | Publishes the artifact to a remote repository according to configuration |

When invoking a phase, Maven executes the phases preceding it in the same lifecycle. For example:

```bash
# Run phases required up to compile
./mvnw compile

# Run phases required up to test
./mvnw test

# Run from the start of the default lifecycle to package, including preceding phases
./mvnw package

# Run up to verify
./mvnw verify
```

Because `package` comes after `test`, `./mvnw package` runs the work bound to preceding phases of the default lifecycle, including compilation and testing. This differs from invoking a single task in Gradle: a Maven phase is a point in an ordered lifecycle, whereas a Gradle task graph is a set of tasks connected by dependency relationships.

## 9. Distinguishing Build, Test, Package, and Publish

These terms often appear together yet do not share the same meaning:

- **Build:** general term for the process of turning project inputs into verified outputs. In the Gradle Java plugin, `build` is a concrete task combining verification and assembly steps.
- **Compile:** translates source code into bytecode or another compiled output format.
- **Test:** runs tests to evaluate behavior.
- **Package:** creates an artifact such as a JAR or WAR.
- **Publish/Deploy:** transfers an artifact to a target repository or environment so others can consume it or the application can be deployed.

Packaging is not synonymous with publishing. You can build a JAR locally without uploading it to a repository. Similarly, Maven's `install` puts the artifact into the local repository, whereas `deploy` typically publishes to a remote repository. In Gradle, publishing is usually configured via plugins such as `maven-publish` and corresponding publish tasks.

Making this distinction helps choose the right commands in CI. A pipeline can run tests, create an artifact, verify the artifact, and only then publish or deploy once release conditions are satisfied.

## 10. Diagnosing Errors by Stage

When a build fails, identify the first failing task or phase. That helps isolate the problem:

| Stage | Common symptoms | What to investigate |
|---|---|---|
| Preparation | JDK, plugin, or dependency not found; repository error; project configuration failed | Wrapper, JDK/toolchain, repositories, dependency coordinates, credentials, build script |
| Compilation | Syntax, type, package, or symbol errors; missing resources | Compiler output, source sets, compile classpath, resource directories |
| Testing | Assertion failure, exception, test engine not found, missing integration service | Test reports, test runtime classpath, test discovery, environment configuration, and auxiliary services |
| Packaging | Artifact missing classes/resources, manifest, or wrong filename/type | Package task, source set outputs, manifest, and plugin configuration |
| Publishing | No write permission to repository, wrong URL or credentials | Publishing configuration, access permissions, and CI secrets |

For example, the error `Could not resolve org.junit.jupiter:junit-jupiter` usually belongs to dependency resolution in the preparation stage. A `cannot find symbol` error occurs during compilation. A failing assertion belongs to testing. A JAR missing `application.properties` typically warrants checking source resources and the resource processing task before re-checking the packaging task.

Do not look only at the last line of the log. Find the first task or phase reporting an error and read the root cause, because later messages are sometimes merely consequences of earlier failures.

## 11. Building a CI Pipeline Around the Four Stages

A CI pipeline can map the conceptual stages into explicit verification steps:

```text
Checkout source
    |
    v
Preparation: Wrapper, JDK, configuration, and dependencies
    |
    v
Compilation: compile main and test sources
    |
    v
Testing: unit tests / integration tests
    |
    v
Packaging: create JAR or WAR
    |
    v
Inspect artifact and archive CI artifact
    |
    v
Publish / deploy when permitted
```

With the Gradle Java plugin, `./gradlew clean build` is often an appropriate entry point to execute standard verification and assembly steps. If the project has separate integration tests, quality checks, code generation, or additional packaging, the pipeline must invoke them or wire those tasks into the task graph according to project configuration.

Several principles keep a pipeline reliable:

1. Use the Wrapper and an agreed-upon JDK/toolchain version.
2. Resolve dependencies from configured repositories; do not rely on JAR files existing only on a personal machine.
3. Ensure mandatory tests run before release steps.
4. Store artifacts produced from the exact tested commit.
5. Keep environment inputs explicit, avoiding hidden inputs that make local and CI results diverge.
6. Only publish or deploy after verification steps succeed and release criteria are met.

Not every pipeline must deploy the application immediately after packaging. For a library, the output may be an artifact to publish to a Maven repository. For an application, the output may be stored as a CI artifact and then deployed in a separate job or environment.

## 12. Practice Exercise

A team has an `order-service` application with the structure:

```text
src/main/java/...
src/main/resources/application.yml
src/test/java/...
src/test/resources/test-data.json
```

The team uses the Gradle Java plugin, JUnit 5, and wants to produce `order-service-1.0.0.jar`. Determine:

1. Before compilation, which tools and dependencies does the build need to prepare?
2. Which task compiles main source code and which task processes `application.yml`?
3. Which task compiles test source code and processes `test-data.json`?
4. Which task runs JUnit tests? If tests fail, how should the pipeline handle the release packaging step?
5. Which task creates the JAR? In which directory is the JAR created by default under the Java plugin?
6. If someone invokes `jar` alone, can one conclude that tests ran? Why or why not?
7. If CI needs to create an artifact and then publish it to a repository, which stage does publishing belong to and what conditions are required?

Answers can be verified by running `./gradlew tasks --all`, `./gradlew test`, `./gradlew jar`, and `./gradlew build` in a Java project using the corresponding plugin. Observe the task graph and output directories after each command to see what data each task produces.

When you understand the build lifecycle through the stages of preparation, compilation, testing, and packaging, you can read build scripts systematically: identify the environment and dependencies, locate the tasks producing bytecode, locate the tasks running tests, and identify the produced artifact. Then, rely on Gradle's task graph or Maven's lifecycle phases to know precisely which command performs those tasks.
