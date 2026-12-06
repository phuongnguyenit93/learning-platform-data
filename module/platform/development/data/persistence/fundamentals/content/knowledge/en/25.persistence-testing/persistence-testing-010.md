# Managing Test Data and Cleaning Up State Between Runs

## 1. Why Does a Test Pass Today and Fail on the Next Run?

Suppose a Java application manages orders and persists data in PostgreSQL. Test `createOrder()` creates a customer with email `alice@example.test` and then creates an order. On the first run, the test passes. On the second run, the database throws a unique constraint error because the old customer was never removed. Another test expecting 0 orders receives 1 order left over from the previous test. When run in parallel, one test wipes entire tables and causes the other test to fail randomly.

These are examples of **test state leakage between runs**. The bug does not necessarily reside in order-creation logic; the cause can be how input data, transactions, cleanup, connection pools, caches, message queues, or asynchronous jobs are organized.

Within the **Persistence Testing** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, this lesson focuses on: **which data should each test own, how do we reset storage to a deterministic state, and how do we prove runs never interfere with each other?** This is a foundational skill when testing Java persistence boundaries, constraints, transactions, isolation, multi-tenant security, schema migrations, and performance.

> **A trustworthy test must have deterministic inputs and verifiable postconditions; re-running, reordering, or running in parallel must never change results outside factors the test intentionally controls.**

Learning objective: learners can distinguish data reset strategies, choose the right isolation level per test type, build readable fixtures, avoid deleting the wrong data, handle out-of-transaction state, and define post-test cleanliness checks.

## 2. Three Sources of State That Must Be Managed

When mentioning “cleaning up the database”, many teams think only of table rows. Yet persistence tests can leave state in several places:

| Scope | Examples | Why It Affects Subsequent Runs |
| --- | --- | --- |
| **Persistent data** | Customers, orders, outbox, unique keys, sequences, materialized views | Queries and constraints observe stale test data |
| **Transaction/session state** | Un-rolled-back connections, isolation level, session variables, temporary tables, advisory locks | Connection pools can reuse sessions carrying unexpected state if not reset cleanly |
| **Out-of-database state** | Redis, search indexes, message brokers, job schedulers, object storage, fake email servers | SQL cleanup does not purge events, caches, or async effects |

There are also **time and environment factors**: system clocks, random IDs, timezones, locales, parallel test threads, schema migration versions, and PostgreSQL configuration. A test relying on `CURRENT_TIMESTAMP`, shared account state, or class execution order easily becomes unstable.

Do not conflate:

- **DB transaction isolation**: rules governing how concurrent transactions see each other's changes.
- **Test isolation**: tests never sharing state unintentionally.
- **Infrastructure isolation**: containers, schemas, databases, tenants, and external resources kept separate.

A `SERIALIZABLE` transaction does not erase previous test data; an isolated PostgreSQL container also does not block HTTP requests pointed accidentally at a shared Redis instance or queue.

## 3. Data Lifecycle of a Test Case

```mermaid
flowchart LR
    A["Provision test environment"] --> B["Migrate schema"]
    B --> C["Seed minimal fixture"]
    C --> D["Execute behavior under test"]
    D --> E["Assert outcome + invariants"]
    E --> F["Clean/rollback or destroy env"]
    F --> G["Verify zero state leakage"]
```

Each stage should have explicit responsibilities:

1. **Provision**: locate the test DB/datasource, block any production endpoints, and spin up isolated resources if needed.
2. **Migration**: build schemas using the same schema-evolution mechanism used by the app, rather than hand-crafting a totally different schema.
3. **Fixture**: seed only the minimal data needed for the behavior under test, with deterministic IDs and state.
4. **Execute**: invoke the repository, service, API, or consumer at the exact boundary being verified.
5. **Assert**: verify direct results and post-transaction storage state, including rollback/conflict cases.
6. **Cleanup**: roll back transactions, delete owned scope, or tear down test resources.
7. **Verify**: where required by the test type, verify no test rows/jobs/cache keys remain and no connections/workers leaked.

**Do not rely solely on end-of-test cleanup.** Tests can be killed mid-run, JVM processes can crash, or CI jobs can cancel. For tests with out-of-transaction effects, disposable environments or unique namespaces are safer so the next run never depends on whether a previous `@AfterEach` succeeded.

## 4. Choosing Reset Strategies Matching Test Types

| Strategy | How It Works | Best For | Important Limitations |
| --- | --- | --- | --- |
| **Test transaction rollback** | Each test runs in a transaction and rolls back | Repository/JPA slices, synchronous same-transaction behavior | Does not roll back writes committed on other transactions/connections/threads |
| **Test-scoped deletion** | `DELETE` by tenant/run ID in FK order | Integration tests sharing one DB | Cleanup must cover all tables, jobs, caches, and partial failures |
| **`TRUNCATE` test tables** | Resets all data in test DB/schema | Sequential suites on dedicated DB, faster than bulk DELETE | Wipes other tests' data in parallel; takes strong locks and must handle FKs |
| **Per-test or per-suite schema/DB** | Provision dedicated namespace then drop | Parallel tests, migration tests | Time/resource overhead; must route to right schema |
| **Disposable container/database** | Spin up dedicated env then destroy | Integration/e2e, real DBMS verification | Startup/resource cost; class-shared containers still need isolation |
| **Shared immutable fixture** | Read-only shared seed never mutated | Query/read-only tests | Any test mutating shared seed introduces order dependency |
| **Per-test unique keys** | Dedicated IDs/tenants/namespaces | Avoiding unique collisions in parallel | Does not replace cleanup or isolation for whole-table scans |

