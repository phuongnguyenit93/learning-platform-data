# Designing Empty-Data, Duplicate-Data, and Boundary-Value Scenarios

> **Chapter:** Scenario Design  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Scope:** Designing integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies; using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a CI-stable test suite.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **empty data**, **nonexistent data**, **missing input data**, and **data created asynchronously that has not yet appeared**.
2. Design **duplicate data** scenarios covering business keys, request retries, event replays, and concurrent operations; identify exactly what to verify in the database and broker.
3. Apply **boundary value analysis** to inputs, data states, and system operating conditions.
4. Translate requirements into scenario tables with **Given–When–Then**, fixtures, expected HTTP responses, and observable **postconditions**.
5. Write and stabilize JUnit tests with Spring TestContext, Testcontainers, isolated data, and CI-appropriate cleanup.

## 1. Why Are These Three Scenario Groups Critical in Integration Testing?

A test that merely sends a valid request, gets `201 Created`, and stops often misses failures at the seams between components. When data is empty or duplicated, the most error-prone boundaries surface: controllers transform data wrong; services mishandle `null`; repositories return empty lists; databases reject `UNIQUE` or `CHECK` constraints; two requests read stale state simultaneously; or consumers receive redelivered messages and write duplicates.

In **unit tests**, you can mock a repository to return `Optional.empty()` or throw an exception. In **integration tests**, you must prove what actually happens when code executes through the real layers and dependencies. Therefore, a solid scenario typically covers three facets of outcomes:

- **Interface:** HTTP status, error code, response body, published or unpublished messages.
- **State:** record counts, remaining values, preserved constraints, proper transaction commits/rollbacks.
- **Repeatability:** repeating requests/events, running concurrently, or re-running still preserves business rules.

### Diagram of Where to Place Assertions

```mermaid
flowchart LR
    T[JUnit Test] --> A[HTTP API]
    A --> S[Application Service]
    S --> R[Repository]
    R --> DB[(PostgreSQL)]
    S --> P[Publisher]
    P --> K[(Kafka)]
    K --> C[Consumer]
    C --> B[(Target System DB)]
    T -. Check response .-> A
    T -. Check state .-> DB
    T -. Check eventual state .-> B
```

Conclude that the system handles messages properly only when **the consumer and downstream outcomes** are actually part of the test setup. Checking that an event was published to Kafka does not prove the receiving side finished processing it.

## 2. Running Example and Business Contract

Suppose an **Inventory Reservation** service manages stock quantities and reserves items for orders. Assumed APIs:

| API | Purpose |
|---|---|
| `POST /v1/reservations` | Reserve `quantity` units of `sku` for `orderId`. |
| `GET /v1/reservations?orderId=...` | Return the list of reservations for an order, `[]` if none exist. |

Sample request:

```json
{
  "orderId": "ORD-1001",
  "sku": "SKU-42",
  "quantity": 2
}
```

**Business conventions in this lesson** (confirm against the real contract during implementation):

- `sku` must exist in the `stock` table; `quantity` is a positive integer.
- A reservation is created only when available stock is **greater than or equal to** `quantity`.
- First successful creation returns `201` with `{ "reservationId": "...", "status": "RESERVED" }`; available stock drops by exactly `quantity`.
- Resending the **same `orderId` with the same request payload** returns `200` and the **same `reservationId`**, without deducting stock again (idempotency by `orderId`).
- Reusing `orderId` while changing `sku` or `quantity` returns `409` with `code=IDEMPOTENCY_CONFLICT`, leaving saved state unchanged.
- Nonexistent SKU returns `404` with `code=SKU_NOT_FOUND`; insufficient stock returns `409` with `code=OUT_OF_STOCK`; quantity `0` or negative returns `400` with `code=INVALID_QUANTITY`.
- Querying a list with no matches returns `200` with `[]`. Returning `404` for a **nonexistent single resource** is another valid convention and must be distinguished from an empty list.

This is an **intentionally illustrative contract**, not a universal HTTP standard for every project. When writing tests for an existing application, take status codes, payloads, and idempotency rules from the agreed specification rather than forcing another system to match this example's values.

A condensed relational schema:

```sql
CREATE TABLE stock (
    sku VARCHAR(100) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE reservations (
    reservation_id VARCHAR(100) PRIMARY KEY,
    order_id VARCHAR(100) NOT NULL UNIQUE,
    sku VARCHAR(100) NOT NULL REFERENCES stock(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(20) NOT NULL
);
```

