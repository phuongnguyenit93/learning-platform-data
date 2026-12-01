# Lost Update in the Read–Compute–Write Sequence

## 1. The Nature of a Lost Update Bug

A **lost update** is a concurrency anomaly that occurs when two transactions both rely on a previously read value, independently compute a new result, and write the data back. One transaction can overwrite the other's result, causing part of the valid changes to disappear from the final state.

Common interaction pattern:

```text
Read     -> Compute in application -> Write new value
  |                                      ^
  +-------- Another transaction interferes --+
```

Suppose an account's initial balance is 1,000:

- Transaction A wants to add 200.
- Transaction B wants to subtract 100.
- Both read the balance as 1,000.
- A computes 1,200; B computes 900.
- A writes 1,200, and then B writes 900.

If both changes must be applied, the correct result should be:

\[
1000 + 200 - 100 = 1100
\]

However, the final result is 900. A's addition of 200 was lost due to B's subsequent write. This is a lost update.

The key lies in the **read–compute–write sequence**: the application reads a value, takes that value outside the database to compute an absolute result, and then writes the computed result back. In the meantime, another transaction may have modified the data. The later write statement may be syntactically valid yet based on a stale input.

Lost updates do not only appear with balances. They can occur whenever multiple users edit inventory quantities, view counts, loyalty points, usage quotas, available seats, order statuses, or any value read by an application and overwritten with a pre-computed result.

## 2. Illustrative Data Model

We use PostgreSQL to illustrate with a small accounts table. Initial data:

| account_id | owner_name | balance |
| ---: | --- | ---: |
| 101 | An | 1000 |
| 202 | Binh | 500 |

Two independent database sessions will concurrently access account 101. A represents an adjustment increasing the balance by 200; B represents an adjustment decreasing the balance by 100.

Create the table in a practice database:

```sql
DROP TABLE IF EXISTS public.wallets;

CREATE TABLE public.wallets (
    account_id BIGINT PRIMARY KEY,
    owner_name TEXT NOT NULL,
    balance BIGINT NOT NULL CHECK (balance >= 0)
);

INSERT INTO public.wallets (account_id, owner_name, balance)
VALUES
    (101, 'An', 1000),
    (202, 'Binh', 500);
```

`DROP TABLE` statements are only for practice databases because they delete any table with the same name and its existing data. In a real database in active use, do not run this initialization snippet.

A row can be read by multiple transactions. Two transactions reading concurrently does not cause a lost update immediately; the problem arises when each transaction uses the read result as the basis to write a new value that is incompatible with the other's update.

## 3. Reproducing a Lost Update Step by Step

To see the bug clearly, two separate PostgreSQL connections are needed, called **Session A** and **Session B**. Two terminal windows can connect to the same database, but they must be two different backend sessions.

### 3.1. Operation Sequence in the Execution Schedule

Suppose the application does not send the addition/subtraction directly to the database. Instead, it reads the balance and computes the result at the application layer.

| Step | Session A | Session B |
| ---: | --- | --- |
| 1 | Read balance = 1000 | |
| 2 | | Read balance = 1000 |
| 3 | Compute 1000 + 200 = 1200 | |
| 4 | | Compute 1000 − 100 = 900 |
| 5 | Write balance = 1200 | |
| 6 | Commit | |
| 7 | | Write balance = 900 |
| 8 | | Commit |

The read/write schedule can be represented as:

```text
T_A:  r_A(X=1000) ---- compute 1200 ---- w_A(X=1200) ---- COMMIT
T_B:       r_B(X=1000) ---- compute 900 ---------------- w_B(X=900) ---- COMMIT
```

Both transactions read the same initial value. Transaction B writes an absolute value computed from 1,000, so when B writes 900 after A, A's result of 1,200 is lost.

This is an anomaly involving both read–write (RW) and write–write (WW) relationships: B reads X before A writes X; afterward both transactions write X. Looking only at the order of SQL write statements is not enough to understand the bug; you must also look at **which value was read and used to compute the result**.

### 3.2. Running with Two PostgreSQL Sessions

First reset the data to its initial state:

```sql
UPDATE public.wallets
SET balance = CASE account_id
    WHEN 101 THEN 1000
    WHEN 202 THEN 500
END
WHERE account_id IN (101, 202);
```

Open two separate `psql` windows. In both, confirm they share the same database but have different PIDs:

