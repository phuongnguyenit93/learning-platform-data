# Distinguishing Build Tools, Compilers, Dependency Managers, and CI Servers

When developing in Java, we often see commands like `javac`, `./gradlew build`, and a GitHub Actions workflow appearing together in a single project. They are related, yet they address **four distinct responsibilities**. Distinguishing them properly helps you choose tools, design build pipelines, and isolate errors faster.

After this lesson, you will be able to explain who compiles source code, who downloads libraries, who orchestrates the steps to produce artifacts, and who automatically runs those steps when code changes; and pinpoint the specific role of **Gradle** in a Java project.

## 1. Four Roles in One Table

| Role | Question It Answers | Example | Primary Output or Responsibility |
| --- | --- | --- | --- |
| **Compiler** | "How does source code turn into executable form?" | JDK's `javac` | Checks syntax and types, and compiles `.java` into `.class` bytecode. |
| **Dependency manager** | "Which libraries and versions does the project use, and where do they come from?" | Gradle's dependency management mechanism; Maven also has this mechanism | Resolves direct/transitive dependencies, selects versions, downloads artifacts, and places libraries onto appropriate classpaths. |
| **Build tool** | "In what order are tasks organized and run to verify and produce artifacts?" | **Gradle**, Maven, Ant | Orchestrates tasks such as compilation, resource processing, running tests, packaging JAR/WAR files, and publishing artifacts when configured. |
| **CI server / CI platform** | "On a push/pull request, who provisions the environment and automatically runs checks?" | Jenkins, GitHub Actions, GitLab CI | Receives events, provisions runners/agents, runs workflows, and collects results/logs; invokes the build tool or scripts to perform work. |

**Key point:** these are **roles**, not necessarily four separate pieces of software. Gradle acts as both a build tool and a dependency management mechanism. By contrast, `javac` is primarily a compiler; GitHub Actions is primarily a CI automation platform. Maven likewise combines build and dependency management functions.

Remember these four short sentences:

- **Compiler** translates source code.
- **Dependency manager** provides and wires libraries.
- **Build tool** orchestrates the artifact-creation pipeline.
- **CI** runs that pipeline automatically and records results.

## 2. The Java Compiler: What Does `javac` Do?

In traditional Java, the `javac` compiler takes `.java` files along with libraries on the **compile classpath** and produces `.class` files containing bytecode. The JVM executes bytecode when running the application; during execution, the JVM may use mechanisms like interpretation or JIT compilation, which are not `javac`'s job.

Example of a standalone class with no external libraries:

```java
// src/main/java/demo/App.java
package demo;

public class App {
    public static String message() {
        return "Hello, Gradle!";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

On Linux/macOS, from the project root directory:

```bash
mkdir -p out
javac -d out src/main/java/demo/App.java
java -cp out demo.App
```

Standard output:

```text
Hello, Gradle!
```

`javac -d out` writes `out/demo/App.class`; `java -cp out demo.App` launches the program. On Windows, you can create the directory with `mkdir out`, then run the same `javac` and `java` commands.

`javac` **does not read** `build.gradle` configuration, does not query Maven Central to locate libraries, and does not create a testing or release pipeline. If a Java file imports an external library, you must pass the appropriate JARs via `-classpath`/`-cp` or let a build tool set up the classpath. An error like `package ... does not exist` may indicate a missing classpath rather than invalid Java syntax.

> **JDK, compiler, and JVM are distinct:** the JDK is the development kit containing `javac`, `java`, and other utilities; `javac` is the compiler; the JVM is the runtime environment executing bytecode. Installing the JDK does not mean you have a build workflow or CI server.

## 3. Dependency Manager: Finding the Right Libraries and Building Classpaths

Real-world projects typically depend on libraries such as JUnit for testing or JSON libraries for data processing. We need to describe **dependency coordinates**, **repositories**, **usage scopes**, and sometimes version policies.

Example Gradle Groovy DSL configuration:

```groovy
repositories {
    mavenCentral()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
}
```

The `testImplementation` line declares a direct dependency on JUnit Jupiter solely for tests. The coordinates `org.junit.jupiter:junit-jupiter:5.10.2` consist of `group:artifact:version`. `mavenCentral()` declares the repository where Gradle looks up artifacts and metadata; **Maven Central is a repository, not a compiler or CI server**.

When a task needs dependencies, Gradle resolves the dependency graph—including **transitive dependencies** required by those libraries—applies conflict resolution rules to select versions, fetches artifacts from repositories or caches, and builds the classpath for the task. Declaring a dependency does not mean every JAR must be downloaded immediately when Gradle reads `build.gradle`; resolution usually occurs when a configuration is consumed.

Common configurations in the Gradle Java plugin:

| Configuration | When to Use |
| --- | --- |
| `implementation` | Libraries needed in application code; typically present on the corresponding compile/runtime classpaths. |
| `compileOnly` | Needed only to compile, not automatically added to the application's runtime classpath. |
| `runtimeOnly` | Needed at runtime but not at compile time. |
| `testImplementation` | Libraries that test code needs to compile/run, such as JUnit. |
| `testRuntimeOnly` | Needed only at test runtime. |
| `api` | Exposes a dependency in a library's public API; provided by the `java-library` plugin, not available by default from the plain `java` plugin. |

These configurations reflect **usage intent**; they are not stage names in CI. Gradle also manages plugins through its own mechanism; dependencies for application code and plugins for build logic are two concepts to keep separate.

Two useful commands for inspecting dependencies:

```bash
./gradlew dependencies --configuration testRuntimeClasspath
./gradlew dependencyInsight --dependency junit-jupiter --configuration testRuntimeClasspath
```

The first command displays the dependency tree of the configuration; the second explains why a given module/version was selected. Actual classpaths and versions depend on the project's configuration. For builds requiring stable reproducibility, consider version locking, dependency verification, and version policies; these belong to dependency/build policy, not `javac`'s built-in responsibilities.

## 4. Build Tool: How Does Gradle Orchestrate Work?

Gradle reads the project model and build configuration, builds a **task graph** with inter-task dependencies, and then executes only the tasks needed for the request. The Java plugin provides standard tasks and lifecycle conventions, such as:

- `compileJava`: compiles application sources using the Java compiler and compile classpath.
- `processResources` and `classes`: prepares resources and application classes.
- `compileTestJava`, `test`: compiles and runs tests.
- `jar`: packages classes/resources into a JAR.
- `assemble`: builds configured artifacts.
- `check`: runs verification steps, usually including `test`.
- `build`: lifecycle task depending on `assemble` and `check`.

Thus `./gradlew build` is not a new compiler. It asks **Gradle** to plan and execute a chain of tasks; during Java compilation tasks, Gradle invokes the JDK's compiler; during tasks requiring libraries, Gradle uses dependency resolution. With other plugins, Gradle can orchestrate Kotlin, frontend assets, code generation, containers, or other packaging formats.

**The task graph does not necessarily execute line by line sequentially** like a shell script. Gradle enforces inter-task dependency relationships while skipping up-to-date tasks, using the build cache, or executing tasks in parallel when appropriately configured. `clean` mainly deletes build outputs; it is not mandatory in every build. Use `clean build` when intentionally rebuilding outputs from scratch, and use `build` in the development loop when incremental builds and caching help.

The Gradle Wrapper consists of `gradlew`, `gradlew.bat`, and files in `gradle/wrapper/`. The Wrapper lets team members and CI use the Gradle version configured in the project. The Wrapper **does not replace the JDK**: the host machine still needs a matching JDK/toolchain or configured toolchain provisioning. The Gradle daemon is only a helper background process for running builds, not a CI server.

## 5. CI Server: Automatically Invoking Builds on Events

CI (Continuous Integration) aims to regularly verify changes integrated into a shared branch. A typical CI platform:

1. Receives a `push`, `pull_request`, or scheduled trigger.
2. Selects a runner/agent along with OS environment, JDK, and configuration variables.
3. Checks out source code, restores tools and caches if configured.
4. **Invokes** `./gradlew test` or `./gradlew build`.
5. Captures exit codes, logs, and test reports; marks the job passed/failed, optionally archives artifacts, or proceeds to deployment steps per workflow.

CI does not inherently understand dependency graphs or Java syntax simply by being CI. It could call `javac` directly in a job, but for projects with multiple sources, tests, and dependencies, invoking the build tool configured in the repository usually yields more consistent results between developer machines and CI.

Further distinction: **CI** is automated integration and verification; **CD** is continuous delivery or deployment depending on pipeline design. `build` does not automatically mean deploy, and a green CI pipeline does not by itself prove the system behaves properly outside the test environment.

## 6. A Java 17 Project Illustrating All Four Roles

Suppose we have the following structure:

```text
tool-roles-demo/
├── settings.gradle
├── build.gradle
├── gradlew
├── gradlew.bat
├── gradle/wrapper/gradle-wrapper.jar
├── gradle/wrapper/gradle-wrapper.properties
├── src/main/java/demo/App.java
└── src/test/java/demo/AppTest.java
```

`App.java` uses the exact class from section 2. The other two Gradle files:

```groovy
// settings.gradle
rootProject.name = 'tool-roles-demo'
```

```groovy
// build.gradle
plugins {
    id 'java'
}

