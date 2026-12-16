# Testcontainers for Provisioning Dependencies and Managing Environment Lifecycle

Reliability testing needs to reproduce the dependency conditions an application encounters in practice: databases, message brokers, caches, HTTP services, or network proxies. If a test uses shared dependencies, data and environment state can drift across runs; if it only mocks dependencies, the test cannot verify real protocols, connections, timeouts, transactions, or recovery behavior.

**Testcontainers for Java** provides a way to launch Docker containers directly within tests, connect the application to those dependencies, wait until they are ready, and then stop and clean up resources after testing. Each run can create an isolated environment with image versions and configurations declared in code. This enables teams to verify application behavior when dependencies start, stop, recover, or change state.

Testcontainers helps control test environment lifecycles; it does not by itself prove that production has equivalent reliability. Representativeness depends on images, configuration, topology, data, and fault-injection methods. A single database container does not fully simulate a database cluster with replication, failover, and fencing. Clearly distinguish what is verified inside containers from what still needs testing in integration or staging environments.

## 1. The Role of Testcontainers in Reliability Testing

Testcontainers is well suited when real dependencies are needed in an automated test without requiring every developer to manually install and maintain those services locally.

Commonly used dependencies include:

- Databases such as PostgreSQL, MySQL, or other engines with suitable images.
- Message brokers such as Kafka or RabbitMQ.
- Caches such as Redis.
- Stubbed HTTP services or real services that can run in containers.
- Proxies for observing or injecting network faults between the application and dependencies.
- Supporting services such as object storage, identity providers, or search engines.

In a reliability testing module, Testcontainers can help verify:

- The application starts testing only after dependencies are genuinely ready.
- Connection pools handle database stops and invalidated stale connections properly.
- Retries, timeouts, and circuit breakers respond according to policy.
- Messages are published and consumed properly when the broker restarts or connections are interrupted.
- Cache misses, evictions, and rebuilds do not corrupt data.
- Cleanup and teardown tasks leave no residual state that affects subsequent runs.
- Tests are repeatable with the same images, configurations, and input data.

Mocks remain useful for unit tests and testing rare logic branches. Containerized dependencies add an integration verification layer against real service protocols and behaviors.

## 2. Lifecycle Model of a Dependency Container

A test using Testcontainers typically follows these steps:

1. **Declare the image:** choose a specific image and version.
2. **Configure the container:** ports, environment variables, volumes, networks, commands, and required limits.
3. **Start:** Docker creates and starts the container.
4. **Wait for readiness:** the test waits for a condition proving the service can accept required operations.
5. **Configure the application:** retrieve the actual host and mapped port, then pass the endpoint to the client or application.
6. **Execute the test:** seed data, send requests, generate load or inject faults, and collect evidence.
7. **Clean up:** close the application/clients, stop containers, and release temporary networks or volumes.

This lifecycle must be ordered. If the application connects before the dependency is ready, tests may fail intermittently. If the container stops before in-flight requests finish, teardown errors may be mistaken for product defects.

### Container lifetime and test lifetime

With JUnit 5, Testcontainers provides an extension to manage containers annotated with `@Container` inside a class annotated with `@Testcontainers`.

- Containers declared `static` are typically started once for the test class and stopped after the class finishes.
- Containers declared as instance fields are typically started and stopped per test method.

This choice affects speed, isolation, and data state. Sharing a container across a class is faster, but tests must clean up their own data and must not depend on execution order. Using a container per test provides stronger isolation at the cost of increased time and Docker resource usage.

Do not choose lifetime solely to make tests run fast. If a test verifies restarts, migrations, or cache state, clearly define which parts of state are preserved across steps and which must be created fresh.

## 3. Declaring Dependencies with Pinned Image Versions

Pin images by specific version tags or controlled digests. Avoid `latest`, because image contents can change between runs without any change in test code.

Example using a PostgreSQL container:

```java
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.utility.DockerImageName;

class DatabaseReliabilityTest {
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>(
            DockerImageName.parse("postgres:16-alpine")
        )
        .withDatabaseName("reliability_test")
        .withUsername("test_user")
        .withPassword("test_password");
}
```

The example above only declares the image and initialization details. In a real project, image versions, credentials, and configurations must match the dependencies supported by the application. Do not put production credentials into tests; use test data with no access to real systems.

