# Risks of Invoking integration-test Without Continuing Through Cleanup Phases in Maven

## 1. Real-World Problem

A Maven project may start PostgreSQL, Redis, a Docker container, an HTTP server, or a temporary test environment before running **integration tests**. After tests finish, the project must shut down services, release ports, delete temporary data, collect reports, and verify final results. If a developer invokes:

~~~bash
mvn integration-test
~~~

then on **Maven 3.x**, Maven runs the default lifecycle up to the `integration-test` phase and stops, **without executing `post-integration-test` and `verify`**. If the task stopping services is bound to `post-integration-test`, services may remain running. If the project uses Maven Failsafe Plugin, test results may have been written to reports yet the `failsafe:verify` goal has not validated them.

Therefore, for Maven 3 projects with integration tests, the typically suitable command is:

~~~bash
mvn -B -ntp clean verify
~~~

`-B` enables batch mode, `-ntp` reduces artifact download logs; `clean` removes old build outputs, and `verify` traverses the required phases of the default lifecycle, including environment cleanup **if goals are configured for that phase**.

**Note the difference with Maven 4:** Maven 4 has a new `before:` and `after:` phase structure. When invoking a main phase, Maven 4 may automatically run the corresponding `before:`/`after:` phases; the old `post-integration-test` is an alias for `after:integration-test`. Hence the statement “`mvn integration-test` always skips cleanup” is **only accurate for Maven 3 behavior**. On Maven 4, the corresponding post-phase runs with the main phase, yet the `integration-test` command still **is not synonymous with having executed the `failsafe:verify` goal**. Verify the actual Maven version using `mvn -version` or `./mvnw -version`.

The hands-on lab below uses Maven 3.9.x and JDK 17+ to reproduce the exact early-stop case; at the end of the lesson there is a Maven 4 comparison.

## 2. Learning Objectives

After this lesson, learners will be able to:

1. Identify accurately the roles of `pre-integration-test`, `integration-test`, `post-integration-test`, and `verify`.
2. Distinguish **Maven phases** from **plugin goals**; know why `mvn integration-test` and `mvn failsafe:integration-test` are not equivalent.
3. Explain why Maven Failsafe Plugin defers reporting test failures until `failsafe:verify` to give teardown a chance to run.
4. State practical risks when skipping cleanup: dangling containers, occupied ports, leftover test data, incomplete reports/coverage, and misleading CI results.
5. Configure a Java 17 project with unit tests, integration tests, setup, and teardown; observe differences when stopping at `integration-test` versus going to `verify`.
6. Test a controlled failing integration test and analyze cleanup limitations when processes are interrupted.
7. Choose command invocations, CI configuration, and safe, repeatable resource handling.

## 3. The Integration Testing Phase Chain

On Maven 3, the relevant phases sit in the **default lifecycle** in order:

~~~text
... → compile → test → package
                          │
                          ▼
                 pre-integration-test
                          │
                          ▼
                   integration-test
                          │
                          ▼
                post-integration-test
                          │
                          ▼
                       verify
                          │
                          ▼
                    install → deploy
~~~

| Phase | Role | Illustrative Goal |
| --- | --- | --- |
| `pre-integration-test` | Prepare environment before tests | Start services, create data/volumes/fixtures |
| `integration-test` | Run integration tests | `failsafe:integration-test` |
| `post-integration-test` | Clean up environment, collect post-test data | Stop services, delete temporary resources |
| `verify` | Confirm test results and additional checks | `failsafe:verify` |

**Phases are execution milestones**, not standalone programs. Maven only has tasks to execute at a phase when packaging or plugin config **binds a goal to the phase**. Without a start-server goal at `pre-integration-test`, Maven does not create a server. Without a stop-server goal at `post-integration-test`, passing through this phase does not shut down a server either.

Difference from unit tests: the `test` phase normally uses Maven Surefire Plugin to run unit tests. Integration tests are typically run later, after `package`, so they can test against packaged artifacts or a more realistic environment.

