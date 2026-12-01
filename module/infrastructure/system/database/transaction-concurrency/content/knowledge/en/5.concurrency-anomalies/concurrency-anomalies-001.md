# Dirty Read: Reading Uncommitted Changes

In a database, a transaction can modify data before deciding to `COMMIT` those changes. If another transaction reads this modified data while the writing transaction has not yet completed, the reading transaction has performed a **dirty read**.

Dirty reads are dangerous because the value just read may disappear if the writing transaction performs a `ROLLBACK`. The application would then have made a decision based on a state that was never confirmed and ultimately does not exist in the committed data.

## 1. Placing Dirty Reads in the Transaction Context

A transaction typically consists of multiple read and write operations, yet it is managed by the database as a single unit of work. For example, when transferring money, the system needs to debit the source account and credit the destination account. If one step fails, the transaction can be aborted so the database returns to the state before the transaction began.

`COMMIT` confirms the transaction's changes. `ROLLBACK` discards uncommitted changes. While a transaction is running, the values it writes are not guaranteed to become official data.

**A dirty read occurs when a reading transaction observes an uncommitted change made by another transaction.** This is an issue of isolation between concurrently running transactions. Isolation defines the degree to which a transaction is allowed to see the incomplete operations of other transactions.

## 2. How a Dirty Read Unfolds

Suppose the inventory currently has 10 products. Transaction `T1` temporarily updates the quantity to 0 to process a stock-out request. While `T1` has not yet committed, transaction `T2` reads this quantity and concludes that the product is out of stock. Later, `T1` detects that the stock-out request is invalid and rolls back.

| Time | Transaction T1 | Transaction T2 | Observable State |
|---|---|---|---|
| 1 | Begin transaction | | Committed quantity is 10 |
| 2 | Update quantity to 0, uncommitted | | T1 holds an uncommitted change |
| 3 | Not finished | Read quantity and receive value 0 | T2 sees T1's uncommitted change |
| 4 | Detect error and execute `ROLLBACK` | | T1's change is discarded; quantity returns to 10 |
| 5 | Finished | Used value 0 to reject an order or send an out-of-stock notification | T2's decision is based on an unconfirmed value |

At time 3, `T2` read unconfirmed data. After time 4, the value 0 is no longer the state of the database. However, effects that `T2` created outside the database, such as rejecting an order or sending a notification, may not be automatically revoked when `T1` rolls back.

The core issue is not whether the value read was accurate at a particular instant. The issue is that the reading transaction saw a change that the writing transaction still had the right to cancel.

## 3. SQL Illustration with Two Sessions

The example below illustrates the sequence conceptually. The syntax for starting a transaction, when the isolation level is set, and support for `READ UNCOMMITTED` may vary across database management systems.

**Session A — writing transaction:**

```sql
BEGIN;

UPDATE products
SET quantity = 0
WHERE product_id = 42;

-- Pause here; the change is still uncommitted.
-- Then, suppose an error is detected:
ROLLBACK;
```

**Session B — reading transaction:**

```sql
SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED;
BEGIN;

SELECT quantity
FROM products
WHERE product_id = 42;

COMMIT;
```

To reproduce the phenomenon, execute the `UPDATE` statement in Session A first without running `ROLLBACK`, then run the `SELECT` statement in Session B. If the DBMS supports dirty reads at this isolation level, Session B may receive `quantity = 0` even though Session A has not committed. When Session A rolls back, the committed value returns to 10.

If Session B runs the query after Session A has rolled back, it will read the restored value. That does not erase the decision the application may have already made from the previous read.

## 4. Why Do Dirty Reads Cause Business Logic Bugs?

### 4.1. Decisions Based on Unconfirmed Data

An out-of-stock screen, a revenue report, or a credit-limit check workflow may use the read value immediately. If that value came from a transaction that will roll back, the displayed result or business decision may be wrong even though the data in the database ultimately remains correct.

### 4.2. Discrepancies Can Propagate to Other Transactions

Suppose `T2` reads a balance temporarily reduced by `T1`, then writes a decision record based on that balance and commits. Later, `T1` rolls back. `T2`'s record may still persist even though the input data it relied on was never confirmed.

When a transaction reads an uncommitted change and proceeds to create dependent changes, a rollback of the initial writing transaction may force the dependent transactions to roll back as well. This phenomenon is called a **cascading rollback**. Systems restrict dirty reads to avoid having to handle this type of dependency.

### 4.3. External Side Effects Are Difficult to Undo

A rollback can only undo changes within the transaction scope managed by the database. Emails, notifications, calls to other services, or user actions triggered by dirty-read data do not disappear automatically. Therefore, dirty reads can cause external systems and database data to fall out of sync.

## 5. Distinguishing Dirty Reads from Other Concurrency Anomalies

The following phenomena all involve multiple transactions accessing data concurrently, but their causes differ.

