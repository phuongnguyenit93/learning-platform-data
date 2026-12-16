# Wait Strategies, Health Checks, and When Dependencies Are Ready

## 1. “Container Running” Does Not Mean “Ready to Start Testing”

An integration test can fail even when business logic is completely sound: JUnit sends an HTTP request while the server is still booting; Spring DataSource opens a connection before PostgreSQL accepts JDBC; a producer sends a message right after the broker opens its TCP port but before it can serve metadata; or a consumer has not yet been assigned partitions when the test emits an event. These failures often flake in CI because machine speeds, networks, and startup schedules vary.

In the **Testcontainers** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, the goal is to verify real interactions between **APIs, services, databases, messaging, and external dependencies**, using **JUnit 5, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation** for reproducible suites. Therefore, “when should the scenario begin?” must be answered with **observable readiness conditions**, rather than guessing a number of seconds to wait.

Four moments must be distinguished:

1. **Container created and running:** Docker reports status `running`; the process may not have bound its port yet.
2. **Basic protocol accepting connections:** TCP port is open or HTTP endpoint responds; internal business subsystems may not be ready yet.
3. **Dependency ready per test contract:** service-appropriate checks succeed—SQL queries work, HTTP readiness returns healthy, broker serves metadata and topics are ready.
4. **Scenario reaches final outcome:** after the test triggers behavior, DB rows, HTTP responses, or consumer projections match expectations. This is the **business assertion**, distinct from startup waiting.

A reliable test needs **a readiness gate before Act** and **assertions after Act**. Wait strategies help clear the first gate; they cannot replace the second.

### Learning Outcomes

After this lesson, learners will be able to:

- Explain the differences among `running`, `listening`, `healthy`, `ready`, and “scenario completed”.
- Choose `Wait.forListeningPort()`, `Wait.forHttp()`, `Wait.forHealthcheck()`, or `Wait.forLogMessage()` appropriately and recognize each option's limits.
- Understand the role of Docker `HEALTHCHECK`, liveness/readiness probes, and startup timeouts.
- Integrate PostgreSQL Testcontainers with Spring `@DynamicPropertySource` so HTTP tests run against an initialized dependency.
- Design additional readiness for Kafka topics, consumer subscriptions, fixtures, and asynchronous processing.
- Diagnose startup race conditions and manage timeouts, lifecycles, and logs in CI.

## 2. Readiness Layers in an Integration Test

Suppose the application accepts `POST /api/orders`, saves the order to PostgreSQL, emits `OrderCreated` to Kafka, and a consumer populates the `order_projection` table.

```mermaid
flowchart TD
    A["Docker available"] --> B["PostgreSQL/Kafka container running"]
    B --> C["Dependency service ready"]
    C --> D["Spring context + migrations ready"]
    D --> E["Kafka topic + listener ready"]
    E --> F["Given: fixture committed"]
    F --> G["When: POST /api/orders"]
    G --> H["Then: HTTP + DB assertions"]
    H --> I["Then: Awaitility waits for projection"]
```

These steps may overlap during actual startup. The diagram depicts **conditions that must be guaranteed before advancing**, rather than requiring each condition to be a separate sleep command or CI stage.

| Signal level | Observable signal | What it proves | What it does **not** prove |
|---|---|---|---|
| Docker/container | Docker reports `running` | Container process has not exited at check time | That ports are open or the service is ready. |
| TCP | Port connection succeeds | An endpoint accepted a TCP connection | Protocol handshake, authentication, or SQL/message operations work. |
| HTTP | `GET /health` returns expected status | Endpoint handled an HTTP request | That all dependencies and business logic are ready, unless explicitly checked by the endpoint. |
| Docker health | `State.Health.Status == healthy` | `HEALTHCHECK` command met its threshold | That the health check covers the scenario's target risks. |
| Database | JDBC connects and `SELECT 1` succeeds | DB session can run a trivial query | Migrations completed, right schema/permissions exist, business queries are valid. |
| Broker | Kafka client fetches cluster metadata | Broker can handle basic protocol requests | Required topics exist, consumer has partition assignments, messages are processed. |
| Application | Spring context initialized | Beans/startup hooks finished as far as the framework is concerned | Every async flow, downstream service, and scenario fixture is ready. |
| Outcome | DB/event/projection matches assertions | Specific behavior occurred under test conditions | That all edge cases or production operations are correct. |

**Rule for reading logs:** “container started” is a **lifecycle event**, “dependency ready” is a **functional precondition**, and “test passed” is a **conclusion from assertions**. Never substitute one for another.

## 3. What Does a Testcontainers Wait Strategy Do?

Testcontainers Java manages containers and includes mechanisms to **wait before completing the start call**. With `GenericContainer`, the default typically uses a listening-port check for exposed ports; specialized modules like `PostgreSQLContainer` include startup/readiness logic tailored to that technology. When another condition is needed, specify `waitingFor(...)`.

