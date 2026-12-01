# Phantom Read: The Set of Qualifying Rows Changes

When a transaction queries data using a condition, the query result is a set of rows satisfying that condition. If the transaction re-runs the same query while still open and receives a different set of rows because another transaction committed changes, that phenomenon can be a **phantom read**.

For example, transaction `T1` queries pending orders with an amount of 100 or more and receives three rows. While `T1` has not finished, transaction `T2` inserts a qualifying order and commits. When `T1` runs the query again, it receives four rows. The new row appears in the result like a "phantom", hence the phenomenon is called a phantom read.

Phantom read is a concurrency anomaly involving **the set of rows matching a query predicate**. It differs from an already-read row changing its value, and it also differs from reading an uncommitted change.

## 1. How Does a Phantom Read Occur?

A transaction can execute multiple queries within the same unit of work. Suppose the `orders` table contains orders and a transaction needs to count pending orders with an amount of at least 100.

The following sequence illustrates a phantom read:

| Time | Transaction T1 | Transaction T2 | T1's Query Result |
|---|---|---|---|
| 1 | Begin transaction | | |
| 2 | Query `PENDING` orders with `amount >= 100` | | Receives rows 1001, 1003, 1005 |
| 3 | Still open | Begin transaction | |
| 4 | Has not re-queried | Insert order 1008 with status `PENDING`, amount 150 | |
| 5 | Has not re-queried | `COMMIT` | Row 1008 becomes confirmed data |
| 6 | Re-run exact query from time 2 | Finished | Receives rows 1001, 1003, 1005, 1008 |

The two queries use the same condition yet return two different sets of rows. Row 1008 is a phantom for `T1`'s second read.

Phantom reads do not only occur when a transaction `INSERT`s new rows. A row that originally did not satisfy the condition can be updated by another transaction so that it starts satisfying the condition. Conversely, a row can disappear from the result because it was deleted or updated to no longer satisfy the condition. The common factor is that the set of rows matching the query predicate changed between reads.

## 2. SQL Illustration with Two Sessions

Suppose the `orders` table already exists and has several qualifying rows to query. We use status and order amount predicates to make the result set easy to observe.

**Session A — reading transaction:**

```sql
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
BEGIN;

-- First read
SELECT order_id, amount
FROM orders
WHERE status = 'PENDING'
  AND amount >= 100
ORDER BY order_id;

-- Pause so Session B can execute INSERT and COMMIT.

-- Second read: same query and same condition
SELECT order_id, amount
FROM orders
WHERE status = 'PENDING'
  AND amount >= 100
ORDER BY order_id;

COMMIT;
```

**Session B — writing transaction:**

```sql
BEGIN;

INSERT INTO orders (order_id, amount, status)
VALUES (1008, 150, 'PENDING');

COMMIT;
```

Perform the first read in Session A, then run the entire transaction in Session B. Once Session B has committed, run the second read in Session A. Under typical `READ COMMITTED` behavior, the second query can see order 1008 because each read statement fetches data committed as of the time that statement executes.

If the two reads in Session A return the same set of rows—for instance, if no other transaction modified qualifying data—then that specific execution schedule does not exhibit a phantom read. Merely running the same SQL statement twice in one transaction is not enough to conclude a phantom read occurred; there must be a concurrent committed change altering the result set.

The `SET TRANSACTION ISOLATION LEVEL` command and transaction start syntax may vary across DBMSs. Use the syntax corresponding to the database you are practicing on.

## 3. Why Can Phantom Reads Cause Business Logic Bugs?

### 3.1. Counts Change Between Two Checks

Suppose `T1` checks the number of pending orders before deciding whether to open another processing batch. The first read returns 3. After `T2` inserts and commits a qualifying order, the second read returns 4. If the business logic requires a stable dataset throughout processing, this change can make `T1`'s decision inconsistent.

### 3.2. Check-Then-Act Logic Can Become Skewed

A workflow may query matching records, compute a sum or check a limit, and then perform the next action. If another transaction inserts a matching record after the check step, the actual total or count may differ from the data the first transaction used to make its decision.

For example, a system checks the number of reserved seats in a room before confirming an additional booking. If two transactions both inspect the same set of available seats and each inserts a booking, merely reading and checking without an invariant-protection mechanism can lead to overcapacity. This is a broader transaction coordination issue; phantom reads are one sign that the queried dataset can change concurrently.

### 3.3. Reports Within the Same Transaction Can Be Inconsistent

A report consisting of multiple queries with related conditions may pull data from different points in time. If another transaction commits new rows or updates rows causing them to enter or leave the predicate set, different parts of the report may reflect different datasets.

## 4. Distinguishing Phantom Reads from Other Concurrency Anomalies

These phenomena all appear in multi-transaction environments, but you need to observe the exact kind of data change to distinguish them.

| Phenomenon | What Happens | Identifying Signs |
|---|---|---|
| **Dirty read** | A transaction reads an uncommitted change made by another transaction | The read value may be discarded if the writing transaction rolls back |
| **Non-repeatable read** | A transaction reads the same row multiple times and receives different column values because another transaction committed an update to that row | The same row is still identified, but the row's values change between reads |
| **Phantom read** | A transaction re-runs a conditional query and receives a different set of rows because another transaction committed changes to qualifying rows | New rows appear, rows disappear, or rows move into/out of the result set |
| **Lost update** | Transactions update based on the same stale data, and one write loses the result of another write | An update is not reflected in the final data |

For example, if `T2` updates the `amount` of an existing order from 80 to 150 and commits, that row begins satisfying `amount >= 100`. When `T1` re-runs the query, this row appears in the result. This is a predicate-based result set change, even though no new row was inserted. If `T1` only queried a single fixed `order_id` directly and saw `amount` change, the phenomenon aligns more closely with a non-repeatable read.

