# Reading and Writing Multiple Records in a Single Transaction

> **Chapter:** Transactions  
> **Scope:** `DATA_PERSISTENCE_FUNDAMENTALS` — designing persistence boundaries for Java, reading and writing data consistently, handling concurrency contention and connection failures, schema evolution, security, backups, and performance optimization.

## Learning Objectives

After this lesson, learners can:

1. Recognize when a business operation requires **reading and modifying multiple records as a single unit of work**.
2. Define `BEGIN`/`COMMIT`/`ROLLBACK` boundaries, business validation conditions, and invariants to preserve.
3. Understand the difference between **atomicity** and **isolation**, especially when multiple transactions read and write related records concurrently.
4. Use transactions in SQL and Java (Spring JDBC or plain JDBC), check affected row counts, and handle errors safely.
5. Select row locking, conditional updates, isolation levels, and retry strategies appropriately; recognize limitations when interacting with systems outside the database.

## 1. Why Do Reading and Writing Multiple Rows Need One Shared Transaction?

A business operation is often expressed as multiple SQL statements. For example, transferring 120,000 VND from account A to account B involves:

- Reading the balances of A and B, verifying that both accounts exist.
- Verifying that A has sufficient funds and the two accounts differ.
- Debiting A and crediting B.
- Recording the transfer details and two balancing entries for later verification.

If each SQL statement commits on its own, the system might debit A and then fail before crediting B. At that point, the data reflects **a partial business operation**, corrupting balances or ledger records.

A **transaction** groups related read/write operations into one unit with a clear completion point. If all conditions and statements succeed, the application executes `COMMIT`; if any step fails, the application executes `ROLLBACK` on the uncommitted changes of that transaction.

Other examples:

| Business operation | Related records | Invariant to maintain |
| --- | --- | --- |
| Creating an order | `orders`, `order_items`, `inventory` | An order must not be confirmed if the required quantity of items cannot be reserved. |
| Money transfer | Two `account` rows, `transfer_record`, `transfer_entry` | Never create a one-sided transfer; forbid negative balances per policy. |
| Reservation | `booking` and slot-management rows | One slot must not be sold twice for the same time period. |
| Role assignment | `user`, `user_role`, `audit_log` | Permission changes and the audit record together reflect one successful action. |

A transaction is the boundary of **storage-level consistency**, while choosing the right validation conditions and coordinating concurrent transactions remains a design responsibility.

## 2. What Steps Make Up a Transaction?

The following diagram illustrates the workflow for reading and writing multiple records:

```mermaid
flowchart TD
    A["Begin transaction"] --> B["Read and lock records to be modified"]
    B --> C{"Business conditions valid?"}
    C -- "No" --> R["ROLLBACK"]
    C -- "Yes" --> D["Update related records"]
    D --> E["Write entries / history"]
    E --> F{"Error or unexpected row count?"}
    F -- "Yes" --> R
    F -- "No" --> G["COMMIT"]
```

Putting all steps inside one transaction achieves **atomicity**: either all changes belonging to the transaction are committed, or none of the transaction's changes are accepted. When an `UPDATE` fails, that does not automatically mean the application has rolled back across all DBMSs; the application/framework must terminate the transaction properly.

However, atomicity does not mean concurrent transactions cannot interfere with one another. Reading a value, computing in Java, and writing back can create a **lost update**, or two transactions may both see a condition as true and write together, breaking the invariant. Those scenarios require analyzing isolation levels and locking mechanisms.

## 3. Example Model: Money Transfer with History Logging

Using PostgreSQL for illustration. The `account` table stores current balances; `transfer_record` stores each transfer request; `transfer_entry` stores two balance movements:

```sql
CREATE TABLE account (
    id BIGINT PRIMARY KEY,
    balance NUMERIC(18, 2) NOT NULL CHECK (balance >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE transfer_record (
    request_id UUID PRIMARY KEY,
    from_account_id BIGINT NOT NULL REFERENCES account(id),
    to_account_id BIGINT NOT NULL REFERENCES account(id),
    amount NUMERIC(18, 2) NOT NULL CHECK (amount > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (from_account_id <> to_account_id)
);

CREATE TABLE transfer_entry (
    request_id UUID NOT NULL REFERENCES transfer_record(request_id),
    account_id BIGINT NOT NULL REFERENCES account(id),
    delta NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (request_id, account_id)
);

INSERT INTO account (id, balance)
VALUES (101, 500000.00), (202, 250000.00);
```

