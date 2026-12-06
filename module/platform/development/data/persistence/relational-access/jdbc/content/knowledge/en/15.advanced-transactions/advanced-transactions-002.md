# Rolling Back to a Savepoint and Determining Which Changes Remain in Effect

## 1. Why Partially Roll Back a Transaction?

In a Java application using **JDBC** to access a relational database, a business operation may consist of multiple SQL statements that must be processed within the same transaction. However, not every step must succeed for the core business operation to continue.

For example, an order creation workflow consists of:

1. Deduct inventory quantity.
2. Create the order.
3. Record coupon usage.
4. Decrement the remaining uses of the coupon.

The first two steps are **mandatory**. The next two steps are **optional**: if the coupon has no remaining uses, the order is still created without applying the discount. To do this consistently, the application must cleanly discard the incomplete changes of the coupon branch while keeping the order changes in the transaction.

JDBC supports **savepoints** (markers within a transaction) to handle this scenario:

- `Connection.setSavepoint()` or `setSavepoint(String)` creates a marker.
- `Connection.rollback(Savepoint)` undoes the work performed **after the marker**, according to the DBMS's transaction semantics.
- `Connection.releaseSavepoint(Savepoint)` releases the marker when it is no longer needed.
- `Connection.commit()` confirms the **remaining** changes in the transaction.
- `Connection.rollback()` (with no arguments) undoes the **entire current transaction**.

**Lesson objective:** correctly use standard JDBC APIs to roll back to a savepoint, explain which changes are still pending commit, which changes have been discarded, and when they are considered durable; handle errors, `PreparedStatement`, update counts, and driver compatibility limits.

## 2. Understanding Savepoint Boundaries Correctly

Consider the sequence of operations in a transaction with `autoCommit = false`:

```text
BEGIN transaction
    A: UPDATE inventory ...          -- deduct inventory
    B: INSERT INTO orders ...         -- create order
    S: SAVEPOINT before_coupon        -- save boundary
    C: INSERT INTO coupon_redemptions -- record coupon usage
    D: UPDATE coupons ...             -- attempt to decrement coupon uses
    R: ROLLBACK TO SAVEPOINT S        -- undo back to boundary
    E: SELECT ...                     -- inspect within same transaction
COMMIT
```

If operation `D` does not satisfy the condition (for example, the coupon has no uses left), `rollback(S)` undoes the changes that occurred after `S`, including the record inserted in `C`. Changes `A` and `B` lie **before** `S`, so they remain in the transaction. `E` only reads the current state; `COMMIT` is what confirms changes `A` and `B` if the transaction completes successfully.

```mermaid
flowchart TB
    Start["Start transaction"] --> A["A: Deduct inventory"]
    A --> B["B: Create order"]
    B --> SP["S: Set savepoint"]
    SP --> C["C: Record coupon usage"]
    C --> D{"D: Coupon update succeeded?"}
    D -->|Yes| Apply["Keep C and D; finish coupon branch"]
    D -->|No| RB["ROLLBACK to S: discard C and changes after S"]
    Apply --> Commit["COMMIT"]
    RB --> Commit
    Commit --> End["A and B are confirmed; C and D remain only if branch succeeded"]
```

| Point in time | Inventory deducted by A | Order B | Coupon redemption C | Transaction status |
|---|---|---|---|---|
| Before `BEGIN` | Not yet | Not yet | Not yet | No business transaction yet |
| After `A` and `B` | Changed in transaction | Created in transaction | Not yet | **Uncommitted** |
| After `S` and `C` | Change still present | Change still present | Present in transaction | **Uncommitted** |
| After `rollback(S)` | **Change still present** | **Record still present** | **Undone** | **Uncommitted** |
| After successful `commit()` | **Confirmed** | **Confirmed** | Not present | Transaction ended |

> **Key takeaway:** "Still in effect after `rollback(savepoint)`" is **not synonymous** with "committed." The remaining changes can still be canceled by a full `rollback()` or by the transaction failing to commit.

