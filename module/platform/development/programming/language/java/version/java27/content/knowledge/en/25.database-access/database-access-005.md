# Isolation, locking, and handling update conflicts in Java 27

In a multi-user application, two requests can read and update a record nearly simultaneously. If each request computes a new value based on the data it read, the final outcome can suffer from a **lost update**, violate a minimum balance, record two bookings for a single seat, or return an inconsistent state. No single `UPDATE` statement solves **every** transaction problem on its own, yet relational databases and JDBC provide clear tools to handle them.

Three key groups of tools:

- **Transaction isolation**: governs how a transaction is allowed to observe the effects of concurrent transactions.
- **Pessimistic locking**: protects a resource before or while making an update decision, such as using `SELECT ... FOR UPDATE` in database engines that support it.
- **Optimistic concurrency control**: allows reading and processing without holding long locks, but accepts the update only if the version/snapshot still matches, commonly using `UPDATE ... WHERE version = ?`.

This lesson belongs to the **Database Access** chapter in the **Java 27 and Related Knowledge** module. Examples use **standard JDBC**, `java.sql.Connection`, `PreparedStatement`, `ResultSet`, and supported transaction mechanisms. Engine-specific SQL such as `FOR UPDATE` is explicitly noted when illustrating **PostgreSQL**; do not assume all DBMSs share identical syntax and isolation behavior. The content does not use legacy Java APIs or preview features.

## 1. Learning objectives

After this lesson, you can:

1. Understand ACID, transaction boundaries, and isolation levels in JDBC.
2. Distinguish dirty reads, non-repeatable reads, phantom reads, lost updates, and write skew.
3. Understand why the same isolation level name can have different implementation details across DBMSs.
4. Use `setAutoCommit(false)`, `commit()`, `rollback()`, and `setTransactionIsolation(...)` at the right times.
5. Use row locking `SELECT ... FOR UPDATE` for workflows that read then decide on an update.
6. Use a single conditional SQL `UPDATE` statement to avoid many lost-update cases.
7. Design optimistic locking with a `version` column and check `executeUpdate()`.
8. Recognize serialization failures, deadlocks, timeouts, and build a bounded **full-transaction** retry mechanism.
9. Distinguish retrying a database transaction from retrying external effects such as sending emails or charging money.
10. Choose a strategy based on invariants, contention level, and operability.

## 2. What is a transaction, and why might a request need multiple SQL statements?

A **transaction** is a unit of work committed or rolled back according to the rules of the database management system. In many relational DBMSs, transactions uphold four **ACID** properties:

| Property | Meaning | Example |
|---|---|---|
| Atomicity | Changes in one transaction commit together or roll back when needed | A transfer must never debit without crediting |
| Consistency | Transactions must respect constraints and enforce business invariants properly | `balance >= 0`, unique keys |
| Isolation | Limits how concurrent transactions observe/affect one another | Two requests booking the same ticket simultaneously |
| Durability | Committed data is preserved per the DBMS's durability contract | Records do not vanish after a normal restart |

**ACID does not mean the database automatically understands every business rule.** Without proper constraints or transactions/locks, multiple individual transactions can each commit yet collectively break an application invariant.

For example, transferring 100 units from A to B involves at least two changes:

```sql
UPDATE accounts SET balance = balance - 100 WHERE id = 1;
UPDATE accounts SET balance = balance + 100 WHERE id = 2;
```

If these two statements run in **two different transactions**, a failure in the second statement can leave the data inconsistent with intent. Both must reside in **one transaction** with precondition checks and proper error handling.

## 3. Database race conditions differ from Java data races

A `synchronized` block in the JVM can prevent two threads of the **same process** from entering a critical section, yet provides no protection against:

- Another application instance connecting to the same database.
- A background job or batch task on another machine.
- A user running SQL through an admin tool.
- Another service modifying the same data rows.

Therefore, rules on data shared across processes must be protected via **database transactions, constraints, or explicitly designed coordination mechanisms**.

Conversely, choosing `SERIALIZABLE` in the database **does not automatically make mutable Java objects thread-safe**. Those are two distinct concurrency scopes.

## 4. Anomalies to recognize

### 4.1. Dirty read

Transaction T1 modifies a value without committing. T2 reads that value; T1 subsequently rolls back.

```text
T1: BEGIN -- UPDATE price=200 -------- ROLLBACK
T2:           SELECT price -> 200
```

T2 has read data that never reached a committed state. This is a **dirty read**. Not every DBMS permits this anomaly, even when `READ_UNCOMMITTED` is requested.

### 4.2. Non-repeatable read

T1 reads a row twice; in between, T2 updates and commits, so T1 can see two different values.

```text
T1: BEGIN -- SELECT balance -> 100 ----- SELECT balance -> 80
T2:                UPDATE balance=80 -- COMMIT
```

This matters when business logic assumes a read at the start of a transaction still holds for a decision at the end of the transaction.

### 4.3. Phantom read

T1 runs the same predicate query twice; T2 inserts, deletes, or updates rows so the matching result set changes.

```text
T1: SELECT COUNT(*) WHERE status='OPEN' -> 5
T2: INSERT INTO orders(status) VALUES ('OPEN'); COMMIT
T1: SELECT COUNT(*) WHERE status='OPEN' -> 6
```

Unlike a non-repeatable read on the **same row**, a phantom involves the **set of rows matching a predicate**.

### 4.4. Lost update

Two transactions both read a balance of 100, each computes a new balance independently, and then overwrites the result.

```text
T1: READ 100 -------- UPDATE balance=110 -- COMMIT
T2:      READ 100 --------------- UPDATE balance=120 -- COMMIT
                                  Result: 120 instead of 130
```

Depending on DBMS/isolation, one transaction may block or receive a conflict error instead of both committing. Still, an unprotected **read–compute–write** algorithm should never be deemed safe just because test runs occasionally pass.

### 4.5. Write skew

Two transactions read the same condition spanning **multiple rows**, then each updates a **different row**. Each individually acts on a valid snapshot, yet the combined committed state violates the invariant.

Example requiring at least one doctor on call:

```text
Initial: doctor A on_call=true, doctor B on_call=true

T1 reads A+B: 2 on call, so turns off A.
T2 reads A+B: 2 on call, so turns off B.

If both update different rows and both commit:
A=false, B=false -> zero doctors on call.
```

This is an important illustration of why **snapshot isolation/REPEATABLE READ is not always equivalent to SERIALIZABLE**. Locking only the single row being modified may fail to protect invariants across a set of rows.

