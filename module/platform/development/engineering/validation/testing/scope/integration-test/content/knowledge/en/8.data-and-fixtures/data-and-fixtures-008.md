# Checking Leftover Data After a Test Fails Midway

> **Chapter:** Data and Fixtures  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn how to design integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies. Examples use Java, JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable test suites in CI.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish a **test failing/aborting midway** from a **business operation failing mid-transaction**, and determine what data remains in each case.
2. Accurately observe committed test data, uncommitted business data, foreign-key child data, outboxes, brokers, and non-database side effects.
3. Design `runId`, `requestKey`, `eventId`, and **data-ownership** queries to locate leftover data without counting or deleting other tests' records.
4. Apply `@AfterEach`, `try/finally`, `TransactionTemplate`, and Testcontainers lifecycles within their proper bounds, understanding their limits when a process/JVM is terminated.
5. Write examples verifying rollback using JUnit and real PostgreSQL; separate pre-cleanup product verification from post-cleanup fixture verification.
6. Establish procedures to detect, record, and clean up orphaned records after failed CI jobs, even under parallel execution.

## 2. Two Kinds of Mid-Execution Failures to Separate

Both appear as "test FAILED," yet involve distinct mechanics:

| Failure type | What happened | Data that may remain | Question to answer |
|---|---|---|---|
| **Business failure** | Service began writing to DB, then a dependency errored or threw before commit | Data inside the transaction should roll back; previously committed data remains | Does the service preserve atomicity? |
| **Assertion/setup/test code error** | Test seeded fixtures, called API, or queried DB, then threw before finishing | Fixtures committed; orders/outbox may exist if API succeeded | Does teardown clean up what the test owns? |
| **JVM/CI runner killed** | Process stopped from hard timeout, crash, or job cancellation | Every committed row in surviving DBs and non-JVM side effects | How do we identify and clean up data after the process vanishes? |

There is no rule that "when a test fails, the database automatically rolls back." **Rollback applies only to an uncommitted transaction being rolled back**—it never retracts committed customer fixtures, Kafka events accepted by the broker, or downstream committed payments.

For instance, a test creates a customer and then calls the order creation endpoint. If the endpoint throws mid-transaction, the order may roll back cleanly while the customer still remains because it was seeded beforehand. That state is **correct before cleanup**, yet **must not linger in a shared DB after cleanup finishes**.

### Two independent checks

- **Product verification:** After a failure in `POST /orders`, no erroneously committed order, item, or outbox row exists. This assertion must run **before test cleanup**.
- **Test infrastructure verification:** After `@AfterEach`/cleanup, test-owned fixture rows are gone. If the process was killed and teardown did not run, an isolation policy or orphan scan is needed.

Never substitute the second check for the first. If the service wrongly commits an order and cleanup deletes it, an assertion running only after cleanup can report a false PASS.

## 3. Mapping Data and Commit Checkpoints

Consider a sales system:

~~~mermaid
flowchart LR
    C["customers (Given fixture)"] --> O["orders (service)"]
    O --> I["order_items (service)"]
    O --> E["outbox_events (service)"]
    E --> K["Kafka broker"]
    K --> P["Payment Service / payment DB"]
~~~

In this example, the customer is pre-seeded by the test; the order, items, and outbox are created by the API; a publisher pushes events to Kafka; and a payment consumer may commit data in a separate system.

| Failure point | Observable post-failure state | Correct expectation per contract |
|---|---|---|
| Test fails right after seeding customer | Customer may already be committed | Teardown removes fixture, or later job detects orphan |
| Service fails after inserting order but before commit | Order/item/outbox existed only in uncommitted transaction and should roll back | Invisible from an independent read transaction |
| Database committed but HTTP response lost | Order/outbox still exist despite client timeout | Retries with the idempotency key must not create extra effects |
| Publisher sends to Kafka before DB rolls back | Broker still holds an event for a non-existent order | Avoid non-atomic dual-writes; consider transactional outbox |
| Consumer writes payment then test aborts | Payment may already be committed in downstream DB | Requires downstream ownership and cleanup/isolation |
| CI kills JVM before `@AfterEach` | Committed fixtures and data may remain | Per-job DB or orphan detection/cleanup mechanism |

