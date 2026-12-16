# Designing Test Data Builders to Express Business Data

> **Chapter:** Test Code Architecture  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Context:** Learning integration test design to verify real interactions across APIs, services, databases, messaging, and external dependencies; practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a CI-stable test suite.

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain why a **test data builder** is an architectural component of test code rather than merely a way to shorten object instantiation calls.
2. Design builders with **valid defaults**, business-named methods, boundary customization capabilities, and built outputs with independent state.
3. Distinguish builders creating **data**, fixtures creating **system state**, and helpers triggering **test actions**.
4. Use builders in JUnit/Spring integration tests with Testcontainers PostgreSQL to verify HTTP responses, transactions, and real persisted data.
5. Design data for missing-data, duplicate, asynchronous, and parallel execution scenarios without causing cross-test interference in CI.

## 1. The Problem: Tests Have Data Without Expressing Business Intent

Suppose a test verifies an inventory reservation system before order creation. The following snippet is hard to understand even though it compiles and runs:

~~~java
var request = new ReservationRequest(
    "x1", "y2", 3, "V2", null, true
);
var stock = new StockRow("y2", 3, 0, "ACTIVE", false);
~~~

Readers must open each constructor definition to tell:

- Which value is the order ID, product code, or quantity?
- Why was quantity 3 chosen?
- Which state represents valid default data and which field is being intentionally varied?
- Can another test reuse this object without carrying over stale state?
- Does the data exist only in memory or has it been written to the database?

If every test manually constructs requests, entities, JSON, SQL, and messages with arbitrary values, the suite quickly suffers from **magic values**, colliding fixture keys, missing required fields, and shared-data failures under parallel execution.

**Test data builders** solve this architectural problem by providing a way to construct data with **clear business meaning**:

~~~java
var request = ReservationRequestBuilder.forCase(testId)
    .withQuantity(3)
    .build();

var stock = StockRowBuilder.forSku(request.sku())
    .withAvailable(3)
    .build();
~~~

Just by reading the snippet, the scenario is clear: **reserving a quantity exactly equal to available stock**. The builder hides irrelevant initialization details while surfacing the values that drive the scenario directly at the test site.

> Core principle: **Hide data details irrelevant to the test story, while highlighting the data that defines the business rule under proof.**

## 2. Scope of Responsibilities: Builder, Fixture, and Action

Three kinds of helpers are easily mixed up despite having distinct responsibilities:

| Component | Responsibility | Example | Should Not Do Itself |
|---|---|---|---|
| **Test data builder** | Construct data objects with per-attribute customization | Create a reservation request with quantity 3 | Insert into DB, send HTTP, publish to Kafka |
| **Fixture store/setup** | Establish real initial state within the SUT scope | Insert stock with available count 3 into PostgreSQL | Decide HTTP response rules or hide assertions |
| **Action/helper** | Trigger the execution path under test | Send POST via MockMvc, publish event to broker | Create hard-to-trace hidden state |
| **Assertion helper** | Read and express outcomes to prove | Count reservations, read stock quantity | Mutate DB to make tests pass |

A readable structure:

~~~text
Given  ReservationRequestBuilder creates the business request
       StockRowBuilder creates the stock data description
       InventoryFixtureStore writes stock to real database

When   MockMvc sends request through controller → service → repository

Then   Assert response and read back database to verify state
~~~

Builders primarily return **values**, without side effects. If a method named **aCustomer()** itself calls APIs or inserts six related records, readers cannot predict test state. Place write operations inside a fixture store with explicit names such as **insertStock**, **createCustomerThroughApi**, or **seedEventInbox**.

### Distinguishing from Other Data Creation Patterns

- **Object Mother** typically provides static methods returning prebuilt variants, such as **validReservation()** or **outOfStockReservation()**. Convenient when combinations are few, but explodes quickly as fields multiply.
- **Fixture factory** can either return data or write to the system depending on its own contract. Name and document clearly whether it returns objects or causes side effects.
- **Test data builder** supports customizing individual fields from an understandable starting point; especially useful when testing many variants of requests/events/entities.
- **Scenario factory** can combine multiple builders into one consistent precondition bundle. Use when business relationships repeat widely, rather than building a “god builder” that does everything.

