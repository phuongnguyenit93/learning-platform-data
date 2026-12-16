# Identifying Flaky Tests Caused by Readiness, Transactions, and Eventual Consistency

## 1. Why Does the Same Integration Test Sometimes Pass and Sometimes Fail?

An order placement test calls `POST /orders`, writes an order into PostgreSQL, emits `OrderCreated` over Kafka, and then checks another consumer's projection table. On a developer's local machine, the test always passes. In CI, the exact same commit can fail in three ways:

1. The test sends a request too early, when PostgreSQL has just opened its port while migrations have not finished, the Spring context has not finished starting, or the Kafka listener has not yet been assigned partitions.
2. The test creates a fixture inside an uncommitted transaction, while the HTTP server or consumer reads using a transaction on another thread and therefore cannot see that data.
3. The request succeeded and the event was published, but the projection is updated asynchronously; the test asserts immediately and therefore sometimes arrives before the consumer.

These three failures look similar on the surface: `404`, `connection refused`, missing row, timeout, or mismatched expected state. Yet their root causes and fixes are completely different. **Increasing `Thread.sleep` to several seconds is not a diagnostic process**: it may hide the error on a fast machine, still fail on slow CI, and inflate total suite runtime.

The lesson **"Identifying Flaky Tests Caused by Readiness, Transactions, and Eventual Consistency"** belongs to the **Diagnostics and Maintenance** chapter in the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module. The module focuses on integration testing across API, service, database, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation so CI remains reliable.

### After This Lesson, You Can

- Recognize genuinely flaky tests and distinguish them from repeatable business bugs.
- Classify failures into readiness, transaction visibility/isolation, eventual consistency, or cross-test contamination.
- Define "ready" conditions at the right layer: container, database/migrations, Spring context, HTTP dependency, Kafka topic/consumer assignment.
- Explain why `@Transactional` on a test method does not roll back HTTP/Kafka requests running on other threads.
- Design committed fixtures and verify readback using an independent connection/transaction.
- Replace fixed sleeps with readiness barriers, completion markers, polling deadlines, and failure diagnostics.
- Read evidence from stack traces, logs, timestamps, offsets, transaction IDs, SQL, and metrics.
- Write tests that reproduce failures using fault injection or latches instead of "re-running until lucky."
- Build maintenance checklists and runbooks for integration test suites in CI.

## 2. "Flaky" Describes a Symptom, Not a Root Cause

A **flaky test** produces inconsistent pass/fail outcomes for the same code version, inputs, and expected contract due to timing, concurrency, resources, leftover state, or uncontrolled dependencies. Note that "same code" does not mean "same environment": high CPU load on a CI agent, slow Docker startup, broker rebalance, or a saturated database connection pool can all alter execution scheduling.

Distinguish carefully:

| Observation | Initial Interpretation | First Action |
| --- | --- | --- |
| Passes alone, fails in full suite | Likely cross-test interference/cleanup/lifecycle | Check fixture IDs, topic/group, static state |
| Usually fails right at startup | Likely readiness/configuration race | Inspect startup timestamps and first operation |
| Fails only when `@Transactional` is on the test | Likely uncommitted test fixture or wrong rollback scope | Inspect threads, transaction manager, connections |
| Fails asserting DB right after Kafka ACK | Likely eventual-consistency race | Check processed event marker/version |
| Fails near a fixed timeout | Likely latency/backpressure or waiting on wrong condition | Gather latency histogram and dependency state |
| Same wrong data on every run | Likely functional regression, not flaky | Check invariants/SQL/logic |
| Occasional 500 due to deadlock | Likely race/abnormal locking | Capture SQL state, lock graph, transaction logs |
| Passes on rerun yet data is wrong | Missing test assertions or undetected race | Review assertions and side effects |

**Do not automatically classify a test that fails once and passes on rerun as an infrastructure error.** A concurrency bug in production code can produce the exact same symptom. Retries help preserve evidence and classify, not replace root-cause analysis.

### 2.1. Invariants to Keep Constant When Comparing Two Runs

- Commit SHA and dependency lockfile.
- JUnit test name, invocation parameters, tags, and test task.
- JDK/Spring Boot/driver/Testcontainers/Kafka client versions.
- Docker images, schema migrations, and environment profile.
- Fixture IDs, random seeds, and fake clock configuration (if any).
- Number of JUnit threads, JVM forks, and CI shards.
- HTTP endpoint, Kafka topic/group, DB schema/connection.
- Which real dependencies or mocks/stubs the test uses.

If the failing run went through real Kafka while the rerun used a mock publisher, the two runs are not testing the same contract.

## 3. Timeline: Ready, Committed, and Converged Are Three Distinct Milestones

An integration workflow crosses multiple boundaries:

~~~mermaid
sequenceDiagram
    participant J as JUnit test
    participant API as Spring API
    participant DB as PostgreSQL
    participant B as Kafka broker
    participant C as Kafka consumer
    participant R as Projection DB
    Note over J,R: R1: Dependencies/migrations/listeners ready
    J->>API: POST /orders
    API->>DB: BEGIN + INSERT order/outbox
    DB-->>API: COMMIT
    API-->>J: 201 Created
    Note over J,R: T1: Source transaction committed
    API->>B: Publish OrderCreated
    B-->>API: Broker ACK
    B->>C: Deliver event
    C->>R: BEGIN + update projection
    R-->>C: COMMIT
    Note over J,R: E1: Projection converged
    J->>R: Read projection and assert state/version
~~~

This is **an illustrative timeline**: if the application uses a transactional outbox, a publisher may send to Kafka after the API returns its response rather than inside the request. The test must match the actual contract.

Three critical milestones:

1. **Ready (R1):** the component meets all preconditions to accept and process the expected operation.
2. **Committed (T1):** local/source-of-truth state is committed and visible per the isolation contract.
3. **Converged (E1):** the asynchronous pipeline has processed the message and the read model state has reached the value under assertion.

**Never infer** R1 from "port is open," T1 from "entity flushed," or E1 from "broker ACK." Different milestones require different observation signals.

### 3.1. Three Similar-Looking Races

~~~text
Readiness race:
  JUnit starts request BEFORE component is ready
  => connect/refused, topic missing, 503, schema missing

Transaction visibility race:
  JUnit inserts fixture but does NOT COMMIT
  Other thread/transaction reads fixture
  => row invisible / unexpected empty result

Eventual-consistency race:
  Source COMMIT succeeds
  Event is in transit / consumer not yet committed target
  JUnit asserts target too early
  => transient stale read, often passes on rerun
~~~

### 3.2. Key Distinguishing Questions

To investigate a missing row, first ask:

- **Which DB does the row belong to?** Source DB or target projection DB?
- **Had a commit occurred in that DB at the time of the read?**
- **Who performed the read?** Test thread, HTTP server thread, Kafka listener thread, scheduled worker?
- **Was any dependency/lifecycle barrier still incomplete?**
- **Does the contract require immediate visibility or allow eventual consistency?**

Answering these questions accurately is usually faster than raising a timeout and watching a single pass.

## 4. Symptom and Verification Matrix

| CI Symptom | Primary Hypothesis | Observation Needed | Evidence-Based Fix |
| --- | --- | --- | --- |
| `Connection refused` to PostgreSQL | Container/server not ready | Container state, healthcheck, JDBC connect timing | Wait strategy + connection probe |
| `relation "orders" does not exist` | Migrations not run/wrong schema | Flyway history, schema, DataSource URL | Wait for migration completion, align schema |
| HTTP 503 right after startup | Service still initializing dependencies | Readiness endpoint + app startup logs | Wait for app readiness per contract |
| Kafka `UNKNOWN_TOPIC_OR_PARTITION` | Topic does not exist/metadata not converged | AdminClient describe topic, bootstrap servers | Provision topic and wait for metadata |
| Kafka event sent, listener does not receive | Listener unassigned, group conflict, deserializer | Listener registry, assignment, offsets, group ID | Wait for assignment and isolate group/topic |
| Test `SELECT` misses fixture | Uncommitted transaction or wrong DB/schema | Connection IDs, tx status, commit logs | Commit fixture before cross-thread read |
| Test rolls back yet DB still has record | HTTP/listener thread ran in another transaction | Server transaction boundary, test annotations | Explicit cleanup by owner |
| Target DB assert missing after Kafka ACK | Consumer has not committed target (eventual) | Inbox marker, consumer lag, projection version | Poll state/version until deadline |
| `Awaitility timeout` even though row exists | Polling wrong DataSource, wrong ID, or stale snapshot | Query params, replica, isolation level | Fix observed condition/transaction scope |
| Row sometimes deleted | Another test truncated/cleaned whole table | Cleanup logs, fixture owner IDs, parallelism | Per-test isolation, scoped cleanup |
| Fails only when running in parallel | Shared state/DB locks/consumer groups | JUnit worker ID, locks, group assignment | Isolate or serialize proper scope |
| Timeout yet HTTP provider already processed | Unknown external outcome | Provider request ID/idempotency key, query status | Reconcile before retry |

The matrix helps choose an investigation path; it does not replace checking the specific error. A `404` can be caused by a wrong URL, auth policy, uncommitted fixture, or unconverged projection; the stack trace and timeline decide.

## 5. Readiness Is a Multi-Layer Contract, Not a Boolean Flag

A dependency progresses through multiple milestones:

~~~mermaid
flowchart TD
    BOOT["Process/container started"] --> PORT["Network port listening"]
    PORT --> AUTH["Protocol/authentication works"]
    AUTH --> SCHEMA["Schema/migrations complete"]
    SCHEMA --> APP["Application beans initialized"]
    APP --> TOPIC["Topics/stubs/resources configured"]
    TOPIC --> ASSIGN["Consumer assigned / worker ready"]
    ASSIGN --> BEHAV["Business operation can succeed"]
~~~

Depending on the test type, not every layer needs to be waited on. A repository integration test usually needs PostgreSQL accepting connections and schema migrations complete. A Kafka consumer integration test also needs the topic and listener assignment. A full HTTP integration test needs the application accepting requests and every dependency that the request relies on genuinely ready.

### 5.1. Liveness and Readiness Are Different

- **Liveness:** the process is alive and does not need a restart, not necessarily able to handle requests.
- **Readiness:** the service can accept traffic or a specific class of operations.
- **Warm-up complete:** caches, consumer assignments, connections, or reference data are initialized per contract.
- **Business readiness:** a concrete end-to-end operation can actually complete.

An open TCP port does not prove DB migrations finished. A `/actuator/health` returning 200 does not necessarily prove the Kafka consumer has been assigned the required partitions. Do not substitute a generic health check for a business signal when the test requires a stronger precondition.

### 5.2. Do Not Write a Check Just to "Sleep Long Enough"

Anti-pattern:

~~~java
@BeforeAll
static void waitForDependencies() throws Exception {
    Thread.sleep(4000); // Proves no readiness condition.
}
~~~

Better is waiting on a verifiable condition:

~~~java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(250))
    .untilAsserted(() ->
        assertThat(jdbc.queryForObject(
            "SELECT 1", Integer.class
        )).isEqualTo(1)
    );
~~~

This is only a **DB connectivity probe**; it does not prove migrations finished. If the test needs table `orders`, ensure Spring's migration mechanism has finished running and optionally verify the schema/table version. Never use a generic SQL probe to conclude every dependency is business-ready.

## 6. Testcontainers: Container Started Does Not Mean Migrations or Listeners Are Ready

### 6.1. A PostgreSQL Testcontainer Properly Wired to Spring

Illustrative example for Spring Boot 3/JUnit 5 and Testcontainers 1.x:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class OrdersRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>(
            DockerImageName.parse("postgres:16-alpine")
        );

    @DynamicPropertySource
    static void configure(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Test
    void repositoryLoadsUsingRealPostgres() {
        // Inject repository/JdbcTemplate and assert business logic.
    }
}
~~~

This pattern shows **dependency wiring**, not a full integration assertion. A real application needs repositories/schema migrations, Spring context beans, and the proper JDBC driver. Across Testcontainers major versions, `KafkaContainer` classes or packages may change; use the version pinned by the project.

### 6.2. Distinguishing Startup Milestones

| Milestone | Usually Guaranteed By | Not Yet Guaranteed |
| --- | --- | --- |
| Container start command returns success | Docker/Testcontainers lifecycle | SQL schema exists |
| PostgreSQL accepts JDBC connections | Postgres wait strategy/connection probe | Flyway/Liquibase migrations finished |
| Spring context refresh completes | TestContext loader | Listener received partitions |
| Spring Kafka listener running | Kafka listener container lifecycle | Consumer assignment/partition processing ready |
| First test HTTP request succeeds | App path exercised by test | Async projections have converged |

A Testcontainers wait strategy checks **container readiness** per its configured condition (log/port/health), not every Spring component starting up. For `PostgreSQLContainer`, waiting for JDBC readiness is a solid baseline, yet Spring-side migrations afterwards remain a distinct step.

### 6.3. Spring Context Cache and Static Container Lifecycles

A subtle failure mode:

1. Class A uses a static `@Container` and `@DynamicPropertySource` to configure a DataSource in the Spring context.
2. JUnit/Testcontainers finishes Class A and stops the container.
3. Class B reuses the cached Spring context whose DataSource still points to the stopped container.
4. Class B's requests hit `connection refused`, often only in the full suite or under a certain ordering.

This is a **lifecycle ownership bug**, not merely "slow DB startup." Remedies: keep the container alive as long as the context can be reused; isolate contexts to match container lifecycles, or use `@DirtiesContext` intentionally to prevent reusing a context whose dependency stopped. Overusing `@DirtiesContext` slows down the suite and can collide when test classes sharing a context run in parallel.

### 6.4. Ports and Docker Resources

Use the address and port provided by Testcontainers; never hardcode `localhost:5432`. In parallel CI, multiple containers get distinct mapped ports. Wait on Docker images, network creation, and resource quotas using health/log evidence rather than fixed sleeps. When container startup fails, capture logs and container exit state to separate test logic from infrastructure failures.

## 7. Spring Context and HTTP Readiness: Knowing Exactly What Is Ready

`@SpringBootTest(webEnvironment = RANDOM_PORT)` starts a real embedded web server, whereas `MockMvc` generally invokes the web pipeline in the same JVM without traversing a real network port. Both are useful, yet when diagnosing **readiness/cross-thread transactions**, you must know which path the test uses.

### 7.1. Testing Web with a Random Port

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.ResponseEntity;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrdersHttpReadinessIT {

    @Autowired TestRestTemplate rest;

    @Test
    void healthEndpointAcceptsHttpRequests() {
        ResponseEntity<String> result =
            rest.getForEntity("/actuator/health", String.class);

        assertThat(result.getStatusCode().is2xxSuccessful()).isTrue();
    }
}
~~~

This example assumes Spring Boot Actuator and `/actuator/health` are enabled in the test profile without authentication. If the real API enforces security, configure the client and credentials properly instead of disabling auth globally. A 200 health response checks only the readiness level defined by that endpoint; it does not prove the Kafka listener is assigned or the projection received events.

### 7.2. Startup Events and Readiness State

Spring Boot tracks availability/lifecycle states, yet tests still need to know:

- Did schema migrations finish before the context became ready?
- Is the Kafka listener container running, and does it have assignments?
- Are scheduled workers enabled in the test profile?
- Was the HTTP stub/provider base URL injected before the client bean was constructed?
- Does a lazy bean/connection initialize on the first request and cause cold-start latency?

When investigating, record context startup completion, first request timestamp, listener start/assignment, and when the dependency failed. If a test fails only on the first request, that may be lazy initialization or topic metadata readiness rather than normal business latency.

### 7.3. Avoid Health Probes That Alter the Scenario

Running a health check before every test can warm up caches, connection pools, or lazy beans, hiding a race rather than solving it. Readiness barriers should be designed explicitly into the fixture/harness; if a health probe is part of the contract, its warm-up effect may be acceptable, provided it is documented and recorded.

## 8. Kafka Readiness Includes Broker, Topic, and Consumer Assignment

A Kafka broker accepting connections **does not mean** the test listener is ready. After topic creation, the consumer group must join, receive partition assignments, and start polling. Sending an event the instant the Spring context boots can create a race if the test assumes immediate processing, even though durable broker storage means an early send does not lose the record when offsets, retention, and configuration are sound.

### 8.1. Milestones to Distinguish

~~~text
K0: Kafka container started
K1: Broker metadata reachable
K2: Topic "orders.events" exists with expected partitions
K3: Spring Kafka listener container running
K4: Consumer group joined; target partition assigned
K5: Event produced and broker acknowledged
K6: Consumer polled event
K7: Consumer transaction committed projection
K8: Offset committed, depending on listener ack policy
~~~

A test verifying a **Kafka producer** may need only K0–K2 and broker ACK at K5. A test verifying **consumer processing** must observe through K7 (and K8 if offset/commit itself is under test). Never infer K7 from K5.

### 8.2. Testcontainers and Listener Readiness Skeleton

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.kafka.config.KafkaListenerEndpointRegistry;
import org.springframework.kafka.test.utils.ContainerTestUtils;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.KafkaContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class OrderConsumerReadinessIT {

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse("confluentinc/cp-kafka:7.6.1")
        );

    @DynamicPropertySource
    static void configure(DynamicPropertyRegistry registry) {
        registry.add("spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers);
    }

    @Autowired KafkaListenerEndpointRegistry listeners;

    @BeforeEach
    void waitForRealPartitionAssignment() {
        var container = listeners.getListenerContainer(
            "order-projection-listener"
        );

        if (container == null) {
            throw new IllegalStateException(
                "Listener with required ID not registered"
            );
        }

        // 1 if the listener group should receive one partition.
        ContainerTestUtils.waitForAssignment(container, 1);
    }

    @Test
    void consumesWhenListenerIsReady() {
        // Produce event and await target projection assertion.
    }
}
~~~

This is an illustrative skeleton for **Testcontainers 1.x and compatible Spring Kafka test utilities**; container classes and imports may change on major version upgrades. The application must actually declare `@KafkaListener(id="order-projection-listener", topics="orders.events", ...)`, provision a single-partition topic before the test, and configure serializers and `KafkaTemplate`. `ContainerTestUtils.waitForAssignment` must wait for the exact total partition count matching the real topology.

**Note:** waiting for assignment does not replace asserting processing completion. The listener may be assigned yet process the event later. Use projection state or a processed marker to verify the business result.

### 8.3. Topic Provisioning Before Waiting for Assignment

You can configure the topic in the Spring test context:

~~~java
@Bean
NewTopic ordersEventsTopic() {
    return TopicBuilder.name("orders.events")
        .partitions(1)
        .replicas(1)
        .build();
}
~~~

In a real project, ensure `KafkaAdmin` is configured properly and topic creation has completed (or query/describe the topic via AdminClient) before waiting for assignment. Creating a topic inside `@Test` after the listener has started can add metadata/assignment delay; that is not necessarily a bug, but it introduces a race if the test lacks a readiness signal.

### 8.4. Consumer Group Collisions and Parallel Tests

Two integration test classes may use the same topic `orders.events` and group `order-read-model` on a shared Kafka broker. When both listener containers join the same group, each partition is assigned to only one member at a time; test A publishes while listener B processes the record, causing test A to time out.

Mitigations:

- Use dedicated topics/groups per test suite or test run.
- When testing an application listener with a fixed group ID, configure namespaces/properties before the context is created.
- Never reset offsets for a group shared with other tests.
- Consider a dedicated Kafka container for test groups requiring strong isolation.
- Do not "fix" this with sleeps or by blindly increasing partitions when ordering contracts might change.

### 8.5. Broker ACK Differs from Business Effect

~~~java
SendResult<String, String> sent =
    kafkaTemplate.send("orders.events", orderId, payload)
        .get(10, TimeUnit.SECONDS);

// Proves only that producer send completed per ack config.
assertThat(sent.getRecordMetadata().topic())
    .isEqualTo("orders.events");
~~~

Afterwards, to verify that the consumer wrote the read model, observe the **target DB** or a completion signal. If the producer ACKed yet the target query is missing, inspect group assignment, deserializers, retry/DLT, consumer transactions, and projection lag along the timeline before blaming the broker.

## 9. HTTP Dependency Readiness: Stubs Also Have a Lifecycle

When a real service calls an external HTTP provider, integration tests often use the application's **real HTTP client** against a local HTTP stub such as WireMock. Even a stub can have unreadiness points:

- Server not started yet or port not bound.
- Spring client bean captured an old/fixed URL before the test updated dynamic properties.
- Stub mappings registered **after** the app already sent a startup request.
- Another parallel test resets mappings/counters.
- An async request has not finished yet when the test verifies request counts.

### 9.1. Proper Initialization Order

~~~text
Create HTTP stub instance
→ Start stub server and determine actual port
→ Publish base URL to Spring context
→ Register deterministic mappings
→ Trigger application operation
→ Await expected HTTP effect or business state
→ Verify request count/arguments
→ Stop/reset only after owned work finishes
~~~

In JUnit/Spring, `@DynamicPropertySource` is evaluated when the Spring context is created; ensure the HTTP stub base URL is already available when the client bean binds. Calling `System.setProperty` after context construction may not update the client bean's URL.

### 9.2. Stub Matching That Distinguishes Individual Tests

If multiple tests share an HTTP stub, verifying only "there was one POST /payments" is imprecise. Use unique request IDs, idempotency keys, or tenant IDs:

~~~json
{
  "orderId": "it-order-8b71",
  "paymentId": "it-payment-5d20",
  "idempotencyKey": "it-payment-5d20"
}
~~~

Ensure each test verifies only requests it owns and cleans up scoped mappings/request journals. For asynchronous HTTP calls, wait on a completion signal or verify with bounded polling per the stub's API. Never perform a global reset while other tests are running.

### 9.3. Timeout Is an Unknown Outcome Against Real Providers

An HTTP timeout does not prove the provider never processed the request. For payments or shipments, use stable idempotency keys or reconciliation; retrying with a new key can create duplicate side effects. If a test fails "sometimes the provider already charged," that may be an idempotency bug rather than mere HTTP readiness.

## 10. Transactions in Spring Tests: Threads and Connections Determine Visibility

### 10.1. What Does `@Transactional` on a JUnit Test Mean?

Spring TestContext can open a **test-managed transaction** for a `@Transactional` test method. That transaction is typically bound to the test thread via transaction synchronization/thread locals and rolled back after the test by default unless configured to commit.

What it does **not** guarantee:

- Does not cover transactions in HTTP server threads when using `RANDOM_PORT`.
- Does not cover `@KafkaListener` execution on container threads.
- Does not roll back writes performed by scheduled workers or async executors on other threads.
- Does not automatically coordinate two independent DataSources/transaction managers.

Consequently, a test can insert a fixture inside an uncommitted test-managed transaction and then call an HTTP server or send a Kafka event for another service to read: the other side usually cannot see the data under default isolation.

### 10.2. Anti-Pattern: Uncommitted Fixture

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@Transactional
class OrderHttpIT {

    @Autowired JdbcTemplate jdbc;
    @Autowired TestRestTemplate rest;

    @Test
    void shouldFindOrder() {
        jdbc.update(
            "INSERT INTO orders(order_id, state) VALUES (?, ?)",
            "IT-ORDER-1", "CREATED"
        );

        // HTTP server handles request on another thread/transaction.
        var response = rest.getForEntity(
            "/orders/IT-ORDER-1", String.class
        );

        // May return 404 because INSERT is uncommitted.
        assertThat(response.getStatusCode().is2xxSuccessful())
            .isTrue();
    }
}
~~~

If the test runs with `MockMvc` and servlet processing happens on the same thread, transaction behavior can differ; that is why the exact same test code or fixture can pass on `MockMvc` and expose flaky/visibility failures when switched to real HTTP. Never assume MockMvc is a real server or shares the transaction semantics of network requests.

### 10.3. Why `entityManager.flush()` Is Not Enough

`flush()` sends pending SQL statements to the DB **within the current transaction**, without committing. Other connections/transactions still cannot see uncommitted rows under `READ COMMITTED`. If assertions observe through a consumer thread, `flush` does not solve visibility. Commit the fixture before signaling the consumer.

### 10.4. Test Rollback Does Not Clean Server-Thread Writes

If an HTTP POST creates an order in a server transaction and commits, JUnit's test-managed transaction rollback after the test **does not undo** that server commit. Leftover data can remain and break subsequent tests. Use owner-scoped cleanup, disposable DBs, or a setup whose transaction boundary genuinely encompasses the work (never rely solely on test annotations).

## 11. Preparing Committed Fixtures Before Calling HTTP/Kafka

### 11.1. Using `TransactionTemplate` for Explicit Commits

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderFixtureVisibilityIT {

    @Autowired JdbcTemplate jdbc;
    @Autowired TransactionTemplate transactions;
    @Autowired TestRestTemplate http;

    private String orderId;

    @BeforeEach
    void createCommittedFixture() {
        orderId = "it-order-" + UUID.randomUUID();

        transactions.executeWithoutResult(status -> {
            jdbc.update(
                """
                INSERT INTO orders(order_id, state)
                VALUES (?, 'CREATED')
                """,
                orderId
            );
        });
        // TransactionTemplate completes and commits upon return.
    }

    @Test
    void serverCanReadFixtureFromAnotherThread() {
        ResponseEntity<OrderView> response =
            http.getForEntity(
                "/orders/" + orderId, OrderView.class
            );

        assertThat(response.getStatusCode().is2xxSuccessful())
            .isTrue();
        assertThat(response.getBody()).isNotNull();
        assertThat(response.getBody().state())
            .isEqualTo("CREATED");
    }

    @AfterEach
    void cleanupOwnedFixture() {
        if (orderId != null) {
            jdbc.update(
                "DELETE FROM orders WHERE order_id = ?",
                orderId
            );
        }
    }
}
~~~

`OrderView` is a project record/DTO; the table and endpoint must exist in the test application. This example assumes the test method is **not** wrapped in an outer `@Transactional`. If `TransactionTemplate` uses `PROPAGATION_REQUIRED` inside an outer test-managed transaction, it joins the outer transaction instead of committing independently. When strict separation is required, use `PROPAGATION_REQUIRES_NEW` with the right transaction manager for that DataSource and understand its lock/snapshot side effects. The simplest approach is omitting `@Transactional` on full-stack HTTP/Kafka integration tests.

### 11.2. Cleanup Must Wait for Async Quiescence

If an `OrderCreated` event is still pending and a consumer may write rows after the test, `@AfterEach` deleting the order right after the HTTP assertion can trigger foreign-key errors or leave orphan projections. Wait for completion markers before cleanup or use per-test disposable databases/namespaces. Delete only rows belonging to the test's `orderId`; never `TRUNCATE` whole tables in a parallel suite.

### 11.3. Verifying Visibility from Another Connection

To prove a fixture committed, use a real service/API reading on another thread, or use two independent DB connections/transactions and verify:

~~~text
Transaction A: INSERT fixture, no commit
Transaction B: SELECT fixture → absent under READ COMMITTED
Transaction A: COMMIT
Transaction B: new SELECT (READ COMMITTED statement) → present
~~~

Exact results depend on isolation level, snapshots, and DB engine. A transaction B using `REPEATABLE READ` continues seeing its old snapshot even after A commits. If polling runs inside a transaction B with a pinned snapshot, waiting longer will never make new data appear.

## 12. Isolation and Polling: Queries Keep Seeing a Stale Snapshot

When facing an `Awaitility timeout`, people often increase the deadline. Yet if the test reads inside a transaction holding an old snapshot, it will not see new updates even after the consumer commits.

### 12.1. Pinned Snapshot Scenario

