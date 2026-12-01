# Designing Indexes to Reduce Lock Hold Duration While Protecting Invariants

Indexes are often introduced simply as a way to make queries faster. In systems with many concurrent transactions, indexes also affect **the data access path the DBMS must traverse**, the number of rows or index keys inspected, and how long a transaction must hold locks while completing its work.

A query that locates just a few rows via a suitable index usually finishes faster than one that has to scan many rows. When a query runs inside a transaction holding locks, shortening lookup time can reduce how long other transactions must wait. In DBMSs that use range locks, indexes also affect the lock scope acquired to protect query predicates and prevent phantoms.

However, **indexes do not by themselves enforce business invariants**. An index helps the DBMS locate data efficiently; transactions, constraints, and locking/isolation mechanisms are what determine which rules are protected. Good design must simultaneously answer: which path the query uses to locate data, what the DBMS locks, and whether invariants still hold when multiple transactions run concurrently.

## 1. Why Does the Access Path Affect Lock Hold Duration?

Suppose a transaction needs to update an order's status by order code:

~~~sql
BEGIN;

SELECT order_id, status
FROM orders
WHERE order_code = 'ORD-2026-0042'
FOR UPDATE;

UPDATE orders
SET status = 'PROCESSING'
WHERE order_code = 'ORD-2026-0042';

COMMIT;
~~~

If order_code has a suitable index, the DBMS can locate the row quickly. Without an index, the DBMS may have to scan most or all of the table to find the matching row. The transaction holds locks while performing those steps; other transactions may have to wait on rows or related resources.

The total time a transaction holds locks usually consists of several parts:

- Time spent waiting on locks before being allowed to proceed.
- Time the DBMS spends finding the rows to read or write.
- Time spent evaluating conditions and applying updates.
- Additional application processing time inside the transaction.
- Commit/rollback time and finishing log writes.

Indexes primarily reduce the cost of finding and processing data. They will not automatically make transactions commit fast if the application still holds transactions open to call HTTP APIs, wait for users, or do unrelated work.

### An Example of Table Scan vs. Indexed Access

Suppose the orders table has millions of records and queries frequently look up orders by order_code.

Without an index:

~~~sql
SELECT order_id, status
FROM orders
WHERE order_code = 'ORD-2026-0042';
~~~

The DBMS may have to inspect a great many rows. When the query is a locking read or part of an UPDATE, prolonged searching can increase wait times and lock hold duration.

Creating an index:

~~~sql
CREATE UNIQUE INDEX ux_orders_order_code
ON orders (order_code);
~~~

The DBMS can locate a single order_code value via a B-tree access path instead of scanning the entire table. UNIQUE also enforces the invariant that each order code appears at most once.

The key point is that the index and the constraint serve two distinct roles in this example:

- The B-tree makes looking up rows by order_code faster.
- UNIQUE ensures two rows with the same order_code cannot both be committed.
- Transactions and write locks protect state transitions on the row.

If order_code is already a PRIMARY KEY or has a UNIQUE constraint, the DBMS usually already has a backing index; do not create a duplicate index.

## 2. Indexes Help Reduce the Traversed Data Scope

A B-tree index keeps keys in sorted order. The DBMS can locate the starting region and traverse the matching slice of keys instead of inspecting the entire table.

For example, a query fetching a tenant's READY orders ordered by creation time:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE tenant_id = 25
  AND status = 'READY'
ORDER BY created_at, order_id
FETCH FIRST 20 ROWS ONLY;
~~~

A suitable index might be:

~~~sql
CREATE INDEX ix_orders_claim
ON orders (tenant_id, status, created_at, order_id);
~~~

Columns are ordered according to query intent:

1. tenant_id is an equality predicate.
2. status is an equality predicate.
3. created_at supports chronological ordering.
4. order_id provides a deterministic tie-breaker when multiple rows share the same created_at.

The access path can jump straight to tenant 25's READY group and traverse in time order. If a transaction needs to lock the first few rows for a worker to claim jobs, a suitable index helps the DBMS locate candidate rows faster.

