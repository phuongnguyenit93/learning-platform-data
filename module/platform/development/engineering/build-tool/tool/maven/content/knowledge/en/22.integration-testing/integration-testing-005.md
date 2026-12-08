# Provisioning Resources in pre-integration-test and Cleaning Up in post-integration-test with Maven

## 1. The problem: integration tests need a temporary live environment

A unit test can verify an `add(2, 3)` function using only memory and a few assertions. An integration test is usually different: the application needs a database, an HTTP service, a message queue, a data directory, a deployed server, or a temporary configuration file to test collaboration among multiple components.

If resources are not ready before tests run, tests can produce false failures:

- An HTTP client gets `Connection refused` because the server has not started yet.
- A test reads a file and gets `NoSuchFileException` because the fixture has not been created.
- A database test gets `Connection refused` or a schema error because the database is not ready.
- Two CI jobs share the same port, database, or volume, causing tests to pass or fail intermittently.

If resources are not cleaned up after tests, subsequent builds can suffer:

- A leftover server/process keeps occupying a port.
- Containers and volumes consume resources.
- Stale temporary data causes flaky results.
- Secrets or test data remain on the machine after the job ends.
- The CI worker runs out of disk space or is polluted by state from a previous run.

Maven provides **phases** in the default lifecycle to organize this:

~~~text
package
   |
   v
pre-integration-test   -> prepare/start resources
   |
   v
integration-test       -> run integration tests
   |
   v
post-integration-test  -> stop and clean up resources
   |
   v
verify                 -> verify integration test requirements are met
~~~

**Key point:** in Maven **3.9.x**, run `mvn verify` (or `mvn clean verify` when a clean build is needed); **do not** run `mvn integration-test` alone if you need to ensure `post-integration-test` and `verify` execute.

This lesson uses Maven 3.9.x, Java 17, JUnit Jupiter 5, Maven Failsafe Plugin 3.5.4, Maven Surefire Plugin 3.5.4, and Maven AntRun Plugin 3.1.0. All versions are pinned examples, not claimed to always be the latest. The same mindset applies to real databases, containers, and servers, while the runnable example deliberately uses a **file fixture under the `target` directory** so Docker or a database is not required.

### Learning outcomes

After this lesson, you can:

1. Correctly state the purpose and order of `pre-integration-test`, `integration-test`, `post-integration-test`, and `verify`.
2. Distinguish a **Maven phase** from a **plugin goal** and know that an empty phase performs no actions on its own.
3. Write a POM binding one goal to create a resource in `pre-integration-test` and another goal to delete that exact resource in `post-integration-test`.
4. Use **Failsafe** to run integration tests and **Failsafe `verify`** to report results after cleanup, instead of using Surefire to run ITs at the wrong time.
5. Run a complete Java 17/JUnit 5 project, verifying the fixture exists during the test run and no longer exists after `verify`.
6. Prove experimentally that a **Failsafe assertion failure usually does not prevent the cleanup phase**, while understanding the Maven lifecycle is not an absolute `finally` block.
7. Identify errors such as wrong phases, undiscovered tests, missing server readiness, port collisions, tests failing while the build temporarily reports success, and commands skipping ITs while setup still runs.
8. Apply safe, idempotent cleanup, resource scoping, and patterns suited to CI/multi-module builds.

---

## 2. The four phases and their responsibilities

In Maven 3's default lifecycle, key phases include:

~~~text
validate
  ...
compile
  ...
test-compile
test
  ...
package
pre-integration-test
integration-test
post-integration-test
verify
install
deploy
~~~

When invoking a phase, Maven executes all required phases **from the start of the default lifecycle up to that phase** in order. A phase with no bound goals performs no work at all.

| Phase | Purpose | Typical tasks |
| --- | --- | --- |
| `pre-integration-test` | Prepare the environment after packaging | Start server, create test database/schema, provision fixtures, start container |
| `integration-test` | Run and collect integration test results | `failsafe:integration-test` goal, HTTP requests, database queries |
| `post-integration-test` | Clean up resources after integration tests run | Stop server, delete fixtures/volumes, collect logs, close connections, deprovision container |
| `verify` | Verify integration test results and quality gates | `failsafe:verify` goal concludes pass/fail, package checks |

### 2.1. A phase does not create a database by itself

Running:

~~~bash
mvn pre-integration-test
~~~

only takes Maven to that phase. If the POM has no plugin goal bound to `pre-integration-test`, **no database or service will start automatically**.

You must configure a plugin providing a real goal—for instance AntRun Plugin creating a fixture, a server plugin running `start`, a container plugin running `start`, or a controlled script. Bind the goal to the appropriate phase:

~~~xml
<execution>
    <id>prepare-it-resource</id>
    <phase>pre-integration-test</phase>
    <goals>
        <goal>run</goal>
    </goals>
</execution>
~~~

This is an **excerpt for a plugin that has a `run` goal**, AntRun in this lesson; it is not a standalone POM. Another plugin might name its goal `start` or `up`; you cannot arbitrarily specify `run` if that plugin does not provide it.

### 2.2. Why does pre-integration-test come after package?

An integration test may require the actual built JAR, WAR, or image. With `mvn verify`, Maven has already passed `package` before starting the resource preparation phase, so a deployment plugin can pick up the freshly built artifact.

By contrast, `mvn test` finishes **before** `package` and `pre-integration-test`. Do not expect an integration fixture bound to `pre-integration-test` to be created when running `mvn test`.

### 2.3. Why is a separate verify phase necessary?

In Maven 3's model, if an assertion failure halts the build right at `integration-test`, goals in `post-integration-test` will not be invoked. Maven Failsafe solves test failures by **recording test errors at `integration-test` and letting `failsafe:verify` fail the build after the cleanup phase**.

**Important:** this mechanism handles ordinary **test assertion failures**. It does not turn every Maven/plugin failure into a guaranteed cleanup flow. A plugin failing to start a server in `pre-integration-test`, a killed Maven process, power loss, or a cancelled CI runner can prevent subsequent phases from running.

---

## 3. Why use Failsafe instead of Surefire for integration tests?

In Maven, two plugins in the same family serve two distinct purposes:

| Component | Maven Surefire Plugin | Maven Failsafe Plugin |
| --- | --- | --- |
| Common target | Unit tests | Integration tests |
| Goal | `surefire:test` | `failsafe:integration-test` and `failsafe:verify` |
| Phase | `test` | `integration-test` and `verify` |
| Common default files | `*Test.java`, `*Tests.java`, `Test*.java` | `*IT.java`, `IT*.java`, `*ITCase.java` |
| Reports | `target/surefire-reports` | `target/failsafe-reports` |
| On test assertion failure | Usually stops the build in `test` | Records results in `integration-test`, concludes failure in `verify` |
| Suitable for IT resources created in `pre-`? | Not the standard design | Yes, because IT runs between `pre-` and `post-` |

