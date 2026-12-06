# Monitoring Lock Errors, Timeouts, and Data Synchronization Errors in JPA Operations

Applications using JPA/Hibernate may run smoothly in development yet encounter failures when transaction volume rises, multiple processes update the same record concurrently, migration jobs run alongside live users, or data is synchronized between the database and external systems. These errors often appear intermittently and are very difficult to reproduce without capturing the context of the **transaction, SQL statements, contended objects, and waiting processes**.

This article focuses on detecting, classifying, observing, and handling **lock errors (lock contention/deadlocks), timeouts, and data synchronization mismatches** in Spring Data JPA systems, while outlining safe operational practices during schema migrations or data backfills.

> Operational principle: treat Hibernate/Spring exceptions as application-layer symptoms; to determine the true root cause, correlate them with transactions, SQL, and database-level monitoring. A timeout does not automatically prove a database deadlock, and a concurrent update failure is not necessarily a connectivity error.

## 1. Classifying Symptoms Before Intervening

| Symptom | Likely Area Involved | Verification Signals | Initial Action |
| --- | --- | --- | --- |
| Update request waits long then fails | Held row lock, slow query, exhausted pool | Wait events, blocking sessions, durations, pool metrics | Identify blocking transaction and where lock is held |
| Database reports deadlock | Circular wait across two or more transactions | Deadlock report, SQL, and record access order | Fix lock ordering, shorten transactions; conditional retry |
| `OptimisticLockException` or version error | Data modified by another transaction | ID, before/after version, updated row count | Report conflict, reload data, business-level retry |
| Timed out waiting for connection | Pool exhaustion, connection leak, long-held connections | Active/idle/pending, connection acquisition time | Analyze pool, transactions, and DB connection count |
| Query timeout | Overly slow SQL, lock wait, query deadline | SQL duration, execution plan, database waits | Separate lock waits from poor query plans |
| Transaction timeout | Work inside transaction exceeded limit | Transaction start/end, query count, network calls | Narrow transaction, batch appropriately |
| API reads stale data | Persistence context cache, L2 cache, replica lag | Source DB, entity state, cache hits, replica lag | Check read source and consistency strategy |
| Data diverges across systems | Lost/duplicate/reordered events, CDC lag, failed backfill | Event IDs, offsets, checkpoints, row counts, totals | Scope discrepancy, idempotent replay, reconcile |
| Migration suddenly spikes latency | DDL waiting on locks, backfill holding long transactions | Migration ID, lock waits, DDL activity | Pause/throttle task appropriately and inspect lock graph |

A single request can surface errors across multiple layers. For example, one transaction holding a row lock long causes another query to wait, the gateway times out the request, and the system reports connection pool exhaustion because waiting requests hold connections. Distinguish the **root event** from **cascading consequences** before changing timeout settings or enlarging pools.

## 2. Understanding Transaction Lifecycles and Where Errors Occur

In JPA, entities are managed by a **persistence context**. Entity state changes may only be emitted as SQL when Hibernate performs a **flush** or commits the transaction. Therefore:

1. The service calls `repository.findById(...)` and obtains an entity.
2. Code mutates properties; Hibernate tracks the changes.
3. Hibernate executes `UPDATE` on flush or commit, or when executing a query requiring state synchronization.
4. The database evaluates versions, constraints, and locks; failures can surface at step 3 rather than on the setter line.
5. The transaction commits or rolls back; a transaction marked rollback-only cannot subsequently commit successfully.

This explains why stack traces sometimes point to `saveAndFlush`, `flush`, `TransactionInterceptor`, or the exit of `@Transactional` even though mutations occurred earlier.

### 2.1. Concurrent Update Example

Suppose two transactions concurrently adjust inventory for product ID 42:

```text
T1: BEGIN ── read stock ── modify ── UPDATE/hold lock ───────── COMMIT
T2:        BEGIN ── read stock ── modify ── wait on T1 ── UPDATE or fail
                                        ↑
                             waiting on lock at database
```

Exact behavior depends on isolation level, update predicates, version columns, and lock types used. Without protection, the application can suffer a **lost update**. With optimistic locking enabled, one side may receive a version error and must resolve the conflict.

### 2.2. Avoiding Long Transactions

Activities that prolong transactions include calling external HTTP APIs, processing large files, sending emails, sleeping/retrying inside a transaction, reading unpaginated datasets, or backfilling hundreds of thousands of rows in a single transaction.

