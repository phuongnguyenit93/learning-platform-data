# Allocating Conflict-Free Ports, Paths, and Resources

> **Chapter:** Environment and Dependencies  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Focus:** Designing integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. Applying JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable suites in CI.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish conflicts across **network ports**, **file paths**, **databases/schemas**, **topics/consumer groups**, and **shared state** between integration tests.
2. Dynamically allocate ports for HTTP servers, HTTP stubs, and containers; retrieve the actual endpoint instead of guessing port numbers.
3. Provision isolated directories via JUnit `@TempDir`, managing fixtures and cleanup according to resource lifecycles.
4. Design namespaces, correlation keys, and isolation mechanisms for PostgreSQL, Kafka, Redis, or external services data.
5. Control interactions among Testcontainers lifecycles, Spring TestContext caching, and parallel test execution in CI.
6. Diagnose flaky tests caused by bind conflicts, shared state, dependency initialization timing, or out-of-scope cleanup.

## 1. Why Do Integration Resources Collide Easily?

Integration tests commonly start real components: API servers, PostgreSQL, Kafka, HTTP stubs, and auxiliary processes. These components use **named or addressed resources**, such as `localhost:8080`, `/tmp/orders/fixture.json`, database `orders_test`, Kafka topic `orders-it`, and consumer group `orders-it`.

Consider two concurrent order-creation tests:

- Both try to bind an HTTP server on port `8080`.
- Both use an Inventory HTTP stub on `localhost:9000`.
- Both write `order-response.json` in the same directory.
- Both create records with `requestId = "test-order"`.
- Both consume events from the same Kafka topic **and** consumer group.

When run one by one, they may pass. When run in parallel, one server fails to bind the port, fixtures get overwritten, keys collide, or Test A's consumer receives a message intended for Test B.

**Resource conflicts** occur when test runs concurrently access a mutable identifier/state while at least one run assumes exclusive ownership of that resource. There are also cases of **intentional sharing**: multiple tests share a PostgreSQL container, yet each test uses its own rows or schema. The issue is lacking rules on **ownership, naming, lifecycle, and state mutation rights**.

```mermaid
flowchart LR
  A[Test A] --> P[HTTP port 8080]
  B[Test B] --> P
  A --> D[Database orders_test]
  B --> D
  A --> K[Shared Kafka topic/group]
  B --> K
  P --> E1[BindException]
  D --> E2[Cross-contamination of data]
  K --> E3[Wrong message received]
```

### Common Symptoms

| Symptom | Likely Cause | What to Check |
|---|---|---|
| `Address already in use` / `BindException` | Two processes bind the same host/port | `server.port`, stub port, fixed Docker port |
| Intermittent `Connection refused` | Client uses stale endpoint, dependency not ready or stopped | Actual endpoint, start/stop order, context cache |
| Passes alone, fails in suite | Colliding data, topic names, files, or cleanup | Namespace, keys, parallel execution |
| Consumer receives only some events | Another test shares the group and splits partitions | Group ID, topic, offsets, readiness |
| File locked on Windows | Unclosed stream, shared fixture/output path | Try-with-resources, `@TempDir` |
| Passes first time, fails on rerun | Stale state, undeleted topic/row/file | Cleanup and resource lifecycle |
| Passes using data it didn't create | Assertion counts globally instead of filtering by key | Request ID, event ID, business key |

## 2. Principles of Safe Resource Allocation

1. **Let the system owning the socket assign the port.** Configure `port=0`, `RANDOM_PORT`, or dynamic mapped ports; read the actual port after startup.
2. **Scope resource names.** Every scenario, class, or CI job gets its own namespace/ID when writing state that could interfere across runs.
3. **Configure dependencies using allocated endpoints.** Never hardcode `localhost:5432` for Testcontainers; never pass a stub URL before the stub is ready.
4. **Act and assert by the scenario's own key.** Each test uses a unique `requestId`/`eventId`; using unique IDs does not replace testing idempotency or constraints.
5. **Clean up within your owned scope.** Never `TRUNCATE` shared tables or delete an entire parent directory while tests run in parallel.
6. **Match resource lifecycles to contexts/clients.** Avoid cached Spring contexts whose datasource/HTTP URL points to a stopped container or stub.

