# Reproducing Lost Updates and Applying Version Control in JDBC

In the **Integrated Practice** chapter, we combine `Connection`, `DataSource`, `PreparedStatement`, `ResultSet`, transactions, isolation levels, conditional updates, and integration testing to solve a common concurrency bug: **lost update**.

Suppose a warehouse has **10 items** in stock. Staff member A reserves 2 items and staff member B reserves 3 items almost simultaneously. The correct remaining quantity is **5**. If both read quantity 10, A writes 8 and B writes 7 based on the stale read, the database can end up storing **7**. The warehouse has forgotten A's reservation, even though both `UPDATE` statements may have returned an affected row count of 1 and committed successfully.

This is not SQL injection or a syntax bug. It typically stems from a **read → compute in Java → overwrite value** workflow that never checks whether the row changed between those steps.

This hands-on lab shows how to:

- **Reproduce in a controlled way** a lost update using two `Connection`s in a JDBC application.
- Distinguish a technically successful transaction from a valid **business postcondition**.
- Add **optimistic locking** via a `version` column and `WHERE version = ?`.
- Handle `executeUpdate() == 0` as a conflict rather than dropping the check.
- Re-read the fresh state, recompute, and retry in a **new transaction** with explicit bounds.
- Compare this approach with atomic arithmetic `UPDATE`s, `SELECT ... FOR UPDATE`, and transaction isolation.
- Test against a real DBMS/driver, managing rollbacks, connection pools, and ambiguous commit outcomes.

## 1. Objectives and completion criteria

After this lesson, you should be able to run both scenarios yourself on a test database:

| Scenario | Both tasks read | Task A | Task B | Expected result |
| --- | --- | --- | --- | --- |
| **Without version control** | `quantity=10` | Subtracts 2, writes `8` | Subtracts 3, writes `7` from stale read | Bug observed: ends at `7` instead of `5` |
| **With version control** | `quantity=10, version=0` | Subtracts 2, writes `8, version=1` | Tries to write `7` with `version=0`, rejected | No silent overwrite; B re-reads `8` and writes `5, version=2` |

**Lab success conditions:**

1. Pinpoint the exact `UPDATE` statement causing the lost update and explain why.
2. Demonstrate that the bug does not depend on whether IDs are hard to guess.
3. Observe affected row count `1` on the success path and `0` on the conflict path.
4. Never commit secondary business changes when the primary update fails.
5. On retry, **re-read and recompute** from the latest state rather than repeating old values.
6. Verify final row count, quantity, and `version` with a query from a fresh connection.
7. Run only on a test database; **never intentionally create races on production data**.

## 2. Preparing the table and sample data

The example uses fairly standard SQL compatible with PostgreSQL, H2, and several other relational DBMSs. Isolation and locking specifics must be verified on the target engine.

