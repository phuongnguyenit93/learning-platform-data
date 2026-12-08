# Binding Failsafe Goals to the Right Phases in a Maven POM

## 1. Objective: run integration tests at the right time, evaluate results at the right moment

In a Maven project, unit tests and integration tests (often abbreviated **IT**) serve different purposes:

- **Unit tests** typically verify a small unit of logic quickly with minimal external dependencies. The Maven Surefire Plugin runs these tests in the `test` phase of the standard default lifecycle.
- **Integration tests** verify collaboration among components: the packaged application, another process, a database, an HTTP service, a message broker, or an appropriate real/mocked system. The Maven Failsafe Plugin is designed to run and verify such tests in phases after `package`.

Key distinction: **Failsafe has two main goals** with different responsibilities and timing:

1. **`failsafe:integration-test`**: runs integration tests and records results. By design, assertion/test errors are recorded without immediately blocking the lifecycle at this goal, so post-test environment cleanup steps still get a chance to run.
2. **`failsafe:verify`**: reads/aggregates the results recorded by Failsafe, then **marks the build as failed** when integration tests fail under the configured policy.

Consequently, merely declaring the plugin or running only `failsafe:integration-test` is insufficient. This lesson shows exactly how to **bind both goals to the right two phases in `pom.xml`**, using Maven 3.9.x for illustration; it also builds a Java 17/JUnit 5 project with unit tests and a real integration test: the IT launches the JAR packaged in the `package` phase in a **child JVM**, checking the exit code and stdout.

```text
mvn clean verify
    |
    v
Maven lifecycle (jar packaging)
    |
    +--> compile + test-compile + test
    |         |
    |         +--> Surefire: CalculatorTest (2 unit tests)
    |
    +--> package
    |         |
    |         +--> Jar Plugin: creates executable JAR
    |
    +--> pre-integration-test  (prepares environment if goals are attached)
    |
    +--> integration-test
    |         |
    |         +--> Failsafe: integration-test
    |                |
    |                +--> CliIT runs JAR in a separate Java process
    |                +--> writes reports and summary
    |
    +--> post-integration-test (cleans environment if goals are attached)
    |
    +--> verify
              |
              +--> Failsafe: verify
                     |
                     +--> evaluates summary, PASS or FAIL build
```

In the example project, there is no server or Docker container to start, because the integration boundary is demonstrated using a **JAR and an external JVM process**. Thus `pre-integration-test` and `post-integration-test` still exist in the lifecycle, though no extra goals are bound to them yet.

## 2. How does a goal differ from a phase?

Several Maven concepts must be read precisely:

| Concept | Example | Meaning |
| --- | --- | --- |
| **Lifecycle** | default | Sequence of phases Maven executes |
| **Phase** | `integration-test`, `verify` | Milestone in the lifecycle |
| **Plugin** | `maven-failsafe-plugin` | Maven artifact providing tooling |
| **Goal** | `failsafe:integration-test` | An action defined by a plugin |
| **Execution** | `run-integration-tests` | Identifier for a goal/configuration binding in the POM |
| **Binding** | `goal=integration-test`, `phase=integration-test` | Tells Maven which goal to run when the lifecycle reaches which phase |

The name `integration-test` appears both as a Maven **phase** and as a Failsafe **goal**, yet they must not be treated as the same concept.

- `mvn integration-test` requests running the **default lifecycle up to the `integration-test` phase**.
- `mvn failsafe:integration-test` **invokes a plugin goal directly**; it does not mean earlier phases such as `package` will automatically execute in the same command.
- `mvn verify` runs all phases before `verify`, including `package` and the integration-test phases, **provided goals are properly bound**.
- `mvn failsafe:verify` directly invokes Failsafe's result-checking goal; it does not build the JAR or run missing ITs automatically.

**Workflow takeaway:** in Maven 3, with normally bound integration tests, the command to run in CI is **`mvn clean verify`** or `mvn verify`, not stopping at `mvn integration-test`.

## 3. Four important phases for integration testing

Maven 3 provides dedicated phases:

### 3.1. pre-integration-test

This is the place to prepare the environment the tests will interact with:

- Start a database container or a test server.
- Prepare data, endpoints, or test-specific certificates.
- Initialize a mock system or temporary resources.

This phase **does not start a server automatically**. You must bind a goal from an appropriate plugin (e.g., a container or test-service tool) if the project actually needs a preparation step.

### 3.2. integration-test

This is the place to run ITs using Failsafe:

```text
phase: integration-test
goal:  org.apache.maven.plugins:maven-failsafe-plugin:integration-test
```

Failsafe typically locates test classes per IT conventions, such as `*IT` or `IT*`, and runs them through an appropriate test provider/JUnit Platform.

**Failing test results** are written by Failsafe to reports/summary for `failsafe:verify`. However, do not claim that **all** errors are deferred: plugin configuration errors, missing artifacts, runner startup failures, or infrastructure issues can still fail the build early. The characteristic deferral mechanism applies to **test failures** handled by Failsafe.

### 3.3. post-integration-test

This is the place to **clean up resources** created by `pre-integration-test`:

- Stop servers/containers.
- Release ports, temporary files, test accounts, or test data.
- Collect logs/coverage after tests.

