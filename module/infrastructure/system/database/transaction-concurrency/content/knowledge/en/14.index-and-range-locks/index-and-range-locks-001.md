# Query Predicates and Access Paths Determine the Touched Dataset

In a concurrent database, a query does not only determine **which rows to return**. It also affects how the DBMS locates rows, which locks or data regions the DBMS must protect, and whether other transactions can proceed or must wait. Two queries with the same logical result but different access paths can produce vastly different read ranges, lock scopes, and contention levels.

This is especially important for range locks, gap locks, next-key locks, and predicate locks. These mechanisms protect a query predicate against concurrent modifications, including when a new row is inserted into the data region the query cares about. The protected scope depends on the filter predicate, indexes, column order in the index, the execution plan, and how the DBMS implements isolation levels.

A key principle to remember: **a query predicate describes the data to find; the access path determines which parts of the data the DBMS must traverse to find and protect that result.** Therefore, when analyzing blocking or phantoms, looking only at the `WHERE` clause is not enough. You must inspect the indexes and the DBMS execution plan.

## 1. Result Set vs. Touched Dataset

Suppose the `orders` table has one million rows, of which only 20 belong to customer 42:

```sql
SELECT order_id, created_at, total
FROM orders
WHERE customer_id = 42;
```

If there is a suitable index on `customer_id`, the DBMS can locate the index region containing key 42 and then access the corresponding rows. Without an index, the DBMS may have to scan most or all of the table to find those 20 rows.

Both plans can return the same 20 rows, but the number of pages and index entries read is very different:

```text
With index on customer_id:
  Index seek -> customer_id = 42 entries -> matching rows

Without a suitable index:
  Scan many rows/pages -> check customer_id per row -> keep 20 results
```

For an ordinary read query, this difference mainly shows up in CPU, I/O, and execution time. When a query needs to lock data, or runs under an isolation level that protects predicates/ranges, the access path can also affect the amount of resources locked or the region the DBMS tracks for conflicts.

Three sets must be distinguished:

- **Result set:** the rows that satisfy the predicate and are returned.
- **Scan set:** the entries, rows, or pages the DBMS must examine according to the execution plan, including data eventually filtered out by remaining predicates.
- **Lock/predicate protection set:** the rows, index keys, lock ranges, or predicates that the DBMS protects to maintain isolation.

These three sets are related but do not necessarily coincide. A row read during a scan may not end up in the final result. A predicate lock may represent a query condition more broadly than a specific row. A row lock may only lock returned rows, while preventing phantoms requires a mechanism to protect data ranges.

## 2. How WHERE Predicates Affect the Search Scope

The more specific a filter predicate is and the better it can leverage an index, the greater the chance the DBMS can access a small data region. Conversely, broad predicates or predicates that are hard to index may force the DBMS to scan more rows.

For example, with a B-tree index on `order_id`:

```sql
SELECT *
FROM orders
WHERE order_id = 500;
```

An equality predicate on the index key can quickly locate a single entry. Meanwhile:

```sql
SELECT *
FROM orders
WHERE order_id BETWEEN 500 AND 900;
```

The DBMS must locate and traverse a range of keys. This range may contain many rows and many gaps between existing keys. If the query runs at an isolation level that needs to prevent phantoms, the DBMS may have to protect the entire relevant range so another transaction cannot insert a new matching row while the current transaction still depends on the result.

A predicate on a column without a suitable index can lead to a scan. For example:

```sql
SELECT *
FROM orders
WHERE status = 'PENDING';
```

Without a useful index on `status`, the DBMS may have to examine many rows. In some DBMSs and isolation levels, this can widen the lock scope or predicate protection, increasing the likelihood that other operations are blocked or flagged as conflicting.

## 3. How Index Seek and Scan Differ

An **index seek** locates a position or key range in an index and traverses the relevant portion. An **index scan** traverses a large portion or all of an index. A **table/heap scan** traverses the table's data pages to inspect rows.

| Access path | How the DBMS finds data | Common impact |
|---|---|---|
| Index seek | Jumps to the matching key or key range in the B-tree | Typically reduces entries examined when selectivity is good |
| Index range scan | Starts at the first key and traverses until the end of the range | Scanned scope is tied to range bounds and key order |
| Index full scan | Traverses many or all entries of the index | Can read many entries even when the final result is small |
| Table/heap scan | Traverses many or all table pages | Can touch a very large number of rows and pages |

