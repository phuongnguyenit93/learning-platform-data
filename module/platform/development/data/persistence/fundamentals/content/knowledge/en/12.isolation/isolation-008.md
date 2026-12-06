# READ COMMITTED Level and Changes Between Reads

## Learning Objectives

After this lesson, learners can:

- Explain the meaning of the **READ COMMITTED** isolation level in database transactions.
- Explain why two `SELECT` calls within **the same transaction** can return different results when another transaction executes `COMMIT`.
- Distinguish **dirty read**, **non-repeatable read**, **phantom read**, and skew when combining results across multiple reads.
- Reproduce the phenomenon using two PostgreSQL sessions, analyze operation ordering, and identify which guarantees are general versus DBMS-specific.
- Choose how to handle this in Java/JDBC: reading in one SQL statement, raising the isolation level when needed, row locking, atomic updates, or version checking.

This lesson belongs to the **Isolation** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. When designing persistence boundaries for Java, you must understand not only data writes, but also **which data versions** a transaction is permitted to see. This decision directly affects business correctness, concurrency control, latency, retryability, and system operations.

## 1. What Is READ COMMITTED?

**READ COMMITTED** is a transaction isolation level in which a read operation cannot observe **uncommitted** changes from other transactions. In other words, it prevents **dirty reads**: a transaction will not see temporary data from another transaction if that other transaction ends up executing `ROLLBACK`.

However, READ COMMITTED **does not guarantee that data read the first time will stay the same on a second read**, even when both reads are inside the same transaction. If another transaction commits a change in between, the later read can see the new value.

In **PostgreSQL**, for regular `SELECT` statements, READ COMMITTED uses a fresh data *snapshot* at the start of **each statement**. That snapshot determines which row versions are visible to the statement; a `SELECT` that starts after another transaction's `COMMIT` can see the new change.

Three points to remember:

1. **Uncommitted** in another transaction: a regular `SELECT` does not see that change.
2. **Committed before the next `SELECT` begins**: the new `SELECT` in PostgreSQL READ COMMITTED can see the change.
3. **The reading transaction itself modifies data**: subsequent statements in that transaction see the changes it made itself, even though not yet committed to other transactions.

Do not interpret "committed" as "locking state for the entire transaction." At READ COMMITTED, visibility of data versions can be re-evaluated statement by statement.

### 1.1. Distinguishing Three Points in Time

~~~text
Time  ----->

Transaction A: BEGIN ---- SELECT #1 ---------------- SELECT #2 ---- COMMIT
                              |                          |
                          sees 1000                  sees 1200
                              |                          |
Transaction B:         BEGIN ---- UPDATE 1200 ---- COMMIT
                                            |
                                 new change published
~~~

The diagram illustrates the PostgreSQL scenario: `SELECT #1` starts before B commits; `SELECT #2` starts after B commits. Opening a fresh snapshot for the second statement explains the difference.

**Scope note:** the SQL standard describes READ COMMITTED via the isolation phenomena allowed or prevented; snapshot and locking details differ across DBMSs. This lesson uses PostgreSQL as the primary hands-on environment, then notes differences that must be verified on other engines.

## 2. Hands-On: Same Row, Two Different Reads

Run this experiment in a **test database** with two independent connections, called **Session A** and **Session B**. The statements below are written for PostgreSQL.

### 2.1. Preparing the Data

Run once, before opening the two transactions:

~~~sql
CREATE TABLE rc_demo_accounts (
    id       BIGINT PRIMARY KEY,
    balance  NUMERIC(12, 2) NOT NULL CHECK (balance >= 0),
    version  BIGINT NOT NULL DEFAULT 0
);

INSERT INTO rc_demo_accounts (id, balance)
VALUES (101, 1000.00);
~~~

Initially, account `id = 101` has `balance = 1000.00`. The `version` column is for the concurrency control example later.

### 2.2. Session A Begins and Reads the First Time

~~~sql
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;

SELECT balance
FROM rc_demo_accounts
WHERE id = 101;
-- Expected result: 1000.00
~~~

**Do not commit or roll back Session A yet.** Session A is inside an open transaction.

### 2.3. Session B Updates Without Committing

