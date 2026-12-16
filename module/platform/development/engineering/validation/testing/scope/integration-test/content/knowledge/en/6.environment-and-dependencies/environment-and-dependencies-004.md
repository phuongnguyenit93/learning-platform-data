# Checking Readiness Instead of Only Checking Process Startup

## 1. Why "Running" Does Not Mean "Ready"

In systems using Spring Boot, PostgreSQL, Kafka, and external HTTP services, integration tests must genuinely cross critical boundaries among APIs, services, databases, and messaging. Consequently, a test is only reliable when dependencies are **ready to execute the operations the test will request**, not simply because a process or container has been created.

For example, a CI pipeline has just started PostgreSQL, Kafka, and the ordering application. Process checks all report success, yet the first `POST /orders` request fails:

- PostgreSQL has opened port 5432, but migrations have not created the `orders` table yet.
- The Kafka broker accepts TCP connections, but topics or metadata are not yet ready for producers/consumers.
- The Spring Boot JVM is active, yet the application context has not finished initialization.
- The HTTP mock server has opened its port, but the stub for `POST /shipments` has not been registered yet.
- The application returns HTTP `200` on a simple health endpoint while its database connection is failing.

This error does not necessarily lie in the business logic under test; the test may fail purely because of the **environment's state at trigger time**.

This lesson belongs to the **Environment and Dependencies** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, aimed at building integration suites using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to test real interactions reliably in CI.

After this lesson, you will be able to:

1. Distinguish `started`, `alive`, `ready`, and the capability to complete a business operation.
2. Identify readiness checks needed for databases, message brokers, HTTP stubs, and Spring applications.
3. Choose startup strategies and readiness probes for Testcontainers.
4. Design wait loops with **clear success criteria, bounded timeouts, and failure diagnostics**.
5. Avoid race conditions across infrastructure startup, migrations, consumers, and test execution.
6. Define the readiness needed for CI without turning readiness checks into uncontrolled end-to-end tests.

## 2. Four Commonly Confused States

### 2.1. Started — The Process Has Been Created

The process or container has a PID, the JVM has launched, `docker start` has returned, or the container status is `running`. This proves the OS launched a process, **not** that the application can handle requests.

### 2.2. Alive — The Process Is Still Functioning

*Liveness* answers: "Is the application stuck or in an unrecoverable state requiring a restart?"

A liveness probe normally checks internal process health that recovery can fix. Liveness should not depend on every external system staying up: when a shared database goes down, restarting all instances simultaneously usually cannot fix the database and can worsen the outage.

### 2.3. Ready — Able to Serve the Requested Class of Work

*Readiness* answers: "Can this instance accept the expected traffic or work right now?"

An instance can be **alive yet unready**, for instance while connecting to a database, warming a cache, or completing a mandatory initialization step. In Kubernetes, readiness probes typically decide whether a pod is listed as an endpoint ready to receive traffic. Readiness does not mean the entire system's functionality has been verified.

### 2.4. Functional Readiness — The Target Integration Operation Can Execute

For integration tests, you sometimes need something deeper than a health endpoint:

- The database can actually run the queries or transactions the test requires.
- Schema and migrations are sufficient for repositories to function.
- Kafka topics and serialization are ready to send/read records.
- HTTP stubs have registered the right responses for the scenario.
- Consumers have subscribed and can process messages, confirmed by business outcomes.

**Functional readiness is not a mandatory framework term**, but our label here for "meeting the prerequisites to perform the specific operation under test."

| Signal | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| Container `running` | Container process exists | App opened ports, auth, schema, broker routing |
| TCP port open | A process accepts TCP connections | Protocol handshake, authorization, queries, or business operations |
| HTTP `200` from simple endpoint | That endpoint responds | Other dependencies and business flows work |
| Spring liveness `UP` | Alive state per configured probe | Ability to accept traffic, database readiness |
| Spring readiness `UP` | Conditions in readiness group pass | Dependencies excluded from that group |
| `SELECT 1` on PostgreSQL | Can connect and run basic SQL | Business tables, migrations, and constraints are correct |
| Writing and reading test data | Specific data path works | Every other business path also works |

How deep to probe should match **test goals and integration risks**, rather than always invoking a full end-to-end flow.

## 3. Realistic Startup Timeline

A system typically passes through several milestones:

~~~mermaid
sequenceDiagram
    participant CI as CI/JUnit
    participant DB as PostgreSQL
    participant K as Kafka
    participant APP as Spring Boot

    CI->>DB: Start container
    CI->>K: Start container
    DB-->>CI: Container running
    K-->>CI: TCP port open
    Note over DB,K: Only initial signal completed
    CI->>DB: JDBC connect + SELECT 1
    DB-->>CI: Query succeeded
    CI->>K: Query topic metadata
    K-->>CI: Topic/partition ready
    CI->>APP: Start application context
    APP->>DB: Flyway/Liquibase migration
    DB-->>APP: Migration completed
    APP-->>CI: Application ready
    CI->>APP: Send business request
    APP-->>CI: Result to assert
~~~

Different orderings can occur depending on configuration:

- Container started before the network service is listening.
- Socket listening before users/permissions/topics are initialized.
- Database accepting connections before schema migrations run.
- Application context initialized before consumer groups can process the first message.
- Readiness endpoint returning `UP` while dependencies **excluded from the readiness group** are down.

Therefore, distinguish clearly between **prerequisites to run the test** and **the outcome the test itself must verify**.

## 4. Readiness Must Tie to a Specific Contract

Ask:

> What operation does the test intend to execute, which dependencies must serve that operation, and what signal proves they are ready enough?

Examples:

| Component | Too-Weak Condition | Need-Based Readiness Check | When to Go Deeper? |
| --- | --- | --- | --- |
| PostgreSQL | Container running / 5432 open | JDBC connection authenticates and executes `SELECT 1` | Query real tables or migration version when test depends on schema |
| MySQL | `mysqld` running | Driver connects and executes query | Check collation, isolation, relevant schema/migrations |
| Redis | Port 6379 open | Client authenticates and `PING` succeeds | `SET/GET` with unique prefix if test needs write/TTL capability |
| Kafka | Bootstrap port open | Admin client fetches metadata for required topics/partitions | Producer sends record and test consumer receives it when testing messaging |
| RabbitMQ | Management port open | Client opens connection and channel; required exchange/queue exist | Publish/consume with real routing key and ack |
| HTTP stub (WireMock) | Stub port listening | Stub server serves admin/ready endpoint and scenario mappings are registered | Verify captured request from application |
| External HTTP provider | DNS resolve or TCP connect | Separate contract/sandbox test if truly needed | Specific business transaction; avoid Internet dependency on every PR |
| Spring Boot | JVM/process running | Appropriate application readiness state or HTTP readiness probe | Send integration request for the protected feature |
| Background consumer | Thread/listener created | Subscription/consumer group ready when protocol supports it | Publish test event and observe post-processing state |
| Migration | Migration tool started | Target schema version or relevant tables meet conditions | Run queries/repositories against real schema |

Never place a readiness probe with major side effects (such as creating real orders) inside a continuously polled health endpoint. When behavior must be verified, put it in a **dedicated test** with fixtures, isolated data, and cleanup.

## 5. Three Readiness Layers in an Integration Test Suite

### Layer 1 — Infrastructure Ready for Protocol

Can create a JDBC connection, open a Kafka client, Redis client, or HTTP stub connection. This is the minimal layer to avoid hitting services incapable of accepting requests.

### Layer 2 — Dependencies Ready for Schema/Configuration

Ensure everything the test will use exists:

- Tables, indexes, and migration versions are valid.
- Topics/exchanges/queues have required configuration.
- Stub mappings for exact request/response pairs are registered.
- Credentials, permissions, and namespaces are valid.

### Layer 3 — System Ready for Scenario

Send a real operation across the boundary under test and assert outputs. This is the **integration test itself**, not merely a readiness probe. For example, call an order creation API and check database and outbox, or publish a message and wait for the consumer to update state.

~~~mermaid
flowchart TD
    S[Start dependency/process] --> P{Protocol ready?}
    P -- No --> W[Poll with deadline and error info]
    W --> P
    P -- Yes --> C{Schema/config ready?}
    C -- No --> W2[Poll or fail fast depending on error type]
    W2 --> C
    C -- Yes --> T[Run integration scenario]
    T --> A{Result matches contract?}
    A -- Yes --> OK[Test PASS]
    A -- No --> FAIL[Test FAIL with logs and correlation ID]
~~~

Readiness polling loops have a **bounded deadline**. Never wait indefinitely, and never mask fixed configuration errors with unlimited retries. Once dependencies are ready, the test can still fail due to business bugs; do not conflate the two failure types.

## 6. Testcontainers: Startup Strategy and Readiness Verification

### 6.1. Docker Started Is Not the End of Initialization

Testcontainers provides *wait strategies* to determine when a container is considered started enough for use:

- `Wait.forListeningPort()`: waits for an internal container port to listen; suitable for some simple services.
- `Wait.forLogMessage(regex, times)`: waits for a specific startup log signal; requires version-stable regexes.
- `Wait.forHttp(path)`: waits for an HTTP response satisfying status, body, or TLS conditions per config.
- `Wait.forHealthcheck()`: relies on Docker HEALTHCHECK if the image defines a valid one.
- Specialized container default wait strategies: many Testcontainers modules know the service's startup signals and are better than "container running."

**Note:** container startup wait mechanisms and verifying business readiness are two distinct layers. A wait strategy may complete before schemas are migrated or broker topics are created.

### 6.2. PostgreSQL Testcontainers Example

The following is a standalone test under these assumptions: the Spring Boot application uses PostgreSQL, Flyway/Liquibase is configured to create table `orders` when the Spring context starts, and `POST /api/orders` exists. The example uses JUnit 5, Spring Boot Test, JDBC, AssertJ, and Testcontainers.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class OrderWithPostgresIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired MockMvc mvc;

    @Test
    void acceptsOrderAfterDatabaseAndSchemaAreReady() throws Exception {
        // Protocol/readiness check: JDBC can execute a query.
        Integer one = jdbc.queryForObject("SELECT 1", Integer.class);
        assertThat(one).isEqualTo(1);

        // Verify schema exists rather than looking only at port 5432.
        String ordersTable = jdbc.queryForObject(
                "SELECT to_regclass('public.orders')", String.class);
        assertThat(ordersTable).isNotNull();

        // Actual integration test: trigger API and observe DB.
        String id = UUID.randomUUID().toString();
        String json = """
            {
              "clientOrderId": "%s",
              "sku": "BOOK-001",
              "quantity": 1
            }
            """.formatted(id);

        mvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(json))
            .andExpect(status().isCreated());

        Integer count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM orders WHERE client_order_id = ?",
                Integer.class, id);
        assertThat(count).isEqualTo(1);
    }
}
~~~

This snippet uses a real container, real Spring context, and the HTTP path via `MockMvc`. It verifies **database/schema presence and API persistence**. `MockMvc` does not use real HTTP sockets; when testing network/server behavior, switch to `@SpringBootTest(webEnvironment = RANDOM_PORT)` and a real HTTP client.

**Important ordering point:** with `@SpringBootTest`, the Spring context must start successfully before the `@Test` method body runs. If migrations fail during context startup, the test fails **before** reaching the `SELECT 1` assertions. This is a useful signal: readiness was not met because the system could not boot; do not attempt to invoke business paths when the context fails.

Do not add `@Transactional` by default on this test. If the test transaction rolls back at the end of the test, reads within the same transaction can observe uncommitted data; when testing durable persistence behavior, understand and separate commit boundaries.

### 6.3. Adding Wait Strategies for Services with HTTP Readiness Endpoints

Suppose an **HTTP dependency service** (not the Spring app under test) exposes `GET /ready`, returning HTTP `200` only once all its mandatory components are ready:

~~~java
import java.time.Duration;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;

GenericContainer<?> dependency = new GenericContainer<>("example/service:1.0")
        .withExposedPorts(8080)
        .waitingFor(
                Wait.forHttp("/ready")
                    .forPort(8080)
                    .forStatusCode(200)
                    .withStartupTimeout(Duration.ofSeconds(90))
        );
~~~

This is an illustrative configuration; `example/service:1.0` is just a placeholder and must be replaced with an actual image providing `/ready` and an appropriate timeout. In Testcontainers, `forPort(8080)` targets the container-internal port of the service in the wait strategy.

If the endpoint returns `200` before the service finishes initializing its schema, that wait strategy remains too weak. Conversely, if the readiness endpoint is accurate and stable, relying on it is usually clearer than guessing from startup logs.

### 6.4. Readiness Failures Must Emit Diagnostic Signals

When a container wait expires, capture:

- Running image/version, port configuration, container name, and actual mapped ports.
- Container logs, especially database/broker initialization output.
- Detailed wait strategy failure message, including startup timeout.
- Connection configuration properties with **secrets masked**, without printing passwords/tokens in logs.
- If the Spring context failed: whether the cause was migrations, configuration, bean creation, or network clients.

A "port 5432 unreachable" message should be clearly distinguished from "relation orders does not exist," since remediation differs completely.

## 7. Spring Boot: Readiness Probes Differ from Liveness Probes

### 7.1. ApplicationAvailability and Spring Boot Actuator

