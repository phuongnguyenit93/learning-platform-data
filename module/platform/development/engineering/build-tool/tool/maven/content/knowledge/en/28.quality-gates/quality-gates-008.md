# Binding Quality Gates into the Maven Lifecycle Before `install` or `deploy`

In a Java project built with Maven, a **quality gate** is a condition a build must satisfy before being deemed good enough to enter a repository or deployment environment. Examples include a valid toolchain, clean compilation, passing unit and integration tests, minimum test coverage, and zero style violations.

What matters is not just **having checking tools**, but **binding the right tool goals to a Maven lifecycle phase**, configuring the tools to **actually fail the build** when criteria are missed, and invoking the right **lifecycle phase**.

In Maven 3's default lifecycle:

```text
validate
   |
initialize
   |
compile -> test-compile -> test             (unit tests)
   |
package                                  (build JAR)
   |
pre-integration-test -> integration-test (integration tests)
   |
post-integration-test                    (environment teardown)
   |
verify                                   (check results / gates)
   |
install                                  (write to local Maven repository)
   |
deploy                                   (push to remote Maven repository)
```

The diagram omits several intermediate phases to highlight key checkpoints. If a goal bound to `validate`, `test`, or `verify` **returns an error and Maven is not configured to ignore failures**, invoking `mvn install` / `mvn deploy` will never reach the artifact publication step for that module.

**Do not confuse** `mvn deploy` (invoking the **lifecycle phase** `deploy`) with `mvn deploy:deploy` (invoking **a plugin goal directly**). A direct plugin goal **does not automatically run** all gates from earlier phases; publishing workflows must use proper entrypoints and enforce publication permissions.

This lesson walks through designing multi-layered quality gates, practicing **Java 17 + Maven 3.9** with Enforcer, Surefire, Failsafe, JaCoCo, and Checkstyle, intentionally triggering failures at each gate to observe why `install`/`deploy` get blocked, and scaling the pattern to multi-module reactors and CI/CD.

## 1. What Is a Quality Gate, and How Does It Differ from a Report?

A **quality check** is a measurement or inspection; a **quality gate** is the **PASS/FAIL** decision policy based on that result. For example:

| Layer | Tool / Goal | What Does It Check? | Common Phase |
| --- | --- | --- | --- |
| Toolchain & build policy | Enforcer `enforcer:enforce` | Maven/JDK versions, artifact/config constraints | `validate` |
| Code compilation | Compiler `compiler:compile`, `testCompile` | Valid Java main/test source compilation | `compile`, `test-compile` |
| Unit tests | Surefire `surefire:test` | Unit test methods and assertions | `test` |
| Integration testing | Failsafe `failsafe:integration-test` | Integration test scenarios | `integration-test` |
| IT verdict evaluation | Failsafe `failsafe:verify` | Summary of integration test outcomes | `verify` |
| Coverage | JaCoCo `jacoco:report` + **`jacoco:check`** | Measures and enforces coverage thresholds | `verify` |
| Style | Checkstyle **`checkstyle:check`** | Violations of project-selected style rules | `verify` |
| Advanced static analysis | Appropriate PMD/SpotBugs goals | Static analysis rules | `verify` or suitable phase |
| External gates | SonarQube / CI approval / scans | Quality profiles, security, release policies | Maven goal plus CI gate |

Distinguish easily confused goals:

- `jacoco:prepare-agent` only prepares the Java agent to measure coverage; **it does not decide coverage PASS/FAIL**.
- `jacoco:report` generates reports; **it does not enforce minimums**.
- `jacoco:check` evaluates rules; `haltOnFailure=true` by default in JaCoCo configuration.
- `checkstyle:checkstyle` primarily generates reports; `checkstyle:check` evaluates violations and can fail the build.
- `failsafe:integration-test` runs tests and writes a summary; `failsafe:verify` processes test failures under deferred failure design.
- A dashboard showing "coverage 42%" **is not a gate** unless backed by a blocking rule.
- A CI job that merely uploads XML reports and exits `0` despite test failures is **not a trustworthy quality gate**.

Therefore every check needs all three ingredients: **executed**, **evaluated against criteria**, and **authorized to block publication**.

## 2. How Does the Maven Lifecycle Guarantee Ordering?

Maven has three primary lifecycles: `clean`, `default`, and `site`. `install` and `deploy` are phases in the **default lifecycle**, positioned **after** `verify`.

For a standard Java JAR project:

```bash
mvn -B -ntp clean verify
```

runs `clean`, then the default lifecycle through `verify`. It does not automatically `install` or `deploy`.

```bash
mvn -B -ntp clean install
```

runs through `install`, meaning it **includes `verify` beforehand**.

```bash
mvn -B -ntp clean deploy
```

runs through `deploy`, meaning by default flow it includes `verify` and `install` before deploying.

**One invocation targeting a later lifecycle phase includes all prior phases**; you do not need to run `mvn verify` followed by `mvn install` just for Maven to "remember" verification in a simple build. In CI, however, separating test jobs from publish jobs can still be wise to ensure all modules and approvals pass and release credentials exist only in authorized jobs.

### 2.1. An Important Caveat About `clean`

`mvn clean verify` invokes **two lifecycles**: the `clean` goal/phase of the `clean` lifecycle and the `verify` phase of the `default` lifecycle. `clean` is not a phase sitting between `validate` and `compile`.

Running `mvn verify` alone does not wipe an old `target` directory; to prevent stale test reports or coverage data from distorting evaluation, use a clean workspace or `mvn clean verify` per policy. Be careful never to delete paths outside the workspace when writing custom clean scripts.

### 2.2. Plugin Goals Do Not Run Automatically Just Because You Declare a Version

Declaring:

```xml
<plugin>
    <groupId>org.jacoco</groupId>
    <artifactId>jacoco-maven-plugin</artifactId>
    <version>0.8.14</version>
</plugin>
```

only specifies the plugin artifact and version. For JaCoCo to join the lifecycle and **block builds on thresholds**, you must bind its goals via `<executions>`.

Likewise, placing Checkstyle/SpotBugs only under `<reporting>` does not make `mvn install` fail when style or bug checks fail. For a gate in the **default lifecycle**, configure executions under `<build><plugins>` or an equivalent CI gate contract.

### 2.3. Why Not Stop at `integration-test`?

In Maven 3, `mvn integration-test` stops **before `post-integration-test` and `verify`**. The integration environment may remain uncleaned, and Failsafe has not evaluated the final summary yet. Use `mvn verify` as the normal endpoint for integration testing, especially when setting up and tearing down databases, containers, or HTTP services. Check this carefully when migrating to Maven 4, as lifecycle behavior includes updates.

## 3. Placing Gates Early or Late?

Not every rule belongs in `validate`. A practical placement guide:

| Phase | Suitable Gate | Why? |
| --- | --- | --- |
| `validate` | Enforcer: Maven/JDK, simple policies | Needs no compilation; fails fast and cheaply |
| `test` | Surefire unit tests | Test classes are compiled |
| `integration-test` | Failsafe runs ITs | Artifact is packaged, IT environment prepared |
| `post-integration-test` | Teardown | Cleans environment even if assertions failed |
| `verify` | Failsafe verify, coverage check, style/static analysis gates | Test data and packaged artifact are ready |
| `install` | Do not place gates later than before local install | Artifact would already be written to local repo |
| `deploy` | Avoid placing gates *only* here if they can block earlier | Remote artifacts may already be published from earlier modules |

