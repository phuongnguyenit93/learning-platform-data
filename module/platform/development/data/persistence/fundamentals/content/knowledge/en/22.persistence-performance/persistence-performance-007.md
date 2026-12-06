# Transaction Size and the Trade-Off Between Throughput and Lock Hold Time

When optimizing the persistence layer, a common suggestion is **"combine multiple SQL statements into one transaction to improve performance."** This can cut commit overhead and raise rows processed per second. However, if a transaction stretches out, the locks it acquires also remain held longer; competing transactions must wait, tail latency (p95/p99) rises, and deadlocks or pool exhaustion can follow.

The opposite suggestion—"commit after every single row to minimize lock hold time"—is not always right either. Excessive tiny transactions inflate commit, WAL, connection, and round-trip overhead, dragging down bulk throughput. Worse, splitting an atomic business operation into separate transactions can break data consistency.

This lesson belongs to the **Performance** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. It focuses on how Java applications define relational database transaction boundaries, control concurrency, handle errors and retries, manage JDBC Connections safely, and measure performance with real data. Examples use **PostgreSQL and Java JDBC**; locking semantics, WAL, group commit, and DDL behavior in other DBMSs may differ from PostgreSQL.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **transaction size**, **transaction duration**, **rows per commit**, and **lock hold time**.
2. Explain why larger transactions can boost **rows/second throughput** while reducing concurrency.
3. Analyze **WAL/COMMIT, network round-trip, row lock, MVCC, memory, and rollback** costs.
4. Choose transaction boundaries around **business invariants** before picking batch sizes.
5. Write Java JDBC code executing **bounded batch transactions**, safely handling errors and Connections.
6. Design multi-batch backfills/imports that preserve **checkpoints and idempotency**.
7. Measure **TPS, rows/s, p95/p99 latency, lock waits, pool pending, and replication lag** to pick trade-offs.
8. Identify scenarios where transactions must never be split, such as atomic transfers or multi-table invariant writes.

## 2. Transaction Size Is Not Merely Row Count

A transaction can be large along multiple dimensions:

| Dimension | Example | Consequence |
|---|---|---|
| **Rows read/written** | UPDATE 50,000 rows | Many row versions, WAL volume, and locks |
| **SQL statement count** | 500 UPDATEs over one Connection | Many round trips or repeated processing |
| **Data volume changed** | Updating large JSON columns across 1,000 rows | Heavy WAL/I/O despite modest row count |
| **Open transaction duration** | BEGIN then wait 20 seconds on an HTTP service | Holds connection, snapshot, and acquired locks throughout wait |
| **Contended objects** | Updating hot-key rows shared by many requests | Lock wait latency spikes sharply |
| **Business operations** | Writing many independent events in one batch | Large rework rolled back on failure |

**A transaction touching 5 rows yet holding locks for 30 seconds can hurt more than one processing 1,000 rows in 100 ms**, if those 5 rows are keys needed by many concurrent requests. Always measure both **size** and **duration**, alongside contention level.

### 2.1. Distinguishing Batch and Transaction

A **batch** groups operations for more efficient transmission or execution. A **transaction** is the atomic boundary committed or rolled back as one unit.

- One **JDBC `executeBatch()`** can run multiple SQL operations inside **one transaction** when the Connection is configured accordingly.
- A logical batch of 10,000 records can be processed across **100 transactions** of 100 records each.
- With auto-commit still enabled, never assume an entire batch runs as one atomic transaction; exact behavior depends on the JDBC driver and execution path.
- Consolidating into **one `UPDATE ... WHERE`** cuts round trips, yet still updates many rows and holds locks until the transaction ends.

**"Batch size = 500" does not answer "which units must commit together?"**

## 3. Transaction Lifecycle and Lock Hold Time

In PostgreSQL, **row locks acquired by `UPDATE`/`DELETE` or `SELECT FOR UPDATE`** are typically held until the transaction ends via **COMMIT** or **ROLLBACK**, rather than released immediately when a SQL statement finishes. Specific lock modes and savepoint rollbacks depend on context; the key principle is that **when the transaction ends** governs how long critical locks stay held.

~~~text
T0          T1              T2            T3               T4
|-----------|---------------|-------------|----------------|
BEGIN       UPDATE row A    Call external UPDATE row B      COMMIT
            takes row lock A service                        releases locks
                            takes 3 seconds

Lock A hold interval: from T1 ---------------------------- T4
Connection/transaction hold interval: T0 ----------------- T4
~~~

Calling an HTTP API, waiting on a message broker, writing files, or sleeping between T1 and T4 does nothing useful for the database while keeping row A locked.

### 3.1. Row Locks, Table Locks, and MVCC Differ

PostgreSQL uses **MVCC (Multi-Version Concurrency Control)**. A plain **SELECT** under normal conditions does not take row locks like `SELECT FOR UPDATE`; reads and writes proceed concurrently using row versions.

However:

- **UPDATE/DELETE** on the same row may wait on another transaction's row lock.
- **SELECT FOR UPDATE** actively acquires row locks.
- SQL statements also acquire **table-level locks** of various modes; not every table lock blocks SELECT/INSERT.
- **Long-running read-only transactions** retain snapshots and prevent VACUUM from reclaiming old row versions, even without holding UPDATE row locks.
- DDL operations such as `ALTER TABLE` can require heavy locks unlike DML row locks.

