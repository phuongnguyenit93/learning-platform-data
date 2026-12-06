# Checking Isolation Levels and Transactional DDL Behavior Across Multiple DBMSs

## 1. Why can the same JDBC API produce different results?

**JDBC** provides a standard API for Java applications to access relational databases via drivers, `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet`. Within a transaction, Java code can call:

```java
connection.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);
connection.setAutoCommit(false);
// ... PreparedStatement, ResultSet, CRUD ...
connection.commit();
```

However, **identical isolation level names** do not guarantee that DBMSs enforce the same locking, snapshots, concurrency phenomena, or DDL rules. One DBMS may support rolling back `CREATE TABLE`; another may **implicitly commit** before or after DDL, even when the JDBC connection has `autoCommit=false`.

This is a critical problem in **multi-database support**: Java source code may compile and run with multiple JDBC drivers, yet **atomicity and data consistency** are only guaranteed when you understand and verify the behavior of the **exact DBMS, storage engine, version, and configuration**.

Two groups of questions must be tested **independently**:

1. **Transaction isolation:** Does the DBMS accept `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE`? When two sessions read/write concurrently, which anomalies—dirty reads, non-repeatable reads, phantoms, write skew, or serialization failures—can occur?
2. **DDL inside transactions:** After `CREATE TABLE`, `ALTER TABLE`, `CREATE INDEX`, or `DROP TABLE`, does `rollback()` actually undo the schema change? Does DDL commit pending DML changes?

**Never conflate the two:** a DBMS supporting `SERIALIZABLE` may not support DDL rollback; a DBMS that rolls back `CREATE TABLE` may not share the same snapshot semantics as another DBMS.

| Topic | JDBC API to Inspect | What Must Be Verified |
| --- | --- | --- |
| Auto/manual commit | `Connection.setAutoCommit()`, `getAutoCommit()` | When a transaction starts/ends and the effect of DDL. |
| Isolation | `setTransactionIsolation()`, `getTransactionIsolation()` | Effective level, unsupported errors, and concurrent access anomalies. |
| Capability metadata | `DatabaseMetaData.supportsTransactionIsolationLevel()` | Whether driver reports match observed runtime behavior. |
| Transactional DDL | DDL/transaction metadata methods | Whether `CREATE/ALTER/DROP` can roll back or trigger implicit commits. |
| Conflict errors | `SQLException`, `getSQLState()`, `getErrorCode()` | Whether to retry the whole transaction or fail; never assume one shared error code across DBMSs. |

## 2. Reviewing standard JDBC isolation levels

JDBC defines constants on `java.sql.Connection`:

- `TRANSACTION_NONE`: connection does not support transactions under the JDBC contract; not an isolation level to choose for atomic business operations.
- `TRANSACTION_READ_UNCOMMITTED`: in the standard model, may allow reading uncommitted data.
- `TRANSACTION_READ_COMMITTED`: prevents dirty reads; successive reads may observe changes committed by other transactions in between.
- `TRANSACTION_REPEATABLE_READ`: prevents dirty reads and non-repeatable reads per its baseline guarantees; phantoms and other anomalies depend on implementation.
- `TRANSACTION_SERIALIZABLE`: aims for outcomes equivalent to a serial execution order of transactions; may block, detect conflicts, or abort a transaction.

| Phenomenon | Brief Description | Why It Matters |
| --- | --- | --- |
| **Dirty read** | Transaction A reads a value written by uncommitted B, and B later rolls back. | A acts on data that was never committed. |
| **Non-repeatable read** | A reads the same row twice while B commits a modification in between. | Decisions based on the same ID can shift mid-transaction. |
| **Phantom** | A runs the same filtered query twice and sees the row set change because B inserted/deleted rows. | Aggregations or row-count checks become unstable. |
| **Lost update** | One modification overwrites another due to uncontrolled read-modify-write logic. | User updates silently disappear. |
| **Write skew** | Two transactions read a shared invariant then update different rows, violating the overall constraint. | Individual consistent snapshots alone do not preserve every multi-row invariant. |

**The commonly taught ANSI table is a minimum baseline, not a predictor of every DBMS.** For example, PostgreSQL `REPEATABLE READ` uses snapshot isolation, so phantom behavior differs from simple ANSI textbook descriptions; yet snapshot isolation is still not equivalent to `SERIALIZABLE` in all cases. MySQL InnoDB separates consistent reads and locking reads with distinct behavior.

Never claim "I set `REPEATABLE READ` so no anomaly can happen" or "`SERIALIZABLE` automatically retries every conflict to success." Stronger levels may **abort a transaction** to preserve correctness; the application must handle those errors.

### Typical differences to verify

| DBMS / Engine | Isolation Notes to Watch |
| --- | --- |
| **PostgreSQL** | `READ UNCOMMITTED` behaves like `READ COMMITTED`; `REPEATABLE READ` uses snapshot isolation; `SERIALIZABLE` can throw serialization failures requiring retry. |
| **MySQL/InnoDB** | `REPEATABLE READ` is typically the default; consistent reads and locking reads behave differently, and gap/next-key locks depend on scan ranges and indexes. |
| **Oracle Database** | Uses read consistency; support and behavior differ from SQL Server/MySQL—for example, `READ UNCOMMITTED` is not a general option; serializable can raise conflict errors. |
| **SQL Server** | Offers locking modes and row-versioning options like `READ_COMMITTED_SNAPSHOT`/`SNAPSHOT`; `READ COMMITTED` behavior changes with database settings. |
| **SQLite** | Locking model, journal/WAL mode, and single-writer behavior strongly govern concurrent transactions; JDBC isolation names may not map 1:1. |

