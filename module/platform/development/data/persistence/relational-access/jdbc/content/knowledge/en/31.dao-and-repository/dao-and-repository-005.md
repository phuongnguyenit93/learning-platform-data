# Coordinating Multiple DAOs Within the Same Business Operation in JDBC

In a Java application accessing a relational database through **JDBC**, a single DAO (*Data Access Object*) typically handles one group of SQL operations: reading products, updating inventory, creating orders, or saving line items. Yet a complete business operation rarely involves only one DAO. For instance, when a customer places an order, the system must **decrement inventory**, **create the order**, and **insert the order line items**. If the final step fails after the first two have committed, the data becomes inconsistent: stock has been deducted, while the order was not fully saved.

The key point is that **the transaction boundary must span the entire business operation**, rather than being fragmented across individual DAOs. In plain JDBC, the clearest approach is having **the Service layer borrow one `Connection`**, disable auto-commit, pass that same connection across the DAOs, and call `commit()` when all steps succeed or `rollback()` on failure.

This lesson belongs to the **DAO and Repository** chapter of the **JDBC** module, focusing on separating responsibilities across Services, DAOs, and standard APIs (`DataSource`, `Connection`, `PreparedStatement`, `ResultSet`). We will build an order-placement example with three DAOs, generated keys, conditional inventory updates, error handling, concurrency, and integration testing.

After this lesson, you will be able to:

- Establish that **the Service owns the transaction**, while DAOs own SQL and mapping.
- Coordinate multiple DAOs through **the same `Connection`** without committing inside individual DAOs.
- Prevent overselling inventory via a conditional `UPDATE` and update-count checks.
- Retrieve the auto-generated order key via `RETURN_GENERATED_KEYS`/`getGeneratedKeys()` before inserting child rows.
- Ensure `rollback()` reverts earlier successful DAOs when a subsequent step fails.
- Distinguish transaction boundaries, transaction isolation, locking, timeouts, deadlocks, and retries.
- Write integration tests proving data is **either persisted completely or leaves no partial changes**.

## 1. Why one DAO succeeding does not mean the business operation succeeded

Suppose a customer orders two products:

```text
Customer orders: SKU-A x 2 and SKU-B x 3

CheckoutService
   |
   +-- InventoryDao: deduct SKU-A stock
   |
   +-- InventoryDao: deduct SKU-B stock
   |
   +-- OrderDao: create a purchase_order
   |
   +-- OrderItemDao: create first line item
   |
   +-- OrderItemDao: create second line item
   |
   +-- Return orderId to caller
```

If each DAO opens its own connection with `autoCommit = true`, a failure while inserting the second line item can leave:

- Inventory for SKU-A and SKU-B already decremented.
- Parent order and first line item already persisted.
- Second line item missing.

This violates the contract of **placing a complete order**. Conversely, when all SQL runs in one transaction, a failure at any step triggers a rollback of all uncommitted changes.

### Two contrasting designs

| Design | Connection Lifecycle | What happens if the last DAO fails |
| --- | --- | --- |
| **Wrong for atomic operations:** each DAO calls `getConnection()`, `executeUpdate()`, `close()` | Multiple connections / multiple independent transactions | Can leave partially committed data |
| **Appropriate:** Service acquires one `Connection`; every DAO uses the passed-in connection | One transaction spanning multiple DAOs | Service can roll back everything before committing |

`DataSource` should be shared to **supply connections**, yet calling `dataSource.getConnection()` twice **does not guarantee the same transaction**, even when both come from the same connection pool. You must explicitly pass **the exact `Connection` owning the transaction** or use a properly configured transaction manager.

## 2. Dividing responsibilities: what does the Service do, and what do DAOs do?

A testable, maintainable layout:

| Component | Responsibility | Should Not Do |
| --- | --- | --- |
| **Controller / API** | Receive requests, validate boundary inputs, call Service | Assemble inline SQL batches and control transactions across endpoints |
| **Application Service** | Orchestrate business steps, define transaction boundary, handle outcomes/failures | Hold per-column `ResultSet` mapping details already handled by DAOs |
| **InventoryDao** | Update and query stock using parameterized SQL | Call `commit()` after deducting just one SKU of an order |
| **OrderDao** | Insert/read parent orders, retrieve generated keys | Start a new transaction breaking coordination with other DAOs |
| **OrderItemDao** | Insert/read order line items | Use a different connection outside the checkout transaction |
| **Connection / transaction owner** | `setAutoCommit(false)`, `commit()`, `rollback()`, `close()` | Let lower-level DAOs terminate the workflow's transaction |

Connection flow diagram:

```text
                        DataSource / pool
                              |
                   CheckoutService.getConnection()
                              |
                   setAutoCommit(false)
                              |
                +-------------+-------------+
                |             |             |
                v             v             v
          InventoryDao    OrderDao     OrderItemDao
                |             |             |
                +------ SAME Connection ----+
                              |
                    Did all steps succeed?
                         /         \
                       Yes          No
                        |            |
                      commit       rollback
                         \          /
                          close Connection
```

