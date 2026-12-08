# Attaching Unit Tests, Integration Tests, and Quality Gates to `mvn verify`

## 1. Goal: A Build Command Must Carry Clear Verification Meaning

In a Maven project, the line `BUILD SUCCESS` is only trustworthy if you know **what actually ran**. A project may compile while unit tests are skipped due to naming; integration tests may sit in `src/test/java` with no Failsafe execution; a stale JaCoCo report may linger in `target` from an earlier build; Checkstyle may only be configured in `<reporting>` and never fail the build.

The exercise **"Attaching Unit Tests, Integration Tests, and Quality Gates to `verify`"** aims at a pipeline where the command:

~~~bash
mvn -B -ntp clean verify
~~~

performs all of the following together:

1. Verifies Maven/JDK meet minimum versions.
2. Compiles the Java 17 project.
3. Runs **unit tests** via Maven Surefire Plugin, failing if no tests are found.
4. Packages the artifact.
5. Runs **integration tests** via Maven Failsafe Plugin.
6. Defers IT pass/fail judgment until `verify`, allowing a teardown phase beforehand.
7. Records coverage metrics via the JaCoCo agent in forked test JVMs.
8. Generates coverage reports and **fails the build if thresholds are not met**.
9. Enforces Java source style rules with Checkstyle, **failing on any violation**.
10. Allows CI to collect each gate's output and allow merge/release only when all required checks succeed.

This lesson uses **Java 17, Maven 3.9+, JUnit Jupiter 5.11.4**. The example pins **Compiler 3.16.0, Surefire/Failsafe 3.6.1, JaCoCo 0.8.16, Checkstyle 3.6.0, and Enforcer 3.6.3**. These versions were checked against official documentation at the time of writing; organizations should use approved plugin versions and keep the full suite intact when upgrading.

**Verification results in the lab:** four unit test methods and seven integration test methods, totaling **11 JUnit methods**. The Java application prints `Processed 2 row(s).` when converting a sample CSV file. A successful `verify` generates Surefire/Failsafe reports, JaCoCo HTML/XML, and Checkstyle report; all configured gates can fail the build.

## 2. `verify` Is Not a Single Plugin Goal

The standard Maven lifecycle for a `jar` project moves through phases in order. Relevant points:

~~~text
validate
  |-- enforcer:enforce                 (check Maven/JDK)
initialize
  |-- jacoco:prepare-agent             (set argLine for test JVMs)
process-resources
compile
  |-- compiler:compile
test-compile
  |-- compiler:testCompile
test
  |-- surefire:test                    (unit tests)
package
  |-- jar:jar
pre-integration-test
  |-- optional: start IT infrastructure
integration-test
  |-- failsafe:integration-test        (IT execution)
post-integration-test
  |-- optional: clean up IT infrastructure
verify
  |-- failsafe:verify                  (check IT results)
  |-- jacoco:report                    (generate coverage reports)
  |-- jacoco:check                     (check coverage thresholds)
  |-- checkstyle:check                 (check source style)
~~~

This is a **logical diagram for this lesson's POM configuration**, not something every Maven project automatically includes. Maven `jar` packaging provides default bindings for compiler/test/package, whereas **Failsafe, the JaCoCo coverage gate, Checkstyle, and Enforcer must be explicitly wired and configured**.

With `mvn verify`, Maven executes every phase up to `verify` and runs all goals bound to them. `mvn test` **does not reach** `integration-test`, `post-integration-test`, or `verify`. `mvn package` also stops before `verify`. If quality gates are bound to `verify`, running only `package` and concluding all QA passed is **incorrect**.

### 2.1. What Happens on an Early Failure?

If compilation or unit tests fail in the `test` phase, Maven stops before running Failsafe ITs and the later `verify` gates. This is normal: the pipeline does not meet the conditions to continue.

If a Failsafe IT has an assertion failure, Failsafe is designed to **defer reporting the integration test failure until `failsafe:verify`**, so `post-integration-test` still gets a chance to clean up the environment. Do not interpret this mechanism as "integration tests are allowed to fail"; at `verify`, failures must still fail the build.

If the JVM or CI job is killed, or another plugin fails before `post-integration-test`, lifecycle cleanup **is not guaranteed**. External resources still need cleanup/TTL/try-finally at the appropriate layer.

## 3. Dividing Responsibilities Across Four Test and Quality Gate Layers

| Layer | Plugin / rule | Question answered | Position in lifecycle |
| --- | --- | --- | --- |
| Unit tests | Surefire | Do functions/objects produce expected results in memory? | `test` |
| Integration tests | Failsafe | Do components work together with filesystem/services/repositories? | `integration-test`, evaluated at `verify` |
| Coverage | JaCoCo | How many lines/branches of production bytecode were executed? | Agent from `initialize`, `report`/`check` at `verify` |
| Static style | Checkstyle | Does source violate declared style rules? | `verify` |
| Environment gate | Enforcer | Does the Maven/JDK toolchain meet the baseline? | `validate` |

High coverage **does not equal good tests**: a test that calls every line without asserting results can achieve high coverage while missing regressions. Checkstyle checks only static rules that are enabled; it does not prove correct behavior, security, licensing, or architecture.

**Proper relationship:** unit tests and ITs provide assertions; JaCoCo adds signals about untested paths; Checkstyle and Enforcer reduce source configuration/quality issues; everything is enforced in CI without letting any single metric substitute for all layers.

## 4. Test Naming Conventions: Do Not Let a Test Fall Between Both Plugins

Maven Surefire discovers patterns like:
- `TaskReportTest.java`.
- `TaskReportTests.java`.
- `TestTaskReport.java`.
- `TaskReportTestCase.java`.

Failsafe discovers patterns like:
- `TaskReportIT.java`.
- `ITTaskReport.java`.
- `TaskReportITCase.java`.

In this lab, place **unit tests** at:

~~~text
src/test/java/com/example/quality/TaskReportTest.java
~~~

and **integration tests** at:

~~~text
src/test/java/com/example/quality/TaskReportIT.java
~~~

Both live under `src/test/java` so both are **compiled in `test-compile`**, while **the executing plugin and phase differ**. Failsafe does not run automatically merely because a file named `*IT` exists; it must have bound executions.

### 4.1. How Test Naming Can Cause a False-Green QA Run

If you simply rename `TaskReportIT.java` to `TaskReportIntegration.java` without adjusting `includes`, Failsafe **does not select this class by default**. If `failIfNoTests=false`, the build may miss the absence of ITs entirely. The demo sets `failIfNoTests=true` for both Surefire and Failsafe, turning an empty suite into a hard failure.

**Limitation to understand:** `failIfNoTests=true` catches **zero tests found** by a plugin, not whether every expected test case ran. For example, if 8 IT classes existed and only 1 remained selected, the gate would still pass. CI should check test counts, reports, and contract tests per policy.

### 4.2. `@Test` Does Not Replace Class Naming Rules

JUnit Jupiter's `@Test` marks a test method for the engine. Maven Surefire/Failsafe first select test classes by filename patterns, then the provider/JUnit engine executes methods. A test class with valid annotations whose name does not match and has no custom `includes` can be skipped silently.

Do not take the IDE's "Run Test" button succeeding as proof that `mvn verify` runs that test.

## 5. Choosing an Integration Test Scenario Without an External Server

The lab uses a small domain task: take a CSV file of `name,quantity` lines, normalize names, and write a report file. Components:

~~~text
Input CSV on filesystem
        |
        v
TaskReport.convert(input, output)
  +-- read UTF-8 file
  +-- skip blank lines
  +-- parse minimal CSV: name,quantity
  +-- TaskReport.format(name, quantity)
  +-- write UTF-8 report
        |
        v
Output file: APPLE:2, ORANGE:3
~~~

**Unit tests** only call `TaskReport.format`, needing no filesystem. **Integration tests** create real files in `@TempDir`, invoke `TaskReport.convert`/`main`, then read the output file to assert the full read–parse–transform–write flow.

This is a **file I/O boundary integration test**, suitable for a self-contained lab without databases or HTTP containers. In production projects, ITs may test against a test database, message broker, REST service, or Testcontainers; that requires provisioning, isolation, and cleanup.

Do not claim this lab verifies database or external API integration, as it uses neither.

## 6. Complete Java 17 Project Structure

