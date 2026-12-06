# Coordinating Procedures with Application-Managed Transactions

> **Chapter:** Stored Procedures  
> **Context:** Java applications using **JDBC**, `DataSource`, `CallableStatement`, `PreparedStatement`, and `Connection` to combine stored procedures with CRUD operations within the same transaction.

An ordering service needs to create an order, call a stored procedure to deduct inventory, insert line items, and write an audit log. The procedure reports that stock deduction succeeded, yet the audit log step fails. Can the application use `Connection.rollback()` to undo **all** changes? The answer depends on whether the procedure runs on the **same connection and transaction**, whether it issues `COMMIT`/`ROLLBACK` itself or performs an operation causing an implicit commit, and whether the modified tables use a transaction-supporting engine.

This lesson focuses on one design rule: **the application service/use case is the transaction owner; stored procedures and DAOs are participants in that transaction**. They execute SQL without deciding when to commit. You will practice calling procedures with JDBC, coordinating with DAOs on one connection, catching errors, rolling back, verifying atomicity, and identifying cases where rollback cannot be guaranteed.

The primary implementation examples use **MySQL 8.0.16+ with InnoDB tables** and Java 17+; this version enforces `CHECK` constraints in the sample schema. `CREATE PROCEDURE`, `SIGNAL`, `DELIMITER` usage, and MySQL transaction specifics do not apply verbatim to PostgreSQL, SQL Server, or Oracle.

## 1. Who Owns the Transaction When Stored Procedures Are Involved?

A **stored procedure** is a SQL unit defined in the database and invoked via `CALL` or the DBMS's equivalent syntax. It can read data, update multiple tables, execute conditional branches, raise errors, and return data. **Having multiple SQL statements inside a procedure does not automatically make an entire Java use case a single transaction.**

If a service needs to execute:

1. DAO creates the order header.
2. Procedure reserves/deducts inventory.
3. DAO inserts line items.
4. DAO writes audit history.
5. Service reports the order as recorded.

then the transaction must span **all five database-related business steps**, not just the part inside the procedure.

| Division of Responsibility | When Audit DAO Fails | Atomicity |
|---|---|---|
| Each DAO calls `getConnection()` with auto-commit; procedure runs on a separate connection | Inventory or order may already be committed | Not satisfied |
| Service uses one connection, but procedure issues `COMMIT` itself | Changes before the procedure's commit may be unrecoverable | Broken |
| Service uses one connection, procedure only executes DML and raises errors without ending the transaction | Service can roll back uncommitted DML on transaction-supporting tables | Appropriate |
| Part of the business flow calls an HTTP API or another DBMS | `Connection.rollback()` only affects the active connection's transaction | Requires distributed design |

**Responsibility contract:**

- **Service:** defines transaction boundaries per business invariants; acquires and closes `Connection`; sets `autoCommit=false`; invokes DAOs/procedures; checks results; calls `commit()` or `rollback()`.
- **DAO and procedure caller:** receive `Connection` from the service; create and close `PreparedStatement`/`CallableStatement`/`ResultSet`; bind parameters; propagate errors; **never commit, roll back, or close the borrowed connection**.
- **Stored procedure:** executes its assigned SQL logic using transaction-safe DML, optionally raising errors via `SIGNAL`; **never executes `COMMIT`, `ROLLBACK`, alters `autocommit`, or runs DDL causing an implicit commit** while participating in an application transaction.
- **DBMS:** enforces locking, isolation, constraints, and atomic rollback per engine capabilities; the application must select a suitable engine/features.

```mermaid
flowchart TD
    A["OrderService.placeOrder()"] --> B["DataSource.getConnection()"]
    B --> C["setAutoCommit(false)"]
    C --> D["OrderDao.insertHeader(connection)"]
    D --> E["CallableStatement: CALL reserve_stock(...)"]
    E --> F["OrderDao.insertLine(connection)"]
    F --> G["OrderDao.insertAudit(connection)"]
    G --> H["OrderDao.markReserved(connection)"]
    H --> I{"All steps succeeded?"}
    I -->|Yes| J["connection.commit()"]
    I -->|No| K["connection.rollback()"]
    J --> L["Close/return connection"]
    K --> L
```

**Two connections obtained from the same `DataSource` do not automatically belong to the same transaction.** With plain JDBC, the service must pass the **exact `Connection` object carrying the transaction** to DAOs and stored procedure calls.

