# Isolation: Observing Data When Transactions Run Concurrently

In a real-world system, many requests may read and modify data at the same time: two people booking the last ticket, one person withdrawing money while another checks the balance, or two staff members modifying an on-call schedule simultaneously. The database must decide **which version of data each transaction is allowed to see** and what happens when transactions act on that data concurrently.

This is the domain of **Isolation**, the **I** in ACID. Isolation does not mean the database is forced to run one transaction at a time. It describes the visibility and interaction guarantees among transactions that execute interleaved or in parallel.

After this lesson, you should be able to distinguish *uncommitted* from *committed* data, recognize read/write anomalies, explain common isolation levels, and choose how to protect business invariants when multiple transactions run concurrently.

## 1. What Does a Transaction See?

Suppose we have an inventory table:

```sql
CREATE TABLE inventory (
    sku TEXT PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);

INSERT INTO inventory (sku, quantity)
VALUES ('BOOK-01', 10);
```

Two independent database connections create two transactions:

- **T1** (buyer A) is checking and updating the book quantity.
- **T2** (buyer B) is reading or updating the same record.

T1 may start first, T2 executes in between, and then T2 finishes before T1. This interleaved execution is called *interleaving*. The result T2 reads can vary depending on the timing of the query and the isolation level.

An illustrative execution schedule:

```text
Time            T1 (Connection A)              T2 (Connection B)
    |           BEGIN
    |           UPDATE quantity = 9
    |                                          BEGIN
    |                                          SELECT quantity = ?
    |           COMMIT
    |                                          SELECT quantity = ?
    v                                          COMMIT
```

The question here is not just "what is the final value?" but also:

1. Is T2 allowed to read `9` while T1 has **not yet** committed?
2. If T2 read `10` before T1 committed, can a subsequent read within the **same** transaction T2 see `9`?
3. If two transactions both read `10` and both want to decrement by one unit, how do we prevent one purchase from being lost?

Normally, a transaction sees changes made **by itself**, even before commit. Whether it sees changes made **by other transactions** is a matter of isolation. `COMMIT` publishes changes as confirmed results; `ROLLBACK` discards that transaction's unconfirmed changes.

### Serial Schedules and Serializability

If T1 finishes completely before T2 starts, we have a **serial schedule**. Databases typically allow them to run concurrently to increase throughput. The strongest isolation level, **Serializable**, requires the effect of committed transactions to be equivalent to some valid serial execution order. This does not mean every transaction is locked into running one by one; the DBMS may allow concurrent execution and then block, detect conflicts, or abort a transaction to preserve correctness.

## 2. Read Anomalies

The examples below use T1 and T2 on two separate connections. They illustrate behaviors that can occur at certain isolation levels, **not claims that every DBMS permits each anomaly**.

### 2.1. Dirty Read — Reading Uncommitted Data

```text
Initial value: quantity = 10

T1: BEGIN
T1: UPDATE inventory SET quantity = 9 WHERE sku = 'BOOK-01'
T2: BEGIN
T2: SELECT quantity ...       -> 9 (T1's uncommitted value)
T1: ROLLBACK                  -> value reverts to 10
T2: decides to continue selling based on the 9 it read
```

T2 observed a state that **never became committed data**. If the application acts on it, the outcome can be wrong even though T1 rolled back. This is a *dirty read*.

Dirty reads are associated with `READ UNCOMMITTED` in the traditional SQL model. PostgreSQL specifically **does not allow dirty reads**: it treats `READ UNCOMMITTED` equivalently to `READ COMMITTED`.

### 2.2. Non-Repeatable Read — Same Row, Different Values on Two Reads

```text
Initial value: quantity = 10

T1: BEGIN
T1: SELECT quantity ...       -> 10
T2: BEGIN
T2: UPDATE quantity = 8
T2: COMMIT
T1: SELECT quantity ...       -> 8
T1: COMMIT
```

