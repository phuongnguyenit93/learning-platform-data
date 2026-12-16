# Mapping the Path of Calls, Data, and Side Effects

## 1. Purpose of an Integration Map

In integration testing, knowing that an API returns HTTP 201 is not enough to conclude the entire flow works properly. A single request may travel through a controller, service, database, transaction, message broker, and an external API. A bug at any boundary can produce corrupted state even when every individual function passes unit tests.

**Mapping the path of calls, data, and side effects** describes a business flow from three closely related perspectives:

| Perspective | Question to answer | Traces to observe |
| --- | --- | --- |
| **Call path** | Which component calls which, and in what order? Which calls are synchronous and which are asynchronous? | HTTP request/response, service methods, SQL queries, message publish/consume, outbound HTTP |
| **Data flow** | Where does data originate, how is it validated or transformed, where is it stored, and which identifiers link steps? | Request body, IDs, idempotency key, recalculated price/tax, DB records, event payload, correlation ID |
| **Side effects** | After the call, what changes or is emitted outside the process? On error, which changes must be kept or rolled back? | INSERT/UPDATE, commit/rollback, Kafka messages, email send requests, processing status, business-meaningful audit/logs |

A map is useful when it pinpoints **integration boundaries**, **commit points**, **success conditions**, and **observable points for assertions**. You do not need to list every internal function; clarify the steps where data or control crosses into another component.

After this lesson, learners will be able to draw call sequence diagrams, trace data across the system, mark side effects, build a failure-scenario matrix, and choose appropriate integration tests using JUnit, Spring TestContext, Testcontainers, and external HTTP simulation tools.

## 2. Running Example: Creating an Order and Sending a Notification

Suppose a Spring Boot application receives a `POST /orders` request. A customer submits a list of SKUs and quantities; the application looks up authoritative prices from PostgreSQL, creates the order, and writes an *outbox* record in **the same transaction**. After commit, a process publishes the outbox to Kafka. A consumer receives the event and calls an email service over HTTP.

Contract assumptions for the example:

- The request contains `customerId`, `items[]`, and header `Idempotency-Key`. The service does not trust client-supplied prices; prices and inventory are read from the database.
- `orders` and `outbox_events` are written in a single PostgreSQL transaction. A `201 Created` response is returned only after the order-creation transaction succeeds.
- The outbox publisher emits `OrderCreated` to Kafka topic `order-created`. This is an **asynchronous** flow: HTTP 201 does not guarantee the email has been sent.
- The consumer calls an HTTP Email API. In testing, replace the real email service with an HTTP stub capable of inspecting requests; do not send real emails.
- `eventId` is used to recognize duplicate events. If the email provider supports an idempotency key, use it on the email request; merely storing a processing marker in the DB does not by itself guarantee an external email is sent exactly once.

### Call sequence diagram

```mermaid
sequenceDiagram
    autonumber
    actor Client
    participant API as OrderController
    participant S as OrderService
    participant DB as PostgreSQL
    participant P as OutboxPublisher
    participant K as Kafka
    participant N as NotificationConsumer
    participant E as Email API

    Client->>API: POST /orders + Idempotency-Key
    API->>S: createOrder(command)
    S->>DB: SELECT products (price, stock)
    DB-->>S: Product data
    Note over S,DB: Begin write transaction
    S->>DB: INSERT orders
    S->>DB: INSERT outbox_events (OrderCreated)
    S->>DB: COMMIT
    DB-->>S: Commit succeeded
    S-->>API: orderId, status CREATED
    API-->>Client: HTTP 201 + orderId
    loop Dispatch outbox after commit
        P->>DB: SELECT unpublished outbox
        DB-->>P: eventId, payload
        P->>K: Publish OrderCreated
        K-->>P: Broker acknowledgment
        P->>DB: Mark outbox as published
    end
    K-->>N: Deliver OrderCreated
    N->>E: POST /emails (eventId as idempotency key)
    E-->>N: HTTP 202
    N->>DB: Record eventId as processed
```