| Phenomenon | What Happens | Identifying Signs |
|---|---|---|
| **Dirty read** | A transaction reads an uncommitted change from another transaction | The writing transaction may later roll back, meaning the read value never became confirmed data |
| **Non-repeatable read** | A transaction reads the same row multiple times and receives different values because another transaction committed an update between the two reads | Both reads may return committed data, yet the value of the same row changes between reads |
| **Phantom read** | A transaction re-runs a conditional query and gets additional or missing rows because another transaction committed changes to the matching row set | The count or set of rows matching the query condition changes between reads |
| **Lost update** | Two transactions update based on the same old value, causing one transaction's write to overwrite the other's | A valid update is not reflected in the final value |

For example, if `T1` updates the item quantity without committing, then `T2` reads the new quantity and later `T1` rolls back, that is a dirty read. If `T1` committed before `T2`'s second read and `T2` sees the new value, that may be a non-repeatable read. The key difference is the commit state at the time of the read.

## 6. Transaction Isolation Levels and Dirty Read Possibility

SQL defines isolation levels to specify which concurrency anomalies can occur. Looking specifically at dirty reads:

| Isolation Level | Allows Dirty Reads by Standard Definition? | Related Meaning |
|---|---|---|
| `READ UNCOMMITTED` | Yes | The lowest isolation level; a transaction can read uncommitted changes of other transactions |
| `READ COMMITTED` | No | A transaction only reads data committed at the time of each read statement; subsequent reads may still see newly committed data |
| `REPEATABLE READ` | No | Prevents dirty reads and ensures repeatable reads according to the isolation level; how phantom reads are handled depends on the DBMS and implementation |
| `SERIALIZABLE` | No | The highest standard isolation level; execution results are equivalent to a valid serial order of transactions |

`READ COMMITTED` is usually the minimum appropriate level when an application needs to avoid dirty reads. However, it does not guarantee that every query within the same transaction sees the same data snapshot: another transaction can commit between two statements, causing a later read to see a new value.

Actual behavior should not be inferred solely from the isolation level name. Each DBMS may support different levels or implement them using locking mechanisms and Multi-Version Concurrency Control (MVCC). Some DBMSs do not actually allow dirty reads and treat a `READ UNCOMMITTED` request as `READ COMMITTED`. Therefore, you should check the documentation and behavior of the DBMS in use.

## 7. How to Prevent Dirty Reads

### 7.1. Choose an Isolation Level That Prevents Dirty Reads

Set the isolation level to `READ COMMITTED` or higher for transactions that read data requiring confirmation. Setting the isolation level should be done at the proper transaction scope and using the syntax supported by the DBMS. Do not assume that a configuration for one DBMS will have the exact same effect on another.

### 7.2. Understand the DBMS Read Mechanism

A lock-based DBMS may have to wait for the writing transaction to release locks before allowing another transaction to read. An MVCC-based DBMS can provide the reading transaction with an appropriate committed version instead of letting it read the uncommitted version. Both approaches can prevent dirty reads, but they differ in wait times, contention, and visibility of new data.

### 7.3. Trigger Business Side Effects Only After Data Is Confirmed

Do not send notifications, emit events, or call external services based solely on a value that may belong to an uncommitted transaction. Design the processing order so that dependent actions are only dispatched after the writing transaction has successfully committed. For systems that need to coordinate database changes and messaging, the transactional outbox pattern can be used to write the message within the same transaction and dispatch it after commit.

### 7.4. Choose Isolation Levels Based on Consistency Requirements

Preventing dirty reads does not mean all concurrency anomalies have been eliminated. If the business logic requires multiple consistent reads or needs to protect a condition across a set of rows, clearly identify the invariant to protect and then choose the appropriate isolation level, locking, or synchronization mechanism. Higher isolation levels may increase wait times or cause transactions to be aborted when conflicts are detected; the application must handle retries when required by the DBMS.

## 8. How to Check When Investigating Bugs

When suspecting an incorrect read result caused by a dirty read, trace the chronological order of transactions:

1. Identify which transaction wrote the value that another transaction read.
2. Check whether the writing transaction had `COMMIT`ted or was still open at the time of the read.
3. Check whether the writing transaction performed a `ROLLBACK` after that read.
4. Determine the actual isolation level of the reading transaction and the corresponding behavior of the DBMS.
5. Check whether the reading transaction used that value to write data, return results to the user, or produce any external side effects.

A log entry showing only that a `SELECT` query returned an unexpected value is not enough to conclude a dirty read occurred. The read timestamp must be cross-referenced with the commit/rollback status of the writing transaction and the effective isolation configuration.

## 9. Key Takeaways

- A dirty read is reading another transaction's change before that change has been committed.
- The writing transaction can roll back, causing the value observed by the reading transaction to no longer exist in confirmed data.
- Decisions or changes stemming from that read may persist after a rollback and cause business logic discrepancies.
- `READ COMMITTED` and higher prevent dirty reads by the standard definition; exact behavior still needs to be verified on the DBMS in use.

When analyzing a concurrent execution schedule, the most important question to identify a dirty read is: **At the exact moment the reading transaction retrieved the value, had the writing transaction that produced that value already committed?**
