# GenericContainer and Service-Specific Modules

In integration testing, mocking only repositories or message publishers often fails to catch bugs caused by connection configuration, SQL dialects, transactions, serialization, or network protocols. **Testcontainers** lets JUnit launch real dependent services in containers to verify interactions between APIs, services, databases, messaging, and external systems in a reproducible environment.

Testcontainers for Java offers two tools that must be distinguished:

- **`GenericContainer`**: a class used to start and configure a container from any Docker image. The test author is responsible for declaring ports, configuration, readiness conditions, and how the application connects.
- **Service-specific modules**: provide container classes or utilities preconfigured with knowledge of a specific service such as PostgreSQL, Kafka, RabbitMQ, MongoDB, or LocalStack. Modules can prepare service-specific configurations and expose convenient connection methods.

Both approaches can start **real services**. The main difference lies in how much service-specific knowledge is packaged in the library versus the configuration that the test author must maintain manually. Not every product has a prebuilt module; a service without a dedicated module can still be tested using `GenericContainer`.

This lesson belongs to the **Testcontainers** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, aiming to practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to verify real interactions between APIs, services, databases, messaging, and external dependencies in CI.

## 1. How Testcontainers Works

Testcontainers does not replace JUnit or Spring TestContext. It is responsible for **provisioning and managing dependencies** so those testing tools can run the application against a real service.

```mermaid
sequenceDiagram
    participant J as JUnit Jupiter
    participant TC as Testcontainers
    participant D as Container runtime
    participant P as PostgreSQL/Redis/Kafka
    participant S as Spring application
    J->>TC: Initialize container per test lifecycle
    TC->>D: Pull image (if needed), create and start
    D->>P: Launch service
    TC->>P: Check readiness condition
    TC-->>J: Host, mapped port, connection details
    J->>S: Create Spring TestContext with test config
    S->>P: Connect and execute real interaction
    J->>S: Send request / invoke business logic
    S->>P: Read/write, publish/consume
    J->>P: Verify stored/processed outcome
    J->>TC: End test lifecycle
    TC->>D: Stop and clean up container
```

Depending on the Spring startup mechanism and container management approach, the exact context initialization sequence may vary. The mandatory rule remains that **the application must obtain the running container's connection details before using the datasource, client, or broker**.

In practice, Testcontainers typically requires:

- JUnit Jupiter to orchestrate tests and container lifecycles.
- A compatible container runtime (Docker Engine or an environment supported by Testcontainers).
- Images matching the target version and the runner's CPU architecture.
- Test configuration independent of production, especially credentials and data.
- Appropriate readiness conditions before running assertions.

### 1.1. At Which Boundaries Does Testcontainers Provide Fidelity?

| Test boundary | With pure mocks | With real service containers |
|---|---|---|
| Repository → database | Executes no real SQL | Runs SQL, migrations, constraints, and transactions on the target engine |
| Client → Redis | Unaware of real keys/TTL/serialization | Verifies Redis commands, keys, and TTL on a real server |
| Producer → Kafka/RabbitMQ | Only knows `send`/`publish` was called | Verifies broker, serializer, routing, acknowledgments, and consumer |
| Client → HTTP service | Method mock skips HTTP | HTTP stub container or real service receives requests over a socket |
| Service → dependency over network | Does not verify hostname/port/network | Verifies resolution and connectivity between processes/containers |

However, matching the Docker image alone does not fully replicate production: network topology, TLS, cluster mode, access permissions, capacity, and load can still differ. Use real containers to guard against **specific bugs you need to detect**, while adding select deployment tests in appropriate environments when needed.

## 2. What Is GenericContainer and When Should You Use It?

`GenericContainer<?>` is the general-purpose way to use Testcontainers. It takes an image, starts a container, and lets you configure:

| API | Role | Notes |
|---|---|---|
| `new GenericContainer<>(DockerImageName.parse("..."))` | Select image | Prefer controlled pinned images/versions |
| `withExposedPorts(6379)` | Declare port **inside** the container to access from the test host | Host port is dynamically mapped, not guaranteed to be 6379 |
| `getHost()` | Host that the **test JVM** uses to connect | May differ from `localhost` when using a remote Docker daemon |
| `getMappedPort(6379)` | Host port corresponding to internal port 6379 | Call only after the container has started |
| `withEnv("KEY", "value")` | Provide environment variables on container creation | Never put production secrets in tests |
| `withCommand(...)` | Customize startup command | Use only when supported by the image |
| `waitingFor(...)` | Specify when the service is considered ready | An open listening port does not always mean the app is ready |
| `withNetwork(...)` / `withNetworkAliases(...)` | Allow containers to communicate on a shared network | Other containers use the alias and internal port |
| `getLogs()` / `followOutput(...)` | Retrieve or stream logs for diagnostics | Avoid leaking secrets in artifacts |