Every piece of data should have documented metadata: **who creates it, which transaction owns it, which correlation ID identifies it, who cleans it up, and when cleanup runs**.

## 4. Defining the Oracle: What Counts as "Leftover Data"?

A test must not assert `select count(*) from orders = 0` on a shared database because valid data from other tests may exist. Identify **strictly the scope owned by the test**:

- `runId` — identifier for the execution run, printed in CI logs.
- `caseId` or `requestKey` — business identifier for the scenario.
- `customerId`/`orderId` — keys for traversing FK relationships.
- `eventId`/`correlationId` — trace identifiers for outbox, Kafka, and downstream side effects.
- Baseline state before When: no order for the key, inventory equal to the Given value, no events sharing that correlation.

Example criteria:

~~~gherkin
Scenario: No partial order remains after service failure
  Given the test's customer C is already committed
    And no order exists for request key K
  When POST /orders with key K fails before commit
  Then API returns an error per contract
    And an independent read transaction sees 0 orders with K
    And no order item belongs to operation K
    And no outbox event belongs to operation K
    And customer C remains until fixture cleanup
~~~

If the schema lacks a correlation key on the outbox and the order's ID was never captured, there is **no reliable oracle** to conclude no independent outbox event exists. Add tracing keys or explicitly document the limitation rather than counting the entire table and calling it proof.

## 5. Illustrative PostgreSQL Schema

Suppose a Spring Boot application has these migrations:

~~~sql
create table customers (
    id uuid primary key,
    email varchar(255) not null unique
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
    sku varchar(100) not null,
    quantity integer not null check (quantity > 0)
);

create table outbox_events (
    id uuid primary key,
    order_id uuid not null references orders(id),
    event_type varchar(80) not null,
    payload jsonb not null
);
~~~

This is an **illustrative schema**, not the contents of an inspected repository. Table/constraint names and UUID generation must match real migrations. In this schema, without `ON DELETE CASCADE`, normal cleanup order is:

~~~mermaid
flowchart LR
    I[order_items] --> O[orders]
    E[outbox_events] --> O
    O --> C[customers]
~~~

That means deleting children before parents: `order_items` and `outbox_events` before `orders`, then `customers`. If the system also holds payments or stock reservations outside this database, they need separate policies; deleting the order does not erase external side effects.

### 5.1. Traceability queries before cleanup

~~~sql
-- Order for the operation under test.
select id, customer_id, status
from orders
where request_key = :requestKey;

-- Items belonging to that operation's order.
select i.id, i.sku, i.quantity
from order_items i
join orders o on o.id = i.order_id
where o.request_key = :requestKey;

-- Outbox linked to an existing order.
select e.id, e.event_type, e.payload
from outbox_events e
join orders o on o.id = e.order_id
where o.request_key = :requestKey;

-- Parent fixture created in Given.
select id, email
from customers
where id = :customerId;
~~~

If the application can delete an order while keeping events independently, the `JOIN` above only finds events for orders **that still exist**. Retain `orderId` or a correlation key to query events without depending on the parent row.

### 5.2. What is allowed to remain temporarily?

| Data | After business error, before cleanup | After test cleanup |
|---|---|---|
| Customer seeded strictly as Given | Usually remains, if setup committed | Gone if owned exclusively by the test |
| Uncommitted order from transaction error | Absent | Absent |
| Valid committed order before test-code failure | May remain | Gone in shared DB if test-owned |
| Outbox rolled back in same transaction | No committed row | Absent |
| Event already published to Kafka | May remain per retention | Does not vanish by deleting PostgreSQL rows |

## 6. Designing Ownership Before the First Write

If a test dies before receiving an HTTP response, you still need to know what data it created. Generate and record keys **before seeding**:

~~~java
String runId = "it-" + UUID.randomUUID();
UUID customerId = UUID.randomUUID();
String customerEmail = runId + "@example.test";
String requestKey = runId + "-create-order";
~~~

Log `runId` right when creating test fixtures (never log sensitive data). If the JVM is killed, CI logs tell you which records to investigate. Use unique UUIDs per test for concurrent execution; never reuse an email like `test@example.com` across tests.

