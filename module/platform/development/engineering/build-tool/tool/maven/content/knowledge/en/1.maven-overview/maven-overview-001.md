# What is Maven and What Problems Does It Solve When Building Java?

## 1. Context: From Java Source Code to a Usable Build

Finishing your `.java` files does not mean you have produced an application or library ready for delivery. A real-world Java build process may need to:

1. Check Java configuration and version.
2. Download external libraries, including the libraries they depend on.
3. Compile source code and resources with the proper classpath.
4. Compile, run tests, and report errors when tests fail.
5. Package files into a JAR/WAR, generate reports, and perform quality checks.
6. Provide the same workflow for both developer machines and CI environments.
7. Publish the built artifact to an internal repository or distribution repository when needed.

With a single-file Java program, we can do this manually:

```bash
javac -d out src/main/java/com/example/App.java
java -cp out com.example.App
```

However, when a project has many classes, JUnit, JSON libraries, JDBC, multiple modules, or a series of verification steps, manual commands become hard to maintain. One machine might build successfully because the JARs are already in the IDE; another machine might fail due to missing libraries, choosing the wrong version, or using a different JDK. This is the set of problems Maven is designed to solve.

## 2. What is Maven?

**Apache Maven** is a **build automation and dependency management** tool for projects, especially popular in the Java ecosystem. Instead of each developer manually remembering compilation, JAR downloading, and packaging commands, the project describes its configuration in a **Project Object Model (POM)**, usually the `pom.xml` file in the root directory. Maven relies on that configuration, a conventional project layout, and a plugin system to execute build steps.

There are four foundational ideas:

- **Project model:** `pom.xml` declares identity, dependencies, plugins, build configuration, and optionally module/parent relationships.
- **Convention over configuration:** Maven understands standard directories such as `src/main/java` and `src/test/java` without needing each path to be reconfigured.
- **Build lifecycle:** steps from validation to compilation, testing, packaging, verification, and distribution are invoked using unified phases.
- **Dependency repository:** Maven automatically resolves, downloads, and caches artifacts and dependencies based on coordinates, versions, and configured repositories.

Maven is **not** a JDK, a Java compiler, a JVM, an IDE, or an application framework. Maven orchestrates the compiler/plugins and required libraries; `javac` remains the standard Java compiler underneath.

## 3. Specific Problems Maven Solves

| Problem with manual builds | How Maven helps | Practical benefit |
| --- | --- | --- |
| Having to list every file and path when compiling | Directory conventions and Compiler Plugin | Same build approach as the project grows |
| Copying JARs by hand, manually assembling the classpath | Declaring `dependencies` and automatic artifact resolution | Fewer missing library errors, easy-to-read dependency list |
| A library depends on other libraries | Transitive dependency resolution | No need to track down all sub-JARs by hand |
| Each machine uses different build commands | Standard phase commands like `mvn test`, `mvn verify` | Consistent workflow between local machines and CI |
| Easy to forget running tests before packaging | Test plugin bound to the lifecycle | The build can be blocked when tests fail |
| Hard to standardize JAR/WAR output and metadata | `packaging` and packaging plugins | Artifacts have predictable names, versions, and structures |
| Difficult to share internal libraries | `mvn install` or `mvn deploy` for the right purpose | Other modules can consume artifacts via repositories |
| Multiple modules need shared configuration | Parent POM, aggregator, `dependencyManagement`, and `pluginManagement` | Reduces duplicated configuration and version drift |

Maven does not eliminate every problem. Dependencies can still conflict, tests can still be written incorrectly, and a build is only truly reliably repeatable if plugin versions, JDKs, repositories, environment configurations, and inputs are well managed.

## 4. Concepts to Understand Before Running Maven

### 4.1. POM and Artifact Coordinates

The three basic fields identifying an artifact are:

- `groupId`: group/organization name, for example `com.example`;
- `artifactId`: project/artifact name, for example `hello-maven`;
- `version`: version, for example `1.0.0`.

This set is commonly referred to as **GAV** (`groupId:artifactId:version`). With `packaging=jar`, the sample build can produce `target/hello-maven-1.0.0.jar`. `modelVersion=4.0.0` is the commonly used **POM model** version—it does not mean you are running Maven 4.0.0. If `packaging` is not declared, the default packaging type for a standard Maven project is `jar`.