A long transaction can cause:

- Holding locks and connections longer.
- Blocking other transactions.
- Growing managed entity state and dirty-checking overhead.
- Retaining long-lived snapshots, pressuring the DB's row-version management.
- Difficult rollbacks or recovery if a migration is interrupted.

Place transaction boundaries around **a single atomic unit of work**, not around an entire long-running orchestration flow.

## 3. Observing and Handling Lock Errors

### 3.1. Pessimistic Locking

Pessimistic locks instruct the database to protect a resource upon access. JPA offers modes such as `PESSIMISTIC_READ` and `PESSIMISTIC_WRITE`. In many DBMSs, `PESSIMISTIC_WRITE` is implemented via `SELECT ... FOR UPDATE` or an equivalent locking mechanism.

Spring Data JPA example:

~~~java
public interface InventoryRepository extends JpaRepository<Inventory, Long> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select i from Inventory i where i.id = :id")
    Optional<Inventory> findForUpdate(@Param("id") Long id);
}
~~~

~~~java
@Service
public class InventoryService {
    private final InventoryRepository repository;

    public InventoryService(InventoryRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void reserve(Long inventoryId, int quantity) {
        Inventory inventory = repository.findForUpdate(inventoryId)
            .orElseThrow(() -> new IllegalArgumentException("Inventory not found"));
        inventory.reserve(quantity);
    }
}
~~~

A lock is effective only when the query runs **inside a transaction spanning the update**. Reading with a lock in one transaction and updating in another releases the lock prematurely. Never make slow API calls or wait on user input while holding a lock.

JPA supports the `jakarta.persistence.lock.timeout` hint, though translation to the database, value support, and specifically "no-wait" semantics depend on provider and dialect. Verify against the specific Hibernate and database version rather than treating the hint as platform-independent.

### 3.2. Deadlocks vs. Lock Waits

**Lock wait:** T2 needs a row held by T1. If T1 commits promptly, T2 proceeds.

**Deadlock:** T1 locked A and wants B, while T2 locked B and wants A. Both wait on each other; the database usually detects the cycle and picks one transaction as a victim to roll back.

~~~text
Transaction A                  Transaction B
LOCK order 10                  LOCK order 20
request LOCK order 20 ─┐   ┌─ request LOCK order 10
                       └───┘
                  DEADLOCK
~~~

Prevention approaches:

- When locking multiple rows of the same type, acquire locks in a **consistent order** (e.g., ascending ID) across all code paths.
- Avoid updating multiple tables in conflicting orders across different use cases.
- Lock only the rows truly needed; ensure queries have proper indexes to minimize scan scope and lock hold time.
- Keep transactions short; move heavy I/O or computation outside transactions.
- When retrying a deadlock, re-execute the **entire unit of work in a new transaction**, with bounded attempts and appropriate backoff.

Do not simply increase timeouts: a deadlock is a circular wait, so waiting longer will not resolve the root cause.

### 3.3. Distinguishing Exception Groups

Exception names can vary by Hibernate version, database, and Spring exception translation. Common cases:

| Class / Error | Indicative Meaning | Response |
| --- | --- | --- |
| `jakarta.persistence.OptimisticLockException` | Update based on stale version | Reload and resolve conflict |
| `ObjectOptimisticLockingFailureException` | Spring detected optimistic locking failure | Return conflict or perform controlled retry |
| `jakarta.persistence.LockTimeoutException` | Lock wait exceeded limit where supported by provider | Inspect blocking session and wait duration |
| `jakarta.persistence.PessimisticLockException` | Failed to acquire pessimistic lock | Check whether transaction was rolled back |
| `CannotAcquireLockException` | Spring translation for certain lock acquisition failures | Inspect SQLState, DB error code, and deadlock report |
| `DeadlockLoserDataAccessException` | Legacy/version-dependent Spring exception for deadlock victim | Verify framework version; do not rely solely on this name |
| `org.springframework.dao.QueryTimeoutException` | Query exceeded timeout | Inspect query duration and wait time |
| `CannotGetJdbcConnectionException` or pool error | Failed to acquire JDBC connection | Check pool and DB connectivity |

**Do not map every lock error to a blanket "retry immediately."** Some errors roll back the transaction or mark it rollback-only; continuing work inside that transaction is unsafe. Retries must be bounded and based on actual error codes and operation idempotency.

## 4. Timeouts Exist Across Multiple Independent Layers

A system typically has several distinct clocks:

| Timeout | Where It Occurs | Question to Answer |
| --- | --- | --- |
| HTTP gateway/client deadline | Gateway, API consumer | Is the caller still waiting for a response? |
| Connection acquisition timeout | HikariCP or connection pool | Did borrowing a connection take too long? |
| JDBC connect/login/socket timeout | Driver and network | Is connecting or reading DB responses stalled? |
| Query/statement timeout | ORM, JDBC, database | How long may one SQL statement run? |
| Lock wait timeout | Database or lock hint | How long may a transaction wait for a lock? |
| Transaction timeout | Spring transaction manager/DB | Did the entire transaction exceed its allowed time? |
| Idle transaction timeout | Database | How long has a session been open in a transaction without running SQL? |

A 10-second request timeout does not guarantee every query stops at 10 seconds. Query cancellation and rollback also depend on the JDBC driver, database, network infrastructure, and how the framework handles interrupts/cancellation.

### 4.1. Spring Boot Configuration Example

~~~yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 20
      connection-timeout: 3000  # ms: wait time to borrow a connection
  jpa:
    properties:
      jakarta.persistence.query.timeout: 5000  # ms: default query hint, provider-dependent
~~~

These numbers are **illustrative**, not universal thresholds. `maximum-pool-size` must reflect database connection limits, instance count, and throughput capacity. Oversizing the pool can saturate the database faster.

In Spring, business methods can bound transaction duration:

~~~java
@Transactional(timeout = 10)
public void updatePrice(Long productId, BigDecimal price) {
    Product product = repository.findById(productId).orElseThrow();
    product.changePrice(price);
}
~~~

`@Transactional(timeout = 10)` uses **seconds**. Enforcement depends on the transaction manager and deadline propagation to statements. Do not use transaction timeouts as a substitute for query, lock, and pool controls.

### 4.2. Diagnosing Timeouts Along the Execution Path

~~~text
Request begins
    |
    v
Waiting for pool connection? ── Yes ──> inspect Hikari active / idle / pending
    |
    No
    v
Is SQL executing? ───────────── No  ──> inspect other code inside transaction
    |
    v
Is SQL waiting on lock? ─────── Yes ──> find blocker, transaction age, lock type
    |
    No
    v
Is SQL burning CPU/I/O? ─────── Yes ──> EXPLAIN, indexes, row counts, statistics
    |
    v
Inspect network/driver and result-fetch time
~~~

A lock-blocked transaction still holds its connection, so prolonged lock contention can cascade into pool timeouts across many other requests. That is why correlation IDs are needed to tie request logs to concurrent transactions and database snapshots.

## 5. Application-Layer Observability: Logs, Metrics, and Traces

### 5.1. Structured Logs for Investigation

Each write request or job should record at minimum:

- `traceId`, `requestId`, or `jobId`.
- Business operation name, repository/query name (full raw SQL is not required in production).
- Start and end timestamps, `durationMs`, retry attempt count.
- Exception type, root cause, SQLState, and vendor error code if available.
- Workload type: API, batch, migration, CDC consumer, reconciliation.
- Entity type, normalized business key or hashed identifier where needed; restrict sensitive data.
- `transactionId` or database session ID when safely obtainable.

Example log entry describing a failed update:

~~~json
{
  "level": "WARN",
  "event": "inventory.reserve.failed",
  "traceId": "7dd8c1a2",
  "operation": "reserveInventory",
  "entityType": "Inventory",
  "entityId": "42",
  "durationMs": 1840,
  "retryAttempt": 1,
  "exception": "ObjectOptimisticLockingFailureException",
  "sqlState": null,
  "outcome": "CONFLICT"
}
~~~

Never log passwords, access tokens, connection strings with secrets, personal data, or full sensitive SQL parameters. If key tracing is needed, store approved internal IDs or appropriate hashed identifiers.

### 5.2. Recommended Metric Groups

| Metric | Meaning | Example Usage |
| --- | --- | --- |
| `http.server.requests` latency p95/p99 | Which endpoints are slowing down | Correlate with traces and dependencies |
| Hikari active/idle/pending connections | Pool pressure | Pending rising with active near maximum |
| Hikari connection acquire time | Connection checkout delay | Rises when pool exhausts or connections held long |
| `db.lock.wait.duration` & lock error count (custom) | Lock contention level | Group by operation and DB error type |
| `db.deadlock.count` (DB metric) | Deadlock frequency | Compare deviations against baseline |
| `db.query.duration` p95/p99 | Slow SQL statements | By query fingerprint; avoid raw SQL labels |
| `transaction.rollback.count` | Abnormal rollback rate | Separate business rejections from system errors |
| `sync.consumer.lag` | Event/CDC sync delay | By consumer/topic or pipeline |
| `sync.reconciliation.mismatch` | Mismatched record/value counts | Requires real-data investigation |

With Spring Boot Actuator and Micrometer, HikariCP and HTTP metrics are typically available when instrumented. Custom metrics can use `Counter` or `Timer`. Never use user IDs, order IDs, exception messages, or raw SQL as labels due to high cardinality.

### 5.3. Tracing Across Transaction Boundaries

Attach spans or events for:

~~~text
HTTP POST /reservations
 ├─ application.reserveInventory
 │   ├─ tx.begin
 │   ├─ repository.findForUpdate
 │   ├─ repository.flush
 │   └─ tx.commit
 └─ response
~~~

Exact span names and structure depend on the tracing library. Intervals between spans distinguish Java execution time from JDBC or database waits. Correlating failure timestamps with DB lock snapshots is far more valuable than reading a stack trace after the blocker has vanished.

## 6. Direct Database-Side Diagnostics

### 6.1. PostgreSQL: Finding Waiting and Blocking Sessions

The following query identifies currently blocked sessions, transaction ages, and blocking processes:

~~~sql
SELECT
    a.pid,
    a.usename,
    a.application_name,
    a.state,
    now() - a.xact_start AS transaction_age,
    now() - a.query_start AS query_age,
    a.wait_event_type,
    a.wait_event,
    pg_blocking_pids(a.pid) AS blocking_pids,
    left(a.query, 200) AS query_sample
FROM pg_stat_activity AS a
WHERE cardinality(pg_blocking_pids(a.pid)) > 0
ORDER BY a.query_start NULLS LAST;
~~~

This relies on `pg_stat_activity` and `pg_blocking_pids`; visibility of other sessions' SQL depends on PostgreSQL privileges. `query_sample` may contain sensitive data, so restrict access and never dump raw SQL automatically to public logs.

To inspect long-running or idle-in-transaction sessions:

~~~sql
SELECT
    pid,
    application_name,
    state,
    now() - xact_start AS transaction_age,
    wait_event_type,
    wait_event
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start ASC;
~~~

Key metrics and indicators:

- `pg_stat_database.deadlocks`: per-database deadlock counter; compute deltas over time.
- `pg_locks`: held/requested locks; join with session views for deeper inspection.
- `pg_stat_statements` (if extension installed and permitted): normalized SQL execution statistics.
- PostgreSQL logs: enable lock wait/deadlock logging appropriately; weigh overhead of `log_lock_waits` and `deadlock_timeout`.
- `lock_timeout`, `statement_timeout`, `idle_in_transaction_session_timeout`: three distinct limits.

Illustrative configuration scoped to **one transaction**:

~~~sql
BEGIN;
SET LOCAL lock_timeout = '2s';
SET LOCAL statement_timeout = '8s';
-- controlled update operations
COMMIT;
~~~

`SET LOCAL` applies to the current transaction. If `lock_timeout` is greater than or equal to `statement_timeout`, the statement timeout may fire first, obscuring lock contention. Choose settings based on SLOs and empirical evidence.

**Never terminate other users' backends arbitrarily.** Canceling queries or terminating sessions can roll back critical work. In production incidents, verify owner, transaction age, and business impact before intervening. The lasting fix is optimizing the code path holding locks too long.

### 6.2. MySQL / InnoDB

On MySQL 8, lock state can be inspected via `performance_schema.data_locks` and `performance_schema.data_lock_waits`. Systems with the `sys` schema provide a friendlier `sys.innodb_lock_waits` view:

~~~sql
SELECT *
FROM sys.innodb_lock_waits;
~~~

Other commonly used sources:

- `SHOW ENGINE INNODB STATUS`: InnoDB status and recent deadlock details.
- `performance_schema.events_statements_*`: statement traces when enabled.
- `information_schema.innodb_trx`: active InnoDB transaction state.
- Database monitoring counters for deadlocks, lock waits, and connections.

Distinguish `innodb_lock_wait_timeout` from statement timeouts or application timeouts. Lock wait timeout may roll back only the current statement, whereas a deadlock typically causes InnoDB to roll back the chosen victim transaction; the application must check transaction validity before continuing.

### 6.3. Oracle Database and Other DBMSs

On Oracle, views like `V$SESSION`, `V$LOCK`, and `V$SQL` help pinpoint waiting sessions, blockers, and SQL with appropriate permissions. Errors like `ORA-00060` (deadlock detected) or `ORA-00054` (resource busy when a lock cannot be acquired) are useful signals, though they must be cross-checked against actual activity. Never extrapolate SQL/PostgreSQL timeouts or error codes directly to another DBMS.

When switching dialects, drivers, or databases, maintain a mapping table of **vendor error code/SQLState → incident category → handling policy** tailored to the operating environment.

## 7. Optimistic Locking to Detect Lost Updates

### 7.1. Using `@Version`

This is a common way to detect two transactions concurrently modifying an entity without holding pessimistic locks from read time.

~~~java
@Entity
@Table(name = "inventories")
public class Inventory {
    @Id
    private Long id;