### Comparing Commonly Confused Operations

| JDBC Call | Effect | Confirms data durably? |
|---|---|---|
| `rollback(savepoint)` | Undoes up to the marked boundary, keeping earlier changes in the transaction | No |
| `releaseSavepoint(savepoint)` | Removes the marker; releasing itself does not discard changes | No |
| `commit()` | Confirms the remaining changes of the transaction | Yes, if commit succeeds under DB guarantees |
| `rollback()` | Discards all uncommitted changes of the current transaction | No |

A savepoint **is not an independent sub-transaction**. You cannot separately commit the part before a savepoint and then continue the outer transaction using `releaseSavepoint()`.

## 3. JDBC Savepoint APIs

```java
import java.sql.Connection;
import java.sql.Savepoint;

// connection is provided by JDBC, dedicated to the current transaction.
connection.setAutoCommit(false);

Savepoint checkpoint = connection.setSavepoint("after_mandatory_steps");

// Execute SQL statements to test after the checkpoint.

connection.rollback(checkpoint); // Undo changes after the checkpoint.
connection.commit();             // Confirm remaining changes.
```

Details of each API:

- `setAutoCommit(false)`: disables automatic commit after each statement on this connection, allowing the application to control the transaction. Savepoints must be used inside an active transaction and on a DBMS/driver that supports them.
- `setSavepoint()`: creates an unnamed savepoint; JDBC returns a `Savepoint` object for rollback or release.
- `setSavepoint("after_mandatory_steps")`: creates a named savepoint. The name may be subject to DBMS limits; there is no need to write a raw `SAVEPOINT ...` SQL statement when using this API.
- `rollback(checkpoint)`: returns to the marked position within the **same connection**. A savepoint cannot be used on another connection.
- `releaseSavepoint(checkpoint)`: drops the marker when you no longer need to roll back to it. A savepoint can become invalid after release, commit, full rollback, or other operations that invalidate it.
- `commit()` and `rollback()`: respectively confirm or cancel the transaction; when the transaction ends, savepoints attached to it can no longer be used.

Example with an unnamed savepoint:

```java
Savepoint beforeOptionalStep = connection.setSavepoint();
try {
    // Optional SQL statement.
    // ...
    connection.releaseSavepoint(beforeOptionalStep);
} catch (java.sql.SQLException error) {
    connection.rollback(beforeOptionalStep);
    throw error; // Illustrative only; the complete example in section 5 distinguishes business errors.
}
```

This snippet only shows syntax and does not yet manage commit and full rollback. In a real application, the transaction owner needs to control the transaction's end point.

### Checking Support

Not every driver and DBMS supports savepoints with the same level of capability:

```java
import java.sql.DatabaseMetaData;
import java.sql.SQLException;

DatabaseMetaData metadata = connection.getMetaData();
if (!metadata.supportsSavepoints()) {
    throw new SQLException("JDBC driver/database does not support savepoints");
}
```

Unsupported operations or operations performed in an invalid state may throw `SQLException` (in some cases `SQLFeatureNotSupportedException`). Check the documentation of your actual DBMS/driver, especially error handling inside transactions and savepoint validity after rollback.

## 4. Data Model for Practice

Suppose a sales system has the following tables:

```sql
CREATE TABLE inventory (
    product_id     BIGINT PRIMARY KEY,
    available_qty  INTEGER NOT NULL CHECK (available_qty >= 0)
);

CREATE TABLE coupons (
    id             BIGINT PRIMARY KEY,
    remaining_uses INTEGER NOT NULL CHECK (remaining_uses >= 0)
);

CREATE TABLE orders (
    id         BIGINT PRIMARY KEY,
    product_id BIGINT NOT NULL REFERENCES inventory(product_id),
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    coupon_id  BIGINT NULL REFERENCES coupons(id),
    status     VARCHAR(20) NOT NULL
);

CREATE TABLE coupon_redemptions (
    order_id  BIGINT PRIMARY KEY REFERENCES orders(id),
    coupon_id BIGINT NOT NULL REFERENCES coupons(id)
);
```

