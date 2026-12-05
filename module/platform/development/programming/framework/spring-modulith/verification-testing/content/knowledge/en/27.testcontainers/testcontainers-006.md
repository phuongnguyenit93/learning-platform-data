# Wait Strategies and Dependency Readiness Timing

## 1. Pinpointing When "Ready" Happens Before Module Testing

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, testing aims to protect module boundaries using `ApplicationModules` and dependency rules, while using `@ApplicationModuleTest`, event testing, database testing, and integration checks to prevent regressions in CI.

With Testcontainers, **a created or running container does not mean the dependency is ready enough for a specific test**.

For example, a newly started PostgreSQL instance may be in Docker `running` state while not yet accepting JDBC connections from the JUnit process. A Kafka broker may have its TCP port open before topics are declared or consumers are assigned partitions. A REST service may bind port `8080` before finishing cache initialization, migrations, or upstream dependency wiring.

The topic **"Wait Strategies and Dependency Readiness Timing"** therefore answers two distinct questions:

1. **Which signal must Testcontainers wait for before returning from `container.start()`?**
2. **Which condition must JUnit/Spring Modulith wait for before concluding the business flow succeeded?**

> **Principle:** pick a completion signal at the **right layer**. Testcontainers waits for *usable infrastructure*; Spring Boot bootstrapping and migrations prepare the *application*; `Scenario` or integration assertions wait for *business outcomes*.

Never use `Thread.sleep(...)` as proof of readiness.

## 2. Six Milestones: Do Not Conflate Them

| Milestone | Signal | Verifiable By | What Is Still Not Guaranteed |
| --- | --- | --- | --- |
| **T0 — Container created** | Docker creates the container | Container ID/logs | Process is running |
| **T1 — Process running** | Docker state `running` | `StartupCheckStrategy` | Service opened a port |
| **T2 — Network listening** | Port mapped and open | `Wait.forListeningPort()` | Service handles valid requests/queries |
| **T3 — Protocol ready** | HTTP 200, Redis PONG, JDBC query... | HTTP/log/healthcheck wait or client probe | Business schema/topics/consumers ready |
| **T4 — Application initialized** | Spring beans, migrations, topics/bindings, consumer assignment | Spring bootstrap + per-dependency assertions | Business event processed |
| **T5 — Business completed** | Committed DB `READY`, output event, broker record with matching ID | `Scenario` or state-based Awaitility | Side effects outside the contract |

```mermaid
flowchart LR
    A["Docker created"] --> B["RUNNING"]
    B --> C["Port listening"]
    C --> D["Service/protocol ready"]
    D --> E["Schema/topic/client initialized"]
    E --> F["Business event/state complete"]
    G["StartupCheckStrategy"] -.-> B
    H["WaitStrategy"] -.-> D
    I["Spring bootstrap + migration"] -.-> E
    J["Scenario / broker assertion"] -.-> F
```

**Which layer belongs to `container.start()`?** Typically T2 or T3. **Which layer belongs to module tests?** T4 and especially T5. Never try to use a container startup log line in place of a post-stimulus business assertion.

### Example Symptoms

- `Connection refused` after `start()`: the port may not truly be reachable from the JVM or the container already stopped.
- `relation "shipments" does not exist`: PostgreSQL may be ready while migrations/schema are missing or misconfigured.
- Kafka producer sends successfully yet the test consumer times out: the broker may be ready while the consumer lacks partition assignment.
- `Scenario` times out even though DB queries work: the listener may not be bootstrapped, source transaction uncommitted, predicate wrong, or async task failing.

## 3. Distinguishing `WaitStrategy` from `StartupCheckStrategy`

Testcontainers documentation draws a clear line:

| API | Question | Suitable Scenario |
| --- | --- | --- |
| `WaitStrategy` via `waitingFor(...)` | "Is the process inside the container **usable yet**?" | Waiting for a port, HTTP endpoint, Docker HEALTHCHECK, log line, or combined signals |
| `StartupCheckStrategy` via `withStartupCheckStrategy(...)` | "Has the container **reached its expected running state**?" | Long-lived daemon or one-shot job exiting with code 0 |
| `withStartupTimeout(...)` on a wait strategy | "**How long at most** to wait for the readiness signal?" | Bounding dependency startup duration |
| `Scenario.andWaitAtMost(...)` | "**After the stimulus**, does the business outcome appear before the deadline?" | Waiting for application module events/state |

According to Testcontainers documentation, `GenericContainer` normally waits for **the first mapped port** to begin listening, with a default timeout around **60 seconds**. This is a basic network check—**not** certification that the service is fully operational.

```java
GenericContainer<?> server =
        new GenericContainer<>(DockerImageName.parse("nginx:1.27-alpine"))
                .withExposedPorts(80);
```

When no other `waitingFor(...)` is set, Testcontainers uses its default readiness check. The snippet above is container configuration only and requires importing `org.testcontainers.containers.GenericContainer` and `org.testcontainers.utility.DockerImageName`.

**Do not use** `new OneShotStartupCheckStrategy()` for PostgreSQL/Kafka daemons: they must **keep running**, not exit 0 and terminate.

