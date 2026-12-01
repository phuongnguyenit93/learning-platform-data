# Non-Repeatable Read: Same Row, Different Values

Within a transaction, an application may read the same record multiple times to check its state, perform calculations, or display information. If another transaction updates and commits that record between the two reads, the first transaction can receive two different values even though it queries the same row with the same condition. This phenomenon is called a **non-repeatable read**.

For example, transaction T1 reads account A's balance as 1,000,000 VND. While T1 is still open, T2 adds 200,000 VND and commits. When T1 reads account A again, it receives 1,200,000 VND. The same transaction reads the same row twice, yet the results differ.

This is a concurrency anomaly related to **how transactions observe committed changes**. It commonly appears at the `READ COMMITTED` level in DBMSs that use per-statement snapshots, such as PostgreSQL. Higher isolation levels can maintain a more stable view or use locks to prevent changes from intervening between two reads.

## 1. Definition of Non-Repeatable Read

An execution schedule has a non-repeatable read when:

1. Transaction T1 reads row X and receives value v1.
2. Transaction T2 updates the same row X and commits the new value v2.
3. T1 reads the same row X again using an equivalent query.
4. T1 receives v2, which differs from v1.

```text
Time ---------------------------------------------------->

T1: BEGIN
    R1(X) = v1
                  |
T2:              BEGIN
                  W2(X) = v2
                  COMMIT
    R1(X) = v2
    COMMIT

                 v1 != v2
                 ^
                 |
        Non-repeatable read
```

The crucial point is that T2 **committed** before T1's second read. Therefore, this is not a dirty read. T1 sees a committed value, but that value differs from the one T1 itself read earlier.

In short: the same query reading the same row within the same transaction can produce different results because another transaction committed a change between the two reads.

## 2. Example: Account Balance Changes Between Two Reads

Suppose the accounts table has the following data:

| id | owner | balance |
|---|---|---:|
| A101 | An | 1,000,000 |
| B202 | Binh | 2,000,000 |

T1 is generating a balance report for An's account. T2 receives a deposit and updates account A101.

| Step | Transaction T1 — report | Transaction T2 — update | Value Observed by T1 |
|---:|---|---|---|
| 1 | Begin transaction | | |
| 2 | Read A101.balance | | 1,000,000 |
| 3 | | Begin transaction | |
| 4 | | Add 200,000 to A101.balance | |
| 5 | | Commit | |
| 6 | Re-read A101.balance | | 1,200,000 |
| 7 | Commit | | |

Operation schedule:

```text
R1(A101)
    W2(A101)
    C2
R1(A101)
C1
```

T1 reads the same row A101 at step 2 and step 6, with the same filter condition and inside the same transaction, yet receives different balances. That is a non-repeatable read.

### SQL Illustration

Assume the DBMS supports two independent sessions/connections. First session:

```sql
BEGIN;

SELECT id, owner, balance
FROM accounts
WHERE id = 'A101';
-- Result 1: balance = 1000000

-- Do not COMMIT this transaction yet.
-- Meanwhile, the second session updates and commits.

SELECT id, owner, balance
FROM accounts
WHERE id = 'A101';
-- Under READ COMMITTED, the result can be 1200000.

COMMIT;
```

Second session:

```sql
BEGIN;

UPDATE accounts
SET balance = balance + 200000
WHERE id = 'A101';

COMMIT;
```

The sequence must be: Session 1's first `SELECT` completes, Session 2 updates and commits, and then Session 1 executes its second `SELECT`. If Session 2 has not committed, Session 1's result is not called a non-repeatable read; if Session 2 commits after the second read, it does not produce this anomaly in the schedule above either.

In PostgreSQL's `READ COMMITTED`, each statement starts with a new snapshot. Therefore, the second `SELECT` can see changes committed after the first statement's snapshot. Locking and snapshot behaviors differ across DBMSs; apply the exact semantics of the DBMS you are using.

## 3. Why Can This Phenomenon Break Application Logic?

Not every read returning a new value is a business bug. A dashboard displaying a continuously updated balance may accept fresh data on a subsequent load. The problem arises when the application assumes that data read at the start of a transaction will remain unchanged throughout a calculation or decision.

### Example: Calculating an Invoice Based on Product Price

T1 reads a product price as 100,000 VND. An admin transaction changes the price to 120,000 VND and commits. If T1 reads the same row again to write the price onto the invoice, it might use the new price even though earlier calculation steps used the old price.

```text
T1 — invoice creation            T2 — price administration
----------------                 ----------------
BEGIN
SELECT price = 100000
                                 BEGIN
                                 UPDATE product SET price = 120000
                                 COMMIT
SELECT price = 120000
Calculate invoice
COMMIT
```