Within the same T1, the same query against the same record returns two different values because T2 committed in between. This is a **non-repeatable read**. It differs from a dirty read: both `10` and `8` were valid committed data at their respective points in time.

Not every system considers this a bug. For example, a monitoring dashboard that wants the latest data on every query may accept that behavior; a business calculation that depends on a stable dataset usually does not.

### 2.3. Phantom Read — The Set of Matching Rows Changes

```text
Initially there are 3 products with quantity > 0.

T1: BEGIN
T1: SELECT COUNT(*) FROM inventory WHERE quantity > 0; -> 3
T2: BEGIN
T2: INSERT a new product with quantity = 5
T2: COMMIT
T1: SELECT COUNT(*) FROM inventory WHERE quantity > 0; -> 4
```

Here, T1 did not necessarily re-read an old modified record. **A new row appeared in the result set matching the query condition**. This is a *phantom read*. Similarly, rows being deleted or modified to match/unmatch the filter can alter the result set.

Phantoms matter for rules such as "each room can have at most N bookings," "time intervals must not overlap," or "the total matching records must not exceed a quota." Locking only known existing rows may not protect a condition that applies to a set of rows, including rows that could be inserted later.

### 2.4. Read Skew — Combining Data from Two Points in Time

Suppose two accounts A and B always have a combined balance of 1,000 during an internal transfer:

```text
Initial: A = 500, B = 500

T1: reads A = 500
T2: transfers 100 from A to B in a transaction, COMMIT
    -> A = 400, B = 600
T1: reads B = 600
T1: sums the two results = 1,100
```

If T1's two reads fetch data from two different points in time, T1 can observe a **combination that never existed as a complete committed state**. A consistent transaction-wide snapshot prevents this form of read skew. If A and B are read in the *same SELECT statement* under statement-level snapshots, both values are usually taken from the same snapshot; the issue above occurs when separate statements use different snapshots.

## 3. Write Anomalies: Reading Only Committed Data Can Still Be Wrong

Avoiding dirty reads does **not** mean concurrent updates will be correct. The next two examples demonstrate two different types of business conflicts.

### 3.1. Lost Update — One Update Gets Overwritten

Suppose `quantity = 10`; the application reads the quantity into memory, subtracts `1`, and writes it back:

```text
T1: SELECT quantity -> 10
T2: SELECT quantity -> 10
T1: computes 10 - 1 = 9
T2: computes 10 - 1 = 9
T1: UPDATE inventory SET quantity = 9; COMMIT
T2: UPDATE inventory SET quantity = 9; COMMIT

Result: quantity = 9; two purchases happened, yet inventory only decreased by one.
```

That is a **lost update** in an application-side *read → calculate → write* pattern. Under PostgreSQL `READ COMMITTED`, assigning a pre-computed value like this can produce this result. Exact concurrent update behavior depends on the database, isolation level, and how SQL is written; PostgreSQL `REPEATABLE READ` may raise an update conflict error instead of letting both commit.

For a simple inventory decrement, let the database update atomically based on the current value:

```sql
UPDATE inventory
SET quantity = quantity - 1
WHERE sku = 'BOOK-01' AND quantity > 0
RETURNING quantity;
```

In PostgreSQL, this statement locks the updated row. When there is a concurrent transaction, it may wait and then re-evaluate the condition against the appropriate version before updating. **No row returned** means the product was not found or inventory is insufficient, and the application must handle that explicitly. This is an example of an atomic update, **not** a universal solution for every invariant spanning multiple rows.

Another option is **optimistic locking** using a `version` column:

```sql
-- Assume the table has a version column and the application has read expected_version.
UPDATE inventory
SET quantity = quantity - 1,
    version = version + 1
WHERE sku = 'BOOK-01'
  AND version = :expected_version
  AND quantity > 0;
```

Only one transaction matching the old `version` can succeed. The other receives `0` updated rows and must reload the data / resolve the conflict, rather than silently overwriting the other transaction's outcome. `:expected_version` is an application parameter, not a PostgreSQL literal syntax.

