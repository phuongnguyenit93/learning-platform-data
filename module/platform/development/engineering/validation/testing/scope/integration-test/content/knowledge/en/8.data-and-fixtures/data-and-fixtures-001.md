# Distinguishing Reference Data, Test Data, and Output Data

## 1. Why Must We Distinguish Three Types of Data?

An integration test typically exercises multiple components at once: the HTTP API receiving a request, the service processing business logic, PostgreSQL persisting data, the transaction committing, Kafka delivering events, and an HTTP client calling an external system. If data in a test is not clearly classified, it is easy to confuse **data that must exist before the test**, **data created by the test to trigger the scenario**, and **data that the system must produce after execution**.

For example, when testing an order creation API, the system needs to look up a fee calculation zone from a stable configuration table, the test needs to create its own customer and product, and the application must generate the order, deduct inventory, and write an outbox event. These three data groups have different lifecycles, ownership, and assertion rules. If a test pre-inserts an `orders` record and then uses its existence to conclude that the order creation API succeeded, the conclusion will be wrong.

This lesson belongs to the **Data and Fixtures** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module. Within the scope of learning integration testing across APIs, services, databases, messaging, and external dependencies, we use JUnit, Spring TestContext, Testcontainers, transactions, and data isolation so that tests run reliably in CI.

After this lesson, learners can:

1. Identify the three data groups by their **role in a scenario**, not merely by table name.
2. Decide which group is loaded once with the environment, which is created separately for each test, and which must appear as an execution result.
3. Write fixtures that do not fake the outcome under verification; organize expected values independently from actual values.
4. Verify output data across responses, databases, Kafka, and HTTP stubs, including forbidden side effects.
5. Design cleanup, transactions, and data lifecycles suitable for Testcontainers, Spring TestContext, and repeated or parallel CI runs.

## 2. Concepts and Classification Criteria

### 2.1. Reference data

**Reference data** is baseline data used by the system to interpret or apply rules, typically with a lifecycle longer than a single test: configured status catalogs, currency codes, product categories, rule tables, or standard configuration values. It is usually managed by migrations, versioned seeds, or configuration mechanisms.

For example, the `tax_profiles` table contains a **hypothetical** fee calculation profile `ZONE-A` with a rate of `0.10`, loaded when the test environment is created. This is purely synthetic data for learning purposes and does not represent real tax rates in any country.

In a total-amount calculation test, the `ZONE-A` profile is a **readable baseline condition**, not a row that the test itself is responsible for creating or deleting.

### 2.2. Test data (test data / fixture)

**Test data** is input purposefully created to bring the system into the state to be verified: synthetic customers, dedicated products, purchase quantities, initial inventory, request JSON, idempotency headers, input Kafka events, or programmed HTTP stub responses.

A fixture must be **declared and controlled** by the test or test harness; it can be created via SQL, builders, factories, `@Sql`, or API setup. A fixture does not have to live only in a database: an HTTP stub returning `503` or an input Kafka record is also part of the test setup.

### 2.3. Output data (actual output / observed state)

**Output data** is information or side effects created, modified, emitted, or returned by the **system under test (SUT)** after the action being tested: `orderId` in the HTTP response, a new `orders` row, decreased `products.stock`, a new `outbox_events` row, a Kafka `OrderCreated` record, or an HTTP request sent to the Email API.

The test must **observe** output data to compare against **expected results (expected result / test oracle)**. Expectations are determined by the test author from business requirements and the fixture; they are **not** the actual output data.