This is illustrative SQL using common relational syntax; some DBMSs have differences in data types, `CHECK` constraints, or foreign key declarations. Real-world cases may also need constraints to prevent overusing a coupon per customer, expiration dates, and eligibility conditions.

Initial state:

| Table | Row under consideration |
|---|---|
| `inventory` | `product_id = 2001`, `available_qty = 10` |
| `coupons` | `id = 51`, `remaining_uses = 0` |
| `orders` | No row with `id = 9001` yet |
| `coupon_redemptions` | No row with `order_id = 9001` yet |

Goal: place order `9001` buying two units of product `2001`. If coupon `51` has no uses left, still create the order and reduce inventory, but do not leave behind a "coupon redeemed" row.

Business conditions at the SQL level:

```sql
-- A: Deduct stock only when sufficient quantity is available.
UPDATE inventory
SET available_qty = available_qty - ?
WHERE product_id = ?
  AND available_qty >= ?;

-- B: Create the order without linking a coupon yet.
INSERT INTO orders (id, product_id, quantity, coupon_id, status)
VALUES (?, ?, ?, NULL, 'CREATED');

-- C: Tentatively record coupon usage.
INSERT INTO coupon_redemptions (order_id, coupon_id)
VALUES (?, ?);

-- D: Decrement coupon uses only when uses remain.
UPDATE coupons
SET remaining_uses = remaining_uses - 1
WHERE id = ?
  AND remaining_uses > 0;

-- E (only when D succeeds): Link the coupon to the order.
UPDATE orders
SET coupon_id = ?
WHERE id = ?
  AND coupon_id IS NULL;
```

`A` and `B` must succeed together. `C` through `E` form an optional group: if `D` affects `0` rows, roll back to the savepoint to remove `C`. If a mandatory statement fails or an unexpected system error occurs, roll back the entire transaction.

## 5. Complete JDBC Example: Keep the Order, Undo the Coupon

The example below uses a `DataSource` to obtain **a single connection**, parameterized `PreparedStatement`s, `Savepoint`, and `executeUpdate()` to decide whether to continue or undo.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Savepoint;
import java.util.Objects;

enum CouponOutcome {
    APPLIED,
    SKIPPED_NO_USES
}

record OrderPlacement(long orderId, CouponOutcome couponOutcome) {}

public final class OrderService {
    private final DataSource dataSource;

