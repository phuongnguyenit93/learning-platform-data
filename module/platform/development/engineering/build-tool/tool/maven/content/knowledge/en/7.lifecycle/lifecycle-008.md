# pre-integration-test, integration-test, and post-integration-test in the Maven Lifecycle

## 1. The Problem to Solve: Integration Tests Need a Live Environment

Unit tests usually run directly against Java classes and dependencies on the classpath. In contrast, **integration tests** may have to interact with multiple components simultaneously: the packaged application, a database, a message broker, an HTTP server, configuration files, or a mock service. If you only run tests without preparing the environment, results easily fail due to missing resources. If tests finish without cleanup, the developer machine or CI may still have active processes/ports/containers running.

Maven dedicates phases in the **default build lifecycle** for this need:

1. `pre-integration-test`: prepare the test environment.
2. `integration-test`: run integration tests according to configured plugins.
3. `post-integration-test`: reclaim resources and perform post-test tasks.
4. `verify`: evaluate test results, apply acceptance criteria, and report build success/failure.

The first three phases are the focus of this lesson; `verify` is explained alongside them because omitting this step leads to misunderstanding test status. With Maven 3, the recommended command to run the full cycle is **`mvn verify`** or **`mvn clean verify`**.

Important point: phase names **do not automatically spin up servers or generate an integration test suite**. Maven only runs **plugin goals that are bound** to the corresponding phase. If no goal is bound to a phase, that phase may produce no action.

## 2. Position of the Three Phases in the Full Lifecycle

Here is the abbreviated order of the default lifecycle in Maven 3:

```text
validate
   |
compile
   |
test-compile
   |
test                  <-- unit tests (usually Maven Surefire)
   |
package               <-- create JAR/WAR
   |
pre-integration-test  <-- stand up environment
   |
integration-test      <-- run integration tests (usually Maven Failsafe)
   |
post-integration-test <-- clean up environment
   |
verify                <-- evaluate results, decide PASS/FAIL
   |
install
   |
deploy
```

There are also intermediate phases like `process-resources` and `prepare-package` in the actual lifecycle. The diagram keeps only the milestones needed to see relationships between compile, test, package, and integration test.

**Invoking a phase in a lifecycle traverses the phases preceding it**, without automatically running the phases following it. For example, in Maven 3:

- `mvn test`: stops at the `test` phase; does not reach `package` or the integration test trio.
- `mvn package`: stops at `package`; typically creates the JAR and has run unit tests, yet has not reached `pre-integration-test`.
- `mvn integration-test`: runs phases up to `integration-test`, **not reaching `post-integration-test` or `verify`**; thus it may leave the environment running.
- `mvn verify`: passes through **the entire** pre → integration → post → verify sequence.
- `mvn clean verify`: runs the **clean lifecycle** to clear old build outputs, then runs the default lifecycle up to verify. `clean` and `post-integration-test` serve two different purposes.

Maven 4 introduces changes around `before:`/`after:` phases and directly invoking `integration-test`: Maven 4 may run the corresponding post-steps bound with the new mechanism, rather than the Maven 3 behavior described above. When writing documentation for multiple environments, still **choose `verify` as the endpoint** because it accurately expresses “run and verify integration tests” and includes checking Failsafe results.

## 3. Distinct Role of Each Phase

### 3.1. `pre-integration-test`: Preparing the Environment

This phase runs **after package, before integration-test**. Tasks commonly bound to this phase:

- Starting a temporary database, HTTP server, container, or mock service.
- Creating schemas, seeding fixture data, or deploying a test application.
- Providing connection info, ports, and environment variables needed for tests.
- Creating state/config files serving integration tests.
- Waiting for `readiness` conditions, if the configured plugin/script does so.

For example, for a service needing PostgreSQL: the project's plugin/tool can start a database container, wait for a health check, apply migrations, and supply a JDBC URL. Do not merely “sleep a few seconds” and assume the service is ready.

**Not all preparation steps belong to Maven by default.** Whether they execute depends on plugins and POM configuration. All examples in this lesson use **Maven Antrun Plugin** to create a small fixture file, solely to observe lifecycle order without requiring Docker or a real DB.

### 3.2. `integration-test`: Running Tests Against the Prepared Environment

This phase runs tests evaluating **the collaboration of multiple components**. For Java projects, **Maven Failsafe Plugin** (`failsafe:integration-test` goal) is commonly used. Tests may call REST endpoints, query DBs, read messages published to a broker, or assert on resources created by the preceding phase.

