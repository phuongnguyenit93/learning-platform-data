# Controlling Ports, Databases, and External Resources When Running in CI

## 1. The problem: integration tests pass on a laptop yet fail in CI

**Integration testing** verifies that multiple components truly work together: the application and a database, TCP/HTTP communication, message queues, object storage, a test OAuth service, or an auxiliary container. Unlike unit tests that only call functions and mocks, integration tests often must **provision, access, and clean up resources with real lifecycles**.

In a CI environment, multiple jobs can run concurrently on the same host, the same Docker daemon, or a shared service. Assumptions like "this machine only runs one test at a time" quickly break:

- Two jobs both bind **port 8080**, causing `BindException: Address already in use`.
- Two tests both write to the `users` table in a database named `test`, breaking assertions or deleting each other's data.
- One job finishes and deletes **another job's container or schema** because both jobs share a project name.
- A test connects to **localhost** even though the service actually runs in another container or on a remote Docker host.
- The database process started, yet is **not ready to accept connections**; tests fail intermittently due to timing.
- CI lacks permissions to access the Docker socket or a private image registry.
- An external service responds slowly, rate-limits, or has stale data; tests become non-reproducible.
- A test fails right in `integration-test`; the cleanup script does not run and leaves behind ports, processes, volumes, or data.
- Test database passwords leak into logs, URLs containing passwords, or CI artifacts.

The goal is not merely "pick a free port" or "increase timeouts", but **governing the entire resource lifecycle**:

**Provision within scope → wait for readiness → use with a unique identifier → verify → clean up even on test failure → record actionable diagnostics without leaking secrets.**

In Maven, coordinate **Maven Failsafe Plugin**, JUnit Jupiter, and resource management from CI/Testcontainers or service orchestration. Each component has its own scope of control.

## 2. Map of resources to control

| Resource | Typical conflict | Preferred control strategy |
| --- | --- | --- |
| **TCP/HTTP port** | Two servers bind the same host/port. | Let the OS assign ephemeral port `0`; read the bound port; for containers, use runtime-supplied mapped ports. |
| **Database instance** | Multiple jobs overwrite/delete shared data. | Dedicated instance/container; if shared, dedicated schema/tenant/database per job. |
| **Database rows** | Tests reuse fixed IDs or truncate entire tables. | Unique UUID/namespace; ownership-scoped cleanup; transaction rollback where valid. |
| **Container** | Job stops the wrong container or collides on hostname/network. | Job-specific names/projects/networks; ownership labels; scoped cleanup. |
| **Filesystem/volume** | Tests write to `target/output.json` or a shared volume concurrently. | `@TempDir`, per-module/per-job directories, isolated volumes. |
| **Network service** | Not ready, rate-limited, timed out, unstable DNS. | Health/readiness checks, bounded timeouts, team-managed test endpoints. |
| **Queue/topic/bucket** | Test A's messages reach Test B. | Separate topic/queue/prefix, correlation IDs, TTLs, scoped cleanup. |
| **Credentials** | Secrets exposed via CLI/logs; overly broad permissions. | Secret store, dedicated test accounts, least privilege, redaction. |
| **CPU/RAM/connection pool** | Too many forks/JVMs/containers trigger OOM or exhaust connections. | Cap concurrency, monitor metrics, set quotas and CI resource allocations. |

**Never use production resources for integration tests that can write or delete data.** Endpoints must belong to authorized test environments, and cleanup operations must target only resources owned by that job.

## 3. Distinguishing fixed ports, dynamic ports, and container mapped ports

A TCP server must bind to a **network address** and **port**. Writing `localhost:8080` in a test looks convenient, yet is safe only if guaranteed a single process claims that port in the target network namespace.

### 3.1. Ephemeral ports via port 0

In Java:

~~~java
try (java.net.ServerSocket listener =
         new java.net.ServerSocket(
                 0, 10, java.net.InetAddress.getLoopbackAddress())) {
    int actualPort = listener.getLocalPort();
    System.out.println("Assigned port: " + actualPort);
}
~~~

This is an **illustrative code snippet**, not a standalone program, since it needs an enclosing class/method. Passing `0` asks the operating system to **assign an available port atomically during bind**. Afterward, `getLocalPort()` returns the assigned port.

Never assert a specific port number: the chosen port can differ on every run. A sound test only asserts **the port falls in the valid range** and clients can connect to the real endpoint.

**Avoid the check-then-bind pattern:**

~~~text
Step 1: open a temporary socket to "find a free port"
Step 2: close that socket
Step 3: start the real server on that port number
~~~

Between steps 2 and 3, another process can grab the port. This is a **TOCTOU race** (time-of-check/time-of-use). Prefer frameworks that support `port=0` **and report the port after the server binds**, or allocate/retain sockets in a way the server directly supports.

### 3.2. Loopback is not a container's hostname

`InetAddress.getLoopbackAddress()` points to the loopback of the **network namespace running the test**. When test and application share a JVM/host, this makes sense. However, `localhost` **inside another container** is not the Docker host's or service container's `localhost`.

For containerized services, always use the **hostname/IP and mapped port provided by the infrastructure**, never assuming `localhost:5432`. When Testcontainers runs against a remote Docker host, `container.getHost()` can differ from `localhost`.

### 3.3. Readiness differs from process started

A container/process being created **does not mean the service can handle requests**. For a database, several conditions must hold: the socket is open, authentication/DB startup finished, schemas/migrations match, and the test user has permissions.

Never use a fixed `Thread.sleep(5000)` as a readiness contract. Use health checks, JDBC connection checks, or HTTP readiness polling with a **finite deadline**, sensible backoff, and clear error messages.

## 4. What roles do Maven Surefire and Failsafe play?

### Maven Surefire Plugin

**Surefire** normally runs **unit tests** in the `test` phase. Default class names follow `ExampleTest`, `TestExample`, `ExampleTests`, `ExampleTestCase`. Fast pure-logic tests not needing Docker/DB belong at the unit layer.

### Maven Failsafe Plugin

**Failsafe** targets **integration tests**, usually with class names:

- Starting with `IT` such as `ITDatabase`.
- Ending with `IT` such as `DatabaseIT`.
- Ending with `ITCase` such as `DatabaseITCase`.

Two key goals:

- `failsafe:integration-test`: runs integration tests and records results, **without immediately halting the build solely due to an assertion failure**.
- `failsafe:verify`: evaluates integration test results and **fails the build** if necessary.

This lets Maven proceed through `post-integration-test` to shut down services or release environments after a test fails, before `verify` flags the failure.

### Phase sequence to remember

~~~text
validate
  |
