# Pessimistic Locking via DBMS-Appropriate SQL Statements

## 1. What Problem Does Pessimistic Locking Solve?

In a Java application using **JDBC**, multiple transactions may read and modify the same row concurrently. If business logic makes a decision based on a value just read, another transaction can update that value before the first transaction writes back. **Pessimistic locking** proactively asks the database management system (DBMS) to hold an appropriate lock while executing a sequence of operations that requires consistency.

For example, an e-commerce system has a product with **5** units remaining. Two concurrent reservation requests arrive:

- Transaction A wants to reserve **4** units.
- Transaction B wants to reserve **3** units.

If both read quantity `5` without coordination, both may assume sufficient stock is available. The result risks **overselling**.

```text
Without coordination:
  A reads available_qty = 5
  B reads available_qty = 5
  A decides to reserve 4
  B decides to reserve 3
  => Both decisions combined exceed stock of 5.

Pessimistic locking on the same row:
  A acquires lock, reads 5, reserves 4, updates to 1, COMMIT
  B waits for lock; after A finishes, B reads 1
  B refuses to reserve 3 due to insufficient stock.
```

For DBMSs that support row locking, the common SQL statement to lock a row before modifying it is `SELECT ... FOR UPDATE`. However, **not every DBMS supports that syntax**, and an identical statement can have different lock scopes, wait times, and concurrency behaviors depending on the DBMS.

**Main idea:** JDBC provides `Connection`, `PreparedStatement`, and transaction control; **requesting a specific lock** is expressed through SQL syntax suited to the DBMS and depends on the DBMS's locking mechanism.

## 2. Pessimistic Locking Operates Within Transaction Boundaries

For PostgreSQL and DBMSs supporting `SELECT ... FOR UPDATE`, the typical flow is:

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as Database
    participant B as Transaction B
    A->>DB: SELECT ... FOR UPDATE (sku = A)
    DB-->>A: Grant row lock; available_qty = 5
    B->>DB: SELECT ... FOR UPDATE (sku = A)
    Note over B,DB: B waits for A to release lock
    A->>DB: UPDATE available_qty = 1
    A->>DB: INSERT reservation
    A->>DB: COMMIT
    DB-->>B: Grant lock; available_qty = 1
    B->>B: Insufficient stock to reserve 3
    B->>DB: ROLLBACK
```

Key points:

1. **Start the transaction before the locking read.** In plain JDBC, call `connection.setAutoCommit(false)` before the locking SQL. If `autoCommit=true` and the statement auto-commits upon completion, the lock may be released before subsequent business steps run.
2. **Use the same `Connection`** to perform the locking read, validation, update, and related writes. Opening a new connection for the `UPDATE` loses the protection scope of the initial transaction.
3. **Closing `ResultSet` does not release transaction locks.** With row locks from `SELECT ... FOR UPDATE` in PostgreSQL, the lock remains held by the DBMS until the transaction `COMMIT`s or `ROLLBACK`s.
4. **Locks only protect the scope actually locked.** Locking a product row does not automatically protect rows in other tables, predicates without existing rows, or external effects outside the DBMS.
5. **Concurrent transactions may wait or fail.** Lock waits, timeouts, deadlocks, and serialization errors are normal operational scenarios to anticipate.

Pessimistic locking differs from **optimistic locking**: optimistic locking typically reads without holding a lock during processing, and then checks a version column (`version`) or old value when updating. Both approaches can be valid; the choice depends on conflict frequency, processing duration, and business requirements.

## 3. Locking Syntax Depends on the DBMS

Do not hardcode a single SQL string and assume it works across every JDBC driver.

| DBMS | Example of locking data for update | Notes |
| --- | --- | --- |
| **PostgreSQL** | `SELECT ... FOR UPDATE` | Locks selected rows until transaction end; supports `NOWAIT` and `SKIP LOCKED` |
| **MySQL (InnoDB)** | `SELECT ... FOR UPDATE` | Must be inside a transaction; indexes, search predicates, and isolation level affect locked rows/ranges |
| **Oracle Database** | `SELECT ... FOR UPDATE` | Supports `NOWAIT`, `WAIT n`, `SKIP LOCKED`; can specify tables via `FOR UPDATE OF ...` |
| **SQL Server** | `SELECT ... FROM ... WITH (UPDLOCK, ROWLOCK)` | Uses *table hints* instead of `FOR UPDATE`; `ROWLOCK` is a hint and does not guarantee row-level locking always |
| **SQLite** | No `SELECT ... FOR UPDATE` | Can proactively start a write transaction such as `BEGIN IMMEDIATE`; SQLite does not provide row-level locking in that manner |

### 3.1. PostgreSQL

```sql
SELECT available_qty
FROM stock_items
WHERE sku = ?
FOR UPDATE;
```

With a primary key `sku`, this requests a lock on the row being read so another transaction cannot concurrently update/delete that row without waiting or encountering an error. You can use `FOR UPDATE OF s` when joining multiple tables and only wanting to lock rows from a specific table/alias.

```sql
-- Fail immediately if the lock cannot be acquired:
SELECT available_qty
FROM stock_items
WHERE sku = ?
FOR UPDATE NOWAIT;