## 2. When Should Logic Be Placed in a Procedure?

Stored procedures are useful when a data-adjacent operation is reused across flows, needs fewer round trips, or leverages DBMS-specific SQL features. Still, a procedure needs a clear contract for inputs, outputs, error handling, and transactions.

In the ordering example, the procedure is assigned **one narrow action**: atomic conditional stock deduction.

```sql
UPDATE inventory
SET available = available - ?
WHERE sku = ?
  AND available >= ?;
```

This statement combines checking and deducting inventory in a single SQL command, reducing the risk of two requests reading the same old stock and overselling. The procedure inspects `ROW_COUNT()` to confirm exactly one row was updated; otherwise it raises an error so the service decides to roll back.

If there is only a single SQL statement and no architectural reason to use a procedure, having a DAO run `PreparedStatement` directly is also a valid choice. This exercise uses a procedure to highlight **transaction coordination and ownership**, not to suggest all logic must move into the database.

## 3. Preparing the MySQL 8.0.16+ Test Schema

The tables below use **InnoDB**, because application transaction rollback requires a transactional engine. Never use a non-transactional engine expecting every `ROLLBACK` to undo data changes.

```sql
CREATE TABLE inventory (
    sku VARCHAR(64) PRIMARY KEY,
    available INT NOT NULL CHECK (available >= 0)
) ENGINE = InnoDB;

CREATE TABLE purchase_orders (
    order_id CHAR(36) PRIMARY KEY,
    customer_ref VARCHAR(64) NOT NULL,
    status VARCHAR(16) NOT NULL
        CHECK (status IN ('PENDING', 'RESERVED'))
) ENGINE = InnoDB;

CREATE TABLE order_lines (
    order_id CHAR(36) NOT NULL,
    sku VARCHAR(64) NOT NULL,
    quantity INT NOT NULL CHECK (quantity > 0),

    PRIMARY KEY (order_id, sku),
    FOREIGN KEY (order_id) REFERENCES purchase_orders(order_id),
    FOREIGN KEY (sku) REFERENCES inventory(sku)
) ENGINE = InnoDB;

CREATE TABLE order_audit (
    audit_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    order_id CHAR(36) NOT NULL,
    event_type VARCHAR(40) NOT NULL,
    FOREIGN KEY (order_id) REFERENCES purchase_orders(order_id)
) ENGINE = InnoDB;

INSERT INTO inventory (sku, available)
VALUES ('BOOK-JDBC', 8), ('BOOK-SQL', 5);
```

`order_id` is generated in Java with `UUID.randomUUID().toString()` so the client/service knows the ID before inserting. The `CHAR(36)` column is readable for illustration; production systems may choose a binary UUID representation or another ID strategy after evaluating indexing and driver compatibility.

Execute DDL **once when preparing the schema**. Statements such as `CREATE TABLE` or `ALTER TABLE` must not be placed inside the ordering transaction in the next section: **many MySQL DDL statements cause an implicit commit**, invalidating the assumption that the service can roll everything back with one JDBC call.

## 4. Writing a Procedure That Participates in the Caller's Transaction

Create a procedure that neither opens nor closes a transaction:

```sql
-- Run with mysql CLI / a SQL tool that understands DELIMITER.
DELIMITER $$

CREATE PROCEDURE reserve_stock(
    IN p_sku VARCHAR(64),
    IN p_quantity INT
)
SQL SECURITY INVOKER
BEGIN
    IF p_quantity IS NULL OR p_quantity <= 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Quantity must be positive';
    END IF;

    UPDATE inventory
    SET available = available - p_quantity
    WHERE sku = p_sku
      AND available >= p_quantity;

    IF ROW_COUNT() <> 1 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'SKU missing or insufficient stock';
    END IF;
END$$

DELIMITER ;
```

**Explanation:**

- `p_sku` and `p_quantity` are `IN` parameters. Values are bound by JDBC at call time rather than concatenated into SQL.
- The `available >= p_quantity` condition prevents deducting stock below zero; `CHECK (available >= 0)` adds schema-level protection.
- `ROW_COUNT()` is read **immediately after `UPDATE`**. With `p_quantity > 0` and primary key `sku`, if the row exists and has enough stock, SQL modifies one row. Otherwise, the procedure raises an error.
- `SIGNAL SQLSTATE '45000'` is an application-defined SQL-level error in MySQL; the driver surfaces it to Java as a `SQLException`. Do not assume this SQLSTATE carries the same business meaning across all DBMSs.
- **There is no `START TRANSACTION`, `COMMIT`, or `ROLLBACK` in the procedure.** It participates in the transaction carried by the caller's connection.
- `SQL SECURITY INVOKER` requires the calling account to have appropriate privileges to access the tables. If `DEFINER` is used, audit privileges and execution rights per deployment policy.