    public OrderService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public OrderPlacement placeOrder(
            long orderId, long productId, int quantity, long couponId)
            throws SQLException {

        if (orderId <= 0 || productId <= 0 || couponId <= 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order arguments");
        }

        // Example manages the transaction itself on a newly obtained dedicated connection.
        try (Connection connection = dataSource.getConnection()) {
            boolean originalAutoCommit = connection.getAutoCommit();
            if (!originalAutoCommit) {
                throw new SQLException("Expected an unmanaged auto-commit connection");
            }
            if (!connection.getMetaData().supportsSavepoints()) {
                throw new SQLException("Savepoints are not supported");
            }

            connection.setAutoCommit(false);
            boolean transactionEnded = false;

            try {
                // A. Deduct inventory: this is a mandatory step.
                String reserveSql = """
                        UPDATE inventory
                        SET available_qty = available_qty - ?
                        WHERE product_id = ?
                          AND available_qty >= ?
                        """;
                try (PreparedStatement ps =
                             connection.prepareStatement(reserveSql)) {
                    ps.setInt(1, quantity);
                    ps.setLong(2, productId);
                    ps.setInt(3, quantity);
                    if (ps.executeUpdate() != 1) {
                        throw new SQLException("Product missing or insufficient stock");
                    }
                }

                // B. Create order without coupon: this is a mandatory step.
                String insertOrderSql = """
                        INSERT INTO orders
                            (id, product_id, quantity, coupon_id, status)
                        VALUES (?, ?, ?, NULL, 'CREATED')
                        """;
                try (PreparedStatement ps =
                             connection.prepareStatement(insertOrderSql)) {
                    ps.setLong(1, orderId);
                    ps.setLong(2, productId);
                    ps.setInt(3, quantity);
                    if (ps.executeUpdate() != 1) {
                        throw new SQLException("Expected exactly one inserted order");
                    }
                }

                // S. After the two mandatory steps, mark the boundary.
                Savepoint beforeCoupon = connection.setSavepoint("before_coupon");

                // C. Create coupon redemption row (not yet confirmed).
                String redemptionSql = """
                        INSERT INTO coupon_redemptions (order_id, coupon_id)
                        VALUES (?, ?)
                        """;
                try (PreparedStatement ps =
                             connection.prepareStatement(redemptionSql)) {
                    ps.setLong(1, orderId);
                    ps.setLong(2, couponId);
                    if (ps.executeUpdate() != 1) {
                        throw new SQLException("Expected one redemption row");
                    }
                }

                // D. Decrement uses only if the coupon still has uses left.
                int couponUpdated;
                String useCouponSql = """
                        UPDATE coupons
                        SET remaining_uses = remaining_uses - 1
                        WHERE id = ?
                          AND remaining_uses > 0
                        """;
                try (PreparedStatement ps =
                             connection.prepareStatement(useCouponSql)) {
                    ps.setLong(1, couponId);
                    couponUpdated = ps.executeUpdate();
                }

                final CouponOutcome outcome;
                if (couponUpdated == 0) {
                    // Remove C and all changes after S;
                    // A and B remain in the transaction.
                    connection.rollback(beforeCoupon);
                    outcome = CouponOutcome.SKIPPED_NO_USES;
                } else if (couponUpdated == 1) {
                    // E. Only link the coupon after decrementing uses succeeded.
                    String linkCouponSql = """
                            UPDATE orders
                            SET coupon_id = ?
                            WHERE id = ?
                              AND coupon_id IS NULL
                            """;
                    try (PreparedStatement ps =
                                 connection.prepareStatement(linkCouponSql)) {
                        ps.setLong(1, couponId);
                        ps.setLong(2, orderId);
                        if (ps.executeUpdate() != 1) {
                            throw new SQLException("Cannot link coupon to order");
                        }
                    }

                    // Savepoint is no longer needed, but not yet committed.
                    connection.releaseSavepoint(beforeCoupon);
                    outcome = CouponOutcome.APPLIED;
                } else {
                    throw new SQLException(
                            "Unexpected coupon update count: " + couponUpdated);
                }

                // Only here are the remaining changes confirmed.
                connection.commit();
                transactionEnded = true;
                return new OrderPlacement(orderId, outcome);

            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback(); // Discard ALL uncommitted work.
                    transactionEnded = true;
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            } finally {
                // Restore configuration for the connection returning to the pool.
                // If rollback failed, avoid enabling auto-commit
                // because that operation could commit an incomplete transaction.
                if (transactionEnded) {
                    connection.setAutoCommit(originalAutoCommit);
                }
            }
        }
    }
}
```

**Assumptions for reading the example correctly:**

- The method receives a connection it owns and manages the transaction itself; a fresh connection is typically in auto-commit mode. If the project has a transaction manager, let the transaction manager control the connection and commit/rollback boundaries; do not copy the `originalAutoCommit` check verbatim.
- `couponId` is assumed to reference a valid coupon for the foreign key. If inserting into `coupon_redemptions` fails a constraint check, the example treats that as an error requiring a **full** rollback rather than blindly ignoring every `SQLException`.
- The condition `quantity > 0` is checked in Java, and the `UPDATE inventory` statement also checks sufficient stock in SQL itself. Checking `executeUpdate() == 1` protects the business condition and expected row count.
- In the `couponUpdated == 0` branch, `connection.rollback(beforeCoupon)` removes the newly inserted `coupon_redemptions` row. The `orders` row still exists in the transaction with `coupon_id = NULL`, and inventory remains reduced.
- In the `couponUpdated == 1` branch, the coupon decrement and order-linking changes are kept. `releaseSavepoint()` only releases the marker; the subsequent `commit()` confirms the changes.
- If an unexpected error occurs at any step, the no-argument `rollback()` cancels all uncommitted work. If rollback also fails, the rollback exception is attached to the original exception via `addSuppressed()`.
- Restoring `autoCommit` to `true` can end/commit an active transaction; therefore, the example restores it only when the transaction has ended via a successful commit or rollback. If rollback fails, a real system must evict the broken connection from the pool according to the pool/driver mechanism rather than reusing a connection with an uncertain state.

The code uses Java 17+ because of `record` and text blocks; the JDBC portion (`Connection`, `PreparedStatement`, `Savepoint`, and `ResultSet` when reading results) consists of standard APIs without any ORM dependency.

## 6. Determining Exactly Which Changes Remain in Effect

Returning to the sample data: initial inventory is `10`, coupon `51` has `0` uses, and order `9001` does not yet exist. With `placeOrder(9001, 2001, 2, 51)`:

| Point in time | `inventory.available_qty` | `orders(9001)` | `coupon_redemptions(9001)` | `coupons(51).remaining_uses` |
|---|---:|---|---|---:|
| Before transaction | 10 | Does not exist | Does not exist | 0 |
| After step A | 8 (uncommitted) | Does not exist | Does not exist | 0 |
| After step B, before savepoint | 8 (uncommitted) | Exists, `coupon_id = NULL` (uncommitted) | Does not exist | 0 |
| After C, D reports `0` | 8 (uncommitted) | Exists (uncommitted) | Exists (uncommitted) | 0 |
| **After `rollback(beforeCoupon)`** | **8 (uncommitted)** | **Exists (uncommitted)** | **Does not exist** | **0** |
| **After successful `commit()`** | **8** | **Exists, no coupon linked** | **Does not exist** | **0** |

In the example, the `UPDATE coupons` statement affects zero rows because `remaining_uses = 0`, so no coupon use was deducted. Even so, the coupon redemption record inserted earlier must be rolled back to the savepoint.

If coupon `51` had one use before the transaction began, `couponUpdated == 1` and the success branch keeps `C`, `D`, and `E`. Upon commit, inventory drops to `8`, the order has `coupon_id = 51`, one redemption row exists, and the coupon's remaining uses drops to `0`.

### Querying to Verify on the Same Connection

After `rollback(beforeCoupon)` but before `commit()`, you can inspect the state from **the exact connection executing the transaction**:

```java
String sql = """
        SELECT COUNT(*)
        FROM coupon_redemptions
        WHERE order_id = ?
        """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, orderId);
    try (java.sql.ResultSet rs = ps.executeQuery()) {
        rs.next();
        long redemptions = rs.getLong(1);
        // Expect 0 after rolling back to beforeCoupon.
    }
}
```

The result in the example is `0`. If you also query `orders` or `inventory` using this connection, you will normally see the uncommitted changes A and B of this same transaction. **Another** connection may not see A and B yet, depending on the transaction isolation level and DBMS. Therefore, when confirming "what remains in effect," always clarify whether you are **observing within the same transaction or after commit**.

Do not open a new connection to decide whether to roll back and expect it to participate in the same savepoint: a savepoint belongs to the transaction on the original connection.

## 7. Multiple Savepoints: How Far Does Rollback Go?

A transaction can create multiple savepoints in sequence:

```text
BEGIN
  A: INSERT orders
  S1: setSavepoint("after_order")
  B: UPDATE inventory
  S2: setSavepoint("after_inventory")
  C: INSERT coupon_redemptions
  D: UPDATE coupons
  R: rollback(S2)
  E: UPDATE orders SET status = 'READY'
