# What is a Transaction and Why Do Databases Need Concurrency Control?

## 1. A Problem Starting from a Business Operation

In an application, an operation that a user perceives as **a single action** often requires multiple data reads or writes. When transferring money, the system must debit the source account, credit the destination account, and record the result. When booking a ticket, the system must verify seat availability, hold or sell the seat, and create an order. When creating a purchase order, the system may need to create the order, create the line items, and update inventory.

If only one statement succeeds while the others fail, the database can fall into an invalid state. If two users operate on related data simultaneously, having every statement execute successfully is still **not enough** to guarantee a correct business outcome.

Two needs arise at the same time:

- **Transaction:** groups related changes into a single unit of work with rules for completion or cancellation.
- **Concurrency control:** coordinates multiple concurrently active transactions so that data continues to satisfy business constraints.

For example, with two accounts A and B:

| Point in time | Balance A | Balance B | Total amount |
| --- | ---: | ---: | ---: |
| Initial | 1,000,000 | 200,000 | 1,200,000 |
| After transferring 300,000 from A to B | 700,000 | 500,000 | 1,200,000 |

If the system deducts 300,000 from A and then encounters an error before adding it to B, the total amount drops to 900,000. A transaction ensures that these two changes either both complete or both are rolled back. However, if two transfer commands **concurrently** deduct money from A, we also have to solve another question: does each command see and properly handle the effect of the other?

## 2. What is a Transaction?

A **database transaction** is a logical unit of execution consisting of one or more read/write operations, managed by a database management system (DBMS) according to the transactional guarantees it supports.

A basic lifecycle:

1. **Begin** the transaction, explicitly with a command such as `BEGIN` or implicitly via the connection's mechanism.
2. **Execute** data read/write statements.
3. **Complete with `COMMIT`** to accept the changes, or **cancel with `ROLLBACK`** to discard uncommitted changes within the transaction.
4. When an error, conflict, or deadlock occurs, the DBMS may force the transaction to abort; the application must handle it and may retry according to appropriate rules.

Illustrative SQL example:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 300000
WHERE id = 101;

UPDATE accounts
SET balance = balance + 300000
WHERE id = 202;

