# Write Batch Size and Balancing Lock Hold Time Against Commit Overhead

When a task must write hundreds of thousands or millions of rows, executing everything inside a single transaction usually creates a long-running transaction that holds many locks and generates huge log volume. Splitting the work into smaller batches bounds each transaction's duration, narrows contention scope, and lets the process yield resources between chunks. However, batches that are too small increase commit counts, round trips, log flush overhead, and coordination work.

Within **DATABASE_PERFORMANCE**, database performance optimization must rely on workload measurement, execution plans, statistics, and data access mechanisms. Write batch sizing is therefore a balancing decision: each batch must be large enough to amortize commit overhead, yet small enough to bound lock hold duration, log volume, memory, rollback duration, and impact on other transactions.

This lesson explains the cost of a write transaction, how batch size affects lock duration and commit overhead, key differences across DBMSs, how to design safe chunks and checkpoints, and how to benchmark to find a batch size suited to real workloads.

## 1. Write Batches and Transactions

A write batch is a group of INSERT, UPDATE, or DELETE operations executed as one unit of work. In the common model, one batch corresponds to one transaction:

~~~text
Start transaction
        |
        v
Write a group of rows
        |
        v
Check constraints / triggers / indexes
        |
        v
COMMIT
        |
        v
Release locks and complete transaction
        |
        v
Start next batch
~~~

For example, a task must update the status of 100,000 orders. It could be executed as:

- One transaction updating all 100,000 rows.
- 100 transactions, each updating 1,000 rows.
- 1,000 transactions, each updating 100 rows.

All three approaches can produce the same final data state, yet they differ in commit count, lock hold duration, active log volume, rollback cost, and contention with online traffic.

### Batch Size Is Not Just Row Count

Two batches of 1,000 rows can still have vastly different costs:

- One batch updates a small integer column; the other updates large JSON or text payloads.
- One batch touches 1,000 rows packed onto a few pages; the other touches 1,000 rows scattered across the table.
- One batch updates a single table; the other triggers cascades, multiple triggers, and heavy index maintenance.
- One batch updates independent rows; the other contends on the same account, inventory row, or summary key.

Therefore, consider row count, byte size, page count, index entries, involved tables, and execution duration together.

## 2. The Cost of a Single Commit

COMMIT marks a transaction complete and requires the DBMS to persist changes according to configured durability guarantees. Commit costs can include:

- Finalizing and writing the transaction log or WAL.
- Flushing logs to storage per durability policy.
- Waiting for replication acknowledgments if synchronous replication is configured.
- Updating transaction state and releasing resources.
- Network round trips between application and database.
- Coordination work in the driver, connection pool, and application layer.

With many tiny transactions, the fixed cost per commit can dominate the actual data write work. A transaction containing multiple rows amortizes transaction start/commit overhead and log flushes across many writes.

### A Commit Does Not Always Equal a Separate fsync

Many DBMSs support group commit: multiple concurrently waiting transactions can be flushed to the log in a single I/O flush. Thus, do not assume every COMMIT always triggers one isolated physical fsync. Actual batch gains depend on concurrent load, durability settings, storage, and the engine's logging mechanism.

Even with group commit, each small transaction still carries communication, transaction management, and coordination overhead. Conversely, overly large transactions can cause log bursts, stretch completion times, and inflate recovery costs.

### Commit Latency vs. Transaction Latency

Distinguish:

- **Statement time:** time to execute one SQL statement.
- **Transaction time:** from BEGIN to COMMIT/ROLLBACK.
- **Commit latency:** time from when the application sends COMMIT until acknowledgment returns.
- **Lock hold time:** interval during which a transaction holds locks that can affect other transactions.
- **End-to-end job time:** total time to complete the entire job across all batches.

A batch with short statement times can still have a long transaction if it waits long on locks. High commit latency can stem from log flushes, replication, or storage rather than locks.

## 3. Why Do Long Transactions Increase Contention?