### Ownership Classification

| Scope | Example Resources | Cost / Notes |
|---|---|---|
| **Per test method** | `@TempDir`, requestId, eventId, dedicated fixture | Strong isolation; do not spin up a new broker for every tiny assertion |
| **Per test class** | `static @Container`, HTTP stub, dedicated schema | Methods in the same class can still contend over state |
| **Per Spring context** | Datasource, listeners, endpoint configuration | Cached contexts can outlive a class-scoped container |
| **Per test suite / CI job** | Kafka broker, DB container, resource prefixes | Requires namespaces separating parallel jobs |
| **Per shared environment** | Staging, provider sandbox | Requires ownership, cleanup policies, and out-of-JVM isolation |

Heavier resources provide stronger incentives to reuse containers or contexts, yet the trade-off against isolation must be measured. If one test performs global operations like resetting topics or truncating whole tables, shared resources cease to be safe.

## 3. HTTP Ports: Let Spring Boot Pick the Port

For HTTP integration tests, use `SpringBootTest.WebEnvironment.RANDOM_PORT`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderApiPortIT {
    @Autowired TestRestTemplate http;

    @Test
    void createsOrder() {
        // requestBody() is a test-defined fixture.
        ResponseEntity<String> response =
            http.postForEntity("/orders", requestBody(), String.class);
        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
    }
}
```

This snippet assumes the application already exposes `POST /orders`. With `RANDOM_PORT`, Spring Boot starts the server on an available port; `TestRestTemplate` is pre-configured to target that test server. Multiple classes can run alongside one another without competing over fixed port `8080`.

When constructing a base URI manually:

```java
@LocalServerPort
int port;

URI baseUri = URI.create("http://localhost:" + port);
```

This sits inside a test class using `RANDOM_PORT` and imports `org.springframework.boot.test.web.server.LocalServerPort` matching your Spring Boot version. Read `port` **after the context/server starts**; never guess the value beforehand.

**Crucial difference:** `MockMvc` traverses Spring's web layer via mocked requests and **does not open a TCP socket**. If the goal is solely routing/validation/controller behavior, that scope may be right. When verifying network servers, port binding, real HTTP clients, or callback URLs, tests must start a real server.

### Do Not "Reserve" a Port by Probing for an Open Port

```java
// Do not use as a guarantee to hold a port for another server.
int candidate;
try (ServerSocket socket = new ServerSocket(0)) {
    candidate = socket.getLocalPort();
}
// By the time the server binds candidate, another process may have claimed it.
```

Opening a socket to grab a port and closing it before starting the server creates a *time-of-check → time-of-use* race. The right approach is letting the **real server bind port 0** and reading the port post-start, or using the framework's built-in dynamic allocation.

Do not rely on `8080 + threadIndex` or a random number in a port range as a "guaranteed solution": collisions with other processes can still happen.

## 4. Docker/Testcontainers: Container Ports Differ from Host Ports

PostgreSQL typically listens on `5432` **inside the container**. Testcontainers maps it to a dynamic port on the host. Applications running in a JVM outside the container must use the host address and mapped port rather than assuming `localhost:5432`.

```mermaid
flowchart LR
  J[Spring test JVM] -->|getHost + mappedPort| H[Docker host]
  H -->|forward| DB[(PostgreSQL :5432 inside container)]
  C[Container on same Docker network] -->|alias + :5432| DB
