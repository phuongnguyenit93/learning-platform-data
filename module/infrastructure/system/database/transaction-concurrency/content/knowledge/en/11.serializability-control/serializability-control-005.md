# Tracking Read Predicates and Mutable Row Sets

When controlling *serializability*, a database needs to know which data a transaction relied on to make its decisions. Tracking only the rows returned by a query is sometimes not enough: another transaction can insert a new row or update an existing row so that it begins matching the query condition. The result set then changes even though the reading transaction has not re-executed the query.

To detect or prevent this kind of conflict, the system must track the **read predicate** alongside the rows read. A read predicate describes the set of rows a transaction cares about, such as `status = 'PENDING' AND amount >= 100`. The system can then determine whether a write operation by another transaction alters the row set or values on which the reading transaction depended.

Systems may protect read predicates using range/predicate locks, or track read-write relationships and check serializability before allowing transactions to commit together. The concrete mechanism differs, but the common goal is detecting dependencies that could prevent the execution schedule from being equivalent to a valid serial order.

## 1. Why Tracking Rows Read Is Not Enough

Suppose transaction `T1` runs the query:

```sql
SELECT order_id, amount
FROM orders
WHERE status = 'PENDING'
  AND amount >= 100;
```

The query returns orders `1001` and `1003`. A system that records only those two primary keys knows that `T1` read those two rows. However, it does not know that `T1` also depended on the condition determining **which rows are allowed to appear in the result**.

While `T1` is running, `T2` can perform any of the following operations:

- Insert a new order with `status = 'PENDING'` and `amount = 150`.
- Update an existing order's `amount` from `80` to `150`.
- Update an order from `PENDING` to `CANCELLED`.
- Delete an order that currently matches the condition.

These operations alter the set of rows matching the query condition. If `T1` is making a decision that requires a stable row set, locking only rows `1001` and `1003` does not necessarily prevent another row from appearing or disappearing.

This is why a serializability control system must consider both the rows read and the data range capable of satisfying the read predicate.

## 2. Read Predicates and Read Sets

A transaction can perform various read operations. Read information can be modeled with two components:

- **Row read set:** the specific rows or versions that the transaction read.
- **Read predicate:** the condition defining the set of rows the query cares about, including rows that do not currently exist or do not currently match the condition.

For example, for the query:

```sql
SELECT order_id, amount
FROM orders
WHERE customer_id = 42
  AND status = 'PENDING'
  AND amount BETWEEN 100 AND 500;
```

The row read set might be `{1001, 1003}`. The corresponding read predicate can be described as:

```text
orders.customer_id = 42
AND orders.status = 'PENDING'
AND 100 <= orders.amount <= 500
```

This predicate also describes rows not yet in the result. If another transaction inserts an order for customer `42` with status `PENDING` and amount `250`, the new row satisfies the predicate even though it was not in the row set `T1` initially read.

In a real DBMS, predicate representation may rely on indexes, lock ranges, data pages, query expressions, or another internal structure. The system does not necessarily store the literal SQL string for comparison. What matters is having sufficient information to recognize when a write operation can affect a prior read result.

## 3. Write Sets and Intersections with Read Predicates

To detect conflicts, the system must also inspect write operations. One way to model this is a *write set* consisting of data items inserted, updated, or deleted by a transaction.

A write operation can affect a read predicate in multiple ways:

| Write Operation | Effect on Read Predicate |
|---|---|
| `INSERT` a new row | The new row may satisfy the predicate and appear in the result |
| `DELETE` a row | A row currently matching the predicate may disappear from the result |
| `UPDATE` a column used in the predicate | A row may transition from non-matching to matching, or vice versa |
| `UPDATE` a column returned by the query | The row set may remain the same, while the value relied upon by the reading transaction changes |
| `UPDATE` an unrelated column | May not affect the predicate or read values; actual dependencies must be evaluated |

For example, with the predicate `status = 'PENDING'`, updating a row from `CANCELLED` to `PENDING` moves that row into the result set. Updating from `PENDING` to `CANCELLED` moves it out of the set. Both can conflict with a transaction relying on that query's result.

The system must distinguish write operations that genuinely affect the predicate or read data from unrelated writes. Marking too wide a scope can trigger false conflicts (*false positives*) and abort transactions even when the schedule could still be serialized.

## 4. Example of Phantoms and Result-Set Membership Changes

Suppose `T1` counts pending orders with value 100 or higher:

```sql
BEGIN;

SELECT COUNT(*)
FROM orders
WHERE status = 'PENDING'
  AND amount >= 100;

-- T1 continues its work based on the count just read.
```

Before `T1` finishes, `T2` inserts a row:

```sql
BEGIN;

INSERT INTO orders (order_id, status, amount)
VALUES (2001, 'PENDING', 150);

COMMIT;
```

If `T1`'s read used an old snapshot, it may not see row `2001`. Yet the new row can still alter the result of a subsequent read or invalidate a business decision if transactions are allowed to commit in an invalid order.