An advantage of Failsafe is that assertion failures in ITs do not immediately halt at `integration-test`, so cleanup goals in `post-integration-test` can still run before the build is marked FAIL at `verify`.

Just like the pre-phase, **there is no default cleanup goal** merely because Failsafe is declared. If your own plugin starts the environment, you must also configure the stop/cleanup step in the right phase.

### 3.4. verify

This is the overall result evaluation phase, where you bind:

```text
phase: verify
goal:  org.apache.maven.plugins:maven-failsafe-plugin:verify
```

The `failsafe:verify` goal reads Failsafe's summary data, by default located at:

```text
target/failsafe-reports/failsafe-summary.xml
```

If ITs failed and the policy does not ignore failures, this goal fails the build. Cleanup steps attached to `post-integration-test` get a chance to run **before** this final failure evaluation.

### 3.5. Why not stop at integration-test?

In **Maven 3.9.x** used in the lab, if you directly invoke the `integration-test` phase, **subsequent** phases such as `post-integration-test` and `verify` are not automatically executed:

```bash
mvn integration-test
```

That can leave test environments running and leave the summary unevaluated to fail the build. **Do not use this command as proof that all ITs passed.**

Version note: Maven 4 changes how certain before/after phases are handled; specific behavior should not be extrapolated from Maven 3 to Maven 4. The content and example commands here are verified for **Maven 3.9.x**. In either case, for standard Failsafe workflows, `mvn verify` remains the clear completion milestone.

## 4. Minimal configuration: binding via goal default phases

Maven Failsafe Plugin has two primary goals:

- `integration-test`: default phase is `integration-test`.
- `verify`: default phase is `verify`.

Because both goals already have default phases, the common configuration in official documentation is:

```xml
<build>
    <plugins>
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
    </plugins>
</build>
```

This is a **snippet under `<project>`**, not a complete POM. When Maven builds the execution plan, it uses each goal's default phase. The two goals **do not necessarily run in the same phase** just because they are listed inside one `<execution>`.

With the configuration above, `mvn verify` invokes Failsafe at the appropriate milestones, provided the project has the necessary test dependencies and build configuration.

**When to use this approach?** When you want concise configuration without spelling out each execution in detail, and are comfortable relying on the default phases published in the plugin descriptor.

**When to write explicit phases?** When the goal is to learn about binding, assign separate IDs to each execution, or apply different configurations per goal. The example project will use the explicit approach in the next section.

## 5. Explicit configuration: two executions and two phases

This configuration is easy to read in code reviews because phase and goal sit side by side:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.2</version>

    <executions>
        <execution>
            <id>run-integration-tests</id>
            <phase>integration-test</phase>
            <goals>
                <goal>integration-test</goal>
            </goals>
        </execution>

        <execution>
            <id>check-integration-results</id>
            <phase>verify</phase>
            <goals>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

**This is only a `<plugin>` element** and must be placed inside `<build><plugins>` of a real project POM.

Explanation:

- `<id>run-integration-tests</id>` identifies the test execution in logs and the model.
- `<phase>integration-test</phase>` binds `failsafe:integration-test` to the IT execution phase.
- `<id>check-integration-results</id>` identifies the evaluation execution.
- `<phase>verify</phase>` binds `failsafe:verify` to the result evaluation phase.
- `<goals><goal>...</goal></goals>` specifies **goal names within the current plugin**, without repeating the `failsafe:` prefix inside `<goal>`.

**Avoid this mistake:** if you place both goals inside **one execution with an explicit `<phase>integration-test</phase>`**, you can cause `verify` to run **too early** in the `integration-test` phase. Similarly, placing `verify` in `package` can make it check reports not yet created. Pick one of the two valid patterns: **one execution without `<phase>`** so Maven uses each goal's default phase, or **two executions with separate phases** as shown above.

## 6. Plugin-wide vs. execution-specific configuration

Maven allows placing configuration:

- **At the plugin level**: `<configuration>` directly under `<plugin>`; corresponding parameters apply to applicable goals of the plugin.
- **At the execution level**: `<configuration>` inside an `<execution>`; when needed, it can differ from the shared configuration for that specific execution.

Example plugin-wide configuration for Failsafe:

```xml
<configuration>
    <failIfNoTests>true</failIfNoTests>
    <systemPropertyVariables>
        <demo.jar>${project.build.directory}/${project.build.finalName}.jar</demo.jar>
    </systemPropertyVariables>
</configuration>
```

This block belongs inside the Failsafe `<plugin>`, **not the Compiler or Surefire Plugin configuration**.

- `failIfNoTests=true`: blocks the case where no integration tests are selected when this project **must have ITs**.
- `systemPropertyVariables`: passes system properties to the IT process (when the plugin/provider executes tests), so the test knows the path to the built JAR.
- Property `demo.jar` is a name **invented by the sample lesson**; read in Java via `System.getProperty("demo.jar")`.
- `${project.build.directory}` and `${project.build.finalName}` are Maven expressions in the POM, interpolated by Maven into the build path and artifact name.

Parameters for a specific goal must be supported by the plugin; **do not invent arbitrary XML settings and assume every goal will understand them**. Verify against the goal documentation and:

```bash
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-failsafe-plugin -Dgoal=integration-test -Ddetail
mvn help:describe -Dplugin=org.apache.maven.plugins:maven-failsafe-plugin -Dgoal=verify -Ddetail
```