## 4. Invoking a Phase vs. Invoking a Goal Directly Are Two Different Things

| Command | Meaning | Consequences to Note |
| --- | --- | --- |
| `mvn integration-test` | Runs default lifecycle up to `integration-test` phase | On Maven 3, misses teardown and `verify` |
| `mvn failsafe:integration-test` | Directly invokes a plugin goal | Does not automatically run lifecycle to build artifact/start environment |
| `mvn post-integration-test` | Runs up to environment cleanup phase | Maven 3 may run teardown yet stops short of `verify` |
| `mvn failsafe:verify` | Directly invokes Failsafe verification goal | Does not automatically stand up environment or re-run tests |
| `mvn verify` | Runs through `verify` phase of default lifecycle | Has the chance to run setup, integration tests, cleanup, and verify results per config |
| `mvn clean verify` | Cleans outputs then runs through `verify` | Suitable for verifying from a clean build |
| `mvn install` | Proceeds to `install` | Includes `verify` before installing artifact into local repository |

Do not invoke `pre-integration-test`, `integration-test`, or `post-integration-test` directly as the final CI command on Maven 3. These phases are intermediate steps of the workflow; they do not replace the final verdict at `verify`.

When using Maven Wrapper, substitute `./mvnw` (Unix) or `.\mvnw.cmd` (Windows) for `mvn` to use the Maven version declared by the project. Wrapper does not guarantee a suitable JDK by itself; still check `java -version` and the Java line from `mvnw -version`.

## 5. How Does Maven Failsafe Differ Critically From Surefire?

**Maven Surefire Plugin** normally runs unit tests at the `test` phase and fails the build when unit tests fail, depending on plugin config. **Maven Failsafe Plugin** is designed for integration tests, where an extra teardown step is needed after tests.

Failsafe has two main goals:

- `failsafe:integration-test`: runs integration tests and creates reports/summary. A failing test assertion is normally **recorded without failing the build immediately at this goal**, allowing the lifecycle to proceed through `post-integration-test`.
- `failsafe:verify`: reads the generated results, confirms integration tests meet criteria, and **fails the build if integration tests did not pass**.

Mechanism to understand:

~~~text
pre-integration-test
    Start database / server
          │
          ▼
integration-test
    Failsafe runs tests
    Test assertion fails ──> records result, normally does not stop lifecycle yet
          │
          ▼
post-integration-test
    Stop database / server
          │
          ▼
verify
    Failsafe reads results ──> BUILD FAILURE if ITs failed
~~~

Separating **recording test failures** from **concluding build failure** lets cleanup goals run in between. This is why Failsafe is more suitable than arbitrarily binding Surefire to `integration-test`: Surefire can stop immediately on test failure, leaving teardown with no chance to run.

**Important limitation:** Failsafe does not turn Maven into an absolute `try/finally` block. If Maven is killed, the runner disconnects, the setup plugin errors, the JVM crashes, the teardown command throws an exception, or the OS kills the process, cleanup can still be skipped. Therefore systems with real containers, servers, or cloud resources still need fallback cleanup mechanisms.

### Potentially Misleading Results

On Maven 3, when running `mvn integration-test` with Failsafe and a test has an assertion failure, Maven can print `BUILD SUCCESS` for that invocation, even though the test actually **failed**. That is not a test PASS state; the `failsafe:verify` goal has not run. Inspect test reports, the verify goal, and the exit code of `mvn verify`.

Typical report directory:

~~~text
target/failsafe-reports/
    dev.example.EnvironmentIT.txt
    TEST-dev.example.EnvironmentIT.xml
    failsafe-summary.xml
~~~

Report names may vary depending on plugin/test classname. `failsafe-summary.xml` is the data `failsafe:verify` evaluates; the mere existence of the file is not enough to prove the build verified successfully.

