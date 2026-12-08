# Dependencies Between Integration Tests and Required Startup Infrastructure in Gradle

## 1. Lesson Objectives

**Integration tests** typically need a real or near-real external system outside the code under test: PostgreSQL, Redis, a message broker, a mock HTTP API, object storage, a Docker Compose stack, or a CI-provisioned service. If tests run before the infrastructure is ready, the result is usually `Connection refused`, timeouts, authentication errors, or flaky “sometimes green, sometimes red” tests depending on machine speed.

In Gradle, there are **two types of dependencies to distinguish**:

1. **Task dependency**: which task must complete before another task executes? For example, `integrationTest` must wait for `startDatabase` to finish successfully.
2. **Environment-state dependency**: is the database **actually healthy, reachable, and populated with the proper schema/data**? A container-startup task returning exit code 0 does not necessarily prove the system is ready to serve requests.

To solve this properly, model the following chain:

~~~text
Compile tests + prepare infrastructure
                   |
                   v
          Infrastructure READY
                   |
                   v
             integrationTest
                   |
              PASS / FAIL
                   |
                   v
          Clean up test resources
~~~

This lesson helps you:

- Create a dedicated integration test group using **JVM Test Suite** or `sourceSets` + `Test`.
- Use `dependsOn`, `mustRunAfter`, `shouldRunAfter`, and `finalizedBy` properly; avoid confusing **ordering** with **mandatory dependencies**.
- Understand readiness, health checks, timeouts, migrations/seed data, cleanup, and partial-startup failures.
- Run a **Java 17 + Gradle Kotlin DSL + JUnit Jupiter** example testing over real HTTP using a local fixture inside the test JVM.
- Extend it into a **Docker Compose + PostgreSQL** workflow with `composeUp`, `integrationTest`, and `composeDown`, while understanding the limits of starting infrastructure from Gradle tasks.
- Compare Docker Compose orchestration against **Testcontainers**, **shared build services**, and CI-provisioned services.
- Avoid up-to-date/build cache skipping checks against changing external environments; avoid port collisions when CI runs in parallel.
- Inspect the task graph and logs, recover from startup failures, keep tests deterministic, and protect sensitive information.

Examples use the Gradle Wrapper. Linux/macOS run `./gradlew`; Windows PowerShell runs `.\gradlew.bat`. Sections requiring Docker or networking are clearly marked; do not treat the PostgreSQL example as runnable on a machine without Docker.

## 2. Distinguishing the Task Dependency Graph from the Library Dependency Graph

When you write:

~~~kotlin
dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}
~~~

Gradle resolves a **library dependency** so the compiler and test runtime see JUnit classes.

When you write:

~~~kotlin
tasks.named("integrationTest") {
    dependsOn("startDatabase")
}
~~~

Gradle builds a **task execution graph**: when `integrationTest` is requested, `startDatabase` must also be scheduled and executed beforehand as a mandatory prerequisite.

These are two different concepts:

| What you need | Gradle API | What problem does it solve? |
| --- | --- | --- |
| Tests import JUnit/JDBC driver | `testImplementation`, `integrationTestImplementation` | Compile/runtime classpath for tests. |
| Tests need infra started beforehand | `dependsOn(startInfra)` | Runs the prerequisite task first. |
| Tests must not run concurrently with another task | `mustRunAfter(otherTask)` | Ordering when both tasks are already scheduled. |
| Prefer unit tests before integration tests | `shouldRunAfter(test)` | Soft ordering, giving the scheduler flexibility. |
| Clean up infra whether tests pass or fail | `finalizedBy(stopInfra)` | Adds a finalizer into the graph. |
| Need a service with a health check | Compose `--wait`, polling/ready probe, Testcontainers wait strategy | **Actual readiness**, not just task order. |
| Prevent concurrent tasks sharing DB/port | Gradle Build Service + `maxParallelUsages` or appropriate resource lock | Controls resource contention. |

**Important:** `dependsOn` does not mean “wait for the database to be ready at the application layer”. It only means **the startup task completed from Gradle's perspective**. If `startDatabase` merely invokes `docker compose up -d`, the container may still be initializing inside even after the command returns exit code 0.

## 3. Four Task Relationships Commonly Misused

Suppose you have registered:

~~~kotlin
val startInfra by tasks.registering {
    doLast {
        println("INFRA_START_TASK_DONE")
    }
}

val stopInfra by tasks.registering {
    doLast {
        println("INFRA_STOP_TASK_DONE")
    }
}

val integrationTest by tasks.registering {
    dependsOn(startInfra)
    finalizedBy(stopInfra)
    doLast {
        println("INTEGRATION_TASK_EXECUTED")
    }
}
~~~

This is a **Kotlin DSL snippet simulating task ordering**, not actually starting a server or database. If a project already has a real `integrationTest` task created by JVM Test Suite, **do not** register another task named `integrationTest`; the snippet above demonstrates task relationships in a separate example.

Run:

~~~bash
./gradlew -q integrationTest
~~~

In a project with only the tasks above and no interference, stdout is:

~~~text
INFRA_START_TASK_DONE
INTEGRATION_TASK_EXECUTED
INFRA_STOP_TASK_DONE
~~~

### 3.1. `dependsOn`: Mandatory Prerequisite

~~~kotlin
tasks.named("integrationTest") {
    dependsOn("startInfra")
}
~~~

Gradle brings `startInfra` into the graph whenever `integrationTest` is scheduled. If the startup task fails, Gradle normally does not execute the dependent test task. **This is intentional**: tests should not run when infrastructure is not ready.

**Do not confuse** with:

~~~kotlin
tasks.named("integrationTest") {
    mustRunAfter("startInfra")
}
~~~

`mustRunAfter` **does not** cause Gradle to schedule `startInfra` automatically. Calling `./gradlew integrationTest` alone may not run `startInfra`. It only enforces an ordering rule **if both tasks are already in the graph**.

### 3.2. `shouldRunAfter`: Soft Ordering

~~~kotlin
tasks.named("integrationTest") {
    shouldRunAfter("test")
}
~~~

This helps when both unit tests and integration tests run under `check`: Gradle can prioritize unit tests first to fail fast. However, calling `./gradlew integrationTest` alone does not automatically run `test`.

`shouldRunAfter` may be disregarded in some parallel scheduling scenarios or conflicting ordering rules. Never use it to ensure a required database starts beforehand.

### 3.3. `mustRunAfter`: Hard Ordering Without Pulling Tasks In

~~~kotlin
tasks.named("integrationTest") {
    mustRunAfter("prepareSchema")
}
~~~

If both `prepareSchema` and `integrationTest` are already scheduled, Gradle orders `prepareSchema` first; **otherwise** it does not force Gradle to add `prepareSchema` to the graph. When schema preparation is an absolute prerequisite, use `dependsOn(prepareSchema)`.

### 3.4. `finalizedBy`: Cleanup