Many lock types are held until the transaction ends. When a transaction stretches out, other transactions may have to wait longer to perform locking reads, updates, or deletes on related rows.

For instance, transaction A updates 20,000 order rows and commits only after finishing the entire batch. Meanwhile, transaction B trying to update one order locked by A may have to wait, even though B's change touches just one row.

Lock hold duration is influenced by:

- Number of locked rows and pages.
- Execution time of SQL and triggers.
- Time spent waiting on other locks within the same transaction.
- Application processing time between SQL statements.
- Non-database work executed before COMMIT.
- Log flush and replication latency at transaction end.

### Never Do Non-Database Work While Holding Locks

A common mistake is opening a transaction, updating some rows, and then calling an HTTP service, waiting for a user, or processing large files before committing. Locks may remain held throughout that entire wait.

Prepare required data before opening a transaction whenever possible. Keep transactions focused strictly on database operations requiring atomicity and finish early once work completes.

### Long Transactions Affect the System Beyond Locks

Depending on engine, a long transaction can:

- Pin old data versions longer and slow version reclamation.
- Pin undo records or transaction logs needed for rollback/recovery.
- Increase WAL/log volume processed and shipped to replicas.
- Increase replication lag or redo apply times.
- Make post-error rollback slow.
- Hold connections and transaction state longer, shrinking effective connection pool capacity.

In PostgreSQL, a long transaction or snapshot can hold back `xmin` and prevent vacuum from removing invisible row versions. In InnoDB, read views and undo history can remain pinned. Exact internals vary, yet the common result is that prolonged transactions inflate data-version management costs.

## 4. Why Are Overly Small Batches Also Expensive?

Splitting a transaction into many batches cuts per-batch lock duration, but raises commit counts.

If a job must write 1,000,000 rows:

| Batch size | Expected transactions |
|---:|---:|
| 10 | 100,000 |
| 100 | 10,000 |
| 1,000 | 1,000 |
| 10,000 | 100 |
| 100,000 | 10 |
| 1,000,000 | 1 |

This table illustrates transaction counts, not which size is optimal. A 10-row batch may be too small because commits and round trips dominate execution time. A 1,000,000-row batch may hold locks, logs, and transaction state far too long.

Costs that climb when batches are too small:

- More BEGIN/COMMIT cycles and network round trips.
- More transaction state tracking checks.
- More log flushes or durability waits depending on load and engine.
- More application calls and checkpoint updates.
- Potentially low overall throughput even though per-transaction lock duration is short.

Small batches remain useful when frequent yielding is required, online transaction waits must stay tiny, or per-chunk failure blast radius must be limited. The goal is finding a balance, not minimizing transaction count at all costs.

## 5. Why Are Overly Large Batches Also Expensive?

Large batches reduce commits but concentrate more work inside a single transaction.

### Larger Lock Footprint

A transaction updating many rows can hold many row/key locks, page locks, or related locks. It increases overlap probability with other transactions and can trigger lock escalation in some DBMSs.

### Longer Waits and Higher Deadlock Risk

The longer a transaction stays open, the wider the window for colliding with other transactions. If two transactions acquire locks in different orders, deadlock risk increases.

### Slower Rollback and Recovery

If a large transaction fails near the end, the DBMS may have to undo massive changes. The application may also have to re-run the entire batch without checkpoints or idempotency.

### Log and Replication Bursts

A huge batch can emit massive WAL/transaction log volume over a short interval, stressing storage, log backups, redo, and replication. Replicas can lag behind the primary if log generation outpaces apply speed.

### Memory and Auxiliary Resources

Large operations may require extra memory for sorts/hashes, triggers, foreign key checks, or intermediate structures. While a single transaction does not always hold every row in RAM, query operators and engine-specific state can increase resource demand.

### A Large Batch Can Block Critical Work

