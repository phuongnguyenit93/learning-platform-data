# Separating Operational Support Code from Outcome Assertions

## 1. Why Separate These Two Types of Code in Integration Tests?

An integration test often has to do a lot before evaluating results: start Spring TestContext, provision a database via Testcontainers, create fixtures, send an HTTP request, wait for a consumer to process a message, read back records, and clean up data. This work easily buries the most important part of the test under dozens of lines of code: **what does the system actually need to prove?**

In the **Test Code Architecture** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, the goal is designing tests for real interactions across **APIs, services, databases, messaging, and external dependencies**, using **JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation** so suites stay stable in CI. To achieve that, distinguish two groups of responsibilities:

- **Operational support code (*test support / orchestration code*)**: prepare input preconditions, trigger the system, communicate with dependencies, observe state, await processing, and clean up resources.
- **Outcome assertions**: declare the true/false conditions the test uses to judge system behavior under the given inputs.

Core principle: **helpers perform actions and return observable data; assertions express expectations and decide pass/fail**. When both stay distinct, readers can glance at a test and immediately see what *Given* is, what *When* did, and what *Then* must hold.

Example:

```java
// Support: create inputs and execute operations.
String requestId = fixtures.newRequestId();
ResponseEntity<OrderResponse> response =
    ordersApi.createOrder(new CreateOrderRequest(requestId, "SKU-42", 2));
List<OrderRow> rows = orderDb.findByRequestId(requestId);

// Assertion: express the business contract.
assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
assertThat(rows).hasSize(1);
assertThat(rows.get(0).quantity()).isEqualTo(2);
```

If the expectation changes from `201` to `202`, the right place to edit is usually the **scenario's assertion** (and required contract), not an HTTP helper quietly checking status codes inside.

### Learning Outcomes

After this lesson, learners will be able to:

1. Properly identify **Arrange / Act / Assert / Cleanup** sections in an integration JUnit test.
2. Design fixtures, API drivers, database probes, message probes, and cleanup helpers without obscuring assertion meaning.
3. Distinguish assertions on observable outcomes, assertions on mock interactions, and infrastructure/fixture failures.
4. Write Spring Boot tests with PostgreSQL Testcontainers, real HTTP, and persistence-layer cross-checks.
5. Use Awaitility for asynchronous messaging while keeping success conditions explicit.
6. Review a test to spot **hidden assertions**, expectations derived from actual outputs, error-masking retries, and data isolation issues.

## 2. Responsibility Boundaries Within a Test

You can view a test as a short behavioral specification, with helpers acting as the tools that execute that specification.

| Question | Support Code Answers | Assertions Answer |
|---|---|---|
| Where do initial conditions come from? | Fixtures create customers, stock data, unique request IDs. | Should not claim business success just because fixtures ran. |
| How is the request sent? | HTTP client/driver calls `POST /api/orders`. | Which status/headers/body must the response have? |
| How is the DB read? | `JdbcTemplate` or repository probe returns rows/DTOs. | Is there one row with matching `requestId` and `quantity`? |
| How do we wait for async work? | Poll within deadline, query current state. | Has the projection/event reached the target result? |
| What data gets cleaned up? | Cleanup deletes test-created records and resources. | Successful cleanup does not mean the business flow passed. |
| Why did the test fail? | Helpers may throw when connections drop or fixtures fail. | Assertions identify which expectation mismatched observed data. |

**There is no rigid boundary solely by class name.** A helper may run technical precondition checks to avoid firing requests before Docker is ready. However, those checks are **preconditions to run the test**, not substitutes for system outcome assertions. Conversely, a function named `assertOrderPersisted(...)` is an **intentional assertion helper**, belonging in the Then section with a name expressing expectations—not invoked silently inside `createOrder(...)`.

### Practical Rules

- **Support actions:** use operational verbs like `createActiveCustomer`, `postOrder`, `findByRequestId`, `readKafkaRecord`, `deleteFixture`.
- **Assertions:** use `assertThat(...)`, `assertEquals(...)`, `assertThrows(...)`, `verify(...)`, or `assert...` / `should...` helpers stating what must hold.
- **Expected inputs:** defined independently by the scenario from requirements; never compute `expected` using the same logic under test.
- **Shared code:** prioritize reusing *how to act* and *how to observe*; only extract shared assertions when they represent the exact same contract verified across many tests.

## 3. Mapping to the Arrange–Act–Assert Model

A readable design follows this sequence:

```mermaid
flowchart LR
    A["Arrange\nCreate fixtures, configure deps"] --> B["Act\nSend HTTP / call service / publish message"]
    B --> C["Observe\nRead response, DB, broker, projection"]
    C --> D["Assert\nCompare against scenario expectations"]
    D --> E["Cleanup\nRemove state even on failure"]
```

**Arrange:** define valid inputs, seed prerequisites via fixtures, configure stubs or Testcontainers. If a test targets the customer-creation API, do not silently call that same customer-creation API to seed fixtures for a case where that API is the behavior being observed.

**Act:** trigger one primary behavior. For example, call HTTP `POST /api/orders` via `TestRestTemplate` to traverse the real HTTP server, controller, and service.

**Observe:** read the response, database rows, HTTP stub request journal, or consumer outcomes. This remains a technical operation: reading data does not yet say the data is **correct**.

**Assert:** compare against predefined expectations: HTTP `201`, row count of 1, matching `requestId`, consumer produced the expected projection, no unintended records exist.

**Cleanup:** delete or reset test data even when assertions fail; use `@AfterEach`, `try/finally`, appropriate transaction rollbacks, or destroy isolated databases/containers.

In practice, you can interleave **Observe → Assert** to fail fast before observing another boundary. There is no need to force every test into five rigid functions. What matters is keeping **action → evidence → expectation** visibly clear.

## 4. Support Code Types Needed in Integration Tests

### 4.1. Fixture / Builder: Creating Starting State

Fixtures prepare data so the test starts from known preconditions:

```java
final class CustomerFixture {
    private final JdbcTemplate jdbc;

    CustomerFixture(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void insertActiveCustomer(String customerCode) {
        jdbc.update(
            "INSERT INTO customers(customer_code, active) VALUES (?, true)",
            customerCode
        );
    }
}
```

The fixture above **only creates data**; it does not assert order creation succeeded. On constrained tables, an insert failure is a **setup** error that must surface clearly. Tests may inspect fixtures when diagnosing, but should never confuse fixture results with SUT results.

**Good fixture data:** unique per-run IDs, explicit input values, minimal enough to satisfy business preconditions. If data is created through an out-of-target path (such as raw SQL seeding), note clearly that seeding does not prove the customer creation API works.

### 4.2. Driver / Test Client: Triggering Behavior

Drivers encapsulate protocol mechanics while leaving expectation decisions to the test:

```java
final class OrdersHttpClient {
    private final TestRestTemplate http;

    OrdersHttpClient(TestRestTemplate http) {
        this.http = http;
    }

    ResponseEntity<OrderResponse> create(CreateOrderRequest request) {
        return http.postForEntity(
            "/api/orders", request, OrderResponse.class
        );
    }
}
```

The `create` method **returns ResponseEntity** so the test asserts `201`, `400`, or `409` per scenario. If the helper threw `AssertionError` by default whenever status wasn't `201`, validation/duplicate error tests could not reuse the driver, and expectations would be hidden from readers.

### 4.3. Probe / Reader: Observing Real State

A database probe reads persistence-boundary data, keeping lengthy SQL out of every test:

```java
record OrderRow(Long id, String requestId, String sku, int quantity) {}

final class OrderDbProbe {
    private final JdbcTemplate jdbc;

    OrderDbProbe(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    List<OrderRow> byRequestId(String requestId) {
        return jdbc.query(
            """
            SELECT id, request_id, sku, quantity
            FROM orders WHERE request_id = ?
            """,
            (rs, rowNum) -> new OrderRow(
                rs.getLong("id"),
                rs.getString("request_id"),
                rs.getString("sku"),
                rs.getInt("quantity")
            ),
            requestId
        );
    }
}
```

Probes **return lists**—including empty or multi-row results—so scenarios can assert `hasSize(1)`. A helper using `LIMIT 1` to return a single row can accidentally mask duplicate-record bugs; a helper turning “row not found” into “service didn't save” also reduces failure diagnostic clarity. Return types and names should be clear enough for test authors to choose exact checks.

### 4.4. Waiter: Coordinating Asynchronous Checks Without Fabricating Outcomes

When waiting on message consumers, deadlines and polling intervals can live in shared helpers. However, the condition that must hold should remain a **visible assertion** in the test:

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        List<ProjectionRow> rows = projectionDb.byRequestId(requestId);
        assertThat(rows).singleElement()
            .satisfies(row ->
                assertThat(row.status()).isEqualTo("CREATED")
            );
    });