Therefore, **"PostgreSQL uses MVCC, so long transactions hurt nobody"** is false.

### 3.2. One Hot Lock Caps Throughput

Suppose many transactions must update **the same inventory row**. If each holds that row's lock for an average of **100 ms**, serialized throughput on that hot row is capped at roughly 10 transactions/second in a simple model. If code holds that lock for **500 ms** doing unrelated work, that ceiling drops to roughly 2 transactions/second.

This is an **illustrative model**, not a precise performance predictor: queuing delays, OS scheduling, lock acquisition, commit latency, parallelism on non-contended work, and OS behavior all matter. The takeaway is that **shortening hold time on contended resources can matter far more than raising batch size**.

## 4. Throughput and Latency Are Not Synonyms

Always state **which unit** is being measured:

- **TPS (transactions per second):** transactions committed or processed per second under a defined measurement.
- **Rows/s:** rows inserted or updated successfully per second.
- **Requests/s:** HTTP/API requests completed per second.
- **Latency:** time for one transaction or request from start to completion.
- **Lock wait:** time a request spends waiting on locks held by another transaction.
- **Tail latency (p95/p99):** latency of the slowest requests at the corresponding percentiles.

Moving from **1 row/transaction** to **100 rows/transaction** may cause TPS to **drop** while rows/s **climbs sharply**. You cannot call an optimization a failure merely because TPS dropped, nor a success merely because rows/s climbed if API p99 is degrading.

### 4.1. Little's Law and Concurrent Work

In a steady-state system, Little's Law states:

\[
L = \lambda W
\]

Where \(L\) is the average work items present in the system, \(\lambda\) is average completed throughput, and \(W\) is average time each item spends in the system.

Suppose 200 requests/second spend an average of 0.05 seconds in the database stage; average concurrency in that stage is roughly **10**. If that duration rises to 0.5 seconds while sustaining 200 requests/second, concurrency jumps to roughly **100**. A 16-connection pool will start queuing heavily.

This gives intuition under **steady state**, not a formula valid once a system saturates, times out, or drops requests. It shows why **long transactions can exhaust a pool well before the database hits 100% CPU**.

## 5. Why Grouping Multiple Rows Into One Transaction Can Be Faster

Every transaction carries fixed or near-fixed overhead alongside per-row costs:

1. Starting and ending the transaction unit.
2. Recording commit status, managing WAL, and performing flushes per configuration.
3. JDBC/DBMS round trips to send SQL, commit, and receive responses.
4. Handling transaction metadata, locks, and resources.
5. Application error checks, statement setup, and connection management.

Grouping multiple rows into one transaction **amortizes fixed overhead across many rows**, particularly for independent import/backfill workloads.

A simple mental model:

\[
T(B) \approx C_{\text{commit}} + B \times C_{\text{row}} + C_{\text{contention}}(B)
\]

Where \(B\) is rows per transaction, \(C_{\text{commit}}\) is base commit overhead, \(C_{\text{row}}\) is per-row processing cost, and \(C_{\text{contention}}(B)\) captures rising contention, locking, cache pressure, and complexity as batches grow.

This model is **not an exact PostgreSQL formula**. WAL flushes can combine via group commit; one SQL statement can update many rows; commit latency and row costs are non-linear. Yet it explains why an **intermediate optimum** exists instead of "bigger batch is always better."

### 5.1. WAL, Durability, and Group Commit

In PostgreSQL, write transactions may need WAL flushes at commit depending on **`synchronous_commit`** settings. Concurrent transactions can benefit from **group commit**, coalescing WAL writes/flushes, so **never assume every single COMMIT causes a separate physical fsync**.

When batches are too small:

- More commit round trips occur.
- Higher transaction management overhead accumulates.
- Few rows complete per commit, especially over high-latency links.

When batches are too large:

- Massive WAL and dirty pages accumulate before completion.
- Locks stay held longer, inflating latency for competing transactions.
- Rollback work grows much heavier on errors.
- WAL storage spikes, replication lag, and recovery times can worsen.

**Measure the trade-off directly** on your storage, driver, DBMS version, replication topology, and workload.

## 6. What Problems Do Oversized Transactions Cause?

| Problem | Mechanism | Symptoms |
|---|---|---|
| **Rising lock waits** | More locks held longer until commit | Competing requests stall, p95/p99 spikes |
| **More complex deadlocks** | Transactions touch many rows/tables in differing orders | Rising SQLSTATE `40P01` errors |
| **Pool exhaustion** | Connections held for long spans | Active near max, pending rising |
| **High WAL/I/O** | Updating huge amounts of data and indexes | WAL surges, busy disks, replica lag |
| **Expensive rollbacks** | Vast changes must be undone or cleaned up | Failed transactions burn heavy time/resources |
| **Long-lived old snapshots** | Long transactions retain MVCC snapshots | Dead tuples go uncollected, bloat grows under write churn |
| **Unpredictable timeouts/cancels** | Queries or commits hit resource limits | Statement/lock timeouts, missed request deadlines |
| **Hard job checkpointing** | One huge transaction for the whole run | Late failures force repeating vast amounts of work |
| **Impact on neighbor workloads** | Batches hog I/O and locks concurrently | Interactive APIs slow down during background jobs |