An index seek does not automatically mean locking only a single row. The predicate may specify an entire range, or a prefix of a composite key. Conversely, a scan does not necessarily always lock the whole table: behavior depends on the DBMS, isolation level, query type, and locking policy. Nevertheless, a broad scan generally increases the number of resources examined and can increase contention.

The execution plan reveals which access path the DBMS actually uses. When investigating lock footprint, inspect the seek/scan operators, seek predicates, residual predicates, join order, and the index type used.

## 4. Composite Indexes and Column Order

A composite index contains multiple columns in a defined order. That order affects which predicates can locate a contiguous region in the B-tree.

Suppose you create an index:

```sql
CREATE INDEX idx_orders_customer_created
ON orders (customer_id, created_at);
```

The following query can use the leading part of the index to locate the customer and then traverse the time range:

```sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 42
  AND created_at >= TIMESTAMP '2026-01-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-02-01 00:00:00';
```

With the order `(customer_id, created_at)`, the DBMS can seek to customer 42's group of keys and then scan the `created_at` range within that group. If the index had order `(created_at, customer_id)`, the time condition might become the primary seek range and `customer_id` would be checked afterward, depending on the optimizer and DBMS.

Illustrative example:

```text
Index (customer_id, created_at)

(41, 2026-01-03)
(41, 2026-01-12)
(42, 2026-01-02)  <-- start of target region
(42, 2026-01-18)
(42, 2026-01-29)  <-- end of target region
(43, 2026-01-05)
```

A suitable index can narrow both the scan region and the lock region. However, not every predicate on the second column can be used as a seek range if the leading column is not appropriately constrained. Exact rules also depend on the optimizer, statistics, comparison operators, and index type.

### 4.1. Equality Predicates and Range Predicates

With a composite B-tree `(a, b, c)`, a query with an equality predicate on `a` and an equality or range predicate on `b` can usually locate a relatively narrow range. Once a column uses a range predicate, predicates on subsequent columns may only be evaluated as residual predicates in some plans.

For example:

```sql
-- Can seek well on (a, b)
WHERE a = 10 AND b >= 100 AND b < 200 AND c = 'OPEN'

-- Missing predicate on leading column a
WHERE b >= 100 AND b < 200
```

In the second query, the index `(a, b, c)` does not necessarily help locate a contiguous range by `b`; the DBMS may need to scan large portions of the index or choose another index.

### 4.2. Covering Indexes

A covering index contains all columns needed by a query, allowing the DBMS to return results from the index without accessing the base table in some plans. This can reduce I/O and the number of data pages read. However, it does not mean there are no locks or conflicts: locking rules on index entries, rows, and isolation levels still apply.

## 5. Non-Sargable Predicates Can Widen the Access Path

A predicate is called sargable when the DBMS can use it to search efficiently via an index. Applying functions or transformations to a column can make it difficult for the predicate to use a standard index.

For example, with an index on `created_at`:

```sql
-- Often hard to use a standard B-tree index as a seek on created_at
WHERE DATE(created_at) = DATE '2026-11-14'
```

It can be rewritten as a half-open interval:

```sql
WHERE created_at >= TIMESTAMP '2026-11-14 00:00:00'
  AND created_at <  TIMESTAMP '2026-11-15 00:00:00'
```

The range predicate lets a B-tree on `created_at` seek the time range. This formulation also avoids end-of-day boundary issues and is usually easier to optimize. Pay attention to data types and time zones if the column is a timezone-aware timestamp.

Other predicate patterns that can reduce index usability include:

- Calling a function on a column without a matching functional index or computed column index.
- Implicit type casting that forces the DBMS to convert the column instead of the parameter value.
- String matching with `LIKE '%text'` (a leading wildcard), when standard B-tree indexes do not support that pattern.
- Using `OR` across multiple columns where the optimizer cannot combine indexes effectively.
- Using operators or expressions incompatible with the existing index type.

These patterns do not always force a table scan. The DBMS may use bitmap scans, index unions, expression indexes, or other strategies. Inspect the execution plan rather than inferring behavior from syntax alone.

## 6. Why Range Locks and Predicate Protection Are Needed