No single strategy fits every test. **Rollback** is typically fast for repository tests; **disposable databases** cleanly prove independence for HTTP/async tests; **tenant-scoped DELETE** cuts overhead when sharing PostgreSQL yet requires strict scoping discipline.

Document clearly in project conventions: **which test owns which data**, who cleans it up, and when outcomes are measured.

## 5. Example Test Database with Relationships and Outbox

For practice, consider a multi-tenant system storing customers, orders, and outbox messages. The SQL below is **strictly for a dedicated test database**:

```sql
CREATE TABLE test_customers (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    email TEXT NOT NULL,
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, email)
);

CREATE TABLE test_orders (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    customer_id UUID NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    total NUMERIC(18, 2) NOT NULL CHECK (total >= 0),
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES test_customers(tenant_id, id)
);

CREATE TABLE test_order_outbox (
    tenant_id UUID NOT NULL,
    event_id UUID NOT NULL,
    order_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    processed_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, event_id),
    FOREIGN KEY (tenant_id, order_id)
        REFERENCES test_orders(tenant_id, id)
);
```

The composite foreign key (`tenant_id`, `customer_id`) ensures an order cannot reference a customer in another tenant. This reinforces database-level defense alongside repository tenant filters. The `test_*` table names merely identify practice data; in real app testing, schemas should come from production-compatible migrations or deliberate migration tests.

### States worth including in fixtures

- **Empty orders:** customer exists with zero orders yet.
- **Valid order:** `NEW` status, non-negative total, unprocessed outbox event.
- **Paid order:** `PAID` status, supporting state-transition tests.
- **Another tenant's data:** verify API and SQL do not read/write across tenants.
- **Concurrent data:** two transactions attempting to transition the same order or use the same unique business key.

Do not seed thousands of rows “to look like production” in every unit/integration test. Only query-tuning, pagination, performance, or bulk-processing tests need large, separately managed fixtures.

## 6. Designing Fixtures: Minimal, Clearly Named, and Owned

A **fixture** is the initial data and environment setup helping a test express a specific scenario. It can be built with SQL, Java factories/builders, seed migrations, or APIs; its outcome should be predictable.

A simple SQL fixture:

```sql
-- Run only inside a test database.
INSERT INTO test_customers(tenant_id, id, email)
VALUES (
    '11111111-1111-1111-1111-111111111111',
    '22222222-2222-2222-2222-222222222222',
    'alice+test1@example.test'
);

INSERT INTO test_orders(
    tenant_id, id, customer_id, status, total, created_at
) VALUES (
    '11111111-1111-1111-1111-111111111111',
    '33333333-3333-3333-3333-333333333333',
    '22222222-2222-2222-2222-222222222222',
    'NEW', 125000.00,
    '2026-01-02T03:04:05Z'::timestamptz
);
```

Good traits:

- **Clear, consistent IDs** across primary/foreign keys keep tests readable.
- **Fixed timestamps** allow exact ordering assertions without relying on CI host clocks.
- **Test emails** avoid real addresses and clearly belong to test environments.
- **Exact money amounts** represented with `NUMERIC`/`BigDecimal`, never floating-point numbers.

Drawback: fixed UUIDs **cannot be INSERTed concurrently across parallel tests in the same database** without separate rollbacks/schemas/tenants. For parallel tests sharing a DB, generate test-specific IDs and retain them in the fixture context rather than hardcoding suite-wide keys.

### Fixtures should not carry every test's knowledge

If a factory always creates 20 products, 5 orders, and 3 events even when a test needs only one customer, changing the factory breaks dozens of tests unpredictably. Use clear builders like `aCustomer()`, `aNewOrder(customerId)`, `aPaidOrder()`; seed only what each test needs and verify fixtures produce valid state.

## 7. Managing Identifiers, Time, Randomness, and Seeds

Common sources of non-determinism:

| Source | Risk | How to Control |
| --- | --- | --- |
| `UUID.randomUUID()` | Cannot compare hardcoded IDs across runs | Store returned ID in fixture and assert against it; use fixed IDs in isolated DBs |
| `Instant.now()` / `CURRENT_TIMESTAMP` | Tests fail at midnight, timezone, DST boundaries | Inject `Clock.fixed(...)` for app rules; fix fixture timestamps |
| Random data | Intermittent collisions | Seed generators and log seeds on failure; still enforce uniqueness |
| Sequences/identities | IDs depend on previous tests | Never assert absolute IDs unless owning sequence; reset in isolated DB if needed |
| Sorting without tie-breaker | Lists return in varying order | `ORDER BY created_at, id` and assert per contract |
| Locale/timezone | Formatting/comparisons differ between dev and CI | Explicit configuration in tests and database |
| External systems | Events arrive early/late unpredictably | Fakes/isolated services, bounded conditional waits, correlation IDs |

A `Clock.fixed` makes app timestamps repeatable, yet **does not change PostgreSQL's clock**. When the DB uses default `CURRENT_TIMESTAMP`, tests must establish the contract for time sources: application, DB, or both.

**Determinism does not mean every ID must be hardcoded**. What matters is that the test knows which IDs it created, avoids depending on specific random numbers, and stays unaffected by out-of-scope data.

## 8. Cleaning Up in Proper Foreign-Key Order with `DELETE`