COMMIT;
```

The statements are within the same transaction on the same connection. If the application detects an invalid step, it must `ROLLBACK` instead of `COMMIT`. This SQL snippet only expresses the **transaction boundary**; a real-world implementation must also verify that the account exists, the balance is sufficient, and the number of updated rows is as expected (see section 9).

### 2.1. How Is a Transaction Different from a Single SQL Statement?

A single `UPDATE` statement is usually also executed by the DBMS inside a transaction, especially when **autocommit** mode is enabled. However, multiple SQL statements run sequentially in autocommit typically belong to **multiple independent transactions**, so the success of the first statement does not depend on the success of subsequent statements.

| Case | What happens |
| --- | --- |
| `UPDATE A` succeeds and auto-commits, `UPDATE B` fails | The change on A may already be committed; it cannot be undone by rolling back statement B. |
| `BEGIN` → `UPDATE A` → `UPDATE B` → `ROLLBACK` | Uncommitted changes from both statements in the transaction are discarded. |
| `BEGIN` → `UPDATE A` → `UPDATE B` → `COMMIT` | Both changes are accepted as a single transactional unit. |

A transaction **does not necessarily correspond to an HTTP request** or a single function in source code. Actual boundaries are established by the application and the DBMS. Nor does a transaction automatically cover emails, partner APIs, or external payment systems just because they are invoked within the same function.

### 2.2. "Success" Has Multiple Layers of Meaning

- **Statement execution succeeded:** the DBMS accepted and executed the statement, though it may have updated zero rows.
- **Transaction commit succeeded:** the DBMS confirmed committing the transaction according to the durability guarantees of the active configuration.
- **Business operation succeeded:** all necessary conditions—such as sufficient balance, an existing recipient, and no duplicate request processing—are satisfied.

Therefore, an `UPDATE ... WHERE id = ?` returning **0 affected rows** can be a business error, even when the SQL statement reports no error.

## 3. The Four ACID Properties

ACID is a way of expressing the foundational guarantees typically expected of relational transactions. Each property addresses a different category of risk.

### 3.1. Atomicity

A transaction's changes are treated as an **all-or-nothing** unit with respect to committing. It prevents situations where part of the changes is committed while the rest of the same transaction is discarded.

In the money transfer example, if the credit step cannot complete, the transaction must roll back the uncommitted debit change. Atomicity does not mean that internal steps must run simultaneously in a single instant, but rather governs the final outcome when the transaction is accepted or aborted.

### 3.2. Consistency

A valid transaction must transition data from one state that satisfies all rules to another state that also satisfies those rules. These rules may include:

- DBMS constraints: primary keys, foreign keys, `UNIQUE`, `CHECK`, `NOT NULL`.
- Business invariants: non-negative inventory, money neither created nor destroyed in an internal transfer, each seat having only one valid owner.

**The DBMS cannot automatically infer all business rules.** Atomicity does not automatically make a transfer valid if the code deducts the wrong amount or transfers to a non-existent account. The application must validate conditions and use appropriate constraints; concurrency mechanisms must protect those conditions against other transactions.

"Consistency" in ACID is also not completely synonymous with "strong consistency" or "eventual consistency" when discussing distributed systems.

### 3.3. Isolation

When multiple transactions run concurrently, one transaction must not observe or affect another in ways that exceed the chosen **isolation level**.

Lower isolation levels generally permit more execution schedules, but the application must account for additional anomalies. The highest level in the **serializable** sense requires that the outcome of committed transactions be equivalent to a valid serial execution order; this **does not mean the DBMS is forced to run transactions one at a time**.

Isolation is the central focus when studying concurrency control.

### 3.4. Durability

After `COMMIT` is confirmed, committed changes must survive the failures covered by the DBMS's durability guarantees and configuration. Systems typically use write-ahead logging (*write-ahead log*), durable writes, and recovery mechanisms to achieve this.

An important distinction: a **successful commit** does not by itself guarantee that data has immediately appeared on every *read replica* or in every external system. Replica synchronization, durable write settings, and recovery mechanisms affect the actual scope of the commitment.

| Property | Question to answer | Example |
| --- | --- | --- |
| Atomicity | If one step fails, what happens to the remaining steps? | Debiting and crediting must either both commit or both roll back. |
| Consistency | Does the result satisfy data/business constraints? | Do not sell more than the available inventory quantity. |
| Isolation | How do two overlapping transactions affect each other? | Two orders do not both "claim" the same last ticket. |
| Durability | Does committed data survive a crash? | A committed order remains intact after system recovery. |

## 4. Why Must Databases Handle Concurrency?

Real-world systems serve many users, services, and background jobs. Within the same time window, there may be hundreds of requests checking balances, processing payments, updating inventory, and generating reports. Even when an application runs across multiple servers, operations can still end up reading or writing the same set of records.

**Concurrency** means tasks have overlapping execution lifetimes and their steps can interleave. **Parallelism** means steps actually execute at the same instant across multiple processing resources. A single-core CPU system can still handle concurrency by switching between tasks; a multi-core DBMS can be both concurrent and parallel.

DBMSs enable concurrency for critical benefits:

- **Throughput:** processing more transactions per unit of time.
- **Latency and resource utilization:** while one query waits on I/O or locks, another independent query can make progress.
- **Multi-user responsiveness:** avoiding queuing every request across the entire system into a single serial line.
- **Scalability:** transactions on independent data can generally proceed with less interference than transactions contending on the same records.

However, interleaving order can alter results. A DBMS must balance **transaction progress** against **data correctness**.

### 4.1. An Interleaved Execution Schedule

Suppose a product has an inventory of **1**. Two transactions T1 and T2 both process an order for one unit of that product, and the application uses a "read, compute in app, then write" approach:

| Step | Transaction T1 | Transaction T2 |
| ---: | --- | --- |
| 1 | Read inventory = 1 | |
| 2 | | Read inventory = 1 |
| 3 | Decide to accept order | |
| 4 | | Decide to accept order |
| 5 | Write inventory = 0; create order 1 | |
| 6 | | Write inventory = 0; create order 2 |
| 7 | Commit | Commit |

In the end, **two orders are accepted even though there is only one item**. An inventory value of 0 does not reveal at all that one extra order was oversold. Both transactions may have used `BEGIN` and `COMMIT`; simply having transactions is not enough, because the business decision relied on two reads of the same stale data.

A common safeguard is to place the check condition and inventory deduction **within the same atomic write statement**:

```sql
UPDATE inventory
SET available = available - 1
WHERE product_id = 42
  AND available >= 1;
