# Boundary Between a Single Statement and a Multi-Statement Transaction

In a relational database management system, an **SQL statement** is a single unit of execution request, whereas a **transaction** is a unit of work with a commit or rollback boundary. A transaction can contain just one statement, or it can contain multiple statements that together form a business operation.

Distinguishing these two boundaries is fundamental to understanding the transaction lifecycle and concurrent contention behavior. A program can execute three consecutive SQL statements on the same connection and still create **three independent transactions** if each statement auto-commits. Conversely, those same three statements can belong to **a single transaction** if the application opens a transaction first and only commits after all operations succeed.

A clear example is transferring 100 currency units from account A to B:

- Debit 100 from A.
- Credit 100 to B.
- Record the transfer history.

If each statement is committed independently, the first step may succeed while the second fails, leaving a half-completed transfer state. If all three steps sit inside one transaction and the program rolls back when a step fails, the uncommitted changes of that transaction are undone.

## 1. Three Boundary Layers to Distinguish

| Concept | Meaning | Example |
|---|---|---|
| **Single SQL statement** | One SQL request sent by a client for the database to execute | `UPDATE accounts SET balance = balance - 100 WHERE id = 1` |
| **Single transaction** | Group of operations sharing a start point, commit/rollback, and isolation context | `BEGIN; UPDATE ...; UPDATE ...; COMMIT;` |
| **Single business operation** | Outcome the system promises the user, which may require one or more transactions plus systems outside the DB | "Transfer succeeded", "Place order and send notification" |

These three layers do not automatically coincide. One `UPDATE` can modify thousands of rows in a single statement. One transaction can contain dozens of `SELECT`, `INSERT`, and `UPDATE` statements. One business operation can call external services or multiple databases, extending beyond the scope of a local transaction.

**The key milestone is commit**: statements already sent but not yet committed still belong to the open transaction. Finishing an SQL statement **does not mean** the result of the entire business operation has been durably confirmed.

### Diagram of the two approaches

~~~text
Approach A — autocommit, each SQL statement is one transaction

Application       Database
  |                  |
  |-- UPDATE A ----->|  Transaction T1
  |<-- success ------|  COMMIT T1
  |-- UPDATE B ----->|  Transaction T2
  |<-- error --------|  ROLLBACK T2
  |                  |
Result: A changed; B unchanged.


Approach B — one transaction spanning multiple SQL statements

Application       Database
  |                  |
  |-- BEGIN -------->|
  |-- UPDATE A ----->|  Transaction T
  |-- UPDATE B ----->|  T reports error
  |-- ROLLBACK ----->|  Undo T
  |                  |
Result: both A and B return to their pre-T state.
~~~

This example assumes the same transactional database, the same transaction, and no external side effects such as sending money via another API.

## 2. A Single Statement in Autocommit Mode

Most drivers and connection tools have an **autocommit** mode: each eligible SQL statement executes as its own transaction when the client does not place it inside an open transaction. When the statement succeeds, the transaction commits; if it fails, the effect of that statement is not committed.

Example of independent execution:

~~~sql
-- Statement 1: own transaction if autocommit is enabled.
UPDATE accounts
SET balance = balance - 100
WHERE id = 1;

-- Statement 2: own transaction if autocommit is enabled.
UPDATE accounts
SET balance = balance + 100
WHERE id = 2;
~~~

When the first statement succeeds, its change is already committed before the second statement starts. If the second statement fails, the database **does not automatically roll back the transaction committed by the first statement**.

This happens even when the two statements sit right next to each other in the same Java method or the same HTTP request. **One method calling two repository methods does not automatically create a transaction spanning both methods.**

### What are the limits of single-statement atomicity?

An `UPDATE` statement is normally executed atomically in a transactional database: a mid-execution error while updating multiple rows will not leave half of the statement's changes committed. However:

- Statement atomicity **does not cover the next SQL statement** running in another transaction.
- Exact behavior depends on the database, storage engine, statement type, and transaction mechanism. For example, DBMSs with auto-committing DDL operations or tables using non-transactional engines behave differently.
- An SQL statement with a wrong `WHERE` clause can **technically succeed** while updating 0 rows or updating the wrong rows. Atomicity does not prove business correctness.
- A standalone `SELECT` also participates in the database's transaction/isolation context, even though it does not modify data and typically needs no manual commit when the client uses autocommit.

