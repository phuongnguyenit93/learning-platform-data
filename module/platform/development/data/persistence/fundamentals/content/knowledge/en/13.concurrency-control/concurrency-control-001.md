# Distinguishing JVM Thread Safety from Data Store Concurrency

## Learning Objectives

After this lesson, learners can:

1. Distinguish Java object **thread safety** from **data correctness** when multiple transactions access the database concurrently.
2. Explain why `synchronized`, `ReentrantLock`, `volatile`, or `AtomicInteger` do not automatically protect data across multiple JVMs, multiple servers, and multiple connections.
3. Identify lost updates, lock contention, check-then-act operations, and anomalies caused by two requests processing concurrently.
4. Choose the appropriate tool: atomic SQL operations, unique constraints, optimistic locking, row locks, isolation levels, and safe retry mechanisms.
5. Write a Java/JDBC method that prevents over-deducting inventory, while designing tests with multiple independent connections.

This lesson belongs to the **Concurrency Control** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. In a Java application, persistent storage also encompasses data modeling, schemas, queries, indexes, transactions, isolation, connection failures, schema evolution, security, backups, and performance tuning. A locking choice is only correct when it clearly identifies **where the data is shared**, **who can modify it**, and **which business invariants must always hold**.

## 1. Two Different Scopes of Concurrency

**Thread safety in the JVM** is a property of code and data in the memory of a single Java process when accessed concurrently by multiple threads. For example: multiple threads incrementing a counter, sharing a cache, or modifying a `HashMap`.

**Concurrency control at the data store** is protecting correctness when multiple connections, transactions, processes, or services read/write persistent records concurrently. Operations may go through the same Java application, multiple application replicas behind a load balancer, a batch job, or another service writing directly to the database.

| Question | Within a Single JVM | At the Data Store |
| --- | --- | --- |
| Unit of contention | Threads accessing shared objects/memory | Transactions and statements from multiple connections |
| Relevant state | Fields, objects, collections, heap caches | Rows, locks, indexes, constraints, durable data versions |
| Typical tools | `synchronized`, `Lock`, `Atomic*`, concurrent collections | Transactions, conditional `UPDATE`, UNIQUE, row locks, version, isolation |
| Scope of protection | Typically within one process/JVM, on the exact lock object | Across connections and processes sharing the same DB |
| Process failure | In-RAM state/locks disappear when the JVM stops | Committed data persists according to the DB's durability guarantees |
| Common risks | Race conditions on in-memory variables, visibility issues | Lost updates, duplicate writes, write skew, lock contention, deadlocks |
| Who enforces protection | The JVM and the Java program | The DBMS, schema, and transactions |

Both scopes matter. A repository can be thread-safe as a Java object yet execute a SQL operation that causes lost updates. Conversely, a SQL query might update a balance accurately in the DB while a shared `HashMap` cache in Java suffers a race condition.

### 1.1. Multi-Access-Point Diagram

~~~text
                   Load balancer
                   /           \
              JVM A             JVM B
           Thread 1, 2       Thread 1, 2
                |                 |
          synchronized         synchronized
       locks only JVM A     locks only JVM B
                |                 |
          JDBC Connection    JDBC Connection
                 \               /
                  \             /
                   Database
                  Same row
              and same invariant
~~~

Even if both JVM A and JVM B properly lock their **own process's** object, they do not share the same Java monitor. Therefore, only the DB or a truly inter-process coordination mechanism can coordinate write access to a shared record.

## 2. What Does Thread Safety in Java Actually Solve?

Consider an in-flight request counter:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

public final class InFlightRequests {
    private final AtomicInteger current = new AtomicInteger();

    public int entered() {
        return current.incrementAndGet();
    }

    public int left() {
        return current.decrementAndGet();
    }

    public int get() {
        return current.get();
    }
}
~~~

`AtomicInteger.incrementAndGet()` makes incrementing this counter atomic for threads sharing **that exact instance**. This is a reasonable choice for counting currently running requests within a single process.

However, if `current` were treated as the inventory of the entire sales system, the result breaks immediately when:

- There are two application instances, each owning a separate `current` variable.
- A batch job modifies inventory directly in the DB without going through that instance.
- The JVM restarts, leaving the in-RAM state out of sync with committed data.
- Two SQL statements reading and updating the DB happen outside the atomic scope of the counter.

`volatile` primarily provides visibility/memory-ordering guarantees for the declared variable; it does not turn a multi-step `x++` into an atomic operation. `synchronized` and `ReentrantLock` can create a *critical section* within one JVM when all participants adhere to the same lock. `ConcurrentHashMap` protects operations according to the collection's contract; a sequence of multiple operations may still require separate atomicity mechanisms.

**What to determine before choosing a lock:** are all parties that can write the same data guaranteed to reside in the same JVM and share the exact same lock object? For business records stored in a database, the answer is usually **no**.

### 2.1. `synchronized` Can Be Correct in a Narrow Scope

For example:

~~~java
public final class LocalSequence {
    private long value;

    public synchronized long next() {
        return ++value;
    }
}
~~~

A `LocalSequence` object properly shared among threads in **one JVM** will return monotonically increasing numbers without losing increments. However, if two `LocalSequence` objects are created or two JVMs run, each object has its own sequence. It must not be used to guarantee globally unique invoice numbers across the system.

For persistent identifiers, you can use a database identity/sequence or a global ID generation mechanism with a clear contract. Also distinguish **unique** from **gapless**: a DB sequence typically guarantees uniqueness but can have gaps due to rollbacks, caching, or errors.

## 3. Classic Example: Two Requests Buying the Last Item Simultaneously

Suppose the database has:

~~~sql
CREATE TABLE products (
    id       BIGINT PRIMARY KEY,
    name     TEXT NOT NULL,
    stock    INTEGER NOT NULL CHECK (stock >= 0)
);

INSERT INTO products (id, name, stock)
VALUES (101, 'Keyboard', 1);
~~~

Two requests from two different JVMs both want to buy **one** product `id = 101`.

Naive application code often does:

~~~text
stock = SELECT stock FROM products WHERE id = 101
if stock > 0:
    UPDATE products SET stock = stock - 1 WHERE id = 101
    respond "order placed successfully"
~~~

If both requests read `stock = 1`, both pass the check in Java. Then both attempt to deduct inventory.

The `CHECK (stock >= 0)` constraint may cause one transaction to fail when attempting to create negative stock; if the application handles the error improperly, users may still receive two success confirmations or end up with an inconsistent order state. More importantly, **checking in Java and updating in the DB are two separate actions**. The value can change in between them.

A clear variant leading to a **lost update**: two requests read `stock = 10`, each computes `newStock = 9` in Java, and then both run:

~~~sql
UPDATE products SET stock = 9 WHERE id = 101;
~~~

Both updates can succeed, yet stock only drops from 10 to 9 despite processing two purchase requests. That is overwriting data based on a stale value.

### 3.1. Execution Schedule That Loses an Update

| Order | Transaction A | Transaction B | Committed Stock |
| --- | --- | --- | --- |
| T0 | — | — | 10 |
| T1 | Read 10, compute 9 | — | 10 |
| T2 | — | Read 10, compute 9 | 10 |
| T3 | `UPDATE SET stock = 9`, commit | — | 9 |
| T4 | — | `UPDATE SET stock = 9`, commit | 9 |
| T5 | Return success | Return success | **9 instead of 8** |

In some engines, B must wait for A to release the row lock before updating. **Waiting for a lock does not automatically recompute `newStock = 9` in Java.** B can still write a stale value.

Even if the entire purchase method is wrapped in `synchronized`, the problem persists when A and B run on different JVMs, or when other code/processes bypass that Java monitor.

## 4. Fundamental Solution: Moving the Invariant into One Atomic SQL Statement

When the business rule is "deduct `quantity` from stock **only if** enough remains," express both the condition and the subtraction in **the same UPDATE statement**:

~~~sql
UPDATE products
SET stock = stock - :quantity
WHERE id = :product_id
  AND stock >= :quantity;
~~~

