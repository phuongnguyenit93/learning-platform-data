# Missing Indexes or Changed Execution Plans Increase Contention

Indexes help the database locate data without scanning the entire table or an overly wide region of data. When a suitable index is missing, a query may have to read and process more rows than necessary. If the query performs writes, locking reads, or runs at an isolation level requiring range protection, a wide access path can increase the number of locked resources, lock hold duration, and the number of waiting transactions.

Another problem arises when **the execution plan changes**. The same SQL statement might previously have used an index seek and later switched to an index scan or table scan due to changes in statistics, data distribution, parameters, indexes, or the optimizer version. The new access path may touch more rows and lock more resources, increasing blocking, lock waits, or deadlocks.

Distinguish two factors:

- **Missing suitable index:** the query must read or lock a wider scope than necessary.
- **Plan regression:** the optimizer picks a less suitable plan than before, even though the SQL text did not change.

Both factors can occur together. They do not mean every table scan causes lock contention: an MVCC read query may hold no shared row locks on read rows. Contention severity depends on the database engine, isolation level, operation type, lock hints, and how the engine protects data ranges.

## 1. How Do Indexes Affect the Data Access Path?

When receiving an SQL statement, the optimizer chooses an execution plan to find, join, sort, and process data. Indexes provide access paths based on indexed columns.

Suppose the orders table has millions of rows and the application frequently looks up orders by customer_id:

~~~sql
SELECT order_id, status, created_at
FROM orders
WHERE customer_id = 42;
~~~

Without a suitable index, the database may have to scan the whole table:

~~~text
Table Scan: orders
    |
    +-- Read many data pages
    |
    +-- Check customer_id on each row
    |
    +-- Keep matching rows
~~~

With a suitable index:

~~~sql
CREATE INDEX idx_orders_customer
ON orders (customer_id);
~~~

The optimizer can use the index to locate the key region for customer_id = 42, then access the needed rows:

~~~text
Index Seek / Index Range Scan
    |
    +-- Locate customer_id = 42
    |
    +-- Read matching entries
    |
    +-- Access rows to return
~~~

For highly selective predicates, an indexed access path usually reduces pages read significantly. However, an index is not always faster than a scan. If a query needs most of a table's data, a sequential scan or table scan can be more efficient.

What matters for concurrency is **the scope of data the query actually traverses**, especially when the database must acquire locks on rows or key ranges.

## 2. Missing Indexes Can Widen the Lock Scope

Consider a locking read used to fetch pending orders for a customer:

~~~sql
BEGIN;

SELECT order_id, status
FROM orders
WHERE customer_id = 42
  AND status = 'PENDING'
FOR UPDATE;

-- Process the selected orders.

COMMIT;
~~~

The statement above uses conceptually compatible PostgreSQL/MySQL syntax; the exact lock scope depends on the engine.

Without a suitable index, the engine may have to scan many entries or rows to find orders for customer_id = 42 with status PENDING. Depending on the database:

- Some engines only lock the rows selected or accessed according to locking-read rules.
- Some engines may lock the scanned index keys, including key ranges under certain isolation levels.
- A wide access plan can lengthen query execution time and prolong how long locks are held.
- If the lock count grows large, some engines may apply lock management or escalation per their own rules.

That can force other transactions to wait longer, even if they only need a small fraction of the data region being accessed.

### Two-Transaction Example

Suppose T1 needs to lock PENDING orders for customer 42, while T2 wants to update a PENDING order for customer 84.

~~~text
No suitable index

T1                                      T2
|                                       |
|-- Start scanning orders               |
|                                       |
|-- Traverse many pages / index entries |
|                                       |
|-- Find customer 42 rows               |
|                                       |
|                                       |-- UPDATE customer 84's order
|                                       |
|                                       |-- May have to wait if resources
|                                       |   held by T1 conflict
|                                       |
|-- Finish processing                   |
|-- COMMIT, release locks               |
|                                       |
|                                       |-- UPDATE proceeds
~~~

If an index narrows the search region, T1's query can process less data. Query duration and the scope of locked resources can then drop.

