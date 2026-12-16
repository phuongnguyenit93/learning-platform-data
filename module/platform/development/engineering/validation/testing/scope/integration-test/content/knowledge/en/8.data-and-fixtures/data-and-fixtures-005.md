# Separating Test-Owned Data from Shared Data

## 1. Why Must We Separate Two Types of Data?

In integration testing, data does not reside solely in Java variables. It is written to PostgreSQL, stored in Kafka topics, Redis caches, object storage, or held in an HTTP stub's memory. A test may finish while the data it created remains in a running dependency.

Suppose two integration test cases share PostgreSQL in Testcontainers:

- **Test A** sends an order creation request, expecting exactly one `CREATED` order.
- **Test B** sends a similar request, also expecting exactly one `CREATED` order.
- Both share `clientOrderId = "ORDER-001"` and both query `SELECT COUNT(*) FROM orders WHERE status = 'CREATED'`.

If A runs first, B may hit a unique constraint violation. If B queries before creating its order, it may still observe A's record and *pass falsely*. If A wipes the entire table during cleanup while B is running, B may *fail intermittently*. These failures stem from **test data ownership and lifecycle**, not necessarily from the product.

This lesson belongs to the **Data and Fixtures** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The module aims to design integration tests verifying real interactions across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation mechanisms for reliable CI execution.

This lesson focuses on the question:

> Which data can be shared across multiple tests, which data must belong exclusively to each test, and how do we prevent one test from accidentally affecting another test's outcome?

### Learning objectives

After this lesson, you will be able to:

1. Classify **shared reference data**, **test-owned fixtures**, and **transient environment state**.
2. Design tests independent of execution order, leftover data, and CI worker count.
3. Use IDs, correlation keys, namespaces, schemas, and cleanup to isolate state.
4. Distinguish **sharing containers/processes** from **sharing mutable business data**.
5. Write Spring Boot + PostgreSQL Testcontainers integration tests using dedicated fixtures and identifier-scoped assertions.
6. Handle non-database state such as Kafka topics/offsets, Redis keys, and HTTP stub mappings.
7. Choose between transaction rollback, ID-based cleanup, or dedicated environments depending on test boundaries and behavior.

## 2. Three Data Groups to Identify

### 2.1. Shared reference data

This is data multiple tests can **read with the exact same meaning** without modifying it. Examples:

- ISO country code catalogs versioned in the schema.
- Lists of business statuses treated as immutable.
- Tax-type tables or fixed classification codes used for lookups, provided the contract truly disallows test modifications.
- Sample products read solely for SKU → name/category mapping, provided the tested behavior **never deducts stock or alters that record**.
- Versioned JSON schemas or reference payloads placed in `src/test/resources`.

Good shared data must have a **clear owner and initialization path**, typically created via migrations, versioned seed scripts, or shared test configuration. If a test can mutate it, it is no longer safe to treat as immutable reference data.

### 2.2. Test-owned data

This is data produced within one scenario, where only that scenario has the right to create, modify, observe, or clean it up:

- `clientOrderId` and `orders` records of an order-creation test.
- `paymentId` and `eventId` when testing payment processing.
- Scenario-specific tenant/user/account records.
- Redis keys for a cache invalidation test.
- Message keys, consumer groups, or topic namespaces dedicated to a messaging test.
- Files/objects uploaded during a specific test.
- WireMock mappings and request journals if the stub server is shared.

A helpful rule is **"the test that creates the data is responsible for proving and cleaning up that data"**; never delete data that another test is still using.

### 2.3. Shared infrastructure state

PostgreSQL/Kafka containers, migrated schemas, application contexts, or connection pools can outlive individual tests. These are **shared resources**, which does not mean every row, offset, or session inside them may be shared.

For example, 20 JUnit classes can share one JVM-scoped PostgreSQL container while each test still has its own `clientOrderId` and always filters queries by that ID.

| Type | Should it be shared? | Required condition | Example |
| --- | --- | --- | --- |
| Versioned schema/migrations | Yes | Tests do not arbitrarily alter shared structure | `orders`, `outbox_events` |
| Immutable constants/JSON contracts | Yes | No global mutable state; data is versioned | JSON schema v1 |
| Lookup reference row | Conditionally | Read-only, untouched by triggers or services | `country_code = "VN"` |
| Order/payment created per scenario | No | Separate ID, setup, and cleanup | `client_order_id = UUID` |
| Test-specific authentication principal | Usually no | Do not share mutable sessions/tokens | Per-test account/tenant |
| PostgreSQL/Kafka container | Possible | Lifecycle and isolation match Spring/CI | JVM-scoped singleton container |
| Kafka consumer offset | No by default | Group/topic/offset managed per test goal | Dedicated consumer group |
| Redis cache key | No by default | Dedicated prefix or key tied to unique ID | `it:order:<id>` |
| WireMock request history | No by default | Isolated server/mapping/journal | Request matching via correlation ID |