### 4.6. Serialization anomaly

The outcome of concurrent transactions does not match any valid serial execution order, by the definition of serializability. Write skew is a prominent example in many designs.

**Not every anomaly is fully captured by the three names dirty/non-repeatable/phantom.** When selecting isolation, evaluate lost updates, write skew, predicate locking, or SSI according to the actual DBMS.

## 5. Four standard isolation levels in JDBC

`java.sql.Connection` defines the constants:

| Level | JDBC constant | General goal |
|---|---|---|
| Read uncommitted | `TRANSACTION_READ_UNCOMMITTED` | Allows weak isolation model; dirty reads possible in some DBMSs |
| Read committed | `TRANSACTION_READ_COMMITTED` | Prevents reading uncommitted data; each statement may see a new snapshot |
| Repeatable read | `TRANSACTION_REPEATABLE_READ` | Increases read stability within a transaction; details vary by DBMS |
| Serializable | `TRANSACTION_SERIALIZABLE` | Aims for results equivalent to serial execution |

The classic SQL anomaly table commonly used to introduce levels:

| Conceptual level | Dirty read | Non-repeatable read | Phantom read |
|---|---|---|---|
| READ UNCOMMITTED | Possible | Possible | Possible |
| READ COMMITTED | Prevented | Possible | Possible |
| REPEATABLE READ | Prevented | Prevented per traditional definition | Possible per common standard model |
| SERIALIZABLE | Prevented | Prevented | Prevented |

**This table is a theoretical model, not a detailed guarantee of every driver/DBMS.** For instance, PostgreSQL treats `READ UNCOMMITTED` equivalently to `READ COMMITTED`; PostgreSQL `REPEATABLE READ` has stronger snapshot semantics than the minimal table, yet can still encounter write skew. Other engines use different lock-based or MVCC implementations.

### 5.1. Never infer isolation behavior from the name alone

Verify all of the following together:

- The configured isolation level is **actually accepted by the DBMS**.
- Snapshot/read rules at each level.
- Locking behavior during `SELECT`, `UPDATE`, and index/range scans.
- Whether conflicting transactions wait or abort.
- Whether retries are required after serialization failures.

### 5.2. JDBC does not supply the isolation engine itself

JDBC is a **control API** for connections and transactions. Detecting write skew, taking row locks, running MVCC, and classifying deadlocks belong to the database engine/driver. Thus Java code can use JDBC accurately while still needing explicit DBMS assumptions to conclude anything about isolation guarantees.

## 6. Transaction boundaries in JDBC

By default, a JDBC connection typically starts in **auto-commit** mode: each standalone statement commits upon completion per the JDBC contract. When business logic requires multiple SQL statements in one transaction, disable auto-commit before executing them.

Minimal example:

```java
import java.sql.Connection;
import java.sql.SQLException;

static void performTransaction(Connection connection) throws SQLException {
    // Configure isolation before the transaction starts.
    connection.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);
    connection.setAutoCommit(false);

    try {
        // Execute PreparedStatements on the same connection.
        performStepOne(connection);
        performStepTwo(connection);

        connection.commit();
    } catch (SQLException | RuntimeException exception) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            exception.addSuppressed(rollbackFailure);
        }
        throw exception;
    }
}
```

`performStepOne` and `performStepTwo` are application-defined methods; this is an **illustrative skeleton**. If the connection comes from a pool, follow the pool's contract for resetting transaction state; never use the same `Connection` concurrently for different transactions.

### 6.1. Configuration ordering

Set `setTransactionIsolation(...)` **before** a transaction starts. Changing isolation mid-transaction can have implementation-dependent behavior or be disallowed by the driver/DBMS.

### 6.2. Never forget commit/rollback

If a method returns early without rolling back or committing, the transaction may keep holding locks or snapshots. With connection pools, that is a severe operational bug. Place transaction boundaries where there is a **single clear owner**, roll back every error path, and avoid holding transactions open while waiting on external APIs.

### 6.3. An SQL exception does not always auto-roll back everything

A statement can fail, yet transaction state afterward depends on the DBMS and error type. Some engines mark the transaction as aborted and require rollback; others allow handling errors within an appropriate scope. **When continuing safely is impossible, roll back explicitly**, rather than relying on an arbitrary `close` call instead of error logic.

## 7. Checking isolation level support

JDBC provides these APIs:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;

try (Connection connection = dataSource.getConnection()) {
    DatabaseMetaData meta = connection.getMetaData();

    boolean supported = meta.supportsTransactionIsolationLevel(
            Connection.TRANSACTION_SERIALIZABLE
    );

    System.out.println("Serializable supported: " + supported);
    System.out.println("Current isolation: " +
            connection.getTransactionIsolation());
}
```

`dataSource` illustrates a `javax.sql.DataSource` created/configured by the application.

Note: metadata can indicate supported levels but **does not fully describe each engine's actual semantics**. A driver may map a request to the nearest supported level per DBMS policy, or reject it. Read your database documentation and verify connection state after configuration.

### 7.1. Read-only does not imply strong isolation

`connection.setReadOnly(true)` is a **hint or mode** for the connection per driver/DBMS; it does not turn a transaction into a consistent snapshot or guarantee zero writes. If you need a read-only transaction with specific semantics, rely on the engine's contract and test actual behavior.

## 8. READ COMMITTED: a common choice, but read–modify–write needs protection

In PostgreSQL, `READ COMMITTED` is the common default: each statement obtains an appropriate snapshot as of statement start. A subsequent `SELECT` can see new commits from another transaction.

Example:

```sql
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED;

SELECT balance FROM accounts WHERE id = 1;
-- Another transaction may COMMIT an update to id=1 in between.