```sql
SELECT current_database(), pg_backend_pid();
```

If both PIDs are identical, you are operating on the same connection and have not reproduced two independent transactions.

**Session A:**

```sql
BEGIN;

SELECT balance
FROM public.wallets
WHERE account_id = 101;
-- Returns 1000.
```

A keeps the transaction open without writing yet. Switch to **Session B**:

```sql
BEGIN;

SELECT balance
FROM public.wallets
WHERE account_id = 101;
-- Also returns 1000.
```

Now at the application layer, A computes 1,200; B computes 900. To simulate the application sending the computed value, run in **Session A**:

```sql
UPDATE public.wallets
SET balance = 1200
WHERE account_id = 101;

COMMIT;
```

Then in **Session B**, write the value B computed from the stale read:

```sql
UPDATE public.wallets
SET balance = 900
WHERE account_id = 101;

COMMIT;
```

Check the result:

```sql
SELECT account_id, balance
FROM public.wallets
WHERE account_id = 101;
```

The result is 900, whereas if both adjustments had been applied it should be 1,100. A's addition of 200 was overwritten.

### 3.3. Why Can Two UPDATE Statements Still Run Sequentially and the Bug Still Occur?

PostgreSQL uses row locking to coordinate two `UPDATE` statements on the same row. In the experiment above, B only writes after A has committed, so the two writes do not necessarily run concurrently at the storage layer. However, **B read and computed its result beforehand**. Locks taken when executing the write statement cannot infer on their own that the value 900 was computed by the application from a stale balance of 1,000.

Therefore, two issues must be separated:

- Write locks coordinate permission to modify a row while the update statement is running.
- Protecting a read–compute–write sequence requires either checking or recomputing data on the appropriate state, or detecting that the version read by the application has changed.

Row locking at write time, by itself, does not guarantee that every decision made earlier remains valid.

## 4. Lost Update and Similar Anomalies

### 4.1. Lost Update Differs from Dirty Read

A **dirty read** occurs when a transaction reads data written by another transaction that has not yet committed. If the writing transaction later rolls back, the reading transaction used a value that never became committed data.

A lost update does not require any transaction to read uncommitted data. In the example above, both A and B read the committed value 1,000. Subsequent writes using results computed from the stale value caused an update to be lost.

### 4.2. Lost Update Differs from Non-Repeatable Read

A **non-repeatable read** occurs when a transaction reads the same row twice and receives two different values because another transaction committed an update in between.

A lost update can occur even when a transaction reads only once. B reads 1,000 once, computes 900, and writes 900 after A has written 1,200. The core issue is that B writes using a result computed from a stale value.

### 4.3. Lost Update Differs from Write Skew

**Write skew** typically involves transactions reading a shared dataset or condition and then writing to different rows. Each transaction may not overwrite the same row, yet combining their outcomes can break a multi-row invariant.

A typical lost update involves two transactions writing the same data item, where the later write disregards an earlier change. Both are concurrency anomalies, but their solutions and dependency structures can differ.

| Phenomenon | Typical Relationship | Main Issue |
| --- | --- | --- |
| Dirty read | Uncommitted write → read | Reading a value that may be rolled back |
| Non-repeatable read | Read → other transaction writes/commits → re-read | Same transaction sees different values |
| Lost update | Two transactions read stale value then write computed results | An update is overwritten |
| Write skew | Read shared condition, write different rows | Cross-row invariant is broken |

## 5. Ways to Prevent Lost Updates

There is no single solution suited to every system. The choice depends on whether complex computation is needed in the application, contention levels, retry capability, and the DBMS's protection level.

### 5.1. Method 1 — Move the Calculation into an Atomic UPDATE Statement

For simple increments/decrements, a clean and safe approach is letting the database compute from the current row value rather than sending an absolute value computed in the application.

Instead of:

```text
balance = value just read from database + delta
UPDATE balance = new absolute value
```

use:

```sql
UPDATE public.wallets
SET balance = balance + 200
WHERE account_id = 101;
```

And the other transaction uses:

```sql
UPDATE public.wallets
SET balance = balance - 100
WHERE account_id = 101
  AND balance >= 100;
```

PostgreSQL coordinates updates on the row. Under `READ COMMITTED`, if one transaction's `UPDATE` has to wait for another transaction updating the same row to commit, PostgreSQL can re-check the current row and evaluate `balance = balance + ...` based on the newly updated value. Thus, with A adding 200 and B subtracting 100, the result will be 1,100.

