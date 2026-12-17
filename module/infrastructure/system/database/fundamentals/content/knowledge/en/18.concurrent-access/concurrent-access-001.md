# Interleaved Scenarios When Multiple Users Read and Write the Same Data

A store has exactly **one water purifier** left in stock. Two customers click the order button almost at the same time. Both applications read the remaining quantity as 1, both report that the order succeeded, and the system records two orders for the same item.

Another scenario happens at a bank: two transactions both read a balance of 1,000,000 VND. One transaction withdraws 200,000 VND, while the other withdraws 300,000 VND. If each transaction computes the new balance from the old value and overwrites it, the final result may reflect only one withdrawal.

These are examples of **concurrent access**: multiple sessions reading and writing related data over overlapping time intervals. Each individual SQL statement may be valid, yet **the interleaving order of operations** can corrupt data if the system lacks proper coordination mechanisms.

This lesson belongs to the **Concurrent Access** chapter of the `DATABASE_FUNDAMENTALS` module. We will analyze execution schedules across multiple transactions, identify common read/write anomalies, and explore how to protect data using transactions, locks, conditional updates, integrity constraints, and testing.

## 1. Learning Objectives

After this lesson, you can:

- Explain why multiple SQL statements that are correct when run individually can still produce wrong results when executed concurrently.
- Read an **execution schedule** and identify which transaction's operations interleaved.
- Recognize lost update, dirty read, non-repeatable read, phantom read, read skew, write skew, deadlock, and lock contention.
- Distinguish between serial execution, serializability, and transaction isolation levels.
- Use transactions, pessimistic locking, atomic conditional updates, optimistic locking, and unique constraints appropriately for each problem.
- Understand that different DBMSs have different MVCC, locking, and isolation level mechanisms.
- Design multi-session test cases and handle conflicts, rollbacks, and safe retries.

## 2. Why Does Operation Order Matter?

### 2.1. A Transaction Consists of Multiple Operations

A transaction is typically a group of operations that must be processed as a single unit. For example, transferring money between two accounts:

1. Read the source account balance.
2. Check whether the balance is sufficient.
3. Debit the source account.
4. Credit the destination account.
5. Record the transaction.
6. Commit to confirm.

If only one user operates at a time, the order seems simple. However, when two transactions run concurrently, the steps can interleave.

We denote:

- **T1, T2**: two independent transactions.
- **R(X)**: read data item X.
- **W(X)**: write data item X.
- **C1/C2**: commit transaction 1 or 2.
- **A1/A2**: abort/rollback transaction 1 or 2.

Example schedule:

```text
T1: R(balance) -------- W(balance) -------- C1
T2:       R(balance) -------- W(balance) -------- C2
```

Operations interleave over time. Knowing only which SQL statements each transaction contains is not enough; you need to know **which values a transaction reads, which values it writes, when it commits, and how the DBMS coordinates them**.

### 2.2. Serial Schedules and Interleaved Schedules

A serial schedule runs T1 completely before running T2, or vice versa:

```text
Serial schedule:
T1: R(X) -> W(X) -> COMMIT
T2:                         R(X) -> W(X) -> COMMIT
```

An interleaved schedule mixes the operations:

```text
Interleaved schedule:
T1: R(X) -------- W(X) ---------------- COMMIT
T2:       R(X) -------- W(X) ---- COMMIT
```

An interleaved schedule is **not automatically wrong**. A DBMS can allow multiple transactions to make progress concurrently while still guaranteeing results equivalent to a valid serial schedule or satisfying the chosen isolation level.

The goal is not always to force the system to run only one transaction at a time. The goal is to preserve **the required data invariants** while leveraging concurrency to increase serving capacity.

### 2.3. Three Concepts to Keep Separate

- **Concurrency:** multiple transactions have overlapping execution times.
- **Isolation:** the degree to which a transaction is affected by or observes changes from other transactions.
- **Serializability:** an interleaved schedule produces results equivalent to some serial schedule according to the DBMS's criteria.

A system can achieve high throughput through concurrent execution. The isolation level and locking mechanisms determine which schedules are allowed, blocked, or aborted.

## 3. Baseline Example: Two Customers Buying the Last Item Together

Suppose we have an inventory table:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

INSERT INTO inventory (product_id, available)
VALUES (501, 1);
```

Two sessions A and B run a naive flow:

```sql
-- Both sessions run similar logic:
SELECT available
FROM inventory
WHERE product_id = 501;

-- The application reads available = 1 and computes 1 - 1 itself.
UPDATE inventory
SET available = 0
WHERE product_id = 501;
```

If both sessions read 1 before either writes, both may assume they have reserved the item. In the end, the inventory column may be 0, yet **two orders have been created**.

The `CHECK (available >= 0)` constraint does not detect the issue, because the final value 0 is still valid. The constraint only checks the domain of the column; it does not know whether two orders claimed the same unit of stock.

This is a key lesson: **not every concurrency bug manifests as a negative number or a key violation**. Some bugs leave individual tables looking valid while breaking overall business correctness.

### 3.1. Conditional Update: Checking and Writing in One Operation

A more appropriate approach:

```sql
UPDATE inventory
SET available = available - 1
WHERE product_id = 501
  AND available >= 1;
