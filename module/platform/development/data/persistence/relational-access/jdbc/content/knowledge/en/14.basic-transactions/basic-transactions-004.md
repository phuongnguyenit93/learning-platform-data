# Confirming Data with `commit` in JDBC

In JDBC, the `Connection.commit()` method marks the **success confirmation point** of a transaction: the data changes made within that transaction are confirmed as a single unit. This is an essential mechanism when a business operation requires multiple SQL statements to succeed together, such as creating an order consisting of header information and product line items, transferring money between two accounts, or recording a stock receipt and updating inventory.

This lesson belongs to the **Basic Transactions** chapter of JDBC. The goal is to understand the right time to call `commit()`, how to use `DataSource`, `Connection`, and `PreparedStatement` to group multiple CRUD operations into one transaction, and how to handle errors with `rollback()`. A particularly important rule: **`executeUpdate()` reports that the statement has been executed, but does not mean the entire transaction has been confirmed with `commit()`.**

## 1. What does `commit` confirm?

A transaction is a group of operations treated as a single unit by the database management system (DBMS). When an application uses explicit transactions, the workflow is typically:

1. Obtain a `Connection` from `DataSource`.
2. Switch the connection to manual transaction management via `setAutoCommit(false)`.
3. Execute `INSERT`, `UPDATE`, `DELETE`, or other required SQL statements on the **same connection**.
4. Only when **all** operations and business checks succeed, call `connection.commit()`.
5. If an error occurs before confirmation, call `connection.rollback()` to request discarding uncommitted changes.
6. Properly close `PreparedStatement`, `ResultSet`, and `Connection`.

For example, an order has two parts:

- Insert a row into `order_header` to create the order.
- Insert rows into `order_line` to record products belonging to the order.

If inserting into `order_line` fails due to a primary key or foreign key violation, the business usually does not want an "orphaned" `order_header` to exist. Placing both statements in **one transaction** and calling `commit` only when both succeed prevents this incomplete outcome.

```mermaid
flowchart TD
    A["Obtain Connection"] --> B["setAutoCommit(false)"]
    B --> C["Execute SQL statements on same Connection"]
    C --> D{"All statements and checks succeeded?"}
    D -->|Yes| E["commit(): confirm transaction"]
    D -->|No| F["rollback(): discard unconfirmed changes"]
    E --> G["Close resources"]
    F --> G
```

### Relationship to ACID properties

- **Atomicity:** changes in a transaction are confirmed together, or can be discarded if not yet confirmed.
- **Consistency:** a completed transaction must obey data constraints; the application must still design and validate business rules properly.
- **Isolation:** concurrent transactions observe each other according to the DBMS isolation level; `commit` does not automatically resolve all concurrency conflicts.
- **Durability:** once the DBMS reports successful confirmation, confirmed data is protected according to the durability guarantees of the DBMS and storage configuration.

Therefore, `commit()` is the **confirmation boundary**, while data validation rules, locking, isolation, and DBMS configuration remain necessary.

## 2. Auto-commit: why disable it before grouping multiple statements?

According to JDBC, a new `Connection` has **auto-commit** mode enabled by default. When enabled, each SQL statement is automatically confirmed upon completion per JDBC and driver rules. For typical `INSERT`/`UPDATE` statements, this usually means each successful `executeUpdate()` call is already independently confirmed.

```java
try (Connection connection = dataSource.getConnection()) {
    System.out.println(connection.getAutoCommit()); // Usually true by JDBC default
}
```

Compare two situations:

| Situation | When inserting order header succeeds, but inserting order line fails |
|---|---|
| `autoCommit = true` | The first statement may already be committed, so a subsequent `rollback()` cannot undo the committed change. |
| `autoCommit = false` | Both statements belong to the same transaction if executed on one `Connection`; `rollback()` can discard the first statement if the second fails. |

To control the confirmation timing yourself:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    // SQL operations executed on this same connection.

    connection.commit(); // Call only after all required steps succeed.
}
```

The short snippet above illustrates the API; **production code must include error handling and `rollback()`** as shown in the complete example later.

Points to remember:

- In `autoCommit = false` mode, a transaction is ended by `commit()` or `rollback()`; the next SQL statement on the connection joins the next transaction.
- `commit()` is designed for connections with auto-commit disabled; calling it while auto-commit is enabled may throw a `SQLException` per the JDBC contract.
- Calling `setAutoCommit(true)` while a transaction is active may **automatically commit** that transaction. Do not use re-enabling auto-commit as an error-handling approach.
- A transaction is bound to a **`Connection`**, not to a `PreparedStatement` object or to the entire `DataSource`. Two separate connections will not automatically share the same transaction.

## 3. Complete example: commit only when order creation succeeds

Suppose the database has two tables and supports transactions. The example uses application-supplied primary keys to focus on how `commit` works; in real applications, generated keys and `getGeneratedKeys()` may be used.

```sql
CREATE TABLE order_header (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
);

CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    FOREIGN KEY (order_id) REFERENCES order_header(id)
);
```

Assume the application has configured a valid `javax.sql.DataSource`, and the DB and table engine support transactions. With Java 8+ and a JDBC driver supporting the APIs used in the example:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderWriter {
    private OrderWriter() {
    }

    public static void createOrder(
            DataSource dataSource,
            long orderId,
            long customerId,
            long lineId,
            long productId,
            int quantity
    ) throws SQLException {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be greater than 0");
        }

        String insertOrder =
                "INSERT INTO order_header (id, customer_id) VALUES (?, ?)";
        String insertLine =
                "INSERT INTO order_line "
                + "(id, order_id, product_id, quantity) VALUES (?, ?, ?, ?)";

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                try (PreparedStatement orderPs =
                             connection.prepareStatement(insertOrder);
                     PreparedStatement linePs =
                             connection.prepareStatement(insertLine)) {

                    orderPs.setLong(1, orderId);
                    orderPs.setLong(2, customerId);
                    if (orderPs.executeUpdate() != 1) {
                        throw new SQLException("Failed to create order_header");
                    }

                    linePs.setLong(1, lineId);
                    linePs.setLong(2, orderId);
                    linePs.setLong(3, productId);
                    linePs.setInt(4, quantity);
                    if (linePs.executeUpdate() != 1) {
                        throw new SQLException("Failed to create order_line");
                    }
                }

                // Single point confirming both INSERT statements.
                connection.commit();

            } catch (SQLException | RuntimeException failure) {
                // If not yet committed, attempt to discard unconfirmed changes.
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    // Preserve original error; attach rollback error for diagnostics.
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

Example invocation:

```java
// dataSource is provided by the application configuration.
OrderWriter.createOrder(
        dataSource,
        1001L, // orderId
        25L,   // customerId
        5001L, // lineId
        901L,  // productId
        2      // quantity
);
```

**Points to observe in the example:**

1. `connection.setAutoCommit(false)` must be called **before the first write SQL statement**.
2. Both `orderPs` and `linePs` are created from the **same `connection` variable**.
3. `?` parameters are bound using `setLong()` and `setInt()`; values are not concatenated directly into SQL strings.
4. Checking the affected record count occurs before commit; if the count is unexpected, the method throws an error and enters the rollback branch.
5. There is only **one `connection.commit()` call** after all write steps succeed.
6. `catch` attempts to roll back when a SQL statement or check fails; if rollback also fails, the rollback error is recorded as a *suppressed exception* so it does not mask the original error.
7. `try-with-resources` closes the statements and connection even when an exception occurs. Closing the connection **does not replace** an explicit rollback call.

The keys `orderId` and `lineId` must satisfy uniqueness constraints. If an `order_line` already exists with that `lineId`, the second statement may raise a duplicate-key error. When `rollback()` succeeds, the newly inserted `order_header` row is also not retained.

### Why are the statements closed before commit?

In the example, the inner `try-with-resources` block finishes, closing both `PreparedStatement` objects before calling `connection.commit()` on the still-open connection. This is a valid sequence for executed `INSERT`/`UPDATE` statements. **Closing a `PreparedStatement` does not automatically commit the transaction.** If a statement holds a `ResultSet`, the `ResultSet` lifecycle must be managed according to driver rules before ending the transaction.

## 4. Distinguishing `executeUpdate()`, `commit()`, and `rollback()`

These three operations handle different responsibilities:

| API | Role | What must **not** be inferred |
|---|---|---|
| `PreparedStatement.executeUpdate()` | Sends a DML statement to the DBMS and returns the affected row count where applicable. | Does not guarantee a multi-step transaction has been committed if auto-commit is off. |
| `Connection.commit()` | Requests the DBMS to confirm the entire active transaction on the connection. | Does not confirm transactions on other connections; does not fix flawed business logic. |
| `Connection.rollback()` | Requests discarding **uncommitted** changes in the transaction. | Cannot cancel an already committed transaction with the same ordinary rollback command. |

Example:

```java
connection.setAutoCommit(false);

int inserted = ps.executeUpdate(); // May return 1.
if (inserted != 1) {
    connection.rollback();
    throw new SQLException("Unexpected INSERT result");
}

