# Cross-Checking Responses Against Data State and Side Effects

## 1. A Correct HTTP Response Does Not Guarantee Correct Business Behavior

Consider an order creation API:

```http
POST /api/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: checkout-72c4

{"productId":"P-100","quantity":2}
```

The application returns:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/orders/O-847

{"orderId":"O-847","status":"CONFIRMED","total":"250000.00"}
```

A test that only does:

```java
assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
```

can pass even if PostgreSQL never saved the order, the total in the DB is wrong, the outbox has no event, the payment provider was called twice, or the Kafka consumer never updated the projection. Conversely, when the client receives HTTP 504 because the response was lost **after the database committed**, a test that only asserts 504 and concludes "no order exists" can also be wrong.

In the **Assertions and Evidence** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, we learn integration testing to verify **real interactions across APIs, services, databases, messaging, and external dependencies**. JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation help build stable test suites in CI. This lesson focuses on a critical skill: **reconciling what the system says with what the system actually does**.

A good integration test must answer:

1. Did the API return the right status, headers, body, and error contract?
2. Which records were actually committed in the database?
3. What external side effects occurred or were durably scheduled?
4. Did those side effects happen **business-wise once** per contract?
5. For asynchronous work, which milestone allows concluding **completion**?
6. On failure, what rolled back, what committed, and what needs retry or compensation?
7. Does the evidence come from real systems or only from in-test mocks/invocations?

**Principle:** A sound assertion links the **observable contract**, **durable state**, and **side effects** for **the same logical operation**. Not every test has to check every boundary, but it must be transparent about what evidence exists and what does not.

### Learning Objectives

After this lesson, you will be able to:

- Build an evidence matrix for a use case instead of writing scattered assertions.
- Distinguish assertions for HTTP contracts, database state, outbox/broker, downstream processing, and external providers.
- Identify completion boundaries for synchronous operations, `202 Accepted`, eventual consistency, Sagas, and retries.
- Use `@SpringBootTest(RANDOM_PORT)`, PostgreSQL Testcontainers, `JdbcTemplate`, and HTTP stubs to verify transactions, constraints, and external calls.
- Write negative assertions guaranteeing **no invalid side effects** after 400/403/409/5xx.
- Avoid false greens caused by JUnit `@Transactional`, persistence context caching, mocked gateways, test fixtures, or premature polling.
- Test idempotency, outbox/inbox, Kafka consumers, and compensation without relying on HTTP status alone.
- Collect reproducible evidence tagged with `requestId`/`operationId` that runs reliably in CI.

## 2. Building an Evidence Map Across Boundaries

An illustrative checkout flow:

```mermaid
flowchart LR
    C["HTTP client"] --> A["Order API"]
    A --> S["Order service"]
    S --> D[("PostgreSQL\norders + outbox")]
    D --> R["Outbox relay"]
    R --> K[("Kafka")]
    K --> U["Fulfillment consumer"]
    U --> F[("Projection DB")]
    S --> P["Payment HTTP provider"]
    P --> J["Provider ledger"]

    T["Integration test"] -.-> C
    T -.-> D
    T -.-> K
    T -.-> F
    T -.-> J
```

Depending on the real architecture, Payment might be called by a worker after the outbox rather than inline during the HTTP flow. The diagram only illustrates the kinds of boundaries that can be checked; placing a slow HTTP payment request inside a long database transaction is **discouraged**.

A trustworthy assertion suite cross-checks these layers:

| Layer | Question | Source of evidence |
|---|---|---|
| HTTP ingress | Did the API accept/validate and return the right contract? | Status, headers, body, correlation |
| Domain state | Were business rules applied properly? | Order status/amount/ownership |
| Transaction | Were changes committed or rolled back? | JDBC readback on another connection |
| Durable intent | Was async action durably scheduled? | Outbox row/job row |
| Messaging | Did the event/command reach the broker? | Producer ack, record metadata, test consumer |
| Downstream | Did the consumer apply the effect? | Projection DB/inbox/offset |
| External provider | Was the command executed or merely invoked? | Stub ledger/provider query and request journal |
| Recovery | Do retries/replays multiply side effects? | Unique constraints, idempotency record, provider reference |
| Audit | Can we prove it is the same operation? | OperationId, eventId, causation/correlation IDs |

### 2.1. Do Not Equate Three Distinct Types of Evidence

- **Invocation evidence:** the method/gateway was called; does not guarantee downstream succeeded.
- **Transport evidence:** the HTTP request reached the server, Kafka producer ACKed, the record was accepted by the broker; does not guarantee downstream business logic committed.
- **Business outcome evidence:** the row committed, the ledger entry exists, user state meets the required condition; strongest for business conclusions.

`verify(paymentClient).authorize(...)` is only in-process method-call evidence if `paymentClient` is a mock. `WireMock.verify(...)` proves the request went over HTTP. To claim "payment was authorized/charged", you need ledger/authorization state managed by a fake provider or verified sandbox/query; a request journal alone is not enough.

## 3. Defining the Test Oracle Before Writing Assertions

A **test oracle** is an independent rule for determining the right outcome. Avoid writing tests that call the same production business function to calculate the expected value and compare it against production output; a bug can repeat in both places.

Example `PlaceOrder` use case:

> Given tenant T, SKU P, quantity 2, unit price 125000 VND, sufficient inventory, and successful payment authorization: the API returns a valid order ID; the database has exactly one T/P order with quantity 2, total 250000, and contract status; one event-emission intent is recorded in the same transaction; downstream effects are not duplicated.

### Types of Oracles

| Type | How it is determined | Example |
|---|---|---|
| Exact expected value | Known fixture and independent calculation | `2 × 125000 = 250000` |
| Invariant | Rule that never changes | One `requestId` maps to at most one order |
| Relational | States must correspond | `response.orderId == db.order_id` |
| Set/multiset | Expected set of events/rows | `OrderCreated` event exists for that ID |
| Negative absence | Forbidden effects must not appear | Do not call Payment when validation fails |
| Temporal | Condition must hold within a deadline | Projection appears within 10 seconds |
| Ordering | Sequence has meaning | Void payment before releasing inventory per policy |
| Metamorphic | Input changes have predictable relationships | Same idempotency key + same payload creates no new order |

### A Common Oracle Mistake

```java
BigDecimal expected = pricingService.calculateTotal(request);
BigDecimal actual = orderService.calculateTotal(request);
assertThat(actual).isEqualByComparingTo(expected);
```

If both use a buggy `pricingService`, the test still passes. Better: the test fixture knows `unitPrice`, `quantity`, and the published formula, then verifies both the response **and the DB** independently.

## 4. A Contract Can Be Synchronous or Asynchronous

The same endpoint might return 201, 202, or 200 depending on design:

| HTTP outcome | How to interpret it | Minimum evidence |
|---|---|---|
| `201 Created` | Resource created per contract at response time | Resource ID, committed/readable data via source of truth; side effects if required by contract |
| `200 OK` | Request returned successful result per contract | Actual result, not necessarily a new resource |
| `202 Accepted` | Accepted for processing, may not be finished | Durable job/operation record, tracking endpoint; eventual terminal state |
| `204 No Content` | Completed with no body | Side effects/state per use case |
| `400/422` | Invalid input | Validation error, no forbidden effects |
| `401/403` | Unauthenticated/insufficient permissions | No data leak, no unauthorized mutation |
| `409 Conflict` | Business/idempotency/optimistic version conflict | State not overwritten wrongly |
| `503/504` | Unavailable/timeout | Classify outcome before claiming rollback or no effect |

**HTTP status is part of the contract**, not automatic proof that every external system shares the same transaction. `202` only guarantees "accepted" per API semantics; if the contract requires durable enqueueing, the test must read back the job/outbox. If the system only keeps an in-memory queue and crashes, `202` can violate durability expectations even though the status is valid at the protocol level.

### Choosing the Completion Boundary

- **Synchronous:** method/DB transaction commits before API returns; query DB after response.
- **Asynchronous:** API returns operation ID; test waits on status endpoint/job state until `COMPLETED` and reads back downstream.
- **Eventual projection:** primary source commits first, read model updates later; wait with Awaitility.
- **Saga:** do not conclude `COMPENSATED` merely when compensation commands are sent; wait for participant confirmations.
- **External side effect:** completion follows provider result/ledger, not merely sending the network request.

## 5. Given–When–Then–Evidence Matrix per Scenario

Example order creation endpoint:

| Scenario | API response | Database | Messaging | External effect |
|---|---|---|---|---|
| Success | 201 + right ID/total | One order + outbox | `OrderCreated` reaches broker per contract | Exactly one payment authorization operation |
| Invalid payload | 400/422 + code | No new order | No outbox | Provider not called |
| Unauthorized | 403, no leak | No mutation | No event | No effect |
| Out of stock | 409 or 422 per contract | No confirmed order | No confirmed event | No charge |
| Retry same key | Replay 201/200 | Still one order | No extra business event | No extra authorization |
| Same key, different payload | 409 | Original order unchanged | No new event | No new effect |
| Payment declined | Error/pending per domain | Valid failed/cancelled state | Possible `OrderRejected` | Provider declined, no active authorization |
| HTTP timeout after DB commit | Client may miss response | One order exists | Outbox/relay proceeds | Reconcile if provider outcome unknown |
| Kafka consumer retry | API may already have returned 201 | Order unchanged | Record may replay | Projection gets only one effect |
| Compensation fails | Do not declare cancelled complete | Saga `MANUAL_REVIEW` | Retry/DLT per policy | Side effects need reconciliation |

Before implementing, pick the columns **within test scope**, documenting what is replaced by stubs and what is a real resource. A slice test using mocks can be valid, but must never be labeled "verified real PostgreSQL/Kafka/provider".

## 6. HTTP-Layer Assertions: Beyond Status Codes

### What to Check

- Business-accurate status code, not just somewhere in the 2xx range.
- Content-Type and charset if required by contract.
- `Location` when creating a resource, pointing to the real ID.
- JSON schema: required fields, value types, enum/wire codes.
- Business fields: `orderId`, status, total, currency, quantity.
- Correlation header or operation ID when present.
- Error body: stable error code and appropriate message without leaking stack traces.
- Idempotency replay semantics (same business ID, replay header if any).
- No leakage of secrets, private fields, or another tenant's data.

### AssertJ/Jackson Example

```java
ResponseEntity<String> response =
    http.postForEntity("/api/orders", request, String.class);

