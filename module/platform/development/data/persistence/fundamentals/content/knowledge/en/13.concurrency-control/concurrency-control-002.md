# The Race Between Read, Condition Check, and Update

In the **Concurrency Control** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, a common persistence-layer bug occurs when a program **reads a value, checks a condition, and then updates**, forgetting that another transaction may have modified the data in between. This is a *check-then-act race* or *time-of-check to time-of-use* (**TOCTOU**) bug on persistent data.

A Java application needs to understand transaction boundaries, data modeling, SQL authoring, and isolation levels to uphold business invariants when multiple requests execute concurrently. The goal of this lesson is to recognize the race, distinguish the anomalies it causes, and choose the right remedy: **conditional updates at the database**, data constraints, pessimistic locking, optimistic locking, or a stronger isolation level.

## 1. Where Does the Problem Begin?

Suppose inventory has only **1 item left**, and customers A and B place orders simultaneously. A commonly seen implementation is:

```java
Product product = repository.findById(productId);
if (product.getAvailable() >= 1) {
    repository.updateAvailable(productId, product.getAvailable() - 1);
    orderRepository.createOrder(productId, customerId);
}
```

The intent is "only accept an order when stock is available." However, the code executes **three separate steps**:

1. Read the available quantity (`available`).
2. Check `available >= 1` on the value just read.
3. Write the new quantity and create the order.

Between step 2 and step 3, another transaction can still update that very product. The check in Java is only true **at the time of reading**, not a guarantee for the subsequent write.

### 1.1. Interleaved Execution Schedule

Initially `available = 1`:

| Time | Request A | Request B | DB Stock |
| --- | --- | --- | ---: |
| T0 | — | — | 1 |
| T1 | `SELECT available` → 1 | — | 1 |
| T2 | — | `SELECT available` → 1 | 1 |
| T3 | Check `1 >= 1` → true | — | 1 |
| T4 | — | Check `1 >= 1` → true | 1 |
| T5 | `UPDATE ... SET available = 0` | — | 0 |
| T6 | — | `UPDATE ... SET available = 0` | 0 |
| T7 | Create order A | Create order B | 0, yet **2 orders** exist |

The final stock is non-negative, yet the system accepted two orders for a single item. A `CHECK (available >= 0)` constraint **fails to catch** this business bug because both updates write `0`.

```mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Database
    participant B as Request B
    A->>DB: SELECT available → 1
    B->>DB: SELECT available → 1
    A->>A: Check sufficient stock
    B->>B: Check sufficient stock
    A->>DB: UPDATE available = 0
    B->>DB: UPDATE available = 0
    A->>DB: INSERT order A
    B->>DB: INSERT order B
    Note over DB: Both orders consume the same single unit of stock
```

The diagram shows a **possible** execution schedule; it does not imply every DBMS or isolation level permits that same schedule to complete. For instance, `SERIALIZABLE` may abort one transaction. The takeaway is that read-then-check code in Java **provides no concurrency guarantees on its own**.

## 2. Distinguishing Error Types in the Race

| Phenomenon | What Happens | Example | Root Cause |
| --- | --- | --- | --- |
| **TOCTOU / check-then-act** | Condition holds at read time but may no longer hold at write time | Two customers both see stock available | Checking and acting are not a single atomic step |
| **Lost update** | A write based on stale data overwrites another write's effect | Two increments turn 5 into 6 instead of 7 | Writing back a value computed from a stale read |
| **Overselling / invariant violation** | Final state or business side effects exceed limits | One unit of inventory sold twice | No mechanism constraining request acceptance |
| **Write skew** | Two transactions read a shared aggregate condition but update different rows, jointly breaking an invariant | Two doctors simultaneously take themselves off call | Multi-row condition is unprotected by suitable locking/control |
| **Duplicate creation** | Two requests both check "does not exist," then both insert | Two accounts share the same username | "Checking beforehand" does not replace `UNIQUE` |

A single bug can span multiple categories. The overselling schedule in section 1 takes the **shape of a lost update** on stock, yet the most critical consequence is **both orders being accepted**. Fixing the overwrite without gating order creation can still allow the invariant to break.

### 2.1. Is a Relative `UPDATE` Enough?

Compare two SQL statements:

