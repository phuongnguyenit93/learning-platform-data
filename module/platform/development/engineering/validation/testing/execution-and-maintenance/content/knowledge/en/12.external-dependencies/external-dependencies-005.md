# Launching Dependencies with Testcontainers and Checking Readiness

An integration test often requires a database, cache, message broker, search engine, or auxiliary HTTP service. If the test relies on a pre-running service on the machine or a shared environment, results can depend on leftover data, service versions, and other users' state. Testcontainers spins up real dependencies inside containers for the duration of testing, configures them per test suite, and tears them down afterward.

Starting a container is only the first step. A container in the `running` state does not guarantee the service inside is ready to accept queries. A database might still be performing recovery, a broker might not have created topics yet, or an application might not have finished migrations. Therefore, this lesson focuses on two closely related tasks: **managing dependency lifecycles with Testcontainers and verifying readiness according to the exact behavior the test requires**.

## 1. What problem does Testcontainers solve?

Testcontainers is a library that supports testing by launching dependencies in containers through a Docker-compatible container runtime. Tests can declare images, ports, environment variables, volumes, networks, and wait conditions, then read mapped host/ports to connect to the service.

Instead of requiring every developer to install the same PostgreSQL or Redis version locally, tests can request a specific image and provision the required environment themselves. This approach helps:

- Test against real dependencies rather than relying solely on mocks.
- Pin image versions and configuration to reduce differences between local and CI.
- Create ephemeral environments with isolated data between runs.
- Test integration at real protocol boundaries.
- Collect container logs on startup or test failures.
- Automatically clean up resources when tests finish normally.

Testcontainers does not replace all test types. Unit tests should still generally use fakes or mocks when the goal is to test isolated logic. Testcontainers is appropriate when verifying real interactions with databases, brokers, caches, or protocol-specific services.

## 2. Core components and lifecycle

A test using Testcontainers typically involves the following components:

| Component | Role |
|---|---|
| Container image | Defines the software and filesystem to run, e.g., PostgreSQL or Redis |
| Container | An instance created from an image with a specific configuration |
| Exposed port | Container port mapped to the host so the test JVM can connect |
| Network | Private network allowing containers to communicate with one another via aliases |
| Wait strategy | Condition determining whether the service is ready from the test's perspective |
| Container lifecycle | When containers are created, started, reused, and stopped |
| Test fixture | Supplies endpoints, credentials, and configuration to the application/test |

Typical lifecycle:

```mermaid
flowchart TD
    A[Test starts] --> B[Resolve image and configuration]
    B --> C[Create container]
    C --> D[Start container]
    D --> E[Wait for readiness condition]
    E --> F{Dependency ready?}
    F -- No --> G[Timeout, collect logs, and report setup failure]
    F -- Yes --> H[Configure application/test]
    H --> I[Run integration test]
    I --> J[Collect report and evidence]
    J --> K[Stop container and network]
```

If startup or readiness fails, the test does not yet have valid conditions to evaluate business behavior. Reports should distinguish environment setup errors from assertion failures occurring after the dependency is ready.

## 3. Declaring Testcontainers dependencies

With Java and JUnit Jupiter, you typically need the JUnit integration module alongside the module matching the dependency to run. Use a BOM to synchronize Testcontainers module versions.

### 3.1. Maven

Example in `pom.xml`:

```xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.testcontainers</groupId>
            <artifactId>testcontainers-bom</artifactId>
            <version>${testcontainers.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>postgresql</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Declare the `testcontainers.version` property according to the project-approved version. If tests use Redis, Kafka, or another module, add the corresponding module per the pinned version's documentation. Do not mix Testcontainers modules across different versions.

### 3.2. Gradle

Example in `build.gradle`:

```groovy
dependencies {
    testImplementation platform("org.testcontainers:testcontainers-bom:${testcontainersVersion}")
    testImplementation "org.testcontainers:junit-jupiter"
    testImplementation "org.testcontainers:postgresql"
}
```

With Kotlin DSL, use `testImplementation(platform("..."))` and declare dependencies using Kotlin syntax. The BOM version should be managed in a version catalog or shared property so local and CI use the exact same configuration.

### 3.3. Runtime prerequisites

Testcontainers requires access to the Docker API or a compatible container runtime supported by the library version. On developer machines, Docker Desktop or Docker Engine typically provides this environment. In CI, the runner must have permission to access the daemon/socket or appropriate remote Docker configuration.

If no runtime is available, Testcontainers cannot create dependencies. The pipeline must report a clear setup failure and log the execution environment; never turn a Docker connection error into an application functional failure.

## 4. Starting PostgreSQL with JUnit Jupiter

The PostgreSQL module provides `PostgreSQLContainer`, allowing database configuration without manually managing fixed ports. Testcontainers maps the container port to an available host port; tests must read the JDBC URL from the container rather than assuming the database is always at `localhost:5432`.

Example with Spring Test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class UserRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>(DockerImageName.parse("postgres:16-alpine"))
            .withDatabaseName("app_test")
            .withUsername("test_user")
            .withPassword("test_password");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Test
    void savesAndReadsUser() {
        // Verify repository behavior through the configured application.
    }
}
```

The example assumes the project already uses Spring Test and configures the datasource via those properties. `@Testcontainers` activates the JUnit Jupiter extension; `@Container` marks containers managed by the extension. A `static` container starts once for the test class and stops after the class completes. JDBC URL, username, and password are obtained directly from the running instance.

Do not hardcode `jdbc:postgresql://localhost:5432/...` because host ports are normally dynamically mapped. Also avoid using the `latest` image tag; pin a specific version and consider digests when stricter reproducibility is required.

### 4.1. Static containers vs. instance containers

With the JUnit Jupiter extension:

- A `static @Container` field has a per-test-class lifecycle: started once before tests in the class and stopped after the class finishes.
- An instance `@Container` field has a per-test-method lifecycle: the container is created and stopped for each test.

Static containers reduce startup overhead when multiple tests in a class share a dependency. In return, data and state inside the container can persist across tests. Tests still need to reset data, use separate schemas, or create isolated fixtures to avoid order dependencies.

Instance containers increase isolation at the cost of repeated startup and seeding time. Choose the scope based on state risk, startup cost, and parallel execution needs.

If parallel execution is enabled, do not assume a shared container equals data safety. Check JUnit/Testcontainers version compatibility and how the extension manages lifecycles in the project configuration; also isolate schemas, keys, queues, and mutable resources per test or worker. When high concurrency is needed, consider managing containers via dedicated fixtures/extensions with clear ownership.

### 4.2. Using containers directly without Spring

If tests do not use Spring, read the endpoint from the container and establish connections directly:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.Statement;

import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
class DatabaseConnectionIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>(DockerImageName.parse("postgres:16-alpine"));

    @Test
    void acceptsSqlConnection() throws Exception {
        try (Connection connection = DriverManager.getConnection(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword());
             Statement statement = connection.createStatement();
             ResultSet result = statement.executeQuery("SELECT 1")) {

            assertTrue(result.next());
        }
    }
}
```

This example verifies basic connectivity and query execution. Real business tests should apply migrations, seed required data, and verify repository/service behavior across the boundaries used by the product.

## 5. Starting containers via the programmatic API

JUnit annotations are not always required. Containers can be managed via `start()` and `stop()` when resources must be created from runtime data, integrated into custom fixtures, or coordinated across multiple containers in one scope.

Example with Redis:

```java
import java.time.Duration;

import org.testcontainers.containers.GenericContainer;
import org.testcontainers.utility.DockerImageName;
import org.testcontainers.containers.wait.strategy.Wait;

class RedisFixtureExample {