| Criterion | Reference data | Test data | Output data |
| --- | --- | --- | --- |
| Role | Context/rules looked up by the system | Establishes conditions and triggers the scenario | Proves how the application behaves |
| Who creates it? | Migrations, versioned seeds, test environment setup | Test method, fixture builder, test harness | SUT after the API/service/consumer runs |
| When does it exist? | Usually before the entire test suite | Before `Act` of each scenario | After `Act`, either synchronously or asynchronously |
| Lifecycle | Per schema, profile, suite, or environment | Per test/case/namespace | Per transaction, event, or target system |
| Modified in test? | Usually read-only; if modification is needed, it must be isolated | Yes, according to fixture ownership | **Never pre-built as a substitute for the behavior being tested** |
| Examples | `tax_profiles['ZONE-A']` | `customerId`, `sku`, initial stock, request | `orderId`, order row, post-order stock, outbox |
| Assertion | Has the right version and values for the test to run | Prepared with valid preconditions | Matches business invariants with no extra changes |
| Cleanup | Not deleted in individual tests unless owned by the test | Cleaned up by ID or by discarding the environment | Cleaned up **after** observation and completion of background tasks |

**Classify by role, not by table name.** A product may be reference data in a read-only catalog lookup system, yet serve as a fixture when a test actively inserts a SKU and stock. On that very same product row, the **stock value after placing an order** is part of the output data to verify. If a test specifically tests a configuration update API, the modified configuration record becomes an output of that scenario.

## 3. Lifecycle and Data Flow Diagram

~~~mermaid
flowchart LR
    R["Reference data: tax_profiles / catalogs"] --> S["OrderService"]
    F["Fixture: customers / products / initial stock"] --> S
    I["Input: POST /orders + Idempotency-Key"] --> S
    S --> C{"Transaction"}
    C -->|"Commit"| O[("Output: orders + new stock + outbox")]
    C -->|"Rollback"| N["No new business output"]
    O --> P["OutboxPublisher"]
    P --> K[("Kafka: OrderCreated")]
    K --> E["Consumer → Email API stub"]
    O --> A["Assertions"]
    K --> A
    E --> A
    X["Expected values: computed from fixture + contract"] --> A
~~~

The diagram shows:

- **Reference data** and **fixtures** are *input conditions* for the behavior.
- **Action (Act)** is a request or event entering the system.
- **Actual output** is produced in the transaction, message broker, or outbound HTTP call.
- **Expected values** are independent assertions that the test uses to compare against actual output.

Do not read the actual total from the `orders` table and immediately assign it as the expected total in the assertion. Compute the expected value from the prepared price, quantity, and known rules. If you use the SUT's own buggy calculation to build the expected value, the test can pass even when the business logic is wrong.

## 4. End-to-End Example: Order Creation API

Suppose the system has:

- `tax_profiles(zone, rate)`: fee calculation profile loaded with the test environment. `ZONE-A` has `rate=0.10`.
- `customers(id, tax_zone)`: synthetic customer created by each test.
- `products(sku, unit_price, stock)`: dedicated product and initial stock created by the test.
- `orders(id, request_key, customer_id, total_amount, ...)`, `order_items(...)`, and `outbox_events(...)`: data generated by the system when the API succeeds.
- `POST /orders`: accepts `customerId`, `items=[{sku,quantity}]`, and `Idempotency-Key`.
- An outbox publisher reads committed events and then publishes `OrderCreated` to Kafka; a consumer may call the Email API over HTTP.

Hypothetical rule: product price is `100.00` test currency units, quantity is `2`, fee profile is `0.10`; total amount is calculated as `subtotal * (1 + rate)`, so the expected amount is `220.00`. This calculation is solely for the example and does not prescribe real rounding, fee, or tax rules.

| Timing | Group | Record/Value | Owner |
| --- | --- | --- | --- |
| Before suite | Reference | `tax_profiles('ZONE-A', 0.10)` | Migration/test environment |
| Arrange | Fixture | `customers('C-<unique>', 'ZONE-A')` | Current test |
| Arrange | Fixture | `products('SKU-<unique>', 100.00, stock=7)` | Current test |
| Act | Input fixture | Purchase request for dedicated SKU, quantity 2, key `K` | Current test |
| After HTTP commit | Output | One order with total `220.00`, order item, and outbox with the same `orderId` | SUT |
| After HTTP commit | Output on fixture row | Stock reduced from `7` to `5` | SUT |
| After publisher | Asynchronous output | Kafka record `OrderCreated` with matching `eventId` and `orderId` | SUT |
| After consumer | External output | HTTP request to Email API stub | SUT |