In the sample schema, `outbox` references `orders`, and `orders` references `customers`. When cleaning a single tenant without cascades, the right order is **children first, parents last**:

```sql
-- Illustrative commands run inside test cleanup transaction.
BEGIN;

DELETE FROM test_order_outbox
WHERE tenant_id = '11111111-1111-1111-1111-111111111111';

DELETE FROM test_orders
WHERE tenant_id = '11111111-1111-1111-1111-111111111111';

DELETE FROM test_customers
WHERE tenant_id = '11111111-1111-1111-1111-111111111111';

COMMIT;
```

Tenant-scoped deletion reduces the chance of wiping another test's data. Yet it is safe only when **each test truly owns a separate tenant**; if multiple tests share a tenant, one can delete the other's rows.

A cleanup transaction prevents half-completed deletions if one `DELETE` fails. It **does not** retract broker messages or clear Redis caches.

### Caution when using `ON DELETE CASCADE`

Cascades can simplify cleanup, yet never add cascades merely to ease testing if production does not want that behavior. An improper cascade can mask ownership bugs or delete critical data unexpectedly.

Across complex table graphs, let cleanup logic explicitly express **the test's ownership scope**. Never run an unfiltered `DELETE FROM orders` script against a datasource whose environment identity hasn't been verified.

## 9. `TRUNCATE`, `RESTART IDENTITY`, and `CASCADE` — Fast Yet Dangerous

When the entire database is a **disposable test database** with no concurrent tests running, tables can be reset with `TRUNCATE`:

```sql
-- ONLY on the suite's exclusive test database/schema.
TRUNCATE TABLE
    test_order_outbox,
    test_orders,
    test_customers
RESTART IDENTITY;
```

Behavior:

- `TRUNCATE` removes all rows from listed tables, usually faster than row-by-row `DELETE` on large resets.
- `RESTART IDENTITY` resets sequences tied to identity/serial columns per PostgreSQL mechanics. The example schema uses UUIDs so has no identities to reset.
- If other tables reference these tables, PostgreSQL rejects `TRUNCATE` unless referencing tables are listed or `CASCADE` is specified.
- `TRUNCATE ... CASCADE` can expand impact to **tables not originally listed**; never use casually in shared schemas.

PostgreSQL `TRUNCATE` takes strong table locks and differs semantically from `DELETE` (e.g., does not fire regular row-level `ON DELETE` triggers). It is transactional inside a PostgreSQL transaction, yet remains unsafe while another test accesses the same tables. To test business delete triggers/cascades, **use real DELETE** in behavior tests rather than equating the two.

**Never run `TRUNCATE` in production just because it “cleans fast”.** Test harnesses must verify environment, endpoints, schemas, and privileges right at initialization.

## 10. Transaction Rollback: Very Useful Yet Bounded

For repository integration tests, a common pattern opens a transaction before the test, runs writes, and rolls back afterward. In Spring Test, `@Transactional` on tests provides a managed transaction that rolls back by default for operations participating in that transaction.

```java
import static org.assertj.core.api.Assertions.assertThat;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.jdbc.core.JdbcTemplate;

@DataJpaTest
class OrderRepositorySliceTest {
    @Autowired JdbcTemplate jdbc;

    @Test
    void newOrderCanBeReadInsideTestTransaction() {
        // Condensed example: customer fixture must exist per test schema
        // and use the same datasource/transaction.
        Integer count = jdbc.queryForObject(
                "SELECT COUNT(*) FROM test_orders WHERE status = ?",
                Integer.class, "NEW");
        assertThat(count).isNotNull();
    }
}
```

This snippet illustrates a **test slice scope**, not a full order-creation test. `@DataJpaTest` normally runs tests inside a rolling-back transaction; however, the database may be swapped for an embedded DB unless configured to use real PostgreSQL. When testing PostgreSQL-specific constraints, SQL, and isolation, explicitly select the target DBMS.

### When test rollback fails to clean up all changes

Suppose a test invokes a real HTTP API:

```java
@org.springframework.transaction.annotation.Transactional
@org.junit.jupiter.api.Test
void callingHttpEndpointIsNotAutomaticallyRolledBack() {
    // Client runs on the test thread.
    // Server executes the request on a different thread/connection.
    // The REST call can COMMIT before the test rolls back.
    // Need cleanup of server-committed data or a disposable environment.
}
```

Cases not covered by test rollback:

- HTTP servers running on separate threads with separate transactions.
- Services using `REQUIRES_NEW` and committing an independent transaction.
- Consumers/message handlers or background jobs running after the test and committing independently.
- Application writes to another datasource, Redis, queues, or object storage.
- Sequences and certain non-transactional DBMS effects that still advance.
- Code that emitted external side effects before the test rolled back.

Hence **“test has `@Transactional`” is not proof all test-induced data was cleaned up**. Inspect connection/transaction manager sharing, propagation, and out-of-DB effects.

## 11. Testcontainers: Spinning Up Real PostgreSQL for Persistence Testing

