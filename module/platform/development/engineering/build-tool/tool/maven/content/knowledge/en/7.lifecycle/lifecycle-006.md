# Preparation, Compilation, and Test Execution Phases in Maven

## 1. Understanding the Flow from Source Code to Test Results

Before a Java project can be tested, it needs to go through several tasks: preparing resources, compiling production code, preparing test resources, compiling test code, and only then executing tests. Maven organizes this work into **ordered phases** within the default build lifecycle (`default lifecycle`).

For example, when running:

```bash
mvn test
```

Maven does not simply “open tests and run them”. It traverses the preceding phases up to `test`, during which the **plugin goals** bound to phases perform the actual work. For a Java project using `packaging=jar`, the typical path is:

```text
validate
  ↓
initialize / generate-sources / process-sources / generate-resources
  ↓
process-resources        → copy production resources
  ↓
compile                  → compile production Java
  ↓
process-classes / generate-test-sources / process-test-sources
  ↓
generate-test-resources / process-test-resources
                           → prepare test resources
  ↓
test-compile             → compile test Java
  ↓
process-test-classes
  ↓
test                     → execute unit tests
```

This is the **phase order**, not a claim that every phase performs a concrete task in every project. A phase may do nothing if no plugin goal is bound to it. The essence of Maven is combining **standard lifecycle milestones** with **plugins executing operations**. Running `mvn compile` causes Maven to go to `compile` and stop; running `mvn test` causes Maven to continue to `test`.

## 2. Distinguishing Phase, Goal, and Maven Commands

| Concept | Example | Meaning |
| --- | --- | --- |
| Lifecycle | `default`, `clean` | A sequence of phases defined by Maven |
| Phase | `process-resources`, `compile`, `test-compile`, `test` | A milestone in a lifecycle; invoking a phase runs the phases preceding it |
| Plugin | Maven Resources Plugin, Maven Compiler Plugin, Maven Surefire Plugin | Component containing execution logic |
| Plugin goal | `resources:resources`, `compiler:compile`, `compiler:testCompile`, `surefire:test` | Specific task performed by a plugin |
| CLI phase invocation | `mvn test` | Traverses phases of the `default` lifecycle up to `test` |
| CLI direct goal invocation | `mvn surefire:test` | Requests that goal; does not by default build all inputs created by preceding phases |

**Do not equate the `test` phase with the `surefire:test` goal.** In a standard JAR project, the Surefire goal is bound to the `test` phase, yet invoking the goal directly may skip the compilation and preparation steps beforehand. Conversely, `mvn test` may execute additional goals from other plugins configured by the POM.

Maven has three main lifecycles: `clean`, `default`, and `site`. The command `mvn clean test` sequentially requests the `clean` phase of the clean lifecycle and the `test` phase of the default lifecycle. `clean` deletes managed build outputs; it is not a phase sitting right before `compile` in the default lifecycle.

## 3. Phases Preparing for Compilation

### 3.1. `validate` and `initialize`

- `validate`: Maven verifies project information and configuration needed for a valid build at the relevant lifecycle/execution level. Do not assume this phase automatically runs all source quality, formatting, security, or dependency checks.
- `initialize`: milestone for plugins to prepare build state, properties, or directories when the project has appropriate configuration. In a minimal JAR project, this phase may have no notable goals.

Some projects add plugins checking rules, Java versions, or configuration at `validate`. That comes from **project plugin bindings and configuration**, not because the phase itself inherently checks every issue.

### 3.2. `generate-sources` and `process-sources`

- `generate-sources`: the logical place for plugins to generate Java code from schemas, protobuf, OpenAPI, or controlled inputs, and then register the source root before compilation.
- `process-sources`: intended for deliberate source processing operations before compilation.

Do not write generated code into `src/main/java` using an arbitrary script if the project can use a directory such as `target/generated-sources` and a plugin registering the root at the proper time. This allows `mvn clean compile` to regenerate code after deleting `target` and avoids making IDE/CI rely on stale outputs.

**Note:** binding a plugin to `generate-sources` does not automatically ensure the created files become a Java source root. The code-generation plugin or build-helper must declare/register the source for the appropriate compiler step.

### 3.3. `generate-resources` and `process-resources`

