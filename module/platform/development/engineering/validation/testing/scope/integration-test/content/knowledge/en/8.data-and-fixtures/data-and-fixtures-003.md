# Relational Data, Foreign Keys, and Initialization Order

> **Chapter:** Data and Fixtures  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn how to design integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies. Examples use Java, JUnit Jupiter, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable test suites in CI.

## 1. Learning Objectives

After this lesson, learners can:

1. Read a relational diagram to identify **parent tables**, **child tables**, primary keys (PK), foreign keys (FK), unique constraints, and data constraints.
2. Derive fixture initialization order from a **dependency graph** instead of relying on habit or test execution order.
3. Design multi-table relational fixtures, generate test-specific IDs, and avoid orphaned records and collisions during parallel runs.
4. Write JUnit/Spring Boot tests using real PostgreSQL via Testcontainers, create preconditions with JDBC, invoke APIs, and assert results after transaction commit.
5. Choose cleanup strategies in reverse order, rollbacks, or dedicated schemas/containers; recognize the limits of `@Transactional` when requests or consumers run outside the test's transaction.
6. Design test scenarios for FK errors, unique constraints, race conditions, and messaging to uncover meaningful integration bugs while minimizing flaky tests in CI.

## 2. Why Is Relational Data Harder Than Single-Table Fixtures?

In a unit test, you can construct an `Order` in memory without a real customer or product. In an integration test using real PostgreSQL, if `orders.customer_id` references `customers.id`, a new order must satisfy the FK at the moment the database validates constraints. Likewise, `order_items.order_id` must point to an existing order and `order_items.product_id` must point to a valid product.

A fixture that only creates `orders` with an arbitrary UUID will fail due to the FK constraint even when the order-creation service itself works correctly. Conversely, if a test disables FK checks or uses a fake database that differs from production, it may PASS while missing schema, transaction, or write-order bugs.

For the integration testing module, fixtures must serve two goals simultaneously:

- **Business validity:** there is a real customer, real product, and stock in the proper state for the request to exercise the intended scenario.
- **Data constraint validity:** every PK/FK, unique constraint, check constraint, and operation order is valid in the real database.

A good fixture set must also never accidentally mutate another test's data or make tests depend on leftover state from prior runs.

## 3. Understand the Dependency Graph Before Writing SQL

Suppose a sales system has the following relationships:

```mermaid
flowchart TD
    C["customers (id PK)"] -->|"orders.customer_id FK"| O["orders (id PK)"]
    P["products (id PK)"] -->|"inventory.product_id FK"| I["inventory (product_id PK)"]
    O -->|"order_items.order_id FK"| L["order_items (id PK)"]
    P -->|"order_items.product_id FK"| L
    O -->|"outbox_events.order_id FK"| E["outbox_events (id PK)"]
```

**Convention:** arrows point from the **referenced parent record** to the **child record containing the FK**. For an acyclic graph, we can find a **topological order** to insert parent data before child data.

| Table | PK | FK | Must exist before inserting |
|---|---|---|---|
| `customers` | `id` | None | No parent table |
| `products` | `id` | None | No parent table |
| `inventory` | `product_id` | `product_id → products.id` | Product |
| `orders` | `id` | `customer_id → customers.id` | Customer |
| `order_items` | `id` | `order_id → orders.id`; `product_id → products.id` | Order and Product |
| `outbox_events` | `id` | `order_id → orders.id` | Order |

Independent dependency paths permit **multiple valid orders**. For example, `customers` can be created before or after `products`. However, `orders` cannot reference a customer not yet inserted if FKs are checked immediately; `order_items` cannot be inserted before both order and product exist.

### 3.1. Sample fixture construction order

When preparing a complete order ahead of time to test a consumer flow or reporting query:

1. Create `customers` and `products`.
2. Create `inventory` for the product.
3. Create `orders` referencing the customer.
4. Create `order_items` referencing the order and product.
5. Create `outbox_events` referencing the order **if the Given state requires a stored event**.