```

The application must check the affected row count:

- **1 row:** one unit has been reserved.
- **0 rows:** the product does not exist or there is not enough stock matching the condition.

In PostgreSQL and many transactional DBMSs, updates to the same row are coordinated by the engine's locking/versioning mechanism. In PostgreSQL at the READ COMMITTED level, if a statement has to wait for a competing update on the same row, the condition is re-evaluated against the appropriate row version after waiting. The second session therefore cannot simply decrement further once the quantity has dropped to 0.

However, creating the order and decrementing inventory must be performed within **the same transaction**. If decrementing stock succeeds but inserting the order fails, the transaction must roll back to restore the quantity.

### 3.2. Illustrative Order-Creation Transaction

```sql
-- PostgreSQL: example for a single product.
BEGIN;

UPDATE inventory
SET available = available - 1
WHERE product_id = 501
  AND available >= 1;

-- The application checks the number of updated rows.
-- If 0: ROLLBACK and return an out-of-stock result.

INSERT INTO orders (order_id, product_id, quantity, status)
VALUES (9001, 501, 1, 'PENDING_PAYMENT');

COMMIT;
```

The `orders` table here is a hypothetical table for the example, with corresponding columns. In a real system, you must check the request key to prevent duplicate orders, confirmed pricing, product status, and all order line items. If the `INSERT` statement fails after stock has been decremented, the entire transaction must roll back.

**Do not keep a transaction open while waiting for user confirmation in the UI or calling external services**. Keep transactions short, complete the necessary checks, and handle external systems with appropriate mechanisms.

## 4. Lost Update — Overwritten Updates

### 4.1. Scenario

An account has a balance of 1,000,000 VND. Two independent transactions:

- T1 wants to withdraw 200,000 VND.
- T2 wants to withdraw 300,000 VND.

Both read the initial balance of 1,000,000 VND, compute the new value themselves, and write:

```text
Initial value: 1,000,000

T1 reads 1,000,000
T2 reads 1,000,000
T1 computes 800,000
T2 computes 700,000
T1 writes 800,000 and COMMITs
T2 writes 700,000 and COMMITs

Final value: 700,000
Correct value if both withdrawals succeed: 500,000
```

T1's update is lost when T2 overwrites it with a value calculated from stale data. This is a **lost update**.

### 4.2. Why Is Assigning an Old-Value-Based UPDATE Error-Prone?

Error-prone pattern:

```sql
-- The application previously read :old_balance.
UPDATE accounts
SET balance = :old_balance - :withdraw_amount
WHERE account_id = :account_id;
```

The value `:old_balance` may already be stale by the time the UPDATE actually executes.

If you only need to subtract an amount and check for non-negativity, you can express it directly:

```sql
UPDATE accounts
SET balance = balance - :withdraw_amount
WHERE account_id = :account_id
  AND balance >= :withdraw_amount;
```

This is an **atomic update based on the row's current value at write time**, combined with a business condition. The application checks the affected row count to know whether the operation was accepted.

You still must validate `:withdraw_amount > 0` and use a transaction for other related changes such as recording a ledger entry.

### 4.3. Optimistic Locking with a Version Column

Another approach is using a row version:

```sql
CREATE TABLE documents (
    document_id BIGINT PRIMARY KEY,
    body TEXT NOT NULL,
    version BIGINT NOT NULL DEFAULT 1
);
```

When reading, the application fetches both `body` and `version`. When updating, it only writes if the version is still the same:

```sql
UPDATE documents
SET body = :new_body,
    version = version + 1
WHERE document_id = :document_id
  AND version = :version_seen;
```

If **0 rows** are updated, the data changed after the application read it; you must reload, compare, or ask the user to resolve the conflict. Do not silently resend the same new value on a different version if doing so could overwrite someone else's edits.

This technique is called **optimistic concurrency control** or optimistic locking. It fits well when conflicts are relatively rare and you do not want to lock rows while users are editing.

## 5. Dirty Read — Reading Uncommitted Data

### 5.1. Scenario

T1 transfers 500,000 VND from account A to B. T1 has debited A but has not yet credited B or committed:

```text
T1: BEGIN
T1: UPDATE A: 1,000,000 -> 500,000
T2: SELECT A -> reads 500,000
T1: ROLLBACK
T2: has already used the 500,000 value it read
```

T2 reads an **uncommitted** change. Later T1 rolls back, so A's balance returns to 1,000,000 VND. The value T2 saw never became committed data.

This is a **dirty read**.

### 5.2. Why Is It Dangerous?

T2 might:

- Display an incorrect balance to the customer.
- Calculate a credit limit based on a change that will be rolled back.
- Send a notification or trigger an external action based on unconfirmed data.
- Write a downstream result that depends on a value that never durably existed.

A transaction performing a dirty read can trigger a cascade of errors even though the source transaction rolled back.

### 5.3. How to Prevent It

Use an isolation level that disallows reading uncommitted data, and avoid enabling options such as `READ UNCOMMITTED` or `NOLOCK` when business logic requires confirmed data.

Differences across DBMSs:

- PostgreSQL accepts the `READ UNCOMMITTED` level name but executes it as `READ COMMITTED`; it does not allow dirty reads that way.
- MySQL InnoDB supports standard isolation levels and defaults typically to `REPEATABLE READ`; `READ UNCOMMITTED` can allow dirty reads.
- SQL Server has `READ UNCOMMITTED` and the `NOLOCK` hint, which can allow dirty reads.
- SQLite normally does not let one connection read another connection's uncommitted data; special exceptions involving shared-cache and `PRAGMA read_uncommitted` must be understood properly.

**A dirty read is not the same as reading old committed data.** An older committed version can be a valid MVCC result; a dirty read means observing uncommitted changes.

## 6. Non-Repeatable Read — Reading the Same Row Returns a Different Value

### 6.1. Execution Schedule

T1 reads account A's balance. T2 updates and commits. T1 reads that same row again:

```text
T1: BEGIN
T1: SELECT balance FROM accounts WHERE id = 1 -> 1,000,000