```

The application confirms the order only when the number of updated rows equals 1; if it is 0, it reports out-of-stock and does not create the order. When two transactions contend on the same row, the DBMS must serialize or detect the write conflict using its concurrency mechanism so that both conditional deductions cannot succeed on a single unit of stock. The entire stock deduction and order creation must still reside within the same transaction to prevent a partial state.

This example shows that **atomicity of a conditional write statement** is a powerful tool, though it does not replace choosing proper transaction boundaries and checking results.

## 5. Schedules, Serial Execution, and Serializability

A **schedule (history)** describes the ordering of operations across transactions, such as reading X, writing X, commit, or rollback.

- **Serial schedule:** T1 finishes before T2 starts, or vice versa; the steps of the two transactions do not interleave.
- **Interleaved schedule:** some steps of T1 and T2 are executed interspersed with one another.
- **Serializable schedule:** despite interleaving, the observable effect of committed transactions is equivalent to a valid serial schedule.

Interleaved schedules are not inherently wrong. For instance, a transaction updating customer A's profile and a transaction updating customer B's profile may not conflict. Conversely, two transactions modifying the same balance require careful coordination.

Consider X initially equal to 100:

- T1 increases X by 20.
- T2 increases X by 10%.

If executed serially, T1 then T2 yields **132**; T2 then T1 yields **130**. But if T1 and T2 both read X = 100, and then T1 writes 120 while T2 writes 110, the final result **110** fails to reflect both changes. This is an example of a **lost update**.

The core of concurrency control is ensuring that read/write conflicts are handled according to the desired guarantees, even while the DBMS allows independent work to interleave.

## 6. Concurrency Anomalies When Transactions Overlap

### 6.1. Dirty Read — Reading Uncommitted Data

1. T1 updates a product's price from 100 to 120 without committing yet.
2. T2 reads the price 120.
3. T1 rolls back, meaning the change to 120 was never committed.

T2 used unconfirmed data. If T2 makes decisions based on it, the application can produce incorrect outcomes. The common `READ COMMITTED` level prevents reading uncommitted data; one should not assume every DBMS allows dirty reads even under `READ UNCOMMITTED`.

### 6.2. Non-Repeatable Read — Re-Reading the Same Row Sees a Different Value

1. T1 reads account A's balance = 100.
2. T2 updates A = 120 and commits.
3. Within the same transaction, T1 reads A again and sees 120.

Two reads of the **same row** return different values because T2 committed in between. This behavior may be normal in some applications, but it is dangerous when T1 assumes the initial value stays stable throughout its business decision.

### 6.3. Phantom Read — Re-Reading a Result Set Sees "New/Missing Rows"

1. T1 queries: `SELECT COUNT(*) FROM orders WHERE status = 'PENDING'` and gets 3.
2. T2 inserts a new order with `status = 'PENDING'` and commits.
3. T1 runs the same predicate again and gets 4.

The difference from a non-repeatable read is that **the set of rows matching the query condition changes**, rather than just a value within the same row. How DBMSs use MVCC or index-range locking to handle phantoms depends on the engine and isolation level.

### 6.4. Lost Update — One Update Overwritten by Another

1. T1 reads reward points = 100.
2. T2 also reads reward points = 100.
3. T1 adds 20 and writes 120.
4. T2 adds 10 to the stale value and writes 110.

T1's addition of 20 is lost. This anomaly typically stems from **read → compute in application → overwrite** without checking whether the record has changed.

Remedies depending on the case include atomic updates like `SET points = points + 10`, locking the row on read for modification, using a version column for optimistic locking, or choosing an appropriate isolation level. One must not assume that `READ COMMITTED` alone prevents all cases of lost update.

### 6.5. Write Skew — Transactions Modify Different Rows but Together Break an Invariant

Suppose **at least one doctor must remain on call**. Both A and B are currently on call:

1. T1 checks and sees A and B are on call, so it decides to take A off call.
2. T2 also checks and sees both are on call, so it decides to take B off call.
3. T1 updates `A.on_call = false`; T2 updates `B.on_call = false`.
4. Both commit, resulting in no one on call.

The two transactions update **two different rows**, so merely detecting conflicts when writing the exact same row can be insufficient. Some snapshot isolation implementations still permit write skew. Protection may require `SERIALIZABLE` with retry handling, locking on a shared resource, or restructuring the invariant into a DBMS-enforced constraint.

### 6.6. Deadlocks and Lock Waits

A deadlock is not an incorrect read value, but a situation where transactions wait on each other in a cycle:

- T1 holds lock A and wants lock B.
- T2 holds lock B and wants lock A.
- Neither can proceed without a resolution mechanism.

The DBMS typically detects deadlocks and aborts one transaction to break the wait cycle. Applications must understand that this error can occur even with sound business design and should retry the **entire transaction** when the operation is safe to retry. Acquiring locks in a consistent order and keeping transactions short help reduce deadlock probability.

## 7. Transaction Isolation Levels: Choosing the Right Guarantees

The SQL standard defines four well-known isolation level names. They describe observable behaviors, but actual implementations and prevented anomalies **differ across PostgreSQL, MySQL/InnoDB, SQL Server, Oracle, and other engines**.

| Isolation level | Dirty read | Non-repeatable read | Phantom read | General meaning |
| --- | --- | --- | --- | --- |
| `READ UNCOMMITTED` | Possible in the standard model | Possible | Possible | Permits weak visibility; many engines still prevent dirty reads. |
| `READ COMMITTED` | No | Possible | Possible | Reads only committed data; separate reads may see different snapshots. |
| `REPEATABLE READ` | No | No for data already read under this level's guarantee | Still permitted by the SQL standard; actual behavior depends on engine | Keeps related reads consistent, but does not by default prevent all write skew. |
| `SERIALIZABLE` | No | No | No | Outcome of committed transactions must be equivalent to a valid serial order. |

This table is a **conceptual model for learning**, not an exact specification for every DBMS version. For example, a system using consistent snapshots may avoid seeing phantoms across repeated snapshot reads yet still permit write skew. The name `REPEATABLE READ` does not by itself prove that a sequence of reads followed by writes is serializable.

Stronger isolation levels may introduce lock waits, conflicts, or retry-requiring errors depending on the engine. Choosing a level should start from **business invariants** and unacceptable outcomes, then be verified against the specific DBMS.

### 7.1. Snapshots and Data Visibility

A transaction does not necessarily read the "latest global value" at every instant. With versioning mechanisms, a query can read committed versions matching its **snapshot**. Whether a snapshot is determined per statement or per transaction depends on the isolation level and DBMS.

As a result, a long-running read transaction need not block many write transactions. However, a stable snapshot **does not automatically guarantee** that multiple decisions based on the same global condition are safe when they write to different rows.

### 7.2. When to Consider Serializable?

Serializable is useful when results must match a serial transaction order, such as protecting complex multi-row conditions that are difficult to express with a single conditional update. Turning it on does not mean every SQL statement or business logic is automatically right: the DBMS only protects execution equivalence, while the application must still enforce the proper rules.

In some systems, two concurrent transactions are each valid individually but cannot both commit under the current schedule. The DBMS raises a serialization failure error. The application must **retry the entire transaction**, re-read the data, and recompute the decision; it cannot simply re-send a `COMMIT` statement.

## 8. How Do DBMSs Control Concurrency?

### 8.1. Pessimistic Locking

A DBMS can acquire locks to prevent or delay conflicting operations. Locks may be placed at the row level, index range level, table level, or on other objects depending on the DBMS and query.

If a business flow needs to read a row, make a decision, and then update that same row, some systems support reading with locking intent:

```sql
BEGIN;