A practical representation:

```text
JUnit/Testcontainers extension
       |
       v
create/start container
       |
       v
wait strategy checks expected condition
       |
       +-- not satisfied before timeout --> startup failure, collect logs
       |
       +-- satisfied --> test setup may continue
                              |
                              v
                  Spring context / fixture / scenario
```

### 3.1. `Wait.forListeningPort()`: Is the Port Accepting Connections?

```java
import java.time.Duration;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.utility.DockerImageName;

GenericContainer<?> upstream = new GenericContainer<>(
    DockerImageName.parse("nginx:1.27-alpine")
)
    .withExposedPorts(80)
    .waitingFor(
        Wait.forListeningPort()
            .withStartupTimeout(Duration.ofSeconds(60))
    );
```

This example uses Nginx as an **illustrative container for port readiness**, not a stand-in for an application's payment/inventory API. `withExposedPorts(80)` lets Testcontainers expose the container port and dynamically map it to the host. When calling from the test JVM's HTTP client, read `upstream.getHost()` and `upstream.getMappedPort(80)` **after start** rather than assuming host port 80.

A listening-port check is a basic connectivity check. For services requiring multi-step initialization after binding a port, this condition can be too weak—for instance, a server opening port 8080 before migrations and downstream connections finish.

### 3.2. `Wait.forHttp()`: Waiting for a Specific Endpoint

```java
GenericContainer<?> web = new GenericContainer<>(
    DockerImageName.parse("nginx:1.27-alpine")
)
    .withExposedPorts(80)
    .waitingFor(
        Wait.forHttp("/")
            .forPort(80)
            .forStatusCode(200)
            .withStartupTimeout(Duration.ofSeconds(60))
    );
```

`forPort(80)` specifies the exposed **container port**, not the random host port. For an application image offering a well-defined readiness endpoint, replace `/` with that endpoint, such as `/actuator/health/readiness`.

**Limitation:** a root page returning `200 OK` only shows the web server serves a page. A reverse proxy can return 200 even when the business service or DB is unready. Probe a readiness endpoint that accurately reflects the preconditions needed by the scenario, without turning the health check into a full business test.

### 3.3. `Wait.forHealthcheck()`: Waiting on Docker Health Status

```java
container.waitingFor(
    Wait.forHealthcheck()
        .withStartupTimeout(Duration.ofSeconds(90))
);
```

This condition fits **when the image/container actually defines a Docker `HEALTHCHECK`**. Docker periodically runs the check command and updates health status; Testcontainers waits until `healthy`. If an image defines no health check, do not treat `Wait.forHealthcheck()` as a workable default; configure a health check or choose another wait strategy.

### 3.4. `Wait.forLogMessage()`: Signal from Logs

```java
container.waitingFor(
    Wait.forLogMessage(".*Ready to accept connections.*\\n", 1)
        .withStartupTimeout(Duration.ofSeconds(60))
);
```

Illustrative regex example: use only if the logs of that exact image/version emit that message. Log messages are not stable protocol contracts: wording may change across versions, appear before the dependency is truly ready, or be printed repeatedly. Use this only when no more reliable endpoint/protocol probe exists; where possible, also verify the required command or request succeeds.

### 3.5. Comparing Strategies

| Strategy | Best suited for | Strengths | Risks to control |
|---|---|---|---|
| `Wait.forListeningPort()` | Simple TCP services, minimal wait | Low coupling to app implementation | Can pass before protocol/DB/subsystems are ready. |
| `Wait.forHttp(path)` | HTTP servers with health/readiness endpoints | Verifies HTTP serving and status | Endpoint may not reflect real readiness; auth/TLS/redirects need matching config. |
| `Wait.forHealthcheck()` | Images with quality Docker HEALTHCHECK | Waits per Docker/image health logic | Healthcheck may be missing, too shallow, or incompatibly configured. |
| `Wait.forLogMessage()` | Dependencies emitting readiness only via logs | Pragmatic for certain services | Fragile to message text and timing; does not test transactions/protocols. |
| Module-provided strategy | PostgreSQL/Kafka or dedicated modules | Tailored to engine protocol and lifecycle | Still must verify scenario schemas/topics/fixtures post-startup. |

**Important:** do not replace `PostgreSQLContainer`'s built-in strategy with a simple listening-port check just to make tests start faster. The replacement strategy may be weaker than what the module provides.

## 4. How Does Docker HEALTHCHECK Differ from an Application Health Endpoint?

The two mechanisms are often mentioned together, yet play different roles:

- **Health endpoint** is an application API/operation: e.g., `GET /actuator/health/readiness` or a gRPC health-check request.
- **Docker HEALTHCHECK** is a command Docker periodically runs **inside the container**, evaluating its exit code to update status to `starting`, `healthy`, or `unhealthy`.
- `Wait.forHttp()` queries the endpoint directly via the mapped port.
- `Wait.forHealthcheck()` waits for Docker's status reflecting the configured healthcheck outcome.

Illustrative **Dockerfile** example for a Spring Boot app with actuator readiness and `wget` installed in the image:

```dockerfile
# This example only shows the HEALTHCHECK section of an application image.
# The image must have wget installed and the readiness endpoint enabled.
HEALTHCHECK --interval=5s --timeout=2s \
  --start-period=15s --retries=12 \
  CMD wget -q -O /dev/null \
  http://127.0.0.1:8080/actuator/health/readiness || exit 1
```

If the HTTP health endpoint returns 200, the command exits 0. Docker marks the container healthy according to the check interval and retry threshold. **Do not infer** that this healthcheck verifies the DB if the endpoint only checks internal app state.

### 4.1. Liveness and Readiness Are Two Different Questions

- **Liveness:** is the process still alive, or stuck in an unrecoverable broken state? A temporarily unavailable external dependency does not necessarily mean the process must restart.
- **Readiness:** is this instance ready to accept new work? For integration tests, this may include having loaded configuration, opened listeners, and connected essential dependencies.
- **Business outcome:** was a valid order created properly and processed by the consumer? That is the job of test assertions, not a liveness probe.

In Spring Boot, the actuator `/actuator/health/liveness` and `/actuator/health/readiness` groups depend on availability/health probe settings. When readiness must include the database or another component, **configure appropriate health groups/indicators** rather than assuming the default endpoint checks every dependency. Include only checks truly needed to serve requests; an overly heavy check or one tied to non-essential services makes startup/tests brittle.

### 4.2. Readiness Checks Must Have a Clear Contract

Express “ready” in terms of what the scenario requires:

```text
For an order-creation API test:
  PostgreSQL accepts connections and schema/migrations exist.
  Spring HTTP server accepts valid requests.
  Required customer fixture has been committed.

For an OrderCreated-via-Kafka test:
  Kafka broker accepts metadata/produce requests.
  Topic orders.created exists per test configuration.
  Consumer/listener is active and properly subscribed/assigned.
  Projection database accepts writes and fixtures are committed.
```

These conditions do not all have to live inside **one** Docker healthcheck. They are enforced across **layers**: container wait strategies, Spring bootstrap/migrations, fixture setup, and test-specific gates.

## 5. When Dependencies Are Ready: Databases, HTTP, Brokers, and External Services

### 5.1. PostgreSQL: Open TCP Port Is Not Enough

When using `PostgreSQLContainer`, Testcontainers starts the PostgreSQL engine using matching startup logic. Next, Spring Boot configures the dynamic JDBC URL and executes migrations. The minimal readiness path for an order-persistence test is usually:

1. PostgreSQL container starts successfully per Testcontainers lifecycle.
2. Spring DataSource connects using the container's URL and credentials.
3. Flyway/Liquibase migrations succeed in the context.
4. Input fixtures are seeded in the right schema and committed if processed on another transaction.
5. The test sends the request, then **asserts business outcomes** with DB queries.

`SELECT 1` via JDBC is a **smoke probe** confirming a connection works; it does not prove the `orders` table exists or schema mappings are valid. Those checks require deliberate migration status/probes and scenario assertions.

### 5.2. HTTP Services: What Does an Endpoint Returning 200 Mean?

A mock provider like WireMock may already accept HTTP requests while **not yet having mappings registered** for the scenario. In that case the HTTP wait strategy succeeds, yet the business POST receives 404 from the stub.

Separate:

- **Server ready:** WireMock/stub server accepts requests.
- **Test fixture ready:** mappings and responses are configured.
- **Scenario result:** application sends the right path, method, headers, and handles the response properly.

When using an HTTP stub server, configure stubs **before triggering the scenario** and inspect the request journal afterward. Never conclude the real partner works merely because the stub returned 200.

### 5.3. Kafka: Broker Ready Does Not Mean Consumer Ready

Kafka has several layers:

| Milestone | What to confirm | Impact if skipped |
|---|---|---|
| Broker startup | Testcontainers started the broker and clients can connect | Producer fails fetching metadata/connecting. |
| Topic setup | Topic exists with proper partitions/config | Produce fails or relies on unintended auto-creation. |
| Producer readiness | Client has right bootstrap servers and can send to topic | Timeout or metadata errors due to wrong URL. |
| Consumer readiness | Listener started, subscribed, and assigned partitions when needed | Test publishes early and observer misses or asserts too soon. |
| Event processing | Consumer receives matching record, commits/updates projection | Test passes at broker level while consumer logic fails. |