- `generate-resources`: point for preparing or generating resources when a plugin is configured.
- `process-resources`: typically runs `maven-resources-plugin:resources` to copy/filter production resources from `src/main/resources` into `target/classes` in a JAR project.

Suppose you have:

```text
src/main/resources/app.properties
```

with contents:

```properties
target=Maven
```

After running `mvn process-resources`, the file is expected at:

```text
target/classes/app.properties
```

A properties file **is not a Java file to be compiled**. It is placed on the production classpath so the application can read it via a class loader. Maven does not automatically copy every file in every directory; resource sources and filters come from POM configuration and effective conventions.

If resource filtering is enabled in `pom.xml`, contents may be substituted according to Maven properties. For resources that must remain byte-exact or have binary formats, carefully consider filtering, includes/excludes, and encoding.

## 4. The `compile` Phase: Creating Production Java Classes

With standard `packaging=jar`, the default goal bound to `compile` is `compiler:compile` of Maven Compiler Plugin. The plugin takes Java code from `src/main/java` (or declared source roots), uses the appropriate JDK/compiler, and writes `.class` files into `target/classes`.

Example:

```text
src/main/java/demo/lifecycle/App.java
    ↓ compiler:compile
target/classes/demo/lifecycle/App.class
```

Three components must be distinguished:

- **Java sources:** `.java` files under production source roots.
- **Compiler outputs:** `.class` files with matching package structure under `target/classes`.
- **Packaged artifact:** JAR/WAR file created in a later phase, usually `package`; running up to `compile` does not yet produce a JAR.

When code has dependencies to compile against, Maven computes the compile classpath from dependencies and appropriate scopes. Test-only dependencies do not become production libraries by default. Compilation can fail due to wrong Java release, missing libraries, syntax errors, or missing code generated in an earlier phase.

**Java 17 pinning example:** use the `maven.compiler.release` property or `<release>17</release>` configuration for Maven Compiler Plugin, and ensure the JDK used by Maven can compile for Java 17. Maven does not automatically upgrade/downgrade the machine's JDK version merely because the POM changed.

## 5. Preparing and Compiling Test Code

After `compile`, Maven has a dedicated sequence of phases for tests:

| Phase | Meaning in a Java Project |
| --- | --- |
| `process-classes` | Can process compiled Java classes, e.g., bytecode enhancement, when configured with a plugin |
| `generate-test-sources` | Generate additional test source code if needed |
| `process-test-sources` | Process test sources before compilation if configured |
| `generate-test-resources` | Generate resources dedicated to tests |
| `process-test-resources` | Typically invokes `resources:testResources`, copying `src/test/resources` into `target/test-classes` |
| `test-compile` | Typically invokes `compiler:testCompile` to compile `src/test/java` into `target/test-classes` |
| `process-test-classes` | Allows processing compiled test classes if a plugin is configured |
| `test` | Typically invokes `surefire:test` to execute unit tests |

Two crucial points:

1. `test-compile` only ensures **test code compiles**, not that tests have run. A test suite that compiles successfully can still fail at runtime due to logic bugs, bad data, environment errors, or exceptions.
2. The test classpath typically has visibility of production classes in `target/classes`, test classes/resources in `target/test-classes`, and test dependencies. Test resources must not accidentally be placed into the production JAR.

This separation allows a project to use a test framework like JUnit Jupiter without pulling unit test libraries into the application artifact's runtime dependencies. However, whether a test is discovered and executed by Maven depends on the Surefire plugin, framework/engine, class names, and configuration.

## 6. The `test` Phase: Executing Unit Tests

When the `test` phase runs in a standard Java JAR project, Maven Surefire Plugin executes tests according to configuration and the appropriate test engine, usually via class name patterns like `*Test`. Surefire outputs result logs and reports in `target/surefire-reports`.

A build can **compile successfully yet fail tests**. When a test returns a wrong result or throws an unexpected exception, Surefire normally reports a failure causing Maven to exit with a non-zero exit code, unless the project intentionally configures ignoring failures or skipping tests.

Do not treat `BUILD SUCCESS` as proof that “all tests ran” if the repository has skip configurations, finds zero tests, or runs a subset of tests. Inspect actual reports: tests run, failures/errors, and skipped tests.

### Why Does `mvn test` Not Require Packaging?