~~~text
verify-quality-lab/
├── pom.xml
├── checkstyle.xml
└── src/
    ├── main/
    │   └── java/com/example/quality/
    │       └── TaskReport.java
    └── test/
        └── java/com/example/quality/
            ├── TaskReportTest.java
            └── TaskReportIT.java
~~~

No Docker, internal repository, or secrets are needed. Maven may need access to an artifact repository to download plugins/JUnit/JaCoCo/Checkstyle on the first run. If a corporate environment uses a mirror, configure it in Maven settings with appropriate permissions rather than copying tokens into the project POM.

## 7. `pom.xml`: All Gates Wired into the Lifecycle

Create the complete `verify-quality-lab/pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">

    <modelVersion>4.0.0</modelVersion>
    <groupId>com.example.quality</groupId>
    <artifactId>verify-quality-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <argLine></argLine>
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
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.6.3</version>
                <executions>
                    <execution>
                        <id>require-build-toolchain</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>enforce</goal>
                        </goals>
                        <configuration>
                            <rules>
                                <requireMavenVersion>
                                    <version>[3.9,4.0)</version>
                                </requireMavenVersion>
                                <requireJavaVersion>
                                    <version>[17,)</version>
                                </requireJavaVersion>
                            </rules>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.16.0</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.6.1</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                    <forkCount>1</forkCount>
                    <reuseForks>true</reuseForks>
                    <argLine>@{argLine}</argLine>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.6.1</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                    <forkCount>1</forkCount>
                    <reuseForks>true</reuseForks>
                    <argLine>@{argLine}</argLine>
                </configuration>
                <executions>
                    <execution>
                        <id>integration-tests-and-verification</id>
                        <goals>
                            <goal>integration-test</goal>
                            <goal>verify</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.jacoco</groupId>
                <artifactId>jacoco-maven-plugin</artifactId>
                <version>0.8.16</version>
                <executions>
                    <execution>
                        <id>attach-coverage-agent</id>
                        <goals>
                            <goal>prepare-agent</goal>
                        </goals>
                        <configuration>
                            <append>true</append>
                        </configuration>
                    </execution>
                    <execution>
                        <id>coverage-report</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>report</goal>
                        </goals>
                    </execution>
                    <execution>
                        <id>coverage-quality-gate</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>check</goal>
                        </goals>
                        <configuration>
                            <haltOnFailure>true</haltOnFailure>
                            <rules>
                                <rule>
                                    <element>BUNDLE</element>
                                    <limits>
                                        <limit>
                                            <counter>LINE</counter>
                                            <value>COVEREDRATIO</value>
                                            <minimum>0.80</minimum>
                                        </limit>
                                        <limit>
                                            <counter>BRANCH</counter>
                                            <value>COVEREDRATIO</value>
                                            <minimum>0.60</minimum>
                                        </limit>
                                    </limits>
                                </rule>
                            </rules>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-checkstyle-plugin</artifactId>
                <version>3.6.0</version>
                <configuration>
                    <configLocation>checkstyle.xml</configLocation>
                    <encoding>UTF-8</encoding>
                    <includeTestSourceDirectory>true</includeTestSourceDirectory>
                    <consoleOutput>true</consoleOutput>
                    <failOnViolation>true</failOnViolation>
                </configuration>
                <executions>
                    <execution>
                        <id>style-quality-gate</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>check</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.5.1</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

### 7.1. Why Not Configure Failsafe in the `test` Phase?

The `test` phase belongs to Surefire's unit suite. For proper IT cleanup, Failsafe must bind:
- Goal `integration-test` to phase `integration-test`.
- Goal `verify` to phase `verify`.

With Failsafe 3.6.1's default goal bindings, declaring both goals in one execution as in the POM above is enough; each goal has its own default phase. For projects needing tighter control, you can split them into two executions and declare `<phase>` explicitly.

**Declaring only the plugin version does not run integration tests.** The `<executions>` block is what triggers them.

### 7.2. Goal Order in the `verify` Phase

The POM orders Failsafe before JaCoCo and Checkstyle. When executions bind to the same phase and Maven builds the execution plan from this POM, the intended sequence is:
1. `failsafe:verify` confirms ITs.
2. `jacoco:report` generates reports.
3. `jacoco:check` enforces coverage thresholds.
4. `checkstyle:check` enforces style rules.

If `failsafe:verify` fails, subsequent goals will not run. **This is normal fail-fast behavior**, not proof that coverage/Checkstyle passed. CI should report the first root failure and avoid listing unexecuted goals as "passed gates."

### 7.3. JaCoCo `argLine` Passed to Both Test JVMs

JaCoCo `prepare-agent` runs in `initialize`, setting the Maven property `argLine` containing the Java agent parameter. Because Surefire/Failsafe **fork JVMs** with `forkCount=1`, both plugins need that updated value.

The line:

~~~xml
<argLine>@{argLine}</argLine>
~~~

uses Surefire/Failsafe **late property evaluation** rather than early Maven model interpolation. `@{argLine}` is substituted when the plugin executes; `<argLine></argLine>` in `<properties>` acts as an empty fallback if no agent is active.

**Do not write** `<argLine>-Xmx512m</argLine>`, which overwrites the JaCoCo agent. If extra JVM options are needed, write:

~~~xml
<argLine>@{argLine} -Xmx512m</argLine>
~~~

This is an **optional fragment** replacing only the `argLine` line in each plugin; do not create a second POM.

### 7.4. Why Pin Plugin Versions?

Maven plugin defaults can change across Maven distributions, repositories, and lifecycle bindings. When QA must be reproducible:
- Compiler `--release 17`.
- Surefire and Failsafe in the same family/provider compatible with JUnit 5.
- JaCoCo agent and report understanding the JDK bytecode in use.
- Checkstyle checker rules matching between local and CI.
- Enforcer toolchain ranges not accidentally bypassed.

Periodically upgrade versions with testing, while avoiding `LATEST` or dynamic ranges in production POMs when reproducibility matters.

## 8. Minimal Runnable `checkstyle.xml`

Create `verify-quality-lab/checkstyle.xml` at the root, alongside `pom.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE module PUBLIC
        "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
        "https://checkstyle.org/dtds/configuration_1_3.dtd">

<module name="Checker">
    <property name="charset" value="UTF-8"/>

    <module name="FileTabCharacter">
        <property name="eachLine" value="true"/>
    </module>

    <module name="NewlineAtEndOfFile"/>

    <module name="TreeWalker">
        <module name="AvoidStarImport"/>
    </module>
</module>
~~~

Demo rules:
- `FileTabCharacter`: disallow tabs in source.
- `NewlineAtEndOfFile`: files must end with a newline.
- `AvoidStarImport`: disallow wildcard imports.

This is a **minimal ruleset for learning**, not a full coding standard for large systems. When a team wants Google/Sun style or custom conventions, replace `checkstyle.xml` with a reviewed ruleset, and avoid silently turning a style rule into a business quality metric.

`<includeTestSourceDirectory>true</includeTestSourceDirectory>` in the POM instructs Checkstyle to inspect both production and test Java files. Without this line, Checkstyle Plugin defaults to skipping test sources contrary to what users often assume.

### 8.1. Why Choose `checkstyle:check` Instead of Only `checkstyle:checkstyle`?

`checkstyle:checkstyle` is primarily for generating a report. The `checkstyle:check` goal inspects violations and can **fail the Maven build**. Configuring it under `<reporting>` defines a report for Maven Site without enforcing it during standard `mvn verify`.

The lab POM binds:

~~~xml
<execution>
    <id>style-quality-gate</id>
    <phase>verify</phase>
    <goals>
        <goal>check</goal>
    </goals>
</execution>
~~~

with `failOnViolation=true`. That is what converts a report into a **mandatory quality gate**.

## 9. `TaskReport.java`: Complete Java 17 Program

Create `src/main/java/com/example/quality/TaskReport.java`:

~~~java
package com.example.quality;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

public final class TaskReport {

    private TaskReport() {
    }

    public static String format(String item, int quantity) {
        if (item == null || item.isBlank()) {
            throw new IllegalArgumentException(
                    "item must not be blank");
        }

        if (quantity < 0) {
            throw new IllegalArgumentException(
                    "quantity must not be negative");
        }

        String normalized = item.strip()
                .toUpperCase(Locale.ROOT);
        return normalized + ":" + quantity;
    }