**Check affected row count:** the debit statement might update 0 rows because the account does not exist or has insufficient balance. The application must check the number of returned rows and treat that case as a business failure. If this statement is part of a multi-step transaction, roll back when the condition is not met.

Complete example:

```sql
BEGIN;

UPDATE public.wallets
SET balance = balance + 200
WHERE account_id = 101
RETURNING balance;

-- Only commit if other business operations also succeed.
COMMIT;
```

For the debit statement:

```sql
BEGIN;

UPDATE public.wallets
SET balance = balance - 100
WHERE account_id = 101
  AND balance >= 100
RETURNING balance;

-- If UPDATE returns no rows, the application must ROLLBACK.
COMMIT;
```

The SQL snippet is a template for the success path; the application must check the result before deciding to commit.

**When to use:** updating counters, incrementing/decrementing inventory, adjusting points or balances whose formula can be expressed directly in SQL.

**Limitations:** if the application must read multiple rows, apply complex logic, or validate rules involving multiple objects, a single `UPDATE` expression may not suffice. Additional locks, constraints, version checks, or an appropriate isolation level will be needed.

### 5.2. Method 2 — Pessimistic Locking with SELECT FOR UPDATE

If the application needs to read data, compute, and decide on multiple operations, it can lock rows before reading so other transactions cannot modify them until the current transaction ends.

Template:

```sql
BEGIN;

SELECT account_id, balance
FROM public.wallets
WHERE account_id = 101
FOR UPDATE;

-- The application reads the value within the current transaction and computes.
-- Then update based on the locked value.
UPDATE public.wallets
SET balance = balance + 200
WHERE account_id = 101;

COMMIT;
```

`FOR UPDATE` acquires a row lock. If another transaction attempts to update or acquire a conflicting lock on the same row, it must wait for the current transaction to commit or roll back. Consequently, another transaction cannot interleave between this transaction's locked read and update in a way that causes a stale write on the same row.

#### Two-Session Experiment

Reset account 101's balance to 1,000. In **Session A**:

```sql
BEGIN;

SELECT balance
FROM public.wallets
WHERE account_id = 101
FOR UPDATE;
-- 1000. Keep the transaction open.
```

In **Session B**:

```sql
BEGIN;

UPDATE public.wallets
SET balance = balance - 100
WHERE account_id = 101
RETURNING balance;
-- The statement must wait for the lock.
```

Return to **Session A** and update:

```sql
UPDATE public.wallets
SET balance = balance + 200
WHERE account_id = 101;

COMMIT;
```

After A commits, B proceeds. Under `READ COMMITTED`, the expression `balance = balance - 100` applies to the current value, and the expected final result is 1,100. B can commit and query to verify.

**When to use:** multi-step workflows that must read and then update the same group of rows, or business flows needing to reserve/hold resources before proceeding.

**Costs and caveats:** locks can force other transactions to wait, reducing concurrency. Holding transactions open too long increases wait times and deadlock risk. When locking multiple rows, acquire them in a consistent order (e.g., ascending `account_id`) to reduce wait cycles.

### 5.3. Method 3 — Optimistic Locking with a Version Column

When contention is infrequent or locking while a user is thinking is undesirable, **optimistic locking** can be used. Each row has a version number; when the application updates, it writes only if the version is still the same as when it was read.

Add a `version` column:

```sql
ALTER TABLE public.wallets
ADD COLUMN version BIGINT NOT NULL DEFAULT 0;
```

The application reads:

```sql
SELECT account_id, balance, version
FROM public.wallets
WHERE account_id = 101;
```

Suppose it receives `balance = 1000`, `version = 0`. The application computes the new value as 1,200. When writing, it includes the expected version:

```sql
UPDATE public.wallets
SET balance = 1200,
    version = version + 1
WHERE account_id = 101
  AND version = 0
RETURNING balance, version;
```

If another transaction already modified the row and incremented version to 1, the statement above affects 0 rows. The application knows the data has changed and **does not overwrite** the new result with a value computed from the stale version.

Diagram:

```text
Application reads (balance=1000, version=0)
                |
                v
Compute new result
                |
                v
UPDATE ... WHERE version=0
                |
        +-------+-------+
        |               |
   1 row returned    0 rows returned
        |               |
        v               v
     Success        Version conflict
                        |
                        v
                 Re-read and handle
```