## 4. When Is `Wait.forListeningPort()` Sufficient?

`Wait.forListeningPort()` is useful when a service only needs to accept TCP connections or when dedicated protocol verification happens at the test layer.

```java
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.utility.DockerImageName;

GenericContainer<?> redis =
        new GenericContainer<>(DockerImageName.parse("redis:7.4-alpine"))
                .withExposedPorts(6379)
                .waitingFor(Wait.forListeningPort()
                        .withStartupTimeout(Duration.ofSeconds(60)));
```

`Duration` above is `java.time.Duration`. This is a short illustrative snippet; if the test requires executing Redis commands, add a `PING` probe after the container starts.

### Limits of Port Waits

An open port may simply reflect a bound socket while:

- The server has not finished loading configuration;
- The database is in recovery or not yet accepting transactions;
- An HTTP service has not finished warming initial caches;
- A Kafka broker has not created topics yet;
- A consumer has not joined its group;
- Migrations are still running in another process.

**Common mistake:** raising `withStartupTimeout` from 60 to 180 seconds and assuming a port wait will verify any of the conditions above. Extending the timeout **does not change the definition of readiness**.

## 5. HTTP Wait: A Real Endpoint Check

For HTTP services, `Wait.forHttp(path)` is usually more meaningful than an open port because it calls an endpoint and checks the status code. **Standalone, runnable** JUnit 5 example with Nginx:

```java
package com.acme.testing;

import static org.assertj.core.api.Assertions.assertThat;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class HttpWaitStrategyTests {

    @Container
    static final GenericContainer<?> nginx =
            new GenericContainer<>(
                    DockerImageName.parse("nginx:1.27-alpine"))
                    .withExposedPorts(80)
                    .waitingFor(
                            Wait.forHttp("/")
                                    .forStatusCode(200)
                                    .withStartupTimeout(
                                            Duration.ofSeconds(90)));

    @Test
    void readyMeansHttpEndpointAnswers() throws Exception {
        String url = "http://" + nginx.getHost()
                + ":" + nginx.getMappedPort(80) + "/";

        var request = HttpRequest.newBuilder(URI.create(url))
                .GET()
                .build();

        var response = HttpClient.newHttpClient().send(
                request, HttpResponse.BodyHandlers.ofString());

        assertThat(response.statusCode()).isEqualTo(200);
    }
}
```

**Breakdown:**

1. `@Container static`: the JUnit extension starts the container before test methods and stops it after the class.
2. `withExposedPorts(80)`: Testcontainers maps the container port to a dynamic host port.
3. `Wait.forHttp("/")`: performs an HTTP check against `/`.
4. `forStatusCode(200)`: considers only HTTP 200 as ready.
5. `withStartupTimeout(Duration.ofSeconds(90))`: caps waiting at T3; **does not force the container to sleep 90 seconds**.
6. The test executes a real request proving the HTTP endpoint is reachable from the JVM.

**When should you use `Wait.forHttp("/actuator/health/readiness")`?** When **the image actually serves that endpoint** and the endpoint reflects the required dependencies. That is not a default Nginx endpoint; do not blindly copy Actuator paths into an Nginx example.

### Multiple Status Codes and TLS

Testcontainers supports:

```java
Wait.forHttp("/")
        .forStatusCode(200)
        .forStatusCode(301);
```

And:

```java
Wait.forHttp("/health")
        .usingTls();
```

Only accept `401`/`302` when that is an intentional readiness contract. Accepting arbitrary status codes can mark an app **ready while it is actually broken**.

## 6. Log Wait: Useful, Yet Log Lines Are Not Always Durable Readiness

`Wait.forLogMessage(regex, times)` fits images with stable startup logs, such as Redis announcing "Ready to accept connections."

```java
package com.acme.testing;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class RedisLogReadinessTests {

    @Container
    static final GenericContainer<?> redis =
            new GenericContainer<>(DockerImageName.parse("redis:7.4-alpine"))
                    .withExposedPorts(6379)
                    .waitingFor(
                            Wait.forLogMessage(
                                    ".*Ready to accept connections.*\\n", 1)
                                    .withStartupTimeout(
                                            Duration.ofSeconds(75)));

    @Test
    void redisCanActuallyRespondToPing() throws Exception {
        var result = redis.execInContainer("redis-cli", "ping");

        assertThat(result.getExitCode()).isZero();
        assertThat(result.getStdout().trim()).isEqualTo("PONG");
    }
}
```

These are two distinct verification layers:

- `Wait.forLogMessage(...)` waits for the startup announcement.
- `redis-cli ping` confirms **a meaningful protocol operation** succeeds.

### Pitfalls of Log Waits

- Overly broad regexes like `".*started.*"` can match unrelated lines.
- Log formats change across image upgrades or log levels.
- Wrong `times` count causes timeouts even when the service is ready; some images log "ready" more than once during init/restart cycles.
- Logs may say "started" while the listener socket or host networking still isn't accepting requests.
- Missing `\\n` or improper escaping in Java strings can prevent patterns from matching.

**Recommendation:** use log waits when the log message is a stable image startup contract; whenever JVM reachability must be guaranteed, add a protocol probe or pick a stronger wait strategy.