    @Version
    private long version;

    @Column(nullable = false)
    private int availableQuantity;

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (availableQuantity < quantity) {
            throw new IllegalStateException("insufficient stock");
        }
        availableQuantity -= quantity;
    }
}
~~~

Conceptually, the ORM generates an update equivalent to:

~~~sql
UPDATE inventories
SET available_quantity = :next_quantity,
    version = :next_version
WHERE id = :id
  AND version = :expected_version;
~~~

If affected row count mismatches expectations because the version changed, Hibernate/JPA throws an optimistic locking failure. Business implications:

- Prevent silent overwrites of concurrent updates.
- Return a conflict to the client to reload data, or perform a controlled retry.
- When retrying, reload the entity in a **new transaction** and re-run business validations—never simply re-apply stale values.

For public APIs, `409 Conflict` is often suitable for business state conflicts. For missing version/precondition headers such as `If-Match`, apply corresponding HTTP precondition semantics if defined by the API; HTTP status codes should not be dictated solely by exception class names.

### 7.2. Caution with JPQL Bulk Updates and Native Updates

Bulk JPQL such as:

~~~java
@Modifying
@Query("update Inventory i set i.availableQuantity = :value where i.id = :id")
int overwriteQuantity(@Param("id") Long id, @Param("value") int value);
~~~