SELECT available
FROM inventory
WHERE product_id = 42
FOR UPDATE;

-- The application checks the condition and updates within the same transaction.

COMMIT;
```

`FOR UPDATE` and lock scopes are common SQL examples; exact syntax and behavior depend on the database engine. A row lock does not inherently protect every condition involving a **multi-row set**. If a query finds no rows, "locking non-existent rows" also requires separate consideration.

Pros: clearly expresses exclusive intent over locked resources. In return, other transactions may have to wait; long transactions cause contention and increase deadlock risk.

### 8.2. MVCC — Multi-Version Concurrency Control

**Multi-Version Concurrency Control (MVCC)** maintains or manages multiple logical versions of a record so read queries can observe an appropriate version instead of always blocking one another with traditional read/write locks.

Imagine record X changing:

```text
Previously committed version: X = 100
T2 creates new version:       X = 120
T2 commits
T1 reading older snapshot:    may still see X = 100
T3 starting new snapshot:     may see X = 120
```

Which version is visible depends on the snapshot and isolation level. MVCC **does not mean all write transactions are allowed to write freely**: write-write conflicts still need coordination, and certain anomalies such as write skew can still occur.

### 8.3. Optimistic Concurrency Control

When conflicts are relatively rare, an application can read data along with a version number, compute updates, and write only if the version **is still the same as when read**:

```sql
UPDATE customer_profiles
SET display_name = :new_name,
    version = version + 1