Note that `failsafe:verify` reads the summary and does not execute test code directly; you do not need to pass properties to `verify` for it to locate `CliIT`.

## 7. Why doesn't Failsafe run automatically just by being in the POM?

A POM might declare:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.2</version>
</plugin>
```

**Merely listing the plugin is not enough to add both goals to the lifecycle** of a `jar` project. You need proper `<executions>` or direct goal invocation. In real projects, lifecycle bindings are clean because CI only needs to invoke `mvn verify`.

Likewise, `<pluginManagement>` in a parent POM can **manage versions and configuration** for modules to use when activating the plugin, yet by itself it is **not a command forcing an additional goal to execute**.

When inspecting a Maven project with a parent POM, profiles, or `pluginManagement`, check the **effective POM** to see the final executions instead of looking only at a fragment in a child module:

```bash
mvn help:effective-pom
mvn help:active-profiles
```

If a module does not actually activate the plugin/executions properly, `mvn verify` can succeed without running any ITs.

## 8. Complete Java 17 example: package JAR then run integration test

This project can run **without Docker, a server, or a database**. The integration test launches the **packaged JAR** in a new Java process and observes the result outside the JVM running JUnit. This clearly shows why `package` must precede `integration-test`.

### 8.1. Prerequisites and directory structure

Required:

- Maven **3.9.x** (or a Maven 3 version compatible with the plugins used).
- JDK **17 or newer** and `mvn` on PATH.
- Repository access to download plugins and JUnit on the first run if not cached.

Structure:

```text
failsafe-phase-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/dev/lesson/
    │       ├── Calculator.java
    │       └── App.java
    └── test/
        └── java/dev/lesson/
            ├── CalculatorTest.java
            └── CliIT.java
```

Class names are chosen deliberately:

- `CalculatorTest.java` matches **Surefire** conventions, so it runs as a unit test in the `test` phase.
- `CliIT.java` matches **Failsafe** conventions, so it runs as an integration test in the `integration-test` phase.
- Both classes reside in `src/test/java` and use the JUnit Jupiter API. The main difference is **which plugin selects the test class and when the test executes**.

### 8.2. Complete, standalone pom.xml

Create `failsafe-phase-demo/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.lesson</groupId>
    <artifactId>failsafe-phase-demo</artifactId>
    <version>1.0.0-SNAPSHOT</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencyManagement>
        <dependencies>
            <dependency>
                <groupId>org.junit</groupId>
                <artifactId>junit-bom</artifactId>
                <version>5.11.4</version>
                <type>pom</type>
                <scope>import</scope>
            </dependency>
        </dependencies>
    </dependencyManagement>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>org.junit.platform</groupId>
            <artifactId>junit-platform-launcher</artifactId>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.4.1</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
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
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>dev.lesson.App</mainClass>
                        </manifest>
                    </archive>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.5.2</version>

                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                    <systemPropertyVariables>
                        <demo.jar>${project.build.directory}/${project.build.finalName}.jar</demo.jar>
                    </systemPropertyVariables>
                </configuration>

                <executions>
                    <execution>
                        <id>run-integration-tests</id>
                        <phase>integration-test</phase>
                        <goals>
                            <goal>integration-test</goal>
                        </goals>
                    </execution>
                    <execution>
                        <id>check-integration-results</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>verify</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

How to read the POM:

1. Maven Compiler Plugin uses Java release 17 per the property.
2. JUnit BOM 5.11.4 manages compatible versions of JUnit Jupiter 5.11.4 and Platform 1.11.4.
3. JUnit dependencies are in `test` scope and do not become runtime dependencies of the CLI program.
4. Surefire Plugin **3.5.2** is used in the `test` phase per the `jar` packaging lifecycle mapping.
5. Jar Plugin creates a JAR with `Main-Class: dev.lesson.App` in the manifest, enabling `java -jar`.
6. Failsafe Plugin **3.5.2** has two explicit executions: `integration-test` and `verify`.
7. `demo.jar` is passed via `systemPropertyVariables`, so the IT opens the exact JAR just built.
8. `failIfNoTests=true` is a guard for a demo project that **must always have** unit tests and integration tests. A multi-module project with modules lacking ITs may need a different appropriate policy.

The POM has no custom goals in `pre-integration-test` or `post-integration-test` because the example needs no external resources. That **does not invalidate the Failsafe binding**.

### 8.3. Java application: Calculator

Create `src/main/java/dev/lesson/Calculator.java`:

```java
package dev.lesson;

public final class Calculator {
    private Calculator() {
    }

    public static int sum(int left, int right) {
        return Math.addExact(left, right);
    }
}
```

Uses `Math.addExact` instead of plain `int` addition to reject overflow. Has no external runtime dependencies.

### 8.4. Entry point App

Create `src/main/java/dev/lesson/App.java`:

```java
package dev.lesson;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        if (args.length != 2) {
            System.err.println("need two integers");
            System.exit(2);
            return;
        }

        int left = Integer.parseInt(args[0]);
        int right = Integer.parseInt(args[1]);
        System.out.println("sum=" + Calculator.sum(left, right));
    }
}
```

With arguments `9` and `5`, `App` prints a stable ASCII line:

```text
sum=14
```

ASCII is used for stdout in this example so comparing output from the **child JVM process** does not depend on terminal encoding, while explanations remain in English.

