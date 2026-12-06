# Reading and Writing Back Values Without Concurrency Control

A ticketing application has 10 seats left. Two booking requests arrive almost simultaneously. Both read `available_seats = 10`, each subtracts 1, and each writes back `9`. The system accepted **two tickets**, yet the seat count dropped by only **one**. There is no SQL syntax error, not necessarily any exception, and both APIs may return HTTP 200. That is a dangerous persistence design pitfall: **reading state, computing a result in the application, and writing it back without protecting concurrent modifications**.

The issue is not limited to subtraction: updating balances, loyalty points, inventory, order statuses, quotas, appointments, usage counts, or counters can all suffer the same flaw. When it happens, sequential tests still pass, logs even report "UPDATE succeeded", yet the business invariant is broken.

This lesson belongs to the **Design Pitfalls** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, where Java developers study durable data storage from schemas, transactions, isolation, and concurrency control to tuning and recovery. It explains why **read–modify–write** operations require an explicit concurrency protocol, compares **atomic updates**, **optimistic locking**, **pessimistic locking**, and **transaction isolation**, and provides Java/JDBC/JPA examples, reproducible race tests, and a decision checklist.

**Key takeaway:** Never assume "wrapped in a transaction", "UPDATE returned 1 row", or "the app runs a single instance" guarantees data safety. What must be proven is that **no two requests can confirm success based on the same stale state while losing or overwriting each other's changes**.

## 1. What Is Read–Modify–Write and Why Is It Error-Prone?

Pattern:

~~~text
oldValue = readFromDatabase(id)
newValue = calculate(oldValue, request)
writeToDatabase(id, newValue)
return success
~~~

In Java/JDBC, it often looks like:

~~~java
int available = inventoryRepository.findAvailable(productId);
if (available <= 0) {
    throw new SoldOutException();
}
inventoryRepository.saveAvailable(productId, available - 1);
~~~

In a **single-threaded sequential** run, everything makes sense. However, reading, computing, and writing do not become atomic simply because three lines sit consecutively in source code. The JVM can context-switch threads, another request can run on another pod, and the database processes multiple concurrent transactions.

To design correctly, answer:

1. **Which state** did the request observe?
2. **Which value** must still hold true at write time?
3. Does the database **verify that value during the write**?
4. If state changed, **how does the request know it failed**?
5. Does the application **retry/recompute** or reject per the business contract?

Without clear answers, assigning `SET available = 9 WHERE product_id = 42` can overwrite a valid update committed after the read.

## 2. Execution Schedule Causing Lost Update

Suppose `inventory(product_id=42, available=10)`. Two transactions A and B order the same product:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant DB as PostgreSQL
    participant B as Request B
    A->>DB: SELECT available (42)
    DB-->>A: 10
    B->>DB: SELECT available (42)
    DB-->>B: 10
    A->>DB: UPDATE SET available=9 WHERE id=42
    DB-->>A: 1 row
    A->>DB: COMMIT
    B->>DB: UPDATE SET available=9 WHERE id=42
    DB-->>B: 1 row
    B->>DB: COMMIT
    Note over DB: Two orders accepted yet available is still 9
~~~

| Time | A | B | Durable Value |
| --- | --- | --- | --- |
| T0 | | | 10 |
| T1 | Reads 10 | | 10 |
| T2 | | Reads 10 | 10 |
| T3 | Computes 9, writes 9, commits | | 9 |
| T4 | | Computes 9 from stale read, writes 9, commits | 9 |
| End | Confirms booking | Confirms booking | **9, should be 8** |

This is a **lost update**: a valid modification is clobbered by a write computed from stale state. Both `UPDATE` statements can still return `1 row affected` because both locate the row via `WHERE id = 42`; row counts do not prove correctness.

In PostgreSQL under `READ COMMITTED` isolation, the second `UPDATE` may have to **wait on A's row lock**. Once A commits, B resumes and re-evaluates its row-search condition per engine semantics. Yet if the predicate is only `id = 42` and the assigned value remains the **constant 9 precomputed by Java**, waiting on the lock **does not recompute 10** or turn the outcome into 8.

What needs protection is not merely "two statements do not write simultaneously"; you must protect the **causal relationship between the read value and the committed update**.

## 3. Distinguishing Lost Updates From Related Concurrency Bugs

Issues are often lumped together as "race conditions", yet their fixes differ:

| Phenomenon | Example | Invariant Threatened |
| --- | --- | --- |
| **Lost update** | Two requests both read 10 and both write 9 | Lost decrement / overwritten field |
| **Write skew** | Two doctors both see the other on call; both go off duty on separate rows | Multi-row invariant broken without writing same row |
| **Duplicate effect** | Timeout causes client retry; system charges twice | One intent causes two impacts |
| **Check-then-act race** | `SELECT EXISTS` sees email absent; two requests both INSERT | Duplicate resource without unique constraint |
| **Non-repeatable read** | Reading same row twice in a tx yields two values | In-tx decision relies on shifting data |
| **Phantom** | Re-running a predicate query returns added/removed rows | Rule depending on a set of rows becomes unstable |
| **Stale cache write** | Reading stale replica/cache then writing to primary | Write based on outdated version |

Not every read-then-write update is a bug. For example, a transaction blindly setting an independent value unrelated to prior state might not need compare-and-set. Conversely, for **increments/decrements, state transitions, limit checks, or reservation confirmations**, current state is usually essential to the decision.

**Idempotency** and **concurrency control** complement each other rather than substituting for one another: idempotency prevents **one repeated request** from applying effects multiple times; concurrency control protects **two distinct requests** modifying shared state concurrently.

## 4. Why Is `@Transactional` Insufficient?

A Spring service can look completely safe:

~~~java
@Transactional
public void reserve(long productId) {
    int oldValue = repository.readAvailable(productId);
    if (oldValue <= 0) {
        throw new SoldOutException();
    }
    repository.writeAvailable(productId, oldValue - 1);
}
~~~

`@Transactional`—when applied properly by Spring's transaction infrastructure—groups the service's database operations into a single transaction. It makes **the statements within one transaction** commit or roll back atomically, yet does not inherently detect that **`oldValue` became stale before the UPDATE**.

Two transactions can both:

- Read 10 under `READ COMMITTED`.
- Both compute 9 in Java.
- Sequentially write 9 and commit.

Thus distinguish:

- **Transaction atomicity:** operations inside **one transaction** commit or roll back together.
- **Isolation/concurrency correctness:** whether the result of **multiple concurrent transactions** obeys the protected invariants.
- **Durability:** committed data persists per DB guarantees.

An **atomic and durable** transaction can still commit an **incorrect value** computed from stale state if concurrency control is missing. Do not blindly raise isolation or sprinkle annotations without verifying actual database behavior.