SELECT balance FROM accounts WHERE id = 1;
COMMIT;
```

The two `SELECT` statements can return different balances. If code reads a balance, adds an amount in Java, and writes back:

```sql
UPDATE accounts
SET balance = 150000
WHERE id = 1;
```

it can overwrite another user's update because the final statement **does not check** the prior value or version.

The fix does not always require raising isolation system-wide: for counters or additive balances, a single `UPDATE` expressing the transformation directly in the database is often simpler; for multi-step read-then-decide workflows, use pessimistic locks, optimistic versioning, or serializable transactions.

## 9. REPEATABLE READ, MVCC, and snapshot isolation

**MVCC (Multi-Version Concurrency Control)** maintains multiple versions of data so reads and writes can proceed concurrently without always blocking one another like coarse locking.

In some DBMSs (such as PostgreSQL), `REPEATABLE READ` uses a transaction-level snapshot: ordinary reads inside the transaction see a more consistent snapshot than `READ COMMITTED`.

That **does not mean every invariant is safe**:

- Two transactions can read a condition across multiple rows.
- Each transaction writes to a different row.
- If the engine detects no direct conflict at that level, they can produce **write skew**.

Likewise, a newer version committed by another transaction may **not become visible** to a transaction holding an older snapshot, even after waiting.

### 9.1. MVCC does not mean "no locks"

In many MVCC DBMSs, `UPDATE`/`DELETE` can still hit row-level conflicts, and `SELECT FOR UPDATE` still carries locking semantics. Using snapshots does not eliminate deadlocks or retry requirements.

### 9.2. Stronger isolation can surface contention errors instead of silently committing

For example, in PostgreSQL, a `REPEATABLE READ` transaction attempting to update a row already modified by a concurrent transaction can fail with a concurrent-update/serialization error. This is a **signal to handle**, not a reason to ignore exceptions and report success.

## 10. SERIALIZABLE: correctness conditions and cost

`SERIALIZABLE` aims for behavior **equivalent to some serial execution order** of the committed transactions. It helps when complex invariants span multiple rows and cannot be easily protected by a single conditional update or a fixed set of row locks.

In PostgreSQL, serializable isolation tracks dependencies and may **abort a transaction** when it detects an execution schedule that cannot guarantee serializability. Application tasks must **retry the transaction from the beginning** on errors classified as retryable.

```sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

-- Read rows to decide whether enough doctors are on call.
-- Perform updates valid under the snapshot.
-- COMMIT may fail with a serialization failure.

COMMIT;
```

**Key points:**

- Serializable does not mean all transactions execute one-by-one under a global mutex.
- Serializable can increase dependency-tracking overhead, contention, and retry rates.
- Never replace constraints/validation with the assumption that “because it is serializable, all data is valid.”
- When a transaction aborts, **do not retry only the final SQL statement**. Re-read the data and re-evaluate decisions in a **new transaction**.

## 11. Pessimistic locking: lock before updating

**Pessimistic locking** assumes contention is likely enough to warrant acquiring appropriate access locks on the relevant rows before deciding on updates.

In PostgreSQL:

```sql
SELECT balance
FROM accounts
WHERE id = 1
FOR UPDATE;
```

is used **inside a transaction** to request an appropriate row-level lock. Other transactions needing a conflicting write lock on that row may have to wait until the current transaction commits or rolls back.

### 11.1. Why is SELECT before UPDATE usually insufficient?

Without locking:

```text
T1: SELECT balance=100
T2: SELECT balance=100
T1: UPDATE balance=70   -- Deducts 30
T2: UPDATE balance=50   -- Deducts 50 from stale snapshot
```

If both commit, the total deduction can be wrong: subtracting 30 and 50 should leave 20.

With appropriate locking:

```text
T1: BEGIN; SELECT ... FOR UPDATE;  -- holds lock
T2: BEGIN; SELECT ... FOR UPDATE;  -- may wait
T1: checks, UPDATE, COMMIT
T2: proceeds per isolation/engine policy, reading/processing the updated state
```

Depending on isolation level and DBMS, T2 may read the updated version or hit a serialization/concurrency error requiring a retry. **Do not draw one universal conclusion for every isolation level solely from `FOR UPDATE` syntax.**

### 11.2. When does locking make sense?

- Transferring money between two accounts.
- Reserving inventory with remaining stock and quota rules.
- Claiming a job from a queue table (depending on model and SQL dialect).
- Workflows that must read a row, verify constraints, and update within the same transaction.

### 11.3. Limits of row locks

Locking a single row **does not necessarily protect a predicate over an entire set of rows**, especially when concurrent transactions can insert new matching rows. If the invariant is “at least one doctor must stay on call,” identify the **full dataset requiring coordination**; you may lock all relevant rows, use suitable constraints, use a dedicated coordination record, or use `SERIALIZABLE`.

## 12. PostgreSQL example: accounts schema and invariants to protect

To give concrete input for the upcoming Java examples, assume a PostgreSQL database with this schema:

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    balance BIGINT NOT NULL CHECK (balance >= 0),
    version BIGINT NOT NULL DEFAULT 0 CHECK (version >= 0)
);

INSERT INTO accounts (id, balance, version)
VALUES
    (1, 100000, 0),
    (2, 50000, 0);
```

**This SQL prepares study data** and should be run only on a test database. Never run `CREATE TABLE`/`INSERT` against a production database holding live tables or real data.

### 12.1. Why do we need both CHECK and application logic?

- `CHECK (balance >= 0)` is the **final safety net** in the database.
- The application must check balances to produce clear business error messages and avoid attempting obviously invalid updates.
- `version` detects updates based on stale snapshots.
- `PRIMARY KEY` guarantees unique IDs.

Constraints do not replace transaction isolation entirely, but they help enforce invariants **even when other code modifies the database**.

### 12.2. JDBC drivers are not bundled for every DBMS

The JDK ships the `java.sql` API, but to connect to PostgreSQL you need a compatible **PostgreSQL JDBC driver**, a running database, and valid credentials.

Example JDBC URL:

```text
jdbc:postgresql://localhost:5432/demo
```

When running the lesson, place the driver JAR on the runtime classpath from a valid dependency or manage dependencies via a build tool. Never hardcode passwords in source; the Java examples read `JDBC_URL`, `JDBC_USER`, and `JDBC_PASSWORD` from the environment.

## 13. Complete example: money transfer using SELECT FOR UPDATE

The following example targets **PostgreSQL**. It locks both account rows **in ascending ID order** before checking balances and updating, reducing deadlock risk when opposite-direction transfers occur concurrently.

