# Database Isolation Under Parallel Execution

An Inventory `@ApplicationModuleTest` always passes when run alone: the fixture seeds a SKU with stock `5`, the test reserves `2`, and then asserts `3` remain. Yet when CI enables running multiple test classes concurrently, the test sometimes cannot find the SKU, sometimes hits a `duplicate key` error, or observes `1` remaining. Another test uses `@Sql("DELETE FROM inventory_stock")` to “start clean” and accidentally wipes fixtures belonging to a test running on another thread.

The root cause is not necessarily Inventory's logic. **Multiple tests are contending over the same database state** while each assumes exclusive ownership. Test A's rollback does not clean up rows committed by transaction B; a JUnit `@ResourceLock` does not stop another CI job from connecting to the same database; and `@ApplicationModuleTest` controls Spring bean/module scope without **automatically creating a separate database**.

The lesson **“Database Isolation Under Parallel Execution”** belongs to the **Database testing** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. Within the broader goal of mastering Spring Modulith boundary verification via `ApplicationModules`, `@ApplicationModuleTest`, event testing, database testing, and integration testing, we will design database isolation policies for parallel runs, demonstrate them with PostgreSQL/Testcontainers, protect invariants through independent transactions, and establish flake-free CI quality gates.

> **Root rule:** Every test must know precisely **which data it owns, who else can touch that data, when operations commit, and what mechanism cleans up changes**. Neither “we use rollback” nor “we use containers” answers all four questions on its own.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **parallelism across test methods, test classes, processes/JVMs, forks, module tests, and CI jobs**.
2. Identify three failure classes: **data collisions**, **transaction visibility**, and **shared infrastructure side effects**.
3. Compare six strategies: test rollback, sequential DB resets, per-test IDs/namespaces, per-class/job schemas, per-class/job databases, and dedicated containers.
4. Design repeatable fixtures and cleanup that never delete data currently used by another test.
5. Apply `@Execution`, `@ResourceLock`, JUnit settings, Testcontainers, and Spring context caching within their actual enforcement scopes.
6. Run genuine concurrency tests with **two independent transactions**, committed fixtures, and PostgreSQL matching the production engine.
7. Isolate state produced by event listeners, `REQUIRES_NEW`, async workers, and the Event Publication Registry.
8. Combine `ApplicationModules.verify()`, module/database tests, and CI quality gates to block bad dependencies and regressions.

## 2. “Running in Parallel” Has at Least Five Layers

Whenever two tests “run at the same time,” clarify the scope. A locking/isolation mechanism valid at a lower layer **does not automatically extend** upward.

| Layer | Example | Potentially shared resources |
| --- | --- | --- |
| **Test method** | Two `@Test` methods in the same class running concurrently | Spring context, datasource, schema, fixtures, static fields |
| **Test class** | `InventoryTests` and `OrderingTests` in the same JVM | Spring context cache, connection pool, singleton container, database |
| **Test worker/JVM/fork** | Maven Surefire forks or Gradle `maxParallelForks` | Out-of-process databases, Docker daemon, brokers |
| **CI job/shard** | Two jobs on the same branch or two PRs | Shared test database, schemas, queues, Redis, external sandboxes |
| **Async app threads** | `@Async`, event listeners, schedulers | Same schema, yet independent transactions/connections |

Two distinct concepts are frequently confused:

- **Parallel test execution:** many independent tests run concurrently without **affecting each other**.
- **Concurrency testing:** a single test intentionally spawns competing transactions on **the same business record** to verify locking, atomic updates, and invariants.

For parallel execution, we want **isolation** of state. For concurrency testing, we intentionally **share one SKU/seat** among workers, yet **strictly inside one controlled scenario**. Failing to separate these goals yields suites that are either too sequential to catch races or too shared to avoid random flakes.

### 2.1. Diagnostic Questions Before Configuring Parallelism

1. How many **processes/JVMs** execute tests concurrently?
2. Do tests share **the same JDBC URL, database name, and schema**?
3. Do tests reuse **identical fixture identifier keys**?
4. Does any test execute whole-table `DELETE`/`TRUNCATE` statements?
5. Is any data committed outside test-managed transactions?
6. Can event consumers or schedulers keep running after a test method returns?

Never enable `parallel=true` and try to patch red tests with `Thread.sleep(...)`. Establish a **data and infrastructure ownership** policy first.

## 3. Three Failure Modes That Make Parallel Tests Unreliable

### 3.1. Data Collision

Two tests both seed:

```sql
INSERT INTO inventory_stock(sku, available)
VALUES ('SKU-A', 5);
```

If one test committed the row, the other hits a primary-key violation. If both run `DELETE` before seeding, they can wipe each other's rows mid-flight.

```mermaid
sequenceDiagram
    participant A as Test A
    participant DB as PostgreSQL
    participant B as Test B
    A->>DB: DELETE inventory_stock
    A->>DB: INSERT SKU-A (available=5)
    B->>DB: DELETE inventory_stock
    B->>DB: INSERT SKU-A (available=5)
    A->>DB: SELECT SKU-A
    Note over A,DB: Result depends on interleaving and transactions
```

This diagram illustrates an interleaving when SQL statements **commit** or execute in transactions able to observe each other's effects. Database locks may cause one operation to block or fail, which still does not make the test correct: outcomes depend on scheduling rather than solely on each test's inputs.

### 3.2. Transaction Visibility

Test A opens `@Transactional`, seeds a SKU, and **has not committed**. Another thread invokes the service and cannot see the SKU because it runs on a separate transaction/connection under isolation rules. The test falsely concludes “the service failed to find the item.”

Conversely, Test A uses `@SqlConfig(transactionMode = ISOLATED)` to commit its seed. Test B can now see that fixture and accidentally consume it.

**Two opposite failure modes:**

- Data is **uncommitted so another thread cannot see it**.
- Data is **committed so another test can see or mutate it**.

An isolation strategy must control both.

### 3.3. Shared Infrastructure Side Effects

An Inventory test emits `StockReserved`; an asynchronous Fulfillment listener creates a `picking_task`. Even if Inventory's test transaction rolls back, the listener may have committed in its own transaction depending on phase/configuration. Subsequent tests encounter stale picking tasks or unique constraint violations.

Even sneakier shared resources include:

- Event publication registries.
- Queues/message brokers and shared subscription names.
- Redis/caches with hardcoded keys.
- Local filesystems or object storage.
- Fake clocks/static singletons/stateful probe beans.
- Background scheduled jobs inside the Spring context.

**Database isolation is only one layer.** For event-driven integration tests, evaluate cross-resource side effects by asking “which scenario owns this state?”.

## 4. Test Transaction Rollback: Useful Under Clear Conditions

Spring Test opens a test-managed transaction for `@Transactional` methods and rolls back by default on completion:

```java
@ApplicationModuleTest
@Transactional
class InventoryRepositoryModuleTests {

    @Test
    void reservesStockInsideTestTransaction() {
        // When sharing the same transaction manager and REQUIRED propagation,
        // qualifying changes roll back after the test.
    }
}
```

Rollback cleans up changes created by the test **inside the same physical transaction**. It does not undo:

- Committed `REQUIRES_NEW` transactions.
- Transactions opened on `@Async` threads, schedulers, or separate event consumers.
- HTTP requests handled on server threads in `RANDOM_PORT` tests.
- Dispatched messages/emails or out-of-DB cache writes.
- Fixture rows committed via `@SqlConfig(ISOLATED)`.
- PostgreSQL sequence increments from `nextval()` (sequences do not roll back like table rows).

### 4.1. Rollback Is Not a Distributed Lock

If two tests write to the same table in separate transactions, PostgreSQL enforces **engine-level locking and isolation**. End-of-test rollback does not make those two tests independent regarding locks and data:

- Transactions can block waiting on each other.
- Deadlocks or timeouts can occur.
- Both can contend on the same unique keys.
- Serialization/phantom failures can arise depending on isolation level.

Never treat a `@Transactional` test passing in isolation as proof that parallel execution is safe.

### 4.2. Test Transactions Can Also Mask Real Commits

A `@Transactional(REQUIRED)` service normally joins an existing test transaction. When the method returns, the DB has not necessarily committed yet, and `AFTER_COMMIT` listeners have not run. Hence:

| Goal | Safe to wrap the test in an enclosing transaction? |
| --- | --- |
| Simple repository CRUD test with auto-rolled-back fixtures | **Yes**, if all operations join the transaction |
| Testing that a service commits itself and catches commit errors | **Avoid** |
| Testing `AFTER_COMMIT` events or async listeners | **Avoid**, unless committing `TestTransaction` explicitly |
| Testing two worker threads contending on one row | **Avoid**, fixtures must commit beforehand |
| Testing schema resets or migration versions | **No**, manage schemas/databases separately |

### 4.3. `@DirtiesContext` Is Not a Database Reset

`@DirtiesContext` tells Spring Test to evict the cached context within its configured scope. It may spin up a fresh `ApplicationContext`, yet does not wipe committed rows inside a persistent PostgreSQL container or external database. Using it to “fix flakiness” slows tests down without addressing the root cause.

## 5. Isolation Strategies: Choose by Risk Scope

| Strategy | Typical protection scope | Pros | Limitations |
| --- | --- | --- | --- |
| **Test-managed rollback** | Operations inside the same test transaction | Fast, minimal cleanup SQL | Does not cover other transactions/side effects |
| **Reset + sequential run** | One test group sharing a schema | Simple, easy to debug | Limits parallelism; does not lock other jobs/processes |
| **Key-partitioned data** | Rows/keys belonging to a scenario | Shares one DB, saves containers | Queries/cleanup must strictly honor namespaces |
| **Schema per class/job** | Same table names inside dedicated schemas | Shares one PostgreSQL server while separating most SQL state | Requires proper search path, Flyway, ORM, and registry config |
| **Database per class/job** | Independent DB state and history | Strong isolation for migrations/commits | DB/connection provisioning and admin overhead |
| **Container per suite/class** | Independent engine + DB process | Very strong, near-production, easy reset | Startup/RAM/CPU overhead; manage context cache/lifecycle |

No single choice fits an entire suite. **Partition tests by risk**: pure unit tests run freely in parallel; pure rollback module tests can share a controlled DB; commit, event, migration, and concurrency tests use dedicated schemas, databases, or containers.

### 5.1. Choosing by Test Category

| Test category | Default recommendation | When to raise isolation |
| --- | --- | --- |
| Pure unit tests without DB | Run in parallel | When touching mutable static state |
| Repository slice tests | Transaction rollback + tiny fixtures | When explicit commits or SQL locks exist |
| `@ApplicationModuleTest` with JPA | Partitioned fixtures; separate commit tests | When listeners/schedulers touch the same tables |
| Migration version tests | Fresh database/schema, no rollback tricks | When testing multiple upgrade paths concurrently |
| Concurrency tests | Isolated scenario DB, multiple transactions inside scenario | When other suites use identical business keys |
| Event publication/consumers | Isolated DB and event state | When brokers/caches/registries are shared |
| `RANDOM_PORT` HTTP integration | Dedicated DB/schema, clean up committed data | Because test-level rollback misses server threads |

### 5.2. Isolation Escalation Rule

If a test performs **whole-table resets**, you cannot let other tests write to the same table concurrently and expect deterministic state. Either switch to **namespace-scoped resets** honored by every query, allocate a **dedicated schema/database**, or serialize that group cleanly.

Changing execution mode must rest on **technical reasoning**, never “it's slower, yet fails less.”

## 6. Domain Example: Inventory, Ordering, and Fulfillment

Consider a modular monolith with:

```text
com/example/shop/
├── ShopApplication.java
├── inventory/
│   ├── reservations/
│   │   ├── package-info.java
│   │   ├── InventoryReservations.java
│   │   ├── ReserveStock.java
│   │   └── ReservationReceipt.java
│   ├── events/
│   │   ├── package-info.java
│   │   └── StockReserved.java
│   └── internal/
│       ├── StockReservationService.java
│       ├── persistence/
│       │   ├── StockRow.java
│       │   ├── StockRepository.java
│       │   ├── ReservationRow.java
│       │   └── ReservationRepository.java
│       └── ReservationExpiryJob.java
├── ordering/
│   ├── package-info.java
│   └── internal/PlaceOrderService.java
└── fulfillment/
    ├── package-info.java
    └── internal/StockReservedListener.java
```

Inventory invariants:

- `available >= 0`.
- When reserving `q` units, at most one transaction succeeds if remaining stock cannot cover both.
- Each `requestId` obeys the idempotency contract; never create two business reservations for one request.
- If inserting the reservation fails, decrementing stock must roll back in the same transaction.

Ordering **must not** inject Inventory's internal repositories. Fulfillment consumes public events and owns its `picking_task` table.

```mermaid
flowchart LR
    O["ordering"] -->|"ReserveStock"| A["inventory::reservations"]
    A --> I["inventory internal"]
    I --> D[("inventory_stock<br/>stock_reservation")]
    I -.->|"publish StockReserved"| E["inventory::events"]
    F["fulfillment"] -->|"event type"| E
    F --> P[("picking_task")]
    T1["Inventory Test A"] --> D
    T2["Inventory Test B"] --> D
```

The two test paths A and B converging on the same DB mark the contention point. Both tests can bootstrap Inventory independently yet **still share data if pointed at the same datasource and schema**.

### 6.1. Minimal PostgreSQL Schema

```sql
CREATE TABLE inventory_stock (
    sku VARCHAR(80) PRIMARY KEY,
    available INTEGER NOT NULL,
    CONSTRAINT ck_inventory_nonnegative CHECK (available >= 0)
);

CREATE TABLE stock_reservation (
    reservation_id UUID PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    sku VARCHAR(80) NOT NULL
        REFERENCES inventory_stock(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('ACTIVE', 'RELEASED'))
);

CREATE TABLE picking_task (
    task_id UUID PRIMARY KEY,
    reservation_id UUID NOT NULL UNIQUE,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL
);
```

This is **learning DDL**. In a real project, schemas should come from production Flyway/Liquibase migrations rather than copying a separate test DDL file and letting it drift. Logically, `picking_task` belongs to Fulfillment even when sharing PostgreSQL.

### 6.2. Public API

```java
// inventory/reservations/package-info.java
@org.springframework.modulith.NamedInterface("reservations")
package com.example.shop.inventory.reservations;
```

```java
// inventory/reservations/ReserveStock.java
package com.example.shop.inventory.reservations;

import java.util.UUID;

public record ReserveStock(String sku, int quantity, UUID requestId) {
    public ReserveStock {
        if (sku == null || sku.isBlank() ||
            quantity <= 0 || requestId == null) {
            throw new IllegalArgumentException("Invalid reservation command");
        }
    }
}
```

```java
// inventory/reservations/ReservationReceipt.java
package com.example.shop.inventory.reservations;

import java.util.UUID;

public record ReservationReceipt(UUID reservationId) {}
```

```java
// inventory/reservations/InventoryReservations.java
package com.example.shop.inventory.reservations;

public interface InventoryReservations {
    ReservationReceipt reserve(ReserveStock command);
}
```

Inventory's implementation must update stock safely, persist the reservation in the same datasource transaction, and publish events per contract. These records/interfaces are **API samples**, not a full implementation covering release, expiration, or idempotent replay.

## 7. Test Fixtures: Scoping Data Ownership to One Scenario