~~~sql
-- Example using PostgreSQL syntax; other DBMSs may use LIMIT,
-- TOP/OFFSET, or specific locking hints/APIs.
SELECT order_id
FROM orders
WHERE tenant_id = 25
  AND status = 'READY'
ORDER BY created_at, order_id
FETCH FIRST 20 ROWS ONLY
FOR UPDATE;
~~~

The locking-read example above uses PostgreSQL syntax. In queue systems, some DBMSs support SKIP LOCKED so workers skip rows already locked by other workers; SQL Server has locking hints and READPAST with its own semantics. An index on (tenant_id, status, created_at, order_id) helps locate and order candidate sets more efficiently. Still, verify exact syntax, lock ordering, and LIMIT/FETCH behavior with SKIP LOCKED on your specific DBMS.

## 3. Choosing Column Order in a Composite Index

A composite index has an order. In a B-tree, column order dictates which predicates can locate a contiguous interval in the index.

Common practical guidelines:

- Place equality-filtered (`=`) columns first when queries regularly fix them.
- After equality columns, place columns used for range conditions (`<`, `>`, `BETWEEN`) or primary sorting.
- Add a tie-breaker column if the query needs deterministic ordering.
- Include only needed columns; overly wide indexes increase write overhead and storage.

Example query:

~~~sql
SELECT booking_id
FROM bookings
WHERE resource_id = 12
  AND start_at >= TIMESTAMP '2026-11-14 08:00:00'
  AND start_at <  TIMESTAMP '2026-11-14 10:00:00'
ORDER BY start_at, booking_id;
~~~

Suitable index:

~~~sql
CREATE INDEX ix_bookings_resource_start
ON bookings (resource_id, start_at, booking_id);
~~~

resource_id is an equality condition, start_at is a time range, and booking_id supports secondary ordering. The DBMS can locate resource 12's region and traverse start_at keys within the interval.

Reversing the order to (start_at, resource_id) may still allow partial index usage, yet often requires traversing time intervals across many different resources before filtering resource_id. Inspect the actual execution plan rather than inferring solely from the index name.

### Range Predicates Limit Trailing Columns

In a B-tree, a range predicate on a column generally limits the ability of trailing columns to define a single contiguous interval. Some DBMSs can still use trailing columns for in-index filtering or index conditions, but do not assume they narrow the search range in every respect.

For example:

~~~sql
WHERE resource_id = 12
  AND start_at < :requested_end
  AND end_at > :requested_start
~~~

Index (resource_id, start_at, end_at) can narrow by resource_id and start_at. The end_at > requested_start predicate can be evaluated further on index entries or after fetching rows, depending on the DBMS and execution plan. It does not turn a two-dimensional overlap problem into a simple B-tree interval.

If there are many old bookings for the same resource, start_at < requested_end may still scan a large range. Consider data modeling, time partitioning, normalizing into discrete slots, or another protection mechanism suited to the invariant.

## 4. Indexing and Protecting Invariants Are Not the Same Job

Consider the rule: a room must not have two active bookings with overlapping times.

The overlap condition for two time intervals is:

~~~text
existing.start_at < requested.end_at
AND existing.end_at > requested.start_at
~~~

Verification query:

~~~sql
SELECT booking_id
FROM bookings
WHERE resource_id = :resource_id
  AND status = 'ACTIVE'
  AND start_at < :requested_end
  AND end_at > :requested_start;
~~~

An index can help find candidate bookings quickly:

~~~sql
CREATE INDEX ix_bookings_active_resource_start
ON bookings (resource_id, status, start_at);
~~~

However, if a transaction only runs SELECT to check and then INSERTs, two transactions can both see no overlapping booking and both create new bookings. The index makes the query faster, but by itself does not prevent phantoms or stop two transactions from both passing the check.

A suitable protection mechanism is required:

- An interval exclusion constraint if supported by the DBMS (e.g., PostgreSQL exclusion constraint with range types).
- A unique constraint if time is modeled as discrete slots with unique keys.
- Locking reads/range locks over the appropriate scope in DBMSs that support them.
- A guard row keyed by resource_id so all booking transactions for that room contend on a single row.
- SERIALIZABLE if the DBMS can protect the predicate and the application handles serialization failures.