~~~text
T0: Test starts REPEATABLE READ transaction, reads projection version=2.
T1: Consumer commits projection version=3 in another transaction.
T2: Test polls SELECT version repeatedly inside its original transaction.
T3: Test still sees version=2 until transaction ends.
T4: Awaitility timeout (false negative).
~~~

PostgreSQL `READ COMMITTED` takes a fresh snapshot per statement; `REPEATABLE READ` holds one snapshot for the transaction. A JPA first-level persistence context can also return a managed/cached entity without re-querying; clear/refresh when observing fresh DB state. Never assume every `repository.findById` call performs a DB network round trip.

### 12.2. Polling Across Fresh Transactions

For eventual assertions, create a fresh transaction per attempt or run JDBC reads outside any long-lived transaction:

~~~java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        Long version = jdbc.queryForObject(
            """
            SELECT version
            FROM order_projection
            WHERE order_id = ?
            """,
            Long.class, orderId
        );

        assertThat(version).isEqualTo(expectedVersion);
    });
~~~

This example assumes there is no outer test-managed transaction and JDBC queries run with appropriate transaction/autocommit semantics. If the test method has an outer `@Transactional`, JDBC on the same thread may still reuse the outer transaction's connection. Remove the outer transaction or execute polling through a dedicated transaction manager/independent connection.

### 12.3. Transaction Visibility Differs from Transaction Correctness

An unseen row because a transaction has not committed yet is normal; an event still missing after the consumer finished processing can be a transaction/exception rollback bug. Diagnosis must compare transaction commit timestamps, exception logs, SQL state, and processed markers—not merely say "the database is eventual."

## 13. Transaction Rollback, `@Sql`, Propagation, and Fixture Teardown

### 13.1. `@Sql` Does Not Automatically Solve All Visibility Issues

Spring Test supports `@Sql` for fixture setup/cleanup. However, semantics depend on `@SqlConfig(transactionMode=...)`, the transaction manager, script execution timing, and test-managed transactions. If the test uses a different JDBC/DataSource than the application endpoint, a script can succeed while writing into a different schema/DB.

Important annotation example:

~~~java
@Sql(
    scripts = "/sql/order-fixtures.sql",
    config = @SqlConfig(
        transactionMode = SqlConfig.TransactionMode.ISOLATED
    )
)
@Test
void readsCommittedFixturesViaHttp() {
    // With an appropriate transaction manager/data source,
    // @Sql runs in an isolated transaction and commits.
}
~~~

This pattern requires both `@Sql` and `@SqlConfig` imports from Spring Test, a resolved transaction manager, and an environment-compatible script. `ISOLATED` is useful when fixtures must commit before cross-thread requests, but do not apply it blindly because it also changes cleanup/rollback behavior. Document why an isolation mode is chosen.

### 13.2. `REQUIRES_NEW` Does Not Make Every Transaction "Safe"

`PROPAGATION_REQUIRES_NEW` starts a new transaction when an existing transaction is active and the transaction manager supports it; however, if the outer transaction holds a row lock needed by the inner transaction, the inner one may block or deadlock. With multiple DataSources, track which transaction manager owns each operation. Do not sprinkle `REQUIRES_NEW` across the test suite just to make rows appear; start by removing `@Transactional` from full-stack tests and creating simple committed fixtures.

### 13.3. Test Rollback and Production Commit Have Different Goals

A repository test can rely on rollback to clean fixtures if all work stays inside the same test-managed transaction. However, an integration test verifying:

~~~text
HTTP request
  → server transaction commits Order
  → outbox publisher
  → Kafka consumer
  → target database commit
~~~

cannot rely on JUnit test-thread rollback to undo all side effects. Use ownership IDs and domain-level cleanup or isolated environments (database/container/topic) for safe teardown.

### 13.4. Test Pollution from Whole-Table Cleanup

Anti-pattern:

~~~java
@AfterEach
void clearEverything() {
    jdbc.execute("TRUNCATE TABLE orders CASCADE");
}
~~~

If two test classes run in parallel, test A can wipe out data test B is currently using. That is cross-test contamination, not eventual consistency. Replace it with cleanup by `orderId`, keep test-owned IDs, or use a disposable database. Never use `FLUSHALL` on a shared Redis or delete a shared Kafka topic as "quick cleanup."

## 14. When Events Are Emitted: Flush, Commit, After-Commit, and Outbox

A three-step sequence is often misunderstood:

1. The application performs entity/SQL changes.
2. The database transaction commits.
3. The application publishes an event to Kafka or an internal processor.

If publication happens before commit, the consumer may read a non-existent reference or observe writes from a transaction that ultimately rolls back. If publication happens after commit, there is a window where the source has committed while Kafka does not yet have the event; this is normal **eventual progression** when the contract and reliability mechanism are designed properly.

### 14.1. `@TransactionalEventListener(AFTER_COMMIT)`

Example Spring event callback:

~~~java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT
)
public void onOrderCreated(OrderCreated event) {
    publisher.publish(event);
}
~~~

The callback runs only after the transaction commits (when the event is published inside an active transaction), avoiding event emission on rolled-back transactions. However, **it does not make database commit and Kafka publish atomic**. The process can crash right after DB commit and before publish. Reliable publication usually requires a transactional outbox or an equivalent durability mechanism.

### 14.2. Transactional Outbox Changes Test Assertions

If the application writes an outbox row in the same transaction as the Order:

~~~mermaid
flowchart LR
    API["Order API"] --> TX["PostgreSQL transaction"]
    TX --> O[("orders")]
    TX --> OB[("outbox_events")]
    OB --> P["Publisher/CDC"]
    P --> K[("Kafka")]
    K --> C["Consumer"]
    C --> READ[("projection")]
~~~

Tests can assert at distinct checkpoints:

1. After HTTP success: Order state and outbox row **committed**.
2. Publisher picks up pending row and sends event: Kafka broker ACKed.
3. Consumer applies event: target projection **committed**.
4. Kafka offset commit: verify if that boundary is required by the case.

A test does not need to—and should not—assume all four checkpoints complete before the HTTP response returns if the API contract promises only step 1. If the outbox row is absent after source commit, that points to a transaction atomicity bug rather than needing a longer await.

### 14.3. Testing Fault Injection After DB Commit

To verify durability when the publisher crashes, place a test hook in the **exact crash window** (after broker ACK, before mark-published) or after source commit before publishing. Restart the publisher and assert no lost events and proper deduplication of duplicates. Never use a random `sleep` followed by killing the process and assume you hit the intended execution schedule.

## 15. Eventual Consistency: Wait Only for Contract-Allowed States

An eventually consistent system may return new source data immediately after a command while read models, caches, or replicas hold an older version for a period. Tests must ask two questions:

- **What target state must eventually become true?** For example, projection has `orderId=O-42`, `version=5`, `state=PAID`.
- **Within what deadline?** For example, 15 seconds for a CI broker/database test. The deadline is a chosen test policy, not a mathematical guarantee of eventual consistency.

### 15.1. Not Yet Correct State Is Not Immediately a Failure

~~~text
T0  DB source commits OrderPaid(version=5)
T1  Publisher reads outbox
T2  Broker ACK
T3  Consumer polls event
T4  Consumer writes projection
T5  Projection transaction commits
T6  Query projection returns PAID/version=5
~~~

If the test queries at T2, a stale projection is possible. Wait until T6 using a meaningful condition. Yet if T6 never arrives, the deadline must fail and emit diagnostics (source version, outbox pending, event ID, consumer lag, SQL state) rather than "waiting until green at all costs."

### 15.2. Presence Is Not Enough; Compare Version and Business State

Anti-pattern:

~~~java
await().atMost(Duration.ofSeconds(20))
    .until(() -> projectionExists(orderId));
~~~

The row might exist from an earlier event or another test. Better:

~~~java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        var rows = jdbc.queryForList(
            """
            SELECT state, version FROM order_projection
            WHERE order_id = ?
            """,
            orderId
        );

        assertThat(rows).hasSize(1);
        assertThat(rows.get(0).get("state"))
            .isEqualTo("PAID");

        Number version = (Number) rows.get(0).get("version");
        assertThat(version.longValue()).isEqualTo(5L);
    });
~~~

`queryForList` returns an empty list when the row does not yet exist, so `assertThat(rows).hasSize(1)` raises an assertion error that Awaitility retries. If you use `queryForObject` when the row is absent, `EmptyResultDataAccessException` must be configured intentionally to be ignored/retried, or replaced with a list query as shown. Never ignore all exceptions, as that can mask SQL syntax errors or schema mismatches until the deadline expires.

### 15.3. "Convergence" Needs Monotonic Update Bounds and Event Source Verification

A test that stops as soon as `PAID` appears can miss an older late event overwriting the state backward. If the contract requires monotonic versions, write a dedicated test sending out-of-order events and asserting the projection never regresses. If events are deltas that must be applied sequentially, never use unconditional last-write-wins snapshots.

### 15.4. Do Not Equate Retries with Convergence

Retries improve resilience against transient failures, but do not guarantee consumer progress when a poison message, un-redriven DLT, or wrong offset commit occurs. When await times out, check whether the event is on the broker, whether the consumer processed/rolled back/DLTed it, and whether the target DB has the marker. Each point tells you whether the test has a timing flaw or the system actually lost liveness.

## 16. Awaitility: Deadlines, Polling, Diagnostics, and Anti-Patterns

Awaitility is a convenient choice for asynchronous assertions in JUnit. Use **bounded polling** so tests wait on the right condition instead of relying on fixed sleeps.