Spring Boot provides availability states such as `LivenessState` and `ReadinessState`, observable via health probes when using Spring Boot Actuator with appropriate configuration. When Actuator health probes are enabled, commonly used endpoints are:

~~~text
GET /actuator/health/liveness
GET /actuator/health/readiness
~~~

An application can be alive yet unable to accept traffic: `liveness = UP` while `readiness = OUT_OF_SERVICE` (the resulting HTTP code depends on health status mappings and configuration).

An illustrative configuration:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
  endpoints:
    web:
      exposure:
        include: health
~~~

For the endpoint to be reachable, Actuator must be in dependencies, and security/management port/path settings must permit access. Status detail and HTTP status codes depend on health groups, status mappings, and the application.

### 7.2. Default Readiness Does Not Automatically Check Every Dependency

The standard readiness group does not mean "database, Kafka, Redis, and every partner have been checked." In common Spring Boot configurations, the readiness probe reflects `readinessState`; other `HealthIndicator` beans are **not automatically added to the readiness group**. Consequently:

- `readiness = UP` can coexist with an unreachable database if the database is not in the group and the app has not transitioned its readiness state.
- To make health readiness reflect DB state, configure health groups, write custom indicators, or manage readiness state per application policy.
- Do not mechanically add every external dependency to the readiness probe: one failing shared dependency can pull every instance out of traffic simultaneously, causing a broader outage.

Example adding database health to the readiness group **only when the database is mandatory for that traffic class and operations has weighed DB outage behavior**:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,db
  endpoints:
    web:
      exposure:
        include: health
~~~

This is a design choice driven by business requirements and operational strategy, not a mandatory default. In production, a *graceful degradation* policy may be preferable to marking every pod unready when an optional dependency disconnects.

### 7.3. Example: Checking the Readiness Endpoint Over Real HTTP

To confirm a real Spring Boot instance reports readiness over its HTTP server:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.ResponseEntity;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class ApplicationReadinessHttpTest {

    @Autowired TestRestTemplate rest;

    @Test
    void readinessEndpointReportsUp() {
        ResponseEntity<String> response = rest.getForEntity(
                "/actuator/health/readiness", String.class);

        assertThat(response.getStatusCode().is2xxSuccessful()).isTrue();
        assertThat(response.getBody()).contains("\"status\":\"UP\"");
    }
}
~~~

Prerequisites: Actuator is installed, probes are enabled, the endpoint is not blocked by security or the test supplies valid credentials, and the JSON response matches the configured shape. When management APIs use a separate port, URL construction must adjust accordingly.

This test checks the **readiness endpoint contract**, not that all business APIs work. An API order-creation call followed by a post-commit database read tests that business path.

## 8. Kubernetes: Startup, Liveness, and Readiness Do Not Replace One Another

In container orchestration environments, the three probe types have distinct roles:

| Probe | Question | Consequence on Failure |
| --- | --- | --- |
| Startup | Has the application finished its necessary startup phase? | While startup probe has not succeeded, Kubernetes delays liveness/readiness; exceeding threshold may restart the container |
| Liveness | Does the process need to be restarted? | Kubernetes may restart the container |
| Readiness | Is the pod ready to receive traffic via the Service? | Unready endpoints are removed from traffic-serving endpoint lists |
 
Kubernetes template using Spring Boot Actuator:

~~~yaml
startupProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  periodSeconds: 5
  failureThreshold: 24

livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  periodSeconds: 10
  failureThreshold: 3

readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: 8080
  periodSeconds: 5
  failureThreshold: 3
~~~

This is an illustrative excerpt inside a Kubernetes container spec; intervals, paths, ports, and security must be tuned to the application. If Actuator runs on a separate management port, consider serving health probes on the application port to avoid situations where the management server is ready while the application HTTP server cannot accept requests.

**Do not treat passing probes as end-to-end certification.** Startup/liveness/readiness probes govern lifecycle and traffic routing; integration tests must still assert every critical behavior.

## 9. Messaging Readiness: Accepting Connections Is Not Enough

### 9.1. Kafka: Bootstrap Differs from Topic Metadata and Consumer Processing

An open Kafka port only proves the broker or proxy accepts TCP connections. For producer/consumer integration tests, additionally verify:

- The Admin client can communicate with the cluster.
- Required topics exist; partition and replication counts match the test environment.
- The producer serializes and sends the message to the topic, with broker ack per configuration.
- The consumer deserializes and executes the expected side effect, if that boundary is under test.

