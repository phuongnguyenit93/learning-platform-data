# Why You Should End the Verification Chain with verify in Maven

In a Maven project with **integration testing**, the critical question is not just "did the tests run?" but also "was the system cleaned up, were the test results evaluated, and is the build genuinely fit for release?".

With Maven 3, **`mvn verify` is the right endpoint for the integration verification chain** because it runs preceding phases in exact order:

```text
validate → compile → test → package
        → pre-integration-test
        → integration-test
        → post-integration-test
        → verify
```

When using the **Maven Failsafe Plugin** properly, the `failsafe:integration-test` goal executes integration tests and **records test failures without immediately stopping the build on a test assertion failure**. This gives `post-integration-test` a chance to clean up containers, fixtures, or test services. Finally, the **`failsafe:verify` goal reads the recorded results and decides whether the build PASSES or FAILS**. If you only invoke `mvn integration-test`, Maven 3 stops before `post-integration-test` and `verify`, easily leaving resources behind and failing to apply the final quality verdict.

**Core message:** `verify` is not a separate test suite Maven invents automatically. It is a **lifecycle milestone after `integration-test` and cleanup**; only goals/quality gates bound to the lifecycle execute. You must explicitly configure Failsafe and verification steps.

This lesson uses Maven 3.9.x, Java 17, Maven Failsafe Plugin 3.5.2, Surefire Plugin 3.5.2, and Maven Antrun Plugin 3.1.0 to demonstrate a build with setup, integration test, teardown, and result verification. At the end, differences in Maven 4 are noted.

## 1. Distinguishing test, package, integration-test, and verify

Maven has three standard lifecycles: `default`, `clean`, and `site`. The phases `test`, `package`, `integration-test`, and `verify` belong to the **default lifecycle**. `clean` belongs to the separate clean lifecycle, so `mvn clean verify` means running `clean` first, then running the default lifecycle up to `verify`.

| Command | Ends at phase | What may have run | What is not guaranteed to have run |
| --- | --- | --- | --- |
| `mvn test` | `test` | Compiles main/test and runs unit tests via Surefire per binding | Not packaged yet, no integration tests/cleanup/verify |
| `mvn package` | `package` | Unit tests, JAR/WAR packaging | Has not reached `pre-integration-test` and Failsafe |
| `mvn integration-test` | `integration-test` | Prior phases, setup, integration tests if bound | **Has not reached `post-integration-test` and `verify`** in Maven 3 |
| `mvn verify` | `verify` | Packaging, setup, integration tests, cleanup, result checking if goals are bound | Does not auto-deploy/install, does not conjure unconfigured quality gates |
| `mvn install` | `install` | Passes through `verify` before installing | Does not push artifacts to a remote repository |
| `mvn deploy` | `deploy` | Passes through `verify`/`install` before deploying | Does not fix errors or bypass quality gates, unless configured to skip |

**Maven executes all phases prior to the target phase in order**, not just the typed phase. However, the mere existence of a phase **does not mean goals are bound to that phase**. For instance, in a standard JAR project, Surefire is normally bound to `test`; **Failsafe is not automatically bound to every project** simply because Maven has an `integration-test` phase. You must declare Failsafe executions.

### 1.1. Does `mvn verify` include `mvn test` and `mvn package`?

Yes, per the default lifecycle order. When running:

```bash
mvn -B verify
```

Maven steps through `validate`, `compile`, `test`, `package`, the integration-test phases, and `verify`. Any goals with valid bindings execute when their phase is reached.

**Yet not every project runs integration tests.** A project that has not configured Failsafe or another test plugin at `integration-test` can report `BUILD SUCCESS` on `mvn verify` even though **not a single integration test ran**. This is the most common misconception when learners think "`verify` is an automatic button that runs every kind of test".

### 1.2. Why is `package` not enough?

`package` proves Maven reached the step of creating a distributable artifact (JAR/WAR...) if packaging and the build are valid. It does not reliably verify that the application works when interacting with the filesystem, other services, databases, or the packaged artifact itself.

For example, a JAR may compile and package cleanly while an integration test catches an error reading deployed config, a serialization bug, an HTTP contract mismatch, or a migration script failure. To turn those findings into a **release gate**, you must reach the corresponding verification phases, typically `verify`.

## 2. The four-phase chain for integration testing

According to the Apache Maven Build Lifecycle and Maven Failsafe:

| Phase | Typical responsibility | Bindable plugin/goal |
| --- | --- | --- |
| `pre-integration-test` | Start dependencies, prepare DB, create test fixtures, deploy app into container | Antrun, Cargo, Docker orchestration, setup scripts |
| `integration-test` | Run tests checking cross-component behavior | `failsafe:integration-test` |
| `post-integration-test` | Stop containers, collect logs/coverage, delete fixtures, return environment to clean state | Antrun, cleanup plugin, teardown goal |
| `verify` | Read saved test results; decide pass/fail; run additional bound validation gates | `failsafe:verify`, other quality plugins |

**Ordering** is critical. Never move cleanup ahead of Failsafe tests; and never let a plugin directly fail the build in `integration-test` on a test assertion if the goal is always to give `post-integration-test` a chance to run.