In the second connection:

~~~sql
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;

UPDATE rc_demo_accounts
SET balance = 1200.00,
    version = version + 1
WHERE id = 101;

-- Pause here: do not COMMIT yet.
~~~

Session B has executed an update inside its transaction. For a regular `SELECT` in Session A, B's new data is still **not visible**.

Back in Session A, you can read once more before B commits:

~~~sql
SELECT balance
FROM rc_demo_accounts
WHERE id = 101;
-- Still 1000.00
~~~

This demonstrates **not reading uncommitted data** from another session.

### 2.4. Session B Commits; Session A Re-reads

In Session B:

~~~sql
COMMIT;
~~~

Back in Session A, **still within the original transaction**:

~~~sql
SELECT balance
FROM rc_demo_accounts
WHERE id = 101;
-- Now 1200.00

COMMIT;
~~~

Session A read `1000.00`, then read `1200.00` from **the same row** without modifying it itself. This is a **non-repeatable read**.

| Time | Session A | Session B | Value A reads |
| --- | --- | --- | --- |
| T1 | BEGIN READ COMMITTED; SELECT | Has done nothing | 1000.00 |
| T2 | SELECT again | UPDATE not yet COMMITted | 1000.00 |
| T3 | Waits | COMMIT update 1200.00 | — |
| T4 | Next SELECT | Finished | 1200.00 |

If Session B `ROLLBACK`s instead of `COMMIT`ting, A's `SELECT` statements will not see `1200.00` from that change. To re-run the experiment from the beginning, reset the sample data in a separate transaction after both sessions have ended:

~~~sql
UPDATE rc_demo_accounts
SET balance = 1000.00,
    version = 0
WHERE id = 101;
~~~

Do not run the reset step while a test transaction is still open.

## 3. Is One SELECT Different from Two SELECTs?

In PostgreSQL READ COMMITTED, **each regular `SELECT`** sees a snapshot computed at the start of the statement. Therefore:

- The first `SELECT`, which began before Session B committed, will not suddenly see the new version merely because B committed while that statement was running.
- The next `SELECT`, starting after B committed, can see the new version.
- `BEGIN` does not by itself freeze a snapshot for the entire transaction at READ COMMITTED.

For example, instead of two separate queries:

~~~sql
SELECT balance
FROM rc_demo_accounts
WHERE id = 101;

-- Another transaction can COMMIT right here.

SELECT version
FROM rc_demo_accounts
WHERE id = 101;
~~~

you can read both attributes that need to be used together in **one** query:

~~~sql
SELECT balance, version
FROM rc_demo_accounts
WHERE id = 101;
~~~

In PostgreSQL, both values in the second query are retrieved under the same snapshot of that `SELECT`. This removes the interleaving gap between **the two statements** in the example, though it is not enough for business flows that must execute **multiple writes and reads** within a transaction.

A consistent snapshot for a single `SELECT` does not mean it sees every transaction that commits while the SQL statement is executing. In particular, data-modifying statements and locking queries such as `SELECT FOR UPDATE` can have different waiting/row re-evaluation rules than a regular `SELECT`. Do not generalize SELECT's snapshot interpretation to every kind of SQL command.

## 4. Which Phenomena Does READ COMMITTED Allow?

### 4.1. Dirty Read: Prevented

A **dirty read** is reading data that another transaction changed but has not committed. READ COMMITTED prevents this phenomenon. For instance, if B updates the balance to 1200 and then rolls back, A should not rely on 1200 in a regular `SELECT`.

### 4.2. Non-Repeatable Read: Can Occur

A **non-repeatable read** is two reads of the same row under the same criteria seeing different values because another transaction committed an update or delete in between. The experiment in section 2 is a direct example.

An earlier read sees the row exist; a later read may no longer see the row if another session deleted and committed. The key point is that **the value/result for the same read target can change between statements**.

### 4.3. Phantom Read: Can Occur

A **phantom read** is re-running the same query with a **filter condition** and seeing matching rows added or lost because another transaction committed inserts, deletes, or updates. For example, with the table:

~~~sql
CREATE TABLE rc_demo_orders (
    id        BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    status    TEXT NOT NULL
);