```sql
-- Overwriting with a value computed in Java from stale data:
UPDATE products SET available = 0 WHERE id = 101;

-- Mutating relative to the current value in the DB:
UPDATE products SET available = available - 1 WHERE id = 101;
```

The second statement avoids the lost-update overwrite of the first on engines that serialize write conflicts properly, yet **still does not check if stock is sufficient**. If two transactions both subtract one from `1`, the result could drop to `-1` without a constraint. With `CHECK (available >= 0)`, one statement may fail, forcing the application to handle the error and roll back related changes.

To check the condition and update in **the same DB operation**, the condition must be placed directly inside the data-modifying statement.

## 3. Preferred Approach When Possible: Conditional SQL Update

A simple inventory table used in the PostgreSQL examples:

```sql
CREATE TABLE products (
    id        BIGINT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

INSERT INTO products (id, available) VALUES (101, 1);
```

The way to preserve the **no-overselling** invariant is:

```sql
UPDATE products
   SET available = available - 1
 WHERE id = 101
   AND available >= 1;
```

The application must inspect the **updated row count**:

- `1` row: one stock deduction succeeded; other business steps can proceed within the **same transaction**.
- `0` rows: product not found or insufficient stock; do not create a successful order.
- DB error: handle by error code and roll back the transaction if needed; do not treat it as a successful order.

In PostgreSQL under `READ COMMITTED`, if two transactions concurrently `UPDATE` the same row, one transaction may wait for the other and then **re-evaluate the `WHERE` condition** against the new row version. With `available = 1`, one statement succeeds and the other updates `0` rows (assuming the first commits). In other DBMSs or isolation levels, conflicts may raise an error instead of returning `0`; the application must handle both cases properly.

```sql
-- Parameterized for an order requesting qty units:
UPDATE products
   SET available = available - :qty
 WHERE id = :product_id
   AND available >= :qty;
```

The application must validate `qty > 0` before executing to prevent subtracting negative amounts; constraints or suitable DB data types can add another layer of defense. Use `UPDATE ... RETURNING available` in PostgreSQL if you need the new stock count **only when the statement actually updates a row**.

### 3.1. Being Eligible to Deduct Stock Does Not Mean Order Creation Is Already Safe

Stock deduction and order insertion must belong to the **same transaction** to avoid deducting stock while order creation fails:

```text
BEGIN
    UPDATE products
       SET available = available - :qty
     WHERE id = :product_id AND available >= :qty
    → require exactly 1 row

    INSERT INTO orders(request_id, product_id, quantity, ...)
    VALUES (:request_id, :product_id, :qty, ...)
COMMIT
```

If the `INSERT` fails, the stock deduction must roll back as well. If the client loses connection during commit, the state may be **indeterminate on the client side**; never automatically rerun the operation without reconciling a unique request ID and idempotency design.

### 3.2. When Is a Condition Inside `UPDATE` Sufficient?

This pattern fits when the invariant can be expressed on the **row being updated**, such as non-negative balance, non-negative stock, or status currently being `PENDING` before transitioning to `PAID`:

```sql
UPDATE orders
   SET status = 'PAID'
 WHERE id = :order_id
   AND status = 'PENDING';
```

Affected rows must be checked: returning `0` means the order already transitioned or does not exist. For invariants involving **multiple rows, record counts, or external resources**, a single-row `UPDATE` may not suffice; consider appropriate locks, constraints, serialization, or data modeling.

## 4. Optimistic Locking: Detecting Changed Data

**Optimistic locking** fits when contention is relatively rare and the application can detect changes and reload/retry. Instead of holding locks while the application reads, processes, and writes, each row carries a version field.

```sql
ALTER TABLE products
ADD COLUMN version BIGINT NOT NULL DEFAULT 0;
```

Basic flow:

1. Read `id`, `available`, and `version` of the product. Suppose version is `7`.
2. Compute using the data read.
3. On write, require `version` to still be `7`, while incrementing version to `8`.
4. Check the updated row count. If `0`, the data no longer matches the initial condition; re-read or report a conflict, **never pretend the write succeeded**.

```sql
-- Both condition variants are evaluated at UPDATE time.
UPDATE products
   SET available = available - :qty,
       version = version + 1
 WHERE id = :product_id
   AND version = :version_read
   AND available >= :qty;
```