Binding checks to `verify` ensures they run before `install` and `deploy` when invoking **lifecycle phases**. However, `mvn test` or `mvn package` **never reaches `verify`**, so a `BUILD SUCCESS` at `test` or `package` is never evidence that full release gates passed.

## 4. Java 17 Lab: Enforcer, Tests, Coverage, and Checkstyle Gates

The lab builds a small Java service:
- `GreetingService` formats greetings and reads names from a UTF-8 file.
- `App` provides a Java `main()` printing deterministic output.
- `GreetingServiceTest` contains three unit tests, run by Surefire at `test`.
- `GreetingServiceIT` contains one integration test using the filesystem and `@TempDir`, run by Failsafe at `integration-test`.
- **Enforcer** blocks unsupported JDK/Maven versions at `validate`.
- **JaCoCo** measures coverage in test forks and blocks when below `60% instruction coverage` at `verify`.
- **Checkstyle** blocks tab characters or wildcard imports via a minimal ruleset, also at `verify`.

**Declared illustrative versions**: Maven 3.9+, JDK 17+, Maven Enforcer Plugin 3.6.2, Maven Compiler Plugin 3.14.1, Maven Surefire/Failsafe 3.6.1, JaCoCo 0.8.14, Maven Checkstyle Plugin 3.6.0, JUnit Jupiter 5.11.4. These are not claimed to always be the latest; production projects should review release notes and Java/Maven compatibility.

### 4.1. Prerequisites and Directory Layout

Required:
- `java`/`javac` from JDK 17+; Maven **3.9.x** per the lab's Enforcer rule.
- Network/Maven mirror access to fetch plugins and JUnit if not cached locally.
- Write permissions to project `target` and the local Maven repository.
- No Docker, database, cloud credentials, or remote Maven repository needed to run this lab.
- **Do not run `mvn deploy` in this lab** without an authorized release target and `distributionManagement`; the goal is to observe how publication gets blocked.

File tree:

```text
quality-gates-lab/
├── pom.xml
├── checkstyle.xml
└── src/
    ├── main/java/dev/training/quality/
    │   ├── GreetingService.java
    │   └── App.java
    └── test/java/dev/training/quality/
        ├── GreetingServiceTest.java
        └── GreetingServiceIT.java
```

Linux/macOS:

```bash
mkdir -p quality-gates-lab/src/main/java/dev/training/quality
mkdir -p quality-gates-lab/src/test/java/dev/training/quality
cd quality-gates-lab
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path "quality-gates-lab/src/main/java/dev/training/quality" | Out-Null
New-Item -ItemType Directory -Force -Path "quality-gates-lab/src/test/java/dev/training/quality" | Out-Null
Set-Location quality-gates-lab
```

Subsequent commands assume you are in the `quality-gates-lab` root. Write **the full contents of each file** below to its exact path before building.

## 5. Complete POM with Quality Gates

File **`pom.xml`**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.training.quality</groupId>
    <artifactId>quality-gates-lab</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <junit.version>5.11.4</junit.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>${junit.version}</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <!-- Gate 1: toolchain policy at validate -->
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-enforcer-plugin</artifactId>
                <version>3.6.2</version>
                <executions>
                    <execution>
                        <id>require-supported-toolchain</id>
                        <phase>validate</phase>
                        <goals>
                            <goal>enforce</goal>
                        </goals>
                        <configuration>
                            <rules>
                                <requireMavenVersion>
                                    <version>[3.9.0,4.0.0)</version>
                                </requireMavenVersion>
                                <requireJavaVersion>
                                    <version>[17,)</version>
                                </requireJavaVersion>
                            </rules>
                            <fail>true</fail>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>

            <!-- Surefire uses the jar lifecycle binding at test -->
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.6.1</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>

            <!-- Gate 2: run IT and evaluate the result at verify -->
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.6.1</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                </configuration>
                <executions>
                    <execution>
                        <id>run-and-verify-integration-tests</id>
                        <goals>
                            <goal>integration-test</goal>
                            <goal>verify</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>

            <!-- Gate 3: collect coverage, then verify threshold -->
            <plugin>
                <groupId>org.jacoco</groupId>
                <artifactId>jacoco-maven-plugin</artifactId>
                <version>0.8.14</version>
                <executions>
                    <execution>
                        <id>attach-agent</id>
                        <goals>
                            <goal>prepare-agent</goal>
                        </goals>
                    </execution>
                    <execution>
                        <id>enforce-coverage</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>report</goal>
                            <goal>check</goal>
                        </goals>
                        <configuration>
                            <rules>
                                <rule>
                                    <element>BUNDLE</element>
                                    <limits>
                                        <limit>
                                            <counter>INSTRUCTION</counter>
                                            <value>COVEREDRATIO</value>
                                            <minimum>0.60</minimum>
                                        </limit>
                                    </limits>
                                </rule>
                            </rules>
                            <haltOnFailure>true</haltOnFailure>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <!-- Gate 4: style validation at verify -->
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-checkstyle-plugin</artifactId>
                <version>3.6.0</version>
                <configuration>
                    <configLocation>checkstyle.xml</configLocation>
                    <includeTestSourceDirectory>true</includeTestSourceDirectory>
                    <consoleOutput>true</consoleOutput>
                    <failOnViolation>true</failOnViolation>
                </configuration>
                <executions>
                    <execution>
                        <id>enforce-style</id>
                        <phase>verify</phase>
                        <goals>
                            <goal>check</goal>
                        </goals>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
```

**How to read this configuration:**

1. Enforcer `enforce` at `validate`: the Maven process must use **Maven 3.9.x** (range `[3.9.0,4.0.0)`) and **JDK 17+**. Maven 4 is **intentionally** excluded because this lesson validates Maven 3 lifecycle behavior.
2. Compiler pins its version and compiles Java 17.
3. Surefire runs at `test` via the default `jar` lifecycle binding; `failIfNoTests=true` because this lab **knows** unit tests exist.
4. Failsafe binds **both goals**; `integration-test` and `verify` have matching default phases. `failIfNoTests=true` because this lab **knows** an IT exists.
5. JaCoCo `prepare-agent` runs at `initialize` by default and populates `argLine` for test runner JVMs; `report` and `check` run at `verify` with a `60%` bundle-wide **instruction coverage** threshold.
6. Checkstyle `check` binds to `verify`, using the project's `checkstyle.xml`; `failOnViolation=true` turns violations into build failures.
7. There is no custom `install`/`deploy` goal override. When calling `install` or `deploy` lifecycle phases, Maven passes through all gates first.

**These rules are learning examples, not mandatory quality policies for every project.** For production projects, pick thresholds from baselines/architecture, expand security checks, and validate Maven plugin/JDK compatibility.

### 5.1. JaCoCo Agent and `argLine`

When JaCoCo runs `prepare-agent`, it sets the `argLine` property for Surefire/Failsafe. The lab **does not override `<argLine>`** on the test plugins, because overwriting it without preserving the JaCoCo agent causes coverage files to disappear.

When a project needs extra JVM arguments, JaCoCo documentation recommends late property evaluation:

```xml
<configuration>
    <argLine>@{argLine} -Dfile.encoding=UTF-8</argLine>