Locking existing rows only protects rows that have already been found. However, a query predicate can still be affected by an `INSERT` creating a new row that satisfies the predicate, or an `UPDATE` moving a row into the result set. This is the phantom phenomenon.

Suppose T1 checks orders numbered between 100 and 200:

```sql
SELECT *
FROM orders
WHERE order_no BETWEEN 100 AND 200;
```

T1 sees 10 rows. While T1 is still in progress, T2 inserts `order_no = 150` and commits. If T1 re-runs the query and sees an 11th row, the result set has changed because a new row appeared. This is a phantom read in isolation models that allow it.

To prevent phantoms, the DBMS must protect **the predicate or key range**, not just existing rows. Common implementations include:

- Gap locks or next-key locks in InnoDB.
- Key-range locks in SQL Server under `SERIALIZABLE`.
- Predicate locks and dependency tracking in PostgreSQL `SERIALIZABLE` (SSI).

These mechanisms have different semantics. Some actually cause inserts to wait; others record read/write dependencies to detect dangerous schedules and may abort a transaction.

## 7. InnoDB: Index Ranges and Next-Key Locks

MySQL's InnoDB uses indexes to determine lock scopes. For locking reads or write operations under appropriate conditions, especially under `REPEATABLE READ`, InnoDB can use **next-key locks**. A next-key lock combines a lock on an index record with a lock on the gap immediately preceding that record. A gap lock protects the interval between index values to prevent inserts into the locked range.

Suppose an index on `order_no` has values 100, 200, and 300. A query locking the range from 100 to 200 can cause InnoDB to lock the records and gaps associated with the search region. Another transaction inserting value 150 may be blocked because the insert needs to place an entry into a locked gap.

```sql
-- Transaction T1, MySQL InnoDB
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

SELECT *
FROM orders
WHERE order_no >= 100
  AND order_no < 200
FOR UPDATE;
```

```sql
-- Transaction T2
START TRANSACTION;

INSERT INTO orders(order_no, customer_id)
VALUES (150, 42);
-- May have to wait on T1's gap/next-key lock.
```

The actual lock scope depends on the index used and the access path. If the range condition uses the `order_no` index, the DBMS can lock the relevant index range. Without a suitable index, the query may scan and lock more records than expected, increasing blocking.

### 7.1. Unique Lookups vs. Range Lookups

An exact lookup on an entire unique key typically only needs to lock the found record when the row exists, rather than locking a wide range. If the row does not exist, gap locking rules may still play a role depending on the isolation level and statement type.

For example:

```sql
SELECT *
FROM orders
WHERE order_id = 500
FOR UPDATE;
```

If `order_id` is a unique index, this is a specific equality lookup. Compared to a range query on a non-unique column, the lock scope is usually narrower. However, you should not deduce exact lock modes from SQL syntax alone; inspect the index, isolation level, and lock instrumentation of the running InnoDB version.

### 7.2. How Isolation Levels Affect Gap Locks

In InnoDB, `REPEATABLE READ` commonly uses next-key locking for locking reads and writes to prevent certain phantoms. In `READ COMMITTED`, gap locking is largely reduced or disabled for normal searches, though exceptions remain such as foreign key checks and duplicate key checks. Consequently, the same predicate and index can produce different lock scopes at different isolation levels.

A gap lock can be compatible with another gap lock in certain situations and does not always behave like an exclusive lock on a row. When analyzing deadlocks or blocked inserts, check the lock type, index name, and locked range in InnoDB's diagnostic output.

## 8. SQL Server: Key-Range Locks

SQL Server can use **key-range locks** at the `SERIALIZABLE` isolation level to prevent other transactions from inserting or modifying index keys in a way that causes new rows to appear within the predicate's range.

For example:

```sql
-- Transaction T1
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
BEGIN TRANSACTION;

SELECT order_id, order_no
FROM dbo.Orders
WHERE order_no >= 100
  AND order_no < 200;
```

While T1 remains open, T2 attempts to insert a row with `order_no = 150`. If the range is protected by key-range locks on an appropriate index, the insert may have to wait until T1 finishes.

```sql
-- Transaction T2
BEGIN TRANSACTION;

INSERT INTO dbo.Orders(order_no, customer_id)
VALUES (150, 42);
-- May wait on the key-range lock held by T1.
```

