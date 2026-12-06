# Restoring Connection State Before Returning Ownership in JDBC

In Java applications using **JDBC**, a `Connection` does more than hold a transport channel to the database. It also carries **session state**: `autoCommit`, open transactions, isolation level, read-only mode, selected schema/catalog, and other settings. If a piece of code borrows a connection from a `DataSource`, modifies its state, and returns the connection to the pool without cleaning up, the next request may receive a session in an unexpected state.

This lesson belongs to the **Basic Transactions** chapter and focuses on the responsibilities of code that **owns connection usage rights**: defining the transaction boundary, calling `commit()` or `rollback()`, restoring modified properties, and calling `close()` at the right time. This is the foundation for implementing CRUD, error handling, and transactions using standard `java.sql` and `javax.sql.DataSource` APIs.

## 1. A borrowed connection is not a brand-new connection

With a pooled `DataSource`, each `getConnection()` call typically returns a **logical connection** pointing to a physical connection that may already have served a previous request. Depending on pool configuration, calling `close()` on the logical connection **returns usage ownership to the pool** so another request can borrow it next, rather than immediately closing the physical connection.

```text
Request A
   │
   ▼
dataSource.getConnection()
   │  Borrow Connection from pool
   ▼
Execute SQL / transaction
   │
   ├─ End transaction: commit or rollback
   ├─ Restore modified state
   ▼
connection.close()
   │  Return ownership
   ▼
Pool ──────────────► Request B borrows connection next
```

Suppose request A calls `setAutoCommit(false)` and then closes the connection without ending the transaction or restoring `autoCommit`. Request B could encounter errors, block waiting on locks, fail to see expected committed data, or execute SQL under an unintended transaction mode. A good pool usually has state-cleanup mechanisms, but **do not treat those mechanisms as an excuse to ignore the responsibilities of JDBC caller code**.

With unpooled `DriverManager.getConnection(...)`, `close()` typically closes the physical connection. Rolling back and closing promptly still matter: they release resources and locks and ensure predictable behavior on failure.

## 2. Which states can leak to the next usage?

| Property or resource | Typical JDBC API | Impact if left in wrong state |
| --- | --- | --- |
| Unfinished transaction | `commit()`, `rollback()` | Uncommitted changes and held locks may remain; behavior on `close()` depends on driver/pool. |
| Auto-commit mode | `getAutoCommit()`, `setAutoCommit(boolean)` | Later SQL statements may not auto-commit or may have an unexpected transaction boundary. |
| Read-only mode | `isReadOnly()`, `setReadOnly(boolean)` | Later writes may be rejected, or driver/server optimizations may differ; this is not a security permission mechanism. |
| Isolation level | `getTransactionIsolation()`, `setTransactionIsolation(int)` | Subsequent requests may observe unexpected consistency and locking behavior. |
| Catalog or schema | `getCatalog()`/`setCatalog()`, `getSchema()`/`setSchema()` | Unqualified SQL statements may read/write in a different data scope. |
| Cursor holdability on commit | `getHoldability()`, `setHoldability(int)` | `ResultSet` lifecycle may change; not all drivers support every mode. |
| Other session attributes | `setClientInfo()`, `setNetworkTimeout()`, SQL `SET ...`, role, temp tables | Specific settings may persist that `setAutoCommit(true)` cannot clear. |

**You do not need to save and reset every property in every method.** Record **only what the method actually modifies**, its initial state, and the corresponding cleanup responsibility. For example, if you never change schema or isolation level, there is no reason for every simple CRUD method to call `setSchema()` or `setTransactionIsolation()`.

Some settings are server hints or driver-dependent. Pool reset mechanisms also vary. When using session SQL like `SET ROLE`, changing timezones, session variables, or temporary tables, you need cleanup tailored to the DBMS and pool in use; standard JDBC setters do not cover everything.

## 3. Most important rule: finish the transaction before restoring `autoCommit`

According to the JDBC contract, if calling `setAutoCommit(...)` **changes the value of `autoCommit` while a transaction is active**, the current transaction will be **committed**. Therefore, seemingly harmless cleanup can turn a business failure into unintentionally persisted data:

```java
connection.setAutoCommit(false);
// Execute several INSERT / UPDATE statements...

// Wrong: if a transaction is still active, switching to true
// may COMMIT changes that were not rolled back.
connection.setAutoCommit(true);
```

The order to preserve is:

```text
Borrow connection, record initial state
                  │
                  ▼
      Start transaction intentionally
                  │
             Execute SQL
              /         \
          Success      Error
             │           │
          commit()   rollback()
              \         /
                  ▼
        Transaction has ended
                  │
                  ▼
     Restore autoCommit / modified properties
                  │
                  ▼
            close() connection
```

Note three points:

1. `Connection.close()` **does not replace** explicitly calling `rollback()` or `commit()`. Closing a connection while a transaction is active has implementation-dependent behavior; the application should determine the transaction outcome explicitly.
2. After `rollback()`, uncommitted changes of the transaction are undone within database capabilities; this does not guarantee that allocated sequence/identity values will be reused.
3. If `rollback()` **fails**, do not reflexively call `setAutoCommit(true)` because the transaction may still be active and could get committed. Treat the connection state as **uncertain** and ask the pool to discard or invalidate the connection via whatever mechanism the pool supports.

## 4. Practical example: money transfer and restoring `autoCommit`

Suppose there is a `bank_accounts` table:

```sql
CREATE TABLE bank_accounts (
    id BIGINT PRIMARY KEY,
    balance DECIMAL(19, 2) NOT NULL
);
```

Transferring money between two accounts is a business operation with **two `UPDATE` statements that must succeed or fail together**. If debiting succeeds but crediting fails, the transaction must roll back.

The example below uses `DataSource`, `PreparedStatement`, `BigDecimal`, and a single `Connection` for the entire transaction. The condition `balance >= ?` prevents deducting money when balance is insufficient; real financial systems also require concurrency control, auditing, and appropriate business rules.

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class TransferService {
    private final DataSource dataSource;

    public TransferService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void transfer(long sourceId, long targetId, BigDecimal amount)
            throws SQLException {
        if (amount == null || amount.signum() <= 0 || sourceId == targetId) {
            throw new IllegalArgumentException("Invalid transfer arguments");
        }

        try (Connection connection = dataSource.getConnection()) {
            boolean originalAutoCommit = connection.getAutoCommit();

            // This method owns the transaction of the connection borrowed from the pool.
            // If another component manages a transaction, use that transaction
            // manager's API instead of calling commit/rollback directly.
            if (!originalAutoCommit) {
                throw new SQLException(
                        "Expected an idle connection with autoCommit=true");
            }

            boolean transactionStarted = false;
            boolean transactionEnded = false;
            Throwable primaryFailure = null;

            try {
                connection.setAutoCommit(false);
                transactionStarted = true;

                String debitSql =
                        "UPDATE bank_accounts SET balance = balance - ? " +
                        "WHERE id = ? AND balance >= ?";
                try (PreparedStatement debit =
                             connection.prepareStatement(debitSql)) {
                    debit.setBigDecimal(1, amount);
                    debit.setLong(2, sourceId);
                    debit.setBigDecimal(3, amount);

                    if (debit.executeUpdate() != 1) {
                        throw new SQLException(
                                "Source account missing or insufficient funds");
                    }
                }

                String creditSql =
                        "UPDATE bank_accounts SET balance = balance + ? " +
                        "WHERE id = ?";
                try (PreparedStatement credit =
                             connection.prepareStatement(creditSql)) {
                    credit.setBigDecimal(1, amount);
                    credit.setLong(2, targetId);

                    if (credit.executeUpdate() != 1) {
                        throw new SQLException("Target account does not exist");
                    }
                }

                connection.commit();
                transactionEnded = true;

            } catch (SQLException | RuntimeException | Error failure) {
                primaryFailure = failure;

                if (transactionStarted && !transactionEnded) {
                    try {
                        connection.rollback();
                        transactionEnded = true;
                    } catch (SQLException rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                }

                throw failure;

            } finally {
                // Re-enable autoCommit only when commit or rollback
                // has been confirmed successful.
                if (transactionEnded) {
                    try {
                        connection.setAutoCommit(originalAutoCommit);
                    } catch (SQLException restoreFailure) {
                        if (primaryFailure != null) {
                            primaryFailure.addSuppressed(restoreFailure);
                        } else {
                            throw restoreFailure;
                        }
                    }
                }
            }
        }
    }
}
```

Example call:

```java
transferService.transfer(10L, 20L, new BigDecimal("250.00"));
```

**Lifecycle explanation:**

- **Before changing state:** save `getAutoCommit()`. Because the method manages its own transaction on a freshly borrowed connection, the example proactively requires the initial state to be `true`. A connection with `autoCommit=false` may belong to another transaction; you cannot arbitrarily take over its `commit()` ownership.
- **At start:** call `setAutoCommit(false)` and mark `transactionStarted`. Both updates use the **same `Connection`**, so they participate in one transaction.
- **On success:** when `commit()` succeeds, mark `transactionEnded=true` and restore `autoCommit` to its original value.
- **On error:** attempt `rollback()`; consider the transaction ended only when the call succeeds. `getSuppressed()` preserves rollback/restoration failures without losing the first business exception.
- **On leaving the method:** `try-with-resources` calls `close()`, releasing the connection or returning it to the pool per `DataSource` behavior. Never return open `ResultSet` or `PreparedStatement` objects to the caller.

This example **does not claim that a failed rollback can still recover the connection**. If `rollback()` fails, the code skips `setAutoCommit(true)` to avoid accidental commit. However, `close()` may pass through the pool's proxy; a production system must configure the pool to **evict/invalidate** connections with unknown transaction state rather than reusing them. That mechanism depends on the connection pool library and cannot be expressed generically with a single JDBC call across all pools.

Another note: if `commit()` throws `SQLException` due to a network error, the application may not be able to determine whether the server committed or not. Attempting `rollback()` is a reasonable cleanup step, but **does not prove** the business operation was not recorded. For operations with business impact, reconciliation or an idempotency key is required by design.

## 5. When changing multiple properties: record and restore only what you modified

Some operations need to read large amounts of data at a specific isolation level, enable read-only mode, or switch schemas. In that case, the method must save the original state **before making changes**:

```java
boolean oldAutoCommit = connection.getAutoCommit();
boolean oldReadOnly = connection.isReadOnly();
int oldIsolation = connection.getTransactionIsolation();
String oldSchema = connection.getSchema();
```

For example, an independent processing flow might require:

```java
// Set these properties before starting the transaction,
// as supported by the DBMS and JDBC driver.
connection.setReadOnly(true);
connection.setTransactionIsolation(
        Connection.TRANSACTION_REPEATABLE_READ);
connection.setSchema("reporting");
connection.setAutoCommit(false);

// Execute queries, then commit() or rollback()
// the transaction successfully before restoring state.
```

Once the transaction has **definitely ended**, restore the modified properties, for example:

```java
// Illustrative cleanup step, run only when the transaction is no longer active.
connection.setAutoCommit(oldAutoCommit);
connection.setTransactionIsolation(oldIsolation);
connection.setReadOnly(oldReadOnly);
connection.setSchema(oldSchema);
```

These are **snippets illustrating operation order**, not a copy-paste method handling every failure. In real code, each setter during restoration can throw `SQLException`; you should try to clean up the remaining properties and report errors fully rather than stopping after the first setter. Reset `setSchema(null)` or a specific schema only if supported by the driver and pool policy. Changing schema, read-only, or isolation **while a transaction is open** may be forbidden or have different semantics across DBMSs; configure them before starting the transaction and restore them after it finishes.

A well-designed read-only method usually **changes no properties unless necessary**. For example, if `DataSource` already provides connections with the desired configuration, avoid calling `setTransactionIsolation(...)` on every `SELECT` because it can incur extra round trips or alter locking behavior.

### Why do restoration order and setter failures matter?

| Event | How to handle |
| --- | --- |
| `rollback()` succeeds | Transaction ended; `autoCommit` and modified properties can be restored. |
| `commit()` succeeds | Transaction ended; state can be restored. |
| `rollback()` fails | Transaction state unknown; **do not** habitually switch `autoCommit` to `true`; must discard the suspect connection. |
| A restoration setter fails | Consider the connection incompletely restored; record the exception and ask the pool to invalidate appropriately. |
| Connection is already broken | Subsequent getter/setter calls may continue failing; do not expect all cleanup steps to succeed. |
| Another component owns the transaction | Do not call `commit()`, `rollback()`, or restore properties outside the owner's contract. |

## 6. Distinguishing the roles of application, transaction manager, and connection pool

These three components have distinct responsibilities:

| Component | Primary responsibility |
| --- | --- |
| **Direct JDBC code** | Bind parameters, execute SQL, define the scope of transactions it owns, close resources, and restore properties it modified. |
| **Transaction manager** (if used) | Decide commit/rollback and transaction boundaries across multiple statements or repositories. |
| **Connection pool** | Manage physical connection lifecycle, lend/return connections, validate health, and optionally reset certain attributes or evict broken connections. |

**Do not let two components independently take ownership of the transaction.** If the application uses a framework transaction manager, a repository typically receives a connection bound to the current transaction and **must not arbitrarily** call `setAutoCommit(true)`, `commit()`, or `rollback()`. This lesson applies directly to **self-managed transaction** JDBC code and situations where the developer is responsible for returning borrowed connection state.

When a pool supports resetting `autoCommit`, read-only, isolation, or schema, configure and verify that feature as an **additional safeguard**. Do not assume every pool resets all SQL session statements, roles, session variables, temporary tables, or LOB objects. If a critical property cannot be restored, the connection should not be returned to serve other requests.

One common misconception: `Connection.setReadOnly(true)` is only a hint or mode applied by the database depending on the case; it **does not replace** `SELECT`/`INSERT`/`UPDATE` privileges in the DBMS. Never rely on this property for tenant isolation or access control enforcement.

## 7. Common mistakes when returning connections

### Mistake 1: Calling only `close()` after a sequence of updates

```java
connection.setAutoCommit(false);
debit.executeUpdate();
credit.executeUpdate();
connection.close(); // Missing commit/rollback and state restoration.
```

If `Connection` comes from a pool, behavior when closing with an open transaction depends on the pool and driver. Always finish the transaction explicitly before returning the connection.

### Mistake 2: Restoring `autoCommit` before rolling back

```java
try {
    connection.setAutoCommit(false);
    update.executeUpdate();
} catch (SQLException error) {
    connection.setAutoCommit(true); // May commit the executed operation.
    connection.rollback();           // Too late.
}
```

The required order is **rollback first, then restore `autoCommit`** if rollback succeeded.

### Mistake 3: Losing the original error inside `finally`

```java
try {
    connection.setAutoCommit(false);
    // Execute SQL that may throw SQLException.
} finally {
    connection.setAutoCommit(true); // If this fails, it may mask the original SQL error.
}
```

When rollback or restoration also throws an error, the application should preserve the additional error using `Throwable.addSuppressed(...)` or an equivalent error-aggregation mechanism. `try-with-resources` automatically attaches `close()` errors as suppressed exceptions when a primary error exists, but **does not automatically handle** exceptions thrown inside a `finally` block you write yourself.

### Mistake 4: Changing schema and forgetting to restore it

```java
connection.setSchema("tenant_a");
// ... query ...
// Forgot to restore schema or discard the connection if restoration fails.
```

The next request might run SQL without explicit schema names in the wrong scope. In a multi-tenant system, this is a serious bug. Save the initial schema, restore it once the transaction ends, and verify the pool's reset/eviction policy.

### Mistake 5: Committing on your own while participating in the caller's transaction

A repository method receiving a `Connection` from the business layer must not call `commit()` on its own if the caller is grouping multiple repositories into one transaction. Usually a clear contract is defined: **a method that borrows a connection itself manages** its own transaction, whereas a method that **receives an externally owned connection** leaves transaction boundaries to the caller.

## 8. Hands-on verification with a connection pool

You can build a small test scenario on a test database:

1. Create an `accounts(id, balance)` table and use a pooled `DataSource`, configured with a small pool size so reuse is easy to observe.
2. Read `getAutoCommit()` before running the business operation; test a successful transaction with two `UPDATE`s and verify both changes committed.
3. Intentionally make the second `UPDATE` fail; verify after `rollback()` that both account balances are unchanged and `autoCommit` is restored before `close()`.
4. Borrow a connection on the next turn and inspect `getAutoCommit()`, `isReadOnly()`, and `getTransactionIsolation()`; do not assume it is the **same physical connection** unless the pool provides proof.
5. Try toggling read-only or isolation in a standalone scope, then restore it. Observe behavior with the real driver and pool; do not change properties mid-transaction if the driver forbids it.
6. Simulate a rollback error or connection loss in a test environment and inspect the pool's mechanism for evicting connections in an unknown state. Never inject intentional failures on connections holding important data.

Scenarios to verify:

| Scenario | Expected outcome |
| --- | --- |
| Both `UPDATE` statements succeed | `commit()` is called; balances update; `autoCommit` is restored. |
| Second statement fails | `rollback()` is called; no half-transaction persisted; state restored upon successful rollback. |
| Error occurs right at transaction start | Reports error; do not assume connection state is clean if setters ran partially. |
| Restoring `autoCommit` fails | Error is not swallowed; connection is treated as suspect and must be evicted per pool mechanism. |
| `rollback()` fails | Do not call `setAutoCommit(true)` just to clean up; investigate transaction outcome and evict suspect connection. |
| Repository receives connection from transaction manager | Repository does not alter the caller's transaction ownership. |

## 9. Checklist for self-managed JDBC transaction methods

- Clearly determine **who owns the connection and who owns the transaction** before calling `setAutoCommit(false)`.
- Record initial values of properties to be modified, especially `autoCommit`.
- Use the **same `Connection`** for every SQL statement in the transaction.
- Upon completion, call `commit()`; on error, attempt `rollback()` and preserve both the primary error and supplementary cleanup errors.
- Restore `autoCommit` and other settings only after the transaction has ended; never implicitly commit during cleanup.
- If rollback or state restoration fails, treat the connection as unsafe for reuse and handle according to pool capabilities.
- Close `ResultSet`, `PreparedStatement`, and connection via `try-with-resources`; never use a connection after returning ownership.

**Remember:** in JDBC, `close()` is the resource-return step, while **ending the transaction and restoring state** are separate responsibilities. A reliable method must know what it modified, successfully finish or undo the transaction before restoring, and never return a connection in an unclear state to serve the next request.
