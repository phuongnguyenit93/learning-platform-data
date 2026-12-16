# Components, Modules, Systems, and Integration Boundaries

> **Chapter:** Integration Overview  
> **Scope:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — designing integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies; practicing with JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable CI execution.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **component**, **module**, **system**, and **integration boundary** in a real-world application.
2. Read architecture diagrams to identify where data, protocol, state, and failure contracts arise that need testing.
3. Choose an integration test scope sufficient to verify a real interaction without turning every test into an end-to-end test.
4. Design a Spring Boot ↔ PostgreSQL integration example and identify what needs separate testing when adding Kafka or external HTTP services.
5. Recognize risks involving transactions, shared data, asynchrony, and CI environments.

## 1. Four Concepts to Keep Distinct

These terms describe architecture at **different levels of abstraction**. They do not automatically dictate the test type: a single component may contain multiple modules; a single system may consist of multiple independently deployed services; an integration boundary can even appear within the same process.

| Concept | Identifying Question | Example in an Ordering App | What to Observe When Testing |
|---|---|---|---|
| **Component** | What unit has a relatively clear responsibility and interface? | `OrderService`, `InventoryGateway`, `OutboxPublisher` | Exchanged values, side effects, invocation rules, and errors crossing the interface |
| **Module** | Which classes/components are grouped together by a capability or dependency convention? | The `ordering` module containing ordering API, domain, and repository | Inter-module contracts; whether one module uses another module's API properly |
| **System** | Which set of collaborating units fulfills a business goal and has an operational boundary? | The ordering system comprising API, database, and publisher; collaborating with the notification system | Business flows spanning components, processes, and resources |
| **Integration boundary** | Where do two sides exchange data, control, or state across a contract? | API ↔ service, application ↔ PostgreSQL, publisher ↔ Kafka, consumer ↔ HTTP provider | Contract compatibility, data mapping, timing, failures, retries, and consistency |

### Component Does Not Equal Microservice

`OrderService` is a component even though it is just a class running inside a Spring Boot application. A microservice is a **deployment/operational unit** that can contain dozens of components and modules. Conversely, a Java library can also act as a component consumed through a public interface.

### Modules Do Not Necessarily Have a Network Boundary

The `ordering` module calling the `inventory` module through a Java interface inside the same JVM is still an interaction between two modules. It differs from an HTTP call: there is no serialization or network timeout, yet contract mismatches in data semantics, exceptions, or transactions can still occur.

### System Depends on Perspective

To the ordering development team, PostgreSQL and Kafka may belong to the system's **operational environment**, while an email delivery service is an external system. On an enterprise-wide diagram, ordering and notification are two subsystems. Explicitly state the **scope under consideration** before claiming "full-system testing."

## 2. Where Do Integration Boundaries Appear?

Consider the flow: a customer creates an order via a REST API; the service writes the order and an event to PostgreSQL; a publisher pushes the event to Kafka; the notification system's consumer calls an email provider.

```mermaid
flowchart LR
    Client[Customer] -->|HTTP/JSON| API[Orders API]
    subgraph Ordering[Ordering System]
        API -->|Method call| S[OrderService]
        S -->|JDBC/JPA| DB[(PostgreSQL: orders)]
        S -->|Same DB transaction| OB[(PostgreSQL: outbox)]
        OB -->|Poll pending events| Pub[OutboxPublisher]
    end
    Pub -->|Producer / topic orders.created| K[(Kafka)]
    K -->|Consumer| Notify[NotificationService]
    Notify -->|HTTPS| Email[Email provider]
```

In this diagram, there are at least six points to examine:

| Boundary | Key Contract | Typical Risks | Valuable Test Evidence |
|---|---|---|---|
| Client → Orders API | HTTP method, URL, JSON schema, validation, status codes | `400` returned as `500`; fields silently ignored | Actual response and persisted state match the request |
| API → `OrderService` | DTO → domain, business rules, exceptions | Wrong quantity mapping, exceptions swallowed | Flow through the web layer to real logic creates the right order |
| Service → PostgreSQL | Schema, data types, constraints, foreign keys, transactions | Wrong column type stored, missing migration, unexpected rollback | Query real data and verify constraints are enforced |
| Service → outbox | Order and event written in the same transaction | Order exists without event, or event exists for a rolled-back order | Successful commit produces both rows; failure leaves no partial record |
| Publisher → Kafka → Consumer | Topic, key, serialization, schema, acknowledgment, retry | Consumer misreads payload, duplicate messages, out-of-order delivery | Real consumer receives the event and produces expected effects, including under retries |
| Consumer → Email provider | HTTPS, authentication, timeout, response, rate limit | Mishandling `429`/`5xx`, duplicate sends | Request matches contract; controlled reaction to failures |