    public static int convert(Path input, Path output)
            throws IOException {

        List<String> raw = Files.readAllLines(
                input, StandardCharsets.UTF_8);
        List<String> converted = new ArrayList<>();

        for (String row : raw) {
            if (row.isBlank()) {
                continue;
            }

            String[] fields = row.split(",", -1);
            if (fields.length != 2) {
                throw new IllegalArgumentException(
                        "Expected name,quantity");
            }

            int quantity = Integer.parseInt(
                    fields[1].strip());
            converted.add(format(fields[0], quantity));
        }

        Files.write(output, converted, StandardCharsets.UTF_8);
        return converted.size();
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: TaskReport INPUT OUTPUT");
        }

        int processed = convert(
                Path.of(args[0]), Path.of(args[1]));
        System.out.println(
                "Processed " + processed + " row(s).");
    }
}
~~~

**Explanation:**
- `format` is pure logic, suited for unit tests.
- `convert` integrates file I/O, parsing, and formatting, suited for ITs.
- `Files.readAllLines` reads the entire file into RAM. This is a lab for small inputs, **not optimal** for multi-GB CSVs.
- `row.split(",", -1)` is a minimal two-column parser. It **does not support the full CSV specification** such as quoted fields with commas, escaped quotes, or embedded newlines. Production should use a proper CSV library parser.
- `Integer.parseInt` throws `NumberFormatException` on invalid quantity; that is an expected validation failure in the lab.
- `Files.write` writes the file without an atomic replace policy; production systems should use temp files/atomic moves when business requirements demand it.
- `Locale.ROOT` keeps uppercasing independent of the host's default locale.
- `main` prints a success message once conversion finishes; do not call `System.exit` inside tests.
- No credentials, network, clock, random, or global mutable state.

## 10. Unit Tests: `TaskReportTest.java`

Create `src/test/java/com/example/quality/TaskReportTest.java`:

~~~java
package com.example.quality;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class TaskReportTest {

    @Test
    void formatsAndNormalizesName() {
        assertEquals("APPLE:2",
                TaskReport.format(" apple ", 2));
    }

    @Test
    void handlesZeroQuantity() {
        assertEquals("ORANGE:0",
                TaskReport.format("orange", 0));
    }

    @Test
    void rejectsMissingName() {
        assertThrows(IllegalArgumentException.class,
                () -> TaskReport.format(null, 1));
        assertThrows(IllegalArgumentException.class,
                () -> TaskReport.format("   ", 1));
    }

    @Test
    void rejectsNegativeQuantity() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> TaskReport.format("apple", -1));

        assertEquals("quantity must not be negative",
                error.getMessage());
    }
}
~~~

There are exactly **4 unit test methods**.

**Unit properties:**
- Does not touch filesystem/network/database.
- Each test invokes a public function and asserts result/exception.
- Independent of `target/`, shell, or current working directory.
- Fast and deterministic on the same JDK.

A `mvn test` run after downloading plugins/dependencies executes these four tests, yet **does not prove ITs or the `verify` coverage gates have run**.

## 11. Integration Tests: `TaskReportIT.java`

Create `src/test/java/com/example/quality/TaskReportIT.java`:

~~~java
package com.example.quality;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class TaskReportIT {

    @TempDir
    Path tempDir;

    @Test
    void convertsRealInputFileToReport() throws IOException {
        Path input = tempDir.resolve("orders.csv");
        Path output = tempDir.resolve("report.txt");

        Files.writeString(input,
                " apple ,2\norange,3\n\n",
                StandardCharsets.UTF_8);

        int count = TaskReport.convert(input, output);

        assertEquals(2, count);
        assertEquals(
                List.of("APPLE:2", "ORANGE:3"),
                Files.readAllLines(
                        output, StandardCharsets.UTF_8));
    }

    @Test
    void rejectsMalformedRow() throws IOException {
        Path input = tempDir.resolve("bad.csv");
        Path output = tempDir.resolve("unused.txt");

        Files.writeString(input,
                "wrong-format\n", StandardCharsets.UTF_8);

        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> TaskReport.convert(input, output));

        assertEquals("Expected name,quantity",
                error.getMessage());
    }

    @Test
    void rejectsNegativeQuantityInInput() throws IOException {
        Path input = tempDir.resolve("negative.csv");
        Path output = tempDir.resolve("unused.txt");

        Files.writeString(input,
                "apple,-1\n", StandardCharsets.UTF_8);

        assertThrows(IllegalArgumentException.class,
                () -> TaskReport.convert(input, output));
    }

    @Test
    void rejectsNonNumericQuantity() throws IOException {
        Path input = tempDir.resolve("letters.csv");
        Path output = tempDir.resolve("unused.txt");

        Files.writeString(input,
                "orange,three\n", StandardCharsets.UTF_8);

        assertThrows(NumberFormatException.class,
                () -> TaskReport.convert(input, output));
    }

    @Test
    void reportsMissingInputAsIoFailure() {
        Path missing = tempDir.resolve("missing.csv");
        Path output = tempDir.resolve("unused.txt");

        assertThrows(IOException.class,
                () -> TaskReport.convert(missing, output));
    }

    @Test
    void mainIntegratesWithFilesystem() throws IOException {
        Path input = tempDir.resolve("one.csv");
        Path output = tempDir.resolve("one.txt");

        Files.writeString(input,
                "pear,5\n", StandardCharsets.UTF_8);

        TaskReport.main(new String[]{
                input.toString(), output.toString()
        });

        assertEquals(
                List.of("PEAR:5"),
                Files.readAllLines(
                        output, StandardCharsets.UTF_8));
    }

    @Test
    void mainRejectsWrongArgumentCount() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> TaskReport.main(new String[0]));

        assertEquals("Usage: TaskReport INPUT OUTPUT",
                error.getMessage());
    }
}
~~~

There are exactly **7 integration test methods**. JUnit 5 `@TempDir` gives each test its own directory to avoid file contention. No fixed ports or shared databases are used. Real filesystem behavior is tested without mocking `Files`.

### 11.1. Why Does `IOException` Appear in the Signature of Several Tests?

Methods calling `Files.writeString`/`Files.readAllLines` can throw checked `IOException`; JUnit 5 allows test methods to declare `throws IOException`. Error-path assertions use `assertThrows` with a lambda that can throw an exception, rather than catching and swallowing errors manually.

### 11.2. Why Are Integration Tests Also Placed in `src/test/java`?

This is a common Maven layout: `maven-compiler-plugin:testCompile` compiles all Java test sources; Surefire/Failsafe determine **which classes run in which phase**. If a project uses `src/it/java` instead, you must configure `build-helper-maven-plugin` or separate test sources; do not assume Maven compiles that folder by default.

### 11.3. Does a Test Calling `main` Corrupt Output in CI?

`mainIntegratesWithFilesystem()` invokes `main` on a one-line input, so it may print `Processed 1 row(s).` to Surefire/Failsafe logs or XML. That is output **from a single test**, not the stdout from running the sample CSV command later. The test asserts **file output**, avoiding reliance on log ordering when CI runs tests in parallel.

## 12. Running the Lab and Observing All Gates

First check the toolchain:

~~~bash
mvn -version
java -version
javac -version
~~~

From the `verify-quality-lab/` folder containing `pom.xml`, run:

~~~bash
mvn -B -ntp clean verify
~~~

When Maven 3.9+, Java 17+, and dependencies/plugins resolve cleanly, expect:

- Enforcer validates Maven/JDK requirements.
- Java main/test sources compile cleanly.
- Surefire runs **4 unit tests**.
- JAR is packaged at `target/verify-quality-lab-1.0.0.jar`.
- Failsafe runs **7 integration tests**.
- Failsafe `verify` reads the summary and passes.
- JaCoCo creates `target/jacoco.exec` and report, checking **LINE ≥ 80%** and **BRANCH ≥ 60%** on the bundle.
- Checkstyle checks Java production + test sources against `checkstyle.xml`.
- Maven returns exit code 0 and `BUILD SUCCESS` if all steps in the execution plan pass.

Do not expect the exact line-by-line Maven log order to be identical everywhere: log formatting, download messages, Java version, and plugin versions can add varying output. **This article does not claim tests were executed here**; this is the expected workflow/outcome for the learner practicing locally.

### 12.1. Running the Program with Sample Input

On Linux/macOS:

~~~bash
printf ' apple ,2\norange,3\n' > input.csv
java -cp target/classes com.example.quality.TaskReport input.csv output.txt
cat output.txt
~~~

**Exact stdout from the `java` command:**