T2: BEGIN
T2: UPDATE accounts SET balance = 900,000 WHERE id = 1
T2: COMMIT

T1: SELECT balance FROM accounts WHERE id = 1 -> 900,000
T1: COMMIT
```

T1 read the same row twice and received different values. This is a **non-repeatable read**.

### 6.2. When Can It Happen?

At the READ COMMITTED level, many DBMSs create a new snapshot for each read statement. Therefore, the second SELECT can see T2's new commit.

At levels that provide a transaction-stable snapshot, T1 can continue seeing the version committed as of when the snapshot was taken. Exact implementation details depend on the DBMS.

### 6.3. How to Handle It

Ask whether the business logic truly requires both reads to see the same version:

- A screen showing the latest state may accept changing values.
- A report needing a consistent point-in-time view may require a transaction snapshot.
- An update workflow must protect data with locks or version checks.

You do not always need to raise every transaction to a higher isolation level. Higher levels can increase overhead, lock waits, or retry errors. Choose based on **business invariants and required guarantees**.

## 7. Phantom Read — Rows Appear or Disappear on Subsequent Reads

### 7.1. Condition-Based Query Scenario

T1 counts the orders awaiting payment:

```sql
SELECT COUNT(*)
FROM orders
WHERE status = 'PENDING_PAYMENT';
```

T1 gets 5. T2 inserts a new order matching the condition and commits. T1 runs the exact same query again:

```text
T1: SELECT ... WHERE status = 'PENDING_PAYMENT' -> 5
T2: INSERT a PENDING_PAYMENT order; COMMIT
T1: SELECT ... WHERE status = 'PENDING_PAYMENT' -> 6
```

The new row appearing in the result set of the subsequent read is called a **phantom**. Similarly, a row can disappear or be updated so that it no longer satisfies the condition.

### 7.2. Difference from Non-Repeatable Read

- **Non-repeatable read:** the same row is re-read, but its value changed or the row is no longer found.
- **Phantom read:** the set of rows matching a query condition changes, typically because a new row was inserted, deleted, or updated to enter/leave the predicate range.

The two phenomena are related but not identical.

### 7.3. Prevention Depends on the DBMS

Some mechanisms:

- A transaction-level snapshot can keep the visible dataset stable across reads.
- Serializable can prevent non-serializable schedules.
- Range locks or predicate locks can protect query conditions, depending on the DBMS.
- An appropriate unique constraint or constraint can protect a specific rule better than merely counting rows before inserting.

**A stable snapshot alone does not guarantee all multi-row business rules.** Write skew, covered next, is an example where two transactions both see a valid snapshot yet combining their changes violates a rule.

## 8. Read Skew — Reading Values from Two Different States

### 8.1. Transferring Money Between Two Accounts

The total balance of two accounts is initially 1,000,000 VND:

- A = 700,000
- B = 300,000

T2 transfers 200,000 from A to B. T1 reads A before T2 commits, then reads B after T2 commits:

```text
State before transfer:
A = 700,000
B = 300,000
Total = 1,000,000

T1 reads A = 700,000
T2 debits A 200,000, credits B 200,000, COMMITs
T1 reads B = 500,000

T1 combines the results:
A = 700,000 (before transaction)
B = 500,000 (after transaction)
Observed total = 1,200,000
```

T1 combined values from **two different data states**, producing a total that does not reflect reality at any consistent point in time. This is **read skew**.

### 8.2. How to Avoid It

If a report requires the sum of A and B from the same snapshot, read both within a single transaction using an isolation level that provides the required consistent snapshot. A single aggregate SELECT statement can also be appropriate if all required data is queried in that same statement and the DBMS provides a consistent statement-level snapshot.

Do not read rows individually across multiple connections/transactions and stitch them together yourself when a consistent snapshot is required.

## 9. Write Skew — Transactions Update Different Rows Yet Break a Shared Rule

### 9.1. On-Call Shift Rule

A group has two doctors, A and B. Rule: **at least one doctor must be on call**.

Initially:

| Doctor | On Call |
|---|---|
| A | TRUE |
| B | TRUE |

T1 wants to take A off call; T2 wants to take B off call. Each transaction reads that the other doctor is still on call, so each assumes its action is safe.

```text
T1: reads A=TRUE, B=TRUE
T2: reads A=TRUE, B=TRUE

T1: updates A=FALSE
T2: updates B=FALSE

T1: COMMIT
T2: COMMIT

Result:
A=FALSE, B=FALSE
Rule violated: no one is on call
```

The two transactions update **two different rows**, so write locks on individual rows do not necessarily create a direct conflict. However, both rely on an inter-row rule; when combined, the result violates it.

This is **write skew**.

### 9.2. Why Are Single-Row Locks Insufficient?

T1 locks row A; T2 locks row B. If each transaction only locks the row it modifies, both transactions can still read the other row and both can commit. There is no direct write conflict on the same row to force one transaction to wait or fail.

### 9.3. How to Protect the Rule

There are several approaches depending on the model:

1. **Serializable:** require the DBMS to allow committing only schedules equivalent to serial execution; one transaction may be aborted with a serialization failure and need a retry.
2. **Lock a shared coordination row:** both operations lock the same row representing the on-call shift before checking and updating.
3. **Redesign the model/constraints:** if the rule can be expressed via an appropriate unique/exclusion/other constraint, let the DBMS enforce it directly.
4. **Application-level serialization:** use a reliable coordination mechanism across all related write paths, avoiding bypasses.

Per-row `CHECK` constraints cannot always enforce conditions like "the total number of rows satisfying a condition must be greater than 0." You must identify **the scope of the invariant** before choosing a mechanism.

## 10. Deadlock — Two Transactions Waiting on Each Other

### 10.1. Locking in Reverse Order Scenario

T1 transfers money from account A to B. T2 transfers from B to A.

```text
T1: locks row A
T2: locks row B
T1: requests lock on row B -> must wait for T2
T2: requests lock on row A -> must wait for T1