In this lesson, DAOs accept `Connection` as a parameter so transaction ownership is explicit in method signatures. That is not the only approach: frameworks like Spring can manage transactions via proxies/contexts. Still, **never mix models haphazardly**; if an upper layer uses a transaction manager, DAOs must enlist in that transaction rather than opening external connections.

### How do DAO and Repository differ?

The name *DAO* typically emphasizes data-access operations such as `insert`, `update`, and `find`, whereas *Repository* emphasizes domain-oriented collection and retrieval of business objects. In real projects, naming overlaps. Whether called `OrderDao` or `OrderRepository`, **transaction boundaries follow use cases**, not class names.

## 3. Data model for the ordering example

We use three relational tables:

```sql
-- Illustrative DDL close to standard SQL; IDENTITY syntax may vary by DBMS.
CREATE TABLE product_stock (
    sku           VARCHAR(64) PRIMARY KEY,
    available_qty INTEGER NOT NULL CHECK (available_qty >= 0)
);

CREATE TABLE purchase_order (
    order_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_ref  VARCHAR(64) NOT NULL,
    order_status  VARCHAR(20) NOT NULL,
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE purchase_order_item (
    order_id BIGINT NOT NULL,
    line_no  INTEGER NOT NULL,
    sku      VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),

    PRIMARY KEY (order_id, line_no),
    UNIQUE (order_id, sku),
    FOREIGN KEY (order_id) REFERENCES purchase_order(order_id),
    FOREIGN KEY (sku) REFERENCES product_stock(sku)
);
```

Key relationships:

```text
product_stock (sku)             purchase_order (order_id)
       ^                                ^
       |                                |
       | FK sku                         | FK order_id
       +-------- purchase_order_item ---+
                 (order_id, line_no)
```

Notable design points:

1. `available_qty >= 0` is protected by both a constraint and a conditional `UPDATE`.
2. `purchase_order.order_id` is DB-generated; the Service must retrieve it to insert child items.
3. `purchase_order_item` has composite primary key `(order_id, line_no)` and `UNIQUE (order_id, sku)`.
4. Each SKU appears **once** per order in this example; the Service rejects duplicate inputs to avoid unintended double deductions.
5. `customer_ref` is an illustrative customer identifier; real systems may add a customers table and foreign key constraint.

`GENERATED ALWAYS AS IDENTITY`, `CHECK`, and schema syntax must match your specific DBMS (PostgreSQL, SQL Server, MySQL, Oracle, H2, etc.). The Java examples use standard JDBC APIs, though **DDL and `getGeneratedKeys()` behavior must be verified on the target DB/driver**.

### Initial seed data for practice

```sql
INSERT INTO product_stock(sku, available_qty)
VALUES ('SKU-A', 8);

INSERT INTO product_stock(sku, available_qty)
VALUES ('SKU-B', 5);

INSERT INTO product_stock(sku, available_qty)
VALUES ('SKU-Z', 0);
```

An order for `SKU-A x 2` and `SKU-B x 3` can succeed, leaving `6` and `2`. If a second order includes `SKU-Z x 1`, the operation must **fail without leaving partial deductions on earlier SKUs**.

## 4. Defining business input and insufficient-stock errors

Input should be validated **before borrowing a connection** and before running any SQL. In Java 17+, a `record` can model an order line:

**File `PurchaseLine.java`**

```java
import java.util.Objects;

public record PurchaseLine(String sku, int quantity) {
    public PurchaseLine {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank() || sku.length() > 64) {
            throw new IllegalArgumentException(
                    "sku must contain 1..64 characters");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "quantity must be positive");
        }
    }
}
```

These checks overlap partially with schema rules; DB constraints are still required because **other applications or jobs** may write to the database without passing through Java validation. Production code also needs character/byte length rules, Unicode handling, and SKU normalization policies.

A business failure can have its own exception type:

**File `InsufficientStockException.java`**

```java
public final class InsufficientStockException extends RuntimeException {
    public InsufficientStockException(String sku) {
        super("Product unavailable or insufficient stock: " + sku);
    }
}
```

In this example, this exception can mean either **the product does not exist** or **available quantity is too low**, because the `UPDATE` returns `0` in both cases. If an API must distinguish the two causes, run a diagnostic lookup after failure or design a dedicated contract. However, **never rely solely on a `SELECT` before `UPDATE`**, since stock can change between statements.

## 5. `InventoryDao`: deducting stock via conditional `UPDATE`

