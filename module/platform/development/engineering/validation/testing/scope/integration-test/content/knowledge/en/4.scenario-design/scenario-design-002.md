# Covering Happy Paths Along Realistic Data Paths

## 1. Happy Paths Must Be Verified on Real Data Paths

In integration testing, a **happy path** is a scenario where inputs are valid, business conditions are met, and the system produces the expected result. However, an API returning HTTP `201 Created` or a service returning the right object is **not enough** to confirm that components truly collaborated. Data might not have been saved to the database, an event might not have reached the broker, the consumer might not have received it, or the response might merely reflect in-memory state.

Therefore, test scenario design needs to combine two questions:

1. **What succeeds from a business perspective?** For example: creating a valid order and having it appear in the order list.
2. **Which layers and boundaries does the data actually traverse?** For example: HTTP request → controller → service → repository → PostgreSQL → event publisher → Kafka → consumer → projection.

This lesson belongs to the **Scenario Design** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. The practical scope uses **JUnit 5, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation** to verify real interactions between APIs, services, databases, messaging, and dependencies; results must be stable enough to run repeatedly in CI.

After this lesson, learners will be able to:

- Separate the **final outcome** from the **data path** leading to that outcome.
- Identify observable milestones at the HTTP, business logic, database, and broker/consumer layers.
- Write Given–When–Then scenarios traversing real components with controlled fixtures.
- Use `@SpringBootTest(RANDOM_PORT)`, `TestRestTemplate`, PostgreSQL, and Kafka Testcontainers to test an integration flow.
- Verify asynchronous processing using final conditions instead of fixed wait times.
- Properly interpret the limits of a happy path test and design complementary tests for failures, retries, transactions, and external dependencies.

## 2. Distinguishing “Correct Happy Path” from “Data Path Actually Executed”

Consider the order creation flow via API. The client sends:

```http
POST /api/orders HTTP/1.1
Content-Type: application/json

{
  "requestId": "it-7e24",
  "sku": "SKU-42",
  "quantity": 2
}
```

The application returns HTTP `201 Created` with `id` and `requestId`. This is **one observation at the API boundary**. Relying on the response alone cannot tell what happened at subsequent boundaries:

| What You Want to Confirm | Insufficient Observation | More Convincing Observation |
|---|---|---|
| API receives input properly | Controller invoked via mock | Send HTTP to a running port; check status, headers, and body. |
| Service executes order creation logic | Mock service returns an `OrderResponse` | Run the real service bean inside the Spring context. |
| Order is persisted | Entity after `save()` has an ID | Re-query the row via JDBC/another transaction after the request finishes. |
| Transaction completed | `save()` throws no error while the test is still in a transaction | Query after the request's transaction commits; inspect related records. |
| Event was sent | Mockito verifies `publish()` was called | Real broker receives the record or a real consumer produces an outcome from it. |
| Consumer finished processing | Producer calls `send()` successfully | Check the consumer's final side effect using asynchronous condition waiting. |
| End-to-end data integrity | Each layer merely returns success | The same `requestId`/`orderId`, SKU, and quantity appear accurately from input to final state. |

Not every test needs to traverse all steps. A smaller test focused on service–database is still a useful integration test if that is the goal. However, **when the goal is to cover a realistic data path**, you must put the exact boundaries you want to protect into execution and collect verifiable traces.

### Three Levels of Confirming a Happy Path

- **Outcome:** The API returns the expected result and the final record exists.
- **Path:** Critical components and protocols are actually traversed (HTTP socket, JDBC, Kafka...).
- **Data integrity:** Identifiers, business values, and relationships between records are not lost, altered, or unexpectedly duplicated.

A test may achieve the first level without proving the latter two. Test descriptions and assertions should accurately reflect which level is being achieved.

## 3. Mapping the Scenario's Data Path

Suppose an ordering system has this architecture:

- `POST /api/orders` receives a valid request and delegates to `OrderService`.
- `OrderService` writes to the `orders` table in PostgreSQL.
- Within the same transaction, the service writes a **transactional outbox** record containing `OrderCreated`.
- After commit, an outbox relay publishes the event to the Kafka topic `orders.created`.
- `OrderProjectionConsumer` reads the event and updates the `order_projection` table.
- `GET /api/orders/{id}` returns details of the created order.