T1 waits for T2
T2 waits for T1
Neither transaction can proceed on its own
```

This is a **deadlock**. The DBMS typically detects the wait cycle and chooses one transaction as a victim, rolling it back to release locks for the other transaction.

### 10.2. SQL Example

```sql
-- Session A
BEGIN;
SELECT account_id, balance
FROM accounts
WHERE account_id = 1
FOR UPDATE;

-- Then requests lock on account_id = 2.
```

```sql
-- Session B
BEGIN;
SELECT account_id, balance
FROM accounts
WHERE account_id = 2
FOR UPDATE;

-- Then requests lock on account_id = 1.
```

To reproduce a deadlock, you must run two sessions and coordinate them so both hold their first lock before requesting the second lock. Do not run them sequentially in a single session and expect a deadlock.

### 10.3. Reducing Deadlock Probability

- **Lock in a consistent order:** if a transaction needs multiple accounts, always lock the smaller ID first, then the larger ID.
- Keep transactions short; do not wait for user input or external services while holding locks.
- Access the same set of tables/rows in a uniform order across workflows.
- Create appropriate indexes to avoid scanning and locking more rows than necessary, depending on the DBMS.
- Handle deadlock errors by retrying **the entire transaction** when the operation can be safely repeated.

Do not retry only the last SQL statement after a deadlock. The transaction has already rolled back, or the state of prior steps is no longer what the application assumed; the entire business unit of work must be re-executed.

## 11. Lock Contention — Competing and Waiting for Locks

Deadlock is not the only problem. Many transactions can wait for the same lock without forming a wait cycle.

For example, a transaction updates a best-selling product and holds the row lock for 20 seconds. Hundreds of other transactions needing to update the same product must queue up. This is **lock contention**.

Consequences:

- Latency rises even when the number of SQL statements is small.
- Connection pools are occupied by waiting transactions.
- Request queues grow and timeouts appear.
- A single hotspot can degrade throughput across the entire system.

### 11.1. Common Causes

- Overly long transactions.
- Locking rows or tables more broadly than needed.
- Missing indexes causing statements to scan many rows.
- A summary row updated by every transaction, becoming a hotspot.
- Reading data and keeping the transaction open during slow user interactions.
- Large batch updates blocking small transactions.

### 11.2. How to Handle It

- Shorten transactions and hold locks only when truly necessary.
- Choose precise update conditions backed by supporting indexes.
- Split large batches into smaller chunks if semantics can be preserved.
- Consider atomic updates or data models that reduce hotspots.
- Measure lock wait times, open transaction counts, and percentile latencies.
- Set appropriate timeouts and handle timeouts safely rather than leaving state ambiguous.

**Not every lock wait is a bug.** A brief wait to protect data can be correct behavior. What matters is wait duration, the number of affected transactions, and service objectives.

## 12. Isolation Levels and Common Phenomena

SQL defines classic isolation levels. One summary by standard phenomena:

| Isolation Level | Dirty Read | Non-Repeatable Read | Phantom Read |
|---|---|---|---|
| READ UNCOMMITTED | May occur | May occur | May occur |
| READ COMMITTED | No | May occur | May occur |
| REPEATABLE READ | No | No per standard model | May occur per standard model |
| SERIALIZABLE | No | No | No per standard model |

The table above is a **phenomena description under the standard SQL framework**, not a complete prediction of every DBMS's behavior. Products differ in MVCC, range locking, snapshots, and conflict-detection mechanisms. Some systems prevent more phenomena than the minimum; some provide snapshot isolation that can still allow write skew.

### 12.1. READ UNCOMMITTED

May allow reading uncommitted changes. Unsuitable for data where business decisions must rely on confirmed values.

PostgreSQL accepts the `READ UNCOMMITTED` level name but executes it as `READ COMMITTED`; therefore the level name is accepted, but dirty-read behavior is not provided.

### 12.2. READ COMMITTED

Each statement typically sees data committed as of a point appropriate for that statement. Two SELECTs in the same transaction can receive different results if another transaction commits in between.

This is the default level for PostgreSQL and SQL Server in many common configurations; SQL Server also has the READ COMMITTED SNAPSHOT option that changes how reads execute.

### 12.3. REPEATABLE READ

The goal is that repeated reads of the same data do not change in ways prohibited at this level. However, the level name does not guarantee the same implementation across products.

PostgreSQL uses transaction-level snapshots for REPEATABLE READ and can still allow non-serializable write skew schedules. MySQL InnoDB typically uses REPEATABLE READ as its default with specific rules for consistent reads and locking reads. Always read version-specific documentation and test actual operations.

### 12.4. SERIALIZABLE

This is the strongest isolation level conceptually: results must be equivalent to some valid serial execution order.

A system can achieve this using locks, predicate/range locking, or conflict detection. PostgreSQL uses Serializable Snapshot Isolation (SSI) and may abort a transaction with a serialization error; the application must be ready to retry the entire transaction.

**Serializable does not mean every transaction runs one after another from start to finish**. The DBMS can execute them concurrently, but only commits schedules that satisfy serializability.

## 13. MVCC — Multiple Data Versions for Concurrent Reads and Writes

### 13.1. Core Idea

**MVCC (Multi-Version Concurrency Control)** is a technique that manages multiple row versions to support concurrent reads and writes.

One way to visualize it:

```text
Row for account A:

Version V1: balance = 1,000,000 (committed)
Version V2: balance =   800,000 (created by a new transaction)

A reader with an old snapshot can read V1.
A reader with a suitable newer snapshot can read V2.
Writers coordinate according to DBMS rules.
```

Readers do not necessarily have to wait for writers to finish just to read a committed version. Writers also do not necessarily block all readers. However, MVCC **does not eliminate all conflicts**:

- Two writers modifying the same row still must be coordinated.
- Old row versions must be cleaned up by the engine's mechanism.
- Transactions holding snapshots for a long time can delay reclamation of old versions.
- Snapshot isolation can still allow write skew unless Serializable or another mechanism is used.

### 13.2. Snapshots Differ from Locks

- **Snapshot** determines which data versions a transaction/statement is allowed to observe.
- **Lock** coordinates conflicting operations, preventing or delaying certain reads/writes.
- **Constraint** rejects data states that violate declared rules.
- **Serializable** controls the overall outcome of transaction schedules for serializability.

A DBMS can use multiple mechanisms simultaneously. Do not assume "we have MVCC, so we never need locks."

## 14. Ways to Control Concurrent Access

### 14.1. Pessimistic Locking

Pessimistic locking assumes conflicts are likely and **acquires a lock before modifying data**.

PostgreSQL and MySQL InnoDB support locking reads such as `SELECT ... FOR UPDATE`:

```sql
BEGIN;

SELECT available
FROM inventory
WHERE product_id = 501
FOR UPDATE;

-- After locking, the application checks the quantity.
UPDATE inventory
SET available = available - 1
WHERE product_id = 501;

COMMIT;
```

Other transactions wanting to lock/write the same row must wait or handle it per engine rules. Ensure:

- The row exists and is locked with the proper scope.
- The transaction does not hold locks for too long.
- All code paths modifying the same invariant follow the same protocol.
- If multiple rows are needed, lock them in a consistent order.
- Errors and timeouts are handled.

SQL Server provides lock hints such as `UPDLOCK`/`HOLDLOCK` depending on the case. SQLite does not have `FOR UPDATE`; its write-locking model differs and `BEGIN IMMEDIATE` can be used to acquire write permission early. Do not swap syntax while ignoring engine differences.

### 14.2. Optimistic Locking

Optimistic locking allows multiple parties to read the same version, then **checks the version at write time**. If someone else changed it first, your update does not match and the conflict must be handled.

```sql
UPDATE documents
SET body = :new_body,
    version = version + 1
WHERE document_id = :document_id
  AND version = :version_seen;
```

If 0 rows are updated, the version changed or the ID does not exist. This fits editing profiles, configurations, or documents when conflicts are infrequent.

Do not use optimistic locking as an automatic solution for every multi-row rule. It usually protects a single row/version; write skew across multiple rows still requires a broader control scope.

### 14.3. Atomic Conditional Update

When a rule can be expressed directly in an UPDATE statement, let the DBMS check and write in the same operation:

```sql
UPDATE inventory
SET available = available - :quantity
WHERE product_id = :product_id
  AND :quantity > 0
  AND available >= :quantity;
```

This approach is concise, easy to test, and avoids the gap between a checking read and a write. The application must check the affected row count; if there are other related operations, place them in a transaction.

### 14.4. Constraints and Unique Keys

Some rules can be enforced directly with constraints. For example, preventing two customers from booking the same seat:

```sql
CREATE TABLE seat_reservations (
    event_id BIGINT NOT NULL,
    seat_no VARCHAR(20) NOT NULL,
    customer_id BIGINT NOT NULL,
    PRIMARY KEY (event_id, seat_no)
);
```

Two transactions inserting the same seat contend on the unique key; only one row can exist for the `(event_id, seat_no)` pair. The application treats a unique violation as "seat already reserved."

This is usually a better way to protect a **uniqueness rule** than running a SELECT check before INSERT, because two sessions could both see the seat as available.

## 15. Deadlocks and Safe Retries

### 15.1. The DBMS Can Abort a Transaction

When a deadlock is detected, the DBMS typically picks one transaction to roll back. The application receives an error and must decide whether to retry or return an error to the user.

Retrying makes sense when:

- The operation can be safely repeated or has an idempotency key.
- The entire previous transaction has rolled back.
- Logic is re-run from the beginning against fresh data.
- There is a retry limit and an appropriate wait interval.

Do not retry infinitely. If the same code path always locks rows in opposite orders, retrying only repeats the deadlock.

### 15.2. Serialization Failures Also Require Retrying the Whole Transaction

At the Serializable level, the DBMS can detect a non-serializable schedule and abort a transaction. This is not data corruption; it is how the DBMS preserves correctness.

Application handling pattern:

```text
for attempt in bounded_retries:
    BEGIN
    execute the entire business operation
    if COMMIT succeeds:
        return success
    if deadlock or serialization failure:
        ROLLBACK (if transaction is still open)
        short wait with jitter
        retry the entire transaction
    if business or constraint error:
        do not retry blindly
        return appropriate result