```

Rules:

- **JVM on host:** use `container.getJdbcUrl()` or `container.getHost()` + `container.getMappedPort(5432)` when needed.
- **Other containers on the same Docker network:** use the network alias and **internal port**; `localhost` inside a container usually refers to that container itself.
- **Kafka:** prefer APIs returning the proper bootstrap endpoint, since brokers can use advertised listeners and multiple addresses.
- **Never hardcode a fixed host port.** Testcontainers uses dynamic port mapping to avoid collisions among concurrently running containers.
- **Query mapped ports only after the container has started.** Values depend on runtime and can change between runs.

## 5. Complete Example of an HTTP → Spring → PostgreSQL Slice

Suppose the project exposes `POST /orders` accepting `clientRequestId`, `customerId`, `sku`, `quantity` and returning JSON containing `orderId`; migrations create table `orders(id UUID, client_request_id TEXT, quantity INT)`. The test uses a real server and database, while each scenario keeps its own key.

```java
import com.fasterxml.jackson.databind.JsonNode;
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

import java.util.Map;
import java.util.UUID;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderResourceIsolationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void registerDatabase(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", postgres::getJdbcUrl);
        properties.add("spring.datasource.username", postgres::getUsername);
        properties.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate client;
    @Autowired JdbcTemplate jdbc;

    @Test
    void eachRequestHasIndependentData() {
        String requestId = "it-" + UUID.randomUUID();
        var request = Map.of(
            "clientRequestId", requestId,
            "customerId", "customer-001",
            "sku", "BOOK-001",
            "quantity", 2
        );

        ResponseEntity<JsonNode> response =
            client.postForEntity("/orders", request, JsonNode.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        UUID orderId =
            UUID.fromString(response.getBody().path("orderId").asText());

        Integer rows = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders " +
            "WHERE id = ? AND client_request_id = ? AND quantity = ?",
            Integer.class, orderId, requestId, 2
        );
        assertThat(rows).isEqualTo(1);
    }
}
```

**Prerequisites to run in practice:** the application needs the endpoint, schema/migrations, Spring Boot Test/JDBC dependencies, JUnit 5, AssertJ, Testcontainers, and a valid SKU fixture. If `OrderService` also calls an Inventory API, configure an appropriate HTTP stub; the snippet above solely illustrates endpoint allocation and data isolation.

### Why Does This Example Avoid Collisions?

1. `RANDOM_PORT` lets the HTTP server claim an available port.
2. `PostgreSQLContainer` keeps port `5432` inside the container while using a dynamic mapped port on the host.
3. `@DynamicPropertySource` feeds the datasource URL **from the running container** into the Spring context.
4. `requestId` differs across test methods; the query filters strictly by the scenario's key.
5. Assertions read **persisted data** via JDBC rather than relying on mocks or total row counts across the whole database.

This test **does not yet verify Kafka, email providers, or rollback on outbox write failures**. Its aim is establishing a real HTTP → persistence path with non-conflicting endpoints and data.

### Spring TestContext Cache and Container Lifecycle

Spring TestContext can cache application contexts across test classes. Meanwhile, `static @Container` managed by the JUnit Testcontainers extension typically stops after the class. If another class reuses a cached context whose datasource still points to a stopped container, tests can report intermittent `Connection refused` errors.

The fix is **synchronizing container and context lifecycles**: use containers that live as long as the context/suite, or explicitly close contexts appropriately when containers terminate. Do not apply `@DirtiesContext` to every test without measuring cost; recreating contexts repeatedly can severely slow CI. Properties varying per test class also factor into how the framework decides context reuse.

## 6. Temporary Directories and Files: Prefer `@TempDir`

Hardcoding `/tmp/orders/result.json` or `C:\temp\orders\result.json` causes two problems: parallel tests overwrite each other, and the path may not exist or lack permissions on other operating systems.

JUnit 5 supports provisioning temporary directories via `@TempDir`:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.assertj.core.api.Assertions.assertThat;

class ExportFileIT {
    @Test
    void writesToOwnDirectory(@TempDir Path tempDir) throws Exception {
        Path file = tempDir.resolve("result.json");
        Files.writeString(
            file, "{\"eventId\":\"demo\"}", StandardCharsets.UTF_8
        );

        assertThat(Files.readString(file, StandardCharsets.UTF_8))
            .contains("eventId");
    }
}
```