**When to use:** edit forms, configuration documents, profile info, or operations where users may keep data open for a long time before clicking save.

**Caveats:** every relevant write path must obey the version mechanism. If another program modifies data without incrementing `version`, optimistic locking will fail to detect that change. The version must also be checked alongside the identifier condition, and the application must report the conflict or handle retries appropriately rather than silently overwriting.

### 5.4. Method 4 — Use an Appropriate Isolation Level, Especially SERIALIZABLE

The `SERIALIZABLE` isolation level aims to ensure that the outcome of committed transactions is equivalent to a valid serial execution order. If PostgreSQL detects a dependency structure that risks forming a non-serializable schedule, it can abort one transaction with a serialization error.

Example:

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT balance
FROM public.wallets
WHERE account_id = 101;

-- Application validates, computes, and updates.
UPDATE public.wallets
SET balance = balance + 200
WHERE account_id = 101;

COMMIT;
```

At this level, the application must handle serialization errors (SQLSTATE `40001`) by **retrying the entire transaction from the beginning**, including reads and checks. Re-running only the last statement is insufficient because initial decisions may have relied on a stale snapshot.

`SERIALIZABLE` does not mean all transactions are physically queued to run one after another. PostgreSQL can let them execute overlappingly and detect conflicting dependencies; some transactions must be aborted to ensure committed results remain equivalent to a serial schedule.

**When to use:** business invariants spanning multiple rows or multiple queries, where accurately locking all objects is difficult or error-prone.

**Costs:** serialization errors and retries can occur; under high load, monitor retry rates, choose bounded retry points, and ensure side effects outside the database are not executed repeatedly.

### 5.5. Choosing a Mitigation by Scenario

| Mitigation | How It Protects | Suitable When | Trade-offs |
| --- | --- | --- | --- |
| In-DB computed UPDATE | Relies on current row value | Simple increments/decrements on a single row | Does not replace cross-row business checks |
| SELECT FOR UPDATE | Locks before reading and computing | Need to read then update a group of rows | Lock waiting, reduced throughput |
| Optimistic version | Writes only if version is unchanged | Low contention, long user interactions | Must handle conflicts and all write paths must increment version |
| SERIALIZABLE | Detects schedules risking non-serializability | Complex invariants across multiple data items | Serialization errors, must retry entire transaction |

Do not pick a higher isolation level just because the name sounds safer. Start from **business invariants**, actual read/write operations, how the application uses data, and the cost of waiting or retrying.

## 6. How to Audit an Application for Lost Update Risk

When reviewing an update flow, look for the following sequence:

```text
1. SELECT a value.
2. Pass the value to the application.
3. Application computes a new result.
4. UPDATE writes the absolute result into the row.
```

An illustrative code snippet:

```java
Account account = repository.findById(id);
long newBalance = account.getBalance() + adjustment;
repository.updateBalance(id, newBalance);
```

If another transaction modifies the account between `findById` and `updateBalance`, `newBalance` may no longer be based on the latest balance. This pattern is not guaranteed to fail on every run; it is **at risk** if two threads can interleave and the update checks neither a version nor a lock.

Warning signs to watch for:

- `UPDATE ... SET value = :calculatedValue` statements receiving an absolute value from the application.
- Reading and writing located in two separate transactions.
- A screen or API holding data for a long time before sending the save command.
- Absence of a version column, predicate on the read value, locking, or suitable isolation mechanism.
- When 0 rows are updated, the application ignores it without reporting a conflict.
- Retries merely re-send the old write command without re-reading and recomputing.

Conversely, a direct `UPDATE SET value = value + delta` statement in the database can avoid this form of lost update for a single row, though constraints, conditions, and interactions with other related data still need to be checked.

## 7. Lost Updates in Other Business Domains

### 7.1. Inventory

Initial stock is 50. Two staff members both read 50. Staff A sells 8 and writes 42; Staff B sells 5, also computes from 50, and writes 45. The result 45 loses the reduction of 8.

Safe way to update sold quantity:

```sql
UPDATE inventory
SET quantity = quantity - 5
WHERE product_id = 9001
  AND quantity >= 5
