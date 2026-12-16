# Connectivity Smoke Tests and Behavioral Integration Tests

## 1. Why Separate Connectivity Checks from Behavioral Checks?

In a Spring Boot system with an API, services, PostgreSQL, Kafka, and external HTTP services, the application booting cleanly **does not prove** a business workflow runs properly. For instance, the app might connect to PostgreSQL yet miss writing an outbox record; it might connect to Kafka yet publish to the wrong topic or have a consumer read the wrong schema.

An effective integration testing strategy separates two questions:

- **Connectivity smoke test:** “Are the required components and connection paths available and usable by the application at a minimal level?”
- **Behavioral integration test:** “When components actually collaborate, do the data, transactions, events, and side effects match the business contract?”

The two groups complement each other. Smoke tests quickly catch configuration and infrastructure issues; behavioral integration tests catch *coordination* bugs that connectivity checks cannot see. This lesson belongs to the **Integration Strategy** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, aimed at verifying real interactions across API, service, database, messaging, and external dependencies with JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable CI execution.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish smoke tests, behavioral integration tests, unit tests, and end-to-end tests by **verification objective**, not solely by framework used.
2. Build a small, fast, time-bounded smoke suite reflecting real connection paths from the application to dependencies.
3. Design integration tests that assert **business invariants**, commits/rollbacks, schemas, mappings, messages, and failure behavior.
4. Select real dependencies, containers, or stubs appropriate to the boundary under test.
5. Tier tests in CI so failures are meaningful, data stays independent, and results remain stable.

## 2. Definitions and Boundaries

| Criterion | Connectivity Smoke Test | Behavioral Integration Test |
| --- | --- | --- |
| Core question | Are we connected and able to execute a minimal operation? | Do collaborating components produce the right state and outcomes? |
| Typical scope | Spring context startup; simple datasource query; broker metadata; HTTP health/handshake | HTTP → service → DB; order + outbox tx; publisher → Kafka; consumer → HTTP API |
| Data | None or tiny, easily reversible probe data | Business-meaningful fixtures, valid and invalid inputs |
| Assertions | Connection works, auth succeeds, minimal result has expected shape | Responses, DB rows, messages, transaction boundaries, side effects, and error scenarios |
| Desired cost | Very short, few operations, early failure | More resource-intensive due to multiple layers and possible async waits |
| Defects caught | Wrong URL, DNS, port, cert, credentials, missing broker, failed DB connection | Bad SQL/mapping, non-atomic writes, bad event payload, duplicate handling, faulty retry or rollback |
| What it **cannot** prove | Business behavior executes properly | Production readiness at all times or stability of all external services |

**The distinction is what is proven, not the test label.** A check using PostgreSQL Testcontainers to run `SELECT 1` is a smoke test; using that same PostgreSQL to verify `POST /orders` produces the expected order and outbox event is a behavioral integration test. An API returning `200 OK` from `/actuator/health` can serve as a smoke check if the health indicator genuinely probes the relevant dependencies; it does not replace business verification.

### Compared to Unit Tests and End-to-End Tests

- **Unit test** isolates a unit of logic—for example calculating an order total—using stubs/mocks for the database. It answers questions about internal algorithms or rules.
- **Integration smoke test** picks a small connection path to test config/infrastructure—for example Spring `JdbcTemplate` running a simple SQL query over the real datasource.
- **Behavioral integration test** verifies a contract when two or more components truly interact—for example an HTTP request creating data, committing a transaction, and writing the matching outbox row.
- **End-to-end test** traverses a user journey close to a real deployed environment, potentially spanning UI and multiple services. Broad scope makes pinpointing root causes harder on failure.

Smoke tests can run post-deployment to check environment readiness; CI smoke tests usually use test-dedicated dependencies or local containers. Do not have CI routinely write data to production services.

## 3. Running Example: Order Placement and Notification

Suppose a system receives `POST /orders` with `customerId`, `items`, and an `Idempotency-Key` header. The service fetches product prices from PostgreSQL, computes totals, and writes `orders` and `outbox_events` in the same transaction. After commit, a publisher sends `OrderCreated` to Kafka; a consumer receives the message and calls an Email API.