Some principles:

- Tests must check meaningful behavior; merely asserting “server returns HTTP 200” is insufficient for all functionality.
- Tests should be independent and reproducible; clean test data and avoid affecting real databases.
- Distinguish assertion failures from infrastructure failures, timeouts, occupied ports, or dirty test data.
- Use readiness waits and reasonable timeouts to avoid race conditions.

**When using Failsafe properly configured, integration test assertion failures do not terminate Maven immediately at this phase.** Failsafe holds the results so that the `verify` phase decides whether the build fails. Consequently, `post-integration-test` still gets a chance to run and tear down the environment. If using another goal that errors immediately at `integration-test`, Maven may halt before cleanup; hence plugin selection and failure reporting point matter greatly.

### 3.3. `post-integration-test`: Tearing Down and Wrapping Up

Tasks that can be bound to this phase:

- Shutting down test servers, databases/containers, releasing ports and connections.
- Cleaning temporary files, volumes, or fixture data created for integration tests.
- Collecting logs, reports, or traces/coverage before deleting needed resources.
- Restoring temporary state created for testing.

**Important note:** this is a regular phase in the Maven lifecycle, not an absolute `finally` block. If Maven is killed, the CI runner crashes, or a plugin fails before reaching post, cleanup may fail to run. For real systems, combine cleanup inside the test-environment management tool with a final CI job cleanup step (e.g., an always-run step), along with timeouts/resource limits.

### 3.4. `verify`: Deciding the Final Result

The `verify` phase runs after `post-integration-test`. The `failsafe:verify` goal is normally bound here to read prior reports and **fail the build** if integration tests failed. Other plugins can bind to verify to check artifact quality, coverage, or release rules.

With Maven Failsafe, the pair of goals has distinct roles:

| Plugin Goal | Commonly Bound Phase | Role |
| --- | --- | --- |
| `failsafe:integration-test` | `integration-test` | Runs `*IT` tests and records results |
| `failsafe:verify` | `verify` | Reads integration test results and reports PASS/FAIL to Maven |

If running only up to `integration-test` or invoking `failsafe:integration-test` directly, a failing test run **does not necessarily give the Maven command the failing exit code you expect**. The verify milestone is indispensable when CI needs to block non-passing builds.

## 4. Surefire and Failsafe: Both Run Tests, Yet at Different Positions

| Criterion | Maven Surefire Plugin | Maven Failsafe Plugin |
| --- | --- | --- |
| Common target | Unit tests | Integration tests |
| Default phase | `test` | `integration-test` and `verify` |
| Common test naming patterns | `Test*.java`, `*Test.java`, `*Tests.java`, `*TestCase.java` | `IT*.java`, `*IT.java`, `*ITCase.java` |
| Conventional test code directory | `src/test/java` | Can also be `src/test/java` |
| Common reports | `target/surefire-reports` | `target/failsafe-reports` |
| On assertion failure | Normally fails at `test` | Records failure at integration-test, fails build at `verify` |

**Class names are merely test discovery conventions, not definitions of test quality.** A class `GreetingIT` counts as a meaningful integration test only when it actually verifies appropriate interactions. Other patterns can be configured via `includes`/`excludes`.

Both plugins require a compatible test framework/engine (e.g., JUnit Jupiter) on the test classpath. Adding a JUnit dependency **does not automatically configure Failsafe** to run integration tests in the lifecycle: corresponding goals must be bound to phases.

Do not arbitrarily bind Surefire to `integration-test` when post-test environment cleanup is needed: failing early can block `post-integration-test`. Failsafe is designed to defer failure reporting until verify.

## 5. Complete Java 17 Example: Prepare → Run IT → Clean Up → Verify

Let's create a small Java project **without needing a database or Docker connection**. At `pre-integration-test`, AntRun creates `target/it-fixture/ready.txt` with string `READY`. At `integration-test`, Failsafe runs `GreetingIT`, which reads that exact file and calls application code. At `post-integration-test`, AntRun deletes the fixture directory. At `verify`, Failsafe checks test results.

The example uses JDK 17+, Maven 3.9.x, and pinned plugin versions. When using Maven 4 or different plugin versions, verify compatibility against current documentation.

### 5.1. Directory Structure to Create