Example fetching topic metadata with Kafka `AdminClient` (logic illustration with a client configured with `bootstrap.servers`):

~~~java
try (AdminClient admin = AdminClient.create(kafkaProperties)) {
    var descriptions = admin.describeTopics(
            java.util.List.of("orders.created"));
    var topic = descriptions.allTopicNames()
            .get(10, TimeUnit.SECONDS)
            .get("orders.created");

    assertThat(topic.partitions()).isNotEmpty();
}
~~~

In the example, `kafkaProperties` must be a valid `Properties` or `Map<String,Object>` for the Kafka client carrying the broker address from Testcontainers. Imports for `AdminClient`, `TimeUnit`, and AssertJ must be present in the enclosing class. Succeeding metadata shows the topic is administratively ready, **not** that consumer listeners have processed anything.

If the test requires a consumer to process an event, trigger the business action and wait for final state:

~~~java
kafkaTemplate.send(
        "payments.captured", eventId, event
).get(5, TimeUnit.SECONDS); // Producer ack, not consumer completion.

await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(orderProbe.statusOf(orderId)).isEqualTo("PAID"));
~~~

`await()` comes from Awaitility. This is a conceptual snippet inside a scenario where `orderId`, `eventId`, and `event` fixtures are already defined, not a standalone JUnit class.

### 9.2. Consumer Group and Startup Race

When a test sends a message immediately after the Kafka container is ready, the consumer may not yet be assigned partitions or have completed subscription. Depending on offset/reset semantics and topic settings, the record may be read late or skipped.

Ways to mitigate this risk:

- Ensure topics are created before producers/consumers use them.
- When truly necessary, wait until the listener container has started and holds partition assignments via Spring Kafka facilities (e.g., querying the listener container/assignments).
- Use explicit consumer groups and offset strategies independent of prior tests.
- For consumer tests, insert and commit fixtures first, publish an event with a unique ID, then await the business outcome with a deadline.
- Never put `Thread.sleep(5000)` as a fixed readiness prerequisite.

If a test specifically aims to verify consumer subscription and processing, **waiting for assignment itself is a precondition**, while the proper state transition is the business assertion.

### 9.3. RabbitMQ and Redis

With RabbitMQ, an open TCP socket does not prove exchanges/queues/bindings exist. Readiness may require opening a channel and verifying the target queue/exchange exists before running publish/consume in dedicated tests.

With Redis, `PING` verifies protocol and authentication, not write permissions. If the test requires cache writes, write/read a uniquely prefixed key with a TTL and clean it up; this is test-scoped functional verification—avoid `FLUSHALL` on shared Redis.

## 10. HTTP Stubs and External Services: "Port Ready" Does Not Mean Mappings Exist

An integration test with a real HTTP client and WireMock can be structured as:

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant W as WireMock
    participant A as Spring application
    participant D as Database

    T->>W: Start stub server
    W-->>T: Listening
    T->>W: Register POST /shipments mapping
    W-->>T: Mapping registered
    T->>A: Trigger create shipment
    A->>W: POST /shipments
    W-->>A: 201 + tracking code
    A->>D: Save tracking code
    T->>W: Verify captured request
    T->>D: Assert shipment state
~~~

The issue here is **scenario readiness**: WireMock running is insufficient; response mappings must be registered before the app sends requests.

A clean structure:

1. Start the stub server on an appropriate port.
2. Register mappings in `@BeforeEach` or the `Given` step.
3. Send requests via the application's real HTTP client.
4. Assert captured requests and persisted outcomes.
5. Reset mappings/request journal within proper scope before the next test.

When tests run in parallel, provide dedicated stub servers or isolate requests/namespaces. If multiple tests reset the same WireMock server, they can wipe each other's mappings and journals even though the server is always "ready."

With real providers, avoid making every PR depend on the Internet or unstable sandboxes. When testing the client's contract, controlled stubs are usually better. Reserve separate tests for compatibility against real partner systems.

## 11. Conditional Waiting: Polling Instead of Fixed Sleeps

### 11.1. The Problem with `Thread.sleep`

Example:

~~~java
Thread.sleep(5000);
assertThat(orderProbe.statusOf(orderId)).isEqualTo("PAID");
~~~

This snippet has two flaws:

- If the consumer finishes in 100 ms, the test still wastes nearly 5 seconds.
- If CI is overloaded and the consumer needs more than 5 seconds, the test fails even though the product is right.

A fixed `sleep` never asks "is the system ready yet?".

### 11.2. Anatomy of Proper Polling

