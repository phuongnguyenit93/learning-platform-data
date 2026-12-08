# Maven Failsafe Plugin and Its Boundary with Surefire

## 1. Why do you need both Surefire and Failsafe?

In a Java project, a **unit test** typically runs fast, in isolation, and verifies a small class or rule. An **integration test** verifies multiple components working together—for example, a service calling a repository to read/write files, an application calling a real database, an HTTP endpoint returning a response, or a system starting supporting services before tests run.

Maven has two plugins from the same family that serve different purposes:

- **Maven Surefire Plugin:** primarily runs **unit tests**, usually bound to the `test` lifecycle phase.
- **Maven Failsafe Plugin:** designed for **integration tests**, with two goals, `failsafe:integration-test` and `failsafe:verify`, usually bound to the phases of the same names.

The difference is not just in class names:

> **Failsafe defers failing the build on assertion/test failures until the `verify` goal**, giving goals bound to the `post-integration-test` phase a chance to run and clean up the test environment. Surefire typically marks the build as failed right in the `test` phase if a unit test fails.

That last point **does not** guarantee every error is deferred: plugin resolution errors, environment startup failures, critical JVM errors, user-terminated processes, or interrupted infrastructure can still halt the lifecycle before cleanup runs. Failsafe's mechanism is meant to handle **failed test results** more safely.

Questions the learner should be able to answer after this lesson:

1. Why does `mvn test` usually not run integration tests named `*IT`?
2. Why must **both goals** `integration-test` and `verify` of Failsafe be bound?
3. How do the default test class discovery rules of the two plugins differ?
4. When running `mvn verify`, what is the order of unit test → setup → integration test → cleanup → verify?
5. What safeguard can be enabled so CI does not turn "green" when there are no integration tests?
6. Which test reports prove that Surefire/Failsafe **actually ran**, rather than merely compiling the sources?

The main example uses Maven 3.9.x, Java 17, and JUnit Jupiter 5.11.4 so you can observe the boundary yourself using one unit test and one integration test that interacts with the filesystem.

## 2. The boundary between unit tests and integration tests is a goal, not a Maven annotation

A **unit test** usually verifies a unit of logic with few dependencies, runs quickly, and produces reproducible results. For example: `GreetingFormatter.format(" Maven ")` returns `Hello, Maven!`.

An **integration test** verifies collaboration between components—for example, `GreetingService` taking the formatter's output, asking `GreetingRepository` to write a real file, and reading the file back. In more complex real-world applications, an integration test may touch an HTTP server, database, message broker, container, or external API.

On the JUnit side, **both can still use `@Test`**:

~~~java
import org.junit.jupiter.api.Test;
~~~

JUnit does not decide on its own whether a test is a unit test or an integration test merely because the class has this annotation. Maven separates the runs via **plugin + lifecycle phase + class-name selection rules or custom includes/excludes**.

Convention example:

~~~text
src/test/java/org/example/boundary/GreetingFormatterTest.java
    -> Surefire, unit test

src/test/java/org/example/boundary/GreetingFlowIT.java
    -> Failsafe, integration test
~~~

A test named `GreetingFlowIT` **is not automatically run by Failsafe** if the project has not bound Failsafe goals to the lifecycle or invoked the corresponding plugin goal. And a test named `GreetingFormatterTest` **does not automatically become an isolated unit test** if inside it calls a production database.

**The class name is the default routing mechanism, not the academic definition of the test type.**

## 3. Maven lifecycle: where the two plugins split

With `jar` packaging and the standard lifecycle, the phase order looks like this:

~~~text
validate
   |
compile
   |
test-compile      -> compiles src/test/java
   |
test              -> Surefire runs unit tests (*Test...)
   |
package           -> packages the artifact
   |
pre-integration-test   -> prepares environment, server, fixtures... if goals are bound
   |
integration-test       -> Failsafe runs integration tests (*IT...)
   |
post-integration-test  -> cleans up environment if goals are bound
   |
verify                 -> Failsafe checks IT results and fails the build if tests failed
~~~

The names `pre-integration-test`, `post-integration-test`, `integration-test`, and `verify` are **Maven lifecycle phases**, not test class names. In a project that only declares Failsafe without a server or DB, the setup and cleanup phases may have no goals attached; Maven can still pass through them.

| Command from project root | Notable phases/goals | Runs Failsafe IT in the sample POM in section 8? |
| --- | --- | --- |
| `mvn clean compile` | Compiles main sources, no tests yet | No |
| `mvn clean test` | Test compile, Surefire `test` | No |
| `mvn clean package` | Surefire then package | No |
| `mvn clean integration-test` | Surefire, package, setup if configured, Failsafe `integration-test` | Yes; **does not pass through cleanup/verify** |
| `mvn clean verify` | Full run up to `verify` | **Yes, and checks the final result** |
| `mvn clean install` | Passes through `verify` before `install` | Yes, if the plugin is bound |
| `mvn clean deploy` | Passes through `verify` before `deploy` | Yes, if the plugin is bound and not skipped |

**Recommendation:** when you want to run integration tests, use `mvn verify` or `mvn clean verify`. Apache Maven Failsafe warns **not to use `mvn integration-test` as a complete test command**, because it stops before `post-integration-test` and `verify`.

The `mvn verify` command **does not automatically activate Failsafe in every project**. You must have appropriate plugin/executions configuration (section 8), or an applied parent/plugin binding.

## 4. How do the two Failsafe goals work together?

### 4.1. The failsafe:integration-test goal

This goal:

- Selects appropriate test classes based on includes/excludes or `-Dit.test=...`.
- Runs tests via a provider, such as JUnit Platform/Jupiter in the sample project.
- Writes reports under `target/failsafe-reports` and the summary file `failsafe-summary.xml`.
- When an **assertion in an integration test fails**, records the result but is designed **not to immediately halt the Maven lifecycle due to a test failure in the `integration-test` phase itself**, giving the cleanup phase a chance to run.