**Principle:** share what is *stable and read-only*; isolate what is *mutable and determines assertions*.

## 3. Failures Caused by Improper Data Sharing

### 3.1. False passes from another test's data

Wrong:

~~~java
Integer count = jdbc.queryForObject(
        "SELECT COUNT(*) FROM orders WHERE status = 'CREATED'",
        Integer.class);
assertThat(count).isGreaterThan(0);
~~~

If the table already contains an order from a previous run, the test can pass even if the API call saved nothing.

Better:

~~~java
String clientOrderId = UUID.randomUUID().toString();

// Send the order creation request with this clientOrderId.

Integer count = jdbc.queryForObject(
        """
        SELECT COUNT(*) FROM orders
        WHERE client_order_id = ? AND status = ?
        """,
        Integer.class, clientOrderId, "CREATED");
assertThat(count).isEqualTo(1);
~~~

Now observation is directly tied to the input of **the running scenario itself**.

### 3.2. Unique constraint collisions from hardcoded IDs

Wrong:

~~~java
String clientOrderId = "it-order-001";
~~~

If every test uses this ID, collision risk rises during parallel execution or when containers persist across classes.

Better:

~~~java
String clientOrderId = "it-order-" + UUID.randomUUID();
~~~

Specifically for an **idempotency test**, one test may intentionally send two requests with the same `clientOrderId` to verify deduplication behavior. The rule then is **different across two tests**, yet **deliberately identical across two triggers within one test**.

### 3.3. Wiping another test's data

Wrong when multiple tests share a schema:

~~~sql
TRUNCATE TABLE orders CASCADE;
~~~

This statement can wipe another test's orders or related tables. In a shared database, clean up by test-owned keys in proper foreign-key order, or use a dedicated schema/database when scenarios mutate structure.

### 3.4. Passes alone, fails in the suite

A test may pass in isolation because the database is empty, yet fail in the full suite because:

- Another test altered the state of a shared record.
- A static fixture was mutated inside `@BeforeEach`.
- Another test reset a Kafka topic or Redis cache while this test was processing.
- Test A's cleanup deleted results Test B was awaiting.
- Cached Spring contexts or long-lived containers retained old data across classes.

These are signs to audit **data ownership, lifecycle, and parallelism**, rather than adding `Thread.sleep(...)` or retrying the entire suite.

## 4. Building an Explicit Ownership Model

A test suite should define ownership around three questions:

1. **Who creates the data?** Migrations/reference seeders, per-test fixture builders, class-level setups, or the service under test?
2. **Who may modify the data?** Only the owning test, read-only for all tests, or the application/consumer?
3. **When and who cleans it up?** After each test, after the class, after the suite, or by discarding the container?

~~~mermaid
flowchart TB
    S[Shared infrastructure: PostgreSQL/Kafka/Redis]
    R[Reference data: read-only, versioned] --> S
    T1[Test A] --> F1[Fixture A: orderId A, eventId A]
    T2[Test B] --> F2[Fixture B: orderId B, eventId B]
    F1 --> S
    F2 --> S
    T1 --> O1[Assert + cleanup only A]
    T2 --> O2[Assert + cleanup only B]
    O1 --> S
    O2 --> S
~~~

Structure code and naming so readers can tell what is a *global seed* versus what belongs to one scenario. For instance, `CatalogReferenceSeed` creates read-only catalog data in migrations, while `OrderFixture.newRequest()` builds a request with a fresh ID on each call.

### 4.1. Anything "shared" must be immutable

A `products(sku='BOOK-001')` row might look like shared data. Yet if placing an order deducts `stock_quantity` on that exact row, two concurrent order tests will contend when updating stock. One of two designs fits better:

- Create a **dedicated product per test** and query/update by its dedicated ID.
- Share only the immutable lookup attributes; model inventory in per-test records, warehouses, or tenants.

Examine **actual behavior of the application, triggers, and consumers**—not just table names—to decide whether data is truly immutable.

### 4.2. Reference seeds must be versioned and have a clear source

Reference data can be created by Flyway/Liquibase migrations and read by tests. When schemas evolve, seeds must be updated deliberately. Avoid having multiple test classes each "ensure" a row via `INSERT ... ON CONFLICT DO UPDATE` if they overwrite values relied upon by other tests.

A stable seed detects regressions: if a lookup code changes unexpectedly, tests should fail rather than silently rewriting the seed to mask discrepancies.

## 5. Data Isolation Levels