However, do not conclude that T1 definitely locks every scanned row. PostgreSQL, InnoDB, and SQL Server have different locking rules. Check the actual lock types and the system's isolation level.

## 3. Lock Scope Depends on the Database Engine

The same SQL statement can produce different lock scopes across DBMSs. To understand an index's impact, inspect the locking mechanism of the engine in use.

### 3.1. MySQL/InnoDB

InnoDB uses index record locks and can use gap locks or next-key locks to protect key ranges in certain cases.

Under REPEATABLE READ, a locking read or conditional UPDATE can acquire next-key locks on accessed index entries. If the query uses an unsuitable index or must scan a large index region, the lock scope can be wider than expected.

For example:

~~~sql
BEGIN;

SELECT *
FROM orders
WHERE customer_id = 42
  AND status = 'PENDING'
FOR UPDATE;

COMMIT;
~~~

With a composite index:

~~~sql
CREATE INDEX idx_orders_customer_status
ON orders (customer_id, status);
~~~

InnoDB can use this index to locate the customer_id = 42 and status = PENDING region more efficiently.

Without a suitable index, InnoDB may have to scan more index records. Records visited during a locking statement may be locked per InnoDB's rules and isolation level. This can increase lock contention.

Keep in mind:

- Locking reads and regular consistent reads behave differently.
- Gap locks/next-key locks depend on isolation level, query type, and index access path.
- A query returning few rows may still have to scan many index entries.
- Indexes help narrow the search scope, but do not guarantee every lock falls solely on returned rows.

### 3.2. SQL Server

SQL Server has multiple lock granularities such as KEY, RID, PAGE, OBJECT, and other lock types. The optimizer can choose an index seek, index scan, or table/clustered index scan.

For queries running under SERIALIZABLE or using locking hints like UPDLOCK, HOLDLOCK, SQL Server can use key-range locks to protect the key range.

Without an index, protecting a predicate may require accessing a larger region. Higher lock counts increase management overhead and in some cases trigger lock escalation, such as converting many row/page locks into a table lock.

For example:

~~~sql
BEGIN TRANSACTION;

SELECT order_id, status
FROM dbo.orders WITH (UPDLOCK, HOLDLOCK)
WHERE customer_id = 42
  AND status = 'PENDING';

COMMIT TRANSACTION;
~~~

A composite index can support the query:

~~~sql
CREATE INDEX idx_orders_customer_status
ON dbo.orders (customer_id, status)
INCLUDE (order_id);
~~~

SQL Server can use this index to seek a narrower data region and retrieve needed columns directly from the index if the execution plan allows.

Lock escalation does not happen solely because the optimizer chooses a scan. It depends on lock count, memory pressure, configuration, and lock-manager rules. Do not treat adding an index as the only way to handle escalation.

### 3.3. PostgreSQL

PostgreSQL uses MVCC for ordinary read queries. A non-locking SELECT normally reads a snapshot and does not take shared row locks on every read row. Thus, a table scan for a plain SELECT does not mean locking the entire table.

However, PostgreSQL still uses row-level locks for operations such as:

~~~sql
SELECT *
FROM orders
WHERE customer_id = 42
FOR UPDATE;
~~~

Without an index, PostgreSQL may have to scan many rows to find matching ones. Row locks are acquired on rows selected by the locking read per engine rules; a broad scan increases search work and can lengthen the transaction. If multiple transactions lock those same rows, they can wait on one another.

Under SERIALIZABLE, PostgreSQL also uses Serializable Snapshot Isolation (SSI) with predicate locks to track read/write dependencies. Predicate locks do not necessarily block other transactions like row locks; they help detect serialization anomaly risks and can lead to serialization failures. Predicate lock scope can be managed at tuple, page, or relation granularity depending on the situation and tracking resources.

An index can help PostgreSQL track predicates more narrowly in some cases, but does not guarantee avoiding all serialization conflicts. If a query lacks an index or must scan broadly, predicate locks can coarsen and increase conservative conflict detection.