The application can fall into unintended logic if some fields are calculated using the old price while a later step fetches the new price. A generally better design is to **capture the price at order creation time** and store it in the order line item, rather than re-reading the current catalog price to reconstruct an old invoice.

### Example: Checking Order Status

A background job reads an order in `PENDING` status, performs several validation steps, and reads it again to decide whether to proceed. Meanwhile, a staff member or another process changes the status to `CANCELLED` and commits. If the second read returns `CANCELLED`, the job must handle this change according to business rules; continuing based on the stale assumption can produce invalid side effects.

A conditional state transition can be used:

```sql
UPDATE orders
SET status = 'PROCESSING'
WHERE id = 501
  AND status = 'PENDING';
```

The application checks the number of updated rows. If zero rows were updated, the status has changed or the order no longer exists; the application needs to re-read and decide. Conditional writes protect a **specific state transition** at the point of writing. They do not by themselves create a stable snapshot for all queries in the transaction.

## 4. Distinguishing from Dirty Read and Phantom Read

Non-repeatable read is often studied alongside other read anomalies:

| Phenomenon | What Changes? | Has the Other Transaction Committed? |
|---|---|---|
| **Dirty read** | Reads a value written by another transaction that has not committed yet | No |
| **Non-repeatable read** | Re-reads the same row and gets a different value because the row was updated or deleted | Yes |
| **Phantom read** | Re-runs a conditional query and the set of matching rows changes | Usually yes |

### Dirty read

```text
T1: BEGIN
    W1(X) = 200
                     T2: BEGIN
                         R2(X) = 200  (T1 not yet committed)
                         COMMIT
T1: ROLLBACK
```

T2 reads T1's uncommitted value. T1 later rolls back, so T2 relied on a discarded value. This is a **dirty read**, differing from a non-repeatable read because the new value was not committed.

### Non-repeatable read

```text
T1: R1(X) = 100
                 T2: W2(X) = 200
                     COMMIT
    R1(X) = 200
```

T2's new value committed before the second read. Same row, different value.

### Phantom read

Suppose T1 queries all pending orders:

```sql
SELECT id, status
FROM orders
WHERE status = 'PENDING';
```

The first execution returns two rows. While T1 is still open, T2 inserts a new order with status PENDING and commits. T1 runs the same query again and receives three rows.

```text
T1: SELECT ... WHERE status='PENDING' -> {101, 102}
T2: INSERT order 103, status='PENDING'; COMMIT
T1: SELECT ... WHERE status='PENDING' -> {101, 102, 103}
```

This is a phantom read: the result set changes because a new row satisfies the condition. A typical non-repeatable read is re-reading **a specific row** and seeing different column values.

## 5. Non-Repeatable Read Across Isolation Levels

Isolation levels govern how much transactions are allowed to observe and affect one another. According to the SQL standard classification, we can summarize:

| Isolation level | Non-repeatable read |
|---|---|
| `READ UNCOMMITTED` | Can occur; the weakest level, also allows many other anomalies |
| `READ COMMITTED` | Can occur; each statement may observe a newer snapshot |
| `REPEATABLE READ` | Disallowed by standard definition; implementation depends on the DBMS |
| `SERIALIZABLE` | Successful transactions must have an effect equivalent to a serial schedule |

Do not apply this table while ignoring the specific DBMS:

- PostgreSQL executes `READ UNCOMMITTED` as `READ COMMITTED`; it does not allow dirty reads.
- PostgreSQL `READ COMMITTED` takes a snapshot at the start of each statement, so non-repeatable reads can appear between two `SELECT` statements.
- PostgreSQL `REPEATABLE READ` relies on a transaction-stable snapshot; normal read queries see the same view of data. Certain update conflicts can cause a transaction to fail.
- PostgreSQL `SERIALIZABLE` uses Serializable Snapshot Isolation (SSI) to detect dependencies that could form a non-serializable schedule. A transaction may be aborted with a serialization error; the application needs to retry the entire transaction.

Each DBMS has its own implementation of locking, MVCC, range/predicate protection, and serialization. Consult product documentation and verify on the actual configuration before concluding whether a schedule is permitted.

### READ COMMITTED: Each Statement May See a New Snapshot

```text
T1 BEGIN
  |
  +-- SELECT #1: snapshot S1, balance = 1000000
  |
T2 UPDATE balance = 1200000
T2 COMMIT
  |
  +-- SELECT #2 of T1: snapshot S2, balance = 1200000
  |
T1 COMMIT
```

T1's two statements use different snapshots. This allows `READ COMMITTED` to see newly committed data, but it does not promise to repeat the same result throughout the transaction.