With Kafka Testcontainers, fetch the endpoint via `kafka.getBootstrapServers()`. A started broker **does not automatically create topics per test contract** nor guarantee Spring listeners hold assignments. You can use Kafka `AdminClient` to verify broker/topics, wait for listener partition assignment via the library's appropriate mechanism, and then emit events. If a standalone probe consumer must read records from the start, set explicit `group.id` and offset strategies and wait for assignment before producing to avoid timing losses.

**Post-Act asynchrony is a separate matter:** even when a listener is ready, messages take time to process; use Awaitility or equivalent conditional waits to verify **outcomes**.

### 5.4. RabbitMQ and Other Messaging Dependencies

With RabbitMQ, an open AMQP port is a weak check; connect with a client, confirm exchanges/queues/bindings are declared, and ensure listeners have begun consuming before publishing if required by the scenario. Then wait for consumption outcomes, acks, or target DB rows per test goal. Similarly, with Redis you can issue `PING` and then verify keys/stream consumer groups; probes should reflect the protocol of the dependency under test.

## 6. Example: JUnit 5, Spring TestContext, and PostgreSQL Testcontainers

Suppose a Spring Boot app exposes `POST /api/orders`, returning HTTP `201 Created` with `id` and `requestId`, while saving `orders(id, request_id, sku, quantity)` via JPA/JDBC. The goal is to guarantee the database is ready **before sending the request**, then verify correct HTTP–service–database interaction.

The code below is an **illustrative template** that runs only when the application provides the described controller, migrations, and DTO/contract. Test dependencies require JUnit Jupiter, Spring Boot Test, AssertJ, Testcontainers PostgreSQL/JUnit integration, and Docker. Use Java 17+ and a pinned PostgreSQL image for reproducibility.

```java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderReadinessIT {

    // Testcontainers PostgreSQL module manages startup/readiness.
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    // Property suppliers read by Spring when configuring DataSource.
    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    private String createdRequestId;

    @Test
    void validOrder_isPersistedAfterHttpRequest() {
        String requestId = "it-" + UUID.randomUUID();
        createdRequestId = requestId;

        // Optional smoke probe: JDBC can already execute queries.
        Integer ping = jdbc.queryForObject("SELECT 1", Integer.class);
        assertThat(ping).isEqualTo(1);

        // By the time the HTTP request runs, Spring context has bootstrapped.
        var command = new CreateOrderRequest(requestId, "SKU-42", 2);
        ResponseEntity<OrderResponse> response =
            http.postForEntity("/api/orders", command, OrderResponse.class);

        // Outcome assertions: never substitute a wait strategy for these.
        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().requestId()).isEqualTo(requestId);

        Long orderId = response.getBody().id();
        assertThat(orderId).isNotNull();

        Long matchingRows = jdbc.queryForObject(
            """
            SELECT COUNT(*)
            FROM orders
            WHERE id = ? AND request_id = ?
              AND sku = ? AND quantity = ?
            """,
            Long.class, orderId, requestId, "SKU-42", 2
        );
        assertThat(matchingRows).isEqualTo(1L);
    }

    @AfterEach
    void cleanup() {
        // Example assumes no child tables or async jobs.
        if (createdRequestId != null) {
            jdbc.update(
                "DELETE FROM orders WHERE request_id = ?",
                createdRequestId
            );
        }
    }

    record CreateOrderRequest(String requestId, String sku, int quantity) {}
    record OrderResponse(Long id, String requestId) {}
}
```

### 6.1. What Is Guaranteed by Each Layer?

- `@Testcontainers`/`@Container`: the JUnit extension manages the PostgreSQL container lifecycle for the test class; before tests run, the container must finish module-defined startup.
- `@DynamicPropertySource`: Spring TestContext receives the JDBC URL/username/password for that container instance. Use dynamic properties instead of a fixed `localhost:5432`.
- Spring context bootstrap: controllers, services, and datasource are initialized; migrations typically run during initialization if Flyway/Liquibase is enabled.
- `SELECT 1`: verifies DB connectivity at the moment the test method executes. This is only an **environment probe**.
- HTTP request and DB assertion: explicitly confirms the API creates the order and the matching row exists after the response.

Do not place `@Transactional` on an HTTP test method expecting rollback to clean up data created on the server thread. Request transactions run independently; use ID-based cleanup or isolated databases/schemas. If a Kafka consumer writes data asynchronously, wait for it to finish or isolate/clean resources after the async flow ends.

### 6.2. When Using Spring Boot Service Connections

Spring Boot projects supporting `@ServiceConnection` (Spring Boot 3.1+ with matching Testcontainers integration) can obtain connection details from containers via `ConnectionDetails`, reducing manual `@DynamicPropertySource` configuration. This is a **connection configuration mechanism**, not a replacement for readiness or business assertions. Choose one approach suited to your Spring Boot version and test architecture; avoid declaring conflicting configuration sources.