Not every large transaction triggers all of these. For instance, **independent INSERTs into distinct rows** create far less row-lock contention than **UPDATEs hitting one hot row**. Always inspect locks, query plans, and access patterns.

### 6.1. When Long Duration Is Worse Than Row Count

~~~text
Transaction A:
    BEGIN
    UPDATE inventory SET quantity = quantity - 1 WHERE sku = 'SKU-1'
    call shipping system over HTTP, wait 8 seconds
    COMMIT

Transaction B:
    BEGIN
    UPDATE inventory ... WHERE sku = 'SKU-1'
    -- Waits on A's lock
~~~

A updates only one row yet holds its lock across a slow HTTP call. B stalls despite doing no expensive query itself. A better design **moves network calls outside the transaction** where business rules permit, or uses an outbox/async orchestration to avoid holding row locks over external calls.

## 7. Tiny Transactions Also Have a Cost

A loop processing 100,000 records by **committing after every single row** generates immense transaction, round-trip, and WAL commit overhead when each row is independent.

~~~text
100,000 records
    |
    +--> 100,000 transactions x 1 row
    |
    +-->   1,000 transactions x 100 rows
    |
    +-->     100 transactions x 1,000 rows
~~~

Which option wins depends on throughput, lock hold time, atomicity needs, and replay cost on failure. **Never deduce that the 100-transaction plan is fastest** without benchmarking.

Even more critical than speed: if a workflow updates **source account balance** in one transaction and **destination account** in a second transaction, the system can commit half a transfer. Monetary invariants outrank row/batch throughput optimization.

### 7.1. Pick Boundaries Around Business Invariants

| Workflow | Suggested transaction boundary | Rationale |
|---|---|---|
| Transfer between two accounts in same DB | One transaction covering both debit and credit | Must be atomic; partial writes unacceptable |
| Creating an order and its line items | One transaction if DB and invariants require | Orders should not exist missing mandatory components |
| Writing independent telemetry with unique event ID | Can batch multiple events per chunk | Events are independent and deduplicable |
| Backfilling a column across millions of rows | Multiple checkpointed batch transactions | Bounds locks/WAL and supports resume |
| Computing a large snapshot report | Read scope per consistency contract | Avoid overlong snapshots/Connections if unnecessary |
| Policy `UPDATE` across many rows | Possibly one large transaction if atomicity required | Schedule, measure, and assess lock impact beforehand |

**Never split a transaction without an alternative design when steps truly must be atomic.**

## 8. SQL Lab: Two Transactions Contending on the Same Row

Create the table in a **test environment**:

~~~sql
CREATE TABLE inventory (
    sku TEXT PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);

INSERT INTO inventory(sku, quantity)
VALUES ('SKU-1', 100);
~~~

Open **two separate PostgreSQL sessions**.

**Session A**:

~~~sql
BEGIN;

UPDATE inventory
SET quantity = quantity - 1
WHERE sku = 'SKU-1' AND quantity > 0;

-- Do not COMMIT yet; never run this experiment in production.
-- Keep the transaction open briefly to observe Session B.
~~~

**Session B**, run while A remains uncommitted:

~~~sql
BEGIN;

UPDATE inventory
SET quantity = quantity - 1
WHERE sku = 'SKU-1' AND quantity > 0;

-- This UPDATE may wait for A to release the row lock.
~~~

Once A runs **COMMIT**, B proceeds and re-evaluates the update condition per PostgreSQL isolation rules, or encounters an error depending on isolation/config. Finally end both transactions:

~~~sql
COMMIT;
~~~

**Warning:** this example intentionally creates lock waits. Use only a non-production test database; forgetting to close A will leave B and other operations stalled.

### 8.1. Lock Hold Time Is Not SQL Execution Time

A's `UPDATE` may execute in a few milliseconds. Yet if A waits 30 seconds for an operator to type `COMMIT`, the row lock remains held the entire time. That is the difference between **statement execution time** and **transaction lifetime / lock hold time**.

## 9. JDBC Lab: Importing Data in Batched Transactions

Suppose independent events arrive from a pipeline for insertion into PostgreSQL. Each event carries a unique **`event_id`** to support retries. Example schema:

~~~sql
CREATE TABLE telemetry_events (
    event_id VARCHAR(80) PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    payload JSONB NOT NULL
);
~~~

Idea: a 10,000-event batch can be split into **100 transactions of 100 events each**, instead of one 10,000-event transaction. Splitting is **valid only because events in this example are independent and each has a stable identity**.

### 9.1. Java JDBC Code Bounding Each Transaction

The snippet below requires Java 17+. It slices an event list into chunks of up to **`batchSize`** and commits each chunk on a fresh Connection.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.List;
import javax.sql.DataSource;

public final class TelemetryBatchWriter {
    private final DataSource dataSource;

    public TelemetryBatchWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public record Event(
            String eventId,
            long tenantId,
            String eventType,
            Instant createdAt,
            String jsonPayload) {}