This table is an exploration guide, **not a substitute for release notes of your exact driver and DBMS version**. When supporting multiple DBMSs, document tested versions and concurrency-affecting settings.

## 3. `DatabaseMetaData`: check capabilities before assuming

JDBC provides `DatabaseMetaData` to query DBMS and driver details. Key methods:

- `supportsTransactions()`: driver reports whether the DBMS supports transactions.
- `getDefaultTransactionIsolation()`: default isolation level advertised by the driver.
- `supportsTransactionIsolationLevel(level)`: whether a specific JDBC level is supported.
- `supportsDataDefinitionAndDataManipulationTransactions()`: driver reports DDL and DML can share a transaction.
- `supportsDataManipulationTransactionsOnly()`: driver reports transactions include DML only, not DDL.
- `dataDefinitionCausesTransactionCommit()`: driver reports DDL may force a transaction commit.
- `dataDefinitionIgnoredInTransactions()`: driver reports DDL is ignored inside transactions.

These are **capability claims**, not absolute proof that every DDL statement behaves identically. A DBMS may roll back `CREATE TABLE` yet require `CREATE DATABASE` outside a transaction, or a driver may report incomplete metadata relative to the real engine/version.

### Java 17+ example: printing DBMS/driver capabilities

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;
import java.util.Objects;

public final class DatabaseTransactionCapabilities {
    private DatabaseTransactionCapabilities() {}

    public static void print(DataSource source) throws SQLException {
        Objects.requireNonNull(source, "source");

        try (Connection connection = source.getConnection()) {
            DatabaseMetaData meta = connection.getMetaData();

            System.out.println("DBMS: " +
                meta.getDatabaseProductName() + " " +
                meta.getDatabaseProductVersion());
            System.out.println("JDBC driver: " +
                meta.getDriverName() + " " + meta.getDriverVersion());
            System.out.println("Transactions: " +
                meta.supportsTransactions());
            System.out.println("Default isolation: " +
                isolationName(meta.getDefaultTransactionIsolation()));
            System.out.println("Current isolation: " +
                isolationName(connection.getTransactionIsolation()));

            int[] levels = {
                Connection.TRANSACTION_READ_UNCOMMITTED,
                Connection.TRANSACTION_READ_COMMITTED,
                Connection.TRANSACTION_REPEATABLE_READ,
                Connection.TRANSACTION_SERIALIZABLE
            };
            for (int level : levels) {
                System.out.printf("%s supported=%s%n",
                    isolationName(level),
                    meta.supportsTransactionIsolationLevel(level));
            }

            System.out.println("DDL and DML transactional: " +
                meta.supportsDataDefinitionAndDataManipulationTransactions());
            System.out.println("Only DML transactional: " +
                meta.supportsDataManipulationTransactionsOnly());
            System.out.println("DDL commits transaction: " +
                meta.dataDefinitionCausesTransactionCommit());
            System.out.println("DDL ignored in transaction: " +
                meta.dataDefinitionIgnoredInTransactions());
        }
    }

    private static String isolationName(int level) {
        return switch (level) {
            case Connection.TRANSACTION_NONE -> "NONE";
            case Connection.TRANSACTION_READ_UNCOMMITTED -> "READ_UNCOMMITTED";
            case Connection.TRANSACTION_READ_COMMITTED -> "READ_COMMITTED";
            case Connection.TRANSACTION_REPEATABLE_READ -> "REPEATABLE_READ";
            case Connection.TRANSACTION_SERIALIZABLE -> "SERIALIZABLE";
            default -> "UNKNOWN(" + level + ")";
        };
    }
}
```

Invoke with a configured `DataSource`:

```java
DatabaseTransactionCapabilities.print(dataSource);
```

Do not hardcode one "standard" output across DBMSs. In integration tests, record **actual values** returned by the driver along with DBMS name/version, then run transaction experiments to verify. Pool settings can override the default isolation of borrowed connections, so `meta.getDefaultTransactionIsolation()` and `connection.getTransactionIsolation()` **do not have to match**.

## 4. Setting isolation at the right time, never mid-transaction

Manual JDBC transaction structure:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;

static void runAtReadCommitted(DataSource source) throws SQLException {
    try (Connection connection = source.getConnection()) {
        if (!connection.getAutoCommit()) {
            throw new SQLException(
                "Example requires a fresh connection with autoCommit=true");
        }

        DatabaseMetaData meta = connection.getMetaData();
        int level = Connection.TRANSACTION_READ_COMMITTED;
        if (!meta.supportsTransactions()
                || !meta.supportsTransactionIsolationLevel(level)) {
            throw new SQLFeatureNotSupportedException(
                "DBMS/driver does not report READ COMMITTED support");
        }

        // Choose isolation BEFORE starting transaction operations.
        connection.setTransactionIsolation(level);
        connection.setAutoCommit(false);
        try {
            // Call repositories passing THIS SAME connection.
            // repository.updateOne(connection, ...);
            // repository.insertAudit(connection, ...);
            connection.commit();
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
```

Repository calls are shown as comments here; this snippet illustrates **configuration ordering**, not a standalone CRUD use case.

**Why never change isolation mid-transaction?** Per JDBC, altering isolation while a transaction is active can trigger a commit, throw an error, or exhibit driver/DBMS-specific behavior. PostgreSQL enforces that isolation be fixed before certain operations within a transaction. Always set isolation at **transaction boundaries**, before the first business SQL statement, rather than letting DAOs toggle it freely.