Therefore, never equate "an atomic statement" with "an atomic business operation."

## 3. Multi-Statement Transactions: BEGIN, COMMIT, and ROLLBACK

The example below uses **PostgreSQL** syntax. Within a session:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE id = 1;

UPDATE accounts
SET balance = balance + 100
WHERE id = 2;

COMMIT;
~~~

`BEGIN` opens an explicit transaction. Subsequent statements executed on **the same connection** belong to this transaction until `COMMIT` or `ROLLBACK` ends it. `COMMIT` confirms all changes of the transaction. `ROLLBACK` discards uncommitted changes belonging to the transaction.

If the application detects an invalid condition, it must proactively roll back:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE id = 1
  AND balance >= 100
RETURNING id;

-- The application must verify exactly one row was updated.
-- Otherwise: ROLLBACK immediately, do not execute the remaining steps.

UPDATE accounts
SET balance = balance + 100
WHERE id = 2
RETURNING id;

-- The application must verify exactly one row was updated.
-- Otherwise: ROLLBACK immediately.

COMMIT;
~~~

This is an **application-driven control pattern**; the comments are not automatic SQL branches. Simply running the script top-to-bottom without checking updated row counts will not guarantee business correctness. A real system must also verify accounts, transfer permissions, currency, positive amount, and duplicate-request handling.

### Commit is a transaction-level decision

Suppose transaction T contains `UPDATE A`, `UPDATE B`, and `INSERT log`. When all three have executed successfully but are not yet committed:

- Within the same transaction, subsequent statements can normally observe the changes T itself just made.
- Other transactions may see pre-commit data or block, depending on the statement and isolation level.
- If T rolls back, the data changes made within T are undone.
- If T commits successfully, the changes are confirmed together.

An important point: **the database does not infer all business rules that need verification**. Grouping three steps into one transaction prevents partial-write states, but the application must still choose the right three steps, check results, and enforce data constraints.

## 4. Transaction Lifecycle and Error States

A simplified model:

~~~mermaid
flowchart TD
    A["No explicit transaction"] -->|BEGIN or implicit transaction start| B["Transaction active"]
    B -->|SQL statement executes successfully| B
    B -->|COMMIT succeeds| C["Committed"]
    B -->|ROLLBACK| D["Rolled back"]
    B -->|Error puts transaction in aborted state| E["Transaction failed / cannot continue normally"]
    E -->|ROLLBACK| D
    E -->|ROLLBACK TO SAVEPOINT when appropriate| B
    C --> A
    D --> A
~~~

The diagram illustrates a mental model of the lifecycle; not every database has the exact same error states. Some engines only roll back the failing statement and let the transaction continue; others place the entire transaction into a state that requires rollback.

**Specifically in PostgreSQL:** when an SQL error invalidates a transaction, many subsequent statements are rejected with a message similar to "current transaction is aborted"; the application usually must issue `ROLLBACK` or restore to a savepoint placed before the error. Never assume catching an exception in Java automatically restores the transaction to a clean state.

### Distinguishing four outcomes

| Outcome | Meaning |
|---|---|
| Statement returns success, transaction remains open | Changes may be pending commit; not yet finally confirmed |
| `COMMIT` succeeds | Transaction completed; changes committed together |
| `ROLLBACK` succeeds | Uncommitted changes inside the transaction are discarded |
| Connection lost during commit | Client may **not know** whether the database committed or not; requires verification/idempotency |

Never code on the assumption that "no COMMIT response means the database definitely rolled back." Losing the connection right at commit time creates **an outcome unknown to the client**.

## 5. Transaction Boundaries in a Java Application

### 5.1. JDBC: one transaction per Connection

In JDBC, a new `Connection` normally defaults to `autoCommit = true` per the JDBC contract. When an application wants multiple SQL statements to belong to one transaction, it can disable autocommit, execute the steps, and then call `commit()` or `rollback()`.