assertThat(response.getStatusCode())
    .isEqualTo(HttpStatus.CREATED);
assertThat(response.getHeaders().getContentType())
    .isCompatibleWith(MediaType.APPLICATION_JSON);

JsonNode body = objectMapper.readTree(response.getBody());
assertThat(body.path("orderId").asText()).isNotBlank();
assertThat(body.path("status").asText()).isEqualTo("CONFIRMED");
assertThat(new BigDecimal(body.path("total").asText()))
    .isEqualByComparingTo("250000.00");
assertThat(body.path("currency").asText()).isEqualTo("VND");
```

**Important:** `body.path("total").asText()` in this example assumes the field can be parsed as an exact decimal. If JSON uses a number and policy allows it, use `decimalValue()` rather than converting through `double` and losing precision. With Jackson `MissingNode`, `path(...).asText()` can return an empty string; if you need a clear missing-field failure, assert `hasNonNull("total")` first.

### Do Not Hardcode Random Data

If `orderId` is a server-generated UUID, do not expect a fixed string. Parse a valid UUID and then use **the ID from the response** as the key to cross-check the DB, while verifying the ID belongs to the right tenant/request; do not blindly trust the response pointing to some arbitrary row.

## 7. Durable Evidence: Reading State After Commit

Suppose the order endpoint returns 201; the test should query PostgreSQL on an independent connection after the response:

```sql
SELECT order_id,
       tenant_id,
       product_id,
       quantity,
       total_amount,
       currency,
       status
FROM orders
WHERE order_id = :orderId;
```

Verify:

- **Exactly one row** for the right `orderId`/`tenant`.
- Product, quantity, price/total, and currency match the fixture.
- Status matches the response and workflow contract.
- Related invariants, e.g., inventory decreased properly, ledger/reservation.
- No second row for the same `requestId` if the operation requires idempotency.
- Outbox/job written in the same transaction when asynchronous work exists.

### Do Not Check Generic `COUNT(*) > 0`

```java
Long count = jdbc.queryForObject(
    "SELECT COUNT(*) FROM orders",
    Long.class
);
assertThat(count).isPositive();
```

This test can pass due to a row from an earlier run. Filter strictly by **operationId, tenantId, requestId**, or specific resource ID, and maintain fixture isolation.

### Do Not Read Only Through an EntityManager Caching Entities

A JPA test calling `save` and then `repository.findById` in the same persistence context may get back an entity from the first-level cache even though it has not flushed or committed. To prove durable state:

- Wait for the production transaction to complete;
- Query via `JdbcTemplate`/a separate connection, or `entityManager.flush(); entityManager.clear();` when appropriate for scope;
- Do not treat `flush == commit`;
- For async transactions, use polling on the committed source.

`flush` can send SQL and still roll back; only a committed transaction is a durable outcome under the database contract.

## 8. `@Transactional` on JUnit Does Not Roll Back Every Boundary

A common mistake:

```java
@Transactional
@Test
void createsOrder() {
    // Sends real HTTP request to server running on RANDOM_PORT.
}
```

The **test thread's** transaction does not wrap HTTP server requests on another thread, Kafka listeners, outbox relays, or HTTP providers. When the controller returns 201, the server transaction may already have committed; JUnit's rollback at the end of the test only rolls back work inside the test method's transaction.

| Code path | Typical transaction/lifecycle |
|---|---|
| `@Transactional` test directly calling repository on same thread | May participate in test-managed transaction |
| HTTP client calling `RANDOM_PORT` | Server thread, separate transaction |
| `@KafkaListener` | Listener thread, independent container transaction |
| Background job/`@Async` | Different worker thread |
| WireMock/provider | Separate HTTP server process or fake server state |
| Redis/Kafka | Resources outside PostgreSQL transactions |
| Testcontainers service | Real database/broker, not auto-rolled back by JUnit |

**Result:** Do not use "test method rollback" as proof that mutations do not exist. Clean up by operation IDs in the real DB, reset stub/provider journals, and wait for async workers to finish before cleaning up.

## 9. What Is a Side Effect and How Is It Measured?

A `side effect` is an observable change outside a method's return value. It is not limited to "calling another API".

| Side effect | Real evidence | Insufficient if only… |
|---|---|---|
| Database write | Post-commit row/state | Verifying `repository.save` on a mock |
| Inventory reservation | Reservation row/stock invariant | Verifying `reserve()` was called |
| Payment authorization | Provider fake ledger/authorization reference | WireMock counting HTTP POSTs |
| Kafka publish | Record received by broker or durable outbox intent | Verifying `kafkaTemplate.send` |
| Kafka consume | Projection DB + inbox dedupe | Listener invocation counter |
| Cache invalidation | Re-reading via cache sees new version | Verifying `cache.evict` |
| Email enqueue | Durable mail job/outbox | Verifying email service mock |
| Email delivery | Provider mailbox/sandbox delivery receipt | Only seeing outgoing email request |
| Object storage | Object metadata/bytes exist | Verifying storage adapter method |
| Audit trail | Committed audit record with correlation | Log string or branch execution |
| Saga compensation | Participant has voided/released/refunded | Only sending compensation command |

A test should only claim what its evidence source actually guarantees. For SMS/email, a fake inbox proves the fake provider received the request, **not** that a real recipient can read it in production.

## 10. Distinguishing "Not Called" from "No Effect"

Negative scenarios often require "no order created, no charge, no event emitted". There are three levels:

1. **No invocation** in the request journal/adapter spy.
2. **No durable intent** (no outbox/job created).
3. **No business effect** (no payment/stock/order mutation).

For example: when payload quantity = -1, assert HTTP 400, no order row, no outbox row, and no payment request. If no payment request was sent yet a job was enqueued, a side effect risks happening after the test ends. Conversely, if a POST was retried due to timeout but provider idempotency kept one authorization, **invocation > 1** does not mean duplicate business effect.

### Negative Assertions Need the Right Timing

A `COUNT(*) = 0` query right when the API returns 202 can pass because the background worker has not run yet; seconds later the worker creates the forbidden effect. To assert an effect **did not** occur within the relevant window, you must:

- Identify a durable terminal workflow state or rejection;
- Wait until background processing has completed / the queue has drained;
- Observe no effect within a bounded observation window per contract;
- Never pretend to prove "never" with a single point-in-time check.

Absence in an asynchronous system is harder to prove than presence. **Scope and deadline** must be clearly stated.

## 11. Evidence Pattern for a Synchronous Order Creation Command

Assume the application contract:

- Input `CreateOrderRequest` has `productId` and `quantity`.
- Product P-100 has unit price 125000 VND and sufficient stock.
- API returns `201 Created` + `orderId`, `total`, `status=CONFIRMED`.
- In one transaction, write `orders` and `outbox_event` of type `OrderCreated`.
- Payment provider is called via HTTP adapter per contract (e.g., create authorization before marking confirmed, with idempotency).
- Outbox relay publishes after commit, not necessarily before the HTTP response.

Test matrix:

```text
Given:
  tenant T, requestId R, key K
  product P-100, unitPrice 125000, quantity 2
  payment stub accepts authorization