does not perform per-entity dirty checking like managed entity updates; bulk updates also **do not automatically enforce optimistic version checks per entity** the way standard entity updates do. If the application relies on versioning, explicitly include version predicates and increments, or use managed entities.

Example compare-and-set by version:

~~~java
@Modifying(clearAutomatically = true, flushAutomatically = true)
@Query("""
    update Inventory i
       set i.availableQuantity = :newValue,
           i.version = i.version + 1
     where i.id = :id
       and i.version = :expectedVersion
    """)
int compareAndSetQuantity(
    @Param("id") Long id,
    @Param("expectedVersion") long expectedVersion,
    @Param("newValue") int newValue
);
~~~

If zero rows are updated, the service must investigate: the ID may not exist or the version may have changed. For certain version types (such as timestamps), arithmetic increment is inappropriate; design the query for the actual version type.

After bulk updates/native DML, entities with the same ID already loaded in the persistence context may **not reflect the new data**. `clearAutomatically = true` clears the context afterward, though unflushed changes must be considered; above, `flushAutomatically = true` flushes prior to execution. When other managed objects must be retained, consider `refresh` or separate transaction boundaries rather than clearing everything indiscriminately.

## 8. "Data Synchronization Errors" Can Occur at Many Layers

Before fixing, identify which data is being synchronized and the intended consistency model.