The `test` phase sits **before `package`** in the default lifecycle, so normal unit tests run against compiled classes and required dependencies without needing the packaged production JAR. Meanwhile, integration tests that require starting a packaged application may need later phases such as `integration-test` and `verify`, along with Maven Failsafe Plugin or another configuration. Do not assume Surefire runs all integration tests or deployments.

## 7. Java 17 and JUnit 5 Example: Running Phase by Phase and Observing Evidence

The following example can be built as **a standalone Maven project**. It uses a Java program reading a resource, a unit test class, and explicitly declared plugin versions to avoid other machines picking incompatible default plugins. Versions are merely reproducible example baselines, not claims of being the latest.

### 7.1. Directory Tree

```text
lifecycle-demo/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/
    │   │   └── demo/lifecycle/App.java
    │   └── resources/
    │       └── app.properties
    └── test/
        └── java/
            └── demo/lifecycle/AppTest.java
```

### 7.2. Production Code

File `src/main/java/demo/lifecycle/App.java`:

```java
package demo.lifecycle;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;

public final class App {
    private App() {
    }

    public static String message(String name) {
        return "Hello, " + name;
    }

    public static void main(String[] args) throws IOException {
        Properties properties = new Properties();

        try (InputStream input = App.class.getResourceAsStream("/app.properties")) {
            if (input == null) {
                throw new IllegalStateException("Missing app.properties");
            }
            properties.load(input);
        }

        System.out.println(message(properties.getProperty("target")));
    }
}
```

File `src/main/resources/app.properties`:

```properties
target=Maven
```

At `process-resources`, Maven copies `app.properties` into `target/classes`. At `compile`, Maven creates `App.class`. When running the program with the classpath pointing to `target/classes`, Java sees both the compiled class and the resource.

### 7.3. Test Code

File `src/test/java/demo/lifecycle/AppTest.java`:

```java
package demo.lifecycle;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class AppTest {
    @Test
    void greetingMaven() {
        assertEquals("Hello, Maven", App.message("Maven"));
    }

    @Test
    void greetingJava() {
        assertEquals("Hello, Java", App.message("Java"));
    }
}
```

Both methods use JUnit Jupiter. The tests verify the pure `message()` function and thus do not depend on execution order or network. The name `AppTest` helps Surefire discover it under default conventions when using compatible plugins and test frameworks.

### 7.4. Complete POM

File `pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>lifecycle-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.10.2</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.2.5</version>
            </plugin>
        </plugins>
    </build>
</project>
```

The POM declares `junit-jupiter` with `scope=test`, so tests have both the required API and engine without forcing production code to use JUnit. Maven Surefire Plugin `3.2.5` supports executing JUnit Platform/Jupiter. Maven Compiler Plugin uses `maven.compiler.release=17` to compile for Java 17; a JDK supporting that release must be available.

There is no need to add `<executions>` for the basic goals above because `packaging=jar` already has **default bindings** to the corresponding phases. Declaring the plugins here primarily serves to pin versions.

### 7.5. Running Each Milestone to See the Difference

Each command below **should be understood as a separate run**. To clearly observe each phase's effect, you can prepend `clean` before a specific command. Run in the directory containing `pom.xml` using a compatible Maven, JDK 17, and repository connectivity when plugins/dependencies need to be downloaded on the first run.

**Prepare production resources only:**

```bash
mvn clean process-resources
```

After this command, `target/classes/app.properties` should exist. `compile` has not been requested so do not assume `target/classes/demo/lifecycle/App.class` exists.

**Compile production classes:**

```bash
mvn clean compile
```

Maven runs phases before `compile`, including resource processing, and then compiles `App.java`. Check `target/classes/demo/lifecycle/App.class`.

**Compile tests without running tests:**

```bash
mvn clean test-compile
```

Maven prepares and compiles tests; after this command `target/test-classes/demo/lifecycle/AppTest.class` normally exists. Since the `test` phase has not been reached, do not conclude tests have run.

**Execute tests:**

```bash
mvn clean test
```

With configuration and code matching the example, Surefire runs **2 tests, 0 failures, 0 errors**; the test count can be verified in `target/surefire-reports`. Order and formatting of Maven log lines may vary by environment; do not assign a fixed Maven stdout snippet to every build.

To run the program after compiling:

```bash
java -cp target/classes demo.lifecycle.App
```

Stdout of this Java program is:

```text
Hello, Maven
```

You can use `mvn clean package` to run through tests and then create `target/lifecycle-demo-1.0.0.jar`. The example does not configure `Main-Class` in the manifest, so to run the JAR contents directly you must specify the full class name:

```bash
java -cp target/lifecycle-demo-1.0.0.jar demo.lifecycle.App
```

The `app.properties` file must also be packaged inside the JAR for this invocation to work; with the configuration above, Maven processes resources before creating the JAR. Use `jar tf target/lifecycle-demo-1.0.0.jar` to inspect entries.

## 8. Which Phases Run When Typing Common Commands?

| Command | What Maven Attempts in Default JAR Behavior |
| --- | --- |
| `mvn validate` | Up to `validate`; does not yet request compilation |
| `mvn process-resources` | Through preparation phases up to production resource processing |
| `mvn compile` | Through resource processing and compiling production Java |
| `mvn test-compile` | Through production compilation, test resource processing, and compiling test code |
| `mvn test` | Through all phases above and executing unit tests via the corresponding plugin |
| `mvn package` | Through `test` and then packaging when prior steps succeed |
| `mvn verify` | Through `package` and configured integration check phases up to `verify` |
| `mvn clean test` | Runs the clean lifecycle and then the default lifecycle up to `test` |

The condition **when prior steps succeed** is critical. If `compile` fails, Maven normally stops and does not reach `test-compile` or `test`. If unit tests fail and Surefire is not configured to ignore errors, execution does not proceed to `package`.

A command invoking a phase always includes phases **preceding it in the same lifecycle**, yet actual plugin goals depend on packaging, effective POM, plugin configuration, and profiles. For example, a `packaging=pom` project does not compile Java like a JAR module, and a WAR web project has a different packaging goal than JAR.

## 9. Common Errors When Working with compile and test

### 9.1. “Ran `mvn test` yet saw no tests”

Check:

- Are test files in `src/test/java` or configured test source roots?
- Do class names match Surefire's default discovery rules (e.g., `AppTest`)?
- Is there a `junit-jupiter` dependency or suitable test engine, and does the Surefire version support JUnit Jupiter?
- Are `-DskipTests`, `-Dmaven.test.skip=true`, profiles, or test exclusion configs active?
- Do reports in `target/surefire-reports` record any tests?

Do not fix this by adding an arbitrary phase if the real problem is test discovery or the test engine.

### 9.2. “`mvn compile` succeeded yet tests did not run”

This is the expected result per the lifecycle: `compile` happens before `test-compile` and `test`. Run `mvn test` or `mvn verify` depending on your goal. Do not use `mvn compiler:testCompile` as a substitute for unit testing, because that goal only compiles.

### 9.3. “`mvn surefire:test` failed due to missing test classes”

Invoking a goal directly does not by default recompile code and tests from a clean state. If the goal is an independent, repeatable test run, use `mvn test` so Maven builds the necessary inputs first.

### 9.4. “`mvn package` still succeeded even though no tests appeared to execute”

Check skip settings, test names, test counts, and Surefire reports. `package` only proves that the goals actually configured in the build completed. If tests were skipped or none were discovered, producing a JAR successfully does not mean tests adequately covered behavior.

### 9.5. Distinguishing Two Ways of Skipping Tests

- `mvn package -DskipTests`: in common plugin configurations, skips **executing** tests with Surefire, while test code is typically still compiled.
- `mvn package -Dmaven.test.skip=true`: Maven Compiler, Surefire, and Failsafe plugins support this property to skip both **compiling and executing** tests.

The two options have different consequences, especially when test code does not even compile. Do not abuse them in CI to hide test failures; if temporarily skipping in an intentional workflow, document the scope and compensating verification step clearly.

### 9.6. Java 17 Code Fails to Compile on CI

Check the JDK Maven actually uses via `mvn -version`; check `maven.compiler.release`, `JAVA_HOME`, Maven toolchains (if used), and the CI environment. Setting `release=17` in the POM does not download a new JDK and does not make an older JDK capable of compiling Java 17.

### 9.7. Resource Exists in Sources Yet Program Cannot Find It

Check `target/classes` after `process-resources`, verify `src/main/resources` is declared/not excluded, check the logical path of `getResourceAsStream`, filtering, and JAR contents after `package`. Test resources reside in `src/test/resources` and are handled separately by `process-test-resources`.