Illustrative example, assuming the accounts schema uses `NUMERIC` for balances and proper constraints:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public class TransferService {
    private final DataSource dataSource;

    public TransferService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void transfer(long fromId, long toId, BigDecimal amount)
            throws SQLException {
        if (amount == null || amount.signum() <= 0 || fromId == toId) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                int debited;
                try (PreparedStatement debit = connection.prepareStatement(
                        "UPDATE accounts SET balance = balance - ? " +
                        "WHERE id = ? AND balance >= ?")) {
                    debit.setBigDecimal(1, amount);
                    debit.setLong(2, fromId);
                    debit.setBigDecimal(3, amount);
                    debited = debit.executeUpdate();
                }

                if (debited != 1) {
                    throw new IllegalStateException("Insufficient funds or source missing");
                }

                int credited;
                try (PreparedStatement credit = connection.prepareStatement(
                        "UPDATE accounts SET balance = balance + ? WHERE id = ?")) {
                    credit.setBigDecimal(1, amount);
                    credit.setLong(2, toId);
                    credited = credit.executeUpdate();
                }

                if (credited != 1) {
                    throw new IllegalStateException("Destination missing");
                }

                connection.commit();
            } catch (SQLException | RuntimeException e) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    e.addSuppressed(rollbackError);
                }
                throw e;
            }
        }
    }
}
~~~

The decisive point is that **both UPDATE statements run on the same Connection before a single commit**. Moving the second UPDATE onto another `Connection` does not automatically include it in the original transaction. In applications using a connection pool, connection handling, autocommit state, and return-to-pool timing must be managed consistently; if using a transaction-management framework, let the framework own this lifecycle.

The example above focuses on boundaries and rollback handling. A real financial system also needs currency controls, authorization, accounting ledgers, idempotency, retry limits, amount checks, and other business policies.

### 5.2. Spring: transaction boundaries at the service layer

With Spring and a properly configured transaction manager, `@Transactional` typically represents a **logical transaction** boundary of a method. When the method is called through a Spring-managed proxy, the framework opens or joins a transaction, uses the connection bound to the current context, and commits or rolls back based on the method outcome.

~~~java
import java.math.BigDecimal;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PaymentService {
    private final AccountRepository accountRepository;
    private final TransferRepository transferRepository;

    public PaymentService(AccountRepository accountRepository,
                          TransferRepository transferRepository) {
        this.accountRepository = accountRepository;
        this.transferRepository = transferRepository;
    }

    @Transactional
    public void transfer(long sourceId, long targetId, BigDecimal amount) {
        int debited = accountRepository.debitIfEnough(sourceId, amount);
        if (debited != 1) {
            throw new IllegalStateException("Insufficient balance");
        }

        int credited = accountRepository.credit(targetId, amount);
        if (credited != 1) {
            throw new IllegalStateException("Destination unavailable");
        }

        transferRepository.record(sourceId, targetId, amount);
    }
}
~~~

If the repositories participate in **the same transaction manager and the same transactional resource**, these three calls can share one transaction. Conversely, if each repository runs independently with autocommit and no outer transaction, each call can commit separately.

Important limitations to understand:

- `@Transactional` does not open a transaction when the call **does not pass through the appropriate interception mechanism**. With default proxy mode, a method on an object calling another method via `this.someTransactionalMethod()` normally skips the advice for the internally called method.
- By default, Spring's standard rollback rule applies to **RuntimeException** and **Error**; checked exceptions require configuring rollback rules if required by the business logic, such as `rollbackFor = Exception.class`. Not all exceptions share the same policy.
- If code **catches and swallows an exception**, the method may finish normally and the framework may commit, unless the transaction was already marked rollback-only or another condition forces rollback.
- Propagation such as `REQUIRED` usually joins an existing transaction; `REQUIRES_NEW` creates an independent transaction that can commit even if the outer transaction later rolls back. Use them according to their exact business meaning.
- If `@Transactional` wraps a slow HTTP call, transactions/connections/locks can be held for too long. The transaction scope should stay focused on the data operations needing atomicity.