~~~sql
CREATE TABLE inventory_items (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(80) NOT NULL UNIQUE,
    available_quantity INTEGER NOT NULL
        CHECK (available_quantity >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

INSERT INTO inventory_items (
    id, sku, available_quantity, version
)
VALUES (1001, 'SKU-KEYBOARD', 10, 0);
~~~

**Column meanings:**

| Column | Role |
| --- | --- |
| `id` | Primary key identifying the row being updated |
| `sku` | Unique business product code |
| `available_quantity` | Quantity still available to reserve |
| `version` | Logical row version, incremented whenever data changes under optimistic locking rules |

`CHECK (available_quantity >= 0)` prevents storing negative quantities, yet **does not detect lost updates**: both 8 and 7 are non-negative. Likewise, `PRIMARY KEY` and `UNIQUE` do not stop two `UPDATE`s from overwriting the same existing row.

The lab uses **integer `INTEGER` for quantities** because items are counted in whole units. If your domain involves decimals, weights, or money, choose `DECIMAL` and `BigDecimal` with explicit scale/rounding policies.

### Baseline reset for re-running the lab

On the test database, reset the row with:

~~~sql
UPDATE inventory_items
SET available_quantity = 10,
    version = 0
WHERE id = 1001;
~~~

Do not run this reset concurrently with other tests. In CI, isolate each test with its own database/schema or fixture key so two tests never write to the same ID concurrently.

## 3. Timeline analysis of a lost update

Both tasks A and B want to **reduce the quantity**, computing the new value from an earlier read.

~~~mermaid
sequenceDiagram
    participant A as Connection A
    participant DB as Database
    participant B as Connection B
    A->>DB: SELECT quantity → 10
    B->>DB: SELECT quantity → 10
    Note over A: Computes 10 - 2 = 8
    Note over B: Computes 10 - 3 = 7
    A->>DB: UPDATE SET quantity = 8
    A->>DB: COMMIT
    B->>DB: UPDATE SET quantity = 7
    B->>DB: COMMIT
    Note over DB: Ends at 7, should be 5
~~~

The problematic query:

~~~sql
UPDATE inventory_items
SET available_quantity = ?
WHERE id = ?;
~~~

Because `WHERE` only filters by `id`, B's `UPDATE` **never checks** whether the row was modified by A after B read it.

Notice that B can execute its update **after A has already committed**, so the two writes do not necessarily collide on concurrent row locks. The lost update here comes from **stale values held in the Java application**.

### Why isn't `autoCommit=false` enough?

A transaction groups multiple SQL statements to commit or roll back as a unit, yet simply enabling:

~~~java
conn.setAutoCommit(false);
~~~

**does not mean the transaction automatically reconciles calculations made from stale reads**. The DBMS's isolation/locking model, SQL formulation, and read–write structure still determine whether updates can be lost.

In some DBMSs or higher isolation levels, one of the transactions may block or error instead of producing a lost update. That is why you must **record the DBMS and isolation level in tests**; never claim every engine reproduces the exact same schedule identically.

## 4. Deterministic reproduction using two `Connection`s

You do not need two threads to demonstrate a lost update. You can open **two independent connections**, have both read the initial quantity, and control the write order from Java. This is far more deterministic than tests relying on `Thread.sleep()`.

The example runs against PostgreSQL at `READ_COMMITTED`, where two separate `SELECT`s and two sequential `UPDATE`s clearly illustrate the behavior below.

### 4.1. Unsafe Java read-and-write class

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class LostUpdateDemo {
    private LostUpdateDemo() {}

    static int readQuantity(Connection conn, long id)
            throws SQLException {
        String sql = """
            SELECT available_quantity
            FROM inventory_items
            WHERE id = ?
            """;

        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setLong(1, id);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("Item not found: " + id);
                }
                return rs.getInt("available_quantity");
            }
        }
    }

    static int writeQuantityWithoutVersion(
            Connection conn, long id, int newQuantity
    ) throws SQLException {
        String sql = """
            UPDATE inventory_items
            SET available_quantity = ?
            WHERE id = ?
            """;

        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setInt(1, newQuantity);
            ps.setLong(2, id);
            return ps.executeUpdate();
        }
    }

    public static void reproduce(DataSource ds)
            throws SQLException {

        final long id = 1001L;

        // Pool must allow at least two simultaneous connections.
        try (Connection a = ds.getConnection();
             Connection b = ds.getConnection()) {

            a.setTransactionIsolation(
                Connection.TRANSACTION_READ_COMMITTED);
            b.setTransactionIsolation(
                Connection.TRANSACTION_READ_COMMITTED);

            a.setAutoCommit(false);
            b.setAutoCommit(false);

            boolean aEnded = false;
            boolean bEnded = false;

            try {
                // Both read quantity 10 before any UPDATE.
                int seenByA = readQuantity(a, id);
                int seenByB = readQuantity(b, id);

                int desiredByA = seenByA - 2;
                int desiredByB = seenByB - 3;

                // Let A write and commit first to avoid lock wait.
                int changedA = writeQuantityWithoutVersion(
                    a, id, desiredByA);
                if (changedA != 1) {
                    throw new SQLException("A did not update exactly one row");
                }

                a.commit();
                aEnded = true;

                // B writes using the quantity computed from stale value 10.
                int changedB = writeQuantityWithoutVersion(
                    b, id, desiredByB);
                if (changedB != 1) {
                    throw new SQLException("B did not update exactly one row");
                }

                b.commit();
                bEnded = true;

                System.out.println(
                    "A read " + seenByA + ", wrote " + desiredByA);
                System.out.println(
                    "B read " + seenByB + ", wrote " + desiredByB);
            } finally {
                if (!aEnded) {
                    try { a.rollback(); }
                    catch (SQLException cleanup) {
                        System.err.println(
                            "Failed to roll back A: " + cleanup);
                    }
                }
                if (!bEnded) {
                    try { b.rollback(); }
                    catch (SQLException cleanup) {
                        System.err.println(
                            "Failed to roll back B: " + cleanup);
                    }
                }
            }
        }

        try (Connection verify = ds.getConnection()) {
            int actual = readQuantity(verify, id);
            System.out.println("DB result: " + actual);
            System.out.println("Expected business answer: " + (10 - 2 - 3));
        }
    }
}
~~~

**Input state:** before calling `LostUpdateDemo.reproduce(ds)`, reset `id=1001` to `available_quantity=10, version=0`. On a matching DBMS/isolation level, you will observe:

~~~text
A read 10, wrote 8
B read 10, wrote 7
DB result: 7
Expected business answer: 5
~~~

This is an **illustrative snippet**, not a production transaction library. It intentionally executes flawed write logic to expose the bug. In production, handle cleanup errors thoroughly, restore connection state before returning to the pool, and avoid printing sensitive details to `System.err`.

### 4.2. Why not call `getConnection()` twice expecting one transaction?

`DataSource.getConnection()` can issue two distinct connections; each has its own `autoCommit`, isolation level, transaction, and session state. No local JDBC transaction automatically spans two independent connections.

The diagram here does not put A and B in the **same transaction**. They are two competing transactions updating the **same record**.

If using HikariCP or another connection pool, ensure the pool can supply at least two connections for this test. If `maximumPoolSize=1`, acquiring connection B will block and hang/time out before the test even begins.

### 4.3. Why doesn't `READ_COMMITTED` save you?

In PostgreSQL, `READ COMMITTED` gives each SQL statement a snapshot as of the start of that statement. Yet application B already **stored 10 in a Java variable** and executed:

~~~sql
UPDATE inventory_items
SET available_quantity = 7
WHERE id = 1001;
~~~

This statement never asks the DBMS to verify that “the original value is still 10.” The DBMS executes the valid `UPDATE` and commits 7.

If B had written `SET available_quantity = available_quantity - 3` instead of the constant 7, both semantics and locking would differ (see Section 10). That is the **difference between updating from a stale client-computed value and arithmetic updates against the current DB value**.

## 5. Version control: the optimistic locking mechanism

**Optimistic locking** does not hold a database lock from read time until the user decides to write. Instead, each row carries a **`version`** representing the observed state.

Workflow:

1. Read `available_quantity` and `version` from the same row.
2. Compute the new result per business rules.
3. Run a conditional `UPDATE`: `WHERE id = ? AND version = ?`.
4. When the write succeeds, increment the version via `version = version + 1`.
5. Inspect `executeUpdate()`:
   - `1`: the row was still at the observed version and has been updated.
   - `0`: the row was deleted, its version changed, or another guard condition no longer holds.
6. If `0`, **never commit business side effects as if it succeeded**. Roll back, reload, or report a conflict.

Core SQL:

~~~sql
UPDATE inventory_items
SET available_quantity = ?,
    version = version + 1
WHERE id = ?
  AND version = ?;
~~~

Two independent conditions:

- `id = ?`: selects the right row.
- `version = ?`: writes only if the source state **has not changed since the read**.

`version = version + 1` is computed by the DBMS inside the UPDATE; the application should not write a predicted new version as a **hardcoded constant from old data** without a check predicate.

### Behavior after adding version

~~~mermaid
sequenceDiagram
    participant A as Connection A
    participant DB as Database
    participant B as Connection B
    A->>DB: SELECT quantity,version → 10,0
    B->>DB: SELECT quantity,version → 10,0
    A->>DB: UPDATE quantity=8, version=version+1 WHERE version=0
    DB-->>A: updateCount=1
    A->>DB: COMMIT
    B->>DB: UPDATE quantity=7, version=version+1 WHERE version=0
    DB-->>B: updateCount=0
    B->>DB: ROLLBACK
    B->>DB: SELECT quantity,version → 8,1
    B->>DB: UPDATE quantity=5, version=version+1 WHERE version=1
    DB-->>B: updateCount=1
    B->>DB: COMMIT
    Note over DB: Correct: quantity=5, version=2
~~~

**Crucial distinction:** It is not that the database “magically knows both users wanted to subtract.” It simply **stops a writer holding stale data from silently overwriting**. The application itself must refresh data and recompute per business rules.

## 6. Building a JDBC repository with version-checked updates

Use a `record` to pair the read data with its version:

~~~java
record InventorySnapshot(
    long id, int availableQuantity, long version
) {}
~~~

The repository reads the required fields and performs the conditional update:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;

public final class InventoryRepository {
    public Optional<InventorySnapshot> find(
            Connection conn, long id
    ) throws SQLException {
        String sql = """
            SELECT id, available_quantity, version
            FROM inventory_items
            WHERE id = ?
            """;

        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setLong(1, id);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    return Optional.empty();
                }
                return Optional.of(new InventorySnapshot(
                    rs.getLong("id"),
                    rs.getInt("available_quantity"),
                    rs.getLong("version")
                ));
            }
        }
    }

    /**
     * Returns 1 on success, 0 if version no longer matches.
     */
    public int updateIfCurrent(
            Connection conn,
            InventorySnapshot expected,
            int newQuantity
    ) throws SQLException {
        if (newQuantity < 0) {
            throw new IllegalArgumentException(
                "New quantity cannot be negative");
        }

        String sql = """
            UPDATE inventory_items
            SET available_quantity = ?,
                version = version + 1
            WHERE id = ?
              AND version = ?
            """;

        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setInt(1, newQuantity);
            ps.setLong(2, expected.id());
            ps.setLong(3, expected.version());

            return ps.executeUpdate();
        }
    }
}
~~~

In this lesson, `InventorySnapshot` is declared in the same package so `InventoryRepository` can reference it directly.

**Method contracts:**

- It never calls `commit()` or `rollback()` itself; the transaction owner decides.
- It never automatically retries on conflict; the caller decides based on business rules.
- It must not treat a client-supplied `version` as blindly trustworthy if the client can forge requests. On external inputs, enforce access rights, tenant scope, and update rules.
- It depends on **every write path** incrementing `version` on meaningful edits. If another job updates `available_quantity` without incrementing version, conflicts can go undetected.
- On rows with many fields, agree on which fields bump the version. A row-wide version causes conflicts even when two writers edit independent fields.

### Why must we check `updateCount`?

An `UPDATE` returning `0` does not necessarily throw `SQLException`. JDBC merely reports that zero rows matched the query predicate.

If code says:

~~~java
ps.executeUpdate();
conn.commit();
return "SUCCESS";
~~~

then on a version mismatch the app **falsely reports success** despite writing nothing. Checking `executeUpdate() == 1` is therefore part of the business contract.

Since `id` is the primary key, this query can affect at most one row under a valid schema. If `executeUpdate() > 1` on a unique-keyed table, treat it as a schema/query anomaly, never success.

## 7. Reproducing the same schedule with optimistic locking

We reuse two connections as before, replacing the unsafe write with `InventoryRepository.updateIfCurrent(...)`:

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;

public final class VersionCheckDemo {
    private VersionCheckDemo() {}

    public static void run(DataSource ds)
            throws SQLException {

        InventoryRepository repo = new InventoryRepository();
        long id = 1001L;

        try (Connection a = ds.getConnection();
             Connection b = ds.getConnection()) {

            a.setTransactionIsolation(
                Connection.TRANSACTION_READ_COMMITTED);
            b.setTransactionIsolation(
                Connection.TRANSACTION_READ_COMMITTED);
            a.setAutoCommit(false);
            b.setAutoCommit(false);

            try {
                InventorySnapshot initialA = repo.find(a, id)
                    .orElseThrow(() ->
                        new SQLException("A did not find row"));

                InventorySnapshot initialB = repo.find(b, id)
                    .orElseThrow(() ->
                        new SQLException("B did not find row"));

                // Both snapshots have quantity=10, version=0.
                int aCount = repo.updateIfCurrent(
                    a, initialA,
                    initialA.availableQuantity() - 2
                );

                if (aCount != 1) {
                    throw new SQLException(
                        "Unexpected conflict for A");
                }
                a.commit();

                // B still uses stale snapshot quantity=10, version=0.
                int bCount = repo.updateIfCurrent(
                    b, initialB,
                    initialB.availableQuantity() - 3
                );

                if (bCount != 0) {
                    throw new SQLException(
                        "Scenario expected B to conflict");
                }

                // Do not keep a failed transaction around to patch it.
                b.rollback();

                // After rollback, READ_COMMITTED allows a new
                // SELECT to see A's committed update.
                InventorySnapshot fresh = repo.find(b, id)
                    .orElseThrow(() ->
                        new SQLException("Row was deleted"));

                int retryCount = repo.updateIfCurrent(
                    b, fresh,
                    fresh.availableQuantity() - 3
                );

                if (retryCount != 1) {
                    throw new SQLException(
                        "B conflicted again");
                }

                b.commit();

            } catch (SQLException | RuntimeException error) {
                try { a.rollback(); }
                catch (SQLException cleanup) {
                    error.addSuppressed(cleanup);
                }
                try { b.rollback(); }
                catch (SQLException cleanup) {
                    error.addSuppressed(cleanup);
                }
                throw error;
            }
        }

        try (Connection verify = ds.getConnection()) {
            InventorySnapshot finalState =
                repo.find(verify, id).orElseThrow();

            System.out.printf(
                "quantity=%d, version=%d%n",
                finalState.availableQuantity(),
                finalState.version()
            );
        }
    }
}
~~~