## 7. Docker HEALTHCHECK: When the Image Defines "Healthy"

When an image provides a reliable **Docker HEALTHCHECK**, Testcontainers offers:

```java
GenericContainer<?> service =
        new GenericContainer<>(
                DockerImageName.parse("my-company/my-service:1.0"))
                .withExposedPorts(8080)
                .waitingFor(Wait.forHealthcheck()
                        .withStartupTimeout(Duration.ofSeconds(120)));
```

This is a **configuration pattern for your project's own image**, not a public registry sample image. Prerequisite: the image/container actually defines a Docker healthcheck capable of transitioning to `healthy`.

Illustrative Dockerfile concept:

```dockerfile
HEALTHCHECK --interval=5s --timeout=2s --retries=12 \
  CMD wget -q -O /dev/null http://localhost:8080/actuator/health/readiness || exit 1
```

This Dockerfile assumes the image includes `wget` and the application exposes the Actuator readiness endpoint. If either assumption fails, the healthcheck fails even while the process runs.

**Distinguish clearly:**

- `Wait.forHealthcheck()` reads the **Docker health status**.
- `Wait.forHttp(...)` sends HTTP requests directly to an endpoint.
- Spring Boot Actuator `/actuator/health/readiness` is an **application HTTP endpoint**; it does not automatically become a Docker HEALTHCHECK unless the Dockerfile/container declares one.

A loose healthcheck like `ps -ef | grep java` does not prove the application can use its database or broker.

## 8. Combining Multiple Readiness Signals with `WaitAllStrategy`

Some systems require both an **open port** and an **application signal**. `WaitAllStrategy` combines multiple wait strategies:

```java
import java.time.Duration;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.containers.wait.strategy.WaitAllStrategy;
import org.testcontainers.utility.DockerImageName;

GenericContainer<?> nginx =
        new GenericContainer<>(DockerImageName.parse("nginx:1.27-alpine"))
                .withExposedPorts(80)
                .waitingFor(
                        new WaitAllStrategy()
                                .withStrategy(Wait.forListeningPort())
                                .withStrategy(
                                        Wait.forHttp("/")
                                                .forStatusCode(200))
                                .withStartupTimeout(
                                        Duration.ofSeconds(90)));
```

**When is combining worthwhile?**

- An HTTP check returns the right status, yet another port/service also needs confirmation.
- A log signal reports init finished, yet an endpoint must also respond.
- An application exposes both a health endpoint and a secondary listener port.

**Avoid overuse:** with Nginx here, HTTP 200 is normally sufficient on its own, so adding the port strategy is mostly illustrative. Stacking redundant wait conditions hurts maintainability if one condition isn't part of the service's contract.

Specifically, `WaitAllStrategy` has multiple timeout modes depending on API version. Do not assume inner strategy timeouts automatically add up to an exact total deadline; measure when needed and set an **explicit upper bound**.

## 9. Startup Strategy for Daemons vs. One-Shot Jobs

By default, Testcontainers checks that a container **is running and has not exited**. This fits PostgreSQL, Kafka, Redis, Nginx, and most long-lived services.

However, a container running a migration, seed script, or schema check may **exit with code 0 intentionally**. For such containers, requiring "process still running" is **wrong**.

Testcontainers provides `OneShotStartupCheckStrategy`:

```java
import java.time.Duration;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.startupcheck.OneShotStartupCheckStrategy;
import org.testcontainers.utility.DockerImageName;

GenericContainer<?> job =
        new GenericContainer<>(DockerImageName.parse("busybox:1.36"))
                .withCommand("sh", "-c", "echo schema-check-done")
                .withStartupCheckStrategy(
                        new OneShotStartupCheckStrategy()
                                .withTimeout(Duration.ofSeconds(20)));

job.start();
// Succeeds when the job exits with code 0 within the timeout.
```

This example **illustrates the startup check**, not a real database migration. For a production migration job, exit code 0 isn't enough if the script didn't validate the schema; tests should verify tables/constraints afterward.

### Common Mistakes

- **Daemon** PostgreSQL + one-shot strategy: you cannot expect a database to exit 0 and still serve JDBC.
- **One-shot job** + port wait only: the job may never open a port.
- **Log wait** for `"migrated"` when the migration exited with code 1: seeing a log line earlier does not mean the job succeeded.
- **Waiting for job completion** without verifying the Spring datasource reads the exact schema the job created.

Never use a one-shot strategy for an entire `@ApplicationModuleTest`: a Spring/JUnit application is not a Testcontainers one-shot container.

## 10. Choosing Timeouts at the Right Layer Instead of Raising Them Blindly

There are at least **three independent deadlines** in a test with PostgreSQL + async listeners:

| Deadline | Applies To | Symptom on Expiry |
| --- | --- | --- |
| **Container readiness timeout** | Testcontainers waiting for DB/Kafka/Nginx | Container start fails; check startup/port/health logs |
| **Spring bootstrap / migration timeout** | Context, migrations, connection pool, client init | `ApplicationContext` load fails; Flyway/JDBC exception |
| **Business wait timeout** | `Scenario.andWaitAtMost(...)` or Awaitility | Event/state missing; investigate listener/predicate |