With specialized Testcontainers modules, you can use container types that already encapsulate configuration for a given dependency. When no specialized module exists, `GenericContainer` lets you declare images and ports manually. Prefer readable, inspectable, and reusable configurations over long, hard-to-maintain custom Docker commands.

## 4. JUnit 5 Example

The following snippet illustrates a container managed by the test class lifecycle:

```java
import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.utility.DockerImageName;

import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
class DatabaseConnectionTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>(
            DockerImageName.parse("postgres:16-alpine")
        );

    @Test
    void databaseAcceptsAConnection() throws Exception {
        try (var connection = java.sql.DriverManager.getConnection(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword())) {
            assertTrue(connection.isValid(2));
        }
    }
}
```

The Testcontainers extension starts the container before tests run and stops it according to the chosen lifetime. This example only verifies a basic JDBC connection. For reliability testing, extend it to real queries, transactions, timeouts, connection failures, data integrity, and recovery.

If managing the lifecycle manually, call `start()` and `stop()` in `try`/`finally` or use an appropriate resource management structure. Ensure `stop()` is called even when assertions or setup fail. Do not leave containers lingering across test runs, as they can occupy ports, consume memory, or hold stale data.

## 5. Retrieving Dynamic Endpoints Without Hardcoding Host Ports

Testcontainers typically maps ports inside the container to an available port on the host. Tests should retrieve the endpoint from the running container:

```java
String host = postgres.getHost();
Integer port = postgres.getMappedPort(5432);
String jdbcUrl = "jdbc:postgresql://" + host + ":" + port
    + "/" + postgres.getDatabaseName();
```

Do not assume the dependency is always at `localhost:5432`. Docker may choose a different host port to avoid conflicts or when running in CI environments with distinct network setups. Using the host and mapped port provided by Testcontainers helps tests run reliably on developer machines and CI.

When the application runs inside another container on the same Docker network, it typically connects via the dependency's network alias and internal port rather than the mapped host port. Distinguish clearly:

- Tests running on the host JVM: use `getHost()` and `getMappedPort(...)`.
- Applications running inside the Docker network: use the alias and container port.

Wrong endpoints are a common cause of tests passing on one machine and failing in CI.

## 6. Readiness: A Running Container Does Not Mean the Dependency Is Ready

Container `running` status only indicates the container process exists. A database may still be recovering, a broker may not have created metadata yet, or an HTTP service may still be loading configuration. Tests need an appropriate wait strategy.

Common wait strategies include:

- **Listening port:** the port is open and accepting TCP connections.
- **HTTP response:** a health endpoint returns the expected status.
- **Log message:** logs contain a message indicating the application completed startup.
- **Health check:** the container's health status meets the configured condition.
- **Custom wait:** an operation or script verifying the required capability.

Example waiting for an HTTP endpoint:

```java
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.utility.DockerImageName;

GenericContainer<?> service =
    new GenericContainer<>(
        DockerImageName.parse("example-service:1.4.2")
    )
    .withExposedPorts(8080)
    .waitingFor(
        Wait.forHttp("/health")
            .forStatusCode(200)
    );
```

If the application needs database writes, an open TCP port or a process-only health endpoint may be insufficient. Use a probe that tests the required capability: connecting with application credentials, running a representative query, or executing a test operation that can roll back.

Set a finite startup timeout and provide sufficiently detailed error messages. When a wait times out, inspect container logs, exit codes, health status, and configuration. Do not increase timeouts indefinitely to mask startup failures.

## 7. Provisioning Multiple Dependencies in One Environment

A business flow may require a database, a broker, and a cache running together. You can create each container and start them in the proper sequence. Example:

```java
Network network = Network.newNetwork();

GenericContainer<?> redis =
    new GenericContainer<>(DockerImageName.parse("redis:7-alpine"))
        .withNetwork(network)
        .withNetworkAliases("cache")
        .withExposedPorts(6379);

PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>(
        DockerImageName.parse("postgres:16-alpine")
    )
    .withNetwork(network)
    .withNetworkAliases("database");

redis.start();
postgres.start();
```

In this example, the containers share a network and have aliases so other containers can reach them by stable names. In a complete test, close both containers and the network during teardown; this example focuses only on connection configuration.

When the application also runs in a container, attach it to the same network. Application config can then reference `database:5432` or `cache:6379`. If the application runs on the host JVM, use mapped ports instead of internal aliases.

Startup order should reflect the dependency graph. A service should only be started or marked ready once its essential dependencies are ready. If multiple containers are independent, they can be started in parallel to save time, provided they do not depend on each other during startup.