~~~text
Processed 2 row(s).
~~~

Contents of `output.txt` (excluding the stdout above):

~~~text
APPLE:2
ORANGE:3
~~~

`java -cp target/classes` uses the project's compiled classes. The demo JAR is a regular JAR with no `Main-Class` manifest configured, so **do not run `java -jar target/verify-quality-lab-1.0.0.jar`** for the CLI unless you add a manifest.

### 12.2. Creating UTF-8 Input Without BOM on Windows PowerShell

On Windows PowerShell 5.1, avoid `Set-Content -Encoding UTF8` where it may emit a UTF-8 BOM that breaks the minimal parser. Instead use:

~~~powershell
$inputPath = Join-Path (Get-Location) "input.csv"
$encoding = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText(
    $inputPath,
    " apple ,2`norange,3`n",
    $encoding
)

java -cp target/classes com.example.quality.TaskReport input.csv output.txt
Get-Content output.txt
~~~

Java stdout remains `Processed 2 row(s).`, and `Get-Content` prints `APPLE:2`, `ORANGE:3`.

Because the demo parser does not handle quoted CSV fields or BOMs, production code should not copy this minimal parser for customer data. The focus here is the **QA pipeline and integration test lifecycle**.

## 13. Surefire: Verifying That Unit Tests Actually Executed

By default, Maven Surefire writes reports under:

~~~text
target/surefire-reports/
    com.example.quality.TaskReportTest.txt
    TEST-com.example.quality.TaskReportTest.xml
~~~

On a clean run, `TaskReportTest` has 4 tests, 0 failures/errors. Reports may include extra properties/timing/stdout; do not treat them as a rigid log format.

`failIfNoTests=true` fails the build if Surefire discovers no tests. However, in a multi-module project where some modules have no unit tests, enabling this flag on a parent POM for every module **can be wrong**. In a real Reactor, apply the flag to modules contracted to have tests, or configure aggregator/POM-only modules separately.

### 13.1. What Does `mvn test` Verify?

~~~bash
mvn -B -ntp clean test
~~~

This command runs through the unit test phase. **It does not reach Failsafe ITs or `verify` gates.** Using it in a fast local developer loop is fine; never use it as a replacement for required CI `clean verify`.

### 13.2. `-Dtest` Selects Only a Subset

~~~bash
mvn -B -ntp -Dtest=TaskReportTest test
~~~

Useful when debugging one class; it **is not a full quality gate**. If official CI always runs `-Dtest=...`, other tests may never run even though the command returns success.

## 14. Failsafe: ITs Must Not Halt the Build Before Teardown

Maven Failsafe Plugin has two primary goals:

~~~xml
<goals>
    <goal>integration-test</goal>
    <goal>verify</goal>
</goals>
~~~

`failsafe:integration-test` runs ITs and writes reports/summaries so Maven can still run `post-integration-test`. `failsafe:verify` inspects those results to fail the build if ITs did not pass.

If you replace Failsafe by binding `surefire:test` directly to `integration-test`, a test failure halts the lifecycle **before the cleanup phase**. Failsafe is designed to avoid that pitfall.

### 14.1. `mvn integration-test` Is Not Yet the Final Gate

~~~bash
mvn -B -ntp integration-test
~~~

This command stops right after `integration-test`, **without running `post-integration-test` or Failsafe `verify`**. This is an important trap: ITs can fail without their status being checked under complete Failsafe semantics. CI must run:

~~~bash
mvn -B -ntp verify
~~~

In this lab, no external service is started/stopped, so cleanup issues are less visible. Still, maintain proper configuration for when you transition to real Docker/database/HTTP ITs.

### 14.2. Failsafe Reports

On a proper run:

~~~text
target/failsafe-reports/
    com.example.quality.TaskReportIT.txt
    TEST-com.example.quality.TaskReportIT.xml
    failsafe-summary.xml
~~~

`failsafe-summary.xml` is the data `failsafe:verify` reads to judge the suite. On error, inspect the XML/text reports before guessing why the plugin failed.

## 15. JaCoCo: Agent Running in Both Unit and IT JVMs

JaCoCo configuration in the POM:

~~~xml
<execution>
    <id>attach-coverage-agent</id>
    <goals>
        <goal>prepare-agent</goal>
    </goals>
    <configuration>
        <append>true</append>
    </configuration>
</execution>
~~~

JaCoCo `prepare-agent` binds to `initialize` by default, creating `argLine` for test JVMs. Both Surefire and Failsafe specify `@{argLine}`, so test bytecode execution is instrumented/measured by JaCoCo.

Both share the default output file:

~~~text
target/jacoco.exec
~~~

`append=true` allows execution data from the unit-test and IT forks to append into the file, rather than ITs overwriting unit test traces. This is an illustrative choice for a single-module project running suites sequentially in the lifecycle.

**Do not share the same JaCoCo `.exec` file across two concurrent Maven processes or independent CI jobs writing simultaneously in one shared workspace.** Use isolated workspaces/build directories, or an appropriate data-file merge workflow.

### 15.1. What Does JaCoCo Measure?

- `LINE` coverage: ratio of source lines containing executable instructions marked covered.
- `BRANCH` coverage: ratio of bytecode control-flow branch outcomes reached.
- `INSTRUCTION` coverage: bytecode instructions executed.

Coverage is not the percentage of "passing tests." A test can execute many lines with flawed assertions while coverage still marks those lines covered.

### 15.2. JaCoCo Gate in the Example

~~~xml
<rules>
    <rule>
        <element>BUNDLE</element>
        <limits>
            <limit>
                <counter>LINE</counter>
                <value>COVEREDRATIO</value>
                <minimum>0.80</minimum>
            </limit>
            <limit>
                <counter>BRANCH</counter>
                <value>COVEREDRATIO</value>
                <minimum>0.60</minimum>
            </limit>
        </limits>
    </rule>
</rules>
~~~

This is a **fragment** already included in the complete POM. If either ratio drops below its threshold, `jacoco:check` with `haltOnFailure=true` fails the build.

The 80% line and 60% branch thresholds are **illustrative lab levels**, not mandatory standards for every domain. For critical code, teams may set stricter per-package/class limits, mutation testing, or diff coverage for new code. Choose gates that catch regressions without encouraging meaningless tests just to game numbers.

### 15.3. `report` vs. `check`

`jacoco:report` creates HTML/XML/CSV reports by default. `jacoco:check` evaluates thresholds. **A pretty HTML report does not fail CI on its own** if you have not bound `check` or configured rules.

Expected paths:

~~~text
target/jacoco.exec
target/site/jacoco/index.html
target/site/jacoco/jacoco.xml
target/site/jacoco/jacoco.csv
~~~

These are expected when the agent collects data and the report goal runs normally. If `.exec` is missing because test JVMs didn't fork properly or the agent wasn't attached, some JaCoCo goals may **skip due to missing execution data**, not necessarily failing the build the way you expect. In CI, verify that the report files exist and test counts are real, in addition to `jacoco:check`.

## 16. Checkstyle and Enforcer: Two Gates Beyond Coverage

### 16.1. Checkstyle Fails When Source Violates a Rule

If you deliberately add a wildcard import in a Java source file:

~~~java
// COUNTEREXAMPLE: fragment containing a violation under checkstyle.xml.
import java.util.*;
~~~

Checkstyle's `AvoidStarImport` flags a violation and `checkstyle:check` fails the build. **This is an example fragment**, not a complete Java file, and should not be kept in the lab baseline.

Similarly, tab characters or missing trailing newlines are caught by their respective rules.

When the style check fails:
1. Inspect the file, line number, and Checkstyle rule name.
2. Fix the code or update the ruleset via a reviewed PR if the rule is unsuitable.
3. Re-run `mvn clean verify`.
4. Never set `checkstyle.skip=true` in official CI to fake a pass.

### 16.2. Enforcer Fails Early When the Build Toolchain Does Not Meet Requirements

The lab requires:

~~~xml
<requireMavenVersion>
    <version>[3.9,4.0)</version>
</requireMavenVersion>
<requireJavaVersion>
    <version>[17,)</version>
</requireJavaVersion>
~~~

This requires Maven 3.9.x/3.10.x and a Maven runtime JDK >= 17. It does not install JDK/Maven or pick a toolchain for Surefire; `mvn -version` and CI setup must still be right.