Example:

```java
// Container: infrastructure can start up.
.waitingFor(Wait.forHttp("/")
        .withStartupTimeout(Duration.ofSeconds(90)));

// Module test: after stimulus, business flow must satisfy condition.
scenario.publish(new OrderPaid(orderId))
        .andWaitAtMost(Duration.ofSeconds(7))
        .forStateChange(
                () -> shipments.statusOf(orderId),
                status -> status.filter("READY"::equals).isPresent())
        .andVerify(status -> assertThat(status).contains("READY"));
```

These two snippets belong in **two separate configuration sites**, placed side by side for comparison; never paste them back-to-back into a single Java method.

**When a timeout occurs:**

- Expires inside `container.start()` → inspect Docker image, ports, health endpoints, logs/strategy.
- Fails creating `DataSource`/migrations → check JDBC endpoint, credentials, schema, protocol readiness.
- Times out inside `Scenario` → check Spring listeners, transaction commits, executors, query suppliers, correlation IDs.
- Whole CI job times out → examine combined startup + bootstrap + multiple test timeouts; never try fixing everything with one knob.

**There is no universal 5 s or 120 s timeout for all projects.** Pick deadlines from observed CI runner latencies plus reasonable variance: short enough to fail fast, long enough for valid startups.

## 11. PostgreSQL: Database "Ready" Does Not Mean "Schema Exists"

PostgreSQL Testcontainers provides the specialized `PostgreSQLContainer` type. By Testcontainers' implementation, it already includes a **dedicated log-based readiness wait strategy**, unlike the generic default that only waits on the first mapped port. Do not replace it with a bare `Wait.forListeningPort()` without considering that doing so **weakens** the startup check.

**Even so**, a readiness message from the database process does not always prove the host JVM can reach the mapped port or that the application schema exists. On some Docker runtimes with port-forwarding layers, a brief lag can exist between process "ready" and host JDBC reachability. Therefore, your first check should run a **real JDBC handshake/query** via `DataSource`.

### Three Separate Checks

1. **Service**: container starts using the Postgres container's wait strategy.
2. **Connection**: `DataSource.getConnection()`, metadata, and `SELECT 1`.
3. **Schema**: `shipments` table/migrations exist in the right schema.

```sql
-- Once DataSource is connected:
SELECT 1;

SELECT to_regclass('public.shipments') IS NOT NULL;
```

If JDBC connects successfully yet the second query returns `false`, the issue is **migrations/schema**, not port waits.

### Should You Use `Thread.sleep(2000)` After `postgres.start()`?

No. For unreachable mapped ports, diagnose the readiness/host networking bug and apply proper protocol-level retries or upgrade Testcontainers/runtime when fixed. For missing schemas, fix migrations; sleeping will never make a missing migration appear.

## 12. Spring Boot Managing Dependency Readiness in `@ApplicationModuleTest`

When Testcontainers is declared as a **Spring bean**, Spring Boot manages its lifecycle so the container starts before dependent beans and stops after those beans are destroyed. This integrates cleanly with Spring TestContext caching: one `ApplicationContext` can be reused across multiple tests.

### PostgreSQL Setup for the Shipping Module

Example using **Testcontainers Java 2.x** and Spring Boot `@ServiceConnection`.

`src/test/java/com/acme/shipping/ShippingPostgresInfra.java`:

```java
package com.acme.shipping;

import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.postgresql.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class ShippingPostgresInfra {

    @Bean
    @ServiceConnection
    PostgreSQLContainer postgres() {
        // Keep PostgreSQLContainer's built-in specialized wait strategy.
        return new PostgreSQLContainer("postgres:17-alpine")
                .withDatabaseName("shipping_test")
                .withUsername("test")
                .withPassword("test");
    }
}
```

Test class:

```java
@ApplicationModuleTest
@Import(ShippingPostgresInfra.class)
class ShippingReadyTests {
    // Connectivity and business tests implemented below.
}
```

**Key points:**

- `@ServiceConnection` builds connection details for Spring Boot to configure the datasource.
- `@Testcontainers` and `@Container` are unnecessary when the container is a Spring bean.
- Never call `postgres.start()` manually inside `@Bean`; Spring Boot manages startup.
- `@Import` loads the test configuration into the **shipping module** context.
- `@ApplicationModuleTest` scopes module beans, yet **does not alter PostgreSQL's readiness mechanism**.
- When the context is cached, the container can be reused; DB data does not auto-reset.

If your project uses Testcontainers 1.x, the `PostgreSQLContainer` artifact/import differs. The example above uses 2.x APIs only; dependencies must align with a compatible Spring Boot BOM/parent.

### Wiring via `@DynamicPropertySource`

An alternative is a JUnit-managed container:

```java
@Testcontainers
@ApplicationModuleTest
class ShippingDynamicPropertiesTests {

    @Container
    static PostgreSQLContainer postgres =
            new PostgreSQLContainer("postgres:17-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
}
```

