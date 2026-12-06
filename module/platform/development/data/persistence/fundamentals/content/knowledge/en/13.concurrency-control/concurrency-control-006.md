# Atomic Increment and Decrement Operations at the Store

When two requests simultaneously increment page views, deduct inventory, or update a balance, having each request read a value and write back a Java-computed result can lose updates. The fundamental fix is to **move the increment/decrement into the storage statement itself**: ask the database to compute from the current value and apply the update as an atomic unit. For conditional business rules, put both the **condition check and the modification** into the same operation.

This lesson belongs to the **Concurrency Control** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Within persistent storage for Java applications, learners need to master data modeling, queries, transactions, isolation, and conflict handling; and know how to design persistence boundaries to prevent race bugs, handle connection failures, and optimize load. This lesson focuses on numeric increments/decrements in relational databases, illustrated with **PostgreSQL, JDBC, and Spring**. A closing section compares them with atomic operations in key-value stores such as Redis; guarantees of each store must be verified separately.

## 1. Learning Objectives

After this lesson, learners can:

- Explain the **lost update** bug caused by read–compute–write outside the database.
- Write **`UPDATE counter = counter + delta`** and **`UPDATE stock = stock - amount WHERE stock >= amount`** for atomic increments/decrements in a single statement.
- Understand the role of row locks, isolation levels, and **affected row counts** when two requests modify the same row concurrently.
- Distinguish the atomicity of **a single `UPDATE` statement** from the atomicity of **multiple SQL statements in one transaction**.
- Implement operations with **`PreparedStatement`** or **`JdbcTemplate`**, handling duplicate requests, connection failures, constraints, and performance limits.
- Recognize when an in-store increment/decrement alone is insufficient to protect a business rule spanning multiple rows or multiple systems.

## 2. Why Can Read–Compute–Write in Java Lose Updates?

Suppose a statistics record currently has **views = 5**. Two requests A and B both want to increment by 1. An error-prone implementation:

~~~java
long current = repository.findViews(articleId); // SELECT views
long next = current + 1;
repository.updateViews(articleId, next);        // UPDATE views = ?
~~~

These operations can interleave as follows:

~~~text
Time               Request A                      Request B
   1               SELECT -> 5
   2                                              SELECT -> 5
   3               Compute 5 + 1 = 6
   4                                              Compute 5 + 1 = 6
   5               UPDATE views = 6
   6                                              UPDATE views = 6
Result             views = 6, whereas two increments should yield 7
~~~

**Lost updates** happen because each request writes an **absolute value computed from a stale read**. Even though each `UPDATE` executes atomically on its own, the full **`SELECT` → compute in Java → `UPDATE`** sequence is not automatically atomic. Turning on transactions without suitable isolation or locking does not necessarily fix this bug either.

An alternative moves the increment into the data store:

~~~sql
UPDATE article_stats
SET views = views + 1
WHERE article_id = 42;
~~~

When two requests execute this statement on the same row in PostgreSQL, updates coordinate via locking and row-version management. The subsequent update does not overwrite a client-computed **6**; instead, it performs the addition relative to the appropriate row version when its turn arrives. With both updates committing and no other edits, **5** becomes **7**.

Crucially, **the arithmetic lives inside the `UPDATE`**: **`SET views = views + 1`**, not merely moving addition from one Java method to a repository method that still sends **`SET views = :oldValuePlusOne`**.

## 3. What Does "Atomic" Mean in Increment/Decrement Operations?

An atomic operation is observed as a single change without exposing half-finished state within the storage engine's guarantees. For an **`UPDATE`** statement in a transactional relational database:

- Changes within the statement are atomic with respect to the current transaction: if the statement fails, it leaves no half-applied changes from that statement.
- When multiple transactions update **the same row**, the DBMS coordinates writes so two valid increments do not accidentally overwrite one another like the read–compute–write example.
- If the statement runs under **auto-commit**, a successful update normally commits at the statement boundary; inside an explicit transaction, the change **is not durable until `COMMIT`**.
- Atomicity does not guarantee the client learns the outcome if the network drops while receiving the commit response; that is the **indeterminate outcome** and **idempotency** problem.

**Distinguish three scopes of guarantees:**