| Sync Layer | Example Discrepancy | Common Cause |
| --- | --- | --- |
| Entity and persistence context | Managed entity holds stale value after bulk update | First-level cache, bulk queries bypassing entity state |
| Concurrent transactions | Two requests write concurrently and lose an update | Missing version or atomic predicate |
| Cache and database | Application cache returns stale copy | TTL, invalidation timing, cache key, or eviction point |
| Primary and read replica | Read-after-write sees old state | Replica lag and read query routing |
| Database and message broker | DB committed but event not published | Non-atomic dual write |
| Multiple consumers/systems | Duplicate or out-of-order events received | Retry delivery, redelivery, competing consumers |
| Migration/backfill jobs | Missing rows, overwritten newer data | Bad checkpoints, race with online traffic, batch rollbacks |

### 8.1. Read-After-Write on Replicas

A write committed on primary does not guarantee a subsequent query hitting a read replica sees the same data immediately. In APIs requiring **read-your-writes**, route confirmation reads to primary or use an appropriate consistency token mechanism. Lowering cache TTL does not eliminate replica lag at the data source.

Monitor replica lag, replication errors, WAL/binlog positions, backlog, and catch-up duration. Specific metrics depend on the database engine and managed service.

### 8.2. DB and Event Synchronization: Transactional Outbox