The **solid** synchronous path before the HTTP response is the synchronous part of order creation. The outbox → Kafka → consumer → Email API segment can happen later, repeat, or fail temporarily. Recovery steps, retries, and deduplication determine whether the system preserves its business invariants.

### Data flow diagram

```mermaid
flowchart LR
    A["HTTP: customerId, items, requestKey"] --> B["OrderService: validate + calculate total"]
    C[("products: price and stock")] -->|"Read authoritative data"| B
    B -->|"Write in same transaction"| D[("orders")]
    B -->|"Write in same transaction"| E[("outbox_events")]
    E -->|"After commit"| F["OutboxPublisher"]
    F --> G[("Kafka: OrderCreated")]
    G --> H["NotificationConsumer"]
    H -->|"HTTP + eventId"| I["Email API"]
```

Here, `requestKey` flows from HTTP into the orders table to handle duplicate requests, while `eventId` is attached to the outbox and message to handle duplicate deliveries. **Two identifiers solve two different problems**: duplicate order creation and duplicate event processing.

## 3. Building a Trace Table for a Request

Diagrams provide the big picture; a *trace table* pinpoints exactly what to check at each boundary.

| Stage | Call / input data | Read, write, or transform | Side effects and what to verify |
| --- | --- | --- | --- |
| 1. Inbound HTTP | `POST /orders`, body and request key | Parse JSON, check required fields | Invalid input must be rejected before creating an order |
| 2. Service → DB | `sku` and `quantity` | Read price, stock; compute `totalAmount` from authoritative data | Never accept a client-supplied total |
| 3. Service → DB | `orderId`, order data, `eventId` | INSERT `orders` and `outbox_events` in the same transaction | Either both commit or both roll back |
| 4. Commit → HTTP | `orderId`, creation status | Commit succeeds, then build response | HTTP 201 accompanies a durably stored order |
| 5. Publisher → DB | Pending outbox records | Read payload for dispatch | Do not emit in-memory-only events prior to commit |
| 6. Publisher → Kafka | `eventId`, `orderId`, payload | Serialize and publish; receive acknowledgment | Correct topic and schema; send failures must remain retryable |
| 7. Kafka → Consumer | `eventId`, `orderId` | Deserialize, check for duplicates | At-least-once capable and tolerant of duplicate messages |
| 8. Consumer → External HTTP | Email request, idempotency key | Transform event into HTTP payload | Sent to the right endpoint with right data and no unintended data leaks |
| 9. Consumer → DB | `eventId` and processing outcome | Record processing status | Retries must not lose track of the event or falsely mark success |

This table highlights an important distinction: **a method call succeeding** differs from **a durable side effect**. For example, `repository.save()` does not guarantee the record has committed. A Kafka acknowledgment confirms the broker received the message per configuration, not that the consumer successfully sent the email. An HTTP 202 from the Email API may only mean "request accepted," not "recipient read the email."

## 4. Step-by-Step Mapping Process

### Step 1 — Pick a request and observable endpoints

Write a verifiable business statement: "When a customer orders two valid products, the system persists exactly one order and one `OrderCreated` event; the event subsequently triggers an email send request."

Specify the entry point (`POST /orders`), synchronous outcomes (HTTP 201, order and outbox), and asynchronous outcomes (Kafka message, email HTTP call). Without separating these two points in time, tests tend to expect the email immediately after HTTP 201 and fail intermittently.

### Step 2 — Follow each technical boundary

Following the route/controller, service, repository, transaction boundary, publisher, consumer, and HTTP client, draw arrows in actual execution order. On each arrow, label the mechanism or protocol: HTTP, method call, JDBC/JPA, Kafka publish/consume, outbound HTTP.

Mark an arrow **synchronous** when the caller must wait for the result before proceeding; mark it **asynchronous** when a queue, job, or broker decouples the two sides. Do not collapse "service → send email" into one step if commit, outbox, and Kafka actually sit in between.

### Step 3 — Trace data provenance and transformations

Pick key business fields and note where they appear:

| Field | Authoritative source | Journey and rules |
| --- | --- | --- |
| `customerId` | Authenticated identity or verified per API contract | Attached to the order; never blindly trust an arbitrary client-provided ID in an authorization-enforced system |
| `sku`, `quantity` | Post-validation request | Used to query price/stock; quantity must be positive and available |
| `unitPrice` | Product table or authoritative pricing service | Server computes `totalAmount`; do not take client price |
| `requestKey` | HTTP header | Defined uniqueness scope, usually tied to caller/operation type; prevents duplicate orders |
| `orderId` | Generated by app/DB upon order creation | Appears in response, outbox payload, and message |
| `eventId` | Outbox upon event creation | Preserved across publisher, broker, consumer, and email request for tracing and deduplication |

If data changes type or unit (e.g., money from decimal to integer minor units), document the conversion rule. Mapping, timezone, rounding, and JSON schema bugs often surface only when real components are wired together.

### Step 4 — Mark every side effect

Highlight operations observable from outside the running function: database writes, cache updates, message emissions, external API calls, file creation, job scheduling. Distinguish **committed**, **pending**, and **repeatable** side effects.

In the example, the core invariants are:

1. A new order must have a corresponding outbox entry after commit.
2. If the transaction fails, neither the order nor the outbox is committed.
3. A publish failure must not lose the unsent outbox entry; the publisher can retry.
4. Messages may be delivered multiple times, so the consumer and external side effects must have an appropriate deduplication policy.

### Step 5 — Pinpoint failure modes directly on the map

At each boundary, ask: "If a timeout, rollback, process crash, or duplicate message occurs right here, what is the durable state?"

For instance, the publisher may **successfully send to Kafka yet crash before marking the outbox as published**. On restart, the publisher emits the event again. The outbox pattern typically provides **at-least-once** delivery; therefore, the consumer must tolerate duplicate messages. Recording a processed `eventId` only prevents duplicate side effects if the check/mark is designed correctly; when calling an email service outside a transaction, you also need an idempotency mechanism at the Email API or accept and manage duplicate-send risk.

### Step 6 — Place observation points for assertions

Do not assert only method return values. At each boundary, choose direct evidence:

- **API:** status code, response schema, identifying keys.
- **Database:** actual rows, row count, values, order–outbox relationship, pre/post-commit state.
- **Message broker:** topic, event key, schema, `eventId`, payload.
- **Consumer and external systems:** HTTP requests captured by the stub, headers, body, retries, final outcome.
- **Error handling:** final state after rollback, timeout, or duplicate handling; do not infer outcomes solely from mock invocations.

### Step 7 — Use the map as a contract between tests

The map guides scope selection: a small test covers HTTP + service + PostgreSQL; another covers outbox + broker; another verifies broker + consumer + HTTP stub. An isolated end-to-end test can stitch them all together. You do not need to force every failure scenario through the full stack if it can be proven precisely at the boundary where the failure originates.

## 5. From Map to Integration Test Matrix

| Scenario | Boundaries traversed with real components | Outcomes to verify |
| --- | --- | --- |
| Valid order creation | HTTP → Spring service → PostgreSQL | HTTP 201; matching `orders` and single `outbox_events` with same order ID; total computed from DB prices |
| Missing/invalid payload | HTTP → validation → persistence | HTTP 4xx per contract; no new order/outbox |
| Nonexistent or out-of-stock SKU | Service → repository → DB | Clear business error outcome; neither order nor outbox committed |
| Outbox write fails mid-transaction | Service → PostgreSQL with controlled write fault | Entire transaction rolls back; no orphan order exists |
| Kafka temporarily down | Outbox publisher → broker | Outbox remains retryable; not marked successful without required acknowledgment |
| Publisher redelivers same `eventId` | Kafka → consumer | Consumer applies deduplication policy; no unwanted duplicate business outcome |
| Email API timeout/5xx | Consumer → HTTP stub | Retry/backoff or DLQ per contract; processing state not falsely marked successful |
| Two consecutive test runs | Fixture → DB/broker | Outcomes independent of leftover data or test execution order |

**Choose test scope based on the question.** To know whether JPA mappings, constraints, and transactions are right, use a real database or Testcontainers. To know whether Kafka serialization, topics, consumer groups, and delivery work, use a real broker in the test environment. To know whether outbound HTTP contents are correct, use an HTTP stub that inspects requests; there is no need to call an email provider over the Internet.