For example, a job updating 500,000 order statuses in one transaction can block user order edits for minutes. Total job time might look low, yet online transaction p95/p99 latency surges.

## 6. Relationship Between Batch Size, Lock Duration, and Commit Cost

Consider two opposing trends:

- As batch size grows, commit count for the same total work falls.
- As batch size grows, transaction lifetime and lock scope generally rise.

~~~text
Cost per row
^
|  Commit overhead
|  \
|   \____
|         \____
|
|                 Lock/rollback risk
|              ___/
|          ___/
|      ___/
+----------------------------------> Batch size
       small     medium     large
~~~

This is a qualitative diagram, not a predictive formula. Actual cost curves depend on workload, engine, storage, concurrency, and data access patterns.

A good batch size usually sits in the zone where:

- Per-row commit overhead is already sufficiently low.
- Transaction duration stays within acceptable bounds.
- Touched locks and pages do not trigger major contention.
- Log generation and replication keep pace.
- Rolling back a batch still completes within an acceptable window.
- Overall throughput rises without pushing online transaction latency past SLOs.

### Optimize for Both Objectives Simultaneously

Do not optimize batch job completion time in isolation. Track two sets of goals:

1. **Job performance:** total duration, rows/second, commit latency, and retry count.
2. **Shared workload health:** lock waits, deadlocks, online transaction p95/p99, CPU, I/O, logs, and replication lag.

A larger batch size can speed up the job while slowing down online transactions. When workloads share a database, evaluate whole-system impact.

## 7. Sizing Batches by Time Rather Than Row Count Alone

Row count is easy to implement but does not fully reflect cost. A sound operational pattern uses dual bounds:

- Cap rows per batch.
- Cap target transaction duration or processing time.

For instance, a job might start at up to 1,000 rows per transaction, yet close the batch early if approaching a configured time threshold. If a cluster of rows is heavier than usual, the time cap prevents transactions from running unexpectedly long.

Metrics to measure and tune:

- Duration from BEGIN to COMMIT.
- Rows inserted/updated/deleted.
- Pages or index entries touched, if observable.
- Commit latency.
- Lock waits and deadlock counts.
- Log bytes generated.
- Temp I/O, WAL/log throughput, and replication lag.

### Choosing a Time Target

No single transaction duration threshold fits every system. Base your target on:

- Online transaction SLOs.
- Maximum lock wait tolerable to the business.
- Recovery or retry time.
- Batch schedules and maintenance windows.
- Log write rate and replica apply capacity.

Targets must be validated by load testing. A 2-second transaction might be fine for an offline bulk load, yet unacceptable on a hot table serving interactive transactions.

## 8. Deterministic Ordering and Chunking

When splitting large work into chunks, clearly define which rows belong to each chunk. Key-range access on a stable key is usually easier to control than using `OFFSET` to skip processed rows.

Example processing records by ascending ID chunks:

~~~sql
SELECT id
FROM work_items
WHERE id > :last_processed_id
ORDER BY id
LIMIT :batch_size;
~~~

After processing and committing successfully, the application updates `last_processed_id` to continue from the next chunk.

### Why Avoid OFFSET for Deep Batch Jobs?

Large `OFFSET` values force the database to read and discard many rows before reaching the target chunk. When underlying data changes, offset boundaries also shift. Key ranges or unique-key cursors provide deterministic resume boundaries.

### Handling Gaps and Non-Matching Rows

If a job only processes rows where `status = 'PENDING'`, checkpoints must guarantee that rows skipped by filters or transient errors are not permanently missed. A common strategy is:

- Partition ranges by a deterministic key.
- Select eligible rows within that range.
- Commit updates and checkpoint atomically.
- Maintain a sweep pass or retry queue for failed rows.

Do not advance `last_processed_id` past unprocessed rows if business rules require processing every item.

## 9. Checkpoints and Atomicity Between Data and Progress

When each batch commits separately, the overall job is no longer one atomic transaction. If a job stops after batch 20, the earlier batches remain committed and cannot roll back with the final batch.