The `DELIMITER $$` and `DELIMITER ;` lines are input directives **for the mysql client** to separate `;` inside the procedure body; they are **not server SQL** and must never be sent verbatim through `PreparedStatement` in JDBC. When deploying via migrations, use the routine-creation mechanism supported by your migration tool.

### Running directly to understand the transaction

In the MySQL client, using a single session:

```sql
START TRANSACTION;

INSERT INTO purchase_orders (
    order_id, customer_ref, status
) VALUES (
    '00000000-0000-0000-0000-000000000101',
    'CUSTOMER-A',
    'PENDING'
);

CALL reserve_stock('BOOK-JDBC', 2);

ROLLBACK;
```

After rollback, the newly inserted order row disappears and `inventory.available` for `BOOK-JDBC` returns to `8`, **assuming no concurrent transaction modified the test data**. This illustrates MySQL client SQL syntax; in a JDBC application, `connection.setAutoCommit(false)` and `connection.rollback()` replace sending `START TRANSACTION`/`ROLLBACK` as SQL strings.

Run again replacing `ROLLBACK` with `COMMIT` to verify stock becomes `6` and the order persists. Before re-running, reset test data and avoid duplicate `order_id`s; do not run two scenarios concurrently on shared test data.

## 5. Calling the Procedure Using JDBC `CallableStatement`

JDBC provides `CallableStatement` for stored procedure or callable routine invocations. In this **MySQL Connector/J** example, the escape syntax sends `CALL reserve_stock` to the database:

```java
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.SQLException;

final class InventoryProcedure {

    void reserveStock(Connection connection, String sku, int quantity)
            throws SQLException {

        try (CallableStatement statement =
                 connection.prepareCall("{call reserve_stock(?, ?)}")) {

            statement.setString(1, sku);
            statement.setInt(2, quantity);
            statement.execute();
        }
    }
}
```

Notes on resource ownership:

- The caller **passes `Connection`**. The procedure caller closes only the `CallableStatement` it creates.
- `statement.execute()` runs in `connection`'s transaction state. If the service set `autoCommit=false`, the procedure's DML changes **are not committed** simply because `execute()` returns normally.
- If `SIGNAL` triggers, `execute()` throws `SQLException`; Java code lets the exception propagate to the service to roll back.
- `CallableStatement` may yield update counts, `ResultSet`s, or OUT parameters depending on the procedure/driver. The sample procedure returns neither result sets nor OUT parameters, so the caller only needs to know whether it completed or threw an error.

Do not do the following:

```java
// Wrong when connection belongs to a service-owned transaction.
void reserveStockWrong(Connection connection, String sku, int quantity)
        throws SQLException {

    try (CallableStatement statement =
             connection.prepareCall("{call reserve_stock(?, ?)}")) {
        statement.setString(1, sku);
        statement.setInt(2, quantity);
        statement.execute();
    }

    connection.commit(); // Violates ownership, breaks use-case atomicity.
    connection.close();  // Closes a connection borrowed from the service.
}
```

`Statement.execute()` returns a `boolean` telling **whether the first result is a `ResultSet`**, **not a success/failure boolean**. Therefore `if (!statement.execute()) throw ...` is an incorrect check. SQL errors are communicated via `SQLException`; returning `false` may simply mean the first result is an update count or there is no result set.

## 6. DAOs and Service Sharing the Same Connection

The service orchestrates the entire ordering business flow. The DAOs below accept a `Connection` and **never acquire a second connection**. Class names and APIs are illustrated completely enough to run in a Java 17+ program with a `DataSource` and the sample schema.

### 6.1. DAOs writing the order, line items, and audit

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

record NewOrder(
    String orderId,
    String customerRef,
    String sku,
    int quantity
) {}

final class OrderDao {
    void insertHeader(Connection connection, NewOrder order)
            throws SQLException {

        String sql = """
            INSERT INTO purchase_orders (
                order_id, customer_ref, status
            ) VALUES (?, ?, 'PENDING')
            """;

        try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {

            statement.setString(1, order.orderId());
            statement.setString(2, order.customerRef());

            if (statement.executeUpdate() != 1) {
                throw new SQLException("Could not create order header");
            }
        }
    }

