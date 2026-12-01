# Choosing Isolation Levels from Business Requirements Rather Than Level Names

When multiple transactions run concurrently, each transaction can read and write data while other transactions are also modifying data. An isolation level defines which states a transaction is permitted to observe and how the database management system handles conflicting operations. Choosing an isolation level is therefore a decision about business behavior under contention, not about picking the name that sounds safest.

An e-commerce system may tolerate revenue reports lagging by a few seconds, yet cannot tolerate selling beyond available inventory. A lookup screen may accept two consecutive reads returning slightly different results, whereas a credit-limit calculation needs to rely on a consistent data snapshot. Those two features can require different transaction strategies even though they access the same database.

The key principle is to start from what the business logic must protect, determine which concurrent outcomes are acceptable, and only then select the isolation level and write-coordination mechanism.

## 1. What Problem Does an Isolation Level Solve?

A transaction typically consists of multiple read and write statements. Before the transaction finishes, other transactions may commit changes to related data rows. Without isolation rules, the first transaction could read an unconfirmed value, read the same row twice and receive two different values, or make decisions based on a changing set of rows.

Isolation levels control the visibility of concurrent changes. Depending on the DBMS, enforcement mechanisms may use locking, data versioning (MVCC), or a combination of both. Thus, the same isolation level name does not guarantee identical behavior across all DBMSs.

Nor does an isolation level automatically protect every business rule. For instance, the requirement "remaining quantity is never negative" can be protected directly with a conditional `UPDATE` or a constraint. Raising the isolation level while keeping an unsafe read-then-write pattern can slow down the system without reliably handling all cases.

## 2. Starting from Business Requirements

Before choosing an isolation level, clearly describe these four aspects.

### 2.1. Which Rules Must Never Be Violated?

These are invariants—conditions that must always hold after every committed transaction. Examples:

- Inventory quantity must not be negative.
- A seat can be booked by at most one customer.
- Total enrollments must not exceed class capacity.
- An account must not spend beyond its allowed balance.
- At least one staff member is always on call during a shift.

Identify what data each invariant depends on: a single row, multiple rows, one table, or multiple tables. Single-row rules can often be protected by constraints or atomic update statements. Rules depending on a set of rows or an aggregate across multiple records typically require extra coordination mechanisms.

### 2.2. At What Scope Must the Transaction See Consistent Data?

Distinguish two needs:

- **Within a single statement:** a query must not read uncommitted data. Many ordinary lookup screens require only this guarantee.
- **Across the entire transaction:** multiple queries within the same transaction must observe the same data snapshot, or at least see the same values for rows already read. Multi-step reports, credit-limit checks, or multi-read decision workflows may require this.

If the business accepts results changing between two statements, there is no reason to pay the cost of a transaction-wide fixed snapshot. Conversely, if later steps must rely on the exact same data state, choose a level or mechanism providing that guarantee.

### 2.3. How Should the System Handle Conflicts?

Common options are:

- Wait for another transaction to release its lock.
- Detect the conflict and abort one transaction so the application retries.
- Use a conditional update so one request succeeds and the other receives a "condition not met" outcome.
- Accept reading slightly stale data if the business permits it.

Decide explicitly what response makes sense to the user. For example, if two customers book the same seat simultaneously, one receives confirmation and the other receives a notice that the seat is already taken. That is a much more concrete business behavior than a vague requirement like "use a high isolation level".

### 2.4. What Contention and Cost Are Acceptable?

Higher isolation levels can increase wait times, transaction aborts, or retry overhead. A transaction spanning user input holds resources long and makes conflicts more likely. Weigh throughput, latency, retry rates, and load capacity alongside correctness.

## 3. Translating Business Risks into Concurrency Phenomena

The phenomenon names below help describe precisely what can happen. They serve as inputs for selecting protection mechanisms, not a checklist that every application must eliminate using one universal isolation level.

| Phenomenon | What Happens | Business Question |
|---|---|---|
| Dirty read | A transaction reads a value written by another transaction that has not committed; the writer may roll back later. | Is it acceptable to use data that may end up never existing? |
| Non-repeatable read | The same row is read twice in a transaction, returning different values because another transaction committed an update. | Must steps in a workflow rely on the exact same value for an already-read row? |
| Phantom read | The same query condition is re-executed, and the set of matching rows changes due to another transaction inserting or deleting rows. | Does the decision depend on the entire set of rows matching a predicate? |
| Lost update | Two transactions read a value and write computed results; the later write can overwrite the earlier write's change. | Must each update compute on the latest value, or must version changes be detected? |
| Write skew | Two transactions read an aggregate rule, then update different rows; the combined outcome can violate the original rule. | Does any invariant depend concurrently on multiple rows or participants? |

Dirty reads, non-repeatable reads, and phantom reads are the phenomena traditionally used to describe SQL isolation levels. Lost updates and write skew must be examined separately when designing write operations and invariants. Do not assume that picking a suitably named level automatically eliminates every kind of conflict.

## 4. Understanding Isolation Levels by Required Guarantees

