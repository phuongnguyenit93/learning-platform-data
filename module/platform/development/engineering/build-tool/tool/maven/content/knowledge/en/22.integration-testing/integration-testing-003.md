# The integration-test Goal, the verify Goal, and How Maven Reports Test Failures

A Java project typically has fast **unit tests** that check individual functions or small components, and **integration tests** that verify multiple components collaborating: the application reading/writing data, connecting to services, loading configuration files, or running an HTTP scenario. Maven coordinates those steps using the **default build lifecycle**. For integration tests, the **Maven Failsafe Plugin** provides two key goals:

1. **`failsafe:integration-test`**: discovers and runs integration tests; writes results to reports and a **summary file**. When a test assertion fails, this goal is designed not to immediately report a build failure in a way that would prevent Maven from running subsequent cleanup phases.
2. **`failsafe:verify`**: reads Failsafe's summary, **verifies the results**, and reports a build failure in the `verify` phase if the integration tests do not satisfy the configured policy.

**Distinguishing goal and phase:** `integration-test` and `verify` are both names of **phases** in the default lifecycle and appear in the names of plugin **goals**. They are not the same concept:

- `mvn integration-test`: tells Maven to run the lifecycle **up to the `integration-test` phase**, excluding `post-integration-test` and `verify`.
- `mvn verify`: tells Maven to run the lifecycle **up to the `verify` phase**, which can include setup, running integration tests, cleanup, and result verification.
- `mvn failsafe:integration-test` or `mvn failsafe:verify`: invokes a **goal directly**, without automatically running all preceding phases.

Therefore, for a build with an integration-test environment, **normally invoke `mvn verify`, do not stop at `mvn integration-test`**.

Flow diagram suited to a Java JAR project with unit and integration tests:

```text
mvn clean verify
  |
  +-- clean lifecycle: clean:clean
  |
  +-- default lifecycle (packaging jar)
       |
       +-- compile                   compiler:compile
       +-- test-compile              compiler:testCompile
       +-- test                      surefire:test
       |
       +-- package                   jar:jar
       |
       +-- pre-integration-test      prepare data / services (if bound)
       |
       +-- integration-test          failsafe:integration-test (if bound)
       |                                 |
       |                                 +-- run IT cases
       |                                 +-- write failsafe-reports
       |                                 +-- write failsafe-summary.xml
       |                                 +-- deferred test failure
       |
       +-- post-integration-test     clean up environment (if bound)
       |
       +-- verify                    failsafe:verify (if bound)
                                         |
                                         +-- read summary
                                         +-- report BUILD FAILURE if ITs did not pass
```

This is a **conceptual model diagram**, not an exhaustive list of every lifecycle phase and not a guarantee that cleanup always runs regardless of infrastructure errors. If compilation fails, plugin resolution fails, the Maven process is killed, or the setup step throws an exception, the build can still stop **before `post-integration-test`**. Failsafe's "deferred failure" behavior primarily handles **test results**, not an all-encompassing `try/finally` mechanism for every error.

This lesson uses **Maven 3.6.3+**, **JDK 17+**, **Maven Failsafe Plugin 3.6.1**, **Surefire 3.6.1**, **JUnit Jupiter 5.11.4**, and **Maven Antrun Plugin 3.1.0** in the examples. These versions are chosen to demonstrate a deterministic build setup, not claimed to be the latest at all times.

## 1. Phase, goal, and plugin: three distinct layers

| Term | Example | Meaning |
| --- | --- | --- |
| Lifecycle phase | `integration-test` | Stage for running goals bound to the integration-test phase. |
| Lifecycle phase | `verify` | Stage concluding quality checks on the artifact before later phases. |
| Plugin | `org.apache.maven.plugins:maven-failsafe-plugin` | Artifact providing the execution and verification mechanism for integration tests. |
| Plugin goal | `failsafe:integration-test` | Executes integration tests and saves results. |
| Plugin goal | `failsafe:verify` | Reads/evaluates integration test results. |
| Unit-test plugin | `maven-surefire-plugin` | Usually runs unit tests in the `test` phase. |
| Test framework | JUnit Jupiter | `@Test`, assertions, and the TestEngine executing test methods. |
| Setup/cleanup goal | `antrun:run` in the lab | Creates/deletes fixtures to simulate an integration environment. |

Both Failsafe goals have appropriate **default phases**, yet **Maven does not automatically add Failsafe to every `jar` project**. To have them run on `mvn verify`, the project must declare a **plugin execution** or equivalent binding mechanism.

Do not confuse the **Maven Failsafe Plugin** with JUnit's mechanism: Failsafe is build integration; JUnit provides assertions and test method discovery. A test class with `@Test` that fails Failsafe's discovery rules or lacks a suitable engine can still fail to run.

### 1.1. Why doesn't Failsafe run by default in every project?

Maven does not know which projects have an external database, Docker container, HTTP server, or fixtures to start, and does not want to run slow integration tests in every simple build. **Unit tests** fit the `test` phase; integration tests often require setup, a packaged artifact, and dedicated cleanup. Hence the POM author must declare Failsafe along with the environment the application requires.

### 1.2. Difference between a goal and a phase of the same name

```bash
mvn verify
```

runs a **phase**. By contrast:

```bash
mvn org.apache.maven.plugins:maven-failsafe-plugin:3.6.1:verify
```

runs **a goal directly**. The `verify` goal does not automatically walk back through the entire lifecycle to compile tests, start services, and run `integration-test`.

If the summary file does not yet exist, is stale, or is in the wrong place, invoking `verify` directly may fail to evaluate the run you expect. **Prefer `mvn clean verify` on a properly configured project**, rather than chaining two separate goals in the shell and forgetting cleanup.

## 2. Phases serving integration tests

Maven's default lifecycle includes notable phases:

| Phase | Role |
| --- | --- |
| `validate` | Validates project configuration per bound goals. |
| `compile` | Compiles main sources. |
| `test-compile` | Compiles test sources. |
| `test` | Runs unit tests (typically via Surefire). |
| `package` | Creates the JAR/WAR or appropriate artifact. |
| `pre-integration-test` | Prepares the environment needed for ITs (if goals are bound). |
| **`integration-test`** | Runs integration tests (Failsafe when bound). |
| **`post-integration-test`** | Cleans up services, files/fixtures, containers… (if bound). |
| **`verify`** | Evaluates integration check results and quality gates. |
| `install` | Installs the artifact into the local Maven repository if prior phases pass. |
| `deploy` | Publishes the artifact to an authorized remote repository, after prior phases. |