## 10. Extending the Workflow: Generated Code, Integration Tests, and CI

For auto-generated code, bind code-generation plugins to `generate-sources` and register source roots before `compile`. For tests needing pre-generated data, plugins preparing fixtures can be bound to an appropriate phase before `test`, while ensuring the task generates stable, re-runnable data that does not rely on implicit ordering.

**Unit tests and integration tests do not have to run in the same phase.** Under standard organization, Surefire handles unit tests at `test`, while Maven Failsafe Plugin can execute integration tests at `integration-test` and verify results at `verify`. Do not arbitrarily bind integration test goals to `integration-test` while omitting the `verify` phase if doing so breaks how Failsafe reports results and cleans up resources. From `mvn test`, one cannot conclude integration tests have run.

With CI, a common command to check a Java project before handoff is:

```bash
mvn -B clean verify
```

`-B` enables batch mode suitable for CI. `clean` reduces the risk of depending on stale outputs; `verify` passes through the packaging phase and configured verification steps. Even so, each project must inspect actual plugins/goals and test reports: merely having `verify` succeed does not mean Maven automatically ran integration tests, coverage checks, or security checks when those tasks were not bound to the lifecycle.

In multi-module projects, the Maven reactor also considers dependency relationships between modules. The order in which modules build and the phases inside each module are two different layers of orchestration; examine both the reactor log and per-module results when investigating errors.

## 11. How to Read Logs to See Where Maven Stopped

In the default log of a JAR project, lines appear similarly to:

```text
--- resources:...:resources (...) @ lifecycle-demo ---
--- compiler:...:compile (...) @ lifecycle-demo ---
--- resources:...:testResources (...) @ lifecycle-demo ---
--- compiler:...:testCompile (...) @ lifecycle-demo ---
--- surefire:...:test (...) @ lifecycle-demo ---
```

The `...` placeholders here are **illustrative symbols** for actual versions and execution IDs, not literal verbatim logs that will appear. Logs help identify which plugin goals ran and their corresponding phases via POM/bindings. If an error occurs, inspect the first meaningful error line, the running plugin/goal, and input conditions before making fixes.

| Stopping Point | What to Check |
| --- | --- |
| `process-resources` | Resource paths, filtering, encoding, and missing files |
| `compile` | Java syntax, `release`, compile dependencies, source roots |
| `process-test-resources` | Test fixtures and test resources |
| `test-compile` | JUnit/test dependencies, test source roots, package/class names |
| `test` | Assertions, runtime exceptions, test engine/provider, test discovery, and Surefire results |

When an error belongs to a plugin goal, check the documentation for the exact plugin version and the effective POM using `mvn help:effective-pom` if needed. Add `-X` to inspect debug logs when diagnosis demands it, though consider that environment data may appear in shared logs.

## 12. Takeaways When Designing a Maven Build

- **Phases are ordered standard milestones:** preparation → process resources → compile → prepare tests → test-compile → test. Invoking a phase normally traverses the phases preceding it.
- **Plugin goals perform the real work:** `resources:resources`, `compiler:compile`, `resources:testResources`, `compiler:testCompile`, and `surefire:test` are typical bindings for a Java project with `packaging=jar`.
- **Production code and test code have separate outputs:** `target/classes` and `target/test-classes`; the build maintains corresponding classpaths and dependency scopes.
- **`mvn test` is not the same as `mvn compile` or `mvn package`:** each command stops at a different milestone and provides a different level of evidence.
- **Evaluate quality based on real results:** inspect the number of tests run and reports, not just a build-success message or the presence of a JAR file.

### Official Documentation

- [Apache Maven — Introduction to the Build Lifecycle and lifecycle reference](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Introduction to the Standard Directory Layout](https://maven.apache.org/guides/introduction/introduction-to-the-standard-directory-layout.html)
- [Apache Maven Compiler Plugin — Java release](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html)
- [Apache Maven Resources Plugin](https://maven.apache.org/plugins/maven-resources-plugin/)
- [Apache Maven Surefire Plugin — JUnit Platform](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
- [Apache Maven Surefire Plugin — Skipping Tests](https://maven.apache.org/surefire/maven-surefire-plugin/examples/skipping-tests.html)