INSERT INTO rc_demo_orders (id, tenant_id, status)
VALUES
    (1, 42, 'PENDING'),
    (2, 42, 'PENDING');
~~~

Session A:

~~~sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT COUNT(*)
FROM rc_demo_orders
WHERE tenant_id = 42 AND status = 'PENDING';
-- 2
~~~

Session B, on another connection:

~~~sql
BEGIN;

INSERT INTO rc_demo_orders (id, tenant_id, status)
VALUES (3, 42, 'PENDING');

COMMIT;
~~~

Session A reads again:

~~~sql
SELECT COUNT(*)
FROM rc_demo_orders
WHERE tenant_id = 42 AND status = 'PENDING';
-- 3

COMMIT;
~~~

The later read includes row `id = 3`, which did not appear in the previous result. That is a phantom. A row moving into or out of the `WHERE` condition due to an UPDATE also changes the result set.

### 4.4. Read Skew: Result Combined from Multiple Points in Time

Imagine two accounts A and B with an initial total of 2,000:

- Transaction T1 reads balance A = 1,000.
- Transaction T2 transfers 200 from A to B in **one transaction**, then commits: A = 800, B = 1,200.
- T1 reads balance B = 1,200, then adds the two numbers it read: **2,200**.

The actual total both before and after the transfer is 2,000. The 2,200 discrepancy arose because the application combined two reads from **two different snapshots**, not because the transfer transaction lost atomicity.

If the business requires a consistent sum at one point in time, consider querying the sum in **one SQL statement** or an appropriate isolation level across multiple SQL statements. Do not solve this by retrying reads randomly until they "look right."

## 5. Does READ COMMITTED Prevent Lost Updates?

**Do not rely on READ COMMITTED to protect read–compute–write operations at the Java layer.** Multiple sessions reading an old value, computing a new value on their own, and overwriting can cause a **lost update**.

Example with initial balance 1,000:

1. Transaction A reads 1,000, intends to add 100, and creates the value 1,100 in Java.
2. Transaction B also reads 1,000, intends to add 200, and creates the value 1,200.
3. A sends `UPDATE ... SET balance = 1100` and commits.
4. B sends `UPDATE ... SET balance = 1200` based on the stale value and commits.

The final result can be 1,200, whereas two accepted additions should yield 1,300. The database's row-locking mechanism may make one statement wait for the other, yet **waiting on a lock does not refresh a calculation already performed in Java using a stale value**.

### 5.1. Atomic Updates in SQL

When the business operation is **incrementing a balance by an amount**, instead of reading the balance and writing back an absolute value, you can express the transformation directly inside one SQL statement:

~~~sql
UPDATE rc_demo_accounts
SET balance = balance + 100.00,
    version = version + 1
WHERE id = 101;
~~~

In PostgreSQL READ COMMITTED, `UPDATE` statements on the same row normally serialize via row locks; the later statement can wait and then apply the update expression on the appropriate version after the earlier statement commits. Therefore, two statements adding 100 and 200 as above usually yield a cumulative +300, provided both transactions succeed.

For **debiting money**, put the invariant into the statement's condition:

~~~sql
UPDATE rc_demo_accounts
SET balance = balance - 200.00,
    version = version + 1
WHERE id = 101
  AND balance >= 200.00;
~~~

The application must check the **updated row count**: `1` means the operation applied; `0` means no matching row was found or the balance was insufficient. A `CHECK` constraint acts as an extra safeguard.

For transferring money between two rows, place **both the debit and the credit inside the same transaction** and handle potential locks, deadlocks, or errors. An atomic SQL statement on one row does not make two statements on two rows an atomic business operation without a surrounding transaction.

### 5.2. Optimistic Locking with Version Numbers

When the business flow genuinely needs to read data, compute, or require user approval before writing, you can use a version number:

~~~sql
-- Step 1: fetch data and version number.
SELECT balance, version
FROM rc_demo_accounts
WHERE id = 101;

-- Suppose the application reads version = 0
-- and after computation decides the new balance = 1100.