`UNIQUE(order_id)` helps prevent two reservations for the same order; however, the constraint alone is **not enough** to return an idempotent response or prevent overselling when two different orders arrive concurrently. Application code must coordinate request checks, transactions, conditional stock updates, and response generation properly.

## 3. Designing Empty-Data Scenarios

### 3.1. Distinguish at Least Four States

| State | Example | Risk to Detect | Check |
|---|---|---|---|
| **Empty result set** | `GET` reservations for an `orderId` never ordered before | Mapping `null` instead of empty list, wrong HTTP status, JSON mapping bug | `200` and `[]` per contract; DB has `0` matching rows |
| **Nonexistent target entity** | `POST` reserving a SKU absent from `stock` | Service dereferences `null`, auto-creates SKU, returns unintended `500` | `404 SKU_NOT_FOUND`; no reservation created or stock altered |
| **Missing/blank input** | `quantity` omitted, `sku` is `""` | Binding/validation assigns unsafe default, bad SQL, or `500` error | `400` with matching validation code; DB unchanged |
| **Not yet visible due to async** | Order emitted event, consumer has not yet committed reservation | Test falsely flags `empty` as failure while processing is pending | Poll with timeout; declare failure after deadline and collect logs |

An empty list is a **valid business outcome** in many APIs. It is not synonymous with invalid input data or a missing single resource. Classifying beforehand avoids wrong assertions like “no records always means `404`.”

### 3.2. Designing Given–When–Then for Empty Collections

```gherkin
Scenario: No reservations yet for an order
  Given Inventory DB has no reservation with orderId "ORD-EMPTY-1"
  When client calls GET /v1/reservations?orderId=ORD-EMPTY-1
  Then HTTP status is 200
  And response body is []
  And no reservation record for that order is created
```

Crucially, **Given must be controlled**: the test must create an isolated schema/data or explicitly delete records with that `orderId` before calling. Picking a rare ID and *assuming* no data exists is not reliable enough for CI sharing a database.

### 3.3. When a SKU Does Not Exist

```gherkin
Scenario: Request reservation for nonexistent SKU
  Given SKU "SKU-MISSING-1" does not exist in stock table
  When client sends POST /v1/reservations with a new orderId,
       sku="SKU-MISSING-1", quantity=1
  Then HTTP status is 404 and code is SKU_NOT_FOUND
  And no reservation exists for that orderId
  And no stock is added or modified
```

Do not check only `404`. A common bug is a repository inserting the reservation before discovering stock is missing, causing the request to fail while leaving partial data in the DB. **Negative tests must have state postconditions**, especially when flows span multiple repositories or message publishers.

## 4. Designing Duplicate-Data Scenarios

“Duplicate” has multiple meanings; each kind requires its own hypothesis and verification:

| Duplicate Type | Cause | Expected Outcome per Example Contract | Evidence |
|---|---|---|---|
| **Identical request retry** | Client missed response, resends same `orderId`, `sku`, `quantity` | Returns same reservation; no extra stock reserved | Both responses share `reservationId`; DB has 1 row; stock deducted once |
| **Same key, different payload** | Same `orderId` but altered `quantity`/`sku` | `409 IDEMPOTENCY_CONFLICT` | Existing record unmodified, no new reservation |
| **Two concurrent requests, same key** | Two workers/users submit simultaneously | No duplicate reservation; consistent outcome per contract | Query DB after both finish; stock not deducted twice |
| **Two different orders competing for stock** | Both observe `available=1` before writing | Only one succeeds if each requests `1` | One reservation; stock `0`, non-negative; other request gets error |
| **Message redelivery** | Kafka redelivers after crash/rebalance/retry | Consumer does not apply business effect twice for same `eventId` | Inbox/dedup store or target outcome has exactly one effect |
| **Fixture collision** | Two tests share same SKU/order ID | Must not cause flaky or order-dependent tests | Isolated IDs/namespaces; idempotent cleanup |

### 4.1. Idempotency Is More Than Just `UNIQUE`

With the same `orderId`, the application must decide whether the new request matches the already-processed request. A strategy might include:

1. Identifying the command by `orderId` or scoped `Idempotency-Key`.
2. Storing a fingerprint of key business fields (`sku`, `quantity`, tenant…) alongside the processed result.
3. On resend with matching key and fingerprint, returning the stored result without re-running side effects.
4. On matching key with differing fingerprint, returning a conflict error per contract.
5. Using constraints or locks/transactions to resolve races when two requests insert concurrently.

**Execution order determines correctness:** a “check absent → deduct stock → insert reservation” pattern can deduct twice if two requests are not synchronized. A conditional stock update can be used, for instance:

```sql
UPDATE stock
SET available = available - :quantity
WHERE sku = :sku AND available >= :quantity;
```

The application proceeds to create the reservation only when updated rows equal `1`, and **both stock update and reservation insert must reside in an appropriate transaction** so an insert failure rolls back the stock deduction. For duplicate requests, handle locks/constraints and duplicate-key exceptions consistently. This SQL is one building block, not a complete solution by itself for full idempotency, cross-Kafka transactions, or exact response reconstruction.

### 4.2. Concurrency Tests Must Intentionally Create a Race

To test two different orders competing for the last unit, never call two requests **sequentially**. The test must fire two nearly simultaneous requests at a running server using a synchronization barrier so clients start together, then verify:

- Both requests **finished** and responses obey the contract (e.g., one `201`, one `409 OUT_OF_STOCK`).
- The database holds exactly **one** successful reservation.
- `stock.available = 0` and no negative value appears.
- No `500` leaks out from unique/lock violations as an unhandled internal error, unless the contract deliberately allows it.

For concurrency tests, run `@SpringBootTest(webEnvironment = RANDOM_PORT)` and send real HTTP via `HttpClient` or `TestRestTemplate`; sequential `MockMvc` cannot reproduce real race conditions. Avoid marking the main test `@Transactional` if test rollback hides server-managed commits/transactions.

### 4.3. Duplicate Data in Messaging

When a producer emits `reservation.requested` with the same `eventId` twice, the consumer can receive both (especially under at-least-once delivery). Define the event's **idempotency key** upfront and ensure the consumer records processed markers atomically with business updates inside an appropriate transaction scope.

```gherkin
Scenario: Consumer receives duplicate reservation event
  Given stock exists for SKU-42 and no reservation exists for ORD-42
  When broker delivers same eventId="EVT-42" twice to consumer
  Then consumer completes processing or acknowledges skipping both messages
  And exactly one reservation exists for ORD-42
  And stock decreased only once
```

With a real broker integration test, both publishes or replays must actually reach the consumer. Merely running `await()` until one reservation appears after the first publish **does not prove** the second message was processed or safely ignored: wait for evidence that both messages were consumed/acked (e.g., instrumentation or offset/group progress) before asserting final state. When proving cross-service behavior, run those real services in test scope rather than assuming mocked producers or consumers represent real services.

## 5. Designing Boundary Data (Boundary Value Analysis)

**Boundary values** sit immediately around acceptance/rejection conditions or state transitions. Integration tests must verify not just controller validation, but also that service and DB enforce rules accurately at those boundaries.

### 5.1. Stock Quantity Boundaries

With `available = 3` and `quantity` required to be a positive integer:

| `quantity` | Relation to Boundary | Expected | Post-Check State |
|---:|---|---|---|
| `-1` | Below minimum bound | `400 INVALID_QUANTITY` | Stock `3`, no reservation |
| `0` | Just below valid bound `1` | `400 INVALID_QUANTITY` | Stock `3`, no reservation |
| `1` | Minimum valid bound | `201` | Stock `2`, exactly one reservation |
| `2` | Mid-range valid value | `201` | Stock `1`, exactly one reservation |
| `3` | **Equal to available stock** | `201` | Stock `0`, exactly one reservation |
| `4` | **One unit over available stock** | `409 OUT_OF_STOCK` | Stock `3`, no reservation |

Each row needs an **independent fixture** starting at stock `3`. Running `quantity=1` followed by `quantity=3` on the already-deducted row turns `3` into a false out-of-stock failure. That is a **fixture isolation** issue, not a flaw in boundary value analysis.

### 5.2. Schema and Interface Boundaries

Not all boundaries are quantities. Examples to evaluate based on your real specification:

| Target | Bounds to Identify | Worthwhile Integration Scenarios |
|---|---|---|
| `orderId` length | `minLength`, `maxLength` | Empty, 1 char, exact `max`, `max+1`; persisted data not silently truncated |
| Integer `quantity` | Max value permitted by business/DB | No overflow during parsing/summing; clear rejection outside range |
| Unicode `sku` | Normalization/collation and data types | Are two visually identical strings with different normalization treated as duplicates? |
| Expiry timestamps | Before, equal to, after expiry | Compare using UTC/controlled clock to avoid CI timezone dependency |
| Pagination | `page=0`, `size=1`, `size=max`, `size=max+1` | Returns error or results per contract; no duplicate/dropped records |
| Transaction/batch | 0, 1, max `N`, `N+1` messages/records | Processed completely, rolled back cleanly; no partial write past limit |
| Topic/message payload | Missing fields, `null` fields, max size | Properly deserialized/validated; bad messages handled per policy |

**Three-point technique:** for a boundary `B`, test `B-1`, `B`, `B+1`; include a normal value for the main path. For a **two-sided range**, do the same around both bounds. For timestamps, use the contract's exact precision (milliseconds or nanoseconds) rather than assuming “±1 second” is always adjacent to the boundary.

### 5.3. Transaction and State-Transition Boundaries

Boundaries do not exist solely in payloads. For example: after the service deducts stock yet **before saving the reservation**, an exception occurs. The expected result is normally rolling back both writes. If the application publishes an event before commit, another consumer might see the message even though the DB transaction rolled back. Place scenarios right at these **state-transition points** to test outbox/compensation strategies if used.

## 6. From Requirements to an Executable Scenario Matrix

Every case should have an **ID**, independent fixture, action, expected response, and state evidence. Minimum matrix for the reservation contract:

| ID | Given (fixture) | When | Then (interface) | Then (data) |
|---|---|---|---|---|
| `EMPTY-01` | No reservation for `ORD-A` | `GET ...?orderId=ORD-A` | `200 []` | Still `0` reservations |
| `EMPTY-02` | No SKU-X | `POST` quantity `1` | `404 SKU_NOT_FOUND` | No reservation/stock written |
| `EMPTY-03` | SKU-X exists, request missing `quantity` | `POST` payload missing field | `400` validation code | Stock unchanged |
| `DUP-01` | Stock `3`, no order A yet | Send order A `quantity=2` twice | `201` then `200`, same ID | One reservation; stock `1` |
| `DUP-02` | Order A already reserved `2` | Resend A with `quantity=1` | `409 IDEMPOTENCY_CONFLICT` | Reservation and stock preserved |
| `DUP-03` | Stock `1`, no order A/B yet | Send A and B concurrently, `1` each | One succeeds, one out of stock | One reservation; stock `0` |
| `BOUND-01` | Stock `3` | Send quantity `0` | `400 INVALID_QUANTITY` | Stock `3`, `0` reservations |
| `BOUND-02` | Stock `3` | Send quantity `3` | `201` | Stock `0`, one reservation |
| `BOUND-03` | Stock `3` | Send quantity `4` | `409 OUT_OF_STOCK` | Stock `3`, `0` reservations |
| `EVENT-01` | Sufficient stock, no reservation yet | Replay same event ID twice | Per event contract | Only one side effect after both consumptions |

You do not need to test combinations of **every** column and **every** value (which explodes test count). Choose cases targeting fragile rules: validation, uniqueness, races, transactions, mappings, and messages. Use parameterized tests for values sharing the same outcome pattern; split tests when cases need distinct fixtures or execution paths.

## 7. Practicing with JUnit + Spring TestContext + Testcontainers

The code below is an **illustrative Spring Boot template** assuming existing controller/service/repository, endpoints, and the schema from section 2; it is not a self-contained project without the application, migrations, and dependencies. Assume migrations create `stock` and `reservations`, Spring Boot configures `ObjectMapper`, and tests include JUnit Jupiter, Spring Boot Test, Spring JDBC, and Testcontainers PostgreSQL. The goal is testing **HTTP → service → real DB** with explicit fixtures.