With `available = 1` and `version = 7`, both actors read version `7`. The first updates to `available = 0`, `version = 8`. The second cannot succeed with the stale version; the result is `0` rows (or a conflict error depending on the DB/isolation level).

Compared to `UPDATE ... AND available >= :qty` in section 3, the `version` check detects **every change participating in version increments**, not just stock changes. However, it can also cause extra conflicts from edits unrelated to the inventory rule. When you only need to decrement if stock is sufficient, a conditional `UPDATE` is usually simpler.

**Key rule:** every write path that can alter the relevant data must increment the version consistently. If another script or repository updates directly without incrementing version, optimistic locking can be defeated.

### 4.1. JPA/Hibernate Connection

With JPA, you can declare a `@Version` field:

```java
@Entity
public class Product {
    @Id
    private Long id;

    @Version
    private Long version;

    @Column(nullable = false)
    private int available;

    // Getters, setters, and constructors omitted.
}
```

The provider can generate `UPDATE` statements with a version predicate. Upon detecting a conflict, it typically throws something like `OptimisticLockException` (or a corresponding Spring-translated exception). The error can occur at `flush` or commit time, not necessarily on the Java line mutating the field. A failed transaction must roll back; to retry, **start a new transaction and re-read the data**, avoiding retrying with an entity holding the stale version.

`@Version` does not automatically enforce inventory rules if the application does not validate quantities properly; business predicates and corresponding DB constraints must still be in place. Bulk JPQL/SQL updates and write paths outside the ORM must also be designed not to bypass versioning.

## 5. Pessimistic Locking: Locking Rows Before Checking

**Pessimistic locking** uses database-managed locks so conflicting transactions cannot concurrently mutate protected rows without coordination. In PostgreSQL, an illustrative pattern is:

```sql
BEGIN;

SELECT available
FROM products
WHERE id = 101
FOR UPDATE;

-- Application checks available and decides whether to place the order.
UPDATE products
   SET available = available - 1
 WHERE id = 101;

INSERT INTO orders (request_id, product_id, quantity)
VALUES ('11111111-1111-1111-1111-111111111111', 101, 1);

COMMIT;
```

**Do not execute the final two statements unconditionally**: only deduct stock and create the order if the read under the lock confirms sufficient inventory. When the row is already locked by another transaction, `SELECT ... FOR UPDATE` may have to wait for that transaction to finish. After acquiring the lock, the transaction reads data according to DB/isolation rules before evaluating the condition.

Pitfall to avoid: if `SELECT ... FOR UPDATE` runs with `autoCommit = true` and the transaction ends immediately after the `SELECT`, the lock no longer protects the Java check/update phase. For the lock to take effect, **`SELECT`, check, and `UPDATE` must occur within one continuous transaction**, using the exact same connection/transaction.

### 5.1. When Should You Lock First?

Pessimistic locking is useful when you must read multiple fields and make complex decisions, when contention is high, or when you must guarantee a processing order over an identified set of rows. For example:

- Updating multiple related columns of the same account.
- Transferring funds by locking accounts in a consistent ID order.
- Claiming a job row without two workers picking up the same item (some DBs support `SKIP LOCKED` for queues).

However, prolonged locks increase wait times, deadlocks, and connection occupancy. When you simply need "deduct quantity if sufficient," **a conditional `UPDATE`** is usually cleaner and easier to operate than selecting and locking upfront.

`SELECT ... FOR UPDATE` only locks rows that actually match according to DB rules; it **does not automatically protect conditions over rows that do not yet exist**. To forbid two orders from sharing a unique code, a `UNIQUE` constraint is needed—not just searching first and locking an empty result set.

## 6. Checking "Does Not Exist" Before `INSERT` Is Also a Race

Suppose two requests both try to create the username `"linh"`:

```text
T1: SELECT 1 FROM users WHERE username = 'linh'  → not found
T2: SELECT 1 FROM users WHERE username = 'linh'  → not found
T1: INSERT username='linh'
T2: INSERT username='linh'
```

Without a database constraint, two duplicate records can be created. Even if checked inside a `@Transactional` service, one transaction does not necessarily see uncommitted changes from another, so both can pass the `SELECT`.