A reliable polling mechanism needs:

- **A verifiable condition:** e.g., JDBC `SELECT 1`, topic metadata present, order `status = PAID`.
- **Total timeout:** a bounded deadline appropriate for startup or the operation.
- **Poll interval:** spaced enough to avoid excessive load yet responsive.
- **Error classification:** retry transient errors (connection refused at startup); fail fast on invalid config, missing credentials, or broken migrations.
- **Timeout diagnostics:** dependency, endpoint, test ID, elapsed time, last observed state, and relevant logs.

Awaitility example waiting for an asynchronous state:

~~~java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(250))
    .untilAsserted(() -> {
        String status = orderProbe.statusOf(orderId);
        assertThat(status)
            .as("order %s must become PAID", orderId)
            .isEqualTo("PAID");
    });
~~~

If the condition is not reached, Awaitility ends with a timeout/condition failure rather than hanging indefinitely. For obvious configuration errors like `authentication failed` or schema migration failure, fail fast rather than polling for an error that cannot resolve itself.

### 11.3. Startup Timeouts Differ from Operation Timeouts

Do not use the same timeout for every step:

| Operation | Timeout Type | Design Example |
| --- | --- | --- |
| Start PostgreSQL container | Startup timeout | Cap startup in wait strategy/Testcontainers |
| Spring context + migrations | Context/build timeout | CI job timeout and startup logs; fail on migration errors |
| Await Kafka metadata | Bounded readiness timeout | AdminClient future with deadline |
| API returns response | HTTP client timeout | Connection + response timeout |
| Consumer updates order | Business convergence timeout | Awaitility polling DB by ID |
| Entire CI job | Job timeout | Final safety cap, with artifacts on failure |

Timeouts must be measured on CI and calibrated to real resources. Huge timeouts do not create stability when the root cause is a startup race or broken dependency.

## 12. Readiness and Fixtures Must Be Designed Together

Distinguish three moments of data creation:

1. **Infrastructure initialization:** database/broker/containers are opened.
2. **Schema/config preparation:** migrations, topics, queues, HTTP mappings, and namespaces are ready.
3. **Scenario fixture creation:** `PENDING` order, event ID, payment ID, or specific preconditions.

If fixtures are inserted before migrations finish, "table not found" errors say nothing about business quality. If fixtures are committed after the consumer begins processing, the consumer may read before the row is visible.

A standard sequence for a consumer test:

~~~text
Start PostgreSQL + Kafka
→ Wait protocol readiness
→ Migrate schema, ensure topic
→ Start Spring listener/consumer
→ Create and COMMIT pending order fixture
→ Publish PaymentCaptured event (unique eventId)
→ Await order state = PAID
→ Assert idempotency/correlation
→ Cleanup test-owned resources
~~~

For HTTP API tests, do not manually insert order fixtures via SQL if order creation itself is the behavior under test; the API must be the main trigger. Readiness merely prepares the environment so the test runs validly.

### 12.1. Transactions Between Test and Application

With Spring-managed transactions:

- `@Transactional` on tests typically rolls back test transactions afterward, fitting certain repository tests.
- Processing through a real HTTP server or Kafka consumer runs in separate transactions; test rollback does not automatically delete server/consumer writes.
- When verifying "was committed," read using an independent connection/transaction after the action completes.
- For outbox atomicity logic, include controlled failure tests proving both order and outbox roll back together.

Successful database readiness does not guarantee the scenario's transaction boundary is correct. The two goals must be evaluated separately.

### 12.2. Data Isolation During Parallel Execution

Use unique IDs and namespaces:

~~~java
String clientOrderId = UUID.randomUUID().toString();
String eventId = UUID.randomUUID().toString();
String redisPrefix = "it:" + UUID.randomUUID() + ":";
~~~

Readiness checks should have **minimal state impact**. If probing requires writing test data, use dedicated keys/schemas, TTLs, and cleanup. Avoid `TRUNCATE` on shared tables, `FLUSHALL`, or global Kafka offset/topic resets while other tests run.

## 13. Integrating Readiness into the CI Pipeline

A pipeline can be organized as:

~~~mermaid
flowchart TD
    A[CI job starts] --> B[Start Testcontainers dependencies]
    B --> C{Infrastructure readiness?}
    C -- No, timeout --> F[Fail with dependency logs]
    C -- Yes --> D[Start Spring context, migrations]
    D --> E{App / test boundary ready?}
    E -- No --> F
    E -- Yes --> T[Run integration scenarios]
    T --> R{Assertions pass?}
    R -- No --> G[Fail with test logs, correlation]
    R -- Yes --> H[Publish test report PASS]