In this example `@TempDir` is injected per method, and JUnit manages directory scope and cleanup. In real projects, pass `tempDir` into the report exporter component or configure the output directory before executing the behavior under test; the code above illustrates file operations only.

### Build Paths via APIs, Never String Concatenation

```java
Path reportDir = tempDir.resolve("reports");
Files.createDirectories(reportDir);
Path reportFile =
    reportDir.resolve("order-" + UUID.randomUUID() + ".json");
```

`Path.resolve` works reliably across Windows and Linux. For filenames originating from untrusted data, validate against path traversal; IDs generated in tests can follow safe naming patterns. Distinguish **paths inside a container** from **paths on the host**, since a Linux container cannot automatically see `C:\...` on a Windows host without mounting/copying via supported mechanisms.

Other notes:

- Use try-with-resources to close `InputStream`/`OutputStream` and file handles; especially critical with Windows file locking.
- When using `@TempDir` at class scope, multiple methods may share the directory; generate unique filenames or coordinate concurrent writes.
- Never delete a shared workspace directory to clean fixtures; cleanup must touch only paths allocated to the test.
- If the application uses a global cache/temp file, an isolated `@TempDir` for outputs is not enough; configure the cache root as well.
- Never reference an instance `@TempDir` field from a static `@DynamicPropertySource` assuming the context already has the path, since directory allocation and Spring context construction lifecycles differ.

## 7. Database: Container, Schema, or Row Isolation?

| Isolation Approach | When Suitable | Risks |
|---|---|---|
| **Dedicated container** per class/suite | Testing migrations, constraints, or real DB transactions | Resource-heavy startup; must match context lifecycle |
| **Dedicated schema/database** in one DB server | Wanting to reuse a container while isolating tables/state | Migrations, permissions, `search_path`, connection pools |
| **Dedicated rows by key** on shared schema | Many independent scenarios, simple fixtures | FKs, sequences, broad cleanups, or shared unique keys |

For tests calling repositories inside the same Spring test transaction, `@Transactional` on the method can roll back after the test. Yet with `@SpringBootTest(RANDOM_PORT)`, HTTP requests run on **server threads** and typically have separate transactions. Rolling back the test thread **does not delete rows committed by the server**.

Therefore, if tests use real HTTP, choose one of these mechanisms:

- Provision a dedicated DB/schema and drop it at suite lifecycle end.
- Generate a unique `clientRequestId` and clean up precisely by key.
- Use fixtures and idempotent scenarios ensuring reruns do not affect other tests, alongside a stale-data purge policy.

Avoid `TRUNCATE orders` in `@AfterEach` if other tests use the same table. It can wipe data mid-assertion for another test and cause hard-to-trace flaky failures.

**Distinguish setup from assertion:** pre-creating fixture rows via SQL can be fine, yet the behavior under test (e.g., `POST /orders`) must be triggered through the public entry point. Fixture data may be shared only if truly immutable; any mutable state must be separated.

## 8. HTTP Stub: Dynamic Port Is Not Complete Isolation

For an external Inventory API or payment provider, an HTTP stub lets you control `200`, `429`, `503`, malformed responses, and timeouts. Use a dynamic port for the stub:

```java
import com.github.tomakehurst.wiremock.WireMockServer;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;

WireMockServer stub = new WireMockServer(options().dynamicPort());
stub.start();
try {
    String baseUrl = stub.baseUrl();
    // Build/configure the app's HTTP adapter using baseUrl.
    // Stub responses and call the real adapter.
} finally {
    stub.stop();
}
```