-- Skip rows currently locked (mainly useful for pulling jobs from a queue):
SELECT sku
FROM stock_items
WHERE available_qty > 0
ORDER BY sku
FOR UPDATE SKIP LOCKED;
```

`SKIP LOCKED` returns an **incomplete** result set depending on lock timing. If row `SKU-A` does not appear in a query with `SKIP LOCKED`, you cannot conclude the product does not exist or is out of stock. For reserving stock by a specific code, waiting by default or handling `NOWAIT` is usually easier to reason about.

PostgreSQL can set a lock wait limit within a transaction:

```sql
SET LOCAL lock_timeout = '2s';
```

Execute this statement on the **exact connection used for the transaction**, before the locking statement. `SET LOCAL` applies within the current transaction; afterward, the setting is restored. This is PostgreSQL syntax, not a universal JDBC command.

### 3.2. MySQL Using InnoDB

```sql
SELECT available_qty
FROM stock_items
WHERE sku = ?
FOR UPDATE;
```

MySQL InnoDB supports locking reads inside transactions. With an equality predicate on a unique indexed key, the lock scope is generally narrower than for range queries or queries lacking a suitable index. At InnoDB's default `REPEATABLE READ` isolation level, *next-key/gap locks* may appear in certain queries. Therefore, beyond the SQL itself, inspect **indexes and query plans**.

MySQL 8.0 versions support `NOWAIT` and `SKIP LOCKED` variants on locking reads. Exact behavior also depends on the version and storage engine; examples use transactional **InnoDB** tables.

### 3.3. Oracle Database

```sql
SELECT available_qty
FROM stock_items
WHERE sku = ?
FOR UPDATE WAIT 3;
```

`WAIT 3` requests waiting up to roughly three seconds for the lock; `NOWAIT` refuses to wait, and `SKIP LOCKED` skips already locked rows. For join queries, Oracle allows `FOR UPDATE OF alias.column` to identify which table contains the column to lock. The `WAIT 3` syntax here is Oracle-specific and is not used verbatim on PostgreSQL or SQL Server.

### 3.4. SQL Server

SQL Server does not use `SELECT ... FOR UPDATE` in the PostgreSQL style. A common pattern is:

```sql
SELECT available_qty
FROM stock_items WITH (UPDLOCK, ROWLOCK)
WHERE sku = ?;
```

`UPDLOCK` requests an update lock indicating intent to modify data and holds appropriate locks until transaction end. `ROWLOCK` hints a preference for row locks, though SQL Server's optimizer and lock manager can choose or escalate locks depending on circumstances; do not treat it as an absolute guarantee.

To prevent **phantoms** over a value range, some designs use `UPDLOCK, HOLDLOCK` and suitable indexes to achieve range-locking semantics equivalent to `SERIALIZABLE` for that query. Locking an **existing row by primary key** and locking a **range containing nonexistent values** are two distinct requirements.

SQL Server supports per-session lock wait configuration with `SET LOCK_TIMEOUT`. Depending on collation, row-versioning, and isolation settings (such as `READ_COMMITTED_SNAPSHOT`), read and locking behavior also differs; test in the actual target environment.

### 3.5. SQLite

SQLite has no row-level locking read via `SELECT ... FOR UPDATE`. For tasks that need to claim write access before performing a read-then-write sequence, SQLite offers:

```sql
BEGIN IMMEDIATE;
-- Read and update on the same connection.
COMMIT;
```

`BEGIN IMMEDIATE` acquires write-transaction permission earlier than `BEGIN DEFERRED`; it **does not create per-row locks**. SQLite essentially allows only one writer at a time; how readers coexist with a writer depends on the journal mode, such as WAL.

**Note for JDBC:** When using the SQLite driver, `connection.setAutoCommit(false)` may already open a transaction according to driver configuration. Do not arbitrarily execute `BEGIN IMMEDIATE` afterward if a transaction is already active; choose the appropriate transaction mode via driver configuration or driver-supported transaction initialization.

## 4. Schema Setup and Reservation Rules

The following hands-on example chooses **PostgreSQL**, using `VARCHAR` for product SKUs and simple stock constraints:

```sql
CREATE TABLE stock_items (
    sku VARCHAR(64) PRIMARY KEY,
    available_qty INTEGER NOT NULL,
    CONSTRAINT ck_stock_nonnegative CHECK (available_qty >= 0)
);