**Core rule:** a boundary is **where two sides must agree on a contract**, not merely a connecting arrow on a diagram. Crossing a network or process boundary introduces factors such as serialization, latency, transient failures, and eventual consistency. Crossing a storage boundary introduces schemas, constraints, isolation, and commit/rollback.

### Distinguishing Three Often-Confused Boundary Types

- **Source-code boundary:** package/module/interface. Integration testing between two modules verifies how they collaborate, but does not prove that the network or database works.
- **Process/deployment boundary:** REST, gRPC, broker, RPC. Here connections, serialization, versioning, timeouts, and retries come into play.
- **Data-ownership boundary:** one service writes its own data; another accesses it via API/events. Tests should not rely on reading an external system's private database directly unless that is a supported contract.

A real-world flow usually crosses **multiple** boundary types. When writing a test, state clearly which boundaries are real and which are replaced by test doubles.

## 3. Scoping an Integration Test

A trustworthy integration test needs **at least one real interaction between the units** under test. "Real" here means the relevant interface or infrastructure executes using the actual mechanism used in production, rather than merely configuring a mock to return preset values.

For example:

| Test | Real Components/Infrastructure | Proven Boundary | Not Yet Proven |
|---|---|---|---|
| Calling `OrderService` with a mocked `OrderRepository` | Service | Logic inside service, assumptions about repository | JPA mapping, SQL, schema, transaction |
| `@DataJpaTest` + PostgreSQL Testcontainers | JPA/repository + real PostgreSQL | Repository ↔ database | REST mapping, full order creation flow |
| `@SpringBootTest` + HTTP test client + PostgreSQL Testcontainers | API, service, repository, PostgreSQL | HTTP → application → persistence | Kafka and email if not participating in the test |
| Spring Boot + Kafka Testcontainers + real consumer | Producer, broker, consumer | Publish/subscribe, serialization, listener | External provider if stubbed |
| Running across multiple deployed services | Multiple processes and resources | Cross-service contracts and coordination | Does not automatically cover every failure or production configuration |

**Unit, integration, contract, and end-to-end (E2E) tests** answer different questions. Unit tests focus on a single unit of logic. Integration tests verify collaboration at chosen boundaries. Contract tests focus on promises between provider and consumer (each side can be verified independently). E2E tests verify user journeys across the system. They complement one another; annotation names alone do not strictly dictate the test type.

### Choosing Boundaries by Risk

For each interaction, ask:

1. **Where does the data travel?** JSON, DTO, entity, SQL row, Avro/JSON event?
2. **Who owns the contract?** Provider, consumer, or shared schema/database?
3. **What easily breaks during integration?** Versions, configuration, transactions, mapping, timeouts, retries, idempotency?
4. **What is the observable evidence?** HTTP response, database row, consumed event, outbound request to provider?
5. **What needs to stay real?** For example, use real PostgreSQL to catch SQL dialect bugs; use a controlled HTTP stub to simulate `503` from an email provider.

You do not need to boot every dependency in every test. Full-flow tests tend to be slow and hard to diagnose; testing boundary by boundary with real resources helps localize bugs, followed by a small number of cross-system tests to verify overall coordination.

## 4. Example: HTTP → Spring Boot → Real PostgreSQL

Suppose the application exposes `POST /orders`, returns `201 Created` with an `id` field, stores the order in `orders`, and stores an `OrderCreated` event in `outbox_events`. Business requirement: **the order and the event must be written within the same transaction**.

The test below is an **illustrative template to adapt to your actual API/schema**, not standalone code that runs without a matching application, migrations, and dependencies.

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
class OrderApiIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void creatingOrder_persistsOrderAndOutboxEvent() {
        String customerId = UUID.randomUUID().toString();
        var request = Map.of(
            "customerId", customerId,
            "sku", "book-001",
            "quantity", 2
        );

