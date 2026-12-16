# Creating Fixtures That Represent the Target Business State for Integration

> **Chapter:** Data and Fixtures  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Learning scope:** Design integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies; practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable test suites in CI.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **input data**, **fixtures**, **business state**, and **post-execution verification results** in an integration test.
2. Translate business requirements into meaningful fixtures such as *in stock*, *out of stock*, *already processed order*, *missing data*, or *already processed message*.
3. Separate the data-creation layer, initial-state persistence layer, and test action so tests clearly express **Given–When–Then**.
4. Set up fixtures via Spring TestContext/`JdbcTemplate` with real PostgreSQL from Testcontainers and verify state after API calls.
5. Manage fixtures across transactions, Kafka, retries, multiple systems, and parallel test execution in CI.

## 1. A Fixture Is a Purposeful Initial State, Not Just a Few Seed Lines

An integration test must describe **the world in which the action under test takes place**. That world includes data, configuration, ready dependencies, and potentially pending events. A **test fixture** is the controlled setup that creates those conditions, along with the rules for cleaning up or isolating them.

For example, consider the business requirement: *When inventory has only three items left, a request to reserve exactly three items must succeed; a request to reserve four items must be rejected without changing inventory.* An appropriate fixture must ensure:

- The exact **SKU** being queried exists in the real database.
- Before the action, **available = 3** and there is no reservation for the order ID being used.
- Related tables contain valid data, with no leftover events from previous tests that could alter stock.
- Each case starts from the same deterministic state without inheriting results from a prior case.

This is the **business semantics of state**, not merely a SQL statement:

~~~sql
INSERT INTO stock(sku, available) VALUES ('SKU-42', 3);
~~~

That SQL line is a seed operation. It does not state whether the test using SKU-42 has an **already processed order**, a **reservation**, an **outbox transaction**, **backlog events**, or a **lock from another test**. A quality fixture makes explicit the preconditions on which the test actually relies.

> **Principle:** A test must prove the **before state** and **after state** of a meaningful action. The fixture is built to establish the before state; the system under test must produce the after state itself.

## 2. Distinguishing Four Easily Confused Concepts

| Concept | Role | Example | Common design mistake |
|---|---|---|---|
| **Input/test data** | Content passed into the system during execution | JSON with orderId, sku, quantity | Passing the same ID into multiple independent tests, causing conflicts |
| **Fixture / Given state** | Real state that must exist before the action | Stock available = 3; no reservation yet | Building only the request while forgetting to seed the DB or consumer |
| **Action / When** | Trigger point of the functionality under test | POST via MockMvc/HTTP, publish message to Kafka | Directly inserting the result into the DB and thinking the service was tested |
| **Assertion / Then** | Evidence that the system satisfies the rules | HTTP 201; available = 0; exactly 1 reservation | Asserting only status without reading the database or target state |

A **test data builder** typically creates input objects with valid defaults and easily overridden fields. **Fixture setup** pushes that data into the real state of the system: database, cache, broker, sandbox account, or a dependent service's data. A **test harness** orchestrates environment lifecycles and test execution. These responsibilities are related, but should not be hidden inside a method like **prepareEverythingAndCallApi()**.

~~~mermaid
flowchart LR
    B[Builder: business data] --> F[Fixture setup: Given]
    F --> D[(Real PostgreSQL)]
    T[JUnit test] --> A[Action: API/Service]
    A --> R[Repository + transaction]
    R --> D
    T --> V[Assertions: Then]
    D --> V
    A --> E[Event publisher]
    E --> K[(Real Kafka if within test scope)]
~~~

In the diagram, Testcontainers can start real PostgreSQL/Kafka. That **does not automatically verify that the fixture is correct** or that the consumer has processed the event. The test still needs to prepare state and observe at the right point.

## 3. Designing Fixtures from Business Rules

### 3.1. Using a consistent illustrative contract

Suppose the Inventory Service exposes **POST /v1/reservations**:

~~~http
POST /v1/reservations
Content-Type: application/json

{
  "orderId": "ORD-101",
  "sku": "SKU-42",
  "quantity": 2
}
~~~

**Hypothetical contract for this lesson**:

1. If the SKU has stock and **available >= quantity > 0**, create a reservation with status **RESERVED**, return **201**, and decrease available by that quantity.
2. Non-existent SKU returns **404 SKU_NOT_FOUND** and writes no reservation.
3. Insufficient stock returns **409 OUT_OF_STOCK**, writes no reservation, and does not decrease available.
4. A duplicate **orderId** request with the same sku and quantity returns the previously created result (e.g., **200** with the existing reservationId); stock is not decreased again.
5. A duplicate orderId request with a different payload returns **409 IDEMPOTENCY_CONFLICT** and does not alter existing data.

These are specific decisions of the illustrative contract. A real application may use different status codes or idempotency semantics; tests must follow the **contract and business invariants of the application under test**.

### 3.2. Describing state in business language

Instead of cryptic helpers like **insert20Rows()**, construct states:

| Meaningful fixture | Preconditions that must actually hold | Scenarios verifiable |
|---|---|---|
| **Stock has exactly N items** | SKU exists, available = N, no reservation for the new order | Reserving exactly N succeeds, N+1 fails |
| **Stock is out of stock** | SKU exists, available = 0 | Returns out-of-stock error without partial writes |
| **SKU does not exist** | No stock row for that SKU | Distinguishes missing SKU from zero stock |
| **Order already reserved stock** | Reservation exists for orderId with status RESERVED, stock reflects reserved amount | Idempotent retry; same key/different payload |
| **Order has no reservation history** | No reservation for orderId | GET returns an empty list per contract |
| **Event already processed** | Dedup/inbox marker exists for eventId, business state updated | Consumer receiving the event again triggers no second side effect |
| **Consumer has not processed event** | No dedup marker; initial target state preserved | Publish via Kafka, wait for eventual state |

Note that the two fixtures **SKU does not exist** and **SKU has zero stock** differ even though neither allows further reservation. Confusing them leads to wrong status codes or logic. Similarly, an existing reservation must be consistent with deducted stock; if you seed a reservation without updating stock, the fixture creates a state production could never produce.

### 3.3. Write Given–When–Then scenarios before coding

~~~gherkin
Scenario: Reserve all currently available stock
  Given SKU "SKU-IT-1" has available = 3
  And there is no reservation for orderId "ORD-IT-1"
  When sending POST /v1/reservations with quantity = 3
  Then HTTP status is 201
  And there is exactly one RESERVED reservation for that orderId
  And the SKU's available quantity equals 0

Scenario: Attempt to reserve more than available stock
  Given SKU "SKU-IT-2" has available = 3
  And there is no reservation for orderId "ORD-IT-2"
  When sending POST /v1/reservations with quantity = 4
  Then HTTP status is 409 with code OUT_OF_STOCK
  And available remains 3
  And there is no new reservation
~~~

The two scenarios must have **isolated fixtures**, such as distinct SKUs/orderIds or a database/schema reset between runs. Do not reuse the same stock row already decremented by the first scenario to run the second scenario.

## 4. From Given to Fixture Class Design

A maintainable organization includes:

- **Value builder/factory**: creates data representing requests or desired states without touching DB/network.
- **Fixture store/setup**: writes preconditions into real dependencies, explicitly invoked in the Given section.
- **Action helper**: invokes real APIs or publishes real messages within test scope.
- **Read/assertion helper**: queries state to verify results without mutating state.

Example of two records describing data:

~~~java
record ReservationRequest(
        String orderId,
        String sku,
        int quantity
) {}

record StockFixture(
        String sku,
        int available
) {
    static StockFixture withAvailable(String sku, int available) {
        return new StockFixture(sku, available);
    }
}
~~~

When reading a test:

~~~java
String testId = UUID.randomUUID().toString();
String sku = "SKU-IT-" + testId;
String orderId = "ORD-IT-" + testId;

StockFixture givenStock = StockFixture.withAvailable(sku, 3);
ReservationRequest whenRequest =
        new ReservationRequest(orderId, sku, 4);

fixtures.insertStock(givenStock); // Given: setup operation
// When: send HTTP from whenRequest through the real application.
// Then: HTTP 409; database still has available=3 and 0 reservations.
~~~

**Helper names should express intent**, without hiding the parameter that decides the case. For instance, **stockWithAvailable(3)** is easier to verify than **prepareValidStock()** if the goal of the test is boundary value analysis around 3/4.

### Rules on abstraction level