This differs from forcing Surefire to run again in the `integration-test` phase, because Surefire is not designed to defer assertion failures to the end of the lifecycle loop the way Failsafe does.

### 4.2. The failsafe:verify goal

This goal:

- Reads the **Failsafe summary file** from the corresponding `integration-test` run.
- Checks the status of the integration tests.
- Reports **BUILD FAILURE** when an integration test actually failed and no ignore policy is enabled.

**Why not omit the `verify` goal?** If you only bind `failsafe:integration-test` and forget `failsafe:verify`, test failures may be written to the report yet **not properly converted into a build failure**. This allows the pipeline to potentially report success even though tests actually failed.

**Why not run only the `verify` goal?** It requires the corresponding summary/test results. If `integration-test` has not run and there is no valid summary for the current build, you cannot treat `verify` alone as a complete test run.

### 4.3. When is the environment cleaned up?

Suppose a project has a goal that starts a database/server in `pre-integration-test` and a goal that stops it in `post-integration-test`. If an assertion in an IT fails, Failsafe typically records the error, lets cleanup continue running, and only then does `verify` fail the build.

Do not promise this mechanism is an "absolute `finally`": if the server fails to start, the process is killed, the JVM crashes, or another plugin fails early, cleanup may not run. For real systems, CI should also enforce runner/container-level cleanup policies even when Maven is interrupted.

## 5. Default class naming rules: Surefire vs. Failsafe

According to the official documentation, **Surefire** selects four patterns by default:

~~~text
**/Test*.java
**/*Test.java
**/*Tests.java
**/*TestCase.java
~~~

**Failsafe** selects three patterns by default:

~~~text
**/IT*.java
**/*IT.java
**/*ITCase.java
~~~

Patterns like `*.java` are **plugin syntax** used to filter compiled classes in the test output; they do not mean Maven only compiles source files with those names. The Maven Test Compiler can compile all valid test sources in `src/test/java` before Surefire/Failsafe selects tests to run.

| Class name | Surefire default | Failsafe default | Explanation |
| --- | --- | --- | --- |
| `GreetingFormatterTest` | Yes | No | Suffix `Test`. |
| `TestGreetingFormatter` | Yes | No | Prefix `Test`. |
| `GreetingFormatterTests` | Yes | No | Suffix `Tests`. |
| `GreetingFormatterTestCase` | Yes | No | Suffix `TestCase`. |
| `GreetingFlowIT` | No | Yes | Suffix `IT`. |
| `ITGreetingFlow` | No | Yes | Prefix `IT`. |
| `GreetingFlowITCase` | No | Yes | Suffix `ITCase`. |
| `GreetingFlowSpec` | No | No | Needs renaming or custom include. |
| `TestGreetingFlowIT` | **Yes** | **Yes** | Starts with `Test` and ends with `IT`; likely to run twice. |
| `ITGreetingFlowTest` | **Yes** | **Yes** | Starts with `IT` and ends with `Test`. |

**Practical note:** names like `TestGreetingFlowIT` and `ITGreetingFlowTest` can be picked up by both plugins if both are configured in the same project/lifecycle. Do not assume the two pattern sets never overlap. Standardize on **`*Test` for unit tests** and **`*IT` for integration tests** (avoiding the `Test` prefix in IT names) to reduce the risk of running a test twice.

**Renaming the class alone is not enough if the plugin is not bound:** `GreetingFlowIT` still will not run when the project only has Surefire and no Failsafe executions.

## 6. Both test types can reside in src/test/java

A common misconception is that "integration tests must be placed in `src/it/java`". With standard Failsafe configuration, **this is not required**.

A project can be structured as:

~~~text
src/
├── main/java/
│   └── ... application classes ...
└── test/java/
    ├── .../GreetingFormatterTest.java
    └── .../GreetingFlowIT.java

target/
├── classes/
├── test-classes/
├── surefire-reports/
└── failsafe-reports/
~~~

By default, the Maven Compiler Plugin compiles both classes in `src/test/java` into `target/test-classes` during the `test-compile` phase. Afterward:

- Surefire looks for classes matching unit test naming rules.
- Failsafe looks for classes matching integration test naming rules.
- Both plugins share the same default test sources/classes directory, but have **two different execution times and two different reports directories**.

If an organization wants a separate source root such as `src/it/java`, it needs to **add a test source root** for Maven/Compiler Plugin (for example via the build-helper plugin or dedicated configuration) and configure the classpath/resources accordingly. **Simply creating the `src/it/java` directory does not make Maven automatically compile files placed there.**

When integration suites have vastly different environment dependencies, they can be separated into a dedicated Maven module or a dedicated profile/stage; this is not required for small projects.

## 7. Minimal POM configuration to bind Failsafe to the lifecycle

Key configuration:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.2</version>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

This is a **snippet inside `<build><plugins>`**, not a complete POM. Maven knows the default phase of each goal (`integration-test` for the corresponding goal, `verify` for the `verify` goal), so following the official Failsafe Usage guide, this configuration binds both goals without manually specifying `<phase>`.

Some teams prefer splitting into two executions for readability:

~~~xml
<executions>
    <execution>
        <id>run-integration-tests</id>
        <goals><goal>integration-test</goal></goals>
    </execution>
    <execution>
        <id>check-integration-test-results</id>
        <goals><goal>verify</goal></goals>
    </execution>
</executions>
~~~

This is also just a **configuration snippet inside the plugin**, and still relies on the default phase bindings of the Failsafe goals. If configured in a parent or profile, check the effective POM to ensure the executions actually apply to the target module.