```java
import java.util.UUID;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.MvcResult;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class InventoryEdgeCasesIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry props) {
        props.add("spring.datasource.url", postgres::getJdbcUrl);
        props.add("spring.datasource.username", postgres::getUsername);
        props.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper json;

    // JUnit creates a new instance per test method by default.
    private final String id = UUID.randomUUID().toString();
    private final String sku = "SKU-IT-" + id;
    private final String orderId = "ORD-IT-" + id;

    @BeforeEach
    void seedStock() {
        jdbc.update("insert into stock(sku, available) values (?, ?)", sku, 3);
    }

    @AfterEach
    void cleanup() {
        jdbc.update("delete from reservations where order_id = ?", orderId);
        jdbc.update("delete from stock where sku = ?", sku);
    }

    private ResultActions reserve(int quantity) throws Exception {
        return mvc.perform(post("/v1/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"orderId":"%s","sku":"%s","quantity":%d}
                    """.formatted(orderId, sku, quantity)));
    }

    private int stockAvailable() {
        return jdbc.queryForObject(
                "select available from stock where sku = ?", Integer.class, sku);
    }

    private int reservationCount() {
        return jdbc.queryForObject("""
                select count(*) from reservations where order_id = ?
                """, Integer.class, orderId);
    }

    @Test
    void emptyCollectionIs200AndEmptyArray() throws Exception {
        mvc.perform(get("/v1/reservations").param("orderId", orderId))
           .andExpect(status().isOk())
           .andExpect(content().json("[]"));
        assertEquals(0, reservationCount());
    }

    @Test
    void unknownSkuDoesNotCreateReservation() throws Exception {
        jdbc.update("delete from stock where sku = ?", sku);
        reserve(1).andExpect(status().isNotFound())
                  .andExpect(jsonPath("$.code").value("SKU_NOT_FOUND"));
        assertEquals(0, reservationCount());
    }

    @ParameterizedTest
    @ValueSource(ints = {-1, 0})
    void nonPositiveQuantityRejectedWithoutSideEffects(int quantity)
            throws Exception {
        reserve(quantity).andExpect(status().isBadRequest())
                         .andExpect(jsonPath("$.code")
                                 .value("INVALID_QUANTITY"));
        assertEquals(3, stockAvailable());
        assertEquals(0, reservationCount());
    }

    @Test
    void exactStockBoundarySucceeds() throws Exception {
        reserve(3).andExpect(status().isCreated())
                  .andExpect(jsonPath("$.status").value("RESERVED"));
        assertEquals(0, stockAvailable());
        assertEquals(1, reservationCount());
    }

    @Test
    void justOverStockBoundaryFailsWithoutSideEffects() throws Exception {
        reserve(4).andExpect(status().isConflict())
                  .andExpect(jsonPath("$.code").value("OUT_OF_STOCK"));
        assertEquals(3, stockAvailable());
        assertEquals(0, reservationCount());
    }

    @Test
    void identicalRetryReusesReservationAndStock() throws Exception {
        MvcResult first = reserve(2)
                .andExpect(status().isCreated()).andReturn();
        String firstReservationId = json.readTree(
                first.getResponse().getContentAsString())
                .path("reservationId").asText();
        assertFalse(firstReservationId.isBlank());

        reserve(2).andExpect(status().isOk())
                  .andExpect(jsonPath("$.reservationId")
                          .value(firstReservationId));
        assertEquals(1, reservationCount());
        assertEquals(1, stockAvailable());
    }

    @Test
    void sameOrderIdWithDifferentQuantityIsConflict() throws Exception {
        reserve(2).andExpect(status().isCreated());
        reserve(1).andExpect(status().isConflict())
                  .andExpect(jsonPath("$.code")
                          .value("IDEMPOTENCY_CONFLICT"));
        assertEquals(1, reservationCount());
        assertEquals(1, stockAvailable());
    }
}
```

### Interpreting the Example's Level of Proof Correctly

- The test uses **real PostgreSQL** via Testcontainers; `@SpringBootTest` loads the Spring context and `MockMvc` runs through the servlet layer, service, and repository. This is a **single-application component integration test**; `MockMvc` does not open a network HTTP port.
- `@DynamicPropertySource` points the datasource to the container, preventing accidental use of developer/CI databases. Migrations/schemas must load cleanly.
- Each test gets a unique `sku` and `orderId`; `@BeforeEach` seeds exact initial stock. The `unknownSku` test intentionally deletes its fixture row to establish the absent-SKU state.
- `@AfterEach` deletes only records created by the test, ordered reservation then stock due to foreign keys. Real schemas with additional related tables must expand cleanup or use isolated schemas/databases.
- `@Transactional` is omitted from the test because the goal includes verifying **real persisted state** after requests; test rollbacks can mask commit bugs or fail to clean effects in other processes/consumers. Clearly distinguish application transactions from Spring TestContext-managed test transactions.
- Outcomes `200`, `201`, `400`, `404`, `409` follow the **assumed contract**, and must be adapted to the real API.