</configuration>
```

This is an **optional snippet** for Surefire/Failsafe when needed, **not a required change for the lab**. With late property evaluation, define an empty fallback property in case JaCoCo is skipped so the JVM does not receive literal `@{argLine}`. Never attach the same agent twice via both JaCoCo config and manual JVM flags.

### 5.2. Why Bind Checkstyle to `verify` Instead of `validate`?

Checkstyle can bind to `validate`, yet if source does not compile cleanly yet, parser/style errors can create noise alongside compiler diagnostics. In this lab, Checkstyle runs at `verify` so learners see gate separation after compile/test. In real CI, style checks can run earlier to fail fast, provided plugin dependencies and error clarity are acceptable.

### 5.3. Why Place `failIfNoTests` Only in the Lab?

In a reactor, `pom` modules or modules without valid unit/IT tests exist. Applying `failIfNoTests=true` unconditionally to every module would cause aggregators or test-free libraries to fail needlessly. Scope policies by module or profile and enforce tests where genuinely expected, rather than copying this flag blindly into a parent POM.

## 6. Minimal Checkstyle Rules: `checkstyle.xml`

File **`checkstyle.xml`** at project root:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE module PUBLIC
    "-//Checkstyle//DTD Checkstyle Configuration 1.3//EN"
    "https://checkstyle.org/dtds/configuration_1_3.dtd">
<module name="Checker">
    <property name="charset" value="UTF-8"/>
    <module name="FileTabCharacter"/>
    <module name="TreeWalker">
        <module name="AvoidStarImport"/>
    </module>
</module>
```

This is a **runnable** configuration for basic rules:
- `FileTabCharacter` forbids tab characters in Java sources.
- `AvoidStarImport` forbids wildcard imports like `import java.util.*;`.
- `includeTestSourceDirectory=true` in the plugin applies rules to test sources as well, matching lab expectations.
- When there are zero violations, `checkstyle:check` lets the build proceed.

**Demo limitation:** these two rules **do not form a comprehensive style guide**. Production projects can use custom rulesets, Google/Sun checks, or dedicated check profiles, provided rules are tested and IDE/formatter settings are aligned so developers are not blocked by unclear requirements.

## 7. Lab Java Sources and Stdout

### 7.1. `GreetingService.java`

File **`src/main/java/dev/training/quality/GreetingService.java`**:

```java
package dev.training.quality;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class GreetingService {

    public String greet(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return "Hello, " + name.strip() + "!";
    }

    public String greetFromFile(Path path) throws IOException {
        return greet(Files.readString(path, StandardCharsets.UTF_8));
    }
}
```

`GreetingService` has two small responsibilities to illustrate gates:
- `greet` handles pure logic and invalid-input guards.
- `greetFromFile` combines filesystem I/O with formatting logic, enabling minimal integration testing via Java I/O.

### 7.2. `App.java`

File **`src/main/java/dev/training/quality/App.java`**:

```java
package dev.training.quality;

public final class App {

    private App() {
    }

    public static void main(String[] args) {
        GreetingService service = new GreetingService();
        System.out.println(service.greet("Maven"));
    }
}
```

After compiling, run:

```bash
java -cp target/classes dev.training.quality.App
```

**Exact Java stdout:**

```text
Hello, Maven!
```

This is the Java application's stdout. Output from `mvn clean verify` includes plugin logs and reports and should not be equated with this single line.

### 7.3. `GreetingServiceTest.java` — Unit Tests

File **`src/test/java/dev/training/quality/GreetingServiceTest.java`**:

```java
package dev.training.quality;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreetingServiceTest {

    private final GreetingService service = new GreetingService();

    @Test
    void normalizesName() {
        assertEquals("Hello, Maven!", service.greet("  Maven  "));
    }

    @Test
    void rejectsBlankInput() {
        assertThrows(IllegalArgumentException.class,
            () -> service.greet("   "));
    }

    @Test
    void rejectsNullInput() {
        assertThrows(IllegalArgumentException.class,
            () -> service.greet(null));
    }
}
```

Surefire selects `*Test` classes by default. The lab has **3 JUnit Jupiter unit tests** in `test`. Expected passing cases:
- Whitespace-padded input -> trimmed and greeted.
- Blank-only input -> throws exception.
- Null input -> throws exception.

### 7.4. `GreetingServiceIT.java` — Integration Test

File **`src/test/java/dev/training/quality/GreetingServiceIT.java`**:

```java
package dev.training.quality;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class GreetingServiceIT {

    @TempDir
    Path temporaryDirectory;

    @Test
    void readsTemporaryFileAndGreets() throws IOException {
        Path input = temporaryDirectory.resolve("name.txt");
        Files.writeString(input, "Maven", StandardCharsets.UTF_8);

        assertTrue(Files.isRegularFile(input));
        GreetingService service = new GreetingService();
        assertEquals("Hello, Maven!", service.greetFromFile(input));
    }
}
```

Failsafe discovers `*IT` by default, so this class runs at `integration-test` when the goals are bound. `@TempDir` is provided by JUnit Jupiter without requiring an external Maven setup plugin. Real filesystem I/O is used, giving a minimal integration check between application code and I/O.

The lab has **1 integration test**. In real systems, this could be replaced with DB/HTTP/container scenarios with setup/teardown bound to `pre-integration-test`/`post-integration-test`. For external resources, also add CI-level fallback cleanup because infrastructure failures or CI cancellations are not handled by Failsafe the way normal assertion failures are.

## 8. Running the Baseline and Inspecting Gates

From the lab root:

```bash
mvn -version
mvn -B -ntp clean verify
```

When JDK/Maven and dependencies are valid, the expected flow is:

1. Maven Clean deletes stale `target`.
2. Enforcer verifies `requireMavenVersion` and `requireJavaVersion` at `validate`.
3. JaCoCo `prepare-agent` at `initialize` sets the agent property for the forked test JVM.
4. Compiler compiles `GreetingService`/`App` and test sources.
5. Surefire runs **3 unit tests**, skipping `GreetingServiceIT` because its name matches Failsafe.
6. JAR Plugin builds `target/quality-gates-lab-1.0.0.jar` at `package`.
7. Failsafe runs **1 integration test**, writing `target/failsafe-reports` and summary.
8. Failsafe `verify` evaluates integration test results.
9. JaCoCo generates coverage reports and checks **INSTRUCTION COVEREDRATIO >= 0.60**.
10. Checkstyle checks tabs/wildcard imports and reports violations if any.
11. If all goals succeed, Maven finishes with `BUILD SUCCESS` at `verify`, **without installing or deploying**.

**Expected test counts:**

```text
Surefire:  Tests run: 3, Failures: 0, Errors: 0, Skipped: 0
Failsafe:  Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
```

This is an **expected summary**, not verbatim Maven stdout. Real Maven logs include `[INFO]`, timings, file counts, and varying version details.

**Gate evidence:**
- `target/surefire-reports/` for the 3 unit tests.
- `target/failsafe-reports/` and `failsafe-summary.xml` for the integration test.
- `target/jacoco.exec` and `target/site/jacoco/index.html` for coverage data and reports.
- `target/checkstyle-result.xml` per default Checkstyle plugin output configuration.
- Goals `enforcer:enforce`, `failsafe:verify`, `jacoco:check`, and `checkstyle:check` in Maven logs.
- Exit code of `mvn clean verify` is **0** on success, **nonzero** when any gate fails.