Do not force a builder onto every object: for a two-field record whose meaning is obvious, a constructor or simple factory method is usually easier to read.

## 3. Illustrative Business Contract: Inventory Reservation

We use one consistent story throughout the lesson. **Inventory Service** accepts reservation requests:

~~~http
POST /v1/reservations
Content-Type: application/json

{
  "orderId": "ORD-IT-123",
  "sku": "SKU-IT-123",
  "quantity": 2
}
~~~

Assumed rules:

1. **Stock** has a unique **sku** and non-negative **available** count.
2. **Quantity** must be a positive integer; requesting the exact available stock is valid.
3. Unknown SKU returns **404 SKU_NOT_FOUND** and writes no reservation.
4. Quantity exceeding stock returns **409 OUT_OF_STOCK**, without decrementing stock or writing a reservation.
5. First creation returns **201**, writes one reservation in **RESERVED** status, and decrements stock accordingly.
6. Resending the same **orderId** and payload returns the idempotent result; in this example **200** with the existing **reservationId**, without decrementing stock a second time.
7. Same **orderId** with a changed payload returns **409 IDEMPOTENCY_CONFLICT** and creates no new effect.

These response codes are **illustrative contract assumptions for the example**, not universal rules for every API. When applying to a project, adapt builders, fixtures, and assertions to the real contract.

Integration test path:

~~~mermaid
flowchart LR
    B[Request Builder] --> T[JUnit Test]
    S[Stock Builder] --> F[Fixture Store]
    F --> DB[(Real PostgreSQL)]
    T --> M[MockMvc]
    M --> C[Controller]
    C --> A[Application Service]
    A --> R[Repository]
    R --> DB
    T --> Q[DB/HTTP Assertions]
    DB --> Q
~~~

Objects built by the builder **are not a fake database**: stock fixtures must be written to real PostgreSQL; POST must traverse the chosen Spring stack; assertions read post-action state. If Kafka or another service is involved, the test may only conclude about the real dependencies actually running in test scope.

## 4. Desirable Properties of a Test Data Builder

### 4.1. Valid and Meaningful Defaults

Calling **build()** without customization should produce a **commonly valid business example**: positive quantity, valid SKU format, scenario-specific orderId. Never default quantity to 0 just because that is Java **int**'s default, or every non-validation test will have to override it.

Do not over-assume defaults: if **role=ADMIN** or **paymentStatus=PAID** changes permissions or processing paths, the test should state that decision explicitly. Defaults should represent a normal path without obscuring significant business roles or states.

### 4.2. Change a Field, See That Field

Methods should directly express business data:

~~~java
ReservationRequestBuilder.forCase(testId)
    .withQuantity(4)
    .build();
~~~

When testing boundary values, **withQuantity(4)** is far more transparent than a vague **makeInvalid()**. Semantic methods like **forSoldOutSku()** remain helpful if the business condition is genuinely stable and clearly named; however, avoid hiding counts or configurations that obscure which exact boundary the test proves.

### 4.3. Reusable Builder, Non-Shared Output State

Never store a mutable builder in a **static** field modified across multiple tests. Each test should create a fresh builder, and each **build()** call should return a distinct object. An immutable request object like a Java **record** prevents other tests or helpers from mutating data after assertions are written.

### 4.4. Ability to Intentionally Construct Invalid Data

For API validation tests, you may need **withQuantity(0)** or **withQuantity(null)** to prove the controller/server rejects them. If the builder itself throws **IllegalArgumentException** during **build()**, the request never reaches the application and the test no longer verifies integration validation.

Make a clear distinction:

- **Builders for request/transport DTOs** may produce invalid inputs to send to the API.
- **Builders for domain objects** should only build valid domain states if domain constructors/factories enforce invariants.
- **Fixtures for databases** should respect constraints; if testing that the DB rejects constraint violations, write a dedicated test rather than silently bypassing invariants.

### 4.5. Controlling Identifiers, Time, and Randomness

