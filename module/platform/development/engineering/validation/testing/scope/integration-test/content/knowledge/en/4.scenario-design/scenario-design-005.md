# Verifying Expected Side Effects Are Created and No Unintended Side Effects Occur

## 1. Purpose of the Test Scenario

In a system involving APIs, services, databases, message brokers, and external dependencies, returning a successful HTTP status does not guarantee that all required changes occurred. An API may return `201 Created` without writing to the outbox; a rejected request may still mutate inventory; a consumer reprocessing a message may send an email twice.

Therefore, integration test design must answer two questions simultaneously:

1. **Did the permitted or required side effects appear properly?** In the right place, quantity, content, timing, and transaction?
2. **Were any out-of-contract side effects created?** Persisting data on invalid requests, publishing events before commit, calling external services multiple times, or over-deducting inventory?

This lesson belongs to the **Scenario Design** chapter of module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, focusing on verifying real interactions across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable test suite in CI.

Upon completion, learners will be able to list and classify side effects of a business flow; build positive/negative scenario matrices; write assertions against databases, Kafka, and HTTP stubs; verify rollbacks, idempotency, retries, and duplicate events; and understand the limits of claiming “no side effects whatsoever.”

## 2. What Is a Side Effect and Where Should It Be Observed?

A **side effect** is any observable state change or interaction beyond a method's return value: inserting/updating/deleting data, publishing messages, making outbound HTTP calls, enqueuing jobs, updating caches, writing audit logs, creating files, or sending notifications.

| Boundary | Example | Appropriate Evidence |
| --- | --- | --- |
| Database | INSERT `orders`, UPDATE `products.stock` | SQL reading real state after commit, row counts and contents |
| Transaction | Writing `orders` + `outbox_events` in the same transaction | Both commit together or both roll back on error |
| Message broker | Publishing `OrderCreated` to Kafka | Record with matching topic, key, schema, correlation ID |
| External HTTP | Consumer calls `POST /emails` | HTTP stub records URL, headers, body, request count |
| Background job | Scheduling notification/retry | Job, queue, or scheduling table state per contract |
| Cache / audit | Invalidating cache, writing business audit | Keys and actions match event, no extras created |

There are three requirement categories for side effects:

- **Required:** a valid order must produce an order record and an outbox record in the same transaction.
- **Forbidden:** invalid input must not alter stock or send a confirmation email.
- **Conditional:** events may only be published after commit; retries only happen after retryable errors; writing an error audit log can be an *allowed* side effect even when the business operation is rejected if the contract specifies it.

Do not demand “no changes whatsoever” when the system legitimately updates telemetry, security audit logs, or rate-limit counters. Clearly specify **which business side effects** are forbidden and **the observation scope** of the test.

## 3. Running Example: Order Creation, Outbox, Kafka, and Email

Suppose Spring Boot accepts `POST /orders` with `customerId`, `items`, and header `Idempotency-Key`. The service reads prices and stock from PostgreSQL, validates purchase rules, and then in **one transaction** inserts the order, deducts inventory, and inserts `outbox_events` containing `OrderCreated`. After commit, an outbox publisher emits the event to Kafka; a notification consumer calls the Email API over HTTP.

~~~mermaid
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
    S->>DB: SELECT price, stock
    Note over S,DB: Transaction begins
    S->>DB: INSERT orders
    S->>DB: UPDATE stock
    S->>DB: INSERT outbox_events
    S->>DB: COMMIT
    S-->>API: orderId
    API-->>Client: HTTP 201
    P->>DB: Load committed outbox
    P->>K: Publish OrderCreated
    K-->>N: Deliver event
    N->>E: POST /emails
    E-->>N: 202 Accepted
~~~

Assumed contract of the example:

- The API returns `201` only after the order creation transaction commits; total amount uses prices **read from the DB**, never trusting client-supplied prices.
- For a valid request with quantity 2 and initial stock 7, after commit there is **one order**, remaining stock **5**, and **one outbox** row linked to `orderId`. Publisher and consumer run asynchronously.
- Invalid input or insufficient stock results in an error response per contract; no order created, no stock deducted, no `OrderCreated`.
- Resending a request with the same idempotency key within scope must be handled per contract; this example assumes keeping **one order** and **one stock deduction**.
- Kafka/outbox can result in **at-least-once delivery**. The consumer must handle duplicate events; do not assume external emails are guaranteed to be sent strictly once.