This snippet is a **lifecycle skeleton**, not a full test. `baseUrl()` is retrieved after the server starts. When using Spring TestContext, configure the dependency URL **before the context/HTTP client reads the property**. Use a JUnit extension or appropriate initializer to synchronize start order and injection; never let `@DynamicPropertySource` read an unstarted stub.

A dedicated port does not guarantee **dedicated stub state**: if multiple scenarios share one WireMockServer, mappings, request journals, scenario states, and resets must also be managed. Never reset the stub while another test is still sending requests through it. Verify requests at the stub by correlation key or distinct path.

## 9. Kafka: Logical Namespaces Differ from Network Endpoints

Even when Kafka runs in Testcontainers with a dynamic bootstrap endpoint, two tests can still cross-contaminate if they share topics, groups, or event IDs.

| Identifier | Purpose | Strategy |
|---|---|---|
| **Topic** | Message stream | Isolate per suite/scenario when broker is shared |
| **Consumer group ID** | Partition assignment and offset tracking | Isolate across independent consumer tests; keep constant in restart scenarios |
| **Message key** | Partition routing, ordering within same partition | Use business key (e.g., `orderId`), not random when ordering matters |
| **Event ID** | Deduplication and tracing | Unique per event/scenario; **keep identical** when testing redelivery |
| **Correlation/request ID** | Links HTTP request and event | Scenario-specific and included in logs/assertions |

Example name generation:

```java
String suiteId = UUID.randomUUID().toString().replace("-", "");
String topic = "orders.it." + suiteId;
String groupId = "orders-consumer-it-" + suiteId;
String eventId = UUID.randomUUID().toString();
```

**Creating strings does not create Kafka topics.** Tests must create topics using Kafka `AdminClient`/`NewTopic` or appropriate admin configuration, and pass the exact topic/group to both producer and listener **before the consumer starts**.

Example listener reading configuration:

```java
@KafkaListener(
    topics = "${it.orders.topic}",
    groupId = "${it.orders.group-id}"
)
public void onOrderCreated(OrderCreated event) {
    // ...
}
```

When a Spring context is already cached with a listener bound to an older topic/group, changing properties per class might not switch the listener's target. Context caching, container lifecycles, and namespaces must be designed consistently.

### Do Not Confuse Consumer Groups with Broadcast

Two consumers **in the same group** usually split partitions among themselves; there is no guarantee both receive every message. If two independent tests want to read the same event, use separate groups or topics. Conversely, if the goal is testing rebalance between two consumers in the same group, partition splitting is precisely the behavior to assert.

### Awaiting Asynchronous Results Properly

```java
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    assertThat(notificationRepository.countByEventId(eventId))
        .isEqualTo(1);
});
```

This assumes Kafka Testcontainers, a real listener, repository, and Awaitility are configured. Use bounded polling instead of fixed `Thread.sleep`. To prove idempotency, republish **the same event ID** and observe proof that the second processing occurred; checking row count `1` too early can give a false positive.

Prefer obtaining the Kafka bootstrap endpoint returned by Testcontainers (exact method depends on module/version). Hardcoding `localhost:9092` can fail due to advertised listeners or host port mapping.

## 10. Other Dependencies Also Need Namespaces

| Dependency | Conflict-Prone Resources | How to Organize |
|---|---|---|
| Redis | Keys, pub/sub channels, distributed locks | Unique prefix, TTL, or intentional prefix-scoped cleanup |
| S3/MinIO/LocalStack | Buckets, object keys, queues, tables | Dedicated bucket or prefix per suite/job |
| Elasticsearch/OpenSearch | Indexes, aliases | Dedicated index; clean up only test-created indexes |
| SMTP sandbox | Recipients, message IDs, inboxes | Unique recipient/test tag and verify matching message |
| Scheduler | Job IDs, triggers, lock rows | Unique job name or isolated scheduler |
| File watcher/cache | Directories, watch handles, cache roots | Dedicated temp directory and resource handles |
| Service discovery | Service registration names, addresses | Unique namespace and deregister on exit |