```

Here Awaitility coordinates **retrying the observation**; `assertThat` renders the verdict. Putting assertions inside the callback is **intentional**: Awaitility retries until they pass or the deadline expires. Burying everything inside `waitUntilReady()` without showing `status == "CREATED"` in the test makes reviewing scenario success criteria difficult.

### 4.5. Cleanup / Resource Lifecycle

A function like `deleteOrderFixture(requestId)` cleans up records, events, and resources created by the test. For HTTP tests running the server on another thread, `@Transactional` on the test **does not roll back** server-committed transactions; real cleanup or isolated databases are needed. When messaging is active, avoid deleting rows prematurely while consumers might still write state after cleanup.

Cleanup should run even when tests fail, without silently swallowing errors. If cleanup fails, preserve the original failure exception and append cleanup details rather than letting retries turn dirty runs green.

## 5. Types of Outcome Assertions

Not all assertions carry equal weight. Choose the type matching the **test objective**:

| Assertion | Example | What It Proves | What Remains Unproven |
|---|---|---|---|
| HTTP response | Status `201`; `Location` header; JSON has `requestId` | API returns expected response in test config | Database committed if DB wasn't observed |
| Persistence | `orders` has one row with matching fields | Real data persisted in connected DB | HTTP routing if test called service directly |
| Message transport | Test consumer reads right topic/key/payload | Record traversed broker in test env | Business consumer updated downstream state |
| Async outcome | Final projection has `orderId` and right status | Observed consumer or flow produced outcome | All retry/rebalance edge cases handled |
| Mock interaction | `verify(gateway).reserve(...)` | SUT called mock Java interface with asserted args | Network, HTTP contract, real provider behavior |
| Negative invariant | No duplicate order when resending `requestId` | For this test case, data was not duplicated | Concurrency safety under arbitrary load |

**Assertions on mock interactions are still assertions**, yet what they assert is **the call to the mock**, not outcomes from a real dependency. In API–DB integration tests, `verify(repository).save()` is weaker evidence than inspecting PostgreSQL rows when persistence is the goal.

### 5.1. Verify Public Outcomes Before Implementation Details

Prefer user- or system-observable properties:

```java
assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
assertThat(stored).hasSize(1);
assertThat(stored.get(0).requestId()).isEqualTo(requestId);
```

Be cautious about asserting private method order, repository call counts lacking business significance, or internal structures prone to refactoring. Those assertions break tests even when external contracts remain valid.

### 5.2. Expectations Must Be Independent of Observed Data

Anti-pattern:

```java
OrderRow actual = orderDb.byRequestId(requestId).get(0);
assertThat(actual.quantity()).isEqualTo(actual.quantity()); // Always true.
```

Correct example:

```java
int requestedQuantity = 2;
var request = new CreateOrderRequest(requestId, customerCode,
                                     "SKU-42", requestedQuantity);