| Scope | Example | What Is Protected |
| --- | --- | --- |
| Single SQL statement updating one row | **`SET quantity = quantity - 1`** | One modification on that row |
| Single SQL statement updating multiple rows | **`UPDATE ... WHERE ...`** | Atomicity of the whole statement in the transaction, even when rows exceed 1 |
| Multiple SQL statements in one transaction | Debit source, credit target, write history | All steps commit/roll back together when participating in the same transaction |

Thus, when merely incrementing a counter, one `UPDATE` can suffice. When you must also create an order or write an audit record, you need a broader transaction boundary.

## 4. Incrementing a Counter in SQL

Suppose the table is:

~~~sql
CREATE TABLE article_stats (
    article_id BIGINT PRIMARY KEY,
    views BIGINT NOT NULL DEFAULT 0 CHECK (views >= 0)
);

INSERT INTO article_stats(article_id, views)
VALUES (42, 5);
~~~

Increment by one:

~~~sql
UPDATE article_stats
SET views = views + 1
WHERE article_id = 42;
~~~

Increment by variable **delta**:

~~~sql
UPDATE article_stats
SET views = views + :delta
WHERE article_id = :articleId;
~~~

This is named-parameter notation common in Spring, not raw SQL you can pass straight through plain JDBC. In JDBC, replace parameters with **`?`**. **`delta`** must be validated: if the operation only permits increments, require **`delta > 0`**; if both increments and decrements are allowed, guard lower and upper bounds.

PostgreSQL allows returning the **post-update** value:

~~~sql
UPDATE article_stats
SET views = views + 1
WHERE article_id = 42
RETURNING views;
~~~

With the sample table's existing row, the statement returns one row with the new value. **`RETURNING`** avoids sending a separate `SELECT` just to read back the update result. However, inside an uncommitted transaction, the returned value can still be rolled back.

If the use case only counts events and **does not require exact per-event precision** (such as ad impressions unrelated to billing), batching may be acceptable. If the count is strictly constrained business data, also consider duplicate requests, durability, bounds, and reconciliation.

## 5. Conditional Decrement: Checking and Subtracting Together

A plain decrement:

~~~sql
UPDATE inventory
SET available = available - 1
WHERE tenant_id = 10 AND product_id = 1001;
~~~

is insufficient when business rules forbid negative inventory. When two buyers race for the last unit, you must ensure **enough stock remains** and subtraction happen as one operation:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE tenant_id = :tenantId
  AND product_id = :productId
  AND available >= :quantity;
~~~

This pattern has three parts that belong together:

1. **Identify the exact row** by business key, including tenant if the app partitions data by tenant.
2. **Subtract relative to current DB value** via **`available = available - :quantity`**.
3. **Check the bound inside `WHERE`** via **`available >= :quantity`**.

The application must inspect the **updated row count**. If (**`tenant_id, product_id`**) is unique, expected results are:

| Updated Row Count | Interpretation |
| --- | --- |
| **`1`** | Deducted successfully in the current transaction; if uncommitted, it can still roll back |
| **`0`** | No matching row—either missing item or insufficient stock |
| **Greater than `1`** | Violates uniqueness assumption; inspect data model and `WHERE` clause |

Never rely solely on a boolean returned by an API to assume an order is confirmed. Inside a multi-step transaction, an `UPDATE` returning **`1`** only means the stock-deduction step **ran**, not that **the entire transaction committed**.

### 5.1. Schema Guarding Invariants

In PostgreSQL, you can start with:

~~~sql
CREATE TABLE inventory (
    tenant_id  BIGINT NOT NULL,
    product_id BIGINT NOT NULL,
    available  BIGINT NOT NULL DEFAULT 0,
    reserved   BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, product_id),
    CHECK (available >= 0),
    CHECK (reserved >= 0)
);
~~~

For **reserving** rather than selling immediately, one `UPDATE` can move units from **`available`** to **`reserved`**:

~~~sql
UPDATE inventory
SET available = available - :quantity,
    reserved  = reserved + :quantity
WHERE tenant_id = :tenantId
  AND product_id = :productId
  AND available >= :quantity
RETURNING available, reserved;
~~~