WHERE id = :customer_id
  AND version = :version_read_before;
```

- If **1 row** is updated, the version condition matched.
- If **0 rows** are updated, the data may have been modified or the record may no longer exist; the application must re-read, resolve the conflict, or return an appropriate error.

This prevents blind overwrites, though it does not automatically solve all multi-row invariants. One should not assume "optimistic" is always faster than "pessimistic"; actual performance depends on contention levels and retry costs.

### 8.4. Data Constraints and Conditional Write Statements

Many issues should be blocked as close to the data as possible:

| Invariant | Commonly useful tool |
| --- | --- |
| One email belongs to only one account | `UNIQUE(email)`, handling constraint violation errors. |
| Non-negative balance/inventory | `CHECK` if supported and appropriate, combined with `UPDATE ... WHERE amount >= ?`. |
| No child row pointing to a non-existent parent | `FOREIGN KEY`. |
| Modify data only if its version matches what was read | `UPDATE ... WHERE version = ?` and check affected row count. |
| One seat can only be booked once | Unique constraint by trip/seat or conditional status update; handle conflicts. |

DBMS constraints are advantageous because they remain enforced even when multiple write paths touch the data. However, keys and data models must accurately reflect real conditions, including states such as "cancelled", "reserved", or "paid".

## 9. Complete Example: Transferring Money Safely Against Failures and Contention

Suppose source account A wants to transfer `amount` to B. Minimum requirements:

1. `amount` is positive and represented with an exact monetary type such as integer minor units or an appropriate `DECIMAL`; avoid floating-point numbers for money.
2. A and B exist and are valid accounts; A has sufficient balance.
3. Debiting A and crediting B belong to the same transaction; there must be no separate commit step in between.
4. Concurrent requests deducting from A must not rely on the same stale balance to overdraw beyond what is allowed.
5. If the system may resend the same request due to a timeout, it must prevent **duplicate transfer processing** via a unique business request ID and appropriate idempotency mechanisms.

A conceptual flow:

```text
Begin transaction
    |
    v
