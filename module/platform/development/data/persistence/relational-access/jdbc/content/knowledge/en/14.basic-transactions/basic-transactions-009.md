# Coordinating Multiple Statements as a Single Business Unit

## 1. Why must multiple SQL statements succeed or fail together?

In a Java application using **JDBC** to access a relational database, a business operation rarely stops at a single SQL statement. For example, when transferring money between two accounts, the system needs to:

1. Deduct the amount from the source account.
2. Add that exact amount to the destination account.
3. Insert a transfer history record.

If operation (1) is saved while operation (2) or (3) fails, the data ends up in an inconsistent state: money was deducted without reaching the recipient, or the transfer has no audit trail.

A **transaction** provides a boundary so that multiple SQL statements are processed as **a single business unit**: if everything is valid, `commit`; if an error occurs, `rollback` the uncommitted changes within the same transaction.

```mermaid
flowchart TD
    A["Start transfer business flow"] --> B["Start JDBC transaction"]
    B --> C["UPDATE: debit source account"]
    C --> D{"Updated exactly 1 row?"}
    D -- No --> R["ROLLBACK entire transaction"]
    D -- Yes --> E["UPDATE: credit destination account"]
    E --> F{"Updated exactly 1 row?"}
    F -- No --> R
    F -- Yes --> G["INSERT: save transfer history"]
    G --> H{"Statement succeeded?"}
    H -- No --> R
    H -- Yes --> I["COMMIT transaction"]
```

In the diagram, all three statements must execute on the **same `Connection` and within the same transaction**. Each statement succeeding individually does not guarantee the entire business unit succeeded.

## 2. Why is default `autoCommit` unsuitable for multi-step operations?

In JDBC, `Connection` has an `autoCommit` mode. When enabled, JDBC typically commits each SQL statement upon completion per JDBC and driver rules. Thus, sequentially executed statements may be saved independently.

The following example **fails to achieve atomicity** for the business operation:

```java
// Illustrating a design flaw: each statement may commit individually.
try (Connection connection = dataSource.getConnection()) {
    // When autoCommit=true:
    executeDebit(connection);   // Change may already be committed.
    executeCredit(connection);  // On error, debit is not automatically undone.
    insertTransfer(connection);
}
```

The three methods above are illustrative only. Calling `rollback()` after the first statement has already committed **cannot revert** that commit.

For a business unit with multiple statements, explicitly manage the transaction boundary:

```java
connection.setAutoCommit(false);

try {
    // Execute DML SQL statements belonging to the same business flow.
    connection.commit();
} catch (SQLException | RuntimeException failure) {
    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        failure.addSuppressed(rollbackFailure);
    }
    throw failure;
}
```

This is the **core** pattern illustrating the transaction boundary; the complete example in Section 5 also handles acquiring/closing the connection, input validation, affected row counts, and restoring connection state.

| JDBC API | Meaning in manual transaction management |
| --- | --- |
| `setAutoCommit(false)` | Stop committing statements independently; begin manual transaction management |
| `commit()` | Request DBMS to confirm the current transaction's changes |
| `rollback()` | Request DBMS to undo uncommitted changes of the current transaction |
| `getAutoCommit()` | Inspect mode before changing it |
| `close()` | Release `Connection`; with a pool, usually returns connection to pool; do not use in place of `commit/rollback` |

**Do not treat `close()` as a reliable way to roll back.** Closing a connection while an unfinished transaction remains has driver-, pool-, and DBMS-dependent behavior. The application must explicitly end the transaction via `commit` or `rollback`.

## 3. Choose boundaries by business unit, not by individual SQL method

A transaction should encompass changes that **must stay consistent with one another** per business rules. For example:

| Business operation | Changes to coordinate | Success conditions |
| --- | --- | --- |
| Money transfer | Debit source, credit destination, write history | Sufficient funds, both accounts valid, all three steps written |
| Create order | Insert order, insert line items, reserve inventory | No missing line items; sufficient inventory |
| Cancel reservation | Update status, release capacity, create internal refund record | No half-canceled state |
| Internal points payment | Deduct points, add points, record transaction | Non-negative points, no duplicate transaction |

If a service calls three repositories, and **each repository opens and closes its own `Connection`**, those three statements do not belong to one transaction merely because they run in the same Java method. You must share **the exact same `Connection`** or use a transaction management mechanism capable of binding connections within the same scope.

In this lesson, we use plain JDBC with `DataSource`, `PreparedStatement`, `ResultSet` when reading, and `Connection` to manage transactions. Transaction management frameworks can reduce boilerplate, but do not alter the fundamental requirement: all statements requiring atomicity must reside in a real DBMS-supported transaction.