Two important notes:

1. When a test is verifying the order creation API, **do not manually insert `orders` or `outbox_events` rows** in Arrange; that is the very behavior the SUT must perform.
2. In a separate test verifying only the publisher, you may **create a committed outbox row yourself as a fixture** because what is being verified then is the *publish* behavior, not the *outbox write* behavior. Data roles change with the test boundary.

## 5. Managing Reference Data

### 5.1. Use a versioned source and a clear loading time

Reference data should be tied to schema/migrations or a versioned test seed. With Spring Boot and PostgreSQL Testcontainers, a fresh environment can run migrations using Flyway or Liquibase to create the required tables and data. The SQL example below is solely for a learning environment where the `tax_profiles` table already exists:

~~~sql
-- Example synthetic reference data seed, executed once when
-- setting up the test database/schema, not inside every @BeforeEach.
INSERT INTO tax_profiles (zone, rate)
VALUES ('ZONE-A', 0.10);
~~~

If multiple tests or initializations may encounter the same row, choose an idempotent or versioned seed strategy appropriate to the system (for example, versioned migrations that run once on a fresh database). Do not use `INSERT ... ON CONFLICT DO NOTHING` to mask an outdated reference value: a seed keeping `ZONE-A` with `rate=0.08` makes the environment appear ready while calculations are no longer accurate.

**Reference seeds also need precondition checks.** Before running business behavior, assert that `ZONE-A` exists and its rate matches the test dataset. If reference data is wrong, the test should fail clearly as an environment issue rather than mysteriously failing due to a mismatched response total.

### 5.2. Do not modify reference data in a shared @BeforeEach

A test that changes the rate of `ZONE-A` without reverting it will cause subsequent tests to fail their expectations. When you need to test reference data modification mechanics, choose one of the following approaches:

- Use a test-specific reference record if the application allows creating one.
- Use a separate schema/database and actively revert it, ensuring no parallel consumer or test uses it.
- Isolate the test in a context and database/container with its own lifecycle.

Do not wipe the entire catalog table in `@AfterEach` of a test that only creates orders. A test's cleanup must stop at the data it **owns**.

### 5.3. Avoid copying production data into CI

It is unnecessary and generally inadvisable to copy real customer data, addresses, tokens, emails, or payment records from production just to make tests "realistic." Create small, synthetic reference data sufficient for the rule under verification to avoid exposing sensitive information. If you must evaluate compatibility with real-world data, prepare a de-identified dataset with clear provenance and usage scope.

## 6. Designing Fixtures for Each Scenario

### 6.1. A good fixture contains minimal and purposeful data

A fixture should express a **business precondition** without mixing in output:

~~~text
Given:
  tax_profile ZONE-A already loaded by migration: rate = 0.10
  customer C-test-... belongs to ZONE-A
  product SKU-test-... price 100.00, stock = 7
  Idempotency-Key = order-test-...

When:
  POST /orders, quantity = 2

Then:
  HTTP 201
  order total = 220.00
  remaining stock = 5
  one OrderCreated outbox linked to the exact order
~~~

"Realistic" data does not require millions of rows. A small dataset highlights cause-and-effect clearly, and separate cases can be added for boundary conditions such as insufficient stock, quantity equal to 0, zero price if permitted by the contract, Unicode characters, or duplicate requests.

### 6.2. Fixture factory or @Sql?

| Creation method | Use when | Limitations to control |
| --- | --- | --- |
| `@Sql` with a stable script | Loading a fixed-structure dataset for a test class or method | Must manage keys, transactions, execution timing, and collisions between tests |
| `@BeforeEach` + `JdbcTemplate` | Each method needs its own SKU/ID and fixtures vary per case | Easy to duplicate SQL; extract small helpers |
| Fixture builder/factory | Many cases vary price, stock, or state | Do not hide side effects or store static state |
| API setup | Need to test an integration flow similar to real users | Time-consuming; must distinguish setup output from the main action's output |
| Standardized snapshot/database image | Large, rarely changing reference data | Version clearly; avoid hidden fixtures or uncontrolled data |