~~~kotlin
tasks.named("integrationTest") {
    finalizedBy("stopInfra")
}
~~~

Gradle adds `stopInfra` to the graph as a **finalizer** for `integrationTest`. Gradle documentation notes that finalizers run even when the finalized task **fails** or has an `UP-TO-DATE` outcome; this fits cleaning up containers after integration tests well.

However, **do not treat it as an absolute guarantee**: if the Gradle process is killed, the daemon crashes, the machine loses power, or prerequisite startup fails so `integrationTest` never actually runs, a finalizer attached to the test task may leave orphaned resources. Serious projects need **CI `finally`/`after_script` cleanup**, timeouts, and/or TTL-based resource cleanup.

### 3.5. Cheat-Sheet Table

| API | Pulls the other task into the graph? | Guarantees order? | Suitable for starting/stopping infra? |
| --- | --- | --- | --- |
| `dependsOn` | **Yes** | Prerequisite before dependent. | **Yes**, for startup/ready steps. |
| `mustRunAfter` | **No** | Yes, when both are scheduled. | Not sufficient to force starting infra. |
| `shouldRunAfter` | **No** | Soft, can yield for scheduler flexibility. | Not sufficient to force starting infra. |
| `finalizedBy` | **Yes** | Finalizer after the finalized task. | **Yes**, for post-test cleanup; still needs fallback. |

**Design rule:** if A **cannot run properly without B**, start with `A.dependsOn(B)` rather than substituting an ordering-only API.

## 4. “Finished Starting” and “READY” Are Two Different Events

A Docker startup flow usually has these stages:

~~~text
Docker command returns success
    -> container process starts
    -> database opens TCP port
    -> authentication/configuration becomes active
    -> schema migrations complete
    -> seed/test data is ready
    -> integration tests can run
~~~

Never turn `Thread.sleep(5000)` or `sleep 10` into proof of readiness: slow CI may need 30 seconds, while a fast dev laptop needs 1 second. Fixed delays make tests both slow and flaky.

A **good readiness check** needs to:

1. Test the exact endpoint, port, and protocol the consumer will use.
2. Retry if not yet ready, with a **bounded timeout**.
3. Distinguish retryable “not ready yet” errors from “wrong configuration/credentials” errors that should fail fast.
4. If the database needs a schema, probe the schema or run a SQL query after migrations rather than waiting only for the TCP port to open.
5. If multiple services exist, give each service its own readiness contract and one decision point for “entire stack ready”.
6. Log enough detail to know how long it waited and which service failed the check.
7. Fail the startup task if the deadline expires; Gradle should not proceed to run tests.

**Readiness** differs from **liveness**: a server can be alive without yet accepting business requests. Docker `healthcheck` can approximate readiness if the probe command is well-designed; an actual SQL query in tests further verifies connectivity and schema.

## 5. Separating Integration Tests with JVM Test Suite (Gradle-Supported Approach)

Gradle provides the **JVM Test Suite plugin** to model purpose-built test groups. When using the Java/Application plugin, JVM Test Suite capabilities are already applied via Java plugin integration; you usually do not need to apply `jvm-test-suite` separately.

Kotlin DSL example:

~~~kotlin
testing {
    suites {
        named<JvmTestSuite>("test") {
            useJUnitJupiter("5.11.4")
        }

        register<JvmTestSuite>("integrationTest") {
            useJUnitJupiter("5.11.4")
            dependencies {
                implementation(project())
            }

            targets {
                all {
                    testTask.configure {
                        shouldRunAfter(tasks.named("test"))
                    }
                }
            }
        }
    }
}

tasks.named("check") {
    dependsOn(testing.suites.named("integrationTest"))
}
~~~

**This is a configuration snippet** requiring a project with the Java plugin, a JUnit repository, and project sources. It is incorporated into the complete file in Section 6.

Meaning:

- `testing.suites.register<JvmTestSuite>("integrationTest")` creates a separate source set and target test task, normally reading Java sources from `src/integrationTest/java`.
- `useJUnitJupiter("5.11.4")` selects JUnit Jupiter and adds the dependencies/framework configuration needed for the suite; unlike `Test.useJUnitPlatform()`, which only configures engine execution.
- `implementation(project())` is **crucial**: the new suite needs a dependency on the project's own production code, as it does not inherit everything automatically like the built-in `test` suite.
- `shouldRunAfter(tasks.named("test"))` sets ordering only when unit tests are also scheduled.
- `check.dependsOn(...)` is what makes `./gradlew check` pull the integration test suite into the graph. Gradle does not automatically add custom suites to `check`.
- The `integrationTest` task is created automatically by JVM Test Suite; **do not** create a second task with the same name via `tasks.register<Test>("integrationTest")`.

The JVM Test Suite DSL is still noted in Gradle docs as an API that may evolve across releases. For projects needing older Gradle support, use manual `sourceSets` and `Test` tasks (Section 10). Never mix both approaches to register the **same task/source set name**.

## 6. Runnable Java 17 Lab: HTTP Integration Test Without Docker

This section creates a test that **actually sends an HTTP request** to an HTTP server running inside the same test process. The server is started inside the test method and stopped in `finally`. This is the **test-managed fixture** model, useful for learning lifecycle, readiness, and cleanup before moving to out-of-process databases/containers.

**Explicit boundary:** this lab **does not start PostgreSQL or Docker from a Gradle task**. The test creates a simple JDK HTTP fixture itself; Section 8 demonstrates task-level orchestration via `dependsOn(composeUp)` for infrastructure outside the test JVM.

### 6.1. Structure

~~~text
integration-test-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── gradlew
├── gradlew.bat
├── gradle/wrapper/...
├── src/main/java/example/App.java
└── src/integrationTest/java/example/HealthIntegrationTest.java
~~~

Requirements: **working Gradle Wrapper**, suitable JDK 17 or toolchain provisioning, and internet/Maven repository access to resolve JUnit Jupiter on the first run. No Docker is needed for this lab.

### 6.2. `settings.gradle.kts`

~~~kotlin
rootProject.name = "integration-test-lab"
~~~

### 6.3. Complete `build.gradle.kts`

~~~kotlin
plugins {
    application
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(17))
    }
}

application {
    mainClass.set("example.App")
}

testing {
    suites {
        named<JvmTestSuite>("test") {
            useJUnitJupiter("5.11.4")
        }

        register<JvmTestSuite>("integrationTest") {
            useJUnitJupiter("5.11.4")

            dependencies {
                // Allow integrationTest sources to see project main sources.
                implementation(project())
            }

            targets {
                all {
                    testTask.configure {
                        shouldRunAfter(tasks.named("test"))

                        // Lab-only: view stdout printed by tests.
                        testLogging {
                            showStandardStreams = true
                            events("passed", "failed")
                        }
                    }
                }
            }
        }
    }
}

tasks.named("check") {
    dependsOn(testing.suites.named("integrationTest"))
}
~~~