A prerequisite for parallel tests is that **no test ever accidentally touches another test's rows**.

### 7.1. Anti-Pattern: Hardcoded IDs + Whole-Table Deletes

```sql
DELETE FROM stock_reservation;
DELETE FROM inventory_stock;

INSERT INTO inventory_stock(sku, available)
VALUES ('SKU-TEST', 5);
```

This script is valid **only** when the database/schema belongs exclusively to a sequential suite or is reset per locked scenario. If multiple test classes run it concurrently against the same DB, they wipe each other's fixtures.

### 7.2. Creating Meaningful Test Namespaces

For example, Test A uses:

```text
SKU = TEST_A_71FD_SKU
requestId = 11111111-1111-4111-8111-111111111111
```

Test B uses:

```text
SKU = TEST_B_34A2_SKU
requestId = 22222222-2222-4222-8222-222222222222
```

**Distinct** deterministic values keep tests readable and repeatable on a clean DB. When multiple CI jobs share a database, per-class hardcoded keys **still collide across jobs**; incorporate `runId/shardId` or allocate separate databases/schemas.

A test helper can generate keys:

```java
String runKey = UUID.randomUUID().toString().replace("-", "")
    .substring(0, 10);
String sku = "test_" + runKey + "_sku";
UUID requestId = UUID.randomUUID();
```

Randomness here **partitions identifiers**, never stock quantities or expected assertions. Assertions must stay **deterministic** for `available = 5`, `reserve = 2`.

### 7.3. Scoped Fixture Builder

```java
final class InventoryFixture {

    private final JdbcTemplate jdbc;
    private final String namespace;

    InventoryFixture(JdbcTemplate jdbc, String namespace) {
        this.jdbc = jdbc;
        this.namespace = namespace;
    }

    String seedStock(int available) {
        String sku = "test_" + namespace + "_sku";
        jdbc.update(
            "INSERT INTO inventory_stock(sku, available) VALUES (?, ?)",
            sku, available
        );
        return sku;
    }
}
```

When using this helper, `namespace` must be valid and unique across the shared database. The helper only seeds **Inventory-owned tables inside test infrastructure**—never import it from Ordering production code as an internal shortcut.

### 7.4. Scoped Cleanup

```java
void cleanupSku(JdbcTemplate jdbc, String sku) {
    jdbc.update("DELETE FROM stock_reservation WHERE sku = ?", sku);
    jdbc.update("DELETE FROM inventory_stock WHERE sku = ?", sku);
}
```

Delete child tables before parent tables to satisfy foreign keys. This still falls short if listeners created related `picking_task` rows: clean up consumer rows by `reservationId` as well, **or** isolate the database/schema cleanly so everything resets together. Never run blanket `DELETE FROM picking_task` while another test uses the same table.

**Unique identifiers reduce collisions, yet remain safe only if every query, cleanup, and event check honors the namespace.** A stray `SELECT count(*) FROM stock_reservation` without a scenario filter will count another test's rows and produce false assertions.

## 8. `@Sql` and Transaction Modes in Parallel Runs

In Spring Test, `@Sql` can seed data before tests:

```java
@Sql(
    scripts = "/fixtures/inventory/seed-stock.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
```

When a test has a test-managed transaction, the script typically joins that transaction if an active transaction manager exists. For a concurrency test where worker threads **must see committed fixtures**, a script confined to the JUnit thread's uncommitted transaction is insufficient.

### 8.1. Independent Committing Seeds

```java
@Sql(
    scripts = "/fixtures/inventory/seed-stock.sql",
    config = @SqlConfig(
        transactionMode = SqlConfig.TransactionMode.ISOLATED
    ),
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
```

`ISOLATED` runs the SQL in its own transaction and commits immediately when configured with a transaction manager. However, **test rollback does not erase committed fixtures**. Supply separate cleanup or a dedicated database/schema.

### 8.2. Scope Cleanup by Namespace, Not Just Ordering

Suppose `seed-stock.sql` uses a hardcoded SKU. Even with cleanup in `AFTER_TEST_METHOD`, another concurrent test can collide **before** cleanup executes. Thus “we clean up after the test” does not mean “safe when two tests overlap.”

For parallel runs, scripts must touch only owned rows:

```sql
DELETE FROM stock_reservation WHERE sku = 'TEST_A_71FD_SKU';
DELETE FROM inventory_stock WHERE sku = 'TEST_A_71FD_SKU';
```

At the CI-job level, SKUs must also be partitioned per job or run in separate databases. Copying one script with a hardcoded SKU across parallel jobs on the same DB will still collide.

### 8.3. Do Not Mix Uncontrolled Seed Sources

A test mixing `@Sql`, `@BeforeEach` JDBC inserts, and repository builders for the same SKU quickly obscures its preconditions. Pick one primary seeding mechanism per scenario type; if combining, document clearly which component owns which records.

## 9. JUnit 5 Parallel Execution and Lock Scopes

JUnit Jupiter supports configurable parallel execution across test methods and classes. Example `src/test/resources/junit-platform.properties`:

```properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.mode.classes.default=concurrent
```

This is an **illustrative configuration** demonstrating concurrency levels—not a recommendation to flip both flags globally on every suite immediately. Group tests and isolate resources before enabling wide parallelism.

### 9.1. `@Execution(SAME_THREAD)` for a Group of Tests

```java
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;

@Execution(ExecutionMode.SAME_THREAD)
class InventorySequentialTests {
    // Test methods inside this class do not run concurrently
    // under JUnit Jupiter's execution mode.
}
```

This **does not automatically prevent** another class using the same database from running concurrently with this class. Nor does it lock another Maven fork or CI job.

### 9.2. `@ResourceLock` When Multiple Test Classes Share a Resource

```java
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

@ResourceLock(
    value = "inventory-shared-db",
    mode = ResourceAccessMode.READ_WRITE
)
class InventoryDatabaseTests {
    // Tests/classes declaring the same lock name coordinate
    // within a single JUnit Jupiter execution engine.
}
```

Every test contending on that resource **must declare the exact same lock name** for this to work. `@ResourceLock` coordinates only within one JUnit engine—it is **not a distributed lock** across multiple JVMs, Maven/Gradle forks, or CI shards.

### 9.3. Difference Between Limiting Parallelism and Isolation

| Mechanism | What it actually guarantees | What it does not guarantee |
| --- | --- | --- |
| `@Execution(SAME_THREAD)` | Scoped test methods run sequentially | Other classes/JVMs not touching the DB |
| `@ResourceLock("db")` | Tests sharing the lock in one engine coordinate access | Other CI jobs/forks/processes |
| `forkCount=1` or `maxParallelForks=1` | Caps test build JVM/fork count | Does not disable method parallelism or other CI jobs |
| Dedicated DB/schema | Isolates table/transaction state per allocation | Does not isolate shared brokers, static state, or external APIs |
| Dedicated container | Isolates that container's engine and DB state | Does not isolate shared external brokers or fix app concurrency bugs |

A safe starting point is **keeping integration tests that do whole-table resets sequential in a dedicated DB**, while running unit tests in parallel. Gradually upgrade integration tests to stronger isolation to unlock more parallelism.

## 10. Spring Test Context Cache Is Not a Database Cache

Spring Test **reuses `ApplicationContext` instances** across tests with matching configurations to save bootstrap time. Cached contexts hold datasource pools, transaction managers, schedulers, listeners, and beans. Yet rows in PostgreSQL live in a **separate** state store.

Watch out for these traps:

- Class A and Class B reuse a context while A committed fixtures that B assumes are clean.
- Class A owns a static `PostgreSQLContainer` that stops per JUnit lifecycle; a cached Spring context still points at the stopped container's datasource URL.
- Two test classes create different containers yet Spring's context cache key fails to differentiate them.
- A test uses `@DirtiesContext` to restart the context while the database still retains old rows.
- Listeners or schedulers inside a cached context stay alive between tests and keep draining leftover messages.