    void runWithRedis() {
        try (GenericContainer<?> redis =
                new GenericContainer<>(DockerImageName.parse("redis:7.4-alpine"))
                    .withExposedPorts(6379)
                    .waitingFor(Wait.forListeningPort()
                        .withStartupTimeout(Duration.ofSeconds(45)))) {

            redis.start();

            String host = redis.getHost();
            Integer port = redis.getMappedPort(6379);
            // Configure the Redis client with the mapped host and port.
        }
    }
}
```

`withExposedPorts(6379)` requests mapping the internal port to the host. `getHost()` and `getMappedPort(6379)` return the address usable by the test process. `try`-with-resources ensures the container closes upon exiting the block, even if assertions or operations inside throw an exception.

When using the programmatic API with JUnit, place container creation and closing inside a dedicated fixture or extension. Avoid letting a JUnit extension manage the same container while also calling `stop()` manually in teardown, as dual lifecycle ownership can cause confusing errors.

## 6. Distinguishing `running` state from readiness

A container can be in the `running` state while the service inside is not yet ready. Startup occurs in stages:

1. **Container started:** the runtime created and started the container.
2. **Process started:** the primary process inside the container is running.
3. **Port listening:** the network port accepts TCP connections.
4. **Protocol ready:** the service responds according to its protocol—for example, a database accepts connections and queries.
5. **Application ready:** the service has loaded config, migrations, topics, indexes, or required dependencies to serve requests.

Tests must wait until the stage appropriate for their first operation. Waiting only for the container to be `running` or a port to be open may be insufficient.

For example, PostgreSQL opens its port while still initializing data. A message broker may accept TCP before creating topics or completing leader election. An HTTP service may return `200` on a liveness endpoint while its readiness endpoint still reports `503` because it has not connected to the database yet.

## 7. Using Wait Strategies

Testcontainers provides wait strategies to wait for a condition before treating a container as ready. Choose the strategy based on the dependency's contract.

| Wait strategy | Condition | When suitable |
|---|---|---|
| `Wait.forListeningPort()` | Exposed port accepts connections | Services with simple readiness or where tests check protocol readiness next |
| `Wait.forHttp(path)` | HTTP endpoint returns expected status | Services exposing a health/readiness endpoint |
| `Wait.forLogMessage(regex, count)` | Log output matches pattern a specified number of times | Images with stable, controlled startup log messages |
| `Wait.forHealthcheck()` | Container's Docker health check reports healthy | Images defining a reliable `HEALTHCHECK` |
| Custom wait strategy | Project-defined condition | Needing to check specific protocol or business states |

### 7.1. Waiting for a listening port

```java
new GenericContainer<>(DockerImageName.parse("redis:7.4-alpine"))
    .withExposedPorts(6379)
    .waitingFor(Wait.forListeningPort()
        .withStartupTimeout(Duration.ofSeconds(45)));
```

This wait strategy confirms TCP connectivity to the mapped port. It does not verify Redis can process commands or that data is loaded. After the port opens, the test can issue `PING` or a small operation to verify protocol readiness.

### 7.2. Waiting for an HTTP readiness endpoint

For an HTTP service image exposing `/health/ready`:

```java
new GenericContainer<>(DockerImageName.parse("acme/mock-service:1.4.2"))
    .withExposedPorts(8080)
    .waitingFor(Wait.forHttp("/health/ready")
        .forPort(8080)
        .forStatusCode(200)
        .forResponsePredicate(body -> body.contains("\"status\":\"UP\""))
        .withStartupTimeout(Duration.ofSeconds(90)));
```

Image `acme/mock-service:1.4.2` and the endpoint in the example are project placeholders. Replace them with the actual image and readiness contract. If the endpoint returns `200` before the dependency is truly ready, choose another endpoint or check underlying dependency states as well.

### 7.3. Waiting for a Docker health check

If the image defines `HEALTHCHECK` in its Dockerfile, you can wait for health status:

```java
new GenericContainer<>(DockerImageName.parse("acme/service:2.3.1"))
    .waitingFor(Wait.forHealthcheck()
        .withStartupTimeout(Duration.ofSeconds(90)));
```

The health check must check the exact condition tests need. A command that merely checks process existence is insufficient to prove the service is ready to process business operations. If the image lacks a health check or the daemon does not provide the required status, this strategy cannot replace other readiness evidence.

### 7.4. Waiting for a startup log message

You can wait for a stable log message:

```java
.waitingFor(Wait.forLogMessage(".*Application started.*\\n", 1)
    .withStartupTimeout(Duration.ofSeconds(60)))