**Read the relationships carefully:** `check` depends on the `integrationTest` suite; the suite sees production code via `implementation(project())`; `integrationTest` only has a soft ordering after `test`, and **does not run `test` automatically** if you invoke `integrationTest` alone.

### 6.4. `src/main/java/example/App.java`

~~~java
package example;

public final class App {
    private App() {
    }

    public static String status() {
        return "OK";
    }

    public static void main(String[] args) {
        System.out.println("APP_STATUS=" + status());
    }
}
~~~

Command:

~~~bash
./gradlew -q run
~~~

Exact stdout from `App.main`:

~~~text
APP_STATUS=OK
~~~

### 6.5. `src/integrationTest/java/example/HealthIntegrationTest.java`

~~~java
package example;

import com.sun.net.httpserver.HttpServer;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class HealthIntegrationTest {
    @Test
    void callsRealHttpEndpoint() throws Exception {
        // Port 0: OS picks an available port to avoid collisions.
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 0), 0
        );

        server.createContext("/health", exchange -> {
            byte[] responseBytes =
                ("READY:" + App.status()).getBytes(StandardCharsets.UTF_8);

            exchange.getResponseHeaders().set(
                "Content-Type", "text/plain; charset=utf-8"
            );
            exchange.sendResponseHeaders(200, responseBytes.length);
            try (OutputStream output = exchange.getResponseBody()) {
                output.write(responseBytes);
            }
        });

        server.start();
        try {
            int port = server.getAddress().getPort();
            URI uri = URI.create("http://127.0.0.1:" + port + "/health");

            HttpRequest request = HttpRequest.newBuilder(uri)
                .GET()
                .build();

            HttpResponse<String> response =
                HttpClient.newHttpClient().send(
                    request,
                    HttpResponse.BodyHandlers.ofString(
                        StandardCharsets.UTF_8
                    )
                );

            assertEquals(200, response.statusCode());
            assertEquals("READY:OK", response.body());

            System.out.println(
                "HTTP_STATUS=" + response.statusCode()
            );
            System.out.println(
                "HTTP_BODY=" + response.body()
            );
        } finally {
            server.stop(0);
        }
    }
}
~~~

**Why is this example worth studying?**

- `HttpServer` is an HTTP server supplied by the JDK, not a plain Java method mock. The test truly opens a socket, sends an HTTP request, and reads the HTTP response.
- `new InetSocketAddress("127.0.0.1", 0)` lets the OS assign a free port, avoiding hardcoded `8080` collisions.
- `server.start()` runs before the HTTP request in the same test method; if setup fails, the test fails.
- `try/finally` stops the server even if assertions or HTTP calls fail. If the entire JVM is killed, OS cleanup may still be needed, though the server process shares the test JVM so no orphaned external container stays running.
- The test calls `App.status()` from production code, proving `implementation(project())` works.
- `assertEquals` checks both HTTP status and body, not just whether the port is open.
- JDK module `jdk.httpserver` provides `HttpServer` on JDK 17; if a custom toolchain or module environment does not resolve this module, check the real JDK and module path.

### 6.6. Verification Commands and Output

~~~bash
./gradlew --version
./gradlew test
./gradlew integrationTest --info
./gradlew check
~~~

Lines **printed by the test method when it passes**:

~~~text
HTTP_STATUS=200
HTTP_BODY=READY:OK
~~~

Because the build script sets `showStandardStreams = true` for the integration test target, both lines appear in Gradle's test logging formatted according to your Gradle version. Do not treat the entire `--info` output as fixed stdout. With `./gradlew -q integrationTest`, logging behavior also depends on logging configuration; successful assertions—not merely seeing those two terminal lines—are the passing criterion.

Default HTML reports are normally under `build/reports/tests/integrationTest/`; XML test results are normally under `build/test-results/integrationTest/`. Check the actual files if your Gradle version or plugins alter the layout.

### 6.7. Not Needing Docker Does Not Mean Every Integration Test Is Simple

An in-test HTTP fixture is right when verifying client/server protocol or serialization without needing a real database. If the product relies on PostgreSQL SQL dialect, transactions, migrations, or broker semantics, a JDK fixture **cannot replace** testing against real infrastructure. Section 8 moves to PostgreSQL to model task-level startup and readiness.

## 7. `dependsOn` for Mandatory Prerequisites: Task Demo Without Docker

Another problem is needing **input data or config** prepared before integration tests run. If the preparation step produces an output file, Gradle can model it as a task with a declared output and wire dependencies via providers.

Example **Kotlin DSL snippet**, placed in the Section 6 lab project:

~~~kotlin
val prepareIntegrationData by tasks.registering {
    val generatedFile =
        layout.buildDirectory.file("integration-fixture/ready.txt")

    outputs.file(generatedFile)

    doLast {
        val file = generatedFile.get().asFile
        file.parentFile.mkdirs()
        file.writeText("fixture-ready", Charsets.UTF_8)
    }
}

tasks.named("integrationTest") {
    dependsOn(prepareIntegrationData)
}
~~~

This **illustrates a prerequisite task creating a file**; it does **not** start an HTTP server or DB, and the test in Section 6 does not read this file, because the goal is observing the task graph. Running `./gradlew integrationTest` schedules `prepareIntegrationData` before the test.

Important points:

- If a test actually **reads** the file, pass the file path properly and declare it as an input so Gradle knows that file affects test results.
- For output files, Gradle can use up-to-date checks; valid existing files do not require regeneration every time.
- For **out-of-process services**, “the task finished” is not enough: service state is not necessarily captured by a static output file, so readiness and lifecycle management are needed.

### Do Not Use `mustRunAfter` as a Substitute for a Prerequisite

The following pattern is **wrong** if the test strictly requires the fixture:

~~~kotlin
tasks.named("integrationTest") {
    mustRunAfter(prepareIntegrationData)
}
~~~

Invoking `integrationTest` directly may not schedule `prepareIntegrationData`. When a fixture is mandatory, use `dependsOn`. `mustRunAfter` is useful when two tasks are already scheduled and must execute sequentially without an actual data dependency.

## 8. Practical Extension: PostgreSQL via Docker Compose

This is an **alternative** to the HTTP fixture in Section 6 when integration tests need PostgreSQL. It requires Docker Engine and **Docker Compose V2** (`docker compose`), network access to pull the image if not cached locally, and permission to bind a local port.

This section details every file and configuration needed. **Do not apply the Docker Compose workflow over the HTTP test and assume the database was tested**; you must also add the JDBC test in Section 8.5.

### 8.1. Additional Structure

~~~text
integration-test-lab/
├── infra/
│   └── compose.yaml
├── src/integrationTest/java/example/
│   ├── HealthIntegrationTest.java
│   └── DatabaseIntegrationTest.java
└── build.gradle.kts
~~~