Using an outbox is an **architectural assumption of this example** to illustrate the DB-write-then-publish path. If a real application publishes directly after commit or uses another mechanism, the map and observation points must be adjusted accordingly.

```mermaid
flowchart TD
    T["JUnit HTTP test"] -->|"POST /api/orders, real HTTP"| C["OrdersController"]
    C --> S["OrderService"]
    S -->|"INSERT orders + outbox in transaction"| D[("PostgreSQL Testcontainers")]
    D -->|"Read outbox after commit"| R["Outbox relay"]
    R -->|"Publish record"| K[("Kafka Testcontainers")]
    K -->|"Consume OrderCreated"| U["OrderProjectionConsumer"]
    U -->|"UPSERT projection"| D
    T -->|"Query orders and projection"| D
    T -->|"GET /api/orders/{id}"| C
```

The diagram describes the **expected execution path**, not an outcome already proven before the test runs. Test steps will trigger the flow and gather evidence at key checkpoints.

| Milestone | Input/Output Data | Components That Must Be Real | How to Observe |
|---|---|---|---|
| A. API receives command | `requestId`, `sku`, `quantity` | Embedded HTTP server, controller | HTTP status/body; mapping errors will fail the request. |
| B. Order persisted | `orderId`, status, business fields | Service, repository, PostgreSQL | Query DB after the request to confirm the row committed. |
| C. Event prepared | `OrderCreated` with `orderId` and `requestId` | Outbox writer/relay per design | Outbox record or suitable log/audit; do not rely solely on mock calls. |
| D. Event published/received | Key, topic, payload, headers | Real Kafka and consumer | Observe broker via test consumer or a side effect clearly tied to the event. |
| E. Projection created | `orderId`, `requestId`, status | Consumer, repository, PostgreSQL | Awaitility waiting for projection row with matching data. |
| F. API read-back | `GET /api/orders/{id}` | HTTP server, read layer | Response matches the committed record. |

It is not necessary to write an assertion at **every** method in the chain. Prioritize **boundaries with high risk of data transformation, loss, or mutation**: HTTP JSON, commit, message serialization, consumer, and final persistence. For an interface that must be proven directly (such as topic/key/event schema), observe that interface itself; seeing only the final projection is not always enough to draw specific conclusions about the Kafka record format.

## 4. Designing Repeatable Given–When–Then Scenarios

### 4.1. Given — Creating Valid, Minimal State with Unique Identifiers

Input assumptions:

- `sku = SKU-42`, `quantity = 2` are valid values according to the domain.
- `requestId` is generated uniquely per run, e.g., `it-<UUID>`.
- Migrations have created `orders`, `outbox`, and `order_projection`.
- The Kafka topic `orders.created` already exists or the application creates it on startup.
- The outbox/consumer workers are enabled in the test configuration and are ready.
- No `orders` row exists with the new `requestId`.

Fixtures must not rely on pre-existing data on a developer's machine or data created by a prior test. If the domain requires a customer or inventory, use a dedicated pre-created fixture and record its ID; if an external service is used to check inventory, explicitly document whether that dependency runs for real or is replaced with a stub.

### 4.2. When — Triggering the Flow from the Highest Boundary Under Test

From the test, issue a **real HTTP call** to the application running on a random port:

```text
When: POST /api/orders
Body: {requestId, sku: "SKU-42", quantity: 2}
```

Do not call `OrderService.placeOrder()` directly if the specific goal is to prove HTTP routing, JSON serialization, or web security. Calling the service directly is appropriate when specifically testing service–repository integration.

### 4.3. Then — Linking Evidence with the Same Identifier

Order assertions meaningfully:

1. **API:** returns `201 Created`, response has a valid `id`, `requestId` matches input.
2. **Database:** read back `orders` and confirm `id`, `requestId`, `sku`, and `quantity` match; this observation happens after the HTTP response, when the order creation transaction is expected to have committed.
3. **Asynchronous messaging:** wait for `order_projection` to be created/updated from the `OrderCreated` event with the same `orderId` and `requestId`.
4. **Read API:** call `GET /api/orders/{id}` and confirm the content matches the saved order.

These assertions form a **verifiable causal chain** because the same `requestId` flows throughout; however, if the system has multiple paths that can create a projection, direct evidence from Kafka or trace/correlation IDs is needed to attribute the flow accurately.

### 4.4. Gherkin for the Scenario