If using `@Sql` with Spring TestContext, understand that the script may run inside a Spring-managed test transaction depending on configuration; an HTTP request on `RANDOM_PORT` running in another thread/transaction may **not see** uncommitted fixture data. To test real HTTP calls, create committed fixtures or use an environment/test harness that guarantees data visibility at the right time.

### 6.3. Unique identifiers enable parallel execution

Generate unique `requestKey` and SKU values:

~~~java
String requestKey = "it-order-" + UUID.randomUUID();
String sku = "SKU-" + UUID.randomUUID();
String customerId = "C-" + UUID.randomUUID();
~~~

Do not assert that an auto-increment ID equals `1` or query `SELECT COUNT(*) FROM orders` across the entire table if the suite may contain rows from other tests. Use `WHERE request_key = ?`, `WHERE sku = ?`, or an appropriate correlation ID. Generating unique IDs does not automatically clean up resources; ownership-based cleanup or an ephemeral environment is still required.

## 7. Output Data, Expected Results, and Avoiding Circular Assertions

### 7.1. Distinguish actual and expected

**Actual** is the value read from the HTTP response, database, Kafka, or HTTP stub after the system has processed the action. **Expected** must be derived from the contract and known fixture, not from the actual value under verification.

For example:

~~~java
BigDecimal expectedTotal =
    new BigDecimal("100.00")
        .multiply(new BigDecimal("2"))
        .multiply(new BigDecimal("1.10"));

assertThat(actualTotal).isEqualByComparingTo(expectedTotal);
~~~

This is a simple independent calculation from seeded data; if rounding rules are complex, expected results should be determined using approved business examples rather than copying the SUT's algorithm into an "expected calculator" that easily repeats bugs.

**Wrong:** `assertThat(totalFromResponse).isEqualTo(totalFromDatabase)` and concluding that billing is correct. That only checks consistency between two surfaces of the same result; both can still be equally wrong. Add an assertion for the expected total `220.00`.

### 7.2. Output can be a modification to a row that started as a fixture

For a product with initial stock 7, after `POST /orders` we expect stock to equal 5. Do not create a separate "expected product" row in the database for comparison; use the known baseline value:

~~~text
stock_before = 7        (fixture)
quantity    = 2        (input)
stock_after  = 5        (actual output)
expected_delta = -2     (oracle from contract)

assert stock_after == stock_before - quantity
~~~

If the transaction rolls back, `stock_after` must equal `stock_before`, and there must be no new order or outbox row. This is how the same fixture structure verifies both success and failure paths.

### 7.3. Asynchronous output does not necessarily appear immediately

After HTTP 201, the outbox row may already be committed while the Kafka record and HTTP email request have not appeared yet. Separate assertions:

- **Synchronous:** response, order, order items, stock, and outbox after commit.
- **Asynchronous:** publish/consume, Kafka record, processing status, and external HTTP request after waiting for a completion condition with a timeout.
- **Negative:** if a request fails, verify no forbidden output exists after confirming the processing branch has finished; do not merely observe "no event seen in 100 ms."

Use Testcontainers Kafka when you want to verify real serialization/deserialization, topics, keys, and consumer groups. Use WireMock or an HTTP stub to observe outbound calls instead of sending real emails.

## 8. Integration Test Example Using PostgreSQL Testcontainers

The example below illustrates using all three data groups in a JUnit class. This is **sample code to adapt to your application**: it assumes a Spring Boot `POST /orders` API, tables as described in Section 4, and Flyway/Liquibase having created the schema and seeded `tax_profiles('ZONE-A', 0.10)`. In the test environment, the publisher is disabled via a **hypothetical** property `app.outbox.publisher.enabled=false` to observe the outbox after commit without background job interference.