// ... call API and read DB ...
assertThat(actual.quantity()).isEqualTo(requestedQuantity);
```

For total-price calculations, construct fixed inputs and compute expected values from **specified business rules**; avoid invoking the production calculator itself to derive expected values. For rounding/`BigDecimal`, state the comparison policy explicitly (value, scale, or allowed tolerance).

## 6. Complete Example: HTTP/DB Support Helpers with Scenario Assertions

Suppose a Spring Boot application has:

- `POST /api/orders` accepting `requestId`, `customerCode`, `sku`, and `quantity`.
- The service checks that the customer is active, then writes to PostgreSQL's `orders` table.
- The server returns HTTP `201` with `id`, `requestId`, `sku`, and `quantity`.
- Tests use real PostgreSQL in Testcontainers with migrations creating `customers(customer_code, active)` and `orders(id, request_id, sku, quantity, customer_code)`.

The example below shows *code organization*, independent of a specific application repository. The controller/service and migrations described above must exist in the app for the code to run. The template uses Java 17+, Spring Boot 3.x, JUnit Jupiter, AssertJ, Testcontainers, and JdbcTemplate.

```java
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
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

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderCreationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    private String requestId;
    private String customerCode;

    @Test
    void createOrder_returns201AndPersistsExactlyOneOrder() {
        // GIVEN: fixture only prepares initial state.
        requestId = "it-order-" + UUID.randomUUID();
        customerCode = "it-customer-" + UUID.randomUUID();
        new CustomerFixture(jdbc).insertActiveCustomer(customerCode);

        var request = new CreateOrderRequest(
            requestId, customerCode, "SKU-42", 2
        );
        var ordersApi = new OrdersHttpClient(http);
        var ordersDb = new OrderDbProbe(jdbc);

        // WHEN: real action through HTTP server.
        ResponseEntity<OrderResponse> response =
            ordersApi.create(request);

        // THEN (API): expectations live directly in the scenario.
        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        OrderResponse body = response.getBody();
        assertThat(body).isNotNull();
        assertThat(body.id()).isPositive();
        assertThat(body.requestId()).isEqualTo(requestId);
        assertThat(body.sku()).isEqualTo("SKU-42");
        assertThat(body.quantity()).isEqualTo(2);

        // THEN (DB): probe reads real data, test compares.
        List<OrderRow> stored = ordersDb.byRequestId(requestId);
        assertThat(stored).hasSize(1);
        OrderRow row = stored.get(0);
        assertThat(row.id()).isEqualTo(body.id());
        assertThat(row.requestId()).isEqualTo(requestId);
        assertThat(row.sku()).isEqualTo("SKU-42");
        assertThat(row.quantity()).isEqualTo(2);
    }

    @AfterEach
    void cleanup() {
        // Assumes example has no child tables/async state.
        // If order_items/outbox exist, delete them before deleting orders.
        if (requestId != null) {
            jdbc.update(
                "DELETE FROM orders WHERE request_id = ?", requestId
            );
        }
        if (customerCode != null) {
            jdbc.update(
                "DELETE FROM customers WHERE customer_code = ?",
                customerCode
            );
        }
    }

    record CreateOrderRequest(
        String requestId, String customerCode,
        String sku, int quantity
    ) {}

    record OrderResponse(
        Long id, String requestId, String sku, int quantity
    ) {}

    record OrderRow(
        Long id, String requestId, String sku, int quantity
    ) {}

    // Support: does not check HTTP status or JSON contract itself.
    static final class OrdersHttpClient {
        private final TestRestTemplate http;

        OrdersHttpClient(TestRestTemplate http) {
            this.http = http;
        }

        ResponseEntity<OrderResponse> create(CreateOrderRequest request) {
            return http.postForEntity(
                "/api/orders", request, OrderResponse.class
            );
        }
    }

    // Support: does not assert row presence/absence.
    static final class OrderDbProbe {
        private final JdbcTemplate jdbc;

        OrderDbProbe(JdbcTemplate jdbc) {
            this.jdbc = jdbc;
        }

        List<OrderRow> byRequestId(String requestId) {
            return jdbc.query(
                """
                SELECT id, request_id, sku, quantity
                FROM orders
                WHERE request_id = ?
                """,
                (rs, i) -> new OrderRow(
                    rs.getLong("id"),
                    rs.getString("request_id"),
                    rs.getString("sku"),
                    rs.getInt("quantity")
                ),
                requestId
            );
        }
    }

    // Support: seeds fixture; makes no claim about order creation rules.
    static final class CustomerFixture {
        private final JdbcTemplate jdbc;

        CustomerFixture(JdbcTemplate jdbc) {
            this.jdbc = jdbc;
        }

        void insertActiveCustomer(String code) {
            jdbc.update(
                """
                INSERT INTO customers(customer_code, active)
                VALUES (?, true)
                """,
                code
            );
        }
    }
}
```

### 6.1. Reading the Test Structure by Purpose

- **Given:** the test generates unique `requestId` and `customerCode`; `CustomerFixture` only inserts a valid customer.
- **When:** `OrdersHttpClient.create(...)` calls the API over an HTTP socket to the embedded server running on a random port.
- **Then API:** assertions on `ResponseEntity` confirm status, ID, and fields visible to clients.
- **Then database:** `OrderDbProbe` queries real PostgreSQL; assertions confirm one row matching inputs and response.
- **Cleanup:** `@AfterEach` deletes committed data by test ID. It does not rely on JUnit transaction rollback because the HTTP server executes on a separate thread.

**Architectural benefit:** if the URL changes from `/api/orders` to `/v2/orders`, update `OrdersHttpClient`; if business rules switch to `202 Accepted`, update the scenario assertion; if table columns change, update `OrderDbProbe`. Each change has a clear home with minimal unintended ripple effects.

### 6.2. Limitations to State Explicitly

This test proves **API and database** within Testcontainers using the assumed inputs and schema. It does not yet verify messaging, payment providers, or performance. If the real flow emits events, enable and test the broker/consumer or explicitly document the substituted event publisher and any extra data requiring cleanup. Do not treat this illustration as proof that every production dependency ran.

## 7. Anti-Pattern: A Helper That Both Acts and Asserts Outcomes

A hard-to-maintain design typically looks like this:

```java
// AVOID: helper name hides expectations belonging in Then.
OrderResponse createSuccessfulOrder(CreateOrderRequest request) {
    var response =
        http.postForEntity("/api/orders", request, OrderResponse.class);
    assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
    assertThat(orderRepository.count()).isGreaterThan(0);
    return response.getBody();
}