This model is for learning purposes: `CHECK (balance >= 0)` protects balances from turning negative; primary key `request_id` prevents duplicate recording of a transfer by request ID; foreign keys prevent referencing non-existent accounts. Two entries have balancing `delta` values at the application level, such as `-120000.00` and `+120000.00`. The schema above **does not automatically check that the sum of two entries equals 0**, that the number of entries equals 2, or the validity of the full transaction lifecycle. A real financial system needs additional controls and reconciliation.

Never use `double`/`float` in Java for monetary math; use `BigDecimal` with agreed rounding rules, currency units, and precision limits. The `NUMERIC(18, 2)` type in the example is also suitable only when the currency/domain uses two decimal places.

### 3.1. SQL Steps Within the Same Transaction

Suppose we transfer 120,000 from account `101` to `202`:

```sql
BEGIN;

-- Lock related rows before reading/evaluating conditions.
SELECT id, balance
FROM account
WHERE id IN (101, 202)
ORDER BY id
FOR UPDATE;

-- The application must confirm both rows exist and account 101 >= 120000.
-- If not satisfied, ROLLBACK and stop; do not execute the statements below.

UPDATE account
SET balance = balance - 120000.00, updated_at = now()
WHERE id = 101;

UPDATE account
SET balance = balance + 120000.00, updated_at = now()
WHERE id = 202;

INSERT INTO transfer_record
    (request_id, from_account_id, to_account_id, amount)
VALUES
    ('00000000-0000-4000-8000-000000000007', 101, 202, 120000.00);

INSERT INTO transfer_entry (request_id, account_id, delta)
VALUES
    ('00000000-0000-4000-8000-000000000007', 101, -120000.00),
    ('00000000-0000-4000-8000-000000000007', 202,  120000.00);

COMMIT;
```

This SQL example presents the **happy path when conditions hold**; it is not a standalone script that handles an insufficient-balance branch on its own. In a real application, checks decide between `COMMIT` or `ROLLBACK` and verify the updated row count before continuing.

Result after a successful commit:

| Account | Before | Change | After |
| --- | ---: | ---: | ---: |
| `101` | 500,000 | -120,000 | 380,000 |
| `202` | 250,000 | +120,000 | 370,000 |
| **Total** | **750,000** | **0** | **750,000** |

If the entry `INSERT` fails and the transaction rolls back, both earlier balance updates are also undone. If the application loses its connection **during commit**, do not assume rollback occurred: the commit outcome may be uncertain from the client side.

### 3.2. When Is Read-and-Lock Needed?

In PostgreSQL, `SELECT ... FOR UPDATE` locks the selected rows until the transaction ends, preventing other transactions from immediately updating or acquiring conflicting locks on those same rows. Competing transactions may wait and then observe the new state or receive an error depending on the isolation level.

Reading both accounts within the same transaction serves two purposes: checking existence/business conditions and keeping a sufficiently stable state to compute before writing. However, `FOR UPDATE` only locks **the rows found**; it does not lock rows that may appear later or protect aggregate conditions over a changing set of records.

To reduce deadlock risk when many transactions transfer money back and forth, lock accounts in a **fixed order** (for instance ascending `id`), regardless of which is source and which is destination. This reduces circular-wait conflicts among transactions following the same rule, though it does not eliminate all deadlocks.

## 4. Implementing in Java with Spring JDBC

With Spring, `@Transactional` defines the transaction boundary on the business method. `JdbcTemplate` operations must participate in the corresponding `DataSource` and transaction manager. The example below illustrates locking each account in ascending `id` order, reading state, and writing multiple rows in **one** transaction:

```java
import java.math.BigDecimal;
import java.util.UUID;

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
    public void transfer(
            UUID requestId, long fromId, long toId, BigDecimal amount) {
        if (requestId == null || fromId == toId
                || amount == null || amount.signum() <= 0
                || amount.scale() > 2) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        long first = Math.min(fromId, toId);
        long second = Math.max(fromId, toId);

        // Both SELECTs run on the same connection/transaction;
        // lock accounts in id order to reduce deadlocks.
        BigDecimal firstBalance = jdbc.queryForObject(
            "SELECT balance FROM account WHERE id = ? FOR UPDATE",
            BigDecimal.class, first);
        BigDecimal secondBalance = jdbc.queryForObject(
            "SELECT balance FROM account WHERE id = ? FOR UPDATE",
            BigDecimal.class, second);

        BigDecimal sourceBalance =
            fromId == first ? firstBalance : secondBalance;
        if (sourceBalance.compareTo(amount) < 0) {
            throw new IllegalStateException("Insufficient funds");
        }

        int debited = jdbc.update(
            "UPDATE account SET balance = balance - ?, "
                + "updated_at = now() WHERE id = ?",
            amount, fromId);
        int credited = jdbc.update(
            "UPDATE account SET balance = balance + ?, "
                + "updated_at = now() WHERE id = ?",
            amount, toId);

        if (debited != 1 || credited != 1) {
            throw new IllegalStateException("Unexpected account update");
        }

        jdbc.update(
            "INSERT INTO transfer_record "
                + "(request_id, from_account_id, to_account_id, amount) "
                + "VALUES (?, ?, ?, ?)",
            requestId, fromId, toId, amount);

        jdbc.update(
            "INSERT INTO transfer_entry (request_id, account_id, delta) "
                + "VALUES (?, ?, ?)",
            requestId, fromId, amount.negate());
        jdbc.update(
            "INSERT INTO transfer_entry (request_id, account_id, delta) "
                + "VALUES (?, ?, ?)",
            requestId, toId, amount);
        // Success: Spring commits when the method returns normally.
        // RuntimeException or DataAccessException: rolls back by default.
    }
}
```

**Important points when applying:**

1. If an account is not found, `queryForObject` throws a Spring JDBC exception; the transaction must roll back. Never ignore the error and continue assuming a balance of 0.
2. The example only accepts amounts with at most two decimal places; in production, validate value limits, currency units, transfer permissions, and account status according to actual business rules.
3. `@Transactional` rolls back by default on `RuntimeException` and `Error`; for **checked exceptions**, configure `rollbackFor` or explicitly translate errors into an appropriate exception type when rollback is required. Never swallow an exception and return a "success" result.
4. Calling `this.transfer(...)` inside the same class under Spring's default proxy mode may **bypass the transaction proxy**. Transactional methods should be called through the Spring-managed bean.
5. Never create another `Connection` or run SQL against a different `DataSource` inside the same operation assuming it shares the same transaction. A unified transaction manager and connection management mechanism are required.
6. Checking affected row counts on `UPDATE` helps detect abnormal conditions; `CHECK`, `PRIMARY KEY`, and `FOREIGN KEY` constraints continue protecting data at the DB layer.

**Mandatory test cases in the test environment:** successful transfer; insufficient balance; non-existent account; duplicate `request_id` insert; failure writing entries after updating balances; two concurrent transfers; and connection drop/timeout. For errors occurring before commit, after rollback the total balance and history records must return to their initial state.

## 5. Managing Transactions Manually with Plain JDBC

Without a framework, JDBC usually operates with `autoCommit = true`: each completed statement is committed individually. To group multiple operations, disable auto-commit on **the same `Connection`**:

```java
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;

public void runUnitOfWork(DataSource dataSource) throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        boolean oldAutoCommit = connection.getAutoCommit();
        connection.setAutoCommit(false);
        try {
            // 1. SELECT ... FOR UPDATE on this connection.
            // 2. Check business conditions.
            // 3. UPDATE multiple rows, INSERT history using the same connection.
            // 4. Verify updated row counts and required invariants.
            connection.commit();
        } catch (SQLException | RuntimeException failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                failure.addSuppressed(rollbackError);
            }
            throw failure;
        } finally {
            connection.setAutoCommit(oldAutoCommit);
        }
    }
}
```

This is a **transaction management skeleton**, not a complete transfer function; actual SQL must use `PreparedStatement`/parameterization and ensure all statements use the managed `connection`. Restoring `autoCommit` in `finally` should align with the application's connection pool policy and connection-error handling; if rollback/commit failed, the connection may no longer be safe for reuse.