An integration test needs data that **does not collide** in parallel runs while staying traceable. Generate **testId** once at the start of each test, then derive **orderId**, **sku**, correlation IDs, or namespaces from that identifier.

For time-dependent business rules, prefer a controllable **Clock**; for example, fix an expiration time and test before/at/after the boundary. Avoid scattering **Instant.now()** inside builders because CI execution timing can change outcomes. When generating UUIDs to avoid collisions, log those identifiers on test failure to reproduce state.

## 5. Writing a Builder for Business Requests

The example uses Java 17+ with **record** as the transport DTO. In a real project, place these classes in test fixtures packages and use the exact DTO/JSON contracts supported by the application. The snippet below illustrates data construction standalone:

~~~java
record ReservationRequest(
        String orderId,
        String sku,
        Integer quantity
) {}

final class ReservationRequestBuilder {
    private String orderId;
    private String sku;
    private Integer quantity = 2; // normal, valid path

    private ReservationRequestBuilder(String testId) {
        this.orderId = "ORD-IT-" + testId;
        this.sku = "SKU-IT-" + testId;
    }

    static ReservationRequestBuilder forCase(String testId) {
        return new ReservationRequestBuilder(testId);
    }

    ReservationRequestBuilder withOrderId(String value) {
        this.orderId = value;
        return this;
    }

    ReservationRequestBuilder withSku(String value) {
        this.sku = value;
        return this;
    }

    ReservationRequestBuilder withQuantity(Integer value) {
        this.quantity = value;
        return this;
    }

    ReservationRequest build() {
        // Return a new record; builder never writes DB or calls APIs.
        return new ReservationRequest(orderId, sku, quantity);
    }
}
~~~

**Why Integer instead of int?** In a request DTO, **null** can represent a JSON **null** field, whereas **0** is a distinct meaningful value. If you must distinguish an **absent field** from a **field with value null**, inspect raw input JSON or use binding types/logic that distinguish them; **Integer** alone is insufficient since many mappers deserialize both to **null**.

The mutable builder in this example is scoped solely **to the current test**. Each **build()** call creates a new record; never share a **static final ReservationRequestBuilder** fixture. If a builder must be shared across threads, design it immutably so each **with...()** returns a copy. That adds code overhead; do so only when genuinely needed.

### Expressing Business Intent at the Call Site

~~~java
String testId = "case-" + UUID.randomUUID();

// Normal valid case.
var normal = ReservationRequestBuilder.forCase(testId).build();

// Boundary value: exact quantity 3.
var exactStock = ReservationRequestBuilder.forCase(testId)
    .withQuantity(3)
    .build();

// Invalid value: API must reject.
var zeroQuantity = ReservationRequestBuilder.forCase(testId)
    .withQuantity(0)
    .build();

// Keep the same orderId, change payload to test conflict.
var changedRetry = ReservationRequestBuilder.forCase(testId)
    .withQuantity(1)
    .build();
~~~

Variants sharing the **same testId** should only appear within a single scenario intentionally testing comparisons or retries. **Never** reuse the same ID across independent parallel tests. When two variants must be stored as two separate orders, generate two distinct **testId**s.

## 6. Builders for Existing Data and the Fixture Store Class

An API request is one kind of data; existing inventory state in the database is another. Separate the two builders so tests clearly display **inputs** vs. **preconditions**.

~~~java
record StockRow(String sku, int available) {}

final class StockRowBuilder {
    private final String sku;
    private int available = 3;

    private StockRowBuilder(String sku) {
        this.sku = sku;
    }

    static StockRowBuilder forSku(String sku) {
        return new StockRowBuilder(sku);
    }

    StockRowBuilder withAvailable(int value) {
        this.available = value;
        return this;
    }

    StockRow build() {
        return new StockRow(sku, available);
    }
}
~~~

Here, defaulting **available=3** makes sense only for the reservation example. If the application tracks multiple warehouses or item states, expand the builder so relevant business fields stand out, such as warehouse, reserved, available, or stock version.

Keep database operations inside the **fixture store**:

~~~java
import org.springframework.jdbc.core.JdbcTemplate;