Use `GenericContainer` when:

1. No stable dedicated module exists for the service.
2. Only an image, a few ports, a health check, and a simple connection protocol are needed.
3. You need to test an adapter or internal service packaged as a Docker image.
4. You need direct control over configuration not supported by a dedicated module.

**Do not use `GenericContainer` just to manually repeat a complex configuration sequence already supported by a dedicated module.** For example, PostgreSQL requires JDBC URL, username, password, and matching readiness; Kafka also involves advertised listeners. Dedicated modules reduce the chance of misconfiguring those details.

### 2.1. Complete Example: Starting Redis with GenericContainer

Redis is an easy-to-follow example: a test can start a Redis image, expose port 6379, and use a real Redis client to send `PING`, `SET`, and `GET`.

The Java example below illustrates Testcontainers Java 1.x, JUnit Jupiter, and Jedis; dependency versions/imports must match your project's BOM or actual build configuration:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import redis.clients.jedis.Jedis;

@Testcontainers
class RedisGenericContainerIT {

    private static final int REDIS_PORT = 6379;

    @Container
    static final GenericContainer<?> redis =
            new GenericContainer<>(
                    DockerImageName.parse("redis:7.4-alpine"))
                    .withExposedPorts(REDIS_PORT)
                    .waitingFor(Wait.forListeningPort());

    @Test
    void storesAndReadsValuesThroughRealRedis() {
        String key = "integration:" + UUID.randomUUID();

        // Use the host/port provided by Testcontainers.
        // Do not assume the host port is always 6379.
        try (Jedis client =
                     new Jedis(redis.getHost(), redis.getMappedPort(REDIS_PORT))) {

            assertThat(client.ping()).isEqualTo("PONG");

            try {
                client.set(key, "created");
                assertThat(client.get(key)).isEqualTo("created");
            } finally {
                client.del(key);
            }
        }
    }
}
```

To run this example, the project needs test dependencies matching Testcontainers core, `junit-jupiter`, AssertJ (usually included in Spring Boot Test), and Jedis; the machine/CI needs a container runtime. This example only proves **a real client can talk to a real Redis server**. An application integration test should go one step further: invoke the application's `SessionService` or `CacheService` via Spring beans, then read Redis to confirm business behavior.

**Key points in the example:**

- `@Testcontainers` activates the JUnit Jupiter extension; `@Container` asks the extension to manage container lifecycle.
- A `static` field shares the container across test methods **within the same test class**. The container does not automatically become a safe shared resource across all classes.
- `withExposedPorts(6379)` tells Testcontainers that Redis listens on port 6379 **inside** the container. Testcontainers selects an available host port.
- `redis.getHost()` combined with `redis.getMappedPort(6379)` forms the address the application/test JVM must call.
- `Wait.forListeningPort()` is the minimal check. The `PING` command further confirms Redis can process the actual protocol.
- Independent keys via `UUID` and cleanup in `finally` keep the fixture independent of previous runs.

### 2.2. Do Not Hardcode `localhost:6379`

A very common misconfiguration:

```java
// Error-prone on dynamic-port hosts or remote Docker daemons.
new Jedis("localhost", 6379);

// Use actual container coordinates:
new Jedis(redis.getHost(), redis.getMappedPort(6379));
```

Some developer machines happen to have Redis running on `localhost:6379`, causing tests to pass **even though the test container was never used**. Once moved to CI, the failure appears. When the application needs Redis, pass the container's real host/port into the Spring context or the application's client factory.

### 2.3. Example Using GenericContainer to Test an HTTP Service

For an HTTP service packaged as an image with a health endpoint, you can wait for an HTTP-level response:

```java
import java.time.Duration;

import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.utility.DockerImageName;

GenericContainer<?> service =
        new GenericContainer<>(
                DockerImageName.parse("example/internal-catalog:1.2.3"))
            .withExposedPorts(8080)
            .withEnv("APP_PROFILE", "integration-test")
            .waitingFor(
                Wait.forHttp("/actuator/health")
                    .forPort(8080)
                    .forStatusCode(200)
                    .withStartupTimeout(Duration.ofSeconds(90))
            );