If `mvn -version` reports Maven 4, the demo deliberately fails Enforcer at `validate`. That is this project's contract, not a claim that Maven 4 can never run these plugins.

### 16.3. Properties of an Effective Quality Gate

It should have:
- **Ownership:** the team knows who maintains rules/thresholds.
- **Determinism:** identical inputs/equivalent environment yield identical outcomes.
- **Evidence:** machine-readable/console reports linked to the CI job.
- **No bypass by default:** required CI checks use no skip flags.
- **Actionability:** failures clearly identify rule/test/module and how to fix.
- **Versioning:** rule config and plugin versions are reviewed alongside the POM.
- **Scope:** avoid applying test-module thresholds to POM-only aggregators, causing false failures.
- **Recovery:** ability to re-run from a clean worktree when suspecting stale cache/reports.

## 17. Actively Testing That Gates Actually Catch Defects

An **untested** quality gate can be misconfigured without anyone noticing. On a sandbox branch, introduce controlled failures and **revert the source before merging**.

| Experiment | How to inject controlled failure | Gate that must react |
| --- | --- | --- |
| Unit regression | Change expected `"APPLE:2"` to `"APPLE:9"` in `TaskReportTest` | Surefire fails at `test` |
| IT regression | Change `TaskReportIT` expected output to wrong value | Failsafe runs IT, fails at `verify` |
| Coverage below threshold | Raise minimum LINE to 1.00 and drop testing a branch | JaCoCo check fails if real coverage < 100% |
| Source style violation | Add a wildcard import in a Java file | Checkstyle check fails |
| Wrong Java | Run Maven on JDK older than 17 | Enforcer/compile fails |
| Wrong Maven | Run Maven 4 under `[3.9,4.0)` contract | Enforcer fails |
| Missing all unit tests | Rename or remove all `*Test` classes | Surefire `failIfNoTests=true` fails |
| Missing all ITs | Remove/rename every `*IT` class | Failsafe `failIfNoTests=true` fails |
| Lost JaCoCo agent | Overwrite `argLine` or skip `prepare-agent` | Report/data missing; CI artifact check catches it |

**Do not make these failure-inducing edits on a release/production branch.** The goal is a PR/sandbox "quality gate smoke test": run negative tests, save evidence, then revert.

### 17.1. Difference Between a Test Assertion Failure and a Build Plugin Failure

If `TaskReportIT` fails due to wrong output, the Failsafe report records a testcase failure and final `failsafe:verify` fails. If `maven-failsafe-plugin` cannot resolve a dependency, the goal fails before tests run. When debugging, distinguish:
- Test assertion failure.
- Test engine/provider discovery failure.
- Plugin resolution/configuration error.
- Environment provisioning failure.
- Timeout/IO/external service unavailable.
- Coverage/style rule violation.

Reading only the last `BUILD FAILURE` line is not enough to identify which gate stopped the build.

## 18. Why Are `mvn test`, `mvn package`, `mvn integration-test`, and `mvn verify` Not Equivalent?

| Command | Unit tests | Failsafe IT | Final IT `verify` result | Coverage/Checkstyle at `verify` |
| --- | --- | --- | --- | --- |
| `mvn test` | Yes | No | No | No |
| `mvn package` | Yes | No | No | No |
| `mvn integration-test` | Yes | Yes | **Not yet** | No |
| `mvn verify` | Yes | Yes | **Yes** | **Yes** |
| `mvn clean verify` | Yes, cleaning prior output first | Yes | **Yes** | **Yes** |

This table assumes the lab POM with no skip flags. `mvn verify` will not necessarily run everything if an earlier phase fails. Always read logs/reports for what actually ran.

For a CI gate requiring integration-service teardown, **do not invoke `mvn integration-test` alone**. Run `verify` to go through `post-integration-test` and evaluate the Failsafe summary.

## 19. `-DskipTests`, `-DskipITs`, and `-Dmaven.test.skip` Are Dangerous Shortcuts

Several flags are helpful for local debugging yet do not represent full QA:

~~~bash
mvn -DskipTests clean verify
mvn -DskipITs clean verify
mvn -Dmaven.test.skip=true clean verify
mvn -Djacoco.skip=true clean verify
mvn -Dcheckstyle.skip=true clean verify
~~~

Meanings to distinguish:
- `skipTests`: typically skips executing tests in Surefire/Failsafe per configuration/provider.
- `skipITs`: Failsafe has its own flag to skip integration tests; unit tests passing does not prove ITs pass.
- `maven.test.skip=true`: can skip test compilation as well in Compiler/Surefire/Failsafe.
- `jacoco.skip=true`: can skip agent/report/check; if old files remain, stale coverage can be misread.
- `checkstyle.skip=true`: skips style enforcement.

**Do not use these flags in required CI quality gates.** Even with `failIfNoTests=true` in this POM, it does not protect against explicit skip flags passed by a user. Add policy checks to fail CI commands containing skip flags, protect workflows, use CODEOWNERS, enforce required checks, and inspect output reports.

### 19.1. Why Should `mvn -fn` Not Be Used as a CI Gate?

The `-fn` (fail never) flag can prevent Maven from returning an exit code reflecting failure, depending on version and failure type. A CI job relying purely on exit code can be fooled.

Never put `-fn`, `|| true`, `continue-on-error`, or shell steps that swallow exit codes on required `verify` jobs.

## 20. Checking Reports Programmatically, Not Just Reading "BUILD SUCCESS"

After `mvn clean verify` passes, from project root on Linux/macOS:

~~~bash
test -s target/surefire-reports/TEST-com.example.quality.TaskReportTest.xml
test -s target/failsafe-reports/TEST-com.example.quality.TaskReportIT.xml
test -s target/failsafe-reports/failsafe-summary.xml
test -s target/jacoco.exec
test -s target/site/jacoco/jacoco.xml
test -s target/site/jacoco/index.html
test -s target/checkstyle-result.xml
~~~

Each `test -s` verifies the file exists and is non-empty; if any returns non-zero, stop/fail the CI job. They **do not verify** test counts or coverage numbers inside; parse the XML to compare against expected counts/thresholds in CI if needed.

A robust pipeline should:
1. Run `clean verify` to avoid stale artifacts.
2. Check Maven's exit code.
3. Verify Surefire/Failsafe XML reports exist.
4. Read `tests`, `failures`, `errors`, `skipped` per actual schema.
5. Verify `jacoco.xml` exists and contains expected metrics.
6. Check Checkstyle summary/violations.
7. Retain/attach reports as build artifacts with retention limits; never put secrets in logs.

### 20.1. Report Paths on Windows

PowerShell:

~~~powershell
$required = @(
    "target/surefire-reports/TEST-com.example.quality.TaskReportTest.xml",
    "target/failsafe-reports/TEST-com.example.quality.TaskReportIT.xml",
    "target/failsafe-reports/failsafe-summary.xml",
    "target/jacoco.exec",
    "target/site/jacoco/jacoco.xml",
    "target/checkstyle-result.xml"
)

foreach ($path in $required) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Missing QA artifact: $path"
    }
    if ((Get-Item -LiteralPath $path).Length -eq 0) {
        throw "Empty QA artifact: $path"
    }
}
~~~

This is a **presence-check fragment**. If reports exist yet test counts are wrong or Failsafe summary reports failed tests, the build must still fail via plugins and/or parser validation.

## 21. GitHub Actions CI: A Required `verify` Job

Example `.github/workflows/verify.yml` for the lab source at repository root:

~~~yaml
name: Maven verify quality gates

on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Configure Java 17
        uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
          cache: maven

      - name: Show actual environment
        run: |
          java -version
          javac -version
          mvn -version

      - name: Run all quality gates
        run: mvn -B -ntp clean verify

      - name: Confirm QA reports exist
        run: |
          test -s target/surefire-reports/TEST-com.example.quality.TaskReportTest.xml
          test -s target/failsafe-reports/TEST-com.example.quality.TaskReportIT.xml
          test -s target/jacoco.exec
          test -s target/site/jacoco/jacoco.xml
          test -s target/checkstyle-result.xml

      - name: Upload test and coverage reports
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: maven-quality-reports
          if-no-files-found: warn
          path: |
            target/surefire-reports/
            target/failsafe-reports/
            target/site/jacoco/
            target/checkstyle-result.xml
~~~

**This is an illustrative CI workflow**, assuming the runner has Maven 3.9+ and reachable plugin repositories. `actions/setup-java` selects the JDK, **not pinning the Maven distribution**; for maximum stability, use a committed Maven Wrapper or an approved Maven image and verify `mvn -version`.