compile -> test-compile -> test (Surefire unit tests)
  |
package
  |
pre-integration-test    set up external environment, if plugin bound
  |
integration-test        Failsafe runs ITs and saves results
  |
post-integration-test   clean up environment, if plugin bound
  |
verify                  Failsafe checks IT results and decides PASS/FAIL
~~~

**Use `mvn verify` for integration test workflows.** Never call `mvn integration-test` alone as the final pipeline command: Maven stops at that phase, so later phases—including `post-integration-test` and `verify`—**do not run**.

Keep the distinction clear: Failsafe prevents **early failure on test assertions in `integration-test`**, yet **does not guarantee cleanup if Maven is killed, power is lost, the Docker daemon crashes, a prior setup plugin fails, or another goal halts the lifecycle**. CI still needs cleanup hooks/TTLs and resource ownership policies.

## 5. Runnable Java 17 example without Docker: TCP + H2

We will build a small Maven project containing:

- A **unit test** for a status-returning function.
- A **TCP integration test**: opens a server with `ServerSocket(0)` and connects a client to the **real dynamic port**.
- A **JDBC integration test**: uses a **per-test isolated** H2 in-memory database, creates a table, writes and queries data, then closes connections.

This is a **real TCP/JDBC execution environment**, yet **H2 runs in-process** rather than as an external PostgreSQL/MySQL server outside the JVM. It is a **reproducible Docker-free baseline**, not a replacement for testing against the production DB engine. Later sections explain moving to PostgreSQL/Testcontainers.

Requirements: **JDK 17+**, Maven compatible with the pinned plugin versions, and access to an authorized Maven repository to fetch JUnit, H2, and plugins.

Structure:

~~~text
ci-integration-demo/
├── pom.xml
└── src/
    ├── main/
    │   └── java/vn/example/ci/StatusEndpoint.java
    └── test/
        └── java/vn/example/ci/
            ├── StatusEndpointTest.java
            ├── TcpPortIT.java
            └── DatabaseIT.java
~~~

### 5.1. Complete pom.xml

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>
    <groupId>vn.example</groupId>
    <artifactId>ci-integration-demo</artifactId>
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
            <version>5.10.2</version>
            <scope>test</scope>
        </dependency>
        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <version>2.2.224</version>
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
                <version>3.2.5</version>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                    <forkCount>1</forkCount>
                    <reuseForks>true</reuseForks>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-failsafe-plugin</artifactId>
                <version>3.2.5</version>
                <executions>
                    <execution>
                        <goals>
                            <goal>integration-test</goal>
                            <goal>verify</goal>
                        </goals>
                    </execution>
                </executions>
                <configuration>
                    <failIfNoTests>true</failIfNoTests>
                    <forkCount>1</forkCount>
                    <reuseForks>true</reuseForks>
                </configuration>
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

Reading the POM:

1. JUnit Jupiter and H2 have **test scope**: they are not runtime dependencies of the main class.
2. Compiler Plugin targets Java 17.
3. Surefire runs `StatusEndpointTest` in `test`.
4. Failsafe is **bound to both `integration-test` and `verify`**; `TcpPortIT` and `DatabaseIT` match Failsafe conventions.
5. `failIfNoTests=true` helps the pipeline catch tests being renamed or filtered out so zero tests are discovered. If a valid module genuinely has no ITs, configure per module/profile rather than imposing this blindly across the entire reactor.
6. `forkCount=1`, `reuseForks=true` constrains each plugin execution to one test fork JVM for this example, aiding diagnosis. It does not mean all of CI has only one JVM: multiple modules/jobs can still run concurrently.
7. Versions are pinned for this example; **they are not claimed to be the latest**. For production adoption, review compatibility/security policies and update deliberately with testing.

### 5.2. src/main/java/vn/example/ci/StatusEndpoint.java

~~~java
package vn.example.ci;

import java.io.IOException;
import java.io.OutputStreamWriter;
import java.io.Writer;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class StatusEndpoint {
    private StatusEndpoint() {
    }

    public static String status() {
        return "PONG";
    }

    public static void serveOnce(ServerSocket listener) throws IOException {
        try (Socket client = listener.accept();
             Writer writer = new OutputStreamWriter(
                     client.getOutputStream(), StandardCharsets.UTF_8)) {
            writer.write(status() + "\n");
            writer.flush();
        }
    }

    public static void main(String[] args) {
        System.out.println("CI integration demo: " + status());
    }
}
~~~

`serveOnce()` performs **real TCP communication**: accepts a connection, writes `PONG` and a newline, then closes the client. It **does not bind a port itself or spawn a background server**; the integration test supplies `ServerSocket` and manages threads/lifecycles. That keeps port allocation and cleanup inside the test harness.

### 5.3. src/test/java/vn/example/ci/StatusEndpointTest.java

~~~java
package vn.example.ci;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class StatusEndpointTest {
    @Test
    void statusIsStable() {
        assertEquals("PONG", StatusEndpoint.status());
    }
}
~~~

This is a pure **unit test**, opening no TCP sockets or DBs. Surefire recognizes `StatusEndpointTest` via its `Test` suffix.

### 5.4. src/test/java/vn/example/ci/TcpPortIT.java

~~~java
package vn.example.ci;