// After service.start():
// baseUrl = "http://" + service.getHost()
//         + ":" + service.getMappedPort(8080);
```

This is a configuration example: the image `example/internal-catalog:1.2.3` is a **placeholder** name, not an image expected to be pulled. In real code, use an accessible image and the service's actual readiness endpoint.

An `/actuator/health` endpoint might only report that the process is running, or it might check readiness depending on configuration. Choose a condition matching the operations the test is about to run, such as database connectivity or schema loading.

## 3. What Do Service-Specific Modules Provide?

Specialized modules extend container initialization with knowledge of each service's protocol and configuration. Class names, packages, or artifacts may differ across Testcontainers **major versions**; use dependencies and imports matching your project's version and avoid mixing examples from two different major versions.

| Service | Common module/container | Notable conveniences | Examples of risks to test |
|---|---|---|---|
| PostgreSQL | `PostgreSQLContainer` | JDBC URL, username/password, database setup | Migrations, SQL dialect, constraints, transactions |
| MySQL / MariaDB | `MySQLContainer` / `MariaDBContainer` | Engine-specific connection details | Charset/collation, transactions, dialect |
| Microsoft SQL Server | `MSSQLServerContainer` | Image-compliant SQL Server initialization and connection | T-SQL, schemas, constraints |
| MongoDB | `MongoDBContainer` | MongoDB-appropriate connection info | Document mapping, indexes, queries |
| Kafka | Kafka / Confluent Kafka modules | Bootstrap servers and proper listener configuration | Publish/consume, serialization, offsets, retries |
| RabbitMQ | `RabbitMQContainer` | AMQP connection, broker-specific configuration | Exchanges, routing keys, queues, acknowledgments |
| Elasticsearch | `ElasticsearchContainer` | HTTP endpoint and Elasticsearch-specific setup | Indexing, queries, mappings |
| LocalStack | `LocalStackContainer` | Endpoints emulating supported AWS services | S3/SQS integration in a controlled environment |

This table represents common module groups and **does not** guarantee every class exists under the same package in every Testcontainers version. Check the documentation/dependencies your project actually uses when implementing.

**Criteria for choosing a dedicated module:** if a module provides the exact capability needed for testing, it should usually be preferred because its connection API is clearer, its readiness checks match the service more closely, and less configuration is duplicated across tests.

### 3.1. PostgreSQLContainer: Practical Differences from GenericContainer

Running plain PostgreSQL via `GenericContainer` requires deciding the image, env vars, port 5432, JDBC URL, user/password, and readiness check yourself. With `PostgreSQLContainer`, tests can write:

```java
import org.testcontainers.containers.PostgreSQLContainer;

PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("test_user")
            .withPassword("test_password");

// After postgres.start():
String jdbcUrl = postgres.getJdbcUrl();
String username = postgres.getUsername();
String password = postgres.getPassword();
```

This configuration is for a test database. When wiring into a Spring application, start the container before the datasource reads these values. Never put real environment credentials in `withUsername`/`withPassword`.

**How the module reduces bugs:** the application gets `getJdbcUrl()` directly instead of manually assembling hostname, mapped port, database name, and driver parameters. The JDBC URL can also carry driver/container-dependent details that test authors easily overlook.

### 3.2. Kafka: Why Is GenericContainer Harder?

Kafka is typically more complex than PostgreSQL regarding endpoints because the broker returns **advertised listeners** to clients. If a test only exposes the Kafka port in `GenericContainer` and connects to the host port, the client may succeed on the initial handshake yet receive an unreachable broker address when fetching metadata.

A Kafka module matching the image and version in use typically supplies `getBootstrapServers()` already accounting for listener/port mapping. When integrating with Spring Kafka, set `spring.kafka.bootstrap-servers` from the container's actual value rather than assuming the broker is always at `localhost:9092`.

If TLS/SASL, multi-broker topology, or special production behaviors are required, add corresponding configuration/tests; having a Kafka container does not automatically prove those properties.

### 3.3. When No Dedicated Module Exists

An internal system like a `company/inventory-simulator` image may only need:

- Exposing an HTTP port.
- Configuring environment variables.
- Waiting on a health endpoint.
- Computing the base URL from host and mapped port.

`GenericContainer` is completely reasonable here. If multiple test classes share the same setup, extract initialization into a small helper/base abstraction, document ports and readiness, and ensure you do not create hard-to-clean singleton state. There is no need to build a complex custom module for just a few lines of configuration.

## 4. Integrating Spring TestContext with PostgreSQLContainer

The following example describes a **service → repository → PostgreSQL** test using a Spring Boot application with `OrderService` and `OrderRepository`. Assume `CreateOrderCommand` is a command taking customer ID and quantity, and the service returns an `id()` of type `UUID`; domain classes must be implemented by the application.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class OrderPersistenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void registerDatabase(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    OrderService orderService;

    @Autowired
    OrderRepository orderRepository;

    @Test
    void createsOrderAndPersistsItInPostgreSQL() {
        String customerId = "integration-" + UUID.randomUUID();

        var created =
                orderService.create(new CreateOrderCommand(customerId, 2));

        var persisted = orderRepository.findById(created.id());

        assertThat(persisted).isPresent();
        assertThat(persisted.orElseThrow().getCustomerId())
                .isEqualTo(customerId);
    }
}
```