## 5. Transaction Isolation Levels and Phantom Read Possibility

Isolation levels define which concurrent changes a transaction can observe. According to the isolation levels in the SQL standard definition, phantom read possibility is summarized as follows:

| Isolation Level | Phantom Read per Standard Definition | Related Meaning |
|---|---|---|
| `READ UNCOMMITTED` | Can occur | This level may also allow dirty reads and non-repeatable reads |
| `READ COMMITTED` | Can occur | Each statement can see changes committed before that statement begins; two statements in the same transaction may see different sets of rows |
| `REPEATABLE READ` | Allowed by the SQL standard definition | Prevents dirty reads and non-repeatable reads, yet the SQL standard still permits the set of qualifying rows to change |
| `SERIALIZABLE` | Must not occur | Execution results must be equivalent to a valid serial execution order of the transactions |

Do not infer a DBMS's behavior solely from the isolation level name. Some DBMSs implement `REPEATABLE READ` more strongly than the standard minimum—for instance, holding a consistent data snapshot for the transaction and therefore not exhibiting phantom reads in the manner described above. Some DBMSs use range locks or predicate locks to prevent other transactions from inserting or modifying rows into the protected set. Specific mechanisms and guarantees depend on the DBMS, version, and query type.

Therefore, when you need to know whether a specific isolation level prevents phantom reads, check the documentation of the DBMS in use and verify with an execution schedule in that environment.

## 6. How to Prevent and Control Phantom Reads

### 6.1. Use `SERIALIZABLE` When Results Equivalent to Serial Execution Are Required

`SERIALIZABLE` is the direct choice when business rules require concurrent transactions to produce results equivalent to a serial execution order. The DBMS may use locking or conflict detection mechanisms to enforce this condition. Depending on the implementation, a transaction may have to wait or be aborted with a serialization error; the application needs an appropriate retry strategy.

Do not add infinite retries. Limit the retry count, only retry errors identified by the DBMS as retryable, and ensure the retried operation is safe.

### 6.2. Protect Query Ranges with Predicate Locks or Range Locks

A lock on each existing row does not necessarily protect rows that do not yet exist but could be inserted to satisfy the condition. To protect a value range or query predicate, the DBMS can use range locks, predicate locks, or an equivalent mechanism.

For example, if a transaction needs to keep the set of orders with `status = 'PENDING'` and `amount >= 100` stable, the protection mechanism must account for the possibility of another transaction inserting or updating a row so it starts matching the condition. Syntax and locking scope depend on the DBMS; do not assume `SELECT ... FOR UPDATE` on existing rows always prevents a new qualifying row from appearing.

### 6.3. Lock a Coordinator Row When the Business Logic Has a Clear Synchronization Point

In some designs, transactions can lock a shared coordinator row or parent row before checking and modifying child data. This approach forces related transactions to serialize through the same lock point. It is only correct if every write path that can affect the business condition follows that locking convention.

For example, when managing capacity for an event, the system can lock the event row before counting existing bookings and inserting a new booking. If another code path inserts a booking without acquiring the event row lock, the invariant can still be broken.

### 6.4. Use Constraints to Protect Invariants Expressible in the Database

`UNIQUE` constraints, `CHECK` constraints, foreign keys, or a well-suited data model can prevent certain invalid states even under concurrent access. For example, a `UNIQUE` constraint on seat ID and event ID can prevent two bookings for the same seat in the same event.

Constraints protect the invariants they express; they do not automatically replace the isolation level needed for aggregate queries or predicates over a set of rows. Clearly identify the business rules and choose corresponding protection mechanisms.

### 6.5. Choose an Appropriate Consistent Read Mechanism for Reports

If multiple queries of a report must see the same data state, choose a snapshot mechanism or isolation level that provides a consistent snapshot at the required scope. Distinguish a consistent snapshot within one transaction from serializability guarantees: a stable snapshot can prevent the result set from changing between reads, but it does not necessarily eliminate all concurrent write anomalies.

## 7. How to Investigate When Suspecting a Phantom Read

When two queries within the same transaction return different row counts or sets of rows, check in sequence:

1. Confirm that both queries use the same filter conditions, data scope, and parameters.
2. Compare the list of primary keys from both result sets to find rows that appeared or disappeared.
3. Check whether other transactions `INSERT`ed, `DELETE`d, or `UPDATE`d rows in a way that could alter the filter predicate.
4. Cross-reference the commit timestamps of the writing transactions with the start timestamps of the two read statements.
5. Determine the actual isolation level and locking or snapshot mechanism applied by the DBMS.
6. Check whether the transaction relied on that result set to compute totals, check limits, or trigger any business changes.

A log showing that the number of returned rows changed is a clue for investigation, but not yet proof of a phantom read. You need to demonstrate that another transaction committed a change causing one or more rows to start or stop matching the query predicate between the two reads.

## 8. Key Takeaways

- A phantom read occurs when a transaction re-runs a conditional query and receives a different set of rows because another transaction committed changes to qualifying data.
- Changes can come from `INSERT`, `DELETE`, or `UPDATE` causing rows to move into or out of the result set.
- `READ COMMITTED` permits this phenomenon; the SQL standard definition also permits it under `REPEATABLE READ`.
- `SERIALIZABLE` prevents phantom reads under the standard isolation guarantee, though it may cause transactions to wait or require retries.
- Locking individual existing rows does not necessarily protect new rows that may appear; choose range locks, predicate locks, a synchronization point, or constraints suited to the business invariant.

When analyzing a concurrent execution schedule, focus on the question: **Between two executions of the same query, did any transaction commit a change causing a row to start or stop satisfying the filter predicate?**