In `pom.xml`, **`dependencies`** describe the libraries used by the project; **`build/plugins`** describe the tools that perform build operations. For instance, JUnit is a dependency used to write/run tests, while Surefire is a plugin that triggers test execution during the lifecycle. These two roles are distinct.

### 4.2. Directory Convention

```text
hello-maven/
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── com/example/App.java
    └── test/
        └── java/
            └── com/example/AppTest.java
```

- `src/main/java`: Java source code of the application/library.
- `src/main/resources`: runtime resources (if any).
- `src/test/java`: test code.
- `src/test/resources`: test resources (if any).
- `target/`: files generated during the build, including compiled classes, test reports, and JAR/WAR; should not be treated as source code.

Using the standard structure helps plugins and IDEs locate sources/tests properly without having to write custom path scripts.

### 4.3. Repositories and Transitive Dependencies

Maven typically fetches dependencies from configured repositories (for example Maven Central) and caches downloaded files in the default local repository `~/.m2/repository` (on Windows, usually located in the user home directory at `.m2\repository`). Subsequent builds can reuse cached artifacts. Organizations often also use a mirror or internal repository manager.

For example, project A depends on B; B in turn depends on C. Maven can resolve C as a **transitive dependency** without A having to declare C just for B to work. However, if A's code **directly imports** APIs belonging to C, A should declare C explicitly to avoid implicit reliance on B's internal structure.

When encountering multiple versions of the same artifact, Maven applies dependency mediation rules (typically preferring the dependency path closest to the project; if at equal depth, declaration order can decide). Therefore, "Maven automatically downloads all the right libraries" does not mean all version conflicts vanish. The `mvn dependency:tree` command helps inspect the dependency tree.

**Dependency scope** determines which stages a library is present in:

| Scope | Typical meaning |
| --- | --- |
| `compile` (default) | Used during compilation and runtime; can propagate to dependent projects |
| `test` | Only used for compiling/running tests, e.g., JUnit |
| `runtime` | Needed at runtime and during testing, not needed on the compile classpath |
| `provided` | Present during compile/test, but expected to be provided by the runtime environment, e.g., Servlet API in a container |

Other scopes such as `system` and `import` have special use cases; `system` should generally be avoided in new configurations because it ties to local machine paths, while `import` is only used for POMs inside `dependencyManagement` (for example, a BOM).

### 4.4. Lifecycle, Phase, and Plugin Goal

Maven has standard lifecycles, among which `default` handles building/distribution, `clean` cleans build outputs, and `site` generates a project documentation site.

Commonly used phases in the `default` lifecycle:

| Phase | Primary work performed |
| --- | --- |
| `validate` | Validates the project and required configuration |
| `compile` | Compiles the main source code |
| `test` | Compiles and runs unit tests using the appropriate plugin/framework |
| `package` | Packages into a JAR/WAR depending on `packaging` |
| `verify` | Runs configured verification checks (which may include integration/quality checks) |
| `install` | Installs the artifact into the **local repository** for other projects on the same machine to use |
| `deploy` | Publishes the artifact to a configured **remote repository** |

Invoking a phase runs all preceding phases in the **same lifecycle**. For example, `mvn package` typically compiles, runs tests, and packages; `mvn verify` runs phases up to `verify`. Meanwhile, `clean` belongs to a different lifecycle: `mvn clean verify` first cleans old build outputs and then runs the `default` lifecycle up to `verify`.

A **phase** is a milestone in the process; a **goal** is a specific task executed by a plugin. For example, in a JAR project, the Compiler Plugin has the `compiler:compile` goal bound to the `compile` phase, and the Surefire Plugin has `surefire:test` bound to the `test` phase. You can also invoke a goal directly, such as `mvn dependency:tree`, without invoking a phase.

**Note:** `verify` does not automatically create an integration test suite or quality rule set; additional checks must be configured with the appropriate plugins.

## 5. Runnable Java 17 Example: Maven Managing Compile, JUnit, and Packaging

The following example shows the same small project being compiled, tested, and packaged into a JAR with a single Maven command. Prepare **JDK 17 or higher** and a compatible Maven installation or project-provided Maven Wrapper. Verify the JDK Maven actually uses with `mvn -version`.