UPDATE accounts
SET balance = balance - :amount
WHERE id = :source_id
  AND balance >= :amount

    |-- affected_rows != 1 --> ROLLBACK; report insufficient funds / missing source
    |
    v
UPDATE accounts
SET balance = balance + :amount
WHERE id = :destination_id

    |-- affected_rows != 1 --> ROLLBACK; report invalid destination
    |
    v
Insert transfer record / unique business key (if required)
    |-- constraint error --> ROLLBACK; handle duplicate request
    |
    v
COMMIT
    |
    v
Return success result
```

This is **pseudocode for transaction sequencing**, not an as-is runnable SQL script. All operations must share one transaction context; the application must handle exceptions, commit failures, and ambiguous commit outcomes caused by connection loss.

**Why is `UPDATE ... WHERE balance >= :amount` important?** The balance check and the deduction happen within the same write statement. Two transactions contending on record A cannot both deduct based on separate checks against a stale balance; the DBMS coordinates writes and checks according to its mechanism. `affected_rows` must be checked; if it is 0, B must not be credited.

**What if A and B are updated in opposite orders between two transactions?** A deadlock is possible. A rule that locks in a fixed identifier order can reduce deadlocks; the application still needs bounded retry handling.

**What if a customer clicks the transfer button twice?** ACID protects the atomicity of **a single execution**, not automatically recognizing two HTTP requests as the same business intent. A unique key on `transfer_request_id` and logic returning the result of the already-processed request help avoid duplicate transfers.

**What if transferring between two banks or calling an external payment gateway?** A local transaction in one DBMS cannot automatically roll back side effects already completed at another service. That scenario requires additional cross-system coordination mechanisms such as idempotency, outbox, business state machines, or sagas depending on requirements.

## 10. Common Mistakes

### "Having `BEGIN` and `COMMIT` makes everything safe"

The misconception is that transaction ACID guarantees and concurrency control logic solve related but distinct problems. A transaction can be atomic while the application still reads stale data, miscomputes, or breaks invariants under concurrent execution. Isolation levels, locks, conditional updates, and constraints must all be considered.

### "Using `SELECT` to check before `INSERT` is enough"

Two transactions can both observe "does not exist yet" and then both insert. When uniqueness is required, use a `UNIQUE` constraint and handle race-condition errors. Pre-reading can help produce user-friendly messages, but it is not a final line of defense.

### "With MVCC, there are no locks and no conflicts"

MVCC allows read/write sessions to operate more efficiently in many cases; it does not eliminate conflicts when multiple transactions modify the same data or make decisions based on the same invariant.

### "Serializable means no retries are needed"

Depending on the implementation, a DBMS may abort a transaction to preserve serializability. Applications must treat serialization/deadlock errors as normal occurrences and retry only when the operation can be safely repeated.

### "Rollback can undo everything executed inside a function"

A DBMS rollback does not recall sent emails, completed HTTP calls, deleted files, or transactions in another system. Keep DB transactions short, separate non-transactional side effects, and use reliable delivery mechanisms when needed.

### "Reading 0 rows or modifying 0 rows isn't an error, so just commit"

For operations such as debiting funds, reserving stock, bumping versions, or transitioning statuses, **0 rows** is usually a signal that preconditions no longer hold. Ignoring affected row counts can cause the program to report false success.

## 11. Designing Practical Transaction Boundaries

A good boundary is typically wide enough to preserve **one business invariant**, yet short enough not to hold resources for too long.

Example of processing a simple order:

```text
Receive request
  -> validate format and required permissions
  -> BEGIN
  -> conditionally decrement inventory
  -> check updated row count
  -> create order and line items
  -> COMMIT
  -> return response / publish post-commit events reliably