An error-prone design:

~~~text
1. UPDATE order in DB
2. COMMIT DB
3. publish OrderConfirmed to broker
   ↳ process crashes at step 3 => DB changed but event lost
~~~

With **Transactional Outbox**, the same transaction writes both business data and an event record to an outbox table:

~~~text
BEGIN
  UPDATE purchase_orders ...;
  INSERT INTO outbox_events(event_id, aggregate_id, event_type, payload, ...)
    VALUES (...);
COMMIT

Outbox publisher / CDC:
  read committed rows → publish event → record progress
~~~

This guarantees the intent to emit an event is stored atomically with the database change, yet **does not automatically provide exactly-once delivery on the consumer side**. Publishers may emit duplicates after crashes/retries, so consumers must deduplicate by `event_id` or idempotency key, handle per-aggregate ordering where required, and support replay.

Note: do not mark events as "published" before broker confirmation. For polling publishers, design state transitions/retries for crashes between publishing and updating the outbox table; for CDC, manage offsets and connector state.

### 8.3. Reconciling and Recovering Discrepancies

Metrics saying "consumer is running" and "zero exceptions" do not prove data accuracy. Periodically reconcile authoritative sources against destinations:

- Record counts by time window/status.
- Business value sums (e.g., total amounts), controlling for rounding/currency units.
- Group checksums/hashes with canonicalized input formatting.
- `updated_at` watermarks, versions, or sequences/offsets to detect missed updates.
- Pending, retried, and dead-letter event counts plus oldest event age.
- Reconciliation outcomes tracked by `jobId`, data range, and repaired row counts.

When mismatches occur, record the **source of truth**, business keys, time range, checkpoints, and mismatch classification first. Repair jobs should support dry-run mode, per-batch logging, safe re-execution, and guards against overwriting newer transactions.

## 9. Safe Operations During Schema Migrations and Backfills

Migrations are sensitive because old/new application versions may run concurrently and DDL may wait on locks or block DML depending on the database. Practical safeguards follow.

### 9.1. Expand → Backfill → Switch → Contract

1. **Expand:** add tables/columns or structures compatible with currently running app versions; evaluate DDL lock impact.
2. **Deploy compatible application:** read/write per defined strategy; do not assume all instances update simultaneously.
3. **Backfill:** convert historical data in small checkpointed batches; throttle resource usage.
4. **Validate:** reconcile row counts and values, checking new data written during backfill.
5. **Switch:** move application to new read/write paths after verification.
6. **Contract:** drop old structures in a later release once no code depends on them and a recovery path exists.

For instance, instead of adding a `NOT NULL` column with complex computation and updating the whole table in one transaction, add it nullable first, backfill incrementally, verify, and tighten constraints according to DB capabilities. Adding constraints or indexes may require engine-specific online strategies.

### 9.2. Checkpointed Batched Backfills

Illustrative pseudo-code:

~~~java
long cursor = checkpointRepository.lastProcessedId(jobId);

while (true) {
    List<Long> ids = sourceRepository.findNextIdsAfter(cursor, 500);
    if (ids.isEmpty()) {
        break;
    }

    // Execute batch in an independent transaction.
    batchService.migrateIds(ids);

    // Record checkpoint matching the successfully committed batch;
    // checkpoints must be designed for safe crash recovery.
    cursor = ids.get(ids.size() - 1);
    checkpointRepository.saveProgress(jobId, cursor);
}
~~~