### 6.3. Should `Wait.forHttp()` Be Added to a PostgreSQL Container?

No, because PostgreSQL is a database service using its own binary protocol and does not expose HTTP readiness by default. Prefer the built-in `PostgreSQLContainer` strategy and verify via JDBC/migrations/fixtures as needed. Choose wait strategies according to **the protocol the dependency actually speaks**, rather than attaching HTTP health endpoints to every container.

## 7. Tests with Both PostgreSQL and Kafka: What Order Is Safe?

In a system creating an order and emitting `OrderCreated`:

```mermaid
sequenceDiagram
    participant J as JUnit
    participant P as PostgreSQL
    participant K as Kafka
    participant A as Spring App
    participant C as Consumer

    J->>P: Start container, wait DB readiness
    J->>K: Start container, wait broker readiness
    J->>A: Spring context + datasource + Kafka config
    A->>P: Apply migrations
    A->>K: Ensure topic/listener initialized
    J->>A: Prepare/commit fixture
    J->>A: POST /api/orders
    A->>P: Commit order (and outbox if used)
    A->>K: Publish OrderCreated
    K->>C: Deliver record
    C->>P: Commit projection
    loop Poll until deadline
        J->>P: Read projection by requestId
    end
    J->>J: Assert final status and mapped fields
```

This is a **logical dependency sequence**, meaning JUnit does not have to issue separate wait commands for every step if the framework already guarantees the condition. However, each assumption must be explicit:

- Database is ready before Spring initializes datasources and migrations.
- Broker is ready before Kafka clients execute steps requiring the broker.
- Topic/listener configuration is ready before the scenario sends messages.
- DB fixtures are committed before HTTP servers/consumers on other threads need to read them.
- The test waits for **final behavior** via a concrete predicate, not just broker startup.

### 7.1. Waiting for Consumer Outcomes with Awaitility

```java
String requestId = "it-" + UUID.randomUUID();

// Assume the HTTP test already created the order with this requestId.

await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        Long count = jdbc.queryForObject(
            """
            SELECT COUNT(*)
            FROM order_projection
            WHERE request_id = ? AND status = ?
            """,
            Long.class, requestId, "CREATED"
        );
        assertThat(count).isEqualTo(1L);
    });
```

The snippet above illustrates waiting for a **post-Act business outcome**, not a Testcontainers startup strategy. When the deadline expires, `ConditionTimeoutException` can stem from the producer, serializer, topic, listener, transaction, or a faulty assertion/probe; do not blindly raise timeouts and blame “slow Kafka startup”.

### 7.2. When to Check Listener Partition Assignment?

A ready Kafka broker may still lack an active consumer. If a test creates a **standalone** consumer to observe records directly, assign it a unique group ID, configure its offset strategy properly, and wait for partition assignment to finish **before** producing records. If only testing a Spring consumer's side effects, ensure the listener has started and the topic exists, then verify via the final condition; add explicit assignment checks only when startup races are an actual risk.

## 8. Startup Timeouts, Request Timeouts, and Outcome Timeouts

Different timeouts serve **different roles**. You should never tune a single number to cure every type of failure.

| Timeout type | Where configured | What it guards | What to inspect on expiry |
|---|---|---|---|
| **Container startup** | `waitingFor(...withStartupTimeout(...))` | Caps how long a service takes to meet startup conditions | Image, logs, wait strategy, CPU/disk, ports. |
| **Spring bootstrap** | CI/JUnit or appropriate startup guard | Context, migrations, listeners do not hang forever | Beans/config, datasource, schema, Kafka client. |
| **HTTP connect** | HTTP client | TCP connection does not wait indefinitely | Host/port, server readiness, DNS/network. |
| **HTTP read** | HTTP client | Server does not take forever to return a response | Handlers, transactions, downstream latency. |
| **Async outcome** | Awaitility/condition polling | Consumer/eventual consistency must reach final state | Broker records, consumer failures, DB state, predicate. |
| **Total suite** | CI job deadline | Prevents pipeline from tying up runners indefinitely | Timeline to locate which phase exhausted budget. |

Values such as `60s` for HTTP container startup and `20s` for projection in examples are **illustrative**, not universal SLAs. Pick values based on measured startup times, CI resources, and system expectations. Too short causes false failures; too long delays catching genuine bugs.

### 8.1. Wait on Conditions, Avoid `Thread.sleep(...)`

Flaky pattern:

```java
postgres.start();
Thread.sleep(5000);
sendOrder();
```

If PostgreSQL becomes ready in 1 second, the test wastes 4 unnecessary seconds; if CI takes 8 seconds, the test still fails. Testcontainers modules/wait strategies wait on proper conditions. For async processing after Act, use Awaitility to retry assertions until a deadline. These are two wait layers at **different times and for different goals**.

### 8.2. Is Retrying a Wait Strategy?