```

Classify errors by DBMS/driver codes (for example SQLSTATE) rather than matching error message strings. Some errors where commit outcome is unknown due to connection loss require **looking up by idempotency key** before re-executing.

### 15.3. Avoid Non-Rollbackable Side Effects Inside a Transaction

Suppose a transaction decrements inventory, calls a shipping API, and then inserts an order. If the shipping API already created a shipping label but the subsequent SQL command fails, a DBMS rollback cannot automatically delete the label in the external service.

A common pattern:

1. Inside the DBMS transaction, update data and write an event to an outbox table.
2. Commit.
3. A worker reads the outbox and sends the event to the external service.
4. The worker marks it processed; if delivered more than once, use an event ID/idempotency to prevent duplicate side effects.
5. Reconcile mid-flight failure cases.

This is why transactions should be short with clear boundaries.

## 16. Comparing Approaches Across DBMSs

The same goal may require different syntax or mechanisms:

| DBMS | Notable Characteristics | Testing Notes |
|---|---|---|
| **PostgreSQL** | MVCC; READ COMMITTED creates statement-level snapshots; REPEATABLE READ uses transaction-level snapshots; SERIALIZABLE uses SSI. | Serialization failures/deadlocks need retries; locking reads use `FOR UPDATE`. |
| **MySQL InnoDB** | MVCC and locking; common default is REPEATABLE READ; locking reads and next-key locks matter for range queries. | Distinguish consistent reads from locking reads; check indexes and isolation level. |
| **SQL Server** | Traditional locking; supports READ COMMITTED SNAPSHOT and SNAPSHOT depending on configuration; SERIALIZABLE uses range locks where appropriate. | `NOLOCK` can read uncommitted data; check database RCSI/SNAPSHOT settings. |
| **SQLite** | Multiple readers can read; writers are coordinated with a limit of one writer at a time; WAL changes reader/writer interaction. | No `FOR UPDATE`; test `BEGIN IMMEDIATE`, busy timeout, and retries. |
| **Oracle Database** | MVCC/read consistency; distinct row locking and isolation levels; SERIALIZABLE can raise errors on conflict. | Check snapshots, locks, and retries by Oracle error codes. |

This is an orientation summary, not a replacement for official documentation for your specific version and configuration. Sharing an isolation level name does not guarantee identical locking, snapshot, and error details.

## 17. Choosing an Isolation Level by Business Need

There is no single optimal isolation level for every SQL statement.

| Need | Mechanisms to Consider | Why |
|---|---|---|
| Displaying a list with near-latest updates | READ COMMITTED or suitable snapshot | Changing data between loads is acceptable. |
| Updating a row without overwriting recent changes | Optimistic version or row lock | Directly detects/coordinates conflicts. |
| Decrementing non-negative stock | Conditional UPDATE in a transaction | Checks and decrements in the same operation. |
| Reserving a unique seat | UNIQUE/PK on event + seat | DBMS enforces uniqueness conflicts. |
| Reading a multi-table report at one snapshot | Snapshot transaction or suitable level | Avoids read skew across read queries. |
| Protecting cross-row rules like write skew | SERIALIZABLE or shared coordination lock | Prevents two transactions from breaking the invariant together. |
| Transferring money between two accounts | Transaction, ordered row locks, ledger entry | All parts must succeed together. |
| Concurrent document editing by multiple users | Optimistic locking | Conflicts are detected at save time. |

You must weigh throughput, latency, retry rate, and the cost of corrupted data. **Higher isolation can increase waits or transaction aborts**, while lower isolation can permit schedules unsuitable for business rules.

## 18. Testing Concurrency Scenarios

### 18.1. Two Independent Sessions Are Mandatory

Many bugs only appear when two connections truly operate concurrently. Running sequentially twice in one SQL window does not test race conditions.

A good test case specifies:

- Initial data.
- Sessions A and B.
- Synchronization points so both read or hold locks before proceeding.
- Each session's operations and commit/rollback.
- Final state and invariants to preserve.
- Expected errors, updated row counts, and retry counts.

### 18.2. Test Schedule for Lost Update

Input data: `balance = 1000`; two sessions want to add 100 and 200 respectively.

| Step | Session A | Session B |
|---|---|---|
| 1 | Read balance = 1000 | |
| 2 | | Read balance = 1000 |
| 3 | Write 1100 | |
| 4 | | Write 1200 |
| 5 | COMMIT | |
| 6 | | COMMIT |

If the application uses an absolute value from the old read, the final result is 1200, losing the +100 addition. If using `SET balance = balance + :amount`, the expected result is 1300 when both transactions succeed.

### 18.3. Last-Item Test Schedule

Initial data `available = 1`. Two sessions both try to subtract 1 using a conditional UPDATE.

Expected results:

- One session updates 1 row.
- The other session updates 0 rows after the condition is evaluated against the appropriate state.
- Final quantity is 0.
- Only one order is created and confirmed.
- If order insertion fails in the winning session, rollback restores stock to 1.

### 18.4. Use Barriers Instead of Relying Only on Sleep

In automated tests, use a **barrier/latch** or test-harness coordination so two sessions pause at the exact desired points. A `SLEEP` command (depending on the DBMS) can help reproduce scenarios manually, but fixed wait durations do not guarantee exact schedules on every machine.

Do not write tests that merely rely on "two threads running fast at the same time" and hope the bug shows up. Tests must control the order being verified.

### 18.5. Regression Test Case List

| Case | Objective | Guarantee Needed |
|---|---|---|
| C01 | Two updates on the same row | No lost updates violating the contract. |
| C02 | Reading while another transaction is uncommitted | No dirty reads at the selected level. |
| C03 | Re-reading the same row | Behavior matches the isolation level. |
| C04 | Re-querying the same predicate | Phantom behavior matches the isolation level. |
| C05 | Reading two accounts during a transfer | Report does not combine mismatched snapshots when consistency is required. |
| C06 | Write skew across multiple rows | Cross-row invariants remain preserved. |
| C07 | Locking rows in reverse order | Deadlock is handled without losing business integrity. |
| C08 | Contention for the last seat | Only one reservation per unique key. |
| C09 | Retry after serialization failure | Entire transaction is safely re-executed. |
| C10 | Timeout on commit | Idempotency lookup before recreating. |
| C11 | Long transaction | Measure lock waits and throughput impact. |
| C12 | Multiple items in one order | All commit or roll back together per rules. |

## 19. Observing Concurrency Incidents in Operations

When users report "sometimes it works, sometimes it fails," inspect both the data and execution traces, not just the SQL text.

### 19.1. Metrics to Monitor

- Number of open transactions and age of the longest-running transaction.
- Lock wait counts, wait durations, and frequently contended rows/tables.
- Deadlock counts over time intervals.
- Serialization failure counts and retry success rate.
- Timeouts and errors at commit time.
- Read/write throughput and p50/p95/p99 latency.
- Connection pool busy counts and waiting connections.
- Hotspot rows, such as best-selling products or a summary record.
- Constraint violation rates and 0-row updates caused by business conditions.

### 19.2. Logs Must Be Sufficient to Reconstruct Events

Application logs should record request/transaction identifiers, business operation, start/end timestamps, affected row count, error type, and retry count. Do not log passwords, tokens, or full sensitive payloads.

If the DBMS provides lock monitoring, deadlock graphs, or suitable transaction logs, use them to identify wait cycles and contending statements. Do not infer a deadlock merely from slow requests; it could be lock contention or I/O.

### 19.3. A Concurrency Bug Can Be Masked by Final Data

For example, two transactions both order the last item, yet the inventory table still shows 0. Looking at the inventory column alone, the data looks valid. You must reconcile:

- How many orders reserved stock?
- Does the total reserved quantity exceed the initial available quantity?
- Did any transaction roll back while an external side effect completed?
- Did retries create duplicate records due to missing idempotency?

Therefore, **business-level invariant checks** are just as important as per-table constraints.

## 20. Common Mistakes When Handling Concurrent Access

| Mistake | Consequence | Fix |
|---|---|---|
| SELECT to check stock then UPDATE with an application-precomputed value | Lost update or overselling. | Conditional UPDATE or locking inside a transaction. |
| Assuming single-column CHECK protects multi-row rules | Every row is valid, yet the overall state is wrong. | UNIQUE, SERIALIZABLE, coordination lock, or remodel. |
| Using READ UNCOMMITTED for critical reports | May read uncommitted data on DBMSs that allow it. | Use appropriate isolation and understand MVCC. |
| Raising the isolation level for every transaction | Lock waits, retries, and overhead increase. | Choose based on specific invariants. |
| Holding locks while calling external APIs | Increases lock contention and deadlocks. | Short transactions, outbox/saga. |
| Locking multiple rows in different orders | Deadlock. | Enforce a consistent lock ordering. |
| Retrying only the last statement | Data no longer reflects the whole business logic. | Retry the full transaction after rollback. |
| Unlimited retries | Load surges while the DBMS is already overloaded. | Bound attempts with backoff and jitter. |
| Treating a 0-row UPDATE as a technical error | Misses business outcomes like out-of-stock or stale version. | Classify outcomes per contract. |
| Using sleep to simulate all concurrency schedules | Flaky tests. | Use barriers and two controlled connections. |
| Checking final data in only one table | Misses cross-table invariants. | Reconcile at business level across orders, inventory, and ledger. |
| Assuming MVCC eliminates all locks | Write conflicts and write skew can still occur. | Combine snapshots, locks, constraints, and isolation. |

## 21. Process for Choosing a Concurrency Control Mechanism

When a workflow involves multiple concurrent readers/writers, follow these steps:

1. **Write down business invariants:** non-negative balance, one person per seat, at least one doctor on call, total reserved does not exceed stock.
2. **Identify data scope:** single row, multiple rows, one table, or multiple tables.
3. **List possible interleaved schedules:** two transactions reading together, writing together, reading then writing, updating different rows.
4. **Choose appropriate mechanisms:** constraints, atomic updates, optimistic versioning, row locks, predicate/range locks, or SERIALIZABLE.
5. **Define transaction boundaries:** which operations must commit/roll back together.
6. **Specify conflict outcomes:** wait, reject, reload, ask user to resolve, or retry.
7. **Test with two or more sessions:** control execution order and verify outcomes and invariants.
8. **Measure under representative load:** lock waits, deadlocks, retries, throughput, and latency.
9. **Monitor in production:** log transaction identifiers, error codes, and affected row counts.
10. **Review when changing DBMS or isolation:** locking/snapshot behavior may differ.

### General Selection Flowchart

```mermaid
flowchart TD
    A["Identify business invariants"] --> B{"Can it be expressed as a constraint?"}
    B -->|"Yes"| C["PK / UNIQUE / FK / CHECK"]
    B -->|"No"| D{"Is the rule on a single row?"}
    D -->|"Yes"| E["Atomic UPDATE or optimistic version"]
    D -->|"Multiple rows"| F{"Can a common scope be locked?"}
    F -->|"Yes"| G["Pessimistic lock and transaction"]
    F -->|"No / complex"| H["Consider SERIALIZABLE or redesign"]
    C --> I["Test with multiple sessions"]
    E --> I
    G --> I
    H --> I
    I --> J["Measure lock wait, retry, deadlock, and invariants"]