```gherkin
Feature: Create order and synchronize projection

  Scenario: Valid order flows through API, DB, Kafka, and consumer
    Given test PostgreSQL and Kafka are ready
    And SKU-42 can be ordered in quantity 2 per fixture
    And no order exists with this test run's requestId
    When the client sends POST /api/orders with requestId, SKU-42, quantity 2
    Then the API returns 201 with orderId and matching requestId
    And the orders table stores the exact requestId, SKU, and quantity
    And the consumer processes OrderCreated and creates the projection for orderId
    And GET /api/orders/{id} returns the order matching the initial data
```

Gherkin helps describe business behavior, but it does not automatically provide DB isolation, Kafka startup, or async waiting. Those belong in the test code and fixtures.

## 5. JUnit 5 + Spring Boot + PostgreSQL/Kafka Testcontainers Example

The following example focuses on **one integration scenario across HTTP → database → Kafka consumer → database**. Assume the application has implemented the endpoints, migrations, topics, outbox relay, and consumer described in section 3. Table names, fields, and response records are an **illustrative contract** and must be adapted to your project; this snippet is not guaranteed to compile standalone without the corresponding application.

The example uses Spring Boot 3.x, JUnit Jupiter, AssertJ, Awaitility, and Testcontainers with PostgreSQL/Kafka modules. The environment must support Docker.

```java
import java.time.Duration;
import java.util.UUID;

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
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@Testcontainers
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderHappyPathIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(DockerImageName.parse("apache/kafka:3.8.0"));

    @DynamicPropertySource
    static void dependencies(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
        registry.add("spring.kafka.bootstrap-servers",
                     kafka::getBootstrapServers);
    }

    // Real HTTP client; base URL points to the application's RANDOM_PORT.
    @Autowired TestRestTemplate http;

    // Reads directly from the same test PostgreSQL, independent of repository cache.
    @Autowired JdbcTemplate jdbc;

    @Test
    void validOrder_flowsThroughHttpDatabaseAndKafkaConsumer() {
        String requestId = "it-" + UUID.randomUUID();

        var command = new CreateOrderRequest(requestId, "SKU-42", 2);

        ResponseEntity<OrderResponse> created =
            http.postForEntity("/api/orders", command, OrderResponse.class);

        // Milestone 1: HTTP boundary.
        assertThat(created.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        OrderResponse body = created.getBody();
        assertThat(body).isNotNull();
        assertThat(body.id()).isNotNull();
        assertThat(body.requestId()).isEqualTo(requestId);

        Long orderId = body.id();

        // Milestone 2: Persisted data, queried via JDBC after HTTP response.
        Long persisted = jdbc.queryForObject(
            """
            SELECT COUNT(*)
            FROM orders
            WHERE id = ?
              AND request_id = ?
              AND sku = ?
              AND quantity = ?
            """,
            Long.class, orderId, requestId, "SKU-42", 2
        );
        assertThat(persisted).isEqualTo(1L);

        // Milestone 3: Async consumer creates projection after reading Kafka.
        await()
            .atMost(Duration.ofSeconds(20))
            .pollInterval(Duration.ofMillis(200))
            .untilAsserted(() -> {
                Long projections = jdbc.queryForObject(
                    """
                    SELECT COUNT(*)
                    FROM order_projection
                    WHERE order_id = ?
                      AND request_id = ?
                    """,
                    Long.class, orderId, requestId
                );
                assertThat(projections).isEqualTo(1L);
            });

        // Milestone 4: API reads back from the system after steps complete.
        ResponseEntity<OrderResponse> loaded = http.getForEntity(
            "/api/orders/{id}", OrderResponse.class, orderId
        );
        assertThat(loaded.getStatusCode()).isEqualTo(HttpStatus.OK);
        assertThat(loaded.getBody()).isNotNull();
        assertThat(loaded.getBody().id()).isEqualTo(orderId);
        assertThat(loaded.getBody().requestId()).isEqualTo(requestId);
    }

    record CreateOrderRequest(
        String requestId, String sku, int quantity
    ) {}

    record OrderResponse(
        Long id, String requestId, String status
    ) {}
}
```

### 5.1. Dependencies Actually Used in the Example