### 3.2. Write Skew — Each Transaction Modifies a Different Row Yet Breaks a Shared Rule

A hospital requires **at least one doctor on call at all times**. The table has two doctors, A and B, both initially on call:

```sql
CREATE TABLE doctors (
    id TEXT PRIMARY KEY,
    on_call BOOLEAN NOT NULL
);

INSERT INTO doctors (id, on_call)
VALUES ('A', TRUE), ('B', TRUE);
```

T1 and T2 both work on the initial snapshot:

```text
                       T1                          T2
                 reads on-call count = 2     reads on-call count = 2
                 takes A off call            takes B off call
                 UPDATE A = false            UPDATE B = false
                 COMMIT                      COMMIT

Final result: A = false, B = false, no one is on call.
```

The two transactions **do not update the same row**, so row-level write locks may not produce a direct conflict. Each transaction makes a decision based on data the other transaction is also reading. This is **write skew**.

PostgreSQL `REPEATABLE READ` uses transaction-level snapshots and can still allow both transactions in this example to commit. PostgreSQL's `SERIALIZABLE` detects the required dependency cycle and aborts at least one transaction with a *serialization failure* when the interleaving cannot be equivalent to serial execution. The application must **retry the entire failed transaction**.

The rule "always keep one doctor on call" applies across **multiple rows**: an individual `CHECK (on_call IN (...))` on each row cannot properly express this invariant. It can be protected with `SERIALIZABLE` transactions, or by modeling a shared supervisor/lock row that is locked before making the decision and updating, along with appropriate constraints. Which approach fits best depends on workload, schema, and database.

## 4. The Four SQL Isolation Levels: What Does the Database Guarantee?

SQL defines four well-known isolation levels. The following table reflects the **minimum guarantees in the traditional classification model**, meaning that an anomaly being "possible" does not mean every database will definitely allow it to happen:

| Isolation Level | Dirty read | Non-repeatable read | Phantom read |
|---|---|---|---|
| `READ UNCOMMITTED` | Possible | Possible | Possible |
| `READ COMMITTED` | No | Possible | Possible |
| `REPEATABLE READ` | No | No | Possible under traditional classification |
| `SERIALIZABLE` | No | No | No |

**Do not infer all concurrency behavior from this table alone.** Lost updates, write skew, and complex dependency cycles are not fully captured by this three-anomaly table. In particular, PostgreSQL's `REPEATABLE READ` prevents phantom reads thanks to MVCC snapshots, yet **is still not equivalent to Serializable** because write skew can still occur.

### `READ UNCOMMITTED`

In theory, a transaction may see uncommitted changes from another transaction, risking decisions based on data that later rolls back. This is the weakest guarantee. Some DBMSs upgrade this level in practice; PostgreSQL treats this level as `READ COMMITTED`.

### `READ COMMITTED`

A normal read statement observes only committed data, but two read statements within the same transaction can observe two different committed states. This is PostgreSQL's default. It suits many CRUD operations, especially when business decisions do not require the entire transaction to have a fixed view and concurrent updates are properly guarded.

### `REPEATABLE READ`

Guarantees that re-reading a row will not change value due to committed updates from other transactions, per the traditional definition. In PostgreSQL, normal read queries in a transaction use a stable snapshot, so even the result set of conditional queries remains stable against changes from other transactions. However, transactions relying on the same old snapshot to modify **different rows** can still break shared rules, as shown in the on-call schedule example.

### `SERIALIZABLE`

The strongest level: **successfully committed** transactions must have an effect equivalent to some serial execution order. It is appropriate when correctness depends on relationships across multiple rows, pre-write condition checks, or invariants difficult to guard with single-row locks. Costs may include lock waiting, higher contention, or aborted transactions that need retries. You should not assume `SERIALIZABLE` means "no statement ever needs a retry."