In PostgreSQL, right-hand expressions of **`SET`** in the same `UPDATE` evaluate against the row's pre-update values, so **`reserved + quantity`** and **`available - quantity`** produce a consistent transfer on the row. The two `CHECK` constraints stop negative values at the DB layer, even from other write paths. If integers exceed **`BIGINT`** range, PostgreSQL raises an error; never assume every DBMS handles integer overflow identically.

The SQL snippets using **`:quantity`** are parameterized placeholders, not ready-to-paste `psql` literals; replace them with driver parameters or test literals when running. Validate **`quantity > 0`** in the application; **`available >= quantity`** with negative quantity would permit behavior opposite to intent.

## 6. Two Concurrent Requests Buying the Last Unit

Suppose **`inventory.available = 1`**, and two users both request deducting **`1`** on the same row. Under PostgreSQL **`READ COMMITTED`**, one possible schedule is:

~~~text
Session T1                             Session T2
BEGIN;
UPDATE ... available >= 1;
  --> updates 1 to 0, holds lock
                                       BEGIN;
                                       UPDATE ... available >= 1;
                                         --> waits on row lock
COMMIT;
                                       Re-evaluates on new version
                                       --> available = 0; updates 0 rows
                                       COMMIT;

Outcome: available = 0, only one purchase accepted.
~~~

You can reproduce this on two independent PostgreSQL connections using the schema from section 5:

**Test setup:**

~~~sql
INSERT INTO inventory(tenant_id, product_id, available, reserved)
VALUES (10, 1001, 1, 0);
~~~

**Session T1:**

~~~sql
BEGIN ISOLATION LEVEL READ COMMITTED;

UPDATE inventory
SET available = available - 1
WHERE tenant_id = 10
  AND product_id = 1001
  AND available >= 1
RETURNING available;
-- Returns 0, do not COMMIT yet.
~~~

**Session T2, executed while T1 still holds the transaction open:**

~~~sql
BEGIN ISOLATION LEVEL READ COMMITTED;

UPDATE inventory
SET available = available - 1
WHERE tenant_id = 10
  AND product_id = 1001
  AND available >= 1
RETURNING available;
-- May wait for T1 to finish.
~~~

Then **`T1 COMMIT`**. **`T2`** resumes and returns **`0` rows**, because the row version was updated to `available = 0`; **`T2 COMMIT`** finishes the experiment. In PostgreSQL `READ COMMITTED`, when an `UPDATE` waits on another transaction modifying the same row, the `WHERE` predicate can be re-evaluated against the appropriate version once that transaction ends.

Two important notes:

- If T1 executes **`ROLLBACK`** instead of committing, T2's request can update successfully because `available` stays 1.
- Under PostgreSQL **`REPEATABLE READ`** or **`SERIALIZABLE`**, a write conflict like this may produce a **serialization failure** instead of 0 rows; the application must handle the error and retry the whole transaction where appropriate.

This example only proves correctness for **a single row with the condition inside `UPDATE`**. If both transactions must check total stock across multiple warehouses or products, broader concurrency design is required.

## 7. JDBC: Safe Subtraction with `PreparedStatement`

The Java code below uses one **`Connection`** and one `UPDATE`. In auto-commit mode, a successful statement commits upon completion; if the connection already participates in an upper-layer transaction, this operation is one step inside that transaction.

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

    public boolean tryDecrease(
            long tenantId, long productId, long quantity
    ) throws SQLException {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be > 0");
        }

        String sql = """
            UPDATE inventory
            SET available = available - ?
            WHERE tenant_id = ?
              AND product_id = ?
              AND available >= ?
            """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, quantity);
            statement.setLong(2, tenantId);
            statement.setLong(3, productId);
            statement.setLong(4, quantity);

            int rows = statement.executeUpdate();
            if (rows > 1) {
                throw new SQLException(
                        "Updated row count exceeded business key");
            }
            return rows == 1;
        }
    }
}
~~~

Notable points:

- Use **`PreparedStatement`** to bind quantities and IDs; never concatenate user input.
- No prior **`SELECT available`** before subtracting: condition and subtraction live together inside `UPDATE`.
- **`quantity > 0`** is checked upfront; the two-column primary key ensures at most one row per tenant/product pair.
- **`0` rows** is a normal business outcome, not a `SQLException`. The app can report "out of stock," while distinguishing missing items or unauthorized access if security rules require it.
- This snippet is only atomic for **the standalone subtraction**. It **does not** establish a transaction for subsequent steps such as saving an order, reservation, or ledger entry.