To eliminate discrepancies between H2/in-memory and PostgreSQL, use **Testcontainers** to spin up a PostgreSQL container for integration tests. Spring Boot + JUnit 5 example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class OrderPersistenceIntegrationTest {
    @Container
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16")
                    .withDatabaseName("order_test")
                    .withUsername("order_test")
                    .withPassword("local_test_only");

    @DynamicPropertySource
    static void datasourceProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Test
    void applicationContextStartsWithPostgres() {
        // Add concrete repository/API assertions in real tests.
    }
}
```

The snippet requires compatible Spring Boot Test, JUnit Jupiter, and Testcontainers PostgreSQL/JUnit libraries; it **illustrates setup only**, not a full business test. CI requires a container-capable runtime. Example credentials are strictly for disposable databases, never production.

### A class-level container does not mean per-test isolated data

`@Container static` creates **one container shared across test methods in the class**, not a fresh database per method. If method A inserts and method B runs on the same container, B sees A's data unless rollback/cleanup or separate namespaces are used.

Options:

- **Container/DB per test method**: strong isolation but high startup cost.
- **Container per class + rollback/DELETE**: balances speed and control.
- **Container shared across classes**: faster yet demands strict isolation rules; Spring contexts/pools may hold stale connections to a stopped container if lifecycles misalign.
- **Schema/tenant per test**: reduces collisions provided all queries, migrations, and cleanup scope properly.

Never enable **container reuse** unconditionally when tests expect a clean database. CI in particular can reuse processes/containers differently from developer expectations without explicit lifecycle control.

## 12. Migrations and Seeds Must Be Kept Distinct

**Schema migrations** define versioned structural and durable evolution; **test seeds** create scenario data. They are related yet must not be mixed carelessly:

```text
Provision test PostgreSQL
  -> Flyway/Liquibase migrates app-versioned schema
  -> Test fixture creates needed customer/order/outbox
  -> Run test
  -> Rollback/cleanup or destroy DB
```

If tests manually create tables differing from production schemas, they miss unique constraints, foreign keys, indexes, or column types that fail in production. Key integration tests should run on schemas **matching real migrations**.

Some migration tests intentionally create an **old schema version** and migrate forward. For those tests, transaction rollback cannot replace creating a fresh database/schema at the older version; prepare the exact migration milestone and verify post-upgrade results.

### SQL seeds in Spring Test

Spring supports running `@Sql` scripts around tests. Illustrative syntax:

```java
@org.springframework.test.context.jdbc.Sql(
    scripts = "/sql/order-fixture.sql",
    executionPhase =
        org.springframework.test.context.jdbc.Sql.ExecutionPhase.BEFORE_TEST_METHOD)
@org.springframework.test.context.jdbc.Sql(
    scripts = "/sql/order-cleanup.sql",
    executionPhase =
        org.springframework.test.context.jdbc.Sql.ExecutionPhase.AFTER_TEST_METHOD)
@org.junit.jupiter.api.Test
void orderFlow() {
    // Invoke behavior and assert in matching test configuration.
}
```

Both SQL paths are **example filenames**; no files are created in this lesson. `@Sql` can join the active transaction or follow Spring Test's transaction config; understand `SqlConfig` and script timing so cleanup isn't rolled back or seeds accidentally committed. Scripts with hardcoded IDs are safe only when tests never collide in scope.

## 13. Cleaning by Tenant or Run ID When Sharing a Database

When parallel tests share PostgreSQL, one approach assigns a **dedicated tenant ID per test**. All fixtures and queries scope to that tenant, and teardown deletes only that tenant:

```java
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;

class TenantScopedPersistenceTest {
    @Autowired JdbcTemplate jdbc;
    private UUID testTenantId;

    @BeforeEach
    void allocateTenant() {
        testTenantId = UUID.randomUUID();
        // Every fixture in this method uses testTenantId.
    }

    @AfterEach
    void removeOnlyOwnedRows() {
        if (testTenantId == null) return;
        jdbc.update("DELETE FROM test_order_outbox WHERE tenant_id = ?",
                    testTenantId);
        jdbc.update("DELETE FROM test_orders WHERE tenant_id = ?",
                    testTenantId);
        jdbc.update("DELETE FROM test_customers WHERE tenant_id = ?",
                    testTenantId);
    }
}
```

This is an **illustrative skeleton** and does not automatically put cleanup inside one transaction. Where mid-cleanup failures pose risks, wrap cleanup in `TransactionTemplate` or a transaction-managed cleanup method, verify affected row counts, and complete cleanly. If tests run in rolling-back transactions, pay attention to `@AfterEach` timing relative to framework-managed rollback.

### Is a dedicated tenant enough to avoid interference?

Not completely:

- A query accidentally missing `WHERE tenant_id = ?` still sees other tests' data.
- A table with a **global** unique index on email causes tenants to collide despite distinct tenant IDs.
- Sequences, triggers, job schedulers, or queues may be shared resources.
- One test running `TRUNCATE` or an unfiltered `DELETE` wipes every test's data.
- Connection pools/session variables can retain state if schema/tenant settings happen at session level without reset.

When running in parallel on one DB, **actively test access scoping** and flag unscoped SQL paths, rather than relying solely on random UUIDs.

## 14. Fixture Factories and Data Ownership in Java

To avoid verbose SQL seeds, use a fixture helper creating only requested entities. Example with `JdbcTemplate`:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;

public final class OrderFixture {
    private final JdbcTemplate jdbc;
    private final UUID tenantId;

    public OrderFixture(JdbcTemplate jdbc, UUID tenantId) {
        this.jdbc = jdbc;
        this.tenantId = tenantId;
    }

    public UUID customer(String email) {
        UUID id = UUID.randomUUID();
        jdbc.update(
            "INSERT INTO test_customers(tenant_id, id, email) VALUES (?, ?, ?)",
            tenantId, id, email);
        return id;
    }

    public UUID newOrder(UUID customerId, BigDecimal total) {
        UUID id = UUID.randomUUID();
        jdbc.update(
            """
            INSERT INTO test_orders(
                tenant_id, id, customer_id, status, total, created_at
            ) VALUES (?, ?, ?, 'NEW', ?, ?)
            """,
            tenantId, id, customerId, total,
            java.sql.Timestamp.from(Instant.parse("2026-01-02T03:04:05Z")));
        return id;
    }
}
```