When using a **connection pool**, a request returns a logical handle while the underlying physical connection remains pooled. The transaction layer must ensure `autoCommit`, isolation, read-only flags, and schema/session settings are reset per the **pool contract**. Never call `setAutoCommit(true)` to "reset" after an ambiguous rollback: flipping from `false` to `true` can auto-commit an open transaction under JDBC.

When using **Spring**, configure isolation via `@Transactional(isolation = Isolation.READ_COMMITTED)` or the transaction manager's `TransactionDefinition`, never by calling `setTransactionIsolation()` inside a repository on a Spring-managed connection.

## 5. Two-session experiment: what changes between two reads?

Calling `setTransactionIsolation()` and checking its getter is **not enough** to see how an isolation level behaves. You need **at least two independent sessions** accessing test data concurrently.

Assume a dedicated test table exists:

```sql
CREATE TABLE isolation_lab (
    id INTEGER PRIMARY KEY,
    quantity INTEGER NOT NULL
);

INSERT INTO isolation_lab(id, quantity) VALUES (1, 10);
```

**Experiment steps:**

1. **Session A** begins a transaction at `READ COMMITTED`, reads `quantity` for `id = 1`, and gets 10.
2. **Session B** updates the row to 11 and **commits**.
3. **Session A** runs the **exact same `SELECT` again inside the same transaction**.
4. Record whether A sees 10 or 11, or whether B blocked on a lock; roll back and finish A.
5. Reset the fixture and repeat at `REPEATABLE READ` or `SERIALIZABLE`.

Typical expectations:

| Configuration | Observable Behavior |
| --- | --- |
| PostgreSQL `READ COMMITTED` | A typically reads 11 on the second read due to statement-level snapshots. |
| PostgreSQL `REPEATABLE READ` | A typically keeps reading 10 within its open transaction due to transaction-level snapshots. |
| PostgreSQL `SERIALIZABLE` | A sees a consistent snapshot; in more complex concurrent workloads, serialization failures can occur rather than merely changing `SELECT` values. |
| DBMS using long-lived read locks | B may **wait for A to finish** instead of updating and committing immediately. Experiments must account for blocking. |

**Do not run blocking experiments blindly in sequence on a shared-lock DBMS.** If session B waits for a lock held by A while the test harness waits for B to commit before finishing A, your test script itself deadlocks. Use two SQL windows or two threads with timeouts, observe lock waits, and clean up/roll back safely.

### Java 17+: reading twice across two Connections

The code below targets **PostgreSQL on a test database**, where `SELECT` normally uses MVCC snapshots so measurements are easy to observe. Do not assume it runs identically on every DBMS; on engines holding read locks, B's `UPDATE` may block.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class IsolationReadProbe {
    private IsolationReadProbe() {}

    public static void inspect(DataSource source, int level)
            throws SQLException {
        try (Connection a = source.getConnection();
             Connection b = source.getConnection()) {
            if (!a.getAutoCommit() || !b.getAutoCommit()) {
                throw new SQLException(
                    "Fixture requires two fresh connections with autoCommit=true");
            }

            a.setTransactionIsolation(level);
            a.setAutoCommit(false);
            try {
                int before = quantity(a);

                // B uses autoCommit=true: UPDATE completes and commits independently.
                try (PreparedStatement ps = b.prepareStatement(
                        "UPDATE isolation_lab " +
                        "SET quantity = quantity + 1 WHERE id = ?")) {
                    ps.setQueryTimeout(5); // seconds; drivers may enforce differently.
                    ps.setInt(1, 1);
                    if (ps.executeUpdate() != 1) {
                        throw new SQLException("Fixture missing row id=1");
                    }
                }

                int after = quantity(a);
                System.out.printf(
                    "isolation=%d, before=%d, after=%d%n",
                    level, before, after);
            } catch (SQLException | RuntimeException failure) {
                try {
                    a.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
            // A only reads in this example, yet still explicitly ends the transaction.
            a.rollback();
        }
    }

    private static int quantity(Connection connection)
            throws SQLException {
        try (PreparedStatement ps = connection.prepareStatement(
                "SELECT quantity FROM isolation_lab WHERE id = ?")) {
            ps.setQueryTimeout(5);
            ps.setInt(1, 1);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("Fixture missing row id=1");
                }
                return rs.getInt(1);
            }
        }
    }
}
```

Example invocation after ensuring the pool allows **two concurrent connections**:

```java
IsolationReadProbe.inspect(
    dataSource, Connection.TRANSACTION_READ_COMMITTED);
IsolationReadProbe.inspect(
    dataSource, Connection.TRANSACTION_REPEATABLE_READ);