Illustration:

```text
[pre-IT]      create /target/it-fixture/status.txt = "ready"
     |
[integration] test reads fixture and validates state
     |         (if assertion fails, Failsafe records the result)
     v
[post-IT]     delete /target/it-fixture
     |
[verify]      read failsafe-summary.xml
               ├─ 0 failures/errors → BUILD SUCCESS (if other gates pass)
               └─ failures/errors   → BUILD FAILURE
```

The `failsafe-summary.xml` file holds the summary results processed by `verify`. It is not a built-in "Maven core verification file" present in every project; it is part of the Maven Failsafe Plugin's mechanism.

### 2.1. Why not run only `integration-test`?

In **Maven 3**, when invoking directly:

```bash
mvn integration-test
```

Maven stops at the **`integration-test` phase**. Goals bound to `post-integration-test` and `verify` **have not executed**. If the pre-phase started a database, container, or test server, they can stay running. If `integration-test` had assertion failures deferred by Failsafe, this direct command also lacks the final checkpoint to turn that outcome into a reliable build failure.

Therefore, for a setup → IT → cleanup → evaluation workflow, **prefer `mvn verify` or `mvn clean verify`** instead of stopping at `integration-test`.

### 2.2. Why not run Surefire in `integration-test`?

Surefire is designed primarily for unit tests, normally running in `test` and failing the build upon test failure (unless configured to ignore). If you force `surefire:test` into `integration-test`, a failure can **halt Maven immediately** before `post-integration-test`, leaving the environment uncleaned.

Failsafe is designed as a pair:

- **`failsafe:integration-test`:** runs tests and records results, deferring build failure on ordinary test assertions/errors;
- **`failsafe:verify`:** reads results and fails the build if integration tests did not pass.

That mechanism explains the name *Failsafe*: handling integration test failures so cleanup can still proceed.

**Important limitation:** this **does not turn Maven into an absolute `try/finally` system**. If a setup plugin fails critically, the Java process is killed, the VM loses power, a plugin throws an error outside test-failure recording, or the CI runner disconnects, Maven may fail to run the post-phase. CI/provisioning still needs independent cleanup (job `finally`, container TTL, infrastructure lifecycle management) for critical resources.

## 3. Failsafe must be bound to two goals, not just one

In the POM, the essential minimal configuration is:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.2</version>
    <executions>
        <execution>
            <id>run-integration-tests</id>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

This is a **plugin snippet placed in `<build><plugins>` of a POM**, not a standalone POM file.

Per Failsafe's goal metadata:

- `integration-test` has default phase `integration-test`;
- `verify` has default phase `verify`.

Declaring both goals in the execution allows `mvn verify` to both execute tests and judge results. When clarity is desired, you can split them into two executions with explicit phases for each goal; however, **do not put both goals in the `integration-test` phase**, or you lose the benefit of deferring evaluation until after cleanup.

### 3.1. What happens if only `integration-test` is declared?

An unintended misconfiguration example:

```xml
<executions>
    <execution>
        <goals>
            <goal>integration-test</goal>
        </goals>
    </execution>
</executions>
```

This snippet can run integration tests and generate reports, yet **has no `failsafe:verify` goal to check the summary in `verify`**. If a test assertion fails and `integration-test` defers the failure by design, the build risks still being treated as successful because **nothing finalizes the verdict**.

### 3.2. What happens if only `verify` is declared?

Running only `failsafe:verify` without `failsafe:integration-test` creating a summary file in the same build may fail to reflect the desired test run or yield incomplete data depending on configuration. Do not use it as proof that integration tests ran.

The safe rule is **both goals together**, paired with a policy that catches "zero integration tests executed".

### 3.3. `failIfNoTests` to avoid false-green builds

Failsafe has the `failIfNoTests` parameter, defaulting to `false`. For a module that **must have integration tests**, you can set:

```xml
<configuration>
    <failIfNoTests>true</failIfNoTests>
</configuration>
```

If a project is just an auxiliary library without `*IT.java`, putting this in a parent for all modules can fail the reactor unexpectedly. Place the quality gate **on modules required to have ITs**, and inspect reports rather than assuming all modules play the same role.

## 4. Naming conventions for unit tests and integration tests

Maven Surefire and Failsafe scan test classes using different patterns.

| Plugin | Common patterns | Target |
| --- | --- | --- |
| Surefire | `**/Test*.java`, `**/*Test.java`, `**/*Tests.java`, `**/*TestCase.java` | Unit tests in `test` phase |
| Failsafe | `**/IT*.java`, `**/*IT.java`, `**/*ITCase.java` | Integration tests in `integration-test` phase |

Both plugins typically share the `src/test/java` source directory and `target/test-classes` compiler output, yet **classify classes to run by name and plugin configuration**, rather than requiring two separate default source folders.

Example:

```text
src/test/java/vn/example/verify/StatusServiceTest.java  # Surefire
src/test/java/vn/example/verify/StatusServiceIT.java    # Failsafe
```