If business logic fails (such as insufficient inventory), throw an exception or end the branch with an explicit rollback. Never call `commit()` inside a helper before all records are written. In plain JDBC, implicit rollback upon closing a connection is not a mechanism applications should rely on instead of explicit `rollback()`.

## 6. Do Multiple Reads in One Transaction Always See a Consistent Snapshot?

**Not necessarily.** A transaction does not automatically guarantee that every `SELECT` sees the same snapshot across all DBMSs or all isolation levels.

In PostgreSQL:

| Isolation Level | Key Behavior for Multiple Reads | Consequence on Writes |
| --- | --- | --- |
| `READ COMMITTED` (default) | Each statement sees a snapshot as of the start of that statement; two consecutive `SELECT`s can see different committed data. | Requires locks or conditional writes when a just-read value drives a write decision. |
| `REPEATABLE READ` | Normal reads within the transaction see a consistent transaction snapshot. | Must still handle update conflicts/serialization errors; a stable snapshot does not automatically protect all cross-row invariants. |
| `SERIALIZABLE` | Aims to produce outcomes equivalent to some serial execution order. | May abort a transaction with a serialization error; the application must retry the **entire transaction** when appropriate. |

Identical isolation level names across DBMSs do not guarantee identical implementation details. Before applying locking techniques, check the behavior of the database engine in use.

### 6.1. Lost Update When Reading and Writing Precomputed Values

Two requests both read inventory `available = 5`; each wants to sell 4 items. If both read and run `UPDATE inventory SET available = 1`, one write can overwrite the other's result. Putting them in two independent transactions does not necessarily eliminate the bug.

A common solution is a **conditional update in one atomic statement**:

```sql
UPDATE inventory
SET available = available - 4
WHERE product_id = 88
  AND available >= 4;
```

The application checks the updated row count: `1` means the quantity was reserved per the condition; `0` means the item does not exist or stock was insufficient at update time. In PostgreSQL under `READ COMMITTED`, when this statement contends on the same row, the condition is re-evaluated appropriately after waiting for the conflicting update. Then the application writes `orders` and `order_items` **in the same transaction**; if order creation fails, the inventory deduction is rolled back.

This is a simple option when modifying **one row conditionally**. For rules requiring reading multiple rows before deciding or involving sums across many rows, stronger lock and isolation designs are needed.

### 6.2. Write Skew and Conditions Over a Set of Records

Suppose an on-call shift must always have at least one staff member on duty. Two transactions both read that two employees A and B are on call. Transaction 1 sets A off duty; transaction 2 sets B off duty. Because each transaction updates only a different row, locking those two rows individually may not block both from committing if the reads are not properly protected.

This is an example of **write skew**: each update is valid given the condition it read, yet the combined result violates the invariant. Consider locking a parent/representative row for the shared state, locking the entire relevant row set in a consistent order, or using `SERIALIZABLE` with retries. Never assume that because a transaction "read all the rows," it has locked them.

## 7. Common Errors and Contention Scenarios

| Scenario | Signal or Cause | Handling |
| --- | --- | --- |
| Insufficient balance / out of stock | Business condition not met | Roll back; return a meaningful business error; do not retry blindly. |
| `UNIQUE`/`FOREIGN KEY` violation | Duplicate request ID or invalid referenced record | Roll back; identify which constraint was violated before mapping the error. |
| Deadlock | Two transactions hold locks and wait on each other in a cycle | DB picks one transaction to abort; roll back/retry the entire transaction per policy, with capped attempts and suitable backoff. |
| Serialization failure | DB cannot maintain a serializable execution schedule | Retry the entire transaction when the business code can safely re-run. |
| Lock timeout | Waiting for a lock exceeded limit | Check transaction state, roll back or exit per policy; inspect overly long transactions. |
| Connection lost during commit | Client cannot tell whether DB committed or not | Look up by unique request ID / idempotency key; avoid creating a new transfer automatically. |

In PostgreSQL, common SQLSTATE codes are `40P01` for deadlock, `40001` for serialization failure, and `23505` for unique violation. Do not identify errors by matching English error messages, and do not conflate these three error groups.