    void insertLine(Connection connection, NewOrder order)
            throws SQLException {

        String sql = """
            INSERT INTO order_lines (
                order_id, sku, quantity
            ) VALUES (?, ?, ?)
            """;

        try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {

            statement.setString(1, order.orderId());
            statement.setString(2, order.sku());
            statement.setInt(3, order.quantity());

            if (statement.executeUpdate() != 1) {
                throw new SQLException("Could not create order line");
            }
        }
    }

    void insertAudit(Connection connection, String orderId)
            throws SQLException {

        String sql = """
            INSERT INTO order_audit (order_id, event_type)
            VALUES (?, 'ORDER_RESERVED')
            """;

        try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {

            statement.setString(1, orderId);

            if (statement.executeUpdate() != 1) {
                throw new SQLException("Could not create order audit");
            }
        }
    }

    void markReserved(Connection connection, String orderId)
            throws SQLException {

        String sql = """
            UPDATE purchase_orders
            SET status = 'RESERVED'
            WHERE order_id = ? AND status = 'PENDING'
            """;

        try (PreparedStatement statement =
                 connection.prepareStatement(sql)) {

            statement.setString(1, orderId);

            if (statement.executeUpdate() != 1) {
                throw new SQLException("Could not finalize order status");
            }
        }
    }
}
```

Each DAO uses `try-with-resources` for its own statement. If `executeUpdate()` fails and `statement.close()` also fails, Java preserves the original SQL exception and attaches the close error to its `suppressed` list. DAOs never close the connection: the service still needs it for subsequent steps.

### 6.2. Service owning the transaction

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.util.Objects;
import java.util.UUID;
import javax.sql.DataSource;

public final class OrderService {
    private final DataSource dataSource;
    private final OrderDao orderDao = new OrderDao();
    private final InventoryProcedure inventoryProcedure =
        new InventoryProcedure();

    public OrderService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void placeOrder(NewOrder order) throws SQLException {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(order.orderId(), "orderId");
        Objects.requireNonNull(order.customerRef(), "customerRef");
        Objects.requireNonNull(order.sku(), "sku");
        if (order.quantity() <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        try (Connection connection = dataSource.getConnection()) {
            // Example assumes a clean connection; framework-managed
            // transactions must participate via their own mechanism.
            if (!connection.getAutoCommit()) {
                throw new SQLException("Expected autoCommit=true");
            }

            connection.setAutoCommit(false);
            boolean transactionEnded = false;
            Throwable primaryFailure = null;

            try {
                orderDao.insertHeader(connection, order);

                inventoryProcedure.reserveStock(
                    connection, order.sku(), order.quantity()
                );

                orderDao.insertLine(connection, order);
                orderDao.insertAudit(connection, order.orderId());
                orderDao.markReserved(connection, order.orderId());

                // Only the service decides to confirm all changes.
                connection.commit();
                transactionEnded = true;

            } catch (SQLException | RuntimeException | Error failure) {
                primaryFailure = failure;
                try {
                    connection.rollback();
                    transactionEnded = true;
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;

            } finally {
                // Do not re-enable auto-commit if rollback failed.
                // Re-enabling early could commit pending changes.
                if (transactionEnded) {
                    try {
                        connection.setAutoCommit(true);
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
}
```

Example invocation:

```java
String orderId = UUID.randomUUID().toString();

NewOrder request = new NewOrder(
    orderId,
    "CUSTOMER-A",
    "BOOK-JDBC",
    2
);

OrderService service = new OrderService(dataSource);
service.placeOrder(request);
```

**Applicability conditions:** The JDBC code above assumes the service is the transaction owner, the acquired connection has `autoCommit=true`, and all tables are InnoDB. With a connection pool, `connection.close()` usually returns a proxy to the pool; pool configuration must ensure unhealthy connections are reset or discarded. The example restores `autoCommit` when the transaction has reported ending, and avoids forcing a reset if rollback status is unclear.

**Preserve IDs across retries:** `orderId` is created **once** in the calling layer. If the application times out after `commit()`, a retry must reuse the same `orderId` or a stable idempotency key and reconcile whether the order already exists; never generate a new UUID and insert again blindly.