Key points:

1. **JUnit** manages the static container for the lifecycle of the test class.
2. **`@DynamicPropertySource`** injects the running database's address/port into Spring configuration before the datasource resolves connection details.
3. **Spring TestContext** instantiates the real service/repository beans.
4. The test calls the real service, then queries the real repository to verify persistence.
5. The fixture generates a unique customer ID, avoiding reliance on a fixed key across tests.

To run this, the project must have Spring Boot test starter, JUnit Jupiter, matching Testcontainers core/JUnit/PostgreSQL modules, PostgreSQL JDBC driver, migrations or schema, and the domain classes used. The example is not a standalone program that compiles without `OrderService`, `CreateOrderCommand`, or `OrderRepository`.

### 4.1. Do Not Confuse `@DynamicPropertySource` with Manual Datasource Setup

`@DynamicPropertySource` registers property suppliers. In the example, the suppliers read `getJdbcUrl`/`getUsername`/`getPassword` from the container. Avoid hardcoding:

```properties
spring.datasource.url=jdbc:postgresql://localhost:5432/orders_it
```

A hardcoded value can accidentally connect to a personal PostgreSQL instance instead of the test container. That destroys reproducibility and can mutate unintended data. When multiple datasources exist, register the proper property prefix for each corresponding datasource.

### 4.2. The `@ServiceConnection` Option in Spring Boot

In Spring Boot versions supporting Testcontainers service connections (e.g., 3.1+ with matching dependencies), you can use `@ServiceConnection` so Spring Boot automatically derives connection details from supported specialized containers.

```java
// Conceptual example for a project with spring-boot-testcontainers:
// @Container
// @ServiceConnection
// static PostgreSQLContainer<?> postgres =
//         new PostgreSQLContainer<>("postgres:16-alpine");
```

If choosing `@ServiceConnection`, ensure the Spring Boot version and module support that container class. Avoid declaring redundant manual connection properties alongside it when unnecessary, as it becomes unclear which configuration source takes effect. `@ServiceConnection` also does not automatically configure every custom application property.

### 4.3. Notes on Versions and Dependencies

The examples use the common API layout of **Testcontainers Java 1.x** and Spring Boot 3.x. When using Testcontainers 2.x or upgrading major versions:

- Some module artifact and package names may change.
- Some product-specific classes have new namespaces.
- Spring Boot configuration and corresponding modules must be compatible.

Lock all Testcontainers modules to **a single consistent version set controlled by your project's BOM/dependency management**. Do not copy old imports into a new version and randomly tweak packages until it compiles. This is especially important for Kafka modules and modules reorganized across major versions.

## 5. Container Lifecycle and Its Impact on Stability

### 5.1. Static vs. Instance Containers

When using the JUnit Jupiter extension:

| Declaration | Typical lifecycle | Good fit for | Notes |
|---|---|---|---|
| `@Container static` | One container for the lifecycle of one **test class** | Multiple methods sharing a database/broker | Methods must isolate their own fixtures |
| `@Container` on instance field | Container can be created/started for each **test method** | Tests needing a completely fresh environment | Slower startup; affects Spring context/connections |
| Singleton or suite-level container managed in code | Lives across multiple classes via custom lifecycle | Large suites wanting to reduce startup time | Must manage shutdown, state reset, and Spring context cache |
| CI job–level environment/container | Dependency lives for the job via pipeline script | Integration test groups sharing an engine | Requires clear ownership, cleanup, and versioning |

The JUnit extension does not automatically make parallel tests sharing one container thread-safe. Two tests writing `orderId=1` can still overwrite each other's data.

### 5.2. Watch Out for the Spring TestContext Cache

Spring TestContext can cache and reuse application contexts across classes with equivalent configurations. If class A uses a `@Container static` PostgreSQL container and stops it when finished, while the context holding a datasource to that PostgreSQL instance remains cached, class B may receive a context pointing to a closed port.

Reasonable mitigations:

- Design **container lifecycles to match the lifecycle of the contexts** they serve.
- Group tests sharing the same configuration and container under a clear management scope.
- If actively maintaining a suite-level container, coordinate state and teardown/cleanup consistently.
- Use `@DirtiesContext` when a context genuinely must be recreated; do not scatter this annotation on every test due to startup cost.
- Do not rely on test class execution order to keep an old connection alive.

A failure that occurs only when running the full suite but not when running individual classes is worth checking for this issue before increasing timeouts.

### 5.3. Is Reusing Containers Always Good?

Testcontainers provides a container reuse mechanism in supported configurations/versions. It can be helpful for local development loops, but **reuse should not be enabled by default in CI** when clean environments and job isolation are required.

If reusing, you must answer: who owns the container, when is data reset, are images/migrations kept in sync, and what happens after a test failure? Until those questions have clear answers, running containers with explicit lifecycles is easier to diagnose.

## 6. Readiness: Running Container Does Not Mean Ready Service

Testcontainers may see that the container process has started while the application inside is still creating schemas, loading data, or waiting on dependencies. Running assertions too early can cause CI failures from connection refused or timeouts.

Waiting options:

| Strategy | What it observes | Good fit for | Limitations |
|---|---|---|---|
| `Wait.forListeningPort()` | Internal port is open to accept connections | Services with simple connection protocols | Open port does not guarantee DB/app is business-ready |
| `Wait.forHttp("/health")` | HTTP endpoint returns expected status/response | HTTP services with clear readiness | Shallow health checks can return green before dependencies are ready |
| Log wait strategy | Log output matches expected pattern | Services without readiness endpoints | Fragile if log messages change across versions/locales |
| Dedicated module | Condition built on service knowledge | PostgreSQL/Kafka/... with matching modules | May still need business assertions after connecting |

Example of an HTTP service requiring a `200` response from `/ready`:

```java
import java.time.Duration;
import org.testcontainers.containers.wait.strategy.Wait;

var readiness = Wait.forHttp("/ready")
        .forPort(8080)
        .forStatusCode(200)
        .withStartupTimeout(Duration.ofSeconds(60));
```

**Do not use `Thread.sleep(30000)` as a default readiness mechanism.** Fixed sleeps waste time when services start fast and cause flakiness when CI is slow. Instead, wait for an observable condition with a bounded timeout and diagnostic logs.

Beyond startup readiness, asynchronous flows like message processing also require **waiting for final state**. A ready container does not mean the consumer has finished processing an event the test just published.

## 7. Port Mapping and Networking: Two Different Addresses

A major mistake in multi-container integration is using the same address for every process. Distinguish two network paths.

### 7.1. JVM on Host/Runner → Container

From the test JVM or a Spring application running on the host:

```text
Test JVM
   |
   +---- redis.getHost():redis.getMappedPort(6379)
   |
   +---- postgres.getJdbcUrl()
```

Use the host and **mapped port** returned by Testcontainers. Do not assume the Docker daemon always runs on localhost, and do not pin host ports without a very specific reason.

### 7.2. Container A → Container B on the Same Network

If a service also runs inside a container, it typically needs the hostname/alias inside the Docker network and the dependency's **internal port**:

```text
Container "catalog-app"
     |
     +---- redis-test:6379 (container network alias)
     |
     +---- orders-db:5432 (container network alias)
```

Conceptual example:

```java
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.Network;
import org.testcontainers.utility.DockerImageName;

Network network = Network.newNetwork();

GenericContainer<?> redis =
        new GenericContainer<>(DockerImageName.parse("redis:7.4-alpine"))
            .withNetwork(network)
            .withNetworkAliases("redis-test")
            .withExposedPorts(6379);

// Another app container on the same network can connect to:
// redis-test:6379
//
// The test JVM still uses:
// redis.getHost() + ":" + redis.getMappedPort(6379)
//
// In real code, close the network after containers have stopped.
```

`localhost` **inside a container** points only to that container itself. An app container calling `localhost:6379` will not see Redis in another container unless special network-sharing configuration is used. Starting one container before another does not guarantee the service is ready; proper readiness checks are still required.

## 8. Choosing GenericContainer vs. a Dedicated Module by Scenario