When using a connection pool, transaction manager, or framework, know who owns and commits the connection. If a standalone operation defines its own transaction, auto-commit configuration must be managed consistently. Never arbitrarily call **`setAutoCommit(true)`** at the end of a DAO called from a service-layer transaction, as that can commit prematurely outside the intended boundary.

### 7.1. Receiving the New Value via PostgreSQL `RETURNING`

If you need the remaining stock immediately after deduction, use a single query with `RETURNING` instead of a separate `UPDATE` then `SELECT`:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE tenant_id = :tenantId
  AND product_id = :productId
  AND available >= :quantity
RETURNING available;
~~~

In JDBC with PostgreSQL, execute the query and inspect the **`ResultSet`**. No result row means the `UPDATE` affected no matching row. The `RETURNING` value reflects the current transaction's state; the transaction can still roll back afterward. `RETURNING` syntax and APIs vary across DBMSs.

## 8. When Creating an Order Must Accompany Stock Deduction

Suppose "placing an order" must do two things: **deduct sellable quantity** and **insert an order record**. If the stock deduction auto-commits and the order `INSERT` fails, the system loses inventory without a corresponding order. **Statement atomicity of `UPDATE` does not replace a transaction wrapping the entire business operation.**

A valid flow at the transaction boundary:

~~~sql
BEGIN;

UPDATE inventory
SET available = available - 2
WHERE tenant_id = 10
  AND product_id = 1001
  AND available >= 2;
-- If not exactly one row updated: ROLLBACK, do not INSERT order.

INSERT INTO orders (tenant_id, request_id, product_id, quantity)
VALUES (10, '2e0a716e-6e7a-43c1-860f-19b5bb5e407a', 1001, 2);

COMMIT;
~~~

This is an **algorithmic illustration**, not a script that branches automatically when `UPDATE` returns 0 rows: the application or stored procedure must inspect the row count and decide to commit or roll back. The **`orders`** table is assumed to exist with appropriate schema, foreign keys, and constraints.

### 8.1. Spring Example with a Transactional Service

With Spring JDBC and a **`PlatformTransactionManager`** configured for the target `DataSource`:

~~~java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public final class ReservationService {
    private final JdbcTemplate jdbc;

    public ReservationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void reserve(
            long tenantId, long productId, long quantity, UUID requestId
    ) {
        if (quantity <= 0 || requestId == null) {
            throw new IllegalArgumentException("Invalid input");
        }

        int changed = jdbc.update(
                """
                UPDATE inventory
                SET available = available - ?
                WHERE tenant_id = ? AND product_id = ?
                  AND available >= ?
                """,
                quantity, tenantId, productId, quantity);

        if (changed != 1) {
            throw new IllegalStateException(
                    "Product not found or insufficient stock");
        }

        jdbc.update(
                """
                INSERT INTO reservations
                    (tenant_id, request_id, product_id, quantity)
                VALUES (?, ?, ?, ?)
                """,
                tenantId, requestId, productId, quantity);
    }
}
~~~

This method demonstrates that **both the deduction and the `INSERT` must participate in one transaction**. By default, Spring rolls back on **`RuntimeException`/`Error`**, so unswallowed business or constraint errors roll back the entire transaction. Call the service via the Spring transaction proxy—not via self-invocation bypassing the proxy—and never open an independent connection outside the transaction manager inside a DAO.

If **`reservations`** has **`UNIQUE (tenant_id, request_id)`** and a request is replayed with the same request ID, the duplicate `INSERT` can fail, rolling back the preceding stock deduction in the new transaction. To return an "already processed" result cleanly, the application must **read and verify the original request's outcome after error handling**; never treat every duplicate-key error as success or assume two different payloads sharing a request ID represent the same business operation.

## 9. Duplicate Request Bug: Atomic Increment Does Not Mean Exactly-Once

Suppose the application sends:

~~~sql
UPDATE wallets
SET balance = balance - 100
WHERE wallet_id = 22 AND balance >= 100;
~~~

The database executes and commits successfully, yet the network drops before the client receives the response. The client cannot know whether it committed. Resending the exact command can **deduct another 100 a second time**, even though each deduction is atomic.