## 8. Configuring Initial Data and Repeatability

Reliable tests must know the exact data state before execution. Approaches include:

- Scripts initializing schema and minimal seed data.
- Migrations run identically to the application's workflow.
- Fixtures loaded with stable IDs.
- Transaction rollbacks for tests that do not need persisted state.
- Isolated databases or namespaces per test.

For a PostgreSQL container, initialization scripts can be configured via the appropriate module API, or migrations can be run using the application's own tool. Avoid maintaining two separate schemas between test and production.

Test data should have these characteristics:

- Creatable from scratch without relying on pre-existing machine state.
- Containing values and states sufficient to verify integrity.
- Containing no real sensitive data.
- Cleanable or isolated by database/schema/tenant.
- Identifiable by Run ID or fixture ID for reconciliation.

If tests share a container across multiple methods, reset data before each test or ensure tests are independent. Do not depend on JUnit execution order; running a single test in isolation or running in parallel must not alter the outcome.

## 9. Testing Dependency Timeouts and Startup Failures

Testcontainers helps construct slow or unavailable dependency scenarios by configuring startup, readiness, and service behavior within the test environment.

Scenarios:

- Image cannot be pulled or fails to start.
- Service process runs, but readiness is never reached.
- Database recovery takes longer than the startup timeout.
- Dependency accepts TCP connections but rejects authentication.
- Dependency is ready, but queries or publishes time out.
- A container exits mid-test.

Each scenario should verify that the application distinguishes test environment failures from business errors. If a container cannot start because the Docker daemon lacks resources, the test may be blocked or an infrastructure failure. If the container is ready but the application handles a timeout improperly against criteria, that is a product defect.

## 10. Testing Disconnections and Recovery

With a database or broker, you can spin up dependency containers and test application behavior when connections are interrupted. Sample workflow:

1. Start the dependency and application.
2. Establish an active connection pool or session.
3. Send several read/write requests and record a baseline.
4. Induce a controlled failure by stopping the dependency or blocking the network path via a proxy.
5. Verify the client receives errors within a bounded timeout, evicts broken connections, and does not hang requests indefinitely.
6. Restore the dependency or network path.
7. Keep the application process running to verify reconnection, rather than restarting the app and wiping old client state.
8. Verify new requests succeed, the pool is re-established, and the circuit breaker closes per conditions.
9. Reconcile requests with unknown outcomes to detect lost or duplicate data.

If testing database state across a restart, distinguish restarting a container from creating a new container. With a new container, endpoints and mapped ports may change; the application must pick up the new endpoint through the mechanism under test. If the goal is preserving data across restarts, configure appropriate volumes and explicitly verify which data must survive.

Do not assume calling `stop()` then `start()` on the same container object simulates every kind of production restart. Exact behavior depends on the library version and how containers are managed. For tests requiring guaranteed fresh state, explicitly define container recreation, volume retention/deletion, and endpoint updates.

## 11. Using a Proxy to Test Network Faults

A dependency container may stay healthy, yet the connection path from the application to the dependency can still suffer faults. A proxy such as Toxiproxy can be run via Testcontainers to inject latency, drop connections, or throttle bandwidth between the two sides.

Scenarios that can be tested:

- Adding latency and jitter to verify timeouts.
- Resetting or severing open connections to test stale connection handling.
- Limiting bandwidth to observe backpressure and throughput.
- Creating a disconnect window followed by restoration to measure reconnection.
- Injecting faults on only one dependency path while other paths remain healthy.

When using a proxy, the application must connect through the proxy rather than directly to the dependency. If the test accidentally uses the direct endpoint, fault injection will not affect requests and can produce a false pass.

Every fault needs a target, duration, intensity, stop condition, and removal step. After the test, verify the proxy has cleared its fault configuration and normal connectivity is restored. Never leave lingering faults that could affect subsequent tests.

## 12. Managing Teardown and Cleanup

Teardown is part of repeatability. If temporary containers, networks, or volumes linger, subsequent runs may suffer port conflicts, read stale data, or consume unexpected resources.

Cleanup order should account for dependencies:

1. Stop generating new requests and wait for in-flight requests to complete or cancel per deadline.
2. Close application clients, connection pools, and executors.
3. Stop the application container if the test runs the app in a container.
4. Stop dependencies in a safe order.
5. Close networks and delete temporary volumes owned by the test.
6. Collect logs, exit codes, and required evidence before resources are deleted.