Run after resetting the row to quantity 10 and version 0. Assuming no third writer touches `id=1001`, expected output:

~~~text
quantity=5, version=2
~~~

**Why B does not lose an update:**

- B reads `version=0` before A writes.
- A increments version to `1` and commits.
- B's SQL demands `WHERE version = 0`, matches nothing, and returns `0`.
- B rolls back, re-reads quantity `8` and version `1`, computes `8 - 3 = 5`, and writes with `WHERE version = 1`.
- Both operations are applied **once each** in the simulated schedule.

**Limitations:** Demo code can be affected if a third writer touches `id=1001`, if the driver ignores the requested isolation level, or if the DBMS has different transaction semantics. Rollback/cleanup paths after `commit()` errors must be designed more carefully in production, because **commit outcome can be unknown on network loss**. We address this in Section 12.

## 8. Handling conflicts properly in a real service

In real systems, “re-read and retry” is not always permissible:

- If a user wants to **decrement inventory by 3 units** with no external side effects yet, recomputing on fresh state is safe.
- If a user typed an **exact sale price of 120,000** based on an old price list, silently overwriting the newer version may be wrong; ask the user to review.
- If you already sent an email, called a payment gateway, or emitted an external message, retrying the whole operation can duplicate side effects.

Therefore, a sound service defines:

1. Which errors are **optimistic conflicts**, distinct from network, constraint, or deadlock `SQLException`s.
2. Whether automatic retries are allowed.
3. Maximum retry attempts.
4. Which data and business rules must be re-read.
5. Whether retries are idempotent if commit outcome becomes ambiguous.

### Defining a business result

~~~java
enum ReservationStatus {
    RESERVED,
    NOT_FOUND,
    INSUFFICIENT_STOCK,
    CONFLICT
}
~~~

Avoid returning a generic `true/false` for every outcome. `NOT_FOUND`, `INSUFFICIENT_STOCK`, and `CONFLICT` mean different things; the API can map them to distinct status codes and messages without leaking unauthorized data.

## 9. Complete service example: bounded retries with a fresh transaction per attempt

The example below orchestrates inventory reservation via `DataSource`. Each attempt uses its **own connection and transaction**. Any re-read sees fresh data rather than an old snapshot.

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;
import java.util.Objects;

public final class InventoryReservationService {
    private static final int MAX_ATTEMPTS = 3;

    private final DataSource dataSource;
    private final InventoryRepository repository;

    public InventoryReservationService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
        this.repository = new InventoryRepository();
    }

    public ReservationStatus reserve(
            long itemId, int requestedUnits
    ) throws SQLException {

        if (itemId <= 0 || requestedUnits <= 0) {
            throw new IllegalArgumentException(
                "itemId and requestedUnits must be positive");
        }

        for (int attempt = 1;
             attempt <= MAX_ATTEMPTS;
             attempt++) {

            try (Connection conn = dataSource.getConnection()) {
                // Before the transaction begins executing SQL.
                conn.setTransactionIsolation(
                    Connection.TRANSACTION_READ_COMMITTED);
                conn.setAutoCommit(false);

                try {
                    var maybe = repository.find(conn, itemId);

                    if (maybe.isEmpty()) {
                        conn.rollback();
                        return ReservationStatus.NOT_FOUND;
                    }

                    InventorySnapshot current = maybe.get();

                    if (current.availableQuantity() < requestedUnits) {
                        conn.rollback();
                        return ReservationStatus.INSUFFICIENT_STOCK;
                    }

                    int nextQuantity =
                        current.availableQuantity() - requestedUnits;

                    int updated = repository.updateIfCurrent(
                        conn, current, nextQuantity
                    );

                    if (updated == 1) {
                        conn.commit();
                        return ReservationStatus.RESERVED;
                    }

                    if (updated != 0) {
                        throw new SQLException(
                            "UPDATE affected more rows than expected");
                    }

                    // Optimistic conflict: discard this attempt.
                    conn.rollback();

                } catch (SQLException | RuntimeException failure) {
                    try {
                        conn.rollback();
                    } catch (SQLException rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                    // Do not blindly retry SQL or commit failures.
                    throw failure;
                }
            }

            // Reached only when UPDATE returned 0 and rollback succeeded.
            // Next attempt acquires a fresh connection/transaction.
        }

        return ReservationStatus.CONFLICT;
    }
}
~~~

**Notable design details:**