This pseudo-code is illustrative, not a complete implementation: reading IDs, committing batches, and persisting checkpoints must be ordered safely. If checkpoints persist separately after commit, a crash may re-run a batch, so the backfill operation must be **idempotent**. If checkpoints share the batch transaction, consider isolation and resume semantics. Never use offset pagination on mutating datasets where rows may be skipped or duplicated; stable keyset cursors are easier to resume.

Each batch should:

- Bound row count and transaction duration.
- Only write unmigrated rows or guard against overwriting newer updates.
- Log counts of rows read/updated/skipped/failed alongside checkpoints.
- Include throttle or pause thresholds if production latency/lock waits breach limits.
- Isolate retries for batches hitting deadlocks/timeouts after rollback.
- Distinguish "attempted" from "committed successfully."

### 9.3. Migration Tools May Acquire Locks Themselves

Flyway and Liquibase coordinate migration execution; locking the schema history/changelog table or database lock depends on the tool and engine. When multiple instances start concurrently, monitor which instance is migrating, lock errors, and wait times. Never run manual migration scripts concurrently without coordination.

For example, PostgreSQL supports `CREATE INDEX CONCURRENTLY` to minimize write impact in many scenarios, but it **cannot run inside a standard transaction block**. The migration runner must be configured appropriately per migration and database. Do not apply verbatim to MySQL/Oracle since syntax and locking differ.

### 9.4. Signals to Pause or Throttle Backfills

If during backfill request p99 spikes, lock waits surge, pools approach exhaustion, replica lag climbs steadily, or deadlocks exceed baseline, immediately prioritize reducing concurrency/batch size and diagnosing root cause. Never add more workers "to finish faster" when the database already shows saturation.

## 10. Designing Retry Policies at the Right Boundary

Not every transient error should be retried automatically. For deadlocks or certain lock/transient connection failures, retries help when:

- The failed transaction has ended and the next attempt starts a **new transaction**.
- The entire action is safe to re-run or carries an idempotency key.
- Attempts are bounded with backoff and jitter.
- No stale entities or broken persistence contexts are reused.
- Metrics track attempt counts, recovery rates, and database impact.

Service boundary example:

~~~java
@Service
public class ReservationCommandService {
    private final ReservationTxService txService;

    public ReservationCommandService(ReservationTxService txService) {
        this.txService = txService;
    }

    public void reserve(String requestId, Long inventoryId, int quantity) {
        // Outer layer coordinates retries per configured policy.
        // Each call through the Spring proxy below opens a new transaction.
        txService.reserveOnce(requestId, inventoryId, quantity);
    }
}

@Service
public class ReservationTxService {
    @Transactional
    public void reserveOnce(String requestId, Long inventoryId, int quantity) {
        // Check requestId to prevent duplicate processing; reload Inventory;
        // check stock; persist reservation and business data.
    }
}
~~~

This structure illustrates **transaction boundaries** only; retry logic is not yet implemented here. When using Spring Retry or Resilience4j, define advice/transaction ordering, retryable exception types, and test post-commit crash cases. Specifically, if a request times out after the DB committed while the response was lost, a client retry can duplicate the transaction; idempotency keys must be validated and enforced by unique constraints or equivalent mechanisms.

### 10.1. Mapping Errors to Appropriate API Responses

Common considerations:

| Scenario | Commonly Considered Response | Client Payload |
| --- | --- | --- |
| Optimistic version conflict | `409 Conflict` | Data changed; request reload or reconciliation |
| Invalid business state | `409` or `422` per API contract | Business reason, stable error code |
| Transient lock error after retries exhausted | `503 Service Unavailable` or agreed code | Retry later if request is idempotent |
| DB unavailable / pool exhausted | `503` | Temporary error; do not leak internal details |
| Slow query or upstream timeout | `504` at gateway or layer-appropriate status | Timeout notice and request ID |

These are design guidelines, not mandatory HTTP mappings for every application. Never expose SQL, stack traces, connection strings, or internal lock details in responses.

## 11. Production Incident Runbook

### Step 1 — Determine Blast Radius

Record start time, environment, application version, DB node, latest migration/release, affected endpoints, error rates, p95/p99, pool status, and retry rates. Determine whether the issue hits all requests or specific IDs/tenants/partitions.

### Step 2 — Narrow Down Error Category

From exceptions and database error codes, classify whether it is an optimistic conflict, deadlock, lock timeout, query timeout, pool timeout, network failure, or data discrepancy. If only a generic `TimeoutException` is logged, add log correlation and root causes instead of guessing.