-- Step 2: write only if the data has not been updated since the read.
UPDATE rc_demo_accounts
SET balance = 1100.00,
    version = version + 1
WHERE id = 101
  AND version = 0;
~~~

If another transaction already incremented `version`, the `UPDATE` affects **0 rows**. The application must report a conflict or read fresh data to recompute, rather than silently treating it as success. This is optimistic concurrency control, also the idea commonly implemented via `@Version` in JPA/Hibernate.

**Do not automatically retry an operation that cannot be repeated safely**, such as business logic that already called an external service or sent an irreversible notification. Design idempotency and side-effect boundaries before retrying an entire transaction.

### 5.3. SELECT FOR UPDATE to Lock the Target Row

If you need to lock a found row before making a decision, PostgreSQL supports:

~~~sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT balance
FROM rc_demo_accounts
WHERE id = 101
FOR UPDATE;

-- Check business conditions and update the locked row.
UPDATE rc_demo_accounts
SET balance = balance - 200.00,
    version = version + 1
WHERE id = 101
  AND balance >= 200.00;

COMMIT;
~~~

`FOR UPDATE` can force another session wanting to update the same row to wait until the current transaction finishes. This approach can fit when logic must read and update a single row, but increases lock-wait/deadlock risk if transactions are held too long. **Locking selected rows does not automatically prevent phantoms of rows that do not yet exist or were not in the locked set.** If the business requires an invariant across an entire set of rows, consider constraint design, appropriate locking, or SERIALIZABLE.

## 6. Comparing READ COMMITTED with Other Isolation Levels

The following table describes **phenomenon-based distinctions in the SQL standard**; it does not replace documentation for a specific DBMS:

| Isolation level | Dirty read | Non-repeatable read | Phantom read | Notes |
| --- | --- | --- | --- | --- |
| READ UNCOMMITTED | Possible | Possible | Possible | Some DBMSs enforce stronger than the level name |
| **READ COMMITTED** | **Prevented** | Possible | Possible | Does not preserve the same result across statements |
| REPEATABLE READ | Prevented | Prevented | Possible per standard | Engines use snapshots/locks differently |
| SERIALIZABLE | Prevented | Prevented | Prevented in the sense of serial-equivalent schedules | May increase waits, rejections/aborts; requires safe retries |

**Important PostgreSQL exceptions:** PostgreSQL executes `READ UNCOMMITTED` equivalently to `READ COMMITTED`. At `REPEATABLE READ`, PostgreSQL uses a transaction-consistent snapshot (established per engine rules), so it also avoids two-SELECT-style phantoms within a transaction. At `SERIALIZABLE`, PostgreSQL adds dangerous-dependency detection and can raise `serialization_failure`, forcing the application to decide on retrying.

**Not every DBMS uses snapshots the same way:**

- **PostgreSQL:** READ COMMITTED uses a separate snapshot for regular `SELECT`s; certain writes/locks have row-waiting and re-evaluation rules.
- **MySQL InnoDB:** at READ COMMITTED, *consistent nonlocking reads* take a fresh snapshot for each read; **locking reads** and updates use separate locking mechanisms.
- **SQL Server:** `READ COMMITTED` can use default read locks or row versioning when `READ_COMMITTED_SNAPSHOT` is enabled. This difference changes visibility and lock-wait details.

When switching DBMSs or drivers, verify behavior with real transactions. Do not impose the "one snapshot per statement" model onto every READ COMMITTED implementation.

### 6.1. When Is READ COMMITTED Reasonable?

It fits many CRUD APIs where each operation can accept the latest committed data, or correctness is protected via **atomic statements, constraints, locks, or version checks**. This level generally avoids holding long snapshots and associated overhead, though it does not eliminate lock waits or write conflicts.

Consider a stronger level or query redesign when:

- A report must read multiple tables across multiple SQL statements while still needing to see one unified state.
- A business rule depends on a set of rows and cannot be safely checked by a single conditional update statement.
- A transaction needs consistent observation across multiple reads during processing.

**REPEATABLE READ does not mean automatically protecting every business invariant.** For instance, two transactions checking a condition and then writing to **two different rows** can still cause write skew in snapshot isolation implementations. For cross-row invariants requiring true serializability, evaluate `SERIALIZABLE` or a specific synchronization mechanism.

