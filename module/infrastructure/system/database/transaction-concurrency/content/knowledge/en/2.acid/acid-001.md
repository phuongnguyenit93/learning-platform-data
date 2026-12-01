# Atomicity: All-or-Nothing Execution

In a database, a single business operation often requires multiple write operations. For example, transferring 250,000 VND from account A to account B involves at least two changes: debiting A and crediting B. If the system only deducts the money and encounters an error before crediting it, the data will end up in an inconsistent state.

**Atomicity** is the first property in ACID, requiring a **transaction** to be treated as an indivisible unit when confirming the outcome: **either all changes belonging to the transaction are committed, or none of the transaction's changes are retained**.

## 1. Understanding "All or Nothing"

Suppose before the transaction:

| Account | Initial Balance |
|---|---:|
| A | 1,000,000 |
| B | 400,000 |
| **Total** | **1,400,000** |

Business operation: transfer 250,000 from A to B.

| Outcome | Balance A | Balance B | Meaning |
|---|---:|---:|---|
| Transaction succeeds, `COMMIT` | 750,000 | 650,000 | Both changes are confirmed |
| Error occurs, `ROLLBACK` | 1,000,000 | 400,000 | Both accounts return to their pre-transaction state |
| Only debit A then stop | 750,000 | 400,000 | **State not permitted as the final outcome of an atomic transaction** |

The key characteristic does not lie in the number of SQL statements. A transaction can consist of two `UPDATE` statements, multiple `INSERT` and `DELETE` statements, validation checks, and writing business audit logs to another table. Operations **placed within the same transaction boundary** must be confirmed or aborted under a single shared decision.

> "Atomicity" describes the **commit outcome of the entire transaction**; it does not mean that statements execute simultaneously in a single CPU step or that data does not change temporarily during execution.

## 2. Transaction Boundaries: BEGIN, COMMIT, and ROLLBACK

A typical SQL transaction has three milestones:

1. `BEGIN` (or `START TRANSACTION`): starts the transaction boundary.
2. Execute read/write statements and check business conditions.
3. `COMMIT` if everything is valid; `ROLLBACK` if it must be aborted.

```mermaid
flowchart TD
    A["BEGIN: start transaction"] --> B["Execute operations"]
    B --> C{"Are all required operations valid?"}
    C -- "Yes" --> D["COMMIT"]
    C -- "No / error" --> E["ROLLBACK"]
    D --> F["Changes are confirmed together"]
    E --> G["Discard the transaction's changes"]
```

- **Before `COMMIT`:** the transaction can still be aborted; the transaction itself can usually read the changes it just made.
- **After a successful `COMMIT`:** the changes have been accepted as a unified outcome. Persisting through crashes also involves **Durability**.
- **After `ROLLBACK`:** data changes belonging to the uncommitted transaction are discarded, including earlier SQL statements that executed successfully.

If the connection drops before the transaction is committed, a typical transactional database aborts the unconfirmed transaction. However, if the connection drops **at the exact moment the client sends `COMMIT`**, the client may not know for certain whether the server committed or not. You must check the actual state before retrying an operation that cannot be performed twice.

## 3. SQL Example: Safe Money Transfer in a Transaction

The following example uses PostgreSQL syntax; the principle applies to relational databases that support transactions. For ease of reading, the balance unit in the table is thousands of VND.

### 3.1. Creating Sample Data

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    holder VARCHAR(50) NOT NULL,
    balance NUMERIC(18, 2) NOT NULL CHECK (balance >= 0)
);

INSERT INTO accounts (id, holder, balance) VALUES
    (1, 'A', 1000.00),
    (2, 'B', 400.00);
```

The `CHECK (balance >= 0)` constraint prevents storing negative balances. However, this constraint **does not replace** a transaction: both changes must still be executed together.

### 3.2. Success Scenario

```sql
BEGIN;

-- Step 1: Only debit if account A has sufficient funds.
UPDATE accounts
SET balance = balance - 250.00
WHERE id = 1 AND balance >= 250.00;

-- The application must verify that the UPDATE affected exactly 1 row.

-- Step 2: Credit the amount to account B.
UPDATE accounts
SET balance = balance + 250.00
WHERE id = 2;

-- The application must verify that the UPDATE affected exactly 1 row.