| Data | Who creates | Commit checkpoint | Who cleans up |
|---|---|---|---|
| Customer | Fixture | Before request, setup transaction | Test teardown/job cleanup |
| Order/items | OrderService | Request transaction | Teardown if test shares a DB |
| Outbox | OrderService | Same order-creation transaction under proper outbox design | Publisher or dedicated cleanup |
| Kafka message | Broker | After producer publishes | Topic/test environment/retention, not JDBC rollback |
| Downstream payment | PaymentService | Downstream transaction | Downstream cleanup/isolation |

Instead of storing only the `orderId` returned by the API, also keep `requestKey` and `customerId` so traces remain findable even when the API fails to respond.

## 7. JUnit Lifecycle and Teardown Limits

Under normal conditions, JUnit Jupiter invokes `@AfterEach` after a test method fails with an assertion or exception while the engine controls the lifecycle. However, `@AfterEach` and `finally` blocks are **not guaranteed** when the JVM is killed, power fails, the process crashes, or the runner forcefully cancels the job.

~~~java
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class FixtureLifecycleExampleTest {
    private UUID ownerId;
    private String requestKey;

    @BeforeEach
    void initializeOwnership() {
        ownerId = UUID.randomUUID();
        requestKey = "it-" + UUID.randomUUID();
    }

    @Test
    void oneScenario() {
        // seedOwnerData(ownerId);
        // invokeApplication(requestKey);
        // AssertionError may still occur.
    }

    @AfterEach
    void removeOwnedData() {
        if (ownerId != null) {
            // In real code, invoke cleanup(ownerId, requestKey).
        }
    }
}
~~~

This snippet is a **lifecycle skeleton**, containing no actual cleanup operations because project helpers are omitted. Do not copy comments and assume the test is isolated.

For resources scoped strictly within a single method, `try/finally` is preferable:

~~~java
var temporary = createTemporaryResource();
try {
    performAssertions(temporary);
} finally {
    closeTemporaryResource(temporary);
}
~~~

Both approaches require contingency plans for process termination. In CI, **per-job database/container isolation** is far more reliable than hoping a Java callback always executes.

### 7.1. Diagnose first, then clean up

When a test fails, follow a clear order:

1. Collect `runId`, `requestKey`, and correlation IDs logged upfront.
2. Query owner-scoped state before cleanup to diagnose root causes and evaluate business-failure assertions.
3. Record concise row counts, statuses, SQL exceptions, and event IDs in test logs/artifacts.
4. Clean up strictly by owner in FK order without swallowing cleanup exceptions.
5. If evidence must be retained longer, store it in artifacts or an isolated job DB rather than leaving garbage in a shared test database.

**Never clean up before checking the business transaction.** Doing so can erase the very rows the test needed to detect as erroneously committed data.

## 8. Key-Based Cleanup and FK Order

A cleanup helper touches only rows owned by the test:

~~~java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;

public final class OrderCleanup {
    private final JdbcTemplate jdbc;