Usage in a test:

```java
UUID tenantId = UUID.randomUUID();
OrderFixture fixture = new OrderFixture(jdbc, tenantId);
UUID customerId = fixture.customer("test-" + tenantId + "@example.test");
UUID orderId = fixture.newOrder(customerId, new BigDecimal("125000.00"));

// Call repository/service to read orderId, assert outcome, and clean up testTenantId.
```

The factory keeps valid data creation clean while **each test decides which states it needs**. For constraint or invalid-data tests, craft invalid inputs deliberately and assert SQLSTATE/exceptions; do not make fixtures “auto-fix” inputs in ways that prevent testing violations.

**Never let a fixture helper silently commit its own transaction** if the test expects rollback. Fixtures and actions must share transaction boundaries in rollback-style tests; for HTTP/async or real-commit tests, seed intentionally and clean up by owner scope.

## 15. Parallelism, Re-runs, and Independence Checks

A suite may pass sequentially yet fail when JUnit runs in parallel because tests collide on tables, keys, or external systems. Rules:

1. **Dedicated resources:** each test has independent tenants/schemas/databases or business keys; never share uniquely constrained emails/operation IDs.
2. **Never delete another test's data:** clean by owner, never `TRUNCATE` on shared databases.
3. **Zero order dependency:** test B must never require test A to have created a customer first.
4. **Never let shared caches skew assertions:** key prefixes must include tenant/run IDs with explicit cleanup policies.
5. **Avoid casually shared mutable static fixtures:** concurrent writes make results non-reproducible.
6. **Bound resource usage:** container/DB connection counts must fit CI capacity; higher concurrency does not always speed up suites.

### A useful flakiness check sequence

```text
Run each test alone
  -> Run the whole class repeatedly
  -> Shuffle method/class execution order
  -> Run with bounded parallelism
  -> Re-run on a fresh container/database
  -> Compare leftover rows/queues/cache keys between runs
```

If a test fails **only after running after another test**, suspect shared-state leaks or lingering environment config. If it fails **only in parallel**, inspect cleanup scope, transaction visibility, locks, pools, and async handling. Still, do not blame cleanup prematurely for every flake; timeouts, networking, and clocks must also be investigated.

## 16. Async Tasks and Outbox: SQL Cleanup Can Run Too Early

Suppose a test calls an order-creation service, the transaction commits, and an outbox worker starts publishing events milliseconds later:

```mermaid
sequenceDiagram
    participant T as Test thread
    participant D as Database
    participant W as Outbox worker
    participant Q as Message broker
    T->>D: INSERT order + outbox, COMMIT
    T->>D: Cleanup: DELETE outbox/orders
    W->>D: SELECT outbox or UPDATE processed_at
    W->>Q: Publish event if data was fetched
    Note over T,Q: Worker can hit deleted data or create post-test side effects
```

Execution ordering varies; that is the problem. When tests involve background workers:

- Use **test-dedicated** queues/brokers or namespaces, never production topics.
- Define a **completion** criterion for processing (e.g. event acked or marked processed).
- Wait for **a condition with timeout**, never `Thread.sleep(500)` since CI runners and networks vary in latency.
- When possible, **stop/quiesce workers before cleanup**, then delete owner-scoped state.
- Separate sent events from DB rows: deleting an outbox row does not unpublish an already-sent event.
- On retries, use stable operation/event IDs to verify **idempotency** and avoid duplicate processing.

With a waiting library like Awaitility, a test pattern:

```java
// Pseudocode with Awaitility inside an isolated test queue environment.
await().atMost(java.time.Duration.ofSeconds(10))
       .untilAsserted(() ->
           assertThat(outboxRepository.isProcessed(eventId)).isTrue());

// Once confirmed the worker has no remaining test operations,
// clean up by tenant/event ID or destroy disposable resources.
```

Never treat sleeping a fixed duration as proof an event finished. If workers may retry past timeouts, stop workers/reroute resources before cleanup, or destroy the entire test namespace/DB.

## 17. Caches, Search Indexes, and Object Storage Also Have Fixture Lifecycles

One order update can touch multiple systems:

| System | Test Fixture/State | Appropriate Cleanup |
| --- | --- | --- |
| PostgreSQL | `test_orders`, outbox | Rollback, owner-scoped DELETE, or destroy DB |
| Redis | Cache key `orders:{tenant}:{orderId}` | Delete exact test namespace, fallback TTL |
| Search engine | Indexed documents and async refresh | Suite-dedicated index or delete by run ID, wait for completion |
| Object storage | Fake invoice files | Dedicated test bucket/prefix, delete by owner after workers stop |
| Message broker | Topics/queues, consumer groups, offsets | Dedicated topics/groups or controlled test reset mechanisms |
| Email/payment sandbox | Fake outbound messages/charges list | Isolated sandbox, verify IDs, reset per provider support |

**Never run Redis `FLUSHALL` or wipe entire buckets** when other users/tests share them. Namespace keys with run IDs or tenants and clean only your own resources. On a shared search index, async refresh lag can cause reads to miss updates even after SQL committed.