Save as `JdbcPessimisticTransferDemo.java`:

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public class JdbcPessimisticTransferDemo {

    private static long lockAndReadBalance(
            Connection connection,
            long accountId
    ) throws SQLException {

        String sql = """
                SELECT balance
                FROM accounts
                WHERE id = ?
                FOR UPDATE
                """;

        try (PreparedStatement statement =
                connection.prepareStatement(sql)) {

            statement.setLong(1, accountId);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException(
                            "Account not found: " + accountId
                    );
                }
                return rs.getLong("balance");
            }
        }
    }

    private static void updateBalance(
            Connection connection,
            long accountId,
            long balance
    ) throws SQLException {

        String sql = """
                UPDATE accounts
                SET balance = ?,
                    version = version + 1
                WHERE id = ?
                """;

        try (PreparedStatement statement =
                connection.prepareStatement(sql)) {

            statement.setLong(1, balance);
            statement.setLong(2, accountId);

            if (statement.executeUpdate() != 1) {
                throw new SQLException(
                        "Account update did not affect one row"
                );
            }
        }
    }

    static void transfer(
            String url,
            String user,
            String password,
            long fromId,
            long toId,
            long amount
    ) throws SQLException {

        if (fromId == toId || amount <= 0) {
            throw new IllegalArgumentException(
                    "Distinct accounts and positive amount required"
            );
        }

        try (Connection connection =
                DriverManager.getConnection(url, user, password)) {

            connection.setTransactionIsolation(
                    Connection.TRANSACTION_READ_COMMITTED
            );
            connection.setAutoCommit(false);

            try {
                long firstId = Math.min(fromId, toId);
                long secondId = Math.max(fromId, toId);

                long firstBalance =
                        lockAndReadBalance(connection, firstId);
                long secondBalance =
                        lockAndReadBalance(connection, secondId);

                long senderBalance = fromId == firstId
                        ? firstBalance
                        : secondBalance;

                long receiverBalance = toId == firstId
                        ? firstBalance
                        : secondBalance;

                if (senderBalance < amount) {
                    throw new IllegalArgumentException(
                            "Insufficient balance"
                    );
                }

                long newSender =
                        Math.subtractExact(senderBalance, amount);
                long newReceiver =
                        Math.addExact(receiverBalance, amount);

                updateBalance(connection, fromId, newSender);
                updateBalance(connection, toId, newReceiver);

                connection.commit();
            } catch (SQLException | RuntimeException exception) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    exception.addSuppressed(rollbackFailure);
                }
                throw exception;
            }
        }
    }

    public static void main(String[] args) throws SQLException {
        if (args.length != 3) {
            System.err.println(
                    "Usage: java JdbcPessimisticTransferDemo "
                    + "<fromId> <toId> <amount>"
            );
            return;
        }

        String url = requiredEnv("JDBC_URL");
        String user = requiredEnv("JDBC_USER");
        String password = requiredEnv("JDBC_PASSWORD");

        transfer(
                url,
                user,
                password,
                Long.parseLong(args[0]),
                Long.parseLong(args[1]),
                Long.parseLong(args[2])
        );

        System.out.println("Transfer committed");
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);

        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Missing environment variable: " + key
            );
        }

        return value;
    }
}
```

### 13.1. Running in a study environment

Prepare PostgreSQL and run the schema from Section 12, then add the JDBC driver to the **runtime classpath**. Compile:

```bash
javac JdbcPessimisticTransferDemo.java
```

In PowerShell, once `JDBC_URL`, `JDBC_USER`, and `JDBC_PASSWORD` are set and the driver JAR is at your chosen path, run:

```powershell
java -cp ".;path\to\postgresql-driver.jar" JdbcPessimisticTransferDemo 1 2 1000
```

On POSIX shells, the classpath separator is typically a colon:

```bash
java -cp ".:path/to/postgresql-driver.jar" JdbcPessimisticTransferDemo 1 2 1000
```

On success, the program prints:

```text
Transfer committed
```

Starting with A=100000 and B=50000, after transferring 1000 from ID=1 to ID=2, the balances become **99000** and **51000** respectively; both rows' `version` column increments by one.

### 13.2. Why does lock ordering matter?

If T1 locks A and waits for B while T2 locks B and waits for A, a deadlock cycle can form. Ascending ID order makes all code paths use the **same order** for those two rows.

This **reduces** deadlock risk, though it does not guarantee eliminating all deadlocks across a system: other transactions may lock additional tables/rows, indexes, or follow different orders.

### 13.3. Why does the code still need rollback?

- Insufficient balance.
- Missing account ID.
- `Math.addExact` overflow.
- `UPDATE` did not affect exactly one row.
- Database returns a locking, deadlock, or network error.

In all those cases, uncommitted changes must not be finalized as a successful transaction. The `catch` block rolls back and rethrows, letting the caller decide whether to retry or report an error.

### 13.4. Limitations of the example

Real financial applications also need **idempotency keys, audit trails, authorization, transaction logs, auditing, commit-time disconnect handling, and duplicate-transfer prevention**. This pattern demonstrates locking and atomic updates across two rows only, not a complete payment system.

## 14. A single conditional UPDATE: sometimes better than SELECT FOR UPDATE

If business logic only needs one modification on a single row, let the database apply the update directly:

```sql
UPDATE accounts
SET balance = balance - 1000,
    version = version + 1
WHERE id = 1
  AND balance >= 1000;
```

Then check the affected row count:

- **1 row:** update succeeded.
- **0 rows:** account does not exist or precondition `balance >= 1000` failed.

Such an `UPDATE` executes read–modify–write on the row **within a single statement** under the DBMS's concurrency mechanism, instead of pulling the old value into Java and sending back an unconditional new literal.

In JDBC:

```java
String sql = """
        UPDATE accounts
        SET balance = balance - ?,
            version = version + 1
        WHERE id = ?
          AND balance >= ?
        """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, amount);
    statement.setLong(2, accountId);
    statement.setLong(3, amount);

    int affected = statement.executeUpdate();

    if (affected != 1) {
        // Precondition failed or account does not exist.
    }
}
```

In this snippet, `connection` is an existing JDBC connection and `amount` must be verified **positive** beforehand. For a standalone autocommit operation, the DBMS commits per connection rules. When multiple changes must stay consistent together, wrap the statements in a transaction as in Section 13.

### 14.1. Do not check with SELECT and then UPDATE unnecessarily

The following has a race window without proper protection:

```java
// Anti-pattern illustration:
// long current = selectBalance(connection, id);
// if (current >= amount) {
//     updateBalance(connection, id, current - amount);
// }
```

If only a conditional decrement is needed, `UPDATE ... WHERE balance >= ?` is usually clearer and requires fewer round trips.

### 14.2. Cases requiring logic beyond a single row

If you need to inspect multiple rows, update related tables, or uphold a complex invariant, a conditional update on **one row** may be insufficient. Combine a transaction with locking, optimistic versioning, or `SERIALIZABLE` as required by the problem.

## 15. Optimistic locking: checking version instead of holding long locks

**Optimistic locking** fits when conflicts are infrequent or when reading/computing happens prior to deciding to commit, provided a final check confirms the snapshot is still valid.

Common pattern:

1. Read `balance` and `version`.
2. Compute `newBalance` in Java.
3. Execute:

```sql
UPDATE accounts
SET balance = ?,
    version = version + 1