### 21.1. The Gate in CI Must Be a Required Status Check

Having the workflow exist is not enough. Branch protection/rulesets must require the `verify` job to pass before merge or release. A workflow with `continue-on-error` or not configured as a required check can be bypassed.

`actions/upload-artifact` is solely for diagnostics; **it does not decide quality gate pass/fail**. When `verify` fails, `if: always()` still uploads whatever reports were generated. If it fails at `compile`, IT/coverage reports will naturally be absent; that is expected.

### 21.2. Never Let Tests Use Production Secrets

The lab requires no tokens. Production ITs use protected sandbox/staging endpoints and job-scoped secrets, keeping real credentials out of logs/reports/JaCoCo/attached artifacts. Never run untrusted PR sources with production deploy tokens.

### 21.3. CI Dependency Cache vs. Build-Output Reuse

`setup-java`'s `cache: maven` generally caches local Maven dependencies to speed up downloads. It **does not guarantee** Surefire/Failsafe/JaCoCo/Checkstyle goals ran. Never shortcut required gates by restoring `target/` or reusing cached test XML without verified provenance and cache policies.

## 22. Typical Failure Table When Wiring Gates

| Symptom | Possible cause | What to check/fix |
| --- | --- | --- |
| `mvn test` passes, `mvn verify` fails | IT/coverage/Checkstyle run later | Read the first goal failing in `verify` |
| IT class has `@Test` yet doesn't run | Name doesn't match Failsafe includes or execution missing | `*IT` naming, executions, `failIfNoTests` |
| No `failsafe-reports` | Failsafe unbound or build failed earlier | Effective POM, Maven phase, logs |
| IT fails yet `mvn integration-test` exits 0 | Failsafe defers failure | Always run `mvn verify` |
| Teardown doesn't run | Earlier goal failed or job killed | Check Failsafe phases, external cleanup/TTL |
| JaCoCo report 0% | Agent didn't attach to forked JVM, wrong `argLine` | `prepare-agent`, `@{argLine}`, forks |
| `Could not find or load main class @{argLine}` | Late evaluation placeholder not substituted | Property fallback and plugin config |
| JaCoCo check skipped due to missing `.exec` | Tests skipped or agent disabled | Verify execution data file in CI |
| JaCoCo line gate fails | Coverage below threshold | Add tests with real assertions; do not lower gate arbitrarily |
| Checkstyle fails to block violations | `checkstyle:check` unbound or skipped | Build/plugins execution and `failOnViolation` |
| `checkstyle.xml` not found | Wrong `configLocation`/working directory | Place config at root POM or use proper path |
| Test compile fails | Wrong source imports/JUnit dependency | JUnit Jupiter test scope, compiler version |
| Enforcer fails immediately at `validate` | Maven/JDK outside range | `mvn -version`, `JAVA_HOME`, update toolchain |
| `Tests run: 0` yet green build | Discovery/skip flags/missing gate | `failIfNoTests`, patterns, reports |
| Failsafe runs the same tests as Surefire | Overlapping custom `includes` | Separate naming patterns clearly |
| IT reads wrong file | Fixed path, shared temp directory | Use `@TempDir`, module-specific output |
| CI fails with file permission error | Runner cannot write temp path | Check permissions; do not grant blanket admin |
| Random IT timeouts | Resource contention or unready external service | Readiness checks/timeouts/isolation |
| JaCoCo `.exec` holds stale data | No clean build, appended from earlier run | `mvn clean verify`, isolated workspaces |
| `checkstyle:checkstyle` creates HTML yet CI stays green | Report only, no `check` goal | Bind `checkstyle:check` |
| `mvn package` green yet no IT XML | Did not reach IT/verify phases | Use `verify` |
| JAR signed/published before QA | Wrong lifecycle or CI job order | Block publish until required `verify` passes |
| `-DskipITs` turns build green | Skipped ITs instead of fixing bug | Never use skip flags in required CI |
| Pipeline uploads reports leaking secrets | Logs/outputs contain environment credentials | Redact, least-privilege, retention policy |

## 23. Scaling to HTTP/Database Integration Tests

Real-world ITs typically require:
- Service running and ready before tests.
- Isolated data / prepared test database migrations.
- Test-scoped credentials, never production secrets.
- Port/hostname passed via configuration rather than hardcoded to a developer's laptop.
- Resource cleanup after tests, even on assertion failures.
- Network failures/timeouts reported with clear root causes.
- Tests able to run on a clean runner without relying on services pre-started on a laptop.

### 23.1. `pre-integration-test` and `post-integration-test`

A lifecycle pattern:

~~~text
pre-integration-test: start test service, await readiness
integration-test:     Failsafe runs *IT classes
post-integration-test: stop service, collect logs
verify:               Failsafe verifies test results
~~~

The file I/O lab **does not require** start/stop goals. When databases or test servers are involved, however, bind start/stop in the right phases.

A common misconfiguration is launching a blocking server via `exec:exec` inside `pre-integration-test`. When the process does not daemonize, Maven hangs forever before reaching ITs. Use an async/daemon startup plugin/tool with a proper readiness check; do not copy OS-specific background shell commands without PID/cleanup management.

### 23.2. Never Depend on Production Infrastructure in Required ITs

Staging tests should not corrupt data and must use fixture setup/teardown and isolation. With parallel CI workers, give each its own database/schema or container. Never let two PRs' ITs write to the same shared tables/queues as if they were sequential.

### 23.3. Flaky Integration Tests vs. Real Assertion Failures

Flakes from network timing or port conflicts can be masked by retries. Before enabling retries:
1. Collect logs and failure evidence.
2. Classify timeout/readiness/shared-state causes.
3. Stabilize test data and environment.
4. Fix synchronization/cleanup.
5. Use bounded retries only for policy-approved failure types; never turn a flaky test into an ignored gate.

Never let `-DskipITs` become the default fix for flakes.

## 24. Multi-Module Reactor: Per-Module vs. Aggregate Quality

In a project like:

~~~text
root/ (pom aggregator)
├── api/
├── core/
├── app/
└── integration-tests/
~~~

plugins configured in the parent's `<build><plugins>` are inherited by children. However:
- A `packaging=pom` root may have no test classes: applying `failIfNoTests=true` to root can trigger unintended failures.
- Module `api` has unit tests while module `integration-tests` has ITs; not every module necessarily has both.
- `jacoco:report` by default reports on **one project/module**, rather than aggregating all modules automatically.
- `jacoco:check` with `BUNDLE` evaluates **the current module's bundle**, not the entire Reactor's coverage ratio.
- Checkstyle config paths must work when goals execute in modules whose `basedir` differs from root.
- Module dependencies and Reactor ordering dictate when ITs can consume artifacts.
- `mvn -pl :app -am verify` skips modules outside the selected reactor, so coverage/test policies must account for the actual module set.

### 24.1. When Total Reactor Coverage Is Needed

JaCoCo has a `report-aggregate` goal to aggregate execution data/classes from dependencies per project model, typically using **a dedicated reporting module**. Do not merely put `report-aggregate` in the parent and assume `BUNDLE` checks cover the whole repo.

If product-wide coverage is the target, design:
1. Per-module `prepare-agent` and tests.
2. Per-module reports for debugging.
3. A dedicated aggregation module running `report-aggregate` with the needed dependencies.
4. Aggregate XML report submitted to the quality service.
5. Separate aggregate gate or CI/script integration with clear parsing.
6. Explicit policy for modules without tests or with generated sources.

Do not let one high-coverage module mask an untested critical module without risk-based thresholds.

### 24.2. Pros and Cons of a Separate IT Module

Pros:
- Tests the assembled application after build.
- Manages infrastructure separately.
- Keeps individual modules' unit tests small and fast.
- Easy to dedicate a CI job to the integration suite.

Cons:
- Needs a valid dependency graph so the IT module receives the right artifacts.
- Lifecycle packaging/classifiers can affect tests.
- Test reports live in the IT module while production classes live in upstream modules; JaCoCo aggregation needs extra setup.
- Running `-pl` without `-am` can fail when upstream artifacts aren't installed.

## 25. Tuning Coverage Thresholds to Product Characteristics

In the lab: `LINE` 80%, `BRANCH` 60%, BUNDLE-level.