### Side-Effect Contract per Execution Path

| Scenario | Allowed Response & State | Required Changes | Forbidden Changes |
| --- | --- | --- | --- |
| Valid order creation | HTTP 201 + orderId | 1 order, stock reduced by exact quantity, 1 outbox | Extra order/outbox; sending email before commit |
| Quantity = 0 | HTTP 400 | No business state changes | Order, stock deduction, outbox, event, email |
| Nonexistent SKU | HTTP 4xx per contract | No order | Stock update, outbox, event, email |
| Out of stock | Specified business error | Inventory data unchanged | Negative stock, orphaned order, confirmation event |
| SQL error writing outbox | Transaction rollback | Order/stock/outbox restored to initial state | Order committed without outbox; Kafka event |
| Request resent | Consistent outcome per idempotency contract | Keep existing order and single stock deduction | New order, second stock deduction |
| Publisher disconnected from Kafka | Outbox remains retryable | Persist incomplete send status | Deleting event or falsely marking published |
| Consumer redelivers event | Per deduplication policy | Consistent processing outcome | Duplicate external notifications/ledger entries violating contract |
| Email API returns 503 | Retry/DLQ per policy | Preserve failure trace and recoverability | Recording email as sent successfully |

Important: **HTTP 201 does not prove the email was sent** because notification is asynchronous. **Kafka acknowledgment does not prove the consumer finished processing**. **HTTP 202 Accepted from the Email API does not prove the recipient received the email**. Assertions must match the exact meaning of each milestone.

## 4. Defining “Correct” by Quantity, Content, and Timing

To verify intended side effects, do not just assert “at least one record exists.” Tighten the constraints:

| Property | Concrete Check |
| --- | --- |
| Quantity | Exactly 1 order, 1 outbox for the request key; no second record |
| Value | Total amount = authoritative unit price × quantity; stock reduced by exact sold quantity |
| Linkage | `outbox.order_id` matches `orders.id`; event carries matching `orderId` and `eventId` |
| Timing | No event published for rolled-back transactions; async processing happens only after commit |
| Atomicity | Failure writing outbox rolls back both order and stock |
| Scope | No event/message/email for the rejected **requestKey/eventId** |
| Reprocessability | Replaying the same `eventId` creates no duplicate business outcomes violating contract |
| Error conditions | Timeouts and HTTP 5xx are never recorded as success without proof |

Arithmetic changes can be expressed as `delta = state_after - state_before`. For example, with initial stock 7 and order quantity 2, `delta(stock) = -2`. For an invalid request, `delta(stock) = 0`. Tests checking only status codes miss these discrepancies.

When verifying monetary totals, compare using exact decimal types (e.g., `BigDecimal.isEqualByComparingTo` in AssertJ), not floating-point approximations for money.

## 5. Scenario Design Method: Arrange – Act – Observe – Assert

### Step 1: Arrange — Create Isolated Data and Identifiers

Generate dedicated `requestKey`, SKU, `eventId`, and test identifiers. Set up predictable stock and prices. If tests observe Kafka, use dedicated topics/groups or correlation IDs. For HTTP stubs, reset the request journal per fixture scope.

Avoid full-table row counts when CI runs tests in parallel: side effects from other tests will skew counts. If comparing total table counts before/after, ensure a dedicated database/schema for the test with no background workers interfering.

### Step 2: Act — Execute One Request or Inject an Explicit Fault

Send a real request to `/orders`, or publish a Kafka record when testing consumers. To test rollback, the fault must occur **after at least one write operation inside the transaction**. Triggering a controller validation error and asserting “no order exists” **does not prove** transaction rollback works.

### Step 3: Observe — Wait for the Appropriate Completion Milestone