Never assume an annotation on a controller automatically spans every system involved in the request. The transaction manager coordinates **only the resources it actually manages**.

## 6. Same SQL Sequence, Different Boundaries, Different Results

Suppose the `inventory` table has one row for product P with initial quantity 1. Two customers simultaneously want to buy one unit.

### Case A — check then deduct in two separate transactions

~~~text
Customer A                            Customer B
-----------------------------------   -----------------------------------
SELECT quantity -> 1  [commit T1]
                                      SELECT quantity -> 1  [commit T2]
UPDATE inventory SET quantity = 0
WHERE product_id = P  [commit T3]
                                      UPDATE inventory SET quantity = 0
                                      WHERE product_id = P  [commit T4]
Both requests may report success if the application only checks that UPDATE succeeded.
~~~

The final state is still `quantity = 0`, yet if the application created two orders, it effectively **sold two items when only one existed**. This is an example of an unsynchronized *check-then-act* bug.

### Case B — each request has one transaction but still uses the old check

Putting `BEGIN` before `SELECT` and `COMMIT` after `UPDATE` is **not always enough**. Under an isolation level that allows both transactions to read quantity 1, if the code still executes an unconditional `UPDATE quantity = 0`, both operations can sequentially update the row without noticing they oversold stock.

This shows that **transaction boundary** and **invariant protection strategy** are two related yet distinct decisions. Having a transaction is a necessary condition for many business flows, not an automatic cure for every race condition.

### Case C — using a conditional UPDATE and checking row counts

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = :product_id
  AND quantity >= 1
RETURNING quantity;
~~~

In PostgreSQL under `READ COMMITTED`, when two transactions compete to update the same row, row locking and re-evaluating the update predicate ensure only one transaction deducts the last unit in stock. The application must verify that exactly one row was updated before creating the order and committing.

~~~text
BEGIN;
UPDATE inventory ... WHERE quantity >= 1;
-- If 0 rows: ROLLBACK, return out-of-stock status.
INSERT INTO orders (...);
-- If INSERT fails: ROLLBACK, also undoing the inventory deduction.
COMMIT;
~~~

Here, **the conditional UPDATE protects contention on inventory**, while **the multi-statement transaction keeps inventory deduction and order creation atomic together**. Both are required to satisfy the business logic.

## 7. How Isolation Changes What Statements See

Placing multiple statements inside one transaction does not mean every `SELECT` always sees the exact same data snapshot. What reads see depends on the isolation level and database mechanics.

Example of two transactions T1 and T2 reading quantity:

~~~text
T1: BEGIN;
T1: SELECT quantity FROM inventory WHERE product_id = 5;  -- sees 10

T2: BEGIN;
T2: UPDATE inventory SET quantity = 9 WHERE product_id = 5;
T2: COMMIT;

T1: SELECT quantity FROM inventory WHERE product_id = 5;  -- what does it see?
T1: COMMIT;
~~~

In **PostgreSQL**:

| T1's isolation level | Observable result in the second SELECT |
|---|---|
| READ COMMITTED | Can see **9**, because each statement starts with a fresh snapshot of committed data (semantic exceptions exist for certain commands/locks). |
| REPEATABLE READ | Normally still sees **10**, because normal reads use the same transaction snapshot. |
| SERIALIZABLE | Guarantees committed outcomes match a valid serial order; may abort and require retrying the transaction when a non-serializable conflict is detected. |

Do not impose one DBMS's isolation-level implementation onto all other DBMSs. For example, PostgreSQL and MySQL/InnoDB differ in how `REPEATABLE READ` or `READ COMMITTED` behave for certain read/write patterns.

A multi-statement transaction can see **its own changes**; the snapshots discussed above mainly concern changes committed by **other** transactions.

## 8. Locks and Release Timing: Direct Effects of Boundaries

The transaction boundary determines when many types of data locks are released.

~~~sql
BEGIN;

SELECT id, balance
FROM accounts
WHERE id = 100
FOR UPDATE;

-- Application checks balance and performs related updates.

COMMIT;
~~~