## 6. Technical Risks of Skipping Post-Phases

### 6.1. Dangling Servers or Containers

A plugin starts PostgreSQL, Kafka, Redis, Jetty, Tomcat, a Docker Compose stack, or a mock HTTP server at `pre-integration-test`. On Maven 3, `mvn integration-test` does not reach the stop goal at `post-integration-test`. The server may keep listening on ports, holding network connections, and causing conflicts on subsequent test runs. If JVMs/processes do not exit, the entire CI job can hang.

### 6.2. Leftover Test Data Causing Flaky Results

Integration tests can create tables, records, test users, buckets, temp files, databases, or volumes. If cleanup is skipped, the next run reads stale state, making tests order-dependent or unexpectedly fail due to pre-existing data. With parallel CI, two jobs could touch shared resources and produce unreliable results.

### 6.3. False-Green CI

Failsafe can save test failures without reporting build failure before `verify`. If CI treats the exit code of `mvn integration-test` as overall success, the pipeline risks allowing merges/releases despite red integration tests. Looking only at `BUILD SUCCESS` at this phase is insufficient.

### 6.4. Incomplete Reports or Coverage

Coverage-statistics plugins may bind collecting/aggregating data to phases after integration tests. If skipped, coverage files may remain incomplete or insufficient for decision-making. Check both report-generating goals and coverage-threshold-checking goals to ensure they ran.

### 6.5. Costs and Impact on Shared Environments

VMs, cloud databases, cluster namespaces, containers/volumes, and services outside developer machines can incur costs or hold locks. Missing cleanup can impact other users. Always tag resources by build/job id and clean only what **belongs to the owning job**.

### 6.6. Cleanup Only Runs When Declared

Even `mvn verify` **does not stop Docker automatically**. If the POM lacks a service-stopping goal at the cleanup phase, Maven will pass through that phase doing nothing. Thus two independent conditions must be verified: **the command traversed enough phases** and **the cleanup goal was configured properly**.

## 7. Java 17 Hands-On Project: Simulating Setup, Test, and Teardown

To avoid standing up a real database or container, this example uses `target/it-env/ready.txt` as a marker that an environment was prepared:

- `pre-integration-test` creates the file containing `READY`.
- `EnvironmentIT` verifies the file exists with the right content.
- `post-integration-test` deletes `target/it-env`.
- `verify` evaluates Failsafe results.

This way, after `mvn integration-test` on Maven 3 we observe **the marker remains**; after `mvn verify` we observe **the marker disappears**.

Prerequisites: JDK 17+, Maven 3.9.x, network connectivity to download plugins/dependencies on first run. Create structure:

~~~text
integration-lifecycle-demo/
├── pom.xml
└── src/
    ├── main/java/dev/example/App.java
    └── test/java/dev/example/
        ├── AppTest.java
        └── EnvironmentIT.java
~~~

### 7.1. Complete pom.xml File

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>dev.example</groupId>
    <artifactId>integration-lifecycle-demo</artifactId>
    <version>1.0.0</version>
    <packaging>jar</packaging>

    <properties>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <maven.compiler.release>17</maven.compiler.release>
        <it.forceFailure>false</it.forceFailure>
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
                <version>3.14.0</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-surefire-plugin</artifactId>
                <version>3.5.2</version>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.5.2</version>
                <configuration>
                    <systemPropertyVariables>
                        <it.marker.path>${project.build.directory}/it-env/ready.txt</it.marker.path>
                        <it.forceFailure>${it.forceFailure}</it.forceFailure>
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
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-antrun-plugin</artifactId>
                <version>3.1.0</version>
                <executions>
                    <execution>
                        <id>prepare-integration-environment</id>
                        <phase>pre-integration-test</phase>
                        <goals><goal>run</goal></goals>
                        <configuration>
                            <target>
                                <mkdir dir="${project.build.directory}/it-env"/>
                                <echo file="${project.build.directory}/it-env/ready.txt"
                                      message="READY"/>
                            </target>
                        </configuration>
                    </execution>
                    <execution>
                        <id>teardown-integration-environment</id>
                        <phase>post-integration-test</phase>
                        <goals><goal>run</goal></goals>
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
                <artifactId>maven-jar-plugin</artifactId>
                <version>3.4.2</version>
            </plugin>
        </plugins>
    </build>