**Do not confuse `pluginManagement` with `plugins`:** placing Failsafe in `<build><pluginManagement>` only supplies default configuration/version and **does not automatically activate** executions in every child. A child needs to declare the plugin or inherit an applied `build/plugins` execution.

## 8. Runnable Java 17 example: unit test and filesystem integration test

The following sample project keeps all sources in a single Maven project to highlight the **execution boundary**, without pulling in an external server or database. Even though it is compact, the integration test **is not just calling a pure function**: it goes through `GreetingService` and `GreetingRepository`, performing I/O with `java.nio.file.Files` in a temporary directory provided by JUnit.

Requirements: JDK 17+, compatible Maven 3.9.x, and ability to download dependencies and plugins from a trusted repository if not already cached.

Structure:

~~~text
failsafe-boundary-demo/
├── pom.xml
└── src/
    ├── main/java/org/example/boundary/
    │   ├── GreetingFormatter.java
    │   ├── GreetingRepository.java
    │   └── GreetingService.java
    └── test/java/org/example/boundary/
        ├── GreetingFormatterTest.java
        └── GreetingFlowIT.java
~~~

### 8.1. Complete pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>org.example.training</groupId>
    <artifactId>failsafe-boundary-demo</artifactId>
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
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.5.2</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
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
</project>
~~~

This is the **complete POM**. Both plugins are pinned to the **same version 3.5.2** to avoid mixing provider/reporting versions unnecessarily. This is a pinned version for the lesson, not a claim that it is the latest version on Maven Central.

**Both `failIfNoTests=true` settings are policies of the sample project**, not defaults of the two plugins. They are appropriate because the demo **intentionally has** both unit and integration tests; for modules containing only codegen/BOM or modules lacking one of the two test types, do not apply those guards mechanically to every module.

No `<includes>` configuration is needed because both test class names match the default patterns. No `src/it/java` configuration is needed because both classes live in `src/test/java`.

### 8.2. Main source: GreetingFormatter.java

Path `src/main/java/org/example/boundary/GreetingFormatter.java`:

~~~java
package org.example.boundary;

public final class GreetingFormatter {
    private GreetingFormatter() {
    }

    public static String format(String name) {
        String cleaned = name.strip();
        if (cleaned.isEmpty()) {
            cleaned = "guest";
        }
        return "Hello, " + cleaned + "!";
    }
}
~~~

This is pure Java code. Java 17's `String.strip()` removes leading and trailing whitespace. For `"  Maven  "`, the result is `"Hello, Maven!"`; for an all-whitespace string, it returns `"Hello, guest!"`. The method assumes `name` is non-null; null is not a test case in the sample lesson, so do not infer null handling.

### 8.3. Main source: GreetingRepository.java

Path `src/main/java/org/example/boundary/GreetingRepository.java`:

~~~java
package org.example.boundary;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Objects;

public final class GreetingRepository {
    private final Path file;

    public GreetingRepository(Path file) {
        this.file = Objects.requireNonNull(file, "file");
    }

    public void save(String greeting) throws IOException {
        Files.writeString(file, greeting, StandardCharsets.UTF_8);
    }

    public String load() throws IOException {
        return Files.readString(file, StandardCharsets.UTF_8);
    }
}
~~~

In the example, `file` points to a file inside an existing temporary directory (see the IT). `Files.writeString` with default options creates the file if it does not exist and overwrites existing content. `Files.readString` reads it back as UTF-8. Both methods throw `IOException` when the filesystem reports an error; the integration test will verify the end-to-end result.

No libraries outside the JDK are needed for the repository. No personal machine paths or production files are hard-coded.

### 8.4. Main source: GreetingService.java

Path `src/main/java/org/example/boundary/GreetingService.java`:

~~~java
package org.example.boundary;

import java.io.IOException;
import java.util.Objects;

public final class GreetingService {
    private final GreetingRepository repository;

    public GreetingService(GreetingRepository repository) {
        this.repository = Objects.requireNonNull(repository, "repository");
    }

    public String greetAndStore(String name) throws IOException {
        String greeting = GreetingFormatter.format(name);
        repository.save(greeting);
        return repository.load();
    }
}
~~~

`GreetingService` combines **formatter + repository**: it generates the content, writes it to a file, and loads back the stored value. This is a flow involving genuine collaboration across multiple classes and I/O, suitable for a minimal integration test example.

### 8.5. Unit test: GreetingFormatterTest.java

Path `src/test/java/org/example/boundary/GreetingFormatterTest.java`:

~~~java
package org.example.boundary;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class GreetingFormatterTest {
    @Test
    void removesSurroundingWhitespace() {
        assertEquals("Hello, Maven!", GreetingFormatter.format("  Maven  "));
    }

    @Test
    void usesGuestForBlankName() {
        assertEquals("Hello, guest!", GreetingFormatter.format("   "));
    }
}
~~~

The class name ends with `Test`, so Surefire **selects it by default**. The test has **2 `@Test` methods**. They only call the formatter without writing files or requiring a database, making it an appropriate unit test example.

JUnit Jupiter allows test classes and test methods to have package-private visibility. Omitting `public` does not prevent Surefire from running them.

### 8.6. Integration test: GreetingFlowIT.java

Path `src/test/java/org/example/boundary/GreetingFlowIT.java`:

~~~java
package org.example.boundary;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class GreetingFlowIT {
    @TempDir
    Path tempDir;

    @Test
    void storesAndReloadsGreetingAcrossComponents() throws IOException {
        Path file = tempDir.resolve("greeting.txt");
        GreetingRepository repository = new GreetingRepository(file);
        GreetingService service = new GreetingService(repository);

        assertEquals("Hello, Maven!", service.greetAndStore("  Maven  "));
        assertEquals("Hello, Maven!",
                Files.readString(file, StandardCharsets.UTF_8));
    }
}
~~~