Requires JUnit Jupiter, Spring Boot Test, Spring JDBC, PostgreSQL driver, Testcontainers PostgreSQL, and Testcontainers JUnit Jupiter; Docker/container runtime must be ready.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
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
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "app.outbox.publisher.enabled=false"
)
class OrderDataCategoriesIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired TestRestTemplate http;

    private String customerId;
    private String sku;
    private String requestKey;

    @BeforeEach
    void createInputFixture() {
        // Reference data is already seeded per environment version.
        BigDecimal rate = jdbc.queryForObject(
            "SELECT rate FROM tax_profiles WHERE zone = ?",
            BigDecimal.class, "ZONE-A"
        );
        assertThat(rate).isEqualByComparingTo("0.10");

        customerId = "C-" + UUID.randomUUID();
        sku = "SKU-" + UUID.randomUUID();
        requestKey = "order-" + UUID.randomUUID();

        // Fixture exists only for this scenario.
        jdbc.update(
            "INSERT INTO customers (id, tax_zone) VALUES (?, ?)",
            customerId, "ZONE-A"
        );
        jdbc.update(
            "INSERT INTO products (sku, unit_price, stock) VALUES (?, ?, ?)",
            sku, new BigDecimal("100.00"), 7
        );
        // Do not INSERT into orders or outbox_events in Arrange.
    }

    @Test
    void createsExpectedOutputFromReferenceAndFixture() {
        var headers = new HttpHeaders();
        headers.set("Idempotency-Key", requestKey);

        var request = Map.of(
            "customerId", customerId,
            "items", List.of(Map.of("sku", sku, "quantity", 2))
        );

        var response = http.exchange(
            "/orders",
            HttpMethod.POST,
            new HttpEntity<>(request, headers),
            String.class
        );

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.CREATED);

        // Actual output after the HTTP request transaction.
        Long orders = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_key = ?",
            Long.class, requestKey
        );
        BigDecimal total = jdbc.queryForObject(
            "SELECT total_amount FROM orders WHERE request_key = ?",
            BigDecimal.class, requestKey
        );
        Integer stock = jdbc.queryForObject(
            "SELECT stock FROM products WHERE sku = ?",
            Integer.class, sku
        );
        Long outbox = jdbc.queryForObject(
            """
            SELECT COUNT(*)
            FROM outbox_events e
            JOIN orders o ON o.id = e.order_id
            WHERE o.request_key = ?
              AND e.event_type = 'OrderCreated'
            """,
            Long.class, requestKey
        );

        // Expected values from the known fixture + reference contract.
        assertThat(orders).isEqualTo(1L);
        assertThat(total).isEqualByComparingTo("220.00");
        assertThat(stock).isEqualTo(5);
        assertThat(outbox).isEqualTo(1L);
    }

    @Test
    void invalidQuantityDoesNotProduceBusinessOutput() {
        var headers = new HttpHeaders();
        headers.set("Idempotency-Key", requestKey);

        var request = Map.of(
            "customerId", customerId,
            "items", List.of(Map.of("sku", sku, "quantity", 0))
        );

        var response = http.exchange(
            "/orders", HttpMethod.POST,
            new HttpEntity<>(request, headers), String.class
        );

        assertThat(response.getStatusCode()).isEqualTo(HttpStatus.BAD_REQUEST);

        Long orders = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_key = ?",
            Long.class, requestKey
        );
        Long outbox = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events e " +
            "JOIN orders o ON o.id = e.order_id " +
            "WHERE o.request_key = ?",
            Long.class, requestKey
        );
        Integer stock = jdbc.queryForObject(
            "SELECT stock FROM products WHERE sku = ?",
            Integer.class, sku
        );

        assertThat(orders).isZero();
        assertThat(outbox).isZero();
        assertThat(stock).isEqualTo(7);
    }

    @AfterEach
    void removeOnlyThisTestsData() {
        // Cleanup in FK order, touching only the current test's data.
        if (requestKey != null) {
            jdbc.update(
                "DELETE FROM outbox_events WHERE order_id IN " +
                "(SELECT id FROM orders WHERE request_key = ?)",
                requestKey
            );
            jdbc.update(
                "DELETE FROM order_items WHERE order_id IN " +
                "(SELECT id FROM orders WHERE request_key = ?)",
                requestKey
            );
            jdbc.update(
                "DELETE FROM orders WHERE request_key = ?",
                requestKey
            );
        }
        if (sku != null) {
            jdbc.update("DELETE FROM products WHERE sku = ?", sku);
        }
        if (customerId != null) {
            jdbc.update("DELETE FROM customers WHERE id = ?", customerId);
        }
        // Do not clean up tax_profiles: that is reference data owned by migrations.
    }
}
~~~