**Proper retries:** open a **new** transaction, re-read all conditional data, recompute changes, and reuse a consistent `request_id`. If the previous attempt committed while the client missed the response, the `request_id` unique key detects the existing operation; the system must compare request contents, status, and saved outcome before treating the retry as a success. A unique key prevents duplicate inserts, yet by itself does not fully solve API idempotency.

## 8. Choosing the Right Transaction Boundary

A transaction should generally start right before the group of reads/writes that must be consistent and end immediately after the required records are updated:

- **Never hold a transaction while waiting for a user** or performing long work that does not need database access; this holds connections and locks too long.
- **Never call external HTTP/email/payment services inside a transaction assuming a DB rollback will undo effects in another system.** One DB's transaction does not cover services outside it. To emit events reliably post-commit, consider a **transactional outbox**: write business state and an outbox record in one transaction, then have a worker deliver events and handle duplicates on the receiving side.
- **Never split one atomic operation into multiple transactions** just to shorten lock hold time if splitting breaks the invariant. If a workflow is long-running, design workflow state, intermediate statuses, idempotency, and controlled compensation.
- **Never nest transactions arbitrarily.** In Spring, `PROPAGATION_REQUIRED` normally shares the existing transaction; `REQUIRES_NEW` creates an independent transaction that can commit even if the outer transaction rolls back. Use it only when that behavior is truly required.
- **Limit read/write data and lock hold time:** index lookup columns, lock in a consistent order, monitor deadlocks and slow queries. Evaluate query plans and scanned row counts before using `FOR UPDATE` on large sets.

Clearly separate **read-only transactions** used for reports or rendering screens from **read-modify-write transactions** used to enforce invariants. When reading only, choose isolation according to report consistency needs; when reading then writing, identify which data must be protected from concurrent modification.

### Relationship to Backups, Security, and Schema Evolution

Transactions ensure data has consistent commit boundaries, yet they do not replace backups, storage monitoring, or restore testing. For schema migrations, account for concurrently running application versions and how they write across multiple tables; structural changes may require phased rollout strategies to avoid breaking changes between versions.

For security, every query must use parameterization and execute with appropriate access privileges. Locks and transactions do not guarantee a caller is authorized to transfer money or read an account. Recording transaction traces helps investigation, though logs must not expose secrets, PII, or SQL statements containing sensitive parameters.

## 9. Practice Exercise: Creating a Multi-Line Order

**Problem:** a customer orders two products, each with a different quantity. Design a transaction that creates the `orders` row, the `order_items` rows, and deducts inventory for each product. No completed order may remain if any line item has insufficient stock.

A suitable algorithm outline:

1. Start the transaction; use a unique request ID if the API supports retries.
2. Validate customer info/order authorization; normalize the product list, merge duplicate product lines, and sort `product_id` in a fixed order.
3. For each product, run `UPDATE inventory SET available = available - ? WHERE product_id = ? AND available >= ?`, check for exactly one affected row; if any returns 0, roll back.
4. Write `orders` and all `order_items` in the same transaction, with foreign keys and required constraints.
5. Commit; only return completion status once commit succeeds. If confirmation needs to be sent, use an appropriate post-commit/outbox mechanism.

**Review questions:**

1. If line 1's stock was deducted yet line 2 lacks inventory, what must the data look like after rollback?
2. Why is using `synchronized` inside one Java instance insufficient protection when the service runs on multiple instances?
3. If two users concurrently order a product with only 1 unit remaining, what scenario does `UPDATE ... WHERE available >= 1` prevent?
4. When should `SELECT ... FOR UPDATE` be used, and when is a single conditional update statement enough?
5. Why does losing connection during `COMMIT` differ from an explicit error before commit?
6. How can a DB transaction and an event sent to a shipping service avoid long-term drift when a process stops abruptly?

## Takeaways

**A consistent business operation needs a clear transaction boundary**, yet `BEGIN`/`COMMIT`/`ROLLBACK` only address the atomicity of changes. When reading and writing multiple records, define invariants, choose locking or conditional updates, understand isolation levels, verify actual affected row counts, and prepare for concurrent conflicts. In Java, use a transaction manager or the same JDBC connection throughout the unit of work; handle rollbacks, retries, and indeterminate commit outcomes with verifiable mechanisms.