| Level | Example | Advantage | Cost/limitation |
| --- | --- | --- | --- |
| Per-test key/ID | `clientOrderId=UUID` | Lightweight, easy to adopt | Requires every query/cleanup to use the right key |
| Namespace/prefix | Redis `it:<id>:*`, storage prefix | Fits key-value and object stores | TTL/cleanup and wildcards must be controlled |
| Dedicated tenant or user | UUID-based test tenant | Protects multi-tenant boundaries | More complex fixtures and authorization |
| Dedicated schema | PostgreSQL schema per group/test | Isolates multiple tables | Migrations, `search_path`, and datasource config complexity |
| Dedicated database | Separate DB per class/test on one server | Stronger data isolation | Higher provisioning and connection overhead |
| Dedicated container | Separate Testcontainers per test or class | Isolates process and config too | Consumes CI time and compute resources |
| Dedicated CI environment | Separate job runner/deployment | Isolates namespaces, network, and infra | High cost, suited to broad tests |

Choose the level **sufficient to test the risk and enable stable reruns**. Not every test needs its own container if IDs and cleanup guarantee isolation. Conversely, tests altering schemas, roles, or DB-wide settings may require dedicated containers/schemas rather than just distinct IDs.

## 6. Designing Fixtures Around Test-Owned Data

### 6.1. Fixture factories produce values without hiding side effects

A small fixture builder can produce valid requests:

~~~java
package com.example.shop.testsupport;

import java.util.UUID;

public final class OrderFixture {
    private OrderFixture() {}

    public static NewOrderRequest validOrder() {
        return new NewOrderRequest(
                "it-order-" + UUID.randomUUID(),
                "BOOK-REF-001",
                2);
    }

    public record NewOrderRequest(
            String clientOrderId,
            String sku,
            int quantity) {}
}
~~~

This is a Java record representing a test request; the application's API must have the corresponding contract. `validOrder()` creates a **fresh value** on each call; it neither inserts into the database nor invokes the API.

Advantages:

- No shared mutable objects.
- Fresh per-test IDs isolate data.
- Factory names describe common scenarios.
- Tests can override a critical field directly when testing validation.

Avoid mutable static fixtures:

~~~java
// Unsafe when multiple tests share a mutable object.
static final OrderRequest SHARED_REQUEST = new OrderRequest();
~~~

`final` only keeps the reference constant; **it does not automatically make the object's fields immutable**.

### 6.2. Separate input fixtures from persisted-state fixtures

Two distinct operations:

- **Input fixture**: constructs request/event JSON/DTOs to invoke an entry point.
- **Persisted-state fixture**: inserts a committed `PENDING` order before testing a consumer receiving a payment event.

When testing the **order creation API**, let the API create the order; pre-inserting the order and merely asserting it exists skips the flow under test.

When testing a **Kafka consumer updating an order**, you can use JDBC/repositories to prepare a `PENDING` order without invoking the order creation API again, provided that state is valid and committed before the consumer reads it.

### 6.3. Avoid oversized fixtures

A test verifying duplicate payments does not need 200 products, 50 customers, and 20 warehouses if they are irrelevant. Large fixtures:

- Slow down startup/setup.
- Introduce extra places for unique key collisions.
- Obscure the condition that actually determines behavior.
- Require updating lots of irrelevant data whenever the schema changes.

Create only the **minimal valid data** for the scenario; variant names should convey meaning like `pendingOrder()`, `alreadyCapturedPayment()`, or `duplicateEventId()`.

## 7. Integration-Level End-to-End Example: Order API and PostgreSQL Testcontainers

### 7.1. Hypothetical contract

A Spring Boot application has:

- `POST /api/orders` accepting JSON `clientOrderId`, `sku`, `quantity`.
- A `catalog_products` catalog containing reference SKU `BOOK-REF-001`, seeded by migration and **read-only** in this scenario.
- A service creating exactly one `orders` row with status `CREATED` and one `outbox_events` row of type `OrderCreated` in the same transaction.
- Real PostgreSQL supplied by Testcontainers; migrations create the schema when the Spring context starts.
- Kafka publisher is **not running** in this illustrative test; outbox records are not processed by downstream consumers yet. If real background workers exist, stop or manage them so cleanup does not race with processing.

We want to share the **PostgreSQL container and immutable catalog seed**, while every test creates its **own client order ID**.

~~~mermaid
flowchart LR
    REF[Shared catalog seed: BOOK-REF-001] --> DB[(PostgreSQL)]
    A[Test A: orderId A] --> API[POST /api/orders]
    B[Test B: orderId B] --> API
    API --> DB
    A -. query+cleanup A .-> DB
    B -. query+cleanup B .-> DB
~~~

### 7.2. Illustrative test code