## 4. Sample data: two accounts and transfer history

The table design below uses two accounts and a history table, with PostgreSQL-compatible syntax. When porting to another DBMS, adjust timestamp types, constraint syntax, and verify that the tables genuinely support transactions; for instance, `TIMESTAMP` in SQL Server has a different meaning from the date-time type used here.

```sql
CREATE TABLE bank_accounts (
    account_id BIGINT PRIMARY KEY,
    balance DECIMAL(18, 2) NOT NULL,
    CONSTRAINT ck_account_nonnegative CHECK (balance >= 0)
);

CREATE TABLE money_transfers (
    transfer_id VARCHAR(64) PRIMARY KEY,
    source_account_id BIGINT NOT NULL,
    target_account_id BIGINT NOT NULL,
    amount DECIMAL(18, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_transfer_source FOREIGN KEY (source_account_id)
        REFERENCES bank_accounts(account_id),
    CONSTRAINT fk_transfer_target FOREIGN KEY (target_account_id)
        REFERENCES bank_accounts(account_id),
    CONSTRAINT ck_transfer_positive CHECK (amount > 0),
    CONSTRAINT ck_transfer_distinct_accounts
        CHECK (source_account_id <> target_account_id)
);

INSERT INTO bank_accounts (account_id, balance)
VALUES (1, 100.00), (2, 40.00);
```

We want to transfer **25.00** from account `1` to account `2`, with unique request ID `TX-001`. Expected outcome after the transaction succeeds:

| account_id | balance before | balance after |
| ---: | ---: | ---: |
| 1 | 100.00 | 75.00 |
| 2 | 40.00 | 65.00 |

The `money_transfers` table must simultaneously contain one row recording `TX-001`, source `1`, target `2`, and amount `25.00`. If any step does not complete, **both balances must remain unchanged** and the history record must not appear.

To prevent debiting when balance is insufficient, the debit SQL places the condition **directly inside the `UPDATE` statement**:

```sql
UPDATE bank_accounts
SET balance = balance - ?
WHERE account_id = ?
  AND balance >= ?;
```

When the account has enough money, the operation normally affects exactly **one row**. When the account is not found or balance is insufficient, it affects **zero rows**. Checking `executeUpdate()` detects the business failure even without a `SQLException`.

## 5. Complete example: coordinating three statements with one `Connection`

The example below uses Java 17+, a `DataSource` configured with a driver, and a connection to a DBMS that supports transactions on the tables above. Each transfer uses a dedicated connection, executes three statements in one transaction, and commits once at the end.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class MoneyTransferService {
    private final DataSource dataSource;

    public MoneyTransferService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void transfer(
            long sourceId,
            long targetId,
            BigDecimal amount,
            String transferId) throws SQLException {

        if (sourceId == targetId) {
            throw new IllegalArgumentException(
                    "Source and destination accounts must be different");
        }
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException(
                    "Amount must be greater than 0");
        }
        if (transferId == null || transferId.isBlank()
                || transferId.length() > 64) {
            throw new IllegalArgumentException(
                    "Invalid transfer ID");
        }

        // Do not silently round amounts with more than 2 decimal places.
        BigDecimal normalizedAmount =
                amount.setScale(2, RoundingMode.UNNECESSARY);

        try (Connection connection = dataSource.getConnection()) {
            boolean previousAutoCommit = connection.getAutoCommit();
            if (!previousAutoCommit) {
                throw new SQLException(
                        "Example requires a Connection with no active transaction");
            }
            connection.setAutoCommit(false);

            boolean transactionEnded = false;
            Throwable primaryFailure = null;

            try {
                int debitCount = debit(
                        connection, sourceId, normalizedAmount);
                if (debitCount != 1) {
                    throw new IllegalStateException(
                            "Source missing or insufficient balance");
                }

                int creditCount = credit(
                        connection, targetId, normalizedAmount);
                if (creditCount != 1) {
                    throw new IllegalStateException(
                            "Destination account does not exist");
                }

                insertTransfer(
                        connection, transferId, sourceId, targetId,
                        normalizedAmount);

                // Confirm only after all steps succeed.
                connection.commit();
                transactionEnded = true;
            } catch (SQLException | RuntimeException failure) {
                primaryFailure = failure;
                try {
                    connection.rollback();
                    transactionEnded = true;
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            } finally {
                // Only switch mode back once the transaction has ended.
                // setAutoCommit(true) while a transaction is open may commit.
                if (transactionEnded) {
                    try {
                        connection.setAutoCommit(previousAutoCommit);
                    } catch (SQLException resetFailure) {
                        if (primaryFailure != null) {
                            primaryFailure.addSuppressed(resetFailure);
                        } else {
                            throw resetFailure;
                        }
                    }
                }
            }
        }
    }

    private static int debit(
            Connection connection, long accountId, BigDecimal amount)
            throws SQLException {
        String sql = """
                UPDATE bank_accounts
                SET balance = balance - ?
                WHERE account_id = ? AND balance >= ?
                """;

        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setBigDecimal(1, amount);
            statement.setLong(2, accountId);
            statement.setBigDecimal(3, amount);
            return statement.executeUpdate();
        }
    }

    private static int credit(
            Connection connection, long accountId, BigDecimal amount)
            throws SQLException {
        String sql = """
                UPDATE bank_accounts
                SET balance = balance + ?
                WHERE account_id = ?
                """;

        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setBigDecimal(1, amount);
            statement.setLong(2, accountId);
            return statement.executeUpdate();
        }
    }

    private static void insertTransfer(
            Connection connection,
            String transferId,
            long sourceId,
            long targetId,
            BigDecimal amount) throws SQLException {
        String sql = """
                INSERT INTO money_transfers
                    (transfer_id, source_account_id,
                     target_account_id, amount)
                VALUES (?, ?, ?, ?)
                """;

        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, transferId);
            statement.setLong(2, sourceId);
            statement.setLong(3, targetId);
            statement.setBigDecimal(4, amount);

            if (statement.executeUpdate() != 1) {
                throw new SQLException(
                        "Failed to record transfer history");
            }
        }
    }
}
```

Calling the service:

```java
MoneyTransferService service = new MoneyTransferService(dataSource);