### 16.1. A Predicate Must Observe the System, Not Just a Mock

~~~java
await()
    .alias("order projection reaches PAID at version 5")
    .pollInterval(Duration.ofMillis(250))
    .atMost(Duration.ofSeconds(15))
    .untilAsserted(() -> {
        var snapshot = projectionReader.get(orderId);

        assertThat(snapshot).isPresent();
        assertThat(snapshot.get().state()).isEqualTo("PAID");
        assertThat(snapshot.get().version()).isEqualTo(5L);
    });
~~~

Assume `projectionReader.get` returns an Optional and actually queries the target DB through a fresh transaction/appropriate connection. Polling a mock invocation when the goal is a DB projection does not prove the side effect committed.

### 16.2. Deadlines Aligned with Business and CI Budgets

Too tight a deadline creates flakiness under container startup/load; too large a deadline slows CI and masks stalls. Base the choice on:

- Typical and tail processing latency when dependencies are healthy.
- Startup/assignment overhead awaited separately (do not accidentally bundle it into processing).
- CI agent resource quotas and concurrency.
- Expected retry/backoff policy.
- Business correctness contract/SLO where applicable.

If the application SLA is "projection within 3 seconds max," do not set a 2-minute timeout and claim SLA compliance; you may allow technical headroom for the CI test harness while reporting latency metrics separately. **Do not extend deadlines indefinitely to turn a bug into a pass.**

### 16.3. Polling Queries Must Be Side-Effect Free

Do not re-invoke `POST /orders` inside a polling predicate; each iteration could create another order, event, or payment. Predicates should only read state; if triggering a retry or republish is required, make that an explicit controlled scenario.

### 16.4. Fail Clearly on Fatal Query Errors

`untilAsserted` is designed to retry unmet assertions; however, if the database returns permission denied, wrong schema, malformed SQL, or a permanent dependency failure, fail fast or at least preserve the last exception clearly. Never configure `ignoreExceptions()` for all exception types just to bypass transient "row not found" errors.

A helpful failure diagnostic template:

~~~text
Await orderId=it-219 version>=5 state=PAID (15s)
Last observed: version=4, state=PENDING
Outbox: eventId=evt-901 publishedAt=present
Kafka: topic=orders.events partition=2 offset=418
Consumer: group=order-read-model lag=6, lastError=DB_TIMEOUT
Target DB: processed marker for evt-901=absent
~~~

This information must come from reliable sources and never log tokens, PII, or sensitive payloads. Never populate guessed values into a failure report.

## 17. Negative Assertions in Async Systems Require a Completion Barrier

An important integration testing case is **proving something did not happen**, such as an invalid request emitting no Kafka event or a retry creating no duplicate payment.

Common mistake:

~~~java
sendInvalidRequest();
assertThat(paymentEventsCount()).isZero();
~~~

The consumer or publisher may simply not have run yet; the test passes green even though the payment event arrives moments later. Use a barrier to know the system processed far enough to produce the side effect if it were going to:

- Request transaction committed/rolled back.
- Outbox publisher scanned past the corresponding decision, or outbox absence verified at the source.
- Kafka consumer processed up to a **watermark** after the event under test.
- Relevant background job completed or was intentionally paused/quiesced.
- Producer/HTTP stub request stream observed up to a completion marker.

### 17.1. Watermark Example

~~~text
Topic partition P:
  offset 20  InvalidOrderRequested
  offset 21  TestBarrier(id=B-5)

Consumer processed barrier B-5, committed DB marker.
→ Every record before B-5 on the same partition has been sequentially
  traversed by the consumer per contract; safe to assert no invalid side effect.
~~~

A Kafka partition barrier is meaningful only if the listener processes that partition sequentially and does not hand off async work that stays pending when the barrier marker is written. It does **not** prove other partitions finished or that external side effects on a worker pool completed. Barrier design must match the real execution graph.

### 17.2. Source-Side Negative Assertions Can Be Stronger

If an invalid request must be rejected before the transaction writes to the outbox, asserting the source DB has no outbox row after the request returns and the transaction finishes is a more direct verification than waiting on the broker for "no event." If the system uses an async validator/scheduler, document a clear policy for decision timing and completion.

### 17.3. Waiting Through a Quiet Window Does Not Replace a Business Barrier

Awaitility's `during(Duration.ofSeconds(2))` or a sleep verifies that state did not change within a bounded window; that is useful for **bounded absence** requirements, but does not prove "never" if an event could arrive after 10 seconds. Prefer barriers and transaction invariants; use quiet windows only when the contract states a time bound and justifies it.

## 18. Event Ordering and Eventual Consistency: Stale Write or Test Timing?

When a consumer receives event v5 before v4, the projection can:

- For **full-state snapshots:** apply v5 and reject v4 if it arrives later.
- For **delta events:** require v4 to be applied before v5, or buffer/replay/reconcile.
- For **immutable facts** such as `PaymentCaptured`: deduplicate by event/business action ID rather than ignoring due to a "lower version."

A flaky integration test may occur only under high parallelism or when a Kafka retry topic delays an earlier event. If a projection reverts from v5 to v4, that is a **monotonicity/version guard bug**, not merely "eventual" behavior permitted to be wrong temporarily.

### 18.1. When Tests Need to Verify Ordering

Explicitly publish events with the same aggregate ID in reversed version order via a test producer, wait for listener processing, and inspect final state. Never assume Kafka guarantees total ordering across multiple partitions or topics. Kafka orders within a partition by append order; domain ordering must rely on partition keys, sequences/versions, and consumer semantics.

### 18.2. Illustrative Version Guard

~~~sql
INSERT INTO order_projection(order_id, version, state)
VALUES (:id, :version, :state)
ON CONFLICT (order_id)
DO UPDATE SET
    version = EXCLUDED.version,
    state = EXCLUDED.state
WHERE order_projection.version < EXCLUDED.version;
~~~

This statement fits **full-state snapshots**. If events carry only deltas, do not use this query to discard missing incremental updates. Tests must identify event semantics before choosing assertions.

## 19. Making a Kafka → PostgreSQL Integration Test Less Flaky with Testcontainers

Consider this scenario: a consumer receives `OrderStateChanged` from Kafka and updates `order_projection` in PostgreSQL. The test target is not just "producer can send to Kafka," but **the event is actually processed by the consumer and the PostgreSQL transaction commits the right state/version**.

### 19.1. Test Schema and Event Contract

Use the application's migrations to create tables before the JUnit test method runs. Minimal illustrative schema:

~~~sql
CREATE TABLE order_projection (
    order_id VARCHAR(120) PRIMARY KEY,
    state VARCHAR(40) NOT NULL,
    version BIGINT NOT NULL
);

CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Full-state event:

~~~java
public record OrderStateChanged(
    String eventId,
    String orderId,
    long version,
    String state
) {}
~~~

If `processed_events` enforces a unique event ID per consumer, redelivering the same event produces no duplicate side effects. For delta events, adjust the version strategy so unapplied updates are not skipped.

### 19.2. Handler Transaction: Inbox + Projection Committed Together

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderProjectionHandler {

    private final JdbcTemplate jdbc;

    public OrderProjectionHandler(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderStateChanged event) {
        int firstTime = jdbc.update(
            """
            INSERT INTO processed_events(consumer_name, event_id)
            VALUES ('order-projection', ?)
            ON CONFLICT (consumer_name, event_id) DO NOTHING
            """,
            event.eventId()
        );

        if (firstTime == 0) {
            return;
        }

        jdbc.update(
            """
            INSERT INTO order_projection(order_id, state, version)
            VALUES (?, ?, ?)
            ON CONFLICT (order_id) DO UPDATE SET
                state = EXCLUDED.state,
                version = EXCLUDED.version
            WHERE order_projection.version < EXCLUDED.version
            """,
            event.orderId(), event.state(), event.version()
        );
    }
}
~~~

If the projection update fails, the entire transaction rolls back, including the processed-event marker. The listener must not commit the Kafka offset as success in that case. If the DB commits while the offset fails to commit, the event may be redelivered; the inbox turns it into a no-op. This aligns with **at-least-once delivery and idempotent local effects**.

### 19.3. Synchronous Listener: Returning After Commit

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class OrderProjectionListener {

    private final ObjectMapper json;
    private final OrderProjectionHandler handler;

    public OrderProjectionListener(
            ObjectMapper json,
            OrderProjectionHandler handler) {
        this.json = json;
        this.handler = handler;
    }

    @KafkaListener(
        id = "order-projection-listener",
        topics = "orders.events",
        groupId = "order-projection-it"
    )
    public void onRecord(ConsumerRecord<String, String> record)
            throws JsonProcessingException {

        OrderStateChanged event = json.readValue(
            record.value(), OrderStateChanged.class
        );

        if (!record.key().equals(event.orderId())) {
            throw new IllegalArgumentException(
                "Event key must match orderId"
            );
        }

        handler.apply(event);
    }
}
~~~

This example assumes `StringDeserializer` for record values, `StringSerializer` for the producer, and a configured Spring ObjectMapper. The listener executes synchronously, so the method returns only after the transaction inside `handler.apply` finishes. In production code, group IDs should be configured via properties and appropriate namespaces; this hardcoded ID is intended solely for an isolated test broker.