If an integration test is named `DatabaseIntegrationTest.java`, it can slip into Surefire due to the `*Test` suffix. Then a DB-connecting test could run prematurely in `test` before `pre-integration-test` sets up the environment, causing timing errors. Keep the `*IT` convention for integration tests or actively configure includes/excludes.

Using `@Tag("integration")` in JUnit Jupiter **does not automatically move a test to the `integration-test` phase**: tags are just framework metadata and require matching filters.

## 5. Hands-on Java 17 example: setup fixture → IT → cleanup → verify

This is a complete exercise with **a single JAR Maven project**. We use a temporary fixture file to simulate a provisioned resource for integration testing, rather than requiring an external database or container. This lets the example run on machines without Docker; the same principle applies when replacing the fixture with a real server/database.

**Observable goals:**

1. `maven-antrun-plugin` creates `target/it-fixture/status.txt` in `pre-integration-test`.
2. `maven-failsafe-plugin:integration-test` runs JUnit Jupiter `StatusServiceIT` to read the fixture and check product logic.
3. `maven-antrun-plugin` deletes the fixture directory in `post-integration-test`.
4. `maven-failsafe-plugin:verify` finalizes pass/fail status from the summary.
5. With an intentionally failing test, we still expect **cleanup to have executed before the build reports FAIL at `verify`**.
6. Running Java from the JAR prints the exact stdout `Status=READY`.

Requirements: **JDK 17+**, Maven 3.9.x, ability to download plugins/JUnit from configured repositories (or already cached); the project does not require internet access when running Java `main` after build.

### 5.1. Directory structure

```text
verify-lifecycle-demo/
├── pom.xml
└── src/
    ├── main/java/vn/example/verify/
    │   ├── App.java
    │   └── StatusService.java
    └── test/java/vn/example/verify/
        ├── StatusServiceTest.java
        └── StatusServiceIT.java

# After mvn verify:
target/
├── verify-lifecycle-demo-1.0.0.jar
├── surefire-reports/
└── failsafe-reports/
    ├── failsafe-summary.xml
    └── TEST-vn.example.verify.StatusServiceIT.xml

# target/it-fixture/ has been deleted by post-integration-test
```

The tree of files under `target` shows **key files to look for**, not an exhaustive list of every file. Plugins also generate `classes`, `test-classes`, metadata, and logs.

### 5.2. Complete POM

File `verify-lifecycle-demo/pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>verify-lifecycle-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <it.expected>Status=READY</it.expected>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.junit.jupiter</groupId>
            <artifactId>junit-jupiter</artifactId>
            <version>5.11.0</version>
            <scope>test</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-clean-plugin</artifactId>
                <version>3.3.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-resources-plugin</artifactId>
                <version>3.3.1</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <release>17</release>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-antrun-plugin</artifactId>
                <version>3.1.0</version>
                <executions>
                    <execution>
                        <id>prepare-it-fixture</id>
                        <phase>pre-integration-test</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                        <configuration>
                            <target>
                                <mkdir dir="${project.build.directory}/it-fixture"/>
                                <echo file="${project.build.directory}/it-fixture/status.txt"
                                      message="ready"/>
                            </target>
                        </configuration>
                    </execution>
                    <execution>
                        <id>cleanup-it-fixture</id>
                        <phase>post-integration-test</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                        <configuration>
                            <target>
                                <delete dir="${project.build.directory}/it-fixture"
                                        quiet="true"/>
                            </target>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.5.2</version>
                <executions>
                    <execution>
                        <id>check-integration-tests</id>
                        <goals>
                            <goal>integration-test</goal>
                            <goal>verify</goal>
                        </goals>
                    </execution>
                </executions>
                <configuration>
                    <includes>
                        <include>**/*IT.java</include>
                    </includes>
                    <failIfNoTests>true</failIfNoTests>
                    <systemPropertyVariables>
                        <it.fixture.path>${project.build.directory}/it-fixture/status.txt</it.fixture.path>
                        <it.expected>${it.expected}</it.expected>
                    </systemPropertyVariables>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

**Why is this POM structured this way?**

- `maven-compiler-plugin` sets Java release 17 so the project requires JDK 17+ and produces Java 17 class files.
- `junit-jupiter:5.11.0` is in `test` scope so it is not needed in the runtime JAR.
- Surefire runs `StatusServiceTest` in `test`; `StatusServiceIT` does not match the default `*Test` suffix, so it is left for Failsafe.
- Antrun has **two independent executions** bound to `pre-integration-test` and `post-integration-test`.
- `<mkdir>` and `<echo>` use Ant tasks to create the fixture file; `<delete>` cleans the directory after integration tests finish.
- Failsafe has **both goals** `integration-test` and `verify`, bound by Maven to each goal's default phase per metadata.
- `systemPropertyVariables` passes the fixture file path and expected result to the **test JVM**. It does not turn them into environment variables for every process.
- `failIfNoTests=true` ensures this integration testing module cannot silently succeed when `*IT` is missing.
- The POM property `it.expected` lets you trigger an intentional failure via CLI `-Dit.expected=Status=WRONG` without editing Java code.

**Do not put JAR Plugin in `verify`** if you want Failsafe to test the packaged artifact: `package` must run **before** ITs, and in the default lifecycle it is already in the right place. In this example the integration test uses compiled classes and a fixture; to truly test a **deployed JAR/WAR**, add a deploy/launch step in the pre-phase rather than just reading classes.

### 5.3. The Java service under test

File `src/main/java/vn/example/verify/StatusService.java`:

```java
package vn.example.verify;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;