The table below outlines general SQL-standard semantics. Actual behavior also depends on the DBMS, configuration, and read statement type—especially locking reads.

| Isolation Level | General Guarantee | Remaining Risks to Consider |
|---|---|---|
| `READ UNCOMMITTED` | Allows the loosest visibility; per standard, can read uncommitted data. | Dirty reads and unstable results. Some DBMSs implement this level equivalently to `READ COMMITTED`. |
| `READ COMMITTED` | Does not read uncommitted data. Each statement typically sees data committed at the time the statement starts. | Two statements in the same transaction can see different values or row sets; must address lost updates and multi-row invariants. |
| `REPEATABLE READ` | Does not read uncommitted data and protects re-reading already-read rows per DBMS semantics. | Standard SQL still allows phantoms at this level. Some DBMSs use snapshot isolation and can still allow write skew. |
| `SERIALIZABLE` | Effects of concurrent transactions must be equivalent to some serial execution order. | May wait or abort when the DBMS detects conflicts; applications must handle retries properly. |

`SERIALIZABLE` does not necessarily mean the database physically executes transactions one at a time. The DBMS can run them concurrently and use locks, conflict detection, or aborts to ensure outcomes equivalent to a serial order.

In particular, do not infer that `REPEATABLE READ` has identical semantics across all products. Some DBMSs define this level via a transaction-wide snapshot; others use range locks to guard rows and gaps. A snapshot can prevent repeated reads from returning differing results while still allowing two transactions to update separate rows and jointly break an aggregate invariant. Check the documentation for your exact DBMS and verify with concurrent transactions on the deployed version.

## 5. Choosing a Level by Requirement Type

The suggestions below are starting points. Each choice must be verified with appropriate statements, constraints, and testing.

| Business Need | Initial Choice Direction | Additional Safeguards Needed |
|---|---|---|
| Standard lookups; each statement only needs committed data | `READ COMMITTED` is usually a reasonable starting point. | The UI must accept data changing between reads. |
| Need repeatable reads of the same row or same snapshot in one transaction | Consider `REPEATABLE READ` or the DBMS's corresponding snapshot mode. | Confirm phantom and write skew semantics; keep transactions short. |
| Decision depends on a set of rows matching a predicate, like total enrollments | Consider `SERIALIZABLE` or locking a coordinating row representing the resource. | May need constraints, explicit locks, and retry handling. |
| Updating a value based on its own current value, like deducting inventory | Prefer a conditional atomic update at an appropriate level, often starting with `READ COMMITTED`. | Check affected row count and domain constraints. |
| Multiple users editing the same record and needing conflict detection | Use optimistic locking with a version column, or lock the row if waiting is desired. | Do not let a later write silently overwrite an earlier write's content. |
| No explicit requirement allowing uncommitted reads | Avoid choosing `READ UNCOMMITTED`. | Dirty reads often cause business decisions based on data that may roll back. |

For many transactional applications, `READ COMMITTED` is a sound default when combined with constraints, atomic updates, and proper conflict handling. Raise the isolation level only after identifying the phenomenon to prevent and understanding that mechanism's cost.

## 6. Example: Protecting Inventory Quantity

Suppose a product has 5 units remaining. Two customers order 4 units nearly simultaneously. A common pitfall is:

```sql
BEGIN;

SELECT available_quantity
FROM inventory
WHERE product_id = :product_id;

-- Application checks available_quantity >= :quantity

UPDATE inventory
SET available_quantity = :new_quantity
WHERE product_id = :product_id;

COMMIT;
```

If both transactions read 5 before either updates, both may decide the order is valid. If both write values computed from the stale read, one change can overwrite the other. Looking solely at the isolation level name without analyzing the read–compute–write sequence misses this issue.

For the simple invariant "must not deduct more than remaining quantity", place the condition directly in the update statement:

```sql
BEGIN;

UPDATE inventory
SET available_quantity = available_quantity - :quantity
WHERE product_id = :product_id
  AND available_quantity >= :quantity;

-- Application checks affected row count:
-- 1 row: inventory deduction succeeded.
-- 0 rows: product does not exist or insufficient quantity.

COMMIT;
```

This statement lets the database perform the subtraction on the current row being updated and applies the update only when the condition remains true. The application must check the affected row count to confirm or reject the order. This approach often protects the invariant at `READ COMMITTED`, though concurrent update behavior still needs verification on the specific DBMS, and a `CHECK` constraint can be added to guard against negative values from other write paths.

This example shows the right question is not "Does inventory need `SERIALIZABLE`?", but rather "What condition must hold at the moment of deduction, and does the write operation protect that condition atomically?".

## 7. Example: Capacity Limits and Multi-Row Rules

A class has a capacity of 30 seats. Counting enrollment records and then inserting a new record can hit a race condition:

```sql
BEGIN;

SELECT COUNT(*)
FROM enrollment
WHERE class_id = :class_id;

-- If count is under 30, insert enrollment.

INSERT INTO enrollment (class_id, student_id)
VALUES (:class_id, :student_id);

COMMIT;
```

