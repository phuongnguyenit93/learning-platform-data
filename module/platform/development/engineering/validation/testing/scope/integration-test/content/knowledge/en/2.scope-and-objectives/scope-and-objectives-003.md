# Choosing Entry Points and Observation Points in Integration Testing

## 1. Learning Objectives

In integration testing, a test case is valuable when it triggers **real interaction among the components to be verified** and observes **the outcome that interaction must produce**. For Java/Spring applications, those components are typically APIs, services, databases, message brokers, caches, and HTTP clients connecting to external systems.

After this lesson, you will be able to:

- Identify an **entry point / stimulus** suited to the testing objective.
- Select an **observation point** reliable enough to catch integration defects.
- Define system boundaries and decide which dependencies must run for real versus which can be replaced in a controlled way.
- Design assertions for synchronous, asynchronous, and transactional flows.
- Write test cases using JUnit, Spring TestContext, Testcontainers, and isolated fixtures that remain stable in CI.

## 2. Two Questions That Determine an Integration Test's Value

Suppose an order-creation feature receives an HTTP request, performs business checks, writes to PostgreSQL, and creates an *outbox* record to emit an event later:

~~~mermaid
flowchart LR
    A[HTTP POST /orders] --> B[Controller]
    B --> C[Order service]
    C --> D[(PostgreSQL: orders)]
    C --> E[(PostgreSQL: outbox)]
    E -. Worker publishes .-> F[Message broker]
~~~

Every test must answer two questions before any code is written:

1. **Where does it start?** Send an HTTP request through the controller, call the service directly, emit a message, or trigger a background task?
2. **Where do we look to know the system is right?** HTTP response, committed database state, published message, outbound HTTP call, or query results from another API?

Choosing these two points determines which bugs the test can detect. Calling `OrderService.placeOrder()` directly skips URL routing, JSON binding, and HTTP validation. Checking only HTTP `201 Created` can miss database write failures or a missing outbox record. Checking only a mock invocation fails to prove the real interaction at the mocked boundary.

**Core principle:** choose an entry point such that the flow under test is actually traversed; choose observation points such that the verification reflects the contract and risks of that flow.

## 3. Understanding Entry Points, Observation Points, and Test Boundaries

### 3.1. Entry point

An entry point is the interface or event a test uses to **trigger the behavior** of the system under test (SUT).

| Entry point | Triggered path | Suitable when checking |
| --- | --- | --- |
| HTTP endpoint via `MockMvc` | DispatcherServlet, configured filters, controller, service, and related beans | JSON binding, validation, controller–service–database |
| Real HTTP over random port | HTTP socket, HTTP server, filters, controller, and downstream | Real network/HTTP config, serialization, security filters |
| Public method of application service | Service and real adapters/repositories underneath | Service–database, transactions, HTTP clients without needing MVC checks |
| Publishing a message to a test broker | Producer/broker/consumer/listener and downstream processing | Routing, serialization, consumer, ack/retry, event side effects |
| Triggering a job/task via a test-friendly interface | Scheduler/job handler and real dependencies | Batch processing, job idempotency, data, and outputs |
| Sending a request to a simulated external dependency | Callback/webhook or inbound protocol | Partner inputs, authentication, and callback handling |

An entry point **does not have to be the outermost edge** of the application. If the requirement is solely to check JPA mappings and service transactions, calling the application service against a real database can be an adequate scope. If you want to verify JSON validation, start from HTTP or a boundary that provides equivalent behavior.

### 3.2. Observation point

An observation point is where the test gathers evidence to decide pass or fail. Common points include:

| Observation point | Evidence gathered | Limitations to note |
| --- | --- | --- |
| HTTP status, headers, response body | API contract returned to the caller | `200` or `201` does not by itself prove data committed |
| Database query via repository/JDBC | Record existence, keys/relationships, and business state | Query by the test case's own identifier; avoid coupling to unrelated internal structure |
| Outbox table | Event was prepared and written in the same transaction | Does not prove the worker published the event to the broker |
| Broker consumer/record captured from test topic | Message actually appeared on the broker | Does not prove the downstream consumer applied it successfully |
| State after message processing | Business side effect of the consumer | Must wait for state convergence; avoid asserting immediately after publish |
| HTTP stub server such as WireMock | Application sent request with expected method, path, body, headers to dependency | Stub only proves the client side; does not confirm real partner behavior |
| Test cache, file, or object storage | Resource/output created or updated | Requires controlling TTL, keys, time, and namespaces |

Do not treat logs or traces as the primary *oracle* unless the requirement defines log/trace contents as an output. They are very helpful for diagnosing failures.

### 3.3. Test boundary

The boundary comprises all components the test intentionally runs together. Distinguish between:

- **Dependencies to verify:** must run for real or in a sufficiently equivalent form. For example, proving SQL, migrations, and transactions work with PostgreSQL requires PostgreSQL in Testcontainers.
- **Dependencies outside the objective:** can be replaced with a controllable stub. For example, when testing that the application builds a payment request and handles HTTP responses, WireMock fixes responses from the external payment gateway.
- **Outputs to observe:** observe only what belongs to the committed contract or directly serves the risk being tested.

There is no single right boundary for every test. The same order-placement feature may require multiple tests with different entry points and observation points.

## 4. Process for Selecting Entry Points and Observation Points

### Step 1: Write a verifiable behavior statement

Use the template:

> When **[input/event]** occurs, the system must **[business outcome]**, demonstrated by **[observable evidence]**.

Example: "When the API receives a valid order-creation request, the order must be persisted with status `CREATED` and an `OrderCreated` event must be saved to the outbox within the same transaction."

This statement is sharper than "test that OrderService works."

### Step 2: Identify the integration risks to detect

Practical risks include:

- JSON fields fail to map cleanly into the DTO, so the service receives wrong data.
- The service calls the repository, but SQL/migrations/constraints are incompatible with the real database.
- Order creation succeeds, yet the outbox is written in a different transaction, losing atomicity.
- The producer publishes a message successfully, yet the consumer deserializes it incorrectly.
- The HTTP client sends wrong headers or transforms the request in ways that violate the partner contract.
- Asynchronous processing encounters retries, duplicate messages, or timeouts that leave the final state wrong.

### Step 3: Pick an entry point that covers the risk

Start **upstream of the risky link**, far enough back that execution traverses it:

- Want to test controller binding → send an HTTP request.
- Want to test consumer deserialization and DB writes → publish a message to the broker.
- Want to test service transactions → invoke the service through the real Spring bean, without replacing the repository with a mock.
- Want to test whether a scheduler runs on schedule → control clock/scheduling; calling the handler directly will not prove trigger timing.

### Step 4: Choose business-meaningful evidence

Prefer **stable outcomes visible from outside the component under test**. You can combine:

1. **Primary observation:** business outcome, e.g., an order exists in status `CREATED`.
2. **Supporting observation:** evidence at the integration seam being tested, e.g., a corresponding outbox record exists.
3. **Diagnostic observation:** HTTP response, correlation ID, message metadata, or captured requests to localize failures.

You do not need to assert every database column, every method call, or every intermediate message. Each assertion should prove a requirement or prevent a specific failure mode.

### Step 5: Specify exactly when observation is allowed

Synchronous systems allow checking immediately after the request returns. Asynchronous systems require defining a **completion condition** and a **finite wait window**.

- DB writes in a transaction: conclude "durably persisted" only once the transaction has committed and an independent read sees the data.
- Sending messages: the producer receiving a broker ack does not mean the consumer has finished processing.
- Eventual consistency updates: wait for the final state by polling, never a fixed sleep duration.

### Step 6: Ensure evidence belongs exclusively to the test case