COMMIT;
```

When both operations update exactly one row and `COMMIT` succeeds, the balances become A = 750 and B = 650. Both changes are confirmed in one transaction.

**Essential note:** This is an illustrative SQL sequence. The application must **check the number of updated rows before committing**, and `ROLLBACK` if it does not match expectations. An `UPDATE` statement that updates 0 rows normally **does not raise an SQL error**. If A lacks sufficient funds or B does not exist and you still commit, the business logic will be wrong even though the database executed the transaction atomically.

### 3.3. Failure Scenario and Rollback

Suppose the debit on A has executed, but the target account passed in does not exist:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 250.00
WHERE id = 1 AND balance >= 250.00;
-- 1 row updated within the transaction.

UPDATE accounts
SET balance = balance + 250.00
WHERE id = 999;
-- 0 rows updated: business-level failure.

-- The application detects an invalid row count and aborts the transaction.
ROLLBACK;

SELECT id, balance FROM accounts ORDER BY id;
-- A = 1000.00, B = 400.00
```

Even though the debit step executed successfully within the transaction, `ROLLBACK` undoes that step. No "A lost money while B did not receive it" outcome is committed.

Another type of failure is a constraint violation, such as a negative balance caused by an `UPDATE` that did not check for sufficient funds. In PostgreSQL, after an SQL error inside a transaction, the transaction typically enters an aborted/error state; subsequent statements cannot complete normally until a rollback occurs. In MySQL/InnoDB, some errors only abort the **current statement**, while the transaction remains active. Therefore, the application must proactively decide to **roll back the entire transaction** when the business operation is no longer valid, rather than assuming all DBMSs handle errors the same way.

## 4. Why Aren't Two Separate UPDATE Statements Enough?

Consider the same business operation without opening an explicit transaction:

```sql
UPDATE accounts SET balance = balance - 250 WHERE id = 1;
-- Connection failure or application crash here.
UPDATE accounts SET balance = balance + 250 WHERE id = 2;
```

When **autocommit** is enabled, each statement may be committed as its own transaction. The already-committed debit statement will not be automatically rolled back just because the subsequent credit statement did not run.

The difference lies in the **boundary**:

| Execution Method | Outcome if Stopped After the Debit Statement |
|---|---|
| Two SQL statements in two separate autocommit transactions | The debit statement may already be committed |
| Two SQL statements in one open transaction | The debit statement is not yet committed; rollback will undo it |
| One transaction, but the application ignores the error and commits | May commit a partial business outcome; error handling is required |

**A transaction protects the atomicity of the operations inside it; the developer must still correctly determine which operations belong together and when committing is allowed.**

## 5. Atomicity in Java/Spring Applications

In Spring, `@Transactional` can manage transaction boundaries: when the method completes normally, the transaction manager commits; when an error matching the rollback rules is thrown, the transaction manager rolls back.

Example using `JdbcTemplate` and a relational database with transactional tables:

```java
import java.math.BigDecimal;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TransferService {
    private final JdbcTemplate jdbc;

    public TransferService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void transfer(long fromId, long toId, BigDecimal amount) {
        if (fromId == toId) {
            throw new IllegalArgumentException("Source and destination accounts must be different");
        }
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be greater than 0");
        }

        int debited = jdbc.update(
            "UPDATE accounts " +
            "SET balance = balance - ? " +
            "WHERE id = ? AND balance >= ?",
            amount, fromId, amount
        );
        if (debited != 1) {
            throw new IllegalStateException("Source account not found or insufficient funds");
        }

        int credited = jdbc.update(
            "UPDATE accounts SET balance = balance + ? WHERE id = ?",
            amount, toId
        );
        if (credited != 1) {
            throw new IllegalStateException("Destination account not found");
        }
    }
}
```

Execution flow:

1. Spring opens or joins a transaction according to the configuration and method invocation mechanism.
2. The debit statement executes only if the balance is sufficient; updating one row is a mandatory condition.
3. If the destination account does not exist, the method throws `IllegalStateException`.
4. With standard Spring transaction configuration, this is an **unchecked exception**, so the transaction is rolled back; the change from the debit step is also undone.
5. If both operations are valid and the method exits normally, the transaction is committed.

Conditions required for this example to work properly:

- `JdbcTemplate` must use a data source participating in the same transaction manager; the table and engine must support transactions.
- `@Transactional` must actually be activated through Spring's transaction management mechanism (for example, calling a public method from another bean via a Spring proxy). Self-invocation via `this.transfer(...)` can bypass the proxy when using proxy-based transactions.
- By default, Spring rolls back on `RuntimeException` and `Error`; **checked exceptions** do not automatically trigger a rollback under the default configuration. You can configure `@Transactional(rollbackFor = Exception.class)` if the business logic requires it.
- Do not catch an error and silently return success. If an exception is swallowed and the transaction still commits, the application may confirm an incorrect result.
- Operations on a different data source or external HTTP calls do not automatically join the same transaction simply because the method is annotated with `@Transactional`.

When multiple transfer requests run concurrently, the `UPDATE ... WHERE balance >= ?` statement checks and deducts the balance within the same database write operation. However, lock contention or deadlocks can still occur; when the DB requires a retry, you must retry the **entire transaction** with an appropriate duplicate-processing protection mechanism.

## 6. How Does the Database Perform a Rollback?

From the application's perspective, `ROLLBACK` looks like "reversing SQL statements." Internally, each DBMS uses its own mechanisms to maintain data state and recover transactions. Common mechanisms include:

- **Undo information or data versions (MVCC):** helps remove the effects of uncommitted transactions or prevents uncommitted versions from becoming accepted results.
- **Transaction log / Write-Ahead Logging (WAL):** writes recovery information before the corresponding changes are durably flushed to data pages, depending on the specific DBMS mechanism.
- **Commit record and recovery:** helps the database determine which transactions were confirmed and which transactions must be aborted or not treated as committed results after a crash.

Not every DBMS stores versions, undo logs, or WAL the same way; for instance, PostgreSQL uses MVCC and WAL, whereas InnoDB has an undo log and a redo log.

In terms of behavior, distinguish the following cases:

| Situation | Expectation with a Properly Functioning Transactional Database |
|---|---|
| One step fails, application calls `ROLLBACK` | Uncommitted changes in the transaction are discarded |
| Application loses connection while transaction is uncommitted | The in-flight transaction is aborted during cleanup/recovery |
| Server crashes before transaction commits | No partially committed transaction state is left behind |
| `COMMIT` is confirmed and the system crashes | Ability to recover committed changes also involves **Durability** |
| Client loses response at the moment of sending `COMMIT` | Outcome may be unknown; must query state or use a unique business ID for reconciliation |

Atomicity is maintained through the coordination of storage, logging, and recovery mechanisms—not by the application manually running a series of extra `UPDATE` statements to "compensate."

## 7. How Does Atomicity Differ from the Other ACID Properties?

| Property | Question It Answers | Relation to Money Transfer |
|---|---|---|
| **Atomicity** | Is the transaction confirmed as a whole or aborted as a whole? | Debiting A and crediting B commit together or roll back together |
| **Consistency** | Does the transaction preserve defined invariants/constraints? | No negative balances; business logic neither creates nor loses money |
| **Isolation** | How do concurrent transactions affect and see each other? | Avoids dirty/incorrect reads and writes when multiple transactions access accounts simultaneously |
| **Durability** | Do committed results survive a crash? | Successfully transferred funds are still recovered after a server restart |

Two common misconceptions:

- **"Atomicity means no other transaction can see intermediate data."** Rules about reading uncommitted data belong to **Isolation** and isolation levels. Atomicity is about the **committed** outcome of the entire transaction.
- **"Having Atomicity makes the business logic automatically correct."** A transaction can atomically commit two wrong additions or ignore an `UPDATE 0 rows` result. Atomicity guarantees that the chosen changes are confirmed as a single unit, not that the business logic is bug-free.

## 8. Boundaries and Exceptions to Be Aware Of

### 8.1. SAVEPOINT: Partial Rollback Within a Transaction

Some DBMSs support `SAVEPOINT`, allowing you to discard changes back to a marked point while continuing the outer transaction.

```sql
BEGIN;

UPDATE accounts SET balance = balance + 100 WHERE id = 1;

SAVEPOINT optional_step;
UPDATE accounts SET balance = balance + 50 WHERE id = 2;

ROLLBACK TO SAVEPOINT optional_step;
-- Only discards the +50 step for B.

COMMIT;
-- Only the +100 change for A is committed.
```