## 5. Hands-On Observation Across Two PostgreSQL Connections

The following commands use **PostgreSQL** so the behavior is concrete, rather than assuming every database implements the four isolation levels identically. Run the table creation from section 1 first; then open two independent SQL sessions, **A** and **B**, each using its own connection. Set `quantity = 10` and commit before each scenario; end both transactions before resetting data.

### Experiment A: `READ COMMITTED` Reads Two Different Values

**Connection A:**

```sql
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;

SELECT quantity FROM inventory WHERE sku = 'BOOK-01';
-- 10
```

Keep A's transaction open. **Connection B:**

```sql
BEGIN;

UPDATE inventory
SET quantity = 8
WHERE sku = 'BOOK-01';

COMMIT;
```

Back to **Connection A:**

```sql
SELECT quantity FROM inventory WHERE sku = 'BOOK-01';
-- 8

COMMIT;
```

T1/A did not see B's uncommitted change; the second read sees `8` because B committed. The two `SELECT` statements may use two different snapshots. This is a non-repeatable read.

### Experiment B: `REPEATABLE READ` Maintains a Stable View

Reset `quantity` to `10`, then on **Connection A**:

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;

SELECT quantity FROM inventory WHERE sku = 'BOOK-01';
-- 10
```

On **Connection B**:

```sql
BEGIN;

UPDATE inventory
SET quantity = 8
WHERE sku = 'BOOK-01';

COMMIT;
```

Back to **Connection A**:

```sql
SELECT quantity FROM inventory WHERE sku = 'BOOK-01';
-- Still 10 in A's snapshot

COMMIT;
```

If a new transaction starts afterward, it can read `8`. That A sees `10` does not mean B failed to commit; A is reading from a snapshot established before B committed. In PostgreSQL `REPEATABLE READ`, the snapshot is normally established when the transaction's first query or data-modifying statement executes, **not immediately at the moment `BEGIN` is sent**.

### Experiment C: Phantom Under `READ COMMITTED`

On **A**:

```sql
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;

SELECT COUNT(*) FROM inventory WHERE quantity > 0;
-- Suppose the result is 1
```

On **B**:

```sql
BEGIN;
INSERT INTO inventory (sku, quantity) VALUES ('PEN-01', 5);
COMMIT;
```

On **A**:

```sql
SELECT COUNT(*) FROM inventory WHERE quantity > 0;
-- Now it may be 2

COMMIT;
```

The `PEN-01` row is a *phantom* with respect to A's conditional query. If you switch A to PostgreSQL `REPEATABLE READ` and run the first `COUNT` before B commits, A's subsequent `COUNT` continues to see the row set from its earlier snapshot. Use a different SKU or delete `PEN-01` between runs to avoid duplicate primary key errors.

## 6. How Does the Database Implement Isolation?

### MVCC — Multi-Version Concurrency Control

Many databases, including PostgreSQL, retain multiple logical versions of a row so each transaction reads the version matching its **snapshot**. A new update can create a new version; older transactions continue reading the version eligible for their older snapshot.

```text
Row BOOK-01:

  version V1: quantity = 10     (previously committed)
                        |
                        +-- T1 establishes snapshot seeing V1
                        |
  version V2: quantity = 8      (T2 updates and commits)
                        |
                        +-- T3, starting later, can see V2