### 8.5. Two unit tests run via Surefire

Create `src/test/java/dev/lesson/CalculatorTest.java`:

```java
package dev.lesson;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class CalculatorTest {
    @Test
    void addsTwoNumbers() {
        assertEquals(14, Calculator.sum(9, 5));
    }

    @Test
    void detectsOverflow() {
        assertThrows(ArithmeticException.class,
                () -> Calculator.sum(Integer.MAX_VALUE, 1));
    }
}
```

Surefire scans classes with the `Test` suffix, uses JUnit Jupiter Engine, and runs **2 unit test methods** in the `test` phase, before the project JAR is packaged. Unit tests do not need the target JAR file.

### 8.6. Integration test launching the JAR in a child JVM

Create `src/test/java/dev/lesson/CliIT.java`:

```java
package dev.lesson;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.fail;

class CliIT {
    @Test
    void runsPackagedApplication() throws Exception {
        String configured = System.getProperty("demo.jar");
        assertNotNull(configured, "Failsafe must supply demo.jar");

        Path jar = Path.of(configured).toAbsolutePath();
        assertTrue(Files.isRegularFile(jar),
                () -> "Packaged JAR not found: " + jar);

        boolean windows = System.getProperty("os.name")
                .toLowerCase(Locale.ROOT)
                .startsWith("windows");
        String binary = windows ? "java.exe" : "java";
        Path java = Path.of(System.getProperty("java.home"),
                "bin", binary);

        Process child = new ProcessBuilder(
                java.toString(),
                "-jar", jar.toString(), "9", "5")
                .redirectErrorStream(true)
                .start();

        if (!child.waitFor(15, TimeUnit.SECONDS)) {
            child.destroyForcibly();
            fail("Child Java process did not finish in 15 seconds");
        }

        String output = new String(
                child.getInputStream().readAllBytes(),
                StandardCharsets.UTF_8).strip();

        assertEquals(0, child.exitValue());
        assertEquals("sum=14", output);
    }
}
```

Because this is an **integration test that requires the packaged JAR**, if run out of order before the file exists, `Files.isRegularFile(jar)` will fail.

Technical details making the example reliable:

- `System.getProperty("demo.jar")` reads the path passed by Maven Failsafe into the test JVM; no personal machine paths are hard-coded.
- `Path.of(...).toAbsolutePath()` points to the current project's JAR.
- Determining `java.exe` vs. `java` checks the `windows` prefix of `os.name`, **not merely `contains("win")`**, because other OS names can contain a similar substring.
- The child JVM is picked from `java.home/bin` of the test runtime, avoiding accidentally picking an unrelated `java` from `PATH`.
- `ProcessBuilder` runs the actual output artifact, so the IT tests the **boundary: build artifact → new JVM → stdout/exit code**, rather than merely calling `Calculator.sum` again.
- `redirectErrorStream(true)` merges stderr into the same stream so output can be read together; the example prints only a single short line, so waiting for the process and then reading output will not fill the pipe. For programs with large output, handle streams asynchronously to avoid deadlock.
- A 15-second timeout and `destroyForcibly()` prevent the integration test from hanging indefinitely if the child does not exit.
- The output uses ASCII `sum=14`, so UTF-8 decoding is deterministic for this lesson's data; real programs handling Unicode must define encoding on both sides.

**Why name it `CliIT`?** Failsafe scans names like `*IT` by default, whereas Surefire does not scan this class under standard unit-test patterns. That is how the same `src/test/java` directory is split by **phase/plugin** without needing a separate test source module.

### 8.7. Build command and stdout

Run from the `failsafe-phase-demo` directory containing `pom.xml`:

```bash
mvn -version
mvn clean verify
```

Given the prerequisites and no other errors, the expected logical sequence is:

- **Surefire**: `CalculatorTest` runs **2 tests**, zero failures/errors.
- **Jar Plugin**: creates `target/failsafe-phase-demo-1.0.0-SNAPSHOT.jar`.
- **Failsafe integration-test**: `CliIT` runs **1 integration test**, launches the JAR in a Java process, and checks output.
- **Failsafe verify**: reads the IT summary and completes evaluation.
- Maven ends with **`BUILD SUCCESS`**.

Key figures in the output look similar to:

```text
CalculatorTest: Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
CliIT: Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
BUILD SUCCESS
```

This is an **illustration of the figures to verify**, not a verbatim copy of Maven logs. Plugins may include timestamps, durations, prefixes, paths, and differing formatting.

Running the artifact directly outside Maven:

```bash
java -jar target/failsafe-phase-demo-1.0.0-SNAPSHOT.jar 9 5
```

Exact stdout is:

```text
sum=14
```

JUnit is not needed at application runtime because production classes use only the Java Standard Library; JUnit serves test classes in `test` scope.

### 8.8. Output paths to inspect

After a successful `mvn clean verify`:

```text
target/classes/dev/lesson/Calculator.class
target/classes/dev/lesson/App.class
target/test-classes/dev/lesson/CalculatorTest.class
target/test-classes/dev/lesson/CliIT.class
target/failsafe-phase-demo-1.0.0-SNAPSHOT.jar

target/surefire-reports/
target/failsafe-reports/
target/failsafe-reports/failsafe-summary.xml
```