connection.commit();               // Confirm after verification.
```

If after `commit()` succeeds the business operation needs to be undone, the application must execute a **compensating transaction** (for example, an order cancellation or refund flow) depending on data rules; calling `rollback()` at that point will not reverse the earlier commit.

### After `commit()`, does auto-commit re-enable itself?

**No.** Calling `commit()` when `autoCommit = false` ends the current transaction while keeping the connection's auto-commit setting. If you subsequently execute another `UPDATE`, the new change belongs to a new transaction and still requires `commit()` or `rollback()`.

```java
connection.setAutoCommit(false);
updateFirstGroup(connection);
connection.commit();

updateSecondGroup(connection);
connection.commit(); // Needed for the second group of operations.
```

The two functions `updateFirstGroup` and `updateSecondGroup` here represent application SQL operations on that same `connection`, not built-in JDBC APIs.

## 5. What happens when `commit()` fails?

`commit()` can throw a `SQLException`, for example due to connection loss, I/O errors, transaction conflicts, or the DBMS being unable to confirm the transaction. Handling depends on when the error occurs.

**Before commit succeeds:** if a SQL statement fails, the program should roll back the transaction if the connection is still usable. This prevents leaving earlier statements half-done within the same transaction.

**Right during commit:** if the connection drops or the response is lost, the application sometimes **cannot be sure whether the DBMS committed or not**. Some DBMSs may have recorded the commit while the application never received the acknowledgment; calling `rollback()` after the error may also fail or fail to reverse a commit that already happened.

Therefore:

- Do not conclude that every `SQLException` from `commit()` means "definitely rolled back".
- Do not immediately retry the entire order-creation or transfer operation if there is a risk of duplicate data, unless the design already supports **idempotency** (such as a unique request ID, unique constraints, and a reconciliation flow).
- Preserve the original error details, inspect transaction status per operational procedures; when needed, use a unique business key to determine whether the outcome was persisted.
- Report success to the caller only after receiving a successful commit result. However, if an error occurs while **closing** the connection after commit, the commit may already have succeeded; distinguish error types in logs/diagnostics.

The `catch` pattern in Section 3 performs rollback on a **best effort** basis when an error occurs. It cannot guarantee the transaction was not committed if the `commit()` result was lost due to a network failure.

## 6. Common mistakes when using `commit`

| Mistake | Consequence | Correct approach |
|---|---|---|
| Forgetting `setAutoCommit(false)` | Each statement may be confirmed individually, losing multi-step atomicity. | Disable auto-commit before the first write statement. |
| Calling `commit()` immediately after each `INSERT` | A later step failing still leaves changes from earlier steps persisted. | Place commit after **all** operations in the business flow succeed. |
| Calling `DataSource.getConnection()` per statement | Statements may run in different transactions. | Pass one `Connection` across operations in the same transaction. |
| Catching and ignoring exceptions, then still committing | May commit incomplete or invalid data. | Handle failures per policy: roll back or explicitly determine whether continuation is safe. |
| Assuming `close()` automatically rolls back | Behavior with an active transaction when closing a connection may depend on driver/pool. | Explicitly call `commit()` or `rollback()` before closing. |
| Calling `setAutoCommit(true)` to "clean up" a connection on error | May accidentally commit a still-active transaction. | Roll back first; only change state after the transaction has safely ended. |
| Mixing raw SQL `COMMIT` with `Connection.commit()` | Driver and state-management logic may become inconsistent. | Prefer JDBC transaction-management APIs. |
| Thinking commit resolves all concurrent overwrites | Lost updates, deadlocks, or serialization errors can still happen. | Design isolation, locking, or optimistic locking per business needs. |

### Short transactions and batches

A long transaction can hold locks longer, increase contention, or consume more DBMS resources. Do not include slow HTTP calls, waiting on user input, or heavy unrelated processing while holding a transaction open.

When writing multiple records via `PreparedStatement.addBatch()` / `executeBatch()`, you can still wrap the entire batch in **one transaction** using `setAutoCommit(false)` and then calling `commit()` after checking the results. If the batch encounters an error, handle `BatchUpdateException` and roll back according to atomicity requirements. Some statements in the batch may already have executed before the error occurred, so **do not assume a batch rolls back automatically** merely because `executeBatch()` throws an exception.

## 7. Transaction scope, isolation levels, and DDL

**Single-connection scope.** Statements belonging to the same transaction must execute through the same `Connection`. For instance, opening a new connection in a child DAO puts the child DAO's statements in a separate transaction, even if the outer method has not committed yet.

**Isolation.** When transaction A commits, changes become confirmed data. However, transaction B using an older snapshot or a certain isolation level may not yet see those changes until starting a new transaction or snapshot. Therefore, you should not state "every connection will see the data immediately" while ignoring isolation levels and read timing.

**DDL.** Some DBMSs implicitly commit before or after schema-definition statements such as `CREATE TABLE` or `ALTER TABLE`; others have better support for transactional DDL. Do not assume that placing DDL between two `INSERT` statements can always be rolled back as a whole. The table-creation example in Section 3 is only for schema setup, **not** an operation to run mid-transaction during order creation.

**Capability support:** the examples assume the engine and driver support transactions. You can query `DatabaseMetaData.supportsTransactions()` to check basic support, while also verifying table types, isolation levels, and the behavior of your actual DBMS version.

## 8. How is `commit` different from a savepoint?

When a business flow has a part that may be retried or skipped, JDBC provides `Savepoint` if supported by the DBMS/driver:

```java
import java.sql.Connection;
import java.sql.Savepoint;