## 7. Using READ COMMITTED in Java/JDBC

A JDBC `Connection` has its own transaction isolation level. You can use `Connection.TRANSACTION_READ_COMMITTED`, while paying attention to **autocommit** and transaction boundaries.

The following example reads twice within one transaction to let learners see that both values **can differ** if an external transaction commits right in between:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class IsolationDemo {
    public record TwoReads(BigDecimal first, BigDecimal second) {}

    private final DataSource dataSource;

    public IsolationDemo(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public TwoReads readTwice(long accountId) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            // Configure before starting the transaction.
            connection.setTransactionIsolation(
                    Connection.TRANSACTION_READ_COMMITTED);
            connection.setAutoCommit(false);

            try {
                BigDecimal first = readBalance(connection, accountId);

                // To reproduce the change, an independent connection B
                // must UPDATE and COMMIT between the two reads.
                BigDecimal second = readBalance(connection, accountId);

                connection.commit();
                return new TwoReads(first, second);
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

    private static BigDecimal readBalance(Connection connection, long id)
            throws SQLException {
        String sql = """
                SELECT balance
                FROM rc_demo_accounts
                WHERE id = ?
                """;

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);
            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("Account not found: " + id);
                }
                return rs.getBigDecimal("balance");
            }
        }
    }
}
~~~

The example uses Java 17 (`record`, text block). Two consecutive reads **do not by themselves create** a difference: another transaction must commit in the gap between them. In real systems, this gap can arise from business processing, other queries, or the application waiting on an operation.

**Points to verify in deployment:**

- `autoCommit = true` typically makes each statement its own transaction; to **compare two SELECTs within the same transaction**, manage the transaction on a single connection.
- Set the isolation level **before** starting the transaction to avoid driver/DBMS differences or errors.
- Use **the same Connection** for repository calls that belong to one transaction; opening a new connection mid-flow changes the context.
- In a connection pool environment, verify that the pool/transaction manager restores isolation and autocommit properties properly when the connection is returned. Do not mutate pooled state carelessly.
- `PreparedStatement` protects SQL parameter binding; account and tenant access authorization remain separate business/security responsibilities.
- If a transaction hits `SQLTransientException`, deadlock, or serialization failure, evaluate retrying with backoff and idempotency based on engine error codes rather than retrying every `SQLException` unconditionally.

### 7.1. Transaction Management Frameworks

In Spring, a service can declare:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AccountReadService {
    private final AccountRepository repository;

    public AccountReadService(AccountRepository repository) {
        this.repository = repository;
    }

    @Transactional(isolation = Isolation.READ_COMMITTED, readOnly = true)
    public AccountSnapshot readAccount(long accountId) {
        // A single query here only illustrates the transaction boundary.
        return repository.findSnapshot(accountId);
    }
}
~~~

`AccountRepository` and `AccountSnapshot` represent application components, not standard Java classes. The snippet only illustrates transaction declaration; it is not a complete standalone compilable example.

Note that `@Transactional` must be invoked through the appropriate proxy/transaction manager; self-invocation within the same object may bypass the interceptor under common proxy configurations. `readOnly = true` is usually an optimization hint and **does not turn READ COMMITTED into a fixed snapshot**. Verify the transaction manager and actual isolation level the database is using.

## 8. Designing Business Logic When Data Can Change Between Reads

Do not just ask "Is READ COMMITTED safe?"; identify **the business invariant** that needs protection:

| Scenario | Risk when reading multiple times | Common handling approach |
| --- | --- | --- |
| Order detail page re-reading status | Displays new status after someone else updates | Usually acceptable; update UI to latest status |
| Balance addition/subtraction | Computes from stale balance, overwrites and loses changes | Atomic update and condition check in SQL |
| User editing a form over several minutes | Data changed by the time Save is clicked | Optimistic locking with `version`; report conflict |
| Multi-SQL summary report | Numbers reflect different points in time | Combine into one SQL statement, use a consistent snapshot, or a reporting workflow |
| Selecting a resource with "space available" | Another transaction selects concurrently | `UNIQUE` constraint, conditional `UPDATE`, locking, or `SERIALIZABLE` depending on the invariant |
| Paginating a changing list | Next page shows added/removed items | Keyset pagination; if a fixed snapshot is needed, design a dedicated snapshot |