`SELECT ... FOR UPDATE` in PostgreSQL locks the selected rows to coordinate competing update transactions. The lock is held across subsequent statements of **the same transaction**, typically until the transaction ends (savepoint/rollback interactions have specific rules).

If `SELECT ... FOR UPDATE` runs as a standalone autocommit statement before a separate `UPDATE`, the lock is already released when that statement transaction ends, so it no longer protects the window between checking and updating.

Conversely, an overly long transaction can cause:

- Rows remaining locked for long periods while other requests wait.
- Deadlocks if two transactions lock multiple rows in opposite orders.
- Increased resource usage for retaining old snapshots or row versions, depending on MVCC and database mechanics.
- Higher latency and timeout risk, making retries harder.

A **well-sized boundary** usually covers exactly the steps requiring atomicity, consistency, and concurrency coordination; avoid opening a transaction and then waiting on user input, calling slow APIs, or doing unrelated work for extended periods.

## 9. SAVEPOINT: A Return Point Inside a Transaction

`SAVEPOINT` lets you place a recovery marker inside a transaction, useful when a sub-operation may fail while the rest can still proceed under business rules.

PostgreSQL example:

~~~sql
BEGIN;

INSERT INTO orders(id, customer_id) VALUES (501, 42);

SAVEPOINT optional_coupon;

-- Attempt to apply an optional discount code.
INSERT INTO order_coupons(order_id, coupon_code)
VALUES (501, 'WELCOME');

-- If the code is invalid / statement above fails:
ROLLBACK TO SAVEPOINT optional_coupon;

-- Can continue with other valid steps after restoring.
INSERT INTO order_audit(order_id, action)
VALUES (501, 'CREATED');

COMMIT;
~~~

The example illustrates a **conditional processing branch**: `ROLLBACK TO SAVEPOINT` is called only if business logic decides to discard the coupon application; if applying the coupon succeeds and you want to keep it, do not roll back to the savepoint.

A savepoint **is not an independent transaction**:

- `RELEASE SAVEPOINT` does not commit the entire transaction.
- If the outer transaction rolls back, even changes retained after the savepoint are rolled back.
- Failing commands and certain locks may have specific behavior when rolling back to a savepoint, depending on the DBMS.
- Savepoints do not reverse external side effects outside the database, such as emails sent or API payments executed.

## 10. Misconceptions When Choosing Boundaries

| Misconception | Reality |
|---|---|
| "Two SQL statements are in the same function, so they are in the same transaction." | There must be an actual transaction boundary managed by the driver/framework. |
| "Sharing a Connection always means one transaction." | With autocommit enabled, consecutive SQL statements may commit individually. |
| "With BEGIN, any error automatically rolls back everything immediately." | Depends on DBMS behavior; the application must handle errors and decide rollback vs. rollback-to-savepoint. |
| "Each statement succeeding means the entire business operation succeeded." | One statement succeeding does not prove other statements ran or committed. |
| "Every SELECT in the same transaction reads the exact same snapshot." | Depends on the isolation level and read operation type. |
| "Putting `@Transactional` on any method always takes effect." | Depends on the transaction manager, proxy/interception, and how the method is called. |
| "A transaction can wrap HTTP calls or message brokers." | A local database transaction cannot automatically undo or atomically commit effects in another system. |
| "Changing autocommit is merely a performance option." | It changes the commit boundary, thereby changing the atomicity of a sequence of operations. |

### Note on differences between DBMSs

Not every command follows the same commit rules across all DBMSs.

- In **PostgreSQL**, many common DDL statements can run inside a transaction and be rolled back; some special operations are disallowed inside a transaction block.
- In **MySQL**, many DDL statements cause an **implicit commit**; do not assume `BEGIN; ALTER TABLE ...; ROLLBACK;` always reverts all changes.
- In MySQL, transaction behavior also depends on the **storage engine**. InnoDB supports transactions; tables on non-transactional engines do not share the same rollback guarantees.
- Some client APIs support **pipelining or sending multiple statements in one round trip**. The number of network round trips does not necessarily correspond to the number of transactions. To be certain of boundaries, check driver behavior, autocommit settings, and DBMS rules.