public final class StatusService {
    private StatusService() {
    }

    public static String format(String raw) {
        return "Status=" + raw.strip().toUpperCase(Locale.ROOT);
    }

    public static String fromFile(Path file) throws IOException {
        return format(Files.readString(file, StandardCharsets.UTF_8));
    }
}
```

`format` is small business logic that can be unit tested without I/O. `fromFile` combines file I/O with transformation logic, serving as the integration point tested via the fixture created in `pre-integration-test`. Using `Locale.ROOT` avoids machine-locale uppercasing differences; `strip()` trims leading/trailing whitespace so a file written by Ant with extra line endings still yields a deterministic result.

### 5.4. Java main and expected stdout

File `src/main/java/vn/example/verify/App.java`:

```java
package vn.example.verify;

public final class App {
    private App() {
    }

    public static void main(String[] args) {
        System.out.println(StatusService.format("ready"));
    }
}
```

The main application needs no fixture. Once the normal JAR is built, we will run it with `java -cp`. The program prints **exactly**:

```text
Status=READY
```

This is the Java program's stdout, **not Maven `verify` output**. Printing this line alone does not prove integration tests ran; the exercise requires checking both reports and cleanup.

### 5.5. Unit test run by Surefire

File `src/test/java/vn/example/verify/StatusServiceTest.java`:

```java
package vn.example.verify;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class StatusServiceTest {
    @Test
    void convertsReadyToUppercase() {
        assertEquals("Status=READY", StatusService.format(" ready "));
    }

    @Test
    void stripsWhitespace() {
        assertEquals("Status=OK", StatusService.format("\n ok \t"));
    }
}
```

There are **two unit test methods**; they do not depend on `target/it-fixture`. Thus the `test` phase runs safely **before** integration fixture setup. If a unit test fails and Surefire stops the build in `test`, `pre-integration-test` has not started, so the lesson's fixture does not need cleaning.

### 5.6. Integration test run by Failsafe

File `src/test/java/vn/example/verify/StatusServiceIT.java`:

```java
package vn.example.verify;