## 4. Composite Indexes Help Narrow the Search Region

A single-column index is not always sufficient for queries with multiple predicates.

For example:

~~~sql
SELECT order_id
FROM orders
WHERE customer_id = 42
  AND status = 'PENDING'
  AND created_at >= TIMESTAMP '2026-01-01 00:00:00';
~~~

With only an index on customer_id, the database can locate the customer's orders and then filter status and created_at.

If the workload frequently queries by all three conditions, consider a composite index:

~~~sql
CREATE INDEX idx_orders_customer_status_created
ON orders (customer_id, status, created_at);
~~~

With a B-tree, column order in a composite index affects filter usability and scan range. Equality columns are commonly placed before range columns in many query patterns, though decisions should be based on actual workload, data distribution, and other queries sharing the index.

For example:

| Query | Potentially suitable index |
|---|---|
| WHERE customer_id = ? | (customer_id) |
| WHERE customer_id = ? AND status = ? | (customer_id, status) |
| WHERE customer_id = ? AND status = ? AND created_at >= ? | (customer_id, status, created_at) |
| WHERE status = ? AND created_at >= ? | May need another index starting with status or an index designed for the workload |

Do not create an index for every column combination. Every index consumes storage and must be maintained on INSERT, UPDATE, or DELETE. Too many indexes can slow writes, increase I/O, and raise maintenance costs.

The goal is creating appropriate access paths for important queries that heavily impact concurrency.

## 5. Changed Execution Plans Can Alter the Lock Footprint

An execution plan is how the optimizer intends to execute an SQL statement. Plans can change even when the SQL does not change.

Some causes:

- Data statistics are updated or become stale.
- Data distribution shifts, changing the selectivity of WHERE predicates.
- Indexes are added or dropped.
- Schema or data types change.
- Query parameters change.
- Parameter sniffing or parameter-sensitive plans in SQL Server.
- Optimizer changes between database versions.
- Cost model or memory settings change.
- The query plan cache is cleared and the SQL is recompiled.

For example, initially the query selects a customer with few orders, so the optimizer chooses an index seek. Later, statistics or parameters cause the optimizer to estimate a large row count and choose a scan.

~~~text
Earlier plan

Index Seek
    |
    +-- Find customer_id = 42
    |
    +-- Access a few rows
    |
    +-- Completes quickly


Later plan

Table / Index Scan
    |
    +-- Read many pages or index entries
    |
    +-- Filter customer_id = 42
    |
    +-- Process much more data
    |
    +-- Completes more slowly
~~~

For a plain MVCC SELECT, a scan plan may increase I/O and CPU without necessarily increasing row locks. For locking reads, UPDATE, DELETE, or SERIALIZABLE, a new plan can alter accessed resources, lock acquisition order, lock count, and lock hold duration.

Therefore, when blocking emerges right after a deployment, statistics update, or index change, compare execution plans before and after that point.

## 6. How Can Plan Regression Increase Blocking?

Consider a query updating order status:

~~~sql
UPDATE orders
SET status = 'PROCESSING'
WHERE customer_id = 42
  AND status = 'PENDING';
~~~

With a suitable index, the engine can locate target rows faster.

If the index is dropped or no longer used, the engine may scan a large data region. Meanwhile, other transactions may be updating orders in the same table.

Potential effects:

1. The query takes longer to find rows.
2. Write locks are acquired on target rows and held according to transaction rules.
3. Other transactions updating conflicting rows must wait.
4. Longer wait times keep transactions holding locks longer.
5. More transactions wait on each other, increasing timeout or deadlock risk.

Conceptual diagram:

~~~text
Good plan                             Plan regression
---------                             ---------------
Index Seek                            Table / Index Scan
    |                                      |
Less data to process                  More data to process
    |                                      |
Transaction finishes early            Transaction drags on
    |                                      |
Locks held briefly                    Locks may persist longer
    |                                      |
Fewer chances to wait                 Blocking may increase
~~~

This is a conditional relationship, not a rule that scans always lock more than seeks. Identify which locks the query takes, whether the engine uses MVCC, which isolation level is active, and which resource is actually contested.