final class InventoryFixtureStore {
    private final JdbcTemplate jdbc;

    InventoryFixtureStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void insertStock(StockRow row) {
        jdbc.update(
            "insert into stock(sku, available) values (?, ?)",
            row.sku(), row.available()
        );
    }

    int available(String sku) {
        return jdbc.queryForObject(
            "select available from stock where sku = ?",
            Integer.class,
            sku
        );
    }

    int countReservations(String orderId) {
        return jdbc.queryForObject(
            "select count(*) from reservations where order_id = ?",
            Integer.class,
            orderId
        );
    }

    void cleanup(String orderId, String sku) {
        jdbc.update(
            "delete from reservations where order_id = ?", orderId
        );
        jdbc.update("delete from stock where sku = ?", sku);
    }
}
~~~

The **fixture store** performs only explicit read/write operations and never “heals” data to make assertions pass. It may use raw SQL because a fixture's job is state setup, while the **action under test** must still pass through the real controller/service/repository; never use raw SQL to fake business behavior and conclude the API path works.

Simplified example schema:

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

In a real application, schemas must be created and managed by **migrations**; never recreate tables inside individual tests. If there are additional foreign keys, triggers, outbox tables, or audit tables, fixtures/cleanup must account for all those relationships. Do not treat the example schema as canonical if your project uses a different data model.

### Writing Given That Reads Like Business Language

~~~java
var request = ReservationRequestBuilder.forCase(testId)
    .withQuantity(3)
    .build();

var stock = StockRowBuilder.forSku(request.sku())
    .withAvailable(3)
    .build();

fixtureStore.insertStock(stock);

// When: send real request through API.
// Then: verify HTTP response, available=0, and exactly one reservation.
~~~

In this case, the builder does not need a mysterious method like **withExactStock()** that silently alters both request and DB. The test visibly shows the **quantity equals available** relationship across two explicit lines.

## 7. Complete Integration Test with Spring, JUnit, and Testcontainers

Assume the Spring Boot application already has the **POST /v1/reservations** endpoint, entities, repositories, and migrations/schema described above, returning status codes per Section 3's contract. The example uses **JUnit Jupiter**, **Spring TestContext**, **MockMvc**, **JdbcTemplate**, **Jackson**, and **Testcontainers PostgreSQL**; builders and fixture store from Sections 5–6 sit in the same test package. This is a **template for an existing application**, not a standalone runnable project without application code and dependencies.