When **testing the order creation API itself**, seed only `customers`, `products`, and `inventory`. Let the endpoint/service produce `orders`, `order_items`, and outbox rows; only then does the test observe the created records. If you pre-seed the very order the test intends to verify, an assertion that "the order exists" can PASS even when the API does nothing.

### 3.2. Typical deletion order

In the schema above, without `ON DELETE CASCADE`, cleanup should run **children first, parents last**:

1. Delete `outbox_events` and `order_items` belonging to the test's order.
2. Delete `orders` belonging to the test.
3. Delete `inventory` belonging to the test's product.
4. Delete `products` and `customers` belonging to the test.

```mermaid
flowchart LR
    E[Outbox event] --> O[Order]
    L[Order item] --> O
    O --> C[Customer]
    L --> P[Product]
    I[Inventory] --> P
```

The second diagram depicts **deletion dependencies**, not a single mandatory linear sequence. For instance, deleting `inventory` and `outbox_events` can happen in various orders as long as no parent is deleted while a child still references it.

## 4. Illustrative PostgreSQL Schema

To fully reason through the scenarios, assume a Spring Boot application has migrations creating this schema:

```sql
create table customers (
    id uuid primary key,
    email varchar(255) not null unique
);

create table products (
    id uuid primary key,
    sku varchar(100) not null unique
);

create table inventory (
    product_id uuid primary key references products(id),
    available integer not null check (available >= 0)
);

create table orders (
    id uuid primary key,
    customer_id uuid not null references customers(id),
    request_key varchar(120) not null unique,
    status varchar(40) not null
);

create table order_items (
    id uuid primary key,
    order_id uuid not null references orders(id),
    product_id uuid not null references products(id),
    quantity integer not null check (quantity > 0)
);

create table outbox_events (
    id uuid primary key,
    order_id uuid not null references orders(id),
    event_type varchar(80) not null,
    payload jsonb not null
);
```

These statements illustrate **a data contract** for practice, not the schema of an existing repository. In a real project, consult the active migrations and service contracts when building fixtures.

Examples of critical constraints:

- `orders.customer_id` must point to an existing customer.
- `inventory.product_id` is both PK and FK: each product has at most one inventory row.
- `order_items.order_id` and `order_items.product_id` protect relationship validity.
- Unique `orders.request_key` prevents duplicate orders at the database level, complementing idempotency logic.
- `quantity > 0` and `available >= 0` are invariants verifiable by the real database.

**Note:** in this example, there is no direct FK from `outbox_events` to Payment Service. An outbox row only proves the event was stored in PostgreSQL, not that the producer sent it to Kafka or that the consumer processed it.

## 5. What Should a Good Fixture Contain?

A relational fixture is more than a list of `INSERT` statements. It should include:

| Component | Role | Example |
|---|---|---|
| Test-owned identifiers | Avoid collisions across CI reruns/parallel runs | UUIDs and randomly suffixed emails/SKUs |
| Parent data | Satisfies FKs, describes Given | Existing customer, product with SKU |
| Child data | Creates relational state to verify | Inventory for product, order items for order |
| Returned keys | Lets the test reference exact IDs | `customerId`, `productId`, `requestKey` |
| Transaction boundary | Atomic seeding when required | TransactionTemplate wrapping multi-table seeding |
| Ownership-based cleanup | Deletes only data created by the test | Delete by request key, product ID, customer ID |
| No hidden assertions | Test decides PASS/FAIL itself | Fixture does not assert `201` or alter expected values |

**Prefer the smallest fixture needed for the scenario.** If an order-creation API test only needs a customer and a product with stock, do not also seed payments, shipments, or notifications. Extra data complicates setup and cleanup while increasing contention with background workers.

### 5.1. Where should unique keys and IDs be generated?