```

Do not open a transaction and wait for user confirmation, make an unbounded slow API call, or perform heavy CPU work before committing. Holding locks for long durations increases wait times and deadlock likelihood.

Several operational considerations:

- **Autocommit:** understand library/ORM defaults; do not assume multiple statements automatically share a transaction unless configured.
- **Connection/transaction context:** statements that must share a transaction must use the same connection or framework-managed transaction context.
- **Timeouts and cancellation:** distinguish query timeout, lock timeout, transaction timeout, and connection errors; know when a transaction requires rollback.
- **Retry:** retry the **entire decision** after re-reading fresh data; bound retry counts and apply appropriate backoff. Do not blindly retry operations that produce non-idempotent side effects.
- **Access ordering:** when multiple transactions must lock multiple resources, try to follow a consistent order.
- **Observability:** monitor transaction duration, lock wait time, deadlock rate, serialization failures, and retry counts to identify contention hotspots.
- **Scope of guarantees:** check the exact semantics of isolation levels, locking, snapshots, and commits on the specific DBMS/version in use.

### 11.1. Does Savepoint Replace a Transaction?

Some DBMSs support `SAVEPOINT` and `ROLLBACK TO SAVEPOINT`, allowing part of uncommitted work to be rolled back **inside the active transaction**:

```sql
BEGIN;

UPDATE ...;

SAVEPOINT step_two;
-- Some operations may fail.
ROLLBACK TO SAVEPOINT step_two;

COMMIT;
```

This is a structural example; `UPDATE ...` is a placeholder, not a complete SQL statement. A savepoint does not turn the work before it into an independently committed transaction; everything still depends on the final commit. Support and error-handling rules after a savepoint vary by DBMS.

## 12. Choosing Solutions by Contention Pattern

| Scenario | Primary risk | Initial design direction |
| --- | --- | --- |
| Two people buy the last item simultaneously | Overselling inventory | Conditional inventory update, check affected rows, create order in the same transaction. |
| Two requests register an account with the same email | Duplicate data | `UNIQUE` constraint and handle insert conflict. |
| Two people edit a profile form simultaneously | Overwriting changes | Version column and optimistic locking, or explicit merge rules. |
| A money transfer involving two updates | Partial update; overdraft | Transaction, conditional update, result check, idempotency. |
| A decision based on a multi-row invariant | Write skew | Design shared constraint/lock or use serializable with retries. |
| Transactions writing multiple rows in different orders | Deadlock | Consistent locking order, short transactions, retry handling. |
| Reporting query needing a consistent view of data | Inconsistent reads | Consider snapshots appropriate for the DBMS and report semantics. |

There is no single "best for all problems" isolation level or locking style. Correctness comes from clearly stating **the conditions that must always hold**, identifying transactions that can contend, and selecting mechanisms the DBMS actually guarantees.

## 13. Self-Analysis of Three Scenarios

**Scenario A — Withdrawal:** an account has 500,000. Two requests to withdraw 400,000 both read the balance of 500,000 before updating. If each computes `new_balance = old_balance - 400000` and overwrites, what happens? A final balance of 100,000 does not prove the system handled withdrawals validly: both requests may have been confirmed even though total withdrawn was 800,000. Contention must be controlled directly at the deduction or via appropriate locking/versioning.

**Scenario B — Inventory Count:** T1 counts in-stock products while T2 adds a new product and commits. T1 recounts within the same transaction and sees a different number. This relates to **phantom reads**; whether it occurs depends on transaction snapshots and isolation.

**Scenario C — On-Call Schedule:** two transactions both verify "there is still another person on call" and take one person off call. They modify two different rows, yet nobody ends up on call. This is an example of **write skew**: checking only whether two transactions overwrite the exact same row is not enough.

Across these three scenarios, the central question is not merely **"did we use a transaction?"**, but also **"when other transactions interleave between reads and writes, which invariants remain protected?"**. That is why transactions and concurrency control must be designed together in databases.