The example uses a fixed port **15432** for convenience on a single machine. **Do not use this exact port configuration for multiple parallel CI jobs on the same host**; Section 12 explains isolation.

### 8.2. `infra/compose.yaml`

~~~yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: demo
      POSTGRES_USER: demo
      POSTGRES_PASSWORD: demo_local_only
    ports:
      - "127.0.0.1:15432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U demo -d demo"]
      interval: 2s
      timeout: 3s
      retries: 20
~~~

**Note:** `demo_local_only` is an illustrative credential for a loopback demo DB containing no real data—**never** use it in production. When CI credential policies apply, fetch credentials from secrets/CI variables and never commit real passwords to Compose files or Gradle logs.

`healthcheck` runs `pg_isready` inside the container to check whether PostgreSQL is accepting connections. This does not guarantee schema migrations have run. If tests require tables/schemas, run migrations in a step **after DB health** and before test queries, or have tests manage a valid schema.

### 8.3. Registering Start/Stop Tasks and Wiring with `integrationTest`

**Append this snippet to the end of `build.gradle.kts` from Section 6** (do not re-register the `integrationTest` suite):

~~~kotlin
val composeProjectName =
    providers.gradleProperty("itComposeProject")
        .orElse("gradle-it-local")

val composeUp by tasks.registering(Exec::class) {
    group = "verification"
    description = "Starts disposable PostgreSQL for integration tests"

    workingDir = layout.projectDirectory.dir("infra").asFile
    commandLine(
        "docker", "compose",
        "-p", composeProjectName.get(),
        "-f", "compose.yaml",
        "up", "-d", "--wait", "--wait-timeout", "90"
    )
}

val composeDown by tasks.registering(Exec::class) {
    group = "verification"
    description = "Stops PostgreSQL after integration tests"

    workingDir = layout.projectDirectory.dir("infra").asFile
    commandLine(
        "docker", "compose",
        "-p", composeProjectName.get(),
        "-f", "compose.yaml",
        "down", "-v", "--remove-orphans"
    )
}

tasks.named<Test>("integrationTest") {
    dependsOn(composeUp)
    finalizedBy(composeDown)

    // External server/database is not fingerprinted completely like files.
    // Avoid treating old results as valid for each fresh DB run.
    outputs.upToDateWhen { false }

    // Only for the demo DB on loopback.
    systemProperty(
        "it.jdbcUrl",
        "jdbc:postgresql://127.0.0.1:15432/demo"
    )
    systemProperty("it.dbUser", "demo")
    systemProperty("it.dbPassword", "demo_local_only")
}
~~~

**Flow explanation:**

1. `integrationTest.dependsOn(composeUp)` tells Gradle to run Compose startup beforehand.
2. `docker compose up -d --wait --wait-timeout 90` returns once services reach **running/healthy** status per Compose; `--wait` requires a Compose V2 version supporting that option. Services with a healthcheck are evaluated by their health status.
3. `integrationTest.finalizedBy(composeDown)` puts cleanup into the graph even if the test task fails. This is vital so PostgreSQL is not left running after an assertion failure.
4. `outputs.upToDateWhen { false }` forces integration tests to run whenever requested, since external server state and DB data are not fully fingerprinted by Gradle. This **trades build time to avoid cache/up-to-date false positives**.
5. `systemProperty` passes JDBC URL/user/password into the **test JVM**. Tests read them via `System.getProperty(...)`.
6. `composeProjectName` accepts `-PitComposeProject=...` to reduce Compose project resource collisions, though **port 15432 remains fixed**: parallel CI jobs need host/port isolation.
7. `down -v` deletes **volume data for this Compose project**; use only for completely disposable DBs and **never** point it at a real database.

**Limitations of finalizers:** if `composeUp` fails partway **before `integrationTest` actually runs**, or the Gradle/agent process is killed, `finalizedBy(composeDown)` attached to the test task **does not guarantee** cleanup in every scenario. Add a CI `finally`/`after_script` calling `docker compose down` with the **same project name**, or use TTL/manual cleanup. Do not mechanically attach `composeUp.finalizedBy(composeDown)` without understanding the Gradle task graph, as it can cause unexpected teardown order.

### 8.4. Adding the JDBC Driver to the Right Integration-Test Suite

Inside the **existing `register<JvmTestSuite>("integrationTest")` block** in `build.gradle.kts`, **add to its `dependencies` block** rather than replacing the entire block:

~~~kotlin
dependencies {
    implementation(project())
    implementation("org.postgresql:postgresql:42.7.4")
}
~~~

This is the **contents of the `dependencies` block inside the `integrationTest` suite**, not the top-level `dependencies` of the main application. The driver is only needed for integration tests and should not become a production dependency if the app itself does not use the PostgreSQL driver.

Version `42.7.4` is only an example baseline. In production, review JDBC driver compatibility/security updates alongside Gradle and JDK.

### 8.5. `src/integrationTest/java/example/DatabaseIntegrationTest.java`

~~~java
package example;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.Statement;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class DatabaseIntegrationTest {
    @Test
    void canExecuteSqlAgainstReadyDatabase() throws Exception {
        String url = System.getProperty("it.jdbcUrl");
        String user = System.getProperty("it.dbUser");
        String password = System.getProperty("it.dbPassword");

        try (
            Connection connection =
                DriverManager.getConnection(url, user, password);
            Statement statement = connection.createStatement();
            ResultSet rows = statement.executeQuery("SELECT 1")
        ) {
            assertTrue(rows.next());
            assertEquals(1, rows.getInt(1));
            System.out.println("DB_QUERY_RESULT=1");
        }
    }
}
~~~

The test actually opens a JDBC connection and executes SQL against PostgreSQL. If Compose reports healthy yet the database is unreachable from the test process due to bad network or port mapping, it **fails** — useful evidence rather than a false pass.

With a working Compose setup and Docker engine, the output printed by the test is:

~~~text
DB_QUERY_RESULT=1
~~~

This is test stdout, which Gradle wraps per test logging settings. Do not expect full `docker compose` logs or Gradle task output to look identical in every environment.

### 8.6. Running and Cleaning Up Resources

~~~bash
./gradlew integrationTest --info
./gradlew check

# When manual cleanup is needed after cancellation or startup failure:
./gradlew composeDown
~~~

If the container is stopped while the Java test process is waiting, the test fails. When testing a build with multiple modules that all need a DB, never let each module independently run `composeUp`/`composeDown` with the same Compose project/port without a lifecycle plan: one test could tear down the DB while another test is still using it.

**Test data:** the Compose example has no migrations yet. `SELECT 1` requires no tables, so it runs right after the DB is ready. If replaced with repository/DAO tests querying tables, add migrations/seed data beforehand; never conclude a healthcheck guarantees schema readiness.

## 9. Health Checks, Timeouts, and Migrations Must Be Modeled Separately

For PostgreSQL in the example:

~~~text
composeUp
  -> PostgreSQL process running
  -> pg_isready reports ready
  -> (optional) migrateDb
  -> (optional) seedTestData
  -> integrationTest
  -> composeDown
~~~

If migrations are run by a Gradle task after the DB is healthy, you can declare:

~~~kotlin
val migrateDb by tasks.registering {
    dependsOn(composeUp)
    doLast {
        // Integrate a real migration tool; never use sleep as fake readiness.
    }
}

tasks.named("integrationTest") {
    dependsOn(migrateDb)
}
~~~

**This is a dependency-modeling skeleton**, not a runnable migration implementation: `migrateDb` performs no migration because no Flyway/Liquibase/tool/schema exists in the example. Real projects must replace the body with a real migration tool having clear exit codes, timeouts, and safe database credentials; only when the real migration task succeeds should tests run.

Do not let migrations auto-apply during the unit `test` task if unit tests do not need a DB. Never use an unrelated `ready.txt` marker file as proof that an environment is healthy.

### Readiness Timeouts

Even though Compose has `--wait --wait-timeout 90`, each test or network call should also have its own timeout. Never let an integration test hang indefinitely on an HTTP client, JDBC connect, or broker receive.

- **Startup timeout**: deadline for infrastructure to reach ready state.
- **Connection timeout**: deadline for a client to open a connection.
- **Request/query timeout**: deadline for a business interaction.
- **Test timeout**: deadline for an entire test or test class.
- **CI job timeout**: last-resort fallback, not a substitute for readiness logic.

On timeout, fail fast with clear diagnostics: service, endpoint, hostname, retry count, and logs. Bounded retries for **setup/readiness** can be reasonable; blindly retrying **random business assertions** usually masks flaky tests.

## 10. Traditional Approach: Manual `sourceSets` and `Test` Task

Before the JVM Test Suite DSL, Gradle commonly created an `integrationTest` source set manually. This remains useful when projects use plugins or older Gradle releases that do not support the suite API well. **Choose one of the two**; never register a suite and a task with the same name via both mechanisms.

Standalone example `build.gradle.kts` for **test configuration**, assuming Java project sources and JUnit dependencies:

~~~kotlin
plugins {
    java
}

repositories {
    mavenCentral()
}

val integrationTest by sourceSets.creating {
    java.srcDir("src/integrationTest/java")
    resources.srcDir("src/integrationTest/resources")

    // Allow integration tests to see production code.
    compileClasspath += sourceSets.main.get().output
    runtimeClasspath += sourceSets.main.get().output
}

configurations[
    integrationTest.implementationConfigurationName
].extendsFrom(configurations.testImplementation.get())

configurations[
    integrationTest.runtimeOnlyConfigurationName
].extendsFrom(configurations.testRuntimeOnly.get())

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

val integrationTestTask by tasks.registering(Test::class) {
    description = "Runs integration tests"
    group = "verification"
    testClassesDirs = integrationTest.output.classesDirs
    classpath = integrationTest.runtimeClasspath
    useJUnitPlatform()
    shouldRunAfter(tasks.named("test"))
}

tasks.named("check") {
    dependsOn(integrationTestTask)
}
~~~

In this approach, Gradle creates `integrationTestImplementation` and `integrationTestRuntimeOnly` from the source set. Those configurations inherit JUnit dependencies from built-in `test`, and the classpaths receive production outputs. `integrationTestTask` is a new `Test` task distinct from the default `test` task.

**Compilation note:** if production code relies on dependencies from `implementation` (not `api`), inspect `integrationTest.compileClasspath`/`runtimeClasspath` after declaring them rather than assuming production outputs contain every library. For Java library projects, add the appropriate project dependency or `extendsFrom`. With the JVM Test Suite DSL, `implementation(project())` models this more cleanly.

### Attaching Infra Startup in the Traditional Approach

~~~kotlin
integrationTestTask.configure {
    dependsOn("composeUp")
    finalizedBy("composeDown")
}
~~~

This snippet applies **only when two real Compose tasks are already registered** as in Section 8. If `composeUp`/`composeDown` do not exist, Gradle reports an unknown task error. `shouldRunAfter(test)` still only orders test types and does not replace `dependsOn(composeUp)`.

## 11. Testcontainers: Tests Own Infrastructure Instead of Gradle Managing Compose

Another approach is letting **Testcontainers** start containers inside the test lifecycle. This suits databases, brokers, or caches needing a disposable environment isolated per test class or suite.

JUnit Jupiter concept:

~~~java
@Testcontainers
class DatabaseIT {
    @Container
    static PostgreSQLContainer<?> database =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("demo")
            .withUsername("demo")
            .withPassword("demo_local_only");

    @Test
    void queriesDatabase() throws Exception {
        try (Connection connection = DriverManager.getConnection(
            database.getJdbcUrl(),
            database.getUsername(),
            database.getPassword()
        )) {
            // Perform SQL and assertions.
        }
    }
}
~~~

This is an **illustrative Java snippet**; compiling it requires Testcontainers/JUnit/JDBC imports and matching dependencies in the integration-test scope. Specifically, Testcontainers 2.x may have different module artifact IDs from 1.x, so **use the exact module coordinates and versions from the official documentation for your version**. Do not paste this fragment as a standalone file expecting it to run without dependencies.

In Testcontainers' JUnit extension:
- `@Testcontainers` integrates with the JUnit lifecycle.
- `@Container` on a **static field** shares the container across methods in one test class; an instance field uses a per-test-method lifecycle.
- Testcontainers locates the Docker daemon, starts the container, waits for readiness via the image's wait strategy, and cleans up the container in the appropriate lifecycle phase.
- Tests should read `getJdbcUrl()`/`getHost()`/`getMappedPort()`, avoiding hardcoded `localhost:5432` because ports are usually assigned dynamically.
- The JUnit 5 Testcontainers extension **does not support all concurrent execution modes** of the same test class by default; check version-specific constraints before enabling parallel tests.

### Does Testcontainers Need `dependsOn(composeUp)`?

**No**, if Testcontainers itself creates and manages the container inside the tests. Gradle schedules `integrationTest`, while Testcontainers starts and cleans up the service at test runtime. You may still have a **preflight task** checking Docker daemon/credentials to fail fast, but never start the same database via Compose while Testcontainers spins up a second unused database, which only slows builds and causes confusion.

### When to Choose Compose vs. Testcontainers?

| Scenario | Compose started by Gradle/CI | Testcontainers managed by tests |
| --- | --- | --- |
| Need a fixed multi-service stack for E2E | Fits well if the team maintains a clear Compose file and healthchecks. | Possible, though orchestration inside test code is more complex. |
| Need disposable DB/broker per test class | Complex if sharing ports/databases. | Usually better, with built-in lifecycle and mapped ports. |
| Need CI to manage resources itself | Easy to integrate job setup/teardown. | CI needs a Docker daemon; tests manage containers themselves. |
| Need to run tests without Docker | Cannot run. | Cannot run if the image requires Docker. |
| Keep test classes unaware of Docker APIs | Good fit; tests just read host/port/credentials. | Tests must use container APIs or a test infrastructure extension. |
| Avoid fixed ports in tests | Requires dynamic port discovery setup. | Built-in mapped ports and getter APIs. |
| Guard against leaked startup/cleanup | Needs finalizer + CI fallback. | Lifecycle helps, though daemon failure/kill still needs handling. |