Real applications have:
- DTOs/records and generated code with low coverage value.
- Security/business rules requiring stricter branch testing.
- Hard-to-reach yet critical exception/error handlers.
- Integration classes with many external branches.
- Legacy modules needing a phased plan to raise thresholds.

Good policies typically combine:
- Module-wide minimum ratios.
- Higher thresholds for critical packages.
- Coverage of new/changed lines.
- High-quality assertions, edge cases, property-based tests.
- Mutation testing where appropriate.
- Transparent, reviewed reasons for exclusions.

**Do not auto-exclude entire low-coverage classes** just to turn CI green. Exclusions apply only to policy-defined categories (generated code, unmeasurable adapters within a given suite) and always require reviewer sign-off.

### 25.1. What Happens If You Only Report Coverage Without Checking?

`jacoco:report` generates `index.html` and `jacoco.xml`, yet Maven exits 0 even with low coverage. Bind `jacoco:check`, set `minimum` limits, and set `haltOnFailure=true`.

### 25.2. What If the Check Gate Finds No Execution Data?

Some JaCoCo goals skip when no data file is found. Thus CI should verify `target/jacoco.exec`, Surefire/Failsafe XML, and coverage XML are **non-empty**, and parse counters if policy demands it. This acts as a **second line of defense**, not redundant with JaCoCo thresholds.

## 26. Choosing the Checkstyle Phase: `validate` or `verify`?

Two common options:
- Bind Checkstyle to `validate`: fails early before compile/tests, saving time when code style is wrong.
- Bind to `verify`: runs alongside final quality checks, letting compilation/test failures surface first if code does not compile.

The lab chooses `verify` because the exercise specifically asks to **attach quality gates to `verify`**. In large projects, style checks can run early in `validate`, or in a separate CI job that **remains a required check**. Do not move it earlier just to skip unit/ITs in other jobs.

### 26.1. Additional Static Analysis

Beyond Checkstyle, consider:
- SpotBugs: detects bug patterns in bytecode.
- PMD: static code rules.
- OWASP Dependency-Check or SCA scanners: known dependency vulnerabilities, with a database update policy.
- SonarQube/SonarCloud: external analysis and quality gates.
- License checks, API compatibility checks, reproducible build checks.

**Not every tool binds directly to `verify` like JaCoCo/Checkstyle.** If using external services/scan jobs, CI must wait for results and enforce required statuses. Avoid claiming "`mvn verify` guarantees zero vulnerabilities" merely because a static style checker is configured.

## 27. Ensuring CI Uses the Same Build Command and Configuration as Local

A common mismatch:
- Local runs `mvn clean verify` on JDK 17.
- CI runs `mvn test -DskipTests` on JDK 21.
- Release runs `mvn deploy` from a container with different plugin versions.
- The team still says "we tested the same pipeline."

Fix:
1. Pin Maven Wrapper or CI Maven distribution and plugin versions.
2. Print `mvn -version`, `java -version` in CI logs.
3. Standardize one QA gate command.
4. Disallow skip flags on required status checks.
5. Run on a clean checkout/build directory.
6. Separate dependency cache from generated outputs.
7. Define env/config cleanly via profiles/settings/CI variables.
8. With a JDK matrix, run gates on every supported JVM.
9. Verify JUnit reports per JDK/job rather than uploading to a shared path and overwriting.
10. Block publishing if any required job has not passed.

### 27.1. Maven Profiles Affecting Gates

If Failsafe/JaCoCo live inside `<profile id="quality">`, running `mvn verify` without `-Pquality` skips those gates. If **every `verify`** must enforce full checks, keep plugins in default `<build><plugins>` as in the lab, or enforce consistent profile activation in CI.

Never hide gates inside an opt-in profile while documenting that "running `mvn verify` is enough" when `-P...` is actually required.

## 28. Pipeline Bugs Easily Caught by Reading Back Reports

Even when CI prints `BUILD SUCCESS`, verify:

~~~text
Surefire tests:
  TaskReportTest      -> 4 tests, failures=0

Failsafe tests:
  TaskReportIT        -> 7 tests, failures=0

JaCoCo:
  agent data file     -> exists and non-empty
  HTML/XML report     -> exists and contains counters
  LINE gate           -> >= 0.80
  BRANCH gate         -> >= 0.60

Checkstyle:
  checker config      -> loaded from checkstyle.xml
  violations          -> 0 for configured rules

Enforcer:
  Maven version       -> within [3.9,4.0)
  Java version        -> >= 17

Build:
  project JAR         -> created
  Maven exit status   -> 0
~~~

These values are the **expected validation criteria of the lab**, not a report from a run actually executed in this environment.

### 28.1. Why Do Test Counts Matter?

If a developer deletes an integration test class, Failsafe may still discover 6 tests and pass. `failIfNoTests=true` does not detect losing individual tests. Report counts and quality policies help catch test-count drift when test counts are contracted.

Do not force every project to have 11 tests; that number applies specifically to the source provided in this lab.

## 29. Caution with `-T` and Tests Using Shared Resources

When Maven Reactor runs with `-T 2`, multiple modules can execute Surefire/Failsafe concurrently. Surefire/Failsafe thread safety alone does not make suites sharing ports or databases safe.

Practices:
- `@TempDir` for files.
- Dynamic ports; never hardcode 8080 across ITs.
- Separate containers/databases per module or per CI job.
- Isolate test namespaces/queues/topics using unique run IDs.
- Reliable cleanup leaving no orphaned servers between jobs.
- Avoid JUnit tests mutating unsynchronized JVM-wide static state.
- For JaCoCo, keep `.exec` output inside each module's `${project.build.directory}`.
- Aggregate reports after all modules finish.

Never share `target/` across two Maven processes running on the same checkout. `mvn clean` in job A can wipe outputs job B is reading, causing unrelated flakiness.

## 30. Troubleshooting When a Gate Fails Only in CI

### 30.1. Local Unit Tests Pass, CI Integration Tests Fail

Check the CI environment first: Java/Maven versions, filesystem permissions, locale, timezone, case sensitivity, network, test ports, external services, profiles, and test data. Run `mvn -version`, inspect `failsafe-summary.xml` and individual IT XMLs.

Never move a test from Failsafe to Surefire just to turn CI green. Changing phases does not fix integration bugs.

### 30.2. JaCoCo Does Not Write `jacoco.exec`

Check:
- Did `prepare-agent` run in `initialize`?
- Are tests forked (`forkCount>0`)?
- Do Surefire/Failsafe `argLine` entries include `@{argLine}`?
- Is a plugin/profile overriding `argLine`?
- Were tests skipped?
- Did the build terminate before test JVMs exited?
- Are parallel jobs sharing the same `target` path?

After fixing, run `mvn clean verify` and check data/report files. Never copy `.exec` from another machine to "fix" missing coverage.

### 30.3. Checkstyle Flags Errors in Tests That Local Did Not Report

The lab POM sets `includeTestSourceDirectory=true`. Verify local and CI use the same POM/profile, `checkstyle.xml` is checked out, source encoding/newline endings match, and Checkstyle Plugin version/ruleset are not overridden.

### 30.4. Maven Reports `No tests to run` in Failsafe

Check the `TaskReportIT` class, JUnit Jupiter engine dependency, test compilation, plugin include patterns, `failIfNoTests`, and Maven's goal execution plan. Do not assume "there are ITs" just because `@Test` appears in the IDE without checking Maven naming conventions.

### 30.5. Surefire Reports `tests=0` After Renaming Classes

Check `*Test`, `Test*`, `*Tests`, `*TestCase`, test engine, disabled tests, and Surefire `includes`. Inspect `target/surefire-reports` from a clean run. Do not remove `failIfNoTests` to mask a class discovery issue.

### 30.6. Coverage Fails After Adding a New Branch

Add tests with assertions covering the new business branch. If the branch is unreachable dead code, consider refactoring. If code is generated or untestable by design, document a reviewed exception with rationale rather than disabling the entire coverage gate.

### 30.7. `verify` Fails at Checkstyle Even Though Tests Passed

This is proper behavior: QA gates are layered. Inspect the rule/path/line violation and fix style. Do not use "unit+IT passed" as an excuse to drop a required static style gate chosen by the team.

### 30.8. `mvn integration-test` Exits 0 Despite IT Assertion Failures

Do not treat this as a bug. Failsafe records results and waits until `failsafe:verify` to fail the build so teardown can still run. Run `mvn verify` in CI.