The `:quantity`/`:product_id` syntax is parameter notation used in examples; direct JDBC uses `?`. The application must validate `quantity > 0` (and should have validation at the API boundary) before running.

The database enforces the condition and applies the change within the same statement. In PostgreSQL `READ COMMITTED`, `UPDATE` statements on the same row coordinate via row locks; if one must wait for another transaction to commit, the subsequent statement re-evaluates the condition against the appropriate row version. With an initial stock of 1, **only one subtraction by 1 can update successfully**, while the other affects 0 rows upon seeing insufficient stock.

### 4.1. Complete Java/JDBC Example

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class InventoryRepository {
    private final DataSource dataSource;

    public InventoryRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    /**
     * @return true if stock deduction succeeded;
     *         false if product does not exist or stock is insufficient.
     */
    public boolean reserve(long productId, int quantity)
            throws SQLException {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "Quantity must be positive");
        }

        String sql = """
                UPDATE products
                SET stock = stock - ?
                WHERE id = ?
                  AND stock >= ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {

            statement.setInt(1, quantity);
            statement.setLong(2, productId);
            statement.setInt(3, quantity);

            // Each call acquires its own Connection from DataSource.
            // This single-statement example uses default autocommit.
            int changedRows = statement.executeUpdate();
            return changedRows == 1;
        }
    }
}
~~~

The example uses Java 17 syntax and assumes the connection is provided in `autoCommit = true` mode. If the application layer is managing a larger transaction, **statement success is not equivalent to a successful commit**: the service should only confirm the business operation after the entire transaction has committed.

**Meaning of the affected row count:**

- `1`: at the time the statement executed, a matching row existed and the deduction was applied within the transaction.
- `0`: the product does not exist or stock is insufficient; the application can query further if it needs to distinguish the two cases.
- Exception: the transaction or statement failed; handle according to the error type rather than turning every `SQLException` into "out of stock."

The `CHECK (stock >= 0)` constraint remains useful because it protects the database if another code path later forgets the `WHERE` condition. **Schema constraints are a shared line of defense for all clients**, regardless of which Java method is called.

### 4.2. Why Is `UPDATE stock = stock - 1` Different from `UPDATE stock = 9`?

With a statement like `stock = stock - 1`, the modification is based on the state the DB processes when the write actually executes. With `stock = 9`, the value 9 was already computed from potentially stale information in Java; the DB does not know that this write represents "subtract 1" and will not automatically change it to 8.

Still, a single `UPDATE` does not solve the entire ordering workflow on its own. If you must **deduct stock, insert an order, and insert order items**, all related DB changes must be coordinated inside a single transaction, with rollback handling on failure.

## 5. Preserving Atomicity When a Business Operation Spans Multiple Statements

Example of a basic order placement flow:

~~~sql
BEGIN;

UPDATE products
SET stock = stock - 1
WHERE id = 101 AND stock >= 1;

-- Application checks: exactly 1 row must be updated.
-- Otherwise ROLLBACK and report out of stock.

INSERT INTO orders (id, product_id, quantity)
VALUES (5001, 101, 1);

COMMIT;
~~~

The `orders` table here is an assumed part of the application; the example only illustrates **transaction boundaries**, not a complete schema. If the `INSERT` fails, the transaction must roll back so stock is not deducted without an order.

In JDBC, ensure both statements run **on the same Connection** and within the same transaction:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        // UPDATE stock using connection, verify row count = 1.
        // INSERT order using the same connection.
        connection.commit();
    } catch (SQLException | RuntimeException ex) {
        try {
            connection.rollback();
        } catch (SQLException rollbackEx) {
            ex.addSuppressed(rollbackEx);
        }
        throw ex;
    }
}
~~~

This is a transaction coordination skeleton, not a complete order-placement method. Statements inside must use the passed-in `connection`; if a repository opens another connection on its own, that operation may fall **outside** the transaction. When using Spring `@Transactional`, understand how the transaction manager binds connections and repository calls.

**Java locks and DB transactions are two distinct mechanisms.** A `synchronized` monitor is tied to a JVM object; DB row locks are tied to a transaction and released according to the engine's commit/rollback rules. Never infer that exiting a `synchronized` block means the transaction has committed, especially when commit is performed by a transaction interceptor outside the method call.

## 6. Optimistic Locking: Updating Only When the Version Has Not Changed

For edit forms, workflows that read and process for a long time, or flows requiring user confirmation, **optimistic locking** can be used. Each row has a version column incremented upon update:

~~~sql
ALTER TABLE products
ADD COLUMN version BIGINT NOT NULL DEFAULT 0;
~~~

First, the application reads:

~~~sql
SELECT id, stock, version
FROM products
WHERE id = 101;
-- Suppose stock = 10, version = 7.
~~~

When saving changes, the application sends the version it read:

~~~sql
UPDATE products
SET stock = 9,
    version = version + 1
WHERE id = 101
  AND version = 7;
~~~

If another transaction already modified the row and bumped `version` to 8, this statement affects **0 rows**. The application detects the conflict instead of silently overwriting; it can display a notice, reload the data, or recompute and retry **if the operation is safe to repeat**.

With JPA/Hibernate, `@Version` commonly represents this principle, though you still need to check whether `UPDATE` statements outside the ORM respect updating the version. Simply adding a `version` column while another client updates without incrementing version undermines conflict detection.

| Approach | Characteristics | When Is It Appropriate? |
| --- | --- | --- |
| `UPDATE ... SET stock = stock - ? WHERE stock >= ?` | Atomic check and change in the DB | Incrementing/decrementing quantities under a specific condition |
| `UPDATE ... WHERE version = ?` | Detects data changed since read | Edit forms, read-modify-write with application-computed values |
| `SELECT ... FOR UPDATE` | Locks row before further processing | Need to hold update rights on a row during a short transaction |
| `UNIQUE` or primary key | Enforces valid state in the DB | Preventing duplicate codes, seats, or unique requests |
| `SERIALIZABLE` | Aims for results equivalent to a serial execution schedule | Multi-row/multi-transaction invariants hard to guard with one UPDATE |

No single solution is optimal for every case. Choose based on the invariant, contention frequency, processing complexity, and DB isolation level.

## 7. Pessimistic Locking: Locking Rows Within a Transaction

When business logic must read a row and perform several steps before updating, PostgreSQL offers `SELECT ... FOR UPDATE`:

~~~sql
BEGIN;

SELECT stock
FROM products
WHERE id = 101
FOR UPDATE;

-- Check business logic, then update.
UPDATE products
SET stock = stock - 1
WHERE id = 101 AND stock >= 1;

COMMIT;
~~~

Row locks are coordinated by the DB across connections, even from different JVMs. Another transaction attempting to lock or update a conflicting row may have to wait; wait times and locking details depend on the engine and isolation level.

Do not hold a transaction with row locks while waiting on external APIs, user input, or unnecessarily long processing. Long lock hold times increase latency and can cause deadlocks when multiple transactions acquire locks in different orders.

**Limitation to remember:** `FOR UPDATE` locks selected rows according to DB rules; it does not guarantee that "every row that might appear in the future" is locked. If two transactions check a condition across **a set of rows** and then each inserts a new row, locking only existing rows may fail to protect the invariant. Use `UNIQUE`, appropriate locking, or `SERIALIZABLE` depending on context.

### 7.1. Deadlocks Are Not Java Thread Safety Bugs

For example:

~~~text
Transaction A: locks product row 10 -> waits for product row 20
Transaction B: locks product row 20 -> waits for product row 10
~~~

This is a lock-wait cycle at the database. The DBMS can detect it and abort one transaction. `synchronized` in the JVM does not solve this automatically because transactions can originate from multiple processes. Ways to reduce risk include: acquiring locks in a consistent order, keeping transactions short, locking only necessary data, and handling deadlock/serialization errors with bounded retries when the operation is safe to repeat.

## 8. Check-Then-Insert: `UNIQUE` Constraints Instead of Checking in Java

A common scenario is reserving a movie seat for at most one person per showtime. The following logic is **unsafe** under concurrent load:

~~~text
if (SELECT COUNT(*) FROM reservations
    WHERE event_id = ? AND seat_id = ?) == 0:
    INSERT INTO reservations(...)
~~~

Two transactions can both observe no reservation and then both `INSERT`. Locking a Java object in one instance does not stop a request on another instance.

Place the invariant in the schema:

~~~sql
CREATE TABLE reservations (
    tenant_id BIGINT NOT NULL,
    event_id  BIGINT NOT NULL,
    seat_id   BIGINT NOT NULL,
    user_id   BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, event_id, seat_id)
);
~~~

With PostgreSQL, the reservation operation can be written as:

~~~sql
INSERT INTO reservations (tenant_id, event_id, seat_id, user_id)
VALUES (42, 730, 15, 9001)
ON CONFLICT (tenant_id, event_id, seat_id)
DO NOTHING;
~~~

If two requests reserve the same seat simultaneously, only one record can exist for that unique key tuple; the other request fails to create a duplicate row. The application must check the number of successfully inserted rows (`1` or `0`) and only report "seat reserved successfully" once the transaction takes effect.

Depending on business rules, `INSERT ... ON CONFLICT DO UPDATE` may be used, but with great care: automatically overwriting the `user_id` of the earlier booker breaks the semantics of "one seat per person."

**Tenant reference is a data and security condition, not just for query optimization.** Authorization for which tenant/event a user may book must still be verified at the application layer or via appropriate DB policies.

## 9. Transactions and Isolation Levels Address Scopes Broader Than Single-Row Locks

A transaction groups changes into an atomic commit/rollback unit. **Isolation** governs how a transaction observes and interacts with updates from other transactions.

Examples in PostgreSQL:

- `READ COMMITTED`: a regular `SELECT` takes a per-statement snapshot, so two reads can differ when another transaction commits.
- `REPEATABLE READ`: a regular `SELECT` uses a consistent snapshot throughout the transaction, though it does not automatically protect every cross-row invariant.
- `SERIALIZABLE`: aims for an execution outcome equivalent to a serial order; transactions may be aborted with a serialization error and must be retried properly.

**No isolation level replaces clearly stating data invariants.** Using the highest level for every transaction can increase conflicts and cost; conversely, `READ COMMITTED` suffices for many operations when business conditions are enforced atomically in SQL or via constraints.

### 9.1. Multi-Row Write Skew Example

Suppose a rule states: on a shift, there must always be **at least one doctor on call**. Two doctors A and B are both on call; two concurrent transactions run:

1. Transaction T1 checks the number of on-call doctors is 2; decides to let A go off call.
2. T2 also checks the number of on-call doctors is 2; decides to let B go off call.
3. T1 updates A's row; T2 updates B's row. The two transactions modify **two different rows**.
4. If both commit without sufficiently strong protection, 0 doctors remain on call, violating the invariant.

A lock or version **solely on row A** does not directly conflict with updating **row B**. A solution might be `SERIALIZABLE` with retry, locking a "shift representative" row, or redesigning the data/constraints appropriately. This is why contention on **a single row** must be distinguished from invariants across **a set of rows**.

### 9.2. Engine Differences

PostgreSQL, MySQL InnoDB, and SQL Server all support transactions, yet differ in locking, snapshots, and how isolation levels are implemented. For example, `READ COMMITTED` can use per-statement snapshots in PostgreSQL, whereas SQL Server may rely on locks or row versioning depending on configuration. Therefore, conclusions about re-reads, lock waits, or retries must be verified against the **actual DBMS** of the system.

## 10. Sharing Scope of JDBC, Connection Pools, and Transaction Managers

A Java API typically consists of:

~~~text
HTTP threads
    |
    v
Service / @Transactional
    |
    v
Repository / DAO
    |
    v
DataSource / connection pool
    |
    v
JDBC Connection ---- SQL transaction ---- Database
~~~

Important rules:

- A `DataSource` is designed to provide connections to multiple requests; common pools are built for concurrent access. **Do not share the same `Connection`, `PreparedStatement`, or `ResultSet` across multiple threads** unless a specific driver/contract allows it and proper coordination is in place.
- Each request/transaction must use the right connection and transaction boundary. `@Transactional` does not make a Java object thread-safe; `synchronized` does not combine multiple JDBC statements into a transaction.
- With manual JDBC, `autoCommit = true` typically makes each statement its own transaction. If a business operation needs to update multiple tables together, configure and manage the transaction or use a transaction manager.
- A connection pool increases the likelihood of multiple concurrent transactions; pool sizing is a resource-limiting tool, **not a business data lock**.
- Do not keep shared mutable state (such as `lastOrderId`, `currentCustomer`) in singleton services/repositories without protection. That is a thread-safety bug and can occur even when the underlying SQL statements are correct.
- With an ORM, inspect the actual SQL it emits, flush rules, and transaction boundaries. An entity manager/session should not be arbitrarily shared across threads.

An application can have a completely stateless service class using only local variables and immutable inputs, making the service itself thread-safe. Even so, **two calls to that service can still conflict at the DB** if they modify the same record.

## 11. Retries, Idempotency, and External Side Effects

Suppose a user clicks "buy" twice or a client resends a request after a timeout. Both requests may be valid at the thread-safety layer and each run a separate transaction. **Concurrency control does not automatically eliminate duplicate business requests.**

A common strategy is using a unique **idempotency key** for a logical request, paired with a `UNIQUE` constraint in the database:

~~~sql
CREATE TABLE purchase_requests (
    tenant_id       BIGINT NOT NULL,
    idempotency_key TEXT NOT NULL,
    status          TEXT NOT NULL,
    order_id        BIGINT,
    PRIMARY KEY (tenant_id, idempotency_key)
);
~~~

Requests carrying the same key must be coordinated so a logical request is processed according to defined rules; the application needs to account for `IN_PROGRESS`, `COMPLETED`, or error states on retry. **Simply creating a UNIQUE table does not complete the entire idempotency protocol**: which transaction writes the result, how long locks are held, and what response the second request receives all require design.

When a transaction deadlocks or encounters a serialization failure, the entire business operation can be retried **if it is safe to repeat**. Bound the attempt count, add appropriate backoff, and inspect DBMS-specific error codes. Never unconditionally retry every `SQLException`, especially constraint violations, bad data, or permission errors.

If a concurrent transaction sends an email or calls a payment gateway, a database rollback **cannot undo** the external call already made. Consider an outbox mechanism, processing state, idempotency, and compensation capabilities. Java locks and DB locks do not automatically create distributed transactions.

## 12. Testing at the Right Scope: Using Multiple Independent Connections

Tests that only spawn multiple threads calling a `synchronized` method inside one JVM do not prove the application behaves correctly when deployed across multiple replicas.

To reproduce a read–compute–write lost update in PostgreSQL, prepare the `products` test table and set `stock = 10`. Open two independent SQL sessions:

| Step | Session A | Session B |
| --- | --- | --- |
| 1 | `BEGIN ISOLATION LEVEL READ COMMITTED;` | `BEGIN ISOLATION LEVEL READ COMMITTED;` |
| 2 | `SELECT stock ... WHERE id=101;` → 10 | — |
| 3 | — | `SELECT stock ... WHERE id=101;` → 10 |
| 4 | `UPDATE products SET stock=9 WHERE id=101;` | — |
| 5 | `COMMIT;` | — |
| 6 | — | `UPDATE products SET stock=9 WHERE id=101;` |
| 7 | — | `COMMIT;` |
| 8 | `SELECT stock` → 9 | Business expectation for two deductions: 8 |

Next, reset `stock = 10` and repeat the same schedule with two statements:

~~~sql
UPDATE products
SET stock = stock - 1
WHERE id = 101 AND stock >= 1;
~~~

If both transactions succeed, the final stock is 8. If initial stock is set to 1, only one deduction can update one row; the other must report `0` rows. Each test run must **verify affected row counts, actual commits, and final state**.

When testing the application, widen the scope progressively:

1. **JVM unit tests:** prove shared counters/caches do not suffer race conditions within one instance.
2. **DB integration tests:** run two real connections with a controlled execution schedule, checking commit outcomes, constraints, and updated row counts.
3. **Multiple instances:** send concurrent requests to two independent Java processes sharing the DB; verify the invariant still holds.
4. **Failure tests:** simulate transaction rollbacks, deadlocks, timeouts before/after commit, and resent requests; verify idempotency and no loss of business data.
5. **Load testing:** monitor transaction throughput, p95/p99, lock waits, deadlocks, CPU/IO, and pool saturation; optimize only after correctness is proven.

Experiments must run against isolated test data; never run destructive scenarios against real production data. When a request times out on the client, the commit outcome may be uncertain to the client. API design needs a status/idempotency lookup mechanism rather than assuming the transaction failed.

## 13. Common Misconceptions

**"A method marked `synchronized` keeps DB data safe."** Only true for accesses synchronized by **the same monitor in the same JVM**; it does not lock other processes or database clients.

**"Using an `AtomicInteger` to hold inventory is enough."** An atomic counter protects an in-RAM value; state can diverge from committed DB stock, especially on restarts or across multiple nodes.

**"With `@Transactional`, lost updates cannot happen."** A transaction defines commit/rollback boundaries, yet under common isolation levels, read–compute–write can still overwrite stale values. Atomic conditions, versions, locks, or suitable isolation are required.

**"`SELECT` to check for no duplicates followed by `INSERT` is safe."** Two transactions can both see the data does not yet exist. Put the uniqueness rule in the schema, then handle conflicts intentionally.

**"Just raise every transaction to `SERIALIZABLE`."** `SERIALIZABLE` may fit complex invariants, but requires understanding how the engine detects conflicts, handling retries, and assessing performance impact. Simple invariants are often expressed more clearly via constraints or a conditional `UPDATE`.

**"Row locks protect every future row matching a condition."** Locking existing rows does not automatically guard the result set against phantom-causing inserts; distinguish row-level invariants from set-level invariants.

**"The JVM runs a single instance so Java locks will always suffice."** Deployment context can change: scale-out, batch workers, migration scripts, admin consoles, other services. Persistent data rules should be enforced at the common point every writer must pass through.

## 14. Practice Exercises

**Exercise 1 — Classify the bug.** A singleton Java service holds a `HashMap<Long, String>` written concurrently by multiple HTTP threads; meanwhile, two service instances both read `stock=5`, compute `4`, and write `stock=4`. Identify which bug belongs to JVM thread safety and which belongs to database concurrency. Propose a separate fix for each.

*Hint:* The shared `HashMap` should be redesigned using immutable data, a concurrent structure, or proper synchronization; the stock update needs a DB atomic `UPDATE`/optimistic locking. Merely switching `HashMap` to `ConcurrentHashMap` does not fix the lost update.

**Exercise 2 — Fix the seat reservation flow.** Two people simultaneously book `seat_id=15` for `event_id=730` in tenant 42. Write an appropriate `UNIQUE` schema and a SQL `INSERT` that resolves conflicts. Explain why `SELECT COUNT(*)` before `INSERT` is insufficient.

**Exercise 3 — Define transaction boundaries.** A purchase operation must deduct 1 product, create an order, and record an email-sending event. Identify which changes must be in the same DB transaction, how to check the `UPDATE` row count, and how to use an outbox to process the email upon commit. Explain retrying when the client disconnects after `COMMIT`.

**Exercise 4 — Measure contention.** Use two connections on a test database to execute conditional `UPDATE` concurrently on a product with stock 1. Predict how many `UPDATE` calls return 1 and how many return 0, verify final stock, and explain why `synchronized` on a Java singleton service is insufficient to prove the outcome across two JVMs.

## Key Takeaways

**Thread safety protects the consistency of shared state within the JVM; concurrency control at the data store protects durable invariants across multiple transactions and multiple processes.** A Java application needs both, but they guard different boundaries. When a business rule governs database data, enforce it as close to the data as possible with **constraints, atomic SQL, transactions, locks, or version checks**, then test across multiple connections and multiple instances.