### 8.1. Do Not Hardcode an Exact Coverage Percentage for an Unexecuted Build

The lab intentionally verifies a **60%** threshold rather than claiming a decimal-exact JaCoCo percentage before running on a specific machine. JaCoCo measures executed bytecode instructions, not simply "passing tests divided by total tests." For instance, `App.main` is never called by tests, so 100% coverage across every class is not expected.

**If JaCoCo fails to produce `jacoco.exec`**, `jacoco:report` may skip due to missing execution data. Never treat a missing HTML report as a coverage PASS; inspect JaCoCo goal logs and missing-data policies. For release gates, use clean workspaces and inspect actual report/coverage artifacts.

### 8.2. Checking Compilation and Stdout Without a Remote Repository

After `mvn clean verify` succeeds:

```bash
java -cp target/classes dev.training.quality.App
```

Output:

```text
Hello, Maven!
```

The project depends only on the JDK at runtime, with JUnit in `test` scope; no test JARs or JUnit need to be on the main classpath. Use `java -cp` because the lab JAR does not configure a `Main-Class` manifest entry; `java -jar target/quality-gates-lab-1.0.0.jar` will not run by default.

## 9. Proving Quality Gates Block `install`

The central takeaway: a gate only matters if failing it stops Maven before `install`/`deploy`. Test **one failure at a time on a restorable copy of the lab**, running `mvn clean install` to observe.

### 9.1. Triggering a Unit Test Failure

In `GreetingServiceTest.java`, replace:

```java
assertEquals("Hello, Maven!", service.greet("  Maven  "));
```

with:

```java
assertEquals("Hello, Java!", service.greet("  Maven  "));
```

This is a **single-line replacement inside the method**, not a standalone Java file. Running:

```bash
mvn -B -ntp clean install
```

causes Surefire to detect the expected/actual mismatch at `test`. Maven stops before `package`/`verify`/`install`, so this build's artifact **is not installed by that invocation**.

**Note:** the local repository might still hold a `1.0.0` JAR from an earlier `install`; seeing that file **does not mean the failed build installed anything**. Check Maven logs, exit codes, and timestamps in an isolated test environment to verify what happened in that run.

Restore the original assertion afterward.

### 9.2. Triggering an Integration Test Failure

In `GreetingServiceIT.java`, change the expected value:

```java
assertEquals("Hello, Java!", service.greetFromFile(input));
```

Run:

```bash
mvn -B -ntp clean install
```

Unit tests pass; Failsafe runs `*IT` and records **1 assertion failure**. Normally Failsafe does not fail the build immediately during `integration-test`, letting Maven execute `post-integration-test`; then `failsafe:verify` marks the build failed. Because `verify` failed, `install` **is never reached** in that invocation.

Do not overstate that `post-integration-test` will **always** run if the test fork crashes, Maven is killed, or setup/plugin resolution fails. Deferred failure applies to normal test outcomes, not a universal `try/finally` for every crash.

Restore the original assertion.

### 9.3. Triggering a Coverage Failure

Change the threshold in `pom.xml`:

```xml
<minimum>1.00</minimum>
```

This edits **one element** inside JaCoCo `<rules>`, not the full plugin block. Since the lab never invokes `App.main` in tests, 100% instruction coverage across **every production class** is unattainable, so `jacoco:check` fails the rule at `verify`.

Run:

```bash
mvn -B -ntp clean install
```

Expected effect: unit + IT pass, JaCoCo reports are generated if test forks collected data, yet `jacoco:check` fails the build because the threshold is too high. `install` never runs for that module.

Restore `<minimum>0.60</minimum>` and re-run the baseline.

### 9.4. Triggering a Checkstyle Failure

Add a wildcard import to `GreetingService.java`:

```java
import java.util.*;
```

This is a single import placed with the file's other imports, **not a standalone Java file**. The Java compiler normally accepts this unused wildcard import, yet Checkstyle's `AvoidStarImport` catches it. With `failOnViolation=true` bound at `verify`, the build fails before `install`.

Run:

```bash
mvn -B -ntp clean install
```

Remove the illustrative import and rebuild. Avoid inducing Checkstyle failures with uncompilable code: the compiler gate would block the build before Checkstyle ever runs.

### 9.5. Triggering a Toolchain Policy Failure

If the Maven process uses a Maven version outside `[3.9.0,4.0.0)` or a JDK below 17, Enforcer rejects it at `validate` provided the plugin can load and run. Do not downgrade your workstation JDK just to test; inspect the rule and logs. If a toolchain is too old to load the plugin, a **plugin compatibility error** may appear before Enforcer runs — still a failure, though from a different root cause.

### 9.6. Summary Table of Experiments

| Experiment | Expected Gate | Failing Phase | Effect on `mvn clean install` |
| --- | --- | --- | --- |
| Wrong unit test assertion | Surefire | `test` | Never reaches `install` |
| Wrong integration test assertion | Failsafe `verify` | `verify` | Never reaches `install` |
| Minimum coverage 100% | JaCoCo `check` | `verify` | Never reaches `install` |
| Wildcard import | Checkstyle `check` | `verify` | Never reaches `install` |
| Maven/JDK outside policy | Enforcer | `validate` | Never reaches `install` |
| Clean baseline | No gate fails | Completes `install` | Installs into local repo |

**Remember that `mvn install` writes to the local Maven repository, not a remote repository.** In this lab, you neither need nor should run `mvn deploy` against any real repository just to observe gates.

## 10. A Crucial Rule: Phase Commands vs. Goal Commands Differ

The following commands are **not equivalent**:

| Command | Mechanism | Runs Prior Phases/Gates? |
| --- | --- | --- |
| `mvn clean verify` | Clean + default lifecycle through `verify` | **Yes**, passes `validate`/`test`/`package`/`verify` |
| `mvn clean install` | Clean + default lifecycle through `install` | **Yes**, includes `verify` before `install` |
| `mvn clean deploy` | Clean + default lifecycle through `deploy` | **Yes**, includes `verify` and `install` |
| `mvn install:install` | Invokes **install plugin goal directly** | **No guarantee** earlier phases ran |
| `mvn deploy:deploy` | Invokes **deploy plugin goal directly** | **No guarantee** earlier phases ran |
| `mvn test` | Default lifecycle through `test` | **Skips** `verify` gates |
| `mvn package` | Default lifecycle through `package` | **Skips** `verify` gates |
| `mvn integration-test` (Maven 3) | Default lifecycle through `integration-test` | **Stops before** `post-IT`/`verify` |

This matters when reviewing shell scripts or CI pipelines: a pipeline containing `mvn deploy:deploy` cannot be assumed to have passed quality gates simply because the goal name says "deploy."

**Recommended policy:** CI release jobs should invoke approved Maven lifecycle entrypoints and separate deployment permissions from build/test permissions. When using custom plugin goals or artifact upload scripts, verify pipeline-level quality gates explicitly before uploading rather than trusting the POM alone.

## 11. Why Is Failsafe `verify` Needed Alongside `integration-test`?

A project with a server or database container:
- `pre-integration-test`: start service/container.
- `integration-test`: Failsafe runs tests.
- `post-integration-test`: stop service/container, clean up resources.
- `verify`: Failsafe reads the summary XML and fails the build if IT results failed.

Failsafe config in the lab:

```xml
<executions>
    <execution>
        <id>run-and-verify-integration-tests</id>
        <goals>
            <goal>integration-test</goal>
            <goal>verify</goal>
        </goals>
    </execution>
</executions>
```

Both goals have matching default phases. **Never bind only `integration-test` expecting assertion failures to fail `mvn install`** without the `verify` goal, because Failsafe is designed to defer build failure.

For infrastructure exceptions:
- A setup goal may fail before tests start.
- The JVM fork may crash.
- A CI timeout or cancellation may terminate the process.
- Post-IT teardown may fail.
- `verify` may not receive a valid summary.

Therefore, with external resources like Docker or test databases, add **CI-level fallback cleanup** configured to run even when jobs fail or cancel, along with isolated environments and cloud resource TTLs.

## 12. Test Coverage: Metrics vs. Policy

Some JaCoCo counters:
- `INSTRUCTION`: bytecode instructions executed/missed.
- `LINE`: line coverage when debug line info is present.
- `BRANCH`: conditional branches.
- `METHOD`, `CLASS`, `COMPLEXITY`: additional JaCoCo perspectives.

Some value types:
- `COVEREDRATIO`: ratio of covered items.
- `MISSEDRATIO`: ratio of missed items.
- `MISSEDCOUNT`/`COVEREDCOUNT`: item counts.

Lab rule:

```xml
<rules>
    <rule>
        <element>BUNDLE</element>
        <limits>
            <limit>
                <counter>INSTRUCTION</counter>
                <value>COVEREDRATIO</value>
                <minimum>0.60</minimum>
            </limit>
        </limits>
    </rule>
</rules>
```

This is a **snippet inside JaCoCo `check` configuration**, not a full POM. `element=BUNDLE` applies the rule to the module's overall bundle. It does not automatically require 60% per class: to check individual classes, use `element=CLASS` with appropriate excludes and rules.

### 12.1. Why Reports Alone Are Not Enough

`jacoco:report` generates HTML/XML when data exists, yet without `jacoco:check` enforcing a threshold and halting on failure, Maven builds succeed even at very low coverage. Thus:
- **Report** supports human inspection.
- **Check** enforces the quality gate.
- **CI** decides whether publishing is permitted once checks pass.

### 12.2. Missing Execution Data

JaCoCo `prepare-agent` is not magic if the test runner:
- Does not fork a JVM properly.
- Overwrites `argLine`, losing the Java agent.
- Skips tests.
- Crashes before flushing `jacoco.exec`.
- Fails to execute expected test sources or production classes.

Without execution data, report/check goals can skip or report missing files. **Never accept `BUILD SUCCESS` accompanied by `Skipping JaCoCo execution due to missing execution data file` as evidence that coverage policy passed.** When coverage is a release requirement, CI must verify valid report/exec data and enforce missing-data policies outside the check rule itself.

### 12.3. Unit Test vs. Integration Test Coverage

In the lab, JaCoCo's agent uses the shared `argLine` property so both Surefire and Failsafe write to the configured data file. In real projects running standalone forked JVMs or service containers, the test fork's JaCoCo agent **does not automatically measure** external out-of-process server/client JVMs. You may need `prepare-agent-integration`, separate data files, `merge`, `report-integration`, or an agent on the service JVM depending on architecture.

Do not assume "integration tests ran" means "service container coverage was measured." Inspect actual JaCoCo reports and classloader/process boundaries.

## 13. Static Analysis Gates and Tools Outside Maven

### 13.1. Checkstyle

The `checkstyle:check` goal can fail the build on violations. When configured inside `<build><plugins>` at `verify`, it blocks `install`/`deploy`. **Configuring `checkstyle:checkstyle` solely for HTML reports does not carry the same failure contract.**

### 13.2. PMD and SpotBugs

Static analysis tools split goals for **generating reports** from goals for **checking/failing**. Classic examples:
- Maven PMD Plugin: `pmd:check` after `pmd:pmd` analysis (the plugin invokes analysis per goal semantics).
- SpotBugs Maven Plugin: `spotbugs:check` evaluates findings, requiring configuration per tool docs and version.

These are **extension options**, not dependencies in the runnable lab. Before binding them, verify:
- Does the goal require compiled classes or only sources?
- Is the plugin version compatible with your Maven/JDK?
- What are the severity thresholds and baseline exclusions?
- Does the build pass silently if a report is missing?
- Are there false positives in generated sources or tests?

### 13.3. SonarQube or External Quality Gates

A Maven goal uploading analysis to SonarQube **does not guarantee** the external server finished evaluating and did not return **quality gate FAILED** before deployment begins. To block publishing via an external gate, CI must **wait for and query the status from the analysis server** using the tool's current integration/parameters, failing the pipeline if unmet.

Never equate "analysis upload succeeded" with "quality gate PASS." The same applies to asynchronous security scanners, approval workflows, and license checks.

## 14. Skip/Ignore Options That Can Neutralize Quality Gates

The following flags are **build control switches**, not evidence that quality criteria passed:

| Flag / Option | Typical Impact | Risk |
| --- | --- | --- |
| `-DskipTests` | Surefire 3.6.1 skips running unit tests | Build succeeds with no unit test results |
| `-DskipITs` | Failsafe 3.6.1 skips running integration tests | Build succeeds without running ITs |
| `-Dmaven.test.skip=true` | Compiler/Surefire/Failsafe may skip test compilation/execution | Can disable nearly the entire test gate |
| `-Denforcer.skip` | Skips Enforcer rules | Toolchain/dependency policies no longer enforced |
| `-Dcheckstyle.skip` | Skips Checkstyle analysis/check | Style gate disabled |
| `-Djacoco.skip` | Skips JaCoCo agent/report/check | Coverage neither measured nor checked |
| `-Djacoco.haltOnFailure=false` | Makes JaCoCo warn instead of failing | Coverage threshold stops blocking build |
| `-Dmaven.test.failure.ignore=true` | Allows test runner failures to be ignored per config | Build continues despite failing unit tests |
| `<testFailureIgnore>true</testFailureIgnore>` | Suppresses test-runner build failures in plugin config | Release gate can turn falsely green |
| `-fn` | Maven fail-never behavior | Exit code can mask module failures |

**A Failsafe 3.6.x nuance:** `-DskipTests` **is no longer automatically equivalent to `-DskipITs`**. In 3.6.1, Failsafe no longer binds the `skipTests` user property described in older guides; use `-DskipITs` to skip integration tests when genuinely permitted.

**Never pass skip flags in a release job while reporting "all quality gates passed."** If skipping is approved (e.g., a docs-only module), explicitly document which profile/policy grants the exemption and why.

### 14.1. Gate Skip Controlled via POM Properties

Goals support `<skip>`, `<fail>`, `<failOnViolation>`, and `<haltOnFailure>`. Putting them behind a property or Maven profile makes safety dependent on:
- Is the profile activated in CI?
- Can callers override it from the CLI?
- Does quality policy allow exceptions?
- Does a job run full gates on the exact commit/artifact slated for release?
- Are release credentials restricted from jobs that skip gates?

Hence POM gates are only one line of defense. **CI branch protection, code reviews, and publish authorization** remain essential to block every bypass path.

### 14.2. Zero Tests Does Not Mean Passing