This is a valid JUnit Jupiter integration test:

- `@TempDir` provides a temporary directory managed by JUnit so the test does not touch production files.
- `GreetingService` invokes `GreetingFormatter` and `GreetingRepository`.
- `GreetingRepository` writes a real file; the test checks the return value **and** reads the file back from the filesystem.
- The class `GreetingFlowIT` ends with `IT`, **not matching Surefire's default `*Test`**, while matching Failsafe's default `*IT`.
- There is **1 test method**. It only runs in Failsafe during the default run of this POM when the lifecycle reaches `integration-test`.

Both test classes can be run from an IDE regardless of their names, but that **does not prove the Maven lifecycle runs them**. Inspect the reports from Maven.

## 9. Experiment 1: mvn clean test runs only unit tests

In the `failsafe-boundary-demo` directory:

~~~bash
mvn -B -ntp clean test
~~~

Based on the sample POM and sources:

1. Maven compiles the three main classes.
2. Maven test-compiles **both** `GreetingFormatterTest` and `GreetingFlowIT` into `target/test-classes`.
3. Surefire runs `GreetingFormatterTest` because its name matches `*Test`.
4. JUnit executes **2 unit test methods**.
5. Failsafe **has not been invoked yet**, because the lifecycle only reaches the `test` phase.

A summary of the **expected results**, not verbatim stdout of the full Maven command:

~~~text
Surefire:
  GreetingFormatterTest -> Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
Failsafe:
  Not executed by "mvn clean test"
~~~

You will see:

~~~text
target/test-classes/org/example/boundary/GreetingFormatterTest.class
target/test-classes/org/example/boundary/GreetingFlowIT.class
target/surefire-reports/TEST-org.example.boundary.GreetingFormatterTest.xml
~~~

However, **having `GreetingFlowIT.class` in the test output does not mean it ran**. Test compilation and test execution are two separate steps.

Because `clean` was included, reports from any prior build were removed; therefore an old `failsafe-reports` directory will not be mistaken for the result of the new `mvn test` run.

## 10. Experiment 2: mvn clean verify runs both Surefire and Failsafe

Run:

~~~bash
mvn -B -ntp clean verify
~~~

Based on the sample POM:

1. Surefire in the `test` phase: runs **2 tests** in `GreetingFormatterTest`.
2. Maven performs `jar` packaging.
3. Failsafe in the `integration-test` phase: runs **1 test** in `GreetingFlowIT`.
4. The `post-integration-test` phase can run cleanup goals if configured by the project; the sample has no separate server so there is no additional cleanup goal.
5. Failsafe `verify` checks the IT summary; if the results match the sample code, the build succeeds.

Test count summary according to the **given source code**:

~~~text
Surefire:
  GreetingFormatterTest: 2 tests, 0 failures
Failsafe:
  GreetingFlowIT:        1 test, 0 failures
Total methods run:       3 tests
BUILD SUCCESS expected when dependencies/plugins resolve and environment works
~~~

These are the **expected test counts**, not fabricated live logs or build timings. Maven may display extra lines, logger prefixes, and differing report metadata.

After a successful `verify`, output worth checking:

~~~text
target/
├── classes/org/example/boundary/
│   ├── GreetingFormatter.class
│   ├── GreetingRepository.class
│   └── GreetingService.class
├── test-classes/org/example/boundary/
│   ├── GreetingFormatterTest.class
│   └── GreetingFlowIT.class
├── surefire-reports/
│   ├── TEST-org.example.boundary.GreetingFormatterTest.xml
│   └── org.example.boundary.GreetingFormatterTest.txt
├── failsafe-reports/
│   ├── TEST-org.example.boundary.GreetingFlowIT.xml
│   ├── org.example.boundary.GreetingFlowIT.txt
│   └── failsafe-summary.xml
└── failsafe-boundary-demo-1.0.0.jar
~~~

This is a **condensed tree of key files**, not an exhaustive list of every Maven metadata/report generated file. Plugin versions or test providers may generate additional outputs. The `failsafe-summary.xml` file is what `failsafe:verify` uses to determine the IT outcome.

## 11. Why should you not run mvn integration-test alone?

Compare the two commands:

~~~bash
mvn -B -ntp clean integration-test
mvn -B -ntp clean verify
~~~

The first command finishes **before** `post-integration-test` and `verify`. If the project needs to stop a server/container after ITs, the cleanup goal bound to `post-integration-test` **does not run** in the first command.

More importantly, if an integration test contains a failing assertion, Failsafe is designed to **defer the IT result failure**. Thus `mvn integration-test` can **return a success exit code even though the report records an IT failure**, because `failsafe:verify` has not been executed. Do not use that status code to certify that integration tests passed.

The `mvn verify` command completes the full cycle and lets Failsafe check the summary, making it the right choice.

### Failure experiment (apply temporarily on a copy)

In `GreetingFlowIT`, change **one assertion**:

~~~java
assertEquals("WRONG", service.greetAndStore("  Maven  "));
~~~

This is a **temporary replacement line**, not the final source of the example. When running `mvn clean verify`, Surefire can still pass the two unit tests, Failsafe records the IT failure, and the `verify` goal marks the build as failed. If the environment has a cleanup goal in `post-integration-test`, it gets a chance to run before `verify` fails.

Do not conclude that **all** IT errors will wait until `verify`; a plugin resolution error or failure in `pre-integration-test` can still block early.

After the experiment, **restore the correct assertion** and re-run `mvn clean verify` to bring the project back to a passing build state.

## 12. Setting up and cleaning up the integration test environment