WHERE id = ?
  AND version = ?;
```

4. If **1 row** is affected, the update wins.
5. If **0 rows** are affected, data changed or the row no longer exists. Fetch a fresh snapshot and re-evaluate per business rules; **never silently treat 0 rows as success**.

### 15.1. Why does a version column work?

Suppose two clients both read:

```text
id=1, balance=100000, version=7
```

Client A updates with `WHERE version=7`, and the database increments `version` to 8. Client B tries to update with `version=7`, finds no matching row, and `executeUpdate()` returns 0.

Instead of overwriting A's change, B receives a **conflict signal**.

### 15.2. A version column does not enforce all business rules on its own

Even with optimistic versioning, Java must check for non-negative balances, overflow, authorization, and cross-row constraints. Database constraints remain the final safety net.

### 15.3. Do not confuse optimistic locking with transaction-free SQL

An `UPDATE ... WHERE version=?` is still a database statement transaction. If an operation spans multiple SQL statements or tables that must succeed together, they still must belong to one transaction with explicit commit/rollback.

## 16. Complete example: optimistic update + version-conflict retry

`JdbcOptimisticBalanceDemo.java` uses the same PostgreSQL schema from Section 12. It attempts to update a balance guarded by `version`. Each retry **opens a new transaction**, re-reads the snapshot, and recalculates the new value.

```java
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public class JdbcOptimisticBalanceDemo {

    private static final int MAX_ATTEMPTS = 5;

    record Snapshot(long balance, long version) {
    }

    private static Snapshot readSnapshot(
            Connection connection,
            long accountId
    ) throws SQLException {

        String sql = """
                SELECT balance, version
                FROM accounts
                WHERE id = ?
                """;

        try (PreparedStatement statement =
                connection.prepareStatement(sql)) {

            statement.setLong(1, accountId);

            try (ResultSet rs = statement.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException(
                            "Account not found: " + accountId
                    );
                }

                return new Snapshot(
                        rs.getLong("balance"),
                        rs.getLong("version")
                );
            }
        }
    }

    private static int updateIfVersionMatches(
            Connection connection,
            long accountId,
            long newBalance,
            long expectedVersion
    ) throws SQLException {

        String sql = """
                UPDATE accounts
                SET balance = ?,
                    version = version + 1
                WHERE id = ?
                  AND version = ?
                """;

        try (PreparedStatement statement =
                connection.prepareStatement(sql)) {

            statement.setLong(1, newBalance);
            statement.setLong(2, accountId);
            statement.setLong(3, expectedVersion);

            return statement.executeUpdate();
        }
    }

    static void changeBalance(
            String url,
            String user,
            String password,
            long accountId,
            long delta
    ) throws SQLException {

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {

            try (Connection connection =
                    DriverManager.getConnection(url, user, password)) {

                connection.setTransactionIsolation(
                        Connection.TRANSACTION_READ_COMMITTED
                );
                connection.setAutoCommit(false);

                try {
                    Snapshot snapshot =
                            readSnapshot(connection, accountId);

                    long newBalance =
                            Math.addExact(snapshot.balance(), delta);

                    if (newBalance < 0) {
                        throw new IllegalArgumentException(
                                "Insufficient balance"
                        );
                    }

                    int updated = updateIfVersionMatches(
                            connection,
                            accountId,
                            newBalance,
                            snapshot.version()
                    );

                    if (updated == 1) {
                        connection.commit();
                        return;
                    }

                    // updated == 0: stale snapshot, retry from the beginning.
                    connection.rollback();

                } catch (SQLException | RuntimeException exception) {
                    try {
                        connection.rollback();
                    } catch (SQLException rollbackFailure) {
                        exception.addSuppressed(rollbackFailure);
                    }
                    throw exception;
                }
            }
        }

        throw new SQLException(
                "Optimistic conflict after " + MAX_ATTEMPTS + " attempts"
        );
    }

    public static void main(String[] args) throws SQLException {
        if (args.length != 2) {
            System.err.println(
                    "Usage: java JdbcOptimisticBalanceDemo "
                    + "<accountId> <delta>"
            );
            return;
        }

        String url = requiredEnv("JDBC_URL");
        String user = requiredEnv("JDBC_USER");
        String password = requiredEnv("JDBC_PASSWORD");

        changeBalance(
                url,
                user,
                password,
                Long.parseLong(args[0]),
                Long.parseLong(args[1])
        );

        System.out.println("Update committed");
    }

    private static String requiredEnv(String key) {
        String value = System.getenv(key);

        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Missing environment variable: " + key
            );
        }

        return value;
    }
}
```

Compile:

```bash
javac JdbcOptimisticBalanceDemo.java
```

Run in PowerShell after configuring environment/driver:

```powershell
java -cp ".;path\to\postgresql-driver.jar" JdbcOptimisticBalanceDemo 1 500
```

On success:

```text
Update committed
```

### 16.1. Why must each attempt use a fresh transaction?

When `UPDATE` affects 0 rows, the current transaction made decisions based on a snapshot that is no longer valid. The code rolls back, closes the connection, opens a fresh connection on the next attempt, **re-reads the data**, and recomputes.

This pattern handles **version conflicts where the update returns 0**. It does **not** yet handle retryable SQL exceptions such as deadlocks/serialization failures or disconnects: those are thrown to the caller. In production, add SQLState classification, deadlines, and backoff as described in the upcoming sections.

### 16.2. Side effects must not reside inside a retryable block

If you calculate a balance and immediately call an HTTP payment API inside each attempt, one request could charge **multiple times** on conflicts or post-commit disconnects. Separate database decisions from external side effects and use appropriate idempotency/outbox mechanisms.

### 16.3. Strengths and limits

Strengths: avoids holding row locks across long read/compute intervals, and updates explicitly only when the snapshot remains valid.

Limits: under heavy contention many attempts can fail; the database may still take row-level locks during `UPDATE`; optimistic concurrency **does not mean the database uses zero locks**.

## 17. Choosing pessimistic vs. optimistic locking?

| Scenario | Pessimistic | Optimistic |
|---|---|---|
| Rare conflicts, many reads | May take unnecessary locks | Often suitable |
| High contention on the same row | Can reduce business retries | May cause many failed attempts |
| Invariant across multiple rows | Lock the right set of rows, or serializable | Single-row version may not suffice |
| User keeps an edit screen open for minutes | Never hold transactions/locks while user thinks | Versioning fits better |
| Transfer between two rows in DB | Ordered locking, update in one transaction | Possible, requires full conflict handling/rollback |
| Simple counter increment | Often overly complex | Usually needs no snapshot; use `UPDATE count=count+1` |
| Complex multi-statement SQL logic | Need lock order / transaction design | Ensure all updates are conditional or serializable |
| Predictable response times needed | May experience lock waits | May need retries/backoff |

Do not pick by slogans like “optimistic is always faster” or “locking is always safer.” Start from **invariants, data scope, contention levels, transaction usage, and DBMS behavior**.

## 18. Deadlocks: two transactions waiting on each other

Example:

```text
T1: LOCK account 1
T2: LOCK account 2
T1: waits for LOCK account 2
T2: waits for LOCK account 1
=> deadlock cycle
```

Many databases detect deadlocks and pick one transaction as a victim to abort. In PostgreSQL, deadlock errors carry SQLSTATE `40P01`; serialization failures typically carry SQLSTATE `40001`.

### 18.1. Reducing deadlock risk

- Lock resources **in the same order application-wide**, such as ascending ID.
- Keep transactions short; avoid network calls while holding locks.
- Use appropriate indexes so queries touch only the rows they need to process.
- Do not mix lock orders across different services/DAOs without a convention.
- Allow bounded retries for properly classified deadlock errors.

### 18.2. Deadlocks can still occur even with lock ordering

A transaction may lock tables/rows via triggers, index maintenance, foreign keys, or other code paths. Lock ordering **reduces** risk; it is not an absolute guarantee against all deadlocks.

## 19. Lock wait timeouts, NOWAIT, and SKIP LOCKED

A transaction can wait a long time when a row is locked. In PostgreSQL, variants are available:

```sql
SELECT id
FROM jobs
WHERE status = 'PENDING'
ORDER BY id
FOR UPDATE SKIP LOCKED;
```

`SKIP LOCKED` skips rows that cannot immediately acquire a row lock per the engine's mechanics. It is useful in **certain worker queues** where multiple consumers compete to claim jobs.

### 19.1. Do not use SKIP LOCKED indiscriminately on transactional data

If a money transfer needs account ID=1 while it is locked, **skipping that row** does not mean the account does not exist or lacks funds. For workflows needing a complete, consistent view, `SKIP LOCKED` yields a partial view of rows.

### 19.2. NOWAIT

In PostgreSQL:

```sql
SELECT balance
FROM accounts
WHERE id = 1
FOR UPDATE NOWAIT;
```

Instead of waiting on a held row lock, the query fails immediately when the lock cannot be acquired. The application must distinguish **resource busy** from **not found** and decide whether to retry or return an appropriate response.

### 19.3. Query timeout and transaction timeout

JDBC has `Statement.setQueryTimeout(seconds)`; enforcement and scope depend on the driver. Databases typically also offer lock timeout/statement timeout settings. **Do not assume a query timeout cleanly cancels the entire transaction.** After a timeout, check transaction state and roll back if continuing safely is not possible.

## 20. Transaction retries: classifying errors and re-running the whole decision

Some concurrency errors are **transient**: they can resolve if the transaction is retried against fresh state. However, not every `SQLException` should be retried.

Conceptual policy example:

| Situation | Should retry? | Condition |
|---|---|---|
| Optimistic version mismatch (0 updated) | Possible | Read fresh snapshot, bound attempts |
| Serialization failure | Usually yes | Retry entire transaction per DBMS contract |
| Deadlock victim | Usually yes | Retry transaction within bounds |
| Unique constraint violation | Business dependent | Often a genuine conflict to report to caller |
| Wrong password or DB permissions | No | Config/authorization will not self-heal |
| SQL syntax error | No | Code fix needed |
| Insufficient funds | Usually no | Business outcome, not a transient SQL error |
| Disconnect **after possible commit** | Extra care required | Commit outcome may be unknown; use idempotency/reconciliation |

### 20.1. SQLState and JDBC exceptions

`SQLException.getSQLState()` returns a DBMS/driver status code. For PostgreSQL, typically:

- `40001`: serialization failure.
- `40P01`: deadlock detected.

`SQLTransactionRollbackException` and `SQLTransientException` are Java types that help classify errors in some drivers, yet **never assume all drivers use the same subclasses or SQLState codes**. Always consult the documentation for the DBMS in operation.

Example PostgreSQL-specific check:

```java
import java.sql.SQLException;