Use unique IDs, explicit fixtures, isolated data, or controlled cleanup. A SQL query like `SELECT COUNT(*) FROM orders > 0` can falsely pass due to leftover data from an earlier test. Query by the `client_order_id` generated by the current test case.

## 5. Quick Design Table for Common Integration Flows

| Scenario / risk | Entry point | Primary observation point | Real components required |
| --- | --- | --- | --- |
| Order creation via REST | `POST /orders` | HTTP contract and order persisted in DB | Spring MVC, service, PostgreSQL |
| Atomic write and outbox | Order-creation API or service | Both order and outbox post-commit; on failure neither is saved | Service transaction, PostgreSQL |
| Consumer processing payment | Publish `PaymentCaptured` | Order transitions to `PAID` by payment ID | Message broker, consumer, DB |
| REST integration with shipping service | Call shipment-creation API | Shipment record and outbound request recorded by WireMock | Real HTTP client, application service; stub for partner |
| JPA mapping against real schema | Invoke repository/service | Data can be saved and read back, constraints take effect | Spring Data/JPA, PostgreSQL, migrations |
| Cache-aside | Invoke service/API to read data | Returned value and expected cache key/value | Redis, database, service |
| Scheduled processing task | Trigger job via scheduler in controlled environment | DB/message/file outcome after job finishes | Job implementation and risky dependencies |

Some tests require observation points in multiple places. For example, when the requirement is **atomicity between order and outbox**, inspecting only one table is not enough.

## 6. Complete Example: HTTP as Entry Point, Database and Outbox as Observation Points

### 6.1. Assumed contract

A Spring Boot application provides:

- `POST /api/orders` with `clientOrderId`, `sku`, `quantity`.
- Returns `201 Created` with a body containing `clientOrderId`, `status: "CREATED"` on success.
- Inserts one row into `orders`.
- Inserts one `OrderCreated` row into `outbox_events` **in the same transaction**.
- PostgreSQL is provided by Testcontainers; application migrations create the tables at startup.

Diagram of entry point and observation points:

~~~mermaid
flowchart TB
    T[Test: POST /api/orders via MockMvc] --> MVC[Spring MVC]
    MVC --> S[Order service + @Transactional]
    S --> O[(orders)]
    S --> X[(outbox_events)]
    MVC --> R[HTTP 201 + response body]
    Q[Test: JDBC query by clientOrderId] --> O
    Q --> X
    Q --> R
~~~

The test below is a reference example for Java 17+, JUnit 5, Spring Boot, and Testcontainers. Schema, endpoint, and JSON field names must match the real application.

### 6.2. Test code

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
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
class CreateOrderIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    MockMvc mockMvc;

    @Autowired
    JdbcTemplate jdbcTemplate;

    @Test
    void creatingOrderPersistsOrderAndOutboxEvent() throws Exception {
        String clientOrderId = UUID.randomUUID().toString();

        String requestBody = """
                {
                  "clientOrderId": "%s",
                  "sku": "BOOK-01",
                  "quantity": 2
                }
                """.formatted(clientOrderId);

        // Entry point: the application's HTTP endpoint.
        mockMvc.perform(post("/api/orders")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(requestBody))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.clientOrderId").value(clientOrderId))
                .andExpect(jsonPath("$.status").value("CREATED"));

        // Observation point 1: order persisted under this test's own ID.
        Integer orderCount = jdbcTemplate.queryForObject(
                """
                SELECT COUNT(*)
                FROM orders
                WHERE client_order_id = ? AND status = ?
                """,
                Integer.class, clientOrderId, "CREATED");

        // Observation point 2: corresponding outbox record persisted.
        Integer outboxCount = jdbcTemplate.queryForObject(
                """
                SELECT COUNT(*)
                FROM outbox_events
                WHERE aggregate_key = ? AND event_type = ?
                """,
                Integer.class, clientOrderId, "OrderCreated");

        assertThat(orderCount).isEqualTo(1);
        assertThat(outboxCount).isEqualTo(1);
    }
}
~~~