For an integration test using an HTTP server/database, the lifecycle loop is typically designed as:

~~~text
pre-integration-test
  -> start test server / database container
  -> prepare schema, test dataset

integration-test
  -> Failsafe runs *IT test classes
  -> saves failures to its summary rather than stopping immediately
  -> tests call real endpoint/database

post-integration-test
  -> stop server / container
  -> delete temporary resources

verify
  -> failsafe:verify reads summary
  -> fail build if IT failed
~~~

These start/stop tasks **do not happen automatically** just by adding Failsafe. You must bind goals from an environment management plugin, such as a server/container plugin, to the appropriate phases. This is a **conceptual lifecycle model**, not a complete POM ready to use for any database.

An illustrative phase configuration snippet, not attached to the runnable POM:

~~~xml
<execution>
    <id>start-test-environment</id>
    <phase>pre-integration-test</phase>
    <goals>
        <goal>start</goal>
    </goals>
</execution>
<execution>
    <id>stop-test-environment</id>
    <phase>post-integration-test</phase>
    <goals>
        <goal>stop</goal>
    </goals>
</execution>
~~~

**Note:** `start`/`stop` in this snippet are **hypothetical goals of a specific plugin**; do not insert them into `maven-failsafe-plugin` itself because Failsafe does not provide `start`/`stop`. For real configuration, pick an appropriate test environment management plugin and read its documentation on goals/daemon/cleanup/ports.

Principles to apply:

- Use **independent test data**; do not call a production database or endpoint containing real data.
- Have **timeouts/health checks** to determine that the environment is ready before ITs run.
- Do not share fixed ports/databases or test directories across parallel CI jobs if they can conflict.
- Clean up resources even when a job is aborted using supplementary mechanisms from the CI/container platform.
- Do not put credentials in the POM or print secrets in `-X` logs.
- Keep environments/test fixtures reproducible via pinned container images/versions or stable scripts.

## 13. Distinguishing reports and summary files of the two plugins

By default:

| Output type | Surefire | Failsafe |
| --- | --- | --- |
| Report directory | `target/surefire-reports` | `target/failsafe-reports` |
| Test class XML file | `TEST-...Test.xml` | `TEST-...IT.xml` |
| Text report | `...Test.txt` | `...IT.txt` |
| Summary used to decide IT failures after cleanup | Does not use Failsafe summary | `failsafe-summary.xml` |
| Phase marking test failure | Usually `test` | `verify` (for IT results) |

An XML report file may contain:

~~~xml
<testsuite name="org.example.boundary.GreetingFlowIT"
           tests="1" failures="0" errors="0" skipped="0">
    <!-- Testcase/properties content and execution time omitted -->
</testsuite>
~~~

This is an **illustrative XML snippet**, not an actual report from Maven; attribute values, duration, and other sub-elements may vary. Check these metrics:

- `tests`: number of test cases recorded.
- `failures`: number of assertion failures.
- `errors`: runtime/test infrastructure errors reported in the suite.
- `skipped`: skipped/disabled tests.
- Does the test class name appear in the **report directory of the expected plugin**?
- Does `failsafe-summary.xml` exist and did `verify` run?

**Do not carelessly combine Surefire and Failsafe test counts from different runs.** Use `mvn clean verify` for a single clean run, then archive both report directories if CI needs aggregation.

If Surefire passes 2 tests while Failsafe has 0 tests, `mvn verify` can succeed **when Failsafe is not configured with `failIfNoTests=true`**. That does not prove an integration suite exists.

## 14. Controlling the zero integration tests case

The Failsafe documentation states that `failIfNoTests` **defaults to false**. This means a module with a Failsafe execution but no classes matching `IT*`/`*IT`/`*ITCase` may **not fail the build simply due to missing ITs**, depending on configuration and other conditions.

For a module that **must have integration tests**, consider:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.2</version>
    <configuration>
        <failIfNoTests>true</failIfNoTests>
    </configuration>
    <executions>
        <execution>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

This snippet belongs in `build/plugins`. The sample POM in section 8 already enables the equivalent guard.

**Limitation:** `failIfNoTests=true` only detects the situation where **no tests are selected to run** per plugin semantics. If one IT passes while two other ITs are missed due to misnaming, the guard can still pass. Combine this with naming reviews and minimum report/test count checks in CI.

Do not set the `failIfNoTests=true` guard for **all children** from the parent if some modules are only BOMs, aggregators, generated code, or are not designed to have ITs. Only attach the policy to modules/stages that actually require ITs.

## 15. Running a single integration test: -Dit.test vs. -Dtest

Surefire provides a parameter to select a specific test class:

~~~bash
mvn -B -ntp -Dtest=GreetingFormatterTest test
~~~

Failsafe uses a different user property:

~~~bash
mvn -B -ntp -Dit.test=GreetingFlowIT verify
~~~

The second command proceeds to the `verify` phase, so it includes Failsafe `integration-test` + `verify` when configured like the sample POM. It is not a standalone `failsafe:integration-test` goal invocation.

You can select a method (when supported by the provider and Failsafe version):

~~~bash
mvn -B -ntp "-Dit.test=GreetingFlowIT#storesAndReloadsGreetingAcrossComponents" verify
~~~

**Distinctions:**

- `-Dtest=...` is primarily used to control Surefire.
- `-Dit.test=...` is used to control Failsafe.
- `-Dit.test` selects the **test class/method for this Failsafe run**; it does not change the project's default naming conventions in CI.
- If using `-Dit.test=DoesNotExistIT`, Failsafe has `failIfNoSpecifiedTests` (defaulting to **true**) to fail when the specified test is not found.
- In a multi-module reactor, an explicit test filter may fail to match in other modules, causing those modules to fail; use `-pl` to select the target Maven module when appropriate.