### Transaction Boundaries Must Actually Exist

With Spring proxy-based transaction management, an internal self-call to a `@Transactional` method (*self-invocation*) may bypass the proxy. Calling JDBC directly through a separate `DataSource.getConnection()` can also escape Spring's managed transaction unless integrated properly.

Tests must prove methods truly share the same connection/transaction boundary, rather than reading an annotation and assuming it works.

## 5. Designing an Inventory Table and Invariants to Preserve

Minimal PostgreSQL example:

~~~sql
CREATE TABLE inventory_items (
    product_id BIGINT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0),
    row_version BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO inventory_items(product_id, available, row_version)
VALUES (42, 10, 0);
~~~

Domain invariants:

1. Available count **must never be negative**.
2. Each successful reservation must subtract exact `quantity`, **once**, within an acknowledged transaction.
3. Never confirm a successful reservation when insufficient quantity remains.
4. If simultaneously creating a `reservation` record, decrementing inventory and inserting the record should share the **same transaction** when forming a local invariant.
5. On request retry, never subtract again for the **same business intent**.

`CHECK (available >= 0)` is a crucial guardrail, yet **cannot detect lost updates** when both writes set `9`—9 is still valid. A unique constraint on reservation ID also does not guarantee inventory decremented properly if the inventory write itself is flawed.

### Obvious Anti-Pattern in SQL

~~~sql
-- Query 1:
SELECT available FROM inventory_items WHERE product_id = 42;

-- Application takes oldValue and computes newValue.
-- Query 2:
UPDATE inventory_items
SET available = :newValue
WHERE product_id = 42;
~~~

The second write carries no assertion that "`newValue` is valid only if the database still matches the read state." Thus it can overwrite committed changes from another transaction.

## 6. Simplest Fix: Atomic Update Directly in SQL

When the effect can be expressed as a transformation on the **row's current value**, let the database execute the transformation in **a single statement**:

~~~sql
UPDATE inventory_items
SET available = available - :quantity,
    row_version = row_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE product_id = :productId
  AND available >= :quantity
RETURNING available, row_version;
~~~

In PostgreSQL, two `UPDATE` statements on the same row do not simultaneously overwrite with stale constants; the engine uses row locking/statement semantics to apply the transformation from the proper row version. Under `READ COMMITTED`, the second transaction waits for the row and then re-evaluates its predicate/expression against the post-commit row version from the first transaction.

Suppose initially `available=10` and two requests each order 1:

~~~text
Request A: UPDATE available=available-1 -> 9, commit.
Request B: UPDATE available=available-1 -> 8, commit.
Result: 8, accurately reflecting two successful reservations.
~~~

If only 1 remains, A decrements to 0, while B—after re-evaluating `available >= 1`—updates 0 rows. The application must treat `0 rows` as **insufficient stock or missing record**, never arbitrarily returning success.

### Why Is the Guard Condition Mandatory?

~~~sql
-- Missing guard condition: CHECK throws an error instead of returning clean sold-out.
UPDATE inventory_items
SET available = available - 1
WHERE product_id = :productId;
~~~

This is still an atomic single-row subtraction, yet fails to express the contract "do not book when sold out". On a table with `CHECK (available >= 0)`, subtracting below 0 fails with a constraint error; applications should explicitly include `available >= quantity` so out-of-stock becomes a controlled outcome.

### Not Every Read–Modify–Write Fits Into One SQL Statement

If update formulas depend on multiple tables, external APIs, shipping rates, or complex Java logic, a single `SET column = column + ...` may not suffice. In that case, consider **optimistic version checks**, **pessimistic locking**, or a **serializable transaction** with retries and multi-row invariant design.

## 7. Java/JDBC: Atomic Update and Checking Actual Rows Changed

PostgreSQL write adapter example:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class JdbcInventoryRepository {
    private final DataSource dataSource;

    public JdbcInventoryRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean decrementIfAvailable(
            long productId, int quantity) throws SQLException {
        if (productId <= 0 || quantity <= 0) {
            throw new IllegalArgumentException("Invalid parameters");
        }

        String sql = """
            UPDATE inventory_items
            SET available = available - ?,
                row_version = row_version + 1,
                updated_at = CURRENT_TIMESTAMP
            WHERE product_id = ?
              AND available >= ?
            RETURNING product_id
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setInt(1, quantity);
            statement.setLong(2, productId);
            statement.setInt(3, quantity);

            try (ResultSet rs = statement.executeQuery()) {
                return rs.next(); // true: one row was updated.
            }
        }
    }
}
~~~

This snippet **only** fits the contract "decrementing inventory is a standalone operation", with connections in appropriate autocommit mode and no extra reservation record required in the same transaction. `RETURNING` is PostgreSQL syntax, not universal across every backend. Returning `true` here confirms the statement ran in the connection's transaction; to commit multiple changes atomically, **manage transactions at the use-case level**.

### When Reservations Need a Record Saved in the Same Transaction

~~~text
BEGIN
  INSERT reservation(idempotency_key, product_id, quantity, ...)
  UPDATE inventory_items
     SET available = available - quantity
   WHERE product_id = ... AND available >= quantity
  if UPDATE updated 0 rows: ROLLBACK or return SOLD_OUT result
COMMIT
~~~

The application must distinguish **out of stock**, **not found**, **unique conflict from repeated request**, and **transient DB error**. Never lump everything into HTTP 500, and never return "success" after inserting a reservation when the inventory UPDATE failed. If the first statement wrote and the second failed, the entire transaction must roll back whenever they form an invariant.

## 8. Optimistic Locking: Updating Only When Version Unchanged

When you must read data, run Java logic, and write back, store a monotonically increasing `row_version`:

~~~sql
SELECT product_id, available, row_version
FROM inventory_items
WHERE product_id = :productId;

-- Java computes newAvailable from the observed record.

UPDATE inventory_items
SET available = :newAvailable,
    row_version = row_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE product_id = :productId
  AND row_version = :expectedVersion
  AND available >= 0
RETURNING row_version;
~~~

If two requests both read `row_version=7`:

1. A updates successfully, incrementing `row_version` to 8.
2. B attempts `WHERE row_version=7` and finds **no matching row** after A commits.
3. B gets `0 rows`/optimistic conflict and **must not** return success as if written.
4. B can reload the fresh row and **recompute the entire decision**, or return 409/conflict per the API contract.

This is the **compare-and-set (CAS)** pattern: write only if the data remains at the observed version.

### Protect Domain Invariants Too

If `newAvailable` is computed from unvalidated input, version checking alone is not enough. For instance, requesting 100 tickets when 10 remain matches the version while Java attempts `-90`; `CHECK (available >= 0)` rejects it, or without a constraint, corrupt data lands. Therefore:

- Validate `quantity > 0` and policies.
- Check sufficient stock on the read state.
- CAS by version so stale reads cannot write.
- Keep DB constraints as final guardrail.
- On CAS failure, reload and re-evaluate conditions on the **new** state rather than blindly retrying `UPDATE` with the stale `expectedVersion`.

### Version Checks vs. Checking the Old Value Itself

For some simple tables, one might write:

~~~sql
UPDATE inventory_items
SET available = :newAvailable
WHERE product_id = :productId
  AND available = :oldAvailable;
~~~

This blocks some lost updates, yet carries an **ABA risk**: the value changes `10 -> 9 -> 10` and a stale request sees `available=10` and assumes nothing changed. Incrementing `row_version` on **every relevant change** detects intermediate changes even when a field returns to its previous value. When using a version column, **every writer**—APIs, batches, SQL scripts, ORM adapters—must honor incrementing version when changing covered fields.

## 9. Java/JDBC: Optimistic Update Without Overwriting Newer Versions

The example below accepts a snapshot read at the application layer, validates the calculation, and updates with a version check:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public record InventorySnapshot(
        long productId, int available, long rowVersion) {}

public final class JdbcOptimisticInventory {
    private final DataSource dataSource;

    public JdbcOptimisticInventory(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public int saveIfVersionMatches(
            InventorySnapshot snapshot, int quantity)
            throws SQLException {
        if (snapshot == null || quantity <= 0) {
            throw new IllegalArgumentException("Invalid input");
        }
        if (snapshot.available() < quantity) {
            throw new IllegalStateException("Insufficient stock");
        }

        String sql = """
            UPDATE inventory_items
            SET available = ?,
                row_version = row_version + 1,
                updated_at = CURRENT_TIMESTAMP
            WHERE product_id = ?
              AND row_version = ?
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setInt(1, snapshot.available() - quantity);
            statement.setLong(2, snapshot.productId());
            statement.setLong(3, snapshot.rowVersion());
            return statement.executeUpdate(); // Expect exactly 1 or 0.
        }
    }
}
~~~