import java.nio.file.Path;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class StatusServiceIT {
    @Test
    void readsPreparedFixture() throws Exception {
        String fixturePath = System.getProperty("it.fixture.path");
        String expected = System.getProperty("it.expected");

        assertNotNull(fixturePath, "Missing Failsafe fixture path");
        assertNotNull(expected, "Missing Failsafe expected value");
        assertTrue(
            java.nio.file.Files.isRegularFile(Path.of(fixturePath)),
            "pre-integration-test did not prepare fixture"
        );

        assertEquals(
            expected,
            StatusService.fromFile(Path.of(fixturePath))
        );
    }
}
```

This is **one integration test method**. The fixture file is created only in `pre-integration-test`, i.e., **after `test` and `package`**. Consequently, if Surefire mistakenly ran this class in `test` (due to misnaming as `*Test.java` or overly broad `includes`), it would fail because the fixture does not exist yet. Naming it `*IT.java` protects the lifecycle.

### 5.7. Running the full sequence up to verify

Open a terminal in `verify-lifecycle-demo`:

```bash
java -version
mvn --version
mvn -B clean verify
```

Expected with this POM, JDK 17+, and plugins resolving cleanly:

1. `clean` removes prior build outputs.
2. `test`: Surefire runs **2 unit tests** and passes.
3. `package`: Maven creates `target/verify-lifecycle-demo-1.0.0.jar`.
4. `pre-integration-test`: Antrun creates `target/it-fixture/status.txt` containing `ready`.
5. `integration-test`: Failsafe runs **1 integration test** and writes the summary.
6. `post-integration-test`: Antrun deletes `target/it-fixture`.
7. `verify`: Failsafe checks the summary; build is **SUCCESS** if no errors occurred.

Java command afterward:

```bash
java -cp target/verify-lifecycle-demo-1.0.0.jar vn.example.verify.App
```

Exact stdout:

```text
Status=READY
```

This JAR needs no JUnit at runtime because main classes use only JDK APIs. Test dependencies are used only during build/testing. Do not use `java -jar` unless the manifest declares `Main-Class`; this example uses `java -cp` with the fully qualified class name to avoid extra manifest configuration.

### 5.8. Verifying both reports and cleanup

After `mvn verify` succeeds, look for:

```text
target/surefire-reports/
target/failsafe-reports/
target/failsafe-reports/failsafe-summary.xml
target/verify-lifecycle-demo-1.0.0.jar
```

In `failsafe-summary.xml`, Failsafe stores error/failure/skipped counts and aggregate status. Use XML/TXT reports to confirm which tests ran; do not verify simply by glancing at a `BUILD SUCCESS` line.

The key invariant of the chain is:

```text
target/it-fixture/   NO LONGER exists after post-integration-test
```

Verification command on Linux/macOS:

```bash
test ! -d target/it-fixture && echo "fixture-cleaned"
```

Output of the **shell command** when cleanup succeeded:

```text
fixture-cleaned
```

On Windows PowerShell:

```powershell
if (-not (Test-Path -LiteralPath "target\it-fixture")) {
    Write-Output "fixture-cleaned"
}
```

This is a post-condition check on the demo project. If nothing prints, inspect logs/post-phase and verify actual paths; do not assume it passed.

### 5.9. Intentionally failing an IT to see why verify is needed

This proves Failsafe's defining behavior. **Do not edit Java or POM files**; only override the expected value:

```bash
mvn -B -Dit.expected=Status=WRONG clean verify
```

`StatusServiceIT.readsPreparedFixture` receives:

```text
Expected: Status=WRONG
Actual:   Status=READY
```

This **describes the assertion mismatch**; exact error formatting in JUnit XML/logs may vary. Expected behavior with Maven 3 and Failsafe 3.5.2:

1. Unit tests in `test` still PASS.
2. Antrun creates the fixture.
3. Integration test fails the assertion; Failsafe records the failure in the summary and lets the lifecycle continue to cleanup.
4. Antrun `post-integration-test` **still deletes** the fixture.
5. `failsafe:verify` reads the summary and flags **BUILD FAILURE**.

Run the fixture check after the failed build command:

```bash
test ! -d target/it-fixture && echo "fixture-cleaned"
```

Provided the plugin chain completes as expected, you still see:

```text
fixture-cleaned
```

**This is the essence of "failsafe":** a failing test does not mean teardown is skipped; quality failures are reported **after** cleanup gets a chance to run. Still, an infrastructure/Ant task setup error or killed runner can prevent the cleanup phase; CI needs auxiliary cleanup mechanisms.

If using PowerShell, re-run the Windows check command from section 5.8.

### 5.10. Why not practice stopping at `mvn integration-test` in a real environment?

In Maven 3, running:

```bash
mvn -B integration-test
```

stops before `post-phase` and `verify`. In the demo project, the fixture may be left behind; in a project using Docker/DB/servers, consequences can include still-running services, hung connections, or leftover test data. Hence **stopping at this command when real resources exist is discouraged**.

If run by mistake, do not proceed to deploy: check resources and use a managed teardown procedure; then re-run `mvn clean verify` against a clean environment. Avoid deleting test data outside project scope without verifying ownership and impact.

## 6. Comparing phase outcomes in the example

| Invocation | Unit (2) | Package JAR | Create fixture | IT (1) | Delete fixture | Check IT PASS/FAIL |
| --- | --- | --- | --- | --- | --- | --- |
| `mvn test` | Yes | No | No | No | Not needed | Not yet |
| `mvn package` | Yes | Yes | No | No | Not needed | Not yet |
| `mvn integration-test` (Maven 3) | Yes | Yes | Yes | Yes | **Not yet** | **Not checked by failsafe:verify** |
| `mvn verify` | Yes | Yes | Yes | Yes | Yes if post-phase reached | **Yes** |
| `mvn install` | Yes | Yes | Yes | Yes | Yes if post-phase reached | Yes before `install` |
| `mvn deploy` | Yes | Yes | Yes | Yes | Yes if post-phase reached | Yes before `deploy` |

The table assumes **this exact sample POM**, no `-DskipTests`/`-DskipITs`, no overridden plugins, and no failures other than a test assertion captured by Failsafe.

**Do not think "`mvn verify` always guarantees absolute cleanup".** If a goal in `compile`, `package`, `pre-integration-test`, or `post-integration-test` itself fails before reaching `verify`, Maven can stop. CI must design resource lifecycles safely even if a job is cancelled.

## 7. Common misconceptions

### 7.1. "Verify just runs a few extra tests; how is it different from package?"

Wrong on two counts. `verify` is a phase **after** `integration-test` and `post-integration-test`, so it enforces execution order of bound goals. And `failsafe:verify` uses the results recorded by `integration-test` to decide build failure after cleanup.

A project without integration tests can still succeed on `mvn verify`; that is an issue of **configuring test quality gates**, not Maven Core lacking a phase.

### 7.2. "Only Failsafe integration-test is needed, not the verify goal."

False if you want CI to fail when integration tests do not pass. Failsafe defers test failures in `integration-test` so the environment is cleaned first; omitting `verify` risks **losing the final failure verdict**.

### 7.3. "Binding Surefire to integration-test is just as good as Failsafe."

Not quite. Surefire usually fails immediately when a test fails, which can block `post-integration-test`. Failsafe splits test execution and verification specifically to handle integration-test failures safely.

### 7.4. "Build success means ITs ran."

No. You might lack a Failsafe execution, lack `*IT` classes, have skip flags enabled, or have `includes/excludes` filtering out all tests. **Check reports and test counts**, and set `failIfNoTests` where ITs are mandatory.

### 7.5. "Adding @Tag integration automatically moves tests to integration-test."

No. `@Tag` is only framework metadata. You need Surefire/Failsafe providers and include/tag filters. Prefer the `*IT` naming convention or explicit configuration.

### 7.6. "Maven verify automatically runs coverage, security scans, or containers."

No. JaCoCo, SpotBugs, Checkstyle, OWASP Dependency-Check, container/deployment plugins, and other quality gates **only run when declared and bound**. The `verify` phase is an appropriate place to bind certain gates, but it does not enable tools automatically.

### 7.7. "Running mvn integration-test followed by mvn verify is equivalent."

Generally not recommended as a default workflow. The first command can leave resources uncleaned due to missing post-cleanup; the second **re-runs the entire lifecycle up to `verify`** (depending on cache/incremental behavior), potentially repeating setup and tests. Use a **single `mvn clean verify` invocation** for the full chain, or explicit orchestration with independent teardown/verification if multiple invocations are genuinely required.

## 8. When to use mvn verify, mvn install, and mvn deploy?

| Purpose | Appropriate command | Why |
| --- | --- | --- |
| Verify quality of a change/PR | `mvn -B clean verify` | Builds/tests/packages/runs IT/cleans up/verifies bound gates |
| Quick unit-test-only check | `mvn -B test` | Skips IT environment startup, faster feedback loop |
| Build JAR for manual testing | `mvn -B package` | Produces artifact; does not replace full verify |
| Install artifact into developer's local repository | `mvn -B install` | Passes through `verify` before `install` |
| Publish artifact to a Maven repository | `mvn -B deploy` | Passes through `verify` before `deploy` unless skipped, needs distribution management/credentials |
| Run ITs in a standard pipeline | `mvn -B verify` | Gives Failsafe a chance to run post-phase and finalize results |
| Diagnose a single integration test | `mvn -Dit.test=StatusServiceIT verify` | Selects the Failsafe test while still running all needed phases |

### 8.1. -Dtest vs. -Dit.test

Surefire normally uses `-Dtest=ClassName` to select unit tests. Failsafe provides `-Dit.test=ClassName` to select integration tests. Example:

```bash
# Specific unit test
mvn -Dtest=StatusServiceTest test