When:
  POST /api/orders via real embedded server

Then (synchronous boundary):
  HTTP 201, orderId O, amount 250000 VND
  DB orders has O once, tenant T, status CONFIRMED
  DB outbox has OrderCreated for O and eventId E
  Payment provider has one authorization for operation K

Eventually (asynchronous boundary):
  Kafka has corresponding event E, or downstream projection E exists
  Consumer DB/inbox marks event E processed
```

Do not lump all assertions into one `await().untilAsserted(...)` without knowing which steps are synchronous vs. asynchronous. Assert synchronous state **immediately after the response** if the contract requires it, then await the async part separately. If a synchronous assertion occasionally misses the row, that is a contract/transaction ordering bug to fix—not something to hide behind retry polling.

## 12. Integration Test Environment: Real Evidence Sources, Controlled Dependencies

To test checkout without calling production payment, a useful setup includes:

- **PostgreSQL Testcontainers:** real schema, constraints, and transactions.
- **Spring Boot RANDOM_PORT:** real HTTP server and controller/service/repository.
- **WireMock:** fake payment HTTP provider over a real socket, with request journal and scripted results.
- **Kafka Testcontainers:** when scope covers producer/broker/consumer, do not use an embedded fake to infer broker semantics.
- **JdbcTemplate:** committed readback, avoiding JPA cache.
- **Awaitility:** wait for eventual state with an explicit deadline.
- **TestRestTemplate/WebTestClient:** invoke the API through the chosen contract.

### What Remains Unverified When Using a Fake Provider

WireMock verifies HTTP protocol, request headers, retries, timeouts, and response mapping. But a fake is not the real payment system: settlement rules, fraud checks, auth, signatures, and provider sandboxes can differ. If the claim is "authorization exists", the fake must model ledger state or a test sandbox must provide a reliable reference. Do not equate `WireMock.verify(1, postRequestedFor(...))` with "a single unique authorization".

## 13. Setting Up PostgreSQL Testcontainers + WireMock with Spring Boot

The illustrative example is based on Spring Boot 3.x, JUnit 5, Testcontainers, and WireMock. The repositories, controller, schema, DTOs, and authentication fixtures are **assumed** components of the learning app; do not claim the snippet below builds on its own without them.

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderEvidenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("evidence_it");

    static final WireMockServer payment =
        new WireMockServer(
            WireMockConfiguration.wireMockConfig().dynamicPort()
        );

    static {
        payment.start();
    }

    @DynamicPropertySource
    static void dependencies(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
        registry.add(
            "payment.base-url",
            payment::baseUrl
        );
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper mapper;

    @BeforeEach
    void resetProvider() {
        payment.resetAll();
    }

    @AfterAll
    static void stopProvider() {
        payment.stop();
    }
}
```

### Lifecycle Notes

- The PostgreSQL container must be ready before the datasource creates connections; `@Container` and `@DynamicPropertySource` follow the Testcontainers/JUnit contract.
- `payment.start()` in the static initializer ensures the server is running before Spring resolves dynamic properties. You can replace this with a JUnit extension with managed lifecycle.
- `@DirtiesContext` prevents reusing a cached Spring context whose `payment.base-url` points to a stopped port in subsequent test classes, at the cost of a slower suite. Proper shared lifecycles can be used for larger suites.
- Flyway/Liquibase migrations must run within the context; do not manually create tables outside test scope in ways that drift from production schema.
- If an integration test has `@Transactional` on the class, review its rollback scope as covered in section 8.
- `payment.base-url` only configures the real HTTP adapter if it uses that property; a mock adapter will bypass WireMock.

## 14. Happy Path: Connecting Response, Order Row, and Outbox

Suppose the test app has `POST /api/orders` returning JSON `orderId`, `total`, `status`. The auth fixture supplies an authenticated tenant; tests must not blindly trust an `X-Tenant` header in production.

```java
@Test
void createOrder_responseMatchesCommittedOrderAndOutbox()
        throws Exception {

    UUID requestId = UUID.randomUUID();
    UUID tenantId = authenticatedTestTenantId();
    String key = "checkout-" + requestId;

    payment.stubFor(
        post(urlPathEqualTo("/authorizations"))
            .willReturn(okJson("""
                {"authorizationId":"auth-100","status":"AUTHORIZED"}
                """))
    );

    HttpHeaders headers = authenticatedJsonHeaders();
    headers.set("Idempotency-Key", key);

    String payload = """
        {"productId":"P-100","quantity":2}
        """;

    ResponseEntity<String> response = http.exchange(
        "/api/orders",
        HttpMethod.POST,
        new HttpEntity<>(payload, headers),
        String.class
    );

    assertThat(response.getStatusCode())
        .isEqualTo(HttpStatus.CREATED);

    JsonNode json = mapper.readTree(response.getBody());
    String orderId = json.path("orderId").asText();

    assertThat(orderId).isNotBlank();
    assertThat(json.path("status").asText())
        .isEqualTo("CONFIRMED");
    assertThat(new BigDecimal(
        json.path("total").asText()
    )).isEqualByComparingTo("250000.00");

    Map<String, Object> row = jdbc.queryForMap(
        """
        SELECT tenant_id, product_id, quantity,
               total_amount, currency, status
          FROM orders
         WHERE order_id = ?
        """,
        UUID.fromString(orderId)
    );

    assertThat(row.get("tenant_id")).isEqualTo(tenantId);
    assertThat(row.get("product_id")).isEqualTo("P-100");
    assertThat(row.get("quantity")).isEqualTo(2);
    assertThat((BigDecimal) row.get("total_amount"))
        .isEqualByComparingTo("250000.00");
    assertThat(row.get("currency")).isEqualTo("VND");
    assertThat(row.get("status")).isEqualTo("CONFIRMED");

    Long outboxCount = jdbc.queryForObject(
        """
        SELECT COUNT(*) FROM outbox_event
         WHERE aggregate_id = ?
           AND event_type = 'OrderCreated'
        """,
        Long.class,
        UUID.fromString(orderId)
    );

    assertThat(outboxCount).isEqualTo(1L);
}
```

### This Example Uses Assumed Fixtures

`authenticatedTestTenantId()` and `authenticatedJsonHeaders()` are test helpers to implement according to Spring Security/your project. `orders` and `outbox_event` are **illustrative** schemas; `product_id` could be `UUID` instead of `VARCHAR`. PostgreSQL `COUNT(*)` returns bigint, so the example uses `Long.class` and compares `1L`. Adjust schema/driver/fixtures for your project before running. Hardcoded `authorizationId` in stubs must be reset between tests or generated uniquely if the provider is stateful. Do not treat this `@Test` as runnable without application classes.

**Learning point:** It correlates the same `orderId` from response → committed DB row → outbox, and computes the expected amount from an independent fixture. In practice, add checks for the payment request and provider authorization per section 15.

## 15. HTTP Side Effects: Request Journal vs. Provider Ledger

If the Payment adapter sends `POST /authorizations`:

```java
payment.verify(
    1,
    postRequestedFor(urlPathEqualTo("/authorizations"))
        .withHeader(
            "Idempotency-Key",
            equalTo("checkout-" + requestId)
        )
);
```