Therefore, the SQL examples in this article should be understood in the PostgreSQL context noted above, then cross-checked against your target DBMS in production.

## 11. When a Business Operation Spans Beyond One Database Transaction

An order placement request might require three things:

1. Deduct inventory in the database.
2. Call the payment gateway.
3. Send a confirmation email.

Even if step 1 runs inside a transaction, the payment call in step 2 does not implicitly participate in the database's `COMMIT` or `ROLLBACK`. If payment succeeds but the database transaction later rolls back, the system needs dedicated handling.

A common pattern for post-commit events:

~~~text
BEGIN TRANSACTION
    UPDATE inventory ...
    INSERT INTO orders ...
    INSERT INTO outbox_events ...
COMMIT

Worker:
    Read committed outbox
    Send message
    Mark processed / retry if needed
~~~

The outbox ensures **business data and message-publishing intent are committed together in one DB transaction**. A worker sends the message after commit; because messages may be delivered more than once on retry, the receiver still needs idempotency. For external payments outside the database, you may need a long-running workflow model such as a saga with confirmation and compensation depending on the case.

This is the dividing line between a **local transaction** and a **cross-system business transaction**. Never keep a DB transaction open waiting for all external services to finish and expect it to behave like a safe distributed transaction.

## 12. A Process for Designing Transaction Boundaries

For each business operation, walk through these questions:

1. **Which outcomes must succeed or fail together?** If "deduct inventory" and "create order" must go together, they need a shared local transaction when in the same transactional database.
2. **Which statements only inspect, and which actually write?** Do not rely on a separately committed `SELECT` to trust that data has not changed when running `UPDATE`.
3. **Which invariants must be protected against contention?** Use UNIQUE, CHECK, FK, conditional UPDATEs, row locks, or appropriate isolation. A multi-statement transaction does not automatically prevent every write skew or race condition.
4. **Who owns the boundary?** In JDBC, it is the code controlling Connection/commit; in Spring, it is the transaction manager and service interception point.
5. **Where does the transaction go on error?** Define when to roll back, when to retry the entire transaction, when to surface a business error, and when to verify an indeterminate commit result.
6. **Are there steps outside the database?** Isolate external effects using a suitable coordination mechanism instead of assuming SQL rollback undoes everything.

### Practice exercise

Suppose a course registration API needs to add a student to a class and increment `enrolled_count`. Each class has a `capacity` limit.

**Option 1:**

~~~sql
-- autocommit enabled
INSERT INTO enrollments(student_id, class_id)
VALUES (:student_id, :class_id);

UPDATE classes
SET enrolled_count = enrolled_count + 1
WHERE id = :class_id;
~~~

**Option 2:**

~~~sql
BEGIN;

UPDATE classes
SET enrolled_count = enrolled_count + 1
WHERE id = :class_id
  AND enrolled_count < capacity
RETURNING id;

-- If not exactly one row updated: ROLLBACK.
-- If succeeded: INSERT enrollment, check for errors, then COMMIT.

INSERT INTO enrollments(student_id, class_id)
VALUES (:student_id, :class_id);

COMMIT;
~~~

Explain:

- In Option 1, what happens if INSERT commits and the subsequent UPDATE fails?
- In Option 2, why is it necessary to check the row count returned by UPDATE instead of only checking whether an exception occurred?
- Why is a constraint needed to prevent a student from registering twice for the same class, such as `UNIQUE(student_id, class_id)`?
- If two requests simultaneously try to register for the last seat, why is putting `enrolled_count < capacity` directly on the UPDATE better than running a `SELECT` check outside the transaction?
- If the transaction hits a serialization or deadlock error, what logic should govern retrying both statements and the check step?

**Key takeaway:** A statement is an SQL execution unit; a transaction is a commit-or-abort boundary. Placing multiple statements in the same transaction protects the atomicity of the sequence, while data constraints, conditional writes, locks, and isolation determine whether that sequence stays correct under concurrent contention. The application must define the boundary, verify outcomes, and manage the entire lifecycle from start to commit, rollback, or retry.