    public OrderCleanup(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public void removeOwnedData(String requestKey, UUID customerId) {
        // Children via requestKey's order.
        jdbc.update(
            "delete from outbox_events where order_id in " +
            "(select id from orders where request_key = ?)",
            requestKey);
        jdbc.update(
            "delete from order_items where order_id in " +
            "(select id from orders where request_key = ?)",
            requestKey);
        // Parents: order before customer.
        jdbc.update(
            "delete from orders where request_key = ?",
            requestKey);
        jdbc.update(
            "delete from customers where id = ?",
            customerId);
    }
}
~~~

This helper is valid only for the **illustrative schema**, where customers belong to a single test with no external dependents. If a customer is shared across scenarios, do not delete it. If the schema gains additional FKs, update the deletion order. Avoid `TRUNCATE` or `deleteAll()` on shared databases.

### 8.1. Atomic cleanup with TransactionTemplate

~~~java
TransactionTemplate tx = new TransactionTemplate(transactionManager);
tx.executeWithoutResult(status -> {
    cleanup.removeOwnedData(requestKey, customerId);
});
~~~

If one `DELETE` triggers an FK violation, the cleanup transaction rolls back partial deletions instead of leaving half-deleted state. **Report the error** and update the dependency graph; never catch the exception and mark the test PASS.

### 8.2. Verifying post-cleanup state

~~~sql
select count(*) from orders where request_key = :requestKey;
select count(*) from customers where id = :customerId;

-- To check children after the order has been deleted:
-- capture orderId before cleanup, then query by that orderId
-- rather than joining through a deleted parent row.
~~~

With real FK constraints, PostgreSQL normally blocks orphaned children unless constraints are disabled or deferred. When checking cleanup in schemas with independent outboxes, query events directly by correlation ID as well.

## 9. Testing Multi-Operation Rollback with PostgreSQL Testcontainers

The following example verifies a **JDBC transaction**: when an exception occurs after inserting an order and outbox row, PostgreSQL leaves no partially committed data behind. This is a database integration test of transaction mechanics; **it does not replace tests going through the application's real service/API**.

Assumes Spring Boot 3.1+, Java 17+, Spring JDBC, JUnit Jupiter, AssertJ, Testcontainers PostgreSQL module, and `spring-boot-testcontainers`; application migrations created the tables from Section 5. Docker Engine must be able to run the PostgreSQL image.

### 9.1. Container configuration in Spring TestContext

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class PgIntegrationConfig {

    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

Spring Boot reads connection details from the container without hardcoding `localhost:5432`. If using Testcontainers directly without Spring Boot integration, manage lifecycles/ports/JDBC URLs accordingly. Reusing a Spring context **does not mean a clean database** across test methods.

### 9.2. Test intentionally failing after writing data

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
@Import(PgIntegrationConfig.class)
class RollbackAfterPartialWriteIT {

    @Autowired JdbcTemplate jdbc;
    @Autowired PlatformTransactionManager transactionManager;

    @Test
    void runtimeErrorBeforeCommitLeavesNoOrderOrOutbox() {
        UUID customerId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();
        String requestKey = "it-" + UUID.randomUUID();

        // Given: fixture committed prior to the transaction under verification.
        jdbc.update(
            "insert into customers(id, email) values (?, ?)",
            customerId, "it-" + customerId + "@example.test");

        try {
            TransactionTemplate tx =
                    new TransactionTemplate(transactionManager);

            // When: intentionally throw after two INSERTs in the same transaction.
            assertThatThrownBy(() -> tx.executeWithoutResult(status -> {
                jdbc.update(
                    "insert into orders(id, customer_id, request_key, status) " +
                    "values (?, ?, ?, ?)",
                    orderId, customerId, requestKey, "PENDING_PAYMENT");
                jdbc.update(
                    "insert into outbox_events(" +
                    "id, order_id, event_type, payload) " +
                    "values (?, ?, ?, cast(? as jsonb))",
                    eventId, orderId, "OrderCreated", "{}");
                throw new IllegalStateException("fault before commit");
            })).isInstanceOf(IllegalStateException.class)
              .hasMessageContaining("fault before commit");

            // Then: tx.executeWithoutResult finished by rolling back.
            // Queries below run outside the rolled-back transaction.
            Integer orderRows = jdbc.queryForObject(
                "select count(*) from orders where request_key = ?",
                Integer.class, requestKey);
            Integer outboxRows = jdbc.queryForObject(
                "select count(*) from outbox_events where order_id = ?",
                Integer.class, orderId);
            assertThat(orderRows).isZero();
            assertThat(outboxRows).isZero();

            Integer customerRows = jdbc.queryForObject(
                "select count(*) from customers where id = ?",
                Integer.class, customerId);
            assertThat(customerRows).isEqualTo(1);
        } finally {
            // Clean up Given even if assertions above fail.
            new TransactionTemplate(transactionManager)
                .executeWithoutResult(status ->
                    new OrderCleanup(jdbc).removeOwnedData(
                        requestKey, customerId));
        }
    }
}
~~~

**What was proven:** the order and outbox `INSERT` statements participated in the Spring-managed transaction; when the callback threw `IllegalStateException`, the transaction rolled back. Subsequent queries observe zero rows. The customer was inserted and committed **before** the failing transaction, so it remained and was cleaned up in `finally`.

**What was not proven:** whether real HTTP requests use transactions properly, which exceptions the service catches/translates, or whether the broker received messages. Notice there is no `@Transactional` on the test method so a test-managed transaction does not wrap execution and obscure commit timing.

### 9.3. Why post-rollback observation must be independent

Querying through the same persistence context/JPA `EntityManager` before a transaction ends can observe uncommitted entities or cached state. When the requirement is "durable data after the request," observe **after the request/transaction finishes**, from an independent transaction or a connection outside the uncommitted transaction.

In the example, queries execute after `TransactionTemplate` finishes and outside any test-managed transaction—an appropriate boundary for verifying rollback.

## 10. Verifying Real Failures Through APIs and External Dependencies

For business tests, do not merely write raw SQL and throw an exception inside the test. **Trigger the real production path.** Suppose `OrderService` writes a draft order and calls an HTTP Risk/Inventory API; when the dependency returns `503`, the application contract requires rolling back and returning `DEPENDENCY_UNAVAILABLE`.

~~~gherkin
Scenario: Dependency fails after draft write step
  Given customer C is already committed in PostgreSQL
    And request key K has not appeared yet
    And the HTTP dependency is configured to return 503
  When client sends POST /orders with customer C and key K
  Then HTTP returns 503 with code DEPENDENCY_UNAVAILABLE
    And no order with request key K is committed
    And no order item or outbox event belongs to operation K
    And customer fixture C remains until teardown
~~~

In a real project, use WireMock or another HTTP stub to inject errors **at the HTTP boundary the real application calls**, rather than editing the database directly to fake the desired outcome and claiming it proves the service rolled back.

~~~java
// Illustrative code: api, riskStub, and probe are implemented by the project.
riskStub.givenHttpStatusFor(requestKey, 503);

var response = api.createOrder(customerId, requestKey);
assertThat(response.status()).isEqualTo(503);
assertThat(response.errorCode()).isEqualTo("DEPENDENCY_UNAVAILABLE");

assertThat(probe.countOrdersByKey(requestKey)).isZero();
assertThat(probe.countItemsByRequestKey(requestKey)).isZero();
assertThat(probe.countOutboxByCorrelation(requestKey)).isZero();
~~~

These helpers are **hypothetical APIs**, not built-in Spring or WireMock methods. In particular, `countOutboxByCorrelation` requires the outbox to store a correlation key. The illustrative schema in Section 5 only has `order_id`, so you would need to capture any generated `orderId` prior to failure or add a correlation ID to the schema/event contract. If you cannot observe the outbox by key, document the **observability gap** rather than claiming the test proved "no event exists."

Never assume every HTTP `503` response involved a prior SQL write. If the service checks the dependency **before starting a transaction**, negative assertions remain useful yet do not verify post-write rollback. Engineer the failure point based on the real execution flow.

## 11. When a Process Is Killed: No Teardown Is Absolutely Guaranteed

Events such as hard CI timeouts, JVM crashes, resource exhaustion, or canceled jobs can terminate the process before Java callbacks run:

- `@AfterEach` and `@AfterAll` may never execute.
- `finally` blocks are not guaranteed either.
- Testcontainers handles standard cleanup via its resource reaper, yet not every Docker/CI topology guarantees immediate or absolute cleanup.
- If using a shared database or Testcontainers reusable containers, committed data can persist into subsequent runs.
- Kafka events, caches, and external system side effects retain their own lifecycles.

### 11.1. Defensive strategies

Prioritize isolation mechanisms from strongest to lightest:

1. **Dedicated database/schema/container per CI job** when tests produce broad side effects or manual cleanup is unreliable.
2. Tie Testcontainers lifecycles to JUnit or Spring TestContext; avoid container reuse in CI unless an explicit isolation plan exists.
3. Traceable `runId` values generated/logged before seeding and embedded into natural keys or test-ownership columns.
4. Orphan checks at the start or end of subsequent jobs targeting only records from abnormally terminated runs.
5. Out-of-scope dependencies stubbed or placed in isolated test environments; never hit production payments or send real emails.

~~~mermaid
flowchart TD
    A[Generate runId, log it] --> B[Seed committed fixture]
    B --> C[Run API and assertions]
    C --> D{Does JUnit still control process?}
    D -->|Yes| E[Snapshot by owner then clean up]
    D -->|No: runner killed| F[Teardown may not run]
    E --> G[Verify zero owner rows remain]
    F --> H[Later job finds orphans via runId]
    H --> I[Report and clean up per policy]
~~~

If using Testcontainers **reusable containers**, understand how reuse and cleanup differ from the default lifecycle. Reusing a local database to speed up development can be helpful, but should not be enabled by default in CI where jobs require strict data isolation.

## 12. Scanning for Orphaned Data After a Failed Run

Suppose every fixture customer has email prefix `it-<runId>-...` and every request carries the corresponding `request_key`. After a CI job fails without executing teardown, you can perform **read-only** checks in the target test environment:

~~~sql
-- :prefix comes from the interrupted run's logs, e.g. 'it-run-482-'.
select id, email
from customers
where email like :prefix || '%';

select id, request_key, status
from orders
where request_key like :prefix || '%';
~~~

Caveat with `LIKE`: `%` and `_` act as wildcards in prefixes and must be escaped if values might contain them. In practice, a **test-only** `test_run_id` column or an ownership registry mapping run IDs to records can be more reliable. Never arbitrarily add test columns to production schemas purely for testing convenience.

A job may die **after inserting a customer but before calling POST**, leaving no order or request key to trace. Therefore, ownership registries/logs must capture parent fixtures too, not solely order IDs returned by the API.

### 12.1. Safe orphan-handling workflow

1. Confirm the exact test database, run ID, and that the job has terminated; never scan production environments by mistake.
2. Verify no other active job owns records with the same prefix.
3. Query and save a bounded snapshot: record counts, IDs, statuses, correlation IDs; never log tokens or sensitive information.
4. Confirm data is genuinely orphaned (not fixtures actively used by a slow running test).
5. Clean up strictly by owner, deleting children before parents, or destroy the job's schema/database.
6. Re-verify after cleanup; if garbage remains or cleanup fails, raise a clear error instead of marking PASS.

Time-based TTL rules can assist, yet **do not replace ownership**. Never blindly delete every row older than a fixed threshold if long-running jobs or parallel runners share the database.

### 12.2. Balancing cleanliness with preserving evidence

Always wiping everything immediately even when tests FAIL can erase debugging clues. Solve this by capturing an **owner-scoped snapshot** into log artifacts, or running inside an isolated DB/container that preserves state temporarily before tearing down the infrastructure after investigation. Never retain failure data indefinitely in a shared CI database.

## 13. Outbox, Kafka, and Data Outside PostgreSQL

An integration test involving brokers or consumers must define "leftover data" **for each system**:

| Component | What may remain | Observation point | How to isolate/clean |
|---|---|---|---|
| PostgreSQL | Orders, items, outbox, fixtures | SQL by ID/key | Proper transactions, FK cleanup |
| Kafka | Published or duplicate events | Test consumer by topic/group/offset/eventId | Dedicated topics/groups, proper retention, idempotent consumer |
| Payment DB | Payments committed by consumer | Query by orderId/eventId | Dedicated test DB or matching cleanup |
| Cache/Redis | Keys holding test data | Query exact namespace/key | Delete owned keys, never `FLUSHALL` on shared environments |
| External HTTP provider | Reservations, charges, webhooks | Inspection/contract APIs or stub logs | Stubs/sandboxes, or designed compensating actions |

**PostgreSQL rollback does not retract Kafka messages.** If the application publishes a message before commit, the broker can retain an event even if the database transaction rolls back later. Transactional outbox reduces inconsistent dual-writes by writing events in the same DB transaction as the order and publishing post-commit. Still, outbox alone does not guarantee consumers receive events once; `eventId` and idempotency remain necessary.

### 13.1. Negative assertions for asynchronous flows

When checking "no payment exists" after a failure, an immediate query may return `0` while the consumer still writes the payment moments later. Therefore:

- Define a clear business/consumer completion checkpoint (ack, processing state, DLQ, or an observable completion signal).
- Set a finite timeout to wait for that completion checkpoint.
- Check final state after that checkpoint rather than relying on fixed `Thread.sleep`.
- If no completion signal exists, bound your conclusion to the observation window and system policy rather than claiming "a payment will never exist."

~~~java
// Pseudocode: paymentProbe is a helper the project must implement.
await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
    var payment = paymentProbe.findByOrderId(orderId);
    assertThat(payment.status()).isEqualTo("PENDING");
});
~~~