For `jar` packaging, the Surefire goal normally has a default binding at `test`; **Failsafe `integration-test`/`verify` require declaring executions** in the POM or an appropriate parent. The `pre-integration-test` and `post-integration-test` phases do not automatically start or stop a database: another plugin or script is **bound** to perform that work.

### 2.1. A mistake that disables the entire teardown strategy

Suppose you bind `surefire:test` or a plugin that halts the build immediately on an assertion failure in the **`integration-test` phase**. Maven can stop before `post-integration-test`, leaving servers or containers running.

Failsafe handles this differently:
- In `integration-test`: runs tests, records results for later inspection.
- `post-integration-test`: Maven gets a chance to run the environment cleanup step.
- In `verify`: the Failsafe goal reads the summary and only then reports result failures.

**Do not treat this as an absolute cleanup guarantee.** A crashed test fork JVM, missing artifact, Plugin Class Realm error, killed JVM, CI timeout, or an exception thrown by a setup/teardown plugin can still halt the lifecycle unexpectedly. In CI, keep **pipeline-level fallback cleanup** for expensive or shared resources.

## 3. How the two Failsafe goals coordinate via the summary file

### 3.1. `failsafe:integration-test`

Apache Maven documentation describes this goal:
- Requires a Maven project and resolved test-scope dependencies.
- Has `integration-test` as its default phase.
- Runs integration tests per matching include/exclude/test selectors.
- Writes reports in `target/failsafe-reports` (by default).
- Writes **`failsafe-summary.xml`** for the `verify` goal to read later.

Default path:

```text
target/failsafe-reports/failsafe-summary.xml
```

The summary is an **internal report artifact** of Failsafe, not a POM, not a JUnit source file, and not a user-authored file to "override results".

### 3.2. `failsafe:verify`

This goal:
- Has `verify` as its default phase.
- Reads the summary file from the configured Failsafe `integration-test` run.
- Checks test failures/errors and policies such as `failIfNoTests`.
- If results fail and ignoring is not configured, reports a build failure at the `verify` phase.

Both goals must use the **same summary path** when customized. Changing `summaryFile` for only one goal/execution can cause `verify` to read the wrong file or fail to find the integration test run data.

### 3.3. Distinguishing test reports from the summary file

A run can produce:

```text
target/
  surefire-reports/
    TEST-dev.training.integration.GreetingServiceTest.xml
    dev.training.integration.GreetingServiceTest.txt
  failsafe-reports/
    TEST-dev.training.integration.GreetingServiceIT.xml
    dev.training.integration.GreetingServiceIT.txt
    failsafe-summary.xml
```

**Surefire reports** and **Failsafe reports** belong to two different plugins. `TEST-*.xml` files are typically used by CI to read individual test suite/case results; `failsafe-summary.xml` is especially important because **the `verify` goal uses it to decide the outcome**.

Do not write scripts assuming the summary and JUnit XML reports share the same structure, or substitute a `TEST-*.xml` file for the summary. XML field details may change across plugin versions; production parsers should consult the schema/documentation of the exact version rather than guessing contents.

### 3.4. Why two goals instead of a single goal?

Suppose an integration test creates a DB container in the `pre-` phase, a test assertion fails, and the `post-` phase needs to stop the container. If a Maven failure were raised immediately during `integration-test`, cleanup might not run. The **run now, verify later** design separates **executing tests** from **making the final failure decision**.

Key takeaway: a test log showing `Failures: 1` in the `integration-test` phase without `BUILD FAILURE` at that moment **does not mean the error was ignored**. Check `failsafe:verify` and the exit code of the full `mvn verify` command.

## 4. Configuring Failsafe in the POM

A standard plugin snippet for a `jar` project with integration tests:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.6.1</version>
    <executions>
        <execution>
            <id>integration-tests</id>
            <goals>
                <goal>integration-test</goal>
                <goal>verify</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

This is an XML snippet **inside `<build><plugins>`**, not a standalone POM. Both plugin goals have appropriate default phases, so `<phase>` does not need to be specified in this example. When Maven reaches the corresponding phase, it executes the bound goal.

**Attention:** if you only declare the Failsafe artifact with a version without declaring `<executions>` (or another binding mechanism), a `jar` project will **not automatically** run the Failsafe goals on `mvn verify`. This differs from Surefire, which already has a default binding at `test` for `jar` packaging.

### 4.1. Can two separate executions be used?

Yes. For complex configurations, you can bind:
- `integration-test` to the `integration-test` phase.
- `verify` to the `verify` phase.

When using separate executions, keep version, summary location, and properties consistent; do not accidentally bind `verify` to the `integration-test` phase. The snippet above uses **one execution containing two goals with their corresponding default phases**, which is easier to read for the lab.

### 4.2. What happens if you only run `mvn integration-test`?

Maven runs all phases up to and **including** `integration-test`, **but does not run `post-integration-test` or `verify`**. With Failsafe, an assertion failure may have been written to the summary while the command still exits with success because `failsafe:verify` has not run.

This is precisely why Maven documentation recommends **not calling the `integration-test` phase as the final endpoint of a pipeline**. Use `mvn verify` so cleanup and verification are executed.

## 5. Surefire and Failsafe: scope of responsibilities

| Criterion | Surefire | Failsafe |
| --- | --- | --- |
| Primary purpose | Unit tests | Integration tests |
| Test execution goal | `surefire:test` | `failsafe:integration-test` |
| Separate evaluation goal | Test outcome is usually handled immediately in `surefire:test` | `failsafe:verify` reads summary |
| Commonly used lifecycle phases | `test` | `integration-test` and `verify` |
| Auto-binding for `jar` packaging | Usually yes | Usually **no**; requires execution |
| Default test class patterns | `Test*.java`, `*Test.java`, `*Tests.java`, `*TestCase.java` | `IT*.java`, `*IT.java`, `*ITCase.java` |
| Default reports | `target/surefire-reports` | `target/failsafe-reports` |
| Requires JUnit/TestNG engine | Yes, when required by the framework | Yes, when required by the framework |
| Suitable for tests needing multi-phase setup/teardown | Not its primary purpose | Yes |

Class naming is only a **default discovery convention**, not an absolute mechanism to distinguish tests. You can customize includes/excludes in both plugins. If misconfigured so that **Surefire** runs `*IT` in the `test` phase, integration tests can run **before `package`**, and a failure can prevent subsequent setup/cleanup.

### 5.1. Why do both plugins depend on the test framework?

Both run compiled **test classes** and can use the same JUnit Platform/Jupiter engine when versions are compatible. The JUnit dependency in the POM usually has `scope=test`, whereas Surefire/Failsafe are Maven **build plugins**, not application test dependencies.