        ResponseEntity<JsonNode> response =
            http.postForEntity("/orders", request, JsonNode.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        UUID orderId = UUID.fromString(response.getBody().path("id").asText());

        Integer orders = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE id = ? AND customer_id = ?",
            Integer.class, orderId, customerId
        );
        Integer events = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events " +
            "WHERE aggregate_id = ? AND event_type = 'OrderCreated'",
            Integer.class, orderId
        );

        assertThat(orders).isEqualTo(1);
        assertThat(events).isEqualTo(1);
    }
}
```

### What Does This Test Actually Verify?

- `TestRestTemplate` sends HTTP requests to the application running on a **random port**: the web layer, validation, and mapping execute for real.
- Spring TestContext creates the application context and connects to PostgreSQL started by **Testcontainers**; the application's migrations must be applied to the test database.
- `JdbcTemplate` queries verify the **persisted effect**, not just the response. Because the request goes over HTTP, handler code runs outside the test method's transaction, allowing the test to observe committed data.
- Both assertions check the success state. To prove **atomicity on failure**, add a scenario that forces the outbox write to fail and verify that the order is **not** committed; seeing two rows on success alone is not enough to prove rollback.

**Intentional limitation:** the example does not start Kafka, the publisher, or the consumer. It proves writing the outbox together with the order; it does **not** prove the event was published to the broker or an email was sent. If `aggregate_id` or `id` is not a UUID in your real schema, adjust the type and SQL query accordingly.

### Testing the Transaction Failure Path

A meaningful scenario causes the outbox write to fail **inside the same business transaction** (for example, a constraint violation via a controlled fixture). Send the order creation request and verify:

1. The API responds with an error per contract; do not assume every error must return the same HTTP status.
2. No `orders` record belongs to that request.
3. No corresponding outbox record exists.

Do not inject a failure *after* the transaction has already committed and expect rollback to delete the order; where the failure occurs determines the valid outcome. If the workflow uses a saga/eventual consistency instead of a single transaction, test **compensating behavior** or the appropriate intermediate state, rather than enforcing atomicity across the database and broker.

## 5. Extending the Boundary to Messaging and External Services

### Kafka: Asynchrony Changes Success Criteria

Suppose `OutboxPublisher` reads `outbox_events`, publishes `OrderCreated` to topic `orders.created`, and `NotificationService` consumes the event. A complete integration test for this segment can use **Kafka Testcontainers**, a real producer/publisher, and a real listener.

Typical verification sequence:

1. Prepare a fresh `orderId` and its corresponding outbox event.
2. Trigger the real publisher; use a real Kafka broker inside a container.
3. **Wait with a bounded timeout** until the consumer writes a processing record or produces an observable effect. Use a polling utility like Awaitility, not a fixed `Thread.sleep`.
4. Verify `key`, `eventType`, `schemaVersion`, `orderId`, and business fields at the consumer; simply checking "the topic has a message" is not enough if the goal is proper consumer processing.
5. Redeliver the same `eventId` and check **idempotent** behavior (for instance, only one notification record), matching the design's delivery guarantees.

Illustrative asynchronous assertion example:

```java
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    assertThat(notificationRepository.countByOrderId(orderId)).isEqualTo(1);
});
```

The snippet assumes the test has started Kafka, the publisher, the consumer, and the real repository; `await()` comes from Awaitility. `15` seconds is an **example test timeout** to calibrate from CI observations, not a production SLA. The test must fail if the condition is not met within that bound.

In systems accepting *at-least-once delivery*, messages can be delivered more than once. Do not assume "each event is received exactly once." Verify how the application uses `eventId`/unique constraints or a processed-events table to avoid duplicate side effects; if ordering matters, consider partition keys and the actual ordering contract.

### HTTP Provider: Deciding Where to Use Real vs. Simulated

For external email/payment services, regular CI tests should use a **controlled HTTP stub server** such as WireMock to exercise the real HTTP client (URL, headers, body, timeout, response parsing) while deliberately returning `200`, `400`, `429`, `503`, or network timeouts. Separate tests can target the provider's sandbox to confirm real compatibility; sandboxes can be slow, unstable, or rate-limited.

Key point: if you mock the `EmailGateway.send()` method directly, you do **not** test serialization, HTTP headers, timeouts, and retries in the adapter layer. Using an HTTP stub tests adapter ↔ HTTP protocol, yet **does not prove** the real provider obeys the contract. Consumer-driven contract tests or a handful of sandbox tests can close that risk gap.

## 6. Designing Test Data, Transactions, and Isolation

### Fixtures Must Be Sufficient and Identifiable

A good fixture represents the minimal state required for the scenario: valid customer, orderable SKU, corresponding inventory data. Names and IDs should clearly distinguish each test; extraneous data creates hidden coupling and makes failures harder to understand.

| Technique | When Appropriate | What to Watch Out For |
|---|---|---|
| Unique ID per test (`UUID`) | Tests writing data, running in parallel | Queries/assertions must filter by the test's own ID |
| Dedicated database/container per test group | Need isolation of schema, migrations, constraints | Startup cost and Spring context reuse |
| SQL fixtures or repository setup | Need a consistent data graph | Keep fixtures independent, explicit about constraints and insert order |
| Controlled cleanup | Reusing a database across multiple tests | Avoid global `TRUNCATE` when tests run in parallel |
| Test transaction rollback | Repository/service calls **in the same test transaction** | Do not assume it rolls back HTTP requests running in another thread/transaction |

In Spring TestContext, `@Transactional` on a test method usually creates a **test-managed transaction** and rolls it back automatically after the test. This is helpful for many repository tests. However, with `@SpringBootTest(webEnvironment = RANDOM_PORT)`, the HTTP request runs through the server on another thread; the server-side transaction usually commits independently, so the test thread's rollback **cannot clean up committed data**. Use isolated data or an appropriate cleanup mechanism.

**Isolation is not only about the database:** Kafka topics, consumer groups, message keys, mock HTTP ports, caches, Redis namespaces, and environment resources can also leak state. Pick distinct identifiers per test/suite or manage resource lifecycles explicitly.

### Spring Context and Container Lifecycle

Spring TestContext can cache the application context across test classes; JUnit `static @Container` instances typically stop when the test class finishes. If a cached context still holds a URL/connection to a stopped container and is reused by another class, the next test can fail unpredictably. Choose a consistent lifecycle strategy: a container scoped to the context/suite, or allow the context to close when the container lifecycle ends. Avoid sprinkling `@DirtiesContext` on every test indiscriminately because context re-initialization is expensive.

## 7. Signs of an Unreliable Integration Test

| Symptom | Common Cause | How to Address |
|---|---|---|
| Passes locally, fails intermittently in CI | Race conditions, timing, shared state | Wait on conditions with timeouts; isolate IDs/resources; emit useful logs |
| H2 passes, production PostgreSQL fails | Differences in SQL dialect, JSONB, locks, and constraints | Use the same database engine via Testcontainers for critical persistence boundaries |
| HTTP returns `201` yet expected data is missing | Only asserting status, ignoring side effects | Verify database state or contract-observable effects |
| "Kafka test" only verifies mocked `send()` | Never goes through broker/serializer | Use a real broker when Kafka communication is the target |
| Duplicate orders or repeated notifications in tests | Non-idempotent retries, colliding test data | Use event IDs, constraints, and test message redelivery |
| Test reads records from another test | Shared data/topics, missing correlation | Dedicated fixtures; filter by `orderId`/`eventId`, dedicated consumer groups when needed |
| Tests run very slowly | Restarting every context/container | Reuse resources within safe scopes, tier tests by boundary |

### Keeping Tests Stable in CI

Testcontainers requires an environment with a compatible container runtime and adequate resources. Pin image versions deliberately; configure appropriate health/readiness checks; ensure migrations complete before assertions run. On failure, retain application logs, PostgreSQL/broker logs, and correlation IDs for diagnosis. Do not rely on hardcoded ports, test execution order, the system clock, or uncontrolled Internet access.

Run an integration test suite on pull requests for critical boundaries, and optionally separate heavier multi-service tests into a dedicated pipeline. Split based on **cost and verification value**, not merely by annotation.

## 8. Boundary Design Exercise

**Context:** An API receives an order request, calls an inventory-checking module in the same JVM, saves to PostgreSQL, writes an outbox record, publishes to Kafka, and is consumed by the shipping system.

**Task A — Draw the integration map:** mark the components/modules/systems and the five most critical boundaries. For each boundary, note the contract and one integration bug that pure-mock unit tests might miss.

**Task B — Choose three high-value tests:**

1. Repository test using PostgreSQL Testcontainers: verify the constraint forbidding duplicate business order codes.
2. HTTP → service → PostgreSQL test: verify both the order and outbox rows after `201`; add a failure path to verify rollback.
3. Publisher → Kafka → consumer test: verify payload, side effects, and idempotency when replaying `eventId`.

For each test, specify the **real parts**, **stubbed/mocked parts**, **PASS evidence**, **pre-created fixture data**, and **isolation strategy**. Explain why mocking the HTTP provider in test 3 is acceptable when Kafka is the target under test, and which test is needed to verify the HTTP adapter separately.

**Task C — Diagnosis:** a test annotated with `@Transactional` calls `POST /orders` via `TestRestTemplate`. After the test finishes, the row remains in the database. Explain the thread/transaction boundary involved and propose a proper data-isolation approach for CI.

## 9. Checklist Before Calling an Integration Test Ready

- [ ] Specified the boundary and contract to verify.
- [ ] Explicitly stated which dependencies are real, which are stubbed/mocked, and the limits of the evidence.
- [ ] Verified **observable outcomes**, not merely method call counts.
- [ ] Included at least one negative/failure scenario for high-risk boundaries.
- [ ] If transactions are involved: identified commit points, rollback behavior, and request threads.
- [ ] If asynchronous: bounded waits, correlation IDs, retries, and idempotency handled appropriately.
- [ ] Fixtures and resources are independent enough for repeated or parallel runs.
- [ ] Test runs in CI with controlled images, schemas, configuration, and logs.

**Takeaway:** an integration test's value lies in producing evidence that **a contract across a specific boundary works under near-realistic conditions**. When scope is described accurately, test results tell you what has been verified and where testing is still needed.