### 6.3. What this test proves and what it does not prove

This test covers the path from Spring MVC into the service, real PostgreSQL operations, and outbox persistence. Checking the HTTP response shows the caller receives the expected contract; independent JDBC checks verify the order and outbox data exist after the request completes.

Boundaries to understand accurately:

- `MockMvc` runs web processing through Spring's test infrastructure; it **does not open an HTTP server and does not test real sockets/TLS/networking**. If the network boundary is the target, use `@SpringBootTest(webEnvironment = RANDOM_PORT)` with a real HTTP client.
- Having an outbox record **does not mean** the message was published to Kafka/RabbitMQ. To test worker publication, add a test starting from the worker or its trigger and observe the broker.
- Two "both exist" assertions on the success case are **not enough** to prove atomic rollback. You need an intentional failure case, then verify **neither order nor outbox commits**.
- Do not blindly put `@Transactional` on a test when the goal is to prove data **committed**. In some test/Spring MVC same-thread setups, a test transaction can let assertions see uncommitted data and then roll back; with real HTTP or workers on another thread, the test rollback does not cover the server-side transaction.

Generating a unique `UUID` and querying by that ID prevents reading data from another case. A real test suite still needs a CI-friendly data/fixture cleanup strategy: separate schemas, controlled truncation, dedicated containers, or consistent cleanup.

### 6.4. Variant when testing service–database only

If the goal is strictly transactions and JPA mapping, the entry point can be the `OrderApplicationService` bean obtained via `@Autowired`. Observation remains PostgreSQL and the outbox. The test is shorter and isolates failures more sharply, though it no longer proves HTTP routing, JSON mapping, or response serialization. Both test styles complement each other when a product carries both risk groups.

## 7. Asynchronous Example: Broker as Entry Point, DB State as Observation Point

Suppose a consumer receives `PaymentCaptured` from Kafka and updates `orders.status` to `PAID`. Calling the listener method directly may skip topic config, consumer groups, and message deserialization. To test that full integration segment, publish a message to a **real test broker**.

~~~mermaid
flowchart LR
    T[Test publishes PaymentCaptured] --> K[(Kafka test broker)]
    K --> C[Spring Kafka listener]
    C --> D[(PostgreSQL: orders)]
    V[Test polls order status] --> D
~~~

Core test snippet example (assuming an order fixture, `KafkaTemplate`, serializers, listener, and database are already wired via Spring TestContext/Testcontainers):

~~~java
String paymentId = UUID.randomUUID().toString();

// Entry point: real broker receives the message; wait for producer ack.
kafkaTemplate.send(
        "payments.captured",
        paymentId,
        new PaymentCaptured(paymentId, orderId)
).get(5, TimeUnit.SECONDS);

// Observation point: consumer's business effect appears in DB.
await()
        .atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            String status = jdbcTemplate.queryForObject(
                    "SELECT status FROM orders WHERE id = ?",
                    String.class,
                    orderId);
            assertThat(status).isEqualTo("PAID");
        });
~~~

The snippet uses Awaitility; it is an illustration meant to plug into a test that already has proper configuration and imports, not a standalone test class.

Distinctions to keep clear:

- `send(...).get(...)` proves the broker acknowledged receipt of the message per producer settings; **not** that the consumer has finished.
- `await().untilAsserted(...)` waits for the final outcome with a deadline, avoiding reliance on fixed scheduling order.
- The fixture must contain the right `orderId` and start in a status other than `PAID`. When distinguishing events from other cases, store and verify `paymentId` as well.
- If duplicate-message handling is required, send the **same event ID** twice and verify only one business effect occurs. Do not assume every messaging system automatically provides *exactly-once business effects*.
- If the requirement is to verify publication to a topic (not consumer processing), change the observation point to a test consumer reading the broker, with the appropriate key/topic/payload/correlation checks.

