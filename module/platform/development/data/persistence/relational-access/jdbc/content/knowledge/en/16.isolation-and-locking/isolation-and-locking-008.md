# Distinguishing Database Locks from JVM Synchronization Locks

When a Java application uses **JDBC** to read and write relational data, two requirements may sound similar yet require two distinct mechanisms:

- **Preventing two Java threads in the same process from concurrently modifying a shared object**: use Java synchronization mechanisms such as `synchronized`, `ReentrantLock`, or appropriate concurrent data structures.
- **Preventing two concurrent transactions from updating database data in a way that violates business rules**: use JDBC transaction boundaries, atomic SQL statements, locks and isolation levels provided by the database management system (DBMS), together with data constraints.

This lesson belongs to the **Isolation and Locking** chapter of JDBC and explains the effective scope, usage, and non-interchangeability of the two lock types. We will use `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, transactions, and parameterized SQL to practice an inventory reservation problem.

## 1. What Resource Is the "Lock" Protecting?

A **JVM synchronization lock** protects a block of code or an object accessible by multiple *threads* within the same Java process. A **database lock** coordinates transactions and operations on data managed by the DBMS, even when multiple applications or multiple servers connect simultaneously.

| Criterion | JVM Lock | Database Lock |
|---|---|---|
| Protected target | In-memory state, code block, shared data structure | Data rows, index keys, query ranges, or other resources depending on the engine |
| Who is coordinated? | Threads using the **same mechanism and the same lock object** within one JVM | Transactions going through the DBMS and contending on the corresponding data |
| Works across two different JVMs? | **No**; each JVM has its own heap and locks | **Yes**, if two connections target the same DB resource coordinated by the DBMS |
| Typical APIs | `synchronized`, `ReentrantLock.lock()` / `unlock()` | `UPDATE`, `SELECT ... FOR UPDATE`, `Connection.commit()` / `rollback()` |
| When it ends | Exiting the `synchronized` block; or `unlock()` for `Lock` | Based on transaction completion, statement type, and DBMS rules |
| Guarantees atomicity across multiple SQL statements? | **Not automatically guaranteed** | Can be guaranteed by a single transaction on a transactional resource |
| When to use? | Synchronizing caches, shared in-process state/algorithms | Protecting correctness of durable data across multiple access sessions |

A thread holding a `synchronized` lock **does not automatically** prevent database transactions from operating on the same record. Conversely, a transaction holding a row lock in the DB **does not automatically** protect a shared Java variable from data races.

> **Principle:** Choose the mechanism based on the resource to protect and the scope of actors that can modify it. Merely sharing the word "lock" does not mean they coordinate with or replace each other.

## 2. Scenario: Two Users Ordering the Last Item

Suppose the `inventory` table records that product `P100` has exactly **1** unit remaining:

```sql
CREATE TABLE inventory (
    sku VARCHAR(40) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

INSERT INTO inventory (sku, available) VALUES ('P100', 1);
```

Two concurrent requests arrive:

- Request A: order one `P100` item.
- Request B: also order one `P100` item.

If the program follows "`SELECT` quantity → if in stock, allow order → `UPDATE` quantity", both requests may see `available = 1` before either updates. The result can be **two orders accepted for a single unit of stock**.

```mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Database
    participant B as Request B
    A->>DB: SELECT available (P100)
    DB-->>A: 1
    B->>DB: SELECT available (P100)
    DB-->>B: 1
    A->>DB: UPDATE available = 0
    B->>DB: UPDATE available = 0
    Note over A,B: If each request creates an order, it was sold twice
```

The diagram illustrates **non-atomic read–check–write logic**, without claiming every DBMS/isolation level will permit this exact write ordering. Depending on the DBMS and SQL statements, one transaction may wait, be rejected due to conflict, or detect a concurrent update. Even so, a program should never rely on lucky execution timing.

## 3. How Do JVM Locks Work?

### `synchronized` Protects a Monitor

In Java, `synchronized` allows only one thread at a time to hold the *monitor* of **a specific lock object**. Other threads attempting to enter a `synchronized` block on **that exact same object** must wait.

```java
public final class LocalCounter {
    private final Object lock = new Object();
    private int count;

    public void increase() {
        synchronized (lock) {
            count++; // Protects the read-modify-write inside the same object.
        }
    }

    public int currentValue() {
        synchronized (lock) {
            return count;
        }
    }
}
```

If two threads call `increase()` on the **same `LocalCounter` instance**, they share `lock` and are serialized over the protected section. If the application creates two separate `LocalCounter` instances, their `lock` variables differ and they do not synchronize with each other.

A `static final Object` can serve as a shared lock within a class loaded into one JVM/class loader; it still does **not** become an inter-process lock or a DB lock.

### `ReentrantLock` and the Unlock Requirement

`ReentrantLock` supports timed/non-blocking acquisition (`tryLock`), conditional waiting, and other features compared to `synchronized`. When used, `unlock()` must be called in `finally`:

```java
import java.util.concurrent.locks.ReentrantLock;

public final class LocalQueueState {
    private final ReentrantLock lock = new ReentrantLock();
    private int pending;

    public void add() {
        lock.lock();
        try {
            pending++;
        } finally {
            lock.unlock();
        }
    }
}
```

This example protects only `pending` in memory. Using `ReentrantLock` does not cause a `PreparedStatement` to automatically hold a DB row, cannot commit a transaction, and does not affect applications outside the JVM.

### Why `synchronized` Is Not Enough to Lock JDBC Records

Suppose an order service contains:

```java
private final Object orderLock = new Object();

public void placeOrder(String sku) throws SQLException {
    synchronized (orderLock) {
        // SELECT stock; check; INSERT order; UPDATE stock.
        // DB access helpers are illustrative, not implemented here.
    }
}
```

The code block above only stops **requests using the same `orderLock` object** from running concurrently. In real deployments:

1. The application may run **two instances/JVMs** for load balancing; each instance has its own `orderLock`.
2. Another program, background job, or operator can still update the same table directly in the DB.
3. A DAO may be invoked from another code path that does not use `orderLock`.
4. If SQL statements auto-committed individually, an exception in a later step can leave earlier changes persisted; `synchronized` cannot roll back committed records.

Therefore, using a JVM lock to prevent overselling lacks a sufficient protection boundary whenever more than one writer can access the DB.

## 4. Where Are DB Locks and Transactions Managed?

A DBMS uses mechanisms such as **write locks, read locks, range locks, index locks**, and/or **MVCC** (*multi-version concurrency control*) to coordinate concurrent access. Each engine has different detailed locking behavior; for instance, in some systems an `UPDATE` waits for another transaction writing the same row, or is rejected on conflict detection.

**MVCC does not mean "no locks".** Plain reads may use row versions without waiting for writers under certain isolation levels; writes may still require locks or conflict detection. Never assert that every `SELECT` locks rows, or that every DBMS locks an entire table when updating one row.

Basic transaction control in JDBC:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    // PreparedStatement and ResultSet use this exact connection.

    connection.commit(); // Confirms the transaction's changes.
}
```

This snippet illustrates the API boundary. Production code must call `rollback()` on failure, because closing a connection with an unfinished transaction does not replace an explicit rollback.

**A local JDBC transaction** belongs to one `Connection`. Two calls to `dataSource.getConnection()` yield two connections with independent transactions, even when pointing to the same database. However, those transactions are still **coordinated by the DBMS** when updating the same data, because DB locks are not confined to one `Connection` or one JVM.

### Differences in When Locks Are Released

- A `synchronized` lock is automatically released by the JVM when the thread exits the synchronized block, even if an exception is thrown.
- A `ReentrantLock` is released by the application via `unlock()`; forgetting `unlock()` can leave other threads waiting indefinitely.
- DB locks and corresponding resources are typically released when the transaction ends via `commit` or `rollback`, **but exact scope and timing depend on the statement, isolation level, and DBMS**. Some locks may be shorter-lived or follow different rules.

Do not hold transactions open while waiting for user input, making slow network calls, or performing unrelated computation, as DB resources may be held too long and block other transactions.

## 5. Protecting Inventory with a Single Atomic SQL Statement

For the rule "deduct stock only if enough quantity remains", a simpler and often more effective pattern than reading then writing is to **embed the check inside the `UPDATE` statement itself**:

```sql
UPDATE inventory
SET available = available - ?
WHERE sku = ? AND available >= ?;
```

If requests A and B both attempt to deduct 1 unit when `available = 1`, on a transactional DBMS with appropriate conditional update semantics, one request can succeed while the other cannot decrement below zero. The DBMS coordinates writes according to the engine's isolation and update rules.

The `available >= ?` predicate sits **right inside `UPDATE`**, avoiding checking a stale value in the application before deciding to write. `executeUpdate()` reports the number of affected rows; in this example where `sku` is the primary key, we expect `1` on a successful reservation or `0` when the SKU does not exist or stock is insufficient.

### Java Example with `DataSource` and `PreparedStatement`

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class InventoryRepository {
    private final DataSource dataSource;

    public InventoryRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean reserve(String sku, int quantity) throws SQLException {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid SKU");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        String sql = "UPDATE inventory SET available = available - ? "
                + "WHERE sku = ? AND available >= ?";

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                int changed;
                try (PreparedStatement ps = connection.prepareStatement(sql)) {
                    ps.setInt(1, quantity);
                    ps.setString(2, sku);
                    ps.setInt(3, quantity);
                    changed = ps.executeUpdate();
                }

                if (changed != 1) {
                    // No matching row: do not confirm changes.
                    connection.rollback();
                    return false;
                }

                connection.commit();
                return true;
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
```

The example uses `String.isBlank()`, requiring Java 11 or later; on Java 8, replace with `sku.trim().isEmpty()`.

**Why doesn't this example need `synchronized`?** The DBMS coordinates contending write operations on the corresponding `inventory` row. The SQL statement carries the exact business rule to enforce, so another application or another JVM must also obey that condition when executing the same statement.

Several deployment conditions must still be verified:

- The `inventory` table must use a transactional engine with appropriate isolation and `UPDATE` handling rules.
- The `available` column must have the right semantics and constraints; `CHECK (available >= 0)` can be added so the DB rejects invalid states if supported by the DBMS.
- Deadlocks, serialization failures, and timeout `SQLException`s must be handled; these errors do not mean "out of stock".
- If `commit()` throws an exception due to connection loss, the application may **not know for sure** whether the DB committed. Do not automatically resend a side-effecting reservation operation without idempotency or reconciliation.

## 6. A Multi-Step Transaction: Deducting Stock and Inserting an Order

An atomic `UPDATE` only guarantees its condition for **that statement**. If ordering requires two mandatory steps, such as decrementing stock and inserting a reservation record, both steps must run within the same transaction on the **same `Connection`**.

Suppose there is a reservation table:

```sql
CREATE TABLE reservation (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(40) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
```

Condensed transaction-boundary example; `DataSource dataSource` and `reservationId` are provided by the caller:

```java
String decrease = "UPDATE inventory SET available = available - ? "
        + "WHERE sku = ? AND available >= ?";
String create = "INSERT INTO reservation (id, sku, quantity) "
        + "VALUES (?, ?, ?)";

try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        try (PreparedStatement stock = connection.prepareStatement(decrease);
             PreparedStatement booking = connection.prepareStatement(create)) {
            stock.setInt(1, quantity);
            stock.setString(2, sku);
            stock.setInt(3, quantity);

            if (stock.executeUpdate() != 1) {
                throw new SQLException("Insufficient stock or SKU not found");
            }

            booking.setLong(1, reservationId);
            booking.setString(2, sku);
            booking.setInt(3, quantity);
            if (booking.executeUpdate() != 1) {
                throw new SQLException("Unable to create reservation");
            }
        }

        connection.commit();
    } catch (SQLException | RuntimeException error) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    }
}
```

If `INSERT reservation` fails, `rollback()` cancels the **uncommitted** stock deduction as well. Had the stock deduction been committed separately beforehand, rolling back the booking transaction could not undo that commit. JVM locks cannot fix a split transaction design.

If the system runs multiple instances, both instances can still update data through the DBMS with the same transaction boundaries and constraints. Transaction code does not need an application-wide `synchronized` block just to perform the conditional stock deduction described above.

## 7. `SELECT ... FOR UPDATE`: Proactively Locking Rows for a Read–Write Sequence

Some business cases require **reading a record, computing across multiple fields, and then updating**. Several DBMSs support statements of the form:

```sql
SELECT available
FROM inventory
WHERE sku = ?
FOR UPDATE;
```

In PostgreSQL, MySQL with an appropriate engine, and many other DBMSs, `FOR UPDATE` can request locks on selected rows per DBMS rules, preventing another transaction from concurrently updating those rows in a conflicting manner before the current transaction ends. However, exact syntax, lock type, behavior on nonexistent rows, index scope, and isolation interaction are **DBMS-dependent**; do not treat `FOR UPDATE` as having identical syntax or guarantees across all SQL systems.

For locking to protect the read–write sequence, the read and write must share **one transaction**:

```java
// dataSource is configured by the application, sku is a valid parameter.
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        int available;
        String selectSql =
                "SELECT available FROM inventory WHERE sku = ? FOR UPDATE";

        try (PreparedStatement select =
                     connection.prepareStatement(selectSql)) {
            select.setString(1, sku);

            try (java.sql.ResultSet rs = select.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("SKU does not exist");
                }
                available = rs.getInt("available");
            }
        }

        if (available < quantity) {
            throw new SQLException("Insufficient stock");
        }

        String updateSql =
                "UPDATE inventory SET available = available - ? WHERE sku = ?";
        try (PreparedStatement update =
                     connection.prepareStatement(updateSql)) {
            update.setInt(1, quantity);
            update.setString(2, sku);
            if (update.executeUpdate() != 1) {
                throw new SQLException("Record no longer available");
            }
        }

        connection.commit();
    } catch (SQLException | RuntimeException error) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    }
}
```

This snippet illustrates the API under the **assumption that the DBMS supports `FOR UPDATE` on found rows**. For simple stock deductions, the `UPDATE ... WHERE available >= ?` approach in section 5 is usually shorter and saves a query round-trip. `FOR UPDATE` is useful when the decision necessarily depends on multiple values and cannot be expressed in a single conditional update. Always inspect query plans, indexes, lock timeouts, and the number of locked rows to avoid unintended contention.

In particular, **locking an existing row is not the same as locking a row that does not exist yet**. If the rule is "each user may have at most one booking per day", a `UNIQUE` constraint (or DBMS-appropriate strategy) is required, rather than running `SELECT ... FOR UPDATE` on an empty result set and relying on that to allow `INSERT`.

## 8. Transaction Isolation Levels and Their Relationship to Locks

In JDBC, a connection's isolation level can be configured with `Connection.setTransactionIsolation(...)`. JDBC defines `READ_UNCOMMITTED`, `READ_COMMITTED`, `REPEATABLE_READ`, and `SERIALIZABLE`; not every DBMS supports or implements them identically.

| Isolation Level (JDBC) | General Meaning | What must be verified |
|---|---|---|
| `TRANSACTION_READ_UNCOMMITTED` | May allow reading uncommitted data. | Some DBMSs do not actually permit dirty reads even when this level is selected. |
| `TRANSACTION_READ_COMMITTED` | Does not read uncommitted data per standard; subsequent reads may see different versions. | Snapshot rules, locks, and concurrent update behavior per DBMS. |
| `TRANSACTION_REPEATABLE_READ` | Stronger protection for repeatable reads; execution varies by DBMS. | Phantoms, write conflicts, and lost updates do not share identical guarantees across all engines. |
| `TRANSACTION_SERIALIZABLE` | Aims for effects equivalent to a valid serial execution order. | May wait or abort a transaction to maintain serializability; the application needs retries where appropriate. |

Commonly discussed isolation phenomena:

- **Dirty read:** reading another transaction's uncommitted change.
- **Non-repeatable read:** re-reading the same row and getting a different value because another transaction committed.
- **Phantom read:** re-running a conditional query and seeing the row set change because another transaction inserted/deleted/updated matching rows.
- **Lost update:** two read–modify–write flows where one update overwrites the effect of the other.
- **Write skew:** two transactions rely on an aggregate condition and update different rows, producing a state that violates a business invariant, possible under snapshot isolation.

Isolation levels affect data visibility and how the DBMS handles conflicts, **but cannot be replaced by JVM locks**. A `synchronized` block does not stop another program's transaction from reading or writing according to DB isolation levels.

Example of configuring before starting a transaction:

```java
try (Connection connection = dataSource.getConnection()) {
    // Before executing any SQL in the transaction:
    connection.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);
    connection.setAutoCommit(false);

    // Execute SQL, commit or roll back with exception handling.
}
```

This is an illustrative configuration snippet. The application should verify DBMS/driver support, e.g. via `DatabaseMetaData.supportsTransactionIsolationLevel(...)`, and check how the pool restores connection state. Set isolation **before starting the transaction**, as changing isolation mid-transaction may be unsupported or behave differently across DBMSs.

## 9. Optimistic Locking: An Alternative to Waiting Locks

Not every concurrent update problem requires holding row locks from read to write. With **optimistic locking**, the application reads a version column and checks that version directly inside the `UPDATE` statement.

Example schema:

```sql
CREATE TABLE document (
    id BIGINT PRIMARY KEY,
    content VARCHAR(4000) NOT NULL,
    version BIGINT NOT NULL
);
```

A user reads `version = 7` and edits the content; when saving, the application runs:

```sql
UPDATE document
SET content = ?, version = version + 1
WHERE id = ? AND version = ?;
```

In JDBC:

```java
String sql = "UPDATE document "
        + "SET content = ?, version = version + 1 "
        + "WHERE id = ? AND version = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, newContent);
    ps.setLong(2, documentId);
    ps.setLong(3, versionReadEarlier);

    int changed = ps.executeUpdate();
    if (changed == 0) {
        throw new IllegalStateException(
                "Data has changed; reload before saving");
    }
}
```

This snippet assumes the `Connection` is configured with auto-commit for a single update statement, or that the caller owns the transaction if auto-commit is off. When two requests read version 7, the first to succeed increments version to 8; the other sees `0` affected rows and can prompt to reload the data.

This is **optimistic conflict checking in the DB**, not `ReentrantLock` or `synchronized`. The DB itself may still take internal locks to perform the `UPDATE` atomically. Optimistic locking fits read-heavy, low-write-contention workloads where the application can handle conflicts by reloading or intentionally retrying.

## 10. How Do Deadlocks and Timeouts Differ Between the Two Layers?

Both the JVM and the DBMS can encounter **deadlocks** when actors hold one resource and wait for another in a cycle.

JVM example:

```text
Thread A holds monitor X, waits for monitor Y
Thread B holds monitor Y, waits for monitor X
```

DB transaction example:

```text
Transaction A updates row id=1, then waits for row id=2
Transaction B updates row id=2, then waits for row id=1
```

Key differences:

- The JVM does not automatically resolve deadlocks between `synchronized` monitors. The program can stall indefinitely.
- Many DBMSs detect deadlocks and pick a victim transaction to abort, returning an error so the application can roll back and consider retrying.
- Timeouts can happen from waiting too long for a lock even without a deadlock cycle. Syntax for configuring lock timeouts varies per DBMS; `PreparedStatement.setQueryTimeout(...)` is a query execution timeout API and should not be assumed to be a universal lock timeout across all DBMSs.

**Contention mitigation practices:**

1. Update multiple records in a **consistent order** (e.g., ascending ID) to reduce deadlock likelihood.
2. Keep transactions short; close `ResultSet` and `PreparedStatement`, and end transactions promptly.
3. Maintain proper indexes so `UPDATE` / `SELECT ... FOR UPDATE` limits the rows/ranges scanned and potentially locked.
4. Use bounded retries for transient errors identified by SQLState, error code, or driver documentation; when retrying, re-run the **entire transaction**, not just one SQL statement.
5. Do not blindly retry after every `commit()` error: if connection drops right at commit, the outcome may be **unknown**, and retrying could duplicate business effects. Use unique request keys/idempotency where appropriate.

Also consider **cross-layer lock inversion**: a thread holds `synchronized` and then waits for a DB lock, while another thread holds resources needed by the DB transaction to finish. Avoid holding JVM locks across long DB I/O when unnecessary; design clear lock acquisition ordering across all layers.

## 11. Do Distributed Locks Replace DB Locks?

When multiple JVMs must coordinate work outside the DB, systems sometimes use a **distributed lock** from an external coordination service. That mechanism differs from both JVM monitors and DBMS-managed locks.

For example, letting only one instance run a scheduled scan at a time may need inter-process coordination. However, a distributed lock's lease can expire, a process can lose connectivity, or an old worker can still write after losing lock ownership. Therefore:

- Do not rely solely on distributed locks to replace `UNIQUE` constraints or transactions when DB data correctness is required.
- For operations at risk of delayed writes from stale actors, require **fencing tokens** or version/condition checks at the write target in the design.
- With JDBC, continue using atomic SQL, data constraints, transactions, and appropriate isolation. Distributed locks only supplement coordination that the DB does not directly manage.

## 12. Hands-On Comparison of JVM Locks and DB Locks

Run experiments on a test database with a transactional engine. The goal is to observe **behavior** rather than rely on accidental execution speed.

### Experiment A: Two Threads, One JVM

Create one `LocalCounter` object and have multiple threads concurrently call `increase()`. After all threads finish, check the count. Then create **two independent `LocalCounter` objects** and observe that each object has its own lock and state. This test shows monitor scope without exercising any SQL transaction.

### Experiment B: Two JDBC Connections, Same Record

1. Prepare a SKU with `available = 1`.
2. Open two different `Connection` instances (possibly from the same `DataSource`) and configure transactions.
3. Have each connection try to reserve 1 item using `UPDATE ... WHERE available >= 1`, handling commit/rollback.
4. Inspect after both transactions end: there must not be two valid stock deductions totaling more than 1. Record which transaction waited or errored; behavior depends on isolation/DBMS.

If the experiment uses a transaction that reads then writes with separate SQL statements, observe the difference and limits of "just `SELECT` first" when no locking or version check is used.

### Experiment C: Two Processes/JVMs

Launch two independent Java processes, each with its own `synchronized` block, both attempting to order the last item. If only JVM locks protect the read–write sequence, synchronization across two JVMs is **not guaranteed**. Once switched to atomic SQL/transactions with proper constraints, data protection occurs at the DBMS regardless of the number of application instances.

### Experiment D: Row Locking and Rollback

1. On connection A, disable auto-commit, execute `SELECT ... FOR UPDATE` on an existing SKU, and keep the transaction open briefly **in a test environment only**.
2. On connection B, attempt `UPDATE` on the same SKU; observe waiting or lock timeout errors per the DBMS.
3. End transaction A with `rollback()` or `commit()` and observe B proceeding or failing.
4. Repeat at another isolation level if supported by the driver/DBMS and record differences.

**Caution:** never create experiments holding locks for a long time on shared databases or production data.

### Experiment E: Optimistic Locking

Have two connections read the same `version` from a document; both attempt `UPDATE document ... WHERE version = ?` with the old version. Once one request succeeds and increments the version, the other must detect the conflict via affected row count or corresponding error instead of silently overwriting edits.

## 13. Mechanism Selection Table by Requirement

| Real-world requirement | Mechanism to consider | Mandatory check |
|---|---|---|
| Multiple threads incrementing an in-memory counter on one Java object | `synchronized`, `ReentrantLock`, or `AtomicInteger` depending on operation | Do the threads actually share the same state/object? |
| Two requests from multiple instances concurrently deducting inventory | Atomic `UPDATE` with stock condition + DB constraints | Driver, engine, transaction, and updated row count |
| Reading data then deciding to update multiple fields on the same row | `SELECT ... FOR UPDATE` or optimistic locking | SQL dialect, isolation, and conflict-handling strategy |
| Creating an order and deducting stock in one database | JDBC transaction on the same `Connection` | `setAutoCommit(false)`, `commit/rollback`, same connection |
| Preventing two reservations with the same unique code | `PRIMARY KEY` / `UNIQUE` in the DB | Uniqueness constraint matches the exact business key |
| Multiple JVMs coordinating a background job | Coordination mechanism/distributed lock, potentially paired with DB state | Lease, lock expiration, fencing, and idempotency |
| Multiple independent data sources requiring simultaneous confirmation | XA/JTA if supported, or compensating/outbox architecture as needed | Cannot be solved with a JVM lock or a single `Connection.commit()` alone |

## 14. Self-Check Questions

**1. Why can `synchronized` still let two people buy the last item?**

Because each application instance has its own monitor, and actors outside the JVM are not coordinated by that monitor. The rule "sell only while in stock" must be enforced in the DB via conditional updates/constraints and appropriate transactions.

**2. Do two `Connection` instances from the same `DataSource` share a transaction?**

Not automatically. Each connection manages its own local transaction; the DBMS still coordinates write conflicts via the engine's locks/isolation rules.

**3. How are `SELECT ... FOR UPDATE` and `synchronized` similar, and how do they differ?**

Both can make concurrent actors wait. However, `FOR UPDATE` applies to data and transactions managed by the DBMS, including across separate processes; `synchronized` locks a JVM monitor on a specific object. `FOR UPDATE` syntax and behavior depend on the DBMS.

**4. Is `UPDATE ... WHERE version = ?` a JVM lock or a DB lock?**

It is an optimistic concurrency control mechanism executed in the DB. The DBMS determines which update satisfies the version condition; the application uses the affected row count to detect concurrent modifications.

**5. Is it always necessary to choose `SERIALIZABLE` to guarantee every update is correct?**

No single isolation level fits every workload. Identify the invariant to protect, use atomic SQL/constraints appropriately, and evaluate isolation per DBMS; higher levels can increase waiting, conflicts, or retries.

**6. If an `UPDATE` statement succeeded and then `commit()` reports a network error, what should you do?**

Do not assume the transaction did not commit. The outcome may be undetermined; reconcile by business ID/idempotency before repeating any side-effecting operation.

## Key Takeaway

**JVM locks** prevent threads sharing a Java object/monitor from concurrently entering a protected code section. **DB locks, isolation, and transactions** ensure database data is accessed and updated according to DBMS guarantees, effective across multiple connections and multiple processes. In JDBC, prefer data constraints, parameterized SQL with atomic conditions, `PreparedStatement`, and `Connection.commit()/rollback()` for durable data rules; use `synchronized` or `ReentrantLock` only when genuinely protecting internal JVM state.