**Atomicity** answers "can one update be split in half?"; **idempotency** answers "does resending the same request produce additional effects?". They are two distinct problems.

A sound design can combine:

1. Each business request carries a **unique, stable `request_id`**.
2. A ledger/operation-log table enforces **`UNIQUE`** on the appropriate business identifier.
3. Recording the request and updating balance/inventory happen in **the same transaction**.
4. On duplicate requests, inspect stored status and verify payload (account, amount, currency, sender), returning the prior result instead of re-executing.
5. When commit outcome is unknown, **reconcile via `request_id`** before deciding to retry.

For money, reward points, or quotas, use exact numeric types (**`NUMERIC`/`DECIMAL`** with explicit rounding rules), valid constraints, and auditable history records. A concurrency-safe `UPDATE` alone does not replace ledger design.

## 10. Incrementing and Decrementing Multiple Fields on the Same Row

When an operation shifts units between two counters **on the same row**, both can update in one statement:

~~~sql
UPDATE inventory
SET available = available - :quantity,
    reserved = reserved + :quantity
WHERE tenant_id = :tenantId
  AND product_id = :productId
  AND available >= :quantity;
~~~

If `available` and `reserved` are **`5`** and **`2`**, reserving **`3`** units turns them into **`2`** and **`5`**. The sum stays **`7`** because both changes occur in the same `UPDATE`. **`NOT NULL`**, **`CHECK`**, and primary key constraints guard the model even when external programs access the table.

To **release a reservation**, the reverse operation also needs a condition:

~~~sql
UPDATE inventory
SET reserved = reserved - :quantity,
    available = available + :quantity
WHERE tenant_id = :tenantId
  AND product_id = :productId
  AND reserved >= :quantity;
~~~

If you must concurrently update **two different rows** (transferring funds between two wallets, moving stock between two warehouses), a single SQL statement may not express the business rule simply. In that case, use a **transaction**, appropriate locks/constraints, and step-by-step result verification.

## 11. Using `UPSERT` to Initialize or Increment a Counter

A common case is counters stored per day and tenant where no row exists initially to `UPDATE`. Dangerous pattern:

~~~text
SELECT daily_counter WHERE tenant_id = 10 AND day = today
If not exists -> INSERT (hits = 1)
If exists     -> UPDATE (hits = hits + 1)
~~~

Two requests can both see "not exists" and both `INSERT`. In PostgreSQL, a safer way for **a unique-key counter** is **`INSERT ... ON CONFLICT DO UPDATE`**:

~~~sql
CREATE TABLE daily_counters (
    tenant_id BIGINT NOT NULL,
    counter_date DATE NOT NULL,
    hits BIGINT NOT NULL DEFAULT 0 CHECK (hits >= 0),
    PRIMARY KEY (tenant_id, counter_date)
);

INSERT INTO daily_counters(tenant_id, counter_date, hits)
VALUES (10, DATE '2026-11-22', 1)
ON CONFLICT (tenant_id, counter_date)
DO UPDATE
SET hits = daily_counters.hits + EXCLUDED.hits
RETURNING hits;
~~~

The **`PRIMARY KEY`** identifies which row represents a counter; the unique index prevents two same-key writes from creating duplicate rows. The `UPDATE` branch adds to the existing row's current value rather than overwriting with a client-precomputed value. **`EXCLUDED.hits`** in PostgreSQL refers to the proposed `INSERT` value. One successful call initializes a new counter at 1 or increments an existing one by 1.

Like a regular `UPDATE`, **`UPSERT` does not automatically prevent replaying the same event**. If an event must be counted exactly once, maintain an **`event_id`** or event log with a unique constraint and update the counter inside the corresponding transaction.

## 12. Atomic `UPDATE`, Locks, and Isolation Levels

In a transactional DBMS, updating a row coordinates with other transactions writing to the same row. However, **how waiting and conflict detection behave can vary by isolation level**.