For core business tests, **fakes/stubs** can isolate external dependencies, leaving real multi-system integration for a separately managed end-to-end suite. The goal is not simulating every mechanism at once, but preventing repository tests from causing real side effects outside the target boundary.

## 18. Connection Pools, Session State, and Transaction Boundaries

DataSource pools reuse connections. One test may alter `search_path`, timezone, isolation level, or session settings without resetting. The next test borrowing that connection might query the wrong schema, get different plans, or read another tenant's data.

PostgreSQL example:

```sql
-- Inside a specific test transaction:
BEGIN;
SET LOCAL search_path TO test_schema, public;
-- Test SQL statements...
ROLLBACK;
```

`SET LOCAL` applies only to the current transaction, unlike session-scoped `SET search_path`. Using `SET LOCAL` where suitable reduces state leakage, provided connections and transactions are genuinely scoped.

Rules:

- Never share one `Connection` across threads; close with try-with-resources or proper framework management.
- If a test mutates session-level isolation/autocommit/read-only/schema, **restore settings** or verify the pool resets them per contract.
- Never hold transactions open across long network/async waits; they hold locks and affect other tests.
- With separate schemas, verify all migrations/ORM/SQL target the right schema; never assume one connection's `search_path` carries across pooled connections.
- Monitor active/idle/waiting connections and detect leaks across repeated suite runs.

Tests passing due to shared stale persistence contexts/caches can hide SQL bugs. When verifying commits/rollbacks/visibility, create **deliberately independent** observer connections/transactions.

## 19. Testing Constraints and Invalid Data Without Dirtying the Database

Some tests **must intentionally submit invalid data** to verify DB protections:

```sql
-- Run in a dedicated test transaction and roll back.
BEGIN;

-- Violates test_orders CHECK total >= 0.
INSERT INTO test_orders(
    tenant_id, id, customer_id, status, total, created_at
) VALUES (
    '11111111-1111-1111-1111-111111111111',
    '44444444-4444-4444-4444-444444444444',
    '22222222-2222-2222-2222-222222222222',
    'NEW', -1.00, '2026-01-02T03:04:05Z'::timestamptz
);

-- PostgreSQL rejects INSERT with CHECK violation (SQLSTATE 23514).
-- Transaction is now in failed state; client must ROLLBACK.
ROLLBACK;
```

In regular psql/scripts, behavior after an error depends on client abort settings and transaction rules. In DB semantics, the PostgreSQL transaction is aborted and must roll back before reusing the connection for a new transaction.

A JDBC integration test should assert:

- SQLSTATE `23514` for `CHECK`, `23503` for `FOREIGN KEY`, `23505` for `UNIQUE`, or `23502` for `NOT NULL` per constraint under test.
- Failed transactions **do not commit** prior operations.
- Connections are rolled back/closed or cleaned by the framework before the next test runs.
- Zero invalid rows remain after the test.

Never “clean up” by dropping constraints or disabling foreign keys just to make a bad fixture pass; doing so stops testing real production behavior.

## 20. When Must You Test Real Commits Instead of Relying on Rollbacks?

Situations requiring observation of **committed** outcomes:

1. Unique constraints and conflicts across two independent transactions.
2. Serialization failures/deadlocks and retry logic.
3. Outbox/event listeners running `AFTER_COMMIT`.
4. A reader on another connection observing data under a specific isolation level.
5. REST API/servers and consumers running in separate transactions.
6. Migrations containing DDL that cannot run inside test transactions.
7. Idempotency tests where clients resend the same operation ID after a successful commit.

Two-connection execution schedule example:

```text
Connection A: BEGIN
Connection B: BEGIN
A: INSERT same business key K
B: INSERT same business key K (may wait on lock/constraint)
A: COMMIT
B: receives UNIQUE error or conflict outcome per written SQL
=> Assert only one operation committed; clean up K in test DB.
```

Creating two objects inside **the same test transaction** cannot prove how the DB handles contention between two transactions. Use barriers/latches to control the schedule, timeouts to avoid hangs, and dedicated transaction rollbacks/cleanup.

When testing real commits, **do not expect test `@Transactional` to roll back all side effects**. Use isolated tenants/databases, owner-scoped cleanup, or disposable environments to keep subsequent runs clean.

## 21. Proving Test Independence with Postconditions

A test asserting only “API returned 201” does not prove data was cleaned up. For owner-ID tests, assert remaining row counts:

```sql
SELECT COUNT(*) FROM test_order_outbox WHERE tenant_id = :tenant_id;
SELECT COUNT(*) FROM test_orders WHERE tenant_id = :tenant_id;
SELECT COUNT(*) FROM test_customers WHERE tenant_id = :tenant_id;
```

Here `:tenant_id` denotes a named SQL tool bind parameter; JDBC `PreparedStatement` uses `?`. Never interpolate input strings into SQL text. Verification queries must execute **after cleanup transactions commit** and when no workers are allowed to write new data for that test.

If tests roll back and fixtures exist only inside an uncommitted transaction, verify on a separate connection that test rows **do not appear post-rollback**, rather than querying inside the transaction before it rolls back.

A consolidated suite criterion:

```text
Each method:
  - knows its fixture's tenant/run ID
  - asserts correct post-action data
  - rolls back/cleans up or disposes environment
  - leaves no workers/events running on old namespace

End of suite:
  - connection/transaction leaks = 0
  - zero orphaned test resources within managed scope
  - re-running suite in same environment per contract PASSES
  - shuffled order / parallel runs in supported configs PASS
```