Below is a self-contained test class demonstrating **how to identify and clean up data**; table names, columns, endpoints, and JSON must be adapted to your real project.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;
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
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class CreateOrderDataIsolationIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    private String clientOrderId;

    @BeforeEach
    void allocateTestOwnedId() {
        clientOrderId = "it-order-" + UUID.randomUUID();
    }

    @Test
    void persistsOnlyTheOrderCreatedByThisScenario() throws Exception {
        String json = """
                {
                  "clientOrderId": "%s",
                  "sku": "BOOK-REF-001",
                  "quantity": 2
                }
                """.formatted(clientOrderId);

        mvc.perform(post("/api/orders")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(json))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.clientOrderId")
                        .value(clientOrderId));

        Integer orderCount = jdbc.queryForObject(
                """
                SELECT COUNT(*)
                FROM orders
                WHERE client_order_id = ? AND status = 'CREATED'
                """,
                Integer.class, clientOrderId);

        Integer outboxCount = jdbc.queryForObject(
                """
                SELECT COUNT(*)
                FROM outbox_events
                WHERE aggregate_key = ? AND event_type = 'OrderCreated'
                """,
                Integer.class, clientOrderId);

        assertThat(orderCount).isEqualTo(1);
        assertThat(outboxCount).isEqualTo(1);
    }

    @AfterEach
    void deleteOnlyMyRecords() {
        if (clientOrderId == null) {
            return;
        }

        // Delete dependent records first to satisfy foreign keys.
        jdbc.update(
                "DELETE FROM outbox_events WHERE aggregate_key = ?",
                clientOrderId);

        jdbc.update(
                "DELETE FROM orders WHERE client_order_id = ?",
                clientOrderId);
    }
}
~~~

In this example, JUnit creates a new test instance per test by default, each method gets a fresh `clientOrderId`, and the `static @Container` PostgreSQL container is shared **within the class**. The test is not annotated with `@Transactional`, allowing persistence to be observed after the request completes across a cleaner boundary than a single test transaction wrapping the whole thread.

**Important assumptions:**

- Reference data `BOOK-REF-001` already exists and is not decremented for stock; if stock changes, create a dedicated catalog/product instead.
- A real schema may have additional child tables (`order_items`, `payments`, etc.). Cleanup must delete **all test-owned records** in proper FK order; the two statements above apply only to the minimal illustrative schema.
- With `MockMvc`, HTTP requests typically run synchronously within Spring MVC's test infrastructure; if the controller uses async execution or external workers, await completion before querying/cleaning up.
- Do not let a background publisher concurrently read and modify outbox rows unless the test manages its lifecycle.
- If the Spring context is cached across classes, ensure the container outlives the context; a JUnit `static @Container` stopped after one class can leave subsequent classes reusing stale connections.

### 7.3. Separating shared/reference data and test-owned data in the schema

Data ownership can be summarized in a table:

| Table | Scope | Why |
| --- | --- | --- |
| `catalog_products` | Shared reference, read-only | Needs stable SKUs for lookup |
| `orders` | Per-test | Each test has its own order ID, status, and transaction |
| `outbox_events` | Per-test | Events belong to the test's aggregate |
| `order_items` (if present) | Per-test | Rows are children of the test's order |
| `schema_version`/migration history | Shared infrastructure | Manages database migrations, not owned by scenarios |
| `test_audit` (if present) | By ID/correlation | Retrieve only records matching the scenario |

### 7.4. What if rollback needs verification?

Write a separate test with another `clientOrderId`; trigger a controlled outbox insert failure in PostgreSQL and assert after the transaction finishes that **neither `orders` nor `outbox_events` contains a row for that ID**. Do not rely only on `verify(mockRepository).save(...)`, since that does not prove real database rollback.

## 8. Choosing Cleanup Matching Boundaries and Lifecycles

No single cleanup mechanism fits every integration test.

| Cleanup/isolation method | When appropriate | Limitations/risks |
| --- | --- | --- |
| Spring test `@Transactional` rollback | Repository/service tests in one transaction without proving real commits | Does not roll back HTTP server/Kafka consumer thread transactions; may read uncommitted data |
| `@AfterEach` deletion by test ID | Shared database, records with clear ownership | Must handle FKs, async consumers, and cleanup failures |
| Dedicated schema per test/class | Multi-table tests needing a relatively clean namespace | Overhead from migrations/`search_path`/datasource config |
| Dedicated database on same server | Tests altering schemas/constraints without affecting others | Increased provisioning and connection overhead |
| Dedicated container per test/class | Need isolation of engine state or version | High startup and CPU/RAM cost |
| Ephemeral state + TTL | Redis keys, object storage, or expiring resources | TTL does not replace assertions/cleanup for long-lived resources or reruns |
| Test data reset/snapshot | Non-parallel suites on the same storage | Global resets can wipe fixtures still used by another test |

### 8.1. `@Transactional` and rollback tests

In Spring TestContext, a test annotated with `@Transactional` typically runs inside a test-managed transaction and rolls back at the end, with important caveats:

- Calling services/repositories in the same thread may join the test transaction.
- Calling a real HTTP server, event consumer, or job on another thread leaves that work **outside** the test transaction.
- With certain `MockMvc` setups, assertions inside the same transaction can see **uncommitted** rows, failing to prove durability.
- With nested transactions or `REQUIRES_NEW`, data committed in an inner transaction may not roll back with the test.
- On shared environments, DB rollback never resets Redis, Kafka, or object storage.