Create the directory structure from Section 4.2 with the following three files.

### 5.1. The `pom.xml` File

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>hello-maven</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.4</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
        </plugins>
    </build>
</project>
```

The JUnit/plugin versions in the example are illustrative versions resolvable from repositories; in real-world usage, review versions supported by your organization and security patches. `maven.compiler.release=17` instructs compilation targeting Java 17 APIs and bytecode (with a JDK that supports `--release`); it does not download/install JDK 17. The `test` scope ensures JUnit does not become a runtime dependency of the application.

### 5.2. Application Code — `src/main/java/com/example/App.java`

```java
package com.example;

public final class App {
    private App() {
    }

    public static String message() {
        return "Hello, Maven!";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

### 5.3. Unit Test — `src/test/java/com/example/AppTest.java`

```java
package com.example;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void messageReturnsExpectedText() {
        assertEquals("Hello, Maven!", App.message());
    }
}
```

The test is named `AppTest` so Surefire detects it under standard test naming patterns. JUnit Jupiter provides the `@Test` annotation and assertions; Surefire executes tests during the `test` phase.

### 5.4. Build and Run

Open a terminal in the directory containing `pom.xml`:

```bash
mvn -version
mvn clean verify
java -cp target/classes com.example.App
```

The final line prints **exactly**:

```text
Hello, Maven!
```

After `mvn clean verify` succeeds, Maven has run the unit test above and created `target/hello-maven-1.0.0.jar`; test reports are typically located in `target/surefire-reports/`. Console messages while Maven runs, timings, and dependency download status vary by environment, so the full Maven log should not be treated as fixed stdout.

Because the example has no runtime dependencies outside the JDK, you can also run the main class from the JAR with:

```bash
java -cp target/hello-maven-1.0.0.jar com.example.App
```

**Do not assume `java -jar target/hello-maven-1.0.0.jar` works by default**: the standard JAR created here does not declare `Main-Class` in its manifest, and Maven does not automatically bundle external dependencies into a "fat JAR". Applications requiring runtime dependencies may need to supply a classpath or configure an appropriate packaging plugin.

### 5.5. Comparing Manual Actions and Maven

If you only need to compile `App.java`, `javac` may suffice. However, to run `AppTest` manually, you would have to fetch JUnit and its related libraries, build the test classpath, invoke the JUnit runner, check the exit code, and then package the JAR. Maven turns those repetitive tasks into POM configuration and the `mvn verify` command; both IDEs and CI can use this same workflow.

The fact that **tests can fail** is what provides control value: changing the expected assertion to a wrong string causes the test to fail and Maven to return a non-zero exit code, allowing the CI pipeline to block a release.

## 6. Common Workflows in Projects and CI

A workflow applicable from a local machine to CI:

1. Clone the project and check JDK and Maven requirements (`mvn -version` or wrapper).
2. Edit source code and tests, declaring/updating dependencies in `pom.xml` as needed.
3. Run `mvn test` for quick feedback; `mvn clean verify` to verify the build from a clean state.
4. Keep the artifact in `target/` or pass it to the release step when the build succeeds.
5. Use `mvn install` if you want modules/projects **on that same machine** to access the artifact from the local repository; use `mvn deploy` only when configured and authorized to publish to a remote repository.

In a project where Maven Wrapper (`mvnw` / `mvnw.cmd`) and its required wrapper files are committed, running `./mvnw clean verify` on macOS/Linux or `mvnw.cmd clean verify` on Windows ensures the entire team runs the same Maven distribution specified by the wrapper. The wrapper **does not automatically synchronize the JDK, OS, or external services**.

A basic CI job typically consists of: setting up the right JDK, checking out code, running the wrapper/Maven, checking the exit code, and archiving artifacts/reports. Caching the local repository can speed up builds, but caching does not replace version management. If there are multiple modules, an aggregator POM declaring `modules` lets Maven compute the build order from dependency relationships; a parent POM and `dependencyManagement` help share configuration and versions.

## 7. Common Limitations and Misconceptions

- **"Maven replaces the Java compiler."** False. Maven invokes the compiler (usually `javac`) through a plugin and requires an appropriate JDK; Maven does not provide a Java runtime for the application.
- **"Having a `pom.xml` guarantees identical builds on every machine."** Insufficient. Dependency, plugin, and JDK versions must be pinned/controlled; note that `SNAPSHOT` versions can change, as can machine configuration, external resources, timestamps, and non-deterministic steps.
- **"Once Maven downloads dependencies, conflicts no longer exist."** False. You still need to inspect the dependency tree, scopes, version management, and exclude dependencies only for specific reasons. Avoid arbitrarily excluding dependencies without understanding runtime needs.
- **"`mvn install` installs software into the operating system."** False. It installs the artifact into the **local Maven repository**; `deploy` is the step that publishes to a remote repository.
- **"`mvn package` only packages and does not run tests."** Under the standard lifecycle, the `package` phase passes through `test` first. Behavior only changes if a configuration or flag skips tests.
- **"Any built JAR can be run with `java -jar`."** Not necessarily: a `Main-Class` entry point and a way to supply runtime dependencies are still required.
- **"Maven can only compile and package."** Plugins can generate sources, lint code, run integration tests, generate reports, sign artifacts, and perform other steps, though they must be explicitly configured beyond default behavior.

## 8. Common Errors and How to Check Them

| Symptom | Check first |
| --- | --- |
| `mvn` command not recognized | Is Maven installed and on `PATH`, or does the project provide a wrapper? |
| `invalid target release: 17` / compiler error | Check the actual JDK in `mvn -version`, `JAVA_HOME`, and the `maven.compiler.release` requirement |
| Unable to download dependency/plugin | Check network, Maven Central/mirror, proxy, credentials, artifact coordinates/versions; read the `Could not resolve` line |
| `ClassNotFoundException` / `NoClassDefFoundError` | Check class name, build output, and runtime classpath; inspect scopes, excluded dependencies, and how the JAR is launched |
| Tests pass in the IDE but do not run / are not picked up in Maven | Check `src/test/java`, test naming, JUnit engine, Surefire version, and reports |
| Build passes locally but fails on CI | Compare JDK/Maven, dependencies, plugins, environment variables, OS, external files, and actual build commands |

Some useful diagnostic commands:

```bash
mvn -version
mvn dependency:tree
mvn help:effective-pom
mvn -e test
```

`mvn help:effective-pom` shows the POM after inheritance/profiles; `mvn -e` prints full stack traces on error. Diagnostic plugins may be downloaded on the first run. Avoid drastic measures like deleting the entire `.m2` directory or disabling all tests before identifying the root cause.

## 9. Best Practices So Maven Truly Solves Build Problems

1. Put `pom.xml` and the Maven Wrapper (if used) under version control; document JDK requirements clearly.
2. Directly declare dependencies whose APIs your project code uses; use `test` scope for test-only libraries.
3. Choose plugin/dependency versions intentionally; prefer centralized management via a parent/BOM as the project grows.
4. Have CI run an appropriate lifecycle phase, usually `verify`, and treat any non-zero exit code as a build failure.
5. Keep source code separate from `target/`; do not commit build outputs in normal workflows.
6. Manage repository permissions and secrets outside source code; update dependencies to address bugs/security issues through a controlled process.
7. Do not confuse a "successful" build with a business-correct application: quality still depends on designed tests and verification criteria.

## 10. Self-Check Questions

- Why are projects with external libraries hard to build reliably using only a few `javac` commands?
- When running `mvn verify`, how does Maven know it needs to compile, test, and package?
- How do `dependencies`, `plugins`, `test` scope, and `dependencyManagement` differ in their roles?
- What is the difference between `mvn package`, `mvn install`, and `mvn deploy`?
- Why might a successfully built JAR still fail to run with `java -jar`?

If you can answer these questions, you have grasped Maven's core value: **describing how to build via shared configuration, automatically managing most dependencies, executing repeatable build/test/packaging workflows, and producing artifacts that integrate cleanly with CI or other projects**.

### Official Documentation

- [Apache Maven — Introduction to the POM](https://maven.apache.org/guides/introduction/introduction-to-the-pom.html)
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Introduction to the Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)
- [Apache Maven — Maven in 5 Minutes](https://maven.apache.org/guides/getting-started/maven-in-five-minutes.html)
- [Maven Surefire Plugin — JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