For synchronous HTTP branches, read the DB after the request returns and commits. For Kafka/email, wait for a processing marker, outbox/DLQ state, or requests recorded by the HTTP stub. Use polling with a finite deadline, never fixed `Thread.sleep`.

For negative assertions, verify that **the side-effect-producing branch completed or was definitively blocked before the enqueue point**, and only then assert no side effects occurred. Concluding “no message after 100 ms” is too weak when the publisher may still be pending.

### Step 4: Assert — Verify Both Required and Forbidden Effects

Example with `requestKey=K` and SKU `S`:

~~~text
Valid order creation:
  HTTP status                              = 201
  orders WHERE request_key = K             = 1 row
  orders.total_amount                      = amount computed from DB
  products.stock(S) after - before         = -quantity
  outbox WHERE request_key = K             = 1 row
  outbox.order_id                          = orders.id

Invalid quantity:
  HTTP status                              = 400
  orders WHERE request_key = K             = 0 rows
  products.stock(S) after - before         = 0
  outbox WHERE request_key = K             = 0 rows
  Kafka OrderCreated for K                 = 0 (after completion milestone)
  Email requests for K                     = 0 (after completion milestone)
~~~

For external events, verify both **content** and **count**, not merely whether a mock method was invoked. Mocked repositories do not prove writes/rollbacks on a real database, and mocked Kafka clients do not prove records reached a broker.

## 6. Test Example with JUnit, Spring TestContext, and PostgreSQL Testcontainers

The following example uses real PostgreSQL in a container and makes HTTP calls against a Spring Boot server on a random port. Assume migrations create three tables:

- `products(sku, unit_price, stock)`;
- `orders(id, request_key, total_amount, ...)`;
- `outbox_events(id, order_id, request_key, event_type, payload, ...)`.

API contract: `POST /orders` accepts `customerId`, `items`, and header `Idempotency-Key`; quantity `0` returns HTTP `400`. The service fetches price from DB, deducts stock, and inserts order and outbox in the same transaction. Dependencies needed: Spring Boot Test, JUnit Jupiter, Spring JDBC, PostgreSQL driver, and Testcontainers JUnit Jupiter/PostgreSQL.

~~~java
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
class OrderSideEffectsIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired TestRestTemplate http;

    String newSku() {
        return "IT-" + UUID.randomUUID();
    }

    String newRequestKey() {
        return "req-" + UUID.randomUUID();
    }

    void seedProduct(String sku, int stock) {
        jdbc.update(
            "INSERT INTO products(sku, unit_price, stock) VALUES (?, ?, ?)",
            sku, new BigDecimal("125000.00"), stock
        );
    }

    long countOrders(String key) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_key = ?",
            Long.class, key
        );
    }

    long countOutbox(String key) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events WHERE request_key = ?",
            Long.class, key
        );
    }

    int stockOf(String sku) {
        return jdbc.queryForObject(
            "SELECT stock FROM products WHERE sku = ?",
            Integer.class, sku
        );
    }

    HttpHeaders headers(String key) {
        var headers = new HttpHeaders();
        headers.set("Idempotency-Key", key);
        return headers;
    }

    @Test
    void success_createsOnlyExpectedSideEffects() {
        String sku = newSku();
        String key = newRequestKey();
        seedProduct(sku, 7);

        var payload = Map.of(
            "customerId", "C-001",
            "items", List.of(Map.of("sku", sku, "quantity", 2))
        );

        var response = http.exchange(
            "/orders", HttpMethod.POST,
            new HttpEntity<>(payload, headers(key)),
            String.class
        );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        assertThat(countOrders(key)).isEqualTo(1L);
        assertThat(stockOf(sku)).isEqualTo(5);
        assertThat(countOutbox(key)).isEqualTo(1L);

        BigDecimal amount = jdbc.queryForObject(
            "SELECT total_amount FROM orders WHERE request_key = ?",
            BigDecimal.class, key
        );
        assertThat(amount).isEqualByComparingTo("250000.00");

        Long linkedOutbox = jdbc.queryForObject(
            """
            SELECT COUNT(*)
            FROM outbox_events e
            JOIN orders o ON o.id = e.order_id
            WHERE o.request_key = ?
              AND e.request_key = ?
              AND e.event_type = 'OrderCreated'
            """,
            Long.class, key, key
        );
        assertThat(linkedOutbox).isEqualTo(1L);
    }

    @Test
    void invalidQuantity_createsNoBusinessSideEffects() {
        String sku = newSku();
        String key = newRequestKey();
        seedProduct(sku, 7);

        var payload = Map.of(
            "customerId", "C-001",
            "items", List.of(Map.of("sku", sku, "quantity", 0))
        );

        var response = http.exchange(
            "/orders", HttpMethod.POST,
            new HttpEntity<>(payload, headers(key)),
            String.class
        );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.BAD_REQUEST);
        assertThat(countOrders(key)).isZero();
        assertThat(countOutbox(key)).isZero();
        assertThat(stockOf(sku)).isEqualTo(7);
    }
}
~~~