```mermaid
flowchart LR
    Client["HTTP Client"] --> API["Order API"]
    API --> S["OrderService"]
    S --> DB[("PostgreSQL: products, orders")]
    S --> OB[("PostgreSQL: outbox_events")]
    OB --> P["Outbox Publisher"]
    P --> K[("Kafka: order-created")]
    K --> N["Notification Consumer"]
    N --> E["Email API / HTTP Stub"]
```

This system can be checked at two depths:

| Boundary | Connectivity Smoke Test | Behavioral Integration Test |
| --- | --- | --- |
| Spring context → PostgreSQL | App creates datasource; `SELECT 1` returns `1` | API creates order; reads canonical price; right total; commits `orders` and `outbox_events` |
| Application → Kafka | Kafka client authenticates, fetches broker/topic metadata, or does minimal round-trip on a test topic | Publisher sends `OrderCreated` with right schema/key/topic; consumer reads and processes content |
| Consumer → Email API | HTTP client connects to appropriate test endpoint with test TLS/credentials | Consumer hits right endpoint, headers, body; handles `202`, `429`, `5xx`, and timeouts per contract |
| HTTP Client → Order API | Main app endpoint responds or readiness meets criteria | HTTP status, response body, DB rows, and outbox jointly reflect one order creation |
| DB Transaction | App has test-schema access/write permissions if needed | Outbox write failure rolls back the entire order-creation transaction |

**Why both are needed:** `SELECT 1` still succeeds if the `orders` table lacks a required constraint. Kafka metadata is still readable if the publisher serializes bad JSON. An email health endpoint still returns `200` if the consumer forgets `Idempotency-Key`. Such bugs are only exposed by testing real behavior.

## 4. Designing Smoke Tests with Clear Signals

### 4.1. Pick the Smallest Meaningful Probe

A good smoke test traverses **the exact connection path used by the application**, not merely proving a container is up. Examples:

- **PostgreSQL:** use the Spring-configured `DataSource` or `JdbcTemplate` to run `SELECT 1`; optionally check migrations/schema in a separate test if that is a readiness requirement.
- **Kafka:** use the app’s real producer/admin client config to fetch metadata; if publish/consume permissions must be checked, send a sentinel message on a dedicated topic and clean up/expire per policy rather than writing to business topics.
- **Outbound HTTP:** use the real HTTP client config to call an advertised health/handshake endpoint on a stub or test environment. Check TLS, authentication, and timeouts in the matching environment.
- **Spring ApplicationContext:** check that the context initializes essential beans; **simply running `@SpringBootTest` without invoking dependencies does not necessarily prove connectivity**, since clients may open connections lazily.

Do not turn smoke tests into long business scenarios. Smoke checks should use minimal fixtures, leave no lasting side effects, and quickly isolate which component is broken.

### 4.2. Keep Assertions and Timeouts Focused

Traits of a good database smoke test:

- Connects via the actual datasource config in Spring TestContext.
- Runs a short query capable of catching credential, host, port, or connection errors.
- Asserts the returned value rather than just “no exception.”
- If timed, uses a finite timeout with an error message naming the dependency.

When probing external HTTP, treat `2xx` as passing only when consistent with the endpoint’s contract. `401 Unauthorized` on an authenticated endpoint is a **configuration failure**, even though the server responded. Likewise, `200 OK` from a load balancer does not prove the backend application can process business logic.

### 4.3. What Does Not Belong in Smoke?

There is no need to create an order, publish a real message, wait for a consumer, and send an email just to know PostgreSQL connects. If you define smoke as a minimal business flow, label it clearly as *business smoke* and accept higher cost; do not confuse it with pure connectivity checks.

Smoke tests should also never become performance benchmarks, full-schema scans, large-table queries, or replacements for system monitoring. When a smoke test fails, its root cause should map cleanly to the infrastructure/config layer it checks.