## 8. Choosing Observation Points with External Dependencies

For a flow like `POST /shipments` → service → HTTP client calling a carrier → save shipment, you normally should not depend on the network or a carrier's sandbox account in every application integration test.

You can configure an HTTP stub server (such as WireMock) to reply according to the carrier's contract:

1. **Entry point:** send `POST /shipments` to the application.
2. **Real interaction to verify:** the service uses its real configured HTTP client to send a request to the stub URL, reads the response, and updates data.
3. **Observation point:** confirm the shipment has the appropriate state in the database and WireMock received a request with the contract's path, headers, and payload.
4. **What remains unproven:** that the carrier's service works properly in production; that belongs to contract tests/provider tests or dedicated testing against a partner environment.

Similarly, if a test checks database mapping, do not replace the repository with a mock. If a test checks Redis caching, a Redis test instance must exist; `verify(cacheClient).put(...)` alone does not test serialization, TTL, or Redis behavior.

## 9. Designing Assertions and Data Isolation for Stable CI Runs

### 9.1. Assertions must describe meaningful outcomes

Prefer:

~~~text
Order creation request with clientOrderId = X
→ HTTP 201, body says CREATED
→ DB has exactly 1 order X in status CREATED
→ DB has exactly 1 OrderCreated outbox event matching X
~~~

Avoid:

~~~text
Order creation request
→ verify(orderRepository).save(any())
→ verify(outboxRepository).save(any())
~~~

The latter only proves interaction with mocks if repositories are mocked; it does not prove SQL, constraints, transactions, or commits.

### 9.2. Use correlation to tie actions to outcomes

Inputs and checks should share a tracing key such as `clientOrderId`, `eventId`, or `correlationId`. In multi-event flows, check **this test case's message** rather than "some message existed." An assertion counting total records easily breaks on leftover data or parallel test runs.

### 9.3. Design fixtures with clear pre- and post-states

Example for a consumer:

- **Given:** order A exists, `status = PENDING`, no `paymentId`.
- **When:** publish event `PaymentCaptured(paymentId=P, orderId=A)`.
- **Then:** order A becomes `PAID` and is linked with `paymentId=P`; order B (if present) is unchanged.

Use Testcontainers or isolated environments to spin up databases/brokers. When sharing containers across tests, ensure keys/fixtures/cleanup do not collide; do not assume test rollback will undo work done on a consumer thread or HTTP server thread.

### 9.4. Control time instead of guessing

For asynchronous processing:

- Poll on a **business condition** with a finite timeout.
- Timeouts should fit CI without being so long that they mask failures.
- Do not use `Thread.sleep(5000)` as a default synchronization mechanism.
- When testing timeouts, retries, TTLs, or schedulers, use an injected `Clock` or simulated clock if the design supports it.
- Verify the **final state** rather than counting internal retry attempts, unless retry count itself is a contract requirement.

### 9.5. Test failure paths as well

A quality integration test suite includes positive and negative cases aligned with risks:

| Case | Input | Required observation points |
| --- | --- | --- |
| Success | Valid request | Contract HTTP response, committed data |
| Validation fail | Missing required field | HTTP 400, no new data for that ID |
| Constraint fail | Duplicate idempotency key | No extra order/outbox created beyond policy |
| Outbox write fail | Controlled error injected inside transaction | No partial commit |
| Consumer retry | Message redelivered after transient error | Final state correct without duplicating side effects |

Mock a fault at a seam only if that specific seam is what you intend to test. For instance, replacing the outbox repository with a mock to force an exception can help test service error handling, but it does not prove rollback when the real database encounters a constraint or write failure.

## 10. Common Mistakes When Selecting Entry Points and Observation Points