**What the test actually proves:** under the assumed schema and contract, the success test verifies stock, order, and outbox after the request; the invalid test verifies none of those changes occurred. Both traverse the real HTTP server and database.

**Limitations to state clearly:**

1. `app.outbox.publisher.enabled=false` is a *hypothetical test switch*, usable only if the project supports it. Its purpose is separating outbox writes from the background publisher so DB assertions remain stable. These tests **do not yet** verify Kafka/email.
2. Table names, columns, migrations, data, and HTTP contracts must be adapted to your real application. This snippet is an integration template, not a standalone runnable test without the application.
3. Each test creates its own SKU/request key. The container lives for the test class lifecycle; if multiple test groups share a DB, apply appropriate cleanup or dedicated schemas.
4. With `RANDOM_PORT`, the HTTP request's transaction runs on a separate server thread. Adding `@Transactional` to the test method will not roll back changes committed inside the request. Do not rely on test rollback to isolate side effects in this setup.
5. To also verify outbox payload contents, add assertions checking JSON, `eventId`, and matching `orderId`. Neither test above yet verifies rollback when an error occurs *mid*-transaction.

## 7. Verifying Atomicity and Commit Boundaries

Validation tests may fail before a transaction begins, so they will not catch a bug like “the order was inserted and stock deducted, yet an outbox error still left the order committed.”

~~~mermaid
flowchart TD
    A["Begin transaction"] --> B["INSERT orders"]
    B --> C["UPDATE stock"]
    C --> D["INSERT outbox"]
    D --> E{"Outbox write succeeded?"}
    E -->|Yes| F["COMMIT"]
    E -->|No| G["ROLLBACK"]
    F --> H["Outbox publisher reads committed event"]
    G --> I["No order, stock update, or outbox remains"]
~~~

To verify **real** rollback, inject a controlled failure at `INSERT outbox` **after** the service has executed prior writes. One way is using a test-only database constraint or failpoint, then executing the HTTP request. Read DB state from a new connection after the request finishes:

~~~text
Before request:
  stock(S) = 7
  order(K) = 0
  outbox(K) = 0

After outbox write error:
  stock(S) = 7
  order(K) = 0
  outbox(K) = 0
  Kafka OrderCreated(K) = absent after confirming publish path is blocked
~~~

If the order persists while the outbox rolls back, the transaction boundary is misconfigured or one write ran outside the transaction. If an event publishes before commit and the DB rolls back, consumers can observe an order that does not exist. This is why the outbox must be written in the **same transaction**, and the publisher must only read committed data.

Do not “prove rollback” by mocking every repository. Mocks can help inject errors in other tests, but assertions about database atomicity and constraints should rely on a real DB at the exact boundary being verified.

## 8. Checking That No Unintended Messages or Emails Occur

### 8.1. Kafka Records and Limitations of Negative Assertions

In tests with Kafka Testcontainers, the publisher should use the real producer; a test consumer reads the test topic and filters by `eventId` or `requestKey`. On valid paths, assert topic, key, schema, and payload; on failure paths, confirm the publisher has no matching outbox row or the processing branch completed without enqueuing an event.

