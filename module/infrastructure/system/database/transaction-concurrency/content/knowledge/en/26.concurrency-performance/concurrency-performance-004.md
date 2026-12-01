# Hotspots on a Single Row, a Unique Key, or an Index Range

A system can run thousands of concurrent transactions yet still bottleneck because all of them need one small resource: a summary row, a popular unique key, or a slice of an index. This is a **contention hotspot**—a focal point of resource contention.

Hotspots rarely occur because the database lacks the ability to run in parallel across an entire table. They happen because many transactions need the same resource that the database must protect in serial order. Separate transactions can update independent rows rapidly, but when they all modify one row or compete for one key, throughput for that operation group is bounded by how fast the resource can be serialized.

This lesson distinguishes three hotspot types:

1. **Hot row:** many transactions simultaneously read-to-update or write to a single row.
2. **Hot unique key:** many transactions contend on a single unique value or operate on one popular business key.
3. **Hot index range/page:** many transactions scan, lock, or insert into the same index region; sometimes the bottleneck is a logical lock on the range, and other times it is a latch/mutex protecting a B-tree page.

Distinguish **lock contention** from **latch/page contention**. Locks typically protect consistency across transactions and can persist until COMMIT/ROLLBACK. Latches or mutexes typically protect internal data structures briefly, such as an index page being modified. Both can slow queries down, yet their diagnosis and optimization differ.

## 1. Signs of a Hotspot

A hotspot usually manifests through one or more symptoms:

- Many requests wait on the same row, key, or index resource.
- Overall CPU is not high, yet latency climbs as concurrency increases.
- Adding workers fails to increase throughput; sometimes p95/p99 gets worse.
- A very short UPDATE statement has many waiting sessions.
- A counter or status row is updated continuously.
- Many requests try to create the same code, claim the same job, or process the same idempotency key.
- Range-scan transactions hold locks across the same index slice.
- Appending to the end of a B-tree index causes page latch contention despite distinct keys.
- Deadlocks or lock timeouts rise during peak traffic.

Not every lock wait is a hotspot. A transaction that forgot to COMMIT can block many sessions even on a lightly accessed resource. A query missing an index can lock far too many rows. Examine frequency, waiter counts, wait durations, and the specific resource before concluding.

A useful indicator is throughput versus concurrency:

~~~text
Throughput
  ^
  |                  _________
  |              ___/
  |          ___/
  |      ___/
  |  ___/
  +----------------------------> Concurrent workers
                 |
                 +-- Hotspot begins capping throughput
~~~

When adding workers leaves throughput nearly flat while wait times climb, the system is spending more time queuing to access the same resource.

## 2. Three Common Hotspot Patterns

| Type | Contended Resource | Examples | Common Symptoms |
|---|---|---|---|
| Hot row | A single record in clustered/heap/index | An inventory row, account balance, global counter | Heavy lock waits on the same primary key |
| Hot unique key | A single value in a unique index | Same email, order code, idempotency key | Duplicate-key errors, waits during uniqueness checks |
| Hot index range | A key range or records within a range | Workers claiming jobs by status, updates by tenant/time | Gap/next-key/key-range locks, many records blocked |
| Hot index page | A B-tree page or internal structure | Inserting monotonically increasing keys at index tail | Latch/mutex/page contention despite distinct keys |

A system can experience multiple types at once. For instance, a jobs table with UNIQUE(job_key) and an index on status and created_at where workers claim a READY range can suffer record contention, range locks, and page contention during index updates simultaneously.

## 3. How Lock Contention Differs from Latch Contention

This is the most important distinction when investigating a hotspot.

### Lock Contention

Locks coordinate transactions to preserve data consistency and isolation. For example, transaction A UPDATEs a row; transaction B UPDATEs the same row and must wait for A to COMMIT or ROLLBACK.

Characteristics:

- Has a clear relationship between the lock-holding transaction and waiting transactions.
- Can last for the entire duration of the transaction.
- Visible via the lock manager or catalog/Performance Schema/DMVs.
- Solved via shorter transactions, narrower lock scope, consistent lock order, proper schema/indexes, or write-model changes.

### Latch or Mutex Contention

Latches/mutexes protect internal database structures such as B-tree pages, the buffer pool, or memory management structures. They are held very briefly to prevent two threads from mutating internal structures concurrently.

Characteristics:

- Does not necessarily map to a transaction holding a row lock.
- Held for much shorter intervals than transaction locks.
- Can happen when many distinct keys land on the same index page.
- Diagnosed via wait events, latch/mutex instrumentation, or wait statistics.
- Solved by changing access patterns, index design, insert patterns, partitioning, or engine settings.

Example: 10,000 transactions insert 10,000 distinct IDs into the same trailing region of a B-tree. There are no duplicate keys and not necessarily row-lock conflicts, yet threads still contend on the index page or internal latches.