COMMIT
```

After `rollback(S2)`:

- Changes `A` and `B` **remain** in the transaction.
- Changes `C` and `D` are undone.
- Change `E`, executed **after the rollback**, is kept if valid and the transaction eventually commits.
- `S1` still marks an earlier position, but the validity of savepoints and markers after a rollback must follow the DB/driver rules. Do not use a savepoint that has been released or invalidated.

If replaced with `rollback(S1)`, then `B`, `C`, and `D` are all undone, while `A` remains in the transaction. If the no-argument `rollback()` is called, `A` is discarded as well.

A helpful operational rule: **place the savepoint immediately before the optional block that may need to be undone**, name it after the business boundary rather than an individual SQL statement, and do not retain unnecessary savepoints.

## 8. Distinguishing Business Rejection from System Errors

In the order placement workflow, `couponUpdated == 0` is an **expected** outcome: the coupon is out of uses or no longer meets the criteria. You can intentionally roll back the optional branch and continue placing the order.

Conversely, an `SQLException` caused by a lost connection, deadlock, schema mismatch, foreign key failure, or unexpected constraint violation can leave the transaction state hard to determine. You should not handle all such exceptions with:

```java
try {
    // All SQL statements of the optional branch.
} catch (SQLException ignored) {
    // Ignore the error and proceed to commit.
}
```

That pattern is dangerous: ignoring a DB error can leave a transaction unrecovered or mask severe data errors. The appropriate approach:

1. Handle **expected business conditions** using an update count (`0`) or a well-defined check result.
2. If an **expected and recoverable** SQL error occurs after a savepoint, roll back to the savepoint before continuing; classify based on the driver/database contract, error type, and business rules. Do not treat every `SQLException` as "invalid coupon."
3. If the error is unexpected, the transaction state is uncertain, or rolling back to the savepoint fails, perform a full rollback and report the error to the caller.
4. Only commit after verifying all mandatory invariants.

For example, in PostgreSQL, many SQL errors put the transaction into an error (aborted) state; to continue that transaction, you usually must roll back to a valid savepoint or roll back the entire transaction. Other DBMSs behave differently. Always test the recovery path on the actual DB/driver you use.

## 9. Savepoints, Auto-Commit, and Connection Management

### You Must Control Transaction Boundaries

JDBC connections are usually issued with `autoCommit = true` by default unless configured otherwise by a framework, pool, or transaction manager. If each statement auto-commits, the application has no single transaction to roll back to a savepoint as intended.

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        // SQL steps and savepoints...
        connection.commit();
    } catch (SQLException | RuntimeException e) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            e.addSuppressed(rollbackFailure);
        }
        throw e;
    }
}
```