### Advanced: Testing Input Missing `quantity`

If `quantity` is declared as Java primitive `int`, the deserializer may default it to `0` when omitted depending on configuration, preventing code from distinguishing **missing field** from **user-sent 0**. When business logic requires the distinction, use a nullable type in the DTO with appropriate validation (e.g., `Integer` with `@NotNull`, `@Min(1)`), and test both payloads:

```json
{"orderId":"ORD-X","sku":"SKU-X"}
```

```json
{"orderId":"ORD-X","sku":"SKU-X","quantity":0}
```

Both inputs may return `400` yet require contract-appropriate error codes, and **must neither persist a reservation nor deduct stock**. Testing through the real controller + binding + service exposes bugs that standalone service mocks cannot show.

## 8. Boundary Testing in Messaging and Databases

### 8.1. Publisher/Consumer Test Set

If the flow uses Kafka, classify the boundaries to verify:

| Scenario | Producer Test with Real Kafka | Consumer Integration Test with Real Kafka |
|---|---|---|
| No records to publish | Emits no unintended events | Receives nothing on empty topic; startup causes no side effects |
| Event missing required field | Rejected pre-publish or emits clear error | Rejects/DLQs/skips commit per policy; writes no bad data |
| Same event ID twice | Checks publish semantics on retry | Proves idempotent handling after **both** events |
| Payload at size limit | Serializes/headers properly, handles broker size errors | Deserializes/validates properly and handles errors appropriately |
| Out-of-order events | Includes trace and key needed for ordering | Handles version/sequence or rejects validly per business rules |

Not every application handles all cases identically. For bad messages, retry/DLQ/offset commit is an architectural decision that must be written as expected behavior **before** testing. Tests must observe proof that both messages were received, or that the final deadline and failure state were recorded.

### 8.2. Database Constraints Are the Last Line of Defense

In concurrent flows, service-level checks are necessary but insufficient: `UNIQUE(order_id)` prevents duplicates, `CHECK(available >= 0)` prevents negative stock, and `CHECK(quantity > 0)` prevents invalid rows from entering the DB. Integration tests should prove **constraint errors do not expose partial state** and map to the right business response. Never catch every database exception indiscriminately and return `409`, because DB connection failures or migration errors do not share the same meaning as a duplicate business key.

To test real isolation when two transactions modify stock concurrently, issue requests through a web server or multiple real threads/connections and observe final database state. Running one thread against a mocked repository or asserting `save()` calls cannot prove immunity to lost updates or overselling.

## 9. Fixtures, Transactions, and Flakiness Prevention in CI

### 9.1. Preparing Reproducible State

A good fixture specifies necessary preconditions, e.g., `stock.available = 3`, **no** reservation with the chosen `orderId`, and prior tests' events cannot mutate that stock. Use per-test/per-run unique IDs, test data factories, or explicit SQL setup; avoid depending on pre-populated staging seeds.

When sharing a database container, unique IDs reduce collisions but **do not replace** transaction/schema isolation or cleanup. Especially in parallel runs, sharing a topic/consumer group or a fixed SKU can still alter results even with distinct order IDs.

### 9.2. Rollback Does Not Clean Cross-Process Side Effects

`@Transactional` on a JUnit method can roll back test actions in the Spring TestContext-managed transaction; it does not roll back requests to a separate HTTP server, committed Kafka consumers, or another service's database. If the app emits events **before** the data transaction completes, DB cleanup cannot retract already-published messages. Tests must design cleanup/isolation for every dependency in scope.

### 9.3. Condition-Based Asynchronous Waiting

For scenarios flowing through Kafka or queues, define the final condition and a reasonable deadline:

```java
await().atMost(Duration.ofSeconds(15))
       .pollInterval(Duration.ofMillis(200))
       .untilAsserted(() -> assertEquals(1, reservationCount()));
```

This pattern uses **Awaitility** when `reservationCount()` genuinely reads consumer-written state in the test environment. Avoid `Thread.sleep(5000)` in place of convergence checks. However, asserting count `1` once is not enough to conclude **no duplicate side effects occur later**: in replay tests, wait until both messages finish processing before running final checks. On timeout, capture correlation ID, event ID, topic/offset, and consumer status for diagnosis.

### 9.4. Avoiding Order-Dependent Tests