# Specific integration test, still reaching verify
mvn -Dit.test=StatusServiceIT verify
```

Do not swap `-Dit.test` for `-Dtest` expecting Failsafe to honor the selection. Check documentation for your exact plugin version, especially in multi-module projects.

### 8.2. -DskipITs and skip flags can bypass gates

Failsafe supports `-DskipITs` to skip integration tests and the corresponding verification step, while Surefire has `-DskipTests`. `-Dmaven.test.skip=true` can skip both compiling and running tests in supporting plugins.

Example:

```bash
mvn -B -DskipITs verify
```

This command **can still report `BUILD SUCCESS` without any ITs executing**, because the skip flag omits the tests. And it **does not automatically skip Antrun setup/cleanup in `pre`/`post` phases**: other plugins can still run in the lifecycle.

In release CI, explicitly document allowed flags and policies. **Do not treat "`mvn verify` SUCCESS" as sufficient if the pipeline can silently skip integration tests.**

### 8.3. failIfNoTests in a multi-module reactor

Applying `<failIfNoTests>true</failIfNoTests>` in a parent across dozens of modules can break modules containing only interfaces or utilities without integration tests. Design one or more dedicated IT modules, or configure per-module profiles/entry gates.

Do not remove this check entirely just because it does not fit every module; place it **exactly where ITs are required** and verify test counts in CI.

## 9. Other checks that can be placed in verify

Depending on project needs, `verify` can also act as a gate before `install`/`deploy`:

- **Coverage thresholds:** JaCoCo `jacoco:check` can often be bound to `verify`, using data gathered from unit and integration tests when plugins/configurations align.
- **Static analysis:** Checkstyle, PMD, or SpotBugs can run in appropriate phases; they do not strictly have to wait until `verify` if earlier feedback is desired.
- **API compatibility:** check public API compatibility when upgrading library versions.
- **Artifact verification:** check JAR/WAR contents, manifest, signatures, SBOM/metadata, and dependency policies using corresponding plugins.
- **Integration contracts:** verify service endpoints, database migrations, serializer compatibility, or test environments.
- **Security/license gates:** dependency scans and policy checks when plugins/rules are configured.

**Phase ordering warning:** If multiple goals are bound to `verify`, execution order depends on lifecycle mapping, POM order, and executions. To ensure cleanup runs before checking, put cleanup in **`post-integration-test`**, rather than mixing it into `verify` alongside Failsafe `verify` and hoping for a lucky order. For quality checks requiring post-IT data, ensure reports/coverage are generated before the gate runs.

### 9.1. Does JaCoCo + Failsafe require anything special?

Simply adding `jacoco:check` to `verify` is not enough. JaCoCo needs its instrumentation/agent attached to the exact JVM executing tests, data/report files must be generated, and threshold rules must be accurate. For forked integration test JVMs, inspect agent arguments, exec-file merging, and specific lifecycle goals.

For example, a test JVM lacking the JaCoCo agent can produce IT reports without increasing coverage numbers. Quality must therefore rest on **verified coverage reports**, not just phase names.

### 9.2. What can post-packaging gates check?

A `jar` project can verify:

- The JAR exists at `target/<artifactId>-<version>.jar`.
- The manifest contains the expected `Main-Class`/metadata when configured.
- Runtime Java version compatibility.
- Absence of sensitive data or resource packaging errors.
- ITs actually run against the **packaged artifact** if that is what must be proven; the demo in section 5 checks only compiled classes and a fixture.

These require **additional configuration**, not checks Maven `verify` performs automatically.

## 10. When testing involves Docker, a DB, or an external server

In real systems, `pre-integration-test` can start containers or deploy the application; `post-integration-test` can stop containers/restore state. Conceptual flow:

```text
mvn clean verify
    |
    +-- package             → build service.jar
    +-- pre-integration-test→ start test DB, apply schema, deploy service
    +-- integration-test    → call API + verify database state
    +-- post-integration-test→ collect logs + stop service + stop DB
    +-- verify             → read test result, gate artifacts