This illustrates a **positive assertion** awaiting payment creation. For negative assertions, synchronize on a completion checkpoint rather than sleeping briefly and asserting zero.

## 14. Defining Cleanup Scope for Each Integration Test Type

| Test type | Boundary verified | Appropriate data strategy |
|---|---|---|
| Repository test | JPA/JDBC → PostgreSQL | Test-managed rollback when in scope; or dedicated DB |
| API–DB test | Controller → service → PostgreSQL | Independently committed fixtures, negative assertions before cleanup |
| Publisher test | Outbox → broker | Dedicated keys/eventIds, Testcontainers broker, offset/topic checks |
| Consumer test | Broker → handler → payment DB | Downstream data ownership, await business effects |
| Multi-service E2E | Cross-service flow | Isolated environment and explicit reset/compensation plan |

Never wrap API/consumer tests that verify **after-commit** behavior inside a test-rolled-back transaction assuming out-of-thread data will vanish automatically. In Spring TestContext, `@Transactional` on tests has different semantics from transactions started inside HTTP server threads or message listeners.

### Pre-CI checklist

- [ ] Generate and log run ID/correlation key **before** seeding data.
- [ ] Given state is verified; test data belongs to a single clear owner.
- [ ] After business failures, assert no erroneously committed data exists **before cleanup**.
- [ ] Negative assertions use an independent connection/transaction at the right checkpoint.
- [ ] `@AfterEach` or `finally` cleans up in FK order and touches only the test's own data.
- [ ] Cleanup failures mark FAIL rather than swallowing exceptions.
- [ ] Parallel tests never share emails/request keys or wipe whole tables.
- [ ] Contingency exists for killed runners: per-job DB/schema or run-ID orphan scan.
- [ ] Outbox, Kafka, payment/cache/HTTP side effects are evaluated at their respective boundaries.
- [ ] Tests log sufficient diagnostics to locate leftover data without exposing secrets.
- [ ] Verified standalone, repeatable, and CI execution independent of prior test data.