Retrying can implement a **bounded readiness probe**: check until success or deadline expiry. Yet retrying an entire failed test is not true readiness, because it can:

- Re-send side effects creating orders or payments.
- Leave behind stale data and messages from the prior attempt.
- Mask race conditions in the product/consumer.
- Turn a flaky test into “pass on retry” without fixing the root cause.

If retrying whole tests for investigation, preserve the first failure's evidence and ensure scenarios are idempotent or properly isolated. Never treat automatic test retries as a way to confirm dependency readiness.

## 9. Common Mistakes When Choosing Wait Strategies

### 9.1. Only Waiting for an Open Port Before Sending Business Requests

A service can bind a port before migrations, schedulers, or consumers finish. Use an actual HTTP readiness endpoint/operation when needed; if unavailable, pair the port check with a bounded API/JDBC probe.

### 9.2. Trusting `/` Returning 200

A gateway or Nginx can return a good status even when downstream APIs are disconnected. Know whether the endpoint checks critical dependencies. If not, the HTTP wait only confirms the web process is up.

### 9.3. Treating Docker HEALTHCHECK as Proof of Business Health

A health check only runs whatever command the image configures. If it merely runs `ps` or a local ping, `healthy` status does not prove PostgreSQL migrations, Kafka topics, or the full pipeline are ready. Add application-level conditions when warranted.

### 9.4. Using Fragile Log Messages

An overly broad regex can match “starting...”, while an overly narrow one breaks when an image changes versions. Logs can also be emitted before the service starts accepting requests. Prefer protocol/health probes; pin images and capture logs when log matching is unavoidable.

### 9.5. Confusing Container Ports with Mapped Host Ports

In `Wait.forHttp(...).forPort(8080)`, 8080 is the service port **inside the container**. When the test JVM calls the service from the host, use `container.getHost()` and `container.getMappedPort(8080)` after startup. Hardcoding `localhost:8080` collides easily or breaks on CI with remote Docker.

### 9.6. Waiting for Kafka Ready While Topics/Consumers Do Not Exist Yet

The broker can complete startup before the application creates topics or listeners join groups. Provision topics properly and check subscriptions/assignments when scenarios require it; a message accepted by the broker does not mean the consumer finished processing.

### 9.7. Assuming Readiness Persists Forever After `start()` Passes

A wait strategy only checks a condition **at startup time**. A container can crash, lose connectivity, or turn `unhealthy` mid-scenario. When failures occur during Act/Assert, inspect current container status, exit codes, application logs, and networking; never claim a dependency stayed ready just because startup wait passed.

### 9.8. Using Class-Scoped Container Lifecycle While Reusing Old Spring Contexts

Static `@Container` fields usually live per test class; Spring TestContext has its own context cache. A context reused after the previous class's container stopped can retain dead JDBC/Kafka endpoints. Keep container/context lifecycles consistent rather than trying to fix dead endpoints with startup sleeps.

### 9.9. Creating Uncommitted Fixtures Then Waiting for Consumers to See Them

Fixtures written inside an uncommitted JUnit-thread transaction can be invisible to HTTP servers/consumers on other threads. Even with healthy dependencies, the test will time out. Commit preconditions at the right point or seed via an appropriate fixture mechanism; clearly distinguish the test transaction from request/consumer transactions.

## 10. Diagnosing Readiness Failures vs. Product Integration Bugs

Do not label every `Connection refused` or `ConditionTimeoutException` as “infrastructure not ready”. Determine **whether the failure occurred before or after the readiness gate**, then cross-check evidence.

| Symptom | Likely cause | Next check |
|---|---|---|
| Testcontainers cannot access Docker | Runner/permissions/daemon do not meet provisioning requirements | Docker endpoint, image pull, runner, logs. |
| Container running but HTTP wait times out | Endpoint not ready, wrong path/port, app crash, or rejected status | Container logs, mapped port, HTTP status, startup timeout. |
| `Wait.forHealthcheck()` times out | Image lacks HEALTHCHECK or check command always fails | Docker health config, health logs, whether probe command exists. |
| PostgreSQL ready but Flyway fails | Invalid migration/schema/config | Root SQL error, schema version, DataSource URL, and profile. |
| HTTP wait passes yet request returns 500 | Application/transaction/downstream bug, or overly weak health check | Server stack trace, request ID, readiness contract. |
| Kafka container start passes yet producer times out | Bootstrap config, topic/metadata/network, or post-startup broker error | `getBootstrapServers()`, topic, producer logs, and broker state. |
| Topic exists yet test consumer sees no records | Consumer assignment/offset, record not published, or wrong topic/group | AdminClient, consumer group, partition/offset, and publish logs. |
| Projection does not appear before deadline | Consumer did not process, transaction uncommitted, or wrong query probe | EventId, listener logs, DB transaction, predicate. |
| Passes alone, fails in suite | Context cache/container lifecycle, colliding fixtures, or parallel race | Class/suite lifecycle, topic/group, requestId, and cleanup. |