### 10.1. Lifecycle Organization Rules

1. Define an explicit **container scope**: per class, per suite, or singleton across the run.
2. Ensure the Spring context uses a datasource that stays **alive** for the context's entire cached lifetime.
3. Whenever sharing a container, every test must know whether it shares **the same database/schema**.
4. When switching schemas/databases, rebuild datasource/Flyway/JPA config accordingly; a cached context will not swap datasources just because a static field changed.
5. Never rely on `@DirtiesContext` as your primary data-cleanup mechanism.

### 10.2. A Shared Container Can Work Well When Designed Properly

A suite-wide singleton PostgreSQL container cuts startup cost, yet requires one of:

- Dedicated schemas/databases per test group for safe parallelism.
- Strict data namespacing.
- Sequential execution with explicit resets for groups sharing a schema.

**Sharing an engine** can be a valid performance optimization; **uncontrolled data sharing** causes flakiness.

## 11. Testcontainers: Distinguishing Container Scope from Database Scope

Testcontainers runs real PostgreSQL in an ephemeral environment, yet **never isolates individual test methods automatically** if all methods hit the same container and schema.

### 11.1. A Module Test with Class-Scoped Container

```java
package com.example.shop.inventory;

import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest
class InventoryPostgresModuleTests {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    // Add @Test, fixtures, repository/service, and assertions below.
}
```

`@ServiceConnection` is a Spring Boot feature with matching Testcontainers integration (e.g., Spring Boot 3.1+). You need the PostgreSQL driver, Testcontainers PostgreSQL/JUnit Jupiter, Spring Modulith test starter, a container runtime, and migrations/schemas.

Scope breakdown:

- `static @Container` under the JUnit extension typically starts before the test class and stops afterward.
- Every test method in the class hits **the same database** inside that container.
- If JUnit runs methods concurrently, they still collide if fixtures/cleanup share keys.
- When other classes use **separate containers**, physical state separates—yet must align with Spring's context cache lifecycle.
- When multiple classes share **one singleton container**, databases **are not isolated** unless given separate databases, schemas, or namespaces.

`postgres:16-alpine` is an illustrative version. Match production's PostgreSQL major version, extensions, and collation; never treat a starting container as proof of valid migrations/constraints if the app disabled Flyway or used Hibernate `create-drop`.

### 11.2. Context Cache and Container Lifecycle Conflicts

A notorious bug: Class A opens a static container and caches a Spring context bound to that URL; Class A finishes and stops the container. Class B reuses the cached context with the dead datasource, resulting in connection refused errors or unpredictable failures.

Implementation strategies:

1. **Per-class container + aligned context scope:** test classes and contexts never outlive their containers; cache keys must separate cleanly and be verified.
2. **Suite/JVM-wide singleton container:** the container stays alive as long as contexts use it, while tests explicitly partition data state.
3. **Dedicated database/schema per group on a shared container:** minimizes startup while preserving ownership.

Never copy `@Testcontainers` and `@ServiceConnection` into dozens of classes assuming caching/lifecycle will always behave safely. Verify by running the suite in reverse class order with parallelism enabled.

### 11.3. Testcontainers Reuse Is Not Data Reset

If container reuse across runs is enabled, databases outlive individual test runs. Tests must never assume “container means empty database.” For fresh-migration tests, prefer **genuinely fresh** containers/databases or verifiable schema creation; never run `Flyway.clean()` casually on shared resources.

## 12. Schema-Per-Suite on a Single PostgreSQL Instance

When container startup overhead is high, one option is provisioning a **dedicated schema** per test suite/shard on the same server:

```text
PostgreSQL instance
├── schema it_inventory_7fd2
│   ├── flyway_schema_history
│   ├── inventory_stock
│   └── stock_reservation
├── schema it_inventory_a98c
│   ├── flyway_schema_history
│   ├── inventory_stock
│   └── stock_reservation
└── schema it_ordering_b142
    ├── flyway_schema_history
    ├── sales_order
    └── ...
```

This is **safe only when** migrations and SQL/JPA actually honor the assigned schema. If a migration hardcodes `public.inventory_stock`, it still writes into `public` even though tests point at `it_inventory_a98c`.

### 12.1. Provisioning Sequence

1. Generate a unique schema identifier for a **well-defined lifetime** (e.g., CI job or suite).
2. Create the schema using a connection with sufficient privileges.
3. Configure datasource/application search path or default schema.
4. Configure Flyway/Liquibase to run inside that schema, including its history table.
5. Boot the module test context with **already-fixed** properties.
6. Seed fixtures, run tests, verify zero touches to other schemas.
7. Await all workers/listeners, then drop the job's own schema once unused.

**Ordering matters:** Never boot `ApplicationContext`/Flyway first and then create the schema or mutate properties inside the same context, because datasources and connection pools already initialized. Provision schemas and connection config **before** migrations and JPA beans start.

### 12.2. Example Flyway Setup per Schema

With PostgreSQL and datasources built by a **standalone test harness**:

```java
String schema = "it_inventory_a98c";

if (!schema.matches("[a-z][a-z0-9_]*")) {
    throw new IllegalArgumentException("Invalid schema identifier");
}

JdbcTemplate admin = new JdbcTemplate(adminDatasource);
admin.execute("CREATE SCHEMA \"" + schema + "\"");

Flyway flyway = Flyway.configure()
    .dataSource(applicationDatasource)
    .schemas(schema)
    .defaultSchema(schema)
    .locations("classpath:db/migration")
    .load();
flyway.migrate();
flyway.validate();
```

This is a **provisioning excerpt**, not a full test class. `adminDatasource` needs schema-creation privileges and `applicationDatasource` must point to the right DB; both come from suite configuration. Only generate controlled schema names and validate strictly before interpolating identifiers into DDL; JDBC `?` placeholders cannot bind schema identifiers in ordinary DDL.

`Flyway.schemas(...)`/`defaultSchema(...)` places migrations and history in the configured schema; application repositories and native SQL **must also target that schema**.

### 12.3. Aligning Datasource, Flyway, and Hibernate

Example PostgreSQL connection configured with a test schema search path:

```properties
# Values are illustrative; the test harness must substitute the same per-job schema.
spring.datasource.url=jdbc:postgresql://localhost:5432/shop_test?currentSchema=it_inventory_a98c
spring.flyway.schemas=it_inventory_a98c
spring.flyway.default-schema=it_inventory_a98c
spring.jpa.hibernate.ddl-auto=validate
```

When Hibernate uses explicit schemas, configure `hibernate.default_schema` or mappings accordingly. If an entity hardcodes `@Table(schema = "public")`, `currentSchema` alone will not redirect all SQL.

**No single magic property** redirects Flyway, Hibernate, native JDBC SQL, the event registry, and stored procedures if code/config hardcodes `public`. Verify every persistence path.

### 12.4. Separate Schemas Still Share Instance Resources

Schemas on one PostgreSQL instance still share:

- CPU, memory, I/O, connection limits, and certain global locks/resources.
- Database-scoped roles and extensions.
- Advisory locks unless lock keys are explicitly namespaced.
- Scheduled jobs or consumers querying across schemas intentionally.
- Schema-qualified functions, triggers, or views outside test scope.

Schema-per-suite **isolates most table state**, yet is not equivalent to container-per-suite for load tests, migration locks, or extension behavior.

## 13. Database-Per-Shard and Container-Per-Class: When Is the Cost Worth It?

If a test needs an empty database to run `V1 → Vn` migrations, or runs `TRUNCATE`/DDL/multi-resource transactions, a **dedicated database** is easier to reason about than namespaces.

### 13.1. Database-Per-Shard