## 7. Verifying Atomicity Across Three Scenarios

Execute each scenario **on an isolated test database**, reading before and after states with a separate connection **after the transaction has ended**.

### 7.1. All steps succeed

With inputs `BOOK-JDBC = 8` and order `quantity = 2`:

| Table/Data | Before | After `commit()` |
|---|---|---|
| `inventory`, `BOOK-JDBC` | `available = 8` | `available = 6` |
| `purchase_orders`, new `order_id` | None | One row with `status = 'RESERVED'` |
| `order_lines` for order | None | One row with `quantity = 2` |
| `order_audit` for order | None | One row `ORDER_RESERVED` |

Returning from `CallableStatement.execute()` only indicates the procedure call finished; **it does not prove by itself that the transaction committed**. Only after `connection.commit()` succeeds does the service confirm the order succeeded per JDBC feedback.

### 7.2. Procedure reports out-of-stock

Call `reserve_stock` with `quantity = 99` when only `8` remain. The `UPDATE` inside the procedure matches nothing, `ROW_COUNT() = 0`, and `SIGNAL SQLSTATE '45000'` causes Java to receive a `SQLException`. The service rolls back:

- The order record inserted in step 1 is undone.
- Inventory remains `8` (no successful update).
- No new order line or audit row exists.

Never catch `SQLException` inside the procedure caller, log it, and return success. Doing so would let the service commit a `PENDING` order even though stock reservation failed.

### 7.3. DAO fails **after** the procedure has deducted stock

This is the more important test: it proves that logic inside the procedure and logic inside DAOs **participate in the same transaction**.

In a test transaction, insert an order, call `reserve_stock('BOOK-JDBC', 2)` successfully, and then attempt to insert a line item with `quantity = 0` to violate `CHECK (quantity > 0)`:

```sql
START TRANSACTION;

INSERT INTO purchase_orders (
    order_id, customer_ref, status
) VALUES (
    '00000000-0000-0000-0000-000000000707',
    'CUSTOMER-TEST',
    'PENDING'
);

CALL reserve_stock('BOOK-JDBC', 2);

-- This statement intentionally fails due to CHECK (quantity > 0).
INSERT INTO order_lines (order_id, sku, quantity)
VALUES (
    '00000000-0000-0000-0000-000000000707',
    'BOOK-JDBC',
    0
);

ROLLBACK;
```

In MySQL, a single rejected statement **does not automatically roll back the entire transaction**. Here, the coordinator must explicitly execute `ROLLBACK`. After rollback, stock returns to `8` and the test order is gone. **If the procedure had executed `COMMIT` itself after deducting stock, the caller's rollback could not undo the committed portion.**

In JDBC, you can run the equivalent test by having a test DAO throw an error after the procedure call and checking `rollback()`. There is no need to push bad data SQL into production to prove this mechanism.

## 8. Things That Split or Prematurely End a Transaction

### 8.1. Procedure executes `COMMIT`/`ROLLBACK` itself

```sql
-- Illustrates an unsuitable design for a procedure participating
-- in a service-managed transaction:
CREATE PROCEDURE unsafe_reserve_stock(IN p_sku VARCHAR(64))
BEGIN
    UPDATE inventory SET available = available - 1
    WHERE sku = p_sku;
    COMMIT; -- Ends the caller's transaction on the same session.
END;
```

The snippet above only highlights a design flaw; do not deploy this procedure. In MySQL, a `COMMIT` inside a procedure can commit changes made by DAOs before `CALL` on the **same session**. Afterward, the service cannot use a single `rollback()` to undo the committed part. Likewise, a `ROLLBACK` from the procedure can wipe out prior DAO changes that the service assumes are still active.

If a procedure **is intentionally designed to own its own transaction**, the caller cannot simultaneously assume it merely participates in the application's transaction. Pick **one owner and one clear contract** per use case.

### 8.2. DDL or operations causing an implicit commit

Do not create, alter, or drop tables inside a procedure invoked within an application transaction. In MySQL, many DDL commands cause an **implicit commit**; keep schema migration DDL (run at deployment time) separate from business transaction DML (run at request time).

The list of statements causing an implicit commit varies by DBMS and version. Never conclude that because "the procedure does not contain the word `COMMIT`" it is automatically safe: **every statement inside** must be checked for its ability to end a transaction.

### 8.3. Tables or engines that do not participate in transactions