This **does not violate Atomicity**: the transaction ends up with a finalized set of changes (after discarding the optional step), and that set of changes is committed as a single unit. If business requirements mandate both steps, use `ROLLBACK` for the whole transaction instead of keeping the first step.

### 8.2. DDL Statements and Table Types Can Affect Boundaries

You cannot assume every statement and every table type participates in transactions the same way. For example, many DDL statements in MySQL cause an **implicit commit**; non-transactional tables cannot be rolled back the way InnoDB tables can. PostgreSQL supports many DDL operations inside transactions, yet certain commands still have restrictions. Always verify the DBMS, storage engine, and statement type before designing business flows that rely on rollback.

### 8.3. You Cannot Roll Back an External Service Call Using SQL ROLLBACK

Example:

```text
BEGIN database transaction
    UPDATE orders SET status = 'PAID' ...
    Call external API to send email / charge payment
ROLLBACK database transaction
```

`ROLLBACK` only affects resources belonging to the database transaction. An already-sent email cannot be unsent via SQL; an external payment system may have already processed the request.

For workflows spanning multiple systems, consider:

- **Transactional Outbox:** write the business state change and the outbox event record within the **same DB transaction**, then have a separate process publish the event with controlled retries. External event delivery remains a separate step.
- **Saga / compensating actions:** coordinate a sequence of local transactions and compensating actions when a step fails; this is an approach for ensuring process-level business consistency, **not atomic rollback across all services**.
- **Idempotency key:** attach a unique identifier to the business operation so retries do not create duplicate transfers or charges when the initial response is lost.

Outbox example:

```sql
BEGIN;

UPDATE orders SET status = 'CONFIRMED' WHERE id = 101;
-- The application verifies exactly 1 row was updated.

INSERT INTO outbox_events (event_id, event_type, aggregate_id)
VALUES ('order-101-confirmed', 'ORDER_CONFIRMED', 101);

COMMIT;
```

Here, **updating the order status and recording the intent to publish the event** form a single atomic unit within the same DB. Actual event delivery happens after commit and must include retry/deduplication mechanisms. The `outbox_events` table is assumed to already exist with an appropriate schema and uniqueness constraints.

## 9. How to Design a Business-Correct Transaction

When implementing an operation that requires atomicity, follow this sequence:

1. **Identify invariants and boundaries:** Which records must change together? Which conditions require the entire business operation to abort?
2. **Use the same transaction for all related writes:** Verify autocommit settings, transaction manager configuration, table/engine types, and connections.
3. **Check both technical errors and logical outcomes:** Catch SQL errors, verify affected row counts, validate amounts, and confirm account existence.
4. **Commit only when all mandatory conditions are met:** Otherwise, roll back. Never proceed to commit after detecting a failed step.
5. **Keep transactions short:** Reduce lock holding time; avoid slow API calls or waiting for user input inside a transaction.
6. **Handle retries intentionally:** For deadlocks, serialization failures, or ambiguous commit responses, reconcile state and protect against duplicate transactions.

### Reasoning Exercise

Given A = 700, B = 200. The application opens a transaction, successfully debits 300 from A, and then discovers that B has been deleted.

**Question 1:** If the application calls `ROLLBACK`, what is A's remaining balance?

**Answer:** 700. The uncommitted debit of 300 is undone.

**Question 2:** What if the update to B affects 0 rows, yet the application still executes `COMMIT`?

**Answer:** A may end up with 400 while B does not receive 300. The transaction may commit atomically, but **the application confirms an invalid business outcome** because it failed to check the updated row count.

**Question 3:** If the debit on A was already autocommitted before the credit on B ran, will a subsequent `ROLLBACK` restore A?

**Answer:** No. A `ROLLBACK` of a new transaction cannot undo the previously committed debit transaction on A.

## Key Takeaways

**Atomicity is a transaction-level guarantee: never confirm a partial set of changes.** To apply it properly, place related operations within the same transaction, validate every business condition, and choose `COMMIT` or `ROLLBACK` for the entire unit of work. When multiple databases, message queues, or external APIs are involved, you must design separate coordination mechanisms because the boundary of a SQL transaction does not automatically extend to those systems.