static boolean isRetryablePostgres(SQLException exception) {
    String sqlState = exception.getSQLState();
    return "40001".equals(sqlState)
            || "40P01".equals(sqlState);
}
```

The snippet above does not walk chained/nested exceptions; production code may need to inspect `getNextException()` or exception causes by policy.

### 20.2. Scoping retries properly

Each attempt must re-execute:

1. Open a fresh transaction.
2. Read the state used to make decisions.
3. Apply business validation.
4. Execute all SQL statements dependent on that decision.
5. Commit.
6. On a retryable error: roll back and retry with a fresh snapshot.

You cannot retry only `COMMIT` or the last `UPDATE` after a transaction has aborted, because earlier decisions relied on a stale snapshot.

### 20.3. Bounded retries and backoff

Example policy:

```text
Maximum 3-5 attempts
Total deadline cap
Exponential backoff with slight jitter
Emit conflict/retry metrics
Return overload error when unrecoverable
```

Never retry infinitely: under heavy contention, unbounded retries can overload the database further. Choose attempt counts and backoff based on latency SLOs and actual load.

## 21. Idempotency and ambiguous commit outcomes

A hard failure case: the application sends `COMMIT`, the database commits successfully, and the connection drops **before the application receives the acknowledgment**.

The app sees a network error and cannot tell whether the transaction committed. Automatically repeating a money transfer without a transaction identity can credit funds **twice**.

### 21.1. Idempotency key

Each business command can carry a unique key supplied by the caller. Example table design:

```sql
CREATE TABLE transfer_requests (
    request_id VARCHAR(100) PRIMARY KEY,
    from_id BIGINT NOT NULL,
    to_id BIGINT NOT NULL,
    amount BIGINT NOT NULL CHECK (amount > 0),
    status VARCHAR(20) NOT NULL
);
```

One transaction can record `request_id` alongside the balance changes per contract. Repeated calls with the same key must distinguish:

- Request already completed: return the recorded outcome.
- Request in progress: wait or read status per rules.
- Duplicate key with different payload: return an error instead of executing new contents.

**A single PRIMARY KEY does not by itself constitute a complete idempotency protocol.** You also must define request/result write ordering, rollbacks, in-flight requests, failed requests, and crash recovery.

### 21.2. External side effects and transactional outbox

SQL transactions do not span emails, HTTP calls, or external messaging systems automatically. A common pattern is the **transactional outbox**: persist business data and an outbox event within the same database transaction, then have a separate worker read and publish events. Consumers should be idempotent because events may be redelivered.

This architecture supports consistency between data and event emission; it is **not automatic exactly-once delivery**.

## 22. SAVEPOINT is not an independent transaction

JDBC provides `Savepoint`:

```java
import java.sql.Connection;
import java.sql.Savepoint;