```text
CI_RUN_ID = run-8521
CI_SHARD = 03
DATABASE = shop_test_run8521_shard03
```

Each shard gets its own JDBC URL. Ensure database names come from safe provisioning scripts, schemas/migrations initialize once at the right lifecycle point, and teardown drops only the shard's own database after all tests/threads stop.

Never hardcode a global `shop_test` database across all PRs when CI jobs run concurrently. Conversely, if each CI job already spins up its own PostgreSQL container on an isolated runner, creating another database per test class may be unnecessary.

### 13.2. Container-Per-Class

Benefits:

- Each class gets an engine/process with isolated database state.
- Fresh migrations are effortless to reproduce.
- Ideal for DDL tests, isolation levels, locks, and multi-table event integration.

Costs:

- Higher startup latency and CPU/RAM usage when classes run in parallel.
- CI needs a container runtime and adequate resources.
- Context cache/lifecycle must align with container lifetime.

**Do not assume “more containers is always better.”** Instead of 100 classes booting 100 PostgreSQL instances, group by risk and share one container across tests isolated via schemas or namespaces.

### 13.3. Scope-Based Selection Guide

| If you need... | Consider first |
| --- | --- |
| Testing one query with no out-of-tx commits | Rollback + controlled shared schema |
| Two classes sharing a DB while running in parallel | Data namespaces or separate schemas |
| Two JVMs/forks hitting one PostgreSQL server | Dedicated database/schema per fork |
| Two CI jobs hitting a shared PostgreSQL service | Dedicated database/schema per job/run |
| Testing migrations from empty DB across versions | Fresh database or schema with independent history |
| Testing instance-wide locks/resources | Dedicated container instance to eliminate noise |
| Event registry/consumers across modules | DB/schema/queue namespaces spanning the workflow |

## 14. An Intentionally Sequential PostgreSQL Module Test

Not every DB test has to run in parallel. When a class is designed to **own its database/schema and reset entire tables**, configure it explicitly:

```java
package com.example.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.inventory.reservations.InventoryReservations;
import com.example.shop.inventory.reservations.ReserveStock;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.jdbc.Sql;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest
@Execution(ExecutionMode.SAME_THREAD)
@Sql(
    scripts = "/fixtures/inventory/reset-and-seed.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
class InventorySequentialPostgresTests {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired InventoryReservations inventory;
    @Autowired JdbcTemplate jdbc;

    @Test
    void reservesKnownStock() {
        inventory.reserve(new ReserveStock(
            "SKU-ISOLATED", 2, UUID.randomUUID()
        ));

        Integer remaining = jdbc.queryForObject(
            "SELECT available FROM inventory_stock WHERE sku = ?",
            Integer.class, "SKU-ISOLATED"
        );
        assertThat(remaining).isEqualTo(3);
    }
}
```

Test resource `src/test/resources/fixtures/inventory/reset-and-seed.sql`:

```sql
DELETE FROM stock_reservation;
DELETE FROM inventory_stock;

INSERT INTO inventory_stock(sku, available)
VALUES ('SKU-ISOLATED', 5);
```

Example assumptions:

- Managed migrations created both tables.
- `InventoryReservations` has a real implementation with proper transactions.
- No other test class accesses this container/database concurrently.
- Without test-level `@Transactional`, the service commits, so pre-test resets restore baselines; clean up after the class if the resource is reused.
- `@Execution(SAME_THREAD)` keeps this class's methods sequential **without locking other classes or processes**.

If another class uses **the same singleton database**, add proper isolation or locks rather than expecting `@Execution` to solve it automatically.

## 15. Real Concurrency Tests: Two Transactions Competing for the Last Unit

To catch overselling, **deliberately have two workers race on the same SKU** while no outside test touches the scenario's database state.

### 15.1. Minimal Safe Implementation

Inventory's business path should perform a conditional update:

```java
// inventory/internal/persistence/StockRepository.java
package com.example.shop.inventory.internal.persistence;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface StockRepository extends JpaRepository<StockRow, String> {

    @Modifying
    @Query(value = """
        UPDATE inventory_stock
           SET available = available - :qty
         WHERE sku = :sku AND available >= :qty
        """, nativeQuery = true)
    int decrementIfEnough(
        @Param("sku") String sku,
        @Param("qty") int quantity
    );
}
```

The service updates stock and persists the reservation in the same transaction:

```java
// inventory/internal/StockReservationService.java
@Service
class StockReservationService implements InventoryReservations {

    private final StockRepository stock;
    private final ReservationRepository reservations;

    StockReservationService(
        StockRepository stock, ReservationRepository reservations
    ) {
        this.stock = stock;
        this.reservations = reservations;
    }

    @Override
    @Transactional
    public ReservationReceipt reserve(ReserveStock command) {
        if (stock.decrementIfEnough(
                command.sku(), command.quantity()) != 1) {
            throw new InsufficientStock(command.sku());
        }

        UUID reservationId = UUID.randomUUID();
        reservations.save(new ReservationRow(
            reservationId,
            command.requestId(),
            command.sku(),
            command.quantity()
        ));
        return new ReservationReceipt(reservationId);
    }
}
```

This is **illustrative code**, requiring public `InsufficientStock`, internal `StockRow`/`ReservationRow`/`ReservationRepository`, and Spring imports. It shows the intent: one unified transaction across both steps and a conditional update avoiding naive read-then-write races. Production must also define idempotency, expiration, commit-retry handling, and appropriate isolation levels.

### 15.2. Test Configuration: Committed Fixture, No Wrapping Test Transaction

```java
package com.example.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.inventory.reservations.InsufficientStock;
import com.example.shop.inventory.reservations.InventoryReservations;
import com.example.shop.inventory.reservations.ReserveStock;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.stream.Stream;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.jdbc.Sql;
import org.springframework.test.context.jdbc.SqlConfig;

@ApplicationModuleTest
@ResourceLock(
    value = "inventory-shared-db",
    mode = ResourceAccessMode.READ_WRITE
)
@Sql(
    scripts = "/fixtures/inventory/last-unit.sql",
    config = @SqlConfig(
        transactionMode = SqlConfig.TransactionMode.ISOLATED
    ),
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
class InventoryLastUnitConcurrencyTests {

    @Autowired InventoryReservations inventory;
    @Autowired JdbcTemplate jdbc;

    @Test
    void onlyOneRequestCanReserveLastUnit() throws Exception {
        var pool = Executors.newFixedThreadPool(2);
        var ready = new CountDownLatch(2);
        var start = new CountDownLatch(1);

        Callable<Boolean> attempt = () -> {
            ready.countDown();
            if (!start.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Worker did not start");
            }
            try {
                inventory.reserve(new ReserveStock(
                    "SKU-LAST-UNIT", 1, UUID.randomUUID()
                ));
                return true;
            } catch (InsufficientStock expected) {
                return false;
            }
        };

        try {
            Future<Boolean> a = pool.submit(attempt);
            Future<Boolean> b = pool.submit(attempt);
            assertThat(ready.await(5, TimeUnit.SECONDS)).isTrue();
            start.countDown();

            long accepted = Stream.of(
                a.get(10, TimeUnit.SECONDS),
                b.get(10, TimeUnit.SECONDS)
            ).filter(Boolean::booleanValue).count();

            Integer remaining = jdbc.queryForObject(
                "SELECT available FROM inventory_stock WHERE sku = ?",
                Integer.class, "SKU-LAST-UNIT"
            );
            Integer reservations = jdbc.queryForObject(
                "SELECT count(*) FROM stock_reservation WHERE sku = ?",
                Integer.class, "SKU-LAST-UNIT"
            );

            assertThat(accepted).isEqualTo(1);
            assertThat(remaining).isZero();
            assertThat(reservations).isEqualTo(1);
        } finally {
            start.countDown();
            pool.shutdownNow();
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

Script `src/test/resources/fixtures/inventory/last-unit.sql` for a **dedicated database/schema or properly locked suite**:

```sql
DELETE FROM stock_reservation;
DELETE FROM inventory_stock;
INSERT INTO inventory_stock(sku, available)
VALUES ('SKU-LAST-UNIT', 1);
```

Key details:

1. No `@Transactional` on the test class: worker threads must call the service through its Spring proxy with their own transactions.
2. `ISOLATED` commits the fixture **before** workers begin; test-level rollback is not responsible for cleanup.
3. Two distinct request IDs, yet the **exact same SKU** so they genuinely contend.
4. `CountDownLatch` coordinates start timing; bounded timeouts fail deterministically instead of hanging CI.
5. `Future.get(...)` guarantees workers finish before DB assertions run.
6. `@ResourceLock` coordinates tests sharing **the same lock name** within one JUnit engine, without stopping other forks/jobs from wiping tables.
7. Reset/clean up before the next test; when sharing a schema, lock across the suite or provision a dedicated DB.

**Limitation:** A single two-thread run **does not prove every interleaving**; under deadlocks, timeouts, or serialization failures, examine retry/error contracts rather than assuming only `InsufficientStock` occurs. Combine database invariants, atomic updates, controlled repeated runs, and a PostgreSQL version close to production.

### 15.3. Do Not Confuse Concurrency Tests with Parallel Tests

In `onlyOneRequestCanReserveLastUnit()`, sharing `SKU-LAST-UNIT` is **intentional**. Yet two separate runs of **that test itself** must never run concurrently against the same table with the same SKU and reset script. Isolation between **scenarios** must hold even when multiple worker threads contend inside each scenario.

## 16. Events, Separate Transactions, and State Outliving a Test Method

Suppose Inventory publishes `StockReserved` after a successful hold, and Fulfillment handles it:

```java
// inventory/events/StockReserved.java
package com.example.shop.inventory.events;