The `surefire-reports` directory contains unit test details. The `failsafe-reports` directory contains integration test details and the summary needed by `failsafe:verify`. Individual TXT/XML report filenames may vary with configuration, but these locations are the standard defaults.

## 9. Comparing three easily confused commands

Using the **same POM and sources**:

| Command | Main milestones reached in Maven 3.9.x | Valid conclusion |
| --- | --- | --- |
| `mvn clean test` | Compiles main/test, Surefire runs unit tests | Unit tests verified; JAR/IT **not** built or run yet |
| `mvn clean package` | Same as above, then creates JAR | Artifact built; Failsafe IT **not** run yet |
| `mvn clean integration-test` | Builds through `package`, then Failsafe `integration-test` | ITs may have run, but **did not reach `post-integration-test`/`verify`** in Maven 3 |
| `mvn clean verify` | Runs through `package`, IT, post-IT, and `verify` | **Completes integration workflow** per bound goals |
| `mvn failsafe:integration-test` | Invokes goal directly | Does not ensure JAR or environment was prepared |
| `mvn failsafe:verify` | Only reads/evaluates existing IT results | Does not run integration tests itself |
| `mvn -Dit.test=CliIT verify` | Runs lifecycle to `verify` with Failsafe-selected IT subset | Useful for debugging, not a replacement for the full suite |

**Be careful when running `mvn clean test` with `failIfNoTests=true`:** the demo has `CalculatorTest`, so it passes. However, a dedicated IT module without unit tests may need a different Surefire policy if it only contains `*IT` classes.

### 9.1. Trying a single integration test

Failsafe supports an IT selection property:

```bash
mvn -Dit.test=CliIT verify
```

In Windows PowerShell, quote the argument:

```powershell
mvn '-Dit.test=CliIT' verify
```

If you want to ensure the artifact is always freshly built, combine `mvn clean verify` with the selector:

```bash
mvn -Dit.test=CliIT clean verify
```

Note that `-Dit.test` serves Failsafe selection; Surefire can still run normal unit tests in the `test` phase unless configured otherwise.

Do not run `mvn failsafe:integration-test -Dit.test=CliIT` on a checkout without a packaged JAR and conclude Failsafe is misconfigured when the test cannot find the artifact. **Direct goal invocation skips necessary prior phases.**

## 10. Experiment: intentionally making the integration test fail

After the initial demo passes, try changing **one assertion** in `CliIT.java`:

From:

```java
assertEquals("sum=14", output);
```

To (intentionally wrong):

```java
assertEquals("sum=15", output);
```

Run again:

```bash
mvn clean verify
```

This is a **failure-inducing experiment**, not a change to keep in the main codebase.

Expected sequence on Maven 3.9.x and Failsafe 3.5.2:

1. `CalculatorTest` unit tests still pass.
2. JAR packages successfully.
3. `failsafe:integration-test` runs `CliIT`; the assertion fails and the result is recorded in Failsafe reports.
4. Maven continues through `post-integration-test`, where a real project can bind a plugin to stop containers/reclaim resources.
5. `failsafe:verify` reads the report and **fails the build**.

If invoking only up to the `integration-test` phase in Maven 3, the test failure may be recorded yet **not yet converted into a build failure by Failsafe `verify`**. That is why both goals must be present and the run must end at `verify`.

After the experiment, **restore `assertEquals("sum=14", output)`** and run:

```bash
mvn clean verify
```

Check that reports return to 0 failures before marking the lesson PASS.

### 10.1. What is not promised when tests fail?

Do not assume Failsafe guarantees all cleanup will occur if the JVM is killed abruptly, the machine loses power, or a plugin throws a configuration error before Maven reaches the post-phase. Failsafe defers **test failures it can record** so `post-integration-test` gets a chance to run; it does not replace OS/platform cleanup guarantees.

In CI with external environments, combine explicit teardown, timeouts, idempotent cleanup, and runner/orchestrator-level cleanup if needed.

## 11. How to bind environment setup and cleanup plugins

For integration tests using a real service, the right model is:

```text
pre-integration-test
    └── plugin-goal START test environment

integration-test
    └── failsafe:integration-test

post-integration-test
    └── plugin-goal STOP/TEARDOWN environment

verify
    └── failsafe:verify
```

Conceptual syntax for a setup/cleanup plugin using **hypothetical goal names** to illustrate placement — **do NOT copy verbatim into a POM**:

```xml
<executions>
    <execution>
        <id>start-test-env</id>
        <phase>pre-integration-test</phase>
        <goals>
            <goal>start</goal>
        </goals>
    </execution>
    <execution>
        <id>stop-test-env</id>
        <phase>post-integration-test</phase>
        <goals>
            <goal>stop</goal>
        </goals>
    </execution>
</executions>
```

**Important:** `start` and `stop` above are **hypothetical goal names** of a plugin that supports them, not goals of the Maven Failsafe Plugin. Failsafe only has goals specialized to **run and verify ITs**. To use Jetty, Cargo, Docker, or a real container plugin, check that tool's goal/version documentation before binding; some tools use different goal names and cleanup mechanisms.

### 11.1. Avoid starting the server in blocking mode

If a plugin in `pre-integration-test` launches a server in the foreground and never returns control to Maven, the lifecycle will not reach `integration-test`. For plugins that support it, use a **non-blocking** server start goal or mode, then let another goal stop it in the post-phase.