**File `InventoryDao.java`**

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class InventoryDao {
    private static final String RESERVE = """
            UPDATE product_stock
            SET available_qty = available_qty - ?
            WHERE sku = ? AND available_qty >= ?
            """;

    public void reserve(
            Connection connection, String sku, int quantity)
            throws SQLException {

        try (PreparedStatement statement =
                     connection.prepareStatement(RESERVE)) {
            statement.setInt(1, quantity);
            statement.setString(2, sku);
            statement.setInt(3, quantity);

            int affected = statement.executeUpdate();
            if (affected == 0) {
                throw new InsufficientStockException(sku);
            }
            if (affected != 1) {
                throw new SQLException(
                        "Expected one stock row for SKU " + sku
                                + ", got " + affected);
            }
        }
    }
}
```

Why is this SQL better than **reading the quantity and then updating**?

```sql
-- Do not split into a standalone check and assume the value stays unchanged:
SELECT available_qty FROM product_stock WHERE sku = ?;

-- Then compute in Java from the stale read and overwrite:
UPDATE product_stock SET available_qty = ? WHERE sku = ?;
```

Two transactions can read the same starting quantity and overwrite each other. By contrast, `available_qty = available_qty - ?` paired with `WHERE available_qty >= ?` lets the DB evaluate the condition atomically during the update. On DBMSs supporting transactions and row-level locking, this is a practical foundation against overselling.

### Updated row count is part of the business contract

| `executeUpdate()` | Interpretation in This Example |
| ---: | --- |
| `1` | Deducted one inventory row inside the current transaction, **uncommitted** |
| `0` | SKU not found or available quantity failed the condition |
| `> 1` | Violates expectation of SKU as primary key; fail immediately |

`executeUpdate() == 1` **does not mean the transaction has committed**, nor that the whole order succeeded. The Service still must insert the order and line items before committing. The DAO does not roll back on insufficient stock; it throws to the Service owning the transaction.

## 6. `OrderDao`: inserting the parent order and reading generated keys

**File `OrderDao.java`**

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

public final class OrderDao {
    private static final String INSERT = """
            INSERT INTO purchase_order(customer_ref, order_status)
            VALUES (?, ?)
            """;

    public long insert(
            Connection connection, String customerRef)
            throws SQLException {

        try (PreparedStatement statement =
                     connection.prepareStatement(
                             INSERT, Statement.RETURN_GENERATED_KEYS)) {

            statement.setString(1, customerRef);
            statement.setString(2, "PLACED");

            if (statement.executeUpdate() != 1) {
                throw new SQLException(
                        "Expected exactly one purchase_order row");
            }

            try (ResultSet keys = statement.getGeneratedKeys()) {
                if (!keys.next()) {
                    throw new SQLException(
                            "Driver did not return generated order_id");
                }

                long orderId = keys.getLong(1);
                if (keys.wasNull() || orderId <= 0) {
                    throw new SQLException("Invalid generated order_id");
                }
                if (keys.next()) {
                    throw new SQLException(
                            "Unexpected multiple generated-key rows");
                }

                return orderId;
            }
        }
    }
}
```

The `orderId` key is retrieved right after inserting the parent row **inside the same uncommitted transaction**. Child rows inserted over that same `Connection` can reference this generated key under foreign-key constraints.

`RETURN_GENERATED_KEYS` is standard JDBC, yet **drivers/DBs differ in support, returned key column ordering, and value types**. Where multiple auto-generated columns or triggers exist, inspect metadata and, where appropriate, request specific key columns via driver-supported `prepareStatement(sql, columnNames)`.

**Never use `SELECT MAX(order_id)` to find the newly inserted ID**: under concurrent orders, it can return another transaction's key. Likewise, never assert sequential gapless IDs: sequences/identities can leave gaps when transactions roll back.

## 7. `OrderItemDao`: saving child rows in the same transaction

**File `OrderItemDao.java`**

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class OrderItemDao {
    private static final String INSERT = """
            INSERT INTO purchase_order_item
                (order_id, line_no, sku, quantity)
            VALUES (?, ?, ?, ?)
            """;

    public void insert(
            Connection connection, long orderId,
            int lineNo, PurchaseLine line) throws SQLException {

        try (PreparedStatement statement =
                     connection.prepareStatement(INSERT)) {
            statement.setLong(1, orderId);
            statement.setInt(2, lineNo);
            statement.setString(3, line.sku());
            statement.setInt(4, line.quantity());

            if (statement.executeUpdate() != 1) {
                throw new SQLException(
                        "Expected one purchase_order_item row");
            }
        }
    }
}
```

`OrderItemDao` does not need to know about `DataSource`, connection pools, or how the Service obtained the order key. It simply receives `orderId` and the active `Connection`. For very large line counts, the DAO can use `PreparedStatement.addBatch()`/`executeBatch()`, though **batching still lives inside the Service's transaction** and must handle `BatchUpdateException`, `SUCCESS_NO_INFO`, and rollback policy. This example inserts line by line to keep focus on **cross-DAO boundaries** without assuming batching is mandatory.

## 8. `CheckoutService`: the true transaction owner

The Service determines operation order, not the DAOs. It validates inputs, sorts stock locks by SKU to reduce deadlocks, opens **one `Connection`**, calls each DAO, and calls `commit()` **once**.

**File `CheckoutService.java`**

```java
import java.sql.Connection;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import javax.sql.DataSource;

