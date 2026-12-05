# Lock Contention During Writes in Spring Batch

## 1. When 32 Workers Fight Over the Same Data Row

A financial system processes tens of millions of transactions with Spring Batch. The job is split into 32 time-range partitions; workers read independently and update an account balance summary table. After scaling from 4 to 32 workers, the system exhibits:

- Low worker CPU despite high thread counts, while total job runtime climbs.
- Many `active` PostgreSQL sessions, most waiting on `Lock` or `transactionid`.
- Concurrent `UPDATE account_balances SET balance_cents = ... WHERE account_id = 42` transactions queuing up.
- Several chunks failing with deadlocks or `lock_timeout`; retries amplify the load.
- JDBC connection pools exhausting quickly because threads borrow connections and **hold them while waiting on locks**.

Inputs were cleanly partitioned into disjoint slices, yet every partition can still write to **the exact same aggregate account**. **Partitioning inputs does not automatically partition write keys.**

This lesson, **"Lock Contention During Writes,"** sits in the **Database scaling** chapter of `SPRING_BATCH_SCALING_OPERATIONS`. The module focuses on scaling Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed architectures while profiling bottlenecks, guaranteeing thread safety, handling retries/restarts, operating jobs, and matching architecture to physical resources.

After this lesson, you will be able to:

1. Distinguish **lock waits**, **deadlocks**, **lost updates**, **optimistic conflicts**, and **pool starvation**.
2. Explain why MVCC does not eliminate locking when multiple writers modify the same data.
3. Identify hot rows, lock blockers, and long-running transactions using PostgreSQL telemetry.
4. Design partitions around **write keys** rather than read time windows alone.
5. Apply deterministic lock ordering, short transactions, immutable ledgers, and idempotency.
6. Recognize when `SKIP LOCKED` fits and when it must never be used to silently skip records.
7. Choose concurrency, chunk sizes, retries/backoff, and restart tests based on evidence.

Examples focus on **Java 17+, Spring Batch 5.2.x, Spring Boot 3.x, and PostgreSQL**. Contention principles apply to other RDBMS engines too, though **lock modes, isolation levels, SQL syntax, and diagnostic views differ**; do not treat PostgreSQL commands as portable SQL.

## 2. Understanding Database Lock Contention Correctly

**Lock contention** occurs when one transaction holds or requests a lock that another transaction needs in an incompatible mode. The arriving transaction must wait, fail on timeout, or be chosen as a deadlock victim.

PostgreSQL uses **MVCC** so standard reads generally do not block concurrent writes the way traditional locking models do. However, MVCC **does not** allow two transactions to update the same row without coordination:

- `UPDATE`/`DELETE` and `SELECT ... FOR UPDATE` can contend on row-level locks.
- `INSERT` with `UNIQUE`/`PRIMARY KEY` constraints or `ON CONFLICT` can block waiting on another uncommitted transaction inserting the same key.
- Foreign key validation, DDL, and table/tuple locks in various modes also introduce waits.
- Some bottlenecks surface as `LWLock`, I/O, buffer contention, or CPU—**not** everything is a row lock.

### Commonly Confused Concepts

| Phenomenon | What happens | Appropriate response |
|---|---|---|
| **Lock wait** | Transaction B waits for A to release a lock | Identify blocker, shorten lock hold time, reduce hot-key frequency |
| **Deadlock** | A waits for B and B waits for A, forming a cycle | DB aborts one transaction; fix lock ordering and run bounded **whole-transaction** retries |
| **Lost update** | App reads a stale value and overwrites another transaction's update | Use atomic SQL updates, versioned optimistic locking, or appropriate row locks |
| **Serialization failure** | DB requires retry because execution schedule violates isolation rules | Retry the rolled-back transaction unit per policy |
| **Pool starvation** | Threads block waiting to borrow JDBC connections | Measure active/pending and transaction hold times; may be a **symptom** of lock contention |
| **Hot row/key** | Many workers repeatedly update one business key | Redesign write ownership/aggregation to remove single-row fan-in |
| **Index/unique contention** | Concurrent writes hit unique keys or hot index pages | Measure conflict patterns; tune keys, indexes, and batching |

**Never conclude lock contention from high `active connections` alone.** Correlate PostgreSQL wait events, blocking sessions, SQL/transaction duration, and the number of workers touching the same keys.

## 3. Timeline: Transactions Waiting on a Hot Row

Suppose we have a table:

~~~sql
CREATE TABLE account_balances (
    account_id    BIGINT PRIMARY KEY,
    balance_cents BIGINT NOT NULL DEFAULT 0
);

INSERT INTO account_balances(account_id, balance_cents)
VALUES (42, 100000);
~~~

Two transactions attempt to credit `account_id=42`:

~~~mermaid
sequenceDiagram
    participant A as Worker A / Tx A
    participant D as PostgreSQL row account_id=42
    participant B as Worker B / Tx B
    A->>D: BEGIN; UPDATE balance += 500
    Note over A,D: Tx A holds row lock until commit/rollback
    B->>D: BEGIN; UPDATE balance += 200
    Note over B,D: Tx B waits on incompatible lock
    A->>D: COMMIT
    D-->>B: Can proceed with UPDATE
    B->>D: COMMIT
~~~

Whether write transactions arrive from 4 workers or 32 workers, **one hot row still updates sequentially at the point of contention**. Adding workers only lengthens lock queues and connection hold times.

### Manual Two-Session Demonstration (Staging Only)

**Session A:**

~~~sql
BEGIN;
UPDATE account_balances
SET balance_cents = balance_cents + 500
WHERE account_id = 42;
-- Keep transaction uncommitted to observe.
~~~

**Session B, concurrently:**

~~~sql
BEGIN;
UPDATE account_balances
SET balance_cents = balance_cents + 200
WHERE account_id = 42;
-- Blocks until A COMMITs/ROLLBACKs.
COMMIT;
~~~

Return to **Session A** and run `COMMIT`. Session B then proceeds and commits. Never leave Session A open long in production for testing, as it blocks jobs and other applications.