```

On the second call, the fixture quantity has already increased from 10 to 11 because B committed during the first run. Compare **`before` vs. `after` within each run** rather than hardcoding that the initial value is always 10. For independent tests, reset the fixture and use isolated datasets per test case.

**Important limitations:**

- `Statement.setQueryTimeout(5)` requests a statement timeout, not an absolute end-to-end deadline across all drivers, especially during network failures.
- Once B commits, `a.rollback()` does not undo B's update: they are **two transactions on two separate connections**.
- If A hits an isolation error or B hits a lock timeout, that is a **valid observation to record**, never swallow it and claim "driver unsupported."
- This probe focuses on **non-repeatable reads**. It does not prove `SERIALIZABLE` prevents **write skew** or all phantoms.

## 6. Other isolation tests requiring multiple transactions

| Anomaly | Test Scenario | How to Interpret Results |
| --- | --- | --- |
| Dirty read | B updates without committing; A reads before B rolls back. | If A sees uncommitted data, a dirty read occurred; if A blocks on B, record the lock wait. |
| Non-repeatable read | A reads a row; B commits an UPDATE; A reads again. | Compare values and blocking behavior as in Section 5. |
| Phantom | A counts rows matching `WHERE`; B commits an INSERT matching it; A counts again. | Compare row counts and note any lock/serialization errors. |
| Lost update | A and B both read a value then write updates computed from the stale read. | If one update silently overwrites the other, fix SQL/locking or isolation. |
| Write skew | Two transactions read a shared global condition, then update two **different** rows breaking the aggregate invariant. | Check whether one transaction blocks/aborts or the invariant breaks. |
| Serialization failure | Run conflicting transactions under strong isolation. | Record `SQLState`/vendor code, roll back, and test **full-transaction** retry. |

Classic write skew example: the system requires **at least one doctor on call**. A and B both read "two doctors currently on call," then each takes a different doctor off call. If both commit, zero doctors remain on call even though A and B modified **two different rows**. Many snapshot-isolation mechanisms allow this; sufficient isolation or explicit locking must protect the invariant.

**Testing a single non-repeatable read is not a full test of `SERIALIZABLE`.** That level governs all read/write interactions and execution schedules, so test real conflicts across two or more connections.

### Handling conflict errors

Serialization or deadlock failures must **bubble up to the transaction boundary**. The transaction owner rolls back, opens a fresh connection/transaction, and retries **the entire use case** with backoff, a retry limit, and idempotency when external side effects exist. Never retry only the final `UPDATE` inside a transaction already marked failed.

In PostgreSQL, `SQLState 40001` typically indicates serialization failure and `40P01` indicates deadlock; other DBMSs use different SQLStates and vendor codes. Never write a helper claiming "every SQLState starting with `40` is safe to retry infinitely": base retries on the specific error, business retryability, and actual commit status.

## 7. What is DDL and why does it break transaction assumptions?

**DDL** (*Data Definition Language*) modifies schema structure or metadata, such as:

- `CREATE TABLE`, `ALTER TABLE`, `DROP TABLE`.
- `CREATE INDEX`, `DROP INDEX`.
- Statements creating views, schemas, sequences, databases, or privileges per DBMS syntax.

**DML** (*Data Manipulation Language*) typically covers `INSERT`, `UPDATE`, `DELETE`, and data changes; `SELECT` queries data. When someone says "transactions can roll back," clarify whether they mean **DML, DDL, or both**, and **for which DDL statements**.

### Three distinct behaviors to distinguish

| DBMS Behavior | Example Consequence |
| --- | --- |
| **Transactional DDL** for the tested command | `CREATE TABLE` inside a transaction followed by `ROLLBACK` removes the newly created table. |
| **Implicit commit** triggered by DDL | Before and/or after `CREATE TABLE`, the DBMS commits the transaction; earlier uncommitted DML may be **persisted**. |
| **DDL disallowed inside a transaction** | The DBMS rejects a specific command (e.g., certain database or concurrent index creations) while inside a transaction block. |

**Most dangerous pitfall:** `connection.setAutoCommit(false)` only asks JDBC for manual transaction boundaries; it **cannot force a DBMS to roll back a DDL statement that triggers an implicit commit**.

Suppose one transaction contains:

```sql
UPDATE accounts SET balance = balance - 100 WHERE account_id = 1;
CREATE TABLE audit_stage (id INTEGER);
-- afterward the application tries to ROLLBACK
```

On a DBMS where DDL commits implicitly, the `UPDATE` may already be **committed** when `CREATE TABLE` runs. A subsequent `ROLLBACK` will not restore the account balance. This becomes a severe bug if an application runs schema changes mid-transaction.

## 8. DDL behavior: never lump DBMSs under one rule

| DBMS / Engine | Behavior Pattern to Test |
| --- | --- |
| **PostgreSQL** | Many DDL statements like `CREATE TABLE` and `ALTER TABLE` run inside transactions and can roll back. **Not every DDL** runs in a transaction: e.g., `CREATE DATABASE` and `CREATE INDEX CONCURRENTLY` have special rules. |
| **MySQL/InnoDB** | Most table DDL commands trigger an **implicit commit** (before/after execution); a subsequent `ROLLBACK` cannot undo DDL. "Atomic DDL" in newer versions **does not mean transactional DDL** for application transactions. |
| **Oracle Database** | Most DDL commands implicitly commit before executing and commit again upon success; open DML transactions can be committed even if the DDL is unrelated. |
| **SQL Server** | Many DDL operations can participate in transactions, though specific commands or contexts have restrictions; verify exact DDL types and versions. |
| **SQLite** | Many schema changes can roll back inside explicit transactions; locking, `PRAGMA`, journal/WAL mode, and driver behavior still require dedicated tests. |

**MySQL note:** `CREATE TEMPORARY TABLE` is an interesting exception: in certain cases it does not cause an implicit commit like standard `CREATE TABLE`, yet **creating a temporary table still does not roll back the way developers often expect**. Hence "no implicit commit" is insufficient to conclude "this DDL is transactional."

**PostgreSQL note:** `CREATE INDEX CONCURRENTLY` reduces write blocking, yet **cannot execute inside a transaction block like standard `CREATE INDEX`**. Migration tools that wrap an entire SQL script in a single transaction will fail on it. Split migration phases according to real engine constraints rather than blindly disabling transactions everywhere.

Never use this table alone for production decisions. Consult documentation for your exact version, role privileges, storage engine, and configuration, and **run integration tests on the live DBMS**.

## 9. Experiment: can DDL roll back?

Run experiments only in a **dedicated test database/schema** with a role granted privileges to create/drop test objects. Use a **fresh, unique table name** per test run. Never run `DROP TABLE` or `ALTER TABLE` on business tables, and never expose a test utility that lets clients supply arbitrary table names.

### PostgreSQL: creating a table in a transaction then rolling back

Example on PostgreSQL in the session's default test schema:

```sql
BEGIN;