Signs of potentially flaky tests:

- A test passes only if a data-creating test ran before it.
- Changing execution order causes an `empty` test to return results.
- Parallel execution reduces stock unexpectedly due to shared SKUs.
- A duplicate test passes in isolation yet fails because an earlier consumer had not finished.
- CI occasionally times out due to fixed `sleep` calls or overloaded shared DB/network.

The solution is isolated fixtures, repeatable cleanup, condition-based polling, and explicit deadlines. If tests must run in a shared environment, use isolated namespaces/tenants/test runs or partitioned resources; never raise timeouts to mask underlying issues.

## 10. Process for Designing a High-Quality Scenario

Apply these six questions to every scenario before coding:

1. **What condition is at the boundary?** Empty data, duplicate business key, at-least-once event, or quantity bound?
2. **What is the SUT boundary?** Only HTTP→service→DB, or also Kafka consumer and another service?
3. **What initial fixture is required?** How many stock, reservation, event/inbox rows, and which states must be absent?
4. **How is it triggered?** One request, sequential resend, two concurrent requests, or replaying two messages?
5. **What proves success or failure?** HTTP/events, record counts, stock, transactions, target state, absence of side effects?
6. **Are re-runs independent?** Unique data, cleanup or reset, controlled offsets/topics and timeouts?

Name tests by **business rule and outcome**, e.g., `identicalRetryDoesNotReduceStockTwice`, `missingSkuDoesNotPersistReservation`, `exactAvailableQuantityIsAccepted`, `concurrentLastUnitIsNotOversold`. Descriptive names convey intent far better than generic ones like `testEdgeCase1` or `testValidation`.

## 11. Self-Practice Exercise

**Context:** A `Wallet` service manages balances and accepts `POST /transfers` with `transferId`, source/target accounts, and an integer amount in the smallest currency unit (e.g., VND). The contract requires amounts from `1` to `10_000_000`; first-time success writes two ledger entries; resending the same `transferId` and payload is idempotent; missing target account returns an error; the service publishes `transfer.completed` over Kafka.

Design **at least seven** scenarios covering all three groups:

- **Empty/missing data:** target account does not exist; querying transfer history for a new account has no transactions.
- **Duplicate data:** resending the exact command; reusing `transferId` with a different amount; duplicate `transfer.completed` delivery at the consumer.
- **Boundary data:** `amount=0`, `1`, `10_000_000`, `10_000_001`; balance equal to transfer amount; two different concurrent transfers competing for the last remaining balance.

For each scenario, specify `Given`, `When`, response/event, and at least one assertion on **ledger, balance, or dedup store**; identify which conditions belong in unit tests, component integration tests, and which require system integration tests.

**Evaluation hints:** For successful transfers, do not just assert status `201`—ensure **total balance is conserved** across both accounts and the exact number of ledger entries matches the contract. For duplicates, never debit twice. For missing accounts, ensure no one-sided ledger entry or false completion event occurs. For two concurrent commands, forbid negative balances or partial writes.

## 12. Checklist Before Merging Tests into CI

- [ ] Scenarios distinguish **empty list**, **nonexistent entity**, **absent input**, and **unconverged async state**.
- [ ] Cases cover same-payload retry, same-key/different-payload, duplicate events, and races where business risks exist.
- [ ] Lower bound, upper bound, and values immediately adjacent to bounds are tested with **independent fixtures**.
- [ ] Negative tests check **database/broker have no unintended side effects**, not stopping at HTTP status.
- [ ] Constraints, locks, and transactions are observed via a real database when proving consistency.
- [ ] Status/error/idempotency contracts are defined beforehand; no assumptions hardcoded against the real API.
- [ ] Fixtures, IDs, namespaces, and cleanup remain independent when CI runs in parallel.
- [ ] With Kafka/queues, wait for evidence that messages were processed before concluding on duplicates.
- [ ] Explicit timeouts/polling; logs or correlation IDs exist to investigate failures.
- [ ] Tests target the proper SUT scope; claim cross-system verification only when participating systems actually run.

**Remember:** A trustworthy integration test scenario must answer all three questions: **“Is the response right?”, “Is the real state right?”, and “Under re-runs or concurrency, are business invariants still preserved?”** Empty-data, duplicate-data, and boundary-value scenarios are practical ways to uncover defects that surface only at boundaries between APIs, services, databases, and messaging.