```text
maven-integration-lifecycle/
├── pom.xml
└── src/
    ├── main/
    │   └── java/
    │       └── com/example/lifecycle/Greeting.java
    └── test/
        └── java/
            └── com/example/lifecycle/
                ├── GreetingTest.java
                └── GreetingIT.java
```

- `Greeting.java` contains application code and `main`.
- `GreetingTest.java` is a unit test, run by Surefire at the `test` phase.
- `GreetingIT.java` is an integration test, run by Failsafe at the `integration-test` phase.
- `target/` and fixtures are created **at build time**. Do not manually pre-create `target/it-fixture`; that is the job of pre-integration-test.

### 5.2. Complete `pom.xml` File

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>maven-integration-lifecycle</artifactId>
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
                                <echo file="${project.build.directory}/it-fixture/ready.txt"
                                      encoding="UTF-8">READY</echo>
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
                                <delete dir="${project.build.directory}/it-fixture"/>
                            </target>
                        </configuration>
                    </execution>
                </executions>
            </plugin>

            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.5.2</version>
                <configuration>
                    <systemPropertyVariables>
                        <fixture.path>${project.build.directory}/it-fixture/ready.txt</fixture.path>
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
                        <id>verify-integration-results</id>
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

What this POM **actively configures**:

1. `maven.compiler.release=17`: requests Java 17 bytecode/APIs and a supporting JDK.
2. `junit-jupiter` with `scope=test`: provides the JUnit Jupiter library and engine for tests; does not add JUnit to application runtime.
3. `maven-surefire-plugin`: runs `GreetingTest` in the `test` phase per standard JAR lifecycle bindings.
4. `maven-antrun-plugin` with two `execution` blocks: creates fixture file at `pre-integration-test`; deletes only the fixture directory at `post-integration-test`.
5. `maven-failsafe-plugin` with two goals having explicit phases: runs `GreetingIT` at `integration-test`, evaluates results at `verify`.
6. `fixture.path`: the JVM running integration tests receives the path to the fixture via a system property to avoid depending on the forked process's working directory.

Configuration here uses AntRun solely to observe the lifecycle. With a real HTTP server, DB, or container, use appropriate plugins/tools and explicit readiness conditions. Do not take this example as a promise that Maven/AntRun inherently knows how to launch every kind of infrastructure.

### 5.3. The `src/main/java/com/example/lifecycle/Greeting.java` File

```java
package com.example.lifecycle;

public final class Greeting {
    private Greeting() {
    }

    public static String message() {
        return "Hello, Maven IT!";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

`message()` is a small function testable independently; `main` allows running and verifying stdout after building.

### 5.4. The `src/test/java/com/example/lifecycle/GreetingTest.java` File

```java
package com.example.lifecycle;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class GreetingTest {
    @Test
    void messageHasExpectedValue() {
        assertEquals("Hello, Maven IT!", Greeting.message());
    }
}
```

This is a **unit test**. It needs no fixture file or external service, so it fits running in the `test` phase. Surefire discovers it because `GreetingTest` matches the `*Test` pattern.

### 5.5. The `src/test/java/com/example/lifecycle/GreetingIT.java` File

```java
package com.example.lifecycle;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;