This assertion proves the application **sent one HTTP request** to WireMock in that simulated scenario. It does **not** prove the production payment provider recorded only one charge, because:

- The server may receive the request and fail before committing.
- The response may be lost after the provider recorded the effect.
- Retries may produce multiple HTTP requests while the provider still records one authorization thanks to idempotency.
- A static stub returning 200 has no persistence.

### To Prove a Business Effect, the Fake Must Have State

A fake provider can maintain:

```text
ledger:
  idempotencyKey -> {authorizationId, amount, status}

POST /authorizations with key K:
  absent K -> create authorization exactly once
  existing K + same payload -> replay same authorization
  existing K + different payload -> conflict
GET /authorizations/by-key/K:
  return stored authorization state
```

The test then queries `GET /authorizations/by-key/K` or inspects the fake ledger. Pure response-stubbing WireMock only offers a request journal; use a stateful extension or a small fake HTTP service when inspecting ledger state. Clearly distinguish evidence levels; do not inflate confidence by naming a test `paymentExactlyOnce` when it only verifies one call.

### When Not to Assert Exactly One HTTP Attempt

If the retry policy handles 503 with retries, HTTP POST count may be 2–3. The contract should assert **one valid authorization**, not necessarily one network attempt. Tests can assert attempts within the retry budget and one ledger entry.

## 16. Negative Path: Error Responses Must Cross-Check Against Unwanted Side Effects

### Negative Quantity Scenario

```java
@Test
void invalidQuantity_doesNotWriteOrderOrContactPayment()
        throws Exception {

    UUID requestId = UUID.randomUUID();
    String key = "invalid-" + requestId;

    HttpHeaders headers = authenticatedJsonHeaders();
    headers.set("Idempotency-Key", key);

    ResponseEntity<String> response = http.exchange(
        "/api/orders",
        HttpMethod.POST,
        new HttpEntity<>(
            """
            {"productId":"P-100","quantity":-1}
            """,
            headers
        ),
        String.class
    );

    assertThat(response.getStatusCode().value())
        .isBetween(400, 499);

    JsonNode error = mapper.readTree(response.getBody());
    assertThat(error.path("code").asText())
        .isEqualTo("INVALID_QUANTITY");

    Long orders = jdbc.queryForObject(
        "SELECT COUNT(*) FROM orders WHERE idempotency_key = ?",
        Long.class,
        key
    );

    assertThat(orders).isZero();

    Long outbox = jdbc.queryForObject(
        """
        SELECT COUNT(*)
          FROM outbox_event
         WHERE payload->>'idempotencyKey' = ?
        """,
        Long.class,
        key
    );

    assertThat(outbox).isZero();

    payment.verify(
        0,
        postRequestedFor(
            urlPathEqualTo("/authorizations")
        )
    );
}
```

**Conditions:** This assumes only this scenario uses `payment` after `resetAll()`, and no methods sharing the journal run in parallel. If multiple operations/test contexts share the server, verifying 0 total calls is too broad: filter by idempotency key/tenant/correlation.

**Scope distinction:** This test proves the validation negative path has no DB/HTTP side effects. If the application can enqueue an async worker that hasn't executed yet, also check jobs/outbox and terminal states to prevent false greens.

### Do Not Check Only 4xx Status

A controller could save a row before detecting a validation error and returning 400; if the transaction fails to roll back properly, the row remains. Negative assertions are a core part of the lesson, not decoration.

## 17. Failure Path: Do Not Assume "5xx → Not Committed"

Suppose the order transaction commits, then the application drops the connection while sending the response. The client sees timeout/502/504 even though the order exists. Or the payment provider returns 503 after processing an authorization, or its response is lost.

Four outcome states to distinguish:

| Outcome state | Evidence | Test action |
|---|---|---|
| Definitely not executed | Validation rejects before mutation | Assert absence clearly |
| Rolled back | Transaction fails before commit; DB readback shows no effect | Retry with same operation identity if policy permits |
| Committed | Row committed and result durable | Replay/return existing result |
| Outcome unknown | Response lost at commit/provider boundary | Reconcile by requestId/idempotency key |

**Do not** write:

```java
assertThat(response.getStatusCode()).isEqualTo(HttpStatus.GATEWAY_TIMEOUT);
assertThat(orderCount()).isZero(); // unfounded assumption
```

unless the application contract guarantees timeout occurs **before any mutation is allowed to start** and the test controls that exact boundary.

### Testing Lost-Response Properly

Create a controlled test seam or network proxy **after DB commit, before the response reaches the client**:

1. Send request `key=K`.
2. Server commits order O and idempotency result.
3. Client loses response.
4. Query PostgreSQL from the test and observe O committed.
5. Resend **the same K and payload**.
6. API returns the same O; DB still has one order, provider effect is not duplicated.

A mock controller throwing an exception **before** calling the service does not prove this failure window.

## 18. Idempotency: Replayed Responses Must Match Committed State

Two attempts with the same `Idempotency-Key`:

```text
A: POST /api/orders, key K, payload P
B: POST /api/orders, key K, payload P
```

Expected outcomes per contract:

- Same order ID and business result.
- Exactly one `orders` row for (`tenant`, `key`).
- One logical payment authorization.
- One logical `OrderCreated` event (relay/consumer may see duplicate physical deliveries without duplicating business effects).
- A/B may both return `201` or B may return `200`/`202` depending on published replay semantics.

### Same Key, Different Payload

```text
A: key K, quantity=2
B: key K, quantity=3
```

B must receive a conflict per contract or be told to use another key; do not silently return A's order as the result for quantity 3. The test cross-checks:

- HTTP `409`/stable error code;
- Database still has only the original order with quantity 2;
- No additional payment/outbox;
- Stored fingerprint still matches payload A.

### Atomicity Under Concurrency

Sequential retry tests miss `check-then-insert` races. Use `CountDownLatch`/barriers for requests over `RANDOM_PORT`, with a PostgreSQL unique constraint protecting the key; assert **one DB row and one provider effect**. Which request wins must not be assumed when both race concurrently. With async claims, an `IN_PROGRESS` response can be valid and requires waiting for completion before concluding.

## 19. Outbox: "Event Intent Committed" Is Different from "Event Published"

Transactional outbox writes business state and publish intent in **one local transaction**:

```sql
BEGIN;
INSERT INTO orders (...);
INSERT INTO outbox_event (
    event_id, aggregate_id, event_type, payload
) VALUES (
    :eventId, :orderId, 'OrderCreated', :payload
);
COMMIT;
```

Then the relay reads the outbox, publishes to Kafka, and marks published. Because the relay can crash between broker ACK and updating `published_at`, the same event may be published multiple times.

### Assertions to Separate

| Stage | Evidence | Valid conclusion |
|---|---|---|
| After API 201 | `orders` + `outbox_event` committed together | Durable intent |
| After relay | Kafka record matches `eventId` | Broker received event |
| After consumer | Inbox + projection committed | Business read model updated |
| After replay | Projection still has one effect | Idempotent consumption |

Do not use `outbox.published_at IS NOT NULL` as absolute proof that the consumer processed the event. It only reflects the relay's checkpoint. Conversely, a test seeing a Kafka record with no order row indicates a dual-write inconsistency where the event was emitted before DB commit.

### Rollback Assertion

Inject a fault before commit and verify **neither order nor outbox** exists. If the order rolls back while the outbox still has an event, they are not in the same transaction or code published outside the outbox.

## 20. Kafka: Producer ACK, Consumer ACK, and DB Commit Are Not Simultaneous

An event can pass through:

```mermaid
sequenceDiagram
    participant O as Order service
    participant D as PostgreSQL
    participant K as Kafka
    participant C as Consumer
    participant R as Projection DB
    O->>D: Commit order + outbox
    O->>K: Publish OrderCreated(E)
    K-->>O: Producer ACK
    K->>C: Deliver E
    C->>R: Begin + inbox(E) + projection
    R-->>C: DB COMMIT
    C->>K: Commit group offset
```

**Three independent points in time:**

1. Producer receives ACK from broker.
2. Consumer transaction commits business effect.
3. Consumer group commits offset afterward.

If the consumer commits the DB and crashes before committing the offset, the record can replay. Idempotency/inbox blocks duplicate effects. If the offset commits before the DB commits, business effects risk being lost. Therefore tests need to combine projection readback and committed offsets when claims include consumer reliability.