Patterns are plugin defaults and can be modified via `includes/excludes`. Naming tests per convention prevents Surefire from running an integration test too early, before fixtures exist.

### 3.1. Anti-pattern: forcing integration tests to run with Surefire in the IT phase

Maven Failsafe documentation explains why `integration-test` and `verify` are split: Surefire is designed for unit tests. If a test goal fails and terminates Maven before `post-integration-test`, the test environment can remain running.

Do not solve this by "running Surefire a second time in `integration-test`" without understanding its fail-fast behavior. Use Failsafe, which is designed for the integration test lifecycle.

### 3.2. Failsafe is not activated just by having a JUnit dependency

JUnit is a **test framework**. Failsafe is a **Maven build plugin**. Even if `FixtureLifecycleIT.java` exists and compiles, merely declaring JUnit in dependencies **does not automatically bind** the two Failsafe goals to the lifecycle.

You need plugin executions for `integration-test` and `verify`:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-failsafe-plugin</artifactId>
    <version>3.5.4</version>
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
~~~

This is a **plugin snippet**. We will place a complete configuration in the runnable POM in section 7. Declaring two explicit executions/phases makes each goal's responsibility obvious, even though plugin descriptors also define default phases for the goals.

---

## 4. How to design a proper resource lifecycle

For any temporary resource, establish a clear contract:

~~~text
PREPARE
  1. determine a build-specific resource name/path/port
  2. clean scoped stale state if necessary
  3. create or start the resource
  4. verify readiness; report success only once ready
           |
           v
TEST
  5. call the resource using the published connection info
  6. verify behavior and write reports
           |
           v
CLEANUP
  7. collect necessary diagnostic logs
  8. stop the resource if running
  9. delete permitted fixtures, temporary files, volumes
 10. verify the resource is genuinely gone
           |
           v
VERIFY
 11. report build PASS/FAIL from IT reports and quality gates
~~~

A well-behaved IT resource should be:

- **Isolated**: each build gets its own ID/path/port when possible, without breaking other tests.
- **Deterministic**: identical inputs yield a consistent state; tests do not depend on leftover data from a prior run.
- **Ready before use**: do not confuse "process spawned" with "HTTP/database ready".
- **Idempotent cleanup**: deleting/stopping an already-absent resource should be safe within the test scope.
- **Least privilege**: a job may only delete what it created; never touch production databases or shared directories.
- **Observable**: logs, markers, reports, or health checks show when setup, test, and teardown occurred.
- **Recoverable**: CI has fallback cleanup when Maven is hard-killed, rather than betting everything on `post-integration-test`.

The runnable example below illustrates these principles using a **temporary directory under `target/it-fixture`**. Later sections explain how to extend this model to a real server/container/database.

---

## 5. Why place fixtures under target?

`target` is Maven's default build output directory. Using:

~~~text
target/it-fixture/
└── state.txt
~~~

provides three benefits:

1. `mvn clean` removes old build output, keeping experiments clean.
2. Paths based on `${project.build.directory}` avoid hardcoding `C:\...` or `/tmp/...`.
3. Each normal module has its own `target`, reducing the risk of overwriting another module's data.

In production CI, also avoid sharing the same working directory for **two concurrent builds**. Separate `target` directories across modules do not isolate two jobs sharing the same workspace. If running in parallel, use separate workspaces/containers/job IDs.

### 5.1. Is a file fixture a "real" integration resource?

A temporary file needs no service/network, so it is a **minimal exercise on fixture lifecycle**, not proof of full database or HTTP service behavior. The takeaway is that Maven runs setup/cleanup goals **in the right phases** and the integration test observes the intermediate state.

When the real application uses a database, replace the file-creation goal with a database provisioning goal and the file-deletion goal with a database teardown goal, complete with readiness, ownership, and timeouts. Do not pretend a marker file proves a database is reachable.

---

## 6. Complete example: a Maven project with unit test and integration test

The project will include:

- A runnable Java 17 application.
- A unit test `AppTest` running in the `test` phase.
- An integration test `FixtureLifecycleIT` running in `integration-test`.
- Maven AntRun Plugin creating the fixture in `pre-integration-test` and deleting it in `post-integration-test`.
- Maven Failsafe Plugin checking integration test results in `verify`.
- An `it.force.failure` flag to **intentionally fail a test** and verify cleanup still runs during a normal assertion failure.

### 6.1. Directory tree

~~~text
it-resource-lifecycle-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/vn/example/itlifecycle/App.java
    └── test/
        └── java/vn/example/itlifecycle/
            ├── AppTest.java
            └── FixtureLifecycleIT.java
~~~

Environment requirements: Maven **3.9.x**, JDK **17+**, and configured network/Maven repository to fetch plugins/JUnit if not cached.

### 6.2. Complete POM: pom.xml

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>vn.example</groupId>
    <artifactId>it-resource-lifecycle-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <it.force.failure>false</it.force.failure>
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
                <version>3.14.1</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.4</version>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
                <configuration>
                    <archive>
                        <manifest>
                            <mainClass>vn.example.itlifecycle.App</mainClass>
                        </manifest>
                    </archive>
                </configuration>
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
                                <echo file="${project.build.directory}/it-fixture/state.txt"
                                      message="READY"/>
                                <echo file="${project.build.directory}/it-setup.marker"
                                      message="SETUP_DONE"/>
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
                                <echo file="${project.build.directory}/it-cleanup.marker"
                                      message="CLEANUP_DONE"/>
                            </target>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.5.4</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                    <systemPropertyVariables>
                        <it.fixture.dir>${project.build.directory}/it-fixture</it.fixture.dir>
                        <it.force.failure>${it.force.failure}</it.force.failure>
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
                        <id>verify-integration-tests</id>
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
~~~

This POM is **complete**. Keep the exact class names, package, and source paths below so the program and tests match.

### 6.3. Analyzing each POM block

**Compiler Plugin 3.14.1:** produces Java 17 bytecode per `maven.compiler.release=17`. It does not start a server or create IT fixtures.

**Surefire Plugin 3.5.4:** bound by Maven to the `test` phase for `jar` packaging. It runs `AppTest` (unit test) and by default include patterns **does not run `FixtureLifecycleIT`** in the `test` phase.

**JAR Plugin 3.4.2:** builds the JAR in `package` and adds `Main-Class`. When Maven reaches `pre-integration-test`, the artifact is already packaged.

**AntRun Plugin 3.1.0:** declared in `build/plugins` with two **different execution IDs**, two different phases, and the same `run` goal:

- `prepare-it-fixture` runs in `pre-integration-test`, creates `it-fixture`, writes `READY` to `state.txt`, and creates the `it-setup.marker` file.
- `cleanup-it-fixture` runs in `post-integration-test`, deletes the **exact** `it-fixture` directory, then creates `it-cleanup.marker` to prove the cleanup goal executed.

**Failsafe Plugin 3.5.4:** runs integration tests in `integration-test`. Into the test fork JVM, it passes two system properties:

~~~text
it.fixture.dir = path to the project's target/it-fixture
it.force.failure = false by default
~~~

`it.fixture.dir` is a configuration path and **does not create the file itself**. The file must be created by the AntRun setup. `it.force.failure` serves only the failure experiment without altering production application logic.

**Failsafe `failIfNoTests=true`:** in this verification example, if no integration test is found, the build must fail rather than silently passing. In real projects with some modules lacking ITs, set this option per module or profile instead of forcing it onto every aggregator module.

### 6.4. Note on XML system property names

Inside `systemPropertyVariables`, the two names `it.fixture.dir` and `it.force.failure` are **Java system property names** passed to the test JVM. Dots are valid in this kind of XML element name, and tests read them with:

~~~java
System.getProperty("it.fixture.dir")
Boolean.getBoolean("it.force.failure")
~~~

These two values do not automatically become OS environment variables or config files. To pass a real server endpoint, typically declare a similar property such as `it.base.url` and read it in tests instead of hardcoding URLs in test sources.

---

## 7. Java code and unit test

### 7.1. App.java

File `src/main/java/vn/example/itlifecycle/App.java`:

~~~java
package vn.example.itlifecycle;

public final class App {
    private App() {
    }

    public static String status() {
        return "BUILD READY";
    }

    public static void main(String[] args) {
        System.out.println(status());
    }
}
~~~

This is valid Java 17 requiring no runtime libraries outside the JDK.

**Exact** stdout of `App.main`:

~~~text
BUILD READY
~~~

Note: `mvn clean verify` does not automatically invoke `App.main`. This stdout line appears only when you run `java` or a separate plugin execution invoking `main`.

### 7.2. AppTest.java: unit test without fixtures

File `src/test/java/vn/example/itlifecycle/AppTest.java`:

~~~java
package vn.example.itlifecycle;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void statusIsStable() {
        assertEquals("BUILD READY", App.status());
    }
}
~~~

The name `AppTest` matches Surefire's default discovery rules. This test does not read `it-fixture` at all, so it runs cleanly **before `pre-integration-test`** in the `test` phase. Expect **1 unit test PASS**.

This separation is important: if a unit test depends on a database/server that has not been set up yet, you have blurred the boundary between unit and integration tests.

---

## 8. Integration test: the fixture must exist while Failsafe runs

### 8.1. FixtureLifecycleIT.java

Create `src/test/java/vn/example/itlifecycle/FixtureLifecycleIT.java`:

~~~java
package vn.example.itlifecycle;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class FixtureLifecycleIT {
    @Test
    void fixtureIsReadyDuringIntegrationTest() throws IOException {
        String fixtureDirectory = System.getProperty("it.fixture.dir");
        assertNotNull(fixtureDirectory, "Missing it.fixture.dir");

        Path file = Path.of(fixtureDirectory, "state.txt");
        assertTrue(Files.isRegularFile(file), "Missing prepared state.txt");

        String content = Files.readString(file, StandardCharsets.UTF_8).trim();
        assertEquals("READY", content);
    }

    @Test
    void optionalFailureDemonstratesCleanupOrder() {
        assertFalse(
                Boolean.getBoolean("it.force.failure"),
                "Intentional integration-test failure"
        );
    }
}
~~~

There are **2 integration tests**:

1. `fixtureIsReadyDuringIntegrationTest` confirms AntRun prepared the file before Failsafe started.
2. `optionalFailureDemonstratesCleanupOrder` passes when `it.force.failure=false`. When running with `-Dit.force.failure=true`, this test intentionally fails, letting us observe that Failsafe does not interrupt normal cleanup just because of an assertion failure.

The filename ends with `IT.java`, which belongs to Failsafe's default patterns. It **does not end with `Test.java`**, so Surefire does not pick it up as a default unit test.

### 8.2. Why does the test read the file instead of creating it?

If the integration test called `Files.createDirectories` and wrote `state.txt` itself, it would not prove that Maven's setup phase worked. In this example, **the test only reads and verifies the resource**, without creating it.

Separation of responsibilities:

- POM/AntRun setup → creates the fixture.
- Failsafe/JUnit → reads and verifies the fixture is ready.
- POM/AntRun cleanup → deletes the fixture.
- Failsafe `verify` → reports test results.

This is a key criterion of a hands-on exercise checking **resource lifecycle**, not merely file-reading APIs.

### 8.3. When the real resource is an HTTP server

Instead of `Path.of(...)`, an integration test can obtain the URL from `System.getProperty("it.base.url")` and send HTTP requests. Still, the test should **not start the server itself** if start/stop responsibility belongs to Maven pre/post phases.

A valid exception: a test directly uses Testcontainers or an extension managing its own resource. In that case, choose a **single owner** of the resource lifecycle so Maven cleanup and the test framework do not both try to delete the same container.

---

## 9. Normal execution: mvn clean verify

From the `it-resource-lifecycle-demo` directory, run:

~~~bash
mvn -version
java -version
mvn clean verify
~~~

Expected workflow:

~~~text
clean
  |
  v
compile + test-compile
  |
  v
test
  |--> Surefire runs AppTest (1 PASS)
  |
  v
package
  |--> JAR plugin creates it-resource-lifecycle-demo-1.0.0.jar
  |
  v
pre-integration-test
  |--> antrun:run (prepare-it-fixture)
  |--> creates target/it-fixture/state.txt = READY
  |--> creates target/it-setup.marker
  |
  v
integration-test
  |--> failsafe:integration-test
  |--> FixtureLifecycleIT: 2 tests PASS
  |
  v
post-integration-test
  |--> antrun:run (cleanup-it-fixture)
  |--> deletes target/it-fixture/
  |--> creates target/it-cleanup.marker
  |
  v
verify
  |--> failsafe:verify: PASS
  |
  v
BUILD SUCCESS
~~~

This is an **explanation of the expected order and test counts**, not verbatim full Maven logs.

### 9.1. Files after a successful clean build

~~~text
target/
├── classes/vn/example/itlifecycle/App.class
├── test-classes/vn/example/itlifecycle/AppTest.class
├── test-classes/vn/example/itlifecycle/FixtureLifecycleIT.class
├── it-setup.marker
├── it-cleanup.marker
├── it-resource-lifecycle-demo-1.0.0.jar
├── surefire-reports/
│   └── TEST-vn.example.itlifecycle.AppTest.xml
└── failsafe-reports/
    ├── TEST-vn.example.itlifecycle.FixtureLifecycleIT.xml
    └── failsafe-summary.xml
~~~

What **must no longer exist** after `post-integration-test` succeeds:

~~~text
target/it-fixture/
target/it-fixture/state.txt
~~~

The `target` directory remains to hold the JAR and test reports; cleanup **deletes only the `it-fixture` subtree**, not all of `target`. Report files and markers aid investigation without leaving the test environment active.

### 9.2. Checking with commands without another plugin

After `mvn clean verify` on Linux/macOS:

~~~bash
test -f target/it-setup.marker && echo "setup=yes" || echo "setup=no"
test -f target/it-cleanup.marker && echo "cleanup=yes" || echo "cleanup=no"
test -e target/it-fixture/state.txt && echo "fixture=present" || echo "fixture=absent"
~~~

Expected output:

~~~text
setup=yes
cleanup=yes
fixture=absent
~~~

On Windows PowerShell:

~~~powershell
"setup=$(Test-Path 'target/it-setup.marker')"
"cleanup=$(Test-Path 'target/it-cleanup.marker')"
"fixture=$(Test-Path 'target/it-fixture/state.txt')"
~~~

Expected values are `True`, `True`, and `False` respectively.

If running `mvn verify` **without `clean`** after previous runs, stale markers may remain and mislead you. Hence the comparison exercise **always uses `mvn clean verify`**. In CI, ensure phase logs and a fresh build workspace.

### 9.3. Reading reports to verify tests actually ran

Surefire:

~~~text
target/surefire-reports/TEST-vn.example.itlifecycle.AppTest.xml
~~~

Failsafe:

~~~text
target/failsafe-reports/TEST-vn.example.itlifecycle.FixtureLifecycleIT.xml
target/failsafe-reports/failsafe-summary.xml
~~~

Expected results:

| Report | Tests run | Failures | Errors |
| --- | ---: | ---: | ---: |
| `AppTest` in Surefire | 1 | 0 | 0 |
| `FixtureLifecycleIT` in Failsafe | 2 | 0 | 0 |
| Total | 3 | 0 | 0 |

Do not just look at `BUILD SUCCESS`: if ITs were not discovered or the goal was not bound properly, a build can succeed when **0 integration tests** ran. In the sample POM, `<failIfNoTests>true</failIfNoTests>` helps catch this condition.

### 9.4. Running the application after verify

Because JAR Plugin added the `Main-Class` manifest entry:

~~~bash
java -jar target/it-resource-lifecycle-demo-1.0.0.jar
~~~

**Exact** stdout:

~~~text
BUILD READY
~~~

The application does not need `target/it-fixture` to run because production logic does not read the fixture file. That is the desired behavior: test resources **are not runtime dependencies of the product**.

---

## 10. Important experiment: integration test fails yet cleanup still runs

Re-run from a clean build, changing only the property:

~~~bash
mvn "-Dit.force.failure=true" clean verify
~~~

The CLI flag overrides the POM's `it.force.failure=false` property for this build, so Failsafe passes Java system property `it.force.failure=true` to the integration test JVM.

In `FixtureLifecycleIT`:

~~~java
assertFalse(
        Boolean.getBoolean("it.force.failure"),
        "Intentional integration-test failure"
);
~~~

When the property is `true`, this assertion fails. The fixture-checking test still passes; `failsafe:integration-test` records **1 failure**.

### 10.1. Expected outcome by phase

~~~text
pre-integration-test
  └── setup creates fixture                     PASS

integration-test
  └── fixtureIsReadyDuringIntegrationTest       PASS
  └── optionalFailureDemonstratesCleanupOrder   FAIL (intentional)
      Failsafe writes report, does not block post solely for assertion failure

post-integration-test
  └── cleanup deletes fixture                   RUN

verify
  └── failsafe:verify reads result              BUILD FAILURE
~~~

In this build, **BUILD FAILURE is the expected result**. Do not try to force a green build with `-Dmaven.test.failure.ignore=true`; the goal is to prove cleanup still runs **before the failed status is reported at `verify`**.

### 10.2. Checking evidence after the build fails

Even though Maven exits with a non-zero exit code:

~~~text
target/it-setup.marker           exists
target/it-cleanup.marker         exists
target/it-fixture/state.txt      does not exist
target/failsafe-reports/         contains failure reports
~~~

Re-run the file check commands from section 9.2, and open `TEST-vn.example.itlifecycle.FixtureLifecycleIT.xml` and `failsafe-summary.xml` to see the failure.

This is the main design benefit of Failsafe: **assertion failure details are preserved, yet teardown gets a chance to run**.

### 10.3. Restoring normal configuration

Remove the failure-inducing CLI flag:

~~~bash
mvn clean verify
~~~

With the default property `false`, both ITs must pass and the build ends with `BUILD SUCCESS`. Do not edit the test to remove the illustrative assertion; keep the test passing normally with the default property.

### 10.4. Limitation: post-integration-test is not an absolute finally

Do not promise that cleanup **always** runs on every kind of error. Situations that can prevent Maven from reaching cleanup:

- The setup goal throws an error right in `pre-integration-test`.
- The Maven JVM is hard-killed, the runner is cancelled, or power is lost.
- Critical dependency/plugin resolution errors before or during `integration-test`.
- A plugin that does not follow Failsafe's deferred failure behavior halts the build before `post-`.
- Sometimes a test fork hangs indefinitely or breaks in a way the plugin cannot finish the goal.

Therefore, out-of-process resources such as databases/containers/servers need **timeouts, CI/orchestrator-level fallback cleanup, ownership IDs, and TTLs**. Failsafe handles the normal path of test assertion failures; it does not replace a resource reclamation system.

---

## 11. Why should you not run mvn integration-test directly in Maven 3?

This is a major trap:

~~~bash
mvn integration-test
~~~

In **Maven 3.9.x**, invoking the `integration-test` phase runs the default lifecycle **through that phase**, yet **does not automatically run the subsequent `post-integration-test` or `verify` phases**.

With the sample POM:

- AntRun setup creates `it-fixture`.
- Failsafe runs `FixtureLifecycleIT`.
- **AntRun cleanup does not run** if the command stops at `integration-test`.
- Failsafe `verify` has not read results to judge the build along the proper flow.

This can leave resources alive and cause build status to be misinterpreted. With a real server, the process may keep occupying its port after Maven exits.

### 11.1. Comparing commands

| Command on Maven 3.9.x | Unit tests | Package | Setup IT | IT | Cleanup IT | Failsafe verify |
| --- | --- | --- | --- | --- | --- | --- |
| `mvn test` | Yes | Not yet | No | No | No | No |
| `mvn package` | Yes | Yes | No | No | No | No |
| `mvn pre-integration-test` | Yes | Yes | Yes | Not yet | Not yet | Not yet |
| `mvn integration-test` | Yes | Yes | Yes | Yes | **No** | **No** |
| `mvn post-integration-test` | Yes | Yes | Yes | Yes | Yes | Not yet |
| `mvn verify` | Yes | Yes | Yes | Yes | **Yes** | **Yes** |
| `mvn clean verify` | Yes | Yes | Yes | Yes | **Yes** | **Yes** |

The table assumes the sample POM, no skip flags, and plugin goals succeeding up to the respective phase. `clean` belongs to the clean lifecycle and runs before `verify`'s default lifecycle.

### 11.2. Maven 4 changes rules for some boundary phases