service.transfer(
        1L,
        2L,
        new BigDecimal("25.00"),
        "TX-001");
```

**Core design points:**

1. `DataSource.getConnection()` is called **once** within the transaction scope. All three functions `debit`, `credit`, and `insertTransfer` receive the same `Connection` object.
2. `setAutoCommit(false)` is called **before** the update statements. `commit()` runs only after verifying row counts and recording history.
3. Statements use `PreparedStatement` with `?` and properly typed setters; SQL is never built by concatenating user input.
4. `BigDecimal` preserves decimal arithmetic better than `double`. `setScale(2, UNNECESSARY)` accepts numbers representable exactly with two decimal digits and rejects numbers requiring rounding.
5. When `executeUpdate()` returns 0 on a mandatory step, the code explicitly throws `IllegalStateException` to trigger rollback. Business failures still require rollback just like SQL errors.
6. If rollback fails, the rollback exception is attached via `addSuppressed` to the original error to retain diagnostic details. In that case the transaction state may be unclear; the example skips restoring `autoCommit` and closes the connection.
7. When `commit` or `rollback` completes, the initial `autoCommit` state is restored. If restoration after `commit` fails, the call can throw `SQLException` **even though the business transaction already committed**; reconcile status before retrying.

Restoring connection properties must also align with the application's pool/transaction manager mechanism. The pattern above intentionally requires a `Connection` starting in `autoCommit=true` mode to avoid accidentally joining a transaction opened elsewhere. If using framework- or container-managed transactions, let that component own `commit/rollback` and connection boundaries, without toggling `autoCommit` inside.

## 6. Why must sub-operations not open their own connections?

A common mistake is each repository having methods like:

```java
// Wrong for a business flow requiring 3 atomic operations.
void debit(BigDecimal amount) throws SQLException {
    try (Connection c = dataSource.getConnection()) {
        // UPDATE source account...
    }
}

void credit(BigDecimal amount) throws SQLException {
    try (Connection c = dataSource.getConnection()) {
        // UPDATE destination account...
    }
}
```

Two calls to `getConnection()` can obtain two different sessions. Nothing guarantees they share a transaction. Even if both use the same `DataSource`, `commit` on one connection does not control changes on the other.

With plain JDBC, a simple organizational pattern is **the service owns the transaction boundary, and repositories accept the `Connection` passed in by the service**:

```java
// Suggested method signatures within the same application:
int debit(Connection c, long accountId, BigDecimal amount)
        throws SQLException;
int credit(Connection c, long accountId, BigDecimal amount)
        throws SQLException;
void insertTransfer(Connection c, String id, long sourceId,
        long targetId, BigDecimal amount) throws SQLException;