| Dependency | Status in Test | Evidence When Assertions Pass |
|---|---|---|
| HTTP server/controller | **Real**, app runs on `RANDOM_PORT` | Request and response traversed Spring Boot's HTTP transport. |
| Spring service/repository | **Real**, loaded by `@SpringBootTest` | Relevant logic was triggered through the API path. |
| PostgreSQL | **Real engine** in Testcontainers | DB contains a row matching input data after the request. |
| Outbox relay | **Assumed running for real** in test app | When only the consumer builds projection from Kafka, event delivery is verified indirectly; verifying exact topic/key/payload requires another observer. |
| Kafka broker | **Real engine** in Testcontainers | Broker → consumer processing path is verified via the final outcome, per the described architecture. |
| Consumer/projection | **Real** in test app | Final projection data appears and links properly to the order. |
| Other external systems (payment, inventory, shipping) | **Outside the sample scenario** | Must not claim they were verified. |

**Regarding versions:** the package name `org.testcontainers.kafka.KafkaContainer` corresponds to modern Testcontainers versions supporting the `apache/kafka` image. For projects using older Testcontainers, check the compatible Kafka module API; do not arbitrarily change image/package names without verification.

### 5.2. Why Is This Test Better Than Only Checking HTTP 201?

A valid response does not guarantee PostgreSQL has the row, and a valid row does not guarantee the event pipeline produced an outcome. The example strengthens evidence by:

- Using a real HTTP client instead of mocking the controller.
- Querying a real database instead of mocking the repository or only asserting returned objects.
- Waiting for the consumer to create final data via a real broker instead of mocking `publish()`.
- Cross-checking the same `requestId` from API to database and projection.

Still, the test only proves **the happy path ran** under container configuration. It does not automatically prove full distributed-system properties: exactly-once delivery, crash recovery/retry, message ordering under load, TLS, authorization, or production topology.

### 5.3. If You Want to Verify Kafka Records Directly

The projection appearing helps verify the flow produced the expected final side effect, but asserting on the projection **does not explicitly check** the event key, headers, topic, or full JSON payload. When the event contract is the target, add an **independent test consumer** with its own consumer group:

1. Ensure the topic is created and the test consumer has partition assignment **before** triggering `POST`; this avoids missing records due to timing.
2. Send the request with a dedicated `requestId`, and poll records from the right topic within a finite timeout.
3. Assert key, event type, schema version, `orderId`, `requestId`, and business fields.
4. Use a unique group ID and close the consumer in `finally`/try-with-resources to avoid affecting other tests.

Do not assume an independent consumer receives records simply by calling `subscribe()` and immediately sending a request: partition assignment happens asynchronously. If verifying the final outcome suffices for business goals, there is no need to add a Kafka probe to every case.

## 6. Designing Fixtures That Reflect Data Flowing Across Layers

A happy path fixture needs to be **both valid and able to expose mapping errors and data mix-ups**. Use intentionally distinct values:

| Data | Example Value | Verification Purpose |
|---|---|---|
| `requestId` | `it-<UUID>` | Correlate request, order, and event; avoid collisions in parallel tests. |
| `sku` | `SKU-42` | Detect dropped or incorrectly mapped fields. |
| `quantity` | `2` | Verify numeric type, business mapping, and database persistence. |
| `orderId` | Generated by database/application | Ensure lookups use the real returned identifier. |
| `eventId` | UUID generated by publisher if architecture supports it | Verify tracing, duplicate handling, and consumer idempotency in additional tests. |

If you need to prove multiple line items, create a fixture with two SKUs and different quantities, and verify totals/items according to business rules. Do not over-expand fixtures for a basic path test; unrelated data makes failures harder to diagnose and cleanup complex.

**Each assertion should cross-check values across two different boundaries**: `requestId` in JSON vs. DB row; `orderId` in `orders` row vs. projection; `quantity` from request vs. persisted value. Assertions like “row count greater than 0” can easily pass due to stale data or rows created by other tests.

### Technique for Pinpointing Causes of Wrong Data

When a field mutates between request and database, identify which transformation step introduced the bug:

```text
JSON request (SKU-42, quantity=2)
    ↓ JSON deserialization + validation
CreateOrderRequest (SKU-42, 2)
    ↓ controller/service mapping
Order entity (SKU-42, 2)
    ↓ JPA mapping + transaction
orders row (SKU-42, 2)
    ↓ event mapping + serialization
OrderCreated (SKU-42, 2)
    ↓ consumer mapping
order_projection row (SKU-42, 2)
```