Choose rollback only when it aligns with **the question the test asks**. When proving commits, failure-path rollbacks, or async processing, observe post-transaction data and clean up by ownership.

### 8.2. `@AfterEach` can fail midway

If cleanup fails and leaves data behind, a well-designed test should still remain rerunnable:

- Query/assert by dedicated IDs so old records cannot cause false passes.
- Log correlation IDs to identify which scenario left records behind.
- Clean up following FK relationships with a clear strategy when a step fails.
- Never slap a global `TRUNCATE CASCADE` on top of a broken cleanup design.
- Use a dedicated transaction for cleanup when multiple tables should be deleted atomically.
- When jobs/consumers are still running, await final state before deleting so rows are not recreated after cleanup.

### 8.3. Rollback, unique IDs, and fresh containers solve different problems

- **Unique IDs:** prevent collisions and misreads when tests coexist concurrently.
- **Cleanup:** prevents data accumulation and keeps the environment ready for subsequent runs.
- **Rollback:** undoes operations within a framework-managed transaction.
- **Dedicated container/schema:** creates a stronger isolation boundary when tests alter environment state or cleanup is unreliable.

In large suites, these mechanisms usually **complement one another** rather than completely replacing one another.

## 9. Data Fixtures for Kafka and Asynchronous Processing

Databases are not the only place holding test data. With Kafka, the broker retains messages in topics, consumer groups track offsets/assignments, and applications create data after the test emits an event.

Example testing `PaymentCaptured`:

~~~mermaid
sequenceDiagram
    participant A as Test A
    participant B as Test B
    participant K as Kafka shared broker
    participant L as Payment consumer
    participant DB as PostgreSQL shared
    A->>DB: Fixture orderId=A (committed)
    B->>DB: Fixture orderId=B (committed)
    A->>K: PaymentCaptured(eventId=EA, orderId=A)
    B->>K: PaymentCaptured(eventId=EB, orderId=B)
    K->>L: Deliver messages
    L->>DB: Update order A/B by event ID
    A->>DB: Poll status of A only
    B->>DB: Poll status of B only
~~~

### 9.1. What needs to be owned?

- **Order fixture:** the test's `orderId` and payment state.
- **Event:** unique `eventId`/`correlationId`.
- **Broker interaction:** appropriate topic/key, avoiding dependence on message ordering relative to other tests.
- **Consumer group:** if the test spins up its own probe consumer to inspect the broker, use a dedicated group ID for independent reads; never accidentally share a group and offsets with another test's consumer.
- **Output:** query order/payment ledgers by the scenario's `orderId`/`eventId`.

### 9.2. Data must commit before publishing

Wrong timing:

~~~text
Test opens uncommitted transaction → INSERT pending order
Test publishes event → Consumer on another thread receives immediately
Consumer SELECT order → row not visible
Test reports consumer failure
~~~

Better:

~~~text
Create and COMMIT pending order fixture (X)
→ Publish event PaymentCaptured(E, X)
→ Await order X becomes PAID
→ Assert exact payment E, no double effect
→ Cleanup resources owned by X/E
~~~

A Kafka producer ack does not prove the consumer finished processing. Poll on the **business outcome** with a deadline.

~~~java
String eventId = UUID.randomUUID().toString();
String orderId = orderFixture.persistPendingAndCommit();

kafkaTemplate.send(
        "payments.captured",
        orderId,
        new PaymentCaptured(eventId, orderId)
).get(5, TimeUnit.SECONDS);

await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(orderDbProbe.statusOf(orderId)).isEqualTo("PAID"));
~~~

This snippet shows the scenario core, assuming helpers, imports, serializers, and Kafka/PostgreSQL Testcontainers are configured. The same `eventId` can be resent within one test for idempotency checks; **never share an `eventId` across tests**.

### 9.3. Intentional duplicate messages

An idempotency test needs to **resend the same `eventId`**:

~~~java
String eventId = UUID.randomUUID().toString();

publish(new PaymentCaptured(eventId, orderId));
publish(new PaymentCaptured(eventId, orderId));

await().untilAsserted(() ->
        assertThat(paymentLedger.countByEventId(eventId)).isEqualTo(1));
~~~

The test must wait long enough to confirm both messages had a chance to be processed, avoiding passing prematurely after the first message while the consumer writes a duplicate effect later. Add processing/offset signals or a test hook observing completion of both deliveries depending on the application. This is critical when testing **asynchronous idempotency**.

### 9.4. Shared broker vs. shared consumer group

A per-JVM Kafka container can be shared safely if tests follow proper topic/group/key strategies. However, sharing a test consumer group to read records lets one consumer steal messages expected by another test, creating flakiness. Isolate **test probe consumer** groups when observing independently; keep the **application listener's** group aligned with the contract under test rather than changing it arbitrarily and invalidating the test.

## 10. Redis, HTTP Stubs, and Object Storage