**Warning:** `-Dit.test=...` does not "turn off" Surefire. When running `mvn verify`, Surefire can still run during the `test` phase before Failsafe. If you want to run only an integration suite in a dedicated job, design appropriate pipelines/profiles/skip flags rather than mistaking one parameter for skipping other plugins.

## 16. Skip flags and the risk of bypassing tests

Common flags:

| Flag | Common effect | Warning |
| --- | --- | --- |
| `-DskipTests` | Skips running tests in Surefire; scope of effect on Failsafe must be verified against version/configuration. | Do not use in jobs requiring full unit/IT coverage. |
| `-DskipITs=true` | Supported by Failsafe to **skip execution of integration tests**, though test sources may still be compiled. | Can make `mvn verify` pass "green" without running ITs. |
| `-Dmaven.test.skip=true` | Skips both test compilation and execution for plugins that honor the property. | Can cause both unit and ITs not to run. |
| `-Dmaven.test.failure.ignore=true` | Some test plugins allow ignoring failure results. | Dangerous in a quality gate. |
| `-Dtest=...` | Surefire filter. | Does not mean Failsafe selects the test. |
| `-Dit.test=...` | Failsafe filter. | Does not mean Surefire selects the test. |

Because `-DskipTests` has had differences across Failsafe generations, **the clearest way to skip only integration tests is `-DskipITs=true`** according to Failsafe's documentation. If you want to run the full test suite, do not pass skip flags.

The Maven phase also matters: `mvn package` **is not** a standard IT command even if the JAR built successfully.

Before concluding a test did not run due to naming, check the log for "Tests are skipped", active profiles, effective plugin executions, and plugin version.

## 17. Surefire and Failsafe can configure includes/excludes independently