You do not need to access internal entities directly inside HTTP tests; that is a debugging aid when outcomes mismatch. Tests should protect **behavior and contracts at boundaries**, allowing implementation refactoring without rewriting all tests.

## 7. Transactions, Commits, and Consistency When the Happy Path Involves Messaging

### 7.1. Synchronous Success Does Not Mean Asynchronous Success

When the API returns HTTP `201`, the order creation transaction may have committed while the event has not yet been published, or the event may be in Kafka while the consumer has not yet updated the projection. Therefore, tests must clearly separate:

- **Synchronous point:** API returns response; verify the order exists in the DB.
- **Asynchronous endpoint:** consumer has applied the event; wait for the projection conditionally with a deadline.
- **Time bounds:** if the projection does not appear within 20 seconds, the test fails and provides logs; the timeout is a test policy, not proof that the system guarantees a 20-second SLA.

### 7.2. Why Not Put `@Transactional` on HTTP Tests?

`@Transactional` on a test method typically opens a transaction on the **JUnit thread**, whereas HTTP requests are handled by a **server thread**. The server-side transaction does not participate in the test's transaction. Rolling back when the test ends **does not delete** rows the server committed.

The right approach for HTTP + Kafka scenarios is a dedicated test database/schema, unique IDs, and ID-based state cleanup or container teardown after the suite. If multiple tests share the same database, clean up after the consumer finishes; also isolate topics/groups so messages from other tests do not cause late side effects.

### 7.3. Why Choose Transactional Outbox?

If a service writes an order to PostgreSQL and then publishes to Kafka outside the DB transaction, the following can happen:

1. DB commit succeeds.
2. Process crashes before publishing.
3. Order exists without an event.

Transactional outbox writes **the order and outbox record in the same DB transaction**; the relay publishes after commit. This reduces the risk of “order written but publish intent lost,” though duplicates can still occur on retry. Consumers must handle idempotency when required.

**Limit of happy path:** a single passing happy path test does not prove the outbox never loses events under crash/restart or that the consumer handles duplicates correctly. Separate failure and recovery tests are needed to check retries/DLQ and duplicate events on a real broker.

### 7.4. Waiting on Conditions Properly

For asynchronous consumers, avoid:

```java
Thread.sleep(5000);
assertThat(projectionRepository.findByOrderId(orderId)).isPresent();
```

`Thread.sleep` always waits a full five seconds, yet may still not be enough when CI is slow. Replace with:

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        assertThat(projectionRepository.findByOrderId(orderId))
            .isPresent();
    });