This snippet requires JUnit/Testcontainers, `@DynamicPropertySource`, and `DynamicPropertyRegistry` imports. It does not by itself prove the schema is ready. **Lifecycle note:** JUnit may stop `static @Container` when the test class ends while the Spring context remains cached; therefore, across multiple Spring test classes, a Spring-managed container bean is usually easier to manage.

**Do not treat `@ServiceConnection`/`@DynamicPropertySource` as wait strategies.** They inject endpoints into Spring; they do not verify that services are ready at the business layer.

## 13. Complete Example: Verifying Three Milestones in the Shipping Module

Suppose `shipping` receives `OrderPaid` and creates a `READY` shipment in PostgreSQL. We verify:

- **Real** PostgreSQL answers queries;
- The `shipments` schema was created by migrations;
- The Spring Modulith listener committed `READY` after the event.

### 13.1. Migration

In a system with Flyway/Liquibase configured, example migration:

```sql
CREATE TABLE shipments (
    order_id UUID PRIMARY KEY,
    status VARCHAR(32) NOT NULL
);
```

Migration filename/version must match your project's real setup; never create a `V1` colliding with existing migrations.

### 13.2. Public Event Contract

`src/main/java/com/acme/order/OrderPaid.java`:

```java
package com.acme.order;

import java.util.UUID;

public record OrderPaid(UUID orderId) {}
```

This event is part of the `order` module's public API. Never let `shipping` import `com.acme.order.internal.*`.

### 13.3. Repository and Listener in the Shipping Module

`src/main/java/com/acme/shipping/ShipmentRepository.java`:

```java
package com.acme.shipping;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class ShipmentRepository {

    private final JdbcTemplate jdbc;

    ShipmentRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void upsertReady(UUID orderId) {
        jdbc.update("""
                INSERT INTO shipments(order_id, status)
                VALUES (?, 'READY')
                ON CONFLICT (order_id)
                DO UPDATE SET status = EXCLUDED.status
                """, orderId);
    }

    Optional<String> statusOf(UUID orderId) {
        List<String> rows = jdbc.query(
                "SELECT status FROM shipments WHERE order_id = ?",
                (rs, index) -> rs.getString(1),
                orderId);
        return rows.stream().findFirst();
    }

    void delete(UUID orderId) {
        jdbc.update("DELETE FROM shipments WHERE order_id = ?", orderId);
    }
}
```

`src/main/java/com/acme/shipping/ShippingHandler.java`:

```java
package com.acme.shipping;

import com.acme.order.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShippingHandler {

    private final ShipmentRepository shipments;

    ShippingHandler(ShipmentRepository shipments) {
        this.shipments = shipments;
    }

    @ApplicationModuleListener
    public void on(OrderPaid event) {
        shipments.upsertReady(event.orderId());
    }
}
```

### 13.4. JUnit/Spring Modulith Test Separating Both Kinds of Readiness

`src/test/java/com/acme/shipping/ShippingReadinessModuleTests.java`:

```java
package com.acme.shipping;

import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.UUID;

import javax.sql.DataSource;

import com.acme.order.OrderPaid;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.transaction.support.TransactionTemplate;

@ApplicationModuleTest
@Import(ShippingPostgresInfra.class)
class ShippingReadinessModuleTests {

    @Autowired DataSource dataSource;
    @Autowired JdbcTemplate jdbc;
    @Autowired ShipmentRepository shipments;
    @Autowired TransactionTemplate transactions;

    @Test
    void dependencyIsQueryableAndSchemaExists() throws Exception {
        try (var connection = dataSource.getConnection()) {
            assertThat(connection.getMetaData()
                    .getDatabaseProductName()).isEqualTo("PostgreSQL");
            assertThat(connection.isValid(2)).isTrue();
        }

        Integer one = jdbc.queryForObject(
                "SELECT 1", Integer.class);
        assertThat(one).isEqualTo(1);

        Boolean tableExists = jdbc.queryForObject("""
                SELECT to_regclass('public.shipments') IS NOT NULL
                """, Boolean.class);
        assertThat(tableExists).isTrue();
    }

    @Test
    void listenerEventuallyCommitsReadyState(Scenario scenario) {
        UUID orderId = UUID.randomUUID();

        scenario.publish(new OrderPaid(orderId))
                .andCleanup(() -> transactions.executeWithoutResult(tx ->
                        shipments.delete(orderId)))
                .andWaitAtMost(Duration.ofSeconds(7))
                .forStateChange(
                        () -> shipments.statusOf(orderId),
                        status -> status.filter("READY"::equals)
                                .isPresent())
                .andVerify(status ->
                        assertThat(status).contains("READY"));
    }
}
```

**Analysis of the first test:**

- `getDatabaseProductName()` confirms we are connected to real PostgreSQL, not H2.
- `SELECT 1` verifies JDBC queries execute at test time.
- `to_regclass('public.shipments')` checks the schema created by migrations.
- If a failure happens here, you can isolate **connectivity** or **migrations** before investigating business logic.

**Analysis of the second test:**