import org.junit.jupiter.api.Test;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.UncheckedIOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class TcpPortIT {
    @Test
    void realTcpServiceUsesAssignedPort() throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try (ServerSocket listener = new ServerSocket(
                0, 10, InetAddress.getLoopbackAddress())) {
            listener.setSoTimeout(5_000);

            int assignedPort = listener.getLocalPort();
            assertTrue(assignedPort > 0);
            assertTrue(assignedPort <= 65_535);

            Future<?> service = executor.submit(() -> {
                try {
                    StatusEndpoint.serveOnce(listener);
                } catch (IOException e) {
                    throw new UncheckedIOException(e);
                }
            });

            try (Socket client = new Socket()) {
                client.connect(new InetSocketAddress(
                        InetAddress.getLoopbackAddress(), assignedPort), 2_000);
                client.setSoTimeout(3_000);

                try (BufferedReader reader = new BufferedReader(
                        new InputStreamReader(client.getInputStream(),
                                StandardCharsets.UTF_8))) {
                    assertEquals("PONG", reader.readLine());
                }
            }

            service.get(5, TimeUnit.SECONDS);
        } finally {
            executor.shutdownNow();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
~~~

**Why this example avoids port conflicts:**

- `new ServerSocket(0, ...)` **binds immediately** to a free port without checking and closing first.
- `assignedPort` is read **after binding**, so the client uses the exact bound port.
- Server and client both use `InetAddress.getLoopbackAddress()`, avoiding hardcoding IPv4 `127.0.0.1` when the JVM/OS prefers IPv6 loopback.
- `Socket.connect` and `readLine` have finite timeouts; `listener.setSoTimeout` prevents waiting indefinitely on `accept`.
- `try-with-resources` closes the client and listener; `finally` shuts down the executor.
- `Future.get(...)` propagates errors from the worker thread back to the test instead of only logging on a background thread and letting the test pass falsely.

**Never assert the port must be 8080, 50000, or any fixed number.** If CI restricts loopback sockets, run tests on runners with appropriate network permissions or skip them per explicit policy; never automatically open public inbound ports.

### 5.5. src/test/java/vn/example/ci/DatabaseIT.java

~~~java
package vn.example.ci;

import org.junit.jupiter.api.Test;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.Statement;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class DatabaseIT {
    @Test
    void writesAndReadsAnIsolatedDatabase() throws Exception {
        String databaseName = "ci_" +
                UUID.randomUUID().toString().replace("-", "");
        String jdbcUrl = "jdbc:h2:mem:" + databaseName;

        try (Connection connection =
                     DriverManager.getConnection(jdbcUrl, "sa", "")) {
            try (Statement ddl = connection.createStatement()) {
                ddl.execute("CREATE TABLE ci_events (" +
                        "id INTEGER PRIMARY KEY, " +
                        "result_text VARCHAR(40) NOT NULL)");
                ddl.executeUpdate("INSERT INTO ci_events " +
                        "(id, result_text) VALUES (1, 'ready')");
            }

            try (PreparedStatement query =
                         connection.prepareStatement(
                                 "SELECT result_text FROM ci_events WHERE id = ?")) {
                query.setInt(1, 1);

                try (ResultSet results = query.executeQuery()) {
                    assertTrue(results.next());
                    assertEquals("ready", results.getString(1));
                    assertFalse(results.next());
                }
            }
        }
    }
}
~~~

This example uses **real JDBC and real SQL DDL/DML**, yet **H2 in-memory**, needing no external database process. Each test run generates a random alphanumeric database name; test A never shares a database with test B even within the same JVM.

- `try-with-resources` closes `ResultSet`, `PreparedStatement`, `Statement`, and `Connection`.
- `DB_CLOSE_DELAY=-1` is not enabled: the H2 in-memory database can be destroyed when the last connection closes per default settings, avoiding accumulating databases in the fork.
- No production credentials are used; `sa` and an empty password apply only to **local H2 testing** and must not be extrapolated to real services.
- Never build SQL object names from arbitrary CI inputs: names here use a UUID and fixed prefix rather than raw unvalidated branch/job names.

**Limitation:** H2 does not match PostgreSQL/MySQL behavior for transaction isolation, locking, data types, SQL dialects, extensions, migrations, or connection limits. Use H2 for suitable baseline/logic tests and **add tests against the real database engine** when the application relies on engine-specific features.

## 6. Running and verifying the project's results

In the `ci-integration-demo` directory:

~~~bash
mvn --version
mvn -B -ntp clean verify
java -cp target/classes vn.example.ci.StatusEndpoint
~~~

When JDK 17, Maven, dependencies, and loopback socket permissions are valid, you can expect:

- Surefire runs **1 unit test**: `StatusEndpointTest`.
- Failsafe runs **2 integration tests**: `TcpPortIT` and `DatabaseIT`.
- Unit test reports in `target/surefire-reports`.
- Integration test reports in `target/failsafe-reports`.
- `mvn verify` runs both tiers, then uses Failsafe `verify` to decide the IT outcome.

**Exact stdout of only the final Java command:**

~~~text
CI integration demo: PONG
~~~

`mvn verify` **does not automatically run `StatusEndpoint.main`**. Do not claim the full Maven log matches a fixed template since thread timings, caches, Maven/JDK versions, and plugin logs vary.

### Inspecting test reports

**Linux/macOS:**

~~~bash
ls target/surefire-reports
ls target/failsafe-reports
~~~

**Windows PowerShell:**

~~~powershell
Get-ChildItem target\surefire-reports
Get-ChildItem target\failsafe-reports
~~~

Files appear with names like `TEST-vn.example.ci.DatabaseIT.xml`, `TEST-vn.example.ci.TcpPortIT.xml`, and Failsafe's summary; exact names/metadata depend on plugin version. Reports are evidence that tests were discovered/executed; **never just see `BUILD SUCCESS` and overlook skipped or unmatched tests**.

### Why is `mvn test` insufficient?

~~~bash
mvn -B -ntp test
~~~

Surefire normally runs unit tests, yet the lifecycle **has not reached `integration-test`/`verify`**, so the example does not run Failsafe ITs. `mvn package` also stops before `integration-test`; never use it as proof integration tests passed.

**The primary command for CI with integration tests is `mvn clean verify`**, followed by inspecting reports and published artifacts.

## 7. Where does a real application get its port?

Depending on architecture, ports are allocated differently:

| Architecture | Right way to choose a port | How tests retrieve the address |
| --- | --- | --- |
| Java server in same JVM | Bind `port=0`. | Read `ServerSocket.getLocalPort()` or framework server API. |
| Spring Boot test starting HTTP | Use framework random-port test mode. | Read actual local server port injected by framework, never hardcode 8080. |
| Testcontainers container | Expose fixed **container port** yet map to **random host port**. | `container.getHost()` + `container.getMappedPort(containerPort)` after startup. |
| Docker Compose in CI | Use dedicated project name/network and controlled port mappings. | Read mapping from Docker/Compose; do not assume fixed host ports. |
| Kubernetes test namespace | Service DNS/port within namespace; ingress only when needed. | Orchestrator-provided endpoint inside namespace, not CI host localhost. |
| External service run by another team | URL/credentials from test environment config. | Health checks, contracts, and permissions; never open ports on that host yourself. |

**Container ports** and **host ports** are not the same. PostgreSQL may listen on **port 5432 inside the container**, yet Testcontainers maps it to a random host port to avoid collisions. That is why you must never manually construct `jdbc:postgresql://localhost:5432/...` when using Testcontainers in CI.

## 8. Testcontainers: isolating PostgreSQL for higher-fidelity integration tests

If the application relies on PostgreSQL-specific features, keep an IT tier using real PostgreSQL. **Testcontainers for Java** can spin up a container tied to the test lifecycle, expose a random port, and supply a real JDBC URL.

**Prerequisite to run this section:** the runner must have a **compatible container runtime/Docker API**, image pull access, and sufficient resources. Not all hosted CI runners allow Docker-in-Docker or mounting the Docker socket. This section is a **conditional extension example**, not part of the Docker-free POM in section 5.

### 8.1. Adding Testcontainers dependencies

With Testcontainers **2.0.5** modules per that branch's docs and a pinned PostgreSQL JDBC driver, add these to `<dependencies>` in the POM:

~~~xml
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-junit-jupiter</artifactId>
    <version>2.0.5</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-postgresql</artifactId>
    <version>2.0.5</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <version>42.7.4</version>
    <scope>test</scope>
</dependency>
~~~

This is an **additional dependency snippet**, not a standalone POM. These Testcontainers 2.x coordinates differ from older examples using Testcontainers 1.x artifact names; **never mix BOM/module versions across the two lines**. Check Java/Docker compatibility and vulnerability/license policies before production use.

### 8.2. src/test/java/vn/example/ci/PostgresIT.java (extension)

~~~java
package vn.example.ci;

import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.Statement;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
class PostgresIT {
    @Container
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16.4");

    @Test
    void connectsToEphemeralPostgres() throws Exception {
        try (Connection connection = DriverManager.getConnection(
                     postgres.getJdbcUrl(),
                     postgres.getUsername(),
                     postgres.getPassword());
             Statement statement = connection.createStatement();
             ResultSet result = statement.executeQuery("SELECT 1")) {
            assertTrue(result.next());
            assertEquals(1, result.getInt(1));
        }
    }
}
~~~

When Docker is available and the image pulls, the extension manages the static container lifecycle **per test class**. The test uses `postgres.getJdbcUrl()` rather than hardcoding host/port. Credentials belong **solely to the newly created test container** and must never be logged or shared with production accounts.

**Critical note on concurrency:** Testcontainers JUnit 5 extension documentation explicitly notes it is tested with **sequential execution**, whereas **parallel execution is not supported as a guarantee** and can cause side effects. Do not enable JUnit concurrent execution for Testcontainers ITs by default; if speedup is needed, verify a concrete isolation strategy or split JVMs/jobs so resources do not collide.

### 8.3. Container port mapping

For a generic container exposing port 8080, building a URL after the container starts:

~~~java
String host = container.getHost();
int port = container.getMappedPort(8080);
String url = "http://" + host + ":" + port;
~~~

This is an **illustrative Java snippet**, assuming `container` is already a **running** container. `getMappedPort()` is meaningful only after startup; calling it beforehand can fail. When the host uses IPv6, format the hostname properly when building URLs; modules exposing URI/URL APIs should be preferred over manual string concatenation when supported.

**For `PostgreSQLContainer`**, `getJdbcUrl()` is usually better than assembling `getHost() + getMappedPort(5432)` manually because it also includes the database name and required properties.

### 8.4. Readiness of a DB container

Testcontainers provides **wait strategies** to wait until a service is genuinely ready via supported mechanisms, not merely the container process being in "running" state. For `PostgreSQLContainer`, the dedicated module handles startup/readiness logic. If the application runs Flyway/Liquibase migrations or seeds data, you may need an **extra step waiting for business conditions**, such as the schema version being up to date.

Never write `Thread.sleep(10_000)` assuming every CI/architecture boots the DB in 10 seconds. Choose a finite deadline, log readiness failure causes, and clean up on timeout. **Long or infinite timeouts are not a stable strategy.**

## 9. Resources at test, class, fork, module, and CI job levels

A common design mistake is assigning a resource name **unique only within one JVM** while sharing a database across multiple CI jobs.

Visualizing the hierarchy:

~~~text
CI pipeline run
  |
  +-- separate job / runner
        |
        +-- Maven reactor module
              |
              +-- Surefire/Failsafe JVM fork
                    |
                    +-- JUnit test class
                          |
                          +-- test method
~~~

**The broader the scope, the more independent the keys/identifiers must be.**

| Resource scope | Who can share it? | Recommendation |
| --- | --- | --- |
| Test method | A single test. | `@TempDir`, UUID, per-test DB instance. |
| Test class | Methods within the same class. | Static Testcontainers container, clear seed/cleanup, consider sequential runs. |
| JVM fork | Multiple classes assigned to the fork by Failsafe. | Namespace including fork ID; avoid un-restored static/global mutable state. |
| Maven module | Multiple tests/forks within the module. | Module ID in path/schema; clear test suite owner. |
| CI job | Multiple modules/JVMs in the job. | Namespace with CI job/run ID; dedicated container project/volumes. |
| Multiple CI jobs | May run on a shared host or shared service. | Global UUID/lease/namespace or separate test environment; ownership-based cleanup. |

An identifier often needs **job ID + module + fork + test** for resources shared across layers. Never inject raw unnormalized branch names into SQL object names, Docker resources, or URLs; **sanitize** and enforce each system's length limits.

### surefire.forkNumber

Surefire/Failsafe supports the **`${surefire.forkNumber}`** placeholder in certain settings, such as forked JVM system properties:

~~~xml
<configuration>
    <forkCount>2</forkCount>
    <reuseForks>true</reuseForks>
    <systemPropertyVariables>
        <test.fork.id>${surefire.forkNumber}</test.fork.id>
    </systemPropertyVariables>
</configuration>
~~~

This is a **snippet inside the Failsafe/Surefire plugin**, not a complete POM. The fork number is not a global UUID. Across **two different CI jobs**, the same fork number `1` will appear; combine it with a job/run identifier whenever resources live outside the JVM.

**JUnit Jupiter's `@ResourceLock` only synchronizes tests within the same Jupiter engine**, not across separate JVMs or shared Docker/DB servers. Never use this annotation as an inter-process lock.

## 10. Database isolation: five strategies and their limits

### 10.1. Dedicated instance/container per test or job

This has the lowest conflict risk when infrastructure permits. Each job uses its own DB instance/container. No test should ever know production database passwords or URLs.

**Cost:** container startup, CPU/RAM, disk, and image pulls. With hundreds of test classes, one DB container per method is not always optimal.

### 10.2. Dedicated database/schema on a shared server

If a shared test PostgreSQL server must serve multiple jobs, create a **dedicated database/schema** per job with permissions restricted to that namespace. Drop only the schema/database created by that job after verifying ownership.

**Caution:** DDL/migrations can span beyond a single transaction; shared extensions, advisory locks, sequences/global settings, or role permissions can still interfere. Schema isolation is not always equivalent to instance isolation.

### 10.3. Per-test row IDs/tenants

If one schema serves multiple tests, use random record IDs and dedicated tenant/correlation IDs:

~~~text
ci_job_6247 / test_1  -> customer_id = 7e9...
ci_job_6247 / test_2  -> customer_id = af3...
ci_job_6248 / test_1  -> customer_id = 05b...
~~~

This is only an **illustrative representation**, not real database data. Cleanup deletes by **ID/tenant owned by that test**, never `DELETE FROM customers` on a shared table. Data must be filtered by tenant in every test query.

### 10.4. Transaction rollback

For tests performing work inside **a single test-controlled transaction**, rolling back after the test can restore the DB state.

**Do not treat rollback as "absolute isolation":** application code might open a separate transaction, async workers commit outside the test's transaction, DDL migrations auto-commit, queues/outboxes produce side effects, or multiple connections write concurrently. Understand your framework's and database's transaction semantics.

### 10.5. Fixture cleanup

When real resources must be created, follow this structure:

~~~text
SETUP:  create unique ID/namespace, grant permissions, seed minimal data
ACT:    send request / query / publish message
ASSERT: verify exact test data
TEARDOWN: delete by owner, always attempt even when assertions fail
~~~

`try/finally`, `@AfterEach`, `@AfterAll`, Testcontainers extensions, and lifecycle plugins handle cleanup in normal circumstances. Still, **killed processes or network partitions** can orphan resources; combine TTLs, janitor jobs, and labeling to reclaim orphans per policy.

## 11. Cleanup must verify ownership, never wipe broadly

A `finally` block running unconstrained deletion is even more dangerous than a failing test. During cleanup, **prove the resource belongs to the job**.

**Unsafe examples:**

~~~text
DROP DATABASE test;
docker container prune --force
docker volume prune --force
rm -rf /shared/test-data
~~~

This is an **illustrative list of anti-patterns**, not commands to run. Broad deletion commands can destroy another job's data on shared infrastructure.

**Safer patterns:**

- Attach `owner=ci-run-id`, `module`, and `createdAt` labels to containers/volumes/schemas when supported.
- Create namespaces using random tokens or normalized job IDs, **never colliding across pipelines**.
- Track the list of resource IDs created by the job and clean up only that list.
- Never delete resources without a matching owner; orphan cleanup must run only in authorized workflows with TTLs.
- Stop services before deleting volumes/schemas; log cleanup status without leaking credentials.
- For DBs/containers with sensitive test data, follow retention/audit policies and least privilege.

### Separating test errors from cleanup errors

If a test assertion fails, teardown must still be attempted. If teardown also fails, report both errors where tooling supports it without hiding the root cause. In Java, `try-with-resources` preserves **suppressed exceptions** when closing resources alongside the primary error; read full logs when diagnosing.

**Never consider a pipeline successful if mandatory cleanup failed to complete**, unless the organization has an explicit exception policy and reliable janitor.

## 12. Maven pre-integration-test and post-integration-test

The Maven lifecycle provides **`pre-integration-test`**, **`integration-test`**, **`post-integration-test`**, and **`verify`**.

A system managing services via plugins can bind:

~~~text
pre-integration-test:
  start disposable service/container
  wait readiness, publish connection parameters
integration-test:
  failsafe:integration-test
post-integration-test:
  stop service/container and collect logs
verify:
  failsafe:verify checks test result
~~~

This is a **flow diagram**, not a complete POM/plugin configuration. Specific start/stop plugins differ across servers, Docker/Compose/Kubernetes, and frameworks. When starting services via a plugin, use the **non-blocking start goal** and **stop goal** of the chosen plugin.

**Benefit of Failsafe:** a test failure in `integration-test` does not immediately block `post-integration-test`, unlike plugins/commands that fail early and skip cleanup.

**Lifecycle limitations:** errors in setup, process termination, `SIGKILL`, CI cancellation, host crash, or a failing stop goal can still leave resources behind. Keep **CI cleanup hooks**, isolated namespaces, and TTLs/orphan janitors.

Do not run alone:

~~~bash
mvn integration-test
~~~

and treat it as finished: this command **skips `post-integration-test` and `verify`**. With the exercise configuration in section 5, run:

~~~bash
mvn -B -ntp clean verify
~~~

## 13. Docker Compose in CI: project names must be unique

If a valid Compose file exists in the test repository, a common pattern is assigning a **unique project name** per job so containers/networks/volumes do not collide. Example **Bash runner concept**, which must be adapted to your CI provider and resource policy:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

project="it_${CI_JOB_ID:-local}_${RANDOM}_${RANDOM}"

cleanup() {
  docker compose -p "$project" down -v --remove-orphans \
    >/dev/null 2>&1 || true
}
trap cleanup EXIT

docker compose -p "$project" up -d --wait
mvn -B -ntp clean verify
~~~

**This is a pattern, not a standalone script runnable on every machine**: it needs a real Compose file, Docker Compose supporting `--wait`, a Docker daemon, and permissions. `CI_JOB_ID` here is merely a placeholder variable a CI provider might supply; random suffixes reduce collision risk on the same host. In large environments, use a **normalized, guaranteed-unique, controlled job/run ID**.

**Safety warning on `down -v`:** this command deletes volumes of the **specified Compose project**. Apply it only to **completely disposable test volumes created by that job**. Never use it when the Compose file references production data volumes or shared volumes; inspect the Compose manifest and cleanup rules first.

`trap cleanup EXIT` runs on normal shell exit, yet does not protect against every forced kill or lost host. CI providers typically offer `after_script`/post-job hooks, TTL/labels, or orphan-cleanup policies; use them as supplements.

### Do not hardcode host ports in Compose

If every job publishes `5432:5432` on the same Docker host, the second job will fail to bind. Let Docker/Compose map host ports dynamically or communicate **over the project network's internal service DNS** when app and tests share the network. Tests on the host must read the actual mapped port; tests inside the same Compose network can use the service name and internal port.

**Network namespace consistency matters more than every URL containing `localhost`.**

## 14. When are Docker-based integration tests needed, and when not?

Not every integration test has to start real PostgreSQL, Kafka, or Redis. Classify tests to optimize reliability:

| Test type | Resource source | Value | Limitations |
| --- | --- | --- | --- |
| Unit test | Pure functions/mocks | Fast, simple, easily parallelizable. | Does not verify real protocols/drivers/DBs. |
| Lightweight IT | TCP loopback + H2 in-memory | Reproducible, no Docker needed, tests network/JDBC path. | Does not fully emulate production DB/server behavior. |
| Container IT | PostgreSQL/Redis/Kafka container per class/job | Near-production engine/protocol testing. | Requires runtime, images, RAM, cleanup/readiness. |
| Shared staging IT | Shared staging services | Tests integration across deployed components. | Data and resources collide easily; needs namespaces/contracts. |
| E2E | Full flows across multiple services | Catches system-wide integration bugs. | Slower, broad environment dependencies, needs careful observability. |

**Do not equate H2 with PostgreSQL.** If production relies on PostgreSQL-specific transaction isolation, locking, indexes, or SQL extensions, tests need at least one tier running real PostgreSQL or an approved equivalent service.

**Never use raw production data for testing.** Fixtures must be valid synthetic/anonymized data containing no real credentials or sensitive information.

## 15. Parallelism across four layers

When CI runs multiple integration tests concurrently, account for four layers:

1. **JUnit Jupiter parallel execution** inside one JVM via `junit.jupiter.execution.parallel.*`.
2. **Surefire/Failsafe forks** (`forkCount`, `reuseForks`) spawning one or more JVMs.
3. **Maven Reactor** (`mvn -T ...`) building multiple modules concurrently per the dependency graph.
4. **CI jobs/matrix** potentially running on the same host, Docker daemon, or staging database.

Example:

~~~text
2 CI jobs
  x 2 Maven modules concurrently
  x 2 Failsafe forks per module
  x 4 Jupiter workers per fork
~~~

This is a **mental model for sources of contention**, not a claim that exactly 32 tests always run simultaneously. Scheduling, dependency graphs, CPU limits, and blocking change actual concurrency.

**Start conservatively:** for ITs using DBs/containers, keep Failsafe `forkCount=1`, limit JUnit parallelism, and isolate resources before raising Maven `-T` or CI matrix parallelism. Measure RAM, Docker container count, DB connections, and build duration.

### Why is @ResourceLock not enough?

JUnit's `@ResourceLock` coordinates tests within **a single Jupiter engine** sharing a lock key. It **does not lock across separate JVMs**, much less CI jobs on other machines. If two forks share schema `ci_test`, even with identical annotations, both processes can still write the same data.

Use **resource-level isolation** rather than relying on locks just because an annotation is easy to add. For the Testcontainers JUnit 5 extension, run tests sequentially per current guidance unless a supported and verified parallel strategy is in place.

## 16. Timeouts: distinguish three kinds

### 16.1. Startup/readiness timeout

The time limit for a DB/service to start and become ready. Use health checks/connection readiness with an explicit deadline instead of fixed sleeps. On timeout, dump redacted endpoint/container state and logs.

### 16.2. Test/request timeout

HTTP/TCP/JDBC operations also need finite timeouts. In the Java TCP IT, `connect` has a **2,000 ms** deadline, `readLine` has `SO_TIMEOUT` **3,000 ms**, `accept` has `SO_TIMEOUT` **5,000 ms**, and `Future.get` has a **5-second** deadline. These values are **samples for a lightweight loopback test**, not recommended SLAs for DB containers across all CI environments.

### 16.3. CI job timeout

If an entire job exceeds its limit, CI may cancel the process and Maven teardown will not run. Configure out-of-process resource cleanup policies, TTL/labels, and separate limits for setup/test/teardown where supported by the platform.

**Timeouts are not a "flakiness fix" when the root cause is data collision or fixed ports.** Before increasing a timeout, determine whether the test is waiting on readiness, a port, a DB lock, a connection pool, or CPU starvation.

## 17. Supplying credentials and endpoint configs safely

CI may need passwords for databases, container registries, or private repositories. Minimum principles:

- Use CI's **secret store** or appropriate workload identity; never commit passwords in `pom.xml`, test sources, or `.env` files in the repository.
- Test accounts have permissions **scoped to the test environment**, never admin/production privileges.
- Separate credentials per job where feasible; revoke/rotate per policy, avoiding shared permanent tokens.
- Never print full JDBC URLs if they can contain query-string passwords; never dump all of `System.getenv()` or Maven debug logs to public channels.
- Never save database dumps containing sensitive data into default test reports/CI artifacts.
- For container tests, use short-lived credentials specific to the disposable instance.
- If certificates/truststores are needed, supply them via secret store/restricted file mounts and exclude them from binary artifacts.

**Never disable TLS verification, bypass security policies, or grant unlimited Docker/DB privileges just to "make CI pass".** Security/network errors must be diagnosed at the proper layer.

### Passing configuration into test runtime

In Maven Failsafe, `systemPropertyVariables` can pass **non-sensitive values** such as environment or namespace:

~~~xml
<configuration>
    <systemPropertyVariables>
        <test.environment>ci</test.environment>
        <test.namespace>${env.CI_TEST_NAMESPACE}</test.namespace>
    </systemPropertyVariables>
</configuration>
~~~

This is a **configuration snippet inside the Failsafe plugin**, not a standalone file. `CI_TEST_NAMESPACE` must be supplied by CI with a valid, sufficiently unique value. If a value is a secret, use dedicated secret injection and avoid placing it into interpolated POMs/logs. Never build unsanitized SQL identifiers directly from `test.namespace`.

### skipITs and the limits of skipping

Maven Failsafe supports `-DskipITs` to skip integration test execution in controlled circumstances, yet **must never be used in pipelines meant to prove integration tests ran**. Skip flags differ on compiling vs. executing tests and vary across plugin versions, so check documentation for your exact Failsafe/Surefire version.

A pipeline can report `BUILD SUCCESS` when ITs were skipped; always check **reports and executed test counts**.

## 18. Diagnosing port errors in CI

### Error 1 — Address already in use

~~~text
java.net.BindException: Address already in use
~~~

Usually caused by two processes trying to bind `0.0.0.0:8080` or another fixed port. Preferred fix: use **OS-assigned port 0** or separate network namespaces/containers. If forced to use a fixed port for a system lacking dynamic port support, **reserve and lock the port at the host/orchestrator level**, not merely by calling `isPortFree()` before each test.

### Error 2 — Connection refused

~~~text
java.net.ConnectException: Connection refused
~~~

No process is listening at the client's host/port, the service is not ready yet, the endpoint is wrong, or the port mapping does not exist. Read the **actual bound/mapped port**, verify the network namespace, and wait for readiness with a deadline.

### Error 3 — Timeout

Can result from firewalls, a stalled service, DB locks, connection pool exhaustion, or CPU-starved runners. `read timeout` differs from `connect timeout`; measure where time is spent. **Never raise all timeouts to infinity.**

### Error 4 — Wrong localhost environment

A test runs inside container A yet targets `localhost:5432` while PostgreSQL runs in container B. `localhost` is container A, not B. Use the Docker network service name/port inside the network, or mapped host/port from the host; Testcontainers offers `getHost()` and `getMappedPort()` after startup.

### Error 5 — Port was chosen yet fails to bind

The test "found a free port" by opening a socket, closing it immediately, and then starting the server. This is a race. Replace it by **binding port 0 directly** and passing the socket/port actually bound by the server, or using the framework's random-port API.

## 19. Diagnosing database errors in CI

| Symptom | Common cause | How to check/fix |
| --- | --- | --- |
| `connection refused` | DB not started, wrong hostname/mapped port. | Check health, actual host/port, and network namespace. |
| `password authentication failed` | Secret not injected, wrong user/DB, insufficient grants. | Check CI secret injection and **test** account; never log passwords. |
| `database does not exist` | Wrong DB/namespace name or setup did not run. | Verify setup creates the per-job DB before tests. |
| `relation/table does not exist` | Migrations incomplete or wrong schema selected. | Check schema version, search path, namespace, and setup ordering. |
| Intermittent duplicate key/unique constraint | Tests use fixed IDs or stale data remains. | Unique UUIDs, isolated fixtures, ownership-based cleanup. |
| Lock wait timeout/deadlock | Concurrent tests mutate the same rows/tables. | Isolation, transaction boundaries, lower concurrency, query/lock analysis. |
| Too many connections | Multiple forks/jobs open pools or leak connections. | Close JDBC resources, reduce concurrency, cap pool sizes. |
| Passes locally, fails in CI | H2 differs from production engine; image/schema/version mismatch. | Pin image/dependencies, test real DB engine, compare environments. |
| Data left over from prior job | Cleanup skipped, shared DB/schema. | Per-job namespaces, TTL janitor, no broad wipes. |
| Testcontainers cannot find Docker | Runner lacks Docker API/permissions. | Enable CI-supported runtime or choose right runner; avoid excessive privileges. |
| Image pull timeout/quota | Registry/network/rate limits. | Use approved registry mirror/cache, pin tags/digests, monitor. |

**If an error leaks sensitive info:** never attach raw connection strings with passwords or full database dumps to tickets/chats. Redact before sharing.

## 20. Proper observability and reporting for Maven CI

After `mvn clean verify`, collect diagnostics:

- Maven version and **actual JDK in use** (`mvn --version`).
- Module, Failsafe/Surefire versions, goals, and profiles.
- Discovered test counts, passed/failed/skipped; archive `target/failsafe-reports` and `target/surefire-reports`.
- Non-sensitive resource owner/job ID, DB engine/image version, and readiness status.
- Actual endpoint port or mapped port (where policy permits), **never** passwords.
- Setup, test, and teardown durations, connection counts, container startup latency.
- First root cause and cleanup outcome after test failure.

Maven Failsafe writes XML/text reports that CI can parse to display test failures. **The existence of a report file does not automatically prove the suite has the expected test count**; inspect total test counts and status.

### Ordered diagnostic workflow

1. Check `mvn --version`, module POM, and plugin config/versions.
2. Confirm test classes match **`*IT`** and Failsafe binds both `integration-test` and `verify`.
3. Inspect phase logs: did setup run? What did service readiness report? Do Failsafe test reports show executed tests?
4. Distinguish **bound ports** from **mapped ports**; confirm addresses belong to the right network namespace.
5. Check DB namespace/schema/job ID, migration version, and test account privileges.
6. Check cross-test shared state: static fields, shared schemas, fixed files, queues/topics/buckets.
7. Drop Failsafe `forkCount` to 1, disable Jupiter concurrency and Maven `-T` to isolate races; **do not treat that as a permanent fix**.
8. Re-run with fresh resources and no inherited stale data; preserve appropriate diagnostic logs.
9. Check cleanup and orphan resources after failure; never delete another job's resources.
10. Increase concurrency only after tests are independent and metrics prove a net benefit.

## 21. Comparing in-test cleanup and CI cleanup

| Layer | Mechanism | When effective | When leftovers remain |
| --- | --- | --- | --- |
| Java/JUnit | `try-with-resources`, `try/finally`, `@AfterEach`, `@AfterAll` | While the JVM is alive and lifecycle callbacks run. | JVM killed, host dies, test never reaches callback. |
| Testcontainers extension | Start/stop `@Container` per scope | JVM/JUnit extension works normally and Docker responds. | Docker API interrupted, JVM killed, cleanup incomplete. |
| Maven Failsafe | `integration-test`, `post-integration-test`, `verify` | Lifecycle continues after test assertion failures. | Setup goal fails early, cancel/kill, infrastructure failure. |
| CI runner | Post-job/`after_script` hook | Runner can still execute cleanup. | Runner loses power, policy blocks access, forced kill. |
| Infrastructure | TTL labels, janitor, lease expiry, quotas | Independent controller monitors resources. | Wrong owner/TTL config, controller down, or missing permissions. |

**Combine multiple layers.** A good `finally` does not replace TTLs for Docker resources. A good TTL does not replace fast cleanup because orphan containers consume CPU/RAM and break subsequent jobs.

## 22. Security and resource cost considerations

### Prevent tests from breaking external environments

- Use only **sandbox** databases/queues/buckets with explicit permissions.
- Set prefixes, TTLs, and quotas so tests cannot spawn unbounded resources.
- Disallow broad deletion commands on shared Docker hosts or out-of-namespace databases.
- For paid services, limit rates/quotas and control concurrent job counts.

### Use controlled images and artifacts

Pin an appropriate PostgreSQL image version; for stronger reproducibility, pin to a verified digest rather than a mutable tag. Never guess a digest in POM/code. Record Java, Maven, plugin, database image, and migration versions in CI reports as needed.

### Avoid logging secrets

Failing tests sometimes cause frameworks to print JDBC URLs, HTTP headers, or environments. Configure CI redaction and never embed passwords in URLs/log messages. Restrict read access to reports/artifacts and rotate secrets if leaked.

### Resources are not free

Each Failsafe fork spawns a new JVM; each DB container creates processes/volumes/networks. Concurrent modules/jobs multiply RAM, CPU, disk, I/O, and pool connections. Measure before increasing `-T`, `forkCount`, or spinning up many Docker containers.

## 23. Decision guide for choosing isolation

**If tests only verify pure functions:** use unit tests and mocks; do not open a database.

**If you need to verify TCP/HTTP protocols:** use a real server on loopback with port 0 or the framework's random-port API. Enforce timeouts, close resources, and avoid hardcoded ports.

**If you need to verify basic JDBC/queries:** H2 in-memory or a dedicated test database can be a first step; document SQL dialect/transaction behavior limits.

**If you need to verify PostgreSQL-specific behavior:** use a pinned PostgreSQL container/test service; obtain dynamic JDBC URLs, run migrations, and wait for readiness. Isolate resources and clean up.

**If integration tests touch multiple services:** spin up a dedicated environment per job/namespace where possible; if using shared staging, require per-tenant/ID isolation and ownership-based cleanup APIs.

**If a shared exclusive resource cannot be avoided:** serialize test scheduling or use locking/leases **at the service/infrastructure level**, with explicit timeouts and ownership. JUnit `@ResourceLock` is insufficient across multiple JVMs/machines.

**If CI lacks Docker:** separate test profiles/runners by capability rather than silently skipping all integration tests without notice. Builds must report explicitly which tests ran and which did not.

## 24. Checklist before running integration tests in CI

1. **Define test scope**: unit tests in Surefire, integration tests in Failsafe, classes named properly.
2. **Pin CI-verified Maven/JDK/Failsafe/Surefire versions**.
3. **Invoke `mvn clean verify`**, never stopping at `integration-test`.
4. **Verify both Failsafe goals** are bound and test reports show expected executed counts.
5. **Never hardcode host ports**; use port 0 or runtime-assigned mapped ports.
6. **Never use `localhost` in the wrong namespace** when app and database live in separate containers.
7. **Wait for readiness with a deadline**, never fixed `sleep` instead of health checks.
8. **Create dedicated databases/schemas/tenants** per test/job or dedicated containers where possible.
9. **Seed minimal data** and run migrations in the right DB/schema; avoid production data.
10. **Close JDBC, sockets, and threads** via `try-with-resources`/`finally`.
11. **Clean up containers/networks/volumes by ownership**, never global pruning/wiping.
12. **Maintain CI cleanup hooks and TTLs** to handle killed Maven processes.
13. **Cap concurrent forks/modules/jobs** based on real CPU/RAM/DB quotas.
14. **Never use JUnit `@ResourceLock` as an inter-process lock**.
15. **Never enable JUnit concurrency for Testcontainers extension** without a supported, verified strategy.
16. **Use secret stores and least privilege**, keeping passwords out of URLs and report logs.
17. **Archive redacted reports and failure causes**, confirming cleanup after failures.
18. **Periodically test failure paths**: database unavailable, port occupied, test timeout, CI cancel, and missing secret.
19. **Track metrics** for setup, test, cleanup durations, and post-job orphan resources.
20. **Declare "CI green" only when mandatory tests actually ran**, never due to `skipITs` or broken discovery.

## 25. Hands-on exercises

**Exercise 1 — Docker-free baseline.** Create the complete POM, three test files, and `StatusEndpoint.java` from section 5. Run `mvn clean verify` and confirm Surefire runs 1 unit test and Failsafe runs 2 integration tests. Read the reports rather than inferring from summary logs.

**Exercise 2 — Dynamic ports.** Run `TcpPortIT` multiple times, observe `getLocalPort()` if you log the port, yet **never assert a fixed port**. Explain why binding port 0 is safer than "find a free port then close socket".

**Exercise 3 — JDBC isolation.** Replace the UUID with a fixed DB name in an **experimental copy** and run two tests touching the same DB; discuss table collision risks when both tests run together. Restore the UUID and confirm resources close cleanly.

**Exercise 4 — Running the right phase.** Compare `mvn test`, `mvn integration-test`, and `mvn verify`: which runs Surefire, which runs Failsafe, which executes `post-integration-test` and the goal confirming IT results?

**Exercise 5 — Conditional Docker.** On a runner with a Docker API, add the three Testcontainers/PostgreSQL dependencies from section 8 and `PostgresIT`. Compare `getJdbcUrl()` with assuming `localhost:5432`; inspect Failsafe reports.

**Exercise 6 — CI collisions.** Simulate two jobs both wanting a DB named `test`, host port 8080, and `/tmp/integration-test`. Design isolated namespaces/ports/volumes, ownership-based cleanup, and TTLs for cancellations.

**Exercise 7 — Resource limits.** For a multi-module environment, diagram the parallelism layers: CI jobs × Maven `-T` × Failsafe forks × JUnit workers. Set experimental bounds and compare CPU/RAM/DB connections rather than guessing concurrency from a single setting.

**Exercise 8 — Failures and cleanup.** Intentionally fail an assertion in an IT containing no sensitive data, run `mvn verify`, and confirm Failsafe reports failure after lifecycle cleanup runs. Then discuss killed-runner cases and required TTL/janitor safeguards.

### Summary

**Integration tests in CI must manage resources as part of the test contract**, not as an afterthought left to the environment. For TCP ports, prefer **binding port 0** and using the assigned port; for containers, use **actual host/mapped ports**; for databases, use **dedicated instances/schemas/tenants** with ownership-based cleanup. Readiness, timeouts, and secret management are integral to test quality.

In Maven, **Surefire serves unit tests; Failsafe serves integration tests and should be invoked via `mvn verify`** so the cleanup phase gets a chance to run before test results fail the build. `@ResourceLock` does not replace isolation across JVMs/CI jobs; Testcontainers JUnit 5 is not safe for parallel execution by default. Choose concurrency levels based on infrastructure capacity and test independence, not merely to shave build time.

### Official documentation

- [Apache Maven Failsafe Plugin — Introduction and lifecycle](https://maven.apache.org/surefire/maven-failsafe-plugin/)
- [Apache Maven Failsafe Plugin — Usage](https://maven.apache.org/surefire/maven-failsafe-plugin/usage.html)
- [Apache Maven Failsafe Plugin — JUnit Platform integration](https://maven.apache.org/surefire/maven-failsafe-plugin/examples/junit-platform.html)
- [Apache Maven Failsafe Plugin — integration-test goal parameters](https://maven.apache.org/surefire/maven-failsafe-plugin/integration-test-mojo.html)
- [Apache Maven Surefire Plugin — Usage](https://maven.apache.org/surefire/maven-surefire-plugin/usage.html)
- [Testcontainers for Java — JUnit 5 extension](https://java.testcontainers.org/test_framework_integration/junit_5/)
- [Testcontainers for Java — PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/)
- [Testcontainers for Java — Networking](https://java.testcontainers.org/features/networking/)
- [Testcontainers for Java — Waiting Strategies](https://java.testcontainers.org/features/startup_and_waits/)
- [JUnit 5.10.2 — TempDir API](https://docs.junit.org/5.10.2/api/org.junit.jupiter.api/org/junit/jupiter/api/io/TempDir.html)
- [Oracle Java SE 17 — ServerSocket](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/ServerSocket.html)