If a procedure writes to a table that does not support rollback, `Connection.rollback()` cannot undo changes in that table. Verify the engine of **all** tables updated by DAOs and procedures, including audit tables, temporary tables, or tables modified by triggers.

```sql
SELECT TABLE_NAME, ENGINE
FROM information_schema.TABLES
WHERE TABLE_SCHEMA = DATABASE()
  AND TABLE_NAME IN (
      'inventory',
      'purchase_orders',
      'order_lines',
      'order_audit'
  );
```

Expected output for the example is that all use `InnoDB`. In real systems, a routine may call other routines or fire triggers; inspect all indirect writes when evaluating rollback scope.

### 8.4. DAO acquires a different connection

```java
// Wrong: this method accidentally opens a new connection and a different transaction.
void reserveWrong(DataSource dataSource, String sku, int quantity)
        throws SQLException {
    try (Connection separate = dataSource.getConnection();
         CallableStatement statement =
             separate.prepareCall("{call reserve_stock(?, ?)}")) {

        statement.setString(1, sku);
        statement.setInt(2, quantity);
        statement.execute();
    }
}
```

Even when using the same `DataSource` and database, a second connection does not automatically join the service's transaction. With `autoCommit=true`, the procedure can commit before the audit DAO fails. The fix is to **pass the service's active `Connection`** into `InventoryProcedure`.

### 8.5. Operations outside the database

A procedure may invoke features or components outside the local transaction's scope, depending on the DBMS. Email, HTTP, message brokers, and a second database are not automatically rolled back by a MySQL connection transaction. If an event must be emitted after an order is recorded, consider a **transactional outbox**: the DAO writes an outbox row in the same transaction, and after commit a worker publishes the event with deduplication. Never hold a transaction open while waiting for a response from an external service.

## 9. `CALL` Results: OUT Parameters, Multiple Result Sets, and Update Counts

A procedure can return data in addition to modifying tables. JDBC provides:

- `CallableStatement.registerOutParameter()` and `getXxx()` for `OUT`/`INOUT` parameters, if supported by the DBMS/driver.
- `CallableStatement.execute()` to run routines, including those with multiple result types.
- `getResultSet()`, `getUpdateCount()`, and `getMoreResults()` to traverse multiple result sets/update counts (per driver support).

### 9.1. Example of an OUT parameter that does not alter the transaction

In MySQL:

```sql
DELIMITER $$

CREATE PROCEDURE read_stock(
    IN p_sku VARCHAR(64),
    OUT p_available INT
)
SQL SECURITY INVOKER
BEGIN
    -- Scalar subquery returns NULL if no matching SKU exists.
    SET p_available = (
        SELECT available
        FROM inventory
        WHERE sku = p_sku
    );
END$$

DELIMITER ;
```

JDBC:

```java
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Types;

Integer readStock(Connection connection, String sku)
        throws SQLException {

    try (CallableStatement statement =
             connection.prepareCall("{call read_stock(?, ?)}")) {

        statement.setString(1, sku);
        statement.registerOutParameter(2, Types.INTEGER);
        statement.execute();

        int available = statement.getInt(2);
        return statement.wasNull() ? null : available;
    }
}
```

Parameter indices in JDBC start at **1**, not 0. `wasNull()` must be read immediately after the corresponding `getInt(2)` call to distinguish `0` from SQL `NULL`. The `SELECT` inside the procedure sees data according to the **passed-in connection's** transaction/isolation level, including uncommitted changes made on that same connection.

### 9.2. When a routine returns multiple result types

If a procedure uses `SELECT` to return rows or the driver reports update counts, do not assume `execute()` returning `true` means success and `false` means failure. For routines returning multiple results, traverse as follows:

```java
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.Statement;

void consumeProcedureResults(Connection connection)
        throws java.sql.SQLException {

    try (CallableStatement statement =
             connection.prepareCall("{call reporting_procedure()}")) {

        boolean hasResultSet = statement.execute();

        while (true) {
            if (hasResultSet) {
                try (ResultSet rs = statement.getResultSet()) {
                    while (rs.next()) {
                        // Map columns per the procedure's specific contract.
                    }
                }
            } else {
                int count = statement.getUpdateCount();
                if (count == -1) {
                    break; // No more results.
                }
                // count >= 0 is the row count reported by the driver (if any).
            }

            hasResultSet = statement.getMoreResults(
                Statement.CLOSE_CURRENT_RESULT
            );
        }
    }
}
```