Example:

```xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
```

JUnit Jupiter supplies the appropriate API and engine. In the Surefire/Failsafe **3.6.x** line, JUnit Platform is the unified mechanism for running supported frameworks. Do not apply these provider rules as if all Surefire 2.x versions behave identically.

## 6. Java 17 lab: setup fixture → integration-test → teardown → verify

We will create a simple Java program consisting of:
- A service that reads content from a file and formats a message.
- A unit test checking string formatting, **without external files**.
- An integration test checking the service reading a file **created by lifecycle setup**.
- A Maven Antrun execution creating the fixture in `pre-integration-test` and an execution deleting the fixture in `post-integration-test`.
- Maven Surefire in `test` and Maven Failsafe in `integration-test`, `verify`.

No HTTP server, database, or Docker is needed; however, **this is still a meaningful hands-on integration test**, because it tests the collaboration of application service, filesystem, and environment prepared by the build lifecycle. In a real project, the environment may be a database, queue, HTTP service, or container.

### 6.1. Prerequisites and directory tree

Requirements:
- JDK 17+ with `javac` and `java`.
- Maven 3.6.3+ compatible with the selected plugin versions.
- Access to Maven Central or an authorized mirror on the first run if not yet in local cache.
- Write permissions in the project `target` directory and local Maven repository.

```text
failsafe-integration-lab/
├── pom.xml
└── src/
    ├── main/java/dev/training/integration/
    │   ├── GreetingService.java
    │   └── App.java
    └── test/java/dev/training/integration/
        ├── GreetingServiceTest.java
        └── GreetingServiceIT.java
```

The two test classes have **different** names to match discovery rules:
- `GreetingServiceTest`: Surefire, in the `test` phase.
- `GreetingServiceIT`: Failsafe, in the `integration-test` phase.

Linux/macOS, from the directory where you want to create the project:

```bash
mkdir -p failsafe-integration-lab/src/main/java/dev/training/integration
mkdir -p failsafe-integration-lab/src/test/java/dev/training/integration
cd failsafe-integration-lab
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path "failsafe-integration-lab/src/main/java/dev/training/integration" | Out-Null
New-Item -ItemType Directory -Force -Path "failsafe-integration-lab/src/test/java/dev/training/integration" | Out-Null
Set-Location failsafe-integration-lab
```

Subsequent commands assume the **current working directory is `failsafe-integration-lab`**, and code blocks marked with a file path represent the **entire contents of the corresponding file**.

### 6.2. Complete Maven POM: `pom.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.training.integration</groupId>
    <artifactId>failsafe-integration-lab</artifactId>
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
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.14.1</version>
            </plugin>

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
                                <mkdir dir="${project.build.directory}/it-env"/>
                                <echo file="${project.build.directory}/it-env/greeting.txt">Maven</echo>
                            </target>
                        </configuration>
                    </execution>

                    <execution>
                        <id>clean-it-fixture</id>
                        <phase>post-integration-test</phase>
                        <goals>
                            <goal>run</goal>
                        </goals>
                        <configuration>
                            <target>
                                <delete dir="${project.build.directory}/it-env"
                                        quiet="true"/>
                            </target>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.6.1</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                    <systemPropertyVariables>
                        <demo.fixture>${project.build.directory}/it-env/greeting.txt</demo.fixture>
                    </systemPropertyVariables>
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
        </plugins>
    </build>
</project>
```

**Configuration breakdown:**

1. `<packaging>jar</packaging>`: with this packaging, Surefire already has a default binding at the `test` phase.
2. `<maven.compiler.release>17</maven.compiler.release>`: main/test sources are compiled targeting Java 17.
3. `junit-jupiter` uses `scope=test` to provide API and engine; it does not pull JUnit into the application's runtime dependencies.
4. `maven-antrun-plugin`: one `run` goal creates the fixture file in `pre-integration-test`, then another `run` goal deletes the directory in `post-integration-test`.
5. `maven-failsafe-plugin`: the two goals are bound to their default phases `integration-test` and `verify`. This is **mandatory for `mvn verify` to actually run ITs** in the lab.
6. `<systemPropertyVariables>`: passes the fixture path to the test JVM via the `demo.fixture` property. The test does not have to guess the current working directory.
7. `failIfNoTests=true` in Surefire and Failsafe: this is a **lab-specific policy** to detect if test discovery failed to run properly. Do not apply it blindly to `pom` modules or valid modules without tests.
8. `maven-jar-plugin` has a pinned version; integration tests run **after `package`**, so the JAR artifact has already been built before the `integration-test` phase if prior phases succeeded.

**Regarding cleanup:** Maven Antrun Plugin uses Apache Ant tasks `mkdir`, `echo`, and `delete`. In the lab, `delete` only removes `target/it-env` created by the project's own prepare step. **Do not replace it with a fixed path outside `target` or recursively delete a directory outside the project's scope.**

### 6.3. Java application service: `GreetingService.java`

File `src/main/java/dev/training/integration/GreetingService.java`:

```java
package dev.training.integration;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class GreetingService {

    public String format(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return "Hello, " + name.strip() + "!";
    }

    public String readAndFormat(Path file) throws IOException {
        String name = Files.readString(file, StandardCharsets.UTF_8);
        return format(name);
    }
}
```

Two functions:
- `format` is pure logic; a unit test can check it without an environment.
- `readAndFormat` combines JDK file I/O with formatting logic, well-suited to test against a fixture set up by the build.

Both `String.strip()` and `Files.readString` are available on Java 17. `IOException` is propagated so the integration test knows when the file is missing rather than swallowing it.

### 6.4. Java `main` to verify standalone behavior: `App.java`

File `src/main/java/dev/training/integration/App.java`:

```java
package dev.training.integration;

public final class App {

    private App() {
    }