For instance, “no message seen after 200 ms” is **not** strong evidence: the publisher might wait one second before polling. To verify absence of side effects, combine two signals:

- **Source:** no outbox row or job exists capable of emitting an event for the rejected request.
- **Destination:** after the processing milestone completes, no Kafka record with that correlation ID is observed within an observation window reasonable for the contract.

Do not overgeneralize a finite test result into a guarantee that “no message can ever appear.”

### 8.2. HTTP Stubs to Observe External Side Effects

You can replace the Email API with WireMock to inspect outbound requests without sending real emails:

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

// In a fixture with WireMockServer started and app email URL pointed to stub.
void assertOneEmail(WireMockServer stub, String eventId) {
    stub.verify(1, postRequestedFor(urlEqualTo("/emails"))
        .withHeader("Idempotency-Key", equalTo(eventId)));
}

void assertNoEmail(WireMockServer stub) {
    stub.verify(0, postRequestedFor(urlEqualTo("/emails")));
}
~~~

These methods exemplify using the **WireMock request journal**; real tests require the WireMock dependency, importing `WireMockServer`, and ensuring all consumer outbound HTTP traffic goes through the stub. Before calling `verify(0, ...)`, confirm the invalid/failed message finished processing (or could never be enqueued). If valid paths run asynchronously, poll with a timeout until `verify(1, ...)` succeeds.

When the stub returns `503` or times out, observe retry counts, processing status, and DLQ. Never record `SENT` when the provider has not accepted the request per contract. HTTP `202` only proves the provider **accepted the request**, not that the recipient opened the email.

### 8.3. Retries, Duplicates, and Limits of Exactly-Once

A real failure scenario: the publisher sends to Kafka successfully and crashes before updating the outbox row to `PUBLISHED`. Upon restart, it can re-emit the same event. Likewise, the consumer can call the Email API successfully and crash before recording `eventId` as processed. Thus a processed-events table **does not by itself guarantee** strictly-once email delivery when HTTP side effects sit outside the transaction.

If the Email API supports idempotency keys, pass `eventId` as the key and verify replays create no extra side effects at the destination. If unsupported, explicitly document the guarantee level and deduplication or compensation strategy. Never claim “exactly-once end-to-end” merely because you use an outbox and Kafka.

## 9. Scenario Matrix Needed in a Test Suite

| ID | Trigger or Fault | Required Side Effects | Forbidden Side Effects | Primary Evidence |
| --- | --- | --- | --- | --- |
| SE-01 | Valid order creation | 1 order, stock deducted accurately, 1 outbox | Extra records | PostgreSQL after commit |
| SE-02 | Quantity = 0 | 400 error | Order, stock update, outbox, event, email | Response + DB + broker/stub per scope |
| SE-03 | Nonexistent SKU | Business error | Order, outbox, message | DB and broker |
| SE-04 | Insufficient stock | Inventory unchanged | Negative stock, orphaned order | DB |
| SE-05 | SQL error writing outbox | Roll back both order and stock | Partial commit, publish | DB after error + Kafka |
| SE-06 | Resend same request key | One order, stock deducted once | New order, second stock update | DB by request key |
| SE-07 | Two requests compete for last SKU | Accepted orders match stock | Oversell, lost update | DB + concurrent requests |
| SE-08 | Kafka unavailable | Outbox stays retryable | Lost outbox, falsely marked published | Outbox + broker |
| SE-09 | Crash after publish before updating outbox | Retry/replay per design | Duplicate consumer side effects violating contract | Kafka + consumer + stub |
| SE-10 | Email API returns 503 | Retry/backoff or DLQ | False success recorded | HTTP stub + state |
| SE-11 | Schema-invalid message | DLQ or error handling per contract | Sending email with bad payload | DLQ + HTTP stub |
| SE-12 | Consumer redelivers `eventId` | No duplicate business effect violating contract | Extra notifications or ledger entries | Processed state + stub |

A minimal suite should include the SE-01/SE-02 pair to verify both directions; SE-05 to test atomicity; and SE-06 to verify idempotency. When a module involves Kafka/consumers, add replay and external-failure scenarios; avoid testing only the happy path.