**Put the invariant in the DB**:

```sql
CREATE TABLE users (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username VARCHAR(100) NOT NULL UNIQUE
);
```

Then attempt `INSERT` directly and handle unique conflicts. In PostgreSQL, you can use:

```sql
INSERT INTO users (username)
VALUES ('linh')
ON CONFLICT (username) DO NOTHING
RETURNING id;
```

If one row is returned, the application created the user. If no row is returned, the duplicate value already exists, and you can report "username already taken." If you need to update on conflict, consider `ON CONFLICT ... DO UPDATE` with explicit business rules; do not assume every duplicate record should be overwritten.

**Lesson:** pre-checking is helpful for early user feedback, but **does not replace constraints**. For set-based uniqueness invariants, prefer database constraints (`UNIQUE`, `CHECK`, foreign keys, or DB-specific constraints). Some complex invariants require changing the data model, locking a representative row, or stronger transaction isolation.

## 7. Multi-Row Invariants: The Write Skew Phenomenon

Suppose a hospital requires **at least one doctor on call at all times**, and doctors A and B are both currently on call. Each wants to go off call, so the application checks how many remain on call before updating **their own** row:

```text
Initial state: A = on_call, B = on_call

T1 reads COUNT(on_call) = 2
T2 reads COUNT(on_call) = 2
T1 sees someone else remains → UPDATE A = off_call
T2 sees someone else remains → UPDATE B = off_call

Final result: nobody is on call.
```

Both transactions **write to two different rows**, so mechanisms that merely prevent two writers from overwriting the same row may fall short. This is *write skew*: each transaction sees the overall condition as valid under its snapshot, yet combining both changes breaks the invariant.

Remedies depend on the data model and DB:

1. Convert the rule into an operation on **one representative row** (e.g., an on-call count row) and perform a conditional check/update, provided the representative row is maintained consistently.
2. Lock **all rows involved in the decision** upfront in a consistent order and hold the locks until checks/writes complete.
3. Use **`SERIALIZABLE`** when the DB detects non-serializable schedules, and **retry the entire transaction** on serialization errors.
4. Design a constraint or DB-level enforcement mechanism where feasible.

Note that a regular `SELECT COUNT(*)` does not lock all changes to the dataset, and even `SELECT ... FOR UPDATE` has limitations when conditions involve non-existent rows. No universal row-locking statement protects every aggregate condition.

## 8. Do Transaction Isolation Levels Solve the Race?

The **isolation level** dictates which states transactions can observe and which anomalies the database permits. However, adding `@Transactional` or starting a transaction **does not automatically** turn the three steps "read → check → write" into an atomic operation with respect to business rules.

| SQL Isolation Level | Practical View on Races | What to Verify |
| --- | --- | --- |
| `READ UNCOMMITTED` | May allow reading uncommitted changes depending on DB; some engines enforce stronger guarantees | Never assume the same isolation level behaves identically across all DBs |
| `READ COMMITTED` | Prevents dirty reads; each statement can see newer committed state than the prior statement | Reading/checking first then writing still leaves a gap between statements |
| `REPEATABLE READ` | Reads can observe a steadier snapshot; exact guarantees vary by DB | A stable snapshot does not mean multi-row invariants are always protected |
| `SERIALIZABLE` | Outcome of completed transactions matches a serial schedule per DB rules | Transactions can be aborted on conflict; callers must handle retries |

PostgreSQL examples:

- Under `READ COMMITTED`, `UPDATE ... WHERE available >= :qty` on a single row is synchronized by the database against competing updates, re-evaluating the condition when needed. This is what prevents two requests from both successfully deducting the same single unit.
- Under `REPEATABLE READ`, PostgreSQL provides snapshot isolation and can raise a serialization error if a transaction tries to update a row already modified by another transaction after the snapshot; however, multi-row invariants can still suffer write skew.
- Under `SERIALIZABLE`, PostgreSQL can detect dependencies causing non-serializable schedules and abort one of the transactions. The application must have a strategy to **retry the entire transaction** on SQLSTATE `40001`.

The notes above explicitly reference **PostgreSQL** because MySQL/InnoDB, SQL Server, and Oracle differ in locking, snapshots, and conflict behavior. Never deduce an exact execution schedule solely from an isolation level's name without checking the documentation and actual queries of your DBMS.