    public static void main(String[] args) {
        System.out.println(new GreetingService().format(" Maven "));
    }
}
```

This class does not require JUnit or the filesystem. When run after Maven compiles successfully:

Linux/macOS:

```bash
java -cp target/classes dev.training.integration.App
```

Windows PowerShell:

```powershell
java -cp target\classes dev.training.integration.App
```

**Exact stdout of the Java application:**

```text
Hello, Maven!
```

This is the output of `App.main`, **not the verbatim stdout of Maven/Failsafe**, which includes goal names, test counts, and logs.

### 6.5. Unit test for pure logic: `GreetingServiceTest.java`

File `src/test/java/dev/training/integration/GreetingServiceTest.java`:

```java
package dev.training.integration;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class GreetingServiceTest {

    private final GreetingService service = new GreetingService();

    @Test
    void formatsGreeting() {
        assertEquals("Hello, Maven!", service.format("  Maven  "));
    }

    @Test
    void rejectsBlankName() {
        assertThrows(IllegalArgumentException.class,
            () -> service.format("   "));
    }
}
```

The class named `GreetingServiceTest` matches Surefire's `**/*Test.java` rule and has **2 JUnit Jupiter methods**. It needs no fixture or `target/it-env` file. Both tests are expected to run in the `test` phase before Maven creates the integration test environment.

### 6.6. Integration test for the prepared fixture: `GreetingServiceIT.java`

File `src/test/java/dev/training/integration/GreetingServiceIT.java`:

```java
package dev.training.integration;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

class GreetingServiceIT {

    private final GreetingService service = new GreetingService();

    @Test
    void readsFixturePreparedByIntegrationLifecycle() throws IOException {
        String fileName = System.getProperty("demo.fixture");
        assertNotNull(fileName, "Maven must supply demo.fixture");

        Path fixture = Path.of(fileName);
        assertTrue(Files.isRegularFile(fixture),
            "pre-integration-test should create the fixture");

        assertEquals("Hello, Maven!", service.readAndFormat(fixture));
    }
}
```

Key points:
- Class name **`GreetingServiceIT`** matches Failsafe's default includes `**/*IT.java`.
- `System.getProperty("demo.fixture")` receives the path passed into the test JVM by Failsafe's configuration.
- `assertTrue(Files.isRegularFile(fixture))` proves the environment was provisioned.
- `readAndFormat` tests the collaboration: Maven lifecycle setup → file I/O → application.
- `assertEquals` verifies the fixture contents and application logic align.
- There is no network, Docker, database, or credentials, so the lesson can run completely locally with a suitable JDK/Maven.

In production environments, integration tests typically check more systems; this is a small example to demonstrate the **Failsafe/phase mechanism**, not a complex integration architecture template.

### 6.7. Running the full workflow properly

From the project directory:

```bash
mvn -version
mvn -B -ntp clean verify
```

With compatible JDK/Maven/repositories:
1. Maven deletes the old `target`.
2. Compiler Plugin compiles main/test code.
3. **Surefire** runs the 2 unit tests of `GreetingServiceTest` in the `test` phase.
4. JAR Plugin creates `target/failsafe-integration-lab-1.0.0.jar` in the `package` phase.
5. **Antrun prepare** creates `target/it-env/greeting.txt` containing `Maven`.
6. **Failsafe integration-test** selects `GreetingServiceIT` and runs **1 integration test**, writing reports and summary.
7. **Antrun cleanup** deletes the `target/it-env` directory.
8. **Failsafe verify** reads the summary, sees the test passed, and lets the build finish with `BUILD SUCCESS` if there are no other errors.

**Expected test statistics:**

```text
Surefire: Tests run: 2, Failures: 0, Errors: 0, Skipped: 0
Failsafe: Tests run: 1, Failures: 0, Errors: 0, Skipped: 0
```

These are **two summary lines of test statistics**, not verbatim Maven stdout. The console may print `[INFO]`, test class names, execution speed, plugin logs, and message ordering differently. Check the **reports directories and actual exit code** to confirm.

### 6.8. Inspecting reports after `mvn verify` completes

Typical generated files:

```text
target/
  surefire-reports/
    TEST-dev.training.integration.GreetingServiceTest.xml
    dev.training.integration.GreetingServiceTest.txt
  failsafe-reports/
    TEST-dev.training.integration.GreetingServiceIT.xml
    dev.training.integration.GreetingServiceIT.txt
    failsafe-summary.xml