## 15. Practice Exercise

**Context:** A payment system has tables `customers`, `orders`, `payments`, `payment_attempts`, and `outbox_events`. A test:

1. Seeds and commits a customer and order to establish Given.
2. Sends `POST /payments` with a unique idempotency key.
3. The HTTP gateway times out **after the service writes a draft payment attempt**.
4. The test assertion fails because the API does not return the contracted status code.
5. The CI runner is canceled before `@AfterEach` runs.

**Task:** identify which data may remain before cleanup, which data must roll back on service error, the FK cleanup order, and how to find orphans without teardown. Also consider the case where the gateway created the external transaction even though the application never received a response.

**Suggested answer:** Committed Given customer/order rows remain if the database persists. Payment and payment attempt roll back only if they belonged to the same uncommitted service transaction; an HTTP timeout **does not prove** rollback occurred. Committed outboxes, published events, and gateway transactions must be observed separately. Cleanup follows child-to-parent dependencies, e.g., `payment_attempts → payments → orders → customers`, while handling outbox per real FKs. For a killed runner, use a per-job DB or an orphan scan keyed by the run ID/correlation ID logged before seeding; external gateways require sandboxes or compensating actions and cannot be "cleaned up" by deleting local rows.

## 16. Summary

Checking leftover data after a test fails midway entails **two independent responsibilities**: proving the application does not commit invalid state on business failure, and ensuring fixtures do not pollute subsequent test runs. Generate ownership keys before seeding, observe business state before cleanup, align transactions with real boundaries, and clean up in foreign-key order. At the same time, prepare for `@AfterEach` not running if the JVM/CI is killed, and trace non-PostgreSQL side effects by correlation ID. Combining JUnit, Spring TestContext, PostgreSQL Testcontainers, fixtures, and isolated CI catches rollback, outbox, and orphan-data bugs reliably.