class GreetingIT {
    @Test
    void seesFixturePreparedByLifecycle() throws IOException {
        String configuredPath = System.getProperty("fixture.path");
        assertTrue(configuredPath != null && !configuredPath.isBlank(),
                "Missing fixture.path system property");

        Path fixture = Path.of(configuredPath);
        assertTrue(Files.isRegularFile(fixture),
                "Fixture must exist before integration tests");

        String contents = Files.readString(fixture, StandardCharsets.UTF_8).trim();
        assertEquals("READY", contents);
        assertEquals("Hello, Maven IT!", Greeting.message());
    }
}
```

This is a **simulated integration test** representing a scenario dependent on a prepared environment: if the fixture is missing or malformed, the test fails. In a real system, the fixture could be a database/schema, HTTP server, or broker instead of a file.

`GreetingIT` lives in `src/test/java` and is still **compiled** at `test-compile`. The main difference is **when plugins locate and run tests**: by default Surefire runs `*Test`, and Failsafe runs `*IT`. Integration tests do not have to live in a separate directory; you can organize them separately via plugin configuration if your project needs to.

### 5.6. Running the Full Cycle and Observing Outputs

Open a terminal in the directory containing `pom.xml`:

```bash
mvn -version
mvn clean verify
java -cp target/classes com.example.lifecycle.Greeting
```

Provided dependencies/plugins resolve and the JDK matches, Maven sequentially executes:

```text
test:                  GreetingTest runs via Surefire
package:               builds standard JAR
pre-integration-test:  AntRun creates target/it-fixture/ready.txt
integration-test:      Failsafe runs GreetingIT and records results
post-integration-test: AntRun deletes target/it-fixture
verify:                Failsafe checks integration test results
```

This is a **phase-by-phase description**, not fixed Maven stdout logs. After `verify` succeeds, you will typically see:

- `target/classes/com/example/lifecycle/Greeting.class`;
- `target/maven-integration-lifecycle-1.0.0.jar`;
- `target/surefire-reports` containing `GreetingTest` results;
- `target/failsafe-reports` containing `GreetingIT` results and the Failsafe summary file;
- `target/it-fixture` **is gone**, because post-integration-test deleted it.

**Exact output** of the Java command `java -cp target/classes ...`:

```text
Hello, Maven IT!
```

If you only run `mvn test`, fixture preparation and `GreetingIT` do not get their turn to run. If you only run `mvn package`, the JAR is packaged yet integration-test is still not reached. The difference between these commands is precisely why you should pick `verify` in CI jobs requiring integration tests.

## 6. Key Experiment: What Happens If the Integration Test FAILS?

To observe Failsafe's exact role, edit only one line in `GreetingIT.java`:

```java
assertEquals("READY", contents);
```

to:

```java
assertEquals("WRONG", contents);
```

Both snippets are **replacement lines inside the `GreetingIT` class**, not standalone Java programs. Then run:

```bash
mvn clean verify
```

**Expected progression** (assuming plugins launch normally):

1. `pre-integration-test` still creates the fixture containing `READY`.
2. `failsafe:integration-test` runs and records an assertion failure because expected is `WRONG` whereas actual is `READY`.
3. Failsafe does not fail the build immediately due to this assertion; Maven proceeds to `post-integration-test`.
4. AntRun cleans up `target/it-fixture`.
5. `failsafe:verify` reads the results and reports **BUILD FAILURE**, and Maven returns a non-zero exit code. CI can block the release.

Restore the assertion back to `assertEquals("READY", contents);` and re-run so the test PASSES.

**Limitation to understand:** the ordering guarantee above applies to test failure types handled by Failsafe as designed. Plugin download errors, `pre-integration-test` plugin startup failures, abruptly killed processes, or infrastructure failures outside deferred test failure handling can prevent cleanup. For real costly resources, safe cleanup at the CI job or orchestration layer is still necessary.

## 7. Why Should You Not Invoke Integration Phases Separately in Maven 3?

In Maven 3, running:

```bash
mvn integration-test
```

**runs up to the end of the integration-test phase and then stops**. If `pre-integration-test` started a database, Jetty/Tomcat, or a container, `post-integration-test` **has not run**, so the service may still be alive. Without `failsafe:verify`, test results have not necessarily been evaluated into a failing exit code either.

Similarly:

- `mvn pre-integration-test`: may only stand up the environment without running tests or teardown.
- `mvn post-integration-test`: traverses pre, integration, and post yet **does not reach verify**, so it should not be treated as completing quality checks.
- `mvn failsafe:integration-test`: invokes a **direct plugin goal**, which does not mean Maven automatically runs the pre/post/verify phases; in the example the fixture may be missing.

**Commands to use for a complete workflow:**

```bash
mvn verify
mvn clean verify
```

Maven 4 brings substantial changes to how special phases work (`before:`/`after:` phases); do not mechanically apply Maven 3 behavior to Maven 4. Even though Maven 4 can run cleanup when invoking a single phase, checking integration results at the `verify` phase remains clear, understandable, and aligned with Failsafe.

## 8. Common Errors and Diagnostics

| Symptom | Cause / What to Check |
| --- | --- |
| Ran `mvn test` yet `*IT` did not run | Normal common behavior: Failsafe runs at `integration-test`; try `mvn verify` |
| Ran `mvn verify` yet no ITs ran | Check that Failsafe goals are bound to phases, `*IT`/`IT*` patterns, JUnit classpath/engine, plugin logs |
| Integration test cannot find file/server/DB | Check setup goal at `pre-integration-test`, paths, permissions, and readiness |
| Fixture exists yet test fails due to wrong data | Check seed, assertions, encoding, test order, and environment |
| Test FAILS yet integration-test phase does not stop | Failsafe intentionally defers assertion errors to `verify`; check reports and final exit code |
| Ran `mvn integration-test` and server remained running | With Maven 3, post/verify were not called; stop service per workflow and use `mvn verify` |
| Added Failsafe yet no `failsafe-reports` | Goals may be unbound/unexecuted, tests don't match patterns, or plugin misconfigured |
| Surefire mistakenly runs ITs or Failsafe runs unit tests | Check `includes`/`excludes` and class names, not just directories |
| `java -jar` reports missing `Main-Class` | Demo JAR lacks manifest main config; use `java -cp ... Greeting` or configure suitable packaging |
| Post deleted fixture yet reports remain | Expected: deletes only `target/it-fixture`, leaving `target/failsafe-reports` |
| Cleanup didn't run when CI was canceled | Post phase is not an absolute finally; add CI/container-level cleanup with proper permissions |

Some diagnostic commands:

```bash
mvn -version
mvn help:effective-pom
mvn -e clean verify
```

`mvn -version` confirms Maven/JDK; `help:effective-pom` shows plugin executions after applying configs/parents; `-e` prints stack traces when builds fail. `-X` can be used for deep debugging, though logs are very long and sometimes contain sensitive settings.

Read the report files in `target/failsafe-reports` instead of merely looking for the `BUILD FAILURE` line. When using a real integration environment, also collect logs from services/containers and ensure teardown does not wipe out evidence needed for investigation.

## 9. Principles for Designing a Reliable Integration Testing Cycle

1. **Provision the right resources:** define required services, versions, ports, credentials, and test data before starting.
2. **Wait for readiness instead of guessing:** use health/readiness probes, timeouts, and bounded retries where appropriate.
3. **Separate unit tests and integration tests:** fast unit tests at `test`; slower integration tests needing infrastructure run according to project policy.
4. **Use Failsafe for the integration-test/verify cycle:** leverage failing tests at verify so post gets a chance to clean up.
5. **Do not rely on post as the only cleanup:** CI can be canceled or services can fail before post; add safe fallback cleanup.
6. **Keep tests independent:** use temporary data and avoid touching production databases or overly privileged accounts.
7. **Retain reports:** Surefire/Failsafe results and logs must suffice to verify failure causes.
8. **Run at the right milestone:** pick `mvn verify` when confirming integration tests; `install` or `deploy` only after build quality is appropriately decided.

## 10. Post-Lesson Self-Assessment

- How does `pre-integration-test` differ from `integration-test`?
- Why does an integration test normally need both `post-integration-test` and `verify`?
- Why might Surefire be unsuitable if bound directly to the integration-test phase in a workflow requiring cleanup?
- In Maven 3, what can happen if you only invoke `mvn integration-test`?
- Where does `GreetingIT` in the example get its fixture from, and which phase deletes it?
- If `GreetingIT` hits an assertion failure yet `target/it-fixture` was deleted before the build failed, what Failsafe mechanism does that demonstrate?
- Why should you not rely solely on the post phase to clean up a real database/container?
- When migrating to Maven 4, why must you consult the lifecycle documentation for that exact version?

Key takeaway: **`pre-integration-test` prepares, `integration-test` tests, `post-integration-test` tears down, and `verify` grades the results.** Maven orchestrates **phase ordering**, while plugins perform real actions; choosing the right plugin and ending phase avoids dangling environments and false conclusions about build quality.

### Official Documentation

- [Maven Build Lifecycle: phase list, order, and notes on direct invocations](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html)
- [Maven Failsafe Plugin: integration-test, post, and verify](https://maven.apache.org/surefire/maven-failsafe-plugin/)
- [Maven Failsafe Plugin: integration-test goal](https://maven.apache.org/surefire/maven-failsafe-plugin/integration-test-mojo.html)
- [Maven Failsafe Plugin: verify goal](https://maven.apache.org/surefire/maven-failsafe-plugin/verify-mojo.html)
- [Maven Surefire: JUnit Platform and test naming conventions](https://maven.apache.org/surefire/maven-surefire-plugin/examples/junit-platform.html)
- [Maven AntRun Plugin: configuring run goal in lifecycle](https://maven.apache.org/plugins/maven-antrun-plugin/usage.html)