### Step 3 — Capture Contemporaneous Evidence

Collect traces, slow queries/transactions, blocker/victim lists, execution plans, deadlock logs, and migration/consumer states. Lock graphs change rapidly, so capture metrics close to the failure timestamp.

### Step 4 — Mitigate Impact

If backfills or reports saturate the DB, throttle concurrency or pause jobs via operational procedures. For hot endpoints, inspect queries/indexes, transaction scopes, and contending requests. Intervene in SQL sessions only when rollback consequences are understood.

### Step 5 — Recover and Verify Correctness

For deadlocks/timeouts, verify failed transactions rolled back before conditional retries. For sync errors, reconcile source and target, then replay/rebuild within exact scope. Always verify zero duplicate processing, lost data, or overwritten newer updates.

### Step 6 — Fix Root Cause and Configure Alerts

Fix lock acquisition order, optimize queries/indexes, split transactions, add versioning, tune pool/timeout policies, or add outbox/idempotency. Alert on error rates and sustained duration relative to baseline; avoid paging on isolated optimistic conflicts that represent normal business contention.

## 12. Operational Dashboard Metrics

A useful dashboard aligns metrics **over time** so operators see cause-and-effect:

| Group | Priority Metrics | Question Answered |
| --- | --- | --- |
| Traffic/API | Requests/s, error rate, p95/p99 | When did the incident begin impacting users? |
| Transaction | Commits/rollbacks, duration, long-open transactions | Are transactions holding resources too long? |
| SQL/Lock | Slow queries, lock waits, deadlocks, blocker counts | Which query or object is contended? |
| Pool/DB | Active/idle/pending connections, DB CPU/IO, session counts | Is the bottleneck at the pool or the DB? |
| Migration | Batch progress, checkpoint age, batch latency, retry rate | Is a job stuck, looping, or causing abnormal load? |
| Sync | Event backlog, oldest event age, replica lag, mismatch count | Has data caught up and is it accurate? |

Thresholds must be calibrated to each system's SLA/SLO, traffic profile, and seasonality. Relative rules like "p99 doubled vs same-hour baseline", "continuous deadlocks over the observation window", or "oldest pending event age exceeds sync target" are usually far more useful than a rigid threshold across all services. Combining burn rates or sustained durations reduces alert noise.

### Suggested Pre-Release Testing Workflow

Spin up an integration environment with a real database and run concurrent scenarios: two transactions updating the same `@Version` entity; two transactions acquiring locks in reverse order; one session intentionally holding a lock while another queries; a consumer redelivering the same event; a batch backfill killed mid-checkpoint. Verify **business outcomes**, row counts, transaction rollbacks, and metrics—not just whether exceptions occurred.

## 13. Misconceptions to Avoid

**"When timeouts happen, raising the timeout fixes it."** Raising limits may just delay failures and hold connections longer. Identify whether the timeout occurs at the pool, query, lock, or transaction layer.

**"With optimistic locking enabled, conflicts won't happen."** `@Version` **detects** concurrent updates; conflicts still happen and must be handled by business logic.

**"A deadlock means the database is broken."** Deadlocks are contention phenomena that can occur in transactional systems. What matters is deadlock rate, recovery handling, and data access ordering.

**"You can retry immediately inside the failed transaction."** Many failures trigger rollback or mark the transaction rollback-only. Retries must run with fresh state in a valid new transaction.

**"Data inside entities always matches the DB."** Persistence contexts can hold stale state after bulk updates or concurrent commits. Caches and replicas introduce other forms of stale reads.

**"Successful event publishing means all services are synchronized."** Events may remain unprocessed, duplicated, or failed at consumers. Monitor lag, checkpoints, DLQs, and reconciliation.

**"Backfills can just restart from the beginning on error."** If source data is changing, restarting without idempotency/version guards can overwrite newer updates or duplicate records.

## Conclusion

Stable JPA operations require visibility across three layers: **application** (traces, exceptions, transactions), **database** (lock graphs, slow queries, sessions, connections), and **data flows** (versions, events, checkpoints, reconciliation). For lock errors, identify who holds the lock and reduce contention windows; for timeouts, pinpoint which layer expired; for synchronization drift, establish the source of truth and recover via safely re-runnable operations. During migrations, short transactions, checkpointed batches, compatible schemas, and data verification prevent issues from cascading into user-facing outages.