Testcontainers typically uses Resource Reaper (Ryuk) to help clean up labeled resources after tests finish. However, teams must still explicitly manage custom-created resources, volumes, networks, and external processes. Do not rely on background reaping to skip ordered teardown.

If a test fails, preserve container logs and state before cleaning up. A debug mode retaining resources can be provided for local development, while normal CI runs need deterministic cleanup to prevent leaks.

## 13. Parallel Tests and Resource Isolation

Running tests in parallel reduces pipeline duration, but can cause conflicts if tests share containers, databases, or keys.

Mitigations:

- Use separate containers or databases/schemas per test/class when needed.
- Use dynamically mapped host ports provided by Testcontainers.
- Use distinct network aliases and resource names per environment.
- Avoid fixed queue, topic, table, or cache key names across parallel tests if they could overwrite one another.
- Cap total container counts to prevent exhausting Docker host CPU, memory, or disk.
- Record Run IDs to correlate logs and data per test.
- Never let one test stop a container that another test is using.

A shared `static` container in a JUnit class can be appropriate if tests reset data and do not run concurrently over the same state. If parallel execution is enabled, verify thread safety and isolation; do not assume the extension automatically isolates data across tests.

## 14. Images, Resources, and CI Stability

Test results can shift due to updated images, scarce Docker resources, or differences between CI and developer environments. To reduce variance:

- Pin image versions or digests.
- Use configurations close to the dependencies supported by the application.
- Set time limits for startup, test execution, and shutdown.
- Collect container logs when readiness or assertions fail.
- Monitor disk, memory, CPU, and concurrent container counts.
- Use ephemeral volumes; do not depend on leftover data from prior runs.
- Separate Docker daemon/image-pull failures from application failures.
- Fix timezones, locales, and influential environment parameters.

Do not arbitrarily increase wait times whenever CI slows down. Determine whether the container spends time pulling images, starting the process, waiting on readiness, running migrations, or handling test requests. Timeouts should have a sound basis and remain finite so real failures are caught.

## 15. Example: Testing a Database Dependency with Testcontainers

An integration test can verify that the application creates schema and executes transactions against a database container:

```java
@Testcontainers
class OrderRepositoryReliabilityTest {

    @Container
    static final PostgreSQLContainer<?> database =
        new PostgreSQLContainer<>(
            DockerImageName.parse("postgres:16-alpine")
        );

    @Test
    void committedOrderCanBeReadBack() throws Exception {
        var dataSource = createDataSource(
            database.getJdbcUrl(),
            database.getUsername(),
            database.getPassword()
        );

        try (var connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            insertOrder(connection, "order-test-001");
            connection.commit();
        }

        try (var connection = dataSource.getConnection()) {
            assertTrue(orderExists(connection, "order-test-001"));
        }
    }
}
```

`createDataSource`, `insertOrder`, and `orderExists` represent application code, not Testcontainers APIs. Real tests need migrations and repeatable fixtures, plus data cleanup or dedicated databases/schemas to avoid affecting other tests.

To extend this to reliability testing, create a connection pool instead of opening direct connections, induce a controlled outage, keep the application running through the outage, and verify that the pool self-recovers without lost or duplicate transactions.

## 16. Example: Testing a Broker and Message Processing

For a message broker, tests should verify not only that the container starts, but also that topics/queues, permissions, producers, and consumers behave according to contract:

1. Start the broker container with a pinned version configuration.
2. Wait for readiness appropriate to the broker protocol.
3. Create the topic or queue via the fixture.
4. Publish messages with unique IDs.
5. Verify the consumer receives and processes them properly.
6. Induce a connection interruption during publishing/consuming.
7. Restore the broker and check retries, redelivery, acknowledgements, and offsets.
8. Reconcile sent, processed, pending, and dead-letter message counts.

If the producer loses its connection after the broker receives a message but before receiving the acknowledgement, the publish outcome may be unknown on the client. Handlers must be idempotent or have deduplication mechanisms so redelivered messages do not produce duplicate business effects.

## 17. Limitations of Using Containers as a Production Model

Containerized dependencies provide a reproducible environment, but do not automatically represent production systems in full:

- A single database container is not equivalent to a multi-zone cluster with replication, quorum, and failover.
- Local container storage does not reflect all characteristics of network volumes or managed storage.
- Bridge networking does not fully reproduce DNS, service meshes, firewalls, and cross-zone latency.
- Docker resources in CI may differ from production CPU, memory, and disk.
- A single broker does not represent partition reassignment or quorum loss.
- Default images may use different security and durability settings than production.
- Tests running for a few minutes do not prove long-term behavior or rare periodic failures.

Use Testcontainers for repeatable integration checks, then supplement with tests on staging or specialized environments for properties requiring near-production topology, load, and failure domains. Reports should state the simulated scope and uncovered limitations.

## 18. Dependency Lifecycle Test Matrix

| Scenario | How to Reproduce with Containers | Expected Evidence |
| --- | --- | --- |
| Slow startup | Use appropriate wait conditions and startup timeouts | Application does not connect before readiness; timeout includes diagnostics |
| Dependency fails to start | Use invalid image/config in a controlled test | Test classifies environment error and does not hang indefinitely |
| Database restart | Stop/recreate dependency per defined scenario | Client evicts stale connections and reconnects to the right endpoint |
| Network latency | Place proxy between application and dependency | Timeouts, retries, and latency reflect the fault profile |
| Network partition | Sever proxy path for a defined duration | Requests are time-bounded; recovery occurs after reopening |
| Broker redelivery | Interrupt connection around acknowledgement time | Messages reprocessed safely without duplicate effects |
| Cache cold start | Start an empty cache | Bounded warm-up/refill without overloading the source of truth |
| Parallel tests | Run multiple tests concurrently | Ports, namespaces, and data do not collide |
| Mid-test failure | Intentionally fail an assertion or setup | Containers, networks, and volumes are cleaned up properly |
| Image drift | Run pinned image versions in pipeline | Results trace back to exact image and configuration |

Each scenario should record image version, container configuration, Run ID, load, fault profile, timestamps, and evidence sources. Do not use a test that only checks whether a container is running to conclude the dependency is ready for business operations.

## 19. Evidence and Diagnostics

A test report using Testcontainers should record:

- Testcontainers, JUnit, and Java runtime versions.
- Docker image tag/digest and container configuration.
- Container name/ID mapped to the Run ID if needed for traceability.
- Startup time, readiness result, wait strategy, and timeouts.
- Host/mapped port or network alias used.
- Fixture data, migration version, and initial state.
- Stdout/stderr logs, exit code, and health status when a test fails.
- Fault injection time, target, intensity, and removal time.
- Request, query, transaction, message, and reconciliation results.
- Cleanup outcome, remaining resources, and root cause if teardown failed.

Application metrics and logs should carry the test/run ID in an appropriate format. Do not record passwords, tokens, or sensitive data in container logs or reports. For metrics, use bounded-cardinality labels; unique IDs belong in logs or traces.

When a test fails, classify the cause:

- Docker daemon or image pull unavailable.
- Container process failed to start.
- Readiness condition not met.
- Application used the wrong host/port or network.
- Dependency rejected authentication or operations.
- Application violated timeouts, retries, data invariants, or SLIs.
- Cleanup failed and leaked resources.

Proper classification prevents reporting test infrastructure failures as product defects or dismissing application bugs under the generic label of flaky tests.

## 20. Testcontainers Usage Checklist

- [ ] Dependency images are pinned by controlled version or digest.
- [ ] Containers have deterministic configuration and initial data.
- [ ] Readiness strategy verifies the exact capability the application needs.
- [ ] Startup, connect, query, and shutdown timeouts are all finite.
- [ ] Application uses the host/mapped port or network alias appropriate for its environment.
- [ ] Container lifetime matches the test's isolation level.
- [ ] Data and namespaces do not depend on execution order or prior runs.
- [ ] Outage tests keep the application running when verifying client self-recovery.
- [ ] Fault injection acts on the exact connection path the application uses.
- [ ] Retries, timeouts, circuit breakers, and idempotency are verified.
- [ ] Parallel tests do not conflict on ports, networks, volumes, or data.
- [ ] Teardown closes clients before dependencies and cleans up temporary resources.
- [ ] Logs, image versions, Run ID, and evidence are preserved on failure.
- [ ] Reports clearly note limitations of container topology relative to production.

Testcontainers brings real dependencies into the Java testing lifecycle in a repeatable and manageable way. When images, readiness, endpoints, data, faults, and cleanup are controlled, teams can test connection handling, timeouts, retries, recovery, and data integrity in depth. Results remain valid only within the simulated environment scope; risks tied to production topology still require verification in appropriate environments.