**There is no absolute winner**. What matters is having **one clear owner** for each service's lifecycle: a Gradle task, the test framework, or the CI orchestrator. Two owners managing one container or port invite races and surprise teardowns.

## 12. Parallelism: One Shared Infrastructure for Multiple Tests Can Cause Races

Suppose two modules `:api` and `:worker` both use PostgreSQL on port 15432. Both register `composeDown` for the same Compose project; when `:api:integrationTest` finishes, it can stop the DB while `:worker:integrationTest` is still running.

Risks:

1. **Port collision**: two Compose projects both publish `127.0.0.1:15432`; the second fails to bind.
2. **Shared data contamination**: tests share schemas/tables and test A deletes test B's data.
3. **Premature teardown**: one task's finalizer stops another task's infrastructure.
4. **Race migrations**: two jobs alter the schema simultaneously.
5. **Parallel Gradle tasks**: `--parallel` runs tasks from multiple projects concurrently and does not treat an external DB as an exclusive resource unless declared.

### Available Strategies

- Give each job its **own database/container**, Compose project name, and **host port** or dynamic port mapping.
- Separate schemas/databases per worker, seed isolated data, and roll back transactions where appropriate.
- Use Testcontainers so containers and ports are managed per test; read mapped endpoints from the API.
- For a shared service, designate **one owner** for startup/teardown at the build or CI level, cleaning up **only after all consumers finish**.
- If multiple Gradle tasks consume an exclusive resource, use a **Shared Build Service** with `maxParallelUsages.set(1)` and have each task declare `usesService(...)` or `@ServiceReference` so Gradle limits concurrent access.
- Do not use `mustRunAfter` to simulate resource locks across dozens of tasks; manual ordering is hard to maintain and breaks concurrency safety when the graph evolves.

### Shared Build Service in Gradle

Shared Build Services can keep resources alive longer than one task and close when no longer used. A service implements `BuildService<BuildServiceParameters.None>` and `AutoCloseable`; Gradle manages its lifecycle and calls `close()` when the service is discarded.

Registration pattern:

~~~kotlin
val sharedDbResource =
    gradle.sharedServices.registerIfAbsent(
        "integration-db-resource",
        MyDbBuildService::class.java
    ) {
        maxParallelUsages.set(1)
    }

tasks.named<Test>("integrationTest") {
    usesService(sharedDbResource)
}
~~~

**This is an illustrative API snippet**, not runnable unless `MyDbBuildService` is defined in build logic. Production use requires implementing the service, thread safety, resource parameters, and passing endpoints to the test JVM without violating the Configuration Cache.

`maxParallelUsages` only restricts **tasks that declared using that service to Gradle**. If an external process or another task omits `usesService`, Gradle cannot lock it. Across **independent Gradle builds** in CI, a shared build service in one build does not lock another build; isolate or lock at the CI or infra level.

## 13. Up-to-Date Checks, Build Cache, and Tests Relying on External State

A subtle bug: `integrationTest` may be marked `UP-TO-DATE` or `FROM-CACHE` if Gradle deems its inputs/outputs unchanged, even though the external database **was reset or modified**.

Gradle can track:
- Source files, compiled test classes, and classpaths.
- Test task properties/environment **explicitly declared as inputs**.
- Output files and test result files.

Gradle **does not automatically fingerprint**:
- Current PostgreSQL rows on a live server.
- External message broker or cache state.
- Whether a Docker container was just recreated or is healthy.
- Whether an external service API changed its response over time.

Therefore, if tests genuinely depend on external state not modeled in task inputs, you can configure:

~~~kotlin
tasks.named<Test>("integrationTest") {
    outputs.upToDateWhen { false }
}
~~~

This ensures integration tests **execute whenever requested**, though it adds runtime cost and does not guarantee the environment is ready; `dependsOn` and readiness checks are still required. If you can produce immutable snapshots/fixtures and declare all inputs completely, more accurate cacheability can be engineered, but never assume a live environment is a trivially cacheable input.

### Also Watch Startup Tasks

An `Exec` task running Compose startup without meaningful outputs normally runs whenever the graph requires it; do not create a marker file `build/db-started.txt` and treat it as persistent service state. The marker file can remain even if the container died in a prior build, causing false positives if the startup task becomes `UP-TO-DATE`.

**A rule:** an output file represents verifiable data; a live socket or database is a dynamic resource. Your task model and health probes must reflect that resource's real nature.

## 14. Do Not Turn Tests into a `doLast` Task Running Java Manually

Anti-pattern:

~~~kotlin
tasks.register("integrationTest") {
    dependsOn("startDb")
    doLast {
        exec {
            commandLine("java", "-jar", "it-tests.jar")
        }
    }
}
~~~

This is an **anti-example**:

- Misses out on Gradle's `Test` task, test classpath, JUnit Platform, XML/HTML reports, filtering, and Gradle JVM toolchains.
- `java` from `PATH` may differ from the JVM required by the Java plugin.
- Calling `exec` directly inside a task action can break Configuration Cache compatibility if it captures the `Project` API.
- Exit codes, stdout, test retries, and test reports are handled crudely.
- If `startDb` does not wait for readiness, tests remain flaky.

Use the **`Test` task** created by JVM Test Suite, or `tasks.register<Test>("integrationTest")` in the traditional `SourceSet` approach; configure `javaLauncher` on the test task if needed. For infrastructure, use dedicated tasks or providers for orchestration.

## 15. Debugging the Task Graph and Lifecycle When Tests Fail

Useful commands:

~~~bash
# Inspect tasks that would be scheduled without running them.
./gradlew integrationTest --dry-run

# Read why Gradle runs/skips tasks, startup logs, and test failures.
./gradlew integrationTest --info --stacktrace

# Force tests to re-run when observing lifecycle behavior.
./gradlew integrationTest --rerun-tasks --info

# Run unit + integration tests via the check lifecycle.
./gradlew check --info

# List registered tasks.
./gradlew tasks --all
~~~

`--dry-run` only shows the **planned task graph and order**; it **does not** launch Docker, check health, or prove tests pass. `--rerun-tasks` forces many tasks to re-run, which may restart Compose or add substantial time; use it for diagnostics, not unconditionally in CI.

When `integrationTest` fails, ask:

1. Is `composeUp` in the task graph? If not, was `dependsOn` really declared?
2. Did `composeUp` succeed? Did Compose run `up -d` or `--wait`? Is there a healthcheck?
3. Are the test's port and hostname right for the network namespace? `127.0.0.1` from the host differs from `localhost` inside a container.
4. Have migrations/schemas run? `pg_isready` does not prove tables exist.
5. Did credentials reach the right process? Were they overridden by env/properties?
6. Is `integrationTest` `UP-TO-DATE` and therefore not executing?
7. Is `composeDown` in the graph and running after test failure?
8. Is another concurrent job or module sharing the same Compose project name or port?
9. What assertion or stack trace appears in the test XML/HTML reports?
10. If the Docker daemon or Gradle process is killed, does the CI cleanup fallback run?

### Common Failure Table

| Symptom | Typical Cause | Resolution |
| --- | --- | --- |
| `Connection refused` immediately at test start | Tests start before server is listening, or wrong endpoint. | Use readiness health probe + proper `dependsOn`, check host/port. |
| Compose reports started yet tests time out | Container process started but app/database is not healthy. | `docker compose up --wait`, meaningful healthcheck, explicit deadline. |
| `UnknownTaskException: startDb` | `dependsOn("startDb")` points to an unregistered task or wrong project path. | Register `TaskProvider` or use `dependsOn(":infra:startDb")` across projects. |
| `mustRunAfter` set yet start task does not run | Ordering-only does not schedule tasks. | Switch to `dependsOn(startInfra)` for real prerequisites. |
| Tests pass alone yet fail inside `check` | Parallelism, test/infra ordering, contamination. | Inspect `shouldRunAfter`, task graph, DB isolation. |
| `No tests found` or `NO-SOURCE` | Wrong `src/integrationTest/java`, suite/test discovery/configuration. | Check JVM Test Suite, JUnit, task report, source paths. |
| Tests fail to import app classes | Custom suite lacks `implementation(project())`. | Add project dependency to suite or `SourceSet` classpaths. |
| `integrationTest` missing from `check` | Missing `check.dependsOn(...)`. | Register lifecycle relationship explicitly. |
| `finalizedBy` does not clean up after CI kill | Finalizers are not guaranteed when the Gradle process is killed. | Add CI `finally`/TTL/fallback cleanup script. |
| Container stopped while another module is testing | Multiple tasks manage one DB without a single owner. | Single owner + lifecycle, service lock, or dedicated DBs. |
| Error binding port 15432 | Another process/container uses the port. | Change port, use dynamic port mapping, CI isolation. |
| `SELECT 1` passes yet DAO test fails on relation | Database is ready but schema is unmigrated. | Add migration task or test fixture setup before DAO tests. |
| `UP-TO-DATE` despite DB changes | External state not declared in task inputs. | Review cache model; consider `outputs.upToDateWhen { false }`. |
| Testcontainers cannot find Docker | Missing Docker daemon/socket permissions. | Verify Docker access; do not try to run where unsupported. |
| `BUILD SUCCESSFUL` with no real tests | `integrationTest` registered empty/`NO-SOURCE` or not scheduled. | Inspect task outcomes, XML/HTML reports, add assertions. |
| Java 17 class files yet `Test` task uses wrong JVM | Toolchain test launcher overridden. | Check `Test.javaLauncher`/`javaToolchains`, runtime probe. |
| Test logs expose DB secrets | Password printed from env or Gradle debug. | Redact logs, use CI secret stores, never hardcode real credentials. |

## 16. CI/CD Strategy: Owned Setup, Test, and Teardown

A pipeline can place startup and cleanup at the **CI level** instead of inside Gradle tasks:

~~~text
CI setup:
  - provision PostgreSQL service/container
  - wait for health + migrations
CI test:
  - ./gradlew integrationTest
CI finally:
  - clean up DB/container/job resources
  - archive test reports/logs
~~~

In that setup, Gradle's integration test task **does not necessarily** need `dependsOn(composeUp)` because CI guarantees a ready service. What matters is documenting this contract clearly with health checks and fail-fast behavior; otherwise, developers running `./gradlew integrationTest` locally will fail due to missing infrastructure.

Each operational model has trade-offs:

- **Gradle-managed infra:** convenient one-command local workflow, task graph expresses dependencies; requires care with cleanup, caching, and parallelism.
- **CI-managed infra:** easy to use CI platform service containers with reliable job-lifecycle cleanup; local developers need separate setup or wrapper scripts.
- **Testcontainers-managed infra:** lifecycle tightly coupled to tests with good isolation and dynamic ports; requires Docker and Testcontainers APIs in test code.

Never “start twice”: if CI already provisions a real PostgreSQL instance, do not let Gradle's `composeUp` simultaneously launch another DB on the same port. CI documentation must state a single owner for every resource.

### Secrets, Test Data, and Isolation

- Never run destructive integration tests against a production database.
- Never hardcode production credentials in Gradle, Compose, or test code; use secure secret injection.
- Properties such as `it.jdbcUrl`, `it.dbUser`, and `it.dbPassword` must be passed into the **forked test JVM**. `System.getProperty` differs from `System.getenv`; pick one clear contract.
- Test cleanup should remove data created by the test or reset the DB afterward to avoid test-order dependence.
- When running in parallel, give each test job its own DB/schema/namespace or use a resource lock.
- Review timeouts, network ACLs, image provenance, patch versions, and Docker/CI resource quotas.

## 17. Anti-Patterns and Fixes

### Anti-pattern A: “Used `mustRunAfter`, so the database definitely started”

~~~kotlin
tasks.named("integrationTest") {
    mustRunAfter("startDatabase")
}
~~~

**Wrong if `startDatabase` is mandatory**. `mustRunAfter` does not schedule the start task. Fix:

~~~kotlin
tasks.named("integrationTest") {
    dependsOn("startDatabase")
}
~~~

### Anti-pattern B: “`docker compose up -d` succeeded, so the DB is ready”

Container started does not mean the DB accepts connections or migrations are complete. Fix: use `--wait` combined with a healthcheck, and probe schema or app readiness if required by the contract.

### Anti-pattern C: “Waiting 10 seconds is enough”

~~~kotlin
tasks.register("waitForDb") {
    doLast {
        Thread.sleep(10_000)
    }
}
~~~

This is an **anti-example**; do not use it. Use bounded polling/health checks or Testcontainers wait strategies. Fixed sleeps slow down fast machines and still fail on slow ones.

### Anti-pattern D: “Finalizers clean up even if the machine is killed”

`finalizedBy` usually runs when the finalized task fails, yet a process crash or kill can cut it off. Add CI `finally` cleanup and TTLs.

### Anti-pattern E: “Every `integrationTest` starts and stops one shared DB”

If multiple projects share a DB, the first finishing test stops the DB underneath the second test. Fix: assign one owner or isolate per project/CI job; to limit concurrent Gradle tasks, use a shared service with `maxParallelUsages`.

### Anti-pattern F: “Test stayed green because Gradle didn't run it”