You do not need to scan every cluster table after every single method; match verification depth to risk. However, historically flaky tests or multi-system tests deserve explicit post-checks.

## 22. When Cleanup Fails: Fail Loudly, Never Mask Test Failures

An `@AfterEach` can throw when the DB is down or an outbox worker holds a lock. In that situation:

- **Never mark the whole test pass** while merely logging cleanup failed.
- Preserve both the primary assertion/behavior failure and the cleanup error; avoid letting cleanup errors hide the original root cause.
- If cleanup is mandatory for safety, flag the run as having **orphaned resources** and prevent subsequent suites from reusing the same namespace.
- Automatic garbage collectors must require explicit **owner IDs**, creation timestamps, and TTLs; never sweep-delete with overly broad wildcards.
- In disposable environments, destroying the container/database/namespace post-run can be safer than trying to repair a shared DB left in an unknown state.

If the JVM is killed and teardown never runs, test resources remain behind. Therefore **run IDs + TTL/controlled garbage collection** and disposable resources act as real safeguards, rather than trusting `finally` alone.

Never include credentials or customer data in test failure messages. Retain correlation IDs, SQLSTATEs, constraint names, environment names, and timestamps for debugging.

## 23. Choosing Infrastructure and Test Cost Deliberately

| Test Type | Typically Appropriate Infrastructure | Cleanup/Isolation Level |
| --- | --- | --- |
| Pure domain unit tests | No DB | Fresh objects per test |
| Repository mapping/constraints | PostgreSQL Testcontainers or real test DB | Rollback per method or dedicated DB |
| Service transaction integration | Real PostgreSQL and test services | Proper transactions, clean committed data if `REQUIRES_NEW` |
| HTTP/API end-to-end | App + DB + test dependencies | Dedicated namespace/container, never rely on test rollback |
| Async/outbox/messaging | DB + sandbox broker | Correlation IDs, conditional waits, drain/stop workers, multi-system cleanup |
| Migration/backup/restore | Fresh DB at exact version/schema | Disposable DB/cluster, never reuse state |
| Load/performance | Large seeded data, production-like env | Versioned seed, reset between benchmark runs, load isolation |

A fast yet flaky suite wastes more time than a few seconds spinning up a PostgreSQL container. Conversely, launching a fresh container for **every domain unit test** is wasteful. Pick the right tier, measure setup/cleanup times, and optimize only with measurements.

**Never use a production DB as a test database**, even “just inserting rows with a test prefix”. A misconfigured connection or an unfiltered cleanup can destroy live data. Protect with config guards, restricted credentials, network isolation, and pre-execution environment checks.

## 24. Practical Rollout Process for a Java Team

**Step 1 — Classify tests.** Tag rollback-only tests, real-commit tests, HTTP tests, async tests, and migration tests. Define which resources each test is allowed to own.

**Step 2 — Standardize provisioning.** Use Testcontainers or dedicated test DBs, run exact-version migrations, and prevent Java DataSources from ever targeting production. Provision dedicated schemas/databases/tenants for parallel runs.

**Step 3 — Standardize fixtures.** Use small builders/SQL seeds, meaningful names/IDs, fixed Clocks, and deterministic temporal values. Never rely on leftover data.

**Step 4 — Choose cleanup.** Rollback for single-transaction synchronous code; owner-scoped DELETE for real commits in shared DBs; TRUNCATE only in exclusive DBs; disposable environments for strong isolation.

**Step 5 — Cover out-of-DB state.** Redis, outbox, queues, object stores, and schedulers must use test namespaces and explicit teardown/destruction.

**Step 6 — Add post-checks.** Assert data, row counts, remaining resources, and zero leaked state. For concurrency tests, inspect committed counts rather than exceptions alone.

**Step 7 — Verify independence.** Run suites repeatedly, shuffle execution order, test bounded parallelism, and re-run on clean environments.

**Step 8 — Observe and refine.** Track setup/cleanup durations, failed teardowns, connection leaks, flaky retries, and orphaned resources. Fix root causes rather than arbitrarily bumping timeouts.

## 25. Common Mistakes

1. **“Test has `@Transactional`, so every change rolls back.”** False for HTTP server threads, `REQUIRES_NEW`, consumers, and external systems.
2. **“Each class has a Testcontainer so each method gets a fresh DB.”** `@Container static` shares one container across methods in the class.
3. **“`TRUNCATE ... CASCADE` is fast and safe in a shared DB.”** It can wipe other tests' tables/rows and takes heavy locks.
4. **“Using unique tenant IDs is enough; no need for WHERE clauses.”** An unscoped query still reads other tenants' rows.
5. **“Deleting outbox rows means the event was never sent.”** The event may already have reached the broker or consumer.
6. **“Add a 1-second sleep so workers definitely finish.”** Timings shift with load and machines; wait on conditions with timeouts.
7. **“Passing once is enough.”** State leaks surface on second runs, reordered runs, or parallel execution.
8. **“Resetting sequences is always mandatory.”** Tests should avoid depending on absolute auto-generated IDs; reset only when owning the DB.
9. **“One giant SQL seed file makes tests realistic.”** Non-minimal seeds obscure test intent and couple unrelated tests.
10. **“H2 is enough to verify PostgreSQL constraints/isolation.”** DBMSs differ in syntax, locking, and transactions.
11. **“Deleting with `DELETE` needs no ordering.”** Foreign keys block deleting parents before children.
12. **“Failed cleanup only needs a warning log.”** Leftover state breaks subsequent runs; signal failure explicitly.
13. **“`setReadOnly(true)` safely protects production DBs.”** JDBC read-only never replaces network/credential/endpoint isolation.
14. **“Test schema only needs to look roughly like prod.”** Differing migrations/constraints/column types hide production bugs.
15. **“Post-restore tests should run all real jobs.”** Can send duplicate emails/payments; disable external side effects.

