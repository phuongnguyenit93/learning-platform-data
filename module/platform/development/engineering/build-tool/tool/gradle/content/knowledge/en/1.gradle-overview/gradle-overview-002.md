# Gradle's Role in the Compile, Test, Package, and Release Pipeline

## 1. Lesson Objectives

After this lesson, you will be able to:

- Explain why a Java project needs a build tool and what part Gradle handles in turning source code into a usable product.
- Distinguish between **compilation**, **testing**, **packaging**, **artifact publishing**, and **application deployment**.
- Read and run common Gradle tasks; understand how tasks connect into a dependency graph.
- Create a small Java application, run unit tests, create a JAR, package a distribution, and publish an artifact to Maven Local.
- Recognize common mistakes when using Gradle on personal machines and in CI/CD.

## 2. What Is Gradle and Where Does It Fit in the Pipeline?

**Gradle** is a build automation tool. Instead of requiring developers to manually invoke the compiler, gather libraries, run each test suite, create release files, and repeat those steps on a CI server, Gradle describes work through **tasks** along with their dependency relationships and executes them in the proper order.

Gradle **orchestrates** specialized tools: the JDK's Java compiler compiles Java code; test frameworks such as JUnit provide testing capabilities; Gradle plugins define packaging and publishing tasks. Gradle does not replace the JDK, JUnit, or deployment infrastructure.

A common flow:

~~~text
Source code + build config + dependencies
                 |
                 v
   Gradle determines tasks and dependencies
                 |
                 v
        Compile main source code
                 |
                 v
     Compile tests -> run tests
                 |
                 v
       Package JAR / distribution
                 |
                 v
     Publish artifact to repository
                 |
                 v
    Deployment pipeline to runtime environment
~~~

The diagram shows a common logical sequence. In an actual run, Gradle constructs a **task graph** based on the requested task; some steps may be skipped because they are unnecessary, already up to date, or retrieved from cache. Gradle can also run packaging or testing independently depending on the command, so it does not always execute the entire diagram.

## 3. Five Stages: Inputs, Responsibilities, and Outputs

| Stage | What Does Gradle Do? | Output or Evidence |
| --- | --- | --- |
| **1. Build preparation** | Reads configuration, applies plugins, determines tasks, and resolves required dependencies. | Task graph, classpath, build configuration. |
| **2. Compilation** | Invokes the compiler to turn source code into bytecode and processes resources. | `.class` files under the `build` directory, processed resources. |
| **3. Testing** | Compiles tests, prepares the test runtime, and runs tests via plugin/test framework mechanisms. | PASS/FAIL results, HTML/XML reports, build exit code. |
| **4. Packaging** | Assembles outputs into a JAR, ZIP/TAR distribution, or other format per plugin. | Artifacts such as JARs and distribution archives in `build/`. |
| **5. Publishing** | Pushes artifacts and metadata to a configured artifact repository via publishing plugins/tasks. | Package with `group/artifact/version` coordinates in a repository. |

**Publishing is different from deploying:** publishing makes a versioned artifact available for other systems to fetch; deploying installs and runs the artifact on a server, container, or target platform. Gradle can be integrated into a deployment pipeline, but a successful **build** alone does not mean the application has been deployed.

## 4. Gradle Describes Work via Plugins, Tasks, and Dependencies

### 4.1. Files You Will Encounter