public final class CheckoutService {
    private final DataSource dataSource;
    private final InventoryDao inventoryDao;
    private final OrderDao orderDao;
    private final OrderItemDao orderItemDao;

    public CheckoutService(
            DataSource dataSource,
            InventoryDao inventoryDao,
            OrderDao orderDao,
            OrderItemDao orderItemDao) {
        this.dataSource = Objects.requireNonNull(dataSource, "dataSource");
        this.inventoryDao = Objects.requireNonNull(
                inventoryDao, "inventoryDao");
        this.orderDao = Objects.requireNonNull(orderDao, "orderDao");
        this.orderItemDao = Objects.requireNonNull(
                orderItemDao, "orderItemDao");
    }

    public long placeOrder(
            String customerRef, List<PurchaseLine> requestedLines)
            throws SQLException {

        // Validate inputs BEFORE borrowing a connection.
        Objects.requireNonNull(customerRef, "customerRef");
        if (customerRef.isBlank() || customerRef.length() > 64) {
            throw new IllegalArgumentException("Invalid customerRef");
        }

        List<PurchaseLine> lines = List.copyOf(
                Objects.requireNonNull(requestedLines, "requestedLines"));
        if (lines.isEmpty() || lines.size() > 200) {
            throw new IllegalArgumentException(
                    "Order must contain 1..200 lines");
        }

        Set<String> seen = new HashSet<>();
        for (PurchaseLine line : lines) {
            if (!seen.add(line.sku())) {
                throw new IllegalArgumentException(
                        "Duplicate SKU in one order: " + line.sku());
            }
        }

        // Preserve original line order for purchase_order_item inserts.
        // Sort only a COPY for consistent stock lock/update ordering.
        List<PurchaseLine> stockOrder = new ArrayList<>(lines);
        stockOrder.sort(Comparator.comparing(PurchaseLine::sku));

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                // Step 1: deduct stock in deterministic SKU order.
                for (PurchaseLine line : stockOrder) {
                    inventoryDao.reserve(
                            connection, line.sku(), line.quantity());
                }

                // Step 2: insert parent order and get generated key.
                long orderId = orderDao.insert(connection, customerRef);

                // Step 3: insert child lines in original requested order.
                for (int index = 0; index < lines.size(); index++) {
                    orderItemDao.insert(
                            connection, orderId, index + 1,
                            lines.get(index));
                }

                // No step failed; commit entire transaction.
                connection.commit();
                return orderId;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

Invocation:

```java
CheckoutService service = new CheckoutService(
        dataSource,
        new InventoryDao(),
        new OrderDao(),
        new OrderItemDao());

long orderId = service.placeOrder(
        "CUSTOMER-42",
        List.of(
                new PurchaseLine("SKU-A", 2),
                new PurchaseLine("SKU-B", 3)));

System.out.println("Created order: " + orderId);
```

If seed data has `SKU-A = 8` and `SKU-B = 5`, a valid call finishes with `SKU-A = 6`, `SKU-B = 2`, one `PLACED` order, and two child rows. **All of these outcomes count as completed only after `connection.commit()` returns successfully.**

### Lifecycle analysis of each step

| Step | Involved DAO | Transaction State |
| --- | --- | --- |
| `setAutoCommit(false)` | Not a DAO | Application explicitly manages transaction |
| Deduct `SKU-A` and `SKU-B` | `InventoryDao` | Uncommitted changes; can be rolled back |
| Insert `purchase_order` | `OrderDao` | Uncommitted parent; generated key usable in same transaction |
| Insert `purchase_order_item` | `OrderItemDao` | Uncommitted child rows; FKs checked by DB |
| `commit()` | Service | Entire set of changes committed |
| Any `SQLException`/`RuntimeException` before commit | Service | Attempts full rollback, then propagates exception |
| `Connection.close()` | Service | Returns/closes connection per lifecycle; DAOs never hold connections |

### Why is rollback failure attached to the original error?

If `OrderItemDao` hits a `SQLException` from a foreign key, unique constraint, or connection loss and `connection.rollback()` also throws, the code must preserve **the primary cause**. `failure.addSuppressed(rollbackFailure)` shows the caller both the root failure and the cleanup failure. Throwing only the rollback failure would hide the SQL statement that caused the failure in the first place.

The code handles normal `SQLException` and `RuntimeException`. Severe JVM-level `Error`s require separate operational handling; never `catch (Throwable)` to swallow failures and continue when the JVM is unstable. `try-with-resources` still closes the connection per Java rules upon exiting scope.

### Should `connection.setAutoCommit(true)` be called in `finally`?

In this example, the Service **owns and closes the connection** on every operation. A connection pool is responsible for managing/resetting logical connection state per its configuration; verify how your pool handles this. If a helper receives a **caller-owned connection**, it must never alter auto-commit, commit, or close it. If you ever manually reset a reused connection's state, ensure the transaction has ended before toggling `autoCommit`, because **enabling auto-commit can commit an open transaction** under the JDBC contract.

## 9. Why read-then-write can lose updates

A common anti-pattern:

```text
Initial stock: 5

Transaction A reads: available = 5
Transaction B reads: available = 5
Transaction A computes 2 left, writes available = 2
Transaction B computes 1 left, writes available = 1

Final value 1 may not reflect total units sold.
```

What `InventoryDao.reserve` uses:

```sql
UPDATE product_stock
SET available_qty = available_qty - ?
WHERE sku = ? AND available_qty >= ?;
```

This updates **relative to the current DB value** with an explicit sufficiency check. The DBMS coordinates concurrent writes on the same row via its locking/MVCC rules. If Transaction A holds a lock, Transaction B may wait; once permitted to update, the quantity check evaluates under the DB engine's transaction rules. Test under your real isolation level, and never rely on a plain `SELECT` followed by overwriting from stale Java reads.

### Same locks, same order to reduce deadlocks

If Order A updates `SKU-A` then `SKU-B`, while Order B updates `SKU-B` then `SKU-A`, both transactions can hold a lock the other needs, creating a **deadlock**. The Service sorts a copy `stockOrder` by SKU so all orders apply updates in consistent order.

Consistent ordering **reduces** deadlock probability rather than eliminating every deadlock: triggers, secondary indexes, foreign keys, other jobs, and optimizer plans can still alter actual lock acquisition order. When the DB reports a deadlock or serialization failure, the failed transaction usually needs a rollback before retrying **the entire business operation**, not merely repeating one `UPDATE`.

## 10. Multiple DAOs share a transaction, never arbitrary mutable state

An important rule is **sharing the operation's `Connection`**, not sharing `PreparedStatement` or `ResultSet` instances across DAOs or threads:

```text
GOOD:
  Service -> same Connection -> InventoryDao
                             -> OrderDao
                             -> OrderItemDao

AVOID:
  singleton PreparedStatement shared across requests
  one mutable Connection shared concurrently across threads
  returning ResultSet after DAO closed statement/connection
```

`Connection` is a stateful resource: auto-commit, isolation, transaction state, warnings, and session settings. Calling multiple DAOs **sequentially** on one connection fits a single use case. Conversely, handing that connection to multiple concurrent writer threads causes races, driver errors, or unpredictable ordering. To run independent tasks concurrently, give each task its own connection and transaction.

Keep DAO signatures unambiguous:

```java
// DAO uses passed-in connection; does not own transaction.
int update(Connection connection, ... ) throws SQLException;

// Service owns transaction and connection.
long placeOrder(...) throws SQLException;
```

Above are **illustrative signatures**, not compilable Java because `...` denotes omitted arguments. Their goal is to highlight ownership contracts.

## 11. When should a DAO open `DataSource.getConnection()` itself?

Not every DAO must accept `Connection`. An **isolated read** like `findById(id)` can borrow a connection, run its query, and close everything inside the DAO. Trouble begins when that same method is called **in the middle of a larger business transaction** where the caller expects it to see uncommitted data on another connection or participate in rollback.

Distinguish two API styles:

| API Style | Who owns `Connection`? | Suitable Case |
| --- | --- | --- |
| `findById(DataSource)` or DAO borrows connection | DAO | Standalone query needing no participation in caller's transaction |
| `findById(Connection connection, id)` | Caller / Service | Reading within an active transaction or shared snapshot |
| `insert(Connection connection, ...)` | Caller / Service | Write step coordinated across multiple DAOs in one use case |

A project may offer **two overloads** or use a centrally managed `TransactionContext`/Unit of Work. Avoid a DAO that inconsistently borrows new connections even when the caller is passing a transaction, as that causes subtle bugs.

### Unit of Work and transaction helpers

In larger apps, boilerplate `setAutoCommit(false)`/`commit()`/`rollback()` can be extracted to a **transaction helper**:

```text
Service
   |
TransactionRunner.inTransaction(connection -> {
    inventoryDao.reserve(connection, ...);
    long orderId = orderDao.insert(connection, ...);
    orderItemDao.insert(connection, ...);
    return orderId;
})
```

The helper must execute a single transaction, preserve errors, and close the connection. Do not write helpers where each DAO calls `inTransaction` individually, which fragments the business boundary again. `CheckoutService` earlier kept transaction code inline intentionally so learners see every step explicitly.

## 12. Mid-way failures: what must roll back?

Consider possible failure points:

| Failure | Timing | Desired Outcome |
| --- | --- | --- |
| SKU does not exist | `InventoryDao.reserve` returns update count 0 | No order/items, no prior SKU deductions retained |
| Insufficient stock | Conditional `UPDATE` affects 0 rows | Roll back all earlier changes in the same transaction |
| Failed to get generated key | `OrderDao.insert` ran but `getGeneratedKeys` failed | Roll back stock deductions and uncommitted parent order |
| Foreign key violation on child row | `OrderItemDao.insert` throws `SQLException` | Roll back parent order, inserted items, and stock deductions |
| Deadlock or serialization failure | DB aborts or invalidates transaction | Roll back, then decide whether to retry whole transaction if safe |
| Connection lost before commit | Driver throws `SQLException` | Attempt rollback/close, report failure; do not keep broken connection |
| Error during `commit()` | Response from DB may be lost | Commit state **may be unknown**; reconcile/use idempotency |
| Confirmation email sent before commit and transaction fails | Email already reached external system | DB rollback **does not** unsent email; redesign side effects |

### Ambiguous commit failures

One critical case: `connection.commit()` was sent to the DB, the DB may have committed, and the connection dropped before Java received the response. The caller receives `SQLException` yet **cannot assume the order was never created**. Calling `rollback()` in the error block is best effort; it cannot undo a transaction the server already committed.

Therefore, HTTP order endpoints should consider a unique **`request_id`** with a unique constraint, idempotency table, or reconciliation check to detect whether an earlier attempt completed. Never blindly retry `placeOrder` indefinitely on network errors; you could create two orders and deduct stock twice if the first actually committed.

## 13. Transaction isolation, locks, and retries in the Service

A transaction ensures write atomicity per DB capabilities, yet **does not automatically solve every concurrency issue**. DAOs still need sound SQL and locking strategies.

### Do not arbitrarily raise isolation "just to be safer"

`Connection.setTransactionIsolation(...)` lets you request isolation levels like `READ_COMMITTED`, `REPEATABLE_READ`, or `SERIALIZABLE` where supported by DB/driver. Higher levels increase contention, serialization failures, or lower throughput. With conditional stock deduction, many systems work safely under `READ_COMMITTED` via atomic `UPDATE`, though you must **verify target DBMS semantics**.

If the Service changes a connection's isolation level, clarify how state is reset upon pool return. Never let a DAO alter isolation mid-transaction without the Service knowing.

### Retries must happen outside the failed transaction

Conceptual pattern:

```text
attempt #1:
  open connection -> start transaction -> call multiple DAOs
  DB reports deadlock
  rollback/close

attempt #2 (if error is retryable and safe):
  open new connection -> start new transaction
  re-run ENTIRE use case with controllable request ID
  commit or report error
```

Do not continue calling `OrderItemDao` in a transaction the DB has already marked failed. Do not retry `InventoryDao.reserve` alone after other steps ran without well-defined state. A retry policy needs:

- **Accurate classification** of DBMS SQLState/error codes rather than catching every `SQLException`.
- **Bounded attempt counts** plus backoff/jitter under contention.
- **Idempotency** whenever a prior attempt might have committed or touched external systems.
- **Metrics and logging** tracking retry counts, causes, and latency.
- Avoiding retries for schema errors, constraint violations, invalid input, or confirmed insufficient stock.

## 14. Business operations and external side effects outside the database

An order workflow often wants to send an email, publish an event to a message broker, or charge a payment gateway. Those systems **do not participate in a single regular JDBC `Connection` transaction**.

### Wrong: calling external APIs before DB commit

```text
DB transaction:
  InventoryDao.reserve
  OrderDao.insert
  PaymentGateway.chargeCard  <-- external side effect already happened
  OrderItemDao.insert        <-- fails
  DB rollback                <-- does not automatically refund card
```

If the Service simply catches `SQLException` and rolls back the DB, the two systems diverge. For coordinating DB writes and message brokers, a common approach is the **transactional outbox**:

```text
One JDBC transaction:
  InventoryDao.reserve
  OrderDao.insert
  OrderItemDao.insert
  OutboxDao.insert(event)
  COMMIT
          |
          v
Separate worker reads committed outbox rows
          |
          v
Publishes event to broker (with retry + deduplication)
```

`OutboxDao` must also use **the same `Connection`**. If the transaction rolls back, the uncommitted outbox event disappears too. Still, the post-commit relay worker must handle at-least-once delivery duplicates: consumers need idempotency or deduplication. An outbox does not turn two independent systems into a perfect distributed transaction; it provides a far more reliable pattern than publishing before commit.

For real payments, you may need order state machines, reservations, idempotency keys, refund APIs, or **sagas/compensating actions**. A JDBC transaction covers only resources enlisted in that DB transaction; it cannot roll back a completed HTTP call.

## 15. Integration tests proving DAOs coordinate properly

Unit tests mocking each DAO verify **method call order**, yet cannot prove **foreign keys, locks, isolation, commit/rollback, or update counts**. You need integration tests on a DBMS/driver matching your deployment environment.

### Test matrix

| Scenario | Input / Operation | Post-Completion Verification |
| --- | --- | --- |
| Order succeeds | SKU-A 8 units, SKU-B 5 units; order 2 and 3 | Stock at 6 and 2; one order with two child lines |
| Missing SKU on first step | Order non-existent SKU | No order/lines, no stock changes |
| Missing SKU on later step | `SKU-A x 2` then `SKU-Z x 1` | SKU-A rolled back to 8; no order/lines |
| Child-line DAO throws | Trigger unique/FK constraint in test env | Stock deduction and parent order both rolled back |
| Invalid quantity | `quantity = 0` or negative | Java rejects before opening connection |
| Duplicate SKU in list | Two lines with same SKU | Java rejects before starting transaction |
| `getGeneratedKeys` unsupported | Test DB/driver or simulate contract error | Throws error, earlier changes not committed |
| Two concurrent checkouts when stock suffices for one | Two transactions ordering same SKU | At most one write succeeds, never `available_qty < 0` |
| Deadlock/serialization failure | Controlled concurrency test | Failed transaction rolls back; full use-case retry if enabled |
| Commit failure / connection drop | Simulate error condition | No blind retry; verify request ID/idempotency design |
| Small connection pool | High concurrent requests | Check connection borrow timeout without confusing with SQL errors |

### Example test verifying rollback when a later SKU lacks stock

After seeding independent fixture data:

```sql
INSERT INTO product_stock(sku, available_qty)
VALUES ('IT-A', 8);

INSERT INTO product_stock(sku, available_qty)
VALUES ('IT-Z', 0);
```

A JUnit 5 test can invoke `placeOrder` in ascending SKU order:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

@Test
void insufficientSecondSkuRollsBackFirstReservation()
        throws SQLException {

    CheckoutService service = new CheckoutService(
            testDataSource,
            new InventoryDao(),
            new OrderDao(),
            new OrderItemDao());

    assertThrows(
            InsufficientStockException.class,
            () -> service.placeOrder(
                    "IT-CUSTOMER",
                    List.of(
                            new PurchaseLine("IT-A", 2),
                            new PurchaseLine("IT-Z", 1))));

    // Re-query using a fresh Connection, never cached values.
    try (Connection observer = testDataSource.getConnection();
         PreparedStatement statement = observer.prepareStatement(
                 "SELECT available_qty FROM product_stock WHERE sku = ?")) {

        statement.setString(1, "IT-A");
        try (ResultSet result = statement.executeQuery()) {
            if (!result.next()) {
                throw new AssertionError("Missing fixture IT-A");
            }
            assertEquals(8, result.getInt(1));
        }
    }
}
```

This illustrative snippet assumes `testDataSource` is supplied by the suite, `IT-A`/`IT-Z` are seeded, and `java.sql.*` plus `java.util.List` are imported. It is **not yet a complete isolated JUnit fixture**: a project must seed test-database data, clean it up afterward, and also assert **no order or child lines** were created for the failed request. For parallel tests, use per-test SKUs and customer references rather than fixed `IT-A`/`IT-Z` keys.

### Why not wrap the entire test in a rollback on a separate connection?

`CheckoutService` here **opens its own connection and manages its own commit/rollback**. If a test framework opens another `testConnection` and rolls it back at the end, the Service's operations **do not automatically join** that transaction. To test a transaction-owning Service, use a **dedicated test database/schema with fixture cleanup**, or design a proper transaction manager allowing test and SUT to share a transaction where appropriate.

After a successful test commits an order, cleanup must delete child lines before the parent order and restore stock **cleanly**, or tear down the test database/schema. Avoid `TRUNCATE` on tables shared by parallel tests. Use isolated keys and check DB state after cleanup to detect cross-test pollution.

## 16. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Each DAO calls `dataSource.getConnection()` per checkout step | Multiple independent transactions, partial writes possible | Service acquires one connection and passes it to all DAOs |
| DAO calls `commit()` after each `UPDATE` | Service cannot roll back already-committed steps | Only the transaction owner decides commit |
| Service calls one DAO on connection A and another on B | Cannot see uncommitted data; FK/locking failures | Pass the exact same `Connection` |
| DAO closes a Service-supplied `Connection` | Service loses control over transaction | DAO closes only statements/result sets it created |
| Failing to close `PreparedStatement`/`ResultSet` | Cursor, handle, or DB resource leaks | Use `try-with-resources` inside each DAO |
| Reading stock and updating with stale computed value | Races/lost updates, overselling risk | Use conditional `UPDATE` and check update count |
| Checking only for exceptions, ignoring update count `0` | May report order success without deducting stock | Interpret counts per each SQL contract |
| Two checkouts lock SKUs in opposite orders | Higher deadlock probability | Use deterministic lock order and proper retries |
| Using `SELECT MAX(id)` for generated order keys | May pick another transaction's ID | Use `getGeneratedKeys()` verified on your driver |
| Inserting child rows over another connection | FK may not see uncommitted parent row | Use the same transaction/connection |
| `catch (SQLException)` and swallowing error | Service may commit incomplete state | Propagate error to transaction owner for rollback |
| Retrying one DAO inside an aborted transaction | Transaction state may already be invalid | Roll back, open new transaction, retry whole use case |
| Sending emails/charging cards before commit assuming rollback covers it | External side effects are not undone | Use outbox, idempotency, or proper compensation |
| Ignoring unknown-outcome `commit()` failures | Retries can duplicate orders | Use unique request ID and reconciliation |
| Sharing one `Connection` across concurrent requests | State races, unpredictable failures | Borrow a connection per use case/transaction |
| Enabling `autoCommit(true)` before transaction finishes | Can implicitly commit uncommitted work | Complete transaction before restoring state |
| Testing only with DAO mocks and skipping real DB | Misses FK, rollback, isolation, and driver bugs | Add integration tests against target DBMS |

## 17. Self-check questions and exercises

**Exercise 1 — Identify the transaction owner.** A Service calls three DAOs to deduct stock, create an order, and insert lines. Who should decide `commit()`? Why?

**Answer:** The Service (or the use case's transaction manager), because only it knows all three steps succeeded. If individual DAOs self-commit, a later step failing leaves partial results.

**Exercise 2 — Is the same `DataSource` enough?** Three DAOs each acquire a connection from the same pool. Are they guaranteed to share a transaction?

**Answer:** No. Each borrow can yield a different logical/physical connection and an independent transaction. You must pass the same connection or enlist via a proper transaction manager.

**Exercise 3 — `executeUpdate() == 0`.** `InventoryDao` runs `UPDATE ... WHERE sku = ? AND available_qty >= ?`. When the count is `0`, should the Service proceed to insert the order?

**Answer:** No. Per the example's contract, the SKU is missing or understocked. Throw the business exception and roll back earlier inventory deductions.

**Exercise 4 — Failure on the last line.** Stock was deducted for two SKUs, the parent order was inserted, and the first line succeeded, but the last line violates a foreign key. What is `rollback()`'s role?

**Answer:** Provided all operations share one uncommitted transaction, rollback undoes the stock deductions, parent order, and first line. Earlier DAOs returning normally did not commit their changes.

**Exercise 5 — Key generation.** Why not use `SELECT MAX(order_id)` before inserting `purchase_order_item` under concurrent checkouts?

**Answer:** It can grab another transaction's ID. Use `getGeneratedKeys()` on the insert statement over the same connection; verify actual driver behavior.

**Exercise 6 — Lock ordering.** Two shopping carts contain the same SKUs in opposite order. Why does the Service sort SKUs before deducting stock?

**Answer:** So transactions tend to acquire locks in consistent order, reducing wait cycles/deadlocks. It does not eliminate every deadlock in complex SQL/DB scenarios.

**Exercise 7 — Transaction state after commit.** `commit()` throws due to connection loss. Can you be certain the DB never created the order and retry immediately?

**Answer:** No. The server may have committed before the client lost the response. Reconcile using idempotency/request keys before retrying so you do not create duplicate orders.

**Exercise 8 — Outbox.** A system must publish `OrderPlaced` to a broker after checkout. Why store an outbox record inside the same JDBC transaction?

**Answer:** If the transaction rolls back, the outbox row rolls back too. Only committed events are dispatched later by a worker. Workers and consumers still need duplicate/idempotency handling.

**Exercise 9 — Integration tests.** The Service under test opens its own connection. Why doesn't rolling back the test framework's connection prove the Service rolled back?

**Answer:** The two connections hold independent transactions. Inspect DB state via a separate connection and clean up fixtures, or share a real transaction by design.

**Exercise 10 — Retries.** When the DB reports a deadlock on the second DAO, should you retry just the second DAO on the same transaction and continue to the third?

**Answer:** No. The DB may have aborted or invalidated the transaction. Roll back the failed transaction, and if the error is retryable and safe, open a fresh transaction to rerun the entire use case.

## Summary

**Coordinating multiple DAOs in one JDBC business operation** requires a single clear transaction boundary. DAOs focus on `PreparedStatement`, `ResultSet`, parameterized SQL, and mapping; the **Service or transaction manager** owns business sequencing, shared `Connection`, `commit()`, and `rollback()`. In the checkout example, `InventoryDao` deducts stock via a conditional `UPDATE`, `OrderDao` inserts the order and reads `getGeneratedKeys()`, and `OrderItemDao` writes child lines, yet only `CheckoutService` confirms overall success. To stay correct under concurrency, verify update counts, enforce consistent lock ordering, handle deadlocks, and never blindly retry ambiguous commits. Finally, write real-DB integration tests covering both success and rollback paths, and apply outbox/idempotency patterns whenever workflows coordinate with systems outside JDBC transactions.