This is a minimal illustrative structure. In a real service, you must take care of restoring connection state and handling failed rollbacks, as shown in the complete example in section 5.

### Do Not Split a Transaction Across Two Connections

A `Savepoint` created by one `Connection` cannot be used to roll back on another connection. If step A opens one connection and step B opens a second connection, the operations do not share a simple JDBC transaction. Multiple SQL statements that must roll back together must use the **same connection** or an appropriate transaction coordination mechanism.

### Do Not Use Savepoints as Independent Nested Transactions

`releaseSavepoint()` does not mean "commit the child transaction." A subsequent full rollback can still cancel everything that passed the savepoint. Only the outer transaction's `commit()` confirms all remaining changes.

## 10. Limitations and Side Effects You Should Know

| Case | Why pay attention |
|---|---|
| `DDL` such as `CREATE TABLE`, `ALTER TABLE` | Some DBs perform an implicit commit or restrict DDL in transactions, which can defeat the intended savepoint behavior. Do not assume DDL can be rolled back like DML on every DBMS. |
| Auto-generated keys and sequences | Many DBMSs do not undo numbers allocated by a sequence/auto-increment on rollback; ID gaps may appear. Do not treat contiguous ID sequences as an invariant. |
| Sending email, calling HTTP, writing files | Effects outside the database are not reversed by JDBC `rollback(savepoint)`. If consistency is needed, consider writing the work intent to an outbox table inside the transaction and processing it after commit. |
| Triggers, procedures, side effects | SQL changes may be rolled back by the DB, but procedure behavior or external effects must be evaluated separately. |
| Locks and resources | How DBs hold or release locks when rolling back to a savepoint varies; do not assume all locks acquired after the savepoint are released immediately. |
| `ResultSet` and statements | Rollback can affect cursors or read resources depending on the driver, `ResultSet` type, and holdability. Avoid holding critical cursors across rollback steps without testing. |
| Transaction isolation | Other connections see uncommitted data differently depending on isolation level and DB. Check internal state using the current connection when needed. |
| Expired/invalidated savepoint | Commit, full rollback, release, or rolling back to an earlier point can invalidate certain savepoints. Do not reuse those references. |
| Commit failure | `executeUpdate()` succeeding and `rollback(savepoint)` succeeding do not guarantee `commit()` will succeed. If the commit outcome is unknown due to a lost connection, you need a reconciliation process or safe idempotent retry. |