Updated Apache Maven lifecycle documentation describes changes in **Maven 4**, including additional phases and execution behavior for `after` phases. **This lesson takes Maven 3.9.x as the baseline**: do not generalize the statement "`mvn integration-test` skips `post-`" into an unconditional claim about every future Maven version.

In any concrete project, always record `mvn -version` and prefer explicit `mvn verify` invocations.

---

## 12. Observing setup, test, teardown, and verify accurately in Maven logs

In the sample POM, the four key executions/goals have IDs or goal names:

~~~text
maven-antrun-plugin:3.1.0:run (prepare-it-fixture)
maven-failsafe-plugin:3.5.4:integration-test (run-integration-tests)
maven-antrun-plugin:3.1.0:run (cleanup-it-fixture)
maven-failsafe-plugin:3.5.4:verify (verify-integration-tests)
~~~

Log formatting varies across plugin/Maven versions, yet **the order by phase** must match.

Commands to inspect effective plugin configuration:

~~~bash
mvn help:effective-pom
mvn help:effective-pom -Dverbose
~~~

Look for:

- `maven-antrun-plugin` version 3.1.0.
- Execution `prepare-it-fixture` → `pre-integration-test` phase.
- Execution `cleanup-it-fixture` → `post-integration-test` phase.
- `maven-failsafe-plugin` version 3.5.4 with both corresponding executions.
- `failIfNoTests=true` and `systemPropertyVariables`.

Because the example uses no parent inheritance/profiles, the effective POM is straightforward to read. In real projects, multiple parent levels and `pluginManagement` can add/update executions; inspect the effective POM of the **module running integration tests**.

### 12.1. A marker does not prove a process/service is ready

In the demo, `it-setup.marker` is evidence that the AntRun goal ran. However, in real HTTP/database systems, a "START CALLED" marker is not enough to prove the service is accepting connections.

Suppose a process spawned yet needs 15 seconds to run migrations. The setup goal must **wait for a health endpoint/connection readiness**, with a **concrete deadline**, before returning success. Do not replace it with `sleep 30` and assume it is reliable: under heavy CI load the service might take longer, while on a laptop it wastes time.

---

## 13. Extending from a file fixture to a real service

An integration test often requires a service with its own lifecycle. The model keeps the same four phases:

~~~text
pre-integration-test:
    reserve unique port/network
    start HTTP server / DB container
    await healthy state with deadline
    export endpoint/credentials only for tests

integration-test:
    Failsafe executes *IT tests
    tests call endpoint / DB

post-integration-test:
    collect logs and diagnostics
    gracefully stop service
    force stop owned resource after timeout if needed
    remove temp network/volume/fixtures

verify:
    Failsafe evaluates reports and quality checks
~~~

### 13.1. Start/stop plugins must be real plugins

**Illustrative** structural example (not a specific runnable plugin to copy):

~~~xml
<execution>
    <id>start-it-service</id>
    <phase>pre-integration-test</phase>
    <goals>
        <goal>start</goal>
    </goals>
</execution>

<execution>
    <id>stop-it-service</id>
    <phase>post-integration-test</phase>
    <goals>
        <goal>stop</goal>
    </goals>
</execution>
~~~

`start` and `stop` are only **hypothetical goal names**. A plugin controlling Jetty, Docker, a database, or a custom server will have its own coordinates, goals, parameters, and version requirements. Do not add those two executions to the sample POM's AntRun plugin because AntRun does not provide generic `start`/`stop` goals.

Read the plugin docs to learn:

- How to start **without blocking the foreground** (daemon/background), so `integration-test` can proceed.
- How to capture the ID of the created process/container.
- How to wait for readiness and set timeouts.
- How to stop **only the resource owned by this build**.
- How to preserve/collect logs when tests fail.

### 13.2. Why not arbitrarily background with a shell command?

A command like `java -jar server.jar &` may work in a Unix shell, yet is not equivalent in PowerShell/CMD and can orphan child processes if Maven is killed. When needing a real service, use a lifecycle-aware plugin/container orchestration or scripts with reliable PID/port management and cleanup.

Never use broad cleanup commands like "kill all java processes", "delete all containers", or "wipe all of `/tmp`" to clean up IT resources. Such actions can disrupt other users and jobs.

### 13.3. Resource ownership and CI isolation

A good design names resources using the build ID, for example:

~~~text
service-it-<build-id>
database-it-<build-id>
network-it-<build-id>
volume-it-<build-id>
~~~

Bracketed `<...>` values are **placeholders to replace with real IDs**, not literal commands. Before cleanup, verify the ID belongs to the current job. For databases, drop only schemas/databases **created by the test**; never point a connection at production and run unconditional teardown.

---

## 14. Readiness, timeouts, and health checks

A resource being "started" does not guarantee it is "ready".

For an HTTP service:

1. Start the service and obtain its process/container ID.
2. Wait for the health endpoint to return a success status per policy.
3. Bound the wait time, e.g., 60 seconds (chosen per the application's SLO).
4. If the deadline expires, dump logs and mark a **setup failure**.
5. Allow Maven to proceed to `integration-test` only after the setup goal confirms readiness.

For a database:

1. Ensure the network and database instance exist.
2. Wait until connections succeed; do not merely check that the process exists.
3. Wait for migrations/schema version required by tests.
4. Seed data with isolated IDs.
5. Close connections/rollback/delete data per test model during cleanup.

### 14.1. Do not wait indefinitely

A health check without a timeout hangs CI. A tight custom loop can flood logs. Design with **a deadline, bounded retry intervals, and clear error reporting**.

If setup fails readiness, the `pre-integration-test` goal should fail fast with resource diagnostics, while relying on **fallback cleanup outside Maven** because `post-` may not run after a setup failure.

### 14.2. Do not leak secrets in logs

An integration environment may require credentials. Avoid putting passwords/tokens in Maven commands, committed POMs, Ant `echo`, or public reports. Use a secret store/CI secret injection with minimal privileges; tests can read provided environment variables while keeping them out of stack traces and stdout.

---

## 15. Designing cleanup: safe, idempotent, and verifiable

The runnable example uses:

~~~xml
<delete dir="${project.build.directory}/it-fixture"
        quiet="true"/>
~~~

The target is scoped inside the **current project's** output directory. If the directory does not exist, Ant should not fail the workflow just because a resource was already removed; `quiet` supports that. Next:

~~~xml
<echo file="${project.build.directory}/it-cleanup.marker"
      message="CLEANUP_DONE"/>
~~~

The marker is created **after the delete task** inside `target`, showing the task order executed. However, a marker file does not prove a real Docker container/database stopped if another plugin's stop command returned a false success.

### 15.1. What not to do

- **Do not** delete all of `${project.build.directory}` in `post-integration-test`, because it holds the JAR and reports used by `verify`.
- **Do not** use relative paths assuming the current working directory if the project is a reactor where plugins can run across modules.
- **Do not** stop services using generic names that can collide with other processes/jobs.
- **Do not** delete logs before collecting evidence needed to investigate test failures.
- **Do not** run cleanup with production credentials or unnecessary admin privileges.
- **Do not** treat `quiet=true` as an excuse to swallow errors when you must verify a resource was reclaimed. For real services, explicitly verify stop status/health/ownership.

### 15.2. Clean resources separately, preserve logs separately

In real systems, logs are typically archived into CI artifacts **before** removing containers/volumes. In the file example, `target/failsafe-reports` and `target/surefire-reports` are preserved; only `target/it-fixture` is deleted.

A practical workflow can save diagnostics on test failure while still reclaiming resources on every possible path. Keeping a container alive after a failure for debugging should only be done under an explicit TTL/ownership policy, never leaving resources running indefinitely.

---

## 16. Failure modes: does cleanup run in every scenario?

| Scenario | Cleanup expectation in Maven 3 | Action needed |
| --- | --- | --- |
| All ITs PASS, `mvn verify` | **Yes**, if post goal is properly configured | Inspect logs, markers, reports |
| A JUnit assertion FAILS under Failsafe | **Normally yes**, as Failsafe defers verdict to `verify` | Confirm post goal ran, `verify` returns failure |
| Test code records a report failure | **Normally yes** if Failsafe goal finishes normally | Read `failsafe-summary` |
| Setup plugin FAILS in `pre-` | **Not guaranteed** that `post-` runs | CI fallback cleanup, clean partial resources |
| Maven is hard-killed | **Not guaranteed** | Job finalizer, TTL, external resource janitor |
| Server not ready and `pre-` times out | **Not guaranteed** | Timeout + external cleanup |
| Another plugin goal FAILS at `integration-test` | **Not guaranteed** | Goal design and fallback cleanup |
| Invoking `mvn integration-test` only (Maven 3) | **No**, `post-` phase comes after | Use `mvn verify` |
| Running `mvn package` | Does not reach `pre-`/`post-` | Normal since ITs were not requested |
| Running `mvn -DskipITs verify` | Failsafe may skip, **yet other pre/post goals can still run** | Put entire IT lifecycle in a profile/condition if skipping the whole environment |
| Running `mvn test` | Does not reach `pre-`/`post-` | Unit tests only in `test` phase |

### 16.1. Failsafe defers assertion failures, it does not "ignore errors"

If Failsafe sees an integration test fail, `integration-test` writes the report and allows the lifecycle to pass through `post-` by design. `verify` reads the result and **marks the Maven build as failed**. Therefore failed tests **are not treated as passing**, even though Maven has not halted yet at the end of `integration-test`.

`failsafe:verify` must be bound and executed. Omitting `verify` can make a build appear successful even though reports recorded failures.

### 16.2. Do not confuse with -DskipITs

In Failsafe, `-DskipITs` can skip running ITs and verification depending on version/config. Yet the Maven lifecycle still passes through `pre-integration-test` and `post-integration-test` if another plugin has goals bound to those two phases.

A project launching a real server can still pay the cost of starting the server **even when you skipped ITs**. To disable **provisioning + IT + teardown** together under a single toggle, put **related executions into a single Maven profile** enabled/disabled together, or use the provisioning plugin's own skip mechanism. Do not assume Failsafe's skip flag controls AntRun, Docker plugins, or Jetty plugins.

---

## 17. Profiles to activate the entire integration test lifecycle

For large products, a sound strategy is grouping IT-related plugin executions into a shared **profile**, such as `with-it`:

~~~xml
<profiles>
    <profile>
        <id>with-it</id>
        <build>
            <plugins>
                <!-- Provisioning plugin: pre-integration-test -->
                <!-- Failsafe: integration-test and verify -->
                <!-- Cleanup plugin: post-integration-test -->
            </plugins>
        </build>
    </profile>
</profiles>
~~~

This is a **POM structural outline**, not a runnable configuration. To use an actual profile, move the complete plugin/execution blocks from `build/plugins` into `profile/build/plugins` with valid XML.

Then CI or developers select:

~~~bash
mvn -Pwith-it clean verify
~~~

When the profile is inactive, IT-only goals inside it are not triggered. This coordinates the entire resource lifecycle more cleanly than passing `-DskipITs` while leaving server plugins running.

**Warning:** Maven profiles can be activated via settings, JDK, files, or properties, so to know what is actually active inspect `mvn help:active-profiles` and `mvn help:effective-pom`, not just the POM.

---

## 18. Multi-module: which module should own IT resources?

In a reactor:

~~~text
platform/
├── pom.xml
├── core/
│   └── pom.xml
├── adapter/
│   └── pom.xml
└── integration-tests/
    └── pom.xml
~~~

Two common designs:

1. **Each module owns its own fixtures** under its `${project.build.directory}` with its own pre/post bindings.
2. **A dedicated `integration-tests` module** owns the shared environment for a group of modules, avoiding multiple modules starting/stopping the same database or service simultaneously.

Do not set a database provisioning execution to **be inherited by default across all modules** if only one module needs the database. Modules may build in parallel and contend over ports, schemas, or volumes.

### 18.1. Aggregation vs. inheritance

`<modules>` only adds modules to the reactor; propagating plugin configuration from a parent requires a `<parent>` relationship. A plugin declared in `build/plugins` in a parent can be inherited by children per Maven's model; an execution creating a service or deleting files in the parent could therefore run multiple times unless constrained.

If an execution is intended only for the parent, consider `<inherited>false</inherited>` on that plugin/execution. If it serves only the IT module, place it in that module's POM. Do not work around this by hardcoding all modules to the same `target/it-fixture`; that increases overlapping data/cleanup risks.

### 18.2. -pl and -am can alter resource lifecycle scope

Example (only when the reactor actually has artifactId `integration-tests`):

~~~bash
mvn -pl :integration-tests verify
~~~

Selects only the `integration-tests` module. If it depends on internal artifacts not yet installed, the build may fail to resolve dependencies.

~~~bash
mvn -pl :integration-tests -am verify
~~~

`-am` also builds upstream dependency modules in the reactor. If those modules also bind pre/post/IT goals, they may run their own resource lifecycles and contend.

Check effective POMs, phase bindings, and resource names of **every selected module** before enabling parallel builds.

### 18.3. Do not use a fixed port across concurrent builds

Two jobs both claiming `localhost:8080` can trigger `Address already in use`. Solutions: dynamic port allocation, network isolation, separate CI workspaces, or a dedicated service sandbox per build ID. Determined endpoint parameters must be passed consistently to integration tests.

---

## 19. Is using Testcontainers or a JUnit extension appropriate?

Yes. If an integration test directly owns its resource—for example, starting a PostgreSQL container in JUnit `@BeforeAll` and stopping it in `@AfterAll` or via the Testcontainers extension—you **may not need** pre/post provisioning plugins.

Comparison of models:

| Who owns the lifecycle? | When to use? | Notes |
| --- | --- | --- |
| Maven `pre`/`post` | Build-level resources needed before Failsafe runs, e.g., deploying a shared WAR/service | Needs setup/teardown bindings, readiness, CI fallback cleanup |
| JUnit extension/Testcontainers | Resources tied to a test class/suite needing per-test isolated fixtures | Ensure JUnit/Testcontainers cleans up and does not clash with Maven cleanup |
| CI orchestration | Pipeline-level or cross-project resources | Maven tests only receive endpoints; CI handles setup/teardown outside Maven |

Do not simultaneously have Maven `post-integration-test` delete a container that a JUnit extension still considers its managed resource, or vice versa. Pick **one primary owner**, with other layers acting only as controlled fallback cleanup.

### 19.1. Testcontainers does not solve everything automatically

A test container still requires a compatible Docker runtime, network permissions, available images, and timeouts. It also needs cleanup mechanisms when CI is killed. Choosing Testcontainers is an architectural decision, not a prerequisite to understanding Maven phases.

---

## 20. Checking test discovery and reports when resources go unused

If you run `mvn clean verify` and see:

~~~text
target/it-setup.marker
target/it-cleanup.marker
~~~

yet Failsafe reports lack `FixtureLifecycleIT`, possible causes include:

- Failsafe plugin is not bound to the right phases.
- The test class is in the wrong directory outside `src/test/java`.
- The name does not match `*IT.java`/`IT*.java`/`*ITCase.java`.
- JUnit dependency/engine or test classpath is wrong.
- A profile containing the plugin is inactive.
- `-DskipITs` or another skip flag is in effect.
- The IT was excluded via `includes/excludes`.
- The test failed compilation so Maven stopped at `test-compile`.

### 20.1. Reading the right reports

Surefire:

~~~text
target/surefire-reports/
~~~

Failsafe:

~~~text
target/failsafe-reports/
target/failsafe-reports/failsafe-summary.xml
~~~

A Failsafe XML report from this exercise might contain:

~~~xml
<testsuite name="vn.example.itlifecycle.FixtureLifecycleIT"
           tests="2"
           failures="0"
           errors="0"
           skipped="0">
    <!-- testcase and other properties generated by the plugin -->
</testsuite>
~~~

This is an **illustrative snippet**, not fixed complete XML that the plugin must emit verbatim. A failing run might show `tests=2, failures=1`. What matters is reading the current build's results.

### 20.2. failIfNoTests=true to catch zero-test runs

The sample POM declares:

~~~xml
<failIfNoTests>true</failIfNoTests>
~~~

in Failsafe configuration. If no ITs are discovered, the plugin is instructed to fail per policy, avoiding a false green build.

In a multi-module system where only one module contains ITs, do not copy `failIfNoTests=true` to every module and cause library modules to fail needlessly. Instead, bind Failsafe in the IT module or an appropriate profile.

---

## 21. Diagnosing common situations

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `mvn test` does not create fixture | Did not reach `pre-integration-test` phase | Run `mvn clean verify` |
| `mvn package` builds JAR yet does not run ITs | `package` precedes `pre-`/IT | Run `verify` |
| Fixture remains after `mvn integration-test` | Maven 3 stopped at IT phase, before `post-` | Do not use that phase command for full lifecycle; choose `verify` |
| Test fails and cleanup does not run | Using fail-fast plugin or plugin/JVM error before `post-` | Check logs; use Failsafe and external cleanup |
| IT fails even though resource "started" | Resource not ready yet | Add health/readiness check with deadline |
| JUnit IT runs early in `test` phase | Test name matches Surefire patterns or wrong `includes` | Rename `*IT`, separate Surefire/Failsafe |
| IT does not run | Failsafe not bound or wrong `includes` | Effective POM, failsafe reports, `failIfNoTests` |
| `failsafe:integration-test` records failure yet Maven keeps going | Verdict is deferred so `post-` can run | Ensure `failsafe:verify` is bound at `verify` |
| Test failed yet `BUILD SUCCESS` | Omitted `verify` goal, skip flags, or ignored failures | Check CLI, effective POM, and summary |
| Cleanup wipes out JAR/reports too | `delete` goal targeted all of `target` | Scope deletion strictly to `target/it-fixture` |
| Cleanup marker still present after old failed build | Stale file from not cleaning | Use `mvn clean verify` and read logs |
| Test service/DB contention | Two jobs share port/name/schema | Isolate by job ID, dynamic ports |
| `-DskipITs` yet service still starts | Skip flag applies only to Failsafe | Put setup/teardown in a profile or apply corresponding skips |
| Windows fails running Unix shell script | Non-portable script or background process | Use OS-aware plugin or shell-specific script |
| Test hits wrong endpoint | Hardcoded host/port or system property not passed | Check Failsafe `systemPropertyVariables` |
| IT fails with missing class | Insufficient test dependencies/classpath | Inspect Failsafe report, dependency tree |
| Setup fails leaving partial resources | Maven does not automatically run `post-` after `pre-` failure | External CI cleanup and TTL |
| Parallel modules stop the same service | Unclear resource ownership | Assign one owner module or per-module isolation |

### 21.1. Six-step investigation

1. Record the exact Maven command, Maven version, and module executed.
2. Identify whether the failure occurred in `pre-integration-test`, `integration-test`, `post-integration-test`, or `verify`.
3. Inspect effective POM: which plugins bind which goals, execution IDs, and profiles.
4. Check setup logs/health, then IT reports and test counts.
5. Check `post-` cleanup logs and remaining resources; do not trust potentially stale markers alone.
6. Fix the root cause and re-run `mvn clean verify` in a safe workspace; for real resources, confirm no build containers/volumes/processes remain.

Do not blindly delete all Docker resources or the Maven repository to "clean up"; cleanup must target only resources created by the test.

---

## 22. Setup/teardown strategy in CI

An integration test pipeline typically has at least two cleanup layers:

**Layer 1 — Maven lifecycle:**

~~~text
pre-integration-test -> integration-test -> post-integration-test -> verify
~~~

**Layer 2 — CI finalizer:**

~~~text
job finishes / fails / is cancelled
    |
    v
cleanup only resources tagged with this job/build ID
    |
    v
collect logs + report cleanup outcome
~~~

The CI finalizer does not interfere with the normal path when Maven cleans up sufficiently, yet reclaims resources if Maven is aborted before `post-`. Design cleanup to be **idempotent**: calling it again will not destroy out-of-scope data.

### 22.1. What to archive in CI artifacts

- Maven/JDK versions, source revision, and profiles/flags used.
- Surefire/Failsafe reports, especially `failsafe-summary.xml`.
- Logs of resource start/stop plugins, readiness, and timeouts.
- Resource ID/namespace in safe form without exposing credentials.
- Final confirmation that the build's resources stopped/were deleted.
- Hash of the tested and deployed artifact.

A `BUILD FAILURE` build where cleanup succeeded is **a valuable outcome**: test failures are surfaced accurately while the environment is reclaimed.

### 22.2. Do not grant excessive destructive privileges to test runners

A test account should only provision and delete resources within a dedicated test namespace. If the account has permission to drop a production database, a POM/script bug can cause catastrophic data loss. Use scoped credentials and test endpoints, verifying guardrails before cleanup.

---

## 23. Hands-on exercises

### Exercise A — Explain phase order

Without looking back at the table, draw the order `package → pre-integration-test → integration-test → post-integration-test → verify`. Name one kind of task for each phase. Explain why a phase with no bound goal does not create resources by itself.

### Exercise B — Successful run

Build `it-resource-lifecycle-demo` from sections 6–8. Run:

~~~bash
mvn clean verify
~~~

Confirm **1 unit test and 2 integration tests PASS**. Check `it-setup.marker`, `it-cleanup.marker`, and the absence of `it-fixture/state.txt`.

### Exercise C — Reading state during integration-test

In `FixtureLifecycleIT`, explain why `fixtureIsReadyDuringIntegrationTest` must find `state.txt`, even though that file is deleted after `verify`. If it is missing before the test runs, which phase binding might be wrong?

### Exercise D — Intentionally fail the test

Run:

~~~bash
mvn "-Dit.force.failure=true" clean verify
~~~

Expect `failsafe:verify` to FAIL the build. Verify `it-cleanup.marker` still exists and `it-fixture` was deleted. Why does a failed build status **not contradict** a successful cleanup?

### Exercise E — Misplacing cleanup in the wrong phase

In a copy of the project, try changing `cleanup-it-fixture` from `post-integration-test` to `pre-integration-test`. Predict that the fixture may be deleted right before `integration-test` runs, causing `fixtureIsReadyDuringIntegrationTest` to fail. Restore the proper phase after observing.

### Exercise F — Omitting verify

In a copy of the POM, temporarily remove the `verify-integration-tests` execution and run the failure scenario. Why can the failing IT report exist without Maven concluding as expected? Restore the execution and confirm Failsafe `verify` flags the error.

### Exercise G — Running integration-test directly

Analyze `mvn integration-test` in **Maven 3.9.x**: which phases ran and which did not? Why is this unsafe when the resource is a server still holding a port? Do not intentionally run this scenario against a real server without a fallback teardown plan.

### Exercise H — Skipping integration tests

Run:

~~~bash
mvn -DskipITs clean verify
~~~

Observe whether AntRun setup/cleanup still runs even though Failsafe skipped. Design a profile to toggle **all three action groups** together: setup, integration tests, and cleanup.

### Exercise I — From fixture to database

Propose a database IT design with build-ID namespacing, schema migration, readiness timeout, connection properties, test queries, and idempotent cleanup. Distinguish **container created** from **database ready to serve queries**.

### Exercise J — Multi-module

A reactor has `core`, `api`, and `integration-tests`. Choose which module owns the test database. Why should the database-start plugin not be automatically inherited by every module? Analyze `-pl :integration-tests -am verify` when other modules also bind resource lifecycles.

### Exercise K — Failure preventing post-phase execution

A CI runner is killed mid-`integration-test`. Why can Failsafe not guarantee post cleanup? Propose a CI finalizer + resource TTL mechanism and how to prove it deletes only resources owned by that build.

### Exercise L — Reviewing a PR

A PR changes `mvn clean verify` to `mvn integration-test` to be "faster". Review the impact in Maven 3: resource cleanup, Failsafe `verify`, and false-green risk. Propose the right command and valid optimizations, such as module selection or profiles, without dropping post-verification lifecycle phases.

---

## 24. Pre-production checklist

- [ ] Unit tests and integration tests are properly classified; ITs follow Failsafe naming.
- [ ] Versions of Surefire, Failsafe, and provisioning/cleanup plugins are pinned.
- [ ] Setup goal is bound properly to `pre-integration-test`.
- [ ] Test execution goal is bound properly to `integration-test` via Failsafe.
- [ ] Cleanup goal is bound properly to `post-integration-test`.
- [ ] `failsafe:verify` goal is bound properly to `verify`.
- [ ] The Maven command actually runs up to `verify` on Maven 3.
- [ ] Standalone `mvn integration-test` is never treated as completing the resource lifecycle.
- [ ] Setup checks resource readiness with an explicit timeout, not just spawning a process.
- [ ] Resources have isolated names/paths/ports/namespaces and a clear owner.
- [ ] Cleanup stops/deletes only build-created resources, never wiping all of `target`/reports.
- [ ] Cleanup is safe to re-run, bounded by timeouts, and produces evidence.
- [ ] Fallback cleanup exists if `pre-` fails, the runner is killed, or the job is cancelled.
- [ ] Team knows `-DskipITs` does not automatically disable other plugins' goals.
- [ ] Actual executed test counts are verified via Failsafe reports and `failsafe-summary.xml`.
- [ ] An ordinary assertion failure was tested and `post-` cleanup was confirmed to still run.
- [ ] Tested in a real runtime/container/CI environment before placing in a product pipeline.
- [ ] Secrets and test resource deletion permissions are appropriately restricted.

**Conclusion:** In Maven 3, `pre-integration-test` is where **resources are prepared**, `integration-test` is where **Failsafe runs tests**, `post-integration-test` is where **resources are reclaimed**, and `verify` is where **test results are confirmed after cleanup**. To execute all four steps in order, use `mvn verify`. This is a safer workflow for ordinary assertion failures, though CI fallback cleanup is still necessary for infrastructure failures or abrupt Maven termination.

## 25. Official documentation

- [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): default lifecycle ordering, roles of `pre-integration-test`, `integration-test`, `post-integration-test`, `verify`, and warnings about direct phase invocations in Maven 3.
- [Apache Maven Failsafe Plugin — Introduction](https://maven.apache.org/surefire/maven-failsafe-plugin/): why Failsafe defers integration-test assertion failures so cleanup runs, and introduction to the two goals `integration-test`/`verify`.
- [Maven Failsafe Plugin 3.5.4 — Usage](https://maven.apache.org/surefire-archives/surefire-3.5.4/maven-failsafe-plugin/usage.html): configuring executions and running `mvn verify`.
- [Maven Failsafe Plugin 3.5.4 — Plugin Details](https://maven.apache.org/surefire-archives/surefire-3.5.4/maven-failsafe-plugin/plugin-info.html): Maven/JDK requirements, goals, and plugin parameters.
- [Maven Failsafe Plugin — Inclusions and Exclusions](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/inclusion-exclusion.html): default IT class names and discovery configuration.
- [Maven Failsafe Plugin — Using JUnit Platform](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/junit-platform.html): JUnit Jupiter engine integration.
- [Apache Maven AntRun Plugin 3.1.0 — Usage](https://maven.apache.org/plugins-archives/maven-antrun-plugin/usage.html): binding Ant `target`, `mkdir`, `echo`, and `delete` into Maven builds.
- [Apache Maven Help Plugin — effective-pom](https://maven.apache.org/plugins/maven-help-plugin/effective-pom-mojo.html): inspecting plugin executions and configurations after parent/profile merging.