| Scenario | Recommended choice | Reason |
|---|---|---|
| Testing PostgreSQL SQL/JPA/transactions | `PostgreSQLContainer` | Provides JDBC connection details and PostgreSQL-specific setup |
| Testing MySQL collation/constraints | `MySQLContainer` | Uses the exact database engine and configuration |
| Testing Kafka producer/consumer | Kafka module matching image | Kafka bootstrap/listeners are more complex than opening one port |
| Testing RabbitMQ routing/acks | `RabbitMQContainer` | Supports AMQP connections and broker configuration |
| Testing Redis cache/TTL | `GenericContainer` with Redis image, or appropriate module if available | Redis uses a fairly concise general configuration |
| Testing an internal packaged HTTP simulator | `GenericContainer` + HTTP wait | Unlikely to have a module; only needs endpoint/port/health |
| Testing S3/SQS integration via LocalStack | `LocalStackContainer` | Emulated endpoints and services are configured appropriately |
| Testing a custom service with complex startup commands | `GenericContainer` with team-managed helper/abstract wrapper | Purposeful reuse of setup and readiness |

The selection rule is **minimize error-prone configuration while preserving necessary observability and control**. It is neither “always use a module” nor “always use GenericContainer”. Look at the actual boundary the test wants to prove.

### 8.1. A Module Does Not Guarantee Production Parity

Using `PostgreSQLContainer` with `postgres:16-alpine` does not guarantee absolute equivalence with production if production uses different extensions, collations, storage types, or versions. Tests must configure migrations, schemas, isolation, and relevant settings. Similarly, a single-broker Kafka container cannot automatically replicate all multi-broker cluster and security characteristics.

Tagged images should be pinned/controlled in builds; avoid `latest` in critical CI pipelines. When upgrading versions, rerun relevant contract and migration tests.

## 9. Fixtures, Transactions, and Data Isolation with Real Containers

A real database container is still a **stateful dependency**. If test A creates an order with ID `1` and test B also uses ID `1`, parallel execution or re-runs can fail. Ephemeral containers do not automatically partition data per test method.

Business-oriented fixture example:

```text
Given:
  customerId = "it-" + UUID.randomUUID()
  orderId = UUID.randomUUID()
  initial order status = PENDING

When:
  call OrderService.confirmOrder(orderId)

Then:
  database stores status CONFIRMED
  exactly one matching outbox row if business rules require it
  message contains no data from other orders

Cleanup:
  delete/rollback or tear down test database per chosen scope
```

Isolation strategies:

| Approach | Benefits | Drawbacks |
|---|---|---|
| Unique IDs/keys and scoped queries | Low overhead, easy to debug | Can still collide on unique constraints or shared config |
| Ordered cleanup | Works with committed application transactions | Must handle foreign keys and concurrency |
| Test transaction rollback | Fast for certain repository tests | Does not revert sent HTTP/message side effects or separate transactions |
| Separate schema/database per group | Clean data separation, better parallelism | Setup and migration overhead |
| Separate container per test class/job | Process and state isolation | Higher startup time and resource usage |

**`@Transactional` on tests is not a universal cleanup solution.** If requests run through a real server on another thread, Kafka consumers run asynchronously, or a service uses `REQUIRES_NEW`, changes can commit outside the test method's transaction. Database rollback also cannot recall sent HTTP requests or published events.

When the goal is to verify a commit, let the application transaction complete for real and read the committed data. If you must verify no event is emitted after rollback, check the outbox/broker per system design and use a correlation ID to bound observation scope.

## 10. Adding Messaging Without Making Tests Flaky

Using Kafka/RabbitMQ modules runs a real broker; for an integration test to be meaningful, you still must verify these business steps:

1. **Producer:** message is serialized with the right schema, key/topic/routing.
2. **Broker:** message is sent through the module-provided endpoint; publish/ack follows contract.
3. **Consumer:** receives and deserializes the real message and processes data accurately.
4. **Persistence:** final business changes are readable.
5. **Errors:** invalid payloads, duplicates, timeouts, retries, and DLQ follow designed policies.

Do not merely verify `producer.send(...)` was invoked, as that only checks a method call.

To wait for consumer processing, use bounded-timeout polling such as Awaitility:

```java
// Earlier, the test published OrderCreated with a unique orderId.
await()
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() ->
        assertThat(inventoryRepository.existsByOrderId(orderId))
            .isTrue()
    );
```

This snippet is a conceptual example requiring `org.awaitility:awaitility`, repository beans, and system test fixtures. Do not treat 15 seconds as a universal CI standard; tune based on measured timings and record event IDs/correlation IDs for diagnostics.

### 10.1. At-Least-Once Delivery and Duplicate Message Handling

Messaging systems frequently experience duplicate deliveries during retries or lost acknowledgments. A test with a real broker should include at least one case sending **the same event ID** twice and verifying the consumer does not produce two business side effects if the system promises idempotency.