CREATE TABLE ddl_probe_pg_001 (
    id INTEGER PRIMARY KEY
);

ROLLBACK;

-- NULL means the table is not found in the current search_path.
SELECT to_regclass('ddl_probe_pg_001') AS table_after_rollback;
```

For a previously non-existent table where `CREATE TABLE` succeeded, the result is normally **NULL**: table creation rolled back. If the table already existed or lives in a different schema, the check may misrepresent the outcome.

Separate **two questions**:

1. After `ROLLBACK`, does the table created in the transaction still exist?
2. If DML ran **before the DDL**, did that DML also roll back with the transaction?

In PostgreSQL with standard transactional DDL, both roll back together. When a command **is disallowed inside a transaction block**, the DBMS rejects it with an error—quite different from silently committing.

### MySQL/InnoDB: DDL can commit prior DML

Assume a pre-existing marker table `ddl_marker` using **InnoDB**:

```sql
-- Prepared beforehand, OUTSIDE the test transaction:
CREATE TABLE ddl_marker (
    id INT PRIMARY KEY,
    quantity INT NOT NULL
) ENGINE=InnoDB;

INSERT INTO ddl_marker(id, quantity) VALUES (1, 10);
```

Then run a separate test transaction:

```sql
START TRANSACTION;

UPDATE ddl_marker SET quantity = 11 WHERE id = 1;

CREATE TABLE ddl_probe_mysql_001 (
    id INT PRIMARY KEY
) ENGINE=InnoDB;

ROLLBACK;

SELECT quantity FROM ddl_marker WHERE id = 1;
SHOW TABLES LIKE 'ddl_probe_mysql_001';
```

On MySQL/InnoDB versions with standard `CREATE TABLE` implicit-commit behavior, you will see `quantity = 11` **persisted** and table `ddl_probe_mysql_001` **still exists**. Calling `ROLLBACK` after the DDL cannot undo the implicit commit that already happened. That illustrates the hazard of mixing DDL into business transactions.

**Deliberate test cleanup:** after recording observations, drop `ddl_probe_mysql_001` and `ddl_marker` only in the **test schema**. `DROP TABLE` can also trigger an implicit commit; never use it for "cleanup" inside a business transaction.

### Distinguish "atomic DDL" from "transactional DDL"

A DBMS may guarantee a single DDL command **never leaves half-finished state on crash** (*atomic DDL*), while still **refusing to let an application transaction roll it back**. Therefore, "this DDL is atomic" never automatically means:

```text
BEGIN
INSERT ...
ALTER TABLE ...
ROLLBACK
=> both data and schema revert to prior state
```

Verify both aspects thoroughly: **the effect of DDL on open DML transactions** and **whether schema changes themselves roll back**.

## 10. Testing DDL from Java: metadata and live experiments

In a Java program using a `DataSource`, build an **integration probe** following this sequence:

```text
Run only in a test schema with create/drop table privileges:

1. Generate an internal fresh test table name, e.g.,
   jdbc_ddl_probe_<random_suffix> (never from client input).
2. Borrow Connection A; verify autoCommit state.
3. A.setAutoCommit(false).
4. A creates table via Statement.executeUpdate("CREATE TABLE ...").
5. A.rollback() (if rollback throws, report UNKNOWN—never guess).
6. A.close().
7. Borrow a NEW Connection B; check whether the table exists
   via DatabaseMetaData.getTables(...) or appropriate catalog.
8. Record outcome and any SQLState/vendor code.
9. If the table still exists, clean up with DROP TABLE under test privileges;
   confirm cleanup succeeded.
```

**Why use Connection B?** Metadata or visibility observed from the same session that ran DDL can differ from what other sessions see due to transactions or metadata caches. Checking after A closes verifies state **visible to an independent session**.

### Checking table existence with `DatabaseMetaData.getTables()`

Helper for a test table with an **internal lowercase ASCII name**; if a driver folds names to uppercase or lowercase in its catalog, the helper adjusts the pattern:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Locale;

static boolean tableExists(
        Connection connection, String generatedTableName)
        throws SQLException {
    DatabaseMetaData meta = connection.getMetaData();
    String pattern = generatedTableName;

    if (meta.storesUpperCaseIdentifiers()) {
        pattern = pattern.toUpperCase(Locale.ROOT);
    } else if (meta.storesLowerCaseIdentifiers()) {
        pattern = pattern.toLowerCase(Locale.ROOT);
    }

    try (ResultSet tables = meta.getTables(
            connection.getCatalog(),
            null, // or known test schema if supported by driver
            pattern,
            new String[] {"TABLE"})) {

        while (tables.next()) {
            if (generatedTableName.equalsIgnoreCase(
                    tables.getString("TABLE_NAME"))) {
                return true;
            }
        }
        return false;
    }
}
```