**`SERIALIZABLE` does not mean every request will succeed:** it can reject transactions to preserve correctness. Moreover, business logic must still fully enforce conditions and handle retries properly; serialization does not invent constraints the application never defined.

## 9. Java JDBC Example: Checking and Writing in the Same Transaction

The following example uses a **conditional `UPDATE`** to decide whether to accept an order, then inserts the order record on the **same JDBC connection**. SQL statements use PostgreSQL syntax; parameter names like `:qty` in earlier sections were illustrative notation, while actual JDBC uses `?`.

Additional order schema:

```sql
CREATE TABLE orders (
    request_id UUID PRIMARY KEY,
    product_id BIGINT NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
```

`request_id` identifies a logical business request, allowing the database to reject creating two orders with the same ID. Java code:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;
import java.util.UUID;
import javax.sql.DataSource;

public final class ReservationService {
    private final DataSource dataSource;

    public ReservationService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean reserve(long productId, int qty, UUID requestId)
            throws SQLException {
        if (qty <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        Objects.requireNonNull(requestId, "requestId");

        try (Connection c = dataSource.getConnection()) {
            // Assumes DataSource supplies connections outside any transaction
            // and configured with autoCommit=true.
            if (!c.getAutoCommit()) {
                throw new SQLException("Expected autoCommit=true");
            }
            c.setAutoCommit(false);

            try {
                int updated;
                String decreaseStock = """
                    UPDATE products
                       SET available = available - ?
                     WHERE id = ? AND available >= ?
                    """;
                try (PreparedStatement ps = c.prepareStatement(decreaseStock)) {
                    ps.setInt(1, qty);
                    ps.setLong(2, productId);
                    ps.setInt(3, qty);
                    updated = ps.executeUpdate();
                }

                if (updated != 1) {
                    c.rollback();
                    return false; // Insufficient stock or product not found.
                }

                String createOrder = """
                    INSERT INTO orders(request_id, product_id, quantity)
                    VALUES (?, ?, ?)
                    """;
                try (PreparedStatement ps = c.prepareStatement(createOrder)) {
                    ps.setObject(1, requestId);
                    ps.setLong(2, productId);
                    ps.setInt(3, qty);
                    ps.executeUpdate();
                }

                c.commit();
                return true;
            } catch (SQLException | RuntimeException failure) {
                try {
                    c.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
            // try-with-resources closes the caller's logical connection.
        }
    }
}
```

### 9.1. Why Does the Result of `executeUpdate()` Matter?

`executeUpdate()` returns the number of affected rows for a simple `UPDATE` targeting an identified row. The application must only consider stock deducted when the result is exactly `1`. The `0` case is **a business branch to handle**; you cannot proceed to create an order simply because the statement threw no exception.

Putting the update and order creation in the same transaction handles the case of **deducting stock followed by a failing `INSERT`**: rolling back must revert both steps to the state prior to the transaction. In the sample code, `Connection` belongs to the service; each `PreparedStatement` belongs to its own `try-with-resources` block. Never hand this connection to other threads or a repository that might commit/close it on its own.

### 9.2. Limitations Regarding Idempotency and Commit Status

`PRIMARY KEY (request_id)` prevents creating two records with the same ID, and a duplicate-key error causes the new transaction to roll back the stock deduction just performed. However, the example **does not complete a full idempotent response policy**: when replaying an old request, if stock is now empty, the method might return `false` before checking whether the ID was already processed successfully; if stock still exists, the duplicate key throws an exception. A real application must look up the **persisted request status** and return the existing result after verifying the request ID matches the same business payload.

When an error occurs during or after `commit()`, the client may not know whether the database committed or not. Calling `rollback()` does not prove the transaction failed to commit. Before retrying with the same `requestId`, the caller must reconcile status in the DB; this status-read operation should be designed to match the retry mechanism and system availability requirements.

### 9.3. Using Spring and JPA

With Spring, you can place `@Transactional` on the service and use `JdbcTemplate.update(...)` or a JPA repository coordinated by the transaction manager. You must still ensure **updated row counts are checked** or `OptimisticLockException` is handled, rather than relying solely on the annotation:

```java
@Transactional
public void reserveProduct(long productId, int qty) {
    if (qty <= 0) {
        throw new IllegalArgumentException("Quantity must be positive");
    }

    int changed = jdbcTemplate.update(
        "UPDATE products SET available = available - ? " +
        "WHERE id = ? AND available >= ?",
        qty, productId, qty
    );
    if (changed != 1) {
        throw new IllegalStateException("Insufficient stock");
    }

    // Call repository to insert order within the same Spring transaction.
}
```

If code catches the exception above and **swallows it** so the `@Transactional` method returns normally, the transaction manager may commit earlier changes (depending on rollback-only state and configuration). Let errors trigger rollback or explicitly mark rollback-only according to business rules.

## 10. Testing the Race with Two Real Transactions

Concurrency bugs often **do not appear** in unit tests that call repository methods sequentially or mock the database. You need integration tests using two independent connections/transactions against a DB matching the real runtime environment.

### 10.1. Experiment with Two PostgreSQL Sessions

Reset product `101` with `available = 1` in a test environment. Open two independent SQL sessions with isolation `READ COMMITTED`.

Session A:

```sql
BEGIN;

UPDATE products
   SET available = available - 1
 WHERE id = 101 AND available >= 1;
-- 1 row updated; do not COMMIT yet to keep the transaction open.
```

Before A commits, Session B starts:

```sql
BEGIN;

UPDATE products
   SET available = available - 1
 WHERE id = 101 AND available >= 1;
-- May wait for the lock held by Session A.
```

Then run `COMMIT` in Session A. Session B resumes and, per PostgreSQL `READ COMMITTED` behavior, re-evaluates the condition against the appropriate data. With `available = 0`, Session B updates **0 rows**. End Session B with `ROLLBACK` or `COMMIT` (since no changes occurred) and confirm stock remains `0`.

If you replace the statement with `UPDATE products SET available = 0 WHERE id = 101` in both sessions, **both updates can report success**, leaving stock at `0`. This illustrates why "the SQL statement ran successfully" and "the order was validly accepted" are two different things.

### 10.2. Testing at the Java Layer

Test scenarios should verify:

1. Initialize a product with `available = 1`.
2. Launch two concurrent calls to `reserve(productId, 1, requestId)` with **two different `requestId` values**, using two separate connections.
3. After both complete, exactly **one** request gets the item, stock equals `0`, and only **one** order record exists.
4. Simulate a failure at the `INSERT orders` step after deducting stock: the transaction must roll back and stock must not be lost.
5. Send two requests with the **same** `requestId`: the DB must not contain two records with that ID; the application must handle the repeated result per the idempotency policy.

`CountDownLatch` or `CyclicBarrier` can synchronize the start of two Java tasks, though **starting at the same time does not guarantee reproducing every faulty schedule**. To test a broken read–check–write pattern, deliberately place a synchronization barrier **after both transactions have read** and before they write. For the conditional `UPDATE` pattern, observe both the affected row count and the durable post-commit state.

In concurrency tests, use a real database or an environment matching locking/isolation semantics, set timeouts so tests do not hang indefinitely, and always close connections/transactions. An in-memory mock DB may not share the same locking and snapshot behavior as your deployment DB.

## 11. Choosing a Solution by Invariant Shape

| Problem | Typically Preferred Solution | Do Not Overlook |
| --- | --- | --- |
| Deduct stock if sufficient | `UPDATE ... SET available = available - ? WHERE available >= ?`, check affected rows | Same transaction as order write; `CHECK` guarding data |
| Transition `PENDING` → `PAID` exactly once | Conditional `UPDATE` with old status | Avoid duplicating external side effects on retry |
| Save an object at risk of edits while user edits a form | Optimistic locking with `version` / JPA `@Version` | Every write path maintains version; explicit conflict handling |
| Read multiple fields then run a sequence of updates needing a stable row | `SELECT ... FOR UPDATE` and short transaction | Consistent lock order, deadlocks, connection pool |
| Allow only one username / request ID | `UNIQUE`, `INSERT`, handle duplicate-key conflict | Checking "not exists" before `INSERT` is insufficient |
| Invariant spanning aggregates of multiple rows | Constraints or redesigned model; proper locking; `SERIALIZABLE` when needed | Write skew, phantoms, serialization failures, retries |
| Syncing DB with external API / message broker | Outbox, idempotency, and suitable business coordination | DB transactions do not roll back external systems |

**No single measure solves every race.** A conditional `UPDATE` on a single row is usually the most direct option when the invariant can be expressed on that row. `UNIQUE` is the right line of defense for uniqueness. When conditions depend on multiple rows or long-lived state, you must combine data modeling, isolation levels, and transaction management.

### 11.1. Mistakes to Avoid

- **Believing `@Transactional` locks every read automatically.** The annotation defines transaction scope; protection depends on SQL, isolation, and locking mechanisms.
- **Relying on Java `synchronized` to prevent DB races.** It only synchronizes within the corresponding object/JVM; multiple app instances, other workers, or SQL outside the app do not share that lock.
- **Checking a condition with `SELECT`, then running an unconditional `INSERT`/`UPDATE`.** The gap between the two SQL statements allows data to change.
- **Ignoring affected row counts.** An `UPDATE` affecting `0` rows does not mean success.
- **Keeping a transaction open during external API calls or user waits.** This lengthens lock/connection hold times without providing atomicity for external systems.
- **Retrying only the final SQL statement after a deadlock or serialization failure.** Many DBMSs require rolling back and rerunning the **entire transaction** with fresh reads.
- **Retrying blindly when the commit outcome is unknown.** Use durable idempotency keys / request IDs and query state before deciding to rerun.

## 12. Workflow When Reviewing a Read–Check–Update Snippet

When reviewing Java persistence code, follow this sequence:

1. **State the business invariant explicitly.** For example, `available >= 0` *and* total accepted orders must not exceed sellable stock.
2. **List all SQL statements and data read points.** Distinguish data read for display from data used to decide an update.
3. **Trace an interleaved schedule of at least two transactions.** Have both read the initial state before either writes; check whether the validated condition can be invalidated.
4. **Move the check to where it can execute atomically.** If the invariant is on one row, try a conditional `UPDATE`; if uniqueness, add `UNIQUE`; if versioned, use compare-and-swap.
5. **Define transaction boundaries.** Group statements that must commit/roll back together; identify which layer owns the connection and error handling.
6. **Review multi-row contention and isolation.** Check for write skew, lock ordering, wait costs, deadlocks, and retries.
7. **Verify with concurrent integration tests.** Conclude only after verifying both final DB state and per-request responses on a DB matching production.

### Self-Check

**Question 1.** One item remains in stock; two requests both read `1` and then run `UPDATE products SET available = 0`. Is `CHECK (available >= 0)` enough to stop two orders from being accepted?

**Hint:** No. Final stock is `0`, so the constraint remains satisfied. You need a predicate on the update statement and must only create an order if the stock deduction succeeded.

**Question 2.** Why can `UPDATE products SET available = available - 1 WHERE id = ?` still be wrong?

**Hint:** The statement avoids computing from a stale read, yet lacks `AND available >= 1`; if two transactions both subtract, stock could go negative or the second statement could hit a constraint error.

**Question 3.** Two users simultaneously want to create the username `linh`. Why shouldn't you rely solely on `SELECT` before `INSERT`?

**Hint:** Both transactions can observe it does not yet exist. Put `UNIQUE` in the DB and handle duplicate-key errors; pre-checking only improves UX and does not guarantee uniqueness.

**Question 4.** Two doctors both take themselves off call after each sees two doctors on call. Is locking only the doctor row being modified sufficient?

**Hint:** Not necessarily. Both transactions update different rows. You must guard the overall condition via constraint design, locking all relevant rows, or `SERIALIZABLE` with retry handling.

**Question 5.** `@Version` or a conditional `UPDATE` reports `0` affected rows. Should you ignore it and treat it as success?

**Hint:** No. It signals the data changed or no longer satisfies the condition. The application must report a conflict/out-of-stock or re-read and retry in a new transaction when safe.

**Key takeaway:** **A valid read at one point in time does not grant permission to write at a later point.** To eliminate races between reading, checking, and updating, express invariants in the database, force the write step to confirm the condition still holds, then inspect the result and manage all changes within an appropriate transaction boundary.