### Reading the example by data group

| Group | Where in the code? | What it proves |
| --- | --- | --- |
| Reference | `SELECT rate FROM tax_profiles` in `@BeforeEach` | The test environment has the right reference value and was not modified by another test |
| Fixture | `INSERT customers`, `INSERT products`, and HTTP request | Each test prepares its own deterministic, reproducible input |
| Output | `SELECT orders`, `products.stock`, and `outbox_events` after HTTP | The application produces the right output and side effects after transaction commit |
| Expected oracle | `220.00`, stock `5`, count `1` | Compares against values derived from rules and inputs, without copying actuals |
| Cleanup | `@AfterEach` deletes by dedicated identifiers | Leaves reference data untouched and does not delete rows of other tests |

Several points must be adapted when bringing this code into a real project:

1. `ZONE-A` and rate `0.10` are hypothetical data, valid only if the test migration created them accordingly. If table names, foreign keys, fee formulas, or rounding differ, update the fixture/expected values to match the application contract.
2. `@DirtiesContext(AFTER_CLASS)` prevents reusing a cached context bound to a stopped class-scoped container; if the suite uses a JVM-scoped container or separate contexts, choose a consistent lifecycle strategy instead.
3. With `RANDOM_PORT`, HTTP requests run in a separate server thread/transaction. `@Transactional` on the test method **does not roll back** transactions committed by the HTTP request. Therefore, cleanup by ID or a dedicated database is necessary.
4. `app.outbox.publisher.enabled=false` is purely an illustrative property if the application supports it. The test verifies the order creation transaction, not Kafka/email delivery yet.
5. The example does not yet verify the exact outbox payload, order items, and IDs in the response; production tests should add data-linkage assertions at the boundaries in scope.
6. If `@BeforeEach` fails midway, `@AfterEach` can still clean up already created rows while JUnit retains lifecycle control; cleanup does not replace reclamation mechanisms if the JVM or CI job is killed.
7. In the invalid input test, querying outbox via a join on `orders` only proves there is no outbox **linked to an existing order**. If the schema has `request_key` on the outbox table, query directly by key to rule out orphaned events; otherwise, add a correlation ID checked at the broker/outbox per the contract.

## 9. Data in Transactions: Baseline, Commit, and Rollback

### 9.1. Observe after commit

A successful `repository.save()` does not guarantee that the transaction has committed. For integration tests verifying persistence and outbox behavior, do not merely assert that a save method was called: read the data after the request completes and the transaction commits.

| Stage | Reference | Fixture | Output |
| --- | --- | --- | --- |
| Before request | `tax_profiles` exists | Customer + product, stock 7 | No order/outbox for the request key yet |
| Service processing | Read for fee calculation | Product queried/updated inside transaction | Temporary order/outbox may be uncommitted |
| Successful commit | Unchanged | Customer/product retain original IDs, stock updated | Order, items, outbox persisted durably |
| Rollback | Unchanged | Stock returns to 7 | No new order/outbox |

To test atomicity, inject a failure at a write step **after** the order and stock have already been modified in the transaction, then verify from a separate connection that all changes rolled back. Invalid input rejected at the controller cannot by itself prove rollback of an outbox-writing transaction.

### 9.2. Avoid cleanup "destroying the evidence"