| Situation | Typical Behavior in PostgreSQL |
| --- | --- |
| Two `UPDATE`s incrementing the same row at **`READ COMMITTED`** | One may wait for the other; each committed increment applies without overwriting the delta |
| Two conditional `UPDATE`s (**`available >= 1`**) at `READ COMMITTED` | After waiting, the condition is re-evaluated against the new version; the second may update 0 rows |
| Two transactions at **`REPEATABLE READ`** editing the same row after snapshot start | One may fail with a serialization error if the row was modified by another transaction |
| Single-row `UPDATE` inside a multi-statement transaction | Locks may be held until commit/rollback; long transactions increase wait times |
| `UPDATE`s touching multiple rows in different lock orders | Can form a deadlock; DB may abort one transaction |

Do not conclude that **`READ COMMITTED` always prevents every lost update**. If Java reads **`value = 5`** and sends `UPDATE` **`SET value = 6`**, the DBMS can still accept an unwanted overwrite. The guarantee comes from **how the `UPDATE` expression is written** and accompanying constraints.

If complex calculations must run in Java, consider:

- **`SELECT ... FOR UPDATE`** in a transaction to lock the row before reading and deciding. This holds locks during computation, increasing waits; always keep transactions short.
- **Optimistic locking** with a **`version`** column and version-matched `UPDATE`; when 0 rows update, re-read and decide whether to retry.
- **`SERIALIZABLE`** for rules needing outcomes equivalent to a serial schedule; handle **`SQLSTATE 40001`** by retrying the whole transaction properly.

Optimistic version check example:

~~~sql
UPDATE accounts
SET display_name = :newName,
    version = version + 1
WHERE account_id = :accountId
  AND version = :expectedVersion;
~~~

If the `UPDATE` returns **`0` rows**, the record was modified or does not exist. This is a dedicated pattern for **intentional overwrites based on a prior read**, and need not replace **`SET counter = counter + 1`** which already suits simple counters.

## 13. Invariants That a Single Increment/Decrement Cannot Protect

The SQL patterns in this lesson excel for rules checkable on **a single row**. Many business rules span multiple objects simultaneously:

| Invariant | Why One Simple `UPDATE` Is Insufficient | Design Direction |
| --- | --- | --- |
| Sum of two accounts stays constant on transfer | Debits and credits two separate rows | Transaction wrapping both `UPDATE`s; verify balance and write ledger |
| A shift always has at least one doctor on call | Two actors can read the same set and modify different rows | `SERIALIZABLE` transaction or lock a shared resource; guard cross-row rules |
| An order is created at most once | Client may resend after timeout | Request ID, unique constraint, status/idempotency |
| Combined stock across warehouses is non-negative | Single-row predicate ignores total stock / multi-warehouse allocation | Allocation design, transactions, and cross-row concurrency control |
| Updating DB while publishing a message | DB commit cannot undo an external send | Transactional outbox and idempotent consumers |

**Atomicity of a single operation does not automatically extend to the entire business workflow.** Define the right boundaries first, then decide what belongs in one SQL statement, what must share a transaction, and what needs cross-system coordination.

## 14. Arithmetic and Data Constraints

Even when lost updates are avoided, data can still break from arithmetic or data types:

**NULL values.** In SQL, **`NULL + 1`** yields **`NULL`**. If a counter must always be numeric, define **`NOT NULL DEFAULT 0`** and clean legacy data. Use **`COALESCE(counter, 0) + 1`** only if the model intentionally treats `NULL` as 0.

**Negative values.** **`available = available - :n`** must pair with **`available >= :n`** when negatives are disallowed; **`:n`** must be positive. Place **`CHECK (available >= 0)`** as a DB-level safeguard. Never rely solely on the web tier to block bad inputs.

**Integer overflow.** **`INTEGER`/`BIGINT`** have finite ranges. PostgreSQL errors when integer math overflows; other DBMSs/types may have different rules. Choose types and alert thresholds matching expected scale so counters never silently exceed limits.

**Monetary amounts.** Avoid **`float`/`double`** for exact currency. Use **`NUMERIC`/`DECIMAL`** or integer minor units with consistent rounding and range checks. Conditional updates like **`balance >= amount`** are only valid when both sides share the same unit.

**Missing row.** **`UPDATE ... WHERE id = ?`** returns 0 if the row does not exist; atomic increments do not create rows automatically. Define schema/constraints and decide whether missing rows should error, be ignored, or use `UPSERT`.

## 15. Performance: Hot Rows and Counter Design Choices