@Test
void orderIsCreated() {
    createSuccessfulOrder(validRequest());
}
```

Problems:

1. **Contract is invisible in the test:** readers cannot tell whether HTTP status and database were asserted or only a request was sent.
2. **Poor reusability:** tests for `400 Bad Request` cannot use this helper, forcing another ambiguously named helper.
3. **Weak assertion:** `count() > 0` can pass from leftover rows unrelated to the request under test.
4. **Hard to debug:** when the helper fails, stack traces point inside shared helper code; the test name hides which boundary failed.
5. **Blurs setup and business failures:** a helper that seeds data, calls API, asserts, and cleans up in one function mixes root causes together.

Refactor:

```java
@Test
void createOrder_returns201AndStoresRequestedQuantity() {
    CreateOrderRequest request = fixtures.validOrderRequest();

    ResponseEntity<OrderResponse> response = ordersApi.create(request);
    List<OrderRow> rows = orderDb.byRequestId(request.requestId());

    assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
    assertThat(rows).hasSize(1);
    assertThat(rows.get(0).quantity()).isEqualTo(request.quantity());
}
```

Here `fixtures.validOrderRequest()` still must return a request with clear, unique data; reviewers can inspect the fixture if needed, while **outcome expectations** live right inside the test.

### Is It Ever Okay to Create Assertion Helpers?

Yes, when a contract genuinely repeats many times and remains **visibly called in Then**. Example:

```java
static void assertOrderMatchesRequest(
        OrderRow actual, CreateOrderRequest expected) {
    assertThat(actual.requestId()).isEqualTo(expected.requestId());
    assertThat(actual.sku()).isEqualTo(expected.sku());
    assertThat(actual.quantity()).isEqualTo(expected.quantity());
}

@Test
void createsOrder() {
    var request = fixtures.validOrderRequest();
    var response = ordersApi.create(request);
    var rows = orderDb.byRequestId(request.requestId());

    assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
    assertThat(rows).hasSize(1);
    assertOrderMatchesRequest(rows.get(0), request);
}
```

This helper acts as an **assertion DSL**: its name starts with `assert`, expectations are passed in, and it is called explicitly in Then. Never embed it inside `OrdersHttpClient.create()` or `OrderDbProbe.byRequestId()`. If assertion sets vary heavily across scenarios, keeping direct assertions is often easier to read.

## 8. Waiting on Asynchronous Messaging: Keep Assertions Visible to Readers

In a `POST /orders` → service → PostgreSQL → Kafka → consumer → `order_projection` flow, helpers can assist with creating Kafka consumers, querying projections, or polling brokers. Yet **event was published** and **final projection is right** are two separate expectations.

```mermaid
flowchart LR
    T["JUnit test"] -->|"Driver: send HTTP"| A["API + Service"]
    A -->|"Real JDBC"| D[("PostgreSQL")]
    A -->|"Real Producer"| K[("Kafka")]
    K --> C["Real Consumer"]
    C -->|"Save projection"| D
    T -->|"Probe: query"| D
    T -->|"Assertions: status + data"| R["Expected outcome"]
```

### 8.1. Asserting Final State with Awaitility

```java
String requestId = "it-" + UUID.randomUUID();
ResponseEntity<OrderResponse> created =
    ordersApi.create(new CreateOrderRequest(
        requestId, customerCode, "SKU-42", 2
    ));

assertThat(created.getStatusCode()).isEqualTo(HttpStatus.CREATED);

await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        List<OrderProjectionRow> projections =
            projectionDb.byRequestId(requestId);

        assertThat(projections).hasSize(1);
        assertThat(projections.get(0).status())
            .isEqualTo("CREATED");
    });
```

This is an illustrative template assuming `OrderProjectionRow` and `projectionDb` exist in the test. Awaitility repeats the **probe** and **assertion** until they succeed or time out. Timeouts must be finite with diagnostic logs on failure—never use arbitrary `Thread.sleep`.

### 8.2. Do Not Let Polling Helpers Mask Test Meaning

Example to avoid:

```java
// Easily masks bugs: returns true on any row, ignoring status.
boolean waitUntilReady(String requestId) {
    // ... poll until row count > 0, ignoring status field ...
    return true;
}