### 19.4. JUnit/Testcontainers Test: Await Assignment, Send, Await Projection

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.config.KafkaListenerEndpointRegistry;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.test.utils.ContainerTestUtils;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.KafkaContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(properties = {
    "spring.kafka.consumer.enable-auto-commit=false",
    "spring.kafka.listener.ack-mode=record",
    "spring.kafka.consumer.auto-offset-reset=earliest"
})
class OrderProjectionReliabilityIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(DockerImageName.parse(
            "confluentinc/cp-kafka:7.6.1"
        ));

    @DynamicPropertySource
    static void dependencies(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
        registry.add("spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers);
    }

    @Autowired KafkaListenerEndpointRegistry listeners;
    @Autowired KafkaTemplate<String, String> producer;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper json;

    @BeforeEach
    void awaitListenerAssignment() {
        var listener = listeners.getListenerContainer(
            "order-projection-listener"
        );

        assertThat(listener)
            .as("Kafka listener must be registered")
            .isNotNull();

        ContainerTestUtils.waitForAssignment(listener, 1);
    }

    @Test
    void waitsForCommittedProjectionNotJustBrokerAck()
            throws Exception {

        String orderId = "it-order-" + UUID.randomUUID();
        String eventId = "it-event-" + UUID.randomUUID();

        String payload = json.writeValueAsString(
            new OrderStateChanged(eventId, orderId, 5, "PAID")
        );

        producer.send("orders.events", orderId, payload)
            .get(10, TimeUnit.SECONDS);

        // Broker ACK is not projection COMMIT.
        await()
            .alias("order projection committed at version 5")
            .pollInterval(Duration.ofMillis(200))
            .atMost(Duration.ofSeconds(20))
            .untilAsserted(() -> {
                List<Map<String, Object>> rows =
                    jdbc.queryForList(
                        """
                        SELECT state, version FROM order_projection
                        WHERE order_id = ?
                        """,
                        orderId
                    );

                assertThat(rows).hasSize(1);
                assertThat(rows.get(0).get("state"))
                    .isEqualTo("PAID");
                Number version = (Number)
                    rows.get(0).get("version");
                assertThat(version.longValue()).isEqualTo(5L);

                Long markerCount = jdbc.queryForObject(
                    """
                    SELECT COUNT(*) FROM processed_events
                    WHERE consumer_name = 'order-projection'
                      AND event_id = ?
                    """,
                    Long.class,
                    eventId
                );
                assertThat(markerCount).isEqualTo(1L);
            });
    }
}
~~~

### 19.5. Assumptions Required for This Example to Run

- This is an **integration-test skeleton** for Spring Boot, Spring Kafka, Awaitility, AssertJ, JUnit 5, PostgreSQL/Testcontainers 1.x; the project must declare compatible dependencies.
- The application creates tables via migrations and must configure matching producer/consumer serializers/deserializers.
- Topic `orders.events` with **one partition** must be created before waiting for listener assignment (via a `NewTopic` bean/`KafkaAdmin` or test provisioning). Do not rely on ambiguous auto-creation.
- Group `order-projection-it` runs on this class's dedicated broker, avoiding contention with other tests.
- The Spring context lifecycle is marked dirty after the class to reduce the risk of reusing a context pointing to stopped containers. Real lifecycle strategy must evaluate the full suite.
- Do not put `@Transactional` on the test method because the test observes commits from the consumer thread. The database container is disposable for the class; fixture IDs are unique, avoiding global cleanup that breaks other tests.
- This test does not assert the HTTP boundary. If the scenario requires API → DB → outbox → Kafka → read model, write another test invoking the real API/command and asserting both source/outbox and projection.
- This test code illustrates structure only and was not built/executed in this article; adapt it to your schema and pinned versions.

### 19.6. Why Is This Test Less Flaky?

- Waits for **listener assignment** instead of guessing with sleep.
- Uses dedicated event/order IDs, limiting cross-test contamination.
- Producer future ACK proves the broker received the record.
- Waits for actual target DB state/version/processed marker with a clear deadline.
- Does not confuse JUnit transaction rollback with consumer transactions.
- On timeout, allows inspecting event ID, broker lag, consumer errors, and target DB for classification.

**Important:** polling makes the test reflect the eventual contract, but it does not fix a consumer that drops events or fails transactions. If an event is never processed, the test must still fail.

## 20. Reproducing Flakiness via Fault Injection with Deterministic Checkpoints

Running a test a hundred times may collect evidence, yet fail to trigger the exact race under investigation. To prove a bug involving readiness, transactions, or eventual processing, orchestrate it using hooks, latches, or barriers.

### 20.1. Readiness Injection

- Intentionally delay dependency startup via a fault proxy or a dedicated readiness gate.
- Let the application create its context while holding Kafka topic/consumer assignment unready.
- Verify the test harness **waits on the right condition** instead of sleeping a fixed duration.
- Enable the dependency/allow assignment and verify the test proceeds.

Never inject Docker/network faults against shared CI infrastructure; isolate the environment and tear it down cleanly.

### 20.2. Transaction Injection

~~~java
CountDownLatch beforeCommit = new CountDownLatch(1);
CountDownLatch allowCommit = new CountDownLatch(1);

// Transaction A inserts fixture and signals beforeCommit.
// Test on connection B must not see the fixture before commit.
// Release allowCommit; A COMMITs.
// Connection B reads again in a fresh transaction and sees the fixture.
~~~

This is orchestration pseudocode, not a complete test. Place latches at the proper production/test seam, enforce timeouts, and release in `finally`. Under PostgreSQL `READ COMMITTED`, B gets a per-statement snapshot; under `REPEATABLE READ`, open a fresh transaction to observe subsequent commits.

### 20.3. Eventual Processing Injection

- Consumer receives the record and pauses at a hook before the target DB transaction commits.
- Test verifies the broker ACK happened while the projection is still stale.
- Release the hook; consumer commits.
- Await the new projection version; test passes.
- Repeat with a consumer exception/rollback to prove the deadline fails with diagnostics.

This test proves the **difference between broker ACK and consumer commit** under a deterministic execution schedule.

### 20.4. Bounded Timeouts and Cleanup

Every latch/fault injection must have:

- A timeout so CI never hangs.
- `try/finally` release or stop.
- Clear resource ownership: topic, container, DB row, listener instance.
- Separation of test hooks from production behavior, or enabled strictly in the test profile.
- Logging when the hook is reached so you know the exact crash window was actually exercised.

Killing a process at random may terminate it before reaching the target window. Never cite such a test as proof of a specific crash window without hook/ack confirmation.

## 21. Collecting Evidence to Distinguish Readiness, Transactions, and Eventual Lag

In a failed integration test, `Expected 1 row but found 0` is insufficient for classification. Place observations on a **timeline sharing the same correlation ID**:

| Milestone | Evidence to Keep | If Missing |
| --- | --- | --- |
| Test started | Test ID, run ID, JVM fork, thread, fixture ID | Cannot determine failure scope |
| Container ready | Start/ready timestamps, container logs, mapped address | Cannot distinguish startup race |
| Spring context ready | Profile, datasource URL/DB name, migrations status | May be testing wrong environment |
| Kafka topic/listener ready | Topic partitions, listener ID, assignments, group | May send before consumer joins or to wrong group |
| Fixture commit | Transaction ID/commit event, source row ID/version | Do not know if data is visible |
| HTTP response | Status, request/correlation ID, server processing timestamp | Cannot link request to DB write |
| Broker ACK | Topic, partition, offset, event ID | Do not know if event reached broker |
| Consumer handling | Poll/handler start, retry attempts, exception, DLT | Cannot distinguish lag from permanent failure |
| Target DB commit | Projection ID/version/state, inbox marker | Do not know if eventual convergence occurred |
| Assert timeout | Last observed value, deadline, polling count, SQL source | Do not know if test waited on wrong condition |

If the source DB has order version 5 and the outbox row committed yet Kafka has no event, the issue lies in the publisher/CDC/broker. If Kafka has the record yet no consumer assignment exists or DLT is rising, inspect the listener. If the consumer committed projection version 5 while the test still reads version 4, check **which database/replica the test query hits or whether a snapshot/JPA cache is holding stale data**.

### 21.1. Structured Logs Should Share a Trace Key

Synthetic field example:

~~~json
{
  "testRunId": "ci-8021",
  "testCase": "OrderProjectionReliabilityIT",
  "orderId": "it-order-9a1f",
  "eventId": "it-event-07e9",
  "aggregateVersion": 5,
  "topic": "orders.events",
  "partition": 0,
  "offset": 481,
  "consumerGroup": "order-projection-it",
  "phase": "projection-commit",
  "elapsedMillis": 742
}
~~~

Never log full HTTP bodies containing PII, bearer tokens, credentials, or raw payment data. Avoid putting per-`orderId`/`eventId` values into metric labels because of high cardinality; keep them in logs/traces with retention limits, and use bounded metric labels such as suite, event type, service, and outcome.

### 21.2. Clocks and Chronological Ordering

Timestamps across containers/hosts can differ due to clock skew. Use:

- A **monotonic clock** within the same process to measure durations (such as `System.nanoTime()`).
- Correlation IDs and domain versions/offsets to infer causal processing relationships.
- Wall-clock timestamps to assist cross-system investigation, not as substitutes for aggregate versions/sequences.

Never conclude "the consumer committed before the producer sent" just because two unsynchronized host timestamps appear inverted.

### 21.3. Metrics Needed for CI