Key-range locks are implemented on index keys and depend on the access path. An index seek can protect a narrow range. If the optimizer chooses a scan on a wide index or the base table, SQL Server may have to protect a larger range, increasing the chance of blocking. Lock escalation can also occur under certain conditions, raising the lock scope to a higher level.

SQL Server has several key-range lock modes such as `RangeS-S`, `RangeS-U`, `RangeI-N`, and `RangeX-X`, corresponding to different access types and conflicts. You do not need to memorize every mode name to grasp the principle: `SERIALIZABLE` must prevent another transaction from altering the set of rows the current query depends on.

## 9. PostgreSQL: Predicate Locks in Serializable Snapshot Isolation

PostgreSQL takes a different approach. At the `SERIALIZABLE` isolation level, PostgreSQL uses Serializable Snapshot Isolation (SSI). Read queries can acquire **SIREAD predicate locks** to record the data regions read. These markers are used to detect dangerous read/write dependencies.

A SIREAD lock is not a conventional blocking lock. It does not force an `INSERT` to wait merely because that region was read. Instead, PostgreSQL tracks when another transaction writes into a region that could affect a read result. If dependencies form a structure that could lead to a non-serializable schedule, the DBMS can abort one transaction with a serialization failure.

The access path still matters. PostgreSQL can record predicate locks at the tuple, page, or relation level depending on the plan and tracking capacity. If a query performs a broad scan or the number of predicate locks exceeds management thresholds, the system can promote tracking information to a coarser granularity. That can increase false positives: two transactions are treated as conflicting even though the actual data they care about does not fully overlap.

For example:

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT order_id
FROM orders
WHERE order_no >= 100
  AND order_no < 200;

-- Subsequent reads/writes depend on this result.
```

If another transaction inserts a row with `order_no = 150`, PostgreSQL can record the predicate dependency and detect a serialization anomaly when evaluating the schedule. Transactions do not necessarily wait for the insert; one side may be aborted at commit time or when the DBMS detects a dangerous structure.

Therefore, SIREAD should not be described as a gap lock that blocks inserts. The goal is similar—protecting Serializable semantics—but the mechanism is conflict tracking and aborting rather than necessarily locking physical ranges.

## 10. Same WHERE Clause, Different Access Paths

Suppose two versions of a system run the same query:

```sql
SELECT order_id
FROM orders
WHERE customer_id = 42
  AND created_at >= TIMESTAMP '2026-01-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-02-01 00:00:00';
```

Version A has an index on `(customer_id, created_at)`. The optimizer can seek into customer 42's region and scan the required date range. Version B only has an index on `created_at` or has no useful index, so it may have to examine many more entries.

| Property | Plan A | Plan B |
|---|---|---|
| Index | `(customer_id, created_at)` | No suitable composite index |
| Likely access path | Narrow seek/range scan | Broad scan or using another index then filtering |
| Data examined | Primarily customer 42's entries for the month | May examine many more customers or months |
| Contention likelihood | Generally lower if lock footprint follows access path | Potentially higher as more rows/pages/entries are touched |

This is a tendency, not a guarantee that every optimizer will pick Plan A. Statistics, selectivity, table size, parameter sniffing, cache state, and random I/O costs can all cause the optimizer to choose a different plan.

### 10.1. Residual Predicates

A plan may use an index to match part of the condition and evaluate the rest after fetching the entries. For example, an index on `created_at` might locate January and then check `customer_id = 42`. Entries for other customers were examined even though they were filtered out of the result.

In some index-range locking mechanisms, the scanned entries or protected index range can be wider than the final result set. This is why both seek predicates and residual predicates in the execution plan must be inspected.

### 10.2. Statistics and Parameter-Sensitive Plans

The optimizer uses statistics to estimate how many rows satisfy a predicate. If statistics are stale or data distribution is skewed, the optimizer may choose a scan despite an index, or seek and end up accessing too many rows.

Query parameters also matter. `customer_id = 42` might return 20 rows, whereas another customer has hundreds of thousands of orders. A plan optimal for the first value may be unsuitable for another value in certain DBMSs or plan-caching mechanisms.

When lock contention rises unexpectedly after data growth or a deployment, compare actual execution plans, estimated vs. actual row counts, and index statistics—do not only check whether the SQL text changed.

## 11. Join Order Also Affects the Touched Data

A join query can start from different tables depending on the optimizer. The same logical result with different join orders and join methods can change intermediate row counts, index lookups, and the order in which locks are acquired.

For example:

```sql
SELECT o.order_id
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.customer_id
WHERE c.region = 'NORTH'
  AND o.status = 'PENDING';