</project>
~~~

In this configuration:

- Compiler Plugin generates Java 17 bytecode.
- Surefire runs unit tests at the `test` phase.
- Failsafe has two goals `integration-test` and `verify`. Placing them in `executions` as above lets Maven bind each goal to **the default phase declared by the goal itself**; this follows official documentation.
- Antrun creates the marker at `pre-integration-test` and deletes it at `post-integration-test`. Both executions have distinct `id`s for easy log inspection.
- `systemPropertyVariables` passes the marker file path and test failure flag into the JVM used by Failsafe; `it.forceFailure` defaults to `false` and can be overridden with `-Dit.forceFailure=true`.

Antrun goals here only touch the example's `target/it-env`. In projects using real Docker/Jetty, start/stop steps must be replaced by plugins or scripts suited to the actual resources and safe for re-runs.

### 7.2. Standalone Java Class

Create `src/main/java/dev/example/App.java`:

~~~java
package dev.example;

public final class App {
    private App() {
    }

    public static String message() {
        return "Integration lifecycle ready";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
~~~

Compile and run command:

~~~bash
mvn -B -ntp compile
java -cp target/classes dev.example.App
~~~

**Exact stdout of the final Java command:**

~~~text
Integration lifecycle ready
~~~

`mvn compile` stops at `compile`, so it has not yet requested creating the marker at the `pre-integration-test` phase.

### 7.3. Unit Test Using JUnit 5

Create `src/test/java/dev/example/AppTest.java`:

~~~java
package dev.example;

import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class AppTest {
    @Test
    void messageIsStable() {
        assertEquals("Integration lifecycle ready", App.message());
    }
}
~~~

The name `AppTest` fits Surefire's usual unit test discovery pattern. It tests Java code without depending on the environment marker.

### 7.4. Integration Test With Intentional Failure Switch

Create `src/test/java/dev/example/EnvironmentIT.java`:

~~~java
package dev.example;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.fail;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.Test;

class EnvironmentIT {
    @Test
    void environmentMustBePrepared() throws IOException {
        Path marker = Path.of(System.getProperty("it.marker.path"));

        assertTrue(Files.exists(marker),
                "pre-integration-test must create the marker");
        assertEquals("READY", Files.readString(marker).trim());
        assertEquals("Integration lifecycle ready", App.message());

        if (Boolean.parseBoolean(
                System.getProperty("it.forceFailure", "false"))) {
            fail("Intentional integration-test failure");
        }
    }
}
~~~

`EnvironmentIT` matches the `*IT.java` pattern normally discovered by Failsafe by default; this class **does not** match the `*Test.java` pattern used to run unit tests in common Surefire config. Both reside in `src/test/java` and both are compiled at `test-compile`.

The `it.forceFailure` flag is project-defined to exercise the failure path; it is not a built-in parameter with special meaning in Failsafe.

## 8. Practice A: Stopping at integration-test

Run **on Maven 3.9.x**, in the directory containing the POM:

~~~bash
mvn -version
mvn -B -ntp clean integration-test
~~~

Expected operations, in order:

1. `clean` removes old build outputs.
2. `compile`, `test-compile`, and `test` compile code and run `AppTest`.
3. `package` creates the main JAR.
4. `pre-integration-test` runs Antrun `prepare-integration-environment` and creates `target/it-env/ready.txt`.
5. `integration-test` runs Failsafe and `EnvironmentIT` reads marker `READY`.
6. Maven **stops** at `integration-test`; `teardown-integration-environment` and `failsafe:verify` have not run.

Check the file on Linux/macOS:

~~~bash
test -f target/it-env/ready.txt && echo "MARKER_EXISTS"
~~~

On a successful build, stdout of the check command above:

~~~text
MARKER_EXISTS
~~~

Equivalent check on Windows PowerShell:

~~~powershell
Test-Path .\target\it-env\ready.txt
~~~

Expected result:

~~~text
True
~~~

That is visible proof: **setup created the resource yet teardown did not run**. With a real server or container, the corresponding resource may continue consuming CPU, RAM, network ports, or service billing.

Do not apply this “MARKER_EXISTS” expectation to Maven 4 without verifying: Maven 4 altered post-phase execution behavior when invoking a main phase.

## 9. Practice B: Running Through verify to Clean Up

In the same directory, run:

~~~bash
mvn -B -ntp verify
~~~

On Maven 3, Maven again traverses the required phases, creates the marker at `pre-integration-test`, runs `EnvironmentIT`, and then executes `post-integration-test` and `failsafe:verify`. The teardown step deletes `target/it-env`, while Failsafe reports under `target/failsafe-reports` remain available for inspection.

On Linux/macOS:

~~~bash
if test -f target/it-env/ready.txt; then
    echo "MARKER_REMAINS"
else
    echo "MARKER_CLEANED"
fi
~~~

Expected stdout after verify/cleanup succeeds:

~~~text
MARKER_CLEANED
~~~

On Windows PowerShell:

~~~powershell
Test-Path .\target\it-env\ready.txt
~~~

Expected result:

~~~text
False
~~~

In the build log, check the **order** of the following goals/executions (this is a condensed recognition snippet, not the full log):

~~~text
maven-antrun-plugin:3.1.0:run (prepare-integration-environment)
maven-failsafe-plugin:3.5.2:integration-test (run-and-verify-integration-tests)
maven-antrun-plugin:3.1.0:run (teardown-integration-environment)
maven-failsafe-plugin:3.5.2:verify (run-and-verify-integration-tests)
~~~

Command used in CI when needing assurance that stale outputs are not used:

~~~bash
mvn -B -ntp clean verify
~~~

No need to run `mvn package` separately before `mvn verify` to “ensure packaging”: `verify` sits after `package` and Maven automatically executes preceding phases.

## 10. Practice C: Test Fails Yet Teardown Still Gets a Chance to Run

Run the command below to intentionally make `EnvironmentIT` report an assertion failure:

~~~bash
mvn -B -ntp clean integration-test -Dit.forceFailure=true
~~~

Here `it.forceFailure` is passed to the test JVM via `systemPropertyVariables`. Failsafe will record `Intentional integration-test failure`. For normal assertion errors, `failsafe:integration-test` is designed **not to fail immediately**, giving cleanup phases a chance to run. However, because the command stops at the `integration-test` phase on Maven 3, **teardown was not called** and `failsafe:verify` has not run either. Therefore this command's exit code may fail to reflect that the integration test is red.

Now invoke:

~~~bash
mvn -B -ntp clean verify -Dit.forceFailure=true
~~~

Expected sequence:

1. Antrun creates the marker.
2. Failsafe runs `EnvironmentIT` and records the test failure.
3. Antrun at `post-integration-test` deletes the marker.
4. Failsafe at `verify` reads the results and **marks the build FAILED**.

Inspect reports:

~~~text
target/failsafe-reports/
    dev.example.EnvironmentIT.txt
    TEST-dev.example.EnvironmentIT.xml
    failsafe-summary.xml
~~~

Reports remain on disk even though the marker was deleted, because cleanup only removes `target/it-env`. That is the right choice so CI still retains report artifacts when tests fail.

**Note on limitations:** If an error occurs in a setup goal, inside the plugin launcher, or if the runner/OS is killed before teardown, the lifecycle does not guarantee calling cleanup. This test case only verifies assertion failures handled by Failsafe as designed.

Restore the environment with the normal command:

~~~bash
mvn -B -ntp clean verify
~~~

If dependencies/plugins and code are valid, the build will PASS again.

## 11. Why Does Maven 4 Handle This Differently From Maven 3?

Apache Maven 4 changes the phase structure:

| Situation | Maven 3.x | Maven 4.x |
| --- | --- | --- |
| Setup phase | `pre-integration-test` | `before:integration-test`; old name may act as compatibility alias |
| Teardown phase | `post-integration-test` | `after:integration-test`; old name may act as compatibility alias |
| Command `mvn integration-test` | Stops before `post-integration-test` phase | Runs `before:` and `after:` sub-phases of `integration-test` phase |
| `failsafe:verify` | Must reach `verify` | Still must reach `verify` |
| Consistent command for projects with Failsafe | `mvn clean verify` | `mvn clean verify` remains clear, after verifying plugin compatibility |

Therefore, when upgrading Maven 3 → 4:

- Do not repeat the claim “integration-test definitely skips cleaning resources” without distinguishing versions.
- Read migration guides to move bindings from `pre-integration-test`/`post-integration-test` to `before:integration-test`/`after:integration-test`.
- Check compatibility of Failsafe, container-control plugins, coverage plugins, profiles, and parent POMs with Maven 4.
- Continue using `verify` as the milestone concluding integration tests, instead of treating `integration-test` as the final verdict.
- Run an intentionally failing test and observe teardown on the actual Maven version before changing CI.

Maven 4's phase changes **do not** guarantee resource cleanup when a process is abnormally interrupted. The fallback rules in the next section remain valuable.

## 12. Organizing Reliable Cleanup in Real Projects

A solid workflow needs all three layers:

**Layer 1 — lifecycle:** start plugin at setup phase and stop plugin at teardown phase. CI command reaches `verify` and includes Failsafe `integration-test` + `verify`.

**Layer 2 — fallback cleanup:** CI uses a final job step attempting to shut down resources even if Maven fails. For example, if a project actually has a `compose.it.yml` file configured specifically for integration tests, a GitHub Actions step can be used:

~~~yaml
steps:
  - name: Checkout source
    uses: actions/checkout@v4

  - name: Configure Java
    uses: actions/setup-java@v4
    with:
      distribution: temurin
      java-version: '17'

  - name: Run verification
    run: ./mvnw -B -ntp clean verify

  - name: Cleanup integration containers
    if: always()
    run: docker compose -f compose.it.yml down --remove-orphans
~~~

This is a **steps snippet**, not a complete workflow; the job needs `runs-on`, Maven Wrapper, and `compose.it.yml` actually present. The `if: always()` step attempts cleanup even when Maven reports FAIL, though it does not solve cases where the runner is lost or forcibly terminated. Use proper compose project name/working directory so only this job's resources are removed.

**Layer 3 — resource management:** name resources by job/build id, use TTLs when possible, isolate test environments, and log created resources. If using cloud infrastructure, include an orphan-reaper mechanism for dead runners. Never let cleanup “wipe everything” across containers or volumes because it can delete someone else's data.

A cleanup task should be:

- **Idempotent:** safe to re-run when resources are already cleaned.
- **Scoped:** affects only resources owned by the job.
- **Verifiable:** post-cleanup has commands checking whether containers/processes/files/ports remain.
- **Non-masking:** preserves test failure results and logs cleanup errors separately.
- **Evidence-preserving:** saves Failsafe reports before deleting reports or build directories.

If using two cleanup layers (Maven teardown and CI fallback cleanup), they must behave safely even when both run; avoid flows where deleting twice causes the second attempt to be treated as a critical failure.

## 13. Cases Where `mvn verify` Still Leaves Services Behind

Consider a POM shaped like:

~~~text
pre-integration-test: start-database
integration-test:     failsafe:integration-test
post-integration-test:(no stop-database)
verify:              failsafe:verify
~~~

Maven passes through `post-integration-test`, yet **no goal cleans up the database**. So the server can keep running even when `verify` reports PASS. A proper stop goal must be added, rather than changing the command to `mvn integration-test` or just tweaking Failsafe.

Similar situations include:

- Cleanup goal sits inside an unactivated profile.
- Parent POM declares an execution yet the module does not inherit/activate it as expected.
- Start and stop do not share the same resource id, project name, or environment.
- Stop goal is bound to a phase after `verify` or uses the wrong phase.
- Resource was created by an external script outside Maven that the teardown plugin does not know about.
- Failsafe completes yet reports are deleted before CI saves them.

Check the effective POM and actual goal logs, not just phase names.

## 14. Step-by-Step Troubleshooting Process

When CI has dangling containers, occupied ports, or unreliable integration test results:

1. **Identify the invoked command:** `mvn integration-test`, `mvn failsafe:integration-test`, or `mvn verify`? Was `clean` present?
2. **Identify Maven core:** `mvn -version` or Wrapper `-version`. Maven 3 and 4 differ on post-phases.
3. **Inspect execution plan:** check `<build><plugins><executions>`, parent, profiles, and packaging.
4. **Locate setup goal:** is there `pre-integration-test` (Maven 3) or `before:integration-test` (Maven 4)?
5. **Locate teardown goal:** right phase, right plugin, same resource ID? Any errors in logs?
6. **Read Failsafe reports:** actual tests run, test errors/failures, summary, and verify goal.
7. **Check leftover resources:** filter by job id; do not delete shared services by mistake.
8. **Check interruption causes:** timeout, cancel, JVM crash, power loss, setup plugin error.
9. **Fix at the mechanism:** `verify` command, Failsafe goals, teardown, and CI fallback cleanup.
10. **Re-verify:** run passing case and failure injection; confirm final state is clean.

Reference commands:

~~~bash
mvn -B -ntp help:effective-pom
mvn -B -ntp help:describe -Dplugin=org.apache.maven.plugins:maven-failsafe-plugin -Dgoal=integration-test -Ddetail
mvn -B -ntp help:describe -Dplugin=org.apache.maven.plugins:maven-failsafe-plugin -Dgoal=verify -Ddetail
~~~

`help:effective-pom` shows configuration after inheritance/profile application. `help:describe` supplies goal details. Both may download Maven Help Plugin if not cached. Use them to cross-check default phases and execution config, rather than inferring from a single `BUILD SUCCESS` line.

## 15. Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| “`mvn integration-test` cleans up resources in all Maven versions.” | On Maven 3 it stops before `post-integration-test`; Maven 4 has new `after:`. |
| “`BUILD SUCCESS` at integration-test means all ITs PASSED.” | Failsafe can defer reporting test failures until `failsafe:verify`. |
| “`mvn failsafe:verify` is equivalent to `mvn verify`.” | Direct goal does not automatically run all setup/test/cleanup phases. |
| “`mvn verify` automatically stops Docker.” | Only when a cleanup goal is bound and functions properly. |
| “Swapping Surefire for Failsafe is enough.” | Must also set test naming, dependencies, setup/teardown, and verify goal properly. |
| “Naming `*IT.java` automatically runs integration tests.” | Requires Failsafe plugin and suitable executions; check test counts. |
| “No test errors means no teardown needed.” | Resources can still hold ports/costs even if every assertion PASSES. |
| “Failsafe always cleans up even if the machine is killed.” | Maven lifecycle is not a `finally` immune to every interruption. |
| “`post-integration-test` is a Failsafe goal.” | It is a Maven 3 **phase**, while cleanup goals are provided by other plugins. |
| “Having `failsafe-summary.xml` suffices to prove verification PASSED.” | Must inspect the `failsafe:verify` goal and final build status. |

## 16. Self-Check Exercises

**Exercise 1 — predict before running.** With the POM in section 7 on Maven 3, run `mvn clean integration-test`. Does the marker remain or disappear? Which goals ran? **Answer:** marker remains; Failsafe `integration-test` ran, while Antrun teardown and Failsafe `verify` did not run.

**Exercise 2 — fix the command.** Replace with `mvn clean verify`. What should be observed? **Answer:** tests run, teardown at `post-integration-test` deletes the marker, Failsafe `verify` concludes results; marker is gone after the build.

**Exercise 3 — verify exit code.** Trigger failure with `-Dit.forceFailure=true` then compare `mvn integration-test` and `mvn verify`. **Answer:** on Maven 3, Failsafe results at integration-test may not fail the command yet; at `verify` the test failure is marked FAILURE after teardown got a chance to run.

**Exercise 4 — without cleanup plugin.** If removing the `teardown-integration-environment` execution from the POM yet still running `mvn verify`, what happens to the marker? **Answer:** it may remain, because the phase is traversed yet no goal deletes the marker.

**Exercise 5 — Maven 4.** Can you state that `mvn integration-test` on Maven 4 always skips `post-integration-test`? **No.** Maven 4 runs `after:integration-test` with the main phase. Nonetheless, `verify` is still needed to validate Failsafe results.

**Exercise 6 — CI design.** With PostgreSQL running in Docker Compose, specify (a) where to start, (b) where to run ITs, (c) where to stop, (d) where to verify, (e) end-of-job mechanism to clean orphaned resources. The design passes if a failing test job still reports FAILED, resources are safely cleaned, and reports are preserved.

## 17. Checklist for Applying to a Maven Project

- [ ] Identify Maven 3/Maven 4 via actual runtime version.
- [ ] Verify setup, integration-test, teardown, and verify are bound to the right phases.
- [ ] Use Maven Failsafe with both `integration-test` and `verify` goals.
- [ ] On Maven 3, avoid using `mvn integration-test` as the final CI command.
- [ ] On Maven 4, check `before:`/`after:`, legacy phase aliases, and plugin compatibility.
- [ ] Verify tests are genuinely discovered by Failsafe and test counts are reported.
- [ ] Run an intentional failure test to prove `verify` reports FAIL properly.
- [ ] Cleanup deletes only resources scoped by job id and is idempotent.
- [ ] Fallback cleanup step exists for setup errors, timeouts, or cancellations.
- [ ] Have a way to verify resources have shut down after the build.
- [ ] Preserve required Failsafe reports/coverage for analysis without deleting early.
- [ ] Do not use `BUILD SUCCESS` at `integration-test` alone to declare ITs PASSED.

## 18. Official Documentation

1. [Apache Maven — Introduction to the Build Lifecycle](https://maven.apache.org/guides/introduction/introduction-to-the-lifecycle.html): phase ordering, risks of invoking `integration-test` on Maven 3, and Maven 4 behavior notes.
2. [Maven Failsafe Plugin — Introduction](https://maven.apache.org/surefire/maven-failsafe-plugin/index.html): purpose of Failsafe, `integration-test` and `verify`, result reporting.
3. [Maven Failsafe Plugin — Usage](https://maven.apache.org/surefire/maven-failsafe-plugin/usage.html): plugin configuration and both goals in the POM.
4. [Apache Maven — What's new in Maven 4?](https://maven.apache.org/whatsnewinmaven4.html): `before:`/`after:` phases and execution scope changes when invoking phases.
5. [Apache Maven — Starting with Maven 4](https://maven.apache.org/guides/mini/guide-migration-to-mvn4.html): migrating `pre-integration-test` and `post-integration-test` phase configs.
6. [Apache Maven — Guide to Configuring Plugins](https://maven.apache.org/guides/mini/guide-configuring-plugins.html): executions, phases, and goal bindings.