`reporting_procedure()` is an **illustrative name** for another procedure returning results, not a routine created in the practice schema. In real projects, substitute the actual procedure and map exact columns. Some drivers require draining all results before reading OUT parameters; check documentation and test on the target driver version.

Another option when a routine returns a row set or scalar is using `PreparedStatement` with DBMS SQL (`SELECT function(...)`, `CALL ...`, etc.); **never assume a single syntax works across all DBMSs**.

## 10. Errors, Rollback, and Commit Uncertainty

Three scenarios must be handled distinctly:

| Scenario | JDBC Observation | Service Reaction |
|---|---|---|
| Procedure `SIGNAL` error before commit | `CallableStatement.execute()` throws `SQLException` | Roll back entire transaction, preserve SQL error |
| DAO SQL after procedure fails | DAO's `executeUpdate()` throws exception | Roll back both earlier DAO DML and procedure changes |
| `commit()` hits network/timeout error | `SQLException` while server commit status is unknown | Attempt rollback if possible, record indeterminate state, reconcile by ID before retrying |

**Rollback itself can fail.** If calling `connection.rollback()` inside `catch` throws another exception, that exception could mask the original error unless handled. The service example in Section 6 uses:

```java
try {
    connection.rollback();
} catch (SQLException rollbackFailure) {
    failure.addSuppressed(rollbackFailure);
}
```

Keep the `CALL`/DAO error as the primary exception and attach the rollback failure via `getSuppressed()`. `try-with-resources` automatically records `close()` errors as suppressed when a primary exception already exists. A `SQLException` also exposes `getSQLState()`, `getErrorCode()`, `getNextException()`, and `getCause()`. Do not classify business errors solely by matching message text emitted by a procedure, because messages can change across upgrades.

In MySQL, `SIGNAL SQLSTATE '45000'` is a developer-raised error that should map to consistent business error codes in the service. Lock errors, deadlocks, lock wait timeouts, and connection drops may require different policies. Retry a transaction only when appropriate for the root cause, with bounded attempts and backoff, **on a new connection/transaction**, while keeping the same request ID to prevent duplicates.

If `commit()` succeeds yet `connection.close()` fails, the operation may already have persisted data; **do not recreate the order simply because the caller received a cleanup error**. If `commit()` fails due to a dropped connection, a successful `rollback()` afterward **does not always prove** the earlier commit failed on the server. Reconcile `order_id` and persisted business records.

## 11. Transaction Isolation, Locking, and Data Contention

Having the service own the transaction does not exempt the procedure from concurrency handling. In the `reserve_stock` example, `UPDATE inventory ... AND available >= ?` performs the check and deduction in one statement, relying on InnoDB's locking/transaction mechanics.

If two orders each try to deduct `5` from stock `8`, in principle **both must not succeed** and drive stock negative. A prior `SELECT available` in Java followed by two unconditional `UPDATE`s can suffer lost updates or overselling without proper locking. The conditional `UPDATE` is an essential part of the design.

However, lock wait timeouts or deadlocks can still occur when multiple transactions update SKUs/accounts in different orders. To reduce risk:

- Establish a consistent lock/access order for records across threads.
- Keep transactions short; never make external network calls while holding database locks.
- Choose an isolation level suited to business invariants and DBMS characteristics.
- Define timeout/deadlock handling: roll back, log with request ID, and optionally retry the entire use case within bounds.
- Verify under real concurrency on MySQL/InnoDB rather than only testing sequentially.

**Never arbitrarily change isolation or auto-commit inside a procedure.** If a service wants a different isolation level, configure it on the connection at the appropriate moment before transactional work begins, and restore it per connection pool contract when finished.

## 12. DBMS Differences to Remember

| DBMS | Calling Routine from JDBC | Rules to Watch When Application Owns Transaction |
|---|---|---|
| **MySQL 8.0+** | `CallableStatement` with `{call procedure(?, ?)}` via Connector/J | Procedures can contain transaction commands; avoid `COMMIT`/`ROLLBACK`, implicit-commit DDL, and non-transactional engines |
| **PostgreSQL** | `CALL procedure(...)` or JDBC call escape per pgJDBC config | Procedures support transaction control in certain contexts; **cannot execute COMMIT/ROLLBACK inside a procedure called from an explicit transaction block**. `escapeSyntaxCallMode` can affect call escape syntax |
| **SQL Server** | `CallableStatement` / `EXEC procedure ...` per JDBC driver | Procedures can manipulate transactions and affect `@@TRANCOUNT`/session state; maintain a clear contract with the caller's transaction |
| **Oracle** | `CallableStatement`; PL/SQL syntax per driver | Procedures normally join the session's transaction, though autonomous transactions can commit independently and cannot be rolled back by the caller |