## 7. Changed Access Order Can Trigger Deadlocks

A changed execution plan can alter the order in which indexes or data rows are accessed. When two transactions acquire locks in different orders, deadlock risk can rise.

For example, two transactions update two accounts:

~~~text
T1                                  T2
|                                   |
|-- Lock account A                  |
|                                   |-- Lock account B
|                                   |
|-- Wait for account B              |-- Wait for account A
|                                   |
+----------- Deadlock -------------+
~~~

If an execution plan or code path alters access order, two transactions can form a wait cycle.

A useful design principle is accessing resources in a consistent order. For example, when transferring funds between two accounts, always lock the smaller account_id first, then the larger account_id.

~~~sql
SELECT account_id, balance
FROM accounts
WHERE account_id IN (10, 20)
ORDER BY account_id
FOR UPDATE;
~~~

Order in the query and how the engine actually acquires locks should be verified in the execution plan; ORDER BY in a SELECT is not a universal guarantee that every engine acquires locks in exact display order. For multi-step logic, you can lock resources one by one in a predetermined order inside the transaction.

## 8. Distinguishing Wide Scans from Lock Escalation

The two phenomena may be related, yet are not the same.

**Wide scan** means a query must read many rows or index entries to find data. It can increase I/O, CPU, and execution time.

**Lock escalation** is a mechanism in some databases that converts many low-level locks into a higher-level lock—such as many KEY/PAGE locks into a TABLE lock—to reduce lock-management overhead.

A wide scan can raise lock counts if the operation requires locking many resources. That can help trigger escalation in engines that have this mechanism. Yet a wide scan does not automatically equal escalation.

| Phenomenon | Symptom | What to inspect |
|---|---|---|
| Wide scan | Logical reads, page reads, or CPU increase | Execution plan, indexes, predicates, statistics |
| Large lock footprint | Many key/row/page/range locks held | Lock manager, isolation level, running queries |
| Lock escalation | A coarse-grained lock replaces many fine-grained locks | Escalation events, lock types, engine configuration and thresholds |
| Blocking | Session/transaction waits for an incompatible lock | Blocking chain, blocker, wait resource, and lock hold time |
| Deadlock | Resource wait cycle among transactions | Deadlock graph, access order, plan, and transaction scope |

PostgreSQL does not implement SQL Server-style lock escalation for row-level locks. InnoDB also has its own record/gap lock management. Do not apply one engine's escalation concept to all products.

## 9. How to Investigate When Contention Increases After a Plan Change

When the system suddenly exhibits many lock waits or deadlocks, gather evidence systematically.

### 9.1. Identify Waiting Queries and Transactions

Find:

- Waiting session or transaction.
- Lock-holding transaction (blocker).
- Wait type and awaited resource.
- How long the transaction has been open.
- Actual SQL statement and parameters.
- Isolation level and lock hints.
- Whether the transaction performs many operations before committing.

Do not inspect only the blocked query. Find the transaction holding the resource and the statement causing it to hold locks for a long time.

### 9.2. Compare Before-and-After Execution Plans

Check:

- Did an index seek turn into a scan?
- Do estimated rows differ significantly from actual rows?
- Did the join algorithm change?
- Is there a new sort or hash operation?
- Are there repeated key lookups?
- How did logical reads and execution time change?
- Is the predicate applied early, or filtered only after reading many rows?

If the optimizer misestimates cardinality, the plan may choose an unsuitable access path.

### 9.3. Check Statistics and Data

Statistics describe data distribution so the optimizer can estimate row counts. When statistics are stale, the optimizer can misjudge selectivity.

For example, a status column previously evenly distributed across PENDING, PAID, and CANCELLED shifts after a bulk import so most orders are PENDING. An old plan based on old statistics may no longer fit.

Check statistics update timestamps, histograms, data skew, and actual row counts. Update statistics only when there is evidence they no longer reflect current data.

### 9.4. Check Indexes

Examine:

- Does an index serving the WHERE predicate exist?
- Is the column order in a composite index appropriate?
- Can the query predicates actually use the index?
- Is there an implicit conversion or function on a column making the predicate poorly sargable?
- Is the index fragmented or facing maintenance issues?
- Does the index cover the columns read, or does it trigger too many lookups?

Do not create an index based solely on a single isolated execution plan. Evaluate the overall read and write workload.

## 10. Reading Execution Plans to Find Root Causes

An execution plan generally shows how the database uses scans, seeks, joins, sorts, or lookups.

PostgreSQL example:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, status
FROM orders
WHERE customer_id = 42
  AND status = 'PENDING';
~~~

Information to look at:

- **Seq Scan:** sequential scan of the table.
- **Index Scan:** accesses the index and possibly the heap.
- **Index Only Scan:** can fetch data from the index if the visibility map and other conditions allow.
- **Rows:** actual and estimated row counts.
- **Buffers:** number of buffers accessed.
- **Execution Time:** execution duration.

EXPLAIN ANALYZE actually runs the query. For SELECTs with side effects via functions or for UPDATE/DELETE statements, be careful when measuring. Use EXPLAIN without ANALYZE to view the estimated plan without executing the statement.

On SQL Server, view the Actual Execution Plan and compare it against the Estimated Execution Plan. The actual plan provides actual row counts, operator execution counts, and relevant warnings.

Other useful tools:

| Database | Tools / observation sources |
|---|---|
| PostgreSQL | EXPLAIN, EXPLAIN ANALYZE, pg_stat_statements, pg_stat_activity, pg_locks |
| MySQL/InnoDB | EXPLAIN, EXPLAIN ANALYZE, performance_schema, sys schema, InnoDB status |
| SQL Server | Actual Execution Plan, Query Store, DMVs, Extended Events, deadlock graph |
| Oracle | EXPLAIN PLAN, DBMS_XPLAN, V$SQL, V$SESSION, V$LOCK |

Correlate execution plan details with lock waits and the blocking graph. A slow plan does not by itself prove it is the blocker; verify which transaction holds the resource and whether the wait resource relates to that query.

## 11. Non-Sargable Predicates Can Make Indexes Ineffective

A predicate may fail to use an index effectively if an expression transforms the column before comparison.

For example:

~~~sql
SELECT order_id
FROM orders
WHERE DATE(created_at) = DATE '2026-11-14';
~~~

If an index is built on created_at, applying the DATE function to the column may prevent the optimizer from using the index as desired, depending on the engine and expression-transformation capabilities.

It can be rewritten as a time range:

~~~sql
SELECT order_id
FROM orders
WHERE created_at >= TIMESTAMP '2026-11-14 00:00:00'
  AND created_at <  TIMESTAMP '2026-11-15 00:00:00';
~~~

A range predicate on the raw column is usually much friendlier to B-tree indexes.

Other cases:

- CAST or CONVERT on an indexed column.
- Comparing mismatched data types leading to implicit conversion.
- LIKE with a leading wildcard such as %abc.
- OR across multiple columns where the optimizer cannot find a suitable plan.
- Complex arithmetic expressions on filter columns.

Not every expression definitely disables index usage. Some engines support expression indexes, function-based indexes, or predicate rewrites in the optimizer. Check the actual plan.

## 12. Ways to Reduce Contention

Once the root cause is identified, multiple mitigations can be combined.

### 12.1. Optimize Indexes for the Workload

Create or adjust indexes to support key filter conditions, joins, and access orders.

For example:

~~~sql
CREATE INDEX idx_orders_status_created
ON orders (status, created_at);
~~~

If queries commonly filter by status and a created_at range, this index can narrow the scan region. Still, check data distribution and other queries before deciding column order.

### 12.2. Keep Transactions Short

Do not hold transactions open while:

- Waiting on HTTP APIs.
- Sending emails.
- Waiting for user input.
- Processing large files.
- Running heavy computations that do not need lock protection.

Hold locks only for the time required to ensure correctness of database changes.

### 12.3. Conditional Atomic Updates