Do not assume simply adding `<phase>pre-integration-test</phase>` to any `start` goal is enough; read the plugin's behavior and verify the build continues.

### 11.2. Teardown and test data

An integration test using a real database can mutate data. Best practices:

- Use a dedicated database/schema/account for testing; do not point at production.
- Place cleanup in the post-phase, plus fallback cleanup outside Maven if needed.
- Do not store credentials directly in POMs or logs.
- Use timeouts and verify the environment actually stopped.
- Do not run a real `deploy` step just to test Failsafe without authorization.

These are test environment requirements, **not Failsafe defaults**.

## 12. Surefire and Failsafe differ in timing and test selection

| Aspect | Surefire | Failsafe |
| --- | --- | --- |
| Plugin | `maven-surefire-plugin` | `maven-failsafe-plugin` |
| Standard default timing | `test` | `integration-test` then `verify` |
| Purpose | Unit tests | Integration tests |
| Representative default patterns | `Test*`, `*Test`, `*Tests`, `*TestCase` | `IT*`, `*IT`, `*ITCase` |
| Reports | `target/surefire-reports` | `target/failsafe-reports` |
| Failure reporting mechanism | Usually fails immediately in the `test` phase | Separates test execution and result verification |
| Frameworks | JUnit 4/5, TestNG... via provider | Can use the same compatible frameworks |
| Need extra execution binding for `jar` project? | `surefire:test` is usually lifecycle-mapped | **Yes**, declare Failsafe goals in the POM |

**The test class name determines a lot.** If an integration test class is named `CliTest`, Surefire can scan and run it in the `test` phase, **before the JAR is built**, causing a missing-artifact error. Using `CliIT` routes it properly to Failsafe.

Conversely, naming a unit test `CalculatorIT` makes Surefire skip it under default patterns; Failsafe will pick it up in the later phase instead.

Both plugins typically share `src/test/java` and the same JUnit Jupiter dependencies, yet have **different naming scan conventions and phases**. Do not assume each plugin requires a separate source folder.

## 13. Why do JUnit Platform and TestEngine still matter for Failsafe?

Failsafe is not the JUnit Jupiter engine. It needs a compatible provider and matching JUnit dependencies on the test classpath.