### 10.1. Redis: prefixes and key ownership

With a shared Redis instance in tests, give each scenario a prefix:

~~~java
String keyPrefix = "it:" + UUID.randomUUID() + ":";
String cacheKey = keyPrefix + "order:" + orderId;
~~~

Create only needed keys and delete keys under that prefix during cleanup. If testing TTL, use controlled clocks/timeouts matching the observable condition rather than wiping the entire cache. Avoid `FLUSHALL` since it affects other tests.

**Note:** if the application derives cache key names from `orderId`, generate a unique `orderId` rather than adding a prefix only in test code while the application still writes to a shared key.

### 10.2. WireMock: mappings and request journals are also mutable state

One WireMock server can be shared across tests, but:

- Test A's `stubFor(...)` can collide with or take priority over Test B's mappings.
- Test B's `resetAll()` can wipe Test A's mappings and request journal.
- Assertions like "one POST /shipments occurred" can count requests from other tests.

How to reduce risk:

1. Use a per-test or per-class stub server when mappings vary widely.
2. When sharing a server, isolate requests via unique paths, headers, or correlation IDs, ensuring mappings do not overlap.
3. Verify the **exact scenario's request**, such as a per-test `X-Test-Correlation-Id` header if the client propagates it.
4. Reset mappings/journals only when no other test uses the server; if that cannot be guaranteed, use dedicated instances or serialize tests.

### 10.3. Object storage and file system

For S3/MinIO/local file storage:

~~~text
test-runs/<run-id>/orders/<test-id>/receipt.pdf
~~~

- Give each test its own prefix/key.
- When asserting, read the exact key just written by the test.
- Cleanup deletes only the test's prefix.
- If sharing a bucket/root, never wipe the whole bucket/root while other tests run.
- You may add TTL/lifecycle policies to test buckets, while still cleaning up and scoping observations to curb cost growth.

## 11. Separating Infrastructure Configuration from Data Fixtures

A maintainable test layout often looks like:

~~~text
src/test/java/com/example/shop/
├── ordering/
│   ├── CreateOrderIntegrationTest.java
│   └── OrderIdempotencyIntegrationTest.java
├── payment/
│   └── PaymentCapturedConsumerIntegrationTest.java
└── support/
    ├── infrastructure/
    │   ├── PostgreSqlTestConfig.java
    │   └── KafkaTestConfig.java
    ├── fixture/
    │   ├── CatalogReferenceSeed.java
    │   ├── OrderFixture.java
    │   └── PaymentFixture.java
    └── probe/
        ├── OrderDbProbe.java
        └── PaymentLedgerProbe.java
~~~

Separate responsibilities clearly:

| Component | Responsibility | Should not do |
| --- | --- | --- |
| Infrastructure config | Container lifecycle, datasource, topics, stub servers | Create test-specific orders/payments |
| Shared reference seed | Stable, versioned, read-only data | Mutate records per running test |
| Scenario fixture | Requests and states with unique IDs | Return the same mutable object to all tests |
| Probe | Observe state by ID/correlation | Read global counts across the environment to assert |
| Test scenario | Given/When/Then, business expectations | Hide all assertions inside "magic helpers" |
| Cleanup | Delete test-owned resources safely | Wipe entire suite tables/topics/caches |

You do not have to extract every file/helper upfront. With few tests, writing Given/When/Then inline suffices. Extract genuinely repeated mechanics while keeping **identifiers, preconditions, and asserted outcomes** clearly visible to readers.

## 12. Spring TestContext, Testcontainers, and Shared Databases

### 12.1. Sharing containers can be fast, yet state must remain isolated

With Testcontainers JUnit 5:

~~~java
@Testcontainers
class ExampleTest {
    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");
}
~~~

A `static @Container` is normally started by the extension before tests in the class and stopped afterward. Multiple test methods in the class share one instance, so each method still needs its own fixtures and IDs.

For multi-class suites, a per-JVM singleton or Spring-managed Testcontainers bean can cut startup overhead. In that setup:

- Each JVM/classloader gets its own singleton; multiple Gradle test forks or CI jobs may spawn separate containers.
- Context caching can retain datasources pointing to stopped containers if lifecycles are misaligned.
- Sharing a long-lived container is **not** an excuse to share mutable rows.
- Define clear cleanup across classes, especially with JUnit parallel execution enabled.

### 12.2. Sharing a database via schema/tenant can fit well

If container startup is expensive yet tests require stronger isolation than IDs alone, you can allocate separate schemas per group or test:

~~~text
it_run_A.order_test_1.orders
it_run_A.order_test_2.orders
~~~

Ensure datasources, `search_path`, migrations, and ORM mappings align with the target schema. This option adds complexity; use it only when shared schemas plus unique IDs cannot address the risk.

### 12.3. Data cleanup should not drive context lifecycle