RETURNING quantity;
```

If the update returns no rows, stock is insufficient or the product ID is invalid. The system must not proceed to confirm the order as if inventory deduction succeeded.

### 7.2. View Counters or Event Counts

Suppose a counter starts at 100, and two requests both read 100 and write 101. The result can be 101 instead of 102 if both use absolute assignment.

Use the statement:

```sql
UPDATE article_stats
SET view_count = view_count + 1
WHERE article_id = 42;
```

The database coordinates increments on the same row. When event volume is very high, consider sharded counters, batching, or dedicated event-processing systems; those optimizations must still preserve the chosen consistency goal.

### 7.3. Editing a Profile Across Multiple Tabs

One person opens the same profile in two tabs. Tab A changes the phone number; Tab B changes the address. If both submit the entire record with values read at the start of the session, the tab saved later can overwrite the field updated by the other tab.

A `version` column or an appropriate per-field update mechanism helps detect conflicts. The system can prompt the user to reload the latest version, compare changed fields, or perform a controlled merge.

## 8. Frequently Asked Questions

### If two transactions only read and then one transaction writes, is there a lost update?

Not necessarily. A typical lost update requires competing write results where one result was computed from stale data. A read-only transaction can create an RW dependency, but if it does not write back a stale value, no update is lost in the usual sense.

### Does PostgreSQL READ COMMITTED always prevent lost updates?

We cannot conclude that. PostgreSQL coordinates concurrent updates on the same row, and in some situations `UPDATE` re-evaluates conditions on the latest row version. However, if the application already read a stale value, computed an absolute number itself, and later writes that number, it can still overwrite another transaction's change. The read–compute–write pattern in the example must be protected at the application or transaction level.

### Can this be solved by increasing timeouts?

No. Timeouts adjust wait duration; they do not fix how the application computes values from stale data. You can lengthen timeouts, yet overwrites will still happen if the read–compute–write sequence is unprotected.

### Is locking at the UPDATE statement alone sufficient?

Not in every situation. The database locks the row to execute the update, but if the absolute value was pre-computed from an earlier read, locking at write time cannot know that the calculation should have incorporated a prior change. Use an update expression on the current value, lock before reading/computing, or check a version column.

### Should every failed transaction be retried?

Do not retry blindly. Only retry retryable errors, with a bounded retry count and appropriate backoff. For serialization errors, re-run the entire transaction to obtain a fresh snapshot and decision. For optimistic version conflicts, you may need to reload and ask the user to confirm changes. Actions outside the transaction such as sending emails or calling APIs need idempotency mechanisms to avoid duplicate side effects.

## 9. Practice Exercises

### Exercise 1 — Predict the Outcome

Initial balance is 500. Two sessions both read 500. A adds 70; B subtracts 40. Both write absolute results computed from the initial value. If A writes first and B writes second, what is the final balance? If both adjustments were applied properly, what should the result be?

**Hint:** distinguish the actual final balance from the result of applying business addition/subtraction.

### Exercise 2 — Fix the SQL Statement

Application code reads inventory quantity, computes `newQuantity = oldQuantity - orderQuantity`, and then calls:

```sql
UPDATE inventory
SET quantity = :newQuantity
WHERE product_id = :id;
```

Write an in-database direct update with a sufficient-inventory condition, and explain why the application must check the returned row count.

### Exercise 3 — Design Optimistic Locking

A `documents` table has `document_id`, `content`. Add a `version` column, write a `SELECT` statement to fetch the version, and then write an `UPDATE` that succeeds only if `version` still equals the value the application read.

### Exercise 4 — Compare Two Solutions

For a money transfer flow that needs to lock two accounts and then calculate a fee based on balance, compare `SELECT FOR UPDATE` with `SERIALIZABLE`. Consider lock scope, retry capability, transaction duration, and logic complexity.

## 10. Conclusion

Lost updates arise when an application holds onto a read value, computes outside the database, and writes an absolute result after another transaction has already modified the same data. To prevent the bug, pick a technique suited to the operation: **updates using expressions on the current value** for simple increments/decrements; **locking rows before reading** when a multi-step decision sequence is needed; **optimistic versioning** when detecting changes from stale reads; and **`SERIALIZABLE` with full-transaction retries** when complex invariants must be protected.

When investigating, record the exact order of reads, computations, writes, and commits for each session. The final state only tells you which transaction won last; the execution schedule explains why the other change vanished and where protection should be placed.