- `Scenario.publish` emits the stimulus in a transaction compatible with transactional event listeners.
- `@ApplicationModuleListener` executes asynchronously after commit in its own transaction.
- `forStateChange(...)` re-reads the DB until `READY` appears; it does **not** settle for an open port or the mere existence of a Spring event.
- `andWaitAtMost` is the **business deadline**, not PostgreSQL's startup timeout.
- `andCleanup` deletes the row by exact `orderId` in a separate transaction after the Scenario finishes, since committed data does not automatically roll back with JUnit tests.

**Execution prerequisites:** requires datasource, JDBC driver, transaction manager, migrations, a Docker-compatible runtime, and compatible Testcontainers/Spring dependencies. STEP 4 tests are authored for usage and **Gradle/Maven is not executed at this stage**.

## 14. Dependency Readiness with Kafka: Broker Ready Is Not Enough

Kafka illustrates the difference between T3 and T4/T5 clearly:

1. Testcontainers starts the Kafka container.
2. Spring Kafka establishes producer/consumer/admin connections.
3. `KafkaAdmin`/`NewTopic` creates topics.
4. Listener containers join consumer groups and receive partition assignments.
5. The producer sends the stimulus message.
6. Only once the consumer receives the record or updates the DB does the test have business proof.

**An open broker port** does not guarantee the consumer already has partition assignments. If the test sends immediately while a brand-new consumer group uses `auto-offset-reset=latest`, messages arriving before assignment can be skipped.

### Separating Both Conditions

```java
// Broker infrastructure initialized by Spring Boot via KafkaContainer.
// Runs once KafkaListenerEndpointRegistry bean is available.
var listener = registry.getListenerContainer("shippingProbe");
assertThat(listener).isNotNull();
```

`registry` is an injected `org.springframework.kafka.config.KafkaListenerEndpointRegistry` bean, and `shippingProbe` is the `id` of a real `@KafkaListener` in application/test config. `getListenerContainer(...) != null` only proves the listener **is registered**, not that partitions are assigned.

When the test has the `spring-kafka-test` dependency, you can wait for assignment:

```java
import org.springframework.kafka.test.utils.ContainerTestUtils;

// registry.getListenerContainer("shippingProbe") returns MessageListenerContainer.
var listener = registry.getListenerContainer("shippingProbe");
assertThat(listener).isNotNull();

ContainerTestUtils.waitForAssignment(listener, 1);
```

This wait belongs to **consumer readiness**, distinct from waiting for a specific message. Argument `1` is the expected partition count in this single-partition test topic example; replace it with your test's real configuration.

Once the consumer is ready, trigger the stimulus and wait for the **record with correlation ID** or **committed state**. You can use Awaitility with a test probe:

```java
await().atMost(Duration.ofSeconds(10))
        .untilAsserted(() ->
                assertThat(probe.findByOrderId(orderId)).isPresent());
```

`probe` is a project-defined test-only consumer/record store; `await()` is Awaitility. **Never** use `Scenario.andWaitForEventOfType(...)` to conclude Kafka received a message: that API observes Spring application events.

### RabbitMQ Is Similar Yet Protocol-Different

With RabbitMQ, a healthy container/process does not prove exchanges/queues/bindings are valid. Tests should declare topology via Spring AMQP (e.g., `RabbitAdmin` + `Queue`/`Binding`), then execute real publish/consume cycles and assert payload/acks when contracted.

**Rule:** broker readiness is the starting condition; **destination topology and consumer readiness** come next; **valid business messages** are the final outcome.

## 15. Multiple Containers: `dependsOn(...)` and Startup Ordering Limits

An application container may need Redis/PostgreSQL before starting itself. Testcontainers supports `GenericContainer.dependsOn(otherContainer)` to coordinate dependencies before starting a dependent container.

Syntax example:

```java
GenericContainer<?> redis =
        new GenericContainer<>(DockerImageName.parse("redis:7.4-alpine"))
                .withExposedPorts(6379)
                .waitingFor(Wait.forLogMessage(
                        ".*Ready to accept connections.*\\n", 1));

GenericContainer<?> nginx =
        new GenericContainer<>(DockerImageName.parse("nginx:1.27-alpine"))
                .dependsOn(redis)
                .withExposedPorts(80)
                .waitingFor(Wait.forHttp("/").forStatusCode(200));
```

This example only illustrates the **startup ordering** API; it does not imply Nginx actually needs Redis. When `nginx.start()` is called, Testcontainers starts dependencies accordingly.

**Important limitations:**

- `dependsOn(...)` does not create Spring bean dependencies or JPA repositories.
- It does not create Flyway schemas or Kafka topics.
- It does not guarantee consumers have subscribed.
- Containers communicating inside a Docker network must use **network aliases/internal ports**, not JVM-side mapped host ports for container-to-container traffic.
- When using Spring-managed container beans, Spring Boot may start containers sequentially or in parallel depending on configuration; do not enable parallel startup if initialization has real unmodeled dependencies.

**Avoid chaining every container into a long sequential queue** if they do not genuinely depend on each other. Independent services can start in parallel to speed up CI, while causal dependencies must be explicitly declared and verified.

## 16. Anti-Patterns and Fixes