```

**Avoid side effects outside the build's scope.** Containers should carry project/job labels, unique names, and TTLs. Test databases must be isolated from production. Secrets should come from a CI secret manager rather than being hardcoded in POMs or logs.

### 10.1. Cleanup can still be skipped even when using verify

This happens if:

- `pre-integration-test` setup fails right before Failsafe starts;
- the Maven process or CI runner is killed, times out, or loses power;
- another goal/plugin throws an exception that halts the lifecycle;
- tests execute under a plugin that does not defer failures;
- the teardown script itself fails or hits permission errors;
- infrastructure lives outside the Maven process's control.

Therefore **two layers of defense** are required:

1. In the Maven lifecycle, bind setup/IT/cleanup/verify to the proper phases.
2. In CI/orchestration, maintain independent final cleanup (container TTL, `after`/`finally` step, namespacing) for cases where Maven cannot continue.

Do not describe Failsafe as a transactional rollback engine. It primarily ensures that **ordinary test failures do not block `post-integration-test`** by design.

### 10.2. Is cleanup in `@AfterEach` the same as `post-integration-test`?

No:

- JUnit's `@AfterEach` cleans up **inside the test runtime** per method (if the framework reaches the callback).
- `@AfterAll` tears down per class.
- `post-integration-test` cleans up **in the Maven lifecycle**, outside the scope of a single test class.
- CI `finally`/`after` steps handle cleanup **outside the Maven invocation** when needed.

Coordinating multiple layers is better than forcing one JUnit callback to tear down entire CI infrastructure. Resources owned by a test method should be managed by the test framework; resources provisioned for the whole Maven build should have corresponding lifecycle/CI teardown.

## 11. How to verify that `verify` truly gates releases

A quality pipeline looks beyond exit codes; it requires evidence that quality objectives were actually executed.

### Ordered checklist

1. **Check the effective POM**: is there a Failsafe execution with **both** `integration-test` and `verify`?
2. **Check test names**: do `*IT` and Failsafe `includes` align?
3. **Check reports**: do `target/failsafe-reports/failsafe-summary.xml` and XML test details show real test counts?
4. **Check cleanup**: were resources stopped/deleted before the final verdict?
5. **Run an intentional negative test in a safe environment**: when an integration assertion fails, does the pipeline fail at `verify` after teardown?
6. **Check other quality gates**: are coverage/security/package checks bound and generating reports?
7. **Check skip flags**: are `-DskipITs` or profiles accidentally skipping tests?
8. **Check the release pipeline**: are `install`/`deploy` executed only after `verify` passes in the same workflow?
9. **Protect CI secrets and logs**: sanitize sensitive data when archiving report artifacts.
10. **Inspect the reactor**: which modules have ITs and which only build dependencies; do not force identical test expectations onto every module.

Configuration diagnostic example:

```bash
mvn --version
mvn help:effective-pom -Doutput=target/effective-pom.xml
mvn -B clean verify
```

`help:effective-pom` requires the Maven Help Plugin to resolve. It displays the POM after inheritance/profiles/merging, yet **does not prove plugins ran or report test counts**; combine it with build logs and reports.

If debugging is needed:

```bash
mvn -B -X verify
```

**Security:** `-X` logs can expose repository URLs, filesystem paths, and infrastructure details; redact secrets before sharing.

## 12. When is Maven verify not enough?

`verify` is a phase in the build system, not a substitute for every release stage.

| Goal | Does Maven `verify` guarantee it alone? | What must be added |
| --- | --- | --- |
| Unit tests pass | Yes, if Surefire is bound properly and not skipped | Assert test counts, CI reports |
| Integration tests pass | Yes, if Failsafe has both goals and is not skipped | Test environment, test coverage, reports |
| Containers stopped | Not absolutely | Teardown phase + CI `finally`/TTL |
| JAR/WAR works in production | No | Staging smoke tests and runtime monitoring |
| Artifact has no CVEs | No | Dependency/security scans and policies |
| License/SBOM checked | No | SBOM generation and license check tools/rules |
| Published to Maven repository | No | `mvn deploy` or release automation with credentials |
| Migrations roll back safely | No | DB migration strategy/tests/backups |
| Tests cover all cases | No | Scenarios/quality policies, test design |
| Builds reproducible across machines | Not automatically | Pin plugin/dependency versions, JDK/CI environment |

**Correct mental model:** `verify` is an **aggregation milestone for configured checks**, prior to `install`/`deploy`. Actual quality depends on which gates are attached to the build and the evidence they produce.

## 13. What to know if the project uses Maven 4

This lesson targets Maven 3.9.x, because in Maven 3 **calling the `integration-test` phase directly does not proceed to `post-integration-test`**. Apache Maven 4 adds `before:` and `after:` phases and changes semantics when invoking a phase directly: current lifecycle documentation states Maven 4 will run necessary `post-integration-test` bindings even when a command stops at `integration-test`. Therefore, do not claim all Maven versions behave identically to Maven 3.

Nevertheless, **`verify` remains the milestone for checking Failsafe results** when `failsafe:verify` is bound, and remains the clearest way to express "run through the entire verification chain before `install`/`deploy`". When upgrading from Maven 3 to Maven 4, review lifecycle changes, plugin compatibility, and re-run CI verification cases before altering pipelines.

Do not use Maven 4's changes as an excuse to **omit `failsafe:verify`** from the POM: that is the goal that grades test results, distinct from whether Maven runs teardown.

## 14. Practice questions and answers

**Question 1.** A project configures Failsafe properly and runs `mvn integration-test` on Maven 3. An integration test fails on an assertion; is the build guaranteed to fail and the container guaranteed to stop?

**Answer:** No. Failsafe typically defers integration test failures; the command stops before `post-integration-test` and `verify`. Run `mvn verify` or `mvn clean verify` so cleanup runs and results are evaluated.

**Question 2.** `mvn package` succeeds. Can you conclude integration tests passed?

**Answer:** No. `package` runs before the integration-test phases. Only conclude from actual Failsafe runs that executed and were verified.

**Question 3.** If `failsafe:verify` is missing while `failsafe:integration-test` is present, what risk arises?

**Answer:** Assertion errors may be written to reports yet the build is not failed at the final stage, because Failsafe deferred failure reporting. Both goals must be bound.

**Question 4.** In the Java 17 exercise, after overriding `-Dit.expected=Status=WRONG`, what is expected to happen?

**Answer:** Failsafe IT records an assertion failure, Antrun `post-integration-test` deletes the fixture, and then Failsafe `verify` flags `BUILD FAILURE`. Unit tests still pass.

**Question 5.** `mvn verify` succeeds yet `target/failsafe-reports` is empty or missing. Can you conclude Failsafe passed?

**Answer:** No. Failsafe might be unbound, have no matching tests, or be skipped. Inspect the POM, execution logs, and test counts.

**Question 6.** If a Surefire unit test fails in the `test` phase, does Failsafe need to clean up the container created by `pre-integration-test`?

**Answer:** In this sequence `pre-integration-test` has not run yet, so the container/fixture from that phase was not created in the current Maven run. Leftover resources from prior runs or other CI jobs must be managed separately; do not rely on Failsafe to clean them.

**Question 7.** Why is `mvn -DskipITs verify` not proof that integration tests passed?

**Answer:** The `skipITs` flag tells Failsafe to skip integration tests. The build can succeed even though tests did not execute; enforce policies restricting skips and inspect real reports.

**Question 8.** If the `pre-integration-test` plugin fails to start the database, does `mvn verify` guarantee `post-integration-test` cleanup runs?

**Answer:** No. Maven can halt on the setup failure before reaching the post-phase. Design idempotent teardown/CI `finally` steps and manage external resource lifetimes.

**Question 9.** Why is `SomeIT.java` usually better than `SomeIntegrationTest.java` under default configuration?

**Answer:** `*IT` is scanned by Failsafe and does not match Surefire's default pattern; `*IntegrationTest` matches Surefire's `*Test` and can run too early before setup.

**Question 10.** To make Maven 3 complete unit tests, packaging, IT setup, IT execution, teardown, and fail if quality gates fail, which invocation should you choose?

**Answer:** `mvn -B clean verify` with both Failsafe goals, setup/teardown plugins, and quality gates bound to the appropriate phases.

## Official documentation for reference

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Apache Maven Failsafe Plugin — Introduction](https://maven.apache.org/surefire/maven-failsafe-plugin/)
- [Apache Maven Failsafe Plugin — Usage](https://maven.apache.org/surefire/maven-failsafe-plugin/usage.html)
- [Apache Maven Failsafe Plugin — integration-test Goal](https://maven.apache.org/surefire/maven-failsafe-plugin/integration-test-mojo.html)
- [Apache Maven Failsafe Plugin — verify Goal](https://maven.apache.org/surefire/maven-failsafe-plugin/verify-mojo.html)
- [Apache Maven Failsafe Plugin — Inclusions and Exclusions](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/inclusion-exclusion.html)
- [Apache Maven Surefire Plugin — Usage](https://maven.apache.org/surefire/maven-surefire-plugin/)
- [Apache Maven Antrun Plugin — Usage and Tasks](https://maven.apache.org/plugins/maven-antrun-plugin/usage.html)
- [Apache Maven — POM Reference](https://maven.apache.org/pom.html)