```

Sub-operation methods close the `PreparedStatement`/`ResultSet` they create, but **never close, commit, or roll back the passed-in `Connection`**. Only the service is responsible for deciding when the transaction ends.

A JDBC `Connection` should also not be used concurrently from multiple threads for sub-operations: run sequentially or use an appropriate transaction-coordination mechanism. Using multiple threads and multiple connections does not automatically turn into one atomic transaction.

## 7. Handling failures at each stage

Not every business failure manifests as a `SQLException`. Both return values and Java exceptions must be considered when deciding commit/rollback.

| Failure timing | Example | Proper handling |
| --- | --- | --- |
| Before opening transaction | `amount <= 0`, identical accounts | Reject immediately; no DB changes made |
| Source UPDATE affects 0 rows | Missing account or insufficient balance | Throw business error; `rollback` |
| Target UPDATE affects 0 rows | Receiving account not found | `rollback` the source debit as well |
| History INSERT unique key error | `transfer_id` already exists | `rollback` the just-executed debit and credit |
| DBMS reports constraint or deadlock error | `SQLException` at any step | `rollback` or check transaction status; decide controlled retry |
| Java exception during processing | `IllegalStateException`, calculation error | `rollback`; leave no partial updates |
| `rollback` fails | Connection loss or DBMS error | Preserve original error, record rollback error; state may be indeterminate |
| `commit` reports error or connection drops right at commit | Unknown whether DB committed | Treat outcome as **indeterminate**; check via business ID, avoid blind retries |

The last point is especially critical. When the application calls `commit()` and the connection drops, Java may receive an exception even though the DBMS received and executed the commit. Calling `rollback()` afterward **does not guarantee undoing** an already successful commit. For money transfers, assigning a unique `transfer_id` helps reconcile whether the request was recorded.

To support **safe retries**, the request ID must remain stable across attempts and have clear duplicate-handling rules. For instance, upon encountering a duplicate `transfer_id` error, the service must roll back the current transaction and then query the existing record, comparing source, target, and amount to distinguish a valid repeat request from reusing an ID for different parameters. Merely seeing that the key exists is not enough to automatically report success.

## 8. Atomicity, consistency, isolation, and durability

A transaction has four properties commonly abbreviated as **ACID**:

| Property | Meaning in the transfer example |
| --- | --- |
| **Atomicity** | Debit, credit, and history write commit together or roll back together |
| **Consistency** | Transitions from one valid DB state to another valid state under constraints and business checks |
| **Isolation** | Concurrent transactions must not cause anomalies beyond what the chosen isolation level permits |
| **Durability** | After a successful commit, the DBMS is responsible for persisting the result according to configured durability guarantees |

**A transaction does not automatically check every business rule.** It cannot know that a transfer must have a recipient distinct from the sender or that balances must never be negative unless the application/schema expresses those conditions.

The `CHECK(balance >= 0)` constraint and the `WHERE balance >= ?` condition are two complementary layers of protection. The transaction guarantees changes within its scope execute atomically, while data rules and constraints protect validity.

Whether a transaction is genuinely atomic also depends on the table type/storage engine and DBMS. For example, do not assume non-transactional tables can roll back completely.

## 9. Concurrency: transactions do not automatically resolve all contention

Suppose a source account has 100.00 and simultaneously receives two requests to transfer 80.00. The wrong approach is:

```text
Transaction A: SELECT balance -> 100.00
Transaction B: SELECT balance -> 100.00
Transaction A: UPDATE balance = 20.00
Transaction B: UPDATE balance = 20.00
```

If decisions rely on a previously read balance without locking or checking at update time, the system may suffer lost updates or record two transfers while deducting the balance only once.

In Section 5's example, the statement:

```sql
UPDATE bank_accounts
SET balance = balance - ?
WHERE account_id = ?
  AND balance >= ?;