```

The snippet illustrates Awaitility with a hypothetical application repository. The test proceeds immediately once the condition becomes true and fails with a clear deadline if unmet. Choose timeouts based on test system characteristics and measured CI latency rather than increasing them endlessly to mask consumer or fixture bugs.

## 8. When to Use MockMvc, Direct Bean Calls, or Real HTTP?

All three forms are useful but provide different levels of coverage:

| Approach | Entry Point | What Is Verified | What Is Not Verified |
|---|---|---|---|
| Calling `OrderService` directly with real repository | Java method | Service logic, same-thread transaction, JPA/PostgreSQL | HTTP routing, JSON contract, security filters on HTTP server. |
| `MockMvc` + real Spring MVC | Simulated in-process request | Controller mapping, validation, HTTP status/body logic, service/DB if unmocked | TCP socket, real HTTP port, proxy/TLS. |
| `@SpringBootTest(RANDOM_PORT)` + HTTP client | Real HTTP socket | HTTP transport to embedded server, controller, service, and enabled real dependencies | Production external network/proxy/TLS if test runs only on localhost. |

When a lesson targets the **API → service → database data path**, `RANDOM_PORT` is the intuitive choice. When fast isolation of persistence bugs is needed, a dedicated service–repository test is often more effective. Combining multiple test levels protects the happy path without turning every assertion into a slow multi-service scenario.

## 9. Testing External Dependencies Without Skewing Scope

A real order may need to call payment, inventory, or shipping providers. For CI integration tests:

- **If the risk is HTTP interaction:** use an HTTP stub server like WireMock while keeping the real HTTP client; verify request JSON, path, headers, response parsing, and happy path.
- **If the risk is compatibility between two self-managed services:** run both services in the test/container environment with dedicated data.
- **If the risk is partner contract compliance:** add consumer-driven contract tests or a few smoke tests against a provider sandbox when appropriate.

For instance, a test using WireMock for payment alongside real PostgreSQL and Kafka **cannot** conclude that the real payment provider approved the transaction. Document a dependency table:

```text
REAL: Application HTTP server, OrderService, PostgreSQL, Kafka, consumer.
REPLACED: Payment API simulated via WireMock on a local port.
NOT TESTED: Production payment provider, public network, production TLS.
EVIDENCE: Order is saved and event published when the HTTP stub returns APPROVED.
```

If the payment path itself needs verification, write a dedicated provider/sandbox test; do not use the same “end-to-end happy path” to imply all boundaries are real.

## 10. Design Mistakes That Make Happy Paths Pass Falsely

### 10.1. Mocking the Very Component Being Integrated

If a test mocks `OrderRepository` when the goal is order persistence, a green result does not verify schema, SQL, constraints, or transactions. Keep the component carrying the risk real.

### 10.2. Asserting Only Returned Objects

An entity with an application-assigned ID or one held in the persistence context can look right before commit. For HTTP APIs, query the DB after the response to observe persisted rows; if testing transaction commit, do not rely on default same-thread test rollback.

### 10.3. Using Stale Data and Uncorrelated Assertions

`assertThat(count).isGreaterThan(0)` can pass due to rows left over from a prior test. Use a unique `requestId`, filter for the exact row, and verify critical fields.

### 10.4. Using `Thread.sleep` or Unbounded Deadlines

Fixed waits make tests both slow and flaky. Wait conditionally via Awaitility with a finite bound; on timeout, collect topic info, consumer groups, container logs, and correlation IDs to locate the broken boundary.

### 10.5. Only Verifying Mock `publish` Calls

`verify(eventPublisher).publish(...)` verifies interaction with a mock, not that a real message traversed Kafka. To protect Kafka and consumers, use a real broker and observe records or consumer-updated state.

### 10.6. Not Controlling Listener Readiness

The API may return `201` before the consumer finishes subscribing. If the test uses a custom test consumer to observe a topic, wait for partition assignment before sending POST. If using the application's consumer, ensure listeners/containers are ready and topics exist; do not mask startup delays with large sleeps.

### 10.7. Mismatched Container and Spring Context Lifecycles

Spring TestContext may cache contexts across test classes while per-class Testcontainers have already stopped. When a cached context holds datasource/broker addresses from a stopped container, subsequent tests can fail intermittently. Use a consistent class-level or suite-level lifecycle strategy and avoid sharing contexts across stopped containers.

### 10.8. Running Tests in Parallel Sharing the Same Topic/Group

Another consumer may consume the message, one test may observe another's projection, or records may arrive late after cleanup. Use unique `requestId` values, isolated groups/topics when necessary, and clear parallel execution policies; do not assume Kafka isolates automatically per test method.

## 11. Stable Happy Path Testing in CI

A reliable happy path suite should meet these criteria:

| Aspect | Practice |
|---|---|
| Provisioning | Runner has Docker/Testcontainers; dependencies start before Spring context creation, readiness confirmed. |
| Connection config | Fetch JDBC URL and Kafka bootstrap servers dynamically from containers; app HTTP uses a random port. |
| Schema | Run real migrations on the same DB engine the system uses; do not silently fall back to H2 when PostgreSQL is the target. |
| Fixtures | Minimal, valid data, unique IDs; seed missing business preconditions. |
| Isolation | Separate DB/schema or data keys; independent topics/groups as needed to avoid order dependency. |
| Transactions | Distinguish JUnit, HTTP server, and Kafka consumer transactions; explicit cleanup for committed records. |
| Async | Use Awaitility and measurable deadlines; create topics and await consumer readiness, no arbitrary sleeps. |
| Observability | Retain `requestId`/`orderId`/`eventId`, assertion failures, app logs, container/broker logs, and relevant DB queries. |
| Speed | Keep a small number of flows crossing many dependencies; test smaller branches at narrower scopes to optimize the pipeline. |

**Sensible layering strategy:** one scenario across HTTP–DB–Kafka protects the most critical data path, several service–DB integration tests cover business variants, and dedicated HTTP client/broker tests verify detailed contracts. Choose breadth by risk instead of cramming every branch into a single test.

## 12. Practice Exercise: Building a Happy Path Scenario Set for an Ordering Service

**System:** `OrdersController` accepts POST; `OrderService` writes `orders` and `outbox`; relay publishes `OrderCreated` to Kafka; consumer updates `order_projection`; `GET /api/orders/{id}` allows read-back.

### Task 1 — Design Three Scenarios

Describe Given–When–Then and observation points for these cases:

1. **HP-01 — Basic order creation:** one valid SKU, quantity 2, verify POST → DB → projection.
2. **HP-02 — Multi-line data preservation:** two order lines with different SKUs/quantities; verify no field mix-ups during persistence and event serialization.
3. **HP-03 — Read after creation:** create an order, call GET by `orderId`, verify response matches committed rows.

For each scenario, distinguish **real components** from **replaced dependencies**, place assertions tied to unique IDs, and design appropriate cleanup.

### Task 2 — Select Minimum Evidence

Fill in the table:

| Scenario | Synchronous Evidence | Asynchronous Evidence | Cases Not Yet Proven |
|---|---|---|---|
| HP-01 | HTTP 201; `orders` row with matching ID/SKU/quantity | Consumer projection matching `orderId` | Crash between commit/publish, duplicate events, heavy load |
| HP-02 | `order_items` rows with expected order/ID/quantity per contract | Message/projection carries each SKU and quantity accurately | Out-of-order/retries and different schema versions |
| HP-03 | GET 200 with data matching persisted order | Optional if only testing sync query | Consumer/broker if scenario does not observe them |

The table is a reference guide; if the API allows unordered items, **do not assert ordering** beyond the contract. When payload accuracy is the goal, observe Kafka records directly or ensure the projection contains all fields needing verification.

### Task 3 — Explain Failures

- **HTTP 201 but no DB row found:** check datasource/schema, transactions, whether the endpoint uses a fake repository; check whether the assertion queried the right database and `requestId`.
- **DB row exists but no projection appears:** check outbox, relay, Kafka topic, consumer group, serializer, and consumer exceptions; confirm data committed and listener is ready.
- **Projection appears with wrong SKU:** compare request, source row, event payload, and consumer mapper; do not blame the DB layer before inspecting data transformation boundaries.
- **Flakes only in CI:** check container/topic startup time, context lifecycle, data contention, and deadlines; use logs with correlation IDs to pinpoint.

## 13. Happy Path Scenario Review Checklist

- [ ] Business success has clear criteria: HTTP response, records, or final state.
- [ ] Data map lists entry point, components, and critical boundaries.
- [ ] Dependencies required for the goal run for real; mocks/stubs are disclosed alongside evidence limits.
- [ ] Fixtures are valid, independently created, and use unique IDs per test run.
- [ ] HTTP boundary assertions check status, ID, and required content.
- [ ] DB assertions read data after the operation finishes, tied to the right ID and key fields.
- [ ] When messaging exists, real broker/consumer are verified via records or final side effects; async conditions have explicit timeouts.
- [ ] Every outcome is correlated via `requestId`/`orderId`/`eventId` or equivalent business link.
- [ ] Transaction and cleanup handling distinguishes JUnit thread, HTTP server, and async consumer.
- [ ] Goals and limits of passing tests are stated honestly; error/retry cases are delegated to separate tests.
- [ ] Tests can run standalone, within the suite, and in CI without order or stale data dependencies.

### Self-Check Questions

**1. Is HTTP 201 enough to prove PostgreSQL saved the right data?** No; you must observe the committed row in the right database and compare fields from the request.

**2. Why do Kafka consumer tests need condition-based waiting?** Because asynchronous processing has variable latency; immediate assertions can run before the consumer, while fixed sleeps are unreliable.

**3. Can a mocked publisher represent a happy path through a real broker?** No. It only verifies a mock call, not serialization, the broker, or the consumer.

**4. Why use a unique `requestId` and preserve it across layers?** To link evidence from API, DB, and event/projection, avoid stale data, and detect mapping errors.

**5. Does one successful HTTP–DB–Kafka test prove the system survives crashes and duplicate events?** No. That is a happy path under test conditions; recovery, retries, idempotency, and fault injection require separate tests.

**Conclusion:** Good integration happy path design starts from the **real data path**, chooses a valuable business flow, identifies which boundaries must run for real, and places assertions at observable points. Combining real HTTP, service/repository, PostgreSQL, Kafka/consumer with proper fixtures, transactions, and asynchronous waiting yields concrete, CI-reproducible evidence with clear boundaries.