This is an **illustrative helper**, not an exhaustive test suite for every DBMS. `getTables()` takes patterns, and underscores act as wildcards in many metadata pattern implementations; hence the helper re-filters by **exact name**. To avoid matching a same-named table in another schema, a rigorous test should constrain **test catalog/schema** via `TABLE_CAT`, `TABLE_SCHEM` (or driver-supported identifiers) rather than matching table name alone.

If `getTables()` does not return the table, distinguish "genuinely absent" from "test role lacks metadata visibility" or Connection B using a different schema. Never treat **not found** as proof of rollback if the probe lacked permissions or hit driver errors.

**Trust boundary:** table names are generated **internally** from a fixed prefix and safe suffix (such as hex characters from a UUID), never untrusted input. `PreparedStatement` cannot bind table names with `?`. When running DDL tests across DBMSs, encapsulate object creation/removal inside per-dialect test adapters rather than concatenating arbitrary caller-supplied identifiers.

## 11. Special DDL cases commonly overlooked

### 11.1. `CREATE INDEX` vs. online/concurrent index builds

A standard `CREATE INDEX` may lock or slow writes while building the index. An online/concurrent variant changes transaction rules and when the index becomes valid.

- PostgreSQL distinguishes `CREATE INDEX` from `CREATE INDEX CONCURRENTLY`: the latter has transaction-block restrictions and multi-phase execution.
- SQL Server and Oracle offer online index options/syntax subject to license, edition, version, or index type.
- MySQL offers algorithm/lock clauses on some `ALTER TABLE` operations; do not assume all share the same transactional impact.

Never wrap every kind of index creation in one generic transaction expecting rollback on failure. Split migrations by **each DDL command's actual capabilities and constraints**.

### 11.2. `ALTER TABLE` and application version compatibility

DDL can succeed syntactically while breaking a running application:

- Renaming a column while an older application version still queries the old name.
- Changing a column's data type so the driver returns a different Java type (e.g., temporal or JSON).
- Adding a `NOT NULL` constraint to a table containing non-conforming historical rows.
- Acquiring long table locks during migrations on large tables.
- Invalidating statement/plan caches or views dependent on the old schema.

Design migrations using **expand → migrate/backfill → contract**, checking dual-version compatibility and explicit rollback plans. Transactional DDL helps with certain execution failures, yet it cannot replace **logical migration rollback** or undo data written by newer application versions.

### 11.3. DDL and `Savepoint`

`Connection.setSavepoint()` marks a point inside a transaction when supported by the driver/DBMS. However:

```java
Savepoint s = connection.setSavepoint();
// Run DDL here...
connection.rollback(s);
```

Never assume rolling back to a savepoint undoes DDL. If DDL implicitly commits the entire transaction, **the prior savepoint becomes invalid**; if DDL is prohibited in transactions, the command is rejected before rollback is reached.

When testing, observe both **`rollback(savepoint)` errors** and whether the schema object persists afterward. If an error occurs, never keep using the transaction as if nothing happened.

## 12. Choosing isolation by use case rather than forcing one level everywhere

The goal of isolation is **protecting business invariants acceptably**, not chasing the highest constant or maximum raw speed.

| Use Case | Concurrency Risk | Design to Evaluate |
| --- | --- | --- |
| Reading public product pages | Rows can change between requests. | `READ COMMITTED` or suitable snapshot; stable pagination, documented stale reads. |
| Decrementing stock | Two buyers purchase the last few items concurrently. | `UPDATE ... WHERE quantity >= ?`, check update count, transaction and reasonable retries. |
| Money transfer inside one DBMS | Debiting one account without crediting the other. | Single transaction, consistent lock order, balance invariants, idempotency; isolation is part of the solution. |
| Scheduling with "no overlap" rule | Two transactions both see a slot free. | Unique/exclusion constraints, locks, or serializable; test write skew/races. |
| Point-in-time reporting | Consecutive `SELECT`s see different data versions. | Appropriate snapshot/transaction or dedicated data snapshot; monitor resource retention. |
| Schema migration | DDL changes tables, indexes, and privileges. | Run isolated from business traffic; per-DBMS and per-DDL policies. |

### Avoid replacing constraints with isolation

`SERIALIZABLE` is no excuse to omit unique keys, foreign keys, check constraints, or domain validation. Conversely, relying solely on a pre-check `SELECT` before `INSERT` invites races under many isolation levels. For unique payment references, a **DBMS unique constraint** is the direct, strong safeguard, while transactions keep surrounding updates atomic.

Multi-DBMS applications can select **the minimum sufficient level paired with explicit locking and constraints**, then test across every engine. Never downgrade to `READ UNCOMMITTED` just for throughput when correctness matters.

## 13. Designing a multi-DBMS compatibility layer

Separate three kinds of knowledge:

1. **Business logic:** invariants, which mutations belong in one transaction, and which failures are retryable.
2. **JDBC transaction boundary:** opening connections, setting isolation, committing/rolling back, closing resources, preserving root exceptions.
3. **DBMS/dialect capabilities:** which isolation levels work, which DDL commands roll back, which SQLStates mean serialization/deadlock, and suitable migration syntax.

```mermaid
flowchart TD
    A["Service: consistency requirement"] --> B["Transaction boundary"]
    B --> C["Database capability profile"]
    C --> D{"DBMS / driver / version"}
    D --> E["PostgreSQL policy"]
    D --> F["MySQL InnoDB policy"]
    D --> G["SQL Server / Oracle / SQLite policy"]
    B --> H["JDBC Repository"]
    H --> I["PreparedStatement and ResultSet"]
    E --> J["Per-DBMS integration tests"]
    F --> J
    G --> J
```

A **capability profile** can track:

| Attribute | Value to Track |
| --- | --- |
| `databaseProductName`, `databaseProductVersion` | Tested DBMS name and version. |
| `driverName`, `driverVersion` | JDBC driver name and version. |
| `supportsTransactions` | Metadata output plus DML rollback test results. |
| Supported isolation levels | Metadata output + concurrent anomaly and locking tests. |
| Transactional DDL vs. implicit commit | Tracked **per DDL command type**, not a single boolean. |
| `supportsSavepoints` | Savepoint support and post-error behavior. |
| Retryable conflict codes | Verified `SQLState`/vendor codes and full-transaction retry policy. |
| Engine lock/timeout mechanisms | DBMS-appropriate locking and timeout commands; never hardcode dialect-specific SQL globally. |

**Never select behavior purely via `getDatabaseProductName().contains("SQL")`.** A product name does not capture storage engines, snapshot settings, editions, or version-specific DDL limits. Use **explicit dialect configuration**, validate product name/version at startup, and **fail fast** if a correctness prerequisite is unproven.

### Metadata filters; integration tests decide

If `meta.supportsTransactionIsolationLevel(SERIALIZABLE)` returns `false`, treat it as a strong signal **not to request** that level. If it returns `true`, still run use-case tests and verify the effective level after calling `setTransactionIsolation()`.

Likewise, if `dataDefinitionCausesTransactionCommit()` returns `false`, **never infer** that every `ALTER TABLE`, `CREATE INDEX`, and `CREATE DATABASE` can roll back. Mark a migration **transactional** only after verifying it on the target DBMS and version.

### Splitting migrations into transactional and non-transactional steps

Tools like Flyway or Liquibase may offer options to run a migration inside or outside a transaction depending on version and DBMS. Yet **no tool can override the DBMS's implicit-commit rules**. Migration design should:

- Classify DDL into rollbackable, implicit-committing, and disallowed-in-transaction groups.
- Keep schema changes separate from request-handling business transactions.
- Use migration locks or coordination so two schema versions never run concurrently.
- Have a stop/resume plan for mid-migration failures; for non-transactional DDL, inspect actual schema state before retrying.
- Maintain compatibility between **old and new application versions** during rolling deployments.

**Never treat `@Transactional` or `Connection.setAutoCommit(false)` as a universal guarantee that migrations roll back cleanly across every DBMS.**

## 14. Transaction errors: handle each phase properly

| Error Phase | Risk | Handling |
| --- | --- | --- |
| `setTransactionIsolation()` rejected | Unsupported by driver or transaction already in invalid state. | Abort before business writes; check metadata/driver/config. |
| `PreparedStatement.executeUpdate()` fails | Constraint violation, deadlock, timeout, or network error. | Classify error; roll back full transaction when atomicity is required. |
| `CREATE TABLE`/`ALTER TABLE` fails | DDL may have committed prior DML or left partial changes depending on DBMS. | Inspect real schema and data; never assume rollback erased everything. |
| `rollback()` also fails | Uncertain whether the transaction rolled back. | Preserve original exception, `addSuppressed()` rollback error, investigate state. |
| `commit()` loses response | DBMS may have committed even though Java threw an error. | Never retry writes blindly; check via business key on a new connection. |
| Serialization/deadlock conflict | DBMS aborted the transaction deliberately. | Retry **entire use case** when safe, with idempotency, backoff, and cap. |
| Physical connection lost | Handle is unsafe; pool may need eviction. | Close logical handle; let pool/driver discard the broken connection. |

Pattern preserving rollback exceptions:

```java
try {
    // Business SQL inside an open transaction.
    connection.commit();
} catch (SQLException | RuntimeException failure) {
    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        failure.addSuppressed(rollbackFailure);
    }
    throw failure;
}
```

This pattern belongs in the **transaction-owning** layer, not a DAO. Calling `rollback()` attempts state cleanup and is **not** proof that an earlier `commit()` failed to persist. In DBMSs with implicit-commit DDL, rollback also may **not affect** DML already committed when the DDL ran.

## 15. Mandatory integration test matrix for multi-DBMS support

Tests must run against the **DBMS, version, storage engine, JDBC driver, pool, and isolation configuration** matching production. Mocking `Connection` cannot simulate locks, MVCC, implicit commits, or DDL visibility.

| Test | Action | What to Record |
| --- | --- | --- |
| Capability metadata | `supportsTransactions()`, `supportsTransactionIsolationLevel()`, DDL flags. | DBMS/driver versions, advertised flags, and actual levels. |
| DML rollback | `INSERT/UPDATE` then `rollback()`. | Data must not persist; verify via a new connection. |
| DML commit | `INSERT/UPDATE` then `commit()`. | Data persists and satisfies constraints. |
| `READ COMMITTED` | Two sessions: A reads, B commits, A reads again. | Observed values, lock waits, timeouts, SQLState. |
| `REPEATABLE READ` | Same scenario as above. | Whether snapshots/read locks differ from `READ COMMITTED`. |
| `SERIALIZABLE` | Write skew or conflicting-transaction scenario. | Invariant preservation and serialization errors if raised. |
| Phantom | A counts rows matching `WHERE`, B inserts a matching row. | Visibility ordering, locks, and repeated query results. |
| DDL rollback | `CREATE TABLE` in transaction then roll back. | Whether the table is visible from a new connection. |
| DDL + DML | `UPDATE` then `CREATE TABLE` then roll back. | Whether DML implicitly committed; whether schema remained. |
| `ALTER TABLE` | Add column in transaction then roll back. | Rollback capability and lock/metadata cache effects. |
| Regular / concurrent index | Run supported index creation variants. | Transaction restrictions, blocking, and cancellation outcome. |
| Savepoint and DDL | Create savepoint, run DDL, roll back to savepoint. | Whether savepoint stays valid and resulting schema state. |
| Mid-migration DDL error | Deliberately failing DDL after an earlier schema change. | Which objects persist; cleanup/recovery behavior. |
| Pool reuse | Change isolation/read-only in request A, close handle, re-borrow. | Whether request B receives properly reset state. |
| Commit/connection failure | Inject network fault in test environment. | No blind retries; transaction reconciliation works. |