For example, PostgreSQL can use an exclusion constraint for non-overlapping intervals. The illustrative pattern needs the btree_gist extension to combine resource_id equality with range overlap:

~~~sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

ALTER TABLE bookings
ADD CONSTRAINT bookings_no_active_overlap
EXCLUDE USING gist (
    resource_id WITH =,
    tstzrange(start_at, end_at, '[)') WITH &&
)
WHERE (status = 'ACTIVE');
~~~

This constraint directly expresses the invariant: two ACTIVE bookings for the same resource must not have overlapping intervals. A GiST index backs the constraint. Syntax and range types are PostgreSQL-specific; other DBMSs need an equivalent solution or a dedicated transaction protocol.

## 5. How Do Range Locks Depend on Indexes?

Some DBMSs use range locks on indexes to protect query predicates from phantoms. When a transaction inspects a key range, the DBMS can lock index entries or gaps between keys to prevent another transaction from inserting a new row satisfying the predicate.

The index determines how the DBMS defines the key range. A suitable index keeps the protected scope narrower. Without a suitable index, the DBMS may have to scan and lock a larger scope, potentially locking many more keys or coarser objects depending on the engine and isolation level.

Not every DBMS implements range protection the same way:

| DBMS / mechanism | How read ranges are protected |
|---|---|
| MySQL InnoDB | Uses record locks, gap locks, and next-key locks in appropriate situations/isolation levels; scope depends on the index access path |
| SQL Server SERIALIZABLE | Can use key-range locks on indexes to prevent inserts/updates creating phantoms within the protected range |
| PostgreSQL READ COMMITTED / REPEATABLE READ | Does not use conventional gap locks to block inserts into read ranges; PostgreSQL SERIALIZABLE uses SIREAD predicate locks to detect dependencies, typically without directly blocking writers |
| Oracle | Uses consistent reads and row-level locking; SERIALIZABLE relies on transaction snapshots and may reject conflicting updates; do not assume InnoDB-style gap locks exist |

### InnoDB: Next-Key Locks Along Index Ranges

In InnoDB, a next-key lock combines a record lock on an index record with a gap lock on the interval preceding that record. This mechanism can prevent other transactions from inserting new keys into the protected interval.

For example, a locking read query:

~~~sql
SELECT *
FROM bookings
WHERE resource_id = 12
  AND start_at >= '2026-11-14 08:00:00'
  AND start_at <  '2026-11-14 10:00:00'
FOR UPDATE;
~~~

If index (resource_id, start_at) is used, InnoDB can lock the index records and key intervals associated with the query range per isolation level. A suitable index helps the DBMS bound the locked region more precisely than a full scan.

In InnoDB REPEATABLE READ, locking range scans commonly use next-key locks to prevent phantoms. In READ COMMITTED, gap locking for normal locking reads and DML is reduced or disabled in most cases, except for purposes such as foreign-key checks and duplicate-key checks. Check the exact statement type and MySQL version.

### SQL Server: Key-Range Locks

SQL Server under SERIALIZABLE can use key-range locks to protect an index interval. With a suitable index, the DBMS can lock a smaller key region. Without a suitable index, protecting the predicate may require locking many more keys or a wider scope.

For example:

~~~sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
BEGIN TRANSACTION;

SELECT booking_id
FROM bookings
WHERE resource_id = 12
  AND start_at >= '2026-11-14T08:00:00'
  AND start_at <  '2026-11-14T10:00:00';

-- Check and insert booking in the same transaction.

COMMIT;
~~~

Index (resource_id, start_at) can support key-range locking for the predicate. Yet actual locks depend on the execution plan, hints, statistics, version, and operations in the transaction. Inspect DMVs or lock monitoring tools to confirm.

### PostgreSQL: Predicate Locks Differ from Write-Blocking Gap Locks

PostgreSQL SERIALIZABLE uses Serializable Snapshot Isolation (SSI). Predicate locks (SIREAD) record read data regions to detect dangerous read/write dependencies. They generally do not block other transactions from writing directly into that region the way InnoDB gap locks do.