| Question | Lock Contention | Latch/Page Contention |
|---|---|---|
| What does it protect? | Transaction consistency | Internal data structures |
| Hold duration | Potentially until COMMIT/ROLLBACK | Usually very brief |
| Clear blocking transaction? | Usually yes | Not necessarily |
| Example | Two UPDATEs on the same row | Many INSERTs into the same leaf page |
| Tools | Lock wait graphs, transaction views | Wait events, latch/mutex statistics |

Do not apply row-lock fixes to latch contention. Raising lock timeouts also cannot resolve a page latch hotspot.

## 4. Hot Row: Many Transactions Updating One Row

A classic example is an inventory table:

~~~sql
CREATE TABLE inventory (
    product_id BIGINT NOT NULL PRIMARY KEY,
    available_quantity INT NOT NULL
) ENGINE = InnoDB;

INSERT INTO inventory (product_id, available_quantity)
VALUES (42, 100);
~~~

Many requests purchase product 42 concurrently. Each request must decrement available_quantity.

A safe approach is a conditional atomic update:

~~~sql
UPDATE inventory
SET available_quantity = available_quantity - 1
WHERE product_id = 42
  AND available_quantity > 0;
~~~

The database ensures the check and decrement execute as a single atomic statement. The application checks affected rows:

- 1 row: reserved one unit.
- 0 rows: out of stock or product_id does not exist; distinguish them if business rules require.

This prevents application-tier read-modify-write bugs, yet **does not eliminate hot-row contention**. Every request still updates the same record, so the database must serialize conflicting writes on that row.

If 500 requests buy product 42 simultaneously, they cannot all mutate the exact same balance value without conflict. Some requests will wait. This is the natural limit of storing mutable state in a single row.

### 4.1. Two-Session Experiment

Use two MySQL InnoDB sessions.

Session A:

~~~sql
START TRANSACTION;

UPDATE inventory
SET available_quantity = available_quantity - 1
WHERE product_id = 42
  AND available_quantity > 0;

-- Do not COMMIT yet.
~~~

Session B:

~~~sql
START TRANSACTION;

UPDATE inventory
SET available_quantity = available_quantity - 1
WHERE product_id = 42
  AND available_quantity > 0;
~~~

B's UPDATE will wait for the lock on row 42 held by A.

When A COMMITs:

~~~sql
COMMIT;
~~~

B proceeds, evaluates the condition against the current state, and performs the update if quantity is still greater than 0. Then B COMMITs.

This experiment shows how even a short statement becomes a serialization point when all requests touch the same row.

## 5. Why You Should Not Read and Write an Absolute Value

Suppose initial quantity is 10.

~~~text
Session A                         Session B
---------                         ---------
SELECT quantity = 10              SELECT quantity = 10
Compute 9                         Compute 9
UPDATE quantity = 9               UPDATE quantity = 9
COMMIT                            COMMIT
~~~

If the application reads the value, computes outside the database, and writes back an absolute value, one update can overwrite the other's result. This is a logical lost update.

Using an atomic UPDATE:

~~~sql
UPDATE inventory
SET available_quantity = available_quantity - 1
WHERE product_id = 42
  AND available_quantity > 0;
~~~

lets the database perform the arithmetic against the current value. Still, all writers contend on the same row. Correctness and scalability are two separate concerns:

- Atomic UPDATE solves update correctness.
- Data-model changes or write distribution reduce the hotspot.

## 6. Ways to Reduce Hot-Row Contention

No single technique fits every hot row. Consider consistency requirements, write rate, read patterns, and tolerance for stale data.

### 6.1. Shorten Transactions

Hold locks as briefly as possible:

- Perform only necessary operations inside the transaction.
- Never call HTTP APIs while holding row locks.
- Never send emails or wait on a message broker inside a transaction.
- Avoid reading unrelated data after locking a row.
- Commit as soon as business invariants are secured.

For example, avoid:

~~~text
BEGIN
  UPDATE inventory
  Call payment API
  Wait for external response
  Write audit
COMMIT
~~~

A better design usually splits the workflow into states and events, using idempotency, an Outbox, or a Saga for external work.

### 6.2. Reduce Write Frequency

If every request increments a global counter, batch multiple increments into fewer writes. For instance, buffer events in the application or a queue, then update the total in batches.

Trade-offs:

- Fewer updates to the hot row.
- The total value may lag.
- Must handle crashes, retries, and duplicate events.
- Must define clearly when counts need immediate accuracy.

Do not batch if business rules require every request to be reflected immediately and enforce limits against that counter.

### 6.3. Split a Counter into Buckets (Striped Counter)

If a counter only needs aggregation on read, split one row into multiple buckets:

~~~sql
CREATE TABLE counter_shards (
    counter_name VARCHAR(100) NOT NULL,
    shard_id INT NOT NULL,
    counter_value BIGINT NOT NULL,
    PRIMARY KEY (counter_name, shard_id)
) ENGINE = InnoDB;
~~~