```

performs condition checking and updating in the **same SQL statement**. On standard transactional DBMSs with appropriate locking/concurrency control, two updates contending on the same row are coordinated to prevent overdrawing past the balance. Still, exact behavior on lock timeouts, deadlocks, or serialization conflicts depends on the DBMS and isolation level.

JDBC allows inspecting or setting isolation levels via `getTransactionIsolation()` and `setTransactionIsolation(...)`. Common levels include:

- `TRANSACTION_READ_COMMITTED`: does not read uncommitted data from other transactions; repeated reads may still see different results.
- `TRANSACTION_REPEATABLE_READ`: adds protection for certain repeated-read anomalies; phantom/write-skew rules and implementations vary by DBMS.
- `TRANSACTION_SERIALIZABLE`: aims for results equivalent to a serial execution schedule, but may raise conflict errors requiring retries.

Do not assume a "high" isolation level replaces all business domain checks. For multi-row invariants (such as total balance across multiple accounts or related resource limits), locking strategies, constraints, appropriate isolation, and concurrency testing on the real DBMS may be required.

Deadlocks can also happen when two transactions update multiple accounts in opposite orders. Acquiring locks in a consistent order reduces deadlocks; if the DBMS still detects a deadlock, you must **retry the entire business unit** from the beginning with a retry limit and a stable request ID, after determining the status of the prior transaction. Never retry just the failed `UPDATE` statement while skipping the remaining steps.

## 10. What JDBC transactions do not cover

A standard JDBC transaction protects changes within **one database** via one connection or supported transactional resource. It does not automatically undo external effects such as:

- Sending emails or HTTP notifications.
- Charging real money through a third-party payment gateway.
- Writing files to another storage system.
- Publishing messages to a message broker not participating in the same transaction mechanism.

For example, if you call a notification API after debiting but before `commit`, the notification might be sent successfully and then the database rolls back: the recipient sees a notification for a transaction that does not exist.

A common solution is the **transactional outbox**: write an additional "notification to send" record to an `outbox` table **within the same transaction** as the business changes, committing them together; a separate process reads the outbox table to send later. This solution still requires duplicate-send handling (idempotency) and does not turn emails or HTTP into rollbackable operations.

Additionally, some DBMSs have DDL statements that cause implicit commits, and special tables may not support rollback like ordinary transactional tables. Keep basic transactions focused on DML (`INSERT`, `UPDATE`, `DELETE`) on transaction-supporting tables; consult DBMS documentation before mixing DDL or administrative commands into the same business flow.

## 11. Testing transactions by final outcome, not just exceptions

An integration test should run against a DBMS configured close to production, prepare initial balances, invoke the service, and then **open another connection to read the committed state**. Scenarios to verify:

| Scenario | Account 1 balance | Account 2 balance | History |
| --- | ---: | ---: | --- |
| Before transfer | 100.00 | 40.00 | No `TX-001` |
| Successful 25.00 transfer | 75.00 | 65.00 | Exactly one `TX-001` |
| Transfer 120.00, insufficient funds | 100.00 | 40.00 | No failed request ID |
| Destination account does not exist | 100.00 | 40.00 | No failed request ID |
| Duplicate `transfer_id`, history INSERT fails | Unchanged from before repeat attempt | Unchanged | No extra history created |
| Constraint or SQL error at final step | Unchanged from before call | Unchanged | No new history recorded |

The failure rows assume each test case starts from independently recreated data. If running multiple cases consecutively, compare against the **state immediately before that case**, rather than assuming every case starts from 100.00 and 40.00.

Testing should cover:

1. **Success:** all three steps are present together after commit; total balance across both accounts in the example stays constant (`100.00 + 40.00 = 75.00 + 65.00`).
2. **Mid-flow failure:** intentionally trigger a missing destination account after debiting the source and prove rollback restores the source balance.
3. **Final-step failure:** use an existing transfer ID so `INSERT` fails; prove both `UPDATE`s from the subsequent call rolled back.
4. **Concurrency:** run two competing transfers against the same balance; verify no negative balance or over-transfer occurs; check real deadlocks/timeouts.
5. **Uncertain commit result:** simulate connection interruption at the commit boundary (if the test harness allows), reconcile by `transfer_id`, and evaluate retries.

For monetary values, compare using `BigDecimal.compareTo(...) == 0` when the verification rule is numeric equality. `BigDecimal.equals` also compares `scale`, so `new BigDecimal("25.0").equals(new BigDecimal("25.00"))` is `false`.

## 12. Key principles to remember

- Choose **one transaction boundary for the entire business operation** that must commit/roll back together.
- Use **one `Connection`** across all JDBC statements belonging to that transaction.
- Disable `autoCommit` before operating, check `executeUpdate()` row counts, `commit` after all conditions pass, and `rollback` on error.
- Use `PreparedStatement` for parameters, `BigDecimal` for money, and DBMS constraints to keep data valid.
- Preserve the original error and rollback/connection-restoration errors for diagnostics; recognize when commit may have succeeded even though the application received an error.
- Design retries and unique identifiers around business rules; test concurrency and post-commit outcomes.
- Do not include email, HTTP, or external system actions in assumptions about what a JDBC transaction can "roll back".

**Remember:** In JDBC, "multiple statements as a single business unit" means related changes must share one `Connection` and one clear transaction boundary. The `commit()/rollback()` API provides atomic coordination; business checks, data constraints, concurrency handling, and testing are what ensure correct results under real-world conditions.