**A `version` column, constraints, and conditional updates are often cheaper and clearer than raising isolation system-wide without understanding the specific risk.** However, when an invariant spans a complex set of rows, incrementing `version` on one row is not enough.

For multi-tenant data, always keep the tenant filter in read/write statements and verify permissions at the application layer; READ COMMITTED **is not an authorization mechanism**. For long-running transactions, holding connections and snapshots/locks too long can also affect throughput and version cleanup; keep transactions compact and avoid waiting on external HTTP calls while holding locks.

## 9. Practice Exercises

### Exercise 1: Identify the Phenomenon Type

Given the operation sequence:

~~~text
T1: BEGIN READ COMMITTED
T1: SELECT price FROM products WHERE id = 7     -> 500
T2: BEGIN
T2: UPDATE products SET price = 550 WHERE id = 7
T2: COMMIT
T1: SELECT price FROM products WHERE id = 7     -> 550
T1: COMMIT
~~~

**Question:** Is there a dirty read? Which phenomenon occurred?

*Suggested answer:* There is no dirty read because T1 saw the new value after T2 committed. Two reads of the same row returned different results, so this is a non-repeatable read.

### Exercise 2: Checking Phantoms

T1 reads `COUNT(*)` of `PENDING` orders in tenant 42 and gets 7. T2 inserts a new `PENDING` order and commits; T1 re-reads the same condition and gets 8. This is a change to the result set, so it is considered a phantom read.

**Follow-up question:** Why does creating an index on `(tenant_id, status)` not automatically prevent phantoms?

*Hint:* An index speeds up locating rows; it does not automatically make two `SELECT` statements share a single snapshot or lock the entire condition range at READ COMMITTED.

### Exercise 3: Designing Safe Updates

Two requests concurrently add reward points to an account. Each request currently does:

~~~text
SELECT points -> compute points + delta in Java -> UPDATE SET points = ?
~~~

Rewrite using `UPDATE SET points = points + ? WHERE id = ?` and explain how to inspect the updated row count. If a maximum points cap must be enforced, place the business condition in `WHERE` or check an appropriate constraint. Compare with using a `version` column.

### Exercise 4: Testing Isolation Levels

Repeat the hands-on exercise in section 2 with **PostgreSQL** `REPEATABLE READ`. Determine the results of both `SELECT` statements after Session B commits, and explore concurrent update scenarios that can raise a serialization error in PostgreSQL. Note that this result is specific to that implementation and cannot be automatically assumed for all DBMSs.

## 10. Misconceptions to Avoid

- **"READ COMMITTED locks values until COMMIT."** False: the same row can be seen with a new version in a later statement.
- **"No dirty reads means all calculations in a transaction are consistent."** False: two `SELECT` statements can combine data from two points in time.
- **"Having a transaction prevents lost updates."** False for the read–compute–write absolute-value pattern; explicit protective design is required.
- **"Using SELECT FOR UPDATE prevents all phantoms."** False: locking already-seen rows does not automatically lock rows that may appear later.
- **"Raising isolation is the only solution."** Not necessarily: an aggregate SQL query, conditional UPDATE, constraint, or optimistic locking may solve it more accurately.
- **"READ COMMITTED uses the same snapshots/locks in every database."** False: PostgreSQL, MySQL/InnoDB, and SQL Server differ significantly.

## Key Takeaways

At the **READ COMMITTED** level, a transaction cannot read uncommitted changes from another transaction, yet **read results can change between statements** after another transaction commits. In PostgreSQL, regular `SELECT`s use a fresh snapshot per statement, so non-repeatable reads and phantom reads are observable phenomena.

When building persistence for Java, decide according to **the invariant to preserve**: a single unified query for data needed at one point in time, atomic updates for quantity changes, version checks for edits based on prior reads, or higher isolation/locks when cross-transaction rules must be protected. Verify with two independent connections on the exact DBMS running in production.