| Anti-Pattern | Why It Is Wrong | Fix |
| --- | --- | --- |
| `Thread.sleep(5000)` after `container.start()` | Arbitrary delay; may still not be ready or wastes time | Pick a `WaitStrategy` matching the real signal |
| Wait only for Docker `running` then query DB | Process running does not prove JDBC reachability | Use proper readiness + JDBC query |
| Wait on port 5432 and assume schema exists | Open port does not create tables | Run migrations + verify tables/constraints |
| `Wait.forHttp("/health")` on an image without that endpoint | Waits on an impossible condition | Verify exact readiness endpoint on the image |
| Overly broad log regex `".*started.*"` | Easily matches lines before service is ready | Use specific regex or protocol check |
| Replacing PostgreSQL's default wait with port-only | May be weaker than the specialized wait strategy | Keep default; test JDBC/schema at the right layer |
| Huge `withStartupTimeout` to hide errors | Increases delay without fixing wrong signal | Distinguish container vs. migration vs. business errors |
| Kafka ready then immediately assert consumer received | Consumer group/topic may not be ready | Wait for assignment and matching ID record |
| Waiting on `OrderPaid` emitted by the test itself | Passes before `shipping` processes anything | Wait for output event or DB state |
| Waiting for row existence while still `PENDING` | Predicate too weak | Predicate `status == READY` |
| Polling supplier holding a stale snapshot | Fails to observe committed data | Run a fresh query each poll |
| Using `@DirtiesContext` to "fix" Docker readiness | Context reset doesn't fix root cause | Fix lifecycle/waits/endpoints |
| Using `@ServiceConnection` while forgetting migrations | Connection details only supply endpoints | Run Flyway/Liquibase against the right datasource |
| Cleaning up DB before listener commits | Races with transactional listener | Wait for committed state, then clean up by ID |

### Minimal Diagnostic Flowchart

```mermaid
flowchart TD
    A["Test fails or times out"] --> B{"Failed in container.start()?"}
    B -->|"Yes"| C["Check image / Docker / startup check / wait strategy"]
    B -->|"No"| D{"Failed during Spring bootstrap?"}
    D -->|"Yes"| E["DataSource / broker connection / migrations / bean scope"]
    D -->|"No"| F{"Business Scenario timeout?"}
    F -->|"Yes"| G["Listener / commit / matcher / consumer assignment / state predicate"]
    F -->|"No"| H["Payload assertion / cleanup / test isolation"]
```

Read the **root cause** and logs at the failing layer; never answer every error with "raise the timeout."

## 17. CI: Observe Readiness Instead of Guessing

When a test passes locally yet fails in CI, gather **timestamps and signals**:

| Observation | Meaning |
| --- | --- |
| Image pull/start duration | Docker/network/runner resources |
| Container logs and `getLogs()` | Init failures or readiness lines |
| Host/mapped port (never log credentials) | Verify correct endpoint |
| HTTP status / Docker health status | Service readiness |
| JDBC `SELECT 1` and migration logs | DB connection/schema |
| Kafka topic + partition assignment | Client/subscription readiness |
| `orderId`, event payload, state queries | Business completion and correlation |
| Timestamp of container wait / Scenario expiry | Pinpoints timeout layer |

### Logging When a Container Fails to Become Ready

Testcontainers provides `container.getLogs()` and `followOutput(...)`. Use them intentionally to inspect why a service never reached readiness. Avoid printing connection passwords, tokens, or secrets into CI logs.

**Never use `getLogs()` as a manual polling loop replacing `WaitStrategy`.** Logs are a diagnostic tool; wait strategies are the standardized readiness mechanism.

### Frequent CI Causes

- Docker-compatible runtime down, lacking permissions, or throttled image pulls;
- Runner starved of RAM/CPU slowing DB/Kafka init;
- HTTP readiness endpoint depending on an unready downstream service;
- Port-forwarding lag on Docker Desktop/VMs;
- Testcontainers/JUnit lifecycle stopping a container before a cached Spring context finishes with it;
- Migrations running against the wrong datasource;
- Parallel tests deleting fixtures or competing for a consumer group;
- Event listener throwing on an async thread whose stack trace never appears on the assertion thread.