Single-row increments/decrements preserve update correctness yet can become a **contention hotspot** when huge traffic updates **the exact same row**. For example, an article receiving hundreds of thousands of views per second forces every `UPDATE` on **`article_stats(article_id=42)`** to serialize writes on one resource.

Options when scaling is needed:

1. **Keep a single row** when update frequency is low or moderate, real-time accuracy matters, and measured latency is acceptable. This is usually the simplest and easiest option to verify.
2. **Batch event updates**: buffer increments in a queue or worker process, then run `UPDATE` **`counter = counter + batch_delta`**. Reduces write frequency while altering latency/durability trade-offs.
3. **Shard the counter across multiple rows**: each request picks a shard and updates that shard's row; reading totals sums all shards. Requires allocation rules, accepts read cost, and must protect accuracy when shard counts change.
4. **Use an event store as source of truth** if per-event auditing is required, treating the counter table as a projection updated from events with deduplication on replay.
5. **Consider Redis or key-value counters** when workload fits, while explicitly defining durability, replication, disconnection handling, and sync strategy with the primary DB.

Do not optimize via sharding/batching before measuring **update rate, lock waits, commit times, WAL bandwidth, pool pressure, and required business accuracy**. Sharding reduces single-row contention at the cost of complexity, total-query overhead, and potentially stale reads.

## 16. What Does Redis `INCRBY` Mean for Atomic Operations?

Redis provides commands like **`INCR`**, **`DECR`**, and **`INCRBY`** to update a key's numeric value atomically within command execution on a single Redis instance:

~~~text
INCR article:42:views
INCRBY article:42:views 10
DECR article:42:views
~~~

Two clients sending **`INCR`** to the same key do not read a stale value in Java and `SET` over it. However, "atomic command" does not imply SQL transaction guarantees:

- **`INCRBY`** operates on one key's number within that command; updating multiple keys with business conditions requires additional coordination (such as an atomic Redis script suited to your deployment topology).
- Durability across Redis crashes or failovers depends on persistence and replication configuration; a successful reply does not inherently match the durability of a properly configured DB transaction.
- On client timeout, retrying `INCR` can increment again; **idempotency** remains an issue.
- Redis Cluster restricts multi-key commands/scripts spanning different hash slots; designs must respect the actual sharding layout.

When PostgreSQL is the primary store and Redis acts as a cache, define the **source of truth** and cache update/invalidation policy. Incrementing DB and Redis independently does not form a cross-system ACID transaction.

## 17. Concurrency Testing and Signals to Observe

Atomic operations can be tested using two SQL connections as in section 6. When writing multi-request integration tests, assert **invariants**, not merely that no exception was thrown.

A counter test scenario:

~~~text
Initialize counter = 0
Run N concurrent requests, each doing UPDATE counter = counter + 1
Wait for all requests to finish and verify successful commits
Read counter from primary DB
Expected: counter = number of successfully committed requests
~~~

If retries or timeouts occur, distinguish **client call count** from **unique committed business operations**. Reading from a replica may miss recent commits due to replication lag; correctness checks should read with appropriate consistency.

An inventory test scenario:

~~~text
Initialize available = 1
Have 2 concurrent requests both deduct quantity = 1
Expected:
  - Exactly 1 request updates 1 row and commits
  - The other request updates 0 rows or hits an isolation error to handle
  - Final available = 0, never negative
~~~

With Spring/JDBC, verify requests truly run on independent connections with proper transaction boundaries. Never share one JDBC `Connection` across threads; the `Connection` API is not a thread-safe shared transaction context. Use isolated test environments with deterministic data rather than simulating concurrency by calling two methods sequentially on one thread.

Signals to watch under load:

- **Rate of 0-row `UPDATE`s** caused by out-of-stock states (not technical errors).
- **Lock waits / deadlocks / timeouts** when transactions collide on the same row.
- **`SQLSTATE 40001`, `40P01`** in PostgreSQL requiring policy-driven transaction retries.
- **High-percentile latency (p95/p99)** when many requests write to one row.
- **Retry counts**, request IDs, and reconciliation outcomes after network failures.