In the sample POM:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
```

The JUnit Jupiter aggregator includes API, Params, and Jupiter Engine per versions managed by the BOM. `junit-platform-launcher` is an API for tooling/launchers and does not replace TestEngine; the POM includes it in `test` scope to keep the Platform version consistent.

For Failsafe 3.5.2, the JUnit Platform provider version can be selected by the plugin based on test dependencies. Do not declare `surefire-junit-platform` as an application **project dependency**; it is a provider component of the plugin infrastructure.

**When encountering `No TestEngine available` or `NoSuchMethodError`**, inspect the JUnit Jupiter/Platform dependency graph, BOM, parent, exclusions, and provider/launcher. Do not fix it by copying JARs from another machine's local repository into `target/classes`.

## 14. failIfNoTests and skipITs policies

In the demo POM, each plugin has:

```xml
<failIfNoTests>true</failIfNoTests>
```

This policy fits a project that **must have tests**; it helps detect when Surefire/Failsafe finds no matching classes or filters them out via configuration. However:

- For a `pom` aggregator module without test sources, you should not treat zero tests as an error if the plugin runs unnecessarily.
- A plugin that runs 1 test while accidentally missing 20 others can still PASS; check test counts.
- If tests are intentionally skipped, `BUILD SUCCESS` does not mean every test ran.

Failsafe provides the **`skipITs`** property to skip integration tests when needed:

```bash
mvn -DskipITs=true clean verify
```

Do not use this command to prove integration tests pass; use it only when the genuine intent is to **skip ITs**, such as an artifact-packaging pipeline branch.

Distinguish from Surefire's `-DskipTests`: how the two plugins handle properties/parameters varies by version. For Failsafe, use **`-DskipITs`** to explicitly express skipping ITs. Meanwhile `-Dmaven.test.skip=true` can skip both compilation and test execution in supporting plugins, making it unsuitable for a full QA pipeline.

If you want to skip ITs when no test environment is available, it is better to use an intentional Maven profile or clearly split pipelines, then verify which profile/flags were active in CI.

## 15. Failsafe reports and where verify reads results

After Failsafe runs, typical directory contents:

```text
target/failsafe-reports/
├── TEST-dev.lesson.CliIT.xml
├── dev.lesson.CliIT.txt
└── failsafe-summary.xml
```

Report filenames can vary with configuration, but the key default summary is `failsafe-summary.xml`. The `failsafe:verify` goal inspects this file and determines the build outcome.

To inspect results after `mvn clean verify`:

- Review total tests/failures/errors/skipped for Surefire and Failsafe in the log.
- Open `target/failsafe-reports` to find stack traces when ITs fail.
- Inspect the summary XML and test case reports when diagnosing errors.
- If tests run across multiple executions or modules, inspect the corresponding paths rather than assuming a single file.

**Do not treat the mere existence of an XML file as a PASS condition.** A report can exist when tests ran and failed. Verify the results and the status of `failsafe:verify`.

### 15.1. Do not override summaryFile arbitrarily

Failsafe lets you configure the `summaryFile` path, yet the `integration-test` and `verify` goals **must look at the exact same result data**. If one execution writes the summary to path A while `verify` reads path B, you can hit mismatched reports or `verify` failing to evaluate the intended test run.

The sample lesson **does not override `summaryFile`**, so both goals use the unified default. Change it only with clear intent, such as separating multiple IT runs with explicit configuration.

## 16. How to inspect which phases Maven actually binds goals to

During code review, do not stop at seeing a `maven-failsafe-plugin` block in the POM. Confirm the executions enter the effective build:

```bash
mvn -version
mvn help:effective-pom
mvn help:active-profiles
mvn clean verify
```

In Maven 3.9.x logs, you will see lines similar to:

```text
... maven-surefire-plugin:3.5.2:test (default-test) ...
... maven-jar-plugin:3.4.2:jar (default-jar) ...
... maven-failsafe-plugin:3.5.2:integration-test (run-integration-tests) ...
... maven-failsafe-plugin:3.5.2:verify (check-integration-results) ...
```

This is an **illustration of goal order and execution IDs**, not a full log for verbatim matching: Maven may print different prefixes, project names, and versions.

With configuration inherited from a parent/profile:

- A parent can declare executions; a child can merge/override by ID.
- `pluginManagement` manages a plugin without creating a new execution in the child by default.
- Active profiles can enable/disable plugins or adjust configurations.
- Modules in a multi-module reactor can have different Surefire/Failsafe configurations.

Advanced debugging command:

```bash
mvn -X clean verify
```

It reveals the detailed execution plan and goal parameters. Review the log before sharing because `-X` can expose environment paths, repository URLs, and internal configuration.

## 17. Common configuration errors

| Symptom | Primary cause to check | Resolution |
| --- | --- | --- |
| `mvn verify` does not run ITs | Failsafe goals not bound to lifecycle | Add executions as shown in section 5 |
| Only `failsafe:integration-test` runs | Missing `failsafe:verify` | Bind `verify` to the `verify` phase |
| IT fails yet CLI returns success when stopping at `integration-test` | `verify` phase did not run in Maven 3 | Use `mvn verify` |
| Test server does not stop | No stop goal in post-phase or build stopped too early | Bind teardown to `post-integration-test`, add fallback cleanup |
| Maven invokes `failsafe:verify` in `integration-test` | Both goals assigned the same explicit phase | Split executions or omit shared phase to use default phases |
| `CliIT` reports missing JAR | IT invoked too early or `package` did not run | Use `mvn clean verify`; check Jar Plugin and path |
| `CliIT` is not discovered | Class name/filters differ from Failsafe conventions | Use `*IT`/`IT*` or configure `includes` |
| Surefire runs integration test too early | IT name matches Surefire patterns | Rename to `CliIT` or configure excludes/includes |
| Unit tests do not run | Surefire skipped, wrong class name, or plugin version | Check `test` phase and reports |
| Failsafe lacks JUnit engine | JUnit dependency/provider/Platform mismatch | Use Jupiter Engine/aggregator, check BOM and dependency tree |
| Plugin only in `pluginManagement` | Plugin/executions not activated | Declare in `build/plugins`/child as needed |
| IT reports show failure yet `verify` unexpectedly passes | `verify` reads wrong summary or `testFailureIgnore` | Check `summaryFile`, plugin configuration, and flags |
| `mvn package` passes yet CI never checked integration | `package` stops before IT phases | Run `verify` when gating |
| `-DskipITs=true` yet team thinks tests ran | ITs were skipped | Do not skip in main QA jobs |
| Build differs between laptop and CI | Different JDK, settings, profiles, service environments | Compare `mvn -version`, effective POM, and endpoints |
| JAR runs manually yet `CliIT` times out | Child process/env/timeout or startup issue | Read error/logs, check Java path and timeout |

**Do not "fix" errors by disabling Failsafe or setting `testFailureIgnore=true` just to get `BUILD SUCCESS`.** That hides QA results; find the actual phase/goal, reports, and underlying integration failure.

## 18. Multi-module and profiles: bind ITs only where needed

In a multi-module reactor:

```text
workspace/
├── pom.xml             (packaging=pom)
├── core/
│   └── pom.xml         (library)
├── cli/
│   └── pom.xml         (app producing JAR)
└── e2e-tests/
    └── pom.xml         (contains integration tests)