~~~java
import java.util.UUID;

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
import org.springframework.test.web.servlet.ResultActions;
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
class ReservationBuilderIntegrationTest {
    @Container
    static final PostgreSQLContainer<?> db =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", db::getJdbcUrl);
        registry.add("spring.datasource.username", db::getUsername);
        registry.add("spring.datasource.password", db::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;
    @Autowired JdbcTemplate jdbc;

    // Each test gets a unique identifier; components within the same scenario
    // intentionally share testId.
    private final String testId =
            UUID.randomUUID().toString().replace("-", "");
    private final ReservationRequest baseline =
            ReservationRequestBuilder.forCase(testId).build();

    private InventoryFixtureStore fixtures;

    @BeforeEach
    void setup() {
        fixtures = new InventoryFixtureStore(jdbc);
        fixtures.insertStock(
            StockRowBuilder.forSku(baseline.sku())
                .withAvailable(3)
                .build()
        );
    }

    @AfterEach
    void cleanup() {
        fixtures.cleanup(baseline.orderId(), baseline.sku());
    }

    private ResultActions send(ReservationRequest request) throws Exception {
        return mvc.perform(
            post("/v1/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .content(mapper.writeValueAsString(request))
        );
    }

    @Test
    void exactAvailableStockCanBeReserved() throws Exception {
        var request = ReservationRequestBuilder.forCase(testId)
                .withQuantity(3)
                .build();

        send(request)
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.status").value("RESERVED"))
            .andExpect(jsonPath("$.reservationId").isNotEmpty());

        assertEquals(0, fixtures.available(request.sku()));
        assertEquals(1, fixtures.countReservations(request.orderId()));
    }

    @Test
    void overStockBoundaryHasNoSideEffects() throws Exception {
        var request = ReservationRequestBuilder.forCase(testId)
                .withQuantity(4)
                .build();

        send(request)
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.code").value("OUT_OF_STOCK"));

        assertEquals(3, fixtures.available(request.sku()));
        assertEquals(0, fixtures.countReservations(request.orderId()));
    }

    @Test
    void unknownSkuDoesNotCreateReservation() throws Exception {
        var request = ReservationRequestBuilder.forCase(testId)
                .withSku("MISSING-" + testId)
                .build();

        send(request)
            .andExpect(status().isNotFound())
            .andExpect(jsonPath("$.code").value("SKU_NOT_FOUND"));

        assertEquals(3, fixtures.available(baseline.sku()));
        assertEquals(0, fixtures.countReservations(request.orderId()));
    }

    @Test
    void identicalRetryKeepsSameReservationAndStock() throws Exception {
        var request = ReservationRequestBuilder.forCase(testId)
                .withQuantity(2)
                .build();

        MvcResult first = send(request)
                .andExpect(status().isCreated())
                .andReturn();

        String originalId = mapper.readTree(
            first.getResponse().getContentAsString()
        ).path("reservationId").asText();
        assertFalse(originalId.isBlank());

        send(request)
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.reservationId").value(originalId));

        assertEquals(1, fixtures.available(request.sku()));
        assertEquals(1, fixtures.countReservations(request.orderId()));
    }
}
~~~

### Why Is This an Integration Test?

- **MockMvc** executes the flow through Spring MVC, service, repository, and connects to PostgreSQL from Testcontainers. It does not start a network-listening HTTP server on a port; verifying network paths requires a real web server test such as **RANDOM_PORT**.
- Data from the builder is serialized to JSON by Jackson; requests go through real serialization, binding, validation, and business handling instead of calling the service with a mocked repository.
- Fixtures are inserted into PostgreSQL rather than stubbing a repository. Assertions read back from the DB itself after the API returns its response.
- Negative tests confirm **no unintended side effects**: stock stays unchanged and no reservation exists, rather than stopping at HTTP errors.
- The retry test uses the **same payload and same orderId**, confirming `reservationId` is reused, row count remains one, and stock decreases only once.

Because each test generates its own **testId**, parallel tests do not collide on order IDs or SKUs in this example. However, unique IDs are only **one** isolation layer: if the application has global aggregate tables, shared caches, Kafka consumers, or linked records, apply corresponding isolation and cleanup.

Do not blindly add **@Transactional** onto the test class as a default cleanup strategy. Rollbacks managed by Spring TestContext apply only within specific transaction boundaries; requests executed by a separate server or processed by a Kafka consumer in another transaction will not roll back with the test. Even with synchronous MockMvc, understand the call path and commit points so transaction bugs are not masked.

## 8. Builders Spotlight Challenging Scenarios

### 8.1. Boundary Data: Showing Both Sides of a Condition

For the business rule **available >= quantity**, tests should expose the deciding numbers:

| Scenario | Request Builder | Stock Builder | Expectation |
|---|---|---|---|
| Last available unit reserved | withQuantity(1) | withAvailable(1) | Succeeds, available becomes 0 |
| Equal to available stock | withQuantity(3) | withAvailable(3) | Succeeds, available becomes 0 |
| Exceeds stock by one unit | withQuantity(4) | withAvailable(3) | OUT_OF_STOCK, DB unchanged |
| Quantity equals 0 | withQuantity(0) | withAvailable(3) | INVALID_QUANTITY, DB unchanged |
| Negative quantity | withQuantity(-1) | withAvailable(3) | INVALID_QUANTITY, DB unchanged |

**Each row is an independent scenario**, needing fresh initial fixtures. Do not run all rows sequentially against the same mutated stock row. With parameterized tests, create fresh state in **@BeforeEach** or reset per test invocation.

### 8.2. Retry: Changing One Field While Keeping the Business Key

~~~java
var original = ReservationRequestBuilder.forCase(testId)
    .withQuantity(2)
    .build();

var changedPayload = ReservationRequestBuilder.forCase(testId)
    .withQuantity(1)
    .build();

// Both share the same orderId; changedPayload is a modified request
// to test IDEMPOTENCY_CONFLICT.
~~~

Do not use two independent UUIDs when testing “same business key but different payload,” because that actually creates **two valid orders** and misses the idempotency conflict branch.

### 8.3. Missing Data: Absence Is a Given State

A request builder cannot by itself prove an SKU does not exist. You must set **Given** via fixtures—for instance, inserting stock only for **SKU-IT-123**, then sending a request for **MISSING-123** and verifying reservations remain 0. If a shared database might hold **MISSING-123** from a prior run, generate unique IDs or explicitly delete related data during setup.

Similarly, **a query returning an empty list** differs from **a request containing empty fields**. Builders create request inputs, whereas fixtures must establish the initial data state needed to test each case properly.

### 8.4. Concurrent Requests: Builders Create Two Commands, Not the Race

If stock has only **1** unit left and two different orders request **1** unit simultaneously, builders help construct two requests with **different orderIds** and the **same sku**:

~~~java
var a = ReservationRequestBuilder.forCase("A-" + testId)
    .withSku(sharedSku)
    .withQuantity(1)
    .build();

var b = ReservationRequestBuilder.forCase("B-" + testId)
    .withSku(sharedSku)
    .withQuantity(1)
    .build();
~~~

However, the race condition must be driven by a **harness**: start a real web server or suitable execution path, fire near-simultaneous requests from multiple clients/threads, and synchronize their start time. After both complete, verify **exactly one reservation**, stock at 0, and contract statuses/responses. A builder alone does not prove atomicity, oversell prevention, or transaction isolation.

## 9. Extending to Message Builders and External Dependencies

For an Order → Kafka → Inventory flow, test data builders can express **business-valid events** and control event IDs to test replay:

~~~java
import java.time.Instant;

record ReservationRequestedEvent(
    String eventId,
    String orderId,
    String sku,
    int quantity,
    Instant occurredAt,
    int schemaVersion
) {}

final class ReservationRequestedEventBuilder {
    private final String testId;
    private String eventId;
    private String orderId;
    private String sku;
    private int quantity = 2;
    private Instant occurredAt = Instant.parse("2026-01-01T00:00:00Z");
    private int schemaVersion = 1;

    private ReservationRequestedEventBuilder(String testId) {
        this.testId = testId;
        eventId = "EVT-IT-" + testId;
        orderId = "ORD-IT-" + testId;
        sku = "SKU-IT-" + testId;
    }

    static ReservationRequestedEventBuilder forCase(String testId) {
        return new ReservationRequestedEventBuilder(testId);
    }

    ReservationRequestedEventBuilder withEventId(String value) {
        eventId = value;
        return this;
    }

    ReservationRequestedEventBuilder withQuantity(int value) {
        quantity = value;
        return this;
    }

    ReservationRequestedEventBuilder occurredAt(Instant value) {
        occurredAt = value;
        return this;
    }

    ReservationRequestedEvent build() {
        return new ReservationRequestedEvent(
            eventId, orderId, sku, quantity, occurredAt, schemaVersion
        );
    }
}
~~~

From an immutable event:

~~~java
var message = ReservationRequestedEventBuilder.forCase(testId)
    .withQuantity(2)
    .build();

// Publish the same message twice over real Kafka when testing redelivery.
// After the consumer processes both, expect only one business effect.
~~~

**The builder only builds the event**; the publisher sends it to a real broker, the consumer runs real code, and assertions inspect post-processing state. If a test requires interaction between **two systems**, run both real systems within test scope. A stubbed producer or fake consumer only provides evidence at the simulated boundary.

### Notes on Time and Schemas

- Fixed **occurredAt** makes tests repeatable; in production, real events may use the application clock. Check timestamp/timeout expectations separately if the clock participates in business rules.
- **schemaVersion**, event keys, headers, and serialization formats are part of the contract. Payload builders do not replace verifying serializers or Schema Registry compatibility.
- For redelivery tests, **preserve the same eventId** per deduplication rules; change `eventId` only when simulating two independent business events.
- For asynchronous processing, use bounded polling (such as Awaitility) on target state. When proving **no duplicate processing**, gather evidence that both deliveries were received/processed or ignored before concluding.

## 10. Data and Transactions: Limits of Builders in Integration Tests

### Do Not Turn Builders into Shortcuts Around the Application

A test may use SQL to seed initial stock, but **When** must use the application path under test. If testing reservation correctness simply by calling **insertReservation** and comparing DB rows, you are only testing the fixture helper, not the controller, business service, or reservation transaction.

Nor should builders fabricate events from fake responses and claim the service published to Kafka. When proving a real publisher, observe records at the broker or verify broker interactions within the chosen test scope.

### Transactions and Cleanup Must Match Real Scope

| Resource | How to Create Test Data | Appropriate Isolation/Cleanup Strategy |
|---|---|---|
| Single service's PostgreSQL | Fixture store inserts seed data | Test ID + cleanup in foreign-key order, or dedicated DB/schema |
| Transaction running in another server | Seed via separate API/fixture | DB/API cleanup or container reset; never rely on JUnit transaction rollback |
| Kafka topic | Event builder + test producer | Per-run topic/namespace, consumer group, or event key; await consumer and clean state |
| External sandbox service | Request builder + real client | Dedicated tenant/test account, proper reset mechanism, avoid ID collisions |
| Cache or search index | Builder creates key/indexed document | Per-run prefix/namespace; verify eventual consistency before asserting |

When multiple related tables exist, a **Fixture Scenario** can document seed and cleanup order clearly, while keeping write operations separate from data builders. Delete only test-created rows; never **TRUNCATE** shared tables in CI unless the environment is exclusively dedicated to that test.

### Test Fixtures Must Be Stable Across Repeated Runs

Verify the following modes:

1. Run test in isolation: passes.
2. Rerun the same test: passes without stale state.
3. Reorder tests: passes.
4. Run multiple tests in parallel: no contention on SKUs/orderIds, consumer groups, or table rows.
5. When a test fails mid-execution: cleanup or reset still leaves the environment ready for reruns.

Unique UUIDs prevent business key collisions, yet are **insufficient** to avoid shared-resource contention if code touches a common **warehouseId**, account, topic, or global inventory counter. Analyze every data key mutated by the scenario.

## 11. Common Builder Design Mistakes

| Anti-Pattern | Problem | Remedy |
|---|---|---|
| **Builder with 40 unrelated methods** | Mixes request, domain, DB, and events; scenarios become unreadable | Split builders by data type and bounded context |
| **Always-invalid or meaningless defaults** | Every test must override many fields just to run | Pick a common valid business state |
| **Random numbers/names for every field** | Hard to reproduce bugs; unstable FK or business key relations | Randomize only identifiers needing uniqueness, log IDs, fix behavior-driving values |
| **Shared static mutable object** | Parallel tests mutate each other's data | Create a new builder per test, build immutable objects |
| **Builder directly writes DB or calls API** | Mixes Given/When; creates hidden side effects | Builders return data, fixture stores write state, actions trigger the path under test |
| **Helper names hiding boundaries** | **makeEverythingValid()** can erase the business fault being tested | Use concrete names like **withAvailable(3)**, **withQuantity(4)** |
| **Premature validation inside request builder** | Tests cannot send boundary or invalid inputs to API | Allow building intentionally invalid DTOs; keep invariants in domain builders |
| **Same testId across independent tests** | Unique key collisions and cleanup deleting each other's data | Issue per-case/run IDs, explicitly define shared keys when needed |
| **Assertions embedded in builder** | Hard to tell what condition the test actually proves | Keep assertions in tests or clearly named read-only helpers |
| **Reusing production entities directly as test DTOs** | Couples tests to persistence schemas and hinders contract evolution | Separate builders for API DTOs/events and fixture rows when needed |

### When Should You Create a High-Level Business Factory?

If many tests repeat the same dataset **request quantity=2 + stock available=3**, you can create a factory **aReservableScenario(testId)** returning a record:

~~~java
record ReservationScenario(
    ReservationRequest request,
    StockRow initialStock
) {}

static ReservationScenario aReservableScenario(String testId) {
    var request = ReservationRequestBuilder.forCase(testId).build();
    var stock = StockRowBuilder.forSku(request.sku())
        .withAvailable(3)
        .build();
    return new ReservationScenario(request, stock);
}
~~~

This is a **pure data factory**; it does not write to the DB. Tests can pass it to **fixtures.insertStock(scenario.initialStock())**. Do not expand the factory into a class that sends HTTP, drives Kafka, and checks assertions, or tests shrink into a single “doEverything” call that hides the rules under verification.

## 12. Process for Introducing Test Data Builders into an Integration Suite

1. **Identify meaningful duplication:** examine which requests/entities/events recur and which fields govern behavior. Do not build builders for every production field simply because it exists.
2. **Choose explicit data types:** request DTO, event, or DB fixture row; never blur multiple boundaries in one object.
3. **Set valid defaults:** calling `build()` uncustomized should yield normal happy-path data with understandable dependency states.
4. **Add business-named methods:** prefer **withQuantity**, **withOrderId**, **withAvailable**; high-level methods should state exact conditions.
5. **Separate side-effectful operations:** keep fixture store inserts/cleanup, HTTP clients, event publishers, and assertions as distinct steps.
6. **Test boundary branches:** missing data, zero/negative quantity, equal to stock, over stock, duplicate requests/events.
7. **Verify repeatability:** unique IDs, transactions/cleanup, no shared mutable builders, and state observations on real dependencies.

### Self-Practice Exercise

A **Wallet** service accepts transfer commands containing **transferId**, **fromAccount**, **toAccount**, and **amount**. Valid amounts range from 1 to 10,000,000 minor units; each valid command must record debit/credit entries in the ledger. Resending the same `transferId` and payload must not transfer funds a second time.

Design:

- **TransferRequestBuilder** with valid defaults and methods to customize amount, accounts, and `transferId`. Specify how to build an **amount=0** request that still reaches the API for validation testing.
- **AccountBalanceBuilder** creating initial balance **data**; **WalletFixtureStore** writing and cleaning up accounts/ledgers against a real database.
- Three tests covering **amount=1**, **amount=10,000,001**, and **retry with same transferId**. Each test must assert both the HTTP response and the state of **both accounts + ledger entry count**.
- A scenario where two distinct `transferId`s contend for the remaining balance; describe how to induce real concurrency and verify balances stay non-negative with no one-sided ledger writes.

**Self-check hint:** In the retry test, the builder must keep the same `transferId` across both sends and verify against the exact same persisted state. In the over-limit test, do not stop at HTTP 400—verify no balance or ledger row was modified.

## 13. Code Review Checklist for Builders

- [ ] Builder and field names align with **business terminology**.
- [ ] Default values represent a **valid case**, easy to understand and hiding no critical roles/states.
- [ ] Scenario-deciding values appear clearly near the **Given** step inside the test.
- [ ] Builders return fresh objects without mutating static/shared fixtures or causing hidden side effects.
- [ ] Invalid request inputs can be intentionally built to test API validation; domain invariants are not arbitrarily broken.
- [ ] Requests/events, persisted entities/rows, fixture setup, and actions are cleanly separated.
- [ ] Business keys and event IDs stay consistent within a scenario and distinct across independent tests.
- [ ] Empty states, duplicate records, and boundary values can be constructed with independent fixtures.
- [ ] Assertions inspect responses and real database/broker state within the chosen scope.
- [ ] Cleanup, transactions, and data sources support reruns and parallel execution in CI.
- [ ] Concurrency or async tests genuinely trigger races/consumers rather than inferring from builder objects.

**Takeaway:** A good builder makes a test read like a business example: **“3 units in stock, reserve 3 units, succeeds and stock drops to 0”**. Test data builders create **understandable data**, fixtures prepare **real state**, actions traverse **real integration paths**, and assertions prove **business invariants**. Keeping these four responsibilities distinct keeps your suite stable, extensible, and easy to investigate when CI fails.