import java.util.UUID;

public record StockReserved(
    UUID reservationId,
    String sku,
    int quantity
) {}
```

```java
// fulfillment/internal/StockReservedListener.java
@Component
class StockReservedListener {

    @ApplicationModuleListener
    void on(StockReserved event) {
        // Create picking task by reservationId, idempotent.
    }
}
```

Listeners require real implementations, imports, and event config matching your Spring Modulith version. `@ApplicationModuleListener` supports transactional/asynchronous handling per configuration, yet **never guarantees exactly-once delivery automatically**.

### 16.1. A Listener Can Outlive the Test Method

If a test calls `inventory.reserve(...)` and returns right away, an async listener may still be writing `picking_task` after the producer test's assertions finish. If the next test resets `picking_task` right then, cleanup races against the consumer.

An integration test should:

1. Seed namespaced data.
2. Invoke the producer and let its transaction genuinely commit.
3. Await consumer completion via an **observable condition** and timeout.
4. Assert side effects matching the exact `reservationId`.
5. If testing retries, replay the same event and assert idempotency.
6. Only once all related workers finish, clean up the scenario's rows.

Never patch with a fixed `Thread.sleep(3000)`; faster or slower CI runners will eventually make it fail.

### 16.2. The Event Publication Registry Also Needs Isolation

If the project enables Spring Modulith's persistent publication registry, the registry table holds incomplete publications. A test deliberately triggering consumer failure can leave behind publications awaiting retry. In a shared DB:

- Another test or context-startup resubmission can pick up old publications.
- Unfiltered `SELECT count(*) FROM event_publication` counts events from other scenarios.
- Records must be partitioned/matched by event ID or aggregate ID, or isolated by schema/database.
- Registry schema migrations must run in the right place—not only Inventory's business tables.

Exact table names, schemas, and resubmission policies depend on the **persistence module and Spring Modulith version**, so never hardcode registry table names without checking project configuration.

### 16.3. `AFTER_COMMIT` Tests Differ from Publication Tests

`PublishedEvents` inside `@ApplicationModuleTest` can capture events published **before the transaction commits**. `@TransactionalEventListener(phase = AFTER_COMMIT)` listeners react only when the producer transaction commits cleanly. Therefore:

| Test | What to prove | Isolation required |
| --- | --- | --- |
| Publication test | Event of right type and payload published | Scoped event recorder/test per scenario |
| Producer commit test | Producer DB state durable after service tx | Real transaction and post-commit DB read |
| Consumer test | Listener persists valid idempotent state | Partitioned consumer module + DB/registry/queue |
| Rollback test | Zero consumer side effects on rolled-back tx | Explicit rollback and out-of-tx DB read |
| Retry/restart test | Incomplete publications replay cleanly | Real persistence infrastructure, isolated lifecycle |

A default-rollback test **never** replaces post-commit listener tests; and a post-commit listener test **never** automatically proves all modules' data is cleaned between tests.

## 17. Module Boundaries Still Need Independent Verification

Database isolation governs **state**, not Java dependency structure between application modules. Even if each module test uses its own container, `ordering` could still be importing `inventory.internal.StockRepository`—an architectural violation.

Declaring Inventory's API:

```java
// inventory/reservations/package-info.java
@org.springframework.modulith.NamedInterface("reservations")
package com.example.shop.inventory.reservations;
```

Allowing Ordering to use that interface:

```java
// ordering/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::reservations"
)
package com.example.shop.ordering;
```

Public events:

```java
// inventory/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.inventory.events;
```

And Fulfillment depending only on the event API:

```java
// fulfillment/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::events"
)
package com.example.shop.fulfillment;
```

Structural test:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void applicationModulesHaveValidDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` catches cycles, references to closed-module internals, and dependencies exceeding `allowedDependencies`. Yet it **does not inspect SQL strings**, cross-module `JdbcTemplate` writes, transaction isolation, or table privileges.

### 17.1. Limitations of Isolating Schemas Only in Tests

If production Ordering runs SQL:

```java
jdbc.update(
    "UPDATE inventory_stock SET available = available - ? WHERE sku = ?",
    quantity, sku
);
```

Ownership is still violated even if Ordering and Inventory tests use separate schemas in CI. In production sharing one DB, Ordering bypasses Inventory's business invariants. Move the mutation into `InventoryReservations` and add SQL reviews, database privileges, or extra architectural rules.

**Code/domain boundaries and test-data boundaries are two independent axes.** Verify both together.

## 18. CI: Parallelism Can Happen Outside JUnit

Even with `junit.jupiter.execution.parallel.enabled=false`, CI introduces concurrency through:

- Maven test forks.
- Gradle test worker processes.
- Multiple build modules/tasks running concurrently.
- JDK/OS/database version matrices.
- CI shards splitting test classes.
- Two concurrent PRs/jobs pointing at one shared external DB.
- Retries of an old job still emitting side effects as a new job starts.

### 18.1. Maven Surefire and Gradle

In Maven, Surefire/Failsafe `forkCount` spawns multiple processes; JUnit's parallel execution inside each fork is a separate layer. In Gradle, `maxParallelForks` controls worker JVMs per test task without disabling JUnit concurrent methods inside each worker.

Thus:

```text
total concurrency ≈ CI jobs × forks/workers × test threads
```

This is an **approximate resource-planning model**, not an exact scheduling formula; not all layers run at full saturation simultaneously, and CPU, connection pools, and scheduling constrain concurrency.

### 18.2. Identifying Environments per Run/Shard

A clean pattern:

```text
run_id   = 8521
shard_id = 03
db_name  = shop_it_8521_03
schema   = it_8521_03
```

CI provisions the DB/schema before test contexts boot, passes URL/credentials via **job-local configuration**, and tears down only that job's resources afterward. Never point every PR at one static shared database name via a global default variable.

### 18.3. Never Use Production Credentials