T1 under REPEATABLE READ continues to see V1 in its snapshot.
```

MVCC allows many read operations to proceed without always locking and blocking writes. However, **MVCC does not mean zero locks**: transactions can still wait on each other when updating the same row, acquiring explicit locks, enforcing constraints, and in other situations. A stable snapshot also does not eliminate cross-row write skew on its own.

Snapshot scope varies by isolation level and DBMS:

| View Model | Practical Meaning |
|---|---|
| Statement-level snapshot | Two `SELECT` statements in the same transaction may see different commits. Example: regular reads in PostgreSQL `READ COMMITTED`. |
| Transaction-level snapshot | Multiple `SELECT` statements see one established consistent snapshot. Example: PostgreSQL `REPEATABLE READ`. |
| Serializable | Beyond consistent read results, must ensure successful transactions do not form non-serializable execution schedules. PostgreSQL uses dependency detection and may raise serialization errors. |

Within the same transaction, changes made by **that transaction itself** remain visible even if they occur after the read snapshot was established. Therefore, a "fixed snapshot" should be understood as the view of **other transactions'** data, not a ban on seeing one's own writes.

### Pessimistic Locking — Blocking Competing Modifications When Needed

When business logic must read state and then decide to update a row, you can lock that row before making the decision:

```sql
BEGIN;

SELECT quantity
FROM inventory
WHERE sku = 'BOOK-01'
FOR UPDATE;

-- Check the quantity and perform the update in the same transaction.
UPDATE inventory
SET quantity = quantity - 1
WHERE sku = 'BOOK-01' AND quantity > 0;

COMMIT;
```

PostgreSQL's `SELECT ... FOR UPDATE` places a lock on the selected row. A competing transaction attempting to lock or modify that row may have to wait until the current transaction commits or rolls back. Locking protects a sequence of operations depending on the same row, but incurs wait overhead and carries deadlock risk if transactions acquire multiple locks in different orders.

For conditions involving an entire set of rows (e.g., someone on call, number of bookings in a time range), locking only a few existing rows **may be insufficient** to prevent new rows or updates to other rows from breaking the condition. In such cases, you need schema constraints, a shared row acting as a synchronization point, model-appropriate locking, or `SERIALIZABLE`.

### Optimistic Locking — Detecting Changes and Retrying

Instead of holding locks throughout processing, the application reads the data along with its `version`, computes, and writes only if `version` has not changed. If `UPDATE ... WHERE version = ...` affects `0` rows, the application knows another transaction modified it first and handles the conflict. This approach generally fits when conflicts are rare; when a single row faces heavy contention, frequent retries can increase load.

## 7. Choosing an Isolation Level Based on Business Invariants

No single isolation level is optimal for all operations. First write down explicitly **what must remain true after every committed transaction**; then examine which rows the transaction reads and modifies, and how they might conflict.

| Situation | Primary Risk | Potential Protection Strategy |
|---|---|---|
| Displaying the latest news list | Each query sees newer data | `READ COMMITTED` is usually sufficient if no cross-statement snapshot is needed. |
| Decrementing inventory for a single SKU | Lost update, overselling | Conditional atomic update; verify affected row count. Can add locks or `version`. |
| Checking then creating a unique username | Both transactions see "does not exist" | `UNIQUE` constraint is the final line of defense; handle duplicate key errors. |
| Reading multiple tables for a consistent report | Read skew, non-repeatable read | Consistent transaction-level snapshot, e.g., PostgreSQL `REPEATABLE READ`, when appropriate. |
| Maintaining a condition across multiple rows | Write skew, phantom, serialization anomaly | `SERIALIZABLE`, strong schema constraints, or a carefully designed shared locking protocol. |
| Transferring money between two accounts | Updating only one side, balance race | Debit/credit within the same transaction, balance check, and concurrent write control; roll back if any step fails. |

Several important defensive rules:

1. **Prefer database-level constraints** for conditions the database can express: `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `CHECK`, along with DBMS-specific constraint mechanisms. Two requests both checking before `INSERT` cannot replace `UNIQUE`.
2. **Keep transactions short.** Do not open a transaction and wait indefinitely for user input or a slow external API; it extends snapshot/lock lifetimes and increases contention.
3. **Keep related checks and updates in the same transaction.** If you check balance in one transaction and debit in another, each individual transaction's isolation level cannot protect the gap in between.
4. **Prepare controlled retries** for retryable errors, especially PostgreSQL's `SQLSTATE 40001` (serialization failure) and, where appropriate, `40P01` (deadlock detected). After a transaction fails, roll back and re-run the **entire read → decide → write logic** with fresh data. Do not just repeat the last SQL statement.
5. **Design idempotency for external side effects.** If a transaction sends an email, calls a payment gateway, or emits an event before committing, retries can cause duplicate effects. Structure event publishing post-commit or use a *transactional outbox* / idempotency key where appropriate.
6. **Measure actual contention.** Monitor lock wait times, deadlocks, retry counts, and long-running transactions to decide whether to adjust the isolation level, lock ordering, or data model.