To resume safely, persist progress (checkpoints) and ensure checkpoints accurately reflect committed work.

### Updating Data and Checkpoints in the Same Transaction

If the checkpoint lives in the same database, update data and checkpoint in one transaction:

~~~sql
BEGIN;

UPDATE work_items
SET processed = TRUE
WHERE id > :range_start
  AND id <= :range_end
  AND processed = FALSE;

UPDATE batch_progress
SET last_completed_id = :range_end,
    updated_at = CURRENT_TIMESTAMP
WHERE job_name = 'rebuild_work_items';

COMMIT;
~~~

If the transaction rolls back, both data and checkpoint roll back together. If commit succeeds, both persist together.

This example assumes the range is fixed and all eligible rows in the range were updated successfully. If row-level errors occur or only partial work succeeds, the checkpoint must accurately reflect completed work.

### Checkpoints in External Systems

If checkpoints live in a queue, file, or separate service, database commit and checkpoint updates are not automatically atomic. Failure modes include:

- Database commits, but checkpoint write fails.
- Checkpoint updates first, then database rolls back.
- Worker loses connection after commit and does not know whether the transaction succeeded.

In those cases, design at-least-once processing paired with idempotency, transactional outbox/inbox patterns, or appropriate coordination protocols. Never assume request retries alone yield exactly-once semantics.

## 10. Idempotency and Retries on Batch Failures

Batches can fail due to deadlocks, lock timeouts, dropped connections, constraint errors, or infrastructure failures. Applications must know whether an operation can be safely retried.

### Idempotent Operations

An operation is idempotent when repeated execution produces no business outcome beyond the first successful execution.

Example setting a fixed state:

~~~sql
UPDATE orders
SET archived = TRUE
WHERE id >= :start_id
  AND id < :end_id
  AND archived = FALSE;
~~~

On re-execution, already archived rows are unaffected by this logic. In contrast, an additive update:

~~~sql
UPDATE accounts
SET balance = balance + :amount
WHERE account_id = :account_id;
~~~

is not idempotent: running it twice adds `:amount` twice. Use idempotency keys, applied-event tables, or duplicate-prevention guards.

### Retry Only Retryable Errors

Never retry every error infinitely. Consider bounded retries with backoff and jitter for deadlock victims or classified transient errors. Data errors, constraint violations, and logic bugs generally require fixing the cause rather than retrying.

Retry rules:

1. Ensure the failed transaction rolled back completely.
2. Identify retryable errors per engine/driver.
3. Cap maximum retry attempts.
4. Apply exponential backoff and jitter so workers do not retry in lockstep.
5. Guarantee batch idempotency or duplicate-suppression keys.
6. Log batch ID, range, attempt count, and outcome.
7. Route persistent failures to a dead-letter/reconciliation flow where appropriate.

### Never Blindly Retry a Transaction with Unknown Commit Status

If the connection drops right after sending COMMIT, the application may not know whether the database committed. Never assume rollback. Query an idempotency key or verifiable outcome record before re-executing.

## 11. Lock Acquisition Ordering and Deadlocks

Two transactions can deadlock when each holds a lock the other needs.

~~~text
Transaction A                 Transaction B
-------------                 -------------
Locks row 1                   Locks row 2
Needs lock on row 2           Needs lock on row 1
Waits for B                   Waits for A
             \               /
              \             /
                DEADLOCK
~~~

A key safeguard is accessing rows in a consistent order. If multiple workers update a set of keys, sort by primary key or a consistent ordering before updating.

Example:

~~~sql
SELECT id
FROM accounts
WHERE id = ANY(:account_ids)
ORDER BY id;
~~~

The application then processes accounts in that agreed order. Actual lock-order guarantees still depend on execution plans, engines, and statements; verify with execution plans and DBMS documentation.

### Do Smaller Batches Eliminate Deadlocks?