```

`TEST-*.xml` XML reports describe test suites/cases, helping CI aggregate results. Failsafe's summary file is used by the **`verify` goal**. Filenames may change if a different report suffix/directory is configured.

Linux/macOS:

```bash
ls target/surefire-reports
ls target/failsafe-reports
```

PowerShell:

```powershell
Get-ChildItem -Path target/surefire-reports
Get-ChildItem -Path target/failsafe-reports
```

After a successful `verify`, **`target/it-env` is gone** due to the cleanup execution. This proves lifecycle setup/cleanup works in the lab. **Do not delete `target/failsafe-reports` during cleanup**, because that data is required by `failsafe:verify` and CI.

## 7. Creating an integration-test failure to observe deferred failure

Try this on a recoverable lab copy. In `GreetingServiceIT.java`, replace only:

```java
assertEquals("Hello, Maven!", service.readAndFormat(fixture));
```

with:

```java
assertEquals("Hello, Java!", service.readAndFormat(fixture));
```

This is a **single replacement line inside the test method**, not a standalone Java class. Since the actual fixture contains `Maven`, the service returns `Hello, Maven!`, so the new assertion will fail.

Run:

```bash
mvn -B -ntp clean verify
```

Observe:
- Surefire unit tests still pass.
- Failsafe `integration-test` sees an **assertion failure**.
- Maven still gets a chance to execute `clean-it-fixture` in the `post-integration-test` phase.
- Failsafe `verify` reads the summary and reports the failure; the overall command ends with **BUILD FAILURE** and a non-zero exit status per default Failsafe behavior.
- The `target/it-env` folder has been deleted if the teardown step succeeded; `target/failsafe-reports` remains available for investigation.

**Experiment expectation table:**

| Component | Result |
| --- | --- |
| Surefire unit tests | 2 passed |
| Failsafe IT test | 1 failed assertion |
| `pre-integration-test` | Created fixture |
| `post-integration-test` | Deleted fixture |
| `failsafe:verify` | Reported test failure and failed the build |
| `target/failsafe-reports` | Still contains diagnostic data |

**Very important:** Do not assume verbatim stack traces, summary XML fields, or log ordering. Results may differ if there are environment errors, missing plugin artifacts, a crashed JVM fork, or a teardown error. The flow above illustrates a **normal assertion failure** that Failsafe is designed to defer.

After the experiment, **restore the assertion to `"Hello, Maven!"`**, then re-run `mvn clean verify` to get a PASS build before continuing.

## 8. Why should you not stop at `mvn integration-test`?

If you run from the lab project:

```bash
mvn -B -ntp clean integration-test
```

Maven stops after the `integration-test` phase:
- Setup created `target/it-env`.
- Failsafe ran ITs (if goals were bound and the project built that far).
- **`post-integration-test` did not run**, so the fixture may still be on disk.
- **`failsafe:verify` did not run**, so test failures have not been converted into a build failure along the normal path.

Even if the `integration-test` goal reported an assertion error in the logs, **the final exit code may not reflect that failure**. This is not a bug; you asked to stop the lifecycle too early.

If you try running:

```bash
mvn org.apache.maven.plugins:maven-failsafe-plugin:3.6.1:verify
```

immediately afterward, `verify` may read the old/existing summary, yet **this is still not a full substitute for `post-integration-test`**, and carries risk if the preceding run was incomplete. To finish the workflow properly, return to `mvn clean verify` (or a multi-step pipeline designed with explicit teardown), rather than treating a standalone goal call as a recommended model.

### 8.1. Why can CI easily produce a "false green"?

If a pipeline runs `mvn integration-test` and only checks the exit code without running `mvn verify`, an integration assertion failure could be written to the report while the pipeline still exits with success.

For projects using Failsafe, **the release gate must wait for the `verify` phase** (or an intentional equivalent result-checking mechanism). Do not release an artifact simply because `integration-test` finished while skipping result verification.

## 9. Test failure, test error, and infrastructure error: not the same thing

### 9.1. Assertion failure

For example:

```java
assertEquals("Hello, Java!", "Hello, Maven!");
```

This is an **illustrative assertion snippet inside a test method**. JUnit reports a mismatch between expected and actual values; Failsafe records a **failure**. Deferred failure is designed for this scenario.

### 9.2. Test error due to exception

For example, `Files.readString` throws `IOException` because the fixture is missing. JUnit/Failsafe can record a test **error**. In scenarios where tests run and the provider can write results, Failsafe typically defers **test errors** just like test failures so the teardown phase has a chance to run.

However, when the test JVM is killed abruptly, loses connection to the fork, or the provider/plugin crashes, do not assume the summary was written successfully or that cleanup will still run.

### 9.3. Compilation failure

If a Java test has a wrong `@Test` import or syntax error, Maven fails in `compiler:testCompile`, **before reaching `pre-integration-test`**. Failsafe has not run, and there is no new test summary.

### 9.4. Setup failure

If Antrun in `pre-integration-test` cannot create the fixture due to permissions or invalid Ant configuration, Maven can halt immediately; deferred test failure has no opportunity to happen. Partially provisioned resources need fallback cleanup in CI if there is risk.

### 9.5. Teardown failure

If `post-integration-test` fails to delete the fixture, Maven can report a build failure **at the cleanup goal**, even if all integration test assertions passed. Do not mask this error by looking only at test counts.

### 9.6. Failsafe verify failure

When the summary shows test failures/errors, `failsafe:verify` fails the build in the `verify` phase under the default configuration. This is the **deferred failure reporting** we want in this lesson.

**Diagnostic table:**

| Symptom | Common phase | Is it a Failsafe deferred test failure? |
| --- | --- | --- |
| Expected/actual assertion mismatch | `failsafe:integration-test` | Yes, if the test result is recorded. |
| Test method throws an exception | `failsafe:integration-test` | Usually yes, if the provider still records the result. |
| Java test fails to compile | `compiler:testCompile` | No. |
| Maven cannot download Failsafe Plugin | Plugin resolution | No. |
| DB/container fails to start | `pre-integration-test` | No. |
| JVM OOM/unexpectedly killed | Test execution infrastructure | Cannot promise deferral/cleanup. |
| Fixture/container cleanup fails | `post-integration-test` | No, this is a teardown failure. |
| Summary read shows failed tests | `failsafe:verify` | This is the **final failure reporting** step. |

## 10. How to select the right integration-test class

Failsafe 3.6.1 defaults to looking for class names like:

```text
**/IT*.java
**/*IT.java
**/*ITCase.java
```

These are **patterns corresponding to test source/class naming**, not meaning the plugin executes `.java` files directly. Maven Compiler Plugin compiles test sources in `test-compile`; Failsafe finds compiled classes and the framework engine executes `@Test` methods.

Example:

| Class name | Surefire default? | Failsafe default? |
| --- | --- | --- |
| `GreetingServiceTest` | Yes | No |
| `GreetingServiceIT` | No | Yes |
| `ITGreetingService` | No | Yes |
| `GreetingServiceITCase` | No | Yes |
| `GreetingServiceSpec` | No | No, unless configured additionally |

In the lab, `GreetingServiceTest` and `GreetingServiceIT` are separate so they do not run twice. When customizing includes/excludes, ensure a test suite is not unintentionally executed by both Surefire and Failsafe.

### 10.1. Selecting a single integration-test class

Failsafe uses a dedicated selector property named **`it.test`**. From the lab directory:

```bash
mvn -B -ntp clean verify -Dit.test=GreetingServiceIT
```

The Failsafe goal selects the matching class, while Surefire can still run unit tests per normal configuration. If the class name does not exist, the `failIfNoSpecifiedTests` policy or corresponding configuration can raise an error. **Do not use `-Dtest=...` and assume it controls Failsafe**; `-Dtest` is Surefire's convention, whereas Failsafe uses `-Dit.test`.

### 10.2. Selecting a specific test method

Failsafe also has a mechanism to select class/method via a selector compatible with the plugin version. For example:

```bash
mvn -B -ntp clean verify "-Dit.test=GreetingServiceIT#readsFixturePreparedByIntegrationLifecycle"
```

Quotes avoid shell parsing issues with `#` or special characters. The test method must exist and be discovered by the engine. Running a subset does not allow concluding that unselected tests all passed.

### 10.3. Filtering by JUnit Jupiter tags

If tests have `@Tag("integration")`, Failsafe/JUnit Platform supports group/tag filtering on compatible versions. Annotation example:

```java
@Test
@org.junit.jupiter.api.Tag("integration")
void readsFixturePreparedByIntegrationLifecycle() throws IOException {
    // Test body same as lab, omitted in this illustrative snippet.
}
```

This is an **illustrative Java snippet showing annotation placement**, not a standalone file or something to substitute into the lab. Do not add placeholder comments to the lab code when wanting to run it; the full `GreetingServiceIT.java` file is in section 6.6.

Filtering via property:

```bash
mvn clean verify -Dgroups=integration
```

Because `groups` can affect both Surefire and Failsafe when both use JUnit Platform, **do not use this command to conclude unit tests still ran completely**; check each plugin's report. If you only want to filter Failsafe, configure `groups` inside the Failsafe plugin or a profile dedicated to integration tests.

## 11. Skipping integration tests: flags that easily cause confusion

**Especially with Failsafe 3.6.1**, flag meanings differ from older tutorials.