@Test
void consumerProcessesEvent() {
    assertThat(waitUntilReady(requestId)).isTrue();
}
```

If the goal is an event reaching `status == CREATED`, that condition must appear directly in the callback or inside a contract-named assertion DSL.

### 8.3. Transport Evidence and Consumer Outcomes Are Two Layers

- `verify(eventPublisher).publish(...)` proves a call to a mocked publisher if the publisher is mocked.
- Reading a record from Kafka Testcontainers confirms the record appeared with asserted topic, key, and payload.
- Querying `order_projection` via the database confirms the consumer produced the asserted outcome.
- To prove the whole producer–broker–consumer chain, run all corresponding real components and correlate data via `requestId`/`eventId`.

Never name a helper `assertEventDelivered` if all it does is `verify(mockPublisher)`. Naming must reflect **the evidence actually gathered**.

## 9. Organizing Directories and Support Layers by Boundary

Test code can be structured by responsibility independent of a project's exact package names:

```text
src/test/java/com/example/orders/
  integration/
    OrderCreationIT.java         # Scenario + assertions
    OrderDuplicateRequestIT.java
  support/
    fixture/
      CustomerFixture.java       # Seed, builders, cleanup
    driver/
      OrdersHttpClient.java      # HTTP/gRPC/message entry points
    probe/
      OrderDbProbe.java          # Read-only observations
      ProjectionDbProbe.java
      KafkaRecordProbe.java
    assertion/
      OrderAssertions.java       # Optional named assertion DSL
    environment/
      IntegrationEnvironment.java # Testcontainers/test configuration