A tracker that only knows which primary keys `T1` read will not automatically recognize row `2001`, because that row did not exist in the initial result. A read-predicate tracker records that `T1` cared about the scope `status = 'PENDING' AND amount >= 100`; `T2`'s `INSERT` can be recognized as affecting that scope.

This is the essence of predicate tracking: the system tracks both **rows already read** and **rows that could appear if data changes**.

## 5. Protecting Read Predicates with Range Locks and Predicate Locks

One way to prevent another transaction from altering a result set is to lock the range that the read query cares about.

### 5.1. Range Locks

A range lock protects a key interval, usually based on index ordering. For example, if a query searches for orders with `amount` from 100 to 500, the DBMS can lock the corresponding key interval to prevent another transaction from inserting a new key into that interval or updating a row into the protected range.

Range locks can prevent phantoms within the locked range. The actual scope depends on indexes, key ordering, query conditions, and the DBMS implementation. A query without a suitable index may have to lock a wider data region, reducing concurrency.

### 5.2. Predicate Locks

A predicate lock more directly represents the idea of protecting a logical condition, such as:

```text
customer_id = 42
AND status = 'PENDING'
AND amount >= 100
```

A write operation can be treated as conflicting if it causes a row to start or stop satisfying a protected predicate. A predicate lock is a conceptual condition scope; implementations may use range locks, index locks, page locks, or other conflict-tracking structures.

Not all predicate locks block write operations immediately. In some mechanisms, read information is recorded to detect dependency relationships and decide whether to abort a transaction when necessary. Therefore, distinguish **locks used for blocking** from **read markers used for conflict detection**.

### 5.3. Locking Existing Rows Does Not Protect the Entire Predicate

If a query returns two rows, holding shared or exclusive locks on just those two rows does not necessarily stop a third row from being inserted into the range. To protect the predicate, the system must have a mechanism to prevent or track write operations capable of changing membership in the result set.

This is the difference between locking individual rows and protecting a query scope. Choosing a mechanism should be based on isolation level, query type, and DBMS capabilities.

## 6. Tracking Read-Write Dependencies to Control Serializability

Not every system blocks writing transactions with range locks. Another approach is tracking dependency relationships between transactions.

Suppose `T1` reads a version or a read predicate, and then `T2` writes a new value modifying data that `T1` read. If `T2`'s change is not visible to `T1`'s snapshot, this relationship can be modeled as a **read-write dependency**, commonly denoted `T1 →rw T2`.

The arrow direction expresses the serial order required to preserve the read relationship: `T1` must be treated as occurring before `T2`, because `T1` read the old state before `T2` wrote the new state. If read-write dependencies combine to form a cycle in the serialization graph, the schedule cannot be equivalent to a valid serial order.

For conditional queries, a dependency can arise even if the new row was not in the initial result. For example, `T1` reads the predicate `status = 'PENDING'`; `T2` inserts a new row matching the condition and commits. The predicate tracker can record `T1 →rw T2` because `T2`'s write affects the predicate read by `T1`.

## 7. Write Skew Example and Why Read Predicates Must Be Tracked

Suppose two doctors are on call. The business rule requires at least one doctor to always be on call. The `doctors` table has two rows:

| doctor_id | on_call |
|---|---|
| A | TRUE |
| B | TRUE |

Two concurrent transactions run under a snapshot isolation mechanism:

**T1:**

```sql
BEGIN;

SELECT COUNT(*)
FROM doctors
WHERE on_call = TRUE;

-- Sees 2 doctors on call.
UPDATE doctors
SET on_call = FALSE
WHERE doctor_id = 'A';

COMMIT;
```

**T2:**

```sql
BEGIN;

SELECT COUNT(*)
FROM doctors
WHERE on_call = TRUE;

-- Also sees 2 doctors on call in T2's snapshot.
UPDATE doctors
SET on_call = FALSE
WHERE doctor_id = 'B';

COMMIT;
```

The two transactions write to different rows, so a mechanism that only detects write conflicts on the same row may miss the issue. However, both read the predicate `on_call = TRUE`. `T1`'s write alters the set of rows satisfying the predicate read by `T2`; `T2`'s write also alters the set of rows read by `T1`.

The two dependencies can be represented as:

```text
T1 ──rw──► T2
 ▲         │
 └──rw─────┘

Dependency cycle: no serial order preserves both reads
and both writes as the schedule executed.
```

If both commit, no doctors remain on call. A serializable control mechanism must prevent this schedule, for example by locking the appropriate predicate or detecting the dangerous dependency structure and aborting one transaction.

This example shows why tracking written rows and direct write conflicts is insufficient. The system must also know which predicate each transaction read in order to detect when another transaction modifies the dataset it relied upon.

## 8. Optimistic Serializability Validation and SSI

Concurrency control algorithms can track read predicates in different ways.

### 8.1. Commit-Time Checking in Optimistic Control

In an *optimistic concurrency control* design, a transaction can execute on a snapshot without holding blocking locks for the entire read duration. Before committing, the system checks whether other transactions wrote to data that this transaction read or into the predicate scope it depended on.