| Flag / option | Surefire unit tests | Failsafe integration tests | Test source compilation |
| --- | --- | --- | --- |
| No skip | Runs | Runs if Failsafe is bound properly | Yes |
| **`-DskipITs`** | Still runs | **Skips IT execution** | Still compiles test sources normally |
| **`-DskipTests`** | **Skips Surefire execution** | **Does not automatically skip Failsafe in 3.6.x** | Still compiles test sources normally |
| **`-Dmaven.test.skip=true`** | Skips per standard plugins | Skips per standard plugins | Compiler Plugin skips test compilation |
| `<testFailureIgnore>true</testFailureIgnore>` | Not a skip flag | Failsafe can still run tests without failing the build on test results | Unchanged by this flag alone |

**Version change note:** *What's New in Surefire 3.6.x* states clearly that **Failsafe `skipTests` was deprecated and is no longer bound to the `skipTests` user property**. To skip ITs in Failsafe 3.6.1, use **`-DskipITs`**. However, an explicit XML `<skipTests>true</skipTests>` configuration in Failsafe may still be accepted per the plugin docs.

### 11.1. Examples in the lab

Skip only Failsafe IT tests:

```bash
mvn -B -ntp clean verify -DskipITs
```

Skip only Surefire unit tests in common 3.6.1 setups:

```bash
mvn -B -ntp clean verify -DskipTests
```

Skip both test compilation and execution per standard plugins:

```bash
mvn -B -ntp clean verify -Dmaven.test.skip=true
```

**Very important trap:** `-DskipITs` only instructs **Failsafe to skip running ITs**. It **does not automatically disable Antrun executions** bound to `pre-integration-test` and `post-integration-test`. In the lab, they can still create/delete the fixture file even when ITs are skipped. For systems with expensive containers, configure a conditional profile/property to disable **both setup and teardown** when intentionally skipping integration tests.

### 11.2. Do not use skip as a "QA PASS" criterion

`mvn verify -DskipITs` can complete successfully yet **does not prove integration tests passed**. When releasing an artifact, rely on a pipeline where integration tests actually ran, or an explicit policy for exempted runs.

## 12. `failIfNoTests`, `failIfNoSpecifiedTests`, and `testFailureIgnore`

Three flags serve three different scenarios:

| Parameter | Meaning | Risk if misused |
| --- | --- | --- |
| `failIfNoTests` | Reports an error if no tests ran under the goal's policy when tests are expected. | Applying to all `pom` modules or valid modules without ITs causes unwanted failures. |
| `failIfNoSpecifiedTests` | Should it error if a specific selector like `it.test` matches no tests? | Disabling it can hide typos in CI. |
| `testFailureIgnore` | Does not fail the build due to failing test results. | Allows releasing artifacts while IT failures still exist. |

In the lab we set `<failIfNoTests>true</failIfNoTests>` for both Surefire and Failsafe because **we know in advance there is one unit test class and one IT class**. When applying this to a multi-module Maven project, set the policy per module rather than copying it unconditionally into the aggregator parent.

### 12.1. Should testFailureIgnore be used?

Normally **not** at a release gate:

```xml
<configuration>
    <testFailureIgnore>true</testFailureIgnore>
</configuration>
```

This configuration snippet can be used for experiments/diagnostics, **not a recommendation for production POMs**. If you need to collect multiple reports even when tests fail, let Failsafe write reports, perform cleanup, and **evaluate failure at `verify`** rather than permanently enabling ignore.

### 12.2. Test failure vs. no-tests failure

If no integration tests are discovered while `failIfNoTests=false`, the build can report success even if the project used to have ITs. Conversely, `failIfNoTests=true` can fail a project not designed to have tests.

In CI:
- Identify which modules must have ITs.
- Record minimum expected test counts when appropriate.
- Check report files from the current build run, avoiding stale files.
- If selecting a single test class, keep `failIfNoSpecifiedTests` enabled so typos do not pass silently.
- Do not treat a missing report as success.

## 13. Checking build status: using exit code, reports, and goal logs

A reliable strategy:
1. **Check the actual CI command:** `mvn verify` or only `mvn integration-test`?
2. **Check Failsafe execution bindings:** are both goals present?
3. **Check stdout/stderr:** which goal failed, what are the test counts?
4. **Check `target/failsafe-reports/`:** suite XML reports, test names, and summary.
5. **Check the exit code of `mvn verify`:** if non-zero, the pipeline must treat it as failed.
6. **Check cleanup:** were fixtures/containers cleaned up; if not, trigger fallback teardown per policy.
7. **Do not use stale reports:** run `mvn clean verify` or cross-check timestamps/artifacts when investigating.

### 13.1. Should you just grep for BUILD SUCCESS?

No. A command might only have run `mvn test` (not reaching `integration-test`) or `mvn integration-test` (not reaching `verify`). Even if `BUILD SUCCESS` is printed, that does not prove **the right IT suite and result verification** ran. Verify goal logs, reports, and the CI command.

### 13.2. Should you rely on a single report file?

No. `failsafe-summary.xml` is the input for Failsafe `verify` to evaluate results; `TEST-*.xml` describes test cases. In a multi-module build, each module can have its own summary/report files. Looking only at a root file can miss failures in other modules.

### 13.3. What is the exact output of the lab?

- `java -cp target/classes dev.training.integration.App`: **exactly one line** `Hello, Maven!` on stdout.
- `mvn clean verify` when tests pass: Maven logs vary by environment; expect Surefire **2 tests pass**, Failsafe **1 IT pass**, cleanup, and build success.
- `mvn clean verify` when changing the IT assertion: expect Failsafe **1 test failure**, cleanup still gets a chance to run, then build failure at `verify`.

Do not fabricate a stack trace as "execution output"; when teaching, state the conditions to verify and the expected report contents.

## 14. Common errors

### Error A — `mvn verify` does not run integration tests

Common causes:
- Maven Failsafe Plugin not declared in `<build><plugins>`.
- Plugin present but missing `<executions>` for `integration-test` and `verify`.
- Test class does not match `IT*.java` / `*IT.java` / `*ITCase.java`.
- `-DskipITs` is enabled, or the IT profile is not activated.
- Test framework/engine is missing from the test classpath.

**How to fix:** inspect the effective POM, test discovery, and goal logs. Do not simply add `maven-failsafe-plugin` to `<pluginManagement>` and expect it to run automatically.

### Error B — `mvn integration-test` reports success even though tests failed

This is usually Failsafe's **deferred failure behavior** because `verify` was not invoked. **Change the CI command to `mvn verify`**; do not turn Failsafe into a fail-early plugin to "fix" it.

### Error C — Cleanup does not run