There is no fixed number of helpers for every project. If there are only three columns, a record plus a fixture store is enough. When you need to set up accounts, balances, ledgers, events, and outboxes for a multi-step flow, you can add a **scenario fixture** coordinating multiple records. Scenario methods should be named in business terms, clearly document which states are seeded, and return IDs usable in assertions; avoid a "god fixture" that creates everything and secretly runs actions too.

## 5. Real Data with PostgreSQL: Schema and Fixture Store

To illustrate, assume a Spring Boot application using PostgreSQL where migrations created the schema:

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

Seeding fixtures via **JdbcTemplate** is reasonable because we want to establish **Given** quickly and accurately. The **When** part must still go through the real controller/service/repository for integration evidence.

~~~java
import org.springframework.jdbc.core.JdbcTemplate;

final class InventoryFixtureStore {
    private final JdbcTemplate jdbc;

    InventoryFixtureStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void insertStock(StockFixture stock) {
        jdbc.update(
            "insert into stock(sku, available) values (?, ?)",
            stock.sku(), stock.available()
        );
    }

    void insertExistingReservation(
            String reservationId,
            String orderId,
            String sku,
            int quantity
    ) {
        // This fixture assumes stock was already seeded with post-reservation availability.
        // Do not auto-deduct stock here to avoid hidden side effects.
        jdbc.update("""
            insert into reservations(
                reservation_id, order_id, sku, quantity, status
            ) values (?, ?, ?, ?, 'RESERVED')
            """, reservationId, orderId, sku, quantity);
    }

    int available(String sku) {
        return jdbc.queryForObject(
            "select available from stock where sku = ?",
            Integer.class, sku
        );
    }

    int countReservations(String orderId) {
        return jdbc.queryForObject(
            "select count(*) from reservations where order_id = ?",
            Integer.class, orderId
        );
    }

    void clean(String orderId, String sku) {
        // Idempotent: deleting 0 rows is not an error.
        jdbc.update("delete from reservations where order_id = ?", orderId);
        jdbc.update("delete from stock where sku = ?", sku);
    }
}
~~~

**Why not write a helper that automatically deducts stock when inserting a reservation?** You can create a **scenario helper** such as **givenExistingReservation(...)** ensuring both tables remain consistent, provided its name clearly reflects every state it changes. In the example above, the fixture store intentionally keeps low-level operations explicit so learners see the distinction between **before/after reservation stock**.

When applying this to a real schema, account for foreign keys from other tables, tenants, audits, outboxes, triggers, and linked data. Do not recreate tables arbitrarily in tests if production uses Flyway/Liquibase; let the application's migrations run on real PostgreSQL to catch schema or SQL dialect issues.

### Successful seeding does not prove the feature works

Fixture operations like **insertStock()** or **insertExistingReservation()** only establish **initial conditions**. If a test directly inserts a reservation during **When** and then asserts that the row exists, that test **has not tested the reservation API**. Integration verification requires letting the application execute the behavior under study.

## 6. JUnit + Spring TestContext + Testcontainers: Complete Example

Assume the project has Spring Boot, JUnit Jupiter, Testcontainers PostgreSQL, Spring JDBC/Jackson, the **POST /v1/reservations** endpoint, corresponding migrations, and the contract from Section 3. The example below is a **template for an existing application**, not a standalone runnable project without an Inventory Service implementation. Testcontainers/JUnit imports illustrate familiar interfaces in the Java ecosystem; choose dependency versions compatible with your project's Spring Boot version.