~~~

In CI, apply several principles:

- **Explicit dependencies:** jobs need a working Docker daemon/container runtime, images, and network; surface environment errors early.
- **Meaningful signals:** use wait strategies or health checks representing the protocol the real app uses.
- **Do not run tests when migrations/context fail:** stop at the root cause rather than emitting a cascade of fake business errors.
- **No test-order dependencies:** infrastructure readiness and fixtures must follow clear lifecycles; a separate "warm-up" test must never be an implicit prerequisite for others.
- **Bounded durations:** separate startup/readiness deadlines, request timeouts, and suite limits.
- **Save diagnostics:** JUnit reports, Spring startup exceptions, container logs, and relevant metadata with secrets redacted.
- **Account for parallelism:** contexts/containers may be shared, yet each scenario needs independent data and consumer state.
- **Watch cost:** do not require Kafka readiness in a test that only needs PostgreSQL.

### 13.1. Health Checks Cannot Replace Business Assertions

A CI job passing because `curl /health/readiness` returns `200` only proves the probe met its configured checks. To protect order creation and outbox behavior, you still need tests like:

~~~text
Given: valid order creation request with clientOrderId = X
When: POST /orders
Then: HTTP 201
And: 1 order X is persisted in PostgreSQL
And: 1 corresponding OrderCreated outbox event X is persisted
~~~

Never equate readiness `UP` with success of transactions, SQL constraints, messaging, or HTTP contracts.

## 14. Diagnosing Typical Readiness Failures

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| Container running yet JDBC refused | PostgreSQL not listening yet or wrong host/port | Container logs, `getJdbcUrl()`, wait strategy |
| `SELECT 1` succeeds yet API fails with `relation does not exist` | Migrations did not run, wrong schema, or wrong datasource | Flyway/Liquibase logs, `current_schema()`, `to_regclass` |
| Spring readiness `UP` yet database down | DB not included in health group | Read readiness group config and `/actuator/health` |
| Kafka port open yet producer reports `UNKNOWN_TOPIC_OR_PARTITION` | Topic not created or metadata not ready yet | AdminClient `describeTopics` and topic configuration |
| Producer ack succeeds yet DB unchanged | Consumer not ready, async delay, or handler error | Consumer assignments/logs, poll DB by event ID |
| WireMock listening yet app receives 404 | Stub mapping not registered or wrong URL/path | Inspect stub mappings and captured requests |
| Fails only in CI, passes locally | Machine load, race, shared state, or networking | Correlation IDs, startup timeline, resource stats, logs |
| Times out after multiple retries | Dependency never becomes ready or condition is wrong | Last error, fail-fast logic, per-operation timeouts |
| Fails when run in parallel | Cleanup/reset or consumer group/shared fixture collision | Separate namespaces, keys, groups, DB state, and cleanup order |
| Liveness fails during database outage | Liveness probe improperly depends on DB | Separate health groups and restart policy |

When spotting flaky tests, identify **readiness of what** and **verified by which signal** before increasing sleeps or timeouts.

## 15. Anti-Patterns to Avoid

### 15.1. "Start Succeeded Is Good Enough"

~~~java
container.start();
callBusinessApi();
~~~

This relies on whatever "start" the container API actually guarantees. If a dependency needs post-start initialization, add readiness at the right layer.

### 15.2. Guessing Wait Durations

~~~java
Thread.sleep(10000);
~~~

Long waits never fix permanent config errors and slow down tests. Wait on a **defined condition** with a deadline.

### 15.3. Overly Shallow Health Checks

~~~text
GET /health -> 200 OK
~~~

If an endpoint always returns 200 as soon as the web server opens, it reflects neither database, broker, nor business readiness. Know what the endpoint actually checks.

### 15.4. Overly Broad Health Checks with Side Effects

A readiness probe invoking the entire order, payment, and shipping workflow every few seconds generates junk data and cross-dependencies. Keep readiness lightweight and non-destructive; verify business workflows through integration scenarios with fixtures/cleanup.

### 15.5. Putting Every Dependency into Liveness

When a shared dependency fails, restarting every pod adds load and obscures the symptom. Liveness drives restart decisions; readiness drives traffic routing; functional tests decide whether the system performs the right behavior.

### 15.6. One Global "Test Setup" Preparing Everything

Each test needs only its relevant boundaries. Do not force every test to boot a database, Kafka, Redis, and WireMock just for a single "global ready" state. Split by dependency set to cut CI costs and isolate failures.