A task marked `UP-TO-DATE` or `NO-SOURCE` does not prove current behavior. Inspect reports/test counts, use `--rerun-tasks` when needed, and model external state.

### Anti-pattern G: “Using `dependsOn(test)` instead of `shouldRunAfter(test)` for every integration suite”

If you **must always run unit tests before integration tests**, `dependsOn(test)` makes sense. However, in many projects you want to run `integrationTest` alone without forcing unit tests, while `check` runs both. In that case, use `shouldRunAfter(test)` and `check.dependsOn(integrationTest)` to preserve independent execution.

## 18. Infrastructure Integration Completion Checklist

- [ ] Integration tests are separated from unit tests with dedicated source sets/suites and test reports.
- [ ] All test dependencies live in the proper configuration/suite.
- [ ] Tests see production outputs via `implementation(project())` or proper classpath modeling.
- [ ] Infrastructure has a single owner for startup and teardown.
- [ ] If managed by Gradle, `integrationTest.dependsOn(startInfra)` is explicitly declared.
- [ ] `startInfra` reports success only after **readiness** conditions are satisfied.
- [ ] Health checks, bounded timeouts, and migrations/seed data are present where needed.
- [ ] `integrationTest.finalizedBy(stopInfra)` or equivalent lifecycle cleanup is configured.
- [ ] Fallback cleanup exists if startup fails partway or CI/Gradle is killed.
- [ ] `mustRunAfter`/`shouldRunAfter` is never used instead of `dependsOn` for prerequisites.
- [ ] Fixed sleeps are never used as readiness checks.
- [ ] Ports, namespaces, DBs/schemas, and Compose projects are isolated during parallel runs.
- [ ] External state is handled appropriately in Gradle's up-to-date/build-cache model.
- [ ] Test tasks are neither `NO-SOURCE` nor silently skipped.
- [ ] Tests actually exercise the service and contain meaningful assertions.
- [ ] `check` includes the integration suite in the graph when policy requires it.
- [ ] CI includes timeouts, logs, XML/HTML reports, failure triage, and secret redaction.
- [ ] No production data or secrets appear in local demos or test logs.
- [ ] Clear local and CI runbooks and environment contracts are documented.

## 19. Self-Check Questions

1. **Difference between `testImplementation` and `dependsOn(startDatabase)`?** The first adds a library to the test classpath; the second adds a prerequisite task to the execution graph.
2. **Does `mustRunAfter(startDatabase)` run `startDatabase` automatically?** No; it takes effect only if both tasks are already scheduled.
3. **Does `shouldRunAfter(test)` force `test` to run when calling `integrationTest`?** No.
4. **Does `dependsOn(startInfra)` guarantee the database is ready?** Only if `startInfra` actually verifies readiness before reporting success.
5. **Is `docker compose up -d` enough to conclude PostgreSQL is ready?** No; use a healthcheck/`--wait`/probe as appropriate.
6. **What does `finalizedBy(stopInfra)` do when `integrationTest` fails?** Usually still runs the finalizer; not guaranteed if the process is killed or a prerequisite fails so the test never runs.
7. **Does JVM Test Suite automatically add `integrationTest` to `check`?** Not by default; wire `check.dependsOn(testing.suites.named("integrationTest"))` if policy dictates.
8. **Why does the `integrationTest` suite need `implementation(project())`?** To see the project's production code and required dependencies under the suite model.
9. **When use Testcontainers instead of Compose?** When tests should manage container lifecycles, dynamic ports, and isolation per test class or suite.
10. **Should Gradle `composeUp` start another DB simultaneously while Testcontainers manages one?** No, unless there is a clear reason; keep one infrastructure owner.
11. **Why might `outputs.upToDateWhen { false }` be needed?** External database state is usually not fingerprinted by task inputs; tests must not be skipped due to stale cache/up-to-date status.
12. **What does `--dry-run` prove?** The planned task graph; it does not prove services are ready or tests pass.
13. **Can two modules sharing one DB run `--parallel` safely?** Only when data isolation, resource locks, and lifecycle are explicitly designed.
14. **Does `pg_isready` guarantee the `orders` table exists?** No, it checks whether the database server is accepting connections; migrations are separate.
15. **Can `SELECT 1` pass while a DAO test fails?** Yes, when the schema is wrong or migrations have not run.
16. **Is a Docker/Compose test failing on a machine without Docker a Java bug?** No; it is a missing infrastructure/runtime prerequisite.
17. **When a Gradle test reports `NO-SOURCE`, what should you inspect?** Source paths, registrations, JUnit discovery, and the test task report.
18. **Should `localhost:5432` be hardcoded for Testcontainers?** No; read host/mapped port or JDBC URL from the container.
19. **Does Gradle Build Service `maxParallelUsages` lock independent CI jobs?** No; it coordinates tasks using the service within a single Gradle build.
20. **What steps does a reliable pipeline need?** Setup/readiness, schema/data prep, real tests, final teardown, and evidence/logs.

## 20. Official Sources and Further Reading

- [Gradle — JVM Test Suite Plugin](https://docs.gradle.org/current/userguide/jvm_test_suite_plugin.html): registering an `integrationTest` suite, JUnit Jupiter, `implementation(project())`, `shouldRunAfter`, attaching to `check`.
- [Gradle — Testing in JVM Projects](https://docs.gradle.org/current/userguide/java_testing.html): `sourceSets`/`Test` task, test classpaths, and test reports.
- [Gradle — Controlling Task Execution](https://docs.gradle.org/current/userguide/controlling_task_execution.html): `dependsOn`, `mustRunAfter`, `shouldRunAfter`, `finalizedBy`, task failures.
- [Gradle — Task Configuration Avoidance](https://docs.gradle.org/current/userguide/task_configuration_avoidance.html): `tasks.register`, `tasks.named`, `TaskProvider`, and task relationships.
- [Gradle — Shared Build Services](https://docs.gradle.org/current/userguide/build_services.html): lifecycle, `AutoCloseable`, `usesService`, `maxParallelUsages`, and Configuration Cache.
- [Gradle — Incremental Build](https://docs.gradle.org/current/userguide/incremental_build.html): task inputs/outputs and up-to-date checks.
- [Gradle — Build Cache](https://docs.gradle.org/current/userguide/build_cache.html): caching and input modeling.
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): `--wait`, `--wait-timeout`, detached services.
- [Docker Docs — Healthchecks in Compose](https://docs.docker.com/compose/how-tos/startup-order/): health, startup order, and service dependencies.
- [Testcontainers — JUnit 5 Quickstart](https://java.testcontainers.org/quickstart/junit_5_quickstart/): JUnit integration, `@Container`, lifecycle, dynamic ports.
- [Testcontainers — JUnit Jupiter Integration](https://java.testcontainers.org/test_framework_integration/junit_5/): static/instance container lifecycle and parallelism limitations.
- [Testcontainers — PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/): JDBC URL, driver dependencies, and the PostgreSQL container.