### Calling `KafkaTemplate.send(...)` Alone Is Not Enough

- `send` may return a future; calling the method does not prove the future completed.
- Future success generally proves the broker acknowledged per ACK config; it does not prove the consumer processed it.
- Records carry `eventId`, `aggregateId`, schema version; tests should inspect them rather than merely checking if the payload contains an event name string.
- Topic/global offsets may contain records from other tests; filter by `eventId`/dedicated group.

## 21. Integration Testing with Real Kafka and Eventual Projections

When verifying broker and consumer, start Kafka Testcontainers with pinned library versions, and configure `spring.kafka.bootstrap-servers` via `@DynamicPropertySource` or appropriate Spring Boot service connection.

A **skeleton** (not runnable without declaring Kafka container/topic/schema):

```java
@Testcontainers
@SpringBootTest
class OrderProjectionIT {

    // @Container
    // static KafkaContainer kafka = ...;
    // Kafka image/module depends on Testcontainers version.

    @DynamicPropertySource
    static void dynamicDependencies(
            DynamicPropertyRegistry registry) {
        // registry.add(
        //     "spring.kafka.bootstrap-servers",
        //     kafka::getBootstrapServers
        // );
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired KafkaTemplate<String, String> kafkaTemplate;

    @Test
    void createdEvent_isEventuallyReflectedInProjection() {
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();

        // Publish real OrderCreated with eventId and orderId.
        publishOrderCreated(eventId, orderId);

        await().atMost(Duration.ofSeconds(15))
            .pollInterval(Duration.ofMillis(100))
            .untilAsserted(() -> {
                Long count = jdbc.queryForObject(
                    """
                    SELECT COUNT(*)
                      FROM order_projection
                     WHERE order_id = ?
                       AND source_event_id = ?
                    """,
                    Long.class,
                    orderId, eventId
                );

                assertThat(count).isEqualTo(1L);
            });
    }
}
```

`publishOrderCreated(...)` is an assumed helper. To claim Kafka is tested, you **must** start the real broker, create the topic/listener group, serializer, schema, and consumer. Do not leave the Kafka container/properties commented out and claim Kafka integration PASS.

### Why Use Awaitility Here?

The projection is updated asynchronously after the HTTP/API or producer succeeds. An immediate query might not see the row yet; this is not necessarily a bug if the contract is eventual consistency. Awaitility waits for a **business condition** with a deadline instead of guessing with `Thread.sleep(1000)`.

### When Not to Use Awaitility

If the `201` API claims the order row **committed synchronously** before the response, an absent order row immediately after the response is a defect. Using Awaitility to "wait for the row" can hide a bug where the response returns before commit. Poll only boundaries with eventual semantics.

## 22. Kafka Offset and Inbox Evidence When Testing Duplicates/Replay

Suppose `OrderCreated` is delivered twice. The test needs to:

1. Publish event E with `eventId=E`.
2. Wait for the consumer to write the projection and inbox E.
3. Publish **event E again** with the same eventId (the Kafka record offset may differ).
4. Wait for the consumer to process the second delivery using an appropriate completion marker/test probe or committed offset.
5. Query projection: one order-effect, no double-count increment.
6. Query inbox: one marker for (`consumerName`, E), if that pattern is used.

```sql
SELECT COUNT(*)
FROM consumed_event
WHERE consumer_name = :consumer
  AND event_id = :eventId;
```

### Do Not Treat Offset by Itself as Business Success

`AdminClient.listConsumerGroupOffsets(groupId)` can observe committed offsets per partition, however:

- The group must have an assignment and the offset must have committed.
- In Kafka, the committed offset is the **next position**, not the offset of the last processed record.
- Auto-commit/error handlers can advance the offset even if the business effect failed.
- A DLT may record a failed record and the listener moves on; that is not business success.

Combine group offsets with DB readback/inbox. Use dedicated group/topic namespaces, compare offsets using your test event's `RecordMetadata`, and do not assert absolute offsets `0`/`1` on topics with other data.

## 23. Do Not Compare Every Event Count Strictly to 1

At-least-once delivery can produce multiple **transport attempts**:

```text
Outbox row:          1
Kafka records E:     2 (relay retry)
Consumer attempts:   2
Inbox marker E:      1
Projection effect:   1
Payment ledger:      1 authorization
```

If the contract declares at-least-once, `Kafka records E = 2` is not necessarily a bug. "Exactly once" is typically a **business invariant** (projection and charge are not duplicated), not a claim that every hop had a single network invocation.

### Define Before Asserting

| Unit | What to count | What expectation to set |
|---|---|---|
| Logical user operation | `operationId` | 1 |
| Database order | `tenant + requestId` | 1 |
| Outbox intent | `eventId` | 1 per design |
| Broker record | topic-partition-offset | May be ≥1 on retry/republish |
| Consumer delivery | attempts | May be ≥1 |
| Inbox applied event | consumer + eventId | 1 |
| Provider POST attempts | request journal | May be ≥1 |
| Provider authorization | ledger/idempotency key | 1 |

Avoid setting transport count == business count when the architecture has retries. When the app contract promises at most one HTTP attempt (e.g., validation fails), verifying zero/exact has value; for failure recovery, stay true to the semantics.

## 24. Negative Assertions in Asynchronous Workflows

### Case: API Returns 400 While a Queue Worker Still Has an Old Event

A test sends an invalid request and immediately queries the DB getting `COUNT=0`, which passes—yet a job was enqueued and the worker commits later. To verify **no unauthorized effect is created**, check:

- Is the invalid request rejected **before** durable enqueueing?
- Is there an `outbox_event`/job row?
- Can any worker be triggered by events from this request?
- Has the pipeline reached a terminal no-work/error state?
- What is the observation window per SLA?

### Appropriate Techniques

- Assert outbox/job absence **after the request transaction ends**.
- If a message/event exists, wait for the consumer to reach a terminal state and inspect the DB.
- Use a controlled barrier between enqueue and consumer to catch "enqueued despite validation failure".
- Do not infer "no row seen in 100ms" means no effect forever.

### Finite Negative Evidence

A test can prove no record with `requestId=R` exists **at a point in time** or **after a defined terminal state**, not absolutely "never" without an invariant/guard preventing later paths. Tying negative assertions to database constraints or durable state is stronger than an arbitrary wait window.

## 25. Transaction Rollback and Partial Failure: Three Sources of Evidence

Example use case:

1. Insert order.
2. Insert inventory reservation.
3. Insert outbox.
4. Commit.

Inject a fault at step 3. Expected result if all three writes share one transaction:

```text
HTTP: 5xx or domain error per contract
orders:             0 rows for requestId R
inventory_reserve:  0 rows for requestId R
outbox_event:       0 rows for requestId R
```

If the test only checks `orders=0`, it could miss an orphaned reservation or outbox row. The invariant must cover **the entire write set**.

### Suppose Payment Was Called Externally Before the Error

A DB rollback does not roll back the Payment provider. The test must check:

- Was an authorization created?
- Does the app have a durable compensation/void intent?
- Was the provider voided successfully or is it retrying?
- Did the API return a reconcilable state?

Do not conclude system-wide transaction atomicity when external HTTP side effects exist.

### Isolation Fault Injection

Add a test-only hook at the boundary after DB mutation before commit, or after provider success before persisting the result. Use latches/barriers rather than `Thread.sleep` hoping the fault hits the right window. Hooks must not alter production logic or accidentally commit when a rollback is expected.

## 26. Saga: Response Does Not Mean All Compensation Steps Finished

Suppose shipment creation fails after Inventory reserve and Payment authorize:

```mermaid
sequenceDiagram
    participant API as Order API
    participant O as Saga Orchestrator
    participant D as Saga DB
    participant P as Payment
    participant I as Inventory
    API->>O: Start saga
    O->>D: Store saga + outbox
    O->>P: Authorize
    P-->>O: Authorized
    O->>O: Shipping failed
    O->>P: Void authorization
    P-->>O: Voided
    O->>I: Release reservation
    I-->>O: Released
    O->>D: Commit COMPENSATED
```

While compensating, intermediate states can remain:

- Order `PENDING_CANCELLATION`.
- Payment authorization active.
- Inventory reservation active.
- Saga `COMPENSATING_PAYMENT` or `COMPENSATING_INVENTORY`.

Asserting "API returned 409/500, no order remains" may violate the business model; the order stays for audit and compensation. Tests should cross-check **after the terminal state**:

| State | DB | External provider |
|---|---|---|
| `COMPENSATING_PAYMENT` | Saga compensating, incomplete | Payment may still be active |
| `COMPENSATING_INVENTORY` | Void confirmed, release pending | Payment voided; inventory may still be reserved |
| `COMPENSATED` | All required compensations confirmed | Payment voided, reservation released |
| `MANUAL_REVIEW` | Unhandled compensation error | External state may still be partial |

**Core point:** do not mark `COMPENSATED` merely because a `VoidPayment` command was written to the outbox. Participant confirmation and matching business state are required.

## 27. Data Consistency: Response, Read Replica, and Cache

A test reading the DB through a **read replica** with replication lag may not see a row right after a write, even though the primary committed. If the contract promises `read-your-writes` through the API, the test must verify the API or storage path guarantees that consistency. Without that guarantee, eventual semantics must be explicit.

### Three Different Read Sources

| Where you read | What it may return | How to assert |
|---|---|---|
| Primary PostgreSQL | Latest committed data per isolation | Synchronous readback |
| Read replica | Delayed data | Poll within consistency budget, verify replication |
| Redis/cache | Stale or un-invalidated data | API read path, version/TTL |
| Elasticsearch/search index | Eventually indexed | Await matching document/version |
| Consumer projection DB | Eventually updated | Await source event ID |

A successful `POST` followed immediately by `GET` returning 404 is a bug if the contract requires read-your-writes; or acceptable if the API specifies an eventual read model. Do not guess.

### Cache Invalidation Must Be Verified Through a Real Client

`verify(cache).evict(orderId)` only proves a method call. If the cache key has a bug or Redis TTL is not updated, GET can still return stale data. Tests should:

1. Seed the old version of the order into the cache through the real path.
2. Update the order via the API.
3. GET through the read path being verified.
4. Assert the new version returns (or within the eventual consistency contract).
5. Query the DB to confirm the primary source committed.

## 28. Data Comparisons: Semantic Equality Instead of Raw String Equality

Not every field needs byte-for-byte `isEqualTo`.

| Data | Risk | Comparison to use |
|---|---|---|
| `BigDecimal` | `250000.0` vs. `250000.00` differ in scale | `isEqualByComparingTo` if contract does not fix scale |
| `Instant`/`OffsetDateTime` | Different offsets represent same instant | `toInstant()` and appropriate precision |
| UUID | Case differences, formatting | Parse UUID then compare identity |
| JSON object | Field order is insignificant | `JsonNode`/JSONPath |
| JSON array | Order may be significant | Choose ordered/unordered per contract |
| Database timestamp | Microseconds vs. Java nanoseconds | Contract precision |
| Error messages | Localization changes text | Stable `error.code` |
| HTTP headers | Dynamic Date/Request-ID | Assert meaningful fields |
| Kafka records | Offset changes on republish | `eventId` and payload schema |

### Do Not Over-Normalize

If the contract **requires** currency scale 2 or sorted order line items, the test must assert it. If the wire API mandates ISO UTC with `Z`, string assertions at the serialization boundary are meaningful too. Use semantic comparison for non-significant formatting; use strict comparison for **published** formatting.

### Canonical Amounts

```java
BigDecimal responseTotal = new BigDecimal(
    responseJson.path("total").asText()
);

BigDecimal dbTotal = (BigDecimal) row.get("total_amount");

assertThat(responseTotal)
    .isEqualByComparingTo(dbTotal);
assertThat(dbTotal)
    .isEqualByComparingTo("250000.00");
```

Comparing only response to DB still passes when both share the same wrong value. You need an **independent oracle** from the fixture/contract in addition to cross-layer equality.

## 29. Correlated Evidence: operationId, eventId, requestId

Never fetch the "latest" row:

```sql
SELECT * FROM orders ORDER BY created_at DESC LIMIT 1;
```

Parallel CI, async processing, clock precision, and concurrent requests make this unreliable. Each scenario needs its own IDs:

| Identifier | Role |
|---|---|
| `requestId` | One HTTP attempt |
| `operationId`/idempotency key | One logical user operation |
| `orderId` | Domain entity |
| `eventId` | One logical event, stable across redelivery |
| `correlationId` | Link traces/logs across systems |
| `causationId` | Event/command that spawned the next event |
| `providerReference` | Reconcile external state |
| `sagaId` | One distributed workflow |

### Tracing the Same Operation

```text
HTTP request       operationId=K, requestId=R1
orders row         operationId=K, orderId=O1
outbox event       eventId=E1, aggregateId=O1, operationId=K
Kafka record       eventId=E1, key=O1
consumer inbox     consumer=projection, eventId=E1
projection row     orderId=O1, sourceEventId=E1
payment ledger     providerRef=A1, idempotencyKey=K:authorize
```

Test diagnostics can print IDs on failure, but do not log bearer tokens, payment card data, raw PII, or secrets.

## 30. Avoiding Self-Inflicted Test Pollution Through Fixtures

### Do Not Use Fixed Colliding Data

`orderId="O-1"` across tests collides under parallel runs or retained data. Use `UUID.randomUUID()` for **identity**, while keeping expected **business values** (quantity, price, status) deterministic for easy verification.

### Watch Seed Transactions

If JUnit `@Transactional` seeds a product without committing, the HTTP server thread cannot see it, causing unexpected failures. Seed via committed transactions or `TransactionTemplate`/`@Sql` with a clear lifecycle.

### Clean Up After Async Workers

Do not delete the order/outbox before the consumer finishes; late events can create "orphan" rows. Wait for terminal state and stop consumers before cleaning schema. With per-test Testcontainers, container teardown handles isolation, though port and Spring context reuse must be considered.

### Reset WireMock in the Right Scope

`payment.resetAll()` clears stubs and the request journal. If test classes run in parallel against a shared `WireMockServer`, resetting can break another test. Choose one server per test class or correlation-based isolation with managed lifecycle.

### Avoid Mocking the Evidence Source You Want to Verify

If the goal is PostgreSQL commit, do not `@MockitoBean OrderRepository`. If the goal is the HTTP Payment adapter, do not `@MockitoBean PaymentGateway`. Mock only boundaries **outside the scope of proof**, and clearly document the remaining scope.

## 31. Assertion Helpers Should Not Hide Evidence

A good helper clarifies intent:

```java
void assertCommittedOrder(
        UUID orderId,
        UUID tenantId,
        BigDecimal expectedTotal) {

    Map<String, Object> row = jdbc.queryForMap(
        """
        SELECT tenant_id, total_amount, status
          FROM orders
         WHERE order_id = ?
        """,
        orderId
    );

    assertThat(row.get("tenant_id")).isEqualTo(tenantId);
    assertThat((BigDecimal) row.get("total_amount"))
        .isEqualByComparingTo(expectedTotal);
    assertThat(row.get("status")).isEqualTo("CONFIRMED");
}
```

By contrast, an `assertSuccess()` helper that only runs `assertThat(count).isPositive()` hides all meaning. Good helpers:

- Use specific IDs.
- Print helpful expected/actual info on failure.
- Do not mutate state while asserting.
- Do not automatically retry synchronous outcomes to mask races.
- Do not reuse production code to compute the oracle.
- Distinguish `assertCommittedOrder`, `awaitProjection`, and `assertNoPaymentEffect`.
- Contain no unexplained `Thread.sleep`.

### Bounded Awaitility Helper

```java
void awaitProjection(UUID eventId, UUID orderId) {
    await()
        .atMost(Duration.ofSeconds(15))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            Long count = jdbc.queryForObject(
                """
                SELECT COUNT(*) FROM order_projection
                 WHERE order_id = ?
                   AND source_event_id = ?
                """,
                Long.class,
                orderId, eventId
            );
            assertThat(count).isEqualTo(1L);
        });
}
```

On timeout, dump the state of that exact `eventId` (outbox, inbox, DLT, consumer assignment) to distinguish a broken test environment from a product defect. Do not increase timeouts endlessly instead of finding the cause.

## 32. Choosing Test Boundaries: Slice, Service, Full Context