No. Smaller batches reduce lock counts and transaction durations in many cases, yet deadlocks can still happen if transactions acquire locks in different orders or if triggers/cascades touch additional tables.

Address both fronts:

- Shrink lock footprint and transaction duration.
- Standardize resource access ordering.
- Keep transactions short and avoid non-database waits.
- Implement bounded retries for deadlock victims.
- Capture deadlock graphs or equivalents to inspect lock cycles.

## 12. Locking Differences Across DBMSs

Do not apply one locking model blindly across every engine.

### PostgreSQL

PostgreSQL uses MVCC for ordinary queries. Readers generally do not lock rows in a way that blocks writers on the same row; however, `UPDATE`/`DELETE` and `SELECT FOR UPDATE` acquire row-level locks. Row locks are generally held until transaction end.

PostgreSQL does not have SQL Server-style row-to-table lock escalation. Still, large transactions hold many tuple locks, cause waits on hot rows, generate heavy WAL, create many dead tuples, and impede vacuum if transactions or snapshots run long.

Inspect waiting locks via `pg_locks`, `pg_stat_activity`, and relevant stats views. Settings such as `log_lock_waits`, `deadlock_timeout`, and `lock_timeout` aid investigation and control; tune them carefully against load and operational goals.

### MySQL InnoDB

InnoDB uses row-level locking on index records and may apply gap/next-key locks depending on isolation level, query, and access path. A transaction updating many rows can hold many locks until commit/rollback. Suitable indexes bound the locked record range; missing indexes can force scans that lock much wider ranges than expected.

Inspect transaction isolation, execution plans, deadlock logs, and lock wait telemetry such as Performance Schema or version-appropriate monitoring tools.

### SQL Server

SQL Server uses locks at multiple granularities including row, key, page, and table. The engine can perform lock escalation from many fine-grained locks to a coarser lock under certain conditions to reduce lock management overhead. When escalation happens, blocking scope widens.

Smaller batches reduce concurrent lock counts and escalation likelihood, though they do not guarantee preventing escalation because thresholds depend on lock count, memory, and configuration. Monitor actual execution plans, lock escalation events, waits, and deadlock graphs.

### High-Level Comparison

| Aspect | PostgreSQL | MySQL InnoDB | SQL Server |
|---|---|---|---|
| Common read mechanism | MVCC | MVCC/consistent read | Locking and row versioning depending on config |
| Write locks | Row-level tuple locks and table-level locks | Index record, gap/next-key depending on conditions | Key/row, page, table |
| Lock escalation | No traditional row-to-table escalation | Does not follow SQL Server's common escalation model | Can occur |
| Long transactions | Can hold row locks, snapshots/xmin, increase vacuum pressure | Hold record/gap locks and undo history | Hold locks, logs, and can trigger escalation |
| Investigation | `pg_locks`, `pg_stat_activity`, logs | Performance Schema, InnoDB status/deadlock logs | DMVs, Extended Events, deadlock graphs |

Tool names, views, and observability features vary by version. Consult documentation for your exact deployed engine to choose the right metrics.

## 13. Indexes and Batch Lock Scope

Indexes do more than speed up reads; they shape how many rows and ranges `UPDATE`/`DELETE` must search.

Example:

~~~sql
UPDATE orders
SET status = 'ARCHIVED'
WHERE tenant_id = :tenant_id
  AND created_at < :cutoff
  AND status = 'CLOSED';
~~~

Without a suitable index, the DBMS may scan many rows to locate rows needing updates. Depending on engine and isolation, lock scope or work performed can be wider than expected.

A candidate index to evaluate:

~~~sql
CREATE INDEX idx_orders_archive_batch
ON orders (tenant_id, status, created_at, order_id);
~~~

Column order must reflect filter predicates, chunking keys, and other workloads. Extra indexes also add work to INSERT/UPDATE/DELETE, so measure carefully.

### Indexes Help Shrink Rows Locked