- `MAX_ATTEMPTS=3` is an illustrative bound. Production can add brief jittered backoff and respect deadlines/cancellation—never retry forever.
- Only **`updated==0`** counts as a retryable optimistic conflict here. SQL exceptions from commits or networks are never lumped into it.
- If `rollback()` fails on the conflict path, the method throws; it **never retries on untrusted state**.
- `try-with-resources` closes/returns the connection to the pool. On failed rollbacks or disconnects, the pool must evict broken connections with proper monitoring.
- `setTransactionIsolation(...)` may not be supported by every driver. When using a transaction manager (such as Spring), manage boundaries in the service layer rather than manipulating connection settings inside the repository.
- Returning `INSUFFICIENT_STOCK` only reflects the **newly read snapshot**. Another writer could restock immediately afterward; it is accurate at check time, not an eternal truth.
- In multi-tenant systems, repository SQL must also filter by `tenant_id`/`owner_id`. Version checks never replace authorization checks.

### Keep external side effects out of the retry loop

Wrong:

~~~java
for (...) {
    sendConfirmationEmail();
    reserveStockWithRetry();
}
~~~

If attempt 1 conflicts, an email has already been sent even though the transaction rolled back; attempt 2 sends another.

Better: confirm the transaction **clearly succeeded** before triggering idempotent side effects. When events/messages must not be lost between commit and dispatch, consider a **transactional outbox** or similar pattern instead of firing them directly mid-transaction.

## 10. When to use an atomic arithmetic SQL update instead of version?

For simple requirements like “decrement stock by `n` units if sufficient stock remains,” let the DBMS compute directly against the current value:

~~~sql
UPDATE inventory_items
SET available_quantity = available_quantity - ?,
    version = version + 1
WHERE id = ?
  AND available_quantity >= ?;
~~~

JDBC:

~~~java
static boolean reserveAtomically(
        Connection conn, long itemId, int units
) throws SQLException {
    if (units <= 0) {
        throw new IllegalArgumentException(
            "units must be positive");
    }

    String sql = """
        UPDATE inventory_items
        SET available_quantity = available_quantity - ?,
            version = version + 1
        WHERE id = ?
          AND available_quantity >= ?
        """;

    try (PreparedStatement ps = conn.prepareStatement(sql)) {
        ps.setInt(1, units);
        ps.setLong(2, itemId);
        ps.setInt(3, units);
        return ps.executeUpdate() == 1;
    }
}
~~~

**How this differs from the lost-update scenario:**

- Java **does not supply a value computed from a stale snapshot**.
- The DBMS evaluates `available_quantity - ?` on the row actually matched by the UPDATE, governed by its locking and isolation rules.
- `available_quantity >= ?` rejects insufficient inventory atomically.
- Two valid UPDATEs on a DBMS with proper row locking/transactions typically subtract 2 and 3 sequentially rather than overwriting with 8 and 7.

Even so, test concurrent behavior on your target DBMS. Under stricter isolation levels, a transaction may receive a serialization failure or deadlock and require retrying from the beginning.

**Atomic UPDATEs do not replace optimistic locking for every business flow.** If the new quantity depends on multiple tables, pricing rules, or configuration values read earlier, updating one column arithmetically does not prove those preconditions still hold.

### Comparing the three solutions

| Solution | How lost updates are prevented | Best fit | Limitations |
| --- | --- | --- | --- |
| **Version-based optimistic locking** | `UPDATE ... WHERE id=? AND version=?`; rejects stale data | User forms, read–edit–write flows, multi-field edits | Requires checking `updateCount`, handling conflicts, and bumping version on all writes |
| **Atomic SQL update** | DBMS computes on current value inside one SQL statement | Increment/decrement quantities, counters, row-local conditions | Does not automatically enforce cross-table rules or external side effects |
| **Pessimistic locking** | Locks row before read–compute–write | Short transactions, high contention, deliberate serialization | Lock waits, deadlocks, timeouts; SQL/semantics differ across DBMSs |

No single option wins everywhere. Choose based on **transaction duration, business rules, contention level, and DBMS capabilities**.

## 11. Pessimistic locking: `SELECT ... FOR UPDATE`

Another option is reading the row inside a transaction with an appropriate write lock:

~~~sql
SELECT id, available_quantity, version
FROM inventory_items
WHERE id = ?
FOR UPDATE;
~~~

In PostgreSQL and MySQL/InnoDB, `FOR UPDATE` typically acquires a row lock preventing other transactions from updating that row concurrently, though exact behavior depends on the DBMS and isolation level.

Flow:

1. Transaction A runs `SELECT ... FOR UPDATE` on `id=1001` and gets quantity 10.
2. Transaction B also runs `SELECT ... FOR UPDATE` on that row and typically blocks.
3. A computes 8, runs UPDATE, and commits.
4. B proceeds after acquiring the lock, reads the fresh state 8, computes 5, runs UPDATE, and commits.

Points to watch:

- Keep the **same connection and transaction** from the locking SELECT through the UPDATE.
- With `autoCommit=true`, locks may be released as soon as the statement/transaction finishes; never treat it as a lock spanning multiple requests.
- Never keep a transaction open while waiting on user think-time or slow external APIs lasting seconds or minutes.
- Deadlocks and lock timeouts can occur; handle them with bounded retries.
- `SELECT ... FOR UPDATE` is not identical syntax across all DBMSs; SQL Server has its own locking hints, and SQLite has different write/transaction locking.

**Do not use database locks to guard an edit screen left open for hours.** Optimistic locking fits long-lived edit workflows far better.

## 12. Transaction isolation, MVCC, and unknown commit outcomes

Common JDBC isolation levels:

~~~java
Connection.TRANSACTION_READ_COMMITTED
Connection.TRANSACTION_REPEATABLE_READ
Connection.TRANSACTION_SERIALIZABLE
~~~

JDBC defines the constants, yet **DBMSs implement concurrency control differently**. For example:

- PostgreSQL `READ COMMITTED` can exhibit lost updates when Java writes a stale value as shown earlier.
- PostgreSQL `REPEATABLE READ`/`SERIALIZABLE` can reject conflicting write transactions with serialization errors; retry the **entire transaction**, not just the UPDATE.
- MySQL/InnoDB differs from PostgreSQL in locking, consistent reads, and retry semantics; never assume identical isolation names yield identical outcomes.
- Embedded DBs like H2 can exhibit different lock schedules and error behaviors than production engines.

### What does a version check protect?

`WHERE version = ?` protects writes to a single row **when all writers cooperate by incrementing version**. It does not automatically protect against:

- Another transaction updating a related table without touching this row's version.
- Multi-row aggregate invariants (write skew).
- A transaction that committed whose confirmation never reached the client.
- Whether an external non-DB service succeeded.
- Caller tenant/owner authorization.

### `commit()` throws a network error: what should you do?

Suppose an `UPDATE` succeeded and code calls `conn.commit()`, yet the socket drops before Java receives the reply.

The DBMS **may have committed** or **may not have committed**. From the exception alone, the application cannot always tell.

**Never automatically retry the entire write as if rollback were guaranteed.** For inventory reservation, blind retries can subtract stock a second time.

You need:

1. A unique request identifier, e.g., `reservation_id` / idempotency key.
2. A DB record/constraint recording the request's execution outcome.
3. On an unknown commit outcome, query from a healthy connection by idempotency key and inspect postconditions.
4. Retry only once verified safe, or route to business reconciliation.

**Version differs from idempotency:** version prevents overwriting a newer state with stale data, whereas idempotency prevents the same request from being applied multiple times across retries/network failures.

## 13. Adding idempotency to stock reservation

A production design can record the operation key **in the same transaction as the inventory update**:

~~~sql
CREATE TABLE stock_reservations (
    reservation_id VARCHAR(100) PRIMARY KEY,
    item_id BIGINT NOT NULL,
    units INTEGER NOT NULL CHECK (units > 0),
    status VARCHAR(20) NOT NULL
);
~~~

Transaction flow:

~~~mermaid
flowchart TD
    A["Receive unique reservation_id"] --> B{"ID already exists?"}
    B -- "Yes" --> C["Verify payload/prior outcome and return idempotent result"]
    B -- "No" --> D["BEGIN transaction"]
    D --> E["Insert reservation_id with UNIQUE constraint"]
    E --> F["Debit stock with version or atomic SQL"]
    F --> G{"Succeeded?"}
    G -- "No" --> H["ROLLBACK / report conflict"]
    G -- "Yes" --> I["COMMIT together with reservation"]
    I --> J{"Commit reply clear?"}
    J -- "Yes" --> K["Return result"]
    J -- "No" --> L["Reconcile reservation_id in DB"]
~~~

When two requests share `reservation_id`, the unique constraint blocks duplicate application; conflict handling must match the DBMS and isolation level. Never rely purely on `SELECT` before `INSERT`, as there is a race between checking and writing.

In a transactional DB, inserting the reservation record and debiting stock must share the **same transaction**. If you also call a payment gateway or publish events externally, use a dedicated pattern (like outbox) to keep the whole workflow consistent.

## 14. Reproducing tests with JUnit 5

Never trust a concurrency test merely because it loops 100 times and “occasionally” triggers a bug. A solid test **deterministically controls observation and write order**.

Here, we can interleave two transactions sequentially:

### 14.1. Testing the unsafe path

Steps:

1. Reset `inventory_items(1001)` to `quantity=10, version=0`.
2. Acquire two connections and set `READ_COMMITTED`.
3. Both run `SELECT` and see 10.
4. A updates to 8 and commits.
5. B updates to 7 from its stale read and commits.
6. A fresh connection verifies the final value is 7, whereas **business correctness requires 5**.

Line 6 is not a desired production behavior; it is **proof of the bug** when version checks are absent. Keep such tests only in demonstration/training suites—never run the unversioned algorithm in production.

### 14.2. Testing the version-controlled path

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;
import org.junit.jupiter.api.Test;

public final class OptimisticLockContract {
    private final DataSource dataSource;