| Test scope | What is real? | Valid evidence | Not proven yet |
|---|---|---|---|
| Controller unit / `@WebMvcTest` | MVC mapping, validation | HTTP status/body with mocked service | Transaction/DB/provider |
| `@DataJpaTest` + PostgreSQL | JPA/repository/SQL | Mapping, constraints, queries, transactions | Full API, Kafka, HTTP provider |
| `@SpringBootTest` service+DB | Spring services, DB | Business transaction/outbox | TCP server if not RANDOM_PORT |
| `@SpringBootTest(RANDOM_PORT)` + DB | HTTP server, service, DB | Response ↔ committed state | Provider/broker if mocked |
| Full integration + WireMock | Real HTTP provider adapter to stub | Request/retry/status mapping | Real production provider semantics |
| Full integration + Kafka TC | Real broker/listeners | Publish/consume/offset + downstream DB | Multi-broker topology if single broker |
| End-to-end staging/sandbox | Multiple deployed services | Closer to real operational contract | Never guarantees every failure window |

Do not pick full context for every small check if a repository slice test provides enough oracle. Yet for this lesson's topic, you need at least one test **cross-checking the response against the database and real side effects** to demonstrate cross-boundary rigor.

## 33. Fault Injection to Verify Post-Incident Evidence

Each fault clarifies an invariant:

| Fault window | What can happen | Required assertion |
|---|---|---|
| Before DB transaction | Validation/security reject | No row/intent/provider call |
| After `INSERT orders` before commit | Transaction rollback | Orders/outbox/stock roll back together |
| After commit before HTTP response | Client loses response | DB still has one order, retry replays |
| After outbox commit before publish | Pending event | Relay restart emits event |
| After Kafka producer ACK before mark published | Duplicate publish | Consumer effect still once |
| After consumer DB commit before offset commit | Record replay | Inbox dedupe, projection not doubled |
| After provider success before local persist | Outcome unknown | Reconcile same key, no double authorization |
| When Saga compensation provider fails | Partially compensated | Do not mark terminal success |
| Read model updates slowly | Eventual consistency | Await within deadline, do not mask synchronous inconsistency |

### Controlling Faults in the Right Place

Use test hooks/latches at transaction boundaries, WireMock faults/timeouts, Toxiproxy for networks, or stop/restart listeners per contract. `Thread.sleep(200)` does not prove a crash happened inside the right failure window. If fault injection never actually fires, the test must fail/report blocked, never PASS.

### When the Test Environment Fails

Unavailable Docker daemon, migration errors, unassigned Kafka listener, or WireMock port conflicts are **test setup failures**, not proof of buggy business logic. Classify them clearly in CI reports.

## 34. Investigating False Greens and False Reds

| Symptom | Likely cause | How to verify |
|---|---|---|
| Test 201 PASSES yet order is missing | Only asserted HTTP | JDBC readback by response ID |
| Test 201 PASSES yet payment called twice | Side effect not asserted | Provider ledger/journal by key |
| Test 400 PASSES yet outbox has row | Mutation before validation | Assert negative write set |
| Test `count > 0` PASSES without creating row | Old fixture data | Filter by operationId/test namespace |
| DB test passes yet Kafka event never arrived | Checked only outbox | Broker + consumer projection |
| Kafka consumer test PASSES yet projection missing | Checked only listener invoked/offset | Query projection + inbox |
| Intermittent 404 after 201 | Read replica lag/response before commit | Check consistency contract & source |
| Test fails because `250000.0 != 250000.00` | BigDecimal scale | Semantic compare or contract scale |
| Test fails because timestamp offsets differ | Same instant, different representation | Compare `toInstant()` |
| Test fails under parallel runs | Shared key/server/journal/reset | Per-test isolation and correlation |
| Test passes with `@Transactional` yet server row persists | Rollback on different thread | Clean up at the right boundary |
| Test polls forever | Consumer not assigned, DLT, missing outbox | Inspect lifecycle/offset/DB |
| Test always sees right entity | First-level JPA cache | Fresh connection/JdbcTemplate readback |
| Test verifies mocked adapter | No real HTTP/network | WireMock and real adapter |
| Test asserts Kafka record count == 1 and fails | At-least-once transport replay | Assert logical event and one business effect |

**Read assertions like an argument:** "Because X, Y, Z are verified from independent sources, we can conclude W." Concluding "all side effects succeeded" from a status code alone is an invalid leap.

## 35. Case Study: 201 Created, Yet Fulfillment Never Receives the Event

### Symptom

The checkout endpoint returns 201 and the order row exists. Yet the fulfillment service never creates a shipment. Possible causes:

- Order committed, but direct Kafka publish failed; no outbox exists.
- Outbox exists, but the relay never published.
- Kafka received the record, but the consumer group was never assigned.
- Consumer deserialization failed and routed to DLT.
- Consumer ran, but the projection transaction rolled back.
- Consumer committed the offset before writing the DB, then crashed.
- Event payload lacked tenant/orderId or had an incompatible schema.

### Breaking Down the Evidence

```mermaid
flowchart TD
    A["HTTP 201"] --> B{"Order row committed?"}
    B -->|"No"| X["API/transaction contract bug"]
    B -->|"Yes"| C{"Outbox row present?"}
    C -->|"No"| Y["Missing durable intent"]
    C -->|"Yes"| D{"Kafka record E visible?"}
    D -->|"No"| R["Relay/publish failure"]
    D -->|"Yes"| F{"Consumer inbox/projection?"}
    F -->|"No"| G["Listener/deserialize/DLT/DB failure"]
    F -->|"Yes"| H["Full evidence chain satisfied"]
```

You need `eventId=E` propagated across systems. Reading a log "published event" without broker ACK or DB state is insufficient. Read back at the right boundary: orders, outbox, topic/group, inbox, projection.

### Upgrading the Regression Test

Create a test-specific event E; verify synchronous order/outbox after 201; await Kafka consumer projection; on failure, report the last reached boundary. A good test not only catches the bug, it narrows down "which hop lost it".

## 36. Case Study: HTTP 504, Yet Payment Already Authorized

### Sequence

1. Client sends `POST /orders` with key K.
2. Payment provider receives `Authorize(K)` and creates authorization A1.
3. Provider response is lost; app does not know the outcome.
4. API returns timeout or pending status.
5. Client retries key K.

### Wrong Assertion

`assert HTTP 504; assert provider authorization count == 0`.

### Right Assertion Under a Safe Contract

- The provider fake ledger contains A1 if fault injection simulated success-then-lost-response.
- Application persists durable `OUTCOME_UNKNOWN`/reconciliation intent instead of assuming definite failure.
- Retry uses the same key K or queries the provider by K.
- After recovery, the order has one authorization reference A1.
- No A2 is created; the final response reflects verified state.
- If the Saga cannot reconcile, it enters pending/manual review rather than falsely marking `COMPLETED` or `COMPENSATED`.

This illustrates why **an error response is not enough to infer no side effect**, and why tests need provider state beyond a request journal.

## 37. Practice Lab: Building an Evidence Matrix for an Order API

**Context:** Spring Boot with REST endpoint, PostgreSQL, transactional outbox, Kafka consumer updating a projection, and HTTP Payment adapter. Tests use JUnit 5, Spring TestContext, PostgreSQL/Kafka Testcontainers, and WireMock with appropriate simulated state.

### Lab A — Happy Path

**Given:** tenant T, product P price 125000 VND, quantity 2, payment authorizes successfully.

**When:** send POST with `Idempotency-Key=K`.

**Then:**

- Response `201`, `Location` matches ID, body total 250000 VND.
- PostgreSQL has exactly one order O for T/P, quantity 2, total 250000.
- One outbox intent `OrderCreated(E)` matching O.
- Payment provider has authorization with right amount and key.
- After relay/consumer: projection for E exists with right order ID/status.
- No extra rows/effects for the same K.

### Lab B — Validation Failure

**Given:** negative quantity.

**When:** POST with valid auth.

**Then:** 400/422 with clear code; no order, no outbox, no payment call. If async behavior exists, verify absence after the terminal boundary.

### Lab C — Duplicate Request

**Given:** K/P already completed.

**When:** retry same K/P plus concurrent requests with the same key.