- **settings.gradle**: names the root project, declares subprojects in a multi-project build, and configures certain plugin/dependency resolution settings.
- **build.gradle**: applies plugins, declares dependencies, configures Java/toolchains, tasks, and publishing; this example uses **Groovy DSL**. Projects may also choose **settings.gradle.kts** and **build.gradle.kts** with Kotlin DSL.
- **gradlew**, **gradlew.bat**, **gradle/wrapper/**: Gradle Wrapper, ensuring the whole team and CI run the same Gradle version specified by the project.
- **src/main/java**, **src/main/resources**: production source code and resources.
- **src/test/java**, **src/test/resources**: test code and resources.
- **build/**: output directory regenerated from builds; normally not committed to Git.

### 4.2. Plugins Provide Capabilities

For Java projects:

- **java** provides compilation, testing, and JAR creation mechanisms.
- **application** configures the main entry point, adds a task to run the application, and packages distributions with startup scripts. This plugin also applies the Java plugin.
- **maven-publish** enables publishing artifacts and metadata in Maven format.

Gradle has three main phases: **initialization** (determining participating projects), **configuration** (setting up projects/tasks), and **execution** (running selected tasks). These are the phases of a single build run, **distinct** from the five business stages in section 3.

### 4.3. Task Graph and Frequently Used Commands

| Command/Task | Meaning |
| --- | --- |
| **compileJava** | Compiles main Java source code. |
| **compileTestJava** | Compiles test code, depending on required outputs/configurations. |
| **test** | Runs tests; automatically requires relevant compilation steps. |
| **jar** | Creates a JAR from the main source set outputs. |
| **assemble** | Assembles the project's artifacts; with the `application` plugin this usually includes distributions. |
| **check** | Runs verification tasks wired into the lifecycle by plugins; with the Java plugin this includes `test`. |
| **build** | Lifecycle task depending on **assemble** and **check**. |
| **run** | Runs the main class via the `application` plugin. |
| **distZip** / **distTar** | Creates a ZIP/TAR distribution of the application along with runtime libraries and scripts. |
| **publishToMavenLocal** | Publishes Maven publications to the local Maven repository on the current machine. |
| **clean** | Deletes build outputs generated by Gradle to rebuild from scratch. |

For example, requesting **build** causes Gradle to evaluate required steps such as **compileJava**, **jar**, **compileTestJava**, **test**, **distZip**, and aggregate tasks. The exact order depends on configuration, plugins, versions, and the task graph; the table above should not be understood as a list that always runs strictly sequentially.

## 5. Hands-On Example: Java 17+, JUnit, and Gradle

The following example is a **standalone, runnable** project. It requires a JDK compatible with the chosen Gradle version, network access to download dependencies on the first run, and a pre-installed Gradle **once** to generate the Wrapper. Subsequent runs use the Wrapper.

### 5.1. Directory Structure

~~~text
gradle-demo/
├── settings.gradle
├── build.gradle
└── src/
    ├── main/
    │   └── java/com/example/gradle/GreetingApp.java
    └── test/
        └── java/com/example/gradle/GreetingAppTest.java
~~~

**settings.gradle**

~~~groovy
rootProject.name = 'gradle-demo'
~~~

**build.gradle**

~~~groovy
plugins {
    id 'java'
    id 'application'
    id 'maven-publish'
}

group = 'com.example.learning'
version = '1.0.0'

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

application {
    mainClass = 'com.example.gradle.GreetingApp'
}

dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

tasks.named('test') {
    useJUnitPlatform()
}

publishing {
    publications {
        mavenJava(MavenPublication) {
            from components.java
        }
    }
}
~~~

Explanation of key parts:

1. **plugins** creates the corresponding tasks and conventions.
2. **group** and **version**, combined with project name **gradle-demo**, form the artifact coordinates **com.example.learning:gradle-demo:1.0.0**.
3. **repositories { mavenCentral() }** specifies where Gradle looks up dependencies.
4. **java.toolchain** requests a Java 17 compiler, determining the JDK used for compilation. The environment must have a matching toolchain or a configured toolchain provisioning mechanism.
5. **testImplementation** adds JUnit for tests; **testRuntimeOnly** provides the launcher when running tests; **useJUnitPlatform()** selects JUnit Platform.
6. **mainClass** tells the **run** task and launch scripts in the distribution where the entry point is.
7. **MavenPublication** takes the Java component to produce artifacts and metadata when publishing.

**src/main/java/com/example/gradle/GreetingApp.java**

~~~java
package com.example.gradle;

public final class GreetingApp {
    private GreetingApp() {
    }

    public static String greeting(String name) {
        if (name == null || name.isBlank()) {
            return "Xin chào, khách!";
        }
        return "Xin chào, " + name.strip() + "!";
    }

    public static void main(String[] args) {
        String name = args.length > 0 ? args[0] : "Gradle";
        System.out.println(greeting(name));
    }
}
~~~

The **greeting** method holds logic that can be unit tested independently. **main** simply takes arguments and prints the result. Both **String.isBlank()** and **String.strip()** are supported in Java 17.

**src/test/java/com/example/gradle/GreetingAppTest.java**

~~~java
package com.example.gradle;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class GreetingAppTest {
    @Test
    void greetsNamedUser() {
        assertEquals("Xin chào, Gradle!", GreetingApp.greeting("Gradle"));
    }

    @Test
    void greetsGuestWhenBlank() {
        assertEquals("Xin chào, khách!", GreetingApp.greeting("  "));
    }
}
~~~

The two unit tests verify the valid-name branch and the blank-name branch respectively. The tests rely on JUnit, while **the business logic does not depend on Gradle**; Gradle handles compilation, loading test libraries, and launching tests.

### 5.2. Creating and Using the Wrapper

In the **gradle-demo** directory, run the following command if Gradle CLI is installed on the machine:

~~~bash
gradle wrapper
~~~

The command creates **gradlew**, **gradlew.bat**, and files in **gradle/wrapper/**. Commit the necessary Wrapper files so other machines and CI use the same Gradle version declared in **gradle-wrapper.properties**. When changing the Gradle version, update the Wrapper intentionally and check compatibility with the JDK and plugins.

Example commands on macOS/Linux use **./gradlew**; on Windows PowerShell use **.\gradlew.bat** followed by the same task name and arguments. For example:

~~~powershell
.\gradlew.bat test
~~~

### 5.3. Running Each Stage and Observing Output

**Step 1 — Inspect tasks:**

~~~bash
./gradlew tasks
./gradlew build --dry-run
~~~

**tasks** lists invokable tasks; **--dry-run** shows which tasks are planned for execution without running their task actions. Use this to inspect dependency relationships before running a real build.

**Step 2 — Compile and test:**

~~~bash
./gradlew compileJava
./gradlew test
~~~

If both tests pass, Gradle reports **BUILD SUCCESSFUL**. Inspect the HTML report at **build/reports/tests/test/index.html** and XML files at **build/test-results/test/**. If an assertion fails, the `test` task fails and build workflows depending on `test` also fail.

**Step 3 — Run the application:**

~~~bash
./gradlew run --args="Linh"
~~~

The stdout line printed by the application is:

~~~text
Xin chào, Linh!
~~~

Gradle also prints lines about tasks and build results; these vary by version and cache state, so they are not fixed application stdout.

**Step 4 — Build everything and locate packages:**

~~~bash
./gradlew clean build
~~~

With the configuration above, notable outputs include:

~~~text
build/libs/gradle-demo-1.0.0.jar
build/distributions/gradle-demo-1.0.0.zip
build/distributions/gradle-demo-1.0.0.tar
build/reports/tests/test/index.html
~~~

- **JAR** contains the project's main classes and resources. A standard JAR produced by the Java plugin is **not automatically** an executable fat JAR, does not bundle all runtime libraries, and does not include a `Main-Class` manifest attribute by default to run via **java -jar**.
- **ZIP/TAR distribution** created by the `application` plugin contains the JAR, runtime libraries, and startup scripts for Unix/Windows; use this when distributing a CLI application.
- **test report** is test evidence; only release a build after required quality gates have passed.

To package the distribution separately or create a pre-extracted runnable directory:

~~~bash
./gradlew distZip
./gradlew installDist
~~~

After **installDist**, you can run the script in **build/install/gradle-demo/bin/**. Creating a distribution does not mean the application is already running in production.

**Step 5 — Publish to Maven Local:**

~~~bash
./gradlew publishToMavenLocal
~~~

Gradle creates a Maven publication from the Java component and places the artifact along with its POM/metadata into the local Maven repository (typically under **~/.m2/repository/com/example/learning/gradle-demo/1.0.0/**). This step allows other projects on the same machine to consume the artifact as a dependency, but **does not publish to the Internet**.

To publish to Nexus, Artifactory, GitHub Packages, or another Maven-compatible repository, declare the target under **publishing.repositories**, set up appropriate credentials, and run the corresponding publish task. **publish** only sends to configured repositories; **publishToMavenLocal** is a separate path. Never place tokens or passwords in committed build files.

## 6. How Does Gradle Resolve Dependencies and Optimize Speed?

### 6.1. Dependencies and Classpaths

Instead of downloading JARs manually, Gradle resolves **dependency coordinates + versions + transitive dependencies** from repositories. Common configurations:

- **implementation**: libraries used in main code and typically needed at runtime; does not automatically expose all dependencies as public API of a library.
- **compileOnly**: present at compile time but not automatically placed onto the runtime classpath.
- **runtimeOnly**: needed only at runtime.
- **testImplementation**: used to compile and run tests.
- **testRuntimeOnly**: needed only at test runtime.

Gradle builds the corresponding classpaths rather than simply copying all JARs into one directory. You can inspect selected dependencies with:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency junit-jupiter --configuration testRuntimeClasspath
~~~

The second command is helpful when version conflicts arise or when you want to see why a particular dependency is present.

### 6.2. Incremental Builds, Up-to-Date Checks, and Caching

When a task's inputs and outputs show there is no new work to do, Gradle can mark the task **UP-TO-DATE**. If a build cache is configured and a matching result exists, Gradle can use **FROM-CACHE**. These labels differ from **NO-SOURCE**, which means the task has no source files to process.

Three commonly confused caches/checks:

1. **Dependency cache** stores downloaded libraries and metadata to reduce downloads from repositories.
2. **Up-to-date checks** avoid rerunning a task if its inputs and outputs remain valid.
3. **Build cache** reuses eligible task outputs from previous builds or a shared cache.

Speeding up builds does not remove the responsibility for task correctness. Custom tasks must properly declare inputs and outputs for caching mechanisms to work reliably. Using pinned dependency versions, the Gradle Wrapper, controlled toolchains, and consistent CI configuration helps make builds more reproducible; the Wrapper alone does not guarantee fully reproducible builds.

## 7. From Developer Machine to CI/CD and Release

A common pipeline has these gates:

~~~text
Checkout source
    |
    v
Install/provision matching JDK + run Gradle Wrapper
    |
    v
./gradlew clean build
    |
    +--> Compilation succeeded?
    +--> Required unit/integration tests and quality checks passed?
    |
    v
Store artifacts + test reports of the passing build
    |
    v
Assign version / release approval
    |
    v
Publish artifact to repository using CI-granted credentials
    |
    v
Deployment pipeline fetches the exact published artifact
    |
    v
Smoke test / monitor / rollback if needed
~~~

**Gradle handles the configured build and publishing parts.** GitHub Actions, GitLab CI, Jenkins, or a similar system decides **when** to run commands, stores artifacts, provides credentials, blocks releases when tests fail, and orchestrates deployment.

Practical principles:

- Run via the **Wrapper** locally and in CI to minimize Gradle version differences.
- Use the same target JDK/toolchain and managed dependency versions.
- Choose clear quality gates: **test** only runs tests; **build** goes through **assemble** and **check** in the standard lifecycle. Quality plugins can attach linting, static analysis, or integration tests.
- Assign meaningful artifact versions, tie them to source commits/tags, and archive build reports; when possible, promote **a single tested artifact** across environments rather than rebuilding arbitrarily per environment.
- Grant publish/deploy permissions in CI through a secret manager or secure environment variables; never commit credentials.
- Separate **build succeeded**, **publish succeeded**, and **deploy succeeded** into three separately observable states. Later steps can fail even when earlier steps succeeded.

## 8. Common Misconceptions and Errors

| Symptom | Common Cause | How to Handle |
| --- | --- | --- |
| **Task 'test' not found** | No plugin providing `test` was applied, running in the wrong project, or wrong task name. | Check **plugins**, run **./gradlew tasks --all**, and target the right project. |
| **No matching toolchains found** | No JDK satisfies the toolchain requirement, or automatic JDK download is not configured. | Install a matching JDK, check **java -version**, and verify toolchain configuration. |
| **Could not resolve dependency** | Wrong coordinates, missing repository, no network, proxy issues, or credential problems. | Check **repositories**, GAV/version, network connectivity, and repository access permissions. |
| **Tests fail even though compileJava succeeded** | Compilation only checks syntax/types; assertions or test setup have bugs. | Read the test report and stack trace; fix the root cause and rerun **test**. |
| **java -jar reports missing Main-Class or ClassNotFoundException** | A standard JAR lacks a startup manifest or runtime dependencies. | Run via **run** or the **application distribution**; only use an executable/fat JAR when configured properly. |
| **Second build run shows UP-TO-DATE** | No changes affected the task's inputs or outputs. | This is usually a valid optimization; use **clean build** when intentionally rebuilding. |
| **publish does not upload artifact to server** | Publishing repository, publication, or credentials are not configured. | Check **publishing.publications**, **publishing.repositories**, and the specific publish task. |
| **Works locally but breaks on CI** | Different Gradle/JDK, environment variables, OS, repositories, or test setup. | Use the Wrapper, pin the toolchain, inspect logs, and keep CI workflows reproducible. |

**Note on `clean`:** you do not need to run **clean** before every build. Deleting build outputs forfeits the benefit of up-to-date checks for those outputs; use it when verifying a clean rebuild or troubleshooting stale outputs.

## 9. Knowledge Self-Check

1. Why can **./gradlew build** run **test** even though the user did not invoke the `test` task directly?
2. What is the difference between **build/libs/gradle-demo-1.0.0.jar** and **build/distributions/gradle-demo-1.0.0.zip**?
3. If **compileJava** succeeds but unit tests fail, should the pipeline publish that release? Why?
4. Does **publishToMavenLocal** make the artifact appear on Maven Central or a production server?
5. What factors besides the Gradle Wrapper need to be controlled for consistent builds between personal machines and CI?

**Suggested answers:** (1) the **build** task depends on **check**, and the Java plugin wires **test** into **check**; (2) the main JAR differs from the distribution, which includes runtime libraries and launch scripts; (3) no, when tests are a mandatory quality gate; (4) no, it only publishes to Maven Local; (5) at least JDK/toolchain, dependencies/repositories, environment, configuration, and build inputs.

## 10. Conclusion

Gradle is a **build pipeline orchestrator**: it takes source code and configuration, selects and orders tasks, resolves dependencies, uses the JDK to compile, uses a test framework to test, creates artifacts via plugins, and publishes when requested. Understanding the boundaries between **compile → test → package → publish → deploy** helps you read logs accurately, pick the right commands, set quality gates in CI/CD, and avoid confusing a successful build with a successful release or deployment.

### Official References

- [Gradle — Task Basics](https://docs.gradle.org/current/userguide/task_basics.html)
- [Gradle — Base Plugin and lifecycle tasks](https://docs.gradle.org/current/userguide/base_plugin.html)
- [Gradle — Java/JVM Projects](https://docs.gradle.org/current/userguide/building_java_projects.html)
- [Gradle — Application Plugin](https://docs.gradle.org/current/userguide/application_plugin.html)
- [Gradle — Maven Publish Plugin](https://docs.gradle.org/current/userguide/publishing_maven.html)