Check whether CI stopped at `integration-test`, or whether an early build error occurred before `post-integration-test`. If external resources like containers/DBs are required, design **pipeline finally/always cleanup** outside Maven to handle CI cancellations/timeouts and infrastructure failures.

### Error D — `failsafe:verify` cannot find the summary

Possible causes: `failsafe:integration-test` has not run, `verify` was called directly outside the lifecycle, the summary was deleted by cleanup, or the two goals use different `summaryFile` paths. Do not create a fake XML file to make `verify` pass; run the proper lifecycle and check the summary path.

### Error E — `Tests run: 0` despite having a test class

Check:
- Is the test file in `src/test/java` and compiled into `target/test-classes`?
- Does the class name follow Failsafe conventions?
- Is JUnit `@Test` imported properly from `org.junit.jupiter.api.Test`?
- Does `junit-jupiter` include Jupiter Engine?
- Does the Maven/Failsafe version have a compatible JUnit Platform provider?
- Are `it.test`, tags, includes/excludes, `@Disabled`, or skip flags filtering out all tests?
- Which project/module is being executed?

### Error F — Tests run in both Surefire and Failsafe

Usually caused by Surefire's `includes` accidentally picking up `*IT`, or Failsafe's `includes` matching `*Test`. Consequence: tests run early, slowly, with duplicate side effects and misleading reports. Separate filenames and profiles/configurations cleanly.

### Error G — Unit tests fail, Failsafe is not called

Surefire runs in the `test` phase before Failsafe. If a unit test fails and halts Maven, the build will not reach `package` or `integration-test`. This is expected behavior; fix the unit tests before concluding Failsafe is broken.

### Error H — IT passes locally but fails on CI

Check JDK/Maven versions, file path separators, filesystem permissions, network environment, startup readiness, timing, cleanup, shared resources, and test dependencies. Avoid assertions based on fixed sleeps; prefer health checks, bounded polling with timeouts, independent fixtures, and environment isolation.

### Error I — Failsafe reports show failures yet the pipeline still deploys

Check:
- Did the pipeline only run `mvn integration-test`?
- Is `testFailureIgnore=true` or `maven.test.failure.ignore=true` set?
- Does a shell wrapper use `|| true`, swallowing the exit code?
- Is artifact publishing executed before `verify`?
- Is CI reading reports from the current build or cached files?

Release gates must depend on the **`verify` outcome** and quality policies, not merely logged test counts.

## 15. Multi-module Maven reactor and Failsafe

Consider a workspace:
```text
workspace/
├── pom.xml                 (packaging=pom)
├── service/
│   ├── pom.xml             (packaging=jar)
│   └── src/test/java/...IT.java
└── client/
    ├── pom.xml             (packaging=jar)
    └── src/test/java/...IT.java
```

When `mvn verify` runs from the root:
- Maven reactor processes modules according to dependency relationships and build order.
- Each `jar` module runs Failsafe executions if configured appropriately in its POM/parent.
- Test reports typically reside **inside each module's `target/failsafe-reports`**, not a single root directory.
- `pom` modules may have no ITs; apply `failIfNoTests` only to modules that genuinely require ITs.

CLI example selecting a module:

```bash
mvn -pl :service -am clean verify
```

`-pl` selects the module; `-am` includes required Maven reactor dependencies. However, if `service` needs a DB/server running outside Maven, `-am` itself **does not start that service**; setup steps/profiles/container orchestration are still required.

### 15.1. Collecting multi-module reports

A CI glob can use:

```text
**/target/failsafe-reports/TEST-*.xml
```

This is an **illustrative glob**, not a runnable shell command. Verify your CI provider's syntax and do not delete reports before uploading artifacts from a failed job.

### 15.2. Reactor failure and deferred failure

If a module has an IT failure in `verify`, Maven can stop/mark failure per reactor behavior, affecting downstream modules. Deferred failure **only ensures a teardown opportunity within the corresponding module/flow** as the lifecycle passes through `post-integration-test`; it is not "run every single module and fail only at the very end".

## 16. Profiles and integration test environments

Many teams want unit tests to run on every pull request, while integration tests run only in a specific pipeline/profile. You can use a Maven profile to activate Failsafe/setup, designed so that:
- If the profile is not active, do not infer that ITs ran.
- If the profile is active, bind the full **prepare → integration-test → cleanup → verify** chain.
- Do not skip Failsafe while still starting expensive services.
- Take credentials/endpoints from the CI secret manager; do not hardcode them in the POM.
- Record activated profiles so investigators know what the pipeline executed.
- On deploy, release policy should require IT results matching the commit/artifact.

Example profile enabled only when specified:

```bash
mvn -Pwith-it clean verify
```

This command **is meaningful only when the POM actually defines the `with-it` profile**. This is an illustrative invocation, not a pre-configured profile in the lab. The lab in section 6 intentionally enables executions directly so learners can see them without configuring profiles.

## 17. Fail-fast and test execution efficiency

Failsafe provides options such as `skipAfterFailureCount` in supported versions to limit remaining tests after failures; however:
- With parallel/fork execution, the exact number of stopped tests may be imprecise due to race conditions.
- Do not confuse **fail-fast within a test suite** with **deferring build failure until `verify`**. Failsafe still reports the final status at `verify`.
- Enable fail-fast only when saving time outweighs collecting all failures in a run.
- For shared integration test environments, resource cleanup must remain independent of whether a particular test method ran.

Parameter example:

```bash
mvn clean verify -Dfailsafe.skipAfterFailureCount=1
```

Do not assume only a single test executed when parallelism is enabled; inspect reports and plugin version documentation to understand limitations.

## 18. Securing test data and reports

Integration tests often touch real services or near-real data. Principles:
- Use test accounts and test fixtures, never production credentials.
- Do not print tokens, Authorization headers, passwords, or connection strings containing secrets to Maven logs or JUnit report `system-out`.
- Do not post raw `settings.xml`, `mvn -X` output, or unredacted reports in public issues.
- Scope IT environment resources and configure teardown and retention.
- Block artifact publishing when test result verification fails.
- Protect CI artifacts because stack traces/reports can reveal internal paths and system properties.
- For DB tests, reset data between tests and do not share mutable environments without isolation.
- Avoid containers/network services needing external internet if local stubs/mocks can verify behavior at the right level.
- Do not treat Failsafe successfully writing a report as proof that secrets were automatically redacted.

## 19. Checklist for real-world project adoption