Some projects do not use the `*Test`/`*IT` convention—for instance, integration tests ending with `*E2E`. You can add includes for Failsafe:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.2</version>
    <configuration>
        <includes>
            <include>**/IT*.java</include>
            <include>**/*IT.java</include>
            <include>**/*ITCase.java</include>
            <include>**/*E2E.java</include>
        </includes>
    </configuration>
    <executions>
        <execution>
            <goals><goal>integration-test</goal><goal>verify</goal></goals>
        </execution>
    </executions>
</plugin>
~~~

This is a **Failsafe configuration snippet**, not a complete sample POM. The main exercise does not need custom includes.

**Important:** when declaring custom `includes`, you are redefining the set of selected patterns. If you only add `**/*E2E.java` without keeping the needed `*IT` patterns, previous ITs may no longer be selected.

Similarly, if Surefire needs to run `*Spec` names, configure Surefire separately; do not edit Failsafe and expect Surefire to follow suit. Excludes between the two plugins **do not sync automatically**.

Example of an intentional Failsafe exclusion:

~~~xml
<excludes>
    <exclude>**/*UnstableIT.java</exclude>
</excludes>
~~~

Use this only when there is a clear policy and tracking to restore the test. Temporarily excluding tests can mask regressions; a build with many excludes should not be treated as a full test suite.

JUnit `@Tag("integration")` also **does not automatically move a test from Surefire to Failsafe**. To filter using tags, configure providers/plugins and class naming/includes intentionally.

## 18. When both plugins accidentally run the same class

Surefire and Failsafe **are not two completely mutually exclusive name sets**. Look at this example:

~~~java
package org.example.boundary;

import org.junit.jupiter.api.Test;

class TestGreetingFlowIT {
    @Test
    void example() {
    }
}
~~~

This is an **illustrative standalone class**, not part of the runnable project in section 8. The name `TestGreetingFlowIT`:

- Starts with `Test` → matches Surefire `Test*.java`.
- Ends with `IT` → matches Failsafe `*IT.java`.

Therefore, during `mvn verify`, the test can run twice: once in Surefire `test` and once in Failsafe `integration-test`.

Impacts:

- The test takes twice as long.
- Tests creating external data may read/write twice and hit unexpected state.
- Reports record the same test logic in two directories, misleading readers into thinking there are two separate tests.

**How to handle it:** standardize on non-overlapping naming, such as `GreetingFormatterTest` for unit and `GreetingFlowIT` for integration. If different naming is required, configure corresponding includes/excludes and verify both report directories after `clean verify`.

Especially avoid `ITSomeTest`, because the `IT` prefix belongs to Failsafe and the `Test` suffix belongs to Surefire. Do not assume an "integration" label on a test method is enough to keep Surefire from picking up the class.

## 19. Failsafe does not replace real integration testing

Failsafe **is only a mechanism to run tests and verify results**. It does not automatically create databases, Docker containers, HTTP servers, mock servers, secrets, schemas, or test datasets.

If an integration test requires PostgreSQL, RabbitMQ, Kafka, an S3 emulator, or an HTTP endpoint, you must design the setup:

- Use dedicated test services/containers with pinned versions.
- Provide configuration via environment variables or test properties without secrets in Git.
- Wait for readiness/health checks instead of merely sleeping for a fixed duration.
- Use isolated resources per parallel worker.
- Configure timeouts and failure diagnostics.
- Clean up after tests, plus CI cleanup when a job is aborted mid-run.
- Do not call production infrastructure with uncontrolled data.

A JUnit test method can be annotated with `@Test` and call an HTTP endpoint; **integration test quality lies in the architecture and assertions**, not in the `*IT` name. Failsafe coordinates execution timing and results, while the test suite must verify actual behavior.

With the file example in section 8, integration comes from two classes collaborating with the filesystem, yet it **does not fully simulate** the setup/teardown cost of a database server. The lesson intentionally uses a small, self-isolated, reproducible fixture without touching infrastructure.

## 20. Multi-module Maven: configuring Failsafe selectively

A reactor can consist of:

~~~text
root/pom.xml             # parent/aggregator, packaging pom
├── domain/pom.xml       # unit tests
├── persistence/pom.xml  # integration tests with database
└── api/pom.xml          # unit + HTTP integration tests
~~~

In a multi-module project:

- Not every child needs to run integration tests.
- If the parent imposes Failsafe `failIfNoTests=true` on all children, modules without `*IT` may fail unnecessarily.
- You can manage **plugin versions/configuration** in the parent `pluginManagement`, while activating `build/plugins` and executions only in modules that have an integration suite.
- If an organization wants Failsafe to run in every module, there must be a rule for handling modules without ITs and tracking coverage per module.
- Project dependencies between modules must be declared in `pom.xml`; merely listing `<modules>` does not create dependencies.

Command to select a Maven module:

~~~bash
mvn -pl :persistence -am clean verify
~~~

This is an **illustrative command for a reactor that actually has an artifactId `persistence`**, not applicable to the single-module project in section 8. `-pl` selects Maven projects; `-am` adds upstream reactor dependencies. It is **not equivalent** to `-Dit.test=...`, which selects a test class for Failsafe.

If using `-Dit.test=GreetingFlowIT` across the entire reactor, modules lacking that class may fail due to `failIfNoSpecifiedTests`. Scope to the appropriate module instead of disabling guards organization-wide.

## 21. Quick debugging: why isn't the integration test running?

| Symptom | Common cause | How to check |
| --- | --- | --- |
| `mvn test` does not run `GreetingFlowIT`. | Has not reached Failsafe `integration-test` phase. | Use `mvn clean verify` when Failsafe executions exist. |
| `mvn verify` only has Surefire reports. | Failsafe is unbound/inactive or no matching ITs. | Check effective POM, Failsafe log, and test names. |
| `GreetingFlowIT` class is in `target/test-classes` but has no IT report. | Test compilation does not mean Failsafe runs it. | Check `*IT` naming, includes/excludes, skip flags. |
| `TestGreetingFlowIT` runs twice. | Name overlaps Surefire `Test*` and Failsafe `*IT`. | Rename or configure non-overlapping filters. |
| `mvn integration-test` returns exit code 0 despite IT failing. | Failsafe defers test failure until `verify`. | Use `mvn verify`. |
| `mvn integration-test` starts a server without stopping it. | `post-integration-test` was not invoked. | Use `verify`, plus CI cleanup. |
| `mvn verify` runs 0 ITs yet reports BUILD SUCCESS. | `failIfNoTests` defaults to false, plugin skipped, or no tests exist. | Identify modules needing the guard, enable `failIfNoTests`, and check reports. |
| `-Dit.test=NameIT` cannot find class. | Wrong name, wrong module, wrong test source root/config. | Check `target/test-classes` directory and Failsafe selected tests. |
| Unit test compiles but Surefire does not run it. | Non-default name, missing engine, or filtered out. | Check Surefire logs/default patterns, `junit-jupiter` dependency. |
| Failsafe test fails but final build does not fail. | Missing `failsafe:verify` goal or ignore flags enabled. | Bind both goals, inspect summary and effective POM. |
| IT runs only in IDE, not in Maven. | IDE runner does not apply Surefire/Failsafe lifecycle like Maven. | Verify Maven commands/reports on CI. |
| IT runs before service is ready. | Setup phase lacks readiness check or profile is inactive. | Bind start/health-check, check server logs. |
| IT passes locally, fails on CI due to port/temp path. | Different environment, shared resources, race condition. | Use isolated fixtures, random ports, timeouts, lifecycle cleanup. |
| Reports still contain IT even when only `mvn test` was called. | Stale reports not cleaned. | Run `mvn clean test` and re-check. |
| CI skips ITs unintentionally. | `skipITs`, `skipTests`, `maven.test.skip`, profile. | Check CLI, effective POM, and Failsafe output. |
| JUnit class has no valid `@Test` for framework. | Provider cannot find test descriptors. | Check JUnit engine dependency, annotations, and Surefire/Failsafe version. |

Follow this debugging sequence: **which phase the Maven command reaches → whether Failsafe is bound → whether test sources compiled → whether class names match → how many methods the engine ran → what reports/summary contain → whether the `verify` goal checked the results**.

## 22. CI checklist for unit and integration tests

- [ ] Maven/JDK/compiler/Surefire/Failsafe versions are pinned or explicitly managed.
- [ ] Unit classes follow `*Test`; integration classes follow `*IT`, avoiding overlapping names.
- [ ] Project test dependencies include the appropriate JUnit/TestNG engine.
- [ ] Failsafe has **both `integration-test` and `verify` goals**.
- [ ] Jobs run `mvn clean verify` when integration tests are required, not just `mvn test` or `mvn integration-test`.
- [ ] Test environment is prepared in `pre-integration-test` or an equivalent workflow step.
- [ ] Environment has health checks and cleanup in `post-integration-test`/CI.
- [ ] `failIfNoTests=true` is enabled for modules that require unit/IT tests.
- [ ] No skip flags are passed in the CI quality gate.
- [ ] Both `surefire-reports` and `failsafe-reports` from the same build run are checked.
- [ ] `failsafe-summary.xml` is generated and `verify` ran whenever Failsafe is active.
- [ ] A minimum rule exists for integration test count/coverage on critical modules.
- [ ] Unit tests run fast; integration tests avoid depending on production systems.
- [ ] Ports, filesystems, databases, and container names are isolated per CI job.
- [ ] Credentials are not exposed via POM, environment, or debug logs.
- [ ] When a test fails, assertion failures, infrastructure failures, and plugin resolution failures are distinguished.
- [ ] After a test failure, CI still attempts resource cleanup via a supplementary mechanism, not relying solely on Maven.
- [ ] For a reactor, integration tests are configured only on modules that genuinely need them or with transparent exception policies.

Condensed CI workflow example **to be used only when the repository has Maven Wrapper `mvnw`**:

~~~yaml
name: Verify Java tests
on:
  push:
  pull_request:

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
      - name: Run unit and integration tests
        run: ./mvnw -B -ntp clean verify
~~~

The sample project in section 8 **does not provide a Maven Wrapper**. If `mvnw`/wrapper files are not committed, use the Maven installed/managed by CI and pin its version per team policy. The workflow only illustrates a quality gate and does not start a server/database because the sample integration test uses the runner's filesystem.

## 23. Self-check questions

1. **Why does `mvn test` not run `GreetingFlowIT` in the sample POM?**  
   Because the `test` phase belongs to Surefire; the Failsafe IT goal is bound to the `integration-test` phase, after `package`.

2. **When `mvn verify` runs, which class does each plugin—Surefire and Failsafe—select?**  
   Surefire selects `GreetingFormatterTest` (2 methods); Failsafe selects `GreetingFlowIT` (1 method).

3. **Can both classes be placed in `src/test/java`?**  
   Yes. Default Maven test compilation generates a shared `target/test-classes`; the plugins filter classes using different naming/config rules.

4. **Why not bind only `failsafe:integration-test`?**  
   Because test failures are recorded by Failsafe to be processed after cleanup; the `failsafe:verify` goal is needed to inspect the summary and fail the build if ITs did not pass.

5. **Is `mvn integration-test` a complete way to evaluate an integration suite?**  
   No. It does not reach `post-integration-test` and `verify`, so cleanup and final result verification may not have run.

6. **Is `mvn verify` guaranteed to run `*IT` in a project that does not declare Failsafe?**  
   No. Failsafe must be bound in `build/plugins` or have an appropriate execution/lifecycle binding.

7. **What class names does Failsafe select by default?**  
   `IT*`, `*IT`, `*ITCase` per the three wildcard patterns in the documentation.

8. **What can the name `TestBillingIT` cause when both plugins run?**  
   It can be picked up by both Surefire (prefix `Test`) and Failsafe (suffix `IT`), causing duplicate execution.

9. **Is Failsafe's default `failIfNoTests` true or false?**  
   `false`. If a module must have ITs, configure the guard intentionally.

10. **Does `-Dit.test=GreetingFlowIT` mean the same thing as `-Dtest=GreetingFlowIT`?**  
    No. The first property targets Failsafe, the second targets Surefire.

11. **Does `@Tag("integration")` make Surefire automatically hand the test over to Failsafe?**  
    No. Plugin selection, includes/excludes, and provider tag filtering must be configured.

12. **When an integration test fails yet the environment still needs cleanup, how does Failsafe help?**  
    It defers failures caused by assertions/test results until `verify` so `post-integration-test` has a chance to run.

13. **Why is simply reading the `BUILD SUCCESS` status insufficient?**  
    Because the plugin might not be bound, 0 tests may not fail the build by default, or skip flags might be active. You need to inspect reports and actual counts.

14. **If module A has ITs but module B does not, should `failIfNoTests=true` be applied globally to every module?**  
    Not by default. Only apply the mandatory-IT policy to modules requiring tests or design explicit exceptions.

15. **Does Failsafe automatically create a PostgreSQL/Docker server for `*IT`?**  
    No. The test environment must be created by the framework, CI, or other plugin/lifecycle goals.

## 24. Official references

- [Apache Maven Failsafe Plugin — Introduction](https://maven.apache.org/surefire/maven-failsafe-plugin/index.html): differences from Surefire, the four lifecycle phases, and the fail-safe mechanism.
- [Apache Maven Failsafe Plugin — Usage](https://maven.apache.org/surefire/maven-failsafe-plugin/usage.html): configuring `integration-test`/`verify` executions and the `mvn verify` command.
- [Apache Maven Failsafe Plugin — Inclusions and Exclusions](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/inclusion-exclusion.html): `IT*`, `*IT`, `*ITCase` patterns.
- [Apache Maven Failsafe Plugin — failsafe:integration-test](https://maven.apache.org/surefire/maven-failsafe-plugin/integration-test-mojo.html): `it.test`, `failIfNoTests`, `failIfNoSpecifiedTests`, skip flags parameters.
- [Apache Maven Failsafe Plugin — failsafe:verify](https://maven.apache.org/surefire/maven-failsafe-plugin/verify-mojo.html): summary file, verification goal, and outcomes.
- [Apache Maven Surefire Plugin — Inclusions and Exclusions](https://maven.apache.org/surefire/maven-surefire-plugin/examples/inclusion-exclusion.html): `Test*`, `*Test`, `*Tests`, `*TestCase` patterns.
- [Apache Maven Surefire Plugin — surefire:test](https://maven.apache.org/surefire/maven-surefire-plugin/test-mojo.html): unit test execution goal and parameters.
- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): `test`, `pre-integration-test`, `integration-test`, `post-integration-test`, `verify` phases.
- [JUnit 5 User Guide](https://docs.junit.org/5.11.4/user-guide/): Jupiter `@Test`, `@TempDir`, and assertions.

**Final takeaway:** **Surefire runs unit tests in `test`; Failsafe runs integration tests in `integration-test` and decides the outcome in `verify`.** Bind both goals, name `*Test` and `*IT` without overlap, use `mvn clean verify` to run the full cycle, and inspect **both Surefire and Failsafe reports**. Failsafe defers assertion errors so cleanup gets a chance to run; it does not replace infrastructure setup/teardown, automatically create integration tests, or guarantee test coverage.