Indexes still influence predicate-lock granularity and how the DBMS tracks read scopes; without a suitable index, PostgreSQL may have to record predicate locks at a coarser granularity, even relation-level. This can increase serialization conflicts and retries even though writers do not necessarily wait on read locks.

Therefore, in PostgreSQL SERIALIZABLE, an index can reduce query cost and narrow dependency-tracking scope. It is not a promise that writers outside the index range will be blocked.

## 6. How Can a Suitable Index Reduce Lock Hold Duration?

Three distinct effects deserve attention:

1. **Shorter row-lookup time**: the DBMS traverses fewer index entries and rows to locate the target dataset.
2. **Fewer objects locked or checked**: in DBMSs using row/key/range locks, a selective access path can shrink the footprint. With predicate locking, tracking granularity can stay finer.
3. **Less auxiliary work inside the transaction**: an index supporting ORDER BY or filter predicates avoids large sorts, redundant scans, and unnecessary lookups.

Example of a worker claiming a READY job:

~~~sql
SELECT job_id
FROM jobs
WHERE tenant_id = :tenant_id
  AND state = 'READY'
ORDER BY priority DESC, created_at, job_id
FETCH FIRST 1 ROW ONLY
FOR UPDATE;
~~~

Suggested index:

~~~sql
CREATE INDEX ix_jobs_claim
ON jobs (tenant_id, state, priority DESC, created_at, job_id);
~~~

If the execution plan uses this index, the DBMS can jump directly into the tenant's READY jobs in priority order and fetch the first row. There is no need to scan all jobs for the tenant or sort the entire candidate set.

A short transaction can lock and transition status:

~~~sql
BEGIN;

SELECT job_id
FROM jobs
WHERE tenant_id = :tenant_id
  AND state = 'READY'
ORDER BY priority DESC, created_at, job_id
FETCH FIRST 1 ROW ONLY
FOR UPDATE;

UPDATE jobs
SET state = 'RUNNING'
WHERE job_id = :job_id
  AND state = 'READY';

COMMIT;
~~~

This illustrates PostgreSQL syntax; FETCH FIRST/FOR UPDATE syntax and SKIP LOCKED support vary across DBMSs. Ensure the locking and job-claim step is atomic for your DBMS. If the DBMS supports UPDATE ... RETURNING or locking reads with SKIP LOCKED, an appropriate claim pattern can be built. An index does not replace the state = 'READY' condition in the UPDATE statement and does not stop duplicate claims if the transaction protocol is flawed.

## 7. Covering Indexes: Fewer Lookups, but Weigh the Cost

A covering index contains enough columns to answer a query without extra accesses to the base table in certain DBMSs/plans.

For example:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE tenant_id = 25
  AND status = 'READY'
ORDER BY created_at, order_id;
~~~

Index:

~~~sql
CREATE INDEX ix_orders_ready_cover
ON orders (tenant_id, status, created_at, order_id);
~~~

The queried columns are already in the index. The DBMS can read data from the index without looking up the base row in suitable cases. This can reduce I/O and execution time.

However, a covering index does not mean every locking read locks only the index and skips the base row. For instance, SELECT FOR UPDATE must lock rows according to DBMS semantics; the engine may still access and lock the corresponding record in the base table/clustered index. SQL Server may take additional locks on the index or data rows depending on plan and isolation. InnoDB stores row data in the clustered index while secondary indexes hold the primary key to find the base row.

Add columns to cover a query only when read benefits justify write and storage overhead. Large columns like TEXT/BLOB are generally unsuitable to pack into indexes; an overly wide covering index can hurt cache hit rates and slow updates.

## 8. Too Many Indexes Can Increase Write Contention

Every relevant index must be maintained when data changes. An INSERT, DELETE, or UPDATE of an indexed column can modify multiple index structures.

Consequences:

- Extra I/O and CPU for every write transaction.
- Locks or latches required on corresponding index pages.
- An index where many writers insert into a hot region can become a contention point.
- Wide indexes increase storage and reduce entries per page.
- Varying update orders across multiple indexes or rows can increase deadlock likelihood.
- Unused indexes slow every write path without delivering query benefits.