    public void writeAll(List<Event> events, int batchSize)
            throws SQLException {
        if (events == null || batchSize < 1 || batchSize > 1000) {
            throw new IllegalArgumentException("Invalid batch size");
        }

        for (int start = 0; start < events.size(); start += batchSize) {
            int end = Math.min(start + batchSize, events.size());
            writeChunk(events.subList(start, end));
        }
    }

    private void writeChunk(List<Event> chunk) throws SQLException {
        String sql = """
                INSERT INTO telemetry_events
                    (event_id, tenant_id, event_type, created_at, payload)
                VALUES (?, ?, ?, ?, CAST(? AS jsonb))
                ON CONFLICT (event_id) DO NOTHING
                """;

        try (Connection connection = dataSource.getConnection()) {
            if (!connection.getAutoCommit()) {
                throw new SQLException(
                        "Example requires Connection to own its transaction");
            }
            connection.setAutoCommit(false);

            boolean commitAttempted = false;
            boolean transactionEnded = false;
            try {
                try (PreparedStatement insert =
                             connection.prepareStatement(sql)) {
                    for (Event event : chunk) {
                        insert.setString(1, event.eventId());
                        insert.setLong(2, event.tenantId());
                        insert.setString(3, event.eventType());
                        insert.setTimestamp(4,
                                Timestamp.from(event.createdAt()));
                        insert.setString(5, event.jsonPayload());
                        insert.addBatch();
                    }
                    insert.executeBatch();
                }

                commitAttempted = true;
                connection.commit();
                transactionEnded = true;
            } catch (SQLException | RuntimeException failure) {
                if (!commitAttempted) {
                    try {
                        connection.rollback();
                        transactionEnded = true;
                    } catch (SQLException rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                }
                throw failure;
            } finally {
                if (transactionEnded) {
                    connection.setAutoCommit(true);
                }
                // If COMMIT outcome is unknown, do not blindly restore
                // autoCommit: pool/driver must discard or clean up
                // the connection safely per contract.
            }
        }
    }
}
~~~

**What the code demonstrates:**

- One **chunk = one transaction**, allowing partial progress across the overall list.
- Uses **`PreparedStatement.addBatch`/`executeBatch`** to cut JDBC call overhead.
- Closes `PreparedStatement`/`Connection` with try-with-resources; never holds Connections idle between chunks.
- **`ON CONFLICT(event_id) DO NOTHING`** ensures replaying the same event ID does not insert a duplicate row in PostgreSQL.
- When `SQLException` occurs **before** calling commit, code rolls back the current chunk.
- When failure happens **during** commit, chunk outcome is ambiguous; never treat every commit error as guaranteed rolled back.

**Important limitations of the example:**

1. **No conflicting-payload check:** if the same `event_id` arrives with a different payload, `DO NOTHING` silently hides conflicting data. Production code must verify existing attributes match or reject conflicts. Deduplication must bind to **identity and business content**.
2. **Not one transaction for all of `writeAll`:** if chunk 1 commits and chunk 2 fails, chunk 1 remains in the DB. Only use this when incremental progress per event/chunk is acceptable.
3. **Retries around COMMIT need reconciliation:** replaying with stable `event_id` + `UNIQUE` helps idempotency, yet read authoritative state—especially across failover or async replication.
4. **`setTimestamp` and JSON casting** illustrate PostgreSQL mapping; verify timezone/`Instant` handling, JSON validity, and driver behavior. Other DBMSs require different syntax/settings.
5. **`batchSize <= 1000`** is purely an illustrative cap to block absurd inputs, **not a universal optimal size**.
6. **Connection pool state** must reset or evict broken connections cleanly per pool contract; test error-path connection cleanup separately.
7. Never trigger external side effects (email/HTTP) inside retryable transactions to avoid duplicate effects.

### 9.2. Why Make Each Chunk a Separate Transaction?

On a 10,000-row import with chunk size 100, 3,500 rows may already be committed before an error strikes. On rerun, stable IDs and idempotency rules let the job resume without duplicating committed rows, cutting rework and lock hold duration per chunk.

However, **never use incremental commits when business requires all 10,000 rows to appear atomically**. In that case, use a staging table, publish/activation flag, or an appropriate atomic transaction rather than quietly splitting commits.

## 10. Optimal Batch Size Must Be Measured, Not Guessed from Fixed Numbers

A systematic approach sweeps multiple **`batchSize`** values in staging with representative data and concurrency while holding other variables constant.

The table below is **hypothetical data illustrating how to interpret results**, never real PostgreSQL benchmarks:

| Rows/transaction | Rows/s | Transaction p95 | Other API lock-wait p95 | Assessment |
|---:|---:|---:|---:|---|
| 1 | 3,000 | 6 ms | 3 ms | Frequent commits |
| 50 | 16,000 | 38 ms | 6 ms | Good batching gain |
| 200 | 22,000 | 110 ms | 14 ms | High throughput, rising lock waits |
| 1,000 | 24,000 | 640 ms | 130 ms | Slight rows/s gain, hurts other APIs |
| 5,000 | 21,000 | 4,200 ms | 850 ms | Batch too large for illustrative load |

If the goal is fast background ingestion **while keeping payment API lock-wait p95 under 20 ms**, 200 is a sensible starting candidate for further testing. If the budget demands p95 under 10 ms, 50 fits better. **This illustrates reasoning from hypothetical data**, not a claim that 50 or 200 is universally optimal.

### 10.1. Variables to Control During Benchmarks

- Running instance/worker count and available Connections.
- Average row/payload size, hot-key skew, and index update cost.
- Concurrent transactions touching the same rows/tables.
- Network latency to the database.
- PostgreSQL version, storage, WAL/`synchronous_commit`, and replication mode.
- Warm/cold caches, autovacuum, checkpoints, and background read/write load.
- `batchSize`, in-flight requests, and inter-batch pacing.

Measuring job rows/s alone in an empty DB misses the biggest risk: **lock hold time inflating user-facing request latency**.

## 11. Budgeting Time and Locks per Transaction

Rather than capping only row counts, combine **multiple stopping criteria** per chunk:

- **At most N rows**.
- **At most X payload bytes**.
- **At most Y ms target transaction/chunk duration**.
- **Never exceed job or request deadlines**.
- **Cap concurrent workers/Connections**.

For example, a backfill might target 200-row chunks and monitor p95 runtime. If chunks slow down, throttle chunk size, concurrency, or pause work. Still, **checking a Java clock cannot strictly guarantee a transaction ends in Y ms**: SQL can block in the DB or `COMMIT` can stall. Pair with DB **`statement_timeout`, `lock_timeout`**, transaction deadlines, and monitoring.

### 11.1. Never Sleep Inside a Transaction

**Wrong:**

~~~java
connection.setAutoCommit(false);
updateSomeRows(connection);
Thread.sleep(1000);    // Still holds transaction, locks, and Connection.
updateMoreRows(connection);
connection.commit();
~~~

**Better when two work groups are truly independent:**

~~~text
Transaction A: update batch A -> COMMIT -> close Connection
    |
    +--> backoff/throttle (holding no transaction)
    |
Transaction B: update batch B -> COMMIT -> close Connection
~~~

Note: never split two batches if business invariants require both to commit atomically.

## 12. Backfilling Across Many Transactions Without Losing Progress

For updating historical data, a common approach walks **primary-key ranges** or **bounded row groups**.

Suppose a new column is added to customers:

~~~sql
ALTER TABLE customers
ADD COLUMN display_name TEXT;
~~~

Range-based backfill:

~~~sql
UPDATE customers
SET display_name = full_name
WHERE id >= ?
  AND id < ?
  AND display_name IS NULL;
~~~

The two **`?`** markers are JDBC placeholders, not literal SQL console syntax. Adding **`display_name IS NULL`** prevents reruns from overwriting already-backfilled rows, assuming that matches business semantics.

### 12.1. Checkpoints Must Never Precede COMMIT

Suppose a job records progress "done up to ID 20,000" before committing the chunk for IDs 19,000–20,000. If commit fails after the checkpoint persists, reruns **skip un-updated rows**.

Safer sequence:

1. Pick an unprocessed ID range.
2. Start a transaction.
3. UPDATE that ID range.
4. **Update the progress checkpoint inside the same transaction**, when checkpoint and data live in the same DB.
5. COMMIT.
6. Emit progress completion signals only after COMMIT succeeds.

When job data and checkpoints reside in separate stores, atomicity is not automatic; use idempotent writes or reconciliation protocols.

### 12.2. Same-Transaction Checkpoint Example

Assume table:

~~~sql
CREATE TABLE backfill_progress (
    job_name TEXT PRIMARY KEY,
    last_completed_id BIGINT NOT NULL
);

INSERT INTO backfill_progress(job_name, last_completed_id)
VALUES ('customers-display-name', 0);
~~~

Inside one transaction (**`:from_id`**, **`:to_id`** represent application-bound named parameters, not literal console SQL):

~~~sql
BEGIN;

UPDATE customers
SET display_name = full_name
WHERE id >= :from_id
  AND id < :to_id
  AND display_name IS NULL;

UPDATE backfill_progress
SET last_completed_id = :to_id - 1
WHERE job_name = 'customers-display-name';

COMMIT;
~~~

**Important:** check affected row counts on the checkpoint update too, and if multiple workers run, coordinate/fence progress so a lagging worker cannot overwrite a checkpoint backward. A single scalar checkpoint fits only matching range-splitting and worker protocols. Use **`?`** placeholders with `PreparedStatement` in plain JDBC, or substitute literals when testing manually in a console.

### 12.3. `SKIP LOCKED` Is One Worker-Queue Option, Not Magic

For a job table with explicit states, PostgreSQL offers **`FOR UPDATE SKIP LOCKED`** so concurrent workers skip rows already locked by others:

~~~sql
BEGIN;

WITH picked AS (
    SELECT id
    FROM work_items
    WHERE status = 'PENDING'
    ORDER BY id
    LIMIT 100
    FOR UPDATE SKIP LOCKED
)
UPDATE work_items AS w
SET status = 'CLAIMED'
FROM picked
WHERE w.id = picked.id
RETURNING w.id;

COMMIT;
~~~

This assumes a `work_items(id, status)` table and designed worker protocol. **`SKIP LOCKED` guarantees neither global ordering nor fairness**, as locked rows get skipped. If a worker dies right after committing `CLAIMED`, items stay stuck unless lease timeouts and reclamation exist. If job execution must be atomic with marking `DONE`, consider external side effects and transaction duration carefully. Never treat `SKIP LOCKED` as a universal tool for splitting arbitrary large transactions.

## 13. Hot Locks, Lock Ordering, and Reducing Contention Scope

Even a tiny transaction stalls many requests if all update the same **hot row**—for instance, stock of a flash-sale item.

Race-prone pattern:

~~~text
SELECT quantity FROM inventory WHERE sku = ?
Java: if quantity > 0
UPDATE inventory SET quantity = quantity - 1 WHERE sku = ?
~~~

Without proper locking, isolation, or conditional writes, concurrent requests read the same initial quantity and make conflicting decisions.

One PostgreSQL option is a **single-statement conditional update**:

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE sku = ?
  AND quantity > 0
RETURNING sku, quantity;
~~~

**`?`** is a JDBC placeholder. If zero rows return, either the SKU does not exist or quantity hit zero; distinguish them if business contracts require. The `UPDATE` predicate plus `CHECK(quantity >= 0)` protects the invariant, though concurrent updates to the same SKU still serialize on that row. Never expect enlarging the pool to turn one hot row lock into infinite parallel write capacity.

### 13.1. Consistent Lock Ordering Rule

Two transfers might lock accounts 101 and 102 in opposite orders:

~~~text
Transaction A: lock 101 -> wait for 102
Transaction B: lock 102 -> wait for 101
                 |
               Deadlock
~~~

Standardizing **lock acquisition in ascending ID order**, regardless of transfer direction, eliminates this deadlock class. It does not eliminate every deadlock in complex schemas, so keep transactions short and handle SQLSTATE **`40P01`** cleanly.

### 13.2. Move Lock-Free Work Outside Transactions

Before starting a transaction, perform JSON parsing, syntax validation, pure calculations independent of concurrently mutating DB state, and payload building. Never call shipping HTTP APIs, upload files, or sleep while holding row locks when alternatives like **transactional outbox** apply.

Conversely, **never move consistency-critical balance checks outside the transaction** just to shorten it. Performance boundaries must still preserve business invariants.

## 14. Long Read-Only Transactions Also Have a Cost

PostgreSQL uses **MVCC**, so ordinary `SELECT`s do not acquire row locks like `SELECT FOR UPDATE`. Still, a long-running read-only transaction retaining an old snapshot can block VACUUM from reclaiming old row versions visible to that snapshot.

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;

SELECT COUNT(*) FROM orders;

-- Holds transaction open while Java builds a slow report.

COMMIT;
~~~

This does not mean every short `SELECT` under `READ COMMITTED` causes bloat. Impact depends on isolation level, snapshot age, concurrent update/delete churn, and transaction handling.

Ways to ease pressure:

- Close read transactions as soon as the snapshot is no longer needed.
- Use pagination and short transactions **when the contract allows pages to reflect evolving state**.
- For reports requiring one consistent snapshot, consider a replica/warehouse and accept intentional costs.
- Avoid holding transactions/Connections open while writing files, compressing reports, or sending emails.
- Monitor **`idle in transaction`**, transaction age, dead tuples, and autovacuum.

**Splitting a read-only transaction changes result consistency.** That is a trade-off, not a free optimization.

## 15. Errors, Retries, and Uncertain COMMIT Outcomes

The larger a transaction is, the more work and resources a retry wastes. Retries make sense only for **accurately classified errors** and **safely repeatable work units**.

| PostgreSQL SQLSTATE | Meaning | Action |
|---|---|---|
| **`40001`** | Serialization failure | Retry **whole transaction** with bounds if business allows |
| **`40P01`** | Deadlock detected | Can retry whole transaction; fix lock ordering |
| **`55P03`** | Lock not available | Inspect `NOWAIT`/`lock_timeout`; do not spin-retry endlessly |
| **`57014`** | Query canceled | Investigate cancellation reason and job state |
| **`08xxx`** | Connection error | Discard broken Connection; separate SQL failure from COMMIT failure |
| **`23505`** | Unique violation | Usually data conflict or idempotency collision requiring inspection |

Retry rules:

1. Maintain an **allowlist** of transient errors and per-operation policies.
2. Each attempt must open a fresh transaction, re-read state, and re-evaluate decisions if needed.
3. Clean up the failed transaction and return/close the Connection before backing off with jitter.
4. Bound attempts and total deadline; stop hammering an overloaded DB.
5. Track retry counts, committed rows, error rates, and end-to-end latency.

### 15.1. `SQLException` on COMMIT Does Not Prove Nothing Was Saved

~~~text
Java                          PostgreSQL
 |--- INSERT batch ----------->|
 |<-- executeBatch succeeds ---|
 |--- COMMIT ----------------->|
 |                       May have committed
 X network drops               |
 |<-- response never arrives --|
~~~

A batch may **already be committed** even though Java gets a connection error right at commit. Re-submitting with fresh event or operation IDs risks duplicating data.

Use **stable IDs, `UNIQUE` constraints, payload verification on conflict, and reconciliation** against the authoritative source. Under asynchronous replication, a newly promoted replica after failover might lag behind; never treat a missing row on a replica as proof the prior commit failed.

## 16. Observing Transactions and Locks in PostgreSQL

### 16.1. Finding Long-Running Open Transactions

~~~sql
SELECT pid,
       application_name,
       state,
       now() - xact_start AS transaction_age,
       now() - query_start AS query_age,
       wait_event_type,
       wait_event
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start;
~~~

**`transaction_age`** measures how long the transaction has been open, not exact hold time of one specific row lock. Interpret **`query_age`** alongside **`state`**; an idle session is not actively running SQL. **`wait_event_type`/`wait_event`** distinguish lock waits, I/O, and other observed waits.

### 16.2. Finding Blocking Sessions

~~~sql
SELECT pid AS blocked_pid,
       application_name,
       state,
       wait_event_type,
       wait_event,
       pg_blocking_pids(pid) AS blocking_pids
FROM pg_stat_activity
WHERE datname = current_database()
  AND wait_event_type = 'Lock';
~~~

Results are a **point-in-time snapshot**, not full lock-wait history. Permissions to view other sessions may be restricted; combine with logs and monitoring.

### 16.3. Commit, Rollback, and Tuple Counters

~~~sql
SELECT datname,
       xact_commit,
       xact_rollback,
       tup_inserted,
       tup_updated,
       tup_deleted,
       deadlocks
FROM pg_stat_database
WHERE datname = current_database();
~~~

These are **cumulative counters**, not instant rows/s or TPS rates. Subtract two samples over elapsed seconds to compute rates. **`xact_commit`** counts DBMS transactions per stats scope, not successful HTTP business requests.

### 16.4. WAL and Replica Lag

On PostgreSQL versions providing **`pg_stat_wal`**:

~~~sql
SELECT wal_records, wal_fpi, wal_bytes
FROM pg_stat_wal;
~~~

With standbys and proper permissions, inspect on primary:

~~~sql
SELECT application_name,
       state,
       sent_lsn,
       write_lsn,
       flush_lsn,
       replay_lsn,
       write_lag,
       flush_lag,
       replay_lag
FROM pg_stat_replication;
~~~

Lag columns may be NULL; interpret per replication mode and connection state. Huge batches can generate WAL bursts and cause replica lag; still, rising WAL **does not prove** lock contention. Measure them separately.

### 16.5. Configure Timeouts for Specific Purposes

- **`statement_timeout`:** caps individual statement duration in the DBMS.
- **`lock_timeout`:** caps wait time **to acquire a lock**, not how long a lock may be held afterward.
- **`idle_in_transaction_session_timeout`:** mitigates sessions abandoning open transactions.
- **`transaction_timeout`:** on supporting PostgreSQL versions, caps total transaction duration in the DBMS.

Never push aggressive low timeouts to production untested; timeouts can abort valid work and trigger extra retries/rollbacks.

## 17. Java and Connection Pool Metrics

| Essential metric | How to use it |
|---|---|
| **`rows_processed_per_second`** | Bulk throughput |
| **`transaction_duration_p95/p99`** | Track long transactions |
| **`query_duration_p95/p99`** | Separate slow SQL from pool waits |
| **`connection_acquire_duration`** | Whether borrowing from pool is slow |
| **`pool_active / idle / pending`** | Whether long transactions exhaust the pool |
| **`lock_wait_duration`** | Transaction impact on competing requests |
| **`batch_rows_actual`** | Actual row count per chunk |
| **`commit_duration`** | Whether transaction completion is slow |
| **`retry_count_by_sqlstate`** | Deadlock/serialization overhead |
| **`unknown_commit_outcome_count`** | Writes requiring reconciliation |
| **`backfill_rows_remaining`** | Background job progress |
| **`api_latency_p95/p99`** | Whether users are impacted |

Metric names are examples, not identical across libraries. Keep user IDs, event IDs, and personal data out of metric labels to prevent cardinality blowups and leaks.

**Connection hold duration** differs from **transaction duration**: code might borrow a Connection before `BEGIN` or keep holding it after `COMMIT`. Measure both to spot wasted hold time.

## 18. Practical Workflow for Picking Transaction Size

**Step 1 — Identify atomicity boundaries.** List rows and steps that must commit together. For independent data where consumers must not see partial imports, use a **staging table and activation flag** to ingest in chunks and publish atomically.

**Step 2 — Capture baseline.** Measure rows/s, TPS, duration p95/p99, lock waits, API p99, pool pending, and WAL/replication lag.

**Step 3 — Vary one parameter at a time.** Sweep batch sizes 10, 50, 200, 1,000 on representative data, holding workers and background load steady.

**Step 4 — Run competing workloads.** Exercise inventory or payment APIs concurrently during the import; never measure isolated job throughput alone.

**Step 5 — Test failures and restarts.** Inject errors before COMMIT, near COMMIT, and mid-chunk; verify checkpoints and idempotency without marking uncommitted progress done.

**Step 6 — Add guardrails.** Cap batch rows, bytes, concurrent workers, timeouts, and auto-pause jobs if API p99 or replica lag crosses thresholds.

A benchmark-selected batch size **remains valid only for the tested workload and environment**. Re-measure whenever data, indexes, instance counts, or storage change.

## 19. Common Mistakes

| Mistake | Why it hurts | Better approach |
|---|---|---|
| "Bigger batches are always better." | Longer locks, WAL spikes, heavy rollbacks | Measure p99/lock waits alongside rows/s |
| "Few rows means short transaction." | May wait on network after acquiring locks | Measure duration; strip non-DB work |
| "Per-row commits are always safe." | Can break atomic business operations | Define invariants first |
| "`executeBatch` commits atomically by itself." | Depends on Connection/auto-commit | Manage transactions explicitly |
| "MVCC eliminates all row locks." | Concurrent `UPDATE`s on one row still contend | Measure hot keys; shrink critical sections |
| "Enlarging the pool fixes lock waits." | Queues more transactions on the same row | Cut contention and concurrency |
| "External checkpoints can save beforehand." | Risks skipping uncommitted rows | Checkpoint in same DB transaction or reconcile |
| "`SKIP LOCKED` guarantees once-only processing." | Crashes post-claim allow duplicate runs | Leases, reclamation, idempotency |
| "Long read transactions cost nothing." | Snapshots block VACUUM | Bound snapshot lifetimes |
| "On deadlock, retry just the last `UPDATE`." | Aborted transaction invalidates prior reads | Retry the whole transaction |
| "COMMIT timeout proves nothing saved." | Server may already have committed | Operation IDs and reconciliation |
| "Higher rows/s means whole system is faster." | API p99 may spike severely | Measure user latency and throughput together |
| "Rolling back huge transactions is free." | Work done must be undone and re-run | Size chunks around business needs |

## 20. Self-Check Exercises

**Exercise 1 — Lock hold duration.** An `UPDATE` finishes in 10 ms, then Java keeps the transaction open for 5 more seconds calling HTTP. How are competing transactions updating the same row affected?

*Hint:* row locks normally remain held until `COMMIT`/`ROLLBACK`, not merely during `UPDATE` execution.

**Exercise 2 — TPS vs. rows/s.** A job processes 500 transactions/s × 1 row, then switches to 100 transactions/s × 30 rows. Which metric rises and which falls?

*Hint:* TPS drops from 500 to 100, while rows/s climbs from 500 to 3,000. Also check latency of concurrent requests.

**Exercise 3 — Atomicity.** Should debit and credit of a same-DB transfer be split into two transactions to cut lock hold time?

*Hint:* no, if business rules require atomicity. Optimize inside the single transaction instead of breaking boundaries.

**Exercise 4 — Backfill.** A job processes 1 million rows in 200-row chunks. Chunk 2,001 fails. Are previously committed chunks rolled back?

*Hint:* no, when each chunk is its own transaction. Design for incremental progress and safe resume.

**Exercise 5 — Checkpoint.** A job saves "finished ID 50,000" externally, then the matching batch COMMIT fails. What happens on rerun?

*Hint:* uncommitted rows are skipped. Keep progress synchronized with transaction commits.

**Exercise 6 — `SKIP LOCKED`.** A worker claims 100 jobs, commits `CLAIMED`, then crashes. Can completion be assumed?

*Hint:* no; add leases, reclamation, retries, and deduplication.

**Exercise 7 — Read snapshot.** A read-only `REPEATABLE READ` transaction holds a snapshot for 45 minutes. Can it affect VACUUM?

*Hint:* yes, it can pin old row versions needed by that snapshot.

**Exercise 8 — Picking batch size.** In hypothetical tests, batch 200 yields 22,000 rows/s with 14 ms lock-wait p95; batch 1,000 yields 24,000 rows/s with 130 ms lock-wait p95. APIs require lock-wait p95 under 20 ms. What should you do?

*Hint:* favor batch 200 or refine around it; never sacrifice SLO compliance for marginal rows/s gains.

**Exercise 9 — Deadlock.** Transaction A locks account 101 then 102; B locks 102 then 101. How do you reduce risk?

*Hint:* standardize lock ordering, shorten transaction duration, and handle deadlocks with whole-transaction retries.

**Exercise 10 — Lost COMMIT response.** Java sends `COMMIT` for a 100-event batch and loses the connection. Should it generate fresh event IDs and re-send all 100?

*Hint:* no; the prior commit may have succeeded. Keep stable IDs and reconcile.

## 21. Key Takeaways and Application

**Transaction size** encompasses more than row count—it includes modified bytes, SQL count, transaction duration, and contention. Batching rows boosts throughput by amortizing round trips and commit overhead, yet **longer lock holds can stall other APIs and inflate p95/p99**.

**Business atomicity comes first.** Never split a transfer into two transactions solely for speed. For independent imports/backfills, use moderate chunks, safe checkpoints, idempotent resume, and throttle outside transactions. Never hold locks across HTTP calls or sleeps when safer designs exist.

**Real optimization** achieves high rows/s **while** preserving latency, correctness, durability, and recovery. Measure lock waits, transaction age, WAL, replication lag, and pool metrics under representative loads, then tune batch size and concurrency from real data rather than universal defaults.