## 10. Isolating Data and Ensuring CI Stability

**Dedicated data:** each test has unique `requestKey`, SKU, and `eventId`/`correlationId`. Query by test keys; avoid full-table counts or `TRUNCATE` on shared databases during parallel runs.

**Real transactions:** keep PostgreSQL Testcontainers and matching migrations; issue HTTP requests through a real server when verifying commits/rollbacks. Avoid abusing test-method auto-rollback because it can hide commit-time errors.

**Clear boundaries:** transaction tests may disable the publisher via test config (if supported) to check durable outbox writes; separate publisher/consumer tests use real Kafka. Outbound HTTP uses stubs while keeping the real HTTP client routed through them.

**Avoid fixed timing dependencies:** for async processing, use Awaitility or equivalent polling with finite deadlines. Wait for a **business condition** such as event processed, outbox published, or DLQ record present; never sleep arbitrarily and count requests.

**Controlled faults:** use HTTP stubs returning 429/503, Kafka container/test brokers, or DB constraints/failpoints to test retries and rollbacks. Avoid depending on real third-party downtime. Never send real notifications or call production payments in CI.

**Clean fixtures:** dedicated containers/schemas or foreign-key-ordered cleanup. Reset HTTP stub journals, consumer groups/offsets/test topics per convention. When running tests in parallel, ensure cleanup never deletes another test's data.

### Distinguishing Product Bugs from Test Bugs

| Symptom | Causes to Investigate |
| --- | --- |
| HTTP right but stock wrong | Transaction/service or data update logic |
| Order exists but outbox missing | Transaction boundary or outbox write failure |
| Outbox right but no Kafka record | Publisher, serializer, topic, broker, retries |
| Kafka record right but email wrong | Consumer mapping, HTTP client, external contract |
| Negative test passes intermittently | Checked too early; publisher had not run; correlation ID unfiltered |
| Tests fail when CI runs in parallel | Shared fixtures/consumer groups/topics, overlapping cleanup |

## 11. Practice Exercise

An API `POST /payments` accepts payment capture requests. When valid, the service writes `payments`, transitions `invoices.status` to `PAID`, and inserts `PaymentCaptured` into the outbox in the same transaction. A publisher emits to Kafka; a consumer calls the Ledger API for accounting.

Design at least four cases following the template **Arrange → Act → Expected → Forbidden → Evidence**:

| Case | Expected | Forbidden |
| --- | --- | --- |
| Valid payment capture | One payment, invoice PAID, one linked outbox | Second payment or outbox |
| Nonexistent invoice | Error response per contract | Payment, invoice change, Ledger event |
| Outbox write fails | Roll back payment and invoice | PAID invoice without event |
| Consumer replays `PaymentCaptured` | Consistent processing state | Two Ledger entries for same payment if forbidden by contract |

Follow-up question: if the Ledger API returns HTTP 202 and the consumer crashes before recording processed status, what test can prove no duplicate accounting entry occurred? Examine the Ledger's idempotency contract and status lookup mechanism; do not assume guarantees beyond what can be observed.

## 12. Test Design Completion Checklist

- [ ] Side effects classified across DB, transactions, broker, external HTTP, and background jobs.
- [ ] Every scenario states what **must exist**, what **must not exist**, and conditional permissions.
- [ ] Assertions verify quantity, values, linkages, and post-commit timing.
- [ ] Invalid inputs and business errors cause no out-of-contract side effects.
- [ ] A mid-transaction failure scenario verifies real rollback.
- [ ] Idempotency tests cover both request keys and `eventId` replays.
- [ ] Kafka/HTTP side effects are observed via real brokers or proper HTTP stubs.
- [ ] Negative assertions are evaluated only after a strong enough completion milestone.
- [ ] Fixtures and identifiers are isolated for stable CI execution.
- [ ] Tests never call real paid external services or emit unintended notifications.

A solid integration test verifies both that **required side effects are created accurately** and that **forbidden side effects never appear within the controlled scope**. Defining exact boundaries, transactions, identifiers, and observation points catches defects that response-only checks or mock invocations miss.