Separate namespaces are still insufficient if a test executes **global** operations. For example, Redis `FLUSHALL` or deleting an entire bucket can destroy other tests' data regardless of prefixes. Clean up only owned resources.

## 11. In-JVM Parallelism Differs from Cross-CI-Job Parallelism

There are at least two concurrency layers:

1. **In-JVM:** JUnit runs multiple classes/methods concurrently; static fields, Spring contexts, or resource managers can be shared.
2. **Across processes/jobs:** Maven/Gradle forks, CI matrices, or two pipelines running on the same host; separate JVMs do not share internal locks.

JUnit's `@ResourceLock` can coordinate tests within a supported runner scope, yet **is not a distributed lock across two CI jobs**. Protecting a shared staging environment requires dedicated namespaces, real coordination mechanisms, or non-overlapping schedules.

Independent containers reduce state bleed, yet launching dozens of containers simultaneously can exhaust CI CPU, RAM, disk, or network limits. Measure performance and cap parallelism appropriately. Timeouts caused by CI resource exhaustion still require diagnosis rather than blindly blaming business bugs.

### Readiness Differs from an Open Port

A dependency may have opened a socket yet not run migrations, created topics, or subscribed listeners. Tests should wait for **real readiness** tied to behavior: DB accepting connections and finished migrating, broker holding metadata/topics, and consumer listeners ready.

Do not paper over this with `Thread.sleep(5000)` throughout tests. Use readiness checks and bounded polling, logging the cause on timeout.

## 12. Resource Lifecycle: Acquire → Configure → Use → Release

```mermaid
flowchart LR
  A[Acquire: allocate resources] --> B[Configure: endpoints and namespaces]
  B --> C[Use: trigger and assert]
  C --> D[Release: close/delete within scope]
  D --> E[Verify: no state leaked]
```

**Acquire:** the system allocates ports, temp directories, containers, or namespaces.  
**Configure:** pass URLs/ports, topics/groups, DBs/schemas, and file paths to the application **before components use them**.  
**Use:** send real requests, publish events, or call public APIs; verify data matching the correlation ID.  
**Release:** close HTTP stubs, streams, clients/consumers, and let frameworks clean up framework-owned resources.  
**Verify:** on failure, capture logs of endpoints/namespaces, boundaries, and cleanup state; never log secrets.

Self-managed resources must be closed even when assertions fail, via `finally` or try-with-resources. Resources managed by JUnit/Testcontainers should not be manually closed in conflict with their chosen lifecycle.

### Safe Scope-Based Cleanup

Do not run:

```sql
-- Do not use when multiple tests share a database and run in parallel:
TRUNCATE TABLE orders;
```

Instead, when constraints and ownership are clear:

```sql
-- Example only: delete rows belonging strictly to the test request,
-- ordered child-before-parent matching the real schema's FKs.
DELETE FROM orders WHERE client_request_id = ?;
```

The SQL is illustrative and must not be used verbatim if FKs/outbox tables or other schemas exist; cleanup must account for table ordering and related state. In many cases, **destroying a dedicated schema/container** after the suite is safer and simpler than per-table cleanup.

## 13. Diagnosing Three Real-World Scenarios

### Scenario A: Two Tests Fight Over Port 8080

**Symptom:** Tests A and B pass individually, yet when run concurrently one throws `BindException`.

**Fix:** switch the server to `@SpringBootTest(RANDOM_PORT)` and use `TestRestTemplate` or `@LocalServerPort` to read the real address. If an HTTP stub also uses a fixed port, switch the stub to a dynamic port. Changing to `8081` merely moves the collision elsewhere.

### Scenario B: Kafka Sends Successfully Yet Test Receives the Wrong Event

**Symptom:** the producer gets acknowledgment, yet Test A never sees the event while Test B receives a "stray" message.