| Mistake | Consequence | Correction |
| --- | --- | --- |
| Calling private/internal methods directly when the risk is in HTTP binding | Fails to test the right seam | Start from the HTTP endpoint if MVC needs coverage |
| Asserting only `200/201` | Misses persistence/messaging failures | Observe actual outputs aligned with the requirement |
| Mocking the very database/broker you intend to test | Integration test turns into a mock-interaction test | Use real dependencies via Testcontainers or test instances |
| Treating an outbox record as proof the broker received the message | Claims extend beyond the tested boundary | Write a dedicated test for publisher → broker |
| Asserting immediately after publishing a message | Flaky tests due to async consumer | Poll results using Awaitility and a deadline |
| Querying data not tied to the test's input | Can pass due to stale fixtures or other tests | Use unique IDs/correlation keys |
| Using `@Transactional` on a test and concluding data committed | Test may read uncommitted data | Verify transaction boundaries and independent reads |
| Asserting too many internal details | Tests break easily on behavior-preserving refactors | Prefer contracts, state, and observable effects |
| Using real HTTP in every test even when only the database is needed | Increases cost, harder to diagnose | Choose the narrowest entry point that still covers the risk |
| Testing only success cases | Misses partial commits, retries, and duplicates | Add negative paths based on real risks |

## 11. Integration Test Case Design Template

Before writing JUnit code, you can fill out this short template in the scenario description:

~~~text
Scenario name:
Expected business behavior:
Integration risk to detect:
Entry point (API / service / event / job):
Components actually running inside the test boundary:
Stubbed dependencies (if any) and rationale:
Fixtures / precondition state:
Trigger action (When):
Primary observation point (Then):
Supporting observation points:
Test-case-specific identifier (ID/correlation):
Synchronous or asynchronous? Completion condition/timeout:
Isolation and data-cleanup strategy:
Failure cases to check:
Out-of-scope items the test does not conclude:
~~~

This template helps reviewers spot early "what is this test verifying?" without reading the entire implementation.

## 12. Applied Exercises

**Exercise 1 — Order creation and outbox.** The system receives `POST /orders`, saves the order, saves the outbox in one transaction, and a worker publishes to Kafka. Objective: detect missing outbox records when an order is saved. Choose the entry point, observation points, and real dependencies.

**Suggested answer:** start from the API or application service; use real PostgreSQL; observe both order and outbox by unique ID after the transaction ends. Kafka is not needed yet because the risk under test is atomic persistence, not the publisher.

**Exercise 2 — Consumer handling duplicates.** Two copies of the same payment event may arrive at the broker. Business requirement: an order may record payment only once. Decide the observation point to prove idempotency.

**Suggested answer:** send two messages with the same `eventId` to the test broker; observe the database/order/payment ledger after processing converges, verifying only one business effect occurred. Counting mock listener callbacks is no substitute for verifying business state.

**Exercise 3 — Third-party HTTP integration.** A service sends a request to create a shipment and saves a tracking code from the response. CI must not access the Internet. Choose the right boundary.

**Suggested answer:** start from the API or application service; keep the real HTTP client; point the endpoint to WireMock; observe the outbound request and the tracking code stored in the DB. Explicitly note the test does not prove availability or behavior of the real carrier system.

## 13. Pre-Completion Self-Check

- [ ] Does the entry point pass through the risky components and interfaces?
- [ ] Does at least one observation point reflect a business outcome rather than just mock calls?
- [ ] Do the dependencies requiring integration run for real with sufficiently equivalent configuration?
- [ ] Do assertions distinguish this test case's results using IDs/correlation?
- [ ] If transactions are involved, does the test distinguish "called save" from "committed"?
- [ ] If messaging/jobs are involved, does the test wait for the final condition with a finite timeout?
- [ ] Are fixtures, data cleanup, and parallel execution controlled?
- [ ] Are the test's limitations stated clearly so conclusions are not overstretched?

**Key takeaway:** integration test quality is determined primarily by **the real path triggered** and **the right evidence observed**. Choose those two points from behavior and risk first, then select JUnit, Spring TestContext, Testcontainers, fixtures, and assertion techniques to match.