If you need to guarantee only committed orders are published, test actual transactions and the outbox; using a broker container alone does not solve consistency between PostgreSQL and messaging.

## 11. Dependency Management and CI Configuration

When adding Testcontainers to a Java project, keeping dependencies aligned is just as important as the test code:

- **Testcontainers core** contains foundational APIs like `GenericContainer`.
- **JUnit Jupiter integration** provides `@Testcontainers` and `@Container`.
- **Dedicated modules** such as PostgreSQL/Kafka/... have their own dependencies depending on major version.
- **Actual drivers/clients** (PostgreSQL JDBC, Jedis, Kafka client, RabbitMQ client) must still be on the test runtime classpath.
- **Spring Boot Test / Spring Boot Testcontainers** provide Spring TestContext integration and service connections in compatible versions.

Example *pattern* in Gradle Kotlin DSL for a Testcontainers Java 1.x project with a BOM/dependency management controlling versions:

```kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:testcontainers")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")

    // If testing Redis with Jedis, add jedis per project version/BOM.
    // If using @ServiceConnection, add spring-boot-testcontainers.
}
```

The example intentionally omits explicit versions because they depend on the version set your project selects. With Testcontainers 2.x, **re-verify artifact and package names** before copying this snippet; do not assume it works verbatim across all major versions.

### 11.1. What Does a CI Runner Need?

| Requirement | Why it is needed |
|---|---|
| Accessible container runtime | Testcontainers must be able to create containers |
| Approved image pull permissions | Test dependencies come from image registries |
| Sufficient CPU/RAM/storage | PostgreSQL, Kafka, and Elasticsearch have differing resource needs |
| Connectivity to image registry or proper cache | Prevents pull/quota failures or excessive setup times |
| Container and network cleanup policy | Prevents orphaned resources after cancelled jobs |
| Test-dedicated secrets | Keeps production credentials out of test environments |
| Logs and test reports | Separates container startup failures from business bugs |
| Reproducible version configuration | Dev and CI use matching images/drivers/schemas |

In some CI setups, Docker-in-Docker, Docker sockets, or remote runtimes are restricted. Configure validly for that infrastructure. Without a container runtime, Testcontainers cannot start services; this is an environment error and does not automatically imply repository/service code is broken.

Do not disable cleanup/resource reaper mechanisms just to make CI “green” without understanding runner policies. Inspect the exact cause of container execution permissions and how CI manages lifecycles, then configure accordingly.

### 11.2. Keeping Suites Fast and Capable of Catching Bugs

A sensible layering approach:

| Tier | Tests | Recommended frequency |
|---|---|---|
| Fast | Unit, slice/controller tests, validation | Every commit |
| Database/cache integration | Spring context + PostgreSQL/Redis containers | Every PR for critical flows |
| Messaging integration | Producer/consumer + broker container | Every PR or corresponding pipeline group |
| Extended integration | Multiple services, transactions/outbox, external errors | Scheduled or pre-release |
| Deployment smoke | Critical flows on deployed environment | Post-deploy |

Measure image/container startup times, migrations, total suite duration (p50/p95), flaky rate, and rerun counts. When a suite slows down, start only needed dependencies, review appropriate Spring context/container reuse, trim redundant fixtures, and avoid having full-stack tests duplicate assertions already proven at narrower integration layers.

## 12. Diagnosing Common Testcontainers Failures

| Symptom | Possible cause | How to inspect/fix |
|---|---|---|
| “Could not find a valid Docker environment” | Docker runtime unavailable or inaccessible | Verify runner has compatible runtime and permissions |
| Passes only if PostgreSQL is installed locally | App still hardcodes `localhost:5432` | Register JDBC URL from container and inspect active properties |
| Redis test fails with connection refused | Used internal port instead of mapped port | `getHost()` + `getMappedPort(6379)` after start |
| Container started but test times out | Service not ready yet or query waiting on migration | Use proper wait strategy; inspect startup logs |
| Kafka client fetches metadata then disconnects | Wrong advertised listeners/port mapping | Prefer Kafka module and bootstrap servers from module |
| Passes alone, fails in suite | Spring context cache uses connection from stopped container | Align container/context lifecycles and inspect cache |
| Fails only in parallel | Shared fixtures, topics, groups, or DB schema | Use unique keys/correlation IDs; isolate resources, tune concurrency |
| New image causes mass test failures | Floating tag or changed service/driver version | Pin versions, check migration/compatibility |
| CI slow during setup | Too many image pulls/container startups | Cache images, group contexts, measure resources |
| Test passes yet actually hits external DB | Wrong property override precedence or local env leak | Log connection targets safely, inspect container datasource |
| Tests stop cleaning up when job is cancelled | Improper runner/cleanup lifecycle | Add lifecycle cleanup and orphan resource pruning |