Therefore, when migrating DBMSs, do not merely swap `?` placeholders or procedure names: inspect **privileges, commit/rollback behavior, DDL semantics, OUT/result sets, SQLState/vendor errors, isolation, and driver support**.

## 13. Privileges and Routine Deployment Design

A stored procedure is logic deployed into the database, so **routine versions must be managed alongside schema and application code**. Key principles:

- Separate routine creation/update migrations from request-handling transactions.
- Choose `SQL SECURITY INVOKER` or `DEFINER` per permission model: the application account should only hold necessary privileges; with `DEFINER`, audit privileges executed on behalf of callers and manage the definer account.
- Control `EXECUTE` privileges on routines; never rely on a procedure alone to replace authorization checks in the service layer.
- When a procedure uses dynamic SQL, table/column names and SQL fragments must come from an allowlist; **bind parameters only substitute values**, never arbitrary SQL identifiers.
- Document the routine contract: parameters, SQLStates/error conditions, modified tables, return results, and the guarantee **not to terminate the caller's transaction**.
- Run compatibility tests whenever changing a routine or JDBC driver; an internal routine change can affect the entire transaction even if Java code is untouched.

## 14. Checklist and Practice Exercises

| Review Question | How to Verify |
|---|---|
| Is there exactly **one transaction owner** for the use case? | Inspect where the connection is acquired and where `commit/rollback` are called |
| Do the procedure and all DAOs share the **same connection**? | Trace the `Connection` reference passed through every call |
| Does the procedure issue `COMMIT/ROLLBACK`, alter auto-commit, or run DDL? | Review the routine body and related routines/triggers |
| Do all modified tables support rollback? | Check table engines/schema and test rollback in practice |
| Does the procedure propagate SQL errors to the caller rather than swallowing them? | Intentionally pass an excessive quantity; confirm `SQLException` and unchanged data |
| Does a DAO failure **after** `CALL` roll back the procedure's changes? | Intentionally fail an `INSERT` after stock deduction; compare stock before/after |
| Does the service close statements properly without closing the connection prematurely? | Check `try-with-resources` according to ownership |
| Are commit failures or lost responses handled with safe retries? | Reconcile via stable `order_id`/idempotency key |
| Do concurrent operations preserve stock invariants? | Two transactions jointly ordering more than available stock; confirm only valid work commits |

### Practice Exercises

1. **Create schema and procedure:** set up the three order tables, audit table, and `inventory` in MySQL/InnoDB; deploy `reserve_stock` without `COMMIT`/`ROLLBACK`.
2. **Call from JDBC:** create `CallableStatement` on the service-supplied connection, bind `sku` and `quantity`, execute `CALL`, and inspect stock after commit.
3. **Test insufficient stock:** order a quantity greater than `available`; confirm `SIGNAL` turns into `SQLException` and the service rolls back the order record created before the procedure call.
4. **Test failure after procedure:** let the procedure deduct stock successfully, then intentionally insert a line item with `quantity = 0` or violate a key constraint. After rollback, confirm both inventory and order tables revert to their pre-transaction state.
5. **Break and fix the contract:** in a test environment, add `COMMIT` inside a copy of the procedure and observe that the service's rollback can no longer undo the committed part; then remove `COMMIT` to restore the proper design.
6. **Use an OUT parameter:** create `read_stock` and call it via `registerOutParameter()`. Explain why an OUT parameter returning data does not mean the transaction has been committed.
7. **Concurrency test:** have two transactions simultaneously order `5` units when stock is `8`; verify the `available >= 0` invariant and how the system reports the failure.
8. **Design retry handling:** simulate a network failure near commit time; describe the mechanism reusing the same `order_id` to reconcile before resending the order.

**Completion criteria:** learners can place transaction boundaries in the service, pass the same `Connection` to DAOs and `CallableStatement`, ensure procedures do not terminate transactions or cause implicit commits, handle `SQLException` and safe rollback, distinguish `CALL` completion from commit, and verify atomicity with failures **both before and after** the procedure.
