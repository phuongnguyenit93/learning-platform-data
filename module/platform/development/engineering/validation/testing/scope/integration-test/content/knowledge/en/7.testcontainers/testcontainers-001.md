# The Role of Testcontainers in Testing with Real Dependencies

> **Chapter:** Testcontainers  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Context:** Learn integration test design to verify real interactions between APIs, services, databases, messaging, and external dependencies. Practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable test suites in CI.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why running **real dependencies** helps integration tests catch bugs that mocks or embedded databases can miss.
2. Describe how **Testcontainers** works, how it manages container lifecycles, and the boundaries of test evidence.
3. Combine **JUnit Jupiter**, **Spring TestContext**, **Testcontainers PostgreSQL**, and dynamic datasource configuration in an HTTP → service → database test.
4. Distinguish between testing **Kafka publishing** and verifying that **the consumer actually processed the event**; design final-state assertions.
5. Choose strategies for fixtures, cleanup, transactions, image versions, and resource isolation so that test suites run reliably on developer machines and in CI.

## 1. Why Do Integration Tests Need Real Dependencies?

Suppose the system receives an order creation request and saves it to PostgreSQL. A unit test might configure a mock repository to return the entity successfully:

~~~java
when(orderRepository.save(any(Order.class)))
    .thenAnswer(invocation -> invocation.getArgument(0));
~~~

This unit test is suitable for checking business branches inside the service. However, it **does not run real SQL**, nor does it verify JPA mappings, unique constraints, foreign keys, data types, isolation, or database connectivity. The test can pass even though the real running application fails because:

- Column names on the entity do not match the migration.
- A string that is too long is rejected by the real column data type.
- Two concurrent requests contend for the same key and trigger a race condition.
- A SQL statement is only supported by the production database while an embedded database handles it differently.
- Transaction rollback does not cover all required operations.

Similarly, when a producer sends an event to a mock publisher, the test can prove **that the publish method was called**, but it does not prove that the serializer, broker configuration, topic, key, consumer group, or real consumer works.

**Real dependency** in this lesson means using the actual software implementation for the dependency you want to verify—for example, a **PostgreSQL server**, **Kafka broker**, or **Redis server**—rather than just a mock sharing the same interface. That dependency runs in a test environment whose configuration, data, and lifecycle are controlled by the test suite.

### Comparing Levels of Dependency Substitution

| Approach to providing dependency | Verifies well | Main limitations | Appropriate when |
|---|---|---|---|
| **Mock/stub** | Call-branch logic, simulated response/error handling | Does not prove protocol, engine, transaction, or real data behavior | Unit tests, testing rare errors, consumer contract tests with provider-verified stubs |
| **In-memory/embedded database** | Basic mapping or persistence within the embedded engine | SQL dialect, constraints, transactions, and optimizer may differ from production DB | Fast tests where dialect differences are not in scope |
| **Manually shared real dependency** | Real engine behavior | Residual state, hard-to-control versions, conflicts during parallel runs, machine vs. CI drift | Shared integration environments with strong data governance |
| **Testcontainers** | Real engine/broker behavior with version, startup, and lifecycle scoped to tests | Startup resource overhead, requires container runtime; does not automatically replicate all production configs | Component integration tests, persistence/messaging tests in CI |
| **Multiple real systems in an integration environment** | Cross-system contracts, networking, and business flows | Complex operational coordination, harder to isolate | Testing inter-system interactions, pre/post-deploy smoke tests |

Thus, **Testcontainers is a tool for provisioning real dependencies** for tests. It brings test evidence closer to production, but it does not automatically turn every test that uses containers into an end-to-end test or a system integration test.

## 2. What Is Testcontainers and What Does It Do in the Test Lifecycle?

**Testcontainers** is a suite of libraries that supports starting, configuring, and cleaning up containers for tests. With Java, JUnit/Spring can control these containers in code: declaring images, setting ports/environment variables, waiting for service readiness, retrieving dynamic connection addresses, and stopping containers at the end of the chosen scope.

A typical lifecycle:

~~~mermaid
flowchart TD
    A[JUnit starts test] --> B[Testcontainers requests container runtime]
    B --> C[Create PostgreSQL/Kafka container]
    C --> D[Wait for readiness]
    D --> E[Read host and mapped port]
    E --> F[Spring TestContext receives dynamic properties]
    F --> G[Spring initializes datasource/producer/consumer]
    G --> H[Fixture sets up initial state]
    H --> I[Run API/service test]
    I --> J[Assertions on response and real state]
    J --> K[Cleanup per test scope]
    K --> L[Stop and release container per lifecycle]