CREATE TABLE stock_reservations (
    reservation_id VARCHAR(64) PRIMARY KEY,
    sku VARCHAR(64) NOT NULL
        REFERENCES stock_items(sku),
    quantity INTEGER NOT NULL,
    CONSTRAINT ck_reservation_positive CHECK (quantity > 0)
);

INSERT INTO stock_items (sku, available_qty)
VALUES ('SKU-A', 5);
```

The operation to **reserve `4` units of `SKU-A`** must satisfy both conditions:

1. `stock_items.available_qty` decreases from `5` to `1`.
2. `stock_reservations` has exactly one row storing the request ID and reserved quantity.

If the `INSERT` fails due to a duplicate request ID or constraint error, the `UPDATE` reducing stock must also roll back. A unique `reservation_id` helps detect duplicate requests, but **does not automatically make retries succeed idempotently**; the application must reconcile stored outcomes.

## 5. JDBC Code: Acquire Lock Before Updating and Recording History

The class below uses a `DataSource` configured by the application with the **PostgreSQL driver** and the tables from section 4. The example requires **Java 17 or later** for SQL text blocks and `String.isBlank()`. It explicitly opens a transaction, locks the exact product row by `sku`, verifies sufficient stock, and executes the SQL statements on the same `Connection`.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class StockReservationService {
    private final DataSource dataSource;

    public StockReservationService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void reserve(String reservationId, String sku, int quantity)
            throws SQLException {
        if (reservationId == null || reservationId.isBlank()
                || reservationId.length() > 64) {
            throw new IllegalArgumentException("Invalid reservation ID");
        }
        if (sku == null || sku.isBlank() || sku.length() > 64) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        try (Connection connection = dataSource.getConnection()) {
            boolean oldAutoCommit = connection.getAutoCommit();
            if (!oldAutoCommit) {
                throw new SQLException(
                        "Example expects Connection without an active transaction");
            }

            connection.setAutoCommit(false);
            boolean transactionEnded = false;
            Throwable primaryFailure = null;

            try {
                int available = readAndLockStock(connection, sku);
                if (available < quantity) {
                    throw new IllegalStateException(
                            "Insufficient stock for reservation");
                }

                int changed = decrementStock(connection, sku, quantity);
                if (changed != 1) {
                    throw new IllegalStateException(
                            "Failed to update exactly one product");
                }

                insertReservation(
                        connection, reservationId, sku, quantity);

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
                // Avoid setAutoCommit(true) if rollback did not succeed:
                // that operation could end the transaction unexpectedly.
                if (transactionEnded) {
                    try {
                        connection.setAutoCommit(oldAutoCommit);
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

    private static int readAndLockStock(Connection connection, String sku)
            throws SQLException {
        String sql = """
                SELECT available_qty
                FROM stock_items
                WHERE sku = ?
                FOR UPDATE
                """;

        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, sku);
            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    throw new IllegalArgumentException(
                            "Product not found: " + sku);
                }
                return rs.getInt("available_qty");
            }
        }
    }

    private static int decrementStock(
            Connection connection, String sku, int quantity)
            throws SQLException {
        String sql = """
                UPDATE stock_items
                SET available_qty = available_qty - ?
                WHERE sku = ? AND available_qty >= ?
                """;

        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setInt(1, quantity);
            statement.setString(2, sku);
            statement.setInt(3, quantity);
            return statement.executeUpdate();
        }
    }

    private static void insertReservation(
            Connection connection, String reservationId,
            String sku, int quantity) throws SQLException {
        String sql = """
                INSERT INTO stock_reservations
                    (reservation_id, sku, quantity)
                VALUES (?, ?, ?)
                """;

        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, reservationId);
            statement.setString(2, sku);
            statement.setInt(3, quantity);

            if (statement.executeUpdate() != 1) {
                throw new SQLException("Failed to insert reservation");
            }
        }
    }
}
```