### Evidence-Backed Incident Report Template

```text
TEST: OrderCreatedIT.validOrderReachesProjection
PHASE: async outcome (after HTTP response)
CONTAINERS: PostgreSQL started/ready; Kafka started/ready
SPRING: context and migrations succeeded
ACT: POST /api/orders -> HTTP 201; orderId=9321
DATABASE: orders row matches requestId=it-91a3
ASYNC: projection not found after 20 seconds
EVIDENCE NEEDED: outbox event, topic/partition/offset,
                 consumer assignment, deserialization logs
CLASSIFICATION: insufficient evidence to blame startup vs. consumer
NEXT STEP: check Kafka record and listener errors by eventId
```

If containers failed to start, the scenario **provides no evidence about product business logic**. If containers became ready, the request executed, and business assertions failed, trace product/fixture/probe along the data path. Never fix a migration error by raising startup timeouts, nor fix an unready broker by rewriting service logic.

## 11. CI Strategy Independent of Machine Speed

### 11.1. Environment Preparation

- Runners have supported Docker/Testcontainers with enough permissions, RAM, disk, and network for required images.
- Images/tags are selected intentionally, avoiding mutable `latest`.
- Test dependencies are provisioned from explicit config; avoid shared external services in CI when reproducibility matters.
- Container endpoints are injected dynamically via `@DynamicPropertySource` or appropriate service connection mechanisms.

### 11.2. Place Readiness Checks at the Right Layers

- Use built-in strategies/modules for databases/brokers when they meet requirements.
- Use HTTP readiness endpoints representing real application preconditions, not just a home page.
- Use `Wait.forHealthcheck()` only when the image has a verified HEALTHCHECK.
- Create topics, stub mappings, and fixtures **before** Act.
- When observing messages directly, prepare consumers and partition assignments before emitting records.
- Set bounded deadlines with logs detailed enough to separate readiness timeouts from outcome timeouts.

### 11.3. Separate Setup from Business Assertions

```text
SETUP / READINESS:
  Start container -> wait for usable dependency
  Start Spring context + migrations
  Create topic / register HTTP stub / commit fixture

ACT:
  Send HTTP request or message

ASSERT:
  HTTP response, DB row, broker record, final projection

TEARDOWN:
  Cleanup by unique ID, close probes, stop resources at proper scope
```

If `setup` fails, the JUnit report should preserve the original startup exception and container logs; never fake a successful response. If `assert` fails, report **expected vs. actual** at the product boundary.

### 11.4. Minimum Logs to Retain

Keep test ID, image/tag, container lifecycle, active wait strategy, startup duration, HTTP status, database migration result, Kafka topic/group, eventId/requestId, and final error. Mask passwords, tokens, and sensitive fields in environment variables or payloads. In CI, log only observations useful for investigation; do not dump full logs when tests pass.

## 12. Practice: Fixing Three Flaky Startup Scenarios

**Context:** an ordering suite uses Spring Boot, PostgreSQL Testcontainers, Kafka Testcontainers, and an HTTP stub for a shipping API.

### Scenario A — Port Open Yet Migrations Incomplete

The test uses `GenericContainer` for the app, waits on `Wait.forListeningPort()`, and immediately calls `POST /api/orders`. CI occasionally returns `503` because the schema is not ready yet.

**Requirement:** pinpoint where readiness is weak, propose a readiness endpoint verifying bootstrap/migration completion, and keep the `POST == 201` assertion separate from the wait strategy.

**Solution approach:** port-open only confirms TCP. Use `Wait.forHttp("/actuator/health/readiness")` if the endpoint reflects full readiness to handle requests, or an equivalent designed probe. Afterward, still send the POST and assert HTTP/DB. Never use `Thread.sleep(30000)`.

### Scenario B — Kafka Started Yet Projection Missing

Testcontainers broker is ready; the test publishes `OrderCreated` and immediately queries `order_projection`. Usually passes on laptops, fails in CI.

**Requirement:** distinguish broker readiness, topic/listener readiness, and outcome; fix the waiting approach.

**Solution approach:** verify topics and listener readiness where needed, use unique `requestId/eventId`, and use Awaitility to wait for the projection row with expected fields. If it still times out, check producer records, consumer groups, and DB commits; do not infer a broker fault solely from a missing projection.

### Scenario C — Docker HEALTHCHECK Not Working

A test switched from `Wait.forHttp("/ready")` to `Wait.forHealthcheck()` wanting to check “health”, yet the image defines no HEALTHCHECK. The container stays running and HTTP `/ready` returns 200, yet startup always times out.

**Requirement:** identify the root cause and two verifiable fixes.