If the schema allows client-supplied UUIDs, the fixture can generate them via `UUID.randomUUID()` and insert them. If the database generates IDs (`identity`, `serial`, default `gen_random_uuid()`), retrieve the real ID via `INSERT ... RETURNING id` or `GeneratedKeyHolder`; never assume `id = 1` or `max(id)+1`. The `max(id)+1` approach is especially hazardous when multiple tests insert concurrently.

Distinguish among:

- **Technical ID:** primary key in the database, used for FKs.
- **Business key:** email/SKU/request key with uniqueness rules, used for lookups and idempotency.
- **Correlation ID:** traces requests and events across components.

Never reuse a fixed key such as `test@example.com` or `BOOK-1` across parallel tests, unless a shared dataset is managed as immutable and tests only read it.

## 6. Writing JDBC Fixtures Following Parent–Child Relationships

The example below is a helper in `src/test/java`. It uses `JdbcTemplate` and the schema just described. The `Given` record returns the keys owned by the test so the test does not query data arbitrarily:

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;

public final class OrderFixture {
    private final JdbcTemplate jdbc;

    public OrderFixture(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public record Given(
            UUID customerId,
            UUID productId,
            String requestKey) {}

    public Given givenCustomerAndProductWithStock(int stock) {
        UUID customerId = UUID.randomUUID();
        UUID productId = UUID.randomUUID();
        String requestKey = "it-" + UUID.randomUUID();

        // Parents: no FK to other tables.
        jdbc.update(
            "insert into customers(id, email) values (?, ?)",
            customerId, "customer-" + customerId + "@example.test");
        jdbc.update(
            "insert into products(id, sku) values (?, ?)",
            productId, "sku-" + productId);

        // Child: inventory references the existing product.
        jdbc.update(
            "insert into inventory(product_id, available) values (?, ?)",
            productId, stock);

        return new Given(customerId, productId, requestKey);
    }

    // Cleanup for the illustrative schema, assuming publisher/consumer are isolated.
    public void cleanup(Given given) {
        // Delete order children first using the test's exact request key.
        jdbc.update(
            "delete from outbox_events where order_id in " +
            "(select id from orders where request_key = ?)",
            given.requestKey());
        jdbc.update(
            "delete from order_items where order_id in " +
            "(select id from orders where request_key = ?)",
            given.requestKey());
        jdbc.update(
            "delete from orders where request_key = ?",
            given.requestKey());

        // After no order_items reference the product.
        jdbc.update(
            "delete from inventory where product_id = ?",
            given.productId());
        jdbc.update(
            "delete from products where id = ?",
            given.productId());
        jdbc.update(
            "delete from customers where id = ?",
            given.customerId());
    }
}
```

The fixture separates two methods: `givenCustomerAndProductWithStock` solely constructs **Given**, while `cleanup` solely removes owned data. The order-creation endpoint call and assertions remain in the test case.

### 6.1. Why use a transaction for multi-table fixtures?

If inserting the customer succeeds while inserting the product or inventory fails, an unwrapped fixture can leave partial baseline records behind. Spring provides `TransactionTemplate` to wrap a group of operations in one transaction:

```java
// txManager is the PlatformTransactionManager provided by Spring.
TransactionTemplate tx = new TransactionTemplate(txManager);

OrderFixture.Given given = tx.execute(
    status -> fixture.givenCustomerAndProductWithStock(5));
```

When an error in `givenCustomerAndProductWithStock` throws an exception and the transaction uses proper rollback rules, all inserts in that transaction roll back together. Similarly, `cleanup` can run inside a `TransactionTemplate` to avoid half-completed multi-table deletions.

**Key distinction:** the transaction used to **seed the fixture** can commit before sending the request, whereas an API→database test needs to observe the service's real commit. Avoid putting `@Transactional` on the entire test and relying on end-of-test rollback when the goal is to prove production code committed data.

## 7. API → Service → PostgreSQL Integration Test with Testcontainers

### 7.1. Scope of the example

Assume the Spring Boot application has:

1. `POST /orders` accepting JSON `customerId`, `productId`, `quantity`, `requestKey`.
2. With sufficient stock and valid customer/product, the service creates an order `PENDING_PAYMENT`, an order item, decrements inventory, and writes `OrderCreated` to the outbox **in the same transaction**.
3. HTTP returns `201` with `orderId` as a UUID and `status = PENDING_PAYMENT`.
4. The outbox publisher is temporarily disabled in this API–database test via **a real application configuration mechanism**. Producer/broker/consumer tests run separately with Kafka Testcontainers.

Production components, endpoints, responses, and migrations in the example are **hypothetical for instructional purposes**; adapt them to your real project. The test cannot run standalone without the corresponding Spring Boot application and schema.

### 7.2. Configuring Testcontainers in Spring TestContext

With Spring Boot 3.1+ (3.x line) and the `spring-boot-testcontainers` dependency, use a container bean tied to context lifecycle:

```java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class IntegrationDatabaseConfig {
    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
```

`@ServiceConnection` allows Spring Boot to derive datasource details from the container instead of hardcoding host/port. The container bean is managed by the context; using context caching still requires **data isolation** between tests.

### 7.3. Test case keeping Given–When–Then clearly visible

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import java.util.UUID;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
@AutoConfigureMockMvc
@Import(IntegrationDatabaseConfig.class)
class CreateOrderRelationsIT {
    @Autowired JdbcTemplate jdbc;
    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;
    @Autowired PlatformTransactionManager transactionManager;

    private OrderFixture.Given given;

    @AfterEach
    void cleanOwnedData() {
        if (given != null) {
            new TransactionTemplate(transactionManager).executeWithoutResult(
                status -> new OrderFixture(jdbc).cleanup(given));
        }
    }

    @Test
    void createsOrderWithValidForeignKeysAndOneItem() throws Exception {
        OrderFixture fixture = new OrderFixture(jdbc);
        TransactionTemplate tx = new TransactionTemplate(transactionManager);

        // Given: parents before children, fixture committed before the request.
        given = tx.execute(
            status -> fixture.givenCustomerAndProductWithStock(5));

        // When: goes through Spring MVC and service, not calling repository directly to create order.
        String body = """
            {"customerId":"%s","productId":"%s",
             "quantity":2,"requestKey":"%s"}
            """.formatted(
                given.customerId(), given.productId(), given.requestKey());

        var result = mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(body))
            .andExpect(status().isCreated())
            .andReturn();

        String orderIdText = json.readTree(
            result.getResponse().getContentAsString()
        ).path("orderId").asText();
        UUID orderId = UUID.fromString(orderIdText);

        // Then: observe persisted results from JDBC after the request.
        Integer orderRows = jdbc.queryForObject(
            "select count(*) from orders " +
            "where id = ? and customer_id = ? and request_key = ? " +
            "and status = 'PENDING_PAYMENT'",
            Integer.class, orderId, given.customerId(), given.requestKey());
        assertThat(orderRows).isEqualTo(1);

        Integer itemRows = jdbc.queryForObject(
            "select count(*) from order_items " +
            "where order_id = ? and product_id = ? and quantity = 2",
            Integer.class, orderId, given.productId());
        assertThat(itemRows).isEqualTo(1);

        Integer stock = jdbc.queryForObject(
            "select available from inventory where product_id = ?",
            Integer.class, given.productId());
        assertThat(stock).isEqualTo(3);

        Integer outboxRows = jdbc.queryForObject(
            "select count(*) from outbox_events " +
            "where order_id = ? and event_type = 'OrderCreated'",
            Integer.class, orderId);
        assertThat(outboxRows).isEqualTo(1);
    }
}
```

This test verifies **real FK constraints, persistence, inventory, and outbox** across the API→service→PostgreSQL boundary. `MockMvc` exercises Spring MVC without opening an HTTP socket; the test does not yet verify Kafka event delivery or downstream payment processing.

**Configuration note:** if the application runs a scheduler/publisher that mutates outbox rows, isolate it using a real configuration option or adjust the oracle so it does not assert on rows that a worker may delete. If the system uses `ON DELETE CASCADE`, cleanup strategies may differ, though deleting external test data must still be avoided.

## 8. Avoiding Orphaned Data, Wrong Order, and Partial States

### 8.1. Wrong insert order

```sql
-- Fails if FKs are checked immediately and the customer does not exist yet.
insert into orders(id, customer_id, request_key, status)
values (
    '11111111-1111-1111-1111-111111111111',
    '22222222-2222-2222-2222-222222222222',
    'example-key',
    'PENDING_PAYMENT'
);
```

PostgreSQL typically rejects this with SQLSTATE `23503` (foreign key violation) because `customer_id` does not reference a real customer. When a test intends to verify database FK enforcement, **this is the expected behavior**; when seeding a happy path, this is a fixture error.

### 8.2. Wrong cleanup order

```sql
-- Fails without ON DELETE CASCADE if order_items still reference the order.
delete from orders where id = :orderId;
```

Delete `order_items` and `outbox_events` belonging to the order first, then delete the order. Deleting a parent too early triggers an FK violation. Do not work around this by disabling FKs across the database for cleanup, as that removes the very constraint the integration test should verify.

### 8.3. Pre-created data used as false evidence

Another common mistake is a fixture **inserting the order itself** for an order-creation test, and then asserting `count(orders) = 1`. The test can PASS even if the API creates nothing. Prepare only **precondition data**; rows that the feature is supposed to create must come from When.

### 8.4. Interference from other tests' data

```sql
-- Error-prone when the database is shared across tests.
select count(*) from orders;

-- Better: restrict to data owned by the test.
select count(*) from orders where request_key = :requestKey;
```

Even when each test uses its own container, querying by key is clearer and less dependent on environment assumptions. With parallel tests sharing a database, unique keys and ownership-based cleanup are practically mandatory.

## 9. Multiple Parents, Many-to-Many Relationships, and Fixture Builders

An order item has **two FKs**: `order_id` and `product_id`. Creating the order without yet creating the product still fails. In a many-to-many relationship, the join table (`enrollments(student_id, course_id)`) must be inserted after both `students` and `courses`.

A fixture builder is useful when tests need many variants:

```java
// Sketch of a helper API, not an already implemented class.
var productA = products.givenProductWithStock(5);
var productB = products.givenProductWithStock(8);
var customer = customers.givenCustomer();

var order = orders.givenExistingOrder(customer.id());
items.givenItem(order.id(), productA.id(), 2);
items.givenItem(order.id(), productB.id(), 1);
```

Write helpers around **real objects and relationships**, returning IDs for test control. Do not design a `givenEverything()` that silently creates payments/shipments or writes messages unmentioned in the scenario.

| Fixture style | Best suited when | Risks to avoid |
|---|---|---|
| Explicit SQL in test | Short scenario, few tables | Duplicated SQL and missing cleanup as cases grow |
| `givenX(...)` helpers | Repeated relationships across many tests | Over-seeding hidden data automatically |
| Builder with clear defaults | Many data variants | Important business defaults obscured |
| `@Sql` script | Fixed, readable reference dataset | Fixed IDs/emails causing conflicts in parallel tests |
| Shared test-fixtures module | Multiple modules sharing the same schema | Broad coupling, hard versioning, unexpected changes |

If a parent record is shared and **immutable** (such as a read-only `currencies` table), it can be seeded via migrations/reference data. Do not let parallel tests update the same customer or product and expect independent execution.

## 10. FK Cycles, Deferred Foreign Keys, and Self-Referential Relationships

Not every schema is a directed acyclic graph.

### 10.1. Self-referential relationships

`employees(manager_id references employees.id)` can be constructed by inserting managers first and employees afterward. If `manager_id` allows NULL, you can insert the root first and then insert dependent nodes.

### 10.2. Two tables referencing each other

Suppose A references B and B references A with `NOT NULL` FKs. When both FKs are checked immediately, no simple insertion order satisfies both. Solutions must be decided at **schema design**, such as:

1. Restructuring the model to remove unnecessary circular dependencies.
2. Making one side's FK nullable, inserting in two steps, and then updating the relationship—only when business semantics allow.
3. Using PostgreSQL `DEFERRABLE` constraints on the appropriate FK and operating within one transaction; FK validation can be deferred until commit.

Conceptual example:

```sql
-- The constraint must be created as DEFERRABLE in the migration.
begin;
set constraints all deferred;

-- Insert mutually referencing rows within the same transaction.
-- At COMMIT, PostgreSQL checks all deferred FKs.
commit;
```

`SET CONSTRAINTS` does not turn a `NOT DEFERRABLE` FK into a deferrable one, nor does it defer ordinary `NOT NULL` checks. Use this technique only when the schema and business requirements genuinely call for it; avoid complicating fixtures to compensate for questionable data modeling.

## 11. Transactions and Fixture Lifecycle in Spring TestContext

### 11.1. Test rollback vs. application commit

Spring supports `@Transactional` on certain tests, rolling back operations participating in the test-managed transaction. However, in integration tests:

- A test invoking `MockMvc` in the same process may share threads/transactions depending on Spring configuration; behavior must be understood via transaction propagation.
- A test using `RANDOM_PORT` to call a real HTTP server runs requests in a different thread; the test's transaction does not roll back the server's transaction.
- Kafka consumers or `@Async` handlers also have separate threads/processes and transactions; test rollback does not retract published messages or committed side effects.
- To verify **after-commit** behavior (`@TransactionalEventListener(AFTER_COMMIT)`, outbox publisher), do not trap the entire request inside a test-rolled-back transaction.

Place fixtures in a transaction **committed before When** when verifying that the service reads real data, then use an independent query/transaction to observe the final state. For atomicity tests, engineer failure scenarios and assert both what exists and what **must not exist** after the transaction.

### 11.2. Seeding must be atomic, while cleanup must follow ownership

`TransactionTemplate` helps seed or delete multiple tables atomically. However, rollbacks and cleanup do not eliminate every risk:

- If a publisher already emitted an event to Kafka, deleting the outbox row does not remove the broker message.
- If another service already created a payment referencing the order, deleting the order in the test DB may hit another FK or leave inconsistent state.
- If two tests share a product/stock row, one test deleting the product can break the other.
- If the test process is killed before `@AfterEach`, manual cleanup may not run.

Therefore, choose a strategy based on **isolation level and side-effect durability**:

| Strategy | Advantage | Limitation |
|---|---|---|
| Rollback test-managed transaction | Fast for repository tests in the same transaction | Does not roll back transactions in other threads/processes |
| Ownership-keyed SQL cleanup | Reuses container, explicit about deleted data | Needs maintenance when FKs/schemas change; skipped if process crashes |
| Dedicated schema/database per test | Strong data separation, low contention | Creation/migration overhead; requires distinct connection config |
| Dedicated container per class/suite | Stronger dependency isolation | Slower, higher RAM/CPU usage, may be harder to scale in CI |
| Immutable reference data | Seeded once, easy to reuse | Must not be modified/deleted by parallel tests |

## 12. Testing Foreign Key and Constraint Errors with Real PostgreSQL

Some risks surface only with a database enforcing the same FK/constraint semantics as production. Example PostgreSQL SQLSTATE codes:

| Code | Typical meaning | Verification scenario |
|---|---|---|
| `23503` | Foreign key violation | Insert an order with a non-existent customer |
| `23505` | Unique violation | Two requests with the same `request_key` |
| `23514` | Check violation | Insert `quantity = 0` or `available < 0` |
| `23502` | Not-null violation | Missing `customer_id` |

For example, unit tests mocking `OrderRepository` cannot prove the real DB enforces these constraints. A repository integration test can **deliberately** execute an invalid insert and assert the corresponding exception/SQLSTATE.

```java
// Concise example inside a JDBC integration test.
UUID missingCustomer = UUID.randomUUID();
UUID orderId = UUID.randomUUID();
String requestKey = "invalid-fk-" + UUID.randomUUID();

assertThatThrownBy(() -> jdbc.update(
    "insert into orders(id, customer_id, request_key, status) " +
    "values (?, ?, ?, ?)",
    orderId, missingCustomer, requestKey, "PENDING_PAYMENT"))
    .isInstanceOf(DataIntegrityViolationException.class);
```

Imports for `assertThatThrownBy` (AssertJ) and `DataIntegrityViolationException` (Spring) must be present in the test class. If a different JDBC driver or exception translator is used, the exception type may vary; to distinguish FK from unique violations, inspect the underlying SQLSTATE `23503` instead of merely asserting "an error occurred." Place constraint-violation cases in their own transaction/test so the error does not mark another test's transaction rollback-only.

### 12.1. Concurrency and isolation levels

When two requests decrement inventory together, proper seed order alone is insufficient. If the service reads `available = 1` and both subtract 1 without proper locking or atomic updates, overselling can occur. Design a test where two clients run concurrently with **data dedicated to that scenario**, then assert:

- Final stock is non-negative.
- Total quantity across committed orders does not exceed initial stock.
- No two orders share the same idempotency key if the contract requires uniqueness.
- Every order item references a still-valid order and product.

Do not try to predict which request wins if the business rule only specifies the final invariant. A `CountDownLatch` or barrier helps create overlap, though it cannot guarantee reproducing every interleaving; combine constraints, suitable transactions/isolation, and controlled repeated runs.

## 13. Messaging and Relational Data Fixtures

For the `OrderCreated` → Kafka → `PaymentService` flow, tailor Given setup to the test goal:

| Test goal | Prepared fixture | When to observe |
|---|---|---|
| Order creation API | Customer, product, inventory | After request, verify committed order/items/outbox |
| Outbox publisher | Valid order and outbox row honoring FKs | After publisher runs, test consumer reads event |
| Payment consumer | Reference order and published `OrderCreated` event with dedicated `eventId` | After consumer processes, query payment database |
| Duplicate consumer delivery | Event with the same `eventId` sent twice | Verify only one business payment effect |

For asynchronous messages, do not rely solely on `Thread.sleep(5000)`. Use timeout-bounded wait conditions (e.g., Awaitility) and correlation IDs:

```java
// Pseudocode: eventProbe is a project-specific helper, not a default Kafka API.
await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
    var payment = paymentProbe.findByOrderId(orderId);
    assertThat(payment.status()).isEqualTo("PENDING");
});
```

In tests verifying PostgreSQL only, isolate the broker/publisher via real configuration so external network dependencies do not make tests environment-sensitive. In messaging tests, use a real Testcontainers broker, controlled subscriptions/groups/offsets, and proper cleanup. A payment written by a consumer does not automatically roll back with the order-creation fixture's transaction.

## 14. Common Fixture Mistakes in CI and How to Prevent Them

| Failure | Root cause | Mitigation |
|---|---|---|
| `foreign key violation` during seeding | Inserting child before parent or wrong ID | Draw the FK graph, insert in topological order |
| Deleting order throws FK violation | Referencing `order_items` or outbox rows still exist | Clean up children before parents based on real schema |
| `unique violation` only on reruns | Fixed email, SKU, or request key | Generate new IDs/keys or reset a dedicated schema |
| Test PASSES because row pre-existed | Fixture seeded the exact result to be observed | Seed only Given, let When create the output |
| `@Transactional` test PASSES without commit | Reading inside the same transaction rolled back at end | Observe post-commit from an independent transaction |
| Parallel tests contend over inventory | Same product/stock updated by multiple tests | Per-test data or isolated schemas/containers |
| Cleanup breaks other tests | `TRUNCATE` or `deleteAll()` on a shared database | Clean up by owner in proper FK order |
| Kafka receives stale events | Shared topic/group/offset or correlation ID | Separate groups, filter by event ID, manage offsets |
| H2 test PASSES but PostgreSQL FAILS | Different SQL dialect, FK/DDL, isolation, or migrations | Testcontainers with the real PostgreSQL engine |
| Overly complex, unreadable fixtures | One helper creates many out-of-scope tables | Small helpers returning IDs, explicit Given in the test |

### 14.1. Pre-merge checklist

- [ ] FK graph is clear: parents, children, nullable columns, unique constraints, cascade/deferrable settings per real migrations.
- [ ] Fixtures insert parents before children and never pre-seed rows that the behavior under test must create.
- [ ] Every test has its own IDs, request keys, and correlation IDs; no test-order dependency.
- [ ] Fixtures seed in an explicitly committed transaction when the API reads from another transaction.
- [ ] Assertions query the real database by test-owned keys, checking both expected rows and states that must not appear.
- [ ] Cleanup deletes children before parents or uses a defined isolation mechanism; never touches other tests' data.
- [ ] Concurrent tests do not share mutable state; cleanup after test failure cannot corrupt other tests.
- [ ] Broker/outbox are placed at the right boundary, with event IDs, bounded polling, and final side-effect observation.
- [ ] CI runs PostgreSQL Testcontainers and real migrations with pinned, stable container/image versions.

## 15. Practice Exercise

**Context:** A course management application has these tables:

```text
users(id PK, email UNIQUE)
courses(id PK, code UNIQUE)
enrollments(id PK, user_id FK → users.id, course_id FK → courses.id,
            UNIQUE(user_id, course_id))
payments(id PK, enrollment_id FK → enrollments.id, amount)
receipts(id PK, payment_id FK → payments.id)
```

Requirement: Write an integration test for the `POST /enrollments` API that enrolls a student and creates a payment. You should:

1. Draw the parent–child graph.
2. Specify which data must be seeded **before the request** if the API is responsible for creating the enrollment and payment.
3. Choose unique IDs and email/code values for the test.
4. Write the cleanup order when a payment has a receipt.
5. Propose assertions for the case where the user tries to enroll in the same course again.

**Suggested solution:**

- Seed `users` and `courses` first. Do not seed `enrollments` or `payments` if the API itself must create them.
- For tests where the API created enrollment/payment/receipt, clean up in order: `receipts` → `payments` → `enrollments` → `courses`/`users`.
- Unique `(user_id, course_id)` prevents two duplicate enrollments; the API contract must specify whether a retry returns the same enrollment or reports a conflict.
- For a missing course, assert the contracted error and **no new enrollment/payment/receipt**.
- Query by test-owned user/course; if tests run in parallel, do not count the entire table.

**Open question:** If `payments.enrollment_id` is an FK but the payment is created via an asynchronous event, does rolling back the test that sent `POST /enrollments` delete the already-committed payment? No: when the consumer runs in its own transaction, the test's rollback does not undo external side effects. You need a fixture, correlation ID, and cleanup strategy matching the chosen integration/end-to-end boundary.

## 16. Summary

For relational data, fixtures must respect the **foreign-key graph**: prepare parents before children, then clean up children before parents when cascades are absent; verify constraints accurately against a real database. Use per-test IDs and business keys, seed in committed transactions when required, let the API/service generate the rows the test aims to prove, and observe outcomes across the proper transaction boundary. Combining JUnit, Spring TestContext, PostgreSQL Testcontainers, ownership-based fixtures, and reproducible CI conditions enables an integration test suite to catch FK, write-order, transaction, concurrency, and messaging bugs while remaining stable in parallel runs.