### REPEATABLE READ: Maintaining a More Stable View

```text
T1 BEGIN -> acquires snapshot S
  |
  +-- SELECT #1: balance = 1000000
  |
T2 UPDATE balance = 1200000 -> COMMIT
  |
  +-- SELECT #2 of T1 still sees the version belonging to snapshot S
  |
T1 COMMIT
```

Depending on the DBMS and operation type, a reading transaction may continue to see the old value while another transaction has already committed a new value. This is a property of a stable snapshot; it does not mean T2's update is uncommitted.

In PostgreSQL, `REPEATABLE READ` prevents ordinary non-repeatable reads, yet **write skew** can still occur; it is not completely equivalent to `SERIALIZABLE`.

### SERIALIZABLE: Results Equivalent to a Serial Order

At the serializable level, the DBMS must ensure that successfully committed transactions have an effect equivalent to a valid serial schedule. Depending on the implementation, a transaction may wait on locks, continue running and have conflicts detected at commit, or be rolled back with a serialization error requiring the entire transaction to be re-run.

With PostgreSQL, a `SERIALIZABLE` transaction does not necessarily block immediately at the second `SELECT`. The SSI mechanism can let transactions proceed and then detect read/write dependencies that cannot be serialized, aborting one transaction. Do not describe serializable simply as "the DB locks every row until the end"; that is only one conservative implementation, not the sole definition.

## 6. Ways to Handle Non-Repeatable Reads

Not every screen or task requires the highest isolation. Determine whether the application requires a stable view throughout the transaction.

### 6.1. Choose an Appropriate Isolation Level

If a calculation requires reads of the same row to be consistent, you can choose `REPEATABLE READ` or `SERIALIZABLE` depending on broader invariants. Consider the DBMS, whether the transaction reads a single row or a predicate-based set of rows, the possibility of write skew, and how the application handles retries.

Changing the isolation level can increase wait times, memory used to retain MVCC versions, contention, or abort rates depending on the system and workload. Do not enable the highest level for every transaction without evaluating requirements.

### 6.2. Lock Rows When Update Control Is Needed

In DBMSs that support it, a transaction can lock the rows it needs:

```sql
BEGIN;

SELECT id, balance
FROM accounts
WHERE id = 'A101'
FOR UPDATE;

-- Check and perform business operations.
-- Other transactions wanting to update this row may have to wait
-- until the current transaction commits or rolls back.

COMMIT;
```

`FOR UPDATE` is a row lock intended for update operations; it typically holds the lock until the end of the transaction. Distinguish lock types and compatibility in the specific DBMS: another ordinary `SELECT` may still read an older version via MVCC, while write operations must wait. Thus, `FOR UPDATE` protects update flows well, but **does not mean all other read transactions are forced to wait**.

Lock only the rows that need protection, keep transactions short, and acquire locks in a consistent order to reduce deadlocks.

### 6.3. Control Updates with a Version Column (Optimistic Locking)

If the application needs to avoid overwriting someone else's changes, a version column can be added:

```sql
CREATE TABLE documents (
    id BIGINT PRIMARY KEY,
    content TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1
);
```

The application reads the version and then updates with the condition that the version has not changed:

```sql
UPDATE documents
SET content = 'New content',
    version = version + 1
WHERE id = 42
  AND version = 7;
```

If the number of updated rows is 0, the data has been changed or the row does not exist. The application reloads and decides whether to apply the change or notify the user. Optimistic locking detects concurrent updates on the checked row/version; it does not by itself guarantee that every `SELECT` in the transaction sees the same snapshot and does not replace isolation for multi-row invariants.

### 6.4. Capture Needed Data Once

For reports or workflows that need to use exact values from the start time, values can be captured and stored in business variables, an application snapshot, or a history table. However, saving one value into a variable does not automatically create a consistent snapshot for other data. If a consistent dataset is needed, an appropriate isolation/snapshot or versioning mechanism must be used.

Product price example: when creating an order, write `unit_price` into `order_items` according to the policy at purchase time. Later order reports use the captured price in the order rather than reading the current catalog price to reconstruct an old invoice.

```sql
INSERT INTO order_items
    (order_id, product_id, quantity, unit_price)
SELECT
    9001, id, 2, price
FROM products
WHERE id = 42;
```

Ensuring the price and item remain valid across the complete sales workflow also depends on business requirements and the surrounding transaction.

## 7. Non-Repeatable Read and Read Skew

Non-repeatable read focuses on **re-reading the same row** and receiving a different value. A related concept is **read skew**: a transaction reads multiple data items at different times, causing the observed combination of values to not correspond to a consistent state expected by the application.

Money transfer example:

- Initially A = 1,000, B = 500, total = 1,500.
- T1 reads A = 1,000.
- T2 transfers 100 from A to B and commits: A = 900, B = 600.
- T1 reads B = 600.
- T1 calculates total = 1,600.

T1 combines A's pre-transaction balance with B's post-transaction balance. This is read skew across two rows, not a simple example of repeatedly reading the same row. It shows that reads not using a consistent snapshot can break aggregate calculations.

If two reads of the same row produce two different values, that is a classic non-repeatable read. If multiple rows form an inconsistent combination, consider read skew and related snapshot anomalies.

## 8. Testing the Phenomenon with Two Transaction Sessions

This can be reproduced on a test DB using two SQL client connections. Assume initial data:

```sql
CREATE TABLE accounts (
    id TEXT PRIMARY KEY,
    balance NUMERIC NOT NULL
);

INSERT INTO accounts (id, balance)
VALUES ('A101', 1000000);
```

**Session A** — open a transaction at `READ COMMITTED`:

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT balance
FROM accounts
WHERE id = 'A101';
-- Observe value 1000000.
```

Keep this transaction open.

**Session B** — update and commit:

```sql
BEGIN;

UPDATE accounts
SET balance = balance + 200000
WHERE id = 'A101';

COMMIT;
```

**Back to Session A**:

```sql
SELECT balance
FROM accounts
WHERE id = 'A101';
-- In PostgreSQL READ COMMITTED: 1200000.

COMMIT;
```

The result demonstrates that transaction A read the same row twice with two different values. You can change Session A's isolation to `REPEATABLE READ` and run again to observe PostgreSQL's stable snapshot. Re-initialize or reset the balance between runs so inputs remain clear.

## 9. When to Accept and When to Prevent the Phenomenon?

| Business Case | Acceptable for Data to Change Mid-Transaction? | Reason |
|---|---|---|
| Dashboard displaying continuously updated info | Possible | Each load is a separate observation point |
| Generating an invoice needing fixed price at purchase | Usually should not re-read current price | Need to capture price and store it on the invoice |
| Reporting total balance across multiple accounts | Depends on requirements; usually needs consistent snapshot | Combining values from different times can skew the total |
| Order state transition | Needs conditional update control | Status may have changed; must check at write time |
| Processing credit limit or last available inventory | Needs strict protection | Decisions based on changing data can exceed limits |
| Profile page currently being edited | Usually uses version/conflict detection | Avoid overwriting someone else's edits |

When accepting changing data, make it clear that each read may reflect a different point in time. When a stable state is needed, select the appropriate isolation level, snapshot, or data strategy.

## 10. Common Misconceptions

**"Two different reads are always a non-repeatable read."** Not sufficient. It must be the same row within the same transaction, and the intervening change must come from another transaction that committed.

**"Non-repeatable read is reading uncommitted data."** That is a dirty read. With a non-repeatable read, the new value has already been committed.

**"Phantom read is also an old row changing its value."** A phantom read typically involves the set of rows matching a query condition changing; a non-repeatable read is the same row whose value changes.

**"READ COMMITTED keeps the same snapshot throughout the transaction."** Incorrect for PostgreSQL: each statement gets a snapshot as of the start of that statement.

**"REPEATABLE READ and SERIALIZABLE are the same."** No. PostgreSQL `REPEATABLE READ` provides a stable snapshot but can still exhibit write skew; `SERIALIZABLE` adds detection of dangerous dependencies to ensure serial-equivalent results.

**"Locking a row means all other reads are blocked."** Not necessarily. MVCC allows ordinary read queries to see a prior version while write operations must wait for the lock.

**"Adding a version column solves all read anomalies."** No. Version checks primarily detect concurrent updates on the checked row; they do not replace isolation when calculations depend on multiple rows.

## 11. How to Analyze a Schedule Containing a Non-Repeatable Read

When looking at a transaction schedule, proceed step by step:

1. Identify which transaction reads row X the first time and the value received.
2. Identify which transaction writes or deletes X, and check whether it committed.
3. Locate the initial transaction's second read: is it the same row and an equivalent query?
4. Compare the two values and construct the order of reads, writes, and commits.
5. Determine the isolation level and how the DBMS provides snapshots/locks to see if that schedule is permitted.
6. Determine whether the business logic needs a stable snapshot; select the appropriate isolation level, locking, version check, or data capture.

The key takeaway is that a non-repeatable read describes **a change observed within a transaction**: the same row is read twice yet yields two different values because another transaction committed an update between the two reads. Accurately distinguishing this phenomenon from dirty reads, phantom reads, and read skew helps design transactions that meet the business's exact consistency requirements.