Two transactions can both count 29 and each insert one student, pushing the total to 31. This involves a set of rows matching a predicate; locking only existing enrollment rows does not necessarily prevent a new row from appearing.

You can model a capacity row per class and update it conditionally:

```sql
UPDATE class_capacity
SET enrolled_count = enrolled_count + 1
WHERE class_id = :class_id
  AND enrolled_count < capacity;
```

If exactly one row is updated, the application proceeds to insert the enrollment in the same transaction; if zero rows are updated, the class is full or does not exist. The enrollment record and counter must be written in the same transaction so they never diverge. A unique constraint on `(class_id, student_id)` can also prevent a student from enrolling twice.

Another option is using `SERIALIZABLE` for the count-and-insert workflow and handling transactions aborted due to conflicts. Locking a representative row for the class before counting and inserting is also possible. Which option fits best depends on registration traffic, data layout, and retry capability. If using a coordinating lock, all related write paths must follow the same locking rule.

## 8. Example: Write Skew Even When Each Transaction Reads a Snapshot

Suppose a shift has two doctors and the rule requires at least one doctor to remain on call. Two transactions run concurrently:

1. Transaction A reads the state and sees both doctor A and doctor B on call.
2. Transaction B reads the same state.
3. A turns off doctor A's on-call status.
4. B turns off doctor B's on-call status.
5. Both transactions update different rows and commit.

If the DBMS provides snapshot isolation at the selected level, both transactions can read the same snapshot and never overwrite the same row. Yet after both commit, no doctor remains on call. This is write skew: each transaction individually verified the rule on the data it observed, yet their combined outcome violates the invariant.

For this invariant, operations affecting the aggregate rule must be coordinated. You can use `SERIALIZABLE` and retry rejected transactions, or lock a shared coordinating row before reading and modifying state. A constraint can directly protect the invariant if the data model can express that condition. Relying solely on a snapshot to keep read results stable is not enough.

## 9. Handling Aborted Transactions and Retries

At `SERIALIZABLE`, the DBMS may reject a transaction to eliminate a non-serializable schedule. Deadlocks can also cause a transaction to be chosen as a victim. Applications must treat these errors as expected outcomes of concurrency control.

When retrying is permitted, re-run the entire transaction unit from the start so all reads and decisions execute against fresh state. Do not re-run only the last statement, because data read by earlier statements may no longer be valid. Bound the number of attempts, apply suitable backoff, and return a clear error if attempts still fail.

Transactions with external side effects outside the database—such as sending emails, calling payment services, or publishing notifications—must be designed so retries do not duplicate side effects. You can persist the event to send inside the same transaction and delegate delivery to post-commit processing, such as a transactional outbox. Never execute a non-idempotent side effect mid-transaction when the transaction could be re-run.

## 10. Decision Process in a Real System

When designing a new feature or investigating a concurrency bug, follow this sequence:

1. Write the invariant as a testable assertion, such as `available_quantity >= 0` or enrollments not exceeding capacity.
2. Identify what data the decision depends on: a single row, a set of rows, or an aggregate across multiple tables.
3. List concurrency phenomena that could break the business logic: dirty read, non-repeatable read, phantom, lost update, or write skew.
4. Check whether the invariant can be protected by constraints, atomic updates, optimistic locking, or locking a coordinating row.
5. Select the lowest isolation level that still satisfies remaining requirements; if `SERIALIZABLE` is needed, explicitly design retry and conflict handling.
6. Verify documentation for the exact DBMS and real configuration. Confirm the isolation level actually applied to connections/transactions rather than relying on assumed defaults.
7. Measure lock wait times, deadlock rates, serialization failures, retries, and latency under representative load.

Concurrency testing must use multiple connections or truly overlapping transactions. Use barriers/latches in tests to force two transactions to read concurrently before proceeding to write. After each run, assert invariants against committed data. A test running transactions sequentially one after another proves nothing about behavior under contention.

Additionally, keep transactions short: do not wait for user input, make slow network calls, or hold locks while executing non-database work. Short transactions reduce contention windows across every isolation level.

## 11. Checklist Before Finalizing an Isolation Level

- [ ] Identified the specific invariant the business logic must protect.
- [ ] Determined whether the invariant depends on a single row or multiple rows.
- [ ] Decided whether reading stale data or changes between statements is acceptable.
- [ ] Evaluated lost updates and write skew, not just the three classic read anomalies.
- [ ] Checked whether constraints, atomic statements, optimistic locking, or coordinating locks can be used.
- [ ] Confirmed isolation level semantics on the exact DBMS and version in use.
- [ ] Defined how the application responds to waits, conflicts, or exhausted retries.
- [ ] Tested with concurrent transactions and verified invariants after commit.
- [ ] Measured impact on throughput, latency, and transaction abort rate.

Choosing a good isolation level means picking the right guarantee for a specific business rule at an acceptable operational cost. An isolation level name is only the starting point for reading semantics; the final decision must rest on invariants, data access patterns, DBMS mechanics, and concurrent test results.