group = 'demo'
version = '1.0.0'

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.10.2'
}

test {
    useJUnitPlatform()
}
```

Create the test class:

```java
// src/test/java/demo/AppTest.java
package demo;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void returnsExpectedMessage() {
        assertEquals("Hello, Gradle!", App.message());
    }
}
```

On a machine with Gradle and a compatible JDK installed, if the project does not yet have a Wrapper, generate the Wrapper once:

```bash
gradle wrapper --gradle-version 8.5
```

Then commit the Wrapper scripts, `gradle-wrapper.properties`, and generated `gradle-wrapper.jar` into version control. Ensure JDK 17 is available to satisfy the example's Java toolchain. In a project with the Wrapper, common commands on Linux/macOS are:

```bash
./gradlew clean build
./gradlew test
java -cp build/libs/tool-roles-demo-1.0.0.jar demo.App
```

On Windows, replace `./gradlew` with `gradlew.bat`; the `java -cp ...` command remains usable. After a successful build, the `java -cp ... demo.App` command above prints:

```text
Hello, Gradle!
```

The JAR in this example is a **standard Java JAR**, without `Main-Class` set in its manifest. Therefore run it with `java -cp ... demo.App`; do not assume `java -jar ...` will work merely because the `jar` task succeeded. Gradle's console output (`BUILD SUCCESSFUL`, task counts, cache statuses...) depends on the environment and run, so do not assume a fixed log output.

When running `./gradlew clean build`, each responsibility becomes clear:

1. **Build tool (Gradle):** reads `settings.gradle`/`build.gradle` and determines the tasks required by `build`.
2. **Dependency management (inside Gradle):** resolves JUnit from Maven Central for the test classpath.
3. **Compiler (`javac` via the JavaCompile task):** produces `App.class` and `AppTest.class` from Java sources according to configuration.
4. **Execution/test and packaging tools:** Gradle runs tests via JUnit Platform and builds the JAR; the compiler does neither of these automatically.
5. **CI (if configured):** triggers the same build command on a runner and reports the outcome.

Minimal GitHub Actions example in `.github/workflows/ci.yml`:

```yaml
name: Java CI
on:
  push:
  pull_request:

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
      - name: Test and package
        run: bash ./gradlew --no-daemon clean build
```

Here GitHub Actions is the **CI platform**; the runner installs JDK 17 and executes the script. `gradlew` selects the Gradle version; Gradle executes tasks and resolution; the Java compiler checks and compiles sources. The workflow only works if the Wrapper files are actually present in the repository. If a job needs secrets, artifact uploads, or releases, additional configuration is needed; this example only builds and tests.

## 7. Relationship Diagram

```mermaid
flowchart TD
    Dev["Developer pushes / opens pull request"] --> CI["CI server / runner"]
    CI --> Cmd["Runs ./gradlew build"]
    Local["Developer runs build locally"] --> Cmd
    Cmd --> Gradle["Gradle: task graph and build lifecycle"]
    Gradle --> Deps["Dependency resolution: repos, versions, classpath"]
    Gradle --> Compile["compileJava / compileTestJava"]
    Compile --> Javac["javac: .java → .class"]
    Gradle --> Test["test: runs test suite"]
    Gradle --> Pack["jar: packages artifact"]
    Test --> Result["Build / test result"]
    Pack --> Result
    Result --> CI