**Then:** one order, one logical payment authorization, one logical domain event; responses follow replay/in-progress policy.

### Lab D — Payload Mismatch

**Given:** K/P1 created an order with quantity 2.

**When:** K/P2 with quantity 3.

**Then:** conflict; order P1 unchanged, no extra outbox/provider effect.

### Lab E — Kafka Replay

**Given:** `OrderCreated(E)` already wrote projection.

**When:** deliver same E a second time (possibly different broker offset).

**Then:** consumer inbox has one marker; projection effect once; group offset advances per policy.

### Lab F — Payment Timeout After Success

**Given:** fake provider records authorization A1 then drops the response.

**When:** client/app retries with key K.

**Then:** reconciliation finds A1; no A2 created; persisted order/provider reference consistent.

### Lab G — Mid-Transaction Rollback

**Given:** inject fault after inserting order and before committing outbox.

**When:** use case fails.

**Then:** no order/stock reservation/outbox remains for that operation; no external effect if contract forbids calling out before commit.

### Lab H — Saga Compensation

**Given:** shipping fails after inventory reserved and payment authorized.

**When:** orchestrator compensates.

**Then:** before terminal state, intermediate evidence exists; after `COMPENSATED`, DB state, payment void, and inventory release align; if compensation fails, `MANUAL_REVIEW` instead of false success.

### Evidence Sheet

| Boundary | Expected | Probe | Timing |
|---|---|---|---|
| HTTP | Status, body, Location | TestRestTemplate + Jackson | After response |
| Domain DB | Order/amount/status | JDBC query by orderId | After commit |
| Side-effect intent | Outbox/job present or absent | JDBC query by operationId | After commit |
| Payment adapter | Correct request/headers | WireMock journal | After HTTP step |
| Payment outcome | Real auth/void in fake ledger | Query provider by key | After provider completion |
| Kafka publish | Record E | Broker consumer/metadata | Eventually |
| Kafka processing | Projection/inbox | DB readback | After listener commit |
| Failure cleanup | No partial writes | Query all write tables | After rollback |
| Idempotency | One logical effect | Unique operation rows + provider | After retry/terminal |
| Compensation | Right eventual state | Saga DB + participant state | After completion |
| CI diagnostics | Non-sensitive correlation IDs + errors | JUnit report/logs | On failure |

**Pass criteria:** at least one test spanning real HTTP → PostgreSQL commit → outbox and one real side-effect boundary; plus one negative test proving no invalid effect. If the product uses Kafka, include consumer/projection assertions rather than only verifying the publish method.

## 38. Pre-Merge Review Checklist

- [ ] Scenario has clear contracts for status, body, state, and side effects?
- [ ] Expected values are independent of business implementation, not calling production calculation back?
- [ ] Response checked for **specific** status, schema, headers, and business values?
- [ ] ID from response used to verify the row belongs to the right tenant/request?
- [ ] DB readback checks committed state, not just an entity in JPA cache?
- [ ] Not relying on test-thread `@Transactional` rollback for HTTP server/listener/provider?
- [ ] Assertions cover the entire write set and constraints, not just one row?
- [ ] Positive path verifies source-of-truth amount, status, currency, and invariants?
- [ ] Negative 400/403/409 paths create no forbidden order/outbox/payment effects?
- [ ] Async absence assertions have clear terminal boundary/deadline, not just an immediate query?
- [ ] Distinguishes call invocation, transport acceptance, and business completion?
- [ ] WireMock journal verifies request/headers, while provider fake ledger or sandbox verifies effect?
- [ ] Retries may create multiple transport attempts while business effect stays one per contract?
- [ ] Outbox intent and Kafka publish are not conflated?
- [ ] Producer ACK distinguished from consumer DB commit and group offset commit?
- [ ] Kafka replay/at-least-once checked via eventId/inbox/projection?
- [ ] DLT/failure isolation is not counted as business success?
- [ ] Synchronous boundaries asserted immediately, not hidden behind Awaitility?
- [ ] Eventual projections awaited with proper condition and deadline?
- [ ] Saga compensation marked terminal only after participant effects are confirmed?
- [ ] HTTP 5xx/timeouts not assumed to mean zero side effects?
- [ ] Idempotency key, operationId, eventId, and provider reference correlated across boundaries?
- [ ] BigDecimal, timestamps, UUIDs, and JSON compared per contract semantics?
- [ ] Tests isolate data via tenant/UUID/topic/group/schema, not relying on "latest row"?
- [ ] WireMock resets do not break parallel tests or erase extra requests?
- [ ] Cleanup runs after jobs/listeners reach terminal state?
- [ ] Fault injection actually fires and shows evidence of the right failure window?
- [ ] Real PostgreSQL/Kafka Testcontainers used if the test claims to verify those boundaries?
- [ ] CI discovers and runs required ITs rather than silently skipping?
- [ ] Failures include diagnostics by operationId without logging secrets/PII?

## 39. Self-Check Questions

**1. Why is HTTP 201 insufficient to prove order creation succeeded?** Because the response can be produced before commit, contain the wrong body, fail to write durable state, or miss mandatory side effects.

**2. If `response.total` equals `db.total`, does that prove the price is right?** Not yet; both could be wrong together. An independent oracle from fixture/contract is needed.

**3. Is `verify(repository.save)` evidence of a DB commit?** No. It only proves a method was called in a test using a mock/spy.

**4. How does reading via JDBC on a fresh connection help?** It verifies post-commit state and bypasses first-level persistence context caching.

**5. Does `@Transactional` on JUnit roll back a Kafka listener or HTTP server on another thread?** No. They run in independent transactions.

**6. Is checking for no order immediately after 202 enough to prove no effect?** Not if the worker hasn't run yet; terminal state/deadline and durable intent assertions are required.

**7. Why does a request journal not equal payment authorization?** Sending HTTP does not guarantee the provider created/committed the effect; ledger/query outcome is needed.

**8. Does at-least-once Kafka mandate a record appears only once?** No. Redelivery can be valid; business effects and inbox must prevent duplicates.

**9. Does a Kafka producer ACK prove the consumer processed successfully?** Not yet. It only belongs to the producer/broker boundary.

**10. Does a consumer group committed offset prove the projection committed?** No. Auto-commit or error handlers can advance it; verify against the DB.

**11. Why does the outbox row matter after 201?** It proves publish intent was durably persisted with the business transaction when using transactional outbox.

**12. On 5xx after a payment timeout, can you assert no charge occurred?** No if the outcome is unknown; reconcile via key/provider reference.

**13. When is Awaitility appropriate?** For eventual consistency contracts: Kafka projections, async jobs, compensation—never to hide a synchronous commit bug.

**14. Why is filtering SQL by operationId better than counting every row?** It prevents earlier or parallel test data from causing false greens.

**15. Are `BigDecimal("250000.0")` and `BigDecimal("250000.00")` differing in scale always a bug?** No if the contract only cares about numeric value; use `compareTo`/semantic assertions appropriately.

**16. Response, DB, and provider all share the same orderId, yet provider amount is wrong; should the test pass?** No. Assert each business field independently, not just correlation IDs.

**17. Does a DLT record mean the event was processed successfully in business terms?** No. It may simply be isolating a failed record.

**18. Can Saga state `COMPENSATING` already be called `COMPENSATED`?** Not yet. Wait for confirmation of all required compensation actions.

**19. Does a controller test with a mocked gateway prove the HTTP provider adapter?** No. You need the real adapter calling an HTTP stub/socket.

**20. What is the central question when reading a suite of integration assertions?** **What evidence does each conclusion rely on, which boundary does that evidence belong to, and is anything unproven being implicitly assumed?**

**Conclusion:** Cross-checking HTTP responses against **committed data state** and **business side effects** is the foundation of reliable integration testing. A green response does not replace database readback; a method call does not prove external effects; a broker ACK does not prove consumer completion; an error response does not guarantee zero side effects. Define an independent oracle, clear completion boundaries, cross-system correlation IDs, positive and negative invariants, and collect evidence directly from PostgreSQL, Kafka, HTTP providers, and read models. With JUnit, Spring TestContext, Testcontainers, WireMock, isolated fixtures, and bounded Awaitility, your test suite will catch discrepancies that status-only assertions miss while providing precise CI diagnostic evidence.