## 5. Designing Behavioral Integration Tests

### 5.1. Start with Business Invariants

For order creation, critical invariants include:

1. A valid order is saved with a total computed from canonical prices in the database, independent of client-supplied prices.
2. `orders` and `outbox_events` commit together; neither persists durably if the other rolls back.
3. The same `Idempotency-Key` within the proper identity scope does not create two orders on retries, if that is the API contract.
4. The `OrderCreated` Kafka message carries the expected `orderId`, `eventId`, and required schema.
5. On transient email API errors, the consumer retries or dead-letters per policy rather than prematurely marking success.
6. When the broker redelivers the same `eventId`, the consumer handles duplicates per contract. Outbox typically provides **at-least-once** delivery; never assume “exactly once” for emails by default.

These invariants must be checked at observable places: **HTTP response**, **post-commit database**, **message broker**, **stub-recorded HTTP requests**, or **durable processing state**.

### 5.2. Choose Real Dependencies and Stubs Properly

Use real components at the boundary under investigation:

| What Must Be Proven | Test Configuration to Choose | Why |
| --- | --- | --- |
| Entity mapping, SQL, unique constraints, transactions | Real PostgreSQL via Testcontainers | H2 or mocked repositories differ from PostgreSQL on constraints, JSON, transactions |
| HTTP endpoint → service → repository | `@SpringBootTest` + real DB; `MockMvc` or random server port | Verifies binding/validation, wiring, and persisted outcomes |
| Publish/consume, serializer, topic, consumer group | Real Kafka via Testcontainers | Mocking `KafkaTemplate` does not verify the broker path |
| HTTP client request building, retries, timeouts | WireMock or equivalent HTTP stub | Inspects URL/headers/body and forces error responses without hitting the Internet |
| Pure monetary calculation | Unit test without containers | Internal logic should be tested fast and localized easily |

If the goal is verifying the real HTTP transport (port, HTTP stack, transport serialization), run the server on `RANDOM_PORT` and use an HTTP client. `MockMvc` traverses the MVC layer without opening an HTTP socket, so describe scope accurately in test names.

### 5.3. Design Tests for Both Happy and Failure Paths

| Scenario | Setup Needed | Behavioral Assertions |
| --- | --- | --- |
| Valid order | Product has valid price and stock | `201`; exactly one order and outbox; accurate amount |
| Missing SKU | Database lacks the SKU | Business error / HTTP 4xx per contract; no order/outbox written |
| Outbox write fails | Inject controlled failure inside same tx | Neither order nor outbox commits |
| Duplicate request | Same idempotency key and payload per contract | No new order created; consistent response returned |
| Kafka temporarily down | Publisher receives no ACK within timeout | Event stays retryable; outbox not lost |
| Broker redelivery | Publish two messages with same `eventId` | No duplicate side effects beyond contract allowance |
| Email API returns `429`/`503` | HTTP stub programmed with errors | Retry/backoff or DLQ per contract; no false success status |
| Email API returns `202` | HTTP stub accepts request | Consumer records “API accepted request” per contract, without claiming inbox delivery |

In asynchronous flows, HTTP `201` proves only that the synchronous part succeeded per contract. Never assert an email was sent right when the request returns if publisher/consumer run independently.

## 6. Hands-On with JUnit, Spring TestContext, and Testcontainers

### 6.1. Shared Environment Setup for Both Test Types

The code below illustrates **the same `PostgreSQLContainer`** backing two assertion levels: a connectivity smoke test and a behavioral business integration test. Assume a Spring Boot app using PostgreSQL, exposing `POST /orders`, with migrations creating:

- `products(sku, price, stock)`
- `orders(id, request_key, total_amount, ...)`
- `outbox_events(id, order_id, event_type, payload, ...)`

In the example, `POST /orders` accepts JSON with `customerId` and `items[]`, header `Idempotency-Key`, and returns `201 Created` after commit; `OrderCreated` carries SKU and order ID. This is an **illustrative contract**; adapt SQL, field names, idempotency mechanisms, and configuration to your real project.