### 30.9. CI Lacks JaCoCo XML Despite `BUILD SUCCESS`

Check agent/report goals, goal execution, missing `.exec`, and skip properties. Add artifact existence checks. Never mark the gate PASS without report/data proving coverage.

### 30.10. Re-running Maven Does Not Fix Flaky Tests

When a test flakes, logs should capture seed/data/inputs/resources. Pin timezone, locale, clock abstractions, network readiness, and test isolation. Infinite retries or `-DskipITs` only mask the issue.

## 31. POM Code Review Checklist

1. POM is version 4.0.0 compatible with Maven 3.9+.
2. Java baseline is 17; Maven/JDK versions match.
3. Compiler version is pinned and sets `maven.compiler.release`.
4. JUnit Jupiter dependency is in `test` scope.
5. Unit test classes match `*Test`.
6. IT classes match `*IT`.
7. Surefire version is pinned, bound via default lifecycle.
8. Failsafe binds both `integration-test` **and** `verify` goals.
9. Unit and IT `includes` do not overlap.
10. `failIfNoTests` is applied appropriately per module.
11. JaCoCo `prepare-agent` runs before tests.
12. Surefire/Failsafe fork and preserve the agent via `@{argLine}`.
13. JaCoCo data from both suites is collected/merged properly.
14. `jacoco:report` is bound to `verify`.
15. `jacoco:check` configures thresholds and `haltOnFailure=true`.
16. Checkstyle config file is checked out at the right path.
17. Checkstyle runs `check`, not merely report generation.
18. Checkstyle actually fails on violations.
19. Enforcer runs in `validate`.
20. Required CI commands contain no skip flags.
21. CI runs `mvn clean verify`, not just `test` or `package`.
22. Never use `-fn` or `continue-on-error` to swallow failures.
23. Surefire/Failsafe/JaCoCo/Checkstyle reports are retained.
24. CI verifies reports/data are present and non-empty.
25. Unit tests genuinely assert logic.
26. ITs exercise real boundaries, not just calling the same unit function.
27. ITs use test-only resources/credentials.
28. IT cleanup aligns with `post-integration-test`.
29. JUnit fixtures are isolated with `@TempDir`/dynamic ports.
30. `target`/JaCoCo exec files are not shared across CI jobs.
31. Coverage policy is transparent and suited to the domain.
32. Thresholds are not lowered to hide regressions.
33. CI profile activation is verified.
34. Multi-module parents do not misapply test gates to test-free aggregators.
35. JaCoCo aggregation uses a dedicated module/report if needed.
36. Plugin versions are upgraded with review and full `verify`.
37. Quality gates have owners and debugging runbooks.
38. Negative tests for unit/IT/style/coverage were verified in a sandbox.
39. Release jobs depend on required `verify` status.
40. Artifacts from builds that skipped or failed gates are never published.

## 32. Self-Check Questions

**Q1.** Does `mvn test` run Failsafe's integration tests?

**A:** No. Under the lab lifecycle, Failsafe runs in `integration-test` and `verify`, executed completely by `mvn verify`.

**Q2.** Why does Failsafe have both goals?

**A:** `integration-test` runs ITs and records results; `verify` decides pass/fail after allowing `post-integration-test` cleanup.

**Q3.** Is running `mvn integration-test` a reliable CI gate for ITs?

**A:** No. It stops before the teardown phase and `failsafe:verify`.

**Q4.** Which plugin runs `TaskReportTest.java` by default?

**A:** Surefire in the `test` phase.

**Q5.** Which plugin discovers `TaskReportIT.java` by default once its execution is configured?

**A:** Failsafe in the `integration-test` phase.

**Q6.** What does JaCoCo `prepare-agent` do?

**A:** Supplies the Java agent JVM argument for tests, defaulting to the Maven property `argLine` for jar projects.

**Q7.** Why is `@{argLine}` needed?

**A:** Surefire/Failsafe evaluate the property late when the goal runs, picking up the agent value set by JaCoCo in `initialize`.

**Q8.** Does `jacoco:report` fail automatically if coverage is 10%?

**A:** Not as a threshold gate. You need `jacoco:check` with rules/`minimum` and `haltOnFailure`.

**Q9.** What are `LINE=0.80` and `BRANCH=0.60`?

**A:** The bundle's minimum coverage thresholds in the lab: 80% lines and 60% branch outcomes.

**Q10.** Can Checkstyle XML replace tests?

**A:** No. It checks static rules like imports/tabs/newlines, not runtime behavior.

**Q11.** If an IT class is renamed so it no longer matches, how does `failIfNoTests=true` help?

**A:** It fails if Failsafe finds zero tests; it does not guarantee all expected tests remain.

**Q12.** Is `-DskipITs` appropriate for required `verify`?

**A:** No, because it skips an essential part of the quality gate.

**Q13.** Why should CI still check `jacoco.exec`/XML after `verify`?

**A:** Some goals skip when data is missing; confirm real coverage was collected and reports were generated.

**Q14.** If unit tests fail, did Checkstyle at `verify` definitely run?

**A:** No. Maven normally stops at the `test` phase before reaching `verify`.

**Q15.** How many tests does this lab contain?

**A:** 4 unit methods + 7 IT methods = 11 JUnit methods.

**Q16.** Are filesystem-based ITs genuinely integration tests?

**A:** Yes within the stated scope: testing parser/formatter integration with filesystem I/O. They do not prove database/HTTP integration.

**Q17.** What does `@TempDir` solve?

**A:** Creates an isolated temporary directory per test, avoiding working directory dependence and file collisions between tests.

**Q18.** Does `mvn package` producing a JAR prove Checkstyle/JaCoCo checks passed?

**A:** No. Those gates are bound to `verify`, after `package`.

**Q19.** Does a JaCoCo BUNDLE gate in one module automatically represent full Reactor coverage?

**A:** No. You need `report-aggregate` and an aggregate gate for multi-module projects if desired.

**Q20.** What defines a trustworthy `verify` gate?

**A:** Plugins are genuinely bound and executed, tests are not skipped, reports/thresholds are checked, builds fail on violations, and CI enforces the status check before merge/release.

## 33. Official Reference Documentation

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven Surefire Plugin — Overview](https://maven.apache.org/surefire/maven-surefire-plugin/)
- [Apache Maven Surefire Plugin — Inclusions and Exclusions](https://maven.apache.org/surefire/maven-surefire-plugin/examples/inclusion-exclusion.html)
- [Apache Maven Failsafe Plugin — Overview](https://maven.apache.org/surefire/maven-failsafe-plugin/)
- [Apache Maven Failsafe Plugin — Usage](https://maven.apache.org/surefire/maven-failsafe-plugin/usage.html)
- [Apache Maven Failsafe Plugin — Integration-test Goal](https://maven.apache.org/surefire/maven-failsafe-plugin/integration-test-mojo.html)
- [Apache Maven Failsafe Plugin — Verify Goal](https://maven.apache.org/surefire/maven-failsafe-plugin/verify-mojo.html)
- [JaCoCo — Official Releases](https://www.jacoco.org/jacoco/)
- [JaCoCo — Maven Prepare Agent](https://www.jacoco.org/jacoco/trunk/doc/prepare-agent-mojo.html)
- [JaCoCo — Maven Report](https://www.jacoco.org/jacoco/trunk/doc/report-mojo.html)
- [JaCoCo — Maven Check](https://www.jacoco.org/jacoco/trunk/doc/check-mojo.html)
- [JaCoCo — Report Aggregate](https://www.jacoco.org/jacoco/trunk/doc/report-aggregate-mojo.html)
- [Apache Maven Checkstyle Plugin — Usage](https://maven.apache.org/plugins/maven-checkstyle-plugin/usage.html)
- [Apache Maven Checkstyle Plugin — Check Goal](https://maven.apache.org/plugins/maven-checkstyle-plugin/check-mojo.html)
- [Checkstyle — Configuration Modules](https://checkstyle.org/config)
- [Apache Maven Enforcer Plugin — Require Maven Version](https://maven.apache.org/enforcer/enforcer-rules/requireMavenVersion.html)
- [Apache Maven Enforcer Plugin — Require Java Version](https://maven.apache.org/enforcer/enforcer-rules/requireJavaVersion.html)
- [JUnit 5 — User Guide](https://docs.junit.org/5.11.4/user-guide/)
- [GitHub Actions — Setup Java](https://github.com/actions/setup-java)