    public OptimisticLockContract(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @Test
    void staleWriterMustNotOverwriteNewerState()
            throws SQLException {
        resetFixture();

        InventoryRepository repo = new InventoryRepository();

        try (Connection a = dataSource.getConnection();
             Connection b = dataSource.getConnection()) {

            a.setTransactionIsolation(
                Connection.TRANSACTION_READ_COMMITTED);
            b.setTransactionIsolation(
                Connection.TRANSACTION_READ_COMMITTED);
            a.setAutoCommit(false);
            b.setAutoCommit(false);

            try {
                InventorySnapshot oldA = repo.find(a, 1001L)
                    .orElseThrow();
                InventorySnapshot oldB = repo.find(b, 1001L)
                    .orElseThrow();

                assertEquals(10, oldA.availableQuantity());
                assertEquals(0L, oldA.version());
                assertEquals(oldA, oldB);

                assertEquals(1, repo.updateIfCurrent(
                    a, oldA, oldA.availableQuantity() - 2));
                a.commit();

                assertEquals(0, repo.updateIfCurrent(
                    b, oldB, oldB.availableQuantity() - 3));
                b.rollback();

                InventorySnapshot fresh = repo.find(b, 1001L)
                    .orElseThrow();
                assertEquals(8, fresh.availableQuantity());
                assertEquals(1L, fresh.version());

                assertEquals(1, repo.updateIfCurrent(
                    b, fresh, fresh.availableQuantity() - 3));
                b.commit();

            } finally {
                // Clean up incomplete transactions on failure.
                // In real suites, preserve the primary error and suppress rollback errors.
                try { a.rollback(); }
                catch (SQLException ignored) { /* Test cleanup */ }
                try { b.rollback(); }
                catch (SQLException ignored) { /* Test cleanup */ }
            }
        }

        try (Connection verify = dataSource.getConnection()) {
            InventorySnapshot result = new InventoryRepository()
                .find(verify, 1001L).orElseThrow();
            assertEquals(5, result.availableQuantity());
            assertEquals(2L, result.version());
        }
    }

    private void resetFixture() throws SQLException {
        try (Connection conn = dataSource.getConnection();
             PreparedStatement ps = conn.prepareStatement(
                 """
                 UPDATE inventory_items
                 SET available_quantity = 10,
                     version = 0
                 WHERE id = 1001
                 """)) {
            assertEquals(1, ps.executeUpdate());
        }
    }
}
~~~

**Wiring note:** This class is a **test contract taking `DataSource` via constructor**, not a standalone JUnit 5 test unless your test framework resolves constructor parameters. In Spring Boot, use `@SpringBootTest` with `@Autowired` as appropriate; in plain JUnit, use a fixture/factory or custom extension. Do not leave this constructor expecting JUnit to conjure a `DataSource` automatically.

**This test also assumes a dedicated database:** do not run it in parallel with another test resetting `id=1001`. If production runs PostgreSQL, test against real pgJDBC and a PostgreSQL container/instance—not solely H2.

### 14.3. Additional assertions to include

| Case | Postcondition |
| --- | --- |
| Writer A succeeds | `updateCount=1`; quantity=8, version=1 |
| Writer B uses stale version | `updateCount=0`; does not overwrite quantity=8 |
| B reloads and retries | After commit quantity=5, version=2 |
| Row deleted while waiting | `updateCount=0`; retry reports not found |
| Insufficient stock | Never writes negative stock or commits reservation |
| Third concurrent writer | One writer may conflict, no updates lost |
| Two requests share idempotency key | At most one operation applied |
| DB/network error on commit | No blind retry; reconciliation triggered |
| Batch has one conflicting item | Entire batch rolls back if business requires all-or-nothing |
| SQL constraint failure | Rolls back and never reuses an aborted transaction |

A test asserting only that `executeUpdate()` throws an exception **is insufficient**: normal optimistic conflicts are signaled by **`0` updated rows**, not necessarily a SQL exception.

### 14.4. If you want two real threads

Use `CountDownLatch` or `CyclicBarrier` to force A and B to **both finish reading** before either writes. Add another latch to enforce commit order for deterministic testing.

Never use `Thread.sleep(100)` assuming B must have finished its SELECT; OS, JVM, network, and DBMS scheduling offer no such millisecond guarantees.

With two threads, each task must own its own connection. Avoid sharing a `Connection` or `PreparedStatement` across two tasks just to simplify code. Enforce timeouts and cleanup so lock/deadlock tests cannot hang forever.

## 15. Role of batching, transactions, and optimistic locking

If one request reserves multiple items in an order, each row has its own version:

~~~sql
UPDATE inventory_items
SET available_quantity = ?,
    version = version + 1
WHERE id = ?
  AND version = ?;
~~~

A `PreparedStatement.addBatch()`/`executeBatch()` sequence returns update counts. However:

- Drivers may return exact row counts or `Statement.SUCCESS_NO_INFO`.
- If an item has `updateCount=0`, its version may have changed.
- If business requires **all items in the cart or none**, roll back the entire transaction when any item fails.
- Do not treat `SUCCESS_NO_INFO` as proof that exactly one row changed; if exact verification is required, pick an appropriate SQL/API approach or check postconditions.
- Drivers handle batch errors differently; `BatchUpdateException.getUpdateCounts()` is not proof that earlier commands committed.

For a multi-item cart, deadlocks can arise if transactions update items in varying orders. Consider **sorting IDs in a consistent order** before updating, combined with transaction retries on DBMS deadlock/serialization errors.

Never resolve a lost update by calling `setAutoCommit(true)` mid-transaction: toggling auto-commit can alter commit state according to JDBC rules.

## 16. When using Spring `@Transactional`

In Spring JDBC, optimistic locking is still **version-conditioned SQL**; the annotation does not inject that predicate automatically.

Repository example with `JdbcTemplate`:

~~~java
int updated = jdbc.update(
    """
    UPDATE inventory_items
    SET available_quantity = ?,
        version = version + 1
    WHERE id = ? AND version = ?
    """,
    nextQuantity, itemId, expectedVersion
);

if (updated != 1) {
    throw new OptimisticConflictException(
        "Item changed concurrently; reload required"
    );
}
~~~

`OptimisticConflictException` is a project-defined business exception, typically a `RuntimeException` so Spring rolls back by default.

**Warnings:**

- `@Transactional` controls transaction boundaries when calls go through a Spring proxy and `JdbcTemplate` shares the transaction manager's `DataSource`; it does not manage row versions for you.
- Catching and **swallowing** the conflict inside a transactional method may allow earlier steps to commit. Roll back or mark rollback-only per contract.
- Each retry needs a **fresh transaction**. Never continue executing SQL inside a PostgreSQL transaction already marked aborted.
- If using JPA/Hibernate, `@Version` is an ORM feature; this lesson demonstrates **plain JDBC** with explicit `version` predicates.
- Never reuse the same stale entity snapshot across retries.

## 17. Common mistakes and fixes

| Mistake | Consequence | Proper approach |
| --- | --- | --- |
| Reading 10, then writing constant 7 | Overwrites another writer's update | Version check or atomic arithmetic SQL |
| Only setting `autoCommit=false` | Does not detect stale client values | Check version/isolation/locking |
| Relying only on `PRIMARY KEY` | Prevents duplicate rows, not lost updates | `WHERE id=? AND version=?` |
| Updating quantity without bumping version | Other writers miss the modification | Every write path honors the version contract |
| Calling `executeUpdate()` without checking counts | Reports success even when conflict returns 0 | Check exact affected row count |
| Retrying without version after getting 0 rows | Defeats the protection completely | Roll back, reload, resolve conflict |
| Retrying the same stale new value `7` | Still writes from stale data | Re-read and recompute `current - requested` |
| Retrying indefinitely under contention | Amplifies load and tail latency | Bounded retries with backoff/deadline |
| Retrying after an unknown commit error | Can deduct stock twice | Idempotency key and reconciliation |
| Rolling back from another thread mid-query | Races on connection/transaction | Transaction owner handles cleanup |
| Holding a connection while a user edits a form for hours | Exhausts connections and holds locks/snapshots | Optimistic locking with persisted version |
| Using `SELECT FOR UPDATE` unchanged across every DBMS | Syntax and locking semantics vary | Test dialect/DBMS |
| Assuming `READ_COMMITTED` always forbids lost updates | False for read–modify–write patterns | Test real schedules and add version predicate |
| Using `SERIALIZABLE` without handling SQLState retries | Transactions get aborted | Retry entire transaction per policy |
| Testing concurrency only with `Thread.sleep` | Race does not reproduce reliably | Latch/barrier or deterministic two-connection schedule |
| Concluding production behavior from H2 | Engine locking/transactions differ | Test on target DBMS and driver |
| Omitting tenant filter in `UPDATE` | Cross-tenant writes even when version matches | Add tenant/owner predicate |
| Sending emails on each retry attempt | Duplicate side effects despite rolled-back attempts | Outbox/idempotency after commit |

## 18. Self-practice questions and exercises

**Exercise 1.** Two users read quantity=10. A updates to 9, B updates to 8 using `WHERE id=?`. Final value is 8. Were both requests applied?

**Answer hint:** No. Subtracting 1 and 2 should leave 7; B wrote based on stale value 10, losing A's update.

**Exercise 2.** Two writers read `version=5`. A writes with `WHERE version=5` and succeeds. B writes with the same predicate and gets `0` rows. Is that a SQL error?

**Answer hint:** Not necessarily. The `UPDATE` is valid, but the version no longer matches; the app should handle it as an optimistic conflict.

**Exercise 3.** B hits a conflict and immediately runs `UPDATE SET quantity=8 WHERE id=?` without version. Why is this dangerous?

**Answer hint:** It bypasses version control and can overwrite A's latest value. Roll back, reload, recompute, or notify the user.

**Exercise 4.** If all writers use `SET available_quantity=available_quantity-?` with `available_quantity>=?`, when is a prior read unnecessary?

**Answer hint:** For atomic decrements depending only on that row's quantity, a single conditional UPDATE works directly; still verify update counts, transactions, and other business rules.

**Exercise 5.** Only the inventory edit screen increments `version`, while a stock-import job runs `UPDATE available_quantity=...` without incrementing version. Are lost updates still prevented?

**Answer hint:** Not completely. Any writer skipping version bumps breaks the contract, letting other writers miss changes.

**Exercise 6.** After a versioned `UPDATE` returns `1`, `commit()` throws a network error. Should you immediately retry subtracting 3 units?

**Answer hint:** No. Whether commit succeeded is unknown; retrying can subtract twice. Use an idempotency key and reconciliation.

**Exercise 7.** Both connections use `TRANSACTION_READ_COMMITTED`, both read 10 first, A commits 8, then B writes constant 7. Why can a lost update still happen?

**Answer hint:** READ_COMMITTED never checks stale values held in Java variables. B did not include `version` or the prior value in its UPDATE predicate.

**Exercise 8.** Does putting `@Transactional` on a Spring service automatically increment `version` in plain JDBC?

**Answer hint:** No. The application must write the versioned SQL itself; `@Transactional` only coordinates transactions per Spring config.

**Exercise 9.** A user leaves a form open for 30 minutes and clicks Save. Should you hold a row lock for 30 minutes or use a version column?

**Answer hint:** Use optimistic version checking on save; holding transactions or row locks across user think-time causes contention and timeout risks.

**Exercise 10.** A transaction updates 10 items, and item 7 hits a conflict. Under all-or-nothing rules, what should happen?

**Answer hint:** Roll back the entire transaction—do not commit the first 6 items. Then reload the whole cart and retry per policy or report a conflict.

**Exercise 11.** A versioned `UPDATE` returns `0` rows. Is it certain another writer changed the version?

**Answer hint:** No. The row may have been deleted, the ID might be wrong, or another predicate (tenant, owner, business status) failed. Do not rely on a single assumption to leak info or retry forever.

**Exercise 12.** A two-thread test is flaky: only 1 out of 20 runs reproduces a lost update. How do you make it deterministic?

**Answer hint:** Coordinate so both read the same snapshot before A writes, then let B write after A commits; use latches/barriers or two sequentially driven connections. Record DBMS/isolation and verify postconditions from a fresh connection.

## Key takeaways

- **A lost update overwrites newer data with stale data**, typically in read → compute → `UPDATE SET value=? WHERE id=?` flows lacking a state check.
- **Transactions alone do not make every read–modify–write safe.** Isolation, locking, and SQL phrasing vary by DBMS.
- **Optimistic locking puts `version` in the UPDATE predicate** and increments it on write; `updateCount=0` means do not commit as success.
- **Conflicts require rollback, reload, and recomputation in a fresh transaction** when business rules permit; never drop the version check or retry forever.
- **Atomic SQL arithmetic updates** handle simple increments/decrements directly in the DBMS; `SELECT FOR UPDATE` suits short lock-requiring transactions.
- **Version checks do not replace idempotency or authorization.** On unknown commit outcomes, reconcile by request key; in multi-tenant apps, always enforce tenant predicates.
- **Test with two connections and deterministic schedules**, verifying final quantity, version, and rollback against the real target driver and DBMS.