```

Not every module needs to run Failsafe:

- A `pom` aggregator module without test sources should likely not use `failIfNoTests=true`.
- A `core` module with unit tests and no IT environment may only need Surefire.
- An `e2e-tests` module can house ITs or run Failsafe against the app module per design.
- If tests need another module's artifact, ensure dependencies/reactor build order make the actual artifact available when ITs run.

A parent POM can keep the plugin version in `pluginManagement`, while modules that actually have ITs declare goals/executions in `build/plugins` or use an explicit profile.

**Do not copy `failIfNoTests=true` onto every module** and treat all failures as bugs. Set the policy per module that genuinely requires ITs.

### 18.1. Using -pl and -am intentionally

Example **only when the reactor actually contains module `cli`**:

```bash
mvn -pl cli -am clean verify
```

`-pl` selects the module, `-am` also builds modules that the selected module depends on. Check which module holds the ITs and whether the reactor includes it. Building only `cli` will not by default run ITs located in a standalone `e2e-tests` module.

## 19. What should CI/CD verify?

A standard pipeline for a project with ITs:

```bash
mvn -B -ntp clean verify
```

Here `-B` enables batch mode and `-ntp` suppresses download progress logs without altering test scope.

Checklist:

1. JDK and Maven versions are explicit; the environment can run the pinned plugins.
2. Source/test JUnit dependencies are compatible; runtime has the appropriate TestEngine.
3. Both Surefire and Failsafe have pinned versions in POM/parent.
4. Failsafe `integration-test` is bound to the `integration-test` phase.
5. Failsafe `verify` is bound to the `verify` phase.
6. Setup/teardown plugins (if any) are in the corresponding pre/post phases.
7. POM does not silently skip ITs or ignore test failures.
8. Test classes follow appropriate naming conventions; ITs do not accidentally run in `test`.
9. Logs/summary reflect the expected numbers of unit tests and integration tests.
10. If external services exist, use test credentials, isolated endpoints, and proper timeouts.
11. CI marks FAIL when ITs genuinely fail; do not rely solely on `package` succeeding.
12. Builds after version upgrades re-verify reports and the runtime contract.

For slow integration tests, an organization can run a fast job up to `test` or `package` and a primary quality job up to `verify`. However, only the second job may claim to have **executed and evaluated integration tests**, provided Failsafe bindings and filters are right.

## 20. Self-check exercises

1. Explain the difference between the `integration-test` phase and the `failsafe:integration-test` goal.
2. Write a single execution configuration omitting `<phase>` yet containing both goals; explain each goal's default phase.
3. Write two explicit executions: which phase does `integration-test` bind to, and which phase does `verify` bind to?
4. If both goals are put into a single execution with `<phase>integration-test</phase>`, what can go wrong?
5. Create the Java 17 project from section 8 and run `mvn clean verify`; verify 2 unit tests and 1 integration test.
6. Run `java -jar target/failsafe-phase-demo-1.0.0-SNAPSHOT.jar 9 5` and check stdout `sum=14`.
7. Why must the `CliIT` integration test run **after** the `package` phase?
8. Run `mvn clean package`; explain why the JAR exists yet ITs have not executed.
9. Try changing the expected output in `CliIT` to `sum=15`, then run `mvn clean verify`. In which phase is the build marked FAIL by Failsafe?
10. Why should you not call only `mvn integration-test` on Maven 3 when a container starts/stops in pre/post phases?
11. Distinguish Surefire test naming conventions from Failsafe naming conventions; why is `CliTest` unsuitable for the demo's goal?
12. Explain the role of `target/failsafe-reports/failsafe-summary.xml` and why the `verify` goal must read the exact summary from the preceding goal.
13. In a multi-module project, Failsafe is in parent `pluginManagement` yet no module activates it—what would you inspect?
14. State the differences among `-DskipITs=true`, `-DskipTests`, and `-Dmaven.test.skip=true` when working with test plugins.
15. When an IT fails due to an external service timeout, why does Failsafe not guarantee cleanup if the CI machine shuts down abruptly?
16. If CI only runs `mvn clean test` and reports `BUILD SUCCESS`, can you conclude ITs passed?
17. State the conditions for an environment plugin running in `pre-integration-test` not to block the lifecycle.
18. To run a single IT under Surefire/Failsafe, what is Failsafe's test-name selector property?
19. Why can `CliIT` live in `src/test/java` alongside `CalculatorTest` yet execute in a different phase?
20. When a Failsafe report shows an assertion failed yet Maven continues to the post-phase, what problem is that design solving?

## 21. Summary

**For Maven integration tests to produce reliable results, both Failsafe goals must be bound:**

- **`failsafe:integration-test` → `integration-test` phase** to execute ITs.
- **`failsafe:verify` → `verify` phase** to finalize PASS/FAIL after cleanup.

The concise approach is declaring both goals in one execution without `<phase>`, relying on each goal's default phase; the clearer approach while learning is **two executions with explicit phases**. With Maven 3.9.x, invoke **`mvn clean verify`** instead of stopping at `integration-test`.

In the Java 17 exercise, Surefire runs two unit tests before `package`; Jar Plugin creates an executable JAR; Failsafe runs one `CliIT` launching the JAR in a separate JVM; finally `failsafe:verify` reads the summary and decides the build status. This separation is why Failsafe fits integration tests with environments that require startup and cleanup.

## 22. Official documentation and references

- [Maven Failsafe Plugin — Introduction](https://maven.apache.org/surefire/maven-failsafe-plugin/)
- [Maven Failsafe Plugin — Usage](https://maven.apache.org/surefire/maven-failsafe-plugin/usage.html)
- [Maven Failsafe Plugin — failsafe:integration-test](https://maven.apache.org/surefire/maven-failsafe-plugin/integration-test-mojo.html)
- [Maven Failsafe Plugin — failsafe:verify](https://maven.apache.org/surefire/maven-failsafe-plugin/verify-mojo.html)
- [Maven Failsafe Plugin — Inclusion and Exclusion](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/inclusion-exclusion.html)
- [Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven — Configuring Plug-ins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html)
- [JUnit User Guide — Maven Build Support](https://docs.junit.org/5.11.4/user-guide/#running-tests-build-maven)