connection.setAutoCommit(false);

Savepoint savepoint = connection.setSavepoint();

try {
    // Execute a group of statements.
} catch (Exception exception) {
    connection.rollback(savepoint);
}
```

This is an **illustrative skeleton** inside an already started transaction. Savepoints allow partial rollback where supported by the DBMS, yet:

- They do not create an independent transaction that commits separately.
- They do not replace outer transaction handling.
- They do not guarantee arbitrary errors permit continuing the transaction.
- They do not replace full-transaction retries when serialization failures/deadlocks invalidate the transaction.

To verify support, check `DatabaseMetaData.supportsSavepoints()` and inspect engine behavior.

## 23. Keep transactions short; avoid holding locks during external calls

An anti-pattern:

```text
BEGIN
SELECT ... FOR UPDATE
External HTTP call (2 seconds)
Wait for user confirmation (many seconds)
UPDATE ...
COMMIT
```

Rows remain locked while waiting on uncontrollable systems, increasing lock contention and latency. The longer a transaction stays open, the greater the chance of deadlocks, timeouts, or conflicts.

A more resilient design may include:

1. Pre-validate data that does not require locks.
2. Make external service calls before or after the transaction per the chosen saga/outbox/idempotency architecture.
3. Inside the transaction, run only the reads/writes needed to uphold invariants.
4. Commit promptly, then run post-transaction steps with recovery mechanisms.

**Never blindly move an HTTP call outside a transaction if doing so breaks business correctness.** Define a cross-system consistency workflow, especially for payments.

## 24. Connection pools, virtual threads, and DB-layer concurrency

In modern Java, virtual threads help serve many blocking tasks on the application side. However, the database still has:

- Connection limits.
- Active transaction limits.
- Lock, CPU, and I/O limits.
- Per-query and per-snapshot overhead.
- Contention bottlenecks on “hot” rows.

**Having many virtual threads does not mean opening thousands of JDBC connections.** Use a bounded connection pool, admission/backpressure controls, and well-chosen query/transaction timeouts.

### 24.1. Never share one Connection across concurrent transactions

`Connection` represents session/transaction state. To prevent task A from accidentally committing or rolling back task B's work, do not pass the same mutable connection to threads running independent transactions.

Each unit of work normally **borrows a connection from the pool**, uses it for its transaction scope, and returns it to the pool. Resetting isolation, auto-commit, and session state must follow the pool's contract.

### 24.2. Do not change isolation for all requests blindly

Raising every transaction to `SERIALIZABLE` can spike aborts/retries; lowering everything to `READ_COMMITTED` can break invariants if code relied on stronger snapshots. Choose isolation **per workflow** and test under contention.

## 25. Observability: monitoring conflicts and locks

Key metrics:

| Metric | What it reveals |
|---|---|
| Lock wait time | How long transactions wait on each other |
| Deadlock count | Whether wait cycles are detected by the DBMS |
| Serialization failures | Concurrent schedules rejected by the DBMS |
| Optimistic version conflicts | How many updates failed due to stale snapshots |
| Transaction duration | How long locks/snapshots remain active |
| Connection pool saturation | Whether connections are scarce for incoming requests |
| Query latency p95/p99 | Tail latency under load |
| Retry rate/attempts | Whether transactions are retrying excessively |
| Rows affected | Whether expected single-row updates actually match 1 row |
| Constraint violations | Whether the app frequently hits final safety-net invariants |

Log appropriate transaction/request IDs, but never print credentials, personal balances, or sensitive data without controls. Recording correlation IDs and rollback reasons enables investigation without guessing from timestamp order.

## 26. Quick decision table

| Need | Solution to consider | Warning |
|---|---|---|
| Increment a single-row counter | `UPDATE count=count+1` | Check overflow/constraints |
| Conditional balance debit | `UPDATE ... WHERE balance >= ?` | Check rows affected |
| Read then update a high-contention row | `SELECT FOR UPDATE` in transaction | Lock wait/deadlocks |
| Long edit screen, rare conflicts | Optimistic versioning | Handle 0 rows and UI conflicts |
| Invariant across multiple rows | Lock relevant row set or SERIALIZABLE | Analyze write skew and predicates |
| Transaction aborted due to serialization | Retry entire transaction | Bounded attempts, backoff, idempotency |
| Updating accounts on two rows | Single transaction with consistent lock order | Never hold locks during HTTP calls |
| Multi-query reporting snapshot | Isolation with DBMS-appropriate snapshot | Read committed can show varying state between queries |
| Multi-consumer worker queue | `SKIP LOCKED` if engine/design suits | Do not use when full dataset reads are required |
| Many virtual threads accessing DB | Bounded connection pool | Do not scale connections unboundedly |

## 27. Common mistakes and misconceptions

| Misconception | Reality |
|---|---|
| Java `synchronized` protects across all app instances | Does not stop other processes/services from updating the DB |
| With auto-commit enabled, two SQL statements form one transaction | Usually each statement is its own transaction |
| `READ COMMITTED` prevents all lost updates | Must check read–modify–write and DBMS semantics |
| `REPEATABLE READ` is always equivalent to SERIALIZABLE | Write skew can still happen in many MVCC engines |
| `SERIALIZABLE` means the database never aborts | Serialization failures are one way DBs preserve correctness |
| MVCC DBs have no locks | Row writes/locks can still conflict |
| `SELECT FOR UPDATE` works identically across all DBs | Syntax/semantics depend on dialect and isolation |
| Locking one row protects all multi-row predicates | Write skew/phantoms still require analysis |
| `executeUpdate() == 0` is always a JDBC error | Can be a conflict or unmet business precondition |
| A `version` column fixes bad data automatically | It detects stale snapshots; validation/constraints are still needed |
| Optimistic locking takes zero row locks | Database still takes locks when executing `UPDATE` |
| Retrying only the failed UPDATE is enough | Many errors require retrying the **entire transaction** |
| Catching every `SQLException` and retrying forever | Config, SQL, or business errors are not transient |
| A `COMMIT` error guarantees nothing committed | Disconnects can leave outcomes ambiguous; reconciliation needed |
| Having an idempotency key guarantees exactly-once | Requires explicit result persistence and recovery protocol |
| `SKIP LOCKED` always returns the full dataset | It skips rows currently locked |
| Query timeout auto-rolls back and restores connection | Driver/DBMS dependent; inspect connection state |
| Virtual threads remove DB connection limits | Databases still have finite pools and resources |
| Holding transactions open during HTTP waits is harmless | Increases lock waits, timeouts, and deadlock risk |

## 28. Practice exercises

### Exercise 1. Simulating a lost update

Create a `counters(id, value)` table with one row initialized to 0. Write two transactions that both `SELECT value`, add 1 in Java, and then `UPDATE value=?`. Run them concurrently under appropriate isolation to observe lost updates. Then fix it using `UPDATE counters SET value=value+1 WHERE id=?`.

### Exercise 2. Isolation anomalies

Draw two-transaction timelines illustrating dirty read, non-repeatable read, and phantom read. Identify the minimum level aiming to prevent each anomaly per the theoretical table, then verify your specific DBMS's actual implementation behavior.

### Exercise 3. JDBC transaction

Write a transfer method using `Connection.setAutoCommit(false)`, two `PreparedStatement`s, and `commit`/`rollback`. Explain what happens if the second update fails and why the first must not commit alone.

### Exercise 4. Pessimistic lock

Using PostgreSQL and `SELECT ... FOR UPDATE`, lock an account before debiting. Open two sessions, keep transaction T1 uncommitted, and attempt an update from T2. Describe the lock wait and the difference between commit and rollback.

### Exercise 5. Atomic conditional update

Write `withdraw(accountId, amount)` using **one SQL statement** with `balance >= ?`. Check `executeUpdate()` and handle 0 rows. Test multiple concurrent clients withdrawing from the same account.

### Exercise 6. Optimistic version

Create `documents(id, content, version)`. Two clients both read version 4 and edit different content. Use `UPDATE ... WHERE version=?`; explain why only one succeeds, then propose conflict UX (error notice or merge).

### Exercise 7. Write skew

Design an on-call doctors table and invariant “at least one doctor on call.” Have two transactions both read the count and each turn off a different doctor. Analyze when write skew happens. Compare locking the row set vs. `SERIALIZABLE`.

### Exercise 8. Deadlocks and lock ordering

Create two opposing transfers with reversed lock orders. Observe a deadlock error in a test database. Then fix all code to lock accounts in ascending ID order; explain the limits of this measure.

### Exercise 9. Retrying transactions

Write a retry wrapper capped at three attempts for PostgreSQL SQLSTATE `40001` and `40P01`, opening a **fresh connection/transaction** each time. Do not retry syntax errors or insufficient balance. Add brief backoff and an overall deadline.

### Exercise 10. Idempotency

Design a `transfer_requests` table with a unique request ID. Describe how to handle a client resending after losing the response post-commit, and how to reject mismatched payloads reusing the same key. Explain why HTTP retries alone do not guarantee exactly-once.

### Exercise 11. Multi-layer isolation

An app uses Java virtual threads and a connection pool capped at 20 connections, serving 1000 concurrent requests. Identify potential bottlenecks across the pool, database locks, and external APIs. Propose timeouts, admission control, and metrics to track.

### Exercise 12. Choosing a strategy

For four cases—incrementing a view count, editing a profile via a long-lived form, booking the last remaining seat, and dispatching a multi-worker queue—pick atomic SQL, optimistic versioning, pessimistic locking, or `SKIP LOCKED`. State invariants and remaining risks.

## 29. Summary

**Isolation** determines how transactions see and interact with concurrent transactions. The four JDBC levels give standard names, yet actual DBMS semantics—especially around MVCC, `REPEATABLE READ`, `SERIALIZABLE`, and anomalies like **lost update** and **write skew**—must be understood.

**Pessimistic locking** such as PostgreSQL `SELECT ... FOR UPDATE` fits when rows must be locked prior to deciding; keep transactions short, lock resources in a consistent order, and handle deadlocks. **Optimistic locking** uses `version` with `UPDATE ... WHERE version=?` to detect stale snapshots; on conflict, re-read and re-evaluate instead of silently overwriting.

When only conditional increments/decrements on a **single row** are needed, a direct `UPDATE` statement expressing the calculation is usually simpler and safer than `SELECT` followed by writing Java-computed values. For invariants spanning **multiple rows**, analyze locking strategies or use strong isolation with retries.

Finally, **retries must be bounded and scoped to the whole transaction**, separating serialization/deadlock errors from business failures. Disconnecting after `COMMIT` can leave ambiguous outcomes; design **idempotency**, reconciliation, and outbox patterns when coordinating with external systems. The goal of Java 27 JDBC is not just “SQL that runs,” but preserving data invariants across concurrent requests, threads, and application instances.

## References

- [Java SE 27 API — java.sql.Connection](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/Connection.html)
- [Java SE 27 API — java.sql.PreparedStatement](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/PreparedStatement.html)
- [Java SE 27 API — java.sql.SQLException](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/SQLException.html)
- [Java SE 27 API — java.sql.SQLTransactionRollbackException](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/SQLTransactionRollbackException.html)
- [Java SE 27 API — java.sql.DatabaseMetaData](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/java/sql/DatabaseMetaData.html)
- [Java SE 27 API — javax.sql.DataSource](https://docs.oracle.com/en/java/javase/27/docs/api/java.sql/javax/sql/DataSource.html)
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html)
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html)
- [PostgreSQL — SELECT / FOR UPDATE](https://www.postgresql.org/docs/current/sql-select.html)
- [PostgreSQL — Error Codes](https://www.postgresql.org/docs/current/errcodes-appendix.html)