```

If `region = 'NORTH'` is highly selective, the optimizer may start from `customers` and look up orders by `customer_id`. If `status = 'PENDING'` is highly selective, it may start from `orders` and join to `customers`. Each plan touches a different set of indexes and intermediate rows.

With locking reads or transactions updating multiple tables, access order can affect lock acquisition order and deadlock risk. If transactions traverse multiple tables in different orders, one side may hold a lock on table A while waiting on B, while the other holds B and waits on A.

Do not force join order solely to make a plan look intuitive. Use the actual plan and lock graph to diagnose issues, then consider indexes, query shape, or a consistent resource access ordering convention.

## 12. Example: Unindexed Filter Column Widens the Locked Region

Suppose the `payments` table has many millions of rows and a transaction needs to lock pending payments for a merchant:

```sql
SELECT payment_id
FROM payments
WHERE merchant_id = 900
  AND status = 'PENDING'
FOR UPDATE;
```

If there is only an index on `payment_id`, the DBMS may have to scan many rows to find the payments to lock. Depending on the DBMS, the rows actually locked may only be the result rows, yet a broad scan still increases I/O and transaction duration; some Serializable/range locking mechanisms may also protect a wider region.

A suitable index might be:

```sql
CREATE INDEX idx_payments_merchant_status
ON payments (merchant_id, status);
```

In PostgreSQL, if most queries only need `PENDING` rows, a partial index can also be useful:

```sql
CREATE INDEX idx_payments_pending_merchant
ON payments (merchant_id, payment_id)
WHERE status = 'PENDING';
```

This index helps locate pending rows per merchant. It does not change the DBMS's locking rules, but it can reduce the number of entries examined and lock hold duration. Check status change frequency, index maintenance overhead, and the execution plan before creating an index.

## 13. Predicate Changes Can Create Phantoms

Phantoms do not only arise from `INSERT`. An existing row can be `UPDATE`d to start satisfying a predicate or stop satisfying it.

For example, T1 queries:

```sql
SELECT *
FROM employees
WHERE department_id = 10
  AND salary > 50000;