`@DirtiesContext` marks a Spring context for eviction from the cache, useful when a test genuinely mutates context state. It is not the default way to clear business rows in PostgreSQL. Using it as a substitute for fixture cleanup forces repeated Spring context reloads, slowing runs without necessarily clearing state in a shared container.

## 13. Parallel Execution in JUnit and CI

### 13.1. Environments can be parallel at multiple levels

- Two methods in one class can run concurrently if JUnit is configured for it.
- Two classes can run in parallel inside the same test JVM.
- Gradle can run multiple test worker JVMs with `maxParallelForks` greater than one.
- Two CI jobs can point to the same external test database if configured identically.
- Consumers or schedulers can run concurrently alongside JUnit threads.

A test that "works on my machine" sequentially does not prove independence.

### 13.2. Conflict checklist

| Resource | Symptom of conflict | Suitable solution |
| --- | --- | --- |
| Database row | Same primary/unique ID | Dedicated IDs and cleanup by ID |
| Global sequence/count | Assertions on total count | Filter by scenario key, avoid assuming empty DB |
| Shared product inventory | Tests concurrently deduct stock | Dedicated product/warehouse/tenant fixtures |
| Kafka consumer group | One test consumes another test's messages | Separate groups for test probes; correlation IDs |
| Redis key | Test B deletes A's key | Dedicated prefixes/IDs, scoped cleanup |
| WireMock mapping | `resetAll` affects other tests | Dedicated stubs or serialized group |
| Mutable clock/feature flag | Test alters global flag/clock | Inject config per context/test, avoid mutable singletons |
| Files/object storage | Colliding filenames/keys | Dedicated prefixes, ownership cleanup |
| Migration/schema | One test drops a table used by another | Dedicated schema/container, run non-concurrently |

### 13.3. When global state is unavoidable

Some tests intentionally check global behavior, such as toggling a singleton feature flag or running schema migrations. Practical options include:

- Provisioning a dedicated environment/schema/container.
- Running tests that touch global state sequentially.
- Using mechanisms like JUnit Jupiter `@ResourceLock` for tests in the same JVM sharing a resource lock, when appropriate.

Resource locks synchronize only within the JUnit scheduler using them; **they do not lock** independent consumer threads or separate worker JVMs/CI jobs. Prefer true resource isolation when risks span beyond JUnit.

### 13.4. Data shared across multiple CI runs

Never use real production data, production credentials, or sensitive personal data as fixtures. If multiple CI jobs share an external test system, namespaces should include both run ID and test ID:

~~~text
it:<ci-run-id>:<test-id>:<resource-type>:<resource-id>
~~~

You can read the run ID from the CI environment at the fixture layer, with a fallback for local runs. Never let assertion logic depend on a secret environment variable, or print tokens/passwords while debugging.

## 14. Fixture Design Template for a Scenario

Before writing code, fill in these details:

~~~text
Scenario name:
Behavior to protect:
Entry point:
Real dependencies traversed:

Shared reference data (read-only):
  - Seed/version source:
  - Why it can be shared:

Test-owned data:
  - ID/correlation:
  - Tables/topics/keys/files:
  - State before trigger:

When:
  - Triggering action:

Then:
  - Contract/state by which ID:
  - Synchronous or async condition:
  - Timeout/polling if needed:

Cleanup:
  - Who owns each record:
  - Deletion order and FKs:
  - Handling if async has not finished:
  - Fallback if cleanup fails:

Parallel execution:
  - Resources safe to share:
  - Resources that must be separated:
~~~

This template helps reviewers spot implicit assumptions early—especially "the test will run on an empty database," "the first message on the topic is mine," or "truncating the whole table is safe."

## 15. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using one fixed user/order ID across the whole suite | Unique conflicts, state leakage | Fresh ID per test |
| Using `static final` on mutable objects and treating them as immutable | One test mutates an object another reads | Immutable value objects or factory creating new instances |
| Asserting table-wide `COUNT(*)` | False passes from leftover data | Query by test ID/correlation |
| Sharing a product whose stock is deducted | Tests interfere on inventory | Dedicated product/stock fixtures |
| `TRUNCATE CASCADE` cleanup in a parallel suite | Wipes other tests' data | Ownership cleanup, dedicated schemas |
| Assuming a shared container means shared fixtures | State leakage | Separate process lifecycle from data lifecycle |
| Using `@Transactional` on API tests and concluding DB committed | Can read uncommitted data | Observe post-commit via independent transaction |
| Publishing Kafka event before fixture commits | Consumer fails to find record | Commit setup before publishing |
| Asserting DB state immediately after producer ack | Flaky due to async consumer | Poll business outcome with a deadline |
| Idempotency test sends 2 messages but asserts too early | Passes before second duplicate is processed | Observe both deliveries and final state |
| WireMock `resetAll` while other tests run | Mappings/journals wiped | Dedicated stubs or serialized tests |
| Redis `FLUSHALL` for cleanup | Breaks other tests' caches | Dedicated prefixes/IDs and scoped cleanup |
| Missing teardown or TTL | Data piles up across runs | Cleanup, TTL, state monitoring |
| "Fixing" flakiness with full-suite retries | Hides races and data pollution | Diagnose ownership, timing, isolation |