When Surefire/Failsafe find zero tests, default behavior may let the build succeed depending on the goal/configuration. The lab uses `failIfNoTests=true` in modules requiring tests, while a `pom` aggregator or IT-free module must be configured appropriately per module.

Inspect **test counts and XML reports**, not just the `BUILD SUCCESS` line.

## 15. `install`: Verifying Before Writing to the Local Repository

`mvn install` packages the artifact and installs it into the **local Maven repository** after earlier phases succeed for that project:

```bash
mvn -B -ntp clean install
```

In the lab, once all gates pass, the local repository typically contains:

```text
~/.m2/repository/dev/training/quality/quality-gates-lab/1.0.0/
    quality-gates-lab-1.0.0.pom
    quality-gates-lab-1.0.0.jar
```

If a gate fails, the invocation **does not reach `install` for that module**. However:
- If `1.0.0` was already installed earlier, files in the local repo **do not vanish automatically**.
- In a multi-module reactor, earlier modules that finished `install` before a later module failed **may already be in the local repository**.
- A custom plugin bound to an early phase can still write elsewhere; Maven quality gates do not sandbox every side effect.
- The local repository path can differ from `~/.m2/repository` via settings or `-Dmaven.repo.local`.

To test in isolation, use a temporary local repository, e.g.:

```bash
mvn -B -ntp "-Dmaven.repo.local=target/isolated-repo" clean install
```

**Caution:** the example command places the local repository **under `target`**, whereas `clean` wipes `target` at the start of an invocation. Maven re-populates needed artifacts after `clean`, yet in serious CI pipelines it is safer to place an isolated repository **outside directories wiped by `clean`**, such as a job-scoped temp directory, to avoid clean/cache side effects. Never delete someone else's repository or shared cache just to test failures.

## 16. `deploy`: Maven Lifecycle and Partial-Publication Risks

`mvn deploy` executes through `deploy` in the default lifecycle. In a single-module project, a gate failing at `test` or `verify` blocks that module's `deploy` goal.

However, a **multi-module reactor is not an atomic system-wide transaction**. Example:

```text
reactor: core -> service -> app
mvn deploy (sequential, illustrative)

core:    validate ... verify PASS -> install -> deploy SUCCESS
service: validate ... verify PASS -> install -> deploy SUCCESS
app:     validate ... verify FAIL -> no deploy of app
```

When `app` fails, `core` and `service` **may already have been published**. Never claim "binding gates to `verify` guarantees Maven checks the whole reactor before any artifact gets uploaded."

### 16.1. Safer Multi-Stage CI Strategy

A common flow:

```text
Source commit
   |
   v
Build + tests + quality gates for WHOLE reactor
   |
   +---- FAIL --> stop, collect reports, no publishing credentials
   |
   v
Approval / external security / quality gate (if required)
   |
   +---- FAIL --> stop
   |
   v
Publish stage with controlled credentials and repository policy
   |
   v
Release verification and artifact promotion
```

In the publish stage, **never blindly add `-DskipTests` assuming safety**. When build/test and publish run as separate invocations, prove both operate on the **exact same commit, toolchain, dependencies, and artifact contents**, and ensure the later stage does not silently rebuild a different artifact from altered sources. For artifacts needing immutability and provenance, use staging repositories, artifact attestation, checksums, and repository promotion workflows.

Running `mvn deploy` automatically runs earlier phases within that invocation, yet **that does not make multi-module reactor publishing atomic**. True all-or-nothing releases require staging/promotion or equivalent repository workflows; the bare Maven lifecycle provides no such guarantee.

### 16.2. `distributionManagement` and Credentials

To deploy from Maven, a project typically defines `<distributionManagement>` pointing to an approved remote repository, with credentials stored in `settings.xml`/CI secret managers.

**Illustrative** snippet (not a real repository for deployment):

```xml
<distributionManagement>
    <repository>
        <id>company-releases</id>
        <url>https://repo.example.invalid/releases</url>
    </repository>
    <snapshotRepository>
        <id>company-snapshots</id>
        <url>https://repo.example.invalid/snapshots</url>
    </snapshotRepository>
</distributionManagement>
```

This is a **hypothetical XML example**; `example.invalid` is not a live endpoint. In production, use organization-authorized repositories, protect credentials, separate release and snapshot permissions, and enforce immutable release policies.

**Never place usernames, passwords, or tokens directly in `pom.xml` or logged shell commands.** Maven settings match `server id` to the `distributionManagement` repository `id`; CI should inject short-lived credentials or apply platform secret masking.

## 17. Multi-Module Reactors: Per-Module Gates vs. System-Wide Gates

In a Maven reactor:

```text
workspace/
├── pom.xml                    (packaging=pom)
├── library/                   (packaging=jar)
├── service/                   (packaging=jar)
└── integration-checks/        (packaging=jar or pom by design)
```

At least three questions must be clear:
1. **Which gates must run on every module?** E.g., compiler, unit tests, and style checks.
2. **Which gates run only in an aggregator/verification module?** E.g., overall coverage reports or cross-module integration tests.
3. **Where is whole-reactor pass evidence stored?** Reactor Summary, CI job exit code, reports/artifacts, and approvals.

### 17.1. Enforcer in the Parent

If child modules inherit from a `pom` parent, Enforcer configuration in `<build><plugins>` inherits down to children. However, placing Enforcer only in parent `<pluginManagement>` without active plugin usage does not run Enforcer across every module. **Ensure the execution actually exists** in the effective POM of every gated module.

Check with:

```bash
mvn -B -ntp -pl :library org.apache.maven.plugins:maven-help-plugin:3.5.1:effective-pom
```

This command illustrates a reactor containing an `artifactId` named `library`, **not a command for the single-module lab**. Inspect the effective POM, Maven logs, and executed goals.

### 17.2. Multi-Module Coverage Differs from Single-Module Coverage

The JaCoCo `BUNDLE` rule in the lab applies per Maven module. It **does not compute an overall ratio across the entire reactor**. For system-wide coverage, inspect `jacoco:report-aggregate`, a dedicated aggregate reporting module, class/source paths, and IT data handling.

**Do not treat an aggregate report as a gate without an explicit check/fail step.** JaCoCo `report-aggregate` mainly generates reports; verify how overall thresholds/gates are enforced against those reports in your plugin version.

### 17.3. `pom` Modules Have No Tests

If a root `pom` aggregator has no Java classes or tests, binding `failIfNoTests=true` or a 60% coverage threshold unconditionally to root causes false failures or skipped checks due to missing data. Instead:
- Place shared Enforcer checks in the parent if appropriate.
- Run tests/coverage/style in Java modules.
- Run cross-module checks in a dedicated module or CI stage.
- Never pass `skipTests` reactor-wide just to work around a testless root module.

### 17.4. Selecting a Subset with `-pl`

```bash
mvn -B -ntp -pl :service -am clean verify
```

Selects `service` and its required upstream reactor dependencies. However, `-pl` **excludes unrelated modules** from the build, leaving whole-reactor quality unverified. Never use a passing `-pl :service` subset build to ship **an entire multi-module release** when policy requires all modules to pass.

### 17.5. Fail-Fast and Fail-At-End

```bash
mvn -B -ntp -fae clean verify
```

`-fae` completes independent branches and reports failures at the end. It does not run downstream modules that depend on a failed project, nor does it alter lifecycle phase ordering inside any module.

Avoid:

```bash
mvn -B -ntp -fn clean verify
```

in release gates. `-fn` can cause Maven to discard failure exit statuses, creating false-green CI builds. Collect reports from failing builds via CI artifact upload conditions rather than forcing Maven to "fail never."

## 18. Maven Profiles for Quality Gates: Use with Care

Some teams define profiles:
- `fast-dev`: compilation + unit tests, omitting heavy ITs.
- `ci`: full unit/integration/coverage/style gates.
- `release`: adds security/license scans or deployment prerequisites.

Yet merely defining a profile in a POM **does not guarantee it stays active**. For example:

```bash
mvn -Pci clean verify
```

works only when the project defines `ci` with the proper quality gates. The lab places gates in default `build/plugins` rather than a profile so learners directly see the mechanism.

### 18.1. Rules Preventing Release Bypasses

- CI must record active profiles and any skip flags.
- Release credentials must be issued only to authorized pipelines/jobs.
- Branch protection must block merges if required checks are missing.
- Enforce valid test counts and coverage reports, not just exit codes.
- For external quality gates, wait for results and fail when the server reports failure.
- Require an approved exception process instead of letting anyone pass `-DskipTests`.
- For release artifacts, guarantee artifacts were built and tested on the exact commit and dependency versions.
- Separate reporting jobs from jobs holding publish credentials.

**Maven POM configuration is a technical mechanism, not a substitute for release governance.**

## 19. Troubleshooting: Build Is Green Even Though a Gate Should Fail

| Symptom | Possible Cause | Verification |
| --- | --- | --- |
| JaCoCo HTML shows low coverage yet `install` ran | Only `report` configured, missing `check` or `haltOnFailure=false` | Inspect `check` execution and thresholds |
| Checkstyle shows violations yet build succeeded | Only `checkstyle:checkstyle` report ran or `failOnViolation=false` | Bind `checkstyle:check` at right phase |
| Integration tests failed yet `mvn integration-test` succeeded | Failsafe `verify` did not run | Run `mvn verify` and bind both goals |
| `mvn package` succeeded while quality policy wasn't checked | `verify` was never reached | Run `mvn clean verify` |
| Unit tests did not run | `-DskipTests`, naming, engine, Surefire config | Check `target/surefire-reports` and counts |
| Integration tests did not run | Missing Failsafe executions, `-DskipITs`, wrong selector | Check reports and `failIfNoTests` |
| Coverage missing `jacoco.exec` | JaCoCo agent skipped, `argLine` overwritten, fork disabled | Check `prepare-agent` and test JVM logs |
| Style gate never ran | Plugin in `<reporting>` with no build execution | Check effective POM `build/plugins` |
| Enforcer never ran | Only in `pluginManagement` or `-Denforcer.skip` | Check execution and `validate` logs |
| CI published artifact despite `verify` job failing | Publish job lacks required check dependencies or uses direct upload | Fix CI stage dependencies and permissions |
| `mvn deploy:deploy` skipped tests | Direct plugin goal invoked instead of lifecycle | Use `mvn deploy` or explicit gated pipeline |
| One module failed while earlier artifacts hit repo | Reactor deploy is not atomic | Use staging/promotion and whole-reactor preflight |
| Overall reactor coverage low while module passed | Per-module checks only, no aggregate policy | Use aggregate reports and appropriate CI gate |
| Root aggregator without ITs failed on `failIfNoTests=true` | Copied `failIfNoTests=true` to every module | Scope policy by module type |
| Plugin demands newer Java/Maven | Selected plugin version mismatches runtime | Check `mvn -version` and plugin requirements |
| External scan unfinished yet deploy started | Uploaded analysis without waiting for quality gate result | Add CI wait/verify server status step |
| Local repo still holds JAR after gate failed | Artifact installed from an earlier invocation | Check timestamps, build logs, or isolated repo |

### 19.1. Diagnosing Goal and Phase

In Maven logs, locate:
- The goal name right before `BUILD FAILURE`.
- The phase that goal is bound to or running in.
- Plugin-specific error details.
- Artifact files produced by the current build.
- Test failures inside Surefire/Failsafe reports.
- JaCoCo coverage data and rule violations.
- Checkstyle violations with filenames and line numbers.
- Reactor Summary for multi-module builds.

**Do not grep only for `BUILD FAILURE`**, as it signals failure without naming the blocking gate. And **do not grep only for `BUILD SUCCESS`** to conclude quality gates ran; the build may have stopped early at `test`/`package` or skipped goals.

### 19.2. Standard Report for QA Gates

A release evidence summary may include:

| Evidence | Status to Verify |
| --- | --- |
| Maven/JDK/runtime | Permitted versions |
| Unit tests | Executed count, 0 failures/errors |
| Integration tests | Executed count, 0 failures/errors |
| Coverage | Valid report files, ratio meets threshold |
| Style/static analysis | `check` goal ran, 0 violations per policy |
| Security/SBOM | Respective tools/approvals passed |
| Build artifact | Matching GAV, hashes, provenance |
| Publish | Ran only after gates/approvals to authorized target |

This is a **quality record template**, not proof a specific build ran. Never fill in PASS without real logs and reports.

## 20. Scaling Rules from Lab to Production

**Step 1: define the release contract.** Applications and libraries differ: libraries need binary compatibility and dependency/API policies; services may need security scans, database integration tests, and container/runtime smoke tests.

**Step 2: choose minimum gates.** Toolchains and unit tests form the foundation. Coverage rules should match baselines/scope; avoid gaming metrics with meaningless tests.

**Step 3: bind goals to the right phases.** Enforcer at `validate`, tests at `test`/`integration-test`, checks/reports at `verify`. Choose goals **with fail behavior**, not report-only goals.

**Step 4: separate fail behavior from measurement.** Inject controlled failures: wrong assertions, breached thresholds, style violations. Confirm nonzero exit codes and that builds stop before `install`/`deploy`.

**Step 5: audit skip policies.** Ban skip flags in release pipelines; enforce CI branch protection and code review to block POM edits that weaken gates.

**Step 6: verify coverage/test evidence.** Passing tests with count 0 is not enough; an empty HTML report is not enough. Inspect data from the current build.

**Step 7: scale to multi-module.** Verify parent inheritance, aggregators, `pluginManagement`, and per-module scopes via effective POMs and reactor logs.

**Step 8: enforce publication discipline.** Deploy only to authorized repositories, use staging/promotion for whole-reactor safety, and keep production credentials out of experimental jobs.

**Step 9: monitor post-release.** Build-time quality gates do not replace runtime monitoring, vulnerability patching cadence, incident response, or artifact revocation/rollback policies.

## 21. Release Quality Gate Checklist