~~~java
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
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
class ReservationFixtureIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void registerDatasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper json;

    private final String testId = UUID.randomUUID().toString();
    private final String orderId = "ORD-IT-" + testId;
    private final String sku = "SKU-IT-" + testId;

    private InventoryFixtureStore fixtures;

    @BeforeEach
    void setup() {
        // Only initialize the fixture store; each test decides its specific Given.
        fixtures = new InventoryFixtureStore(jdbc);
    }

    @AfterEach
    void cleanup() {
        // Delete only this test's data, even when requests are rejected.
        fixtures.clean(orderId, sku);
    }

    private MvcResult sendReservation(int quantity, int expectedHttp)
            throws Exception {
        String body = json.writeValueAsString(Map.of(
            "orderId", orderId,
            "sku", sku,
            "quantity", quantity
        ));
        return mvc.perform(
                    post("/v1/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body))
                .andExpect(status().is(expectedHttp))
                .andReturn();
    }

    @Test
    void exactlyAvailableStockCanBeReserved() throws Exception {
        // Given
        fixtures.insertStock(StockFixture.withAvailable(sku, 3));

        // When
        MvcResult response = sendReservation(3, 201);

        // Then: interface and real data
        JsonNode result = json.readTree(
                response.getResponse().getContentAsString());
        assertEquals("RESERVED", result.path("status").asText());
        assertFalse(result.path("reservationId").asText().isBlank());
        assertEquals(0, fixtures.available(sku));
        assertEquals(1, fixtures.countReservations(orderId));
    }

    @Test
    void insufficientStockDoesNotChangeDatabase() throws Exception {
        // Given: stock has 3, no reservation yet for this orderId
        fixtures.insertStock(StockFixture.withAvailable(sku, 3));

        // When/Then: business error returned from real API
        String body = json.writeValueAsString(Map.of(
            "orderId", orderId,
            "sku", sku,
            "quantity", 4
        ));
        mvc.perform(post("/v1/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body))
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.code").value("OUT_OF_STOCK"));

        // Then: no unintended side effects
        assertEquals(3, fixtures.available(sku));
        assertEquals(0, fixtures.countReservations(orderId));
    }

    @Test
    void missingSkuDoesNotCreateReservation() throws Exception {
        // Given: intentionally do not seed stock for this case's sku.
        String body = json.writeValueAsString(Map.of(
            "orderId", orderId,
            "sku", sku,
            "quantity", 1
        ));

        mvc.perform(post("/v1/reservations")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value("SKU_NOT_FOUND"));

        assertEquals(0, fixtures.countReservations(orderId));
    }

    @Test
    void sameRequestRetriedKeepsOneReservation() throws Exception {
        // Given
        fixtures.insertStock(StockFixture.withAvailable(sku, 3));

        // When: send twice with same business key and same content
        MvcResult first = sendReservation(2, 201);
        String firstId = json.readTree(
                first.getResponse().getContentAsString())
                .path("reservationId").asText();
        assertFalse(firstId.isBlank());

        MvcResult retry = sendReservation(2, 200);
        String retryId = json.readTree(
                retry.getResponse().getContentAsString())
                .path("reservationId").asText();

        // Then: does not create a new reservation or decrement stock a second time
        assertEquals(firstId, retryId);
        assertEquals(1, fixtures.countReservations(orderId));
        assertEquals(1, fixtures.available(sku));
    }
}
~~~

### What does the verification above prove?

- **Testcontainers PostgreSQL** runs the real engine, verifying SQL, persistence mapping, constraints, and transactions within the test's scope.
- **@DynamicPropertySource** wires Spring's datasource to the container assigned a dynamic URL/port. Do not hardcode **localhost:5432**.
- **Spring TestContext** loads the application and dependency injection; **MockMvc** routes through Spring MVC without opening an external network HTTP listener.
- **@BeforeEach** initializes the fixture store while each test selects its own **Given** state. This avoids creating extraneous data in "missing resource" cases.
- **@AfterEach** cleans up by dedicated IDs; deleting 0 records when a request fails is normal.
- Assertions read back from the **real DB**. For errors, verify **no side effects**; for retries, verify **only a single effect**.

**Limitations:** The example does not directly test network transport, Kafka, or another Inventory system. If the application has outboxes/events, cleanup must also cover related tables/events. Status codes **200/201/404/409** apply only under the stated hypothetical contract.

## 7. Designing Fixtures for Duplicate Data and Boundary Values

### 7.1. Duplicate data: seed valid pre-existing state

An idempotency test can use the **real action** to create the first reservation and then send a second request, as in Section 6. This approach provides strong evidence of the **full execution path** on the first call.

If the goal is solely to test request handling **when a reservation already exists**, you can pre-seed the state:

~~~java
// Given: SKU previously had 3 items; 2 are already reserved for orderId.
fixtures.insertStock(StockFixture.withAvailable(sku, 1));
fixtures.insertExistingReservation(
    "RSV-IT-" + testId, orderId, sku, 2
);

// When: resend orderId + sku + quantity 2.
// Then: returns same reservation; stock stays 1; only one reservation.
~~~

This fixture describes **a state that can arise after a valid transaction**: 1 item remaining in stock and an existing reservation holding 2. If you seed available = 3 **and** insert a reservation holding 2 without accounting for prior stock, you risk creating an inconsistent state and masking bugs.

To test a business-key conflict, keep **orderId** unchanged while changing **quantity**. If you accidentally use a new **orderId**, the test takes the new-reservation branch and no longer verifies duplicate handling.

### 7.2. Boundary values: each case starts from an isolated state

For a SKU with **available = 3**, construct a scenario table:

| Given fixture | Input quantity | Expected result | Data invariant |
|---|---:|---|---|
| available = 3 | 0 | 400 INVALID_QUANTITY | available = 3; 0 reservations |
| available = 3 | 1 | 201 RESERVED | available = 2; 1 reservation |
| available = 3 | 3 | 201 RESERVED | available = 0; 1 reservation |
| available = 3 | 4 | 409 OUT_OF_STOCK | available = 3; 0 reservations |
| **SKU absent** | 1 | 404 SKU_NOT_FOUND | no reservation |
| **available = 0** | 1 | 409 OUT_OF_STOCK | available = 0; 0 reservations |

Each case needs an **independent fixture**. If using parameterized tests, each invocation must set up/reset corresponding data and prevent a prior invocation's result from altering the next case. Under JUnit Jupiter's default lifecycle, each invocation gets a new test instance; even so, data in a shared database/container persists across invocations unless cleaned up.

### 7.3. Fixtures for races and concurrency

A scenario where **two orders contend for the last remaining unit** requires:

- The same SKU with **available = 1**.
- **Two distinct orderIds** with no existing reservations.
- Two requests actually executing nearly simultaneously, not sequentially.
- Asserting both responses and final state: **one** reservation succeeds, available = 0, never negative, no lost updates.

The fixture must deliberately share the SKU between the two requests (this is the race condition), while **other** tests still keep their own SKUs/test namespaces. Creating two separate SKUs to "isolate" within a concurrency scenario means the test no longer verifies contention over a single resource.

Creating the fixture alone is not enough to trigger a race. You need a harness that sends concurrent requests over proper threads/connections, such as an HTTP test with **@SpringBootTest(webEnvironment = RANDOM_PORT)**; then wait for **both** requests to complete and inspect the DB. For services using optimistic locking, row-level locks, or conditional updates, checking the final state proves that the system genuinely enforces the invariant.

## 8. Fixtures for Transactions: State Before and After Failure

Suppose creating a reservation must execute in one transaction:

1. Decrement available stock.
2. Insert reservation.
3. Commit.

An error occurring between steps 1 and 2 can leave stock decremented without a reservation if transactions are not managed properly.

**Given** requires a SKU with available = 3 and no reservation. **When** triggers a controlled failure after the service starts updating; **Then** must check both conditions:

~~~text
stock.available = 3
count(reservations where orderId = testOrderId) = 0
~~~

This is **post-rollback state**, not merely an HTTP error. If the application published an event to Kafka before the database committed, a database rollback will not automatically retract the event; the system may need a **transactional outbox** or another consistency mechanism. Test fixtures must cover outboxes, queues, and consumers if that flow is within scope.

### When does @Transactional help, and when does it not?

Spring TestContext allows marking tests **@Transactional** to manage a transaction during test execution; some operations participating in the same transaction can be rolled back automatically. However:

- **MockMvc** in the same test thread may join the test's transaction depending on configuration, so post-test rollback can prevent the test from verifying a **real application commit**.
- A request to a web server running on its own port or another application/container runs in its own transaction; rollback in the JUnit method **does not** undo the server's commit.
- A Kafka consumer runs asynchronously with its own transactions and offsets; messages cannot be "rolled back" by a test rollback.
- Across two databases belonging to two systems, there is by default no single shared ACID transaction.

Choose cleanup/schema resets or transaction control based on the **behavior that must be proven**, instead of annotating every integration test with **@Transactional** by default. If a test must verify error rollback, inspect the persisted/unpersisted state after the action completes.

## 9. Fixtures for Kafka and Asynchronous Data

In an Order → Kafka → Inventory flow, database rows alone are insufficient. A **fixture** may also include:

- An Order existing in **PENDING** state in the sending system's database.
- Inventory having enough stock and **no reservation** for orderId.
- Deterministic **event ID**, topic, key, schema version, and correlation ID values.
- A real consumer subscribed to the right topic and ready to receive messages.
- An **inbox/dedup** table without a marker for eventId in a new-processing scenario; or **already containing** the marker in a replay scenario.

~~~mermaid
flowchart LR
    S[Fixture Order PENDING] --> OD[(Order DB)]
    I[Fixture available=3] --> ID[(Inventory DB)]
    T[Test action] --> K[(Real Kafka)]
    K --> C[Real Inventory consumer]
    C --> ID
    T -. Poll state .-> ID
~~~

### 9.1. Do not pre-create results when testing a consumer

If the goal is to prove that the consumer actually **creates a reservation after receiving an event**, the fixture must maintain a state with **no reservation** before publishing. If the fixture inserts the reservation beforehand, an assertion that "the DB has one reservation" can pass even if the consumer never runs.

For example:

~~~gherkin
Scenario: New reservation event is processed
  Given Inventory has available = 3 for SKU-A
  And there is no reservation for ORD-A
  And there is no inbox marker for eventId EVT-A
  When publishing reservation.requested(EVT-A, ORD-A, SKU-A, 2) to real Kafka
  Then Inventory eventually has exactly one RESERVED reservation for ORD-A
  And available remaining is 1
  And inbox records that EVT-A was processed
~~~

In Java, you can use Awaitility to wait for state convergence:

~~~java
import java.time.Duration;
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;

await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        assertEquals(1, fixtures.countReservations(orderId));
        assertEquals(1, fixtures.available(sku));
    });
~~~

The 15-second limit is illustrative and must be tuned to system and environment requirements. Do not use a fixed **Thread.sleep** as a substitute for a completion condition. On timeout, collect logs, eventId, consumer group/offset, retry state, and dead-letter topic state.

### 9.2. Replay fixtures must distinguish "processed" from "unprocessed"

To test an **idempotent consumer**, there are at least two options:

1. **Publish the same event twice** to a real broker; wait for evidence that the consumer processed or ignored **both**, then verify only one side effect.
2. **Pre-seed** the inbox marker along with already-processed business data, then republish the event; verify no new side effect occurs. This focuses on the deduplication branch without proving the first-time processing path.

Do not conclude replay is safe just because one row appears after the first publish. The second message might not have been consumed yet. If you must verify across two services, run **both services** with the relevant broker and databases; using a fake producer limits evidence strictly to the consumer under test.

### 9.3. Broker isolation is part of the fixture

Kafka tests must account for topics, message keys, consumer groups, offsets, and eventIds. Use a test-run namespace or dedicated resources when feasible. If multiple tests share a topic and group, another consumer may steal the test's message or old messages may enter the application after fixtures have been deleted.

Cleanup must be designed so unprocessed events do not keep affecting other tests' fixtures. In shared environments, avoid deleting entire topics or resetting consumer groups unless you have exclusive ownership.

## 10. Fixtures for HTTP and External Dependencies

When a service calls another system's API, there are three common scopes:

| Goal | Fixture/dependency | Conclusions that can be drawn |
|---|---|---|
| Test adapter/client handling of API responses | Contract-backed HTTP stub with success/error responses | Client handles simulated responses properly |
| Test internal logic + database of one service | Real PostgreSQL, stubbed partner HTTP | SUT service and DB behave correctly under simulated partner scenarios |
| Test two systems executing together | Real Service A and B, isolated data on each side | Cross-system API, network, and state interactions verified within scope |

For example, to test how Order Service reacts when Inventory returns **409 OUT_OF_STOCK**: configure a stub returning the contracted error, seed Order with a **PENDING** order, and observe whether Order transitions to **REJECTED** or remains unchanged per the rules. That is a component integration test of Order with Inventory simulated.

To test **real Inventory** rejecting a reservation when out of stock: seed available = 0 in real Inventory, call the real endpoint, and read Inventory's DB. Do not use a fixed **409** response from WireMock to conclude that Inventory's stock logic works properly.

With partner sandboxes such as payments, email, or shipping, fixtures also require test accounts/tenants, reset mechanisms, rate limits, version state, and reproducible data. Do not rely on staging state created incidentally by another team.

## 11. Isolating Fixture Data in CI

### 11.1. Three levels of isolation

| Level | Example | Best suited for | Caution |
|---|---|---|---|
| **Record-level** | SKU/orderId with unique UUID, cleanup by ID | Multiple tests sharing a database without contending for state | Does not protect global resources or async side effects |
| **Namespace/schema-level** | Dedicated schema, tenant, topic, or test-run prefix | Multiple tests/pipelines running in parallel | Must ensure every query, cache, and consumer uses the right namespace |
| **Environment/container-level** | Dedicated database/container per test class/run | Strong isolation, easy reset | Startup cost, CPU/RAM, and migration time |

**Testcontainers** provides controlled real dependencies, yet **a shared container** within a class still holds state from every test that has run. Even separate containers do not isolate external APIs or external Kafka brokers if tests still share those resources.

### 11.2. Predictable and traceable data

Prefer:

- **Unique test IDs** for business keys requiring isolation; keep the same ID across records belonging to the same scenario.
- **Fixed business values** for quantities, statuses, monetary amounts, and timestamps so outcomes are easy to interpret.
- **Controllable clocks** for expiry/TTL; avoid assertions tied to environment-dependent wall-clock time.
- **Clearly named factories/builders**; avoid randomizing every field, which makes failures hard to reproduce.
- **Logging correlationId/testId on failure** to trace through logs and databases.

A retry test must reuse the **same eventId/orderId** per contract; generating a new UUID on retry accidentally turns it into two independent commands. In stock-contention concurrency tests, the two orderIds must differ while the SKU must be identical within **that specific scenario**.

### 11.3. Cleanup in dependency order and by ownership

With a schema having foreign key **reservations.sku → stock.sku**, cleanup must delete reservations before stock. If the system has outbox, audit, inbox, or other aggregate tables, account for related records. Delete only identifiable data owned by the test.

Do not **TRUNCATE** shared tables in an environment where other tests run in parallel. If using a database/schema provisioned exclusively for the test, resetting everything can be appropriate, provided it is truly owned by that test. Cleanup should run even when assertions fail (e.g., in **@AfterEach** or **finally**), though with asynchronous consumers you must wait for processing/completion before deleting source data the consumer may still reference.

### 11.4. Watch out for Spring TestContext caching and lifecycle

Spring can cache ApplicationContexts across test classes. If a cached context's datasource points to a Testcontainers PostgreSQL container stopped by the previous class's lifecycle, the next class can hit connection errors even when its fixtures are correct. Match container lifecycles with context lifecycles or ensure the context is recreated appropriately. Do not overuse **@DirtiesContext** to cure every issue; it significantly increases context startup overhead.

**Container reuse** in local development can save startup time but increases the risk of leftover state. CI should have a clearly defined lifecycle/reset strategy rather than relying on containers happening to be clean.

## 12. Anti-Patterns to Avoid

| Anti-pattern | Why it causes harm | Fix |
|---|---|---|
| **Sharing SKU-001 across all tests** | Stock contention, unique key errors, or cleanup deleting another test's data | Assign per-test IDs or namespaces; share only deliberately within one scenario |
| **Fixtures loaded with irrelevant data** | Obscures failure root causes and slows down seeding | Build the minimal state needed to prove the rule |
| **Pre-inserting results into DB before testing consumer** | Test passes even if consumer never runs | Before action, confirm target state is absent |
| **Synthesizing data missing business relationships** | Test exercises a state impossible in production | Construct the full valid relationship/fingerprint/stock chain per invariants |
| **Hiding fixtures inside a When API helper** | Blurs Given/When; hard to control side effects | Separate seeding, action, and assertions |
| **Asserting only HTTP status** | Can miss partial writes or duplicate side effects | Read real DB/event state, including on error paths |
| **Relying on @Transactional rollback for Kafka too** | Messages and separate-transaction consumers are not rolled back | Design cleanup/reset per dependency |
| **Using fixed sleeps for eventual consistency** | Slow tests or flaky under CI load | Poll real conditions with a finite timeout |
| **Seeding without cleanup when tests fail** | Reruns depend on stale data | Clean up via finally/@AfterEach or dedicated environments |
| **Reusing mutable static factories** | Cross-test data mutation in parallel runs | Create fresh objects per test, prefer immutable values |
| **Testing races with two sequential requests** | No real contention | Send concurrent requests and assert final DB state |
| **Deleting "shared" data to run tests** | Breaks other tests or wipes staging data | Restrict cleanup to test-owned resources |

## 13. Process for Designing a Fixture for a New Scenario

1. **Read the requirement and pick the invariant** to prove: no overselling, idempotency, rollback, exactly-once message effect, etc.
2. **Determine SUT scope**: controller/service/DB inside one app or across a broker and two real systems.
3. **List present and absent data** before the action: tables, statuses, counters, inbox, cache, topics.
4. **Name states in business terms** rather than SQL terms, e.g., *warehouse with exactly N available*.
5. **Select minimal yet valid data**: business keys, FK relationships, consistent stock/reservation state.
6. **Persist the fixture explicitly** via an appropriate fixture store/API setup; wait for dependency and consumer readiness when needed.
7. **Trigger the action on the real integration path** demanded by the test goal.
8. **Assert the response and final state** in the exact dependencies; for async flows, use polling and verify full event processing.
9. **Clean up or isolate resources**, including transactions, messages, schemas, and data in other systems if in scope.
10. **Run repeatedly and in parallel** to confirm the fixture has no order or leftover-state dependencies.

A fixture is considered good when reading **Given** immediately reveals the assumed state, and reading **Then** shows the conditions that must hold so the entire test can run independently again.

## 14. Practice Exercises

### Exercise A: Reservation data

Given **SKU-A available = 5**, Inventory allows reservations when sufficient stock exists. Write Given–When–Then and design dedicated fixtures for:

1. Reserving **5** items.
2. Reserving **6** items.
3. Resending a reservation request for **3** items with the same **orderId**.
4. Sending the same orderId while changing quantity from **3** to **2**.
5. Two different orderIds contending for **the last single unit** of SKU-A.

For each case, specify **reservation count before/after**, available before/after, HTTP status, and how to isolate during parallel runs. Case (3) must verify stock decreases only once; case (5) requires truly concurrent requests, not two sequential calls.

### Exercise B: Payment flow and duplicate events

Suppose **Payment Service** publishes **payment.completed** with **eventId**; **Order Service**'s consumer updates the order to **PAID** and writes a payment ledger record. Propose two fixtures:

- **Unprocessed event**: Order PENDING, no ledger/inbox marker yet; publish event and verify transition to PAID and exactly one ledger row.
- **Already processed event**: Order PAID, ledger/inbox marker present; republish the same eventId and verify unchanged status and ledger count.

Explain when **real Kafka + real consumer** must run, how to wait for consumer readiness, and why asserting only that a message was published is insufficient.

### Exercise C: Investigating CI flakiness

A test suite shares a PostgreSQL container; every test inserts **SKU-TEST** with available = 10. Running individually passes, running in parallel sometimes fails with **duplicate key** or wrong available counts. One test uses **@Transactional** yet still leaves Kafka events behind after rollback.

Analyze the two independent issues: **fixture/database contention** and **transaction boundary mismatch**. Propose a test ID or schema isolation strategy, resource cleanup, and handling of late-arriving consumer event processing.

## 15. Checklist Before Promoting Fixtures to CI

- [ ] Fixtures express a **concrete business state**, not just a list of SQL statements.
- [ ] Explicitly specifies both **data present and data absent** at Given time.
- [ ] Related data maintains invariants: stock, reservations, ledger, inbox, or other system state.
- [ ] Builders create data; fixture stores persist state; actions and assertions are cleanly separated.
- [ ] The When path exercises the real components/dependencies the integration test must prove.
- [ ] Verification covers **response/messages** and **real state**; error paths also verify absence of side effects.
- [ ] Each scenario has independent business keys/namespaces, except deliberately shared keys for duplicate/race cases.
- [ ] Repeated, reordered, and parallel runs remain independent with safe cleanup or resets.
- [ ] Does not assume a JUnit transaction rolls back side effects in another HTTP server, broker, or consumer.
- [ ] For Kafka, fixtures control eventId, inbox state, consumer readiness, and eventual processing.
- [ ] Replay tests wait for evidence that **both messages** were processed/ignored before concluding no duplication occurred.
- [ ] Does not rely on data incidentally left in shared staging or from prior tests.
- [ ] When a test fails, correlation IDs, fixture IDs, logs, and relevant DB/broker states are traceable.

**Takeaway:** A good fixture does not merely populate the system with arbitrary data. It establishes the **exact business state before the action happens**, keeps data relationships consistent, and lets the integration test prove that the API, service, database, and messaging truly transition the system into the **expected final state**. Clarity in Given, verification against real state, and data isolation determine the reliability of your test suite in CI.