Usage once `dataSource` is initialized:

```java
StockReservationService service = new StockReservationService(dataSource);
service.reserve("RES-001", "SKU-A", 4);
// Upon successful commit: available_qty = 1 and reservation RES-001 exists.
```

Explanation of each JDBC API:

| API / code snippet | Role |
| --- | --- |
| `DataSource.getConnection()` | Borrows one connection used throughout the transaction |
| `setAutoCommit(false)` | Keeps `SELECT FOR UPDATE` and subsequent operations in the same transaction |
| `PreparedStatement.setString(1, sku)` | Passes SKU as a parameter, avoiding SQL concatenation |
| `executeQuery()` + `ResultSet.getInt(...)` | Retrieves the quantity **after requesting the row lock** |
| `executeUpdate()` | Checks modified row count; prevents mistaking `0` rows for success |
| `commit()` / `rollback()` | Ends the transaction and releases locks per DBMS rules |
| `try-with-resources` | Closes `ResultSet`, `PreparedStatement`, and `Connection` on completion or error |

The `AND available_qty >= ?` condition in `UPDATE` is an additional layer of protection, even with the row locked. It enforces the non-negative stock rule right at the write site. The table's `CHECK` constraint also protects against other write paths that bypass this service.

**Note on handling transaction-ending errors:** If `commit()` reports an error due to a connection drop right when the DBMS already received the commit, the final state may be **undetermined**. A `rollback()` call after a commit error is not guaranteed to undo a commit that already happened. If `setAutoCommit(true)` fails after a successful commit, the service may also throw an error even though the data was saved. Before retrying, look up `reservation_id` and reconcile request details to avoid deducting stock twice.

## 6. Waiting for Locks, Refusing to Wait, and Skipping Locked Rows

These are three distinct policies; do not swap them interchangeably without considering product behavior:

| Policy | Example implementation in PostgreSQL | When to use |
| --- | --- | --- |
| **Wait for lock** | `FOR UPDATE` | An order reserves a specific SKU; wait for the prior transaction to finish and then evaluate fresh stock |
| **Do not wait** | `FOR UPDATE NOWAIT` | UI wants to quickly report "data is busy"; application decides whether to retry |
| **Skip locked rows** | `FOR UPDATE SKIP LOCKED` | Multiple workers pull jobs not currently held by another worker |

A processing queue example in PostgreSQL:

```sql
SELECT job_id
FROM jobs
WHERE status = 'READY'
ORDER BY job_id
FOR UPDATE SKIP LOCKED
LIMIT 10;
```

`jobs` is a separate hypothetical table, not part of the stock schema in section 4. Each worker can claim a batch of unlocked rows, then **update job status or ownership within the same transaction before committing**. If it only SELECTs and commits without updating status, another worker will pick up the same jobs once the locks are released.

`SKIP LOCKED` does not guarantee fairness or strict processing order: a long-locked job may be skipped over multiple rounds. For deciding "is this SKU in stock?", skipping locked rows often yields a misleading conclusion.

## 7. Locking Existing Rows Differs from Locking Nonexistent Values

A common design trap is thinking: "I ran `SELECT ... FOR UPDATE`, so nobody can insert data that changes my query result."

For example, a booking system queries whether **a record currently holds a seat**:

```sql
SELECT reservation_id
FROM seat_reservations
WHERE seat_id = ?
  AND status = 'ACTIVE'
FOR UPDATE;
```

If **no record exists yet** matching the condition, PostgreSQL has no result row to lock with `FOR UPDATE`. Two transactions can both see "not booked" and both insert a record unless another mechanism exists.

Common solutions:

- Create an appropriate **unique constraint** for active reservations. On PostgreSQL a conditional unique index can match the business rule; on other DBMSs choose an equivalent design.
- Lock a **stable parent row** representing the seat before checking and inserting; the parent row must actually exist.
- Use `SERIALIZABLE` isolation or range locking where supported by the DBMS, along with retry error handling and appropriate tests.