**Do not automatically increase timeouts before finding the root cause.** Many issues stem from wrong ports, stopped containers, improper readiness checks, or shared resources; extending wait times only delays the failure.

## 13. Practical Exercise: Choosing How to Start Dependencies

**Context:** a Spring Boot service has three integration branches:

- `OrderRepository` saves orders to PostgreSQL.
- `SessionCache` stores session keys in Redis.
- `OrderEventPublisher` emits `OrderCreated` to Kafka for Inventory consumer processing.

Choose containers for each goal and design assertions. One reference solution:

| Test | Container | Business assertions | Isolation approach |
|---|---|---|---|
| Create and read order | `PostgreSQLContainer` | DB has order, items, and committed status | Unique IDs, test cleanup/schema |
| Store and read session | Redis `GenericContainer` | `SessionCache` returns proper data, TTL per contract | Key prefix/UUID and cleanup |
| Publish/consume event | Matching Kafka module | Inventory has exactly one reservation after event | Unique event ID, consumer group/topic policy |
| Temporary Redis outage | Redis container or controlled fault-injection tool | Service fallback/timeout matches contract | Do not break other tests using the container |
| Multi-service application deploy | Containerized stack or ephemeral environment | Networking/config and business path work | Per-run namespace, database, broker resources |

### 13.1. Implementation Requirements

1. Create a Redis test class using `GenericContainer`, declaring port and readiness.
2. Create a PostgreSQL test class using `PostgreSQLContainer` and `@DynamicPropertySource`.
3. Run each test individually then run the full suite; compare timings and errors.
4. Add a duplicate-event test on Kafka if the exercise includes a broker.
5. Try replacing JDBC/Redis connection values with a fixed port to see why tests become machine-dependent.
6. Prove cleanup: running the tests twice consecutively does not alter results.

You do not need to spin up every dependency in every class. Each test should target **one clear integration risk**, a minimal fixture, and assertions proving the outcome across the boundary.

### 13.2. Self-Assessment Questions

- Why does `withExposedPorts(6379)` not mean the host listens on port 6379?
- Why is Kafka usually better suited to a dedicated module than a `GenericContainer` exposing arbitrary ports?
- When is `Wait.forListeningPort()` sufficient and when should you wait for HTTP readiness?
- Why can Spring TestContext caching fail when a static container stops after a test class?
- When a message is delivered twice, does a real container automatically guarantee only one side effect?
- When do you need a separate database/container instead of just generating unique UUID keys in the same database?
- Which aspects of production remain untested even when running an image matching production?

## 14. Checklist Before Bringing Testcontainers Tests into CI

- [ ] Identified the boundary and classes of bugs to catch using real dependencies.
- [ ] Chose `GenericContainer` or a dedicated module based on required configuration level.
- [ ] Image version/architecture is appropriate and managed under control.
- [ ] Clients use connection details from the container rather than fixed host ports.
- [ ] If multiple containers exist, distinguished host mapped ports from container network aliases.
- [ ] Readiness checks confirm the actual service is ready, with bounded timeouts and logs.
- [ ] Container lifecycle is compatible with Spring TestContext/caching and JUnit execution cadence.
- [ ] Fixtures/keys/event IDs are independent, with scoped cleanup or isolation.
- [ ] Verified transaction/commit, retry, and duplicate behaviors where those are risks to guard against.
- [ ] Testcontainers dependencies, drivers/clients, and modules use a compatible version set.
- [ ] CI runners have a container runtime, quotas, image permissions, and a resource cleanup strategy.
- [ ] Execution metrics and diagnostics distinguish application bugs from environment errors.
- [ ] Tests can run individually, repeatedly, and within the full suite with identical results.

## Conclusion

`GenericContainer` is a flexible tool for starting and configuring virtually any service with a Docker image. **Service-specific modules** provide built-in knowledge of connecting and initializing PostgreSQL, Kafka, RabbitMQ, and similar systems, reducing manual configuration and endpoint/port errors. To build trustworthy integration tests, picking the right container is only the first step: you must also configure readiness, pass connection details into Spring TestContext, manage JUnit lifecycles, isolate fixtures, and verify side effects across transactions or messaging. When those elements are clearly designed, Testcontainers keeps tests grounded in real interactions while remaining stable enough for regular CI runs.