```

This is a **structural suggestion**, not a rigid mandate. In small suites, helpers can sit directly inside the test class; extract into packages only when reuse adds clear value.

### Dependency Rules Across Layers

- **Scenario tests** depend on fixtures/drivers/probes and invoke specific assertions.
- **Fixtures** may use DB/API to create inputs but do not assert SUT business outcomes, aside from clearly named mandatory setup checks.
- **Drivers** know endpoints, formats, and request mechanics; they never assume business results are successful.
- **Probes** know how to read DB/broker data; they return raw data or observable DTOs without filtering out defects to detect.
- **Assertion DSLs** (if present) depend on observed data and expected values; they never trigger business actions or seed data.
- **Environment** starts and wires dependencies like PostgreSQL/Kafka Testcontainers and Spring profiles/ports; it contains no scenario expectations.

Avoid a support layer that simultaneously depends on multiple services, fixtures, assertions, and cleanup while exposing a single `runHappyPath()` function. When that happens, tests stop showing **what behavior is being proven**.

## 10. Distinguishing Test Failures from Infrastructure Failures

Two failure types must be reported accurately:

**Setup/operation failure:** Docker is not running, PostgreSQL is unready, migrations fail, fixture hits a unique constraint, HTTP socket fails to connect. These occur before the test has reliable outcome data to assert, or while gathering evidence. Keep explicit exceptions and logs.

**Assertion failure:** HTTP returns `200` instead of `201`, DB has two rows instead of one, wrong quantity, projection misses target status before the deadline. These are mismatches between **observed results** and **stated expectations**.

Avoid writing helpers like:

```java
try {
    return http.postForEntity("/api/orders", request, OrderResponse.class);
} catch (Exception ignored) {
    return ResponseEntity.ok(new OrderResponse(
        1L, request.requestId(), request.sku(), request.quantity()
    ));
}
```

The pseudocode above is dangerous: it turns connection failures into fake success responses, causing assertions to pass falsely. If using technical retries while waiting for dependency readiness, retry only recoverable errors with bounded attempts and deadlines, and preserve the last error—**never replace real outcomes with expected responses**.

Cleanup failures must also be observable; if cleanup fails after an assertion fails, preserve the original failure trace and attach cleanup details instead of letting teardown stack traces obscure the root cause.

## 11. How Transactions, Data Isolation, and Testcontainers Affect Test Organization

### 11.1. Do Not Assume Rollback Spans Every Dependency

In Spring TestContext, `@Transactional` on a test calling a **same-thread** service normally rolls back the test transaction if the service joins that transaction. However, when using `RANDOM_PORT`, requests execute on **another server thread**, where server transactions are independent of the JUnit transaction.

Therefore:

- **Setup helpers** must ensure their seeded data is committed and visible to server threads.
- **Probes** must read on an appropriate connection/isolation state after request completion.
- **Cleanup** must actually remove server-committed data rather than relying on test annotations.
- If consumers run asynchronously or services use `REQUIRES_NEW`, account for each transaction and side effect separately.

### 11.2. Isolate Fixtures So Assertions Mean Something

Use dedicated `requestId`, `eventId`, and customer codes per test. When `hasSize(1)` queries by a unique ID, it prevents false passes from another case's leftover rows.

In parallel suites, consider isolated schemas/databases/containers, unique topics/consumer groups, and suitable transaction isolation. Sharing a Kafka topic with the same consumer group can let test B's consumer steal test A's message, making assertions flaky.

### 11.3. Manage Test Environment Lifecycles

`@Testcontainers` and `@Container` manage containers per test class lifecycle; Spring contexts use their own cache. Sharing a Spring context across classes after an earlier class's container stopped can leave datasource beans pointing at dead ports. Design fixtures and environments so container lifecycles, context caching, and parallel execution align instead of having individual helpers start/stop containers ad hoc.

### 11.4. Do Not Let Helpers Spin Up Infrastructure Arbitrarily

A helper like `newOrderDbProbe()` should never silently launch a new PostgreSQL container or run migrations per assertion. Environments are provisioned explicitly before tests, drivers/probes reuse configured datasources, and cleanup runs at well-defined scopes.

## 12. Decision Table: Where Does Each Piece of Logic Belong?

| Action or Condition | Place In | Explanation |
|---|---|---|
| Create valid customer with unique code | Fixture | Setup precondition data. |
| Build JSON body and invoke `POST` | API driver | Execute protocol mechanics, return response. |
| HTTP must return `201` | Scenario assertion | Explicit expectation of the happy path. |
| HTTP must return `409` on duplicate request | Different scenario assertion | Same driver, different expectation. |
| Query orders by `requestId` | DB probe | Read evidence without judging pass/fail. |
| Exactly one order, `quantity == 2` | Scenario assertion or assertion DSL | Business contract to protect. |
| Mock inventory returning in-stock | Arrange/stub setup | Set input conditions; document substituted dependency. |
| `verify(inventory).reserve(...)` | Interaction assertion in scenario | Proves only mocked invocation with right arguments. |
| Poll DB after consumer runs | Awaitility + probe | Coordinate asynchronous observation. |
| Projection must reach `CREATED` status | Assertion inside `untilAsserted` | Explicit success condition. |
| Delete rows by test ID | Cleanup helper | Maintain test resources. |
| Simulate `503` response from HTTP stub | Arrange/stub config | Build failure scenario input. |
| System must retry at most three times | Scenario assertions/HTTP probe | Verify outcomes and interactions per policy. |

A simple review heuristic: **if changing a helper turns a test from pass to fail solely because a business expectation changed, an assertion is likely hidden in the wrong place**. If a helper changes protocol details and all scenarios preserve their Then conditions, responsibilities are well separated.

## 13. Practice: Refactoring an Unreadable Integration Test

Given this code:

```java
@Test
void createOrderTest() {
    testSupport.prepareEverything();
    testSupport.sendSuccessfulOrder();
    testSupport.waitForEverything();
    testSupport.checkAndCleanup();
}
```

The test looks brief, yet fails to show:

- Which fixtures were created, and whether they collide?
- Did it invoke the service directly, `MockMvc`, or a real HTTP socket?
- Did the repository connect to real PostgreSQL or a mock?
- Does “Successful” mean HTTP `201`, DB commit, or consumer projection update?
- What is the polling timeout, and what data gets deleted?
- Where did the test fail, and which expectation broke?

### Tasks

1. Split helpers into `CustomerFixture`, `OrdersHttpClient`, `OrderDbProbe`, `ProjectionDbProbe`, and `Cleanup`.
2. Structure the test as Given–When–Then; place assertions directly in the test: HTTP `201`, one row in `orders`, matching `requestId` and `quantity`.
3. Add Awaitility if a Kafka consumer runs asynchronously and needs to await final state.
4. State real vs. substituted dependencies explicitly: PostgreSQL Testcontainers, Kafka Testcontainers, HTTP stubs if any; never claim a real provider was tested when using only WireMock/Mockito.
5. Run the case with a different input, then verify results do not depend on prior case data.
6. Describe cleanup when assertions fail, especially rows committed by an HTTP server and async consumer records.

### Solution Skeleton

```java
@Test
void createOrder_persistsAndUpdatesProjection() {
    // GIVEN
    String requestId = "it-" + UUID.randomUUID();
    fixture.insertActiveCustomer(customerCode);
    var request = new CreateOrderRequest(
        requestId, customerCode, "SKU-42", 2
    );

    // WHEN
    ResponseEntity<OrderResponse> response = ordersApi.create(request);

    // THEN: synchronous result
    assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);
    List<OrderRow> orders = orderDb.byRequestId(requestId);
    assertThat(orders).hasSize(1);
    assertThat(orders.get(0).quantity()).isEqualTo(2);

    // THEN: asynchronous result
    await().atMost(Duration.ofSeconds(20)).untilAsserted(() -> {
        List<ProjectionRow> results =
            projectionDb.byRequestId(requestId);
        assertThat(results).singleElement()
            .satisfies(r ->
                assertThat(r.status()).isEqualTo("CREATED")
            );
    });
}
```

This is an illustrative skeleton: `fixture`, `customerCode`, probes/DTOs, and cleanup must be implemented in the test suite; it is not standalone runnable code without the SUT. Its main advantage is that *every success condition is visible in Then*, while request sending and DB reading are reused through helpers.

### Practice Evaluation Criteria

- Someone who has not opened the helpers can still understand which contract the test protects.
- Error tests (`400` or `409`) can reuse `OrdersHttpClient` without disabling hidden assertions.
- Probes return sufficient data to catch missing rows, duplicate rows, and wrong fields.
- No expected value is obtained by comparing actual output against itself.
- Fixtures and cleanup do not leave behind data that can make another test pass falsely.
- When a test fails, infrastructure setup failures, HTTP failures, DB failures, and consumer failures are clearly distinguishable.

## 14. Review Checklist and Self-Check Questions

Before approving an integration test, check:

- [ ] Test names and assertions express the behavior to protect.
- [ ] Fixtures create preconditions only; data IDs are isolated per test.
- [ ] Drivers return observed responses instead of asserting every call must succeed.
- [ ] DB/broker probes return enough data to detect missing, duplicate, or incorrect records.
- [ ] Assertions on HTTP, DB, and messaging appear directly in Then or an explicitly called assertion DSL.
- [ ] Mock interactions (if any) are distinguished from evidence across real dependencies.
- [ ] Expectations are derived independently from requirements, never from observed outputs.
- [ ] Async waits have deadlines and concrete assertions, without hiding bugs behind fixed `sleep` or infinite retries.
- [ ] Tests do not rely on JUnit rollbacks to clear transactions committed by HTTP servers/consumers.
- [ ] Cleanup runs on failure and does not swallow exceptions.
- [ ] Testcontainers/context lifecycles and CI/parallel data isolation are controlled.
- [ ] Limitations of passing test evidence are documented clearly.

**1. Why should `orderDb.findByRequestId()` return data instead of asserting the row exists?** Because different scenarios may need to assert zero rows, one row, or detect duplicate rows. Probes read; tests decide the pass condition.

**2. Is `verify(mockGateway).reserve()` an assertion?** Yes, it is an assertion about a Java interaction with a mock, not proof that an external service or real HTTP request occurred.

**3. Should all assertion helpers be banned?** No. A descriptively named assertion helper explicitly invoked in Then with independent expected arguments is fine when the same contract repeats. The problem is hiding assertions inside operational helpers.

**4. Why doesn't `@Transactional` on an HTTP test guarantee DB cleanup?** Because the HTTP server's transaction typically runs on a separate thread, independent of the transaction Spring TestContext opens on the JUnit thread.

**5. Why is Awaitility with `untilAsserted` better than a helper like `waitUntilReady()`?** Because expected conditions are stated directly, final mismatches remain observable, and finite timeouts help CI fail clearly.

**6. If HTTP status is right but the database lacks the row, where should failure be reported?** The DB assertion should fail; DB-reading helpers must never invent rows or mask connection exceptions. Then use logs and correlation IDs to trace the broken transaction, datasource, or persistence path.

**Conclusion:** Good integration test code architecture establishes a clear boundary between **operational support** (fixtures, drivers, probes, waiters, cleanup) and **outcome assertions** (verified business conditions). This separation keeps JUnit/Spring TestContext, Testcontainers, HTTP, database, and messaging tests readable, diagnosable, accurately reusable, and stable in CI.