- Container startup/readiness duration.
- Spring context cache hit/miss and startup duration.
- JDBC connection acquisition pending/timeout.
- PostgreSQL lock waits, deadlocks, transaction durations.
- Kafka consumer group lag, rebalance counts, and partition assignments.
- Outbox oldest pending age.
- End-to-end projection latency from source commit to target commit.
- Awaitility deadline misses classified by failure reason.
- First-attempt flake rate and pass-after-retry.
- Background worker/scheduler errors that do not directly fail the JUnit test thread.

Keep instrumentation balanced; excessive logging on every polling attempt can perturb timing and create an I/O bottleneck.

## 22. Decision Tree for Diagnosing a Flaky Integration Test

~~~mermaid
flowchart TD
    F["Test passes/fails intermittently"] --> C{"Error before request/event accepted?"}
    C -->|"Yes"| R["Check container, schema, Spring app, topic, listener readiness"]
    C -->|"No"| V{"Source data committed and visible from new transaction?"}
    V -->|"No"| T["Check test @Transactional, flush != commit, DataSource, isolation"]
    V -->|"Yes"| A{"Workflow has asynchronous hop?"}
    A -->|"Yes"| E["Check broker ACK, consumer, outbox, processed marker, target version"]
    A -->|"No"| I["Check functional assertion and shared fixture"]
    E --> H{"Reached target commit?"}
    H -->|"No"| L["Diagnose lag/retry/DLT/permanent failure"]
    H -->|"Yes"| Q["Check test query, snapshot/JPA cache, and wait condition"]
    R --> RE["Add readiness barrier and rerun"]
    T --> RE2["Commit fixture in proper scope and rerun"]
    L --> RE3["Fix consumer/timeout policy and rerun"]
    I --> RE4["Isolate fixture and verify business invariant"]
    Q --> RE5["Use fresh transaction + right target DB"]
~~~

### 22.1. First-10-Minute Triage Sequence

1. **Read the exact error:** connection/SQL exception, assertion mismatch, await timeout, or process crash?
2. **Pinpoint when it failed:** during setup/startup, inside the HTTP request, or after broker ACK?
3. **Verify real sources:** do JDBC URL/schema, Kafka topic/group, and HTTP stub base URL match the environment?
4. **Verify commits:** was the fixture/source committed? Through which transaction/snapshot is the test reading?
5. **Inspect the async path:** is the event ID in the outbox/broker, did the consumer receive it, did the target DB commit?
6. **Check contamination:** does it fail only in the full suite/parallel runs? Is there global cleanup/shared state?
7. **Pick one discriminating experiment:** readiness gate, committed fixture, fresh query, barrier, or isolated namespace.
8. **Rerun with evidence:** keep commit/versions fixed and record every changed condition.

If a single step makes the test pass, that alone may not prove the root cause. For example, adding a 10-second sleep can mask both readiness issues and eventual lag; only observable state distinguishes them.

### 22.2. Discriminating Experiments Across the Three Categories

| Hypothesis | Controlled Change | Result Supporting Hypothesis |
| --- | --- | --- |
| Container not ready | Add health/JDBC readiness gate without raising business timeout | Setup errors vanish; readiness timestamp precedes first operation |
| Schema not migrated | Wait for Flyway/Liquibase completion | Missing-table errors vanish; schema version matches |
| Kafka listener unassigned | Call `waitForAssignment` for proper partition count | Test no longer depends on startup timing |
| Test fixture uncommitted | Separate fixture transaction and commit before request | HTTP/consumer thread sees the row |
| Stale snapshot/JPA cache | Poll via fresh transaction, clear persistence context as needed | Sees new version without raising timeout |
| Eventual-consistency race | Poll target state/version instead of immediate assert | Passes within bounded deadline; lag measured |
| Event permanently lost | Unchanged despite await; consumer logs show errors | Must fix logic/retry/offset, not wait longer |
| Shared cleanup | Unique fixture IDs + remove TRUNCATE | Order/parallel failures disappear |
| Resource saturation | Lower parallelism, measure DB/CPU pressure | Timeouts drop proportionally with contention |

## 23. CI Flake Triage: Measure First-Attempt, Not "Rerun Until Green"

In a suite of 500 integration tests, a few weekly failures occurring only in CI are easily dismissed as "noise." Record full context to catch regressions:

- **First-attempt pass rate:** how many test runs pass on the first attempt?
- **Pass-after-retry:** how many runs turn green only on retry?
- **Failure class:** readiness/transaction/eventual/shared state/infra/product bug.
- **Run context:** commit, JDK, Docker images, CPU/RAM quota, fork/shard.
- **Time to trusted green:** including retries and triage.
- **Top flake offenders:** frequently failing test IDs and p95 latencies.

### 23.1. Do Not Auto-Retry Indefinitely

Retries can help gather extra data, yet must be bounded, preserve the first failure, and never weaken acceptance gates for critical tests. If retries mask a rare concurrency bug, a green pipeline can let defective code reach production.

Quarantine should be time-bound, assigned an owner, and paired with replacement coverage. Never delete a test from the suite while still claiming "full integration coverage."

### 23.2. Run the Same Test in Three Modes

| Mode | Purpose | What It Reveals Easily |
| --- | --- | --- |
| Single test, single JVM | Contract baseline | Regressions or standalone dependency readiness |
| Repeated test in same JVM | Fixture/cache/lifecycle races | State leaks, stale contexts, timing |
| Full suite in parallel | Interference/resource pressure | ID collisions, shared topics/groups, cross-cleanup |

If a test fails only in parallel, that is evidence to investigate concurrency—not permission to replace async assertions with sleeps. If a test fails in an isolated cold-start CI run, inspect readiness and startup/provisioning first.

### 23.3. Know When the Task Did Not Run

A CI pipeline can turn "green" because the `integrationTest` task was `SKIPPED`/`UP-TO-DATE`/`FROM-CACHE` or test discovery matched no classes. That is not a flaky assertion, yet it is still an evidence quality failure. Compare expected tests against discovered/executed counts and report artifacts; never use zero failures alone to claim integration boundaries were proven.

### 23.4. Give Fault Injection Its Own Profile

Tests that intentionally block containers/listeners or create database locks should be isolated with deadlines, teardown, and an appropriate CI cadence. A chaos test slowing down a shared broker will break unrelated tests and manufacture infrastructure flakiness. Run fault tests against scenario-owned resources.

## 24. "Flake Fixes" to Avoid

| Temporary Fix | Why It Is Dangerous | Replace With |
| --- | --- | --- |
| `Thread.sleep(5000)` before test | Proves no readiness, slow, still races | Named dependency readiness waits |
| `Thread.sleep(5000)` after Kafka send | Proves no consumer commit | Poll projection/inbox marker |
| Raise timeouts to several minutes | Hides lag/permanent failures and slows CI | Measure latency + principled deadlines |
| Catch all exceptions in polling | Masks schema/auth/SQL errors | Retry only unmet-condition states |
| Put `@Transactional` on full HTTP test for rollback | Does not roll back server/listener threads | Committed fixtures + scoped cleanup |
| Call `flush()` to "make it visible to consumer" | Flush does not commit | Explicit transaction boundary |
| Global DB/topic/Redis reset | Deletes other tests' data | Dedicated IDs/namespaces |
| Disable parallel execution suite-wide | Masks contamination and slows builds | Isolate tests, serialize only truly shared resources |
| Retry indefinitely until green | Hides bugs and wastes CI time | First-attempt evidence, bounded retries |
| Mock Kafka/DB when testing them | Loses the integration boundary under test | Testcontainers + real contracts |
| Assert only HTTP 200 | Ignores DB/event side effects | Assert source/target state/version |
| Assert only "row exists" | Can match stale/wrong-tenant rows | Assert ID, version, state, ownership |
| Share Kafka group/topic across tests | Competing consumers, rebalances | Per-suite topics/groups |
| Poll inside the test method transaction | Can hold a stale snapshot | Fresh read transaction/connection |
| Use fixed ports | Parallel CI port conflicts | Dynamic ports from Testcontainers/stubs |
| Dismiss failures because they pass locally | Ignores CI environment and load | Preserve logs, classify with evidence |

### 24.1. A Proper Fix Includes a Regression Guard

After identifying the root cause, add an assertion or harness check so the defect cannot silently return. For example:

- Startup race → test awaits Kafka assignment and logs readiness failure on timeout.
- Fixture commit race → test reads fixture from a server thread after commit.
- Consumer lag race → poll exact target version; timeout logs event ID/lag.
- Stale snapshot → query target through a fresh connection, with a dedicated isolation semantics test.
- Global cleanup → parallel stress test using unique IDs verifying zero contamination.

Renaming a test or raising a sleep does not ensure the bug is fixed without evidence transitioning from the broken state to the fixed state.

## 25. Exercises: Handling Three Kinds of Flakes in an Order Flow

The application has:

- `Orders API` (Spring Boot) writing `orders` and `outbox_events` to PostgreSQL.
- An outbox publisher sending `OrderCreated` to Kafka.
- `OrderProjectionListener` reading Kafka and writing `order_projection` to the database.
- `PaymentClient` calling an HTTP stub to validate payment methods.
- A JUnit suite using `@SpringBootTest(RANDOM_PORT)`, PostgreSQL/Kafka Testcontainers, Awaitility, and some parallel tests.

The following three tests fail intermittently in CI.

### 25.1. Scenario A — Readiness

Sample log:

~~~text
10:00:00.000 Testcontainers: Kafka container started
10:00:00.200 Spring context: started
10:00:00.220 Test: sent OrderCreated eventId=evt-17
10:00:00.260 Test: assert projection row -> not found
10:00:01.100 Kafka listener: assigned partition orders.events-0
10:00:01.190 Kafka listener: processed evt-17
10:00:01.205 Projection DB: committed version=1
~~~

**Questions:**

1. What does "Kafka container started" prove?
2. Was the consumer ready when the test ran its assertion?
3. Should the test pass if the event was processed after the assertion failed?
4. How should you fix the test to verify the eventual contract properly?

**Hint:** await listener assignment if the test verifies readiness; after producer ACK, poll the projection for the exact event ID, order ID, and version. Set a clear deadline and record the last observed state on timeout. If the consumer uses at-least-once semantics and the broker persisted the record, sending before assignment does not lose the record; the primary test defect here is asserting too early.

### 25.2. Scenario B — Transaction Visibility

Test:

~~~java
@Transactional
@Test
void orderIsVisibleThroughHttp() {
    jdbc.update(
        "INSERT INTO orders(order_id, state) VALUES (?, ?)",
        "O-100", "CREATED"
    );

    var response = http.getForEntity(
        "/orders/O-100", String.class
    );

    assertThat(response.getStatusCode().is2xxSuccessful()).isTrue();
}
~~~

CI returns `404` even though a SQL check on the test thread sees the row.

**Questions:**

1. Who holds the transaction containing the INSERT?
2. On which connection/transaction does the server process the HTTP request?
3. Will `jdbc.flush()` or `EntityManager.flush()` fix visibility?
4. After fixing setup, how must cleanup work so other tests do not fail?

**Hint:** remove the test-managed outer transaction for full-stack scenarios, create fixtures via committed `TransactionTemplate` or transaction-isolated setup, use unique order IDs, and clean up by owner after async work finishes. Do not expect test-thread rollback to delete writes committed by an HTTP server transaction.

### 25.3. Scenario C — Eventual Consistency or Consumer Bug?

Timeline:

~~~text
10:03:00.000 HTTP POST /orders -> 201
10:03:00.050 Orders DB: order v4 COMMIT
10:03:00.090 Outbox: event evt-400 published
10:03:00.110 Kafka producer: ACK topic orders.events offset 921
10:03:00.130 Test: projection query -> v3 PENDING
10:03:02.500 Kafka consumer: handling evt-400
10:03:02.520 Projection DB: COMMIT v4 CREATED
10:03:20.000 Test: Awaitility timeout waiting v4 PAID
~~~

**Questions:**

1. Should the assertion at `10:03:00.130` fail immediately?
2. At `10:03:02.520`, which contract did the projection converge to?
3. If the source event is `OrderCreated(state=CREATED)` while the test expects `PAID`, is this definitely a timing flake?
4. What data must be read before increasing the deadline?

**Hint:** first distinguish eventual lag v3 → v4 from a **business contract mismatch** `CREATED` vs `PAID`. If the event guarantees only `CREATED`, waiting for `PAID` indefinitely is wrong. Inspect the event payload, source state, outbox row, consumer logs, projection version/state, and business transitions before changing timeouts.

### 25.4. Implementation Tasks

1. Write a JUnit test with PostgreSQL Testcontainers demonstrating that an uncommitted row is invisible on an independent connection.
2. Add a test with a committed fixture and an HTTP request on a server thread.
3. Use Kafka Testcontainers to create a single-partition topic and await listener assignment.
4. Publish an event with unique `eventId`/`orderId`; assert producer ACK and target projection commit using Awaitility.
5. Send a duplicate event ID and verify the inbox marker/business effect does not increment.
6. Run the test three ways: isolated, repeated in the same JVM, and full suite in parallel.
7. Log test ID, event ID, DB URL/schema, topic/partition/offset, and last observed version.
8. Intentionally block the consumer before target COMMIT using a latch; verify the test waits, then release it to pass.
9. Create a negative scenario "invalid request emits no event" and define an appropriate completion barrier.
10. Write a root-cause classification table instead of merely increasing timeouts.

### 25.5. Acceptance Criteria

- No fixed `Thread.sleep` used as a readiness or convergence barrier.
- PostgreSQL/Kafka are real dependencies at the boundaries under test.
- No outer test-managed transaction hides fixture visibility.
- Fixture/topic/group/test IDs are properly scoped with no global cleanup.
- Assertions check exact state/version and side effects, not just "row exists."
- Failure reports include last observed values, dependency readiness, and transaction context.
- Tests fail when the consumer processes incorrectly or never converges, rather than retrying endlessly.
- Isolated runs and full-suite runs produce consistent results under the same contract.

## 26. Checklist for Diagnosing and Maintaining Flaky Integration Tests

### Readiness

- [ ] Identify which dependencies must be ready before the first operation.
- [ ] Await container/JDBC readiness via a real signal, not merely an open port.
- [ ] Confirm Flyway/Liquibase/schema migrations finish before business queries.
- [ ] Verify Spring context and application HTTP readiness at the appropriate layer.
- [ ] Kafka topic exists with the expected partition count.
- [ ] Kafka listener container has the right ID and full partition assignments.
- [ ] HTTP stub is started, its URL injected, and mappings registered before requests.
- [ ] Do not reuse a Spring context pointing to a stopped Testcontainer.
- [ ] Startup/readiness timeouts log container, schema, and listener state.
- [ ] Do not use fixed sleeps as evidence of readiness.

### Transactions and Fixtures

- [ ] Know which transaction created the fixture and whether it committed.
- [ ] Distinguish JUnit test thread, HTTP server thread, Kafka listener thread, and background workers.
- [ ] Do not assume `@Transactional` on a test rolls back server/consumer DB writes.
- [ ] Do not treat `flush()` as equivalent to `commit()`.
- [ ] When using `@Sql`, know the transaction mode, DataSource, and transaction manager.
- [ ] For polling, avoid long-lived `REPEATABLE READ` snapshots or stale JPA persistence contexts.
- [ ] Use unique fixture IDs and owner-scoped cleanup; never `TRUNCATE` shared tables.
- [ ] Await async completion before cleanup or use disposable environments.
- [ ] Test database URL/schema/tenant match the dependency used by the app.
- [ ] Explain clearly when `REQUIRES_NEW` is genuinely needed rather than overusing it.

### Eventual Consistency and Kafka

- [ ] Separate source DB commit, outbox row, broker ACK, consumer processing, and target DB commit.
- [ ] Do not mistake a producer test for a consumer business-effect test.
- [ ] Events include clear event ID, aggregate ID/version, and correlation metadata.
- [ ] Awaitility/polling uses deadlines, intervals, and predicates checking real state/version.
- [ ] Polling introduces no new side effects and does not accidentally hold an old snapshot.
- [ ] Do not ignore all exceptions just to keep polling.
- [ ] Consumer exceptions/retries/DLT/offset state are observed on timeout.
- [ ] Duplicate events create no duplicate business effects when idempotency is contracted.
- [ ] Version guards match full-state snapshot vs delta semantics.
- [ ] Negative assertions use a completion barrier or bounded-absence contract.
- [ ] Do not equate eventual consistency with permanent event loss.

### CI and Reproducibility

- [ ] Save commit, JDK/Spring/Testcontainers versions, Docker images, and CI profile.
- [ ] Report first-attempt failures separately from pass-after-retry.
- [ ] Run isolated, repeated, and full-suite modes to detect contamination.
- [ ] Do not share topics/groups/Redis prefixes/fixed ports across unisolated concurrent tests.
- [ ] Collect logs: container readiness, DB transactions, Kafka assignment/offset, target version.
- [ ] Monitor Hikari pending, PostgreSQL locks, consumer lag, and Docker resources.
- [ ] Fault injection uses deterministic latches/hooks, timeouts, and `finally` teardown.
- [ ] Never turn a business regression into an "infrastructure flake" just because a rerun passed.
- [ ] Quarantine has an owner, expiry, and replacement coverage when permitted.
- [ ] Acceptance gates reconcile expected tests against discovered/executed/reported counts.
- [ ] On timeout, failure messages state the awaited condition and last observed state.
- [ ] A flake fix is proven by a regression test, not merely a longer timeout.

## 27. Conclusion: Find the Broken Milestone Before Adjusting Wait Times

To handle flaky integration tests, separate three questions:

1. **Readiness:** is the system ready to *accept and execute this operation*?
2. **Transaction:** is the data under test *committed and visible in the corresponding transaction/connection*?
3. **Eventual consistency:** after the source commits, has *the asynchronous path converged to the expected state/version within the contracted deadline*?

If readiness is not met, wait on the right readiness signal. If the fixture is uncommitted, fix the transaction boundary and fixture setup. If the source committed yet the projection has not converged, use bounded polling and inspect broker, consumer, and target DB. If the projection never becomes right, investigate logic, message loss, offsets, retries, stale snapshots, and state machines instead of extending sleeps.

A resilient integration test suite in **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** does more than exercise real APIs, Spring services, PostgreSQL, Kafka, and HTTP dependencies. It must also **prove the right readiness milestones, commit boundaries, and eventual outcomes**, while retaining enough logs and metadata to distinguish timing flaws from business defects. When wait conditions and observations are designed accurately, flaky failures become explainable, reproducible, and permanently fixable rather than "random red CI runs."