With good selectivity, an index lets the engine locate target rows instead of scanning unrelated rows. This can reduce:

- Rows examined.
- Pages read.
- Statement duration.
- Rows potentially locked or updated.

However, for a batch updating most of a table, a sequential scan can be cheaper. Indexes are not universally beneficial and never eliminate locks on rows actually updated.

### Foreign Keys, Triggers, and Cascades

An UPDATE on a parent table can fire foreign key checks, triggers, or cascades onto other tables. Batch sizing must account for all downstream work, not just row counts in the primary table.

If a 500-row batch triggers 10,000 child-table changes, lock footprint and log volume will be far larger than the initial 500 suggests.

## 14. Isolation Levels and Contention Scope

Isolation levels govern isolation among transactions and affect locking or snapshots.

Common levels:

- **Read Committed:** each statement may see a fresh snapshot per engine rules.
- **Repeatable Read:** preserves read consistency within a transaction per engine specification and implementation.
- **Serializable:** requires outcomes equivalent to serial execution; may incur locks or serialization failures requiring retries.

Identical names do not guarantee identical internal behavior across engines. For instance, InnoDB under Repeatable Read may use next-key locking for certain range operations; PostgreSQL Repeatable Read uses snapshot isolation and can exhibit serialization anomalies distinct from Serializable.

### Small Batches Do Not Automatically Preserve Isolation

Splitting work across multiple transactions means each batch may observe a different snapshot and commit independently. This changes atomicity and can alter outcomes if related data changes between batches.

If business logic needs one consistent logical snapshot for the entire job, design data watermarks, versions, cutoffs, or appropriate snapshot mechanisms. Holding one huge transaction solely to pin a snapshot can strain the database; balance consistency requirements against resource limits.

## 15. Example Batch Worker Using SKIP LOCKED in PostgreSQL

A job queue can be processed concurrently by multiple workers. Each worker claims a batch of pending jobs, locks them, and skips rows already locked by other workers.

~~~sql
BEGIN;

WITH batch AS (
    SELECT id
    FROM work_items
    WHERE status = 'PENDING'
    ORDER BY id
    LIMIT 500
    FOR UPDATE SKIP LOCKED
)
UPDATE work_items AS w
SET status = 'PROCESSING',
    claimed_at = clock_timestamp()
FROM batch AS b
WHERE w.id = b.id
RETURNING w.id;

COMMIT;
~~~

This example illustrates claiming up to 500 rows in a short transaction. After commit, the worker processes jobs outside the transaction or in separate transactions per business rules.

### Why Is SKIP LOCKED Useful?

Workers do not wait on rows locked by other workers; they skip them and claim other eligible rows. This fits queue-like workloads that do not require processing every row in strict global order.

Limitations:

- A long-locked row can be skipped repeatedly and delayed.
- Completion order is not guaranteed.
- Requires lease/timeout recovery if a worker crashes after claiming.
- The `PROCESSING` state needs expiration or re-claim rules.
- Requires an index supporting the filter and order, such as on status/id.
- Exact `SKIP LOCKED` behavior depends on engine and isolation level.

Never hold a transaction open while a worker calls external services unless row locks are genuinely needed the entire time. Claim in a short transaction, commit, process, and update outcomes in another transaction—using idempotency and leases to handle mid-flight worker failures.

## 16. Atomicity: One Large Transaction or Many Small Transactions?

One large transaction offers all-or-nothing atomicity: everything succeeds or rolls back together. This is vital for financial entries or multi-table updates that must become visible at a single instant.

Many small batches cut lock hold durations and limit rollback blast radius, yet earlier committed batches remain persisted if a later batch fails. Therefore, never split transactions for performance while breaking business semantics.

### When All-or-Nothing Is Required

If all changes must be atomic, you may need a single transaction, or a staging/swap/visibility-flag pattern that prepares data in batches and publishes only upon completion. Exact design depends on the database and consistency requirements.