## 16. Case Exercises

### Exercise 1 — PostgreSQL Port Open Yet Migrations Fail

The pipeline sees the PostgreSQL container `running` and port 5432 open. Spring Boot fails because migrations lack permission to create an index. The team proposes adding `Thread.sleep(30_000)` before running tests.

**Question:** Classify the error and propose the right wait condition.

**Hint:** this is a configuration/migration error, not a latency requiring waiting. JDBC readiness and Spring startup should fail with the migration exception; do not increase sleep to fix permissions.

### Exercise 2 — Kafka Producer Sends Successfully Yet Consumer Does Not Process

The producer sends `PaymentCaptured` and receives an ack; the test reads the DB immediately, sees the order is still `PENDING`, and fails intermittently.

**Question:** What readiness, observation points, and timeouts should be added?

**Hint:** ensure topic metadata and listener assignments are ready when needed; order fixtures must commit before publishing. After producer ack, use bounded polling to wait for `PAID` state by order ID/event ID. Ack does not prove consumer processing.

### Exercise 3 — WireMock Returns 404 Intermittently

Two tests share one WireMock server and call `resetAll()` in `@BeforeEach`. Under parallel execution, Test A registers a stub right before Test B resets it.

**Question:** Is the failure related to readiness or data isolation?

**Hint:** the server may be completely ready; the failure stems from shared state/mappings being wiped. Use dedicated stubs or serialize/scope resets carefully. Readiness only checks server availability, not that mappings won't be altered by other tests.

### Exercise 4 — Spring Boot Health `UP` Yet API Fails

The application returns `/actuator/health/readiness = UP`, yet `POST /orders` fails because the database is disconnected. The readiness group contains only `readinessState`.

**Question:** Why can this happen, and what should be changed?

**Hint:** the default readiness group does not check every dependency automatically. Consider adding `db` to the readiness group or adopting a readiness policy suited to the traffic class; simultaneously keep integration tests using real DBs to catch persistence bugs. Weigh the risk of a shared DB outage marking all instances unready.

### Exercise 5 — Designing Your Own Readiness Contract

A module requires PostgreSQL, Redis, and an HTTP stub. The behavior under test is "read product from Redis; on cache miss, read from DB." The HTTP stub is not in this flow.

**Task:** select the dependencies that truly need readiness, minimal checks, and business assertions.

**Hint:** check PostgreSQL and Redis as needed; do not start the HTTP stub merely because it exists in the system. Prepare a product with a unique ID in DB, ensure a cache miss or controlled cache state, invoke the service, and assert both output and cache behavior per contract.

## 17. Checklist Before Running Integration Tests in CI

- [ ] Starting points and real dependencies traversed by the test are identified.
- [ ] Readiness contracts for each dependency are expressed in terms of concrete operations.
- [ ] Container `running`, TCP listening, liveness, readiness, and business success are not conflated.
- [ ] Appropriate wait strategies or probes are configured for the images/services used.
- [ ] Startup, readiness, and operation timeouts are bounded; nothing waits forever.
- [ ] Migrations/schemas/topics/queues/stub mappings are ready before scenarios use them.
- [ ] Spring readiness health groups contain the right entries per operational policy.
- [ ] Optional dependencies do not unnecessarily cause readiness/liveness failures.
- [ ] Fixtures are created after the system meets prerequisites and committed at the right moment.
- [ ] Tests query data by unique IDs, immune to false passes from other tests' data.
- [ ] For async consumers, final state is polled instead of using fixed sleeps.
- [ ] Transaction rollback is not used to assert committed data when commits are the goal.
- [ ] Startup/config errors are separated from business errors.
- [ ] Container, migration, context logs, and correlation IDs are collected on failure.
- [ ] Parallel execution does not reset another test's schemas, stubs, topics, or caches.

## 18. Summary

**Readiness must answer "can the operation under test execute yet?" rather than just "has the process started?"** In integration testing, this means verifying the right layers: service/protocol operational, dependent schemas or configs ready, and business scenarios able to run across real boundaries.

Testcontainers manages infrastructure lifecycles and wait strategies; Spring TestContext, Spring Boot Actuator, and probes expose application readiness; JUnit and Awaitility enable explicit waiting with bounded timeouts. Uniquely identified fixtures, accurate transaction boundaries, and isolated data keep results reliable when CI runs in parallel.

Good readiness makes tests **start at the right moment**; good integration assertions prove the system **performs the right behavior**.