## 26. Self-Check Exercises

**Question 1.** A repository test inserts a customer with a fixed email. The second run fails with a unique constraint error. Name two ways to make the test repeatable.

**Question 2.** A Spring test uses `@Transactional`, yet calls an HTTP endpoint running on another server thread that commits. Why does test rollback fail to remove the order?

**Question 3.** Two tests run in parallel against the same database, each using its own tenant. One executes `TRUNCATE test_orders CASCADE`. Is this safe?

**Question 4.** Why clean `test_order_outbox` before `test_orders`, and then `test_customers` when not using cascades?

**Question 5.** In an integration test verifying PostgreSQL `CHECK`, should we drop the constraint in the test fixture to insert a negative row and expect the service to catch it?

**Question 6.** `@Container static PostgreSQLContainer` is declared in a class with 12 methods. Are there 12 independent databases?

**Question 7.** A test creates an order and waits for a worker event. `Thread.sleep(200)` causes flaky pass/fail results. How should this be replaced?

**Question 8.** A test fixture uses `Instant.now()`, the server and CI run in different timezones, and date assertions occasionally fail. What must be controlled?

**Question 9.** A test publishes an event and then deletes SQL rows. The broker still holds the message. What kind of state is this and what cleanup is missing?

**Question 10.** To test two transactions racing on the same unique key, is running two INSERTs inside the same test transaction sufficient?

**Question 11.** With Testcontainers, a cached Spring Context across classes retains a datasource pointing to a stopped container. What problem is this?

**Question 12.** A test creates a fresh tenant yet queries `SELECT COUNT(*) FROM test_orders` without filtering tenant. Why might assertions fluctuate in parallel runs?

**Question 13.** A test suite re-runs after the previous run crashed the JVM; `@AfterEach` never executed, leaving rows in the shared DB. Which strategy avoids relying on the old process's cleanup?

**Question 14.** A fixture seeds 50 extra orders even though the test only checks zero orders. Why do “broad” fixtures hurt readability and performance?

**Question 15.** Cleaning the database with `TRUNCATE` instead of `DELETE` in a test checking an `ON DELETE` trigger. Why does the test stop reflecting the behavior under test?

**Question 16.** A test reports PASS yet `@AfterEach` failed to delete outbox rows due to DB timeout. Should we accept PASS and let the next test deal with it?

**Suggested answers:**

1. Use per-test rollback if all work shares one transaction; or use unique tenant/IDs with owner-scoped DELETE, or a disposable database.
2. The HTTP handler commits on its own transaction/connection; test rollback cannot undo commits made on the server.
3. **No.** TRUNCATE wipes other tests' data even with separate tenants; use only on exclusive DBs.
4. Foreign keys: outbox depends on orders, orders depend on customers; deleting parent before child is rejected by the DB.
5. **No.** Keep real constraints and assert DB/transaction errors using intentionally invalid data in a test environment.
6. **No.** Static containers are normally shared across methods in the class; cleanup or separate isolation is still needed.
7. Wait for the actual condition (event processed/received) with a timeout, keeping worker and broker inside the test namespace.
8. Inject a fixed Clock and explicit timezone, standardizing whether timestamps come from Java or DB rather than host clocks.
9. Out-of-database state; use dedicated queues/topics/groups, wait for completion, quiesce workers, and clean up or dispose.
10. **No.** Two independent transactions/connections and a controlled concurrent schedule are required.
11. Lifecycle mismatch between Spring context/pool and container; configure matching lifecycles and avoid stale datasources.
12. The test counts other tenants' orders; outcomes depend on concurrent tests and commit timings.
13. Disposable database/schema/container per run, or run-ID namespaces with TTL/safe garbage collection.
14. Unrelated data introduces hidden state dependencies, slows runs, and breaks tests when factories change.
15. PostgreSQL TRUNCATE does not fire row-level ON DELETE triggers like DELETE; execute the exact business operation under test.
16. **No.** Teardown is part of the isolation contract; fail loudly and isolate the namespace/resources before the next run.

## Conclusion

**Managing test data** is more than inserting a few rows before a test and deleting them afterward. It is designing a **state lifecycle**: provisioning the right environment, seeding minimal fixtures, defining ownership, picking matching transaction/rollback or cleanup strategies, controlling out-of-database resources, and verifying zero leakage after completion.

In **DATA_PERSISTENCE_FUNDAMENTALS**, a trustworthy Java suite tests the exact persistence mechanisms production relies upon — **constraints, isolation, commits, migrations, foreign keys, and tenant-scoped queries** — while avoiding reliance on historical leftovers or test ordering. Use rollbacks where their scope is clear, owner-scoped DELETE or disposable databases for real commits, Testcontainers when PostgreSQL compatibility matters, and post-checks for async/cache/queue state. Only when tests **repeat independently, run safely within designed parallelism limits, and clean up what they own** does green output serve as reliable evidence of persistence quality.