### When Partial Progress Is Acceptable

For backfills, archiving, or maintenance, per-chunk commits are viable if:

- Each chunk is business-independent.
- Reliable checkpoints exist.
- Retries do not duplicate effects.
- Resuming after failure is supported.
- Progress reporting and reconciliation exist.
- Users never observe invalid intermediate states.

### Load Into Staging First, Then Apply

Another approach loads data into a staging table across multiple batches, validates it, and applies final changes in a controlled step. This shortens transactions touching hot tables, though the publish/swap step still requires proper atomicity and locking.

## 17. Adaptive Batch Sizing

A fixed batch size may fail under changing load. A 2,000-row batch might finish quickly at low load yet drag on when storage or lock contention spikes.

Bounded adaptive adjustment can help:

- When transaction duration, lock waits, and replication lag are low, step batch size up gradually.
- When lock waits, p95/p99, log backlogs, or transaction durations cross thresholds, step batch size down.
- When commit latency dominates job time and lock duration has headroom, test slightly larger batches.
- When large batches trigger deadlocks or long rollbacks, shrink batch size and review lock ordering.
- Enforce explicit min/max bounds to prevent oscillation or unbounded growth.

Never tune based on a single metric. For instance, rising commit latency may stem from storage or replication; shrinking batch size can multiply commits and worsen the problem. Diagnose the bottleneck first.

### Adjusting by Transaction Duration

A simple controller can target a transaction duration window. After each batch, the application records actual duration and adjusts the next batch's row count.

This is a heuristic, not a substitute for safety limits. Avoid ramping batch size up too aggressively, and maintain caps on rows, duration, log volume, and resources.

## 18. Benchmarking to Find the Right Batch Size

Never pick a batch size by intuition or from a single run on an idle environment. Test multiple sizes under representative load.

### Test Matrix

| Test dimension | Cases |
|---|---|
| Batch size | 50, 100, 500, 1,000, 5,000, 10,000 |
| Operation type | INSERT, UPDATE, DELETE, upsert |
| Data profile | Narrow/wide rows, few/many indexes, triggers/FKs |
| Contention | Low-contention tables and hot tables |
| Concurrency | Single worker, several workers, production-level load |
| Storage | Warm cache, realistic I/O, logging/replication |
| Timing | Transaction duration, commit latency, total job time |

These numbers are illustrative starting points. Actual ranges must reflect your data scale and system limits.

### Metrics to Record

- Rows per second and total job duration.
- Transaction duration p50/p95/p99.
- Commit latency p50/p95/p99.
- Lock wait time and lock timeout count.
- Deadlock count and retry count.
- Rows/pages read and written.
- WAL/transaction log bytes per second.
- Log flush latency and storage latency.
- Temp I/O, CPU, and memory.
- Replication lag or redo queue.
- Rollback duration under controlled failure tests.
- p95/p99 of impacted online transactions.

### Benchmarking Procedure

1. Select a representative dataset and workload.
2. Record a baseline before changing batch size.
3. Run each batch size across the same total row volume.
4. Keep worker counts and load levels comparable.
5. Include warm-up and multiple repetitions.
6. Collect latency, locks, logs, I/O, and throughput.
7. Verify data accuracy and checkpoint correctness.
8. Inject mid-job failures to verify resume behavior.
9. Compare both job duration and online transaction impact.
10. Choose a batch size range achieving strong throughput while meeting SLOs and operational limits.

Never compare a small batch on a warm cache against a large batch on a cold cache. Nor run options sequentially under shifting background load and attribute differences to batch size.

## 19. Interpreting Lock and Commit Telemetry

When a batch job runs slowly, identify where time is spent.

### If Lock Waits Dominate Time

- Identify which transactions hold locks.
- Check whether batches update overlapping hot rows.
- Verify indexes and WHERE predicates narrow access scope.
- Reduce batch size or worker concurrency.
- Standardize lock acquisition order.
- Remove non-database work from inside transactions.
- Review isolation level and range locking.