For simple operations, push the condition into the UPDATE:

~~~sql
UPDATE inventory
SET available_quantity = available_quantity - 1
WHERE product_id = 42
  AND available_quantity > 0;
~~~

Check the affected row count to determine whether the operation succeeded. This avoids a gap between a checking SELECT and an UPDATE.

### 12.4. Access Resources in a Consistent Order

If a transaction must lock multiple rows, define a uniform access order across business flows. This helps reduce wait cycles and deadlocks.

### 12.5. Split Large Batches

An UPDATE or DELETE processing too many rows in one transaction can hold many locks and take a long time to finish.

You can split batches into smaller chunks, but clarify atomicity requirements first. Splitting transactions changes semantics: earlier batches may already commit if a later batch fails. The application must support resumption, retries, or reconciliation.

### 12.6. Monitor Plan Regressions

For critical queries, capture plans or monitor Query Store/pg_stat_statements and execution metrics over time. When a plan changes, evaluate its impact before applying hints or forcing plans.

Do not pin a fixed execution plan without understanding the cause. Data can change, and a once-good plan can become inefficient.

## 13. Common Confusions

**"A table scan always locks the whole table."**

Incorrect. A table scan describes a data-reading path. Whether locks are taken and at what granularity depends on statement type, isolation level, and engine. A plain MVCC SELECT can scan a table without holding shared row locks on every row.

**"An index seek never causes blocking."**

Incorrect. An index seek can still acquire locks on rows or key ranges requiring protection. Two transactions updating the same row still wait on each other even if both use an index seek.

**"Adding more indexes always improves concurrency."**

Incorrect. Indexes help some read or write queries locate data faster, but each index adds maintenance work when data changes. Unsuitable indexes can slow INSERT, UPDATE, and DELETE operations and increase storage costs.

**"If you see lock escalation, just add an index."**

Insufficient. Inspect lock counts, transaction scope, isolation level, batch size, and how the engine escalates locks. An index may reduce rows accessed, but does not replace proper transaction design.

**"Execution plan changes only affect speed."**

Incorrect. For locking queries or write transactions, a plan can alter access paths, processing order, and lock hold duration, thereby altering blocking and deadlocks. For plain MVCC SELECTs, the primary impact may be I/O and CPU rather than row-lock contention.

**"The optimizer choosing a scan is an optimizer bug."**

Not necessarily. If a query needs most of a table, a scan may be the right choice. Compare estimated vs. actual cardinality, pages read, lookup costs, and data characteristics before concluding.

## 14. Practical Investigation Workflow

When lock waits or deadlocks spike after deploying an application release or database change, proceed as follows:

1. Pinpoint when the issue started and changes immediately preceding it.
2. Collect the blocking chain, wait types, wait resources, and lock-holding transactions.
3. Identify the exact SQL statement, parameters, and isolation level.
4. Compare before-and-after actual execution plans.
5. Check indexes, statistics, cardinality estimates, and data skew.
6. Determine whether wide scans actually expand the lock footprint or only increase read time.
7. Check transaction duration, batch size, lock acquisition order, and non-database side effects.
8. Test index or query changes in an appropriate environment; re-measure logical reads, execution time, and lock waits.
9. Monitor after deployment to verify blocking and deadlocks dropped without severely degrading write workload.

Preserve before-and-after evidence. Watching only CPU or query duration can miss changes in lock scope and blocking chains.

## Conclusion

Missing suitable indexes can force the database to scan a wider data region than necessary. For locking reads, UPDATE, DELETE, or isolation levels requiring range protection, this can increase locking work, lock footprints, and how long transactions hold resources. A changed execution plan can also alter access paths, processing order, and lock hold duration, leading to new blocking or deadlocks.

To resolve issues properly, combine execution plans with evidence from the lock manager and blocking chain. Design indexes for the real workload; keep transactions short; make writes conditionally atomic; and monitor critical execution plans after statistics, schema, or data changes. Do not assume a scan always locks the whole table or a seek always avoids blocking, as final behavior depends on the engine, isolation level, and query type.