Sometimes a test uses `@Sql(..., executionPhase = AFTER_TEST_METHOD)` or `@AfterEach` to delete an order before an asynchronous consumer finishes. Then the test can fail intermittently, or no data remains to explain a failure. Establish a clear completion boundary:

1. Execute `Act`.
2. Read the response, post-commit DB state, and outputs to verify.
3. If Kafka/consumers are involved, wait for the event or processing state using a condition with a timeout.
4. Stop/close test-owned workers if needed.
5. Clean up outputs and fixtures in dependency order.
6. Stop containers according to test scope, or let the Testcontainers harness manage them.

If background tasks cannot be safely controlled on a shared DB, isolate the entire test in a dedicated container/schema and discard that environment after the application stops.

## 10. When Fixtures Live in Kafka or an HTTP Stub

The three data groups do not exist only in PostgreSQL:

| Boundary | Reference/context | Input fixture | Actual output |
| --- | --- | --- | --- |
| Kafka producer test | Topic/schema configured in the environment | A committed `PENDING` outbox row seeded by the test | Kafka record with the right topic, key, and payload |
| Kafka consumer test | Topic, consumer configuration | Kafka `OrderCreated` with a dedicated `eventId` | Processed status, DLQ, or HTTP email request |
| HTTP client test | Endpoint/path and Email API contract | WireMock stub returning `202`, `429`, or `503` | Real HTTP request sent by the SUT to the stub |
| Database repository test | Migration/schema + catalog codes | Input entity created by a factory | Persisted row / constraint / transaction behavior |
| Event replay test | Idempotency contract and serializer | Two records with the same `eventId` | No duplicate side effects violating the contract |

**Role-switching example:** in a controller test, the outbox row is **output**; in an outbox publisher test, a committed outbox row is the **fixture**. In a consumer test, a Kafka record pre-published by a test producer is the **fixture**, while the HTTP request to the Email stub is the **output**.

When using real Kafka via Testcontainers, identify messages by `eventId`/`correlationId`, control topics/groups/offsets, and use polling with a finite deadline. Do not read the first record and assume it is the current test's output if the topic is shared. When using an HTTP stub, asserted request counts must filter by the test's correlation identifier or safely reset the journal when the stub is not shared concurrently.

## 11. Choosing Meaningful Data for Boundary and Error Tests

A fixture containing only the "happy path" is insufficient. Design data around the rules to be proven:

| Scenario | Reference | Distinct fixture | Expected output |
| --- | --- | --- | --- |
| Valid order creation | `ZONE-A rate=0.10` | Product 100.00, stock 7, qty 2 | Total 220.00, stock 5, order/outbox 1 |
| Quantity equals 0 | Unchanged | Valid product, qty 0 | HTTP 400; no order/outbox; stock 7 |
| Non-existent SKU | Unchanged | Request with unseeded SKU | Business error; no order/outbox created |
| Insufficient stock | Unchanged | Stock 1, qty 2 | No oversell; no forbidden side effects |
| Outbox write failure | Unchanged | Fixture allows order save, but DB induces controlled outbox failure | Entire transaction rolls back |
| Resent request key | Unchanged | Same key/payload per contract | No extra order created, stock not deducted twice |
| Two concurrent requests | Unchanged | Low stock, distinct request keys | No oversell; valid order count matches stock |
| Duplicate event received | Fixed Kafka/consumer contract | Two messages with the same eventId | No unwanted duplicate output |

This table clearly separates **changing only the fixture in Arrange** from **changing expected outputs in Assert**. When a test fails, you can inspect the input and determine the business cause rather than guessing what leftover data remained from other tests.