Each writer picks one of N shards:

~~~sql
UPDATE counter_shards
SET counter_value = counter_value + 1
WHERE counter_name = 'page_views'
  AND shard_id = 3;
~~~

Read the total:

~~~sql
SELECT SUM(counter_value) AS total_views
FROM counter_shards
WHERE counter_name = 'page_views';
~~~

Instead of all writers updating one row, writes spread across multiple rows. If shard selection is reasonably uniform, contention drops.

Considerations:

- Choose shards using a stable hash or suitable random distribution.
- A shard can still become hot if distribution is skewed.
- Reading the total requires summing more rows.
- Counter resets or rollovers must be coordinated cleanly.
- If the counter enforces immediate quotas, delayed aggregation or distributed updates can allow quota overruns.

Striped counters work well for metrics, view counts, or aggregatable statistics. Do not use them directly for monetary balances or inventory caps if splitting breaks global invariants.

### 6.4. Partition by Tenant or Resource

If one system-wide summary row is updated by all tenants, store state per tenant or per resource group:

~~~sql
CREATE TABLE tenant_counters (
    tenant_id BIGINT NOT NULL PRIMARY KEY,
    request_count BIGINT NOT NULL
);
~~~

Requests from different tenants update different rows, isolating contention per tenant.

If a single tenant generates extreme load, tenant partitioning alone may not suffice; multiple buckets within that tenant may be needed.

### 6.5. Use a Queue or Single-Writer for Truly Sequential Resources

Some operations require strict processing order on a resource, such as issuing sequence numbers or updating an aggregate with complex invariants. Requests can be placed into a queue and processed by a single consumer or consumer group partitioned by resource key.

Advantages:

- Processing order can be controlled.
- Work can be batched.
- Fewer transactions directly contend on locks.

Trade-offs:

- The queue becomes the waiting buffer.
- Messages must be idempotent.
- Single-partition/single-writer throughput still has an upper bound.
- Latency grows if backlog builds.
- Poison messages and retries must be handled.

A queue does not erase the sequential limit of a single resource; it makes the queue explicit and easier to control.

## 7. Hot Rows in Account Balances and Inventory

Do not split every hot row mechanically. Some states require a single consistent value.

### Account Balances

If an account balance is a financial invariant, debit/credit operations must serialize per account or use a ledger with strict accumulation and balance checks.

A common model appends immutable ledger entries:

~~~sql
CREATE TABLE account_entries (
    entry_id BIGINT NOT NULL PRIMARY KEY,
    account_id BIGINT NOT NULL,
    amount DECIMAL(18, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    KEY idx_account_created (account_id, created_at)
);
~~~

An append-only ledger avoids updating the same balance row on every transaction. However, to prevent negative balances, the system still needs a synchronization or balance-control mechanism, such as an account guard row, allocated limits, or per-account serialization.

You can maintain a balance projection for fast reads, updated in the same transaction as the ledger—though that balance row can still become hot. The goal is separating immutable history from projections and choosing the right concurrency strategy for financial invariants.

### Inventory

If overselling must be prevented, the check must be atomic:

~~~sql
UPDATE inventory
SET available_quantity = available_quantity - 1
WHERE product_id = 42
  AND available_quantity >= 1;
~~~

At very high volume on an extremely hot product, inventory quotas can be allocated across buckets, warehouses, or regions. Each bucket owns its quota, with total quotas not exceeding total stock. This spreads writes but complicates quota transfers, returns, and handling depleted buckets.

Do not rely on simple eventual consistency for inventory if the business cannot tolerate overselling.

## 8. Hot Unique Key: Many Transactions Contending on One Unique Value

A unique index ensures no two rows share the same business key. Yet when multiple transactions INSERT the same value concurrently, they must be coordinated.

Example:

~~~sql
CREATE TABLE idempotency_keys (
    tenant_id BIGINT NOT NULL,
    request_key VARCHAR(100) NOT NULL,
    request_hash CHAR(64) NOT NULL,
    result_id BIGINT,
    PRIMARY KEY (tenant_id, request_key)
) ENGINE = InnoDB;
~~~

Two requests both submit (tenant_id = 7, request_key = K-123).

~~~text
Transaction A                         Transaction B
-------------                         -------------
INSERT (7, K-123)                     INSERT (7, K-123)
Holds unique entry                    Waits for A's outcome
COMMIT                                Receives duplicate-key error
~~~

If A commits, B cannot insert a second row. If A rolls back, B can proceed with its INSERT and become the winning transaction.

This is not a bug in unique indexes; it is the database protecting an invariant. Still, if many requests share one key, it becomes a hotspot with elevated lock waits or duplicate-key errors.

### 8.1. When Is This Intended Behavior?

If multiple requests are retries of the same operation, only one execution should succeed. A unique constraint on the idempotency key is the right deduplication mechanism.

The application should:

1. Use a stable idempotency key for the same intent.
2. Store a request hash or fingerprint.
3. If key and payload match, return the stored result.
4. If the key matches but the payload differs, return a conflict.
5. If the first transaction is still in flight, later requests wait or receive an in-progress status per the API contract.
6. Never execute side effects before determining whether the request is a duplicate.

### 8.2. When Is Unique-Key Contention a Sign of Poor Design?

For example, when a shared constant code is used for all requests:

~~~text
request_key = "DEFAULT"
~~~

If every request INSERTs the same key, they all contend on the same entry. The key is likely scoped incorrectly. If an idempotency key must be unique per client request, generate a distinct key per intent rather than a shared value.

However, never generate a fresh random key on every retry of the same intent—that breaks idempotency. Keys must distinguish independent intents while staying stable across retries of the same intent.

## 9. Distinguishing Duplicate-Key Conflicts from Index-Page Hotspots

Two situations look similar on the surface yet have different causes:

### Duplicate-Key Conflict

Two transactions attempt to insert the same unique value. One waits for the other to commit or roll back, then either receives a duplicate-key error or proceeds if the first rolls back.

Symptoms:

- Error 1062 in MySQL.
- SQLSTATE 23505 in PostgreSQL.
- Error 2601/2627 in SQL Server.
- Lock waits tied to unique index entries.

### Index-Page/Latch Hotspot

Many transactions insert distinct keys that land on the same B-tree page or hot index region. There is no duplicate business key, yet threads contend on latches, mutexes, or page-level synchronization.

Example:

~~~text
Monotonically increasing index:

... 1001, 1002, 1003, 1004, 1005, 1006
                                      ^
                                many new INSERTs
                                hit the rightmost page
~~~

This is a rightmost-leaf-page hotspot. Unlike unique conflicts, every key is distinct and every INSERT is valid.

To resolve it, determine whether the actual wait is a transaction lock or a latch/page wait. Adding unique constraints will not fix page latches. Conversely, changing ID generation to reduce page contention will not fix duplicate business keys.

## 10. Hot Index Range: Many Transactions Accessing One Range

A range query can become a hotspot when many transactions lock or update the same index range simultaneously.

Example jobs table:

~~~sql
CREATE TABLE jobs (
    job_id BIGINT NOT NULL PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    priority INT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    KEY idx_status_priority_created
        (status, priority, created_at)
) ENGINE = InnoDB;
~~~

Multiple workers concurrently search for high-priority READY jobs:

~~~sql
SELECT job_id
FROM jobs
WHERE status = 'READY'
ORDER BY priority DESC, created_at
LIMIT 10
FOR UPDATE;
~~~

If every worker scans the same READY index slice, they can contend on the locked records and gaps. Depending on isolation level, indexes, and query plan, InnoDB may acquire record/next-key locks across the scanned range.

A query returning 10 jobs does not mean only 10 index entries were accessed or locked. Inspect the execution plan and lock instrumentation.

### 10.1. Range Contention Experiment in InnoDB

Prepare test data:

~~~sql
DROP TABLE IF EXISTS jobs_lab;

CREATE TABLE jobs_lab (
    job_id BIGINT NOT NULL PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    priority INT NOT NULL,
    created_at DATETIME NOT NULL,
    KEY idx_status_priority (status, priority, job_id)
) ENGINE = InnoDB;

INSERT INTO jobs_lab (job_id, status, priority, created_at)
VALUES
    (1, 'READY', 100, '2026-11-14 10:00:00'),
    (2, 'READY', 90,  '2026-11-14 10:01:00'),
    (3, 'READY', 80,  '2026-11-14 10:02:00'),
    (4, 'DONE',  70,  '2026-11-14 10:03:00');
~~~

Session A at REPEATABLE READ:

~~~sql
SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

SELECT job_id
FROM jobs_lab
WHERE status = 'READY'
  AND priority >= 80
FOR UPDATE;
~~~

Session B tries to insert a new job into the related range:

~~~sql
START TRANSACTION;

INSERT INTO jobs_lab (job_id, status, priority, created_at)
VALUES (5, 'READY', 85, '2026-11-14 10:04:00');
~~~

Depending on the execution plan and scanned index range, the INSERT may wait on A's gap/next-key lock. Observe via Performance Schema, then end transaction A to release the wait.

This illustrates range locking. Do not assume a specific lock mode or exact range purely from the WHERE clause; inspect the actual index and lock data.

### 10.2. Why Range Hotspots Occur Easily

- Many workers share the same predicate such as status = 'READY'.
- A range scan locks more index entries than the number of rows returned.
- Indexes lack filter columns or use a suboptimal column order.
- Transactions hold FOR UPDATE during slow job processing.
- Many requests update the same tenant/time range.
- The target range covers a large fraction of active data.

## 11. Reducing Contention on Index Ranges

### 11.1. Narrow the Scan Range with Indexes

Indexes should support both filter predicates and access order.

For example:

~~~sql
KEY idx_status_priority (status, priority, job_id)
~~~

can help target the status and priority slice. Column order should match the query workload and how the optimizer traverses the B-tree.

Use EXPLAIN to inspect chosen keys, access types, estimated rows, and scan order. Measure actual locks after index changes.

### 11.2. Partition Ranges by Tenant or Partition Key

Instead of all workers claiming across all READY jobs, split by tenant, queue name, region, or hash bucket:

~~~sql
SELECT job_id
FROM jobs
WHERE tenant_id = 7
  AND status = 'READY'
ORDER BY priority DESC, created_at
LIMIT 10
FOR UPDATE;
~~~

If the workload permits, workers can process different tenants or partitions so their access ranges overlap less.

### 11.3. Use SKIP LOCKED for Queues

MySQL 8 supports:

~~~sql
START TRANSACTION;

SELECT job_id
FROM jobs
WHERE status = 'READY'
ORDER BY priority DESC, created_at
LIMIT 10
FOR UPDATE SKIP LOCKED;

-- Mark claimed jobs within the same transaction.
UPDATE jobs
SET status = 'RUNNING'
WHERE job_id IN (/* selected IDs */);

COMMIT;
~~~

Workers skip records already locked by other workers rather than waiting on the same jobs.

PostgreSQL also supports FOR UPDATE SKIP LOCKED. SQL Server can implement queue patterns using lock hints such as UPDLOCK, READPAST, and ROWLOCK in an appropriate design.

Understand the limitations:

- SKIP LOCKED can cause workers to skip a job held by a long lock.
- Actual processing order may diverge from strict global priority order.
- Long-locked jobs may be delayed.
- Do not use SKIP LOCKED for queries requiring complete results or consistent reports.
- Claiming and state transition must happen in the same transaction so another worker cannot grab the same job.
- A lease/recovery mechanism is needed if a worker crashes after claiming a job.

### 11.4. Partition Queues into Multiple Partitions

You can split a queue by hash or tenant to reduce how many workers touch the same range. Watch for skew: one large tenant can still turn into a hot partition.

### 11.5. Keep Claim Transactions Very Short

Claim the job in a transaction, commit immediately, and execute the work outside the transaction. When finished, update status in a separate transaction.

Do not hold FOR UPDATE while calling APIs or running long tasks. If job ownership must be protected during processing, use lease_until, worker_id, and a token/version to detect expired or stolen leases.

## 12. Key-Range Locks and Gap Locks Differ Across Databases

The same range query can produce different locking behavior across engines.

| Database | Related Mechanism | Notes |
|---|---|---|
| MySQL InnoDB | Record, gap, next-key locks | Under REPEATABLE READ, locking range scans can lock records and gaps; READ COMMITTED reduces gap locking for normal searches |
| SQL Server | Key-range locks under SERIALIZABLE | HOLDLOCK applies SERIALIZABLE semantics to a table reference; indexes and plans affect locked ranges |
| PostgreSQL | Predicate locks/SIREAD under SERIALIZABLE | SIREAD usually does not block writers directly; SSI detects conflicts and may abort a transaction |
| PostgreSQL READ COMMITTED | Statement-level row/table locks | Ordinary SELECT has no general gap lock to block non-existent rows |

In PostgreSQL SERIALIZABLE, predicate locks track dependencies to detect serialization conflicts—they are not equivalent to InnoDB gap locks. A transaction may not block immediately, yet later fail with a serialization error.

In SQL Server, key-range locks are actual locks guarding index ranges under SERIALIZABLE. With a suitable index, the database locks key ranges to prevent phantom inserts.

Never port a locking solution from one database to another merely by keeping the same isolation level name.

## 13. Hot Index Pages from Monotonically Increasing Keys

Another hotspot arises when most INSERTs generate keys larger than all existing keys, such as auto-incrementing IDs.

B-trees insert entries in key order. If new values keep landing at the end of the index, many threads modify the rightmost leaf page concurrently, forcing the engine to serialize access to that page.

Example:

~~~text
B-tree leaf pages:

[1 ... 100] [101 ... 200] [201 ... 300]
                                      ^
                                most new INSERTs
                                hit the last page
~~~

This is page/latch contention, distinct from multiple transactions inserting the same unique value.

### 13.1. Auto-Increment and Sequences

Auto-increment or sequences remain good choices in many workloads. Do not abandon them purely on a theoretical fear of hotspots.

Measure first:

- Is the wait event actually latch/page contention?
- Are there heavy concurrent inserts into the same index?
- Is the real insert bottleneck actually log flush, disk, or foreign keys?
- Does throughput degrade with higher concurrency?

MySQL InnoDB manages AUTO_INCREMENT under various lock modes/settings. SQL Server can experience last-page insert contention on ascending indexes. PostgreSQL sequences issue values outside transaction rollback; indexes can still see page-level contention at the insertion point.

### 13.2. Are Random UUIDs Always Better?

Random UUIDs scatter insertion points across the B-tree, which can relieve last-page hotspots, but they carry trade-offs:

- Scattered inserts increase random I/O.
- Page splits and fragmentation can increase.
- Larger keys than integers bloat indexes and foreign keys.
- Cache locality may degrade.

Time-ordered UUIDs like UUIDv7 improve locality over purely random UUIDs, yet still concentrate inserts near the newest region—they do not guarantee eliminating all page hotspots.

Choose key types based on workload, index size, locality, and distributed ID requirements. Measure on production-like data and concurrency.

### 13.3. Ways to Reduce Rightmost-Page Contention

- Batch inserts to reduce per-row overhead.
- Use partitioning or multiple index buckets if the data model allows.
- Choose a key distribution suited to the workload.
- Reduce the number of secondary indexes updated per INSERT.
- Check fill factor/page split settings where supported by the engine.
- Consider sequence caching or allocation blocks when appropriate.
- Re-measure insert throughput and read costs after changes.

Do not switch to random keys if time-range queries and locality are critical without measuring the impact.

## 14. Measuring and Diagnosing Hotspots in MySQL InnoDB

### 14.1. Find Record/Index Lock Waits

MySQL 8:

~~~sql
SELECT
    w.REQUESTING_ENGINE_TRANSACTION_ID AS waiting_trx,
    req.OBJECT_SCHEMA,
    req.OBJECT_NAME,
    req.INDEX_NAME,
    req.LOCK_MODE AS waiting_lock_mode,
    req.LOCK_DATA AS waiting_lock_data,
    w.BLOCKING_ENGINE_TRANSACTION_ID AS blocking_trx,
    blk.LOCK_MODE AS blocking_lock_mode,
    blk.LOCK_DATA AS blocking_lock_data
FROM performance_schema.data_lock_waits AS w
JOIN performance_schema.data_locks AS req
  ON req.ENGINE = w.ENGINE
 AND req.ENGINE_LOCK_ID = w.REQUESTING_ENGINE_LOCK_ID
JOIN performance_schema.data_locks AS blk
  ON blk.ENGINE = w.ENGINE
 AND blk.ENGINE_LOCK_ID = w.BLOCKING_ENGINE_LOCK_ID;
~~~

Group results by table/index/lock data to see if a specific resource recurs frequently.

### 14.2. Inspect Long-Running Transactions

~~~sql
SELECT
    trx_id,
    trx_state,
    trx_started,
    TIMESTAMPDIFF(SECOND, trx_started, NOW()) AS trx_age_seconds,
    trx_mysql_thread_id AS connection_id,
    trx_rows_locked,
    trx_rows_modified,
    trx_query
FROM information_schema.innodb_trx
ORDER BY trx_started;
~~~

A long transaction may still hold locks on a hot row even after its query finished and the session is in Sleep state.

### 14.3. Inspect Wait Instrumentation

Performance Schema provides wait summary and history tables. You can inspect internal synchronization events:

~~~sql
SELECT
    EVENT_NAME,
    COUNT_STAR,
    SUM_TIMER_WAIT,
    AVG_TIMER_WAIT,
    MAX_TIMER_WAIT
FROM performance_schema.events_waits_summary_global_by_event_name
WHERE EVENT_NAME LIKE 'wait/synch/%'
ORDER BY SUM_TIMER_WAIT DESC
LIMIT 30;
~~~

Instruments must be enabled to capture data. Not every top event indicates an application hotspot; correlate with workload, timing, and other metrics.

### 14.4. Inspect Execution Plans

~~~sql
EXPLAIN
SELECT job_id
FROM jobs_lab
WHERE status = 'READY'
  AND priority >= 80
FOR UPDATE;
~~~

Check the chosen index, access type, estimated rows, and filter conditions. A wide range scan can create a larger lock footprint than intended.

### 14.5. Read InnoDB Status

~~~sql
SHOW ENGINE INNODB STATUS;
~~~

The TRANSACTIONS section shows lock waits and active transactions. The SEMAPHORES section can give clues about internal contention, interpreted alongside engine version and workload.

## 15. PostgreSQL: Distinguishing Lock Waits from LWLock/Buffer Contention

### 15.1. Find Sessions Waiting on Locks

~~~sql
SELECT
    a.pid,
    a.usename,
    a.application_name,
    a.state,
    a.wait_event_type,
    a.wait_event,
    a.xact_start,
    now() - a.xact_start AS transaction_age,
    pg_blocking_pids(a.pid) AS blockers,
    a.query
FROM pg_stat_activity AS a
WHERE a.wait_event_type = 'Lock'
ORDER BY a.xact_start;
~~~

If wait_event_type is Lock, identify blockers using pg_blocking_pids and lock views.

### 15.2. Find Internal Waits

If wait_event_type is LWLock, BufferPin, or another wait event, it may indicate internal resource contention rather than a normal transaction lock.

View active wait events:

~~~sql
SELECT
    wait_event_type,
    wait_event,
    COUNT(*) AS session_count
FROM pg_stat_activity
WHERE wait_event IS NOT NULL
GROUP BY wait_event_type, wait_event
ORDER BY session_count DESC;
~~~

### 15.3. Track Hot SQL Statements

If pg_stat_statements is enabled:

~~~sql
SELECT
    queryid,
    calls,
    total_exec_time,
    mean_exec_time,
    rows,
    query
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
~~~

Correlate calls, mean latency, wait events, and execution frequency. A SQL query with high total time might simply be called very often rather than being the sole hotspot.

PostgreSQL does not represent every row lock as an independent tuple in pg_locks. When a transaction waits on a row lock, the wait may show up as a transaction ID lock. Use pg_blocking_pids to find direct blockers instead of inferring only from the lock catalog.

## 16. SQL Server: LCK_M vs. PAGELATCH

SQL Server exposes wait statistics that separate transaction locks from page latches.

### 16.1. Lock Waits

Common wait types include:

- LCK_M_S
- LCK_M_U
- LCK_M_X
- LCK_M_IS
- LCK_M_IX

They indicate a request waiting for the corresponding lock mode.

Find waiting requests:

~~~sql
SELECT
    session_id,
    blocking_session_id,
    wait_type,
    wait_time,
    wait_resource,
    status,
    command
FROM sys.dm_exec_requests
WHERE wait_type LIKE 'LCK_M_%'
ORDER BY wait_time DESC;
~~~

### 16.2. Page Latch Waits

Wait types like PAGELATCH_EX or PAGELATCH_UP typically indicate in-memory latch contention on a page, which can appear during last-page insert contention.

PAGEIOLATCH_* typically indicates waiting on I/O to bring a page into the buffer pool—a different issue from PAGELATCH contention on a page already in memory.

~~~sql
SELECT
    session_id,
    wait_type,
    wait_time,
    wait_resource,
    blocking_session_id
FROM sys.dm_exec_requests
WHERE wait_type LIKE 'PAGELATCH%'
   OR wait_type LIKE 'PAGEIOLATCH%'
ORDER BY wait_time DESC;
~~~

### 16.3. Monitor Wait Statistics

~~~sql
SELECT TOP (30)
    wait_type,
    waiting_tasks_count,
    wait_time_ms,
    signal_wait_time_ms
FROM sys.dm_os_wait_stats
WHERE wait_type LIKE 'LCK_M_%'
   OR wait_type LIKE 'PAGELATCH%'
   OR wait_type LIKE 'PAGEIOLATCH%'
ORDER BY wait_time_ms DESC;
~~~

Wait stats usually accumulate since the last reset or restart. Take baselines and compare deltas over defined intervals rather than treating cumulative totals as current state.

## 17. Choosing Solutions by Hotspot Type

| Cause | Direction | Trade-Offs to Understand |
|---|---|---|
| One counter row written continuously | Striped counter, batching, queue | Summing reads costs more; possible eventual consistency |
| One inventory row written continuously | Atomic conditional UPDATE, quota buckets, stock allocation | Must preserve no-oversell invariant |
| One account balance written continuously | Ledger, per-account serialization, partition by account | Financial correctness and ordering still need protection |
| Many requests share an idempotency key | Deduplicate, return stored result, store request hash | Same key with different payload must conflict |
| Unique key scoped too broadly | Redesign business key and unique constraint | Requires migrating existing data |
| Many workers lock the same queue range | SKIP LOCKED/READPAST, partition queue, fast claim | May skip locked jobs and alter fairness |
| Range scan locks too broadly | Better index, narrow predicate, short transaction | Extra indexes increase write overhead |
| Hot B-tree rightmost page | Batching, key distribution, partition/index design | Random UUIDs can increase fragmentation |
| Page latch/mutex contention | Measure internal waits, reduce page concentration, trim index maintenance | Cannot be solved with lock timeouts |
| Transaction holds locks too long | Shrink transaction, remove external I/O from transaction | Requires state machine/outbox design |

## 18. Do Not Solve Hotspots by Increasing Timeouts

Increasing lock wait timeouts only makes requests wait longer before failing. It does not make the hot resource process any faster.

If a row can only be updated sequentially, raising timeouts lengthens queues and pins more connections.

Determine:

- Which resource is hot?
- How many transactions are waiting together?
- How long are locks held?
- Are there long-open or idle transactions?
- Is throughput capped by a single row or an index page?
- Is the wait a transaction lock, latch, I/O, or log flush?
- Can writes be distributed without breaking invariants?

Timeouts can serve as request protection bounds, not as a root cure for hotspots.

## 19. Testing Hotspots Under Concurrent Load

Running a single query in isolation is insufficient to evaluate contention. Test with multiple connections and increasing concurrency.

### Test Scenarios

1. Prepare data and indexes similar to production.
2. Create a workload updating only one hot row.
3. Create a baseline workload updating many independent rows.
4. Create a workload inserting monotonically increasing unique keys.
5. Create a workload inserting distributed keys.
6. Create a workload range-scanning/claiming the same slice.
7. Step up workers across fixed levels.
8. Measure throughput, p50/p95/p99, lock waits, latch waits, deadlocks, and CPU.
9. Repeat after every schema or code change.
10. Verify business invariants remain intact.

### Comparison Matrix

| Workload | What to Observe |
|---|---|
| 1 row, 1 worker | Baseline latency |
| 1 row, many workers | Hot-row serialization |
| Many independent rows, many workers | Normal parallel scalability |
| Many distinct keys, same index | Index-page contention |
| Same unique key, many workers | Unique conflicts and duplicate handling |
| Same range, many locking reads | Range/gap/key-range contention |
| Non-overlapping ranges | Partitioning effectiveness |

### Metrics to Record

- Transactions/second.
- Rows affected/second.
- p50, p95, p99 latency.
- Lock wait counts and total wait time.
- Deadlock count.
- Duplicate-key count.
- Latch/mutex wait time.
- CPU, I/O, and log flush latency.
- Active/idle connections.
- Transaction duration and transaction age.

Measure on identical data, hardware, settings, and warm-up duration. A change that cuts lock waits while increasing I/O or retries might not improve overall throughput.

## 20. Common Design Mistakes

**Updating a single summary row on every request.**

A global counter, last_seen, or system status row can become a hotspot. Check whether it can be sharded by tenant/bucket or aggregated in batches.

**Using one shared idempotency key across multiple requests.**

A shared key forces all requests to contend on the same unique entry. Keys must represent one specific intent and stay stable across retries of that intent.

**Running SELECT FOR UPDATE over a wide range and then calling an external API.**

The transaction holds locks while waiting on the network. Claim briefly, commit, run external work, then update state in a new transaction.

**Adding indexes without checking lock footprint.**

A new index may narrow scans, yet every index also adds write cost and can introduce additional resource contention.

**Switching to random UUIDs merely because someone said they reduce hotspots.**

They may reduce rightmost-page contention while increasing page splits, random I/O, and index size. Measure against your real read/write workload.

**Using optimistic locking on an ultra-hot row and expecting higher throughput.**

Optimistic locking converts blocking into conflicts and retries. When every request updates the same row, retry rates can skyrocket without increasing throughput.

**Using SKIP LOCKED when complete data is required.**

SKIP LOCKED fits queue claiming, not reporting or workflows requiring every record in a range.

**Splitting a counter without defining accuracy requirements.**

Striped counters can make totals lag or require summing multiple buckets. Never use them for financial/inventory invariants without a mechanism protecting the total.

**Killing sessions without identifying the transaction owner.**

Rolling back a huge transaction can create even more load. Identify root cause, ownership, and impact before intervening.

## 21. Hotspot Incident Response Workflow

When latency rises due to contention:

1. Identify the SQL statements and endpoints with rising p95/p99.
2. Classify the wait: transaction lock, latch/page, I/O, log flush, or CPU.
3. If lock-related, find waiters, blockers, resource, and transaction age.
4. Group waits by row/key/index/table to spot recurring resources.
5. Inspect execution plans and accessed index ranges.
6. Determine whether the hotspot is a single row, unique value, range, or page.
7. Check whether transactions call external services or hold locks too long.
8. Pick a solution aligned with invariants: shorten transactions, atomic updates, buckets, queues, indexes, partitioning, or key changes.
9. Test with increasing concurrency.
10. Compare throughput and latency before and after.
11. Verify no lost updates, duplicates, overselling, or business ordering violations occur.
12. Monitor retries, deadlocks, wait times, and data after rollout.

Do not optimize from a single snapshot. Hotspots often vary by time, data skew, and request distribution. Measure long enough to capture peak load and true hot keys.

## Conclusion

Hotspots occur when many transactions contend on a single row, a unique value, or an index region. Hot rows typically cause transaction lock waits; hot unique keys can cause duplicate conflicts and waits during uniqueness checks; hot index ranges can trigger gap/next-key/key-range locks. Inserts into the same B-tree page can cause latch/page contention even when every key is completely distinct.

Classify the contended resource accurately before optimizing. Transaction locks require shorter lock hold times, narrower scan ranges, and invariant protection via atomic statements or proper constraints. A summary row can be split into buckets or batched if business rules permit. Queues and SKIP LOCKED suit job-claiming workloads. Page/latch contention requires inspecting internal waits and redesigning access patterns or indexes.

Every fix trades off consistency, latency, index cost, retry complexity, and aggregation mechanics. Testing with multiple connections, measuring throughput alongside p95/p99, and verifying invariants under load is the reliable way to confirm a hotspot was solved rather than merely shifted to another resource.