A unique constraint is the final backstop when multiple write paths access the DBMS, even if a service already locks a parent row. Do not treat `FOR UPDATE` on an **empty set** as a global mutex.

Additionally, join queries may lock more tables than intended if using generic syntax. With PostgreSQL or Oracle, `FOR UPDATE OF ...` helps specify which table to lock; check version-specific documentation to see which locks are actually acquired. Also note that some DBMSs prohibit using `FOR UPDATE` directly with `GROUP BY`, aggregates, or `DISTINCT`; identify the underlying base rows to lock.

## 8. Pessimistic Locking and Transaction Isolation Levels

The *isolation level* governs how a transaction sees data and which concurrency phenomena are allowed. Pessimistic locking is a **complementary** SQL option to protect a specific set of rows.

| JDBC Level | What to know when using locks |
| --- | --- |
| `TRANSACTION_READ_COMMITTED` | Subsequent reads can see newly committed data; `SELECT FOR UPDATE` in PostgreSQL waits for rows being modified and reads the updated state once the lock is acquired |
| `TRANSACTION_REPEATABLE_READ` | Implementations vary; PostgreSQL may error when locking a row modified since the transaction's snapshot, whereas InnoDB has its own locking-read semantics |
| `TRANSACTION_SERIALIZABLE` | Aims for results equivalent to serial execution; may force a transaction to abort and retry when conflicts are detected |

In JDBC:

```java
int original = connection.getTransactionIsolation();

// Illustrative only. Should be set before transaction work begins.
connection.setTransactionIsolation(
        Connection.TRANSACTION_READ_COMMITTED);

// After the transaction, restore as appropriate for the Connection/pool owner.
connection.setTransactionIsolation(original);
```

Do not change isolation mid-transaction without understanding DBMS/driver behavior. With PostgreSQL, if an isolation level must be chosen, set it when starting the transaction before business queries. Other DBMSs have different defaults and supported levels; `DatabaseMetaData.supportsTransactionIsolationLevel(...)` helps check support, though it does not replace real concurrency tests.

Pessimistic locking also has limits: it does not automatically ensure consistency with external APIs outside the DBMS, does not guarantee lock acquisition in FIFO call order, and does not prevent all anomalies if business logic depends on multiple rows or nonexistent value sets.

## 9. Reducing Deadlocks and Lock Hold Time

Locks force transactions to wait for one another. A **deadlock** occurs when transactions form a lock wait cycle; the DBMS typically chooses one party to abort and returns an error to the application.

```text
Transaction A: locks SKU-A, then waits for SKU-B.
Transaction B: locks SKU-B, then waits for SKU-A.
                         => wait cycle (deadlock)
```

Useful practices:

1. **Maintain a consistent locking order.** When locking multiple SKUs, sort the keys (for example, ascending `sku`) and lock them in that same order across all business flows. This reduces deadlock risk, though it does not eliminate every case.
2. **Keep transactions short.** Do not wait on HTTP calls, email sending, or user interaction while holding locks. Prepare data beforehand, lock close to the update point, and commit/roll back promptly.
3. **Use suitable predicates and indexes.** Locking queries by primary key pinpoint the exact row needed; queries scanning many rows can widen lock scope or workload.
4. **Set timeouts suited to the product experience.** Distinguish lock wait timeout, statement execution timeout, and network timeout. JDBC `Statement.setQueryTimeout(...)` does not guarantee the same semantics as `lock_timeout` across all drivers.
5. **Retry in a controlled manner.** For deadlocks or serialization failures, retry the **entire transaction**, not just the final SQL statement. Enforce a retry limit, jittered short backoff, and stable request IDs.
6. **Distinguish lock wait errors from business errors.** A timeout does not mean the product is out of stock; the DBMS is only reporting that the lock was not acquired within the time limit.

In PostgreSQL, common SQLSTATE codes include `55P03` (lock not available, e.g. `NOWAIT` or lock timeout), `40P01` (deadlock), and `40001` (serialization failure). In other DBMSs, error codes and diagnostics differ; inspect `SQLException.getSQLState()`, `getErrorCode()`, and DBMS logs instead of blindly matching error message strings.

When an error occurs inside a PostgreSQL transaction, the transaction may enter an *aborted* state. Before trying another business statement on the same connection, roll back the failed transaction (or roll back to a valid savepoint if savepoints are genuinely part of the design).