```

Only rely on log messages when content and format are controlled. An `Application started` message does not necessarily prove the database, broker, or external API is ready. For services with a health endpoint, HTTP readiness generally expresses the condition more directly.

### 7.5. Customizing timeouts and polling

Timeouts must be long enough for CI environments without being so long that they hide startup failures. Startup timeouts and poll intervals can be tuned based on dependency characteristics, image behavior, and runner resources. Record timeouts in configuration so runs behave consistently.

Do not use a fixed `Thread.sleep()` instead of a readiness check. A sleep may be too short on a slow runner or waste time on a fast runner, and it never confirms the service is actually ready. Use a wait strategy with a bounded timeout and explicit error reporting.

## 8. Checking readiness at the protocol and business levels

Wait strategies are only part of readiness. Once the container is considered ready, the test should verify a minimal operation using the exact client or driver the application uses.

For databases:

- Open a connection using the container-provided JDBC URL.
- Confirm username/password and access permissions are valid.
- Run a simple query like `SELECT 1`.
- Check schema revision or migration history.
- Verify required tables, extensions, or indexes exist.

For message brokers:

- Verify the client can connect and authenticate.
- Create or verify required topics/queues.
- Send a test message and confirm a consumer receives it if the test objective requires an end-to-end flow.
- Check consumer group or partition readiness when relevant.

For caches:

- Send a `PING` command.
- Write and read back a key in a dedicated namespace.
- Verify TTL or serialization configuration if tests depend on it.

For HTTP services:

- Call the readiness endpoint.
- Check API version or contract.
- Invoke a safe smoke operation to confirm the dependency actually works.

There is no need to run full business workflows during readiness checks. Choose a small, repeatable operation with minimal side effects to verify minimum preconditions.

## 9. Connecting multiple containers with a Network

Some integration tests require multiple dependencies to communicate, such as an application connecting to PostgreSQL and Redis, or service A calling service B. Testcontainers supports creating networks and setting network aliases so containers address one another by stable names instead of dynamic IPs.

Example launching Redis and an application service on the same network:

```java
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.Network;
import org.testcontainers.utility.DockerImageName;
import org.testcontainers.containers.wait.strategy.Wait;
import java.time.Duration;