## 6. Practice with JUnit, Spring TestContext, and Testcontainers

The example below specifically verifies **HTTP → Spring Boot → PostgreSQL → outbox**. It assumes the application has migrations creating `products(sku, unit_price, available_qty)`, `orders(request_key, total_amount, ...)`, and `outbox_events(event_type, ...)`; column names, API responses, and business rules must be adapted to the real application. The test runs against real PostgreSQL in a container, using Spring TestContext to boot the application.

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.BeforeEach;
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
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class CreateOrderIntegrationTest {

    @Container
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    TestRestTemplate http;

    @Autowired
    JdbcTemplate jdbc;

    @BeforeEach
    void prepareFixture() {
        // Example for an isolated test environment; delete in FK order.
        jdbc.update("DELETE FROM outbox_events");
        jdbc.update("DELETE FROM orders");
        jdbc.update("DELETE FROM products");
        jdbc.update(
                "INSERT INTO products (sku, unit_price, available_qty) VALUES (?, ?, ?)",
                "SKU-1", new BigDecimal("250000"), 10);
    }

    @Test
    void createsOrderAndOutboxInOneCommittedTransaction() {
        var headers = new HttpHeaders();
        headers.set("Idempotency-Key", "it-order-001");

        var request = Map.of(
                "customerId", "C-001",
                "items", List.of(Map.of("sku", "SKU-1", "quantity", 2)));

        var response = http.exchange(
                "/orders",
                HttpMethod.POST,
                new HttpEntity<>(request, headers),
                String.class);

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);

        Long orderCount = jdbc.queryForObject(
                "SELECT COUNT(*) FROM orders WHERE request_key = ?",
                Long.class, "it-order-001");
        Long eventCount = jdbc.queryForObject(
                "SELECT COUNT(*) FROM outbox_events WHERE event_type = ?",
                Long.class, "OrderCreated");
        BigDecimal total = jdbc.queryForObject(
                "SELECT total_amount FROM orders WHERE request_key = ?",
                BigDecimal.class, "it-order-001");

        assertThat(orderCount).isEqualTo(1L);
        assertThat(eventCount).isEqualTo(1L);
        assertThat(total).isEqualByComparingTo("500000");
    }
}
```

This is sample code illustrating how to place assertions, not a standalone runnable test without the corresponding API, schema, migrations, and dependencies. In a real suite, also verify `outbox_events.order_id` points to the newly created order, the payload contains the right `orderId`/`eventId`, and inject an outbox write failure to prove rollback. Name fixtures, columns, and messages to match your application contract.

**Transaction note in tests:** With `@SpringBootTest(webEnvironment = RANDOM_PORT)`, the HTTP request executes on a separate server thread. Annotating the test method with `@Transactional` **does not automatically roll back the request's transaction**. This helps when you want to observe real commits, but requires explicit cleanup/fixtures. Conversely, repository tests running inside default rollback transactions can mask bugs that only surface at commit, with deferred constraints, or in post-commit processing. Choose your transaction mechanism based on the test objective.

For the asynchronous portion, run Kafka via Testcontainers, use an independent test consumer to read the topic, or use an HTTP stub to observe requests from the notification consumer. Assert the final condition only within a bounded wait:

```java
// Illustrates a condition-waiting assertion in a Kafka -> Consumer -> HTTP stub test.
// emailStub is an HTTP stub fixture provided by the actual test suite.
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    assertThat(emailStub.receivedRequests("/emails"))
            .anySatisfy(request -> {
                assertThat(request.header("Idempotency-Key"))
                        .isEqualTo(expectedEventId);
                assertThat(request.body()).contains(expectedOrderId);
            });
});
```

The snippet above is **Awaitility-style pseudocode**, since `emailStub` is an adapter provided by the test suite. Use bounded-timeout polling instead of `Thread.sleep(5000)`; asynchronous data and events have no fixed completion time. If the test only needs to prove the publisher puts the message on Kafka, read from Kafka; if it needs to prove the consumer calls the Email API, observe the HTTP stub directly.

## 7. Designing Fixtures and Isolation for Stable CI Execution

### Data and identifier isolation

Each test needs minimal fixtures: products, inventory, customer, request key, and outbox state. Generate distinct IDs/request keys, clean up in foreign-key order, or use isolated databases/schemas. For tests running in parallel, avoid deleting shared tables across concurrent runs; isolation should be compatible with CI parallelism settings.

When using a message broker, each test needs a way to distinguish events by `eventId` or `correlationId`. Consumer groups, offsets, and topics must be scoped per test; if tests reuse a topic, assertions must filter only relevant messages. Check DB state both before and after the action, because a correct response does not rule out leftover data.

### Purposeful simulation of external dependencies

- Use **Testcontainers PostgreSQL** when verifying SQL, constraints, migrations, and commit/rollback parity with production.
- Use **Testcontainers Kafka** when verifying serialization, broker acknowledgments, topics, producer/consumer behavior, and duplicate delivery.
- Use an **HTTP stub** such as WireMock when verifying outbound HTTP, timeouts, 4xx/5xx handling, and headers/body; stub responses can deliberately inject faults.
- Use **Spring TestContext** and test configurations to wire these components into the application; do not mock the repository or Kafka client in a test claiming to verify that very boundary.

Containers/fixtures must start and reset consistently; pin image versions, avoid Internet and system-time dependencies during tests, and wait only on bounded conditions. If you must verify retry/backoff schedules, control the clock/scheduler or configure test-specific intervals rather than waiting several minutes.

### Testing both success and mid-flight failures

One particularly important scenario is **crashing between publishing and updating outbox status**. The message may already have reached Kafka even though the outbox row remains `PENDING`. Test retries and deduplication, and do not expect "exactly once" guarantees solely from using an outbox. Similarly, the consumer can send the HTTP request successfully and crash before recording completion; DB-side deduplication alone does not fully prevent side effects already executed on an external system. Document the idempotency contract with the receiver and test replay scenarios where supported.

## 8. Common Pitfalls When Mapping and Writing Tests

| Pitfall | Why it is wrong | Fix |
| --- | --- | --- |
| Mapping only Controller → Service → Repository | Omits commits, outbox, and external systems | Map all the way to business-meaningful side effects |
| Treating `save()` as commit | Transaction/constraint errors can occur later | Verify post-commit state and test rollback scenarios |
| Treating HTTP 201 as "email sent" | Notification runs asynchronously | Separate synchronous and eventual assertions |
| Mocking every dependency in an "integration test" | Fails to test real SQL, broker, or HTTP contracts | Keep real components at the boundary under test |
| Asserting mock call counts instead of persisted/published outcomes | Mock invocations do not prove durable state | Assert DB rows, messages, and real/stub HTTP requests |
| Using fixed sleeps | CI speeds vary, causing flaky tests | Poll conditions with explicit timeouts |
| Ignoring replay/timeouts | Retries easily duplicate side effects | Test duplicate events, lost ACKs, 5xx, and recovery |
| Using shared unreset fixtures | Tests depend on execution order | Isolate data, request keys, offsets, and consumer state |

## 9. Checklist for Finalizing the Map

Before moving from analysis to writing the test suite, answer these questions:

1. What are the request's entry point and synchronous outcome? Which parts execute asynchronously?
2. Which components actually cross process, database, broker, or network boundaries?
3. Where is each key piece of data generated, validated, and transformed along the way?
4. Which writes belong to the same transaction? When does commit or rollback occur?
5. Which events can be published or delivered multiple times? Which identifier supports idempotency?
6. On failure at each stage, what state must the system retain for retry or compensation?
7. Which assertions can observe side effects: database, message, HTTP stub, or business state?
8. Are fixtures, cleanup, timeouts, and CI settings sufficient for a test to run independently?

A good map shifts a test author from asking "did this function run?" to a sharper question: **"Which boundaries does a real request cross, how does it transform data, and what verifiable side effects does it leave behind—including on failure or retry?"** That is the foundation for defining the scope and objectives of reliable integration testing.