## 10. Sometimes a Separate `SELECT ... FOR UPDATE` Is Unnecessary

For the simple rule "decrement quantity if sufficient", a conditional `UPDATE` can also protect the **conditional check and write** without locking beforehand:

```sql
UPDATE stock_items
SET available_qty = available_qty - ?
WHERE sku = ?
  AND available_qty >= ?;
```

Then JDBC checks `executeUpdate() == 1`. The DBMS must acquire a write lock to execute the `UPDATE`; on engines supporting transactions and appropriate concurrency handling, this approach is often concise and saves a network round-trip compared to `SELECT FOR UPDATE` followed by `UPDATE`.

However, if business logic needs to read multiple attributes of the same row to decide, coordinate several statements, or pre-lock before a brief calculation, `SELECT ... FOR UPDATE` can express intent clearly. Even when using a conditional `UPDATE`, place the **INSERT reservation** in the same transaction so both changes commit or roll back together.

No option replaces properly defining business invariants and testing real concurrency.

## 11. Testing with Two Independent Connections

Testing pessimistic locking cannot simply invoke the service sequentially. It requires **two transactions on two separate physical connections/DB sessions**, targeting the same SKU:

| Step | Transaction A | Transaction B | Expectation |
| --- | --- | --- | --- |
| 1 | Start transaction; lock `SKU-A` with `FOR UPDATE` | — | A acquires lock, reads `5` |
| 2 | Hold lock, uncommitted | Start transaction; execute `FOR UPDATE` on same SKU | B waits or receives error per `NOWAIT`/timeout |
| 3 | Decrement `5 → 1`, insert `RES-A`, commit | Proceeds after acquiring lock | B reads fresh state `1` under PostgreSQL `READ COMMITTED` |
| 4 | — | Wants to reserve `3`; rejects and rolls back | No `RES-B`; quantity remains `1` |

Other cases to test as well:

- **A rolls back:** B proceeds and re-reads the un-decremented value (`5`); B can reserve if conditions hold.
- **`NOWAIT`:** B fails fast instead of waiting; verify exact DBMS SQLSTATE/error code.
- **`SKIP LOCKED`:** B does not receive locked rows; do not interpret this as "no stock left".
- **Two SKUs:** two transactions acquire locks in opposite orders to verify deadlock handling and retry logic.
- **Missing SKU:** `FOR UPDATE` cannot lock nonexistent rows; handle empty results per business logic.
- **`INSERT reservation` error:** if `reservation_id` duplicates, stock changes must also roll back.
- **Connection drop around `commit`:** commit status may be undetermined; look up the unique request ID before retrying.

In tests, use controlled coordination (such as latches or barriers in the test layer) to ensure A acquires the lock before B attempts to acquire it; do not rely on `Thread.sleep` and guess timing. Configure short timeouts so tests never hang indefinitely, and inspect committed state using a separate connection.

## 12. Implementation Checklist

Before using pessimistic locking in JDBC, confirm:

1. **DBMS and storage engine** support transactions and the required lock type.
2. **Dialect-correct SQL:** `FOR UPDATE` on PostgreSQL/MySQL/Oracle; locking hints on SQL Server; appropriate write-transaction initialization on SQLite.
3. **Explicit transaction:** `autoCommit=false` before the locking query, the same `Connection` for all business operations, `commit` or `rollback` at the boundary.
4. **Locking the right target:** predicate on key/index; consider joins, ranges, and empty-result cases.
5. **Clear wait policy:** wait, `NOWAIT`, or `SKIP LOCKED` matching business meaning.
6. **Other write paths protected:** DB constraints, conditional `UPDATE`s, and row-count checks safeguard invariants if other code does not use the same locking query.
7. **Resilient to concurrency errors:** timeouts, deadlocks, serialization failures, unknown commit outcomes, and bounded retries.
8. **Tested on the real DBMS:** concurrency, lock release after `COMMIT/ROLLBACK`, timeout policy, and post-error consistency.

**Key Takeaway:** Pessimistic locking in JDBC combines **DBMS-dialect locking SQL**, **a single transaction spanning multiple steps on the same `Connection`**, and **contention-handling rules**. `SELECT ... FOR UPDATE` is very useful on PostgreSQL, MySQL, and Oracle, whereas SQL Server and SQLite require different approaches. Using the right syntax, locking the proper scope, and testing with two concurrent connections are essential for making business decisions based on reliable data.