The illustrative method returns `1` on success and `0` when the snapshot is stale or the row does not exist. **Do not equate `0` with out of stock**: reload from the DB to classify accurately if business logic requires exact messages. Production code should define a result type (`UPDATED`/`VERSION_CONFLICT`/`NOT_FOUND`) or specialized exceptions.

If creating a reservation and updating inventory must be atomic, the repository should accept a **connection/transaction context** owned by the application service (or rely on a transaction manager), instead of each method borrowing and committing its own connection as in the standalone example above.

## 10. JPA/Hibernate: `@Version` and Persistence Context Traps

In JPA applications, a common mistake is reading a managed entity, mutating a field, and letting the ORM emit SQL at flush:

~~~java
@Entity
@Table(name = "inventory_items")
public class InventoryItem {
    @Id
    @Column(name = "product_id")
    private Long id;

    @Column(name = "available", nullable = false)
    private int available;

    @Version
    @Column(name = "row_version", nullable = false)
    private long rowVersion;

    protected InventoryItem() {}

    public void reserve(int quantity) {
        if (quantity <= 0 || available < quantity) {
            throw new IllegalStateException("Insufficient stock");
        }
        available -= quantity;
    }
}
~~~

When the provider supports optimistic locking via JPA `@Version` in the proper context, the ORM typically issues an UPDATE with a version predicate. If another transaction changed the version, the provider signals an optimistic lock conflict (exact exception type and timing depend on provider/transaction).

~~~java
@Transactional
public void reserve(long productId, int quantity) {
    InventoryItem item = entityManager.find(
            InventoryItem.class, productId);
    if (item == null) {
        throw new IllegalArgumentException("Product not found");
    }
    item.reserve(quantity);
    // SQL UPDATE may run at flush/commit,
    // so conflicts need not be thrown at reserve().
}
~~~

**Keep in mind:**

- `entityManager.find()` can return an entity from the **first-level cache**. Do not assume every `find` reads the latest version from the DB.
- `@Version` is effective only when every relevant write path goes through proper versioning. Native SQL `UPDATE`, `@Modifying` bulk updates, ETL scripts, or backfill jobs may **not auto-increment version** as you expect.
- Mutating multiple entities can cause conflicts to surface at `flush()` or `commit()`, rather than inside the domain method.
- After an optimistic conflict/rolled-back transaction, **never reuse the stale managed entity to retry**; start a fresh transaction and reload data.
- `@Version` does not automatically protect invariants spanning **different rows** if each transaction updates only its own row.

### Bulk Updates Can Break the Optimistic Locking Contract

Suppose a tool executes:

~~~sql
UPDATE inventory_items
SET available = available + 5
WHERE product_id = 42;
~~~

If this statement omits incrementing `row_version`, a previously loaded JPA entity still holds the old **matching** version, and flushing later can overwrite the bulk update. Inspect all writers and enforce a consistent version policy. When backfilling legacy data, you may have to bump versions per rule—accepting higher optimistic conflict rates—or design a different coordination protocol.

## 11. Pessimistic Locking: Locking Rows Before Making Decisions

When a decision requires reading multiple fields or running multiple SQL statements under a local invariant, lock the row **inside the same transaction** before computing:

~~~sql
BEGIN;

SELECT available
FROM inventory_items
WHERE product_id = 42
FOR UPDATE;

-- Application verifies available >= quantity.
-- Application updates inventory and inserts reservation.

UPDATE inventory_items
SET available = :newAvailable,
    row_version = row_version + 1
WHERE product_id = 42;

INSERT INTO reservations(
    reservation_id, product_id, quantity, state
)
VALUES (:reservationId, 42, :quantity, 'RESERVED');

COMMIT;
~~~

`SELECT ... FOR UPDATE` in PostgreSQL acquires an appropriate row-level lock and holds it until transaction end. Competing transactions seeking incompatible update locks on the same row wait. Once the first commits, the next reads the updated value and decides based on it.

### Why You Must Not Lock in Autocommit and Process Afterward

~~~java
// Wrong locking intent if each call runs in its own autocommit tx:
int value = repository.selectForUpdate(productId); // Lock released as query ends.
callRemoteService(); // Lock is no longer held.
repository.writeNewValue(productId, value - 1);
~~~

If the transaction ends right after the `SELECT`, the lock does not protect the subsequent computation phase. The lock must share the **same transaction** as the UPDATE and all coordinated operations.

**Never** hold row locks while waiting for users, calling payment APIs, or awaiting external HTTP requests. Long transactions slash throughput, raise lock waits, and invite deadlocks/timeouts. When external side effects are required, split into phases or use Sagas/outboxes per consistency contract.

### Using `NOWAIT` or `SKIP LOCKED`?

PostgreSQL offers options:

~~~sql
SELECT product_id
FROM inventory_items
WHERE product_id = 42
FOR UPDATE NOWAIT;
~~~

`NOWAIT` fails immediately when the requested row lock cannot be acquired rather than waiting. `SKIP LOCKED` skips locked rows—often useful for **job queues/worker claims**, yet **wrong by default** when a customer wants to book specifically product 42: skipping the row could be misread as "product missing" or "sold out".

Choose waiting, fail-fast, retry, and timeout policies based on user experience rather than syntax that sounds fast.

## 12. Java/JDBC: Properly Scoped Transaction With `SELECT FOR UPDATE`

Minimal explicit-transaction example when updating inventory and inserting a reservation together:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class JdbcReservationService {
    private final DataSource dataSource;

    public JdbcReservationService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void reserve(
            long productId, int quantity, UUID reservationId)
            throws SQLException {
        if (productId <= 0 || quantity <= 0 || reservationId == null) {
            throw new IllegalArgumentException("Invalid input");
        }

        try (Connection c = dataSource.getConnection()) {
            c.setTransactionIsolation(
                    Connection.TRANSACTION_READ_COMMITTED);
            c.setAutoCommit(false);
            try {
                int available;
                try (PreparedStatement ps = c.prepareStatement(
                        "SELECT available FROM inventory_items " +
                        "WHERE product_id = ? FOR UPDATE")) {
                    ps.setLong(1, productId);
                    try (ResultSet rs = ps.executeQuery()) {
                        if (!rs.next()) {
                            throw new IllegalArgumentException(
                                    "Product does not exist");
                        }
                        available = rs.getInt(1);
                    }
                }
                if (available < quantity) {
                    throw new IllegalStateException("Insufficient stock");
                }

                try (PreparedStatement ps = c.prepareStatement(
                        "UPDATE inventory_items " +
                        "SET available = available - ?, " +
                        "row_version = row_version + 1 " +
                        "WHERE product_id = ? AND available >= ?")) {
                    ps.setInt(1, quantity);
                    ps.setLong(2, productId);
                    ps.setInt(3, quantity);
                    if (ps.executeUpdate() != 1) {
                        throw new SQLException(
                                "Inventory invariant no longer holds");
                    }
                }

                try (PreparedStatement ps = c.prepareStatement(
                        "INSERT INTO reservations " +
                        "(reservation_id, product_id, quantity, state) " +
                        "VALUES (?, ?, ?, 'RESERVED')")) {
                    ps.setObject(1, reservationId);
                    ps.setLong(2, productId);
                    ps.setInt(3, quantity);
                    ps.executeUpdate();
                }
                c.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    c.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }
}
~~~

This example assumes `reservations` has those columns and a **unique constraint** on `reservation_id`. Domain errors or exception types should be defined cleanly in real apps; exceptions here illustrate rolling back the entire transaction.

**Why both lock and check `available >= ?`?** Locking is the primary read–decide coordination mechanism; the UPDATE predicate and `CHECK` add defense in depth against code bugs or non-compliant write paths. For simple subtraction, you can drop `SELECT FOR UPDATE` and use **one conditional UPDATE** as in Section 6, avoiding an extra round trip and lock hold time.

If `c.commit()` throws a connection-loss exception, the outcome may be **unknown**. Calling `rollback()` in `catch` attempts local cleanup, not proof the server did not commit. When retrying operations with business impact, use a stable `reservation_id`/idempotency key and inspect current state first.

## 13. Isolation Levels: Do Not Treat Isolation Names as Magic

You must understand **actual database behavior** for SELECT/UPDATE combinations, not merely memorize "READ COMMITTED good or bad".

In PostgreSQL:

| Isolation | Primary Meaning in This Context | Notes |
| --- | --- | --- |
| **READ COMMITTED** | Each statement sees a snapshot at statement start; write statements handle lock conflicts per DB semantics | A stale SELECT + constant-assigning UPDATE can lost-update |
| **REPEATABLE READ** | Transaction uses a more stable snapshot; updating a row changed by another transaction can trigger serialization failure | Must retry transaction from scratch; do not reuse stale reads |
| **SERIALIZABLE** | DB enforces outcomes equivalent to some serial order; can abort transactions on detected conflict structures | App must handle `SQLSTATE 40001` and retry the entire transaction |

In PostgreSQL, `READ UNCOMMITTED` effectively behaves like `READ COMMITTED`. Other engines follow different rules, particularly regarding MVCC/snapshots and locking; do not generalize from this table that all database products behave identically.

### Why READ COMMITTED Is Not Enough for Read–Write-Back

~~~sql
-- Transaction A:
BEGIN ISOLATION LEVEL READ COMMITTED;
SELECT available FROM inventory_items WHERE product_id = 42; -- 10

-- B in another tx also reads 10, then commits SET available=9.

UPDATE inventory_items
SET available = 9
WHERE product_id = 42;
COMMIT;
~~~

The final `UPDATE` can still write 9 after B already wrote 9. Even though both transactions lock the row at write time, **Java's calculation used an outdated value**.

### Raising Isolation Carries Trade-Offs

- `SERIALIZABLE` can raise rollback/retry rates under high contention.
- Retries must rerun the **entire transaction and its reads**, not just repeat one UPDATE inside a failed transaction.
- Never run external payment/email calls directly inside a retryable transaction if those operations are irreversible or lack idempotency.
- Never switch production isolation levels for one bug without evaluating overall workload, lock durations, and related invariants.

In many cases, single-row subtraction is solved **more simply and efficiently** via atomic conditional UPDATE under `READ COMMITTED`. Stronger isolation is a tool for broader problems, not a substitute for writing every SQL statement properly.

## 14. Multi-Row Invariants: When Locking One Row Is Not Enough

Suppose an on-call scheduling rule requires **at least one doctor always on call**:

~~~text
doctors
  (doctor_id=1, on_call=true)
  (doctor_id=2, on_call=true)
~~~

Two transactions:

1. A counts two doctors on call, sees a second remains, and turns off doctor 1's status.
2. B also counts two doctors on call, sees doctor 1, and turns off doctor 2's status.
3. A and B update **two distinct rows** and commit.

Ultimately nobody is on call. Per-row CAS on each doctor row **detects nothing** because each transaction writes a different row without competing on the same row's version.

~~~mermaid
sequenceDiagram
    participant A as Tx A
    participant DB as Database
    participant B as Tx B
    A->>DB: SELECT COUNT on_call = 2
    B->>DB: SELECT COUNT on_call = 2
    A->>DB: UPDATE doctor 1 set false
    B->>DB: UPDATE doctor 2 set false
    A->>DB: COMMIT
    B->>DB: COMMIT
    Note over DB: Multi-row invariant broken
~~~

This is **write skew**, not a single-row lost update. Mitigations:

- **Serializable transactions** with retries on serialization failure.
- Locking a **shared coordination row** or a set of rows selected in consistent order, provided the protocol genuinely covers all related mutations.
- Schema or domain invariant design enforceable by unique/check/foreign-key/exclusion constraints where appropriate.
- Consolidating an aggregate or invariant counter onto a single atomically updated record, if contention is acceptable.

You cannot use `@Version` on doctor A to protect a decision depending on doctor B. Identify **where the invariant lives** and make concurrency control cover that exact scope.

## 15. Check-Then-Insert: Existence Checks Are Also Read–Modify–Write

Beyond arithmetic, resource creation often fails via:

~~~java
if (!users.existsByEmail(email)) {
    users.insert(email); // Both requests can pass the if.
}
~~~

Between `SELECT EXISTS` and `INSERT`, another request can create the user with that email. A **unique constraint/index** in the DB is the critical guardrail:

~~~sql
CREATE UNIQUE INDEX users_email_unique_idx
ON users (normalized_email);
~~~

The application can use:

~~~sql
INSERT INTO users(normalized_email, display_name)
VALUES (:email, :displayName)
ON CONFLICT (normalized_email) DO NOTHING
RETURNING user_id;
~~~

Distinguish outcomes:

- **Row created:** this request won.
- **No row created:** email already existed; re-read and decide whether to return the existing user or reject per contract.
- **Other error:** schema/connection/other constraint failure; never swallow as "already exists".

Depending on business rules, duplicate email may be a validation error or a normal retry; add an **idempotency key/payload fingerprint** if email collision cannot be equated with repeated intent.

### Why Stronger Isolation Does Not Replace Unique Constraints

Serializable isolation can eliminate some races, yet unique constraints express **long-lived data invariants** right at storage, enforced across every writer. Never rely solely on API check logic hoping every job/import runs through the same service.

## 16. Status Updates: Prevent Regressing State From Stale Reads

Not every read–modify–write is arithmetic. Take an order lifecycle:

~~~text
PENDING -> PAID -> SHIPPED
PENDING -> CANCELLED
~~~

Two competing requests:

- Payment handler reads `PENDING`, prepares to set `PAID`.
- Cancellation handler reads `PENDING`, prepares to set `CANCELLED`.
- Using bare `UPDATE orders SET status = ? WHERE id = ?`, whichever arrives second can **overwrite an already-confirmed state**.

Fix with conditional state transitions:

~~~sql
UPDATE orders
SET status = 'PAID',
    row_version = row_version + 1
WHERE id = :orderId
  AND status = 'PENDING';
~~~

And cancellation:

~~~sql
UPDATE orders
SET status = 'CANCELLED',
    row_version = row_version + 1
WHERE id = :orderId
  AND status = 'PENDING';
~~~

If both contend on the same row, only one statement can succeed from `PENDING` under PostgreSQL's `READ COMMITTED` locking/recheck semantics. The loser gets `0 rows` and must handle it per business rules, **never** blindly overwriting.

If the state machine allows richer transitions or dependent data, use optimistic versioning or an aggregate service with explicit transactions. External effects like refunds/shipments need idempotency and Saga/outbox so you do not end up with "DB canceled yet provider charged".

## 17. Caches, Replicas, and Distributed Locks: Never Use Stale Read Sources as Authority

A request might read a value from Redis cache or a read replica:

~~~text
Redis: available = 10  (stale)
Primary PostgreSQL: available = 8
Java: computes 9 from cache then UPDATE primary SET available = 9
~~~

This is a **stale read** leading to an overwrite, even in a single-threaded app. Separate:

- **Authoritative source** for decisions and commits.
- **Fast read source** that may lag asynchronously.
- **Write protocol** that still validates conditions at the authoritative DB.

Atomic conditional UPDATE or primary version CAS prevents certain stale writes. To do it properly, any cached version must be checked against the primary's current version—never trust a cache to decide "enough stock remains".

### Do Redis Locks or Distributed Mutexes Solve Everything?

Redis locks can help throttle concurrency when designed properly, yet **never replace DB guards**:

- A lock lease can expire while a worker still runs, or a paused worker can wake up with stale write authority.
- Another instance can bypass the lock mechanism (job/admin script/other service).
- Network partitions and timeouts can leave the lock holder unsure whether its lease remains valid.
- To guard against **stale lock holders**, use a **fencing token/version** checked at the authoritative write source; tokens help only if the DB actually rejects stale tokens.

Never build a complex distributed locking system just to replace `UPDATE ... SET available = available - ? WHERE available >= ?` that executes atomically inside the database.

## 18. Idempotency: Retrying the Same Request Must Not Double-Decrement Stock

When a client submits a request to reserve 1 item, the server may **commit successfully yet lose connectivity before returning the response**. The client sees a timeout and retries. If the retry runs `available = available - 1` again, inventory drops by **two** even though the customer requested **one** order.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Order Service
    participant DB as PostgreSQL
    C->>S: Reserve (key=R123)
    S->>DB: UPDATE inventory -1 + INSERT reservation
    DB-->>S: COMMIT succeeded
    Note over C,S: Response lost
    C->>S: Retry same key=R123
    S->>DB: Must not decrement a second time
    DB-->>S: Return recorded result or current state
~~~

To ensure **one intent takes effect once**, use a durable unique key:

~~~sql
CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    product_id BIGINT NOT NULL
        REFERENCES inventory_items(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    state TEXT NOT NULL CHECK (state IN ('RESERVED', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Contract:

1. Client supplies a stable `reservation_id` across all retries of the **same intent**; server validates identity/scope and payload tied to this ID.
2. Within the **same transaction**, server claims/checks the reservation ID and decrements stock only if this is a valid new request.
3. If the ID already exists, verify payload/fingerprint and return the prior result for matching intent; if the ID matches while payload differs, report conflict.
4. If inventory UPDATE fails due to out-of-stock, the whole transaction follows defined policy; never leave reservation "succeeded" while inventory remained unchanged.
5. If commit outcome is unknown, **re-read state over a new connection** before retrying any side-effecting action.

**Never accept a unique key without checking payload.** If a client accidentally reuses an old ID for a different product, returning "already reserved" can confirm the wrong target. Likewise, a unique key **does not replace CAS/atomic UPDATE** for distinct requests competing on the same inventory.

### Two Separate Questions

- **Concurrency:** A orders 1, B orders 1 (two distinct request IDs). Together they must subtract 2, or one is rejected when insufficient.
- **Idempotency:** A resends **the same request ID** after a timeout. The second call must not subtract again.

A safe design solves **both**. Adding `@Version` without idempotency can still double-subtract after timeouts; adding idempotency keys without concurrent update control can still lose a subtraction between A and B.

## 19. How to Retry Optimistic Conflicts, Deadlocks, and Serialization Failures

Not every error should be retried. Examples:

| Outcome | Interpretation | Action |
| --- | --- | --- |
| CAS updated `1 row` | State/version matched preconditions at write time | Continue transaction or commit |
| CAS updated `0 rows` | Row changed, missing, or domain condition unmet | Re-read, recompute, classify; reject or bounded retry |
| Unique violation on reservation ID | May be same-ID retry or payload collision | Read by ID, match payload, return existing/conflict |
| PostgreSQL `40P01` (deadlock detected) | One transaction aborted to break deadlock | Retry **entire transaction** if safe, with backoff |
| PostgreSQL `40001` (serialization failure) | Snapshot/schedule rejected | Retry fresh transaction with fresh reads |
| Lock timeout | Resource unavailable within limit | Analyze load; bounded retry if business allows |
| Schema, permission, bad data constraint error | Not transient contention | Fix code/config/data; never retry indefinitely |
| Connection lost right at `COMMIT` | Outcome may be unknown | Reconnect, check idempotency key/state; do not assume rollback |

A conceptually sound retry loop:

~~~text
for attempt = 1..maxAttempts:
    begin NEW transaction
    read fresh state/versions and required domain data
    validate preconditions on this state
    execute conditional/locked updates
    persist idempotency result and related changes
    COMMIT
    return result

    on retriable serialization/deadlock conflict:
        rollback transaction if possible
        backoff + jitter, respect request deadline
        retry with FRESH reads

    on business rule failure (sold out, invalid state):
        return a stable business outcome; do not spin

    on unknown commit outcome:
        lookup durable request ID/result before attempting write
        reconcile with DB/external provider as required
~~~

**Never retry immediately inside an already-failed transaction**: in PostgreSQL, after many SQL errors, the transaction stays in an aborted state until rollback. Running more reads/writes inside that transaction triggers cascading errors and hides the original cause.

### Retries Must Not Duplicate External Side Effects

Suppose before commit, a service calls payment provider `charge()`. The transaction hits a serialization failure and retries. Without an idempotency protocol, the second run can charge **again** while the DB commits only one order.

Better boundaries:

- Local transaction atomically updates inventory/reservation/outbox.
- Post-commit worker processes the event and calls the provider with a **stable idempotency key**.
- Consumer uses inbox/deduplication for at-least-once delivery.
- If provider outcome is unknown, query actual outcome instead of calling charge blindly.

This is another reason transaction isolation alone never substitutes for **distributed consistency** design.

## 20. Correctness Boundary: A Concurrency Test Must Reproduce the Race

A sequential unit test:

~~~java
reserve(42, 1);
reserve(42, 1);
assertEquals(8, inventoryRepository.readAvailable(42));
~~~

can **PASS** even when the read–modify–write implementation is broken, because the second request reads after the first already wrote.

A good test forces two transactions to read the **same stale snapshot** and then write in a controlled schedule:

~~~mermaid
sequenceDiagram
    participant T1 as Tx 1
    participant DB as DB
    participant T2 as Tx 2
    T1->>DB: SELECT available, version
    DB-->>T1: 10, 7
    T2->>DB: SELECT available, version
    DB-->>T2: 10, 7
    Note over T1,T2: Barrier: both finished reading
    T1->>DB: UPDATE CAS version=7
    DB-->>T1: 1 row, commit
    T2->>DB: UPDATE CAS version=7
    DB-->>T2: 0 rows
    Note over T1,T2: Contention detected, no lost update
~~~

**Testing requirements:**

1. Use **two separate connections/transactions** against real PostgreSQL, not two method calls sharing an `EntityManager`.
2. Use `CountDownLatch`/barriers to synchronize "reads complete"; avoid `Thread.sleep()` hoping a race happens.
3. Capture both exceptions and affected row counts; do not let threads die silently causing false passes.
4. Set timeouts on barriers/futures so tests cannot hang forever.
5. Assert **final DB values** and **number of requests allowed to confirm success**.
6. Repeat across atomic UPDATE, CAS, and pessimistic locking; each strategy has distinct expectations.
7. Test an out-of-stock request, a retry with the same idempotency key, and post-commit connection loss.

## 21. JUnit 5 + PostgreSQL: Reproducing Lost Update and Proving CAS Prevents Overwrites

The example below is a race-focused integration test assuming the project includes **JUnit Jupiter**, **Testcontainers PostgreSQL**, and a compatible JDBC driver. Use an isolated test database; never run against production data.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class LostUpdateIT {
    @Container
    static final PostgreSQLContainer<?> db =
            new PostgreSQLContainer<>("postgres:16-alpine");

    Connection connect() throws SQLException {
        return DriverManager.getConnection(
                db.getJdbcUrl(), db.getUsername(), db.getPassword());
    }

    @BeforeEach
    void reset() throws SQLException {
        try (Connection c = connect();
             Statement s = c.createStatement()) {
            s.execute("""
                CREATE TABLE IF NOT EXISTS inventory_items (
                    product_id BIGINT PRIMARY KEY,
                    available INTEGER NOT NULL CHECK (available >= 0),
                    row_version BIGINT NOT NULL DEFAULT 0
                )
                """);
            s.execute("DELETE FROM inventory_items");
            s.execute("""
                INSERT INTO inventory_items(product_id, available, row_version)
                VALUES (42, 10, 7)
                """);
        }
    }

    record Snapshot(int available, long version) {}

    Snapshot read(Connection c) throws SQLException {
        try (PreparedStatement ps = c.prepareStatement(
                "SELECT available, row_version FROM inventory_items " +
                "WHERE product_id = 42");
             ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) throw new IllegalStateException("Missing row");
            return new Snapshot(rs.getInt(1), rs.getLong(2));
        }
    }

    int writeIfVersionMatches(Connection c, Snapshot old)
            throws SQLException {
        try (PreparedStatement ps = c.prepareStatement(
                "UPDATE inventory_items SET available = ?, " +
                "row_version = row_version + 1 " +
                "WHERE product_id = 42 AND row_version = ?")) {
            ps.setInt(1, old.available() - 1);
            ps.setLong(2, old.version());
            return ps.executeUpdate();
        }
    }

    @Test
    void twoStaleReadsCannotBothOverwrite() throws Exception {
        CountDownLatch bothRead = new CountDownLatch(2);
        CountDownLatch mayWrite = new CountDownLatch(1);
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            java.util.concurrent.Callable<Integer> task = () -> {
                try (Connection c = connect()) {
                    c.setAutoCommit(false);
                    Snapshot snapshot = read(c);
                    bothRead.countDown();
                    if (!mayWrite.await(10, TimeUnit.SECONDS)) {
                        throw new IllegalStateException("Timed out");
                    }
                    int affected = writeIfVersionMatches(c, snapshot);
                    c.commit();
                    return affected;
                }
            };
            Future<Integer> first = executor.submit(task);
            Future<Integer> second = executor.submit(task);

            assertTrue(bothRead.await(10, TimeUnit.SECONDS));
            mayWrite.countDown();

            int sum = first.get(10, TimeUnit.SECONDS)
                    + second.get(10, TimeUnit.SECONDS);
            assertEquals(1, sum); // One write rejected by CAS.
            try (Connection c = connect()) {
                assertEquals(9, read(c).available());
                assertEquals(8L, read(c).version());
            }
        } finally {
            mayWrite.countDown(); // Prevent stranded workers on assertion failure.
            executor.shutdownNow();
        }
    }
}
~~~

**What the test proves:** when two requests read the same `version=7` and attempt to write results computed from the stale snapshot, only **one** write commits. The application must still decide whether to retry the remaining transaction on a fresh snapshot to reach `available=8` or return a conflict. This test **does not** treat both requests as having booked tickets; if the use case requires both to succeed when enough stock exists, add a bounded retry loop or use atomic UPDATE.

### Limitations of the Example

- `@BeforeEach` deletes test data assuming a dedicated container/table; never run concurrently with other tests sharing the same table and fixture.
- Calling `Connection.close()` uncommitted rolls back per driver/DB semantics, yet real apps should explicitly roll back in `catch` and close connections cleanly.
- If a worker hits an `SQLException`, the future throws `ExecutionException`, failing the test rather than treating it as a valid CAS conflict. Under higher isolation, build explicit retry expectations for `40001`.
- PostgreSQL version, isolation settings, and drivers in CI must match the target environment. H2/SQLite do not replicate PostgreSQL lock/MVCC semantics.
- This tests **CAS**. To demonstrate the anti-pattern actually losing updates, write a separate test deliberately running `SET available = ? WHERE product_id = 42` from two read snapshots: typically both succeed and the final value becomes 9, though run that only on a test DB.

### Testing Full Business Invariants

Once building a real API with reservation IDs, do not assert only `available`. Verify simultaneously:

~~~text
initial_available = 10
successful_distinct_reservations = 2
final_available = 8
reservation_rows_created = 2
duplicate_reservation_ids = 0
failed_reservations_have_no_inventory_effect = true
~~~

If commit results or network drops occur, reconcile durable state by reservation ID before tallying successes/failures. Observing a Java in-memory counter is insufficient to prove the whole workflow is correct.

## 22. Monitoring: Detecting Past Corruption and Rising Risk

Lost updates are often **silent data corruption**: no exceptions, normal DB CPU, and normal error rates. Monitor **business invariants** alongside transaction diagnostics:

| Metric / Check | Meaning | Caveat |
| --- | --- | --- |
| `inventory_negative_rows` | Negative stock rows exist | Catches one bug class; **misses** lost update writing 9 instead of 8 |
| Successful reservations vs. decremented stock | Detects missing decrements | Account for baseline, replenishments, and cancellations |
| `optimistic_conflict_total` | How many CAS updates hit 0 rows due to stale version | High conflicts alone do not prove corrupt data |
| Deadlock/serialization retries | Load contention / transaction design | Successful retries may remain invisible to users |
| Row lock wait / transaction duration | Waiting and critical sections | High values cause timeouts, not automatically lost updates |
| Duplicate effect reconciliation | Duplicate charges/reservations per request ID | Requires durable source and payload fingerprint |
| `unknown_commit_outcomes` | How many outcomes could not be determined | Never assume unknown equals rollback |
| Consistency-check last success | Is the reconciliation job still running? | A zero mismatch metric from a dead job is untrustworthy |

For a system that only decrements stock on reservation and permits replenishment/cancellation, invariants must include **all mutation types**:

~~~text
expected_available
  = initial_stock
  + committed_replenishments
  + released_reservations
  - committed_new_reservations
  - other_authorized_adjustments
~~~

You cannot simply subtract `reservations` table count from morning stock if restocks, cancellations, or historical edits occur. On mismatch, preserve evidence and correct under a controlled protocol; never run blind `UPDATE inventory SET available = ...` from an unreconciled metric.

### Technical Logs Do Not Equal Business Proof

A log saying `"executeUpdate success, affectedRows=1"` does not prove the right quantity was subtracted. Emit audit events with `reservation_id`, product ID, before/after versions, and commit status per security policy; avoid putting personal data or high-cardinality request IDs into Prometheus labels.

## 23. Choosing the Right Solution by Problem Shape

| Problem | Preferred Option | Why | Additional Considerations |
| --- | --- | --- | --- |
| Increment counter, single-row stock decrement | **Atomic conditional UPDATE** | Few round trips, condition checked directly at DB | Idempotency, writing related records in transaction |
| Java logic over a versioned aggregate | **Optimistic locking** | No locks held across computation, detects stale snapshots | Conflicts/retries, native SQL writers |
| Read–mutate multiple known fields/rows, moderate contention | **`SELECT FOR UPDATE`** in short transaction | Decides after acquiring required locks | Deadlocks, lock ordering, throughput |
| Invariants spanning multiple rows or dynamic predicates | **Serializable / schema redesign** | Conflict scope broader than one row/version | Retries, isolation overhead, constraints |
| Creating unique resources | **`UNIQUE` constraint + insert** | DB enforces invariant across all writers | Retry request IDs and payloads |
| Multiple services/DBs or external side effects | **Local tx + outbox/Saga/idempotency** | No shared atomic commit by default | Reconciliation and unknown outcomes |
| Reading replica/cache then writing primary | **CAS/guard on primary** | Never trust stale snapshots for blind writes | Read-your-writes and cache invalidation |

**No single choice is optimal for every situation.** Simple atomic updates are usually the best starting point for single-row counters; optimistic locking suits rare conflicts; pessimistic locking can shine under high contention with short operations; multi-row invariants need broader coverage.

Decision metrics to measure:

- Conflict rate and percentage of retries succeeding before deadline.
- Transaction duration, lock wait, and throughput under concurrent load.
- Number of rows/aggregates that must update atomically.
- Need to coordinate external side effects.
- Cost of corrupt data and audit requirements.
- Number of independent writers that could bypass versioning/locking if ungoverned.

## 24. Anti-Patterns to Catch in Code Review

| Anti-Pattern | Problem | Fix |
| --- | --- | --- |
| `find() -> set(x-1) -> save()` unconditional | Lost update | Atomic UPDATE or CAS |
| Assuming `@Transactional` locks all read data | Transaction does not enforce all invariants automatically | Specify isolation and locking |
| `UPDATE ... WHERE id=?` with constant from stale read | Clobbers concurrent updates | `SET field=field+delta` or version guard |
| CAS returns `0 rows` yet API reports success | Ignores failed write | Return conflict/retry after re-reading |
| On CAS failure, repeat UPDATE with same expected version | Loops conflicts futilely | Reload and revalidate |
| Comparing old values instead of versions ignoring ABA | Can misjudge reverted values as unchanged | True version/fencing token |
| `SELECT FOR UPDATE` in autocommit then processing later | Lock already released before UPDATE | Share same transaction |
| Holding DB transaction during payment/email calls | Long locks, timeouts, deadlocks | Outbox/Saga, decouple side effects |
| Incrementing version only in ORM, forgetting raw SQL/backfill | Stale ORM entities can overwrite newer updates | Unify all writers |
| Using single-row CAS for two-row invariants | Does not block write skew | Serializable/coordination |
| `SELECT EXISTS` then INSERT without unique constraint | Duplicate resources | Unique key, conflict handling |
| Reading stale cache/replica then overwriting primary | Stale write | Guard at authoritative source |
| Thinking Redis locks solve all contention | Lease expiry / stale holders | DB fencing/versioning |
| Retrying transactions calling providers without idempotency | Duplicate charges/events | Idempotent provider calls + outbox |
| Using `synchronized` in one pod assuming cluster safety | Locks only local JVM | DB concurrency protocol |
| Sequential tests passing and claiming concurrency safety | Fails to force broken interleavings | Barriers + two real transactions |
| Checking only non-negative CHECK to assume accurate stock | Lost updates can leave valid positive numbers | Reconcile reservations and stock movements |

### A Useful Review Question

When encountering code like:

~~~java
var current = repository.findById(id);
var next = calculate(current, command);
repository.save(next);
~~~

Ask: **"If another request commits right between `find` and `save`, how will `save` detect that?"** If you cannot answer with conditional SQL, versions, locks, or an equivalent concurrency protocol, a bug likely lurks.

## 25. Exercise: Two Requests Booking the Last Ticket

A ticketing system has `ticket_inventory(show_id, available, row_version)`, initially:

~~~text
show_id = 77
available = 1
row_version = 12
~~~

Two customers A and B concurrently submit requests to reserve **one** ticket, each with its own `reservation_id`.

**Questions:**

1. If both read `available=1` and write `0` via `WHERE show_id=77`, what wrong outcome can occur?
2. Write an atomic PostgreSQL `UPDATE` so at most one request succeeds when 1 ticket remains.
3. With optimistic versioning, what must the `WHERE` clause contain? What outcome does the losing request receive?
4. If using `SELECT ... FOR UPDATE`, where does the transaction start and end? Should a payment provider be called while holding the lock?
5. Why is `CHECK (available >= 0)` insufficient to stop a lost update from two writes setting `0`?
6. If client A times out after `COMMIT` and retries with the same `reservation_id`, how do you prevent reserving an extra ticket?
7. If A updates inventory yet INSERT into reservation fails, what prevents data drift?
8. Why does a test calling `reserve()` twice sequentially still miss the bug?
9. If the reservation exists in DB yet the ticket-warehouse event is lost, does transaction isolation fix that automatically?
10. If a job modifies inventory via native SQL without bumping `row_version`, what can happen with a JPA entity using `@Version`?

### Solution Outline and SQL Example

Atomic UPDATE statement:

~~~sql
UPDATE ticket_inventory
SET available = available - 1,
    row_version = row_version + 1
WHERE show_id = 77
  AND available >= 1
RETURNING available, row_version;
~~~

One request receives one row, the other receives **0 rows** after rechecking the condition on the new state; only the request receiving one row may confirm the reservation, provided the enclosing transaction commits.

With optimistic locking, both read `row_version=12`; only one `UPDATE` with `WHERE show_id=77 AND row_version=12` succeeds. The other must reload, see zero tickets remaining, and return sold-out, **not** report a generic conflict and retry endlessly.

With pessimistic locking, lock inventory via `FOR UPDATE` and write the reservation in the **same short transaction**, commit, and only then execute external side effects via an appropriate protocol. Unique `reservation_id` in the same transaction guards retries; outbox protects post-commit event publishing; consumers deduplicate repeated deliveries.

`CHECK (available >= 0)` sees no error when both write `0`: 0 is valid, yet one ticket was confirmed for two guests. Integration tests must force two transactions to read 1, write concurrently, and reconcile successful reservations against decremented tickets. A native SQL job skipping version increments leaves stale JPA snapshots **still matching the version** and overwriting newer state.

## 26. Pre-Implementation Checklist for Read–Modify–Write

1. **Invariant:** can you state which data condition must always hold, and whether it spans one row or many?
2. **Source of truth:** are decision values read from primary, cache, or replica; could the source be stale?
3. **Write protocol:** using atomic mutation, CAS/version, locks, or serializable; is the choice explicitly justified?
4. **Business conditions:** does `WHERE` check authorization, state, quantity, limits, and appropriate version?
5. **Write outcome:** how are `affected rows = 0` or optimistic exceptions handled?
6. **Transactions:** do mutations forming the same invariant commit/roll back together? Are locks held too long?
7. **All writers:** do APIs, imports, backfills, admin scripts, jobs, and ORMs all honor version/guards?
8. **Isolation:** have actual PostgreSQL/driver/isolation-level semantics been verified beyond the level name?
9. **Retries:** bounded, with backoff, deadlines, and state reloads; never retrying business errors endlessly?
10. **Unknown commits:** is there a durable request ID to determine prior commit before retrying side effects?
11. **Idempotency:** same request ID never subtracts/charges twice; differing payload with same ID conflicts?
12. **Outside DB:** do outboxes, brokers, payments, caches, and consumers have reconciliation/deduplication?
13. **Schema:** are constraints/uniques/versions right and migrated across legacy data?
14. **Concurrency tests:** two real transactions, barriers, timeouts, out-of-stock races, and post-commit cases?
15. **Observability:** metrics for optimistic conflicts, retries, lock waits, and invariant reconciliation?
16. **Recovery:** upon detecting discrepancies, is there a runbook preserving evidence, reconciling, and safely correcting?

**Conclusion:** the pitfall of **reading and writing back values without concurrency control** does not arise from Java computing `10 - 1` wrongly, but from multiple requests **basing decisions on the same stale snapshot and all being permitted to commit**. The real fix moves enforcement to the **authoritative write source**: atomic conditional UPDATEs for simple increments/decrements, optimistic version/CAS for snapshot-derived decisions, short-transaction locks when coordination is needed, and strong enough isolation for multi-row invariants. Combine that with idempotency for retries, unknown-commit handling, controlled race tests, and data reconciliation. Only when every confirmed request maps to exactly one durable mutation is persistence truly concurrency-safe.