- [ ] Project clearly distinguishes unit tests from integration tests.
- [ ] Surefire and Failsafe have pinned versions compatible with JDK/test engine.
- [ ] IT class naming patterns/engine align; no "missing" test suites.
- [ ] Failsafe **has both `integration-test` and `verify` goals** when using the lifecycle.
- [ ] Setup is bound to `pre-integration-test` and teardown to `post-integration-test` when needed.
- [ ] Pipeline runs **`mvn verify`**, never ending at the `integration-test` phase.
- [ ] Failsafe summary is not deleted before `verify`.
- [ ] Tested an integration assertion failure and confirmed teardown still gets a chance to run.
- [ ] Fallback cleanup exists when CI aborts, times out, or plugin infrastructure fails.
- [ ] `testFailureIgnore` is not enabled for release gates.
- [ ] Team knows the difference between `-DskipITs` and `-DskipTests` in Failsafe 3.6.x.
- [ ] `failIfNoTests` is configured appropriately per Maven module.
- [ ] Both `target/failsafe-reports/TEST-*.xml` and Surefire reports are collected in CI.
- [ ] Release decisions rely on `mvn verify` exit code, report counts, and executed goals.
- [ ] Test environments have isolation, timeouts, and safe cleanup.
- [ ] No tokens/passwords leak into POMs, logs, or test reports.

## 20. Self-check exercises and answers

**Question 1.** Are `mvn integration-test` and `mvn failsafe:integration-test` the same?

**Answer:** No. The first runs the default lifecycle up to the `integration-test` phase; the second invokes a Failsafe goal directly without automatically running all prior phases.

**Question 2.** Which Failsafe goal writes test results and the summary?

**Answer:** `failsafe:integration-test`.

**Question 3.** Which Failsafe goal evaluates results to report a build failure?

**Answer:** `failsafe:verify`, usually bound to the `verify` phase.

**Question 4.** Why doesn't Failsafe fail immediately when an integration test assertion is wrong?

**Answer:** So the `post-integration-test` phase gets a chance to tear down the environment before the build is marked failed at `verify`.

**Question 5.** Does deferred failure guarantee cleanup runs when CI kills the process/JVM or plugin resolution fails?

**Answer:** No. It handles normal test results and does not replace fallback cleanup for infrastructure failures or CI aborts.

**Question 6.** When a `jar` project declares only the Failsafe version without executions, does `mvn verify` automatically run ITs?

**Answer:** Not by default; you must bind `integration-test` and `verify` or use an equivalent mechanism.

**Question 7.** Which plugin selects a class named `GreetingServiceIT` by default?

**Answer:** Failsafe. Surefire selects `*Test`, `Test*`, `*Tests`, or `*TestCase` by default.

**Question 8.** Where is `failsafe-summary.xml` located by default?

**Answer:** `target/failsafe-reports/failsafe-summary.xml`; the `verify` goal reads it.

**Question 9.** In the lab, how many Surefire unit tests and Failsafe integration tests are there?

**Answer:** **2 unit tests** and **1 integration test**.

**Question 10.** In the lab, when changing the IT assertion to `Hello, Java!`, in which phase is the build expected to fail?

**Answer:** Failsafe records the failure in `integration-test`, cleanup runs in `post-integration-test`, and then `failsafe:verify` reports a build failure in `verify`.

**Question 11.** Why is `mvn clean integration-test` not a complete command for the lab?

**Answer:** It does not reach `post-integration-test` and `verify`, so the fixture may remain uncleaned and test failures are not finally evaluated.

**Question 12.** In Failsafe 3.6.1, to skip integration tests via CLI, do you use `-DskipTests` or `-DskipITs`?

**Answer:** Use **`-DskipITs`**. `-DskipTests` no longer automatically skips Failsafe integration tests in the 3.6.x line.

**Question 13.** Does `-DskipITs` automatically skip Antrun setup/teardown in the lab?

**Answer:** No. It controls Failsafe and does not automatically cancel other plugin goals bound to lifecycle phases.

**Question 14.** Which plugin is `-Dit.test=GreetingServiceIT` used for?

**Answer:** Failsafe integration-test selection. `-Dtest` is normally Surefire's selector.

**Question 15.** Why should CI not publish artifacts after running only `mvn integration-test`?

**Answer:** Because `failsafe:verify` has not yet confirmed test failures and the cleanup phase has not run, risking a "false green".

**Question 16.** In the lab, what is the exact stdout of Java's `App.main`?

**Answer:** A single line `Hello, Maven!`, not the entire Maven test log.

**Question 17.** How do you tell whether a failure was caused by a test assertion or teardown?

**Answer:** Inspect the failing goal in the Maven log, Failsafe summary/XML, and error details from Antrun `post-integration-test`. The two cases differ in root cause.

**Question 18.** Does `mvn -DskipITs verify` prove that integration tests passed?

**Answer:** No. That flag skips running ITs; you need a pipeline/report from an actual test run if a release gate relies on ITs.

## 21. Official documentation

- [Apache Maven Failsafe Plugin – Introduction](https://maven.apache.org/surefire/maven-failsafe-plugin/): rationale for splitting `integration-test` and `verify`, cleanup in `post-integration-test`.
- [Apache Maven Failsafe Plugin – Usage](https://maven.apache.org/surefire/maven-failsafe-plugin/usage.html): POM executions including `integration-test` and `verify`.
- [Apache Maven Failsafe Plugin – failsafe:integration-test](https://maven.apache.org/surefire/maven-failsafe-plugin/integration-test-mojo.html): default phase, `summaryFile`, test selection, skip flags, and output.
- [Apache Maven Failsafe Plugin – failsafe:verify](https://maven.apache.org/surefire/maven-failsafe-plugin/verify-mojo.html): `summaryFile`, `failIfNoTests`, `testFailureIgnore`, and verification.
- [Apache Maven Failsafe Plugin – Using JUnit Platform](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/junit-platform.html): test engine, IT naming patterns, tags, and JUnit Platform.
- [Apache Maven Surefire/Failsafe – What’s New in 3.6.x](https://maven.apache.org/surefire/maven-failsafe-plugin/whats-new-3-6-x.html): changes to `skipTests`, `skipITs`, and provider architecture.
- [Apache Maven – Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): `pre-/post-integration-test`, `integration-test`, and `verify` phases.
- [Apache Maven Surefire Plugin – Introduction](https://maven.apache.org/surefire/maven-surefire-plugin/): unit tests in the `test` phase.
- [Apache Maven Antrun Plugin – Usage](https://maven.apache.org/plugins/maven-antrun-plugin/usage.html): binding Ant targets to the lifecycle to create and clean up fixtures.
- [JUnit 5 User Guide – Maven](https://junit.org/junit5/docs/current/user-guide/#running-tests-build-maven): JUnit Jupiter test methods and Maven/Surefire/Failsafe integration.