**Solution approach:** `Wait.forHealthcheck()` requires a configured Docker HEALTHCHECK. One fix is keeping `Wait.forHttp("/ready")` if that endpoint signals real readiness; another is adding a Docker HEALTHCHECK using a reliable probe (with tools present in the image), verifying Docker healthy status, and then using `Wait.forHealthcheck()`.

### Advanced Design Exercise

For the flow `POST /orders` → PostgreSQL → Kafka → consumer, write a **readiness contract** containing these fields:

| Item | Example answer |
|---|---|
| Dependencies | PostgreSQL, Kafka, application HTTP server |
| Readiness conditions | JDBC connection; broker metadata; API readiness |
| Who provides each condition? | Testcontainers modules; Spring TestContext; app endpoint |
| Timeouts and failure observation | Startup timeout; container logs; bean/migration errors |
| Fixtures before Act | Customer committed; topic created; listener ready |
| Outcome conditions after Act | HTTP 201, matching orders row, projection CREATED |
| Async deadline | Awaitility keyed by `requestId`, no fixed sleep |
| Cleanup | Delete/isolate data by ID; wait for consumer completion before teardown |

Explain why `SELECT 1`, HTTP 200 readiness, and Kafka cluster metadata can all pass while the test still fails due to JSON mapping or business transactions. This demonstrates that **readiness is a test precondition, whereas correctness is the test objective**.

## 13. Pre-Merge Review Checklist for Integration Tests

- [ ] Clearly states which dependencies run for real via Testcontainers and which are substituted?
- [ ] Each container has a wait strategy matching its protocol and image/version?
- [ ] Distinguishes container running, port listening, Docker healthy, and app ready?
- [ ] `Wait.forHealthcheck()` is used only when the image defines a HEALTHCHECK?
- [ ] HTTP readiness endpoints verify conditions the test truly needs, without confusing liveness and readiness?
- [ ] Database is ready, migrations completed, and fixtures committed before requests needing them?
- [ ] Kafka topics, consumer groups, and assignments are handled appropriately for the test goal?
- [ ] No fixed `Thread.sleep` or full-test retries used to hide races?
- [ ] Startup timeouts, HTTP timeouts, and async outcome timeouts are placed at the right layers?
- [ ] When testing over real HTTP, does not rely on JUnit transaction rollback to clean server-side data?
- [ ] Handles cases where cached contexts reuse endpoints of stopped containers?
- [ ] Business outcomes are asserted independently of readiness checks?
- [ ] On CI failure, reports include container logs, readiness outcomes, root error, and requestId/eventId?
- [ ] Tests can run individually, in the full suite, and in parallel when configured?

## 14. Self-Check Questions

**1. Does `container.isRunning() == true` guarantee SQL queries will work?** No. A running process does not mean PostgreSQL is accepting connections or schemas are ready.

**2. How do `Wait.forListeningPort()` and `Wait.forHttp()` differ?** One verifies TCP connection acceptance; the other sends an HTTP request to an endpoint and checks the response against configured criteria.

**3. When is `Wait.forHealthcheck()` appropriate?** When the Docker image/container has a well-designed HEALTHCHECK whose healthy result reflects the readiness condition required by the test.

**4. Why does Spring Actuator liveness `UP` not guarantee the database is ready?** Liveness measures whether the process is alive; essential dependencies belong to readiness when configured appropriately, while business SQL requires its own assertions.

**5. The PostgreSQL container is ready, so why can a test still fail with `relation "orders" does not exist`?** Because engine readiness does not mean migrations/schemas were created. Investigate migrations/profiles/schemas rather than blindly raising startup timeouts.

**6. Does a ready Kafka broker with an empty projection prove Kafka is broken?** No. Topics may be missing, listeners unready, producer failing to publish, consumer failing deserialization, transaction uncommitted, or the probe querying the wrong DB.

**7. Why not set every timeout to 120 seconds?** Each timeout guards a different phase. Too long delays surfacing real errors, while too short causes false failures; base them on the readiness contract and CI metrics.

**8. Why does `@Transactional` on an HTTP test not guarantee cleanup?** Requests execute on a server thread separate from JUnit's thread, typically in an independent transaction. Committed data must be cleaned explicitly or isolated.

**9. After a wait strategy passes, can a container still die?** Yes. Wait strategies only check at startup; if a container crashes or disconnects mid-scenario, inspect current status and logs.

**Conclusion:** Testcontainers wait strategies and Docker/Spring health checks are tools for **guaranteeing readiness preconditions**, not proving business logic is right. Choose probes reflecting real protocols, separate the layers of startup–readiness–fixtures–outcomes, apply bounded timeouts, and observe real consequences in HTTP, databases, or messaging. When container lifecycles, transactions, and isolated data are managed explicitly, integration tests become more stable in CI and every failure becomes easier to diagnose.