A savepoint is a tool for **controlling changes of a single transaction within a DB**; it cannot replace consistency mechanisms between the database and external systems or across multiple independent databases.

## 11. Practice Verification

On a test database with a driver that supports savepoints, run the following scenarios:

**Scenario A — Coupon out of uses**

1. Seed data with `inventory(2001).available_qty = 10` and `coupons(51).remaining_uses = 0`.
2. Run `placeOrder(9001, 2001, 2, 51)`.
3. Verify the method returns `SKIPPED_NO_USES`; after commit, inventory is `8`, order `9001` exists with `coupon_id = NULL`, and there is no redemption.

**Scenario B — Coupon has remaining uses**

1. Use a new order ID and a coupon with at least one remaining use.
2. Run the workflow and confirm `APPLIED`.
3. After commit, inventory decreases, the order has the coupon linked, one redemption row appears, and the coupon's remaining uses decreases by one.

**Scenario C — Mandatory step fails**

1. Request a quantity greater than available stock.
2. Verify the method throws an error and the transaction is rolled back in full.
3. No order is created, no redemption exists, and inventory is unchanged.

**Scenario D — Full undo after savepoint rollback**

1. On a test connection, run A and B; set a savepoint; run C; call `rollback(savepoint)`.
2. Before committing, execute another mandatory step that simulates a failure.
3. Call no-argument `rollback()`; verify that **A and B are also canceled**, because they were still uncommitted.

**Scenario E — Invalid savepoint**

1. Create a savepoint on a connection inside a transaction.
2. Release the savepoint or commit the transaction.
3. Try reusing the old savepoint to observe the driver's `SQLException`; do not do this against real data.

### Self-Assessment Questions

- After `rollback(savepoint)`, why can changes before the savepoint still be canceled?
- How does `releaseSavepoint()` differ from `commit()`?
- If inserting a redemption succeeds but decrementing coupon uses returns `0`, why is it necessary to roll back to the savepoint?
- If the connection drops right during commit, can you be sure whether the transaction committed or rolled back based solely on `executeUpdate()` results?
- Why should you not catch every `SQLException` from the coupon branch and automatically continue placing the order?

### Key Takeaways

Savepoints let you **partially undo changes of an active JDBC transaction**. When calling `Connection.rollback(savepoint)`, changes after the marker are discarded; changes before it **still exist in the transaction and are uncommitted**. `releaseSavepoint()` only frees the marker, `commit()` confirms the remaining changes, and no-argument `rollback()` cancels the entire transaction. Use the same `Connection`, check update counts, and distinguish business rejections from system errors to decide properly between partial and full rollback.