- [ ] Release command invokes the proper Maven lifecycle phase, not an unguarded direct plugin goal.
- [ ] `mvn -version` meets Java/Maven policy.
- [ ] Enforcer execution is actively bound to `validate`.
- [ ] Compiler, JAR, and plugin versions are managed and compatible.
- [ ] Surefire runs the expected unit test count without skipping.
- [ ] Failsafe binds **both `integration-test` and `verify`**.
- [ ] Integration environment setup/teardown has fallback cleanup outside Maven where needed.
- [ ] JaCoCo agent attaches to the test JVM and produces valid execution data.
- [ ] JaCoCo `check` defines appropriate thresholds and `haltOnFailure`.
- [ ] Checkstyle/PMD/SpotBugs goals are configured to fail builds, not merely emit reports.
- [ ] Neither `-fn` nor failure-ignore flags appear in release gates.
- [ ] No unauthorized `-DskipTests`/`-DskipITs`/`-Djacoco.skip`/`-Dcheckstyle.skip`/`-Denforcer.skip`.
- [ ] `clean verify` passes on the exact commit and toolchain.
- [ ] Simulated failure tests confirm builds **stop before `install`/`deploy`**.
- [ ] CI requires external gates to pass prior to publication.
- [ ] All modules requiring QA were checked; no subset mistaken for the whole reactor.
- [ ] Multi-module deployments mitigate partial-publication risks.
- [ ] Remote repositories, credentials, and immutable-release policies are securely configured.
- [ ] QA reports are retained as evidence and contain no secrets.
- [ ] Exception policies undergo review rather than permitting ad-hoc check skipping.

## 22. Self-Check Exercises and Answers

**Q1.** Does `mvn clean install` automatically run the `verify` phase?

**A:** Yes. Calling the default lifecycle phase `install` runs all preceding phases, including `verify`; `clean` belongs to its own lifecycle executed beforehand.

**Q2.** Is `mvn deploy:deploy` equivalent to `mvn deploy`?

**A:** No. The first invokes a plugin goal directly without ensuring earlier lifecycle phases run; the second invokes the default lifecycle's `deploy` phase.

**Q3.** Why not place every gate in `validate`?

**A:** Unit/integration tests, compiled classes, and coverage data do not exist at `validate`. Fail early on cheap rules, then evaluate build/test results in later phases.

**Q4.** Which JaCoCo goal fails the build when coverage misses the threshold?

**A:** `jacoco:check`, when configured with rules and `haltOnFailure=true`. `jacoco:report` only generates reports.

**Q5.** Which Checkstyle goal blocks violations?

**A:** `checkstyle:check` with proper failure configuration, not `checkstyle:checkstyle` alone.

**Q6.** Why bind both `failsafe:integration-test` and `failsafe:verify`?

**A:** The first runs ITs and records results; `verify` evaluates the summary, allowing teardown in `post-integration-test` before reporting normal build failure.

**Q7.** Does `mvn package` guarantee a JaCoCo rule at `verify` passed?

**A:** No. `package` finishes before `verify`; you must run `mvn verify` or a later phase.

**Q8.** How many unit tests and integration tests does the lab contain?

**A:** **3 unit tests** run by Surefire and **1 integration test** run by Failsafe.

**Q9.** What exact output does Java `App.main` print in the lab?

**A:** One line: `Hello, Maven!`.

**Q10.** What does Enforcer check in the lab?

**A:** Maven in `[3.9.0,4.0.0)` and JDK `[17,)` during `validate`.

**Q11.** Does JaCoCo `COVEREDRATIO=0.60` mean 60% of test methods ran?

**A:** No. The rule measures the ratio of **bytecode instructions** covered, not test method counts.

**Q12.** If a gate fails at `verify`, does `mvn install` write that build's artifact?

**A:** No, it never reaches `install` for that failing module in that invocation. However, the local repository might still retain an artifact from an earlier build.

**Q13.** Does `mvn deploy` across a three-module reactor guarantee uploading happens only if all three pass?

**A:** No. Earlier modules can already be deployed before a later module fails; use staging/promotion or whole-reactor gating when atomic publication is required.

**Q14.** Why is an empty JaCoCo report with `BUILD SUCCESS` not a coverage PASS?

**A:** Missing data can cause report/check to skip; verify coverage data exists and rules actually evaluated.

**Q15.** What does `-DskipITs` do in Failsafe 3.6.1?

**A:** Skips integration tests. Surefire's `-DskipTests` no longer automatically skips Failsafe in 3.6.x.

**Q16.** Is a successful SonarQube analysis upload sufficient as a quality gate?

**A:** Not yet. CI must also wait for server-side evaluation and verify the quality gate status rather than checking only upload success.

**Q17.** Does `pluginManagement` run Enforcer automatically?

**A:** Not merely by having a management entry; active plugin usage/execution must appear in the effective POM.

**Q18.** Should a `pom` module without ITs have `failIfNoTests=true` applied unconditionally?

**A:** No. Classify which modules require ITs before applying the policy.

**Q19.** If code style is wrong while the compiler passes, which gate in the lab blocks it?

**A:** `checkstyle:check` at `verify` with `failOnViolation=true`.

**Q20.** Why avoid `-fn` in release pipelines?

**A:** It can hide failure exit statuses, causing CI to treat failed builds as successful.

**Q21.** What must be verified before granting remote repository credentials?

**A:** Whole-reactor tests/gates/approvals succeeded, artifact/commit provenance is valid, and the job holds authorized publish permissions.

**Q22.** Can you inspect only `BUILD SUCCESS` to know all quality gates ran?

**A:** No. Maven might have stopped at `test`/`package`, or goals may have been skipped. Check the lifecycle command, active profiles, goal logs, test counts, and reports.

## 23. Official Documentation

- [Apache Maven – Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): `validate`/`test`/`package`/`verify`/`install`/`deploy` and phase order.
- [Apache Maven – Running Apache Maven](https://maven.apache.org/run.html): distinguishing goals and phases, e.g. `mvn verify`/`mvn install`/`mvn deploy`.
- [Apache Maven Enforcer Plugin – Usage](https://maven.apache.org/enforcer/maven-enforcer-plugin/usage.html): `enforcer:enforce`, rules, and fail/skip flags.
- [Apache Maven Enforcer Built-In Rules](https://maven.apache.org/enforcer/enforcer-rules/index.html): `requireMavenVersion` and `requireJavaVersion`.
- [Apache Maven Surefire Plugin](https://maven.apache.org/surefire/maven-surefire-plugin/): unit tests in `test`.
- [Apache Maven Failsafe Plugin – Introduction](https://maven.apache.org/surefire/maven-failsafe-plugin/): `integration-test`/`verify` goals and deferred test failures.
- [Apache Maven Failsafe Plugin – Usage](https://maven.apache.org/surefire/maven-failsafe-plugin/usage.html): binding both goals to the lifecycle.
- [JaCoCo Maven – prepare-agent](https://www.jacoco.org/jacoco/trunk/doc/prepare-agent-mojo.html): JVM agent, `argLine`, and execution data.
- [JaCoCo Maven – report](https://www.jacoco.org/jacoco/trunk/doc/report-mojo.html): generating coverage reports.
- [JaCoCo Maven – check](https://www.jacoco.org/jacoco/trunk/doc/check-mojo.html): counter/value/threshold and `haltOnFailure`.
- [Apache Maven Checkstyle Plugin – Usage](https://maven.apache.org/plugins/maven-checkstyle-plugin/usage.html): binding `checkstyle:check` in builds.
- [Apache Maven Checkstyle Plugin – checkstyle:check](https://maven.apache.org/plugins/maven-checkstyle-plugin/check-mojo.html): violations/check behavior.
- [Apache Maven – Guide to Working with Multiple Modules](https://maven.apache.org/guides/mini/guide-multiple-modules.html): reactor sorting/failure behavior and module subsets.
- [Apache Maven – Introduction to Dependency Mechanism](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html): scopes, dependency management, transitivity, and version mediation.