// Assume connection.setAutoCommit(false) has already been called.
Savepoint beforeOptionalStep = connection.setSavepoint();

try {
    // Execute an optional operation that might fail.
    performOptionalUpdate(connection);
} catch (SQLException problem) {
    connection.rollback(beforeOptionalStep);
    // Business decision: log or handle the error appropriately.
}

// Afterward, all retained changes still need to be committed.
connection.commit();
```

`performOptionalUpdate` is an illustrative application-defined method.

`rollback(savepoint)` only undoes changes made after that savepoint, whereas `commit()` remains the **final confirmation** for the remaining changes. A savepoint is not a "mini-commit", should not be used to mask violations of mandatory rules, and may have DBMS-specific limitations.

## 9. Verifying commit behavior experimentally

Use a real transactional test database rather than testing solely with a mocked `Connection`. With the `order_header` and `order_line` schema above, try these cases:

1. **Both inserts succeed:** call `createOrder(...)`, and after the method returns, open a **new connection** and verify there is exactly one `order_header` and one `order_line`.
2. **Second statement fails:** try a duplicate `lineId` primary key or suitable constraint so `INSERT order_line` fails; verify no new `order_header` from that call remains after rollback succeeds.
3. **Compare auto-commit:** separate the two inserts into two statements run under auto-commit mode; observe that failure of the second statement does not automatically remove data committed by the first.
4. **Multiple writes on the same connection:** call `commit()` after the first group, perform more operations in a second group; if the second group fails and rolls back, the first group remains present.
5. **Failure during commit:** simulate a connection failure in an appropriate test environment and verify the caller does not automatically conclude data was rolled back; if retrying, rely on a business key/idempotency.
6. **Visibility:** a second connection reads after commit in a new transaction; when evaluating results, check both the isolation level and snapshot timing of the reading connection.

You can use parameterized verification SQL queries:

```sql
SELECT COUNT(*) FROM order_header WHERE id = ?;
SELECT COUNT(*) FROM order_line WHERE order_id = ?;
```

When writing integration tests, intentionally clean up or isolate test data. In cases where a rollback error leaves data different from expectations, inspect the actual data state rather than relying solely on error messages.

## 10. Self-check questions

**1. Why is calling `executeUpdate()` successfully twice still not enough to conclude "the order has been confirmed"?**

Because when `autoCommit = false`, the executed SQL statements still belong to an uncommitted transaction. Only after `connection.commit()` succeeds is the confirmed result reported back by the DBMS.

**2. If you insert `order_header` and call `commit()`, and then inserting `order_line` fails, can you call `rollback()` to delete the just-committed `order_header`?**

No. `rollback()` only handles uncommitted changes in the current transaction. You need to place the commit point at the end of the entire business operation or execute an appropriate compensating transaction.

**3. After `commit()` succeeds, what will `connection.getAutoCommit()` be if `setAutoCommit(false)` was called beforehand?**

It remains `false`. The application must explicitly decide the next transaction and how to finish or close the connection.

**4. If `commit()` throws an error due to connection loss, is it certain that the data was not written?**

No. The state may be unknown because the DBMS might have committed while the application failed to receive the response. Reconciliation and idempotency mechanisms are needed if retrying.

**5. Why can a child method opening a new connection on its own break the caller's transaction?**

Because typical JDBC transactions are bound to each `Connection`. `commit()` on the outer connection does not confirm or roll back changes on a different connection.

## Takeaways when applying

`Connection.commit()` is the confirmation point for **all uncommitted SQL operations on the same connection**. To protect a multi-step business operation, disable auto-commit, execute parameterized SQL with `PreparedStatement`, inspect results, commit only when every condition succeeds, and roll back on failure. Handle exceptions from commit carefully because transaction outcomes can be indeterminate when communication with the DBMS is lost; close resources using `try-with-resources` and use idempotency designs for operations that may need retries.