### Atomic Increment vs. Stale Read–Modify–Write

~~~sql
-- Preferred for simple balance increments:
UPDATE account_balances
SET balance_cents = balance_cents + :deltaCents
WHERE account_id = :accountId;
~~~

This expression update is coordinated by database locking/transactions, unlike reading a balance in application code, computing outside the DB, and overwriting with a constant:

~~~text
Thread A reads balance=100
Thread B reads balance=100
A writes balance=110
B writes balance=120
=> Wrong if business logic expects 100+10+20=130.
~~~

Wrapping Java code in `@Transactional` **does not** prevent lost updates if the app performs stale read–modify–write without proper isolation, locking, or versioning. Use atomic SQL, optimistic versioning, or pessimistic locking according to business invariants.

## 4. Why a Partitioned Batch Plan Still Collides on Locks

~~~mermaid
flowchart TB
    M[Partition manager] --> PA["Window A: 00–06h"]
    M --> PB["Window B: 06–12h"]
    M --> PC["Window C: 12–18h"]
    PA --> WA[Worker A]
    PB --> WB[Worker B]
    PC --> WC[Worker C]
    WA --> RA["UPDATE account 42"]
    WB --> RB["UPDATE account 42"]
    WC --> RC["UPDATE account 42"]
    RA --> H[(Hot row: account_id 42)]
    RB --> H
    RC --> H
~~~

Three workers **read disjoint events** yet concurrently fight over the balance row of the same account.

| Input partition scheme | Prevents write contention? | Why |
|---|---|---|
| By time | **Not by default** | Same account/customer appears across multiple time windows |
| By event ID | **Not by default** | Different event IDs can update the same aggregate key |
| By file | **Not by default** | Two files may contain the same business key |
| By tenant | **Possibly**, if write keys also isolate per tenant | Global shared tables/rows can still contend |
| By `account_id` or write-key hash | **Usually better** | Each account belongs to a single worker/partition in the job |
| By time + account bucket | **Conditionally** | Must ensure one account isn't written concurrently across windows or redesign writes |

**Do not equate separating reader state with separating write sets.** `@StepScope` gives each `StepExecution` its own reader state/cursor, yet singleton or multiple writers can still update **the exact same row in the database**.

### A Useful Write-Conflict Graph

Treat each partition as a node; connect two partitions if they can write to the same key:

~~~text
Partition 0: account {1, 2, 42}
Partition 1: account {3, 42, 77}
Partition 2: account {42, 88}

Conflict edges:
0 -- 1 (account 42)
0 -- 2 (account 42)
1 -- 2 (account 42)
~~~

If a single key spans dozens of partitions, adding workers only queues more concurrent transactions. The real fix is **changing write ownership or data flow**, not just tuning pool size.

## 5. Longer Transactions Hold Locks Longer

In standard transactions, row locks acquired by `UPDATE` persist until **COMMIT or ROLLBACK**. A long chunk transaction not only increases lock waits but pins a JDBC connection, risking cascading pool starvation.

~~~text
BEGIN TRANSACTION
  UPDATE hot account row
  process 1,000 more items
  call HTTP API taking 12 seconds
  write more business rows
COMMIT
~~~

If a connection is borrowed and a row lock is acquired before the HTTP call, other workers may stall for the full 12 seconds. Scaling concurrency simply lengthens lock queues and ties up connections doing no useful work.

### Relationship to Chunk Size

Spring Batch chunk-oriented steps process a group of items and commit together. `chunk(1000)` does **not** open 1,000 connections, though it can keep transactions open longer than `chunk(100)` for the same logic and write volume.

| Design | Potential benefit | Risk |
|---|---|---|
| Small chunks | Short transactions, fewer items retried on rollback | More commits, metadata updates, and round trips |
| Large chunks | Leverages JDBC batching / lowers commit overhead | Locks held longer, expensive rollbacks/retries |
| Network calls inside transaction | Looks simple in code | Network stalls while holding connections and locks |
| Writer upserting shared aggregate row | Near-real-time summary balances | Hot rows and lock waits scale with workers |
| Append-only writes then separate aggregation | Eliminates concurrent worker collisions on mutable rows | Adds aggregation stage and consistency management |

### Avoiding Slow HTTP/API Calls Inside Transactions

~~~java
// Illustrative anti-pattern, not a standalone Java class:
@Transactional
public void applyAndNotify(LedgerEvent event) {
    jdbcTemplate.update(
            "UPDATE account_balances "
          + "SET balance_cents = balance_cents + ? "
          + "WHERE account_id = ?",
            event.deltaCents(), event.accountId());

    remoteBillingApi.send(event); // May hold row locks while waiting on the network.
}
~~~

One pattern is a **transactional outbox**: the transaction writes business state plus an outbox event in the same database, commits, and a separate relay delivers messages/API calls with an idempotency key. This **shortens lock hold times** and keeps external brokers/APIs outside the DB transaction.

**Moving a side effect async does not automatically achieve exactly-once delivery.** You still need an outbox schema, event IDs, consumer deduplication, and durable retries.

## 6. Workers Locking in Opposite Orders Cause Deadlocks

Two transactions both need to update accounts A and B:

~~~text
Tx 1: lock account 10
Tx 2: lock account 20
Tx 1: request lock account 20 -> waits on Tx 2
Tx 2: request lock account 10 -> waits on Tx 1
=> deadlock cycle; PostgreSQL aborts one transaction
~~~

~~~mermaid
flowchart LR
    T1["Tx 1 holds row 10"] -->|Waits for row 20| T2["Tx 2 holds row 20"]
    T2 -->|Waits for row 10| T1
~~~

In PostgreSQL, deadlocks normally raise SQLSTATE **`40P01`**. The database detects the cycle and aborts one transaction so the other can proceed. This differs from a one-way **lock wait** where one transaction simply waits for another to commit.

### Key Rule: Always Acquire Locks in a Deterministic Order

Whenever a transaction must lock multiple accounts, canonicalize lock acquisition by ascending `account_id`, **regardless of transfer direction**:

~~~text
Transfer 10 -> 20: lock 10, lock 20
Transfer 20 -> 10: lock 10, lock 20
~~~

Consistent ordering eliminates application-induced lock-inversion cycles, though it **does not guarantee zero deadlocks overall** since indexes, foreign keys, triggers, or other SQL/code paths might still introduce cycles.

### Java Example Using Spring Transactions and Lock Ordering

~~~java
import java.util.List;
import java.util.stream.Stream;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AccountTransferService {
    private final JdbcTemplate jdbcTemplate;

    public AccountTransferService(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @Transactional
    public void transfer(long sourceId, long targetId, long cents) {
        if (sourceId == targetId || cents <= 0) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        List<Long> ids = Stream.of(sourceId, targetId)
                .sorted()
                .toList();

        // Every transaction locks rows in ascending account_id order.
        for (long accountId : ids) {
            Long existing = jdbcTemplate.queryForObject(
                    "SELECT account_id FROM account_balances "
                  + "WHERE account_id = ? FOR UPDATE",
                    Long.class, accountId);
            if (existing == null) {
                throw new IllegalStateException("Missing account");
            }
        }

        int debited = jdbcTemplate.update("""
                UPDATE account_balances
                SET balance_cents = balance_cents - ?
                WHERE account_id = ? AND balance_cents >= ?
                """, cents, sourceId, cents);
        if (debited != 1) {
            throw new IllegalStateException("Insufficient balance");
        }

        int credited = jdbcTemplate.update("""
                UPDATE account_balances
                SET balance_cents = balance_cents + ?
                WHERE account_id = ?
                """, cents, targetId);
        if (credited != 1) {
            throw new IllegalStateException("Missing target");
        }
    }
}
~~~

This is a **lock-ordering demonstration**, not a production transfer engine: it lacks a **transfer ID/idempotency key**, audit journal, amount limits, authorization, overflow checks, and business-policy enforcement. Do not use it directly as a restartable batch writer without adding those safeguards.

`@Transactional` only intercepts calls routed through the Spring-managed proxy, and `JdbcTemplate` must use the matching `DataSource` and transaction manager. In multi-`DataSource` setups, specify the right transaction manager explicitly. Never call `this.transfer(...)` from within the same class expecting proxy interception.

## 7. Idempotent Event Design Still Has Hot Rows

Suppose each event carries a unique `event_id`. A transaction must:

1. Accept each `event_id` at most once.
2. For a new event, add `delta_cents` to the account balance.
3. For a replayed event, never apply the delta a second time.

Reuse the `account_balances` table from Section 3 (do not re-run its `CREATE TABLE`). Add a table recording processed events:

~~~sql
CREATE TABLE processed_ledger_events (
    event_id BIGINT PRIMARY KEY,
    account_id BIGINT NOT NULL
        REFERENCES account_balances(account_id),
    delta_cents BIGINT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_ledger_events_account_time
    ON processed_ledger_events (account_id, occurred_at, event_id);
~~~

A single SQL statement can enforce idempotency and update the balance **in the same statement and transaction**:

~~~sql
WITH accepted AS (
    INSERT INTO processed_ledger_events
        (event_id, account_id, delta_cents, occurred_at)
    VALUES
        (:eventId, :accountId, :deltaCents, :occurredAt)
    ON CONFLICT (event_id) DO NOTHING
    RETURNING account_id, delta_cents
)
UPDATE account_balances AS b
SET balance_cents = b.balance_cents + a.delta_cents
FROM accepted AS a
WHERE b.account_id = a.account_id;
~~~

**Why is this statement useful?** If `event_id` was already inserted by a committed transaction, the `accepted` CTE yields zero rows, so the `UPDATE` adds nothing again. If the event is new, both marker insertion and balance increment belong to the same transaction; if it rolls back, both roll back.

**Limitations:**

- If two distinct new events share `account_id=42`, both still contend for the `account_balances(42)` row lock.
- `ON CONFLICT DO NOTHING` does **not** mean zero lock waiting: a unique-key collision with an uncommitted transaction blocks until that transaction commits or rolls back.
- Duplicate `event_id`s with differing payloads must not be silently ignored in strict domains; validate checksums/business invariants to catch corruption.
- Do not use this schema for complex invariants or retroactive event corrections without versioning/compensating entries.
- If the same transaction also calls external APIs, this SQL does not make non-DB side effects idempotent.

### Illustrative Spring Batch JDBC Writer

~~~java
import java.time.OffsetDateTime;
import javax.sql.DataSource;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

record LedgerEvent(
        long eventId,
        long accountId,
        long deltaCents,
        OffsetDateTime occurredAt) {}

@Configuration
public class LedgerWriterConfiguration {
    @Bean
    public JdbcBatchItemWriter<LedgerEvent> ledgerWriter(
            DataSource businessDataSource) {

        return new JdbcBatchItemWriterBuilder<LedgerEvent>()
                .dataSource(businessDataSource)
                .sql("""
                    WITH accepted AS (
                        INSERT INTO processed_ledger_events
                            (event_id, account_id, delta_cents, occurred_at)
                        VALUES
                            (:eventId, :accountId, :deltaCents, :occurredAt)
                        ON CONFLICT (event_id) DO NOTHING
                        RETURNING account_id, delta_cents
                    )
                    UPDATE account_balances AS b
                    SET balance_cents = b.balance_cents + a.delta_cents
                    FROM accepted AS a
                    WHERE b.account_id = a.account_id
                    """)
                .itemSqlParameterSourceProvider(e ->
                        new MapSqlParameterSource()
                                .addValue("eventId", e.eventId())
                                .addValue("accountId", e.accountId())
                                .addValue("deltaCents", e.deltaCents())
                                .addValue("occurredAt", e.occurredAt()))
                .assertUpdates(false)
                .build();
    }
}
~~~

`assertUpdates(false)` is needed here because a duplicate event yields **0 rows updated**, which is the intended outcome of the idempotency guard. Still integration-test `JdbcBatchItemWriter` with real PostgreSQL to verify update counts, transaction boundaries, and checkpoints.

**This does not eliminate lock contention**—it makes **duplicates and restarts safe**. On a hot account, a thousand workers executing this CTE still line up behind the same balance row.

## 8. Redesigning Writes: Immutable Events First, Aggregation Second

One way to alleviate hot rows is **not updating aggregate rows directly inside every ingest worker**:

~~~mermaid
flowchart LR
    A[Worker partition 0] --> E[(Append-only ledger)]
    B[Worker partition 1] --> E
    C[Worker partition 2] --> E
    E --> G[Aggregate by account_id or bucket]
    G --> S[(account_balances / projections)]
~~~

During ingest, workers insert **keyed immutable events**, avoiding collisions on aggregate rows. A downstream stage aggregates events and updates balances **per account**, either assigning one owner/worker per account or running version-checked batch updates.

### Comparing Approaches

| Approach | Benefit | Trade-off |
|---|---|---|
| Every event updates `account_balances` inline | Near-real-time balances | Hot rows, lock waits grow with worker count |
| Write immutable events then aggregate | Ingest writers avoid aggregate-row collisions; strong audit trail | Eventual consistency, extra stage and watermark management |
| Partition by `account_id` | One account handled by one worker per job | Mega-accounts cause partition skew; other jobs may still collide |
| Aggregate per account group | Fewer updates to the same row | Must ensure batch updates never miss events |
| Sharded counters / per-bucket totals | Reduces single-row fan-in | More complex reads/rollups; consistency semantics must be clear |

**An immutable ledger is not immune to all contention**: primary/unique indexes, foreign keys, index page hotspots, and storage throughput can still bottleneck. It shifts contention from one mutable aggregate row to a more distributed insert workload; always measure in practice.

### Partitioning by Write Key Instead of Time

If the aggregation step assigns one partition per bucket:

~~~sql
-- When account_id is a non-negative integer and bucketCount is fixed:
WHERE MOD(account_id, :bucketCount) = :bucketId
~~~

Buckets must be **disjoint, cover every account, and remain fixed across restarts**. Normalize modulo if account IDs can be negative. Using `MOD` on a column often defeats standard B-tree indexes; consider a materialized/indexed `bucket_id` column or a partition manifest if execution plans require it.

If a single account generates 40% of all events, hash partitioning alone will not balance load: one owner still handles that mega-account. You can pre-aggregate partial per-account segments first and merge final totals under a single owner/transaction, provided aggregation is associative and idempotency is explicit.

## 9. Diagnosing Blockers and Waiting Transactions in PostgreSQL

The first step in resolving contention is **identifying the exact blocking transaction**, not raising `connectionTimeout`. In PostgreSQL, `pg_stat_activity` and `pg_blocking_pids(pid)` reveal blocked and blocking sessions. Monitoring roles must be granted appropriate statistics privileges by a DBA.

### 9.1. Listing Blocked Sessions

~~~sql
SELECT
    a.pid AS waiting_pid,
    a.application_name,
    a.state,
    a.wait_event_type,
    a.wait_event,
    pg_blocking_pids(a.pid) AS blocking_pids,
    now() - a.xact_start AS transaction_age
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
  AND cardinality(pg_blocking_pids(a.pid)) > 0
ORDER BY transaction_age DESC NULLS LAST;
~~~

`pg_blocking_pids` returns PIDs identified as blockers for the queried backend; the array may contain multiple PIDs. `transaction_age` measures elapsed time since the current transaction began, **not exact lock wait duration**—a newly blocked transaction might already have been running for a while.

If dozens of rows wait on one PID, a single session/transaction is creating a **fan-in bottleneck**. Never blindly run `pg_terminate_backend` in production before understanding what business transaction it holds and the rollback/side-effect consequences.

### 9.2. Inspecting the Blocking Side Too

~~~sql
SELECT
    blocked.pid AS waiting_pid,
    blocked.application_name AS waiting_app,
    blocked.wait_event_type,
    blocked.wait_event,
    blocker.pid AS blocker_pid,
    blocker.application_name AS blocker_app,
    blocker.state AS blocker_state,
    now() - blocker.xact_start AS blocker_transaction_age
FROM pg_stat_activity AS blocked
JOIN LATERAL unnest(pg_blocking_pids(blocked.pid))
    AS blocked_by(blocker_pid) ON TRUE
JOIN pg_stat_activity AS blocker
    ON blocker.pid = blocked_by.blocker_pid
WHERE blocked.datname = current_database()
ORDER BY blocker_transaction_age DESC NULLS LAST;
~~~

Two common findings:

- **Blocker is `idle in transaction`:** the app opened a transaction, ran SQL, and then stalled on network/CPU/user I/O without committing. Fix transaction lifetimes.
- **Blocker is `active`:** SQL may be executing a huge write batch, waiting on another resource, or running triggers. Inspect query plans, locks, and actual workload.

### 9.3. Summarizing Lock Types (Read-Only Investigation)

~~~sql
SELECT
    locktype,
    mode,
    granted,
    count(*) AS lock_count
FROM pg_locks
GROUP BY locktype, mode, granted
ORDER BY lock_count DESC;
~~~

`pg_locks` reports many lock categories; **not every row-level lock appears as an obvious one-row-per-tuple entry**. A worker waiting on a row modified by another transaction often shows up waiting on `transactionid`. Use `pg_blocking_pids`, SQL/transaction traces, and lock metadata together rather than counting raw row entries in `pg_locks`.

### 9.4. PostgreSQL Metrics and Logs

- `wait_event_type` and `wait_event`: distinguish `Lock`, `IO`, `LWLock`, and other waits.
- `pg_stat_statements` (if enabled): pinpoints queries with high total/mean execution time; **does not directly attribute lock wait time per business key**.
- `log_lock_waits` and `deadlock_timeout`: log lock waits exceeding thresholds for investigation; evaluate log volume and DBA approval before enabling/changing.
- PostgreSQL logs emit `deadlock detected` along with SQL/transaction details; protect sensitive data in logs.
- `application_name` on JDBC connections differentiates managers, worker pods, and workloads, but must never embed personal IDs or secrets.

**Never leave `log_statement='all'` enabled long-term just to hunt locks:** it produces massive log volume, overhead, and data-exposure risks. Prefer targeted instrumentation, query fingerprints, and bounded diagnostic windows.

## 10. Indexes, Unique Constraints, and Foreign Keys Affect Contention Too

Even when two workers update **two different rows**, waits may not disappear completely.

### Unique Key Conflicts

~~~sql
INSERT INTO processed_ledger_events
    (event_id, account_id, delta_cents, occurred_at)
VALUES (:eventId, :accountId, :deltaCents, :occurredAt)
ON CONFLICT (event_id) DO NOTHING;
~~~

If two workers receive the same `event_id` via broker redelivery or a faulty partition plan, the unique index must arbitrate the conflict. `DO NOTHING` prevents inserting a duplicate row, yet the second transaction still **waits** until the first commits or rolls back before resolving the conflict. Never treat a unique constraint as a load-distribution mechanism in place of a sound partition plan.

### Foreign Keys

When workers insert child rows referencing parent rows while another transaction updates or deletes parent keys, FK checks can cause lock waits. Inspect exact lock modes and SQL before "optimizing" by dropping foreign keys—removing constraints invites data corruption.

### Indexes and Update Patterns

- Every `INSERT`/`UPDATE` must maintain multiple indexes. **Redundant indexes** inflate write cost and buffer/I/O pressure.
- Hot unique keys or sequential inserts into narrow key regions can create index/buffer contention that does not always appear as row-lock waits.
- Dropping all indexes to boost writes is rarely viable: reads, constraints, and restart scans degrade severely.
- Trim indexes based on **measured data** after auditing read paths, constraints, retention, and migrations.
- With PostgreSQL physical table partitioning, partition pruning and per-partition indexes reduce some I/O scopes, yet they **do not solve** multiple workers mutating the same logical account row.

If `pg_stat_activity` shows negligible `Lock` waits while write throughput stalls, examine CPU, I/O, `LWLock`, WAL flushes, checkpoint pressure, autovacuum, and connection pools. Do not blame every slow write on row-lock contention.

## 11. When `SELECT ... FOR UPDATE` or Optimistic Locking Fits

### Pessimistic Locking

`SELECT ... FOR UPDATE` lets a transaction **hold exclusive update rights** from validation through write commit:

~~~sql
BEGIN;
SELECT balance_cents
FROM account_balances
WHERE account_id = :accountId
FOR UPDATE;

-- Validate business rules then write in the same transaction.
UPDATE account_balances
SET balance_cents = :newBalance
WHERE account_id = :accountId;
COMMIT;
~~~

Appropriate when read-check-write must be serialized under lock in one transaction. However, it **deliberately extends row lock duration** and worsens contention if overused. For simple integer increments, `SET balance_cents = balance_cents + :delta` is usually cleaner.

### Optimistic Locking

A table can carry a `version` column:

~~~sql
ALTER TABLE account_balances
ADD COLUMN version BIGINT NOT NULL DEFAULT 0;

-- Write conditioned on the version just read:
UPDATE account_balances
SET balance_cents = :newBalance,
    version = version + 1
WHERE account_id = :accountId
  AND version = :expectedVersion;
~~~

If the update count is 0, another transaction modified the row; application code must **re-read state and retry or merge**. This is optimistic conflict detection, not a way to abolish row locks entirely. On a hot row hammered by 100 workers, optimistic retries burn enormous work with little throughput gain.

**Note:** `ALTER TABLE` is schema illustration only—never run it casually on tables with existing constraints or ORM mappings. Spring Data/JPA `@Version` has its own semantics; in a Spring Batch JDBC writer, you must handle update counts and version conflicts explicitly.

### Isolation Levels

- PostgreSQL `READ COMMITTED` is the default and applies standard row-lock waiting on updates.
- `REPEATABLE READ` and `SERIALIZABLE` raise **serialization failures** instead of silently permitting inconsistent write schedules; applications must retry rolled-back transactions per policy.
- Raising isolation to `SERIALIZABLE` is **not** a silver bullet for contention; rollbacks, retries, and overhead can increase.
- Never downgrade isolation just to "stop locking" if doing so breaks business invariants such as non-negative balances or uniqueness.

Select locking and isolation based on **business invariants** and concurrency testing.

## 12. `SKIP LOCKED`: Great for Queues, Dangerous for Reconciliation

PostgreSQL supports `FOR UPDATE SKIP LOCKED` so workers **skip locked rows** instead of waiting. It works well for **work queues** with claim/retry semantics, but is dangerous for quietly skipping rows in a job that must reconcile 100% of a dataset.

### Claiming Unheld Tasks

Example queue table:

~~~sql
CREATE TABLE batch_work_queue (
    id BIGINT PRIMARY KEY,
    state TEXT NOT NULL,
    owner_id TEXT,
    lease_until TIMESTAMPTZ
);
~~~

A transaction picks and claims ready items:

~~~sql
WITH picked AS (
    SELECT id
    FROM batch_work_queue
    WHERE state = 'READY'
    ORDER BY id
    LIMIT :claimLimit
    FOR UPDATE SKIP LOCKED
)
UPDATE batch_work_queue AS q
SET state = 'CLAIMED',
    owner_id = :workerId,
    lease_until = now() + INTERVAL '10 minutes'
FROM picked AS p
WHERE q.id = p.id
RETURNING q.id;
~~~

Here `SKIP LOCKED` acts as **a work-dispatch strategy**: other workers grab unclaimed tasks. You must still design:

1. Committed claims/leases so `CLAIMED` survives worker crashes.
2. Lease-expiry recovery to reclaim unfinished tasks.
3. Since an old worker might still be alive after its lease expires, **fencing/claim tokens** or idempotent output writes.
4. Retry limits and dead-letter/poison-task handling so jobs never loop forever.
5. Monitoring ensuring no `READY`/`CLAIMED` tasks get stranded permanently.

**Never replace a reconciliation query meant to "read every row of the day" with `SKIP LOCKED` and mark the job `COMPLETED`:** any row locked at query time gets skipped and may never be revisited, causing silent data loss.

### `NOWAIT` and `lock_timeout`

`FOR UPDATE NOWAIT` fails immediately if a lock is unavailable; `lock_timeout` bounds lock wait time, whereas `statement_timeout` bounds total statement execution. These are **failure/latency safeguards**, not tools to increase throughput on a hot row.

Example scoped to an **intentional transaction**:

~~~sql
BEGIN;
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '15s';
-- Execute SQL needing wait bounds inside this transaction.
COMMIT;
~~~

`SET LOCAL` applies only to the current transaction; never modify global DB timeouts without DBA review. On timeout, handle transaction rollback and reconcile side effects before retrying.

## 13. Spring Batch Chunk Retries: Recovering at the Right Transaction Boundary

On deadlock, PostgreSQL rolls back the transaction and returns SQLSTATE **`40P01`**. Under `SERIALIZABLE`/`REPEATABLE READ`, serialization conflicts return **`40001`**. Retrying makes sense only when **the entire transaction unit** can re-execute safely.

| SQLSTATE (PostgreSQL) | Meaning | Should you retry? |
|---|---|---|
| `40P01` | Deadlock detected | Typically bounded whole-transaction retry with backoff/jitter |
| `40001` | Serialization failure | Typically whole-transaction retry per policy |
| `55P03` | Lock not available (`NOWAIT` / `lock_timeout`) | Depends on SLA and lock type; never retry infinitely |
| `57014` | Query canceled (often `statement_timeout`) | Distinguish deliberate cancel/timeout; check side effects |
| `23505` | Unique constraint violation | Usually a data/logic bug unless duplicates are part of idempotency contract |
| `08xxx` | Connection exception | Prior commit status may be unknown; requires reconciliation/idempotency |

In Spring Batch 5.2.x, a chunk-oriented step can use the fault-tolerant builder:

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.dao.PessimisticLockingFailureException;
import org.springframework.transaction.PlatformTransactionManager;

// Inside a @Configuration class; LedgerEvent is the record from the earlier section.
@Bean
public Step ledgerWorkerStep(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        ItemReader<LedgerEvent> reader,
        JdbcBatchItemWriter<LedgerEvent> ledgerWriter) {

    return new StepBuilder("ledgerWorkerStep", repository)
            .<LedgerEvent, LedgerEvent>chunk(200, transactionManager)
            .reader(reader)
            .writer(ledgerWriter)
            .faultTolerant()
            .retry(PessimisticLockingFailureException.class)
            .retryLimit(3)
            .build();
}
~~~

This is an **illustrative configuration**: JDBC/transaction-manager exception translation from SQLSTATE varies across drivers and Spring versions, and `PessimisticLockingFailureException` does not cover every `40001` or timeout. Verify real exception translation and select an appropriate **retryable classification**. For SQL deadlocks, configure bounded backoff/jitter per your stack so workers do not retry in lockstep.

Never put a `while (retry)` loop inside a JDBC writer **after PostgreSQL has marked the transaction aborted**: the failed transaction must roll back before retrying. Retries belong at the framework/transaction boundary, must be capped, and must avoid repeating non-transactional external side effects inside retry loops.

### Retries Do Not Replace Idempotency

A chunk might:

~~~text
1. Business result commits to the database
2. Connection drops before the manager sees completed metadata
3. Broker redelivers request / job restarts
4. Items are reprocessed
~~~

If the writer merely runs `balance = balance + delta` without an event ID guard, the balance is credited twice. `JobRepository` provides checkpointing, not end-to-end exactly-once semantics across **business DB + metadata DB + broker** in all setups. Use unique business keys, ledgers/outboxes, and execution status verification before re-dispatching.

## 14. Connection Pools and Lock Contention Form an Amplification Loop

~~~mermaid
flowchart TB
    A[More workers/partitions] --> B[Many transactions touch hot key]
    B --> C[Long lock waits]
    C --> D[Connections held longer]
    D --> E[Hikari pool pending / timeouts]
    E --> F[Chunk rollback, retry, or restart]
    F --> B
~~~

While waiting on a lock, a worker can keep holding a JDBC connection. If dozens of workers wait simultaneously, Hikari exhausts its pool and **unrelated transactions that never touch the hot key** also time out trying to borrow connections.

### Size Against Measured Reality

With `N` worker pods, up to `C` active executions per pod, and business pool max `P`:

\[
T_{\mathrm{active}}\le N\times C
\]

\[
\mathrm{ConnectionCapacity}_{\mathrm{workers}}\le N\times P
\]

These two quantities are **distinct**. An execution may borrow multiple connections or zero connections across different phases; Hikari `maximumPoolSize` caps one pool, not active connections.

With 8 worker pods and 4 executions per pod, up to 32 executions may run concurrently. Yet if 90% of transactions update the same row, **the bottleneck is the lock queue**, not CPU cores or the connection pool.

### Estimating the Ceiling of a Single Hot Key

If each transaction holds a lock on the same row for `t_{\mathrm{hold}}` seconds on average, ideal serialized throughput on that row is roughly:

\[
\mathrm{HotKeyThroughput}\lesssim \frac{1}{t_{\mathrm{hold}}}
\]

This is a **qualitative estimate in a simplified scenario**, not an SLA guarantee: real lock durations vary, and scheduling, WAL, commits, network, retries, and secondary locks add overhead. Still, it explains why scaling from 4 to 64 workers **cannot make one row update 64 times concurrently**.

### Measure Pools and Locks Over the Same Window

| Metric | Typical sign of rising contention |
|---|---|
| PostgreSQL `wait_event_type='Lock'` | Many sessions waiting on locks |
| Blocking PID fan-in | One/few transactions blocking many workers |
| Transaction p95/p99 duration | Climbs due to waiting on or holding locks too long |
| Hikari `active` | Often pinned near max |
| Hikari `pending` / acquire p95 | Climbs as connections stay pinned |
| Worker CPU utilization | Often low because threads are blocked |
| Rollbacks/timeouts/retries | Spike when unthrottled retries kick in |
| Business throughput | Plateaus or drops despite higher worker count |

If `wait_event_type` is predominantly `IO`/`LWLock`, CPU, or network, do not diagnose **row-lock contention** as the root cause. Base remediations on blocker evidence.

## 15. Benchmarking: Comparing Concurrency on the Same Snapshot

Hold **input snapshot, account data, transaction isolation, chunk size, SQL/indexes, and DB capacity** constant while varying worker count. Run 1, 2, 4, 8, and 16; then adjust one variable at a time as needed.

| Trial | Concurrent workers | Primary focus | Question |
|---|---:|---|---|
| A | 1 | Baseline throughput and transaction duration | Are any keys already hot at concurrency 1? |
| B | 2 | Lock waits, speedup | Do extra workers help or just queue on locks? |
| C | 4 | Hikari active/pending, DB CPU/I/O | Has the bottleneck shifted from CPU to the DB? |
| D | 8 | p95/p99 lock wait, deadlocks, retries | Is throughput starting to degrade? |
| E | 16 | Wall-clock time, failed chunks, output set | Does higher concurrency still make sense? |

**Never pass fabricated numbers off as real benchmarks.** Document DB engine/version, query plans, workload skew, pool max, CPU/I/O limits, and concurrent transaction counts.

### Two Workloads to Compare

1. **Uniform keys:** 1 million events spread evenly across many accounts. Workers touch distinct rows.
2. **Skewed/hot keys:** 90% of events target a tiny group of accounts; workers collide on the same rows.

If throughput scales nearly linearly on the uniform workload yet saturates quickly on the skewed workload, you have strong proof that **write-key distribution** is the driver—requiring a change in partitioning or write architecture rather than more DB connections.

### Correctness Invariants

- Each `event_id` produces at most one committed business effect.
- Total balance change matches the sum of deltas across **accepted** valid events.
- Zero records silently dropped via `SKIP LOCKED` or lease expiry.
- No two workers commit the same logical partition outside idempotency rules.
- After crashes/restarts, **the exact set of event IDs and checksums** match, not merely `writeCount`.

A job reporting `COMPLETED` with the right total event count can still be wrong if one event was applied twice and another was dropped.

## 16. Production Runbook When Lock Waits Begin

### Step 1 — Isolate Timing and Recent Changes

Record job name, `jobExecutionId`, `stepExecutionId`, worker pod count, concurrency, pool max, chunk size, SQL, and schema version. Check whether contention started right after scaling replicas, altering indexes, switching from inserts to upserts, or enlarging chunks.

### Step 2 — Separate Lock Waits from Pool Timeouts

Measure Hikari active/idle/pending/acquire times alongside PostgreSQL `pg_stat_activity` and `pg_blocking_pids`. If pool pending is high without meaningful DB blockers, investigate leaks, long transactions, network waits, and held cursors.

### Step 3 — Find Hot Keys and Blocking Transactions

From blocking PIDs, inspect `application_name`, transaction age, SQL fingerprints, `stepExecutionId` logs, and masked/hashed business keys. Distinguish an `idle in transaction` blocker from a legitimate long-running update.

### Step 4 — Audit Lock Ordering and Schema Constraints

For multi-row deadlocks, inspect code paths for lock-order inversions. For unique-key conflicts, check duplicate dispatches or duplicate business IDs. For FK waits, inspect parent-row updates. Never drop constraints to mask symptoms without verifying correctness.

### Step 5 — Shed Load Safely

Lower consumer concurrency or active partitions, or pause producers to break retry storms. Never kill blocking backends indiscriminately; rollbacks can corrupt downstream expectations or force huge chunk re-runs.

### Step 6 — Apply Root-Cause Fixes

- Single hot account row → partition by account ownership, switch to append-only events + aggregation, or partial pre-aggregation.
- Transaction holding locks over HTTP → shorten transactions, adopt transactional outbox.
- Two-account deadlock → canonical lock ordering + bounded transaction retries.
- Duplicate events / unique conflicts → fix partition/delivery contract and enforce idempotency.
- Pool pending caused by locks → clear blockers and shorten hold times before raising `maximumPoolSize`.
- DB I/O / index hotspots → audit execution plans, index write overhead, and schema design.

### Step 7 — Restart and Reconcile

Verify whether old workers have terminated, and inspect `JobRepository` checkpoints and partition states. Restart with identical identifying `JobParameters`, stable input/partition plans, and idempotent writers. Reconcile business key sets, aggregate checksums, and downstream state; never update metadata tables directly via SQL to "force" completion.

### Step 8 — Record Findings and Guard Future Deploys

Archive lock-wait graphs, blocker fan-in, Hikari pending, commit duration, and throughput before/after remediation. Set baseline alerts, update runbooks, and bound autoscaling rules so HPA cannot accidentally multiply contention.

## 17. Concurrency and Failure Test Matrix

| Scenario | How to induce | Pass criteria |
|---|---|---|
| Two workers updating same row | Keep Tx A open; have B update same account | B waits per contract; zero lost updates |
| Lost update | Two threads read stale value and overwrite | Test catches bug; fixed via atomic update/version |
| Lock-order deadlock | A locks 10→20; B locks 20→10 | DB detects deadlock; bounded rollback/retry succeeds |
| Deterministic lock ordering | Two opposite transfers both lock ascending | No lock-inversion cycles across those paths |
| Unique conflict | Submit two events with same `event_id` | Delta applied only once |
| Duplicate ID, different payload | Same ID, differing delta | Contract/checksum violation raised, never silently dropped |
| Hot row | Majority of events hit one account | Throughput plateau measured; lock waits climb with workers |
| Uniform rows | Events spread across many accounts | Compare scaling curve against hot-key workload |
| `SKIP LOCKED` queue | Multiple consumers claiming same queue | Zero double claims; expired leases recover cleanly |
| `SKIP LOCKED` in reconciliation | One row locked | Test flags omission risk; skip never used to mark `COMPLETED` |
| Pool starvation | Workers pile up behind hot row | Distinguishes lock waits from Hikari acquisition timeouts |
| Crash post-commit | Kill worker before ACK/metadata update | Restart does not double-apply event |
| Metadata/business DB outage | Sever one DB mid-chunk | Side effects reconciled; no assumed distributed atomicity |
| Serializable conflict | Run contending transactions at high isolation | Recognizes `40001` and retries at transaction boundary |
| 1/2/4/8/16 benchmark | Same immutable snapshot | Reports throughput, waits, and verified output correctness |

**Testing safety note:** induce deadlocks and hold row locks only in staging with synthetic data. Never run fault injection or `pg_terminate_backend` in production without change approval and a rollback plan.

## 18. Pre-Production Checklist

- [ ] Clearly separated **input partitioning** from **write set / key ownership**.
- [ ] Collected metrics on hot keys, lock waits, blocker PIDs, transaction durations, and throughput.
- [ ] No multiple workers concurrently updating hot aggregate rows without measuring contention.
- [ ] Counter/balance SQL uses atomic updates or proper versioning/locking.
- [ ] Multi-row updates enforce consistent lock ordering across all code paths.
- [ ] Transactions are short; locks are never held across HTTP/API calls or external I/O.
- [ ] Chunk size and concurrency are benchmarked; `gridSize` is not conflated with active worker count.
- [ ] Connection pools are not blindly enlarged simply because lock waits keep `active` high.
- [ ] Writers enforce business keys/idempotency; `ON CONFLICT DO NOTHING` does not mask invalid payloads.
- [ ] Bounded rollback/retry policy handles `40P01` and `40001` per observed exception translation.
- [ ] `SKIP LOCKED` is restricted to claim/queue patterns with recovery, never skipping required batch records.
- [ ] Indexes, foreign keys, and unique constraints reviewed for both read and write workloads.
- [ ] Instrumentation captures `pg_stat_activity`, `pg_blocking_pids`, Hikari, and `StepExecution`.
- [ ] Restarts preserve identifying parameters, partition plan, and immutable snapshot.
- [ ] Remote worker redeliveries and non-transactional side effects are idempotent.
- [ ] Tested mid-chunk failures and reconciled **business ID sets**, not merely total item counts.

## 19. Hands-On Exercises

### Exercise 1 — Controlled Contention

In staging PostgreSQL, create `account_balances` with account 42. Open two sessions as in Section 3: A updates without committing, B updates the same row. Use `pg_blocking_pids` to identify the blocker, then commit A and verify the final balance. Measure transaction duration before and after altering lock hold time.

### Exercise 2 — Lock Waits vs. Deadlocks

Using accounts 10 and 20, run two transactions locking in opposite orders and observe SQLSTATE `40P01` in staging. Refactor both to lock in ascending `account_id` order. Explain why this eliminates deadlocks between those paths without eliminating all lock waits.

### Exercise 3 — Write-Key Partitioning

A job splits events into 24 hourly windows, yet 70% of events belong to 5 accounts. Redesign the plan into hash buckets by `account_id`, explain how to keep `bucketCount` stable across restarts, and describe how to handle a mega-account causing skew. Compare with an immutable-ledger-then-aggregate pipeline.

### Exercise 4 — Proving Idempotency

Run the `INSERT ... ON CONFLICT DO NOTHING ... UPDATE` CTE twice with the same `event_id`; inspect `processed_ledger_events` and `balance_cents`. Then send the same `event_id` with a different `delta_cents` and design a mechanism to flag corrupt data rather than treating it as a valid duplicate.

### Exercise 5 — `SKIP LOCKED` Done Right

Build a work queue using `FOR UPDATE SKIP LOCKED` with two workers. Let one worker claim rows and kill it. Design lease expiration, reclaim logic, and fencing/idempotency so the old worker cannot commit stale results after a new worker takes over. Explain why this query must not be used for full reconciliation.

### Exercise 6 — Transaction/Chunk Tuning

Run a job with `chunk(50)`, `chunk(200)`, and `chunk(1000)` on the same snapshot. Record p95 lock wait, transaction duration, DB pool pending, rollbacks/retries, throughput, and output checksums. Identify the optimal chunk size **for that specific dataset and concurrency** without overgeneralizing it as a system-wide default.

### Exercise 7 — Production Incident Runbook

After scaling workers from 4 to 16, the DB logs spikes in `wait_event_type='Lock'` and Hikari acquisition timeouts. Write a runbook detailing the investigation sequence: blockers, hot keys, transaction hold times, pools, concurrency throttling, partitioning/write redesign, safe restart, and business-key reconciliation.

**Self-check:** Why doesn't MVCC eliminate row locks on `UPDATE`? Why doesn't time-range partitioning stop two workers from updating the same aggregate row? How does a deadlock differ from a one-way lock wait? Why can `ON CONFLICT DO NOTHING` still wait? When does `SELECT FOR UPDATE` make sense, and when does it just worsen contention? Why does `SKIP LOCKED` fit work queues yet break full reconciliation? Why must retries restart from transaction boundaries with idempotency? Why can increasing `maximumPoolSize` worsen lock contention?

## 20. Summary

**Lock contention during writes** is one of the primary scaling ceilings in Spring Batch as you add threads, partitions, and worker pods. Inputs may be split cleanly, yet if multiple executions mutate the same business key, the database must serialize lock access—lengthening transactions, pinning JDBC connections, and triggering deadlocks or retry storms.

Sustainable scaling requires **measuring blockers and hot keys, keeping transactions short, acquiring locks in deterministic order, favoring atomic SQL and idempotent writers, aligning write ownership by business key or adopting immutable events + aggregation, and limiting `SKIP LOCKED` to queue workloads**. Benchmarks must verify throughput, lock waits, pool pressure, and **per-business-key correctness across retries and restarts**. The goal is not maximizing worker count, but achieving predictable throughput with accurate data and verifiable recoverability.