If a conflict prevents the result from being serializable, the system rejects the commit or aborts the transaction so the application can retry. Specific checks depend on the algorithm: some systems inspect read/write sets, while others track dependency relationships during execution.

### 8.2. Serializable Snapshot Isolation (SSI)

SSI is a way to implement the serializable isolation level on top of snapshot isolation. Instead of blocking all read scopes like some 2PL approaches, SSI tracks read-write dependencies that can lead to serialization cycles.

A read predicate can be recorded using read markers or a similar mechanism. When another transaction writes into that scope, the system records a dependency. If a dangerous dependency structure emerges that could lead to a non-serializable schedule, the system can abort a transaction to break the structure.

SSI does not mean every conflicting transaction is blocked at query time. Some conflicts are detected during execution or at commit; applications must be prepared to handle serialization errors by retrying the entire transaction safely.

Some DBMSs use read markers such as `SIRead` to track read scopes in SSI. These markers serve dependency detection; they are not necessarily ordinary blocking locks that make writes wait. Naming, granularity, and release timing of markers are DBMS implementation details.

## 9. Tracking Scope Precision and False Conflicts

Tracking an exact read predicate can be costly. A query may filter across multiple columns, joins, expressions, or complex predicates. The system may use an approximate scope to reduce marker storage overhead.

For example, a query only cares about `customer_id = 42`, yet the system may protect an entire index page containing customers `42`, `43`, and `44`. A transaction writing customer `43`'s row could be flagged as conflicting even though it does not affect `T1`'s query result.

This is a false conflict (*false positive*): the system conservatively flags a potential dependency even when no true logical conflict exists. False conflicts can force transactions to wait or abort, reducing concurrency while still preserving correctness.

Several factors affect tracking precision and cost:

- Whether indexes support mapping query conditions cleanly into key ranges.
- Whether lock scope is a row, index key, range, page, or whole table.
- Whether queries use expressions, joins, or predicates that do not map cleanly onto indexes.
- Whether the system escalates fine-grained markers to coarser scopes as marker counts grow.
- How long transactions live and how long dependency metadata must be retained.

Do not try to eliminate every false conflict by narrowing scope at all costs. The goal is balancing tracking overhead, concurrency, and serializable guarantees.

## 10. Choosing a Mechanism by Business Requirement

| Requirement | Potentially Suitable Mechanism | What to Consider |
|---|---|---|
| Prevent other transactions from inserting into a key range | Range lock or index-range lock | Depends on indexes and DBMS lock scopes |
| Protect a logical condition spanning multiple rows | Predicate lock or predicate-tracking mechanism | Predicates can be complex and tracking scopes wide |
| Allow snapshot reads and detect conflicts at commit | Optimistic validation or SSI | May abort transactions; application must retry safely |
| Protect a business rule expressible as a constraint | `UNIQUE`, `CHECK`, foreign key, or appropriate data model | Constraints only enforce the rule they actually express |
| Simplify coordination through a shared resource | Coordinator row or parent row lock | All relevant write paths must follow the same locking convention |

There is no single choice suited for every query. Identify the business invariant first, then choose a mechanism protecting the read predicate and dataset on which that invariant depends.

## 11. Investigating Predicate Conflicts in Practice

When a transaction aborts due to serialization or an inconsistent business outcome appears, trace both read queries and related write operations:

1. Record the query, filter conditions, parameters, and set of primary keys returned.
2. Identify rows that did not appear yet could satisfy the condition if inserted or updated.
3. Find concurrent transactions that executed `INSERT`, `DELETE`, or `UPDATE` on rows in that scope.
4. Check commit timestamps and determine whether the reading transaction observed the new version.
5. Examine read-write dependencies across transactions and whether they form a cycle or dangerous structure.
6. Identify whether the DBMS uses range locks, predicate locks, commit-time validation, or SSI.
7. If a transaction aborts, check serialization/deadlock error codes and ensure the application retries the entire transaction unit when appropriate.

A query returning the same row count on two reads does not prove no predicate conflict occurred. One row could disappear simultaneously as another appears, keeping the count identical while changing the set of primary keys. Therefore, when investigating, compare the list of primary keys or relevant attributes, not just `COUNT(*)`.

## 12. Takeaways

- A row read set describes rows actually returned by a query; a read predicate also describes rows that could match the query in the future.
- `INSERT`, `DELETE`, and `UPDATE` can all change membership in the set of rows satisfying a predicate.
- Predicate tracking detects phantoms and read-write dependencies that tracking only read rows can miss.
- Range/predicate locks can protect conditions by blocking or recording writes affecting the scope.
- SSI and optimistic validation track dependencies and may abort transactions when a schedule risks becoming non-serializable.
- Snapshot isolation does not automatically prevent write skew; protect read predicates and business invariants at serializable level or via equivalent mechanisms.
- Broad tracking scopes can create false conflicts, reducing concurrency while preserving safety.

When analyzing a transaction, ask: **Beyond the rows already read, what condition does the transaction rely on to define its result set, and can another transaction write in a way that alters that condition or set membership?**