```

This diagram is a starting guide, not a substitute for concrete analysis. A single problem may require combining multiple mechanisms.

## 22. Case Study Exercises

**Scenario 1 — Lost update.** Two staff members open a profile at version 5. The first edits the address; the second edits the phone number. Both submit the entire old form with their one edited field and both run UPDATE. What is the risk?

**Hint:** the later write may overwrite the field changed by the first user if the application resends the whole row from a stale snapshot. Use targeted column updates, optimistic versioning, or controlled merge logic.

**Scenario 2 — Dirty read.** T1 deducts money from an account without committing yet. T2 reads the new balance and grants credit. Later T1 rolls back. What mistake did T2 make?

**Hint:** dirty read; T2 relied on uncommitted data. Choose an isolation level that forbids dirty reads and avoid options permitting uncommitted reads.

**Scenario 3 — Non-repeatable read.** T1 reads order status as NEW, T2 changes it to PAID and commits, T1 reads again and sees PAID. What phenomenon is this?

**Hint:** the same row has a different value on the second read—a non-repeatable read. Determine whether the transaction needs a stable snapshot or must observe the latest state.

**Scenario 4 — Phantom.** T1 counts 10 orders over 1 million. T2 inserts an 11th order matching the condition and commits. T1 re-runs the query and gets 11. What is this?

**Hint:** phantom read, because the set of rows matching the predicate changed.

**Scenario 5 — Read skew.** A report reads account A's balance before a transfer, then reads B after the transfer. The displayed sum matches no real state. What needs to change?

**Hint:** read all data within the same snapshot transaction or a single consistent query, depending on the DBMS mechanism and report requirements.

**Scenario 6 — Write skew.** Two on-call doctors both read that the other is on call, so each turns off their own on-call status. Each UPDATE succeeds, yet no one ends up on call. Is per-row locking enough?

**Hint:** no. The two transactions update two different rows; you need serializable isolation, locking a shared coordination row, or an appropriate constraint model to protect the cross-row rule.

**Scenario 7 — Deadlock.** T1 locks account 10 and requests 20. T2 locks 20 and requests 10. What should be fixed?

**Hint:** enforce a uniform lock order, such as always locking by ascending ID; also keep deadlock handling and full-transaction retry.

**Scenario 8 — Lock contention.** An aggregation job holds a lock on a summary row for 30 seconds. Every order-writing transaction must wait on that row. Is this necessarily a deadlock?

**Hint:** no. This can be lock contention: many transactions waiting for one lock without a wait cycle. Shorten the transaction or change how statistics are updated.

**Scenario 9 — Inventory update.** A conditional UPDATE returns 0 rows. Should the application automatically retry infinitely until a row is returned?

**Hint:** no. 0 rows can mean out-of-stock or product not found; this is a business outcome. Retry only for specific reasons with clear bounds.

**Scenario 10 — SERIALIZABLE.** An application uses Serializable and occasionally receives serialization errors. Is the DBMS corrupting data?

**Hint:** not necessarily. The DBMS may proactively abort a transaction to prevent a non-serializable schedule. The application must roll back and safely retry the entire transaction.

**Scenario 11 — MVCC.** A development team thinks PostgreSQL uses MVCC so they do not need to care about locks. Can two transactions updating the same product still have to wait on each other?

**Hint:** yes. MVCC supports multiple versions and reads, but updates to the same row still require coordination. MVCC also does not automatically eliminate write skew.

**Scenario 12 — SQLite.** A mobile app uses SQLite and hits database busy errors when two threads write concurrently. Should you add `SELECT FOR UPDATE`?

**Hint:** no, SQLite does not support that syntax like PostgreSQL/MySQL. You must understand its writer model, transactions, `BEGIN IMMEDIATE`, busy timeout, and appropriate retry handling.

**Scenario 13 — Duplicate order cancellation.** Two requests cancel the same pending order and both restock inventory. How do you avoid adding stock twice?

**Hint:** transition state with a conditional UPDATE from PENDING to CANCELLED; only the transaction that updates exactly one row restocks inventory, within the same transaction. The second request sees no successful state transition and does not restock again.

**Scenario 14 — Report reads and dirty reads.** A team wants to use `NOLOCK` on SQL Server so reports do not wait on write transactions. What is the risk?

**Hint:** it may read uncommitted data, miss rows, or read inconsistent states depending on locking behavior. Consider READ COMMITTED SNAPSHOT/SNAPSHOT or suitable reporting design instead of defaulting to NOLOCK.

**Scenario 15 — Testing race conditions.** Two test threads run order placement concurrently, yet the bug has never appeared in CI. What should be improved?

**Hint:** the test may not be synchronizing when the two sessions read/write. Use two independent connections and barriers/latches to control the schedule; verify order count, inventory, and invariants after commit.

## Summary

**Interleaved scenarios when multiple users read and write the same data** can produce lost updates, dirty reads, non-repeatable reads, phantoms, read skew, write skew, deadlocks, and lock contention. These issues do not only appear when a single row is written concurrently; they can also arise when multiple rows participate in a shared business rule.

No single trick solves every case. **Constraints** protect rules declarable in the schema; **atomic updates** eliminate the gap between checking and writing; **optimistic locking** detects changed data; **pessimistic locking** coordinates competing transactions; **isolation levels and serializability** govern overall execution schedules; and **transactions** keep related changes succeeding or failing together.

When designing, start from **business invariants**, model possible interleaved schedules, choose mechanisms suited to your DBMS, and test using multiple real sessions. In operations, monitor lock waits, deadlocks, serialization failures, retries, and business-level reconciliations. Doing so enables the system to serve many concurrent users while protecting data correctness.