```

While T1 still depends on the result set, T2 can:

- Insert a new employee into department 10 with salary 60000.
- Update an employee from another department into department 10.
- Raise an employee's salary in department 10 from 45000 to 60000.

These operations cause a new row to appear in the predicate's result set, even without necessarily creating a physically new row. The DBMS must protect the predicate or check dependencies so Serializable remains valid.

Similarly, updating a row so it no longer satisfies the condition can shrink the result set. Phantoms are often introduced via inserts, but at the predicate level, any change that alters row membership in the result set is relevant.

## 14. How to Read an Execution Plan When Investigating Locks

When a query causes heavy blocking or serialization failures, inspect the plan with specific questions:

1. **Which index does the DBMS use?** Identify the index name and the columns participating in the seek.
2. **Is the access path a seek or a scan?** A scan can cause the DBMS to examine more entries or pages than expected.
3. **Which conditions are seek predicates?** This is the part that locates the region in the index.
4. **Which conditions are residual predicates?** Rows may have been read before being eliminated from the final result.
5. **Are estimated row counts close to actual row counts?** Large discrepancies can lead to poor plans.
6. **Are there sorts, hashes, nested loops, or join orders that lengthen transaction hold time?** Slow plans prolong lock hold duration.
7. **Is there lock escalation or predicate-lock promotion?** Check using the DBMS's diagnostic tools.
8. **Are other transactions writing into the same range or predicate?** Combine the plan with the lock/wait graph and transaction timeline.

The plan explains how the DBMS finds data; lock diagnostics explain which resources are being held or contested. Combine both to understand why a query touches unexpected data or why an insert has to wait.

## 15. Ways to Reduce the Touched Data Scope

Several optimization approaches are commonly helpful:

- Create indexes whose column order matches common equality, range, and join predicates.
- Write sargable predicates, avoiding wrapping columns in functions when they can be rewritten as range conditions or served by expression indexes.
- Match parameter data types to column types to avoid unfavorable implicit casts.
- Place sufficiently selective filter columns at the front of composite indexes.
- Keep statistics up to date so the optimizer estimates cardinality better.
- Lock only the rows or tables truly needed; in PostgreSQL joins, use the `OF` locking clause to limit which tables are locked when appropriate.
- Shorten transactions to reduce lock or snapshot hold duration.
- Standardize access ordering across multiple resources to reduce deadlocks.
- Measure actual execution plans and lock footprints under production-like data, load, and parameters.

Do not create an index for every `WHERE` condition. Indexes consume storage and add overhead to `INSERT`, `UPDATE`, and `DELETE`; too many indexes also give the optimizer more choices and increase maintenance cost. Indexes should be grounded in the real workload and measured after changes.

## 16. Common Misconceptions

- **Assuming only returned rows are touched.** The DBMS may scan many entries before filtering the result.
- **Assuming an index seek always means a single row lock.** A seek can locate a range, and the isolation mechanism may protect the entire interval.
- **Assuming missing indexes always cause the DBMS to lock the entire table.** Behavior depends on the DBMS, isolation level, query type, and lock escalation; a broad scan expands the examined region but does not automatically yield identical lock semantics across all systems.
- **Assuming `FOR UPDATE` locks non-existent rows.** PostgreSQL locks the rows found; protecting gaps/predicates requires a different mechanism.
- **Equating gap locks, next-key locks, key-range locks, and predicate locks.** They address some similar phantom problems, but their mechanisms and waiting behavior differ.
- **Assuming PostgreSQL predicate locks block inserts.** SIREAD in SSI primarily records dependencies to detect serialization anomalies; it does not behave like a conventional blocking row/gap lock.
- **Looking only at the SQL text when investigating blocking.** You must inspect the actual execution plan, indexes, lock diagnostics, and the lock-holding transactions.
- **Creating an index without checking the plan.** The optimizer may not use the new index, or the index column order may not match the predicate.

## 17. Workflow for Analyzing a Contended Query

When a statement is blocked or makes other transactions wait, follow this sequence:

1. Identify the isolation level and statement type: plain read, locking read, or write.
2. Record the full predicate, including `WHERE` conditions, join conditions, ranges, and expressions.
3. Obtain the actual execution plan with estimated and actual row counts.
4. Identify the index used, seek range, scan range, and residual predicates.
5. Use lock diagnostics to identify the rows, keys, pages, ranges, tables, or predicates being protected.
6. Check whether other transactions are performing `INSERT` or `UPDATE` operations that move rows into or out of the predicate.
7. Determine whether the lock scope is wider than necessary due to a missing index, mismatched index order, or a scan plan.
8. Test a suitable index or predicate rewrite in a test environment; compare plans, runtime, lock waits, and throughput.
9. Verify that invariants and phantoms remain protected after optimization. Do not remove range/predicate protection solely to reduce blocking if doing so weakens required isolation.

## 18. Key Takeaways

- Query predicates define the result set; the execution plan determines the access path and the data the DBMS must examine.
- Index seeks/range scans usually narrow the traversed data region; broad scans can increase I/O, transaction duration, and contention scope.
- Column order in a composite index determines which equality and range predicates can seek efficiently.
- Residual predicates can eliminate rows after the DBMS has already read entries; the scan set does not necessarily equal the result set.
- Preventing phantoms requires protecting predicates or data ranges, not just locking existing rows.
- InnoDB has gap/next-key locks; SQL Server has key-range locks; PostgreSQL SSI uses SIREAD predicate locks to track dependencies and may abort transactions.
- These mechanisms are not synonymous. Some make inserts wait, while others record conflicts and abort a transaction.
- When investigating blocking, pair the actual execution plan with lock/wait diagnostics and the transaction timeline.
- Optimizing indexes and predicates can reduce the touched data, but verify that invariants and isolation levels remain protected.

When evaluating a query in a concurrent environment, look at both the logical condition and the access path chosen by the DBMS. A small predicate on paper can trigger a large scan if indexes are unsuitable; conversely, a properly designed index can narrow the range that must be read and protected. Understanding this relationship helps explain blocking, phantoms, and the differences among locking strategies across database management systems.