### If Commit Latency Dominates Time

- Inspect log flush/WAL latency and storage.
- Check replication acknowledgments or synchronous replication.
- Verify whether group commit and appropriate concurrency apply.
- Measure commit counts and network round-trip overhead.
- Gradually test larger batch sizes if lock duration has headroom.
- Never disable durability or synchronous replication merely to boost benchmarks if doing so violates data safety requirements.

### If Statement Time Is High While Lock Waits Are Low

- Inspect the execution plan.
- Check scans, indexes, sorts, triggers, and foreign key checks.
- Check CPU, buffer reads, physical I/O, and temp spills.
- Split statements if a single statement touches too many rows and business logic permits.
- Consider suitable indexes while measuring extra write cost.

### If Replication Lag Grows

- Measure primary log generation rate against replica apply rate.
- Check whether batches generate log bursts.
- Lower batch size or worker count if replicas fall behind.
- Inspect synchronous settings and storage/network capacity.
- Monitor backlog recovery time after the batch completes.

## 20. Common Mistakes

- **Sizing batches by row count alone:** ignores row width, indexes, triggers, and pages touched.
- **Running a massive job in one transaction:** holds locks and snapshots long, making rollback costly.
- **Using overly tiny batches:** commits and round trips dominate execution time.
- **Raising batch size solely to cut commits:** can spike lock waits, log bursts, and replication lag.
- **Keeping transactions open across external service calls:** extends lock holds needlessly.
- **Using deep OFFSET for chunking:** wastes work skipping rows and suffers boundary drift.
- **Updating checkpoints before commit:** can mark progress complete even if data rolls back.
- **Updating checkpoints after commit without idempotency:** dropped connections can re-run batches and double-apply effects.
- **Omitting deadlock retry handling:** one failed batch aborts the entire job.
- **Retrying all errors infinitely:** masks logic bugs and triggers retry storms.
- **Assuming small batches eliminate deadlocks:** lock ordering and triggers can still form cycles.
- **Adding workers without measuring:** extra workers contend on the same indexes, pages, rows, or storage.
- **Ignoring engine lock escalation:** behavior differs across PostgreSQL, InnoDB, and SQL Server.
- **Measuring only job time:** can hide severe degradation in online application p95/p99.
- **Disabling durability for benchmarks:** results do not reflect production and risk data loss.

## 21. Write Batch Design Checklist

Before deploying a large write task, answer:

1. How many rows and bytes of data are in each batch?
2. Which tables, indexes, triggers, and foreign keys are affected?
3. What are the target transaction duration and commit latency?
4. How long are locks held, and do they overlap online workloads?
5. Are there hot rows, hot pages, hot keys, or range locks?
6. Is lock acquisition order consistent across all workers?
7. Can the job be split into business-independent chunks?
8. Are checkpoints committed atomically with data changes?
9. Are batches idempotent or guarded against duplicate processing?
10. Are retries bounded with backoff and error classification?
11. Does the isolation level match consistency requirements?
12. Can log throughput and replication keep up?
13. How long does rolling back a batch take?
14. Are worker count and batch size tuned to current load?
15. Did benchmarks measure both job throughput and shared workload p95/p99?

## Conclusion

Write batching balances two competing costs. Small batches keep transactions short and shrink lock footprints in many scenarios, but increase commits and coordination overhead. Large batches amortize commit cost per row, but hold more locks longer, create log bursts, inflate rollback times, and impact online transactions.

The right size depends on data shape, indexes, triggers, isolation, engine, storage, and concurrency. Chunk by deterministic keys, design atomic checkpoints and safe retries, and measure transaction duration alongside commit latency, lock waits, deadlocks, log throughput, and replication lag. Pick batch sizes via repeatable benchmarks, confirming that job throughput never degrades shared workload SLOs.