### Safe test organization

- Run against **dedicated test databases/containers**; never kill sessions, create ad-hoc tables, or alter isolation on production.
- Use isolated test schemas and object names with random suffixes to avoid collisions across parallel workers/tests.
- Set query, lock-wait, and overall test timeouts; **prevent deadlocks in the coordination script itself**.
- DDL tests must **verify object existence after rollback** and drop leftover objects explicitly via test cleanup rather than assuming rollback removed them.
- Record **blocked / timed out / serialization failure** outcomes explicitly rather than letting tests hang indefinitely.
- When a test fails due to an unsupported feature, distinguish `SQLFeatureNotSupportedException` from permission and syntax errors.
- Re-run tests whenever upgrading engines or versions, because DDL rollback rules and locking plans can change.

## 16. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating `setAutoCommit(false)` as sufficient for all DDL | DML may implicitly commit and DDL may not roll back. | Verify DDL transaction behavior per DBMS and command type. |
| Treating `supports...=true` metadata as absolute proof | Misses version, dialect, or storage-engine differences. | Combine metadata checks with real DBMS experiments. |
| Assuming identical `REPEATABLE READ` semantics everywhere | Wrong snapshot/locking and phantom-prevention assumptions. | Test with two sessions; record reads and lock waits. |
| Picking `READ UNCOMMITTED` for speed without testing | Dirty reads may occur, or DBMS silently maps to another level. | Choose by consistency requirements, not level names. |
| Assuming `SERIALIZABLE` never throws errors | Unhandled serialization failures/deadlocks. | Retry the whole use case with bounds where safe. |
| Changing isolation inside a DAO mid-transaction | May trigger commit or errors, breaking transaction boundaries. | Set isolation at the transaction owner before business SQL. |
| Calling `setAutoCommit(true)` to reset after failed rollback | May commit an open transaction. | Close/evict connection per pool contract; keep original error. |
| Running DDL migrations inside business transactions | DDL may commit DML early or hold long locks. | Separate schema migrations from request transactions. |
| Equating atomic DDL with transactional DDL | Expecting `ROLLBACK` to undo table/index creation. | Test DDL rollback and implicit-commit effects separately. |
| Reading metadata from the same DDL session and generalizing | Confuses visibility, transaction state, or metadata caches. | Verify using a fresh connection with exact catalog/schema. |
| Running DDL probes using client-supplied table names | SQL injection risk or unintended table modifications. | Generate internal test names, allowlist dialects, use test schemas only. |
| Catching `SQLException` and still committing | One step fails while partial work persists. | Propagate errors to transaction owner to roll back. |
| Assuming two `DataSource`s share one transaction automatically | Transactions remain independent without joint rollback. | Use an appropriate transaction manager or distributed pattern. |

## 17. Decision checklist

1. **Identify business invariants.** Do you need protection against dirty reads, lost updates, write skew, or snapshot consistency?
2. **List supported DBMSs/drivers.** Record versions, engines, WAL/snapshot modes, and pool configurations.
3. **Inspect JDBC capabilities.** Read isolation and DDL/transaction flags via `DatabaseMetaData`, noting limitations.
4. **Set isolation at transaction start.** Verify support; prevent DAOs from toggling isolation or committing on their own.
5. **Test with two connections.** Observe dirty/non-repeatable/phantom/write-skew behavior including locks, timeouts, and serialization failures.
6. **Classify DDL by command.** `CREATE TABLE`, `ALTER TABLE`, regular/concurrent indexes, and `CREATE DATABASE` can behave differently.
7. **Verify actual DDL rollback.** After `ROLLBACK`, check both schema and prior DML from an independent connection.
8. **Never run migrations inside business transactions.** Use a dedicated migration process with locking, compatibility, and recovery plans.
9. **Define safe retry policies.** Distinguish deadlocks, serialization errors, and ambiguous commits; use idempotency keys where needed.
10. **Test on real DBMSs.** Automate the matrix in CI and fail fast if capabilities diverge from the application contract.

## 18. Key takeaways

In **JDBC**, isolation levels are configured via `Connection.setTransactionIsolation()` and advertised via `DatabaseMetaData`, yet **identical isolation names do not mean identical concurrency behavior across all DBMSs**. Moreover, **DDL follows its own transactional rules**: PostgreSQL can roll back many schema changes, whereas MySQL/InnoDB and Oracle implicitly commit on standard DDL commands, and some DDL cannot run inside transactions at all.

Therefore, for **multi-database** applications, **measure capabilities, test two concurrent sessions, and verify DDL and DML rollback from a fresh connection**, recording results per driver, DBMS, and version. Keep transaction boundaries in services or transaction managers, separate migrations from business SQL, and never treat `autoCommit=false` or a metadata flag as a promise that "everything rolls back." Correctness comes from **explicit contracts, integration tests, and proper error handling**, not merely calling standard JDBC APIs.