### Quality Gate Must Separate Architecture from Runtime

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureVerificationTests {

    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`Application.class` is the real Spring Boot application class. `ApplicationModules.verify()` catches module boundary violations without Docker; it does not prove PostgreSQL is ready or events were handled.

The complementary layer uses `@ApplicationModuleTest` + Testcontainers to verify transactions, SQL/schemas, and integrations. Keep both in the pipeline rather than substituting "container ready" tests for architecture or business tests.

## 18. Checklist for Choosing Wait Strategies

- [ ] Documented whether the dependency actually requires **port**, **protocol**, **health**, **schema**, **subscription**, or **business state**.
- [ ] Distinguished `StartupCheckStrategy` from `WaitStrategy`.
- [ ] Used `Wait.forHttp(...)` when the image exposes a contractually valid readiness endpoint.
- [ ] Used `Wait.forLogMessage(...)` only when the log format is stable and trustworthy.
- [ ] Used `Wait.forHealthcheck()` when the image defines a proper Docker HEALTHCHECK.
- [ ] Avoided replacing PostgreSQL's specialized wait strategy with port-only without cause.
- [ ] Set an infrastructure deadline without treating it as a fixed sleep delay.
- [ ] `@ServiceConnection`/`@DynamicPropertySource` points to a live container.
- [ ] Spring TestContext / JUnit container lifecycles do not produce stale endpoints.
- [ ] Migrations/schema and module beans initialized before business assertions.
- [ ] Broker tests treat topics/queues and consumer assignments as distinct milestones.
- [ ] `Scenario` waits for **output** events/state, not the input event the test itself published.
- [ ] State supplier reads fresh data, and predicate checks final state.
- [ ] Cleanup runs by correlation ID after committed transactions.
- [ ] On timeout, logs exist and pinpoint the exact failing layer.
- [ ] CI runs `ApplicationModules.verify()` separately from integration tests.

## 19. Practice Exercises

1. **Classification:** Place "Docker running", "JDBC SELECT 1 succeeds", "Flyway creates shipments", and "Shipment READY" into the right T1–T5 layers.
2. **Port vs. HTTP:** Using an Nginx `GenericContainer`, switch from `Wait.forListeningPort()` to `Wait.forHttp("/")`; explain the difference.
3. **HTTP failure:** Change `/` to `/does-not-exist` while accepting only HTTP 200. Predict whether the failure happens at container startup or in the test assertion.
4. **Log regex:** Redis changes a log message. Why can a test time out even though Redis responds `PONG`? Design a replacement protocol check.
5. **HEALTHCHECK:** Why doesn't `Wait.forHealthcheck()` work automatically if the Docker image omits `HEALTHCHECK`?
6. **WaitAll:** Use `WaitAllStrategy` to combine port and HTTP checks; specify when two signals truly provide independent value.
7. **One-shot:** A container runs migrations and exits 0. Why is default "must stay running" unsuitable? Which startup strategy fits?
8. **PostgreSQL:** The container reports ready, yet `DataSource` occasionally throws `Connection refused` in CI. What should you inspect before adding any sleep?
9. **Schema:** `SELECT 1` succeeds yet `relation "shipments" does not exist`. Is this a wait strategy bug or a migration bug?
10. **Module scope:** A test runs in `order`, and `shipping`'s listener is missing from the context. Can a ready PostgreSQL container fix that?
11. **Scenario:** Write `scenario.publish(new OrderPaid(id))` waiting for `statusOf(id) == READY` with ID-scoped cleanup and no `Thread.sleep`.
12. **Kafka:** The broker port is open, yet `@KafkaListener` lacks partitions. What step must the test perform before publishing?
13. **Two timeouts:** Container startup has a 90 s deadline; Scenario has a 7 s deadline. Which part of the flow does each number govern?
14. **Parallelism:** Test A wipes the whole table while B is waiting for a shipment. Why does B time out even though both containers are healthy?
15. **CI runbook:** Design a timing/log table covering container start, Spring bootstrap, schema migrations, and business waits.
16. **Quality gate:** A test proves Kafka is ready while `shipping` illegally imports `order.internal`. Which check catches the violation?

**Answer guidance:** (1) process/protocol/schema/business; (2) open port differs from HTTP 200; (3) startup wait timeout; (4) brittle logs—use PING/health; (5) missing Docker health status; (6) when two independent conditions are needed; (7) `OneShotStartupCheckStrategy`; (8) mapped ports/lifecycle/driver/logs; (9) migration; (10) no—fix module bootstrap; (11) `andWaitForStateChange`; (12) topics and assignment; (13) infrastructure vs. business; (14) fixture state leakage; (15) layer separation; (16) `ApplicationModules.verify()`.

## References

- [Testcontainers Java — Waiting for containers to start or be ready](https://java.testcontainers.org/features/startup_and_waits/): default port wait, HTTP, log, healthcheck, startup checks, `dependsOn`.
- [Testcontainers Java — Container logs](https://java.testcontainers.org/features/container_logs/): `getLogs()` and `followOutput(...)`.
- [Testcontainers Java — PostgreSQL](https://java.testcontainers.org/modules/databases/postgres/): typed PostgreSQL container and connection settings.
- [Testcontainers Java — JUnit 5](https://java.testcontainers.org/test_framework_integration/junit_5/): `@Testcontainers`, `static @Container`, and lifecycle.
- [Testcontainers Java — WaitAllStrategy Javadoc](https://javadoc.io/static/org.testcontainers/testcontainers/2.0.5/org/testcontainers/containers/wait/strategy/WaitAllStrategy.html): combining multiple wait strategies and timeout modes.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): container beans, `@ServiceConnection`, and lifecycle ordering in the Spring context.
- [Spring Kafka — KafkaListener Lifecycle Management](https://docs.spring.io/spring-kafka/reference/kafka/receiving-messages/kafkalistener-lifecycle.html): `KafkaListenerEndpointRegistry` and listener state.
- [Spring Kafka — Testing Applications](https://docs.spring.io/spring-kafka/reference/testing.html): `ContainerTestUtils.waitForAssignment(...)` and consumer readiness.
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `Scenario`, event/state waits, and cleanup.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener` and transaction/event handling.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` for architectural quality gates.