## 12. Common Data Classification Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Pre-seeding output (`orders`) in an order-creation test | Test can pass even if the API writes nothing | Seed only customer/product; output must be created by the SUT |
| Deleting reference data in `@AfterEach` | Other tests lose required configuration | Define ownership and cleanup scope |
| Mutating shared reference data in one test | Other tests become order-dependent and racy | Use dedicated reference data/schema for special cases |
| Using production data as fixtures | Privacy risk, hard to reproduce | Synthetic/appropriately governed data |
| Taking expected values from actuals | Circular assertion, misses calculation bugs | Compute expected from the contract and known inputs |
| Assuming orderId is always 1 | Sequences vary by environment and other tests' writes | Obtain ID from response/DB by request key |
| Asserting table-wide `COUNT(*)` | Flaky when the suite contains other tests | Filter by dedicated correlation ID |
| Using `@Transactional` on HTTP tests and expecting auto-rollback | Server requests run in independent transactions | Explicit cleanup or dedicated environment |
| Reading Kafka/outputs immediately after HTTP 201 | Async work has not finished yet | Wait for business conditions with a timeout |
| Treating every record in the same table as one group | Confuses baseline with updated output | Classify by role at test execution time |
| Using a fixed sleep to assert "no output" | Can conclude too early | Wait for processing branch completion, check both source and destination |
| Not cleaning up fixtures with unique IDs | Suite accumulates rows, data, and cost | Clean up by ID or tear down ephemeral environments |

## 13. Practical Exercise: Classifying Data in Payments

An application handles `POST /payments`. It uses `payment_methods` and `currencies` to validate requests; a customer has an unpaid invoice; upon success, the service writes `payments`, updates `invoices.status=PAID`, writes `PaymentCaptured` to the outbox, and publishes a Kafka event. A consumer calls the Ledger API over HTTP.

Requirements:

1. Build a table listing at least **two reference data items**, **three fixture items**, and **three output items**.
2. Define fixtures for two cases: successful payment and already-paid invoice.
3. Specify at least three database output assertions and one Kafka/HTTP stub assertion.
4. Describe cleanup without deleting the shared currency or payment method catalogs.
5. Explain why the same `PaymentCaptured` record is output in a payment API test but can be a fixture in a publisher test.

### Suggested solution

| Type | Data | Why? |
| --- | --- | --- |
| Reference | `currencies`, `payment_methods` | Baseline rules/catalogs seeded by the environment |
| Fixture | Synthetic customer, `OPEN` invoice, payment request with idempotency key | Establishes conditions and the test trigger |
| Output | New `payments` row, invoice changed to `PAID`, `PaymentCaptured` outbox | Behavior that must occur when payment succeeds |
| Asynchronous output | Kafka record, HTTP Ledger request | Publisher and consumer behavior after commit |
| Forbidden output | Second payment or duplicate Ledger call violating the contract | Verifies idempotency and absence of extra side effects |

In the already-`PAID` invoice case, the initial `PAID` status is the **fixture of an error scenario**; expected output is no new payment or outbox row. This further proves that data is classified by its **role in a specific scenario**, not by table.

## 14. Checklist When Designing Integration Test Data

- [ ] Reference data, input fixtures, and actual outputs are clearly identified for each case.
- [ ] Reference data has a clear versioned/seed source, is verified as a precondition, and is not accidentally cleaned up.
- [ ] Fixtures are minimal, understandable, and independently reproducible from the test.
- [ ] Each case uses its own request key/SKU/eventId or an equivalent isolated environment.
- [ ] No row that the test must prove the SUT generated is pre-inserted.
- [ ] Expected values are derived from the contract and fixture, not copied from actual output.
- [ ] Output assertions verify counts, values, foreign/linking keys, and post-commit state.
- [ ] For rollback/error cases, assert absence of forbidden outputs and verify baseline fixtures retain proper state.
- [ ] Kafka/HTTP stubs are classified by their role within **that specific test**.
- [ ] Cleanup follows ownership and is safe for repeated and parallel CI execution.
- [ ] Real HTTP tests do not rely on test transaction rollback assumptions in another thread.
- [ ] Asynchronous tests have correlation IDs and clear completion/timeout boundaries.

**Core principle:** **reference data** defines the foundation and rules, **fixtures** establish the required conditions for the scenario, and **output data** is the actual outcome to be proven after the system runs. Properly separating these three groups prevents self-proving assertions, keeps cleanup from breaking shared data, and keeps integration tests reliable both individually and across the full CI suite.