The suite requires compatible dependencies: JUnit Jupiter, Spring Boot Test, Spring JDBC, Testcontainers PostgreSQL/JUnit Jupiter, and PostgreSQL JDBC driver. Migrations run when the test app initializes its context; Docker/container runtime must be available in CI.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "app.outbox.publisher.enabled=false"
)
class OrderIntegrationIT {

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
    JdbcTemplate jdbc;

    @Autowired
    TestRestTemplate http;

    @Test
    void smoke_canReachPostgresqlThroughApplicationDatasource() {
        Integer result = jdbc.queryForObject("SELECT 1", Integer.class);

        assertThat(result).isEqualTo(1);
    }

    @Test
    void integration_createsOrderAndOutboxWithCorrectAmount() {
        String requestKey = "it-" + UUID.randomUUID();
        String sku = "SKU-" + UUID.randomUUID().toString().substring(0, 8);

        // Unique fixture for this test, inside isolated container database.
        jdbc.update(
            "INSERT INTO products(sku, price, stock) VALUES (?, ?, ?)",
            sku, new BigDecimal("149000.00"), 5
        );

        HttpHeaders headers = new HttpHeaders();
        headers.set("Idempotency-Key", requestKey);

        Map<String, Object> request = Map.of(
            "customerId", "C-001",
            "items", List.of(Map.of("sku", sku, "quantity", 2))
        );

        var response = http.exchange(
            "/orders",
            HttpMethod.POST,
            new HttpEntity<>(request, headers),
            String.class
        );

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);

        Long orderCount = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_key = ?",
            Long.class, requestKey
        );
        BigDecimal amount = jdbc.queryForObject(
            "SELECT total_amount FROM orders WHERE request_key = ?",
            BigDecimal.class, requestKey
        );
        Long outboxCount = jdbc.queryForObject(
            """
            SELECT COUNT(*)
            FROM outbox_events e
            JOIN orders o ON o.id = e.order_id
            WHERE o.request_key = ? AND e.event_type = 'OrderCreated'
            """,
            Long.class, requestKey
        );

        assertThat(orderCount).isEqualTo(1L);
        assertThat(amount).isEqualByComparingTo("298000.00");
        assertThat(outboxCount).isEqualTo(1L);
    }
}
```

**Reading the two tests’ results differently:** `smoke_canReachPostgresqlThroughApplicationDatasource` proves Spring could query real PostgreSQL. `integration_createsOrderAndOutboxWithCorrectAmount` exercises the HTTP endpoint, service, mapping, and transaction; it verifies durable results rather than just method calls.

**Important limitations to note:**

- `app.outbox.publisher.enabled=false` is just an example of a *test switch* if supported by the application. The goal is pausing the publisher to test transactions and outbox in isolation. If the publisher stays active and deletes outbox rows after publishing, counting outbox rows can race; adjust scope or check message status in another test.
- The test above verifies the **happy path**, not outbox-failure rollback, idempotency, or Kafka. Those scenarios require separate tests.
- Because the request runs on a `RANDOM_PORT` server thread, `@Transactional` on the test method **does not roll back** the app’s HTTP transaction. Fixtures must be isolated and cleaned up explicitly; here the container and unique request key/SKU prevent collisions, and the container is discarded after the test class.
- Sample data, schemas, and HTTP contracts serve explanation only. Do not copy verbatim without checking migrations and startup config.

### 6.2. Behavioral Checks with Kafka and Outbound HTTP

For publish and consume flows, use Kafka Testcontainers + HTTP stubs in dedicated test suites. Verify in order:

1. **Producer test:** write a real outbox record, run the publisher, receive the Kafka record on the right topic; assert `eventId`, `orderId`, message key, and payload. Kafka metadata smoke checks cannot replace this step.
2. **Consumer test:** send a valid record through real Kafka, verify the HTTP stub receives `POST /emails`, the idempotency header, and JSON body. Program the stub to return `202`, `429`, `503`, and timeouts.
3. **Recovery test:** after a broker outage, the outbox still holds data to retry; replay the same `eventId` and observe duplicate behavior per contract. For external Email APIs, provider-side idempotency or equivalent is needed to curb duplicate side effects.

The JUnit pseudocode below illustrates the **assertion pattern**, where `emailStub` is supplied by a WireMock/HTTP stub fixture:

```java
// Consumer received Kafka record; test waits for HTTP stub to have a request
// matching the sent eventId, without a fixed Thread.sleep.
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    var requests = emailStub.findRequests("/emails", expectedEventId);

    assertThat(requests).hasSize(1);
    assertThat(requests.get(0).header("Idempotency-Key"))
            .isEqualTo(expectedEventId);
    assertThat(requests.get(0).body())
            .contains(expectedOrderId);
});
```

Here `await()` illustrates Awaitility while `emailStub.findRequests(...)` is an illustrative fixture helper, not a built-in WireMock API. Real tests must substitute the appropriate HTTP stub verification call. Wait using a **time-bounded condition**, avoiding `Thread.sleep` since Kafka/consumer scheduling in CI varies.

## 7. Running Strategy in CI

A clear strategy tiers execution timing by **cost and failure cause**:

```mermaid
flowchart TD
    A["Commit / Pull Request"] --> B["Unit tests"]
    B --> C["Smoke: AppContext + container connectivity"]
    C --> D["Integration: HTTP - Service - PostgreSQL"]
    D --> E["Integration: Kafka + HTTP stub"]
    E --> F["Build artifact / eligible for merge"]
    F --> G["Deploy staging"]
    G --> H["Staging environment smoke"]
    H --> I["Critical Integration / E2E scheduled or per release"]