try (Network network = Network.newNetwork();
     GenericContainer<?> redis =
         new GenericContainer<>(DockerImageName.parse("redis:7.4-alpine"))
             .withNetwork(network)
             .withNetworkAliases("redis")
             .withExposedPorts(6379)
             .waitingFor(Wait.forListeningPort()
                 .withStartupTimeout(Duration.ofSeconds(45)));
     GenericContainer<?> app =
         new GenericContainer<>(DockerImageName.parse("acme/order-api:2.1.0"))
             .withNetwork(network)
             .withEnv("REDIS_HOST", "redis")
             .withEnv("REDIS_PORT", "6379")
             .withExposedPorts(8080)
             .waitingFor(Wait.forHttp("/health/ready")
                 .forPort(8080)
                 .forStatusCode(200)
                 .withStartupTimeout(Duration.ofSeconds(90)))) {

    redis.start();
    app.start();
    // Verify readiness of Redis and the API before running assertions.
}
```

The example uses an illustrative application image; in practice, configure wait strategies for both Redis and the API, and ensure the application waits for dependencies before serving requests. Container `app` accesses Redis via alias `redis` and internal port `6379`. Meanwhile, the test JVM on the host accesses the mapped port via `app.getHost()` and `app.getMappedPort(8080)`.

Do not use `getMappedPort()` to configure communication between two containers on the same network when they should use internal ports and aliases. Host-mapped ports are for processes outside the container network.

## 10. Configuring the application with dynamic endpoints

Never assume a container always runs at the same host or port. Retrieve the endpoint after the container starts and pass it to the application via properties, environment variables, or test fixtures.

With PostgreSQL:

```java
String jdbcUrl = postgres.getJdbcUrl();
String username = postgres.getUsername();
String password = postgres.getPassword();
```

With `GenericContainer`:

```java
String host = redis.getHost();
int port = redis.getMappedPort(6379);
```

If the application has already started before dependencies are ready, do not just update properties afterward and expect connection pools to reconfigure themselves. Ensure startup ordering and configuration are supplied before the application context or clients are constructed.

With Spring, `@DynamicPropertySource` can register dynamic properties before the context needs them. With other frameworks, use factories or equivalent test configuration. Avoid storing dynamic endpoints in static global state if multiple test runs can execute in the same JVM.

## 11. Managing lifecycle, data, and cleanup

Testcontainers can automatically stop containers managed by the JUnit extension or close containers via `try`-with-resources. Even so, stopping containers does not automatically handle all external data and side effects.

### 11.1. Choosing scope by cost and risk

- Per-test containers fit when high state isolation is needed and startup cost is acceptable.
- Per-class containers fit when multiple tests share a dependency and have reliable data resets.
- Singleton/per-suite containers can reduce startup cost, provided ownership and cleanup are clearly managed.
- External resources outside containers—such as buckets, sandbox accounts, or queues—need separate cleanup.

With shared containers, test data should be namespaced by Test Run ID, worker, or test case. If tests write to the same database, use separate schemas/databases, transactions, or isolated data fixtures aligned with the test goal.

### 11.2. Preventing reusable containers from leaking state

Testcontainers offers a reusable container feature for certain local development workflows, but it should not be the default in CI. Reuse can retain data and configuration from prior runs, causing tests to stop starting from a clean state. If a project enables reuse, explicitly restrict it to local development, define data reset procedures, and detect version drift.

### 11.3. Cleanup on test failure

The JUnit extension and `try`-with-resources clean up containers when tests end within their normal lifecycle. However, a killed runner or dropped connection can leave teardown incomplete. Rely on Testcontainers cleanup mechanisms, job time limits, and runner resource monitoring for leftover instances. Do not manually delete containers with unknown ownership.

If a container must be kept for investigation, enable retention intentionally in local environments or diagnostic pipelines with bounded lifetime and restricted access. Document how to reclaim it once finished.

## 12. Image management, versioning, and security

Images are part of the environment configuration. Using `latest` allows the same commit to run against different dependencies at different times. Pin specific tags or digests, update in a controlled manner, and record the actual image in test run metadata.

Practices to apply:

- Pull images from trusted registries using supported versions.
- Pin specific tags; use digests when exact image content identification is required.
- Verify CPU architecture compatibility between the runner and the image.
- Never put real passwords or production tokens into `withEnv()` or source code.
- Use test-only credentials, secret injection, or appropriate CI mechanisms.
- Limit exposed ports and network access to what is necessary.
- Do not mount sensitive host directories into containers unless tests require it.
- Apply security image updates through a controlled workflow and rerun relevant integration suites.

Credentials in examples such as `test_user` and `test_password` are strictly for ephemeral containers with synthetic data. Never reuse them in shared environments or production.

## 13. Running Testcontainers in CI/CD

The pipeline must have a container runtime ready before running tests. Depending on the CI provider, runners may access a local Docker daemon, a provisioned socket, or a remote Docker host. Exact configuration depends on the platform; do not assume all hosted runners work identically.

Before running the suite, the pipeline should:

1. Verify the Docker API/runtime is accessible.
2. Record runtime version and runner architecture.
3. Pull or cache pinned images.
4. Provision sufficient CPU, RAM, disk space, and network capacity.
5. Configure permissions allowing tests to create and stop containers.
6. Run tests with appropriate timeouts and collect reports.
7. Collect container logs when startup or readiness fails.
8. Confirm ephemeral containers/networks were cleaned up after the job.

If CI runs multiple workers in parallel, account for total container count and aggregate load. Starting too many containers simultaneously can slow databases, cause health-check timeouts, or trigger registry rate limits. Concurrency can be capped, images cached, or suites split by dependency group.

### 13.1. Diagnosing Docker errors in CI

Common failures include an unavailable Docker daemon, permission denied on the socket, image pull failures, disk exhaustion, out-of-memory conditions, DNS errors, or unstable networking. Classify these as infrastructure/setup failures if no test assertions executed.

Record runtime details, image references, container logs, startup exceptions, and the wait strategy used. Do not blindly raise timeouts; determine whether the dependency is genuinely slow to initialize or misconfigured.

## 14. Distinguishing dependency readiness from application readiness

A dependency can be healthy while the application is still not ready. For example, PostgreSQL accepts connections while the application has not yet run migrations; Redis responds to `PING` while the cache namespace is uninitialized; a broker is healthy while consumers have not subscribed to topics.

Consequently, two layers of checks may be needed:

- **Dependency readiness:** the container/service can serve the required protocol and configuration.
- **Application readiness:** the application has connected to dependencies, completed migrations/seeding, registered consumers, and can serve requests needed for tests.

If a test checks an end-to-end API, call the application's own readiness endpoint or a controlled smoke operation after dependencies are ready. Never treat the database health check alone as proof that the entire system is ready.

## 15. Common mistakes and how to avoid them

| Mistake | Consequence | Prevention |
|---|---|---|
| Using `latest` for container images | Results change over time | Pin tags or digests and log resolved images |
| Assuming a fixed port on the host | Tests connect to the wrong target or hit port conflicts | Use `getHost()` and `getMappedPort()` |
| Waiting only for container `running` | Tests start before the service is ready | Use protocol/health-based wait strategies |
| Using fixed `Thread.sleep()` | Unnecessarily slow or still racy on slow runners | Use bounded readiness conditions |
| Waiting only for an open port | TCP is open, but the DB/API cannot process requests yet | Perform protocol or application readiness checks |
| Using static containers without resetting data | Tests become order-dependent and suffer from leftover state | Reset fixtures, schemas, or namespaces per test |
| Using both an extension and manual `stop()` | Lifecycle conflict, teardown errors | Assign single ownership of container lifecycle |
| Sharing containers in parallel without isolation | Race conditions and cross-test data contamination | Separate schemas/keys/queues or cap concurrency |
| CI lacks Docker permissions | Tests fail before executing assertions | Verify runtime and permissions during setup |
| Not collecting container logs | Hard to investigate startup/readiness failures | Save container logs and metadata on failure |
| Uncontrolled container reuse in CI | Stale state from prior runs corrupts results | Avoid reuse by default; if enabled, enforce resets and ownership |

## 16. Workflow for provisioning a dependency with Testcontainers

1. **Identify the dependency.** Choose the real database, broker, cache, or service required by the integration test goal.
2. **Choose image and module.** Use a specialized module if available; pin compatible versions and architecture.
3. **Choose lifecycle.** Decide per-test, per-class, or another scope based on cost and mutable state.
4. **Configure the container.** Declare environment variables, ports, volumes, networks, test credentials, and required aliases.
5. **Select readiness strategy.** Wait on port, HTTP, health check, logs, or an appropriate custom condition.
6. **Verify protocol.** Run a minimal operation via the client/driver used by the application.
7. **Supply endpoint to the application.** Use dynamic host/port and configure before the application context initializes.
8. **Prepare data.** Run migrations, seeding, and separate namespaces per test run/worker.
9. **Execute tests.** Record Test Run ID, image version, non-sensitive endpoint metadata, and results.
10. **Collect evidence and clean up.** Save reports/logs, stop containers/networks, and handle external resources per owner.

## 17. Checklist before adopting Testcontainers in CI

- [ ] Identified the real dependency to verify and why mocks are insufficient for that part.
- [ ] Added the right Testcontainers modules with versions synchronized via BOM.
- [ ] Local/CI runners have a Docker-compatible runtime and required permissions.
- [ ] Images are pinned by tag/digest; `latest` is not used.
- [ ] Container scope matches startup cost and isolation needs.
- [ ] Ports are dynamically mapped and tests read endpoints from the container.
- [ ] Network aliases are used for container-to-container communication where appropriate.
- [ ] Wait strategies reflect actual dependency readiness.
- [ ] Bounded timeouts and sufficient logs exist to diagnose startup failures.
- [ ] Protocol or smoke checks run after containers report ready.
- [ ] The application initializes clients/contexts only after endpoints are supplied.
- [ ] Migrations and seeding finish before business tests begin.
- [ ] Data is isolated per test, worker, or test run as needed.
- [ ] Only one mechanism owns container start/stop.
- [ ] Cleanup and resource reclamation are handled when tests or runners fail.
- [ ] CI has adequate CPU, RAM, disk, network, and concurrency headroom for expected containers.
- [ ] Container logs, Test Run ID, image version, and reports are saved for traceability.
- [ ] No secrets or production data exist in image configs, logs, or artifacts.

Testcontainers allows integration tests to use real dependencies in environments that can be provisioned and torn down automatically. When images are pinned, lifecycles are clearly managed, and readiness is verified at the protocol or application level required, teams reduce reliance on shared environments and achieve more consistent test results between local runs and CI/CD.