```

The diagram illustrates **responsibility relationships**, not an assertion that every task branch executes strictly linearly. A developer can also use Gradle entirely on a local machine without CI.

## 8. Distinguishing Through Practical Scenarios

| Scenario | Layer to Check First | Why |
| --- | --- | --- |
| `javac` not found in terminal | JDK/PATH installation | The compiler cannot be invoked yet. |
| `error: cannot find symbol` in Java | Source code, imports, compile classpath | The compiler cannot find a required name/type; check logs to distinguish code errors from dependency issues. |
| Gradle reports `Could not resolve ...` | Dependency coordinates, repositories, network, credentials, or version rules | Dependency resolution could not retrieve the artifact. |
| Gradle reports no JDK 17 found for toolchain | JDK/toolchain configuration | The build requires a compilation environment that the machine/runner has not provided. |
| `compileJava` succeeds but `test` fails | Tests, program behavior, fixtures, and environment | Successful compilation does not mean the logic is correct. |
| JAR is produced, but `java -jar` reports missing Main manifest | Packaging configuration / launch command | Standard JARs are not executable JARs by default. |
| Works on local machine but fails on CI | Specific job logs; JDK, OS, paths, environment variables, and dependency sources | CI runs in a different environment; identify the failing task before blaming the CI platform. |
| Want every pull request checked automatically | CI workflow configuration invoking Gradle | A build tool does not automatically listen to pull requests on Git hosting services. |

**Log-reading strategy:** ask "which task or step failed?" first. If the JDK setup step failed, check the runner/toolchain. If `compileJava` failed, read the compiler output. If `compileTestJava` cannot find JUnit, inspect `testImplementation` and classpaths. If `test` failed, check the test report. If the job never started at all, inspect CI triggers, permissions, and configuration.

## 9. Common Misconceptions to Avoid

**"Gradle is a Java compiler."** Wrong about responsibilities: Gradle orchestrates `JavaCompile` tasks using the selected compiler. Gradle can build many non-Java project types; `javac` does not know how to read Gradle tasks.

**"Only CI can build."** False: the same `./gradlew build` runs in a local terminal, inside an IDE, or on a runner. CI adds automated triggers, clean environments, governance, and reporting.

**"Adding a dependency guarantees the program will run."** Incorrect: the configuration scope could be wrong, versions could conflict, the artifact may not exist, or a library may only be on the compile classpath. Distinguish **compile classpath**, **runtime classpath**, and **test classpath** when investigating.

**"Maven Central, Maven, and Gradle are the same thing."** Maven Central is an artifact repository; Apache Maven and Gradle are build tools with dependency management capabilities. A Gradle project can still consume Maven-formatted artifacts published to Maven Central.

**"Build succeeded means it's deployed."** `build` typically compiles, tests, and packages. Publishing and deploying are additional actions that occur only when tasks or pipelines configure and invoke them.

**"You always need to run `clean`."** Not mandatory. Running `clean` deletes local outputs and can increase build times; Gradle supports incremental builds and caching when inputs and outputs are declared properly.

## 10. Check Your Understanding

1. You have an `App.java` file using no external libraries and want to create `.class` manually—which tool should you use? **`javac`**.
2. A project uses JUnit and many transitive libraries—who resolves artifacts and classpaths in the example? **Gradle's dependency management mechanism**.
3. You want to compile, test, and package with one command—what do you choose? **Gradle with `./gradlew build` and the configured tasks**.
4. You want every pull request to run that command automatically—where do you configure it? **A CI workflow**, such as GitHub Actions.
5. `build.gradle` has `testImplementation`, yet running `javac` directly still cannot import JUnit—why? **`javac` does not resolve Gradle dependencies; direct invocation requires the appropriate classpath or using a Gradle task**.
6. `./gradlew build` succeeds, but `java -jar file.jar` does not run—is the compiler broken? **Not necessarily; check the manifest/entry point and JAR type first**.

In summary, in a Java project using Gradle, **CI decides when and where to run**, **Gradle decides which tasks to run**, **the dependency manager provides classpaths**, and **`javac` compiles Java code into bytecode**. Separating these responsibilities helps you configure the right place and fix errors at the right layer.