~~~

Key concepts:

| Concept | Role |
|---|---|
| **Container image** | Specifies the dependency software and version, such as PostgreSQL or Kafka |
| **Container instance** | Isolated process running the dependency with its configuration and data |
| **Mapped port** | Container has an internal port; the host is assigned a port that can change across runs |
| **Wait strategy/readiness** | Confirms the dependency is ready before the application/test connects |
| **JUnit extension** | Coordinates starting/stopping containers marked with the corresponding annotations |
| **Spring dynamic properties** | Supplies JDBC URL, username/password, and bootstrap servers to ApplicationContext at test startup |
| **Resource cleanup** | Stops/releases containers and related resources according to the tool/runtime policy |

A container creates a **real service in the test environment**, not a complete replica of production. For example, a PostgreSQL container may differ from production in extensions, collation, replication configuration, data volume, disk I/O, or network policy; a single-broker Kafka container does not reproduce multi-broker quorum behavior or node-loss scenarios in a large cluster.

### Two Misconceptions to Avoid

**Misconception 1: “Using Testcontainers means we already did end-to-end testing.”** A test that starts a real PostgreSQL container but only runs the controller/service/repository of one application is still an **integration test of that application's components**. To test the Order System interacting with the real Inventory System, both systems must be included in the test scope and outcomes must be observed on the receiving side.

**Misconception 2: “Since the container is running, the test accurately reflects production.”** Using the right technology and version improves representativeness, but factors such as config, permissions, volumes, TLS, topology, migrations, and networking still need to be configured or tested separately.

## 3. Which Dependencies Should Run with Testcontainers?

You do not need to bring the entire ecosystem into every test. Start from the **specific risk** you need to prove:

| Testing goal | Dependency to run for real | Key assertions |
|---|---|---|
| JPA/entity mapping, SQL queries, and migrations | Database with the same engine as production | Actual data and constraints in the DB |
| Transaction rollback when a write step fails | Real database | No partial records/side effects within the transaction scope |
| Uniqueness/idempotency at the storage level | Real database, real request or consumer | One effect per business key; state is not decremented/incremented twice |
| Producer sends the right event to the broker | Real Kafka | Message has the right topic/key/headers/payload |
| Kafka consumer deserializes and writes to DB | Real Kafka + real database + running consumer | Target DB state after processing, with a bounded timeout |
| TTL/atomic commands on Redis | Real Redis | TTL, atomicity, and key state as required |
| HTTP client handling specific errors from a partner | Contract-backed HTTP stub, or real sandbox when needed | Retry/error mapping, metadata, auth within the test boundary |
| Order → Inventory interaction in a real environment | Both services with related infrastructure | Order and real reservation reach final state |

**Selection principle:** Run a dependency for real when its behavior or technical contract is part of the test objective. For dependencies outside that scope, stubs/contract tests can reduce cost and increase control over failure scenarios. A quality test suite typically combines multiple layers rather than trying to use one test type to address every risk.

## 4. PostgreSQL Example: Designing an Integration Test from API to DB

### 4.1. Assumed Business Contract

Suppose **Inventory Service** receives a stock reservation request:

~~~http
POST /v1/reservations
Content-Type: application/json

{
  "orderId": "ORD-IT-123",
  "sku": "SKU-IT-123",
  "quantity": 2
}
~~~

In this example:

- The SKU must exist in the **stock** table with non-negative **available**.
- A request is valid when **quantity > 0** and **available >= quantity**.
- First-time success returns **201** with **reservationId**, **status=RESERVED**; the DB creates one reservation and decrements available stock.
- A request exceeding available quantity returns **409 OUT_OF_STOCK**, leaving the DB unchanged.
- Resubmitting the same **orderId, sku, quantity** returns **200** with the previous reservation ID, without decrementing stock a second time.

This is a **hypothetical contract for the lesson**. In real systems, response codes, idempotency design, and schemas must follow the agreed specification.

Assume Flyway/Liquibase (or equivalent migration) has created the schema:

~~~sql
CREATE TABLE stock (
    sku VARCHAR(100) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE reservations (
    reservation_id VARCHAR(100) PRIMARY KEY,
    order_id VARCHAR(100) NOT NULL UNIQUE,
    sku VARCHAR(100) NOT NULL REFERENCES stock(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(30) NOT NULL
);
~~~

Using real PostgreSQL allows the test to observe **UNIQUE**, **CHECK**, foreign keys, SQL dialect, transactions, and actual write outcomes. Tests should not manually create tables in every method if production uses migrations: let Spring start up with the application's migration mechanism, which also verifies that migrations run successfully on the target engine.

### 4.2. JUnit Jupiter + Spring TestContext Configuration

The example below uses the **familiar Testcontainers Java 1.x API** (such as the 1.20 branch) and Spring Boot 3.x. When using a **different Testcontainers major version**, check the corresponding artifacts and packages before copying imports; module class names may change. Required dependencies include JUnit Jupiter, Spring Boot Test, Spring JDBC, Testcontainers JUnit Jupiter, and the PostgreSQL module; the execution environment needs an accessible container runtime.

~~~java
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class ReservationPostgresIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void registerDatabase(DynamicPropertyRegistry properties) {
        properties.add("spring.datasource.url", postgres::getJdbcUrl);
        properties.add("spring.datasource.username", postgres::getUsername);
        properties.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    // By default, JUnit Jupiter creates a new instance per test method.
    private final String testId = UUID.randomUUID().toString();
    private final String orderId = "ORD-IT-" + testId;
    private final String sku = "SKU-IT-" + testId;

    @BeforeEach
    void insertFixture() {
        jdbc.update(
            "insert into stock(sku, available) values (?, ?)",
            sku, 3
        );
    }

    @AfterEach
    void cleanupFixture() {
        jdbc.update(
            "delete from reservations where order_id = ?", orderId
        );
        jdbc.update("delete from stock where sku = ?", sku);
    }

    private MvcResult request(int quantity, int expectedStatus)
            throws Exception {
        return mvc.perform(post("/v1/reservations")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("""
                        {"orderId":"%s","sku":"%s","quantity":%d}
                        """.formatted(orderId, sku, quantity)))
                .andExpect(status().is(expectedStatus))
                .andReturn();
    }

    private int available() {
        return jdbc.queryForObject(
            "select available from stock where sku = ?",
            Integer.class, sku
        );
    }

    private int reservationCount() {
        return jdbc.queryForObject("""
                select count(*) from reservations where order_id = ?
                """, Integer.class, orderId);
    }

    @Test
    void reserveExactAvailableStock() throws Exception {
        request(3, 201);
        assertEquals(0, available());
        assertEquals(1, reservationCount());
    }

    @Test
    void exceedingStockKeepsDatabaseUnchanged() throws Exception {
        mvc.perform(post("/v1/reservations")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("""
                        {"orderId":"%s","sku":"%s","quantity":4}
                        """.formatted(orderId, sku)))
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.code").value("OUT_OF_STOCK"));

        assertEquals(3, available());
        assertEquals(0, reservationCount());
    }

    @Test
    void retryDoesNotReserveTwice() throws Exception {
        MvcResult first = request(2, 201);
        String reservationId = new com.fasterxml.jackson.databind.ObjectMapper()
                .readTree(first.getResponse().getContentAsString())
                .path("reservationId").asText();
        assertFalse(reservationId.isBlank());

        mvc.perform(post("/v1/reservations")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("""
                        {"orderId":"%s","sku":"%s","quantity":2}
                        """.formatted(orderId, sku)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.reservationId").value(reservationId));

        assertEquals(1, available());
        assertEquals(1, reservationCount());
    }
}
~~~

**Interpreting results within scope:** This test runs Spring MVC → application service → repository → real PostgreSQL. **MockMvc** processes requests in-process at the servlet layer; it does **not** verify a server listening on a real network port. If you need to test networking, TLS, container-to-container DNS, or proxies, start a web server (e.g., **RANDOM_PORT** or an application container) and call it over HTTP.

**Why not just assert status 201?** The status code can be right even if the code returns a response before a write failure or when mapping is wrong. Counting reservations and reading available stock from PostgreSQL provides evidence that the side effect was persisted with the expected data.

This example assumes a simple schema and existing endpoints. In a real application, you must include migrations, related foreign keys, events/outbox if present, and adjust cleanup accordingly. **Do not treat this snippet as a standalone runnable project** without the application code.

### 4.3. Understanding Container Lifecycle and Spring Context

In the example:

1. **@Testcontainers** enables the JUnit Jupiter integration.
2. **@Container static** manages the container at the **test class** scope (started once for the class, stopped after the class completes by the lifecycle extension).
3. **@DynamicPropertySource** provides **suppliers** for the JDBC URL, username, and password. Host/port details depend on the running container, rather than hardcoding **localhost:5432**.
4. Spring TestContext initializes **ApplicationContext**, the data source, and migrations using these properties.
5. **@BeforeEach** creates the fixture for each test; **@AfterEach** cleans up data created by the test.

Do not confuse container scope with data scope. **A PostgreSQL container shared across a test class** can still hold data from multiple tests; starting once does not automatically reset the database after each method.

**Note on Spring context caching:** Spring can cache an ApplicationContext across multiple test classes. If a context is reused while the previous class's container has already stopped, the datasource may hold a URL pointing to a dead container. Design the lifecycle to match caching, for example:

- Use containers managed with a lifetime at least as long as the contexts sharing them, or ensure the appropriate context is refreshed.
- Do not blindly reuse an ApplicationContext with dynamic properties pointing to another container that has already stopped.
- Only use **@DirtiesContext** when you genuinely need to refresh the context; overusing it can slow CI down significantly.

In Spring Boot versions supporting **@ServiceConnection** (since Boot 3.1 with the appropriate Testcontainers integration), you can use automatic connection details for supported containers instead of manually registering all JDBC properties. These two approaches are **configuration alternatives**, and there is no need to combine both to point to the same datasource.

~~~java
// Optional example when the project supports Spring Boot ServiceConnection:
@Container
@org.springframework.boot.testcontainers.service.connection.ServiceConnection
static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

// When using this approach for a supported datasource,
// there is no need to register the same JDBC properties with DynamicPropertySource.
~~~

The snippet above illustrates a configuration option and is not meant to be added directly alongside the complete code above. It requires the appropriate Spring Boot Testcontainers dependency and compatible library versions.

## 5. Fixtures, Transactions, and Data Isolation

### 5.1. A Dedicated Container Does Not Equal a Good Fixture

A **fixture** accurately describes the state before the test runs: how much stock exists, whether an order already exists, and which events have been processed. Tests should assign a **unique business key** per run to avoid key collisions across tests or CI pipelines.

One way to structure this:

~~~text
Given:
  orderId = ORD-IT-<test-id>
  sku     = SKU-IT-<test-id>
  stock.available = 3
  reservations by orderId = 0

When:
  POST reservation quantity = 4

Then:
  HTTP 409 OUT_OF_STOCK
  stock.available = 3
  reservations by orderId = 0
~~~

A random ID reduces the risk of key collisions, but it is **not enough** if multiple tests still share a warehouse, global balance, Kafka topic, or consumer group. You must list every resource that the scenario mutates.

### 5.2. Test Transactions Have Specific Boundaries

Spring TestContext supports **@Transactional** on tests, typically rolling back changes in the test-managed transaction after the method finishes. This is useful for some persistence tests, but it is not a cleanup mechanism for every integration test.

- With **MockMvc** running synchronously on the same thread, part of the execution path may join the test-managed transaction depending on configuration; rollback may prevent you from verifying real commits.
- With **RANDOM_PORT**, requests enter the server on a different thread/transaction; rolling back the test transaction does **not** automatically undo commits performed by the server.
- With a **Kafka consumer**, message processing happens in another thread/process outside the test transaction.
- With two applications and two databases, do not assume a single ACID transaction spans the entire request and message flow.

If the goal is to prove **commit**, **rollback on service failure**, or **idempotency across messages**, assert on the actual state after the action completes. You can use explicit cleanup, isolated databases/schemas, or container resets according to runtime policy.

### 5.3. Isolation Strategies

| Strategy | Advantages | Risks/considerations |
|---|---|---|
| Dedicated container per test class | Reduces shared state between classes; straightforward lifecycle | Starting many containers is time-consuming |
| Shared container within a class; unique ID + cleanup per method | Amortizes startup time, controls state | Incomplete cleanup will affect subsequent tests |
| Dedicated database or schema per test/run | Good isolation for parallel runs | Repeated migrations/setup, requires proper datasource configuration |
| Transaction rollback | Simple for DB cases within the same managed transaction | Does not roll back side effects in other threads/processes/brokers |
| Reset/truncate in an exclusively allocated environment | Fast clean state | Unsafe on a shared database; must account for FKs and parallel tests |
| Testcontainers container reuse for local dev | Can reduce startup time during development | Residual state; unsuitable to rely on by default for cleanliness in CI |

Do not configure **container reuse** as an assumption about how tests are isolated. A container kept alive across runs can retain stale data. CI should prioritize deterministic lifecycles, clean data, and zero reliance on state from prior runs.

## 6. Kafka with Testcontainers: From Publishing Messages to Verifying Consumer State

Testcontainers can also spin up a **real Kafka broker** for integration tests. In an Order → Kafka → Inventory system, two levels must be distinguished:

1. **Producer integration test:** Order publishes an event; the test reads the event from the real broker and verifies topic, key, headers, and payload/schema.
2. **Consumer integration test:** Inventory consumer reads the event from the real broker, deserializes it, runs business logic, and writes to the DB; the test checks the target state after the consumer processes it.

Merely calling the producer successfully does not prove the consumer read or committed it. Simply seeing a message in the topic also does not prove the receiving system processed it properly.

~~~mermaid
flowchart LR
    T[JUnit Test] --> P[Order Publisher]
    P --> K[(Kafka Testcontainer)]
    K --> C[Inventory Consumer]
    C --> D[(PostgreSQL Testcontainer)]
    T -. verify message .-> K
    T -. verify final state .-> D
~~~

### 6.1. Providing Bootstrap Servers Dynamically

The following snippet illustrates the **instantiation pattern of Testcontainers Java 1.x supporting ConfluentKafkaContainer**. Module/class names and compatible images must be verified against the **Testcontainers version** your project uses; do not copy imports from an older-version example into a new major version without checking.

~~~java
import org.junit.jupiter.api.Test;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.ConfluentKafkaContainer;
import org.testcontainers.utility.DockerImageName;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@Testcontainers
class KafkaIntegrationExample {
    @Container
    static final ConfluentKafkaContainer kafka =
            new ConfluentKafkaContainer(
                    DockerImageName.parse("confluentinc/cp-kafka:7.6.1"));

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry properties) {
        properties.add(
            "spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers
        );
    }
}
~~~

This is an **illustrative configuration snippet**, not a complete test: the Spring application and consumer/producer must be initialized and brought into the appropriate test scope. A test that has both a real database and a real broker will need to provide **both** sets of connection properties or use the corresponding connection details mechanism.

With a broker, tests often need to wait for the topic/consumer subscription to be ready before publishing, especially when starting from a new consumer group. Avoid relying on fixed **Thread.sleep** calls hoping the listener has started.

### 6.2. Waiting for Asynchronous Results Properly

Suppose the Inventory consumer receives a **reservation.requested** event and writes a reservation to the DB. An assertion can use Awaitility:

~~~java
import java.time.Duration;
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;

await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertEquals(1, repository.countByOrderId(orderId))
    );
~~~

Meaning: Wait for an **observable business condition** to converge within a bounded deadline. The 15-second deadline is only an example; set it based on environment characteristics and product requirements.

For **duplicate event** scenarios, asserting that one reservation exists right after the first event is **not enough** to confirm idempotency. You need evidence that both messages were received/processed or ignored by the consumer, and only then check that the number of side effects remains one. You can track metrics/inbox tables, offsets, or correlated processing signals; avoid just sleeping a few seconds and guessing no change occurred.

### 6.3. Bugs Caught by a Real Broker

- Producer misconfigured with the wrong bootstrap server, topic, or serializer.
- Event key/headers/payload violating the contract.
- Consumer using an incompatible deserializer or schema version.
- Listener handling errors, retries, commits/acks, or dead-letter routing contrary to policy.
- Consumer DB write failing after receiving the message, with redelivery causing duplicate side effects.
- Event processing order and eventual consistency differing from business expectations.

Testcontainers providing a real broker is the foundation for verifying those interactions. Simply starting a broker **does not guarantee** the scenarios are tested; explicit actions and assertions are required.

## 7. Testcontainers Can Run Many Services, but Scope Must Be Transparent

With **GenericContainer**, you can run images without dedicated modules, such as an internal HTTP service or a dependency with a health check endpoint. Typically, you need to declare ports, environment variables, volumes/networks, and an appropriate **wait strategy**.

~~~java
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.utility.DockerImageName;

GenericContainer<?> service = new GenericContainer<>(
        DockerImageName.parse("example/inventory-service:1.2.3"))
    .withExposedPorts(8080)
    .waitingFor(Wait.forHttp("/actuator/health")
        .forPort(8080)
        .forStatusCode(200));

// After service.start(), clients from the test host use:
// service.getHost() and service.getMappedPort(8080).
~~~

This is an **API configuration** example; the image **example/inventory-service:1.2.3** is only an illustrative name and should not be assumed to exist. A container listening internally on **8080** may be mapped to a different host port; therefore, do not hardcode **localhost:8080**. If multiple containers need to communicate within the same Docker network, use appropriate network aliases; the address path from the **test host** and the address path **between containers** are not necessarily the same.

When spinning up both real Order and Inventory services, you can verify cross-system interactions. When spinning up only PostgreSQL and Order Service, you are testing Order components against a real database. The test goal determines **which services must participate** and **where observations happen**.

## 8. Readiness, Versions, and Limits of “Production-Like”

### 8.1. Ready Means More Than a Running Process

A container can be in the **running** state before the database accepts connections, schema migrations finish, or consumer subscriptions are ready. The wait strategy should tie to an actual signal indicating the dependency is usable:

- PostgreSQL: the driver can open a connection and run an appropriate check query.
- HTTP service: the health/ready endpoint reflects that required components have initialized.
- Kafka: broker bootstrap is ready; individual consumers still need assignment/subscription confirmation if message timing matters.
- Search index/cache: required data state is ready before starting assertions.

Do not use **Thread.sleep(10000)** as a universal readiness mechanism. If startup fails, read container logs, migration output, and connection errors to fix the root cause.

### 8.2. Image Version Is Part of the Test

**postgres:16-alpine** is better than **postgres:latest** for major version predictability, though image tags can still be updated. When exact binary reproducibility is needed, pin by digest and manage updates intentionally. Choose an engine version compatible with production to test the exact SQL dialect and features in use.

For Kafka, different image distributions have different requirements for listeners, broker modes, and client versions. Do not assume every Kafka image is compatible with the same container wrapper; choose the module, image, and version supported by the library documentation.

### 8.3. Differences That Still Must Be Handled

| Aspect | Container in tests typically has | Production may differ |
|---|---|---|
| PostgreSQL | Single instance, small dataset, default config | Replication, partitioning, extensions, collation, large data volume |
| Kafka | Small broker, few partitions, no failure injection | Multi-broker cluster, replication, quotas, ACL/TLS |
| Network | Docker bridge and mapped ports | Service mesh, firewalls, load balancers, DNS, proxies |
| Auth | Simple test credentials | IAM, mTLS, secret rotation |
| Storage | Ephemeral volumes and local I/O | Network/storage classes, different throughput and backups |
| Observability | Container logs or test reports | Centralized tracing/metrics/logs, alerting |

Therefore, use **Testcontainers to verify real dependency behavior**, and supplement with other test environments when you need to prove topology, security, or performance. Do not treat a small single container as representative of the operational risks of a production cluster.

## 9. Strategies for Bringing Testcontainers into CI

### 9.1. Infrastructure Requirements

The CI environment needs a compatible container runtime and valid access permissions for the test process. On a local machine this may be Docker Desktop; in CI it is a runner or executor with appropriate container configuration. Testcontainers failing to see the daemon/socket/container runtime is an **environment error**, not a business logic bug.

Conceptually, a pipeline usually includes these steps:

~~~text
Checkout source
    ↓
Resolve test dependencies
    ↓
Start compatible container runtime
    ↓
Run component integration tests
    ↓
Collect JUnit reports + application/container logs
    ↓
Stop containers / cleanup resources
~~~

Do not automatically increase retries across the whole test suite when container connection errors appear. First check whether the runner has enough CPU/RAM/disk, whether images can be pulled, whether the network and runtime are available, whether the wait strategy is valid, and whether migrations are failing.

### 9.2. Optimizing Speed Without Losing Evidence

- **Do not start unnecessary containers.** Repository tests may only need PostgreSQL; just because the service also uses Kafka does not mean every test must start Kafka.
- **Use an appropriate lifecycle.** Per-class containers reduce startups within a class; shared contexts/containers can optimize further if tightly managed without causing data conflicts.
- **Cache images on runners when appropriate.** This reduces pull time, though images must be selected by controlled version/digest rather than floating tags.
- **Parallelize intentionally.** Tests modifying the same DB row, schema, topic, or consumer group will race even if given distinct orderIds.
- **Collect evidence on failure.** JUnit XML, relevant SQL state, container logs, correlation IDs, and event keys speed up investigation compared to only seeing “test timed out”.
- **Keep timeouts bounded and meaningful.** Startup timeout and eventual consistency timeout are two different issues; measure and configure them according to the exact wait point.

### 9.3. Container Lifecycle and Cleanup

Testcontainers usually supports cleaning up created resources at the end of the lifecycle. Nevertheless, you still need **business data cleanup** if multiple tests share a container within the same run. Do not rely on the container being deleted after the test class finishes to hide order-dependent or non-parallelizable tests.

The **reusable containers** feature serves certain local development workflows, but carries risks of residual data and a non-default lifecycle. Do not treat it as a CI speed optimization without actively designing data resets, versioning, and usage boundaries.

## 10. Scenarios to Design with Real Dependencies

From the stock reservation domain, you can build a useful test matrix:

| Scenario | Given | When | Then: response/message | Then: real state |
|---|---|---|---|---|
| **Reserve exact available stock** | available = 3, no reservation yet | POST quantity = 3 | 201 | available = 0; 1 reservation |
| **Exceed stock** | available = 3 | POST quantity = 4 | 409 OUT_OF_STOCK | available = 3; 0 reservations |
| **SKU does not exist** | No stock row | POST quantity = 1 | 404 SKU_NOT_FOUND | No new reservation |
| **Repeat same request** | available = 3 | POST same payload twice | Per idempotency contract | 1 reservation; stock decremented only once |
| **Duplicate request with different content** | Reservation already exists | POST same orderId, new quantity | 409 IDEMPOTENCY_CONFLICT (assumed) | Existing row and stock unchanged |
| **Two orders competing for last unit** | available = 1 | Send two concurrent requests | One succeeds, one fails out of stock | No oversell; no negative stock |
| **Failure in one write step** | Relational data needing same-transaction write | Induce controlled failure after first step | Error per contract | No partial write if within same transaction |
| **Event replay** | Real consumer, clean DB | Publish same eventId twice | Ack/retry per system rules | One business effect after two deliveries |
| **Schema-invalid message** | Real Kafka and consumer | Send payload missing required field | Reject/DLQ/handling per policy | No invalid data persisted |

Testcontainers provides **real infrastructure**; test code still must set up initial conditions, trigger the interaction, and observe final conditions. Race and retry scenarios must genuinely trigger the condition: sending two sequential requests does not prove concurrency, and merely calling a mock Kafka publisher does not prove replay through the broker.

## 11. Common Pitfalls When Adopting Testcontainers

| Symptom | Possible cause | How to inspect/handle |
|---|---|---|
| **Cannot connect to Docker daemon** | Runner lacks runtime or permissions | Check container infrastructure, permissions, and runtime connectivity |
| **Connection refused / wrong port** | Hardcoded port or container not ready yet | Use JDBC URL / bootstrap servers provided by Testcontainers, verify readiness |
| **Table does not exist** | Migration did not run, ran on wrong schema or datasource | Check Spring's actual datasource, Flyway/Liquibase logs, search path |
| **First test passes, subsequent test fails** | Shared container without data reset | Use distinct test IDs, proper FK cleanup, or separate DBs/schemas |
| **Passes alone, fails in parallel** | Fixtures contend for shared rows, topics, groups, or tables | Analyze shared data keys and isolate per run |
| **Spring context starts then DB disappears** | Context cache still holds connection to a stopped class container | Align context/container lifecycles, avoid improper context reuse |
| **Kafka test times out randomly** | Consumer not subscribed yet, group not ready, stale data | Wait for subscription/assignment, use dedicated topics/groups, inspect offsets/logs |
| **MockMvc passes but real deploy fails networking** | Test does not traverse real HTTP/TLS/network topology | Add RANDOM_PORT, GenericContainer, or cross-system smoke tests |
| **Tests slow due to numerous containers** | Container scope too small or starting unneeded dependencies | Group tests by risk, reuse with control within a run |
| **Test passes even though event is not consumed** | Only asserting publish or checking broker has message | Assert consumer/DB state after the message is actually processed |

Do not use “add sleep”, “increase timeout”, or “retry test until green” as default fixes. Those approaches easily mask broken lifecycles, non-independent fixtures, or unready consumers.

## 12. When to Combine Testcontainers with Stubs and Contract Tests?

Suppose Order Service calls Inventory Service over HTTP and then publishes to Kafka:

~~~mermaid
flowchart LR
    A[Order Controller] --> B[Order Service]
    B --> D[(Order PostgreSQL)]
    B --> C[Inventory HTTP Client]
    C --> E[Inventory Service]
    B --> K[(Kafka)]
~~~

You can layer the tests as follows:

1. **Unit tests:** check Order's calculations and business branches with mocks. Very fast.
2. **Consumer contract tests:** Order HTTP client against a stub tied to a contract verified by the Inventory provider. Proves the client understands requests/responses of the agreed interface.
3. **Component integration tests with Testcontainers:** Order runs for real with PostgreSQL/Kafka; Inventory HTTP can be a stub to focus on verifying Order's persistence and messaging.
4. **System integration tests:** real Order and Inventory operating together with real DB/broker; verify outcomes in Inventory or cross-system state.

Test scope determines **what evidence can be concluded**. A component integration test with real Kafka and a fake Inventory cannot conclude that real Inventory processed the event successfully. Passing a provider contract verification also does not automatically prove networking/configuration between the two services will work at deployment.

Choose execution schedules by cost/risk: relatively stable component integration tests can run on pull requests; select system integration smoke tests for critical flows run on integration/deploy pipelines; failure injection or multi-service recovery runs in dedicated environments. This is a reference strategy and should be adjusted to the project's actual speed and risk profile.

## 13. Practical Exercises

### Exercise A: Distinguish Bugs Caught by Testcontainers

Consider a repository with a method to save an order and a query checking for duplicate **externalRef**. The unit test uses a mock repository that always returns success. In production, inserts are sometimes rejected due to a unique constraint.

Answer:

1. Why did the mock fail to catch the bug?
2. Which dependency should run via Testcontainers?
3. What two assertions are needed besides the HTTP status?
4. If two concurrent requests use the same externalRef, why is sequential calling insufficient?

**Hint:** Real PostgreSQL has **UNIQUE(external_ref)** and concurrent transaction handling; you must verify the final row count and responses of both requests under concurrent execution.

### Exercise B: Design a Kafka Consumer Integration Test

A consumer processes **payment.completed** and updates order status in PostgreSQL. The broker can redeliver the same event. Design:

- Fixture: Order in **PENDING**, with no trace of the event ID yet.
- Input event with a unique **eventId**, orderId, status, version.
- Two publishes of the **same eventId** through real Kafka.
- How to wait for the consumer to receive/complete both messages.
- Final assertion: only one payment effect recorded, Order transitions to **PAID**, not processed twice.
- How to isolate topic/group/Order ID for parallel execution in CI.

**Hint:** Checking for exactly one row right after publishing the first message is not enough to prove idempotency; you must wait for evidence that the second message was processed or ignored.

### Exercise C: Design a CI Pipeline

A team has 200 unit tests, 60 component integration tests with PostgreSQL, 20 Kafka consumer tests, and 8 system integration smoke tests. Propose an execution order/stages, container boundaries, resource grouping, and evidence to collect when a test fails.

**Hint:** Split tests by required infrastructure; do not spin up Kafka for tests that only need PostgreSQL. Prioritize fast tests for early feedback, while still running integration tests that protect migrations, transactions, serialization, and critical flows before appropriate deployment stages.

## 14. Checklist Before Bringing Testcontainers Tests into CI

- [ ] Clearly identify the **SUT**, real dependencies, and technical risks being verified.
- [ ] Use engine and image versions compatible with features used in production.
- [ ] Initialize containers and dynamically configure **host/port/URL/credentials**; do not hardcode developer machine addresses.
- [ ] Have an appropriate **readiness** signal before sending requests or emitting events.
- [ ] Spring TestContext is configured against the right container; migrations/schema run using the application's real mechanism.
- [ ] Tests assert **responses or messages** and **real state** at dependencies/consumers within the test scope.
- [ ] Fixtures are independent with unique business keys; cleanup/reset accounts for FKs, transactions, and async processing.
- [ ] Do not rely on JUnit's **@Transactional** to roll back effects in HTTP servers, Kafka consumers, or other services.
- [ ] Do not treat a mock/stub as proof that a real partner system works.
- [ ] Concurrency, retry, and redelivery tests genuinely trigger the conditions they claim to verify.
- [ ] Timeouts are bounded; do not use **fixed sleeps** instead of readiness or eventual state checks.
- [ ] CI has the required container runtime, resources, and permissions; logs/test reports are collected on failure.
- [ ] Container lifecycle is compatible with Spring TestContext caching and multi-class test execution.
- [ ] Images/lifecycles and shared data do not make tests depend on execution order or prior runs.

**Key Takeaway:** Testcontainers lets integration tests exercise **real databases, brokers, or services in a controlled test environment**. Its value lies in catching bugs in **mapping, SQL, constraints, transactions, serialization, messaging, and connection configuration** that mock-based tests can miss. To draw accurate conclusions, always work from **goal → real dependencies to spin up → fixture → action → assertions on real state → data and lifecycle isolation**.