**Investigation:** check topic, group ID, offsets, listener readiness, correlation ID, and whether another test resets topics/journals. Two consumers in one group may be splitting partitions. Separate namespaces, filter by `eventId`, and await side effects with a timeout.

### Scenario C: Fixture File Fails on Windows

**Symptom:** `AccessDeniedException`, locked file, or `/tmp/orders` does not exist.

**Fix:** `@TempDir Path`, `resolve` to build paths, and try-with-resources to close streams. If a container needs to read a file, mount/copy from host to a container path via supported mechanisms; never assume host paths exist inside the container.

## 14. Practice Exercise: Designing a Conflict-Free Suite

**Context:** Three order-creation tests currently use `localhost:8080`, PostgreSQL `localhost:5432`, and Kafka `localhost:9092`. Two write `C:\temp\orders.json`. All three use `requestId="test-order"`; Kafka listeners share group `orders-it`.

### Tasks

1. Catalog every resource that can collide, marking which belong to method, class, Spring context, and CI job.
2. Move the HTTP server to `RANDOM_PORT`, PostgreSQL to Testcontainers, and wire `getJdbcUrl()` into the Spring datasource.
3. Use `@TempDir` for isolated file writes and explain cleanup when a test fails.
4. Provision Kafka topics/groups under an appropriate namespace; explain when to keep the same group for restart/rebalance testing.
5. Run two requests in parallel with distinct `requestId`s; assert rows/events by each scenario's exact key.
6. Propose investigation steps if the suite remains flaky: readiness, context caching, cleanup, topic offsets, CPU/memory, and file handles.

| Resource | Recommended Allocation | Evidence |
|---|---|---|
| HTTP server | `RANDOM_PORT` per Spring context | HTTP client calls the right server |
| PostgreSQL | Dynamic mapped port; lifecycle aligned with context | Datasource URL supplied by container |
| Inventory stub | Dynamic port per class/context | HTTP requests verified at stub |
| Output file | `@TempDir` per method | File resides strictly in isolated path |
| Kafka topic/group | Dedicated namespace for independent consumer tests | Listener reads the exact event |
| Request/event ID | Distinct UUID per scenario | Assertions filter by that exact ID |

**Evaluation criteria:** explain who allocates each resource, when endpoints become ready, where clients are configured, ownership and cleanup, parallel run capability, and oracles. Switching one fixed port to another fixed port is not an acceptable solution.

## 15. Checklist for Stable Integration Tests in CI

- [ ] HTTP servers, HTTP stubs, and containers use dynamic ports or explicit resource coordination.
- [ ] Clients retrieve endpoints from actual started resources; no hardcoded dependency ports.
- [ ] Spring TestContext and dependency lifecycles match; cached contexts never hold stopped container addresses.
- [ ] Fixtures/output files use `@TempDir` or dedicated test-owned directories.
- [ ] PostgreSQL data, schemas, or containers are isolated; cleanup never deletes other tests' data.
- [ ] Topics, consumer groups, message keys, and `eventId`s have clear scopes.
- [ ] Assertions filter data by correlation ID and verify real side effects.
- [ ] Dependencies meet readiness before execution; async polling uses bounded timeouts.
- [ ] Concurrency limits match CI CPU/RAM/container runtime capacity.
- [ ] File handles, HTTP stubs, consumers, and self-managed resources are closed on test failure.
- [ ] Logs capture endpoints/namespaces/correlation IDs for diagnosis without leaking passwords or tokens.
- [ ] Tests pass/fail identically under the contract whether run alone or in parallel.

**Remember:** Isolating integration resources means co-designing **identifiers, endpoint allocation, configuration, lifecycles, and oracles**. Dynamic ports avoid socket contention, `@TempDir` avoids file overwrites, and dedicated namespaces avoid DB/broker data cross-contamination. When every test knows exactly which resources it owns, the suite reflects real behavior while remaining stable in CI.