### In Java/Spring Applications

Spring can declare the isolation level on framework-managed transactions:

```java
@Transactional(isolation = Isolation.SERIALIZABLE)
public void updateOnCallSchedule(...) {
    // Read current state, validate rules, and update within the transaction.
}
```

This requires both the transaction manager and the database to support the chosen level. Values like `Isolation.DEFAULT` rely on the database's default configuration. The annotation only sets the boundary and isolation level for the Spring-managed transaction; **it does not create a retry mechanism or replace data constraints**. If implementing retries, ensure each attempt genuinely starts a new transaction (for instance, orchestrating retries outside the transactional method) and does not produce unintended duplicate external side effects.

## 8. How to Reason About a Concurrency Problem

When analyzing a business flow with multiple concurrent requests, follow these steps:

1. **Identify invariants:** After every `COMMIT`, what must always hold? For example, `quantity >= 0` and each successful order must decrement inventory exactly once.
2. **Trace interleaved schedules:** What does T1 read? What does T2 read? Which transaction writes which row? When does each commit/roll back?
3. **Question visibility:** Can T1 see uncommitted changes? Do two reads share the same snapshot? Does reading from a snapshot mask a competing update from T2?
4. **Spot conflicts:** Are two transactions writing to the same row, or writing to different rows while reading shared state? Can new rows slip into a query predicate?
5. **Choose protection mechanisms:** DB constraints, atomic updates, locks, `version`, or `SERIALIZABLE`. Check how your specific database implements them and which errors must be handled.
6. **Account for failed transactions:** A transaction that rolls back or aborts due to conflict must either return a clear outcome or be retried in full without causing duplicate actions.

### Self-Reasoning Exercises

**Exercise 1.** Two browser tabs of the same user both read `quantity = 1`, both display "in stock," and both submit a purchase. Why is checking at the `SELECT` step not enough? Write an atomic `UPDATE` statement that only decrements inventory when stock remains, and explain how to tell which order failed.

**Exercise 2.** T1 reads a total amount from two tables using two `SELECT` statements; T2 updates both tables and commits between the two reads. T1 did not read uncommitted data, yet the total is still wrong. How does this phenomenon relate to data visibility? How does a transaction-level snapshot help?

**Exercise 3.** In the two-doctor on-call example, why did each transaction see "two doctors on call" yet the outcome after both commits violated the rule? Why is upgrading from `READ COMMITTED` to PostgreSQL `REPEATABLE READ` still not a guaranteed fix? What additional handling does `SERIALIZABLE` require from the application?

**Exercise 4.** An API retries a `SERIALIZABLE` transaction after `SQLSTATE 40001`, but inside the transaction it had already called a payment gateway successfully. Explain the risk and propose a mechanism to prevent charging twice.

## Conclusion

Isolation answers the question of **what data a transaction can observe while other transactions are running** and which combined outcomes are allowed to commit. `READ COMMITTED` prevents reading uncommitted data while allowing a transaction to see different commits across statements. Transaction-level snapshots maintain a stable view but do not by themselves eliminate all write anomalies, especially write skew. `SERIALIZABLE` provides serial-execution equivalence for successful transactions, while requiring conflict handling and retries.

Proper transaction design always begins with business invariants, and only then selects the isolation level and specific database mechanisms. Understanding clearly **which version is being read**, **what is being locked**, and **what to do when a transaction fails** is the foundation for building systems that behave correctly under concurrent load.