Fixtures routinely run broad deletes and inserts. Never point them at production databases or shared staging environments with real data. Use least-privilege test accounts and dedicated namespaces; teardown scripts must verify the exact target before dropping anything.

### 18.4. Risk-Layered CI Gate

```text
Pull request
  |
  +-- Unit tests: wide parallelism, no DB access
  |
  +-- Architecture tests: ApplicationModules.verify()
  |
  +-- Repository/module tests: isolated via rollback or namespaces
  |
  +-- PostgreSQL Testcontainers: migrations + commits/rollbacks
  |
  +-- Concurrency tests: multiple workers in dedicated scenario DBs
  |
  +-- Event/integration tests: DB + publication registry + listeners
  |
  +-- Parallelism verification: run suite under real CI concurrency settings
  |
  +-- All required gates pass → eligible for merge review
```

A single test passing alone **never** proves the full parallel suite is safe. Maintain a job validating colliding suites under realistic CI parallelism while keeping sequential execution available for debugging.

## 19. Diagnosing Flaky Tests Caused by Database Sharing

A test that fails intermittently and passes on rerun should never be “fixed” with **infinite retries**. Gather concrete evidence about **database identity, schema, transactions, and execution schedule** before touching code.

### 19.1. Useful Facts to Log in Test Environments

With PostgreSQL, a test can inspect:

```sql
SELECT
    current_database() AS db_name,
    current_schema() AS schema_name,
    pg_backend_pid() AS connection_pid;

SHOW search_path;
```

Capture in debug logs:

- Test class/method name and CI run/shard.
- JDBC URL **scrubbed of credentials/secrets**, actual DB/schema.
- Thread name and business IDs used by the test.
- Transaction start/end timestamps at test scope.
- Row counts scoped by **scenario namespace**, avoiding logging sensitive payloads.
- Any listeners/tasks still running when the test prepares cleanup.

`pg_backend_pid()` identifies only the backend connection at query time; two queries in the same test may receive different pooled connections. Never use PID alone as a test identifier.

### 19.2. Checking for Wrong-Schema Writes

Suppose a test assigned schema `it_8521_03` still observes `current_schema() = public`. Check:

1. `spring.datasource.url` and `currentSchema`.
2. Flyway `schemas/defaultSchema` and locations.
3. Hibernate `default_schema` or hardcoded `@Table(schema=...)`.
4. Native SQL statements prefixed with `public.`.
5. Connection pool `SET search_path` statements not reset between pooled borrows.

**Watch out:** If a test changes `search_path` on a pooled connection without restoring it, the next test inherits the wrong schema. Prefer **datasource/context-wide schema configuration** over mutating schemas per test method on a shared pool.

### 19.3. Checking Transaction Visibility

If thread B “cannot see” fixtures created by test A:

- Did A's fixture actually commit?
- Does Test A carry default-rollback `@Transactional`?
- Did `@Sql` join the test-managed transaction?
- Does thread B use an independent connection and transaction?
- Under `REQUIRES_NEW`, is the new transaction blocked on locks or lacking visibility?
- Is a query filtering by the wrong namespace/tenant?

An **invisible** record is not necessarily missing; it may be uncommitted, in another schema, or filtered out.

### 19.4. Checking Collisions and Cleanup Races

| Symptom | Suspected issue | Evidence to collect |
| --- | --- | --- |
| `duplicate key (sku)` | Two fixtures share a SKU | Key, runId, test class, seed SQL |
| `row not found` right after seeding | Another test ran `DELETE/TRUNCATE` | Cleanup timestamps, schema, table |
| `could not serialize access` | Concurrent transactions under strict isolation | Transaction boundaries and retry policy |
| `deadlock detected` | Conflicting lock acquisition order across workers | SQL/lock order, connection counts |
| `relation does not exist` | Flyway skipped or wrong schema | `search_path`, history, container lifecycle |
| Listener handles “foreign event” | Leftover publication from earlier test | Event ID, registry state, startup resubmission |
| Context uses stopped container URL | Cache/lifecycle mismatch | Context key, container lifetime, datasource |
| Passes sequentially, fails across 2 forks | JUnit locks do not cross processes | Surefire/Gradle config, per-fork URLs |

**Debugging discipline:** Preserve failing rows and logs in a reproducible test environment before wiping state—yet never touch data outside your allocated test scope.

## 20. Data Isolation Tests Differ from Concurrency Correctness Tests

Never “fix” a failing concurrency test by giving **each worker its own schema**: the workers would no longer contend on the same stock unit and the test would lose its entire purpose.

### 20.1. Two Independent Axes

```text
Axis A — between scenarios:
  Scenario 1        Scenario 2
  Separate DB/schema Separate DB/schema
       |                  |
       v                  v

Axis B — inside Scenario 1:
  Worker A ----+
               +----> same SKU, same Inventory DB
  Worker B ----+
```

You need **isolation between scenarios** and **deliberate sharing inside a contention scenario**.

### 20.2. Expected Outcomes and Diagnoses

Suppose two workers try to reserve the last `1` unit:

| Outcome | Meaning |
| --- | --- |
| One succeeds, one throws `InsufficientStock`, stock `0` | Matches fail-fast contract |
| Both succeed, stock `-1`, or two conflicting reservations | Concurrency/invariant bug |
| Both succeed, stock `0`, two reservations | Still a bug; reservations exceed available stock |
| Both fail with “SKU not found” | Uncommitted fixture or wrong schema; locking untested |
| One hits DB timeout instead of domain error | Review retry/deadlock/timeout policy |
| Test passes on 1 run | Positive signal, does not prove all interleavings |

Never assert `available >= 0` alone: buggy code can tell both callers they succeeded while leaving `0` via lost update. Assert **accepted count, reservation count, and final DB state** together.

### 20.3. Improving Concurrency Test Confidence

- Use a production-type engine for locking/isolation.
- Commit fixtures with shared business keys beforehand.
- Ensure every worker invokes production Spring beans/proxies.
- Synchronize via barriers/latches and finite timeouts—never sleep.
- Record accepted/rejected counts and unexpected exceptions.
- Wait for all workers before cleanup.
- Repeat controlled runs in isolation to raise race-detection odds.
- Pair database invariants with atomic SQL updates or appropriate optimistic/pessimistic locks.

## 21. Hands-On Exercise: Booking–SeatAllocation–Payment

A ticketing app has three application modules:

- `seatallocation`: owns `seat` and `seat_hold` tables, enforcing **no two active holds for the same seat/show**.
- `booking`: books via `SeatHolds.hold(...)` without injecting `SeatHoldRepository`.
- `payment`: listens to `BookingPlaced`, writes `payment_request`, and must be idempotent by `bookingId`.

CI runs **4 shards**, each with **2 JVM forks**, each running JUnit test classes concurrently. Currently all shards point to one PostgreSQL database `tickets_test`, fixtures share `show_id` and `seat_id='A-01'`, and every `@AfterEach` executes `DELETE FROM seat_hold`.

### 21.1. Root-Cause Analysis

Answer:

1. Why does `@ResourceLock("seat-db")` fail to stop another shard from deleting `seat_hold`?
2. Why might test-level `@Transactional` fail to clean up payment requests committed by a listener?
3. Why does `DELETE FROM seat_hold` in `@AfterEach` still break parallel tests even when every test has teardown?
4. Why does `@ApplicationModuleTest(STANDALONE)` not guarantee the database contains only Seating tables?
5. In a concurrency test on seat `A-01`, should you partition **between workers** or **between scenarios**?

### 21.2. Redesigning Isolation

One clean layout:

```text
CI job / run 8521
  |
  +-- shard 01: database tickets_it_8521_01
  |              ├── Seating suite
  |              └── Booking suite
  |
  +-- shard 02: database tickets_it_8521_02
  |              ├── Payment suite
  |              └── event integration
  |
  +-- shard 03: database tickets_it_8521_03
  |              └── concurrency scenarios
  |
  +-- shard 04: database tickets_it_8521_04
                 └── migration/version tests
```

If two forks inside the same shard share a database, further isolate schemas/namespaces **per fork**, or serialize conflicting groups inside one process. The diagram above addresses the job/shard layer and **does not automatically solve fork-level isolation**.

### 21.3. Writing Tests for Both Kinds of Concurrency

**Parallel independence:**

- Create two seat fixtures with distinct `showId`/namespaces.
- Run seat-hold tests for both scenarios concurrently.
- Prove each scenario's outcome depends strictly on its own inputs.
- Clean up by scenario key—no whole-table `DELETE`.

**Concurrency correctness:**

- Create one show and one available seat `A-01`.
- Commit the fixture before both workers start.
- Have two workers call `SeatHolds.hold(...)` for the same seat.
- Assert one valid hold and contract-compliant success count.
- Await transaction and consumer completion, then clean up by scenario.

Both tests target **different** guarantees and belong in the suite together.

### 21.4. Events and Consumers

When Booking emits `BookingPlaced`:

1. Payment's schema is migrated before listeners run.
2. Payment listeners reference only public event types, never internal `BookingRepository`.
3. `payment_request.booking_id` is protected by uniqueness/idempotency.
4. Tests await listener completion with timeouts.
5. Publication registries or test brokers are isolated per job/scenario.
6. Cleanup runs only after producer/consumer finish so old events never bleed into the next test.

### 21.5. Architectural Verification

With:

```java
// seatallocation/holds/package-info.java
@org.springframework.modulith.NamedInterface("holds")
package com.example.tickets.seatallocation.holds;
```

```java
// booking/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "seatallocation::holds"
)
package com.example.tickets.booking;
```

Add `ApplicationModules.of(TicketsApplication.class).verify()`. Then deliberately add a field referencing `seatallocation.internal.SeatHoldRepository` inside Booking to watch verification fail, and fix it using `SeatHolds`.

**Advanced task:** Design schema-per-shard on one PostgreSQL instance; explain how Flyway history, Hibernate mappings, JDBC `search_path`, and the Event Publication Registry all stay inside the right schema. Name at least three cases where separate schemas are still insufficient and dedicated containers/resources are required.

## 22. Verification Matrix Before Enabling Parallelism

| Check | Acceptance question | If failing |
| --- | --- | --- |
| Database identity | Which DB/schema does each job/fork use? | Allocate explicit namespaces/DBs |
| Fixture ownership | Do any two tests share PK/unique keys? | Generate per-scenario keys |
| Reset strategy | Can `DELETE/TRUNCATE` wipe another test's rows? | Isolate or run sequentially |
| Transaction visibility | Must workers see committed fixtures? | Seed via isolated committed tx |
| Commit behavior | Is the test asserting production commits or uncommitted state? | Separate non-transactional tests |
| Async completion | Could listeners still run during cleanup? | Await conditions with timeouts |
| Event registry | Can old publications replay into another test? | Separate registry/schema/IDs |
| Schema migrations | Is Flyway history independent per scope? | Fresh DB/schema |
| Spring context cache | Could a context hold a stopped container/datasource? | Align lifecycles |
| JUnit locks | Do all tests sharing state use the exact same lock? | Fix lock names or split DBs |
| Fork/CI sharding | Do processes/jobs outside JUnit share the DB? | Isolate per run/shard |
| Module boundaries | Any internal imports, cycles, or disallowed dependencies? | Run `ApplicationModules.verify()` |
| SQL ownership | Does any module write another's tables via JDBC strings? | Review SQL, DB privileges |
| Idempotency | Can retries/duplicate events double side effects? | Constraints + consumer tests |
| Engine fidelity | Is H2 substituting for PostgreSQL on locking tests? | Production-type Testcontainers |
| Cleanup safety | Could teardown touch databases outside test scope? | Guard and verify targets |

## 23. Practical Implementation Checklist

- [ ] Distinguish parallel **test execution** from concurrency **inside one business scenario**.
- [ ] Account for every execution layer: JUnit methods/classes, JVM forks, CI jobs, and async workers.
- [ ] Give every test unique inputs/keys or its own dedicated database/schema.
- [ ] Never run whole-table `DELETE`/`TRUNCATE` on schemas shared with concurrent tests.
- [ ] Delete child tables before parent tables and scope deletes to scenario keys on shared DBs.
- [ ] Remember rollback cleans only same-transaction work; it misses `REQUIRES_NEW`, async, and brokers.
- [ ] Keep real commit/rollback tests free of test-level `@Transactional` masking.
- [ ] Commit concurrency fixtures so all workers see them before starting.
- [ ] Ensure every concurrency worker runs through Spring proxies, transactions, and proper connections.
- [ ] Assert concurrency acceptance counts, rejections, and final database state together.
- [ ] Use `@ResourceLock` consistently within one JUnit engine without expecting cross-fork/job locks.
- [ ] Never mistake `@Execution(SAME_THREAD)` for cross-class or cross-process isolation.
- [ ] Align Testcontainers lifecycles with Spring context caching so no test hits stopped containers.
- [ ] When sharing a PostgreSQL instance, ensure datasource, Flyway, JPA, and native SQL honor the assigned schema.
- [ ] Run migration/version tests against fresh schemas/databases with independent history.
- [ ] Keep event listeners, schedulers, registries, and external resources from leaking across scenarios.
- [ ] Await async tests via explicit conditions and timeouts rather than fixed sleeps.
- [ ] Scope assertions by scenario business/event IDs instead of unfiltered table-wide `count(*)`.
- [ ] Prevent CI shards/forks/jobs from accidentally sharing one test database.
- [ ] Never run CI tests with production credentials/databases; verify teardown targets before deleting.
- [ ] Use production-type database engines for high-risk locking and isolation tests.
- [ ] Configure `@ApplicationModuleTest` bootstrap modes for bean scope without confusing them with DB isolation.
- [ ] Run `ApplicationModules.verify()` in CI to block internal imports, cycles, and disallowed dependencies.
- [ ] Review cross-module SQL and JPA associations since Java dependency checks do not inspect raw SQL.
- [ ] Validate suites both sequentially for debugging and in parallel under real CI settings.
- [ ] Enable only observable, controllable parallelism; race failures must fail the quality gate.

## 24. Summary

```mermaid
flowchart TD
    A["Want parallel test execution?"] --> B{"Only using data inside<br/>the same test transaction?"}
    B -->|"Yes, no other side effects"| C["Test rollback + separate fixtures"]
    B -->|"No / involves commits or async"| D{"Do multiple workers<br/>contend on one business key?"}
    D -->|"No"| E["Per-scenario namespace/schema/database"]
    D -->|"Yes"| F["Isolated scenario DB<br/>competing transactions inside scenario"]
    C --> G["Check JUnit/fork/CI scopes"]
    E --> G
    F --> G
    G --> H["Event state + context lifecycle + migrations"]
    H --> I["ApplicationModules.verify() + CI quality gates"]
```

**Takeaway:** **Isolate across tests, yet share intentionally inside concurrency tests.** Test-managed rollbacks, `@ResourceLock`, namespaces, dedicated schemas, and Testcontainers each solve specific problems within their scope, yet none automatically spans every layer from JUnit threads to CI jobs and event consumers. Designing isolation starts with **who owns the data**, **which transactions committed**, **which tests can overlap**, and **when cleanup is safe**. Combining those answers with `@ApplicationModuleTest`, production-type databases, event testing, and `ApplicationModules.verify()` yields a Spring Modulith quality gate that runs reliably in parallel while genuinely preventing regressions and invalid module dependencies.