## 16. Practice Exercises

### Exercise 1 — Identifying shared data

A system has the following tables:

~~~text
countries(code, name)
products(sku, name, stock_quantity)
orders(id, client_order_id, status)
order_items(order_id, sku, quantity)
outbox_events(id, aggregate_key, event_type)
~~~

**Question:** which tables/records fit as shared reference seeds? Which tables must hold per-test data? If order placement decrements `products.stock_quantity`, what changes?

**Hint:** `countries` can be shared read-only. `orders`, `order_items`, and `outbox_events` must belong to the scenario. `products` can be shared only if never mutated; once stock decreases, use per-test products/warehouses/tenants or isolate inventory state.

### Exercise 2 — Fixing a false-passing assertion

Test snippet:

~~~java
api.createOrder("ORDER-001");
assertThat(jdbc.queryForObject(
        "SELECT COUNT(*) FROM orders",
        Integer.class)).isGreaterThan(0);
~~~

**Task:** modify it so the test passes only when the API creates its exact order.

**Hint:** generate a UUID for `clientOrderId` inside the test itself, pass it to the API, query `WHERE client_order_id = ?`, and assert it equals exactly one; also check the expected status.

### Exercise 3 — Cleanup in parallel runs

Test A uses `clientOrderId=A`; Test B uses `clientOrderId=B`. Both share a PostgreSQL schema. A's `@AfterEach` runs `TRUNCATE orders CASCADE`.

**Question:** what can go wrong, and how do you fix it?

**Hint:** A can delete B's order before B observes it. Delete by each test's owned IDs in FK order, or use separate schemas/containers for tests making global changes.

### Exercise 4 — Intentional duplicate messages

A consumer must idempotently process two messages with the same `eventId=E`. A developer uses `eventId="PAYMENT-001"` for every test in the suite.

**Question:** how can you test duplicate messages while keeping tests from interfering with one another?

**Hint:** generate `E=UUID` **once per test**, publish the same E twice within that test; other tests generate different Es. Query results by E and ensure both deliveries have been processed before the final assertion.

### Exercise 5 — Designing a CI test environment

A suite has 120 PostgreSQL integration tests, 25 Kafka consumer tests, and 15 Redis cache tests. Container startup is costly; the team wants to use per-JVM shared Testcontainers.

**Task:** choose which resources can be shared and which data must be separated. State at least three safeguards against flakiness in parallel runs.

**Hint:** containers/processes and immutable reference seeds can be shared; per-test order/payment/message/cache state must be separated. Use unique IDs, Kafka groups/correlations, Redis prefixes, ownership-based cleanup, and async polling; schema-breaking tests need separate environments.

## 17. Checklist Before Accepting a Fixture or Integration Test

- [ ] Clearly separated immutable reference data, test-owned data, and shared infrastructure resources.
- [ ] Scenario has a dedicated ID or correlation key.
- [ ] When an ID is intentionally reused in an idempotency test, it still differs from other tests' IDs.
- [ ] Reference seeds are truly read-only, untouched by triggers, inventory updates, or consumers.
- [ ] Input fixtures do not obscure critical preconditions of the scenario.
- [ ] Persisted fixtures commit before consumers/jobs in other threads need to read them.
- [ ] Assertions observe only records/messages/keys/files owned by the scenario.
- [ ] Global counts of shared tables/topics are not used as primary evidence.
- [ ] Cleanup affects only test-owned resources.
- [ ] Cleanup order respects FKs and does not run while async writers are still active.
- [ ] If using test transactions, verified whether they actually roll back the operations under test.
- [ ] Spring contexts and Testcontainers live long enough while state stays isolated per test.
- [ ] With parallel execution enabled, no shared mutable fixtures or global resets exist.
- [ ] Kafka topics/offsets/groups, Redis keys, and WireMock mappings are isolated as needed.
- [ ] Sufficient logs/correlation IDs exist to diagnose cleanup or assertion failures.
- [ ] CI enforces timeouts and reports distinguish fixture, readiness, transaction, and business failures.

## 18. Summary

**Shared data is safe only when its meaning and state remain stable for every test.** Any data created or modified by a scenario must have its own identity, commit timing, observation path, and cleanup mechanism.

You can share a PostgreSQL, Kafka, or Redis container to save startup time, without sharing rows, event IDs, consumer offsets, cache keys, or request journals that independent tests may mutate.

When *shared reference seeds*, *test-owned fixtures*, and *infrastructure lifecycles* are clearly separated, JUnit, Spring TestContext, and Testcontainers can verify real interactions across APIs, services, databases, messaging, and external dependencies in a repeatable, parallelizable, and CI-reliable way.