For example, an index on monotonically increasing created_at can focus many new INSERTs on the trailing pages of the B-tree. Engines have latch optimizations of their own, yet insert hotspots still require monitoring under heavy write loads.

Do not create an index for every column appearing in WHERE. Choose indexes based on critical queries, selectivity, read/write frequency, and execution plans. Drop redundant indexes only after checking the workload and indirect usage.

## 9. Indexes and Deadlocks

Indexes can reduce the number of rows needing locks, yet also influence the order in which the DBMS accesses and locks resources. Two transactions updating multiple rows in different orders can still deadlock.

For example:

~~~text
Transaction A                 Transaction B
-------------                 -------------
Locks account 1 row           Locks account 2 row
Needs account 2 lock          Needs account 1 lock
Waits for B                   Waits for A
~~~

An index changing an execution plan can alter row access order, so adding an index sometimes makes a deadlock vanish or appear. That does not prove the index fixed the underlying logical cause.

Mitigations:

- Update multiple rows in a consistent key order, e.g., ascending account_id.
- Keep transactions short.
- Index search conditions of UPDATE/DELETE statements to avoid wide scans.
- Do not rely on incidental execution-plan order as a business-level lock ordering.
- Catch deadlocks and retry transactions according to appropriate rules.
- Inspect deadlock graphs to identify the resources and SQL statements truly involved.

## 10. How to Verify an Index Actually Helps

Do not conclude an index reduced locking solely because a query ran faster once. Inspect the execution plan and measure concurrent behavior.

### Inspect the Execution Plan

Use DBMS tools to check:

- Is a table scan or an index seek/range scan being used?
- Are estimated rows close to actual rows?
- What are the index conditions and filter conditions?
- Are there extra sorts, hashes, or lookups?
- Does the query match the column order of the composite index?
- Does the optimizer skip the index due to stale statistics or low selectivity?

PostgreSQL example:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT booking_id
FROM bookings
WHERE resource_id = 12
  AND start_at >= TIMESTAMP '2026-11-14 08:00:00'
  AND start_at < TIMESTAMP '2026-11-14 10:00:00';
~~~

EXPLAIN ANALYZE executes the query; exercise caution when applying it to UPDATE/DELETE or statements with side effects. In production environments, wrap in a rolled-back transaction or use appropriate plan analysis tools when data modifications must be avoided.

With MySQL, use EXPLAIN and EXPLAIN ANALYZE on supported versions. SQL Server has Actual Execution Plan and SET STATISTICS IO/TIME. Oracle has DBMS_XPLAN and execution statistics. Tool names differ, but the goal is confirming the actual access path.

### Measure Wait Time and Lock Hold Time

Run the workload before and after adding the index with identical data and concurrency levels. Collect:

- Query execution time.
- Average and p95/p99 lock wait times.
- Open transaction duration.
- Rows and index entries read.
- Deadlocks, lock timeouts, and serialization failures.
- Throughput and request success rate.
- Write overhead and index size.

Do not look only at the latency of a single query. An index can cut SELECT latency while noticeably raising INSERT/UPDATE cost or creating an index-page hotspot.

### Verify Invariant Correctness

After changing indexes, re-run deliberate contention schedules. For example, two transactions booking the same resource in overlapping intervals. Confirm one of the following:

- A constraint rejects one operation.
- A range lock prevents the second transaction from inserting conflicting data.
- A guard row forces both transactions to serialize their decisions.
- SERIALIZABLE aborts one transaction and the application retries properly.

A fast execution plan does not prove an invariant is protected. Evidence must include the final outcome of concurrent schedules and error/retry behavior.

## 11. Invariant-Driven Index Design Workflow

Apply this workflow for each business operation:

1. **State the invariant**: define the exact condition that must always hold, e.g., no two ACTIVE bookings for the same resource with overlapping time intervals.
2. **List participating transactions**: find every API, worker, batch job, and service that can read or write the dataset.
3. **Identify predicates**: write down WHERE conditions, join conditions, ORDER BY, and row limits.
4. **Select the protection mechanism**: constraint, unique/exclusion constraint, locking read, range lock, guard row, or SERIALIZABLE.
5. **Design the index for the access path**: equality prefix first, range/order next; include only necessary columns.
6. **Verify the execution plan**: confirm the DBMS actually uses the index and traverses an appropriate scope.
7. **Verify lock behavior**: confirm the right lock type/predicate scope for the DBMS and isolation level.
8. **Run concurrency tests**: drive read/write schedules across multiple connections; verify the invariant after commits/retries.
9. **Measure trade-offs**: latency, lock waits, deadlocks, write throughput, storage, and index maintenance overhead.
10. **Monitor post-deployment**: detect plan regressions, unused indexes, hotspots, and conflict rates.

### Design Example for a Time-Interval Query

Invariant: no two ACTIVE bookings for the same resource overlap in time.

Check query:

~~~sql
SELECT booking_id
FROM bookings
WHERE resource_id = :resource_id
  AND status = 'ACTIVE'
  AND start_at < :requested_end
  AND end_at > :requested_start;
~~~

Initial index design:

~~~sql
CREATE INDEX ix_bookings_resource_status_start
ON bookings (resource_id, status, start_at);
~~~

Then:

- Check whether the plan seeks on resource_id and status.
- Check whether the traversed start_at range is overly wide.
- Measure how many rows are additionally filtered out by end_at.
- Check which index range the DBMS locks under locking reads or SERIALIZABLE.
- If the scope remains too wide, consider a discrete-slot model, time partitioning, a per-resource guard row, or an exclusion constraint if supported by the DBMS.

Do not append end_at to the index and assume the DBMS can lock the exact two-dimensional rectangle of an overlap condition. A B-tree is ordered one-dimensionally by prefix; the first range predicate usually governs the main traversal region.

## 12. Common Misconceptions

### With an Index, There Is No Lock Contention

Indexes speed up lookups and can narrow lock scopes, yet multiple transactions can still update a hot row or insert into the same index page. Contention remains whenever workload concentrates on the same resource.

### Indexes Always Make the Lock Scope Smaller

This depends on the DBMS, isolation level, and execution plan. An unsuitable index may be ignored; a wide scan may lock more rows/keys. PostgreSQL predicate locks, InnoDB next-key locks, and SQL Server key-range locks have different semantics.

### A Fast SELECT Proves the Invariant Is Safe

A fast SELECT only shows the read path can be efficient. Two transactions can still both read "does not exist" and both INSERT if no constraint or locking mechanism protects the predicate.

### Just Index the Columns in WHERE

Column order, equality/range predicates, ORDER BY, joins, selectivity, and index type all matter. An index containing all columns in the wrong order may fail to help the query as intended.

### The More Indexes, the Better

Every index increases write cost, storage, and maintenance work. Unused indexes can degrade throughput across all write transactions.

## 13. Quick Selection Table

| Goal | Design direction |
|---|---|
| Look up one row by unique code | PRIMARY KEY or UNIQUE index |
| Look up rows by tenant and status, then sort by time | Composite index with equality columns followed by ordering columns |
| Lock a range by resource and time | Index starting with resource_id, followed by the range column; verify actual range locks |
| Protect uniqueness or exact relationships | Database constraint |
| Protect multi-row predicates in PostgreSQL | SERIALIZABLE/SSI or suitable guard/constraint design; index supports plan and predicate tracking |
| Reduce job-claim time | Index on tenant, state, priority/time, tie-breaker; short claim transaction |
| Reduce write contention on hot indexes | Measure hotspots, review lock ordering, partitioning, or write model |
| Avoid base-table lookups for frequent reads | Consider covering index, balanced against write cost and index width |

Indexes are part of concurrency design. Suitable indexes shorten search paths, help transactions finish faster, and in some DBMSs narrow the lock scope or predicate requiring protection. However, indexes do not replace transactions, constraints, or isolation levels. Start from the invariant, choose the protection mechanism suited to your DBMS, design indexes around real predicates and access paths, and validate with execution plans, lock observations, and concurrency testing.