## 18. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `SELECT` then write **`SET counter = newValue`** | Easily loses increments when clients read the same old value | Write **`SET counter = counter + delta`** |
| Checking **`stock >= quantity`** with `SELECT` before subtracting | Two clients can both see sufficient stock | Move the condition into **`WHERE`** of `UPDATE` |
| Ignoring updated row count | Can confirm an order without deducting stock | Check **`rows == 1`**, handle 0 rows as a business branch |
| Updating stock then `INSERT`ing order outside transaction | `INSERT` failure drops stock with no order | Wrap all mandatory steps in one transaction |
| Treating a successful `UPDATE` as committed | Parent transaction can still roll back | Distinguish statement result from transaction commit |
| Retrying increment/decrement after timeout without request ID | Can apply the effect twice | Idempotency key, unique constraint, outcome reconciliation |
| Allowing negative or `NULL` quantity | Can adjust inventory backward or turn math into `NULL` | Input validation, `NOT NULL`, and DB `CHECK` |
| Using an atomic `UPDATE` to guard multi-row rules | Can still suffer write skew or cross-table inconsistency | Appropriate transactions, constraints, locks, or `SERIALIZABLE` |
| Funnelling extreme traffic into a single row | One row becomes a lock/write bottleneck | Measure load, consider batching or sharded counters |
| Assuming DB and Redis increments form one transaction | Cache and source of truth can drift | Define source of truth, sync strategy, and idempotency |

## 19. Practice Exercises

**Exercise 1 — Lost update.** A counter is **`8`**. Two threads both read 8 and send `UPDATE` setting it to 9. What can the outcome be? Which SQL statement ensures both increments count if both commit?

**Hint:** It can end up as **`9`**, losing one increment. Replace with **`UPDATE counters SET value = value + 1 WHERE id = ?`**. When both updates commit, the result is **`10`**.

**Exercise 2 — Out of stock.** A product has **`1`** unit left; two requests both order **`1`**. Why is **`SELECT available`** followed by **`UPDATE available = available - 1`** insufficient? Write an appropriate `UPDATE` statement.

**Hint:** The read value can go stale before write time. Use **`UPDATE inventory SET available = available - 1 WHERE tenant_id = ? AND product_id = ? AND available >= 1`**, and inspect the updated row count.

**Exercise 3 — Two rows.** An application deducts 50 points from wallet A and adds 50 points to wallet B using two atomic `UPDATE` statements. If the second fails, why can data still be wrong and what must be done?

**Hint:** Two `UPDATE` statements are two separate steps; under auto-commit, the first may already have committed. Place both in one transaction, verify results, and roll back on error.

**Exercise 4 — Retry.** A client sends a deduction of 100 and loses connection while waiting for commit confirmation. Should it resend immediately?

**Hint:** Never assume the prior attempt failed to commit. Use a unique **`request_id`**, unique constraint, business state, and reconciliation before retrying.

**Exercise 5 — Reserved stock.** A table has **`available = 6`**, **`reserved = 2`**. Write an `UPDATE` reserving 3 units so the total stays constant and `available` never goes negative.

**Hint:**

~~~sql
UPDATE inventory
SET available = available - 3,
    reserved = reserved + 3
WHERE tenant_id = 10
  AND product_id = 1001
  AND available >= 3;
~~~

If one row updates, the values become **`3`** and **`5`**. If stock is insufficient, `UPDATE` affects 0 rows.

**Exercise 6 — Complex rule.** A company requires total reserved value across **multiple warehouses** not to exceed a customer's credit limit. Is a single-warehouse `UPDATE` sufficient to uphold this rule?

**Hint:** Insufficient because the invariant spans multiple rows or tables. Define transaction boundaries, choose shared data/locks or suitable isolation, enforce feasible constraints, and test under concurrent load.

## 20. Persistence Design Takeaways

When modifying a numeric value in storage, prefer **performing the increment/decrement directly at the store**, rather than reading into Java and writing back a value computed from a stale read. For bounded decrements, combine the **condition and subtraction in the same `UPDATE`**, and **verify the affected row count**. This is a core technique to prevent lost updates and overselling on a single row.

Always clarify the **scope of atomicity**: a single `UPDATE`, a multi-statement transaction, or a business flow spanning multiple systems. Pair atomic SQL with appropriate **DB constraints, transactions, isolation, connection-failure handling, and idempotency**. Only after data correctness is secured should you measure lock contention, hot rows, and write cost to decide whether batching, sharding, or a different counter architecture is warranted.