```

| Where Run | Priority Checks | Goal |
| --- | --- | --- |
| Developer local | Unit + local smoke + behavioral tests related to changes | Fast feedback, easy reproduction |
| Every Pull Request | Unit, container smoke, critical integration tests with DB/Kafka/stub | Catch config and integration contract errors pre-merge |
| Post-merge or scheduled | Broader integration suite, retry/replay, boundary data | Catch regressions at complex seams |
| Post-staging deploy | Connectivity smoke with staging dependencies, limited side effects | Verify config/deployment after env changes |
| Pre-release when needed | Critical cross-service business journeys | Raise system-level confidence |

Not every project needs all five stages. Decide based on risk level and acceptable CI duration. For modules with async messaging, run some Kafka behavioral tests automatically on PRs because serialization, consumer-group, or retry bugs will not show up in DB smoke tests.

### Failure Results Must Point to Where to Inspect

| Symptom | Primary Hypothesis | Diagnostic Step |
| --- | --- | --- |
| PostgreSQL smoke fails | Wrong datasource URL, credentials, driver, DB not ready | Check Testcontainers startup, app properties, and connection error |
| Smoke passes yet order creation fails | SQL/migration, validation, business rule, constraint, transaction | Inspect HTTP response, SQL exception, DB rows post-operation |
| Kafka smoke passes yet producer test fails | Topic, publish ACL, serializer, key, or schema | Inspect actual record on test topic and producer errors |
| Producer passes yet consumer test fails | Deserialization, subscription/offset, consumer logic, HTTP client | Check consumer logs, records, HTTP stub requests |
| Fails intermittently only in CI | Shared fixtures, races, fixed waits, consumer group collision, tight timeouts | Re-run in isolation, inspect correlation IDs and commit timing |

This uses layered tests to localize defects. **Passing smoke tests never justify skipping integration tests**, and failing smoke tests do not necessarily mean business logic is wrong; they show the prerequisite connection boundary is not yet ready for further verification.

## 8. Keeping Suites Stable and Reproducible

### Fixtures and Data Isolation

- Build small, meaningful fixtures using **unique IDs/request keys** per test. When running in parallel, never run shared `TRUNCATE` across a shared database while other tests execute.
- Use PostgreSQL Testcontainers with real app migrations to test near-production dialects, constraints, and mappings; pin image versions and keep CI config consistent.
- For Kafka, tag each message with `eventId`/`correlationId`; control topics, consumer groups, offsets, and leftover data. Tests should read only their own records.
- Use HTTP stubs instead of a real email service; script controlled success, timeout, and error responses. Never rely on public Internet or production accounts to run PRs.
- For async actions, await conditions via bounded polling; never assert right after HTTP 201 and never use fixed sleeps.

### Transactions and Side Effects

Calling `repository.save()` does not mean data committed. Tests must inspect the database post-operation and include controlled rollback scenarios in their matrix. If a transaction inserts `orders` yet fails on `outbox_events`, no orphan order may remain. Connectivity tests only confirm the DB answers—never atomicity.

Likewise, a Kafka ACK tells the publisher the broker accepted the record at the configured acknowledgment level; it **does not confirm the consumer finished sending the email**. HTTP `202 Accepted` from an email service may only indicate the request was queued, not delivered to the recipient’s inbox. Assertions must use language strictly faithful to what the system actually observed.

### Timeouts, Readiness, and Retries

- Wait for container readiness using Testcontainers strategies, avoiding operations sensitive to unexpected startup delays.
- Set finite timeouts on JDBC, Kafka, HTTP clients, and async assertions; tune values to CI environments and system contracts.
- Apply retries only to transient errors with backoff/limits. Tests must prove the system stops or routes to a DLQ when limits are exceeded rather than retrying infinitely.
- Avoid using test-runner retries to mask product bugs; when a test flakes, investigate data, timing, consumer state, and fixtures.
- On health/readiness endpoints, distinguish **liveness** (process alive) from **readiness** (able to serve traffic). Do not equate HTTP 200 from liveness with all dependencies being ready.

## 9. Practice Exercise

You have a Spring Boot service handling `POST /payments`, saving `payments` to PostgreSQL and publishing `PaymentCaptured` to Kafka. A consumer calls an HTTP Ledger API for bookkeeping.

**Requirement:** design at least two smoke checks and three behavioral integration tests.

A reference solution:

| Type | Suggested Test Name | Primary Assertion |
| --- | --- | --- |
| Smoke | `databaseAccessibleFromSpringDatasource` | `JdbcTemplate` returns expected result from a simple query |
| Smoke | `kafkaMetadataAccessibleFromConfiguredClient` | Kafka client fetches valid metadata from the test broker |
| Integration | `capturePaymentPersistsPaymentAndOutbox` | API responds per contract; payment and outbox commit together |
| Integration | `outboxPublishProducesPaymentCapturedEvent` | Topic/key/schema and `paymentId` are valid on real Kafka |
| Integration | `ledgerFailureRetainsRetryableState` | HTTP stub returns error; consumer avoids false success and retains retry/DLQ path |

Extension: add a test injecting an outbox write failure to check rollback, and a test replaying `eventId` to check the consumer’s idempotency policy. Explain which real dependencies or stubs each test uses and why.

## 10. Checklist Before Accepting a Test Strategy

1. Do smoke checks actually traverse the connection paths used by the app, with meaningful assertions and finite timeouts?
2. Does each smoke test have one small objective, minimal side effects, and error messages naming the dependency?
3. Do key behaviors assert post-commit DB state, broker records, or HTTP stubs instead of merely mock invocations?
4. Do tests cover rollbacks, retries, duplicate messages, and critical dependency error responses?
5. Are fixtures, request keys, topics/consumer groups, and cleanup sufficiently isolated for repeated or parallel CI runs?
6. Is the scope of `MockMvc`, `RANDOM_PORT`, Testcontainers, and HTTP stubs accurately described?
7. Can CI execute without connecting to production or causing unintended side effects?
8. When a test fails, do its name and assertions clearly indicate whether the connection layer or business behavior broke?

**Core principle:** smoke tests prove *a required connection can be traversed*; behavioral integration tests prove *components collaborate to produce the right outcome*. Choosing the right scope, running real dependencies at the boundaries under verification, and isolating fixtures in CI yield fast, trustworthy signals for integration quality.
