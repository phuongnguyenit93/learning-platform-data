# Multi-Statement Transactions on the Same Connection in Applications

A business operation often cannot be completed in a single SQL statement. For instance, a money transfer must debit the source account, credit the destination account, and record the transaction. If each statement commits on its own, a failure on the third step can leave a partially completed state.

To keep data consistent, the application must execute those SQL statements within **one transaction on the same database connection**:

~~~sql
BEGIN;

UPDATE tai_khoan
SET so_du = so_du - 100000
WHERE id = 1;

UPDATE tai_khoan
SET so_du = so_du + 100000
WHERE id = 2;

INSERT INTO lich_su_chuyen_tien (...);

COMMIT;
~~~

If any mandatory step fails, the application sends `ROLLBACK` on **that exact same connection**. Once the transaction rolls back successfully, all changes in that transaction are undone together.

This lesson belongs to **Database SQL → SQL in Applications**. It focuses on transaction boundaries when an application sends multiple statements, keeping the same connection when using a connection pool, managing autocommit, error handling, isolation, retries, savepoints, and examples in JDBC, Python, and Node.js.

**Core principle:** a transaction is tied to the session/connection managed by the DBMS. Sending `BEGIN` on connection A and then sending `UPDATE` or `COMMIT` on connection B does not form a shared transaction.

## 1. A Transaction Is a Unit of Work

A transaction is a group of database operations managed as a single unit. Under ACID principles:

- **Atomicity:** either all changes in the transaction are confirmed together, or all are undone via rollback.
- **Consistency:** the transaction preserves the constraints and data invariants designed by the application/database.
- **Isolation:** concurrent transactions interact according to the chosen isolation level.
- **Durability:** once committed per DBMS guarantees, changes are persisted durably per system configuration.

Example transfer of 100,000:

1. Debit 100,000 from An's account.
2. Credit 100,000 to Bình's account.
3. Insert a transfer history record.
4. Commit.

If crediting fails, the debit must not be kept on its own. If the history record is mandatory, failing to write the history record must also cause the transaction to fail.

~~~mermaid
flowchart TD
    A["Application borrows a connection"] --> B["BEGIN / disable autocommit"]
    B --> C["Statement 1: debit funds"]
    C --> D{"Step 1 succeeded?"}
    D -->|"No"| R["ROLLBACK on same connection"]
    D -->|"Yes"| E["Statement 2: credit funds"]
    E --> F{"Step 2 succeeded?"}
    F -->|"No"| R
    F -->|"Yes"| G["Statement 3: write history"]
    G --> H{"Step 3 succeeded?"}
    H -->|"No"| R
    H -->|"Yes"| I["COMMIT on same connection"]
    I --> J["Return success result"]
    R --> K["Return error / decide retry"]
~~~

### 1.1. Why Must the Same Connection Be Used?

A database connection typically maps to a **session** on the server. The session holds transaction context, autocommit state, settings, temporary objects, session variables, and related resources.

Suppose:

~~~text
Connection A:
  BEGIN
  UPDATE tai_khoan SET so_du = so_du - 100000 WHERE id = 1

Connection B:
  UPDATE tai_khoan SET so_du = so_du + 100000 WHERE id = 2
  COMMIT
~~~

Two connections are two distinct sessions. The `UPDATE` on B is not part of the open transaction on A. B may auto-commit its own statement while A still holds an uncommitted debit.

**Never split one business transaction into statements sent arbitrarily across multiple connections.**

### 1.2. Using the Same Connection Is Necessary, Not the Whole Design

Beyond using the same connection, the application must also:

- Start the transaction properly.
- Avoid returning the connection to the pool before commit/rollback.
- Check affected row counts and step results.
- Roll back on error.
- Avoid sharing one connection across concurrent independent requests.
- Choose isolation levels and locks matching business invariants.
- Handle indeterminate `COMMIT` outcomes caused by connection drops.
- Ensure external non-database actions are not mistakenly assumed to roll back with SQL.

## 2. Autocommit and Explicit Transactions

Many drivers and DBMSs default to **autocommit** mode. When autocommit is on, each standalone statement runs as its own transaction and commits upon success.

Example:

~~~sql
UPDATE tai_khoan
SET so_du = so_du - 100000
WHERE id = 1;

UPDATE tai_khoan
SET so_du = so_du + 100000
WHERE id = 2;
~~~

With autocommit enabled, the first `UPDATE` can commit before the second runs. If the second fails, the first remains in effect.

### 2.1. Autocommit Enabled

~~~text
Statement 1 → own transaction → COMMIT
Statement 2 → own transaction → COMMIT
Statement 3 → own transaction → COMMIT
~~~

This is convenient for standalone statements. It is **unsuitable** when multiple statements must succeed together.

### 2.2. Explicit Transaction

~~~sql
BEGIN;

-- Statement 1
UPDATE ...;

-- Statement 2
INSERT ...;

-- Statement 3
UPDATE ...;

COMMIT;
~~~

Statements belong to the transaction until `COMMIT` or `ROLLBACK` per DBMS rules.

### 2.3. Autocommit in Drivers

Not all drivers use the same API:

| Environment | Common approach |
| --- | --- |
| JDBC | `Connection.setAutoCommit(false)` |
| Python DB-API | Depends on driver; usually configure autocommit or call commit/rollback |
| Node.js pg | Send `BEGIN`/`COMMIT` on a `Client` checked out from the pool |
| ADO.NET | `SqlConnection.BeginTransaction()` and attach transaction to commands |
| ORM | Framework transaction scope / transaction manager |
| SQLite API | `BEGIN`/`COMMIT` or library transaction context |

Do not assume changing autocommit on one connection alters every connection in the pool.

## 3. PostgreSQL Practice Dataset

Primary examples use PostgreSQL and schema `bai391` to avoid colliding with other table names. Only create schemas on test databases you are authorized to modify.

~~~sql
CREATE SCHEMA bai391;

CREATE TABLE bai391.tai_khoan (
    id BIGINT PRIMARY KEY,
    chu_so_huu TEXT NOT NULL,
    so_du NUMERIC(14,2) NOT NULL
        CHECK (so_du >= 0)
);

CREATE TABLE bai391.chuyen_tien (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    khoa_idempotency TEXT NOT NULL UNIQUE,
    tai_khoan_nguon BIGINT NOT NULL
        REFERENCES bai391.tai_khoan(id),
    tai_khoan_dich BIGINT NOT NULL
        REFERENCES bai391.tai_khoan(id),
    so_tien NUMERIC(14,2) NOT NULL
        CHECK (so_tien > 0),
    tao_luc TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (tai_khoan_nguon <> tai_khoan_dich)
);

INSERT INTO bai391.tai_khoan (id, chu_so_huu, so_du)
VALUES
    (1, 'An',   500000),
    (2, 'Bình', 200000),
    (3, 'Chi',  900000);

SELECT id, chu_so_huu, so_du
FROM bai391.tai_khoan
ORDER BY id;
~~~

Initial balances:

| Account | Owner | Balance |
| ---: | --- | ---: |
| 1 | An | 500,000 |
| 2 | Bình | 200,000 |
| 3 | Chi | 900,000 |
| **Total** | | **1,600,000** |

The `chuyen_tien` table has a unique `khoa_idempotency` key to illustrate identifying retried requests. This is a **business request ID** generated by the application and kept stable when retrying the same request.

## 4. Transferring Funds with Multiple Statements in One Transaction

Transferring 100,000 from An to Bình must run on **one connection**. The PostgreSQL example below shows the statements sent sequentially by the application; row-count checks represent application logic performed between statements.

~~~sql
BEGIN;

-- 1. Lock both accounts in ID order to reduce deadlock risk.
SELECT id
FROM bai391.tai_khoan
WHERE id IN (1, 2)
ORDER BY id
FOR UPDATE;

-- Application verifies the result has exactly two accounts.
-- If one account is missing: ROLLBACK and raise an error.

-- 2. Debit funds while verifying sufficient balance.
UPDATE bai391.tai_khoan
SET so_du = so_du - 100000
WHERE id = 1
  AND so_du >= 100000;

-- Application must verify affected rows = 1.
-- If 0: ROLLBACK.

-- 3. Credit the destination account.
UPDATE bai391.tai_khoan
SET so_du = so_du + 100000
WHERE id = 2;

-- Application must verify affected rows = 1.
-- If 0: ROLLBACK to undo the debit step.

-- 4. Record history in the same transaction.
INSERT INTO bai391.chuyen_tien (
    khoa_idempotency,
    tai_khoan_nguon,
    tai_khoan_dich,
    so_tien
)
VALUES (
    'transfer-req-0001',
    1,
    2,
    100000
);

-- 5. Only when all mandatory steps succeed:
COMMIT;
~~~

In real code, the application must send `ROLLBACK` if any check fails. Comments reminding you to check do not execute themselves; the database does not stop simply because a comment says "rollback."

### 4.1. Outcome on Successful Commit

| Account | Before | Change | After |
| --- | ---: | ---: | ---: |
| An | 500,000 | -100,000 | 400,000 |
| Bình | 200,000 | +100,000 | 300,000 |
| Chi | 900,000 | 0 | 900,000 |
| **Total** | **1,600,000** | **0** | **1,600,000** |

The history table has a matching row. All three changes (debit, credit, history insert) are confirmed together.

### 4.2. If the Credit Step Fails

Suppose the destination `UPDATE` affects 0 rows or hits a constraint error. The application must roll back:

~~~sql
ROLLBACK;
~~~

When rollback succeeds:

- An's balance returns to 500,000.
- Bình's balance stays 200,000.
- No new transfer record remains from the aborted transaction.
- The transaction ends; the connection can be used for a new transaction once in a valid state.

### 4.3. Why Check Affected Row Counts?

An `UPDATE` without SQL errors can still affect **0 rows**:

~~~sql
UPDATE bai391.tai_khoan
SET so_du = so_du - 100000
WHERE id = 999;
~~~

The statement is syntactically valid, yet no account ID 999 exists. If the application skips checking affected rows, it might proceed to credit the other account and write an invalid history entry.

Common rules:

- `UPDATE` requiring one exact record: assert affected rows equals 1.
- `INSERT` with generated keys: use `RETURNING` (PostgreSQL) or the equivalent API to receive the ID.
- `DELETE` required to remove one record: check row count.
- If 0 rows is a valid state (e.g., idempotent no-op), define it explicitly rather than treating all 0-row outcomes as success.

## 5. Transactions Must Follow the Same Physical Connection

Applications rarely open raw database sockets by hand; they use a driver or **connection pool**. Even so, a specific transaction must stay attached to one specific connection/session.

### 5.1. What Does a Connection Pool Do?

A pool keeps connections ready so multiple requests can borrow them:

~~~text
Request A ── borrow connection C1 ── BEGIN
                                     UPDATE ...
                                     INSERT ...
                                     COMMIT
             return C1 to pool

Request B ── borrow connection C2 ── SELECT ...
             return C2 to pool
~~~

When Request A borrows C1, the pool grants it exclusive use for that duration. After the transaction ends and the connection is returned, another request may reuse C1.

### 5.2. Mistake: Borrowing a Connection per SQL Statement

~~~text
pool.query("BEGIN")       → Connection C1
pool.query("UPDATE ...")  → Connection C2
pool.query("INSERT ...")  → Connection C3
pool.query("COMMIT")      → Connection C4
~~~

This pattern is **unsafe** when the pool API picks a different connection per call. `BEGIN` may open a transaction only on C1; the `UPDATE` on C2 may auto-commit; `COMMIT` on C4 fails to commit changes on C1/C2/C3.

Correct approach: **check out one client/connection from the pool, run all statements on that object, commit/roll back, and only then release it**.

### 5.3. Never Return a Connection to the Pool While a Transaction Is Open

If the application returns a connection to the pool with an unresolved transaction, a later request may receive a session that:

- Still has an open transaction;
- Still holds row/table locks;
- Is in a PostgreSQL aborted-transaction state;
- Has mutated session variables or isolation settings;
- Still holds temporary tables or advisory locks;
- Retains an old snapshot or unreleased resources.

Good pools often reset some state on return or validate before checkout, yet **never rely on pool resets to replace intentional rollbacks**.

## 6. Java JDBC: setAutoCommit(false), commit, and rollback

JDBC represents connections with `java.sql.Connection`. By default, many JDBC connections use auto-commit. For multi-statement transactions, set `autoCommit=false` and send all statements through the **same `Connection`**.

### 6.1. Complete JDBC Example

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class ChuyenTienService {
    private final DataSource dataSource;

    public ChuyenTienService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void chuyenTien(
            long taiKhoanNguon,
            long taiKhoanDich,
            BigDecimal soTien
    ) throws SQLException {
        if (taiKhoanNguon == taiKhoanDich) {
            throw new IllegalArgumentException(
                "Source and destination accounts must differ"
            );
        }
        if (soTien == null || soTien.signum() <= 0) {
            throw new IllegalArgumentException(
                "Amount must be greater than 0"
            );
        }

        try (Connection conn = dataSource.getConnection()) {
            // Assumes DataSource provides connections with auto-commit=true.
            conn.setAutoCommit(false);

            try {
                // Lock both accounts on the same connection.
                try (PreparedStatement ps = conn.prepareStatement(
                        "SELECT id " +
                        "FROM bai391.tai_khoan " +
                        "WHERE id IN (?, ?) " +
                        "ORDER BY id FOR UPDATE")) {
                    ps.setLong(1, taiKhoanNguon);
                    ps.setLong(2, taiKhoanDich);

                    int soTaiKhoan = 0;
                    try (ResultSet rs = ps.executeQuery()) {
                        while (rs.next()) {
                            soTaiKhoan++;
                        }
                    }
                    if (soTaiKhoan != 2) {
                        throw new SQLException(
                            "Source or destination account does not exist"
                        );
                    }
                }

                // Debit funds and verify exactly one row updated.
                try (PreparedStatement ps = conn.prepareStatement(
                        "UPDATE bai391.tai_khoan " +
                        "SET so_du = so_du - ? " +
                        "WHERE id = ? AND so_du >= ?")) {
                    ps.setBigDecimal(1, soTien);
                    ps.setLong(2, taiKhoanNguon);
                    ps.setBigDecimal(3, soTien);

                    if (ps.executeUpdate() != 1) {
                        throw new SQLException(
                            "Insufficient balance or invalid source account"
                        );
                    }
                }

                // Credit funds and verify destination account exists.
                try (PreparedStatement ps = conn.prepareStatement(
                        "UPDATE bai391.tai_khoan " +
                        "SET so_du = so_du + ? " +
                        "WHERE id = ?")) {
                    ps.setBigDecimal(1, soTien);
                    ps.setLong(2, taiKhoanDich);

                    if (ps.executeUpdate() != 1) {
                        throw new SQLException(
                            "Could not update destination account"
                        );
                    }
                }

                // Record history in the same transaction.
                try (PreparedStatement ps = conn.prepareStatement(
                        "INSERT INTO bai391.chuyen_tien " +
                        "(khoa_idempotency, tai_khoan_nguon, " +
                        " tai_khoan_dich, so_tien) " +
                        "VALUES (?, ?, ?, ?)")) {
                    ps.setString(1, "request-key-provided-by-app");
                    ps.setLong(2, taiKhoanNguon);
                    ps.setLong(3, taiKhoanDich);
                    ps.setBigDecimal(4, soTien);
                    ps.executeUpdate();
                }

                conn.commit();
            } catch (SQLException | RuntimeException ex) {
                try {
                    conn.rollback();
                } catch (SQLException rollbackError) {
                    ex.addSuppressed(rollbackError);
                }
                throw ex;
            }
        }
    }
}
~~~

Key points:

- All `PreparedStatement`s are created from the **same `conn` variable**.
- Parameters are bound, never concatenated from user input.
- Every mandatory step checks affected row counts.
- `commit()` is called only after all steps succeed.
- On error, code attempts `rollback()` on that same connection.
- `try-with-resources` closes the connection upon exiting scope; with a pool, `close()` normally returns the connection to the pool rather than closing the physical socket.

**Operational note:** the example assumes a freshly borrowed connection has auto-commit enabled. Pooled applications must ensure connections are reset or evicted if rollback/cleanup fails. Never toggle auto-commit back to `true` while a transaction is unresolved, because per JDBC spec enabling auto-commit mid-transaction can commit the current transaction.

### 6.2. Why Not Open a New Connection Inside catch?

Wrong:

~~~java
try (Connection c1 = ds.getConnection()) {
    c1.setAutoCommit(false);
    // UPDATE on c1
} catch (SQLException e) {
    try (Connection c2 = ds.getConnection()) {
        c2.rollback();
    }
}
~~~

`c2.rollback()` does not roll back the transaction on `c1`. Rollback must be sent over the **connection owning the transaction**. If that connection is lost or unusable, treat the outcome as a connection error / indeterminate transaction; no new connection can roll back the old transaction.

### 6.3. Does a COMMIT Exception Guarantee the Transaction Rolled Back?

No. If the server committed but the response was lost on the network, the client can receive an exception even though changes **did commit**. This is an **indeterminate outcome**. Calling rollback on a lost connection cannot prove the server did not commit.

To handle this safely, you need idempotency keys, unique transaction IDs, and status lookup after reconnecting. Retries are explained in Section 16.

## 7. Python DB-API and psycopg

In Python, many drivers follow DB-API 2.0 with `commit()` and `rollback()` methods. How autocommit and transaction contexts are configured depends on the driver.

### 7.1. psycopg 3 Example

~~~python
from decimal import Decimal
import psycopg

def chuyen_tien(dsn, nguon_id, dich_id, so_tien):
    if nguon_id == dich_id:
        raise ValueError("Source and destination accounts must differ")

    so_tien = Decimal(so_tien)
    if so_tien <= 0:
        raise ValueError("Amount must be greater than 0")

    # psycopg 3 connection context:
    # commits on success; rolls back on exception;
    # closes connection upon exiting context.
    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id
                FROM bai391.tai_khoan
                WHERE id IN (%s, %s)
                ORDER BY id
                FOR UPDATE
                """,
                (nguon_id, dich_id),
            )

            if len(cur.fetchall()) != 2:
                raise ValueError("Account does not exist")

            cur.execute(
                """
                UPDATE bai391.tai_khoan
                SET so_du = so_du - %s
                WHERE id = %s AND so_du >= %s
                """,
                (so_tien, nguon_id, so_tien),
            )
            if cur.rowcount != 1:
                raise ValueError("Insufficient balance")

            cur.execute(
                """
                UPDATE bai391.tai_khoan
                SET so_du = so_du + %s
                WHERE id = %s
                """,
                (so_tien, dich_id),
            )
            if cur.rowcount != 1:
                raise ValueError("Could not update destination account")

            cur.execute(
                """
                INSERT INTO bai391.chuyen_tien
                    (khoa_idempotency, tai_khoan_nguon,
                     tai_khoan_dich, so_tien)
                VALUES (%s, %s, %s, %s)
                """,
                (
                    "request-key-provided-by-app",
                    nguon_id,
                    dich_id,
                    so_tien,
                ),
            )
~~~

In psycopg 3, the connection context manager manages commit/rollback depending on whether the block exits cleanly or raises an exception. All SQL statements inside the block use the **same `conn` object**.

The `%s` placeholder is psycopg's driver placeholder; never replace it with SQL string concatenation.

### 7.2. General DB-API Pattern

With other drivers, the pattern may look like:

~~~python
conn = driver.connect(...)
try:
    # Configure autocommit per driver.
    conn.autocommit = False

    cur = conn.cursor()
    try:
        cur.execute("UPDATE ...", params_1)
        if cur.rowcount != 1:
            raise RuntimeError("Step 1 failed")

        cur.execute("INSERT ...", params_2)
        if cur.rowcount != 1:
            raise RuntimeError("Step 2 failed")

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
finally:
    conn.close()
~~~

This is a **conceptual DB-API pattern**. Not all drivers allow assigning `conn.autocommit` identically or share the same transaction-start semantics. Read the docs for your driver.

### 7.3. Context Managers Do Not Always Mean "Open a New Transaction"

Some libraries offer `with connection.transaction():` or nested transaction contexts. Check carefully:

- Does the outer context open a connection automatically?
- Does it commit when the block finishes or only release a savepoint?
- When nested, does it create a savepoint?
- Is the connection closed or returned to the pool?
- Can catching an exception inside the block still let the transaction commit?

Never infer semantics purely from `with` syntax or an API named `transaction`.

## 8. Node.js and node-postgres: Checking Out a Client from the Pool

With `pg` (node-postgres), when using a connection pool, a transaction must run on **one checked-out Client**. Never call `pool.query` per statement inside the same transaction.

### 8.1. Correct Pattern

~~~javascript
const { Pool } = require("pg");

const pool = new Pool({
  connectionString: process.env.DATABASE_URL
});

async function chuyenTien(nguonId, dichId, soTien) {
  if (nguonId === dichId || soTien <= 0) {
    throw new Error("Invalid transfer parameters");
  }

  const client = await pool.connect();

  try {
    await client.query("BEGIN");

    const accounts = await client.query(
      "SELECT id\n" +
      "FROM bai391.tai_khoan\n" +
      "WHERE id = ANY($1::bigint[])\n" +
      "ORDER BY id\n" +
      "FOR UPDATE",
      [[nguonId, dichId]]
    );

    if (accounts.rowCount !== 2) {
      throw new Error("Source or destination account does not exist");
    }

    const debit = await client.query(
      "UPDATE bai391.tai_khoan\n" +
      "SET so_du = so_du - $1\n" +
      "WHERE id = $2 AND so_du >= $1",
      [soTien, nguonId]
    );

    if (debit.rowCount !== 1) {
      throw new Error("Insufficient balance");
    }

    const credit = await client.query(
      "UPDATE bai391.tai_khoan\n" +
      "SET so_du = so_du + $1\n" +
      "WHERE id = $2",
      [soTien, dichId]
    );

    if (credit.rowCount !== 1) {
      throw new Error("Could not update destination account");
    }

    await client.query(
      "INSERT INTO bai391.chuyen_tien\n" +
      "(khoa_idempotency, tai_khoan_nguon, tai_khoan_dich, so_tien)\n" +
      "VALUES ($1, $2, $3, $4)",
      ["request-key-provided-by-app", nguonId, dichId, soTien]
    );

    await client.query("COMMIT");
  } catch (error) {
    try {
      await client.query("ROLLBACK");
    } catch (rollbackError) {
      error.rollbackError = rollbackError;
      // Connection may no longer be safe for reuse.
      // Handle discard/evict according to pool mechanism.
    }
    throw error;
  } finally {
    client.release();
  }
}
~~~

Key points:

- `pool.connect()` checks out a Client.
- All statements use `client.query()`.
- `client.release()` is called only after the transaction has committed/rolled back or the connection is handled as unsafe.
- Never replace this with `pool.query("BEGIN")` then `pool.query("UPDATE ...")`, because the pool can pick different clients.
- When rollback fails, the application/pool must discard the broken connection instead of returning it as a clean session.

### 8.2. Pitfall with Promise.all

Avoid issuing interdependent steps using:

~~~javascript
await Promise.all([
  client.query("UPDATE ..."),
  client.query("INSERT ..."),
  client.query("UPDATE ...")
]);
~~~

Statements inside a transaction have a logical order. Many drivers pipeline/queue queries on the connection, yet relying on implicit queuing for dependent steps makes code hard to reason about and error handling awkward. **Await sequentially** for steps that depend on each other's outcomes; only parallelize independent queries when explicitly supported by the driver and transaction model.

### 8.3. Never Share One Client Across Concurrent Requests

One Client holds one session and one transaction state. If two requests share a Client:

~~~text
Request A: BEGIN
Request A: UPDATE account

Request B: SELECT ...
Request B: COMMIT
~~~

Request B can accidentally join or terminate A's transaction. Never share a transaction-bound connection across independent requests; use a dedicated connection per transaction/request scope.

## 9. ADO.NET: SqlConnection and SqlTransaction

In .NET with SQL Server, commands participating in the same transaction must attach the same `SqlTransaction` object and use the same `SqlConnection`.

~~~csharp
using Microsoft.Data.SqlClient;
using System.Data;

public static async Task ChuyenTienAsync(
    string connectionString,
    long nguonId,
    long dichId,
    decimal soTien)
{
    await using var connection = new SqlConnection(connectionString);
    await connection.OpenAsync();

    await using var transaction =
        await connection.BeginTransactionAsync(
            IsolationLevel.ReadCommitted
        );

    try
    {
        await using (var debit = connection.CreateCommand())
        {
            debit.Transaction = (SqlTransaction)transaction;
            debit.CommandText = @"
                UPDATE dbo.TaiKhoan
                SET SoDu = SoDu - @SoTien
                WHERE Id = @NguonId
                  AND SoDu >= @SoTien;";

            debit.Parameters.AddWithValue("@SoTien", soTien);
            debit.Parameters.AddWithValue("@NguonId", nguonId);

            if (await debit.ExecuteNonQueryAsync() != 1)
                throw new InvalidOperationException("Insufficient balance");
        }

        await using (var credit = connection.CreateCommand())
        {
            credit.Transaction = (SqlTransaction)transaction;
            credit.CommandText = @"
                UPDATE dbo.TaiKhoan
                SET SoDu = SoDu + @SoTien
                WHERE Id = @DichId;";

            credit.Parameters.AddWithValue("@SoTien", soTien);
            credit.Parameters.AddWithValue("@DichId", dichId);

            if (await credit.ExecuteNonQueryAsync() != 1)
                throw new InvalidOperationException("Destination account does not exist");
        }

        await transaction.CommitAsync();
    }
    catch
    {
        await transaction.RollbackAsync();
        throw;
    }
}
~~~

This is a T-SQL/ADO.NET pattern. Ensure:

- Commands use the exact same `connection`.
- Commands attach the exact same `transaction`.
- No new connection is created for the next statement.
- Commit/rollback happens within the proper scope.
- Handle rollback failures separately if the connection broke; in production code, never let a cleanup failure mask the root exception.

Table and column names in the .NET example assume a hypothetical SQL Server schema, not PostgreSQL's `bai391` tables.

## 10. Connection Pools and Session State

Connection pooling enables connection reuse, while introducing a risk of **session state leakage** if the application fails to finish transactions and restore settings.

### 10.1. Proper Lifecycle

~~~mermaid
flowchart TD
    A["Checkout connection from pool"] --> B["Verify/receive clean state"]
    B --> C["Begin transaction"]
    C --> D["Execute all statements"]
    D --> E{"Outcome"}
    E -->|"Success"| F["COMMIT"]
    E -->|"Error"| G["ROLLBACK"]
    F --> H["Reset state if needed"]
    G --> H
    H --> I["Release connection to pool"]
~~~

Do not release in the middle of steps D.

### 10.2. State That Can Leak

- `autocommit = false`;
- Custom isolation levels;
- Read-only mode;
- Schema/search path;
- Session variables;
- Temporary tables;
- Advisory locks;
- Prepared statements / session state;
- Role or authorization context;
- Open/aborted transactions.

Pools often reset some state on return, though support varies by driver/pool. Applications should **set and restore state within the transaction scope** under an explicit contract.

### 10.3. Returning a Connection with an Aborted Transaction

In PostgreSQL, after a statement error inside an explicit transaction, the session enters an **aborted** transaction state. Subsequent SQL statements are rejected until the entire transaction rolls back or rolls back to a valid savepoint.

If the connection returns to the pool in this state, the next request receives confusing errors. Always roll back before releasing; if rollback fails, discard/evict the connection per pool API.

### 10.4. Connection Timeout Does Not Replace Transaction Timeout

Pool acquisition timeout caps how long code **waits to borrow a connection**. Statement timeout caps a single SQL statement. Lock timeout caps waiting for locks. Transaction timeout (if supported by DBMS/driver) caps the transaction. They solve different problems.

A transaction can hold a connection and locks for too long even when every individual statement is fast.

## 11. Transactions Must Never Span Arbitrary User Requests

An architectural mistake:

~~~text
HTTP request 1:
  BEGIN
  UPDATE cart
  Return response, keep connection

User thinks for 3 minutes

HTTP request 2:
  INSERT order
  COMMIT
~~~

Keeping a transaction open during user interaction can:

- Tie up pooled connections;
- Hold locks and snapshots;
- Increase deadlock/timeout risk;
- Prevent MVCC vacuuming/reclaiming old row versions;
- Fail to guarantee subsequent requests reach the same connection;
- Break if the server restarts or the request is canceled.

**Never keep a transaction open across multiple HTTP requests or while waiting on user actions.** For multi-step workflows, use durable business states, drafts/reservations/expirations, optimistic concurrency, or sagas; each short DB step runs in its own designed transaction.

### 11.1. Transaction Scope Usually Belongs Inside One Service Operation

~~~text
HTTP request
  → authenticate
  → service operation
      → checkout connection
      → BEGIN
      → SQL 1
      → SQL 2
      → SQL 3
      → COMMIT/ROLLBACK
      → release
  → return response
~~~

Transaction boundaries should reflect **one short, atomic business unit**.

## 12. Error Handling Across Multiple Statements

Applications must clearly define what happens when an SQL statement fails.

### 12.1. General Rule

~~~text
Checkout connection
Begin transaction

Try:
    Execute statement 1
    Validate result 1
    Execute statement 2
    Validate result 2
    Execute statement 3
    Validate result 3
    Commit
Catch:
    Rollback
    Rethrow/translate error
Finally:
    Release only a clean or safely discarded connection
~~~

Never catch an exception and keep executing the next statement as if the transaction were still valid.

### 12.2. PostgreSQL: Aborted Transaction After Error

In PostgreSQL, a normal statement error inside an explicit transaction puts the transaction into an **aborted** state. Example:

~~~sql
BEGIN;

INSERT INTO bai391.tai_khoan (id, chu_so_huu, so_du)
VALUES (10, 'Demo', 100000);

-- Intentionally violate PRIMARY KEY:
INSERT INTO bai391.tai_khoan (id, chu_so_huu, so_du)
VALUES (10, 'Trung ID', 200000);

-- Subsequent normal statements are rejected
-- until ROLLBACK or ROLLBACK TO SAVEPOINT.
ROLLBACK;
~~~

The application generally must roll back the whole transaction. If a savepoint was placed **before the fallible step**, you can roll back to that marker to continue per design; see Section 13.

### 12.3. Not All DBMSs Handle Errors Like PostgreSQL

- **PostgreSQL:** a statement error normally aborts the current transaction until an appropriate rollback.
- **SQL Server:** transaction state after error depends on error type/settings; `XACT_STATE()` may be `-1`, meaning the transaction is uncommittable.
- **MySQL/InnoDB:** many errors roll back only the statement, though deadlocks can cause InnoDB to roll back the entire transaction; lock wait timeouts behave according to configuration.
- **Oracle:** many statement errors roll back only that statement and the transaction can continue; still classify error types and deferred constraints carefully.
- **SQLite:** behavior depends on error type and conflict resolution; some errors abort the statement, while others can roll back the transaction.

**Never write a single generic catch block across DBMSs assuming the transaction remains usable.** The safe default for mandatory business errors is rolling back the whole transaction, then classifying retries if applicable.

### 12.4. Rollback Failures Must Also Be Handled

If the initial error was a constraint violation and rollback then fails due to a dropped connection, do not merely log the rollback failure and return the connection to the pool. The connection may be in an indeterminate state. Preserve both the root exception and the cleanup failure, and mark the connection for discard/eviction per pooling library.

## 13. Savepoints: Partial Undo While Staying on the Same Connection

Sometimes a transaction has mandatory steps and optional steps. For example, creating an order is mandatory, while inserting an optional gift note might be skipped if data is invalid.

PostgreSQL:

~~~sql
BEGIN;

INSERT INTO bai391.tai_khoan (id, chu_so_huu, so_du)
VALUES (11, 'Khach demo', 100000);

SAVEPOINT truoc_buoc_tuy_chon;

-- Optional step that may fail.
-- If it fails and the transaction can recover:
ROLLBACK TO SAVEPOINT truoc_buoc_tuy_chon;

RELEASE SAVEPOINT truoc_buoc_tuy_chon;

COMMIT;
~~~

This example only shows savepoint placement; it omits a gift table. In PostgreSQL, `ROLLBACK TO` keeps the transaction open and preserves the savepoint itself; `RELEASE` removes the savepoint without committing the outer transaction.

### 13.1. A Savepoint Is Not a Nested Commit

~~~text
BEGIN
  UPDATE A
  SAVEPOINT p
    UPDATE B
  RELEASE p
ROLLBACK
~~~

Result: both A and B are rolled back. `RELEASE` does not make B independently durable.

### 13.2. Using Savepoints via API

JDBC:

~~~java
Savepoint sp = conn.setSavepoint("before_optional");
try {
    // Optional statements on the same conn.
    conn.releaseSavepoint(sp);
} catch (SQLException ex) {
    conn.rollback(sp);
    conn.releaseSavepoint(sp);
}
~~~

Only catch and suppress errors if business rules explicitly allow skipping the optional part and the error is recoverable. With PostgreSQL, never call `RELEASE` before rolling back the failed section; an aborted transaction must roll back to an existing savepoint.

### 13.3. Never Arbitrarily Replace Full Rollbacks with Savepoints

If two updates are **two mandatory sides of a money transfer**, you must never roll back just the credit step and commit the debit step. Savepoints only fit business sub-steps allowed to abort independently.

## 14. Isolation Levels and Concurrent Data Changes

Using the same connection ensures statements belong to the same transaction, not that the transaction observes a frozen database. Other transactions still run concurrently according to the isolation level.

### 14.1. READ COMMITTED

In PostgreSQL, default `READ COMMITTED` generally provides a fresh snapshot for each statement. A transaction can see:

~~~sql
BEGIN;

SELECT so_du
FROM bai391.tai_khoan
WHERE id = 1;

-- Another transaction may COMMIT changes here.

SELECT so_du
FROM bai391.tai_khoan
WHERE id = 1;

COMMIT;
~~~

Two `SELECT`s inside the same transaction can observe **two different committed states** if another transaction commits between them.

Other DBMSs implement `READ COMMITTED` differently—for instance, locking reads vs. row-versioning depending on SQL Server configuration.

### 14.2. REPEATABLE READ

The goal is making qualifying reads inside a transaction more consistent, though exact semantics depend on the DBMS.

PostgreSQL `REPEATABLE READ` uses a transaction snapshot and prevents many anomalies, yet can still encounter serialization anomalies under snapshot isolation. MySQL/InnoDB `REPEATABLE READ` has its own consistent read and locking read semantics. Never treat identical isolation level names across engines as exact clones.

### 14.3. SERIALIZABLE

`SERIALIZABLE` aims for results equivalent to a valid serial execution order. The DBMS may have to **reject transactions** when detecting conflicts/serialization failures. Applications must be ready to roll back and retry the entire transaction.

Higher isolation generally increases locking, conflict detection, or retry overhead. Choose based on **the invariants that must be protected**, not habit.

### 14.4. Multi-Statement Transactions Can Still Suffer Lost Updates

Dangerous pattern:

~~~text
A: SELECT so_du → 500000
B: SELECT so_du → 500000
A: application computes 400000
B: application computes 300000
A: UPDATE so_du = 400000
B: UPDATE so_du = 300000
~~~

Without proper locks, versions, or predicates, one update can overwrite the other.

Instead of reading and computing in the application, use an atomic update:

~~~sql
UPDATE bai391.tai_khoan
SET so_du = so_du - 100000
WHERE id = 1
  AND so_du >= 100000;
~~~

The database evaluates the expression against the row value under its concurrency control; the application checks affected rows. For multi-row invariants, appropriate transactions/locking/isolation are still required.

### 14.5. SELECT FOR UPDATE

PostgreSQL:

~~~sql
BEGIN;

SELECT id, so_du
FROM bai391.tai_khoan
WHERE id IN (1, 2)
ORDER BY id
FOR UPDATE;

-- Competing transactions needing locks on these rows
-- will wait according to PostgreSQL lock rules.

COMMIT;
~~~

`FOR UPDATE` locks selected rows until the transaction ends. Use it when you need to read and decide based on row state without another transaction modifying those rows conflictingly in the meantime.

**Note:** the longer locks are held, the higher the wait and deadlock risk. Lock only necessary rows, keep transactions short, and enforce a consistent lock order.

## 15. Deadlocks: Even Correct Transactions Can Be Aborted

Example:

~~~text
Transaction A                 Transaction B
--------------                --------------
UPDATE account 1               UPDATE account 2
waits for account 2            waits for account 1
~~~

A holds row 1 and waits for row 2; B holds row 2 and waits for row 1. The DBMS detects the cycle and aborts one transaction as the victim.

### 15.1. How to Reduce Deadlocks

- Acquire locks in a consistent order, e.g., ascending ID.
- Keep transactions short.
- Avoid API calls or user waits while holding locks.
- Add appropriate indexes for `WHERE` predicates to prevent unexpected broad locks/scans.
- Handle deadlock errors by rolling back and retrying the **entire transaction** when operations are retryable.
- Track deadlock metrics to identify query patterns.

For instance, transfers `1 → 2` and `2 → 1` both lock via `ORDER BY id` before updating. That reduces the chance of two transactions acquiring those two locks in opposite order, though it cannot eliminate deadlocks involving other tables/resources.

## 16. Retries: Re-Run the Entire Transaction

A deadlock or serialization failure usually means the DBMS rolled back the transaction or requires the caller to abort the current transaction. Do not re-run only the **final statement** if earlier steps relied on stale snapshots or prior results.

Pattern:

~~~text
for attempt in 1..N:
    checkout connection
    begin transaction
    try:
        re-run from step one
        validate each result
        commit
        return success
    catch retryable error:
        rollback if connection still usable
        release/discard connection
        backoff
        continue
    catch non-retryable error:
        rollback
        raise
~~~

### 16.1. Which Errors Are Retryable?

Depending on the DBMS, representative error codes include:

- PostgreSQL: deadlock detected `40P01`; serialization failure `40001`.
- SQL Server: deadlock victim `1205`; other transient errors per environment.
- MySQL: deadlock `1213`; lock wait timeout `1205` with its own semantics.
- SQLite: `SQLITE_BUSY` or `SQLITE_LOCKED` in applicable contexts.

These are example codes, not an exhaustive list. Distinguish **transient/retryable** errors from data errors like FK violations, CHECK violations, or invalid input. Retrying a deterministic business error usually just repeats the failure.

### 16.2. Backoff and Retry Limits

Retrying immediately in tight loops can worsen load and cause repeated deadlocks. Use bounded backoff, optionally with jitter, total time budgets, and metrics. When retries are exhausted, return a handleable error to the caller.

### 16.3. Retries Must Be Idempotent

If a connection drops **during `COMMIT`**, the application may not know whether the server committed. Retrying the whole operation without idempotency can transfer money twice.

This differs from an ordinary deadlock: it is an **indeterminate commit outcome**. You need a unique request key with a `UNIQUE` constraint and the ability to look up committed results.

## 17. Idempotency Keys for Retryable Writes

In the demo schema, `bai391.chuyen_tien.khoa_idempotency` is `UNIQUE`. The application generates one key for **one business request** and reuses that key on retries of the same request.

Conceptual PostgreSQL example:

~~~sql
BEGIN;

INSERT INTO bai391.chuyen_tien (
    khoa_idempotency,
    tai_khoan_nguon,
    tai_khoan_dich,
    so_tien
)
VALUES (
    'transfer-req-0002',
    1,
    2,
    100000
)
ON CONFLICT (khoa_idempotency) DO NOTHING
RETURNING id;

-- If one row is returned:
-- This is a new request; proceed to lock accounts,
-- debit/credit balances, then COMMIT.

-- If no row is returned:
-- Read the existing transaction by key.
-- Compare payload (source, destination, amount).
-- If identical: return prior result without transferring again.
-- If different: reject key reuse for a different request.

COMMIT;
~~~

This is a **processing skeleton**: the application must inspect the `RETURNING` result and decide whether to proceed with account updates. If the new `INSERT` runs and a later step fails, `ROLLBACK` also undoes the new idempotency row; the request can be retried safely once the cause is resolved if allowed by design.

### 17.1. Keys Must Bind to Request Payload

Do not merely check that the key exists. If the first request transferred 100,000 from 1 to 2, and a second request reuses the same key to transfer 900,000 from 1 to 3, never return success as if it were the same request.

Store the relevant attributes or a canonical request hash to verify payload match.

### 17.2. Idempotency Does Not Replace Transactions

Idempotency prevents duplicate processing per key. It does not make debiting and crediting atomic on its own. Mandatory steps must still run inside the same transaction with result checks.

## 18. Side Effects Outside the Transaction

A database transaction does not automatically roll back external actions:

- Sending emails/SMS;
- Calling HTTP APIs;
- Publishing messages to a broker;
- Writing files;
- Updating external caches;
- Sending push notifications.

Example:

~~~text
BEGIN
UPDATE order
Send "order confirmed" email
ROLLBACK
~~~

The database can return to its prior state, yet the email has already left the system.

### 18.1. Transactional Outbox

A common approach is writing the event to an **outbox table** inside the same transaction:

~~~sql
BEGIN;

UPDATE don_hang
SET trang_thai = 'DA_XAC_NHAN'
WHERE id = 101
  AND trang_thai = 'MOI';

-- Application verifies exactly one row updated.

INSERT INTO outbox (event_id, loai_su_kien, payload)
VALUES (
    'order-101-confirmed-v1',
    'DON_DA_XAC_NHAN',
    '{"don_id":101,"trang_thai":"DA_XAC_NHAN"}'
);

COMMIT;
~~~

A worker reads **committed** events and dispatches them to the broker/email/API. If the transaction rolls back, both the order update and the outbox row are undone.

### 18.2. Outbox Still Needs Idempotency

The worker may publish successfully and crash before marking the event as sent. The next run can send it again. Consumers need event IDs and deduplication. Outbox improves consistency between the DB and event publishing; it does not automatically provide exactly-once delivery across external systems.

### 18.3. Sagas for Multi-System Long Workflows

When a process spans multiple independent services without a shared distributed transaction, use a **saga**: each step is a local transaction with compensating actions if a later step fails. This is a different model from multi-statement transactions on one connection. Never keep an SQL connection open across a long workflow.

## 19. Nested Transactions and Savepoints in Applications

Many frameworks name an API "nested transaction," yet DBMSs typically implement nested scopes using **savepoints** or transaction counters, not an independently durable inner commit.

### 19.1. PostgreSQL

PostgreSQL does not create an independent nested transaction by calling `BEGIN` again inside an open transaction. Use:

~~~sql
BEGIN;
UPDATE ...;

SAVEPOINT p;
INSERT ...;

ROLLBACK TO SAVEPOINT p;
RELEASE SAVEPOINT p;

COMMIT;
~~~

### 19.2. SQL Server

SQL Server permits nested `BEGIN TRANSACTION` and increments `@@TRANCOUNT`, yet inner `COMMIT` only decrements the counter; it **does not commit independently**. A full `ROLLBACK` can abort the outer transaction. Rolling back to a named savepoint is how partial undo works inside a valid transaction.

### 19.3. MySQL/InnoDB, Oracle, SQLite

These systems support savepoints with their own syntax/semantics. Do not assume `RELEASE`/`ROLLBACK TO` and DDL behave identically. Certain DDLs trigger implicit commits in MySQL/Oracle; SQLite can start a transaction from an outermost savepoint.

### 19.4. Transaction Scopes in ORMs

ORMs may provide:

- `BeginTransaction`;
- `TransactionScope`;
- `session.begin()`;
- `transaction.atomic()`;
- `withTransaction(...)`.

Check how the framework binds transactions to connections. If a repository/service opens a brand-new connection, it can **escape the caller's transaction scope** even if API names include the word transaction.

## 20. Transaction Differences Across DBMSs

Syntax and defaults vary; the rule that **all statements in one transaction must go through the same session/connection** remains essential.

| DBMS | Explicit start | Commit/rollback | Notes |
| --- | --- | --- | --- |
| PostgreSQL | `BEGIN` or `START TRANSACTION` | `COMMIT` / `ROLLBACK` | Autocommit is usually client-driven; errors in transaction normally enter aborted state |
| MySQL/InnoDB | `START TRANSACTION` or `BEGIN` | `COMMIT` / `ROLLBACK` | Autocommit usually on by default; requires transactional engine; many DDLs implicit commit |
| SQL Server | `BEGIN TRANSACTION` | `COMMIT TRANSACTION` / `ROLLBACK TRANSACTION` | `@@TRANCOUNT` and `XACT_STATE()` matter; nested BEGIN is not an independent commit |
| Oracle | Transaction begins implicitly on qualifying DML | `COMMIT` / `ROLLBACK` | Does not use `BEGIN TRANSACTION` like PostgreSQL; many DDLs implicit commit |
| SQLite | `BEGIN [DEFERRED/IMMEDIATE/EXCLUSIVE]` | `COMMIT` / `ROLLBACK` | Writer concurrency differs from server DBs; one writer at a time via locking |

### 20.1. PostgreSQL

~~~sql
BEGIN;
UPDATE ...;
INSERT ...;
COMMIT;
~~~

With client autocommit on, each standalone statement commits on success. When multiple statements must be atomic, use `BEGIN` and finish on the same session.

In a failed transaction, roll back completely or to a valid savepoint. PostgreSQL supports many DDLs inside transactions, with exceptions for certain administrative commands.

### 20.2. MySQL/InnoDB

~~~sql
START TRANSACTION;

UPDATE tai_khoan
SET so_du = so_du - 100000
WHERE id = 1;

UPDATE tai_khoan
SET so_du = so_du + 100000
WHERE id = 2;

COMMIT;
~~~

Ensure tables use **InnoDB** or an appropriate transactional engine. With non-transactional tables, never rely on rollback as in PostgreSQL/InnoDB. Many DDLs cause implicit commits, so avoid mixing schema migrations with business transactions without checking exact semantics.

### 20.3. SQL Server

~~~sql
BEGIN TRANSACTION;

UPDATE dbo.TaiKhoan
SET SoDu = SoDu - 100000
WHERE Id = 1;

UPDATE dbo.TaiKhoan
SET SoDu = SoDu + 100000
WHERE Id = 2;

COMMIT TRANSACTION;
~~~

In T-SQL, nested transactions and error states follow specific rules. After an error, inspect `XACT_STATE()`; `-1` means the transaction is uncommittable and can only be fully rolled back. Do not assume every error lets execution continue to the next statement.

### 20.4. Oracle

Oracle generally begins a transaction implicitly when DML executes; you do not write `BEGIN TRANSACTION` as in PostgreSQL/SQL Server:

~~~sql
UPDATE tai_khoan
SET so_du = so_du - 100000
WHERE id = 1;

UPDATE tai_khoan
SET so_du = so_du + 100000
WHERE id = 2;

COMMIT;
~~~

If a later step fails, the application can send `ROLLBACK` on the same session. Oracle DDL normally performs implicit commits before and after per Oracle rules; never assume DDL rolls back inside the same transaction like DML.

### 20.5. SQLite

~~~sql
BEGIN IMMEDIATE;

UPDATE tai_khoan
SET so_du = so_du - 100000
WHERE id = 1;

UPDATE tai_khoan
SET so_du = so_du + 100000
WHERE id = 2;

COMMIT;
~~~

`BEGIN IMMEDIATE` attempts to acquire the write lock upfront, helping detect or wait on writer contention at the start rather than mid-transaction at a later write statement. SQLite has a different concurrency model from multi-writer database servers; keeping write transactions short is especially important.

### 20.6. Do Not Translate BEGIN Syntax Mechanically

An application abstraction layer can standardize begin/commit/rollback APIs, yet must understand dialects. For example, Oracle does not use the same `BEGIN TRANSACTION` syntax; SQL Server has `XACT_STATE`; MySQL DDLs implicit-commit; SQLite has `BEGIN IMMEDIATE`. Multi-DBMS compatibility requires verifying semantics, not just swapping command strings.

## 21. DDL, Migrations, and Application Transactions

Some DBMSs allow transactional DDL in many cases; others perform implicit commits.

Example:

~~~sql
BEGIN;
ALTER TABLE tai_khoan ADD COLUMN ghi_chu TEXT;
ROLLBACK;
~~~

The result depends on the DBMS and specific command:

- PostgreSQL supports many DDLs in transactions, though some commands cannot run inside a transaction block.
- MySQL has many DDLs that trigger implicit commits.
- Oracle has many DDLs that trigger implicit commits.
- SQL Server supports transactions for many DDLs, with exceptions.
- SQLite supports transactional schema changes in many cases, though commands/versions must still be checked.

**Never mix schema migrations and business transactions** on the same connection under a blanket assumption that rollback undoes both. Use migration tools and deployment plans tailored to each DBMS.

## 22. Transactions and Read Queries

Multi-statement transactions are not only for `UPDATE`/`INSERT`. A transaction may need consistent reads across multiple tables:

~~~sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;

SELECT ... FROM don_hang WHERE id = 101;
SELECT ... FROM chi_tiet_don WHERE don_hang_id = 101;
SELECT ... FROM thanh_toan WHERE don_hang_id = 101;

COMMIT;
~~~

In PostgreSQL `REPEATABLE READ`, qualifying read queries share one transaction snapshot. In `READ COMMITTED`, each statement gets its own snapshot. Pick the isolation level based on business questions:

- Must the reads see the exact same snapshot?
- Must rows be locked for a subsequent update?
- Is it acceptable for data to change between two `SELECT`s?
- Is serializable behavior needed, or can versions/locking suffice?

### 22.1. Read-Only Transactions

Some DBMSs support declaring a transaction read-only, or drivers expose a read-only flag. This is a hint/guard helping the DBMS and application manage transactions. It does not replace authorization; read privileges still must be enforced.

### 22.2. Do Not Wrap Every Single SELECT in an Explicit Transaction

A single standalone `SELECT` usually runs in its own implicit/autocommit transaction. Open multi-statement transactions only when there is a clear consistency or read-write requirement; unnecessary long transactions retain snapshots and connections longer.

## 23. Async/Await and Transaction Context

In asynchronous applications, a frequent bug is running an SQL statement on a connection outside the transaction scope.

### 23.1. Correct: Pass the Client/Transaction Context

~~~javascript
async function capNhatDon(client, donId) {
  await client.query(
    "UPDATE don_hang SET trang_thai = $1 WHERE id = $2",
    ["DA_XAC_NHAN", donId]
  );

  await client.query(
    "INSERT INTO nhat_ky_don(don_hang_id, hanh_dong) VALUES ($1, $2)",
    [donId, "XAC_NHAN"]
  );
}

const client = await pool.connect();
try {
  await client.query("BEGIN");
  await capNhatDon(client, 101);
  await client.query("COMMIT");
} catch (error) {
  await client.query("ROLLBACK");
  throw error;
} finally {
  client.release();
}
~~~

The helper explicitly receives the **client owning the transaction**. It never borrows a new connection from the pool on its own.

### 23.2. Wrong: Helper Uses the Global Pool Directly

~~~javascript
async function capNhatDonSai(donId) {
  await pool.query("UPDATE don_hang ...");
  await pool.query("INSERT INTO nhat_ky_don ...");
}
~~~

If the caller already ran `BEGIN` on another `Client`, calls to `pool` may run on different connections. The function name does not show it joined the caller's transaction; in fact, it escaped the scope.

### 23.3. Never Use One Connection Concurrently Across Multiple Tasks

If two coroutines/tasks share a connection, they can interleave statements inside one transaction. Operations from Request A and Request B can accidentally land in the same transaction or affect each other's ordering. Keep **one connection per transaction owner** and pass context explicitly.

## 24. Transaction Lifetime and Boundaries

The longer a transaction lives, the more likely it is to:

- Hold row/table locks;
- Hold pooled connections;
- Increase lock waits/deadlocks;
- Pin old snapshots, delaying MVCC version reclamation;
- Generate excessive WAL/undo and recovery work;
- Raise timeout or connection-drop risk;
- Tie up server resources while the application waits.

### 24.1. Avoid Non-DB Work Between Statements When Unnecessary

Avoid:

~~~text
BEGIN
UPDATE table A
Call payment API taking 15 seconds
Wait for user confirmation
UPDATE table B
COMMIT
~~~

During those 15 seconds, the transaction holds locks and a connection. If the API fails, rolling back the database does not undo the external action that already occurred.

Break workflows into short transactions, durable business states, and outboxes/sagas when appropriate.

### 24.2. Batch Processing: One Transaction or Multiple Transactions?

When importing 1 million rows:

- **One giant transaction:** all-or-nothing atomic, yet holds resources long and makes rollback expensive.
- **Commit per batch:** shortens transactions and saves durable progress, though the overall job is no longer all-or-nothing atomic.
- **Savepoint per batch in one transaction:** still not independently committed; an outer rollback undoes everything.
- **Staging table + validate + merge:** often fits import pipelines depending on requirements and DBMS.

Choose based on business contract, retryability, and recovery requirements.

## 25. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Send BEGIN on one connection, UPDATE on another | Statements are not in the same transaction | Keep one connection/client for the entire scope |
| Use `pool.query` per transaction statement | Pool may pick different connections | Check out one client and reuse it |
| Forget `COMMIT` | Transaction stays open / holds locks | End explicitly with commit/rollback |
| Catch exception without rollback | Connection left in error/aborted state | Roll back before release |
| Return connection to pool with open transaction | Next request gets dirty session | Commit/roll back and reset or evict |
| Skip checking affected rows | Business step affects 0 rows yet reports success | Check row count / `RETURNING` |
| Commit every statement | Can persist partial workflow | Disable autocommit or use explicit `BEGIN` |
| `SELECT` then `UPDATE` without lock/version | Lost update / race | Atomic `UPDATE`, locks, versioning/isolation |
| Retry only the last statement | Uses stale results/snapshots | Retry the whole transaction when appropriate |
| Non-idempotent retry after commit timeout | Can execute operation twice | Idempotency key and result lookup |
| Hold transaction across HTTP requests | Locks/connections/snapshots held too long | Short transactions within one service operation |
| Call HTTP/email inside transaction | External side effects do not roll back; long transaction | Outbox/worker/saga |
| Treat nested `BEGIN` as independent commit | Does not commit independently as expected | Savepoints or deliberate separate transactions |
| Assume isolation is identical across DBMSs | Unforeseen anomalies or retry errors | Read DBMS/driver semantics |
| Run DDL mid-transaction on every DBMS | Implicit commit or error | Separate migrations from business operations |
| Use `Promise.all` for dependent statements | Hard to control ordering and errors | `await` sequentially in transactions |
| Share connection across requests | Interleaved transactions | One owner per transaction |
| Reuse connection after failed rollback | Indeterminate session state | Evict/discard connection |
| Assume `COMMIT` exception guarantees rollback | May have committed while response dropped | Reconcile via idempotency key |
| Open transaction just for one quick `SELECT` | Holds unnecessary resources | Use autocommit when appropriate |

## 26. Debugging Process for Multi-Statement Transactions

When data is partially updated or the application reports transaction errors:

1. Identify the **connection/session ID** if provided by DBMS tooling.
2. Record statement order, redacted parameters, and transaction boundaries.
3. Confirm `BEGIN`/autocommit was actually enabled/disabled properly.
4. Confirm every statement used the exact same connection/client/transaction object.
5. Inspect affected rows, `RETURNING`, and generated keys.
6. Identify which statement failed and the resulting transaction state.
7. Verify whether rollback succeeded; if not, was the connection discarded?
8. Inspect lock waits, deadlock logs, isolation levels, and timeouts.
9. If `COMMIT` timed out or dropped, check outcome via idempotency key rather than blindly re-sending.
10. Inspect external side effects and outbox rows.
11. Reproduce with two or more concurrent sessions if concurrency is suspected.
12. Write regression tests for success, rollback, retry, conflict, and connection reuse.

### 26.1. PostgreSQL Observability Tools

Inspect active sessions/transactions using `pg_stat_activity`:

~~~sql
SELECT
    pid,
    usename,
    application_name,
    state,
    xact_start,
    query_start,
    wait_event_type,
    wait_event,
    query
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST;
~~~

Appropriate privileges are required to view full details of other sessions. An old `xact_start` helps spot long-running transactions. Avoid exposing sensitive query literals in logs/dashboards unnecessarily.

### 26.2. Inspecting Locks

PostgreSQL provides `pg_locks` to inspect held and waiting locks. Combine with `pg_stat_activity` to see which session blocks which. Do not assume every lock is a bug; evaluate lock mode, relation, transaction age, and wait chains.

### 26.3. Never Log Secrets in SQL Parameters

Transaction logs should contain correlation ID, operation name, transaction duration, `SQLState`, affected row count, and connection/trace ID when useful. Avoid logging passwords, tokens, payment details, or full personal JSON payloads.

## 27. Practice Exercises with Solutions

Exercises 1–15 use the PostgreSQL `bai391` schema from Section 3. Exercises with DML should use a transaction/`ROLLBACK` when practicing on a test database. Remaining exercises test application and dialect concepts.

### Exercise 1. Why the Same Connection?

**Question:** Does sending `BEGIN` on connection A, `UPDATE` on B, and `COMMIT` on C form one transaction?

**Answer:** No. Each connection is a separate session; transaction state is not shared across A, B, and C.

### Exercise 2. Autocommit

**Scenario:** Autocommit is on; the first `UPDATE` succeeds, the second fails. Can the first still be in effect?

**Answer:** Yes. Each statement may have committed individually. For multi-statement atomicity, use an explicit transaction or disable autocommit per driver.

### Exercise 3. Conditional Debit

**Requirement:** Debit 100,000 from An only if sufficient balance exists.

~~~sql
BEGIN;

UPDATE bai391.tai_khoan
SET so_du = so_du - 100000
WHERE id = 1
  AND so_du >= 100000
RETURNING id, so_du;

ROLLBACK;
~~~

**Answer:** If balance is sufficient and the account exists, returns one row. Otherwise returns 0 rows; the application must not continue as if the debit succeeded.

### Exercise 4. Rolling Back Multiple Statements

~~~sql
BEGIN;

UPDATE bai391.tai_khoan
SET so_du = so_du - 100000
WHERE id = 1;

UPDATE bai391.tai_khoan
SET so_du = so_du + 100000
WHERE id = 2;

ROLLBACK;
~~~

**Question:** What are the final balances?

**Answer:** Both changes are undone; An has 500,000 and Bình has 200,000, just as before the transaction.

### Exercise 5. SQL Succeeds with 0 Rows

**Question:** `UPDATE` ID 999 raises no SQL error. Can the business step be considered successful?

**Answer:** Not if business rules require one exact account. Check affected rows/`RETURNING`; 0 rows must be classified and handled.

### Exercise 6. Connection Pool

**Question:** Why not call `pool.query("BEGIN")`, then `pool.query("UPDATE")`?

**Answer:** The pool can pick different connections for each call. Check out one client/connection and use it for the entire transaction.

### Exercise 7. JDBC

**Prompt:** Which APIs start a manual transaction and commit it in JDBC?

**Answer:** `conn.setAutoCommit(false)` for manual control, then `conn.commit()`; on failure, `conn.rollback()`. All statements must be created/executed through the same `conn`.

### Exercise 8. Node.js pg

**Question:** Should you use `pool.query` or `client.query` after checking out `client`?

**Answer:** Use `client.query` for every transaction statement. Release the client after commit/rollback.

### Exercise 9. Python

**Question:** What happens when an exception exits a psycopg connection transaction context?

**Answer:** With psycopg 3's connection context manager, normal exit commits; exception exit rolls back, and then the context closes the connection per library semantics.

### Exercise 10. Savepoints

**Question:** Does `RELEASE SAVEPOINT` commit changes inside the savepoint?

**Answer:** No. It removes the savepoint marker; the outer transaction can still roll back all uncommitted changes.

### Exercise 11. PostgreSQL Aborted Transaction

**Question:** After a `UNIQUE` error inside a PostgreSQL transaction, can you immediately run another normal `UPDATE`?

**Answer:** No. The transaction is normally aborted; you need a full `ROLLBACK` or `ROLLBACK TO` a savepoint created before the error.

### Exercise 12. Isolation

**Question:** Does PostgreSQL `READ COMMITTED` guarantee two `SELECT`s in the same transaction see the exact same snapshot?

**Answer:** No. Each statement typically gets its own snapshot; another transaction committing between the two `SELECT`s becomes visible to the second `SELECT`.

### Exercise 13. Deadlocks

**Question:** What can happen if two transactions lock two accounts in opposite order?

**Answer:** A deadlock. Lock in a consistent order (e.g., ascending ID), keep transactions short, and retry the entire transaction when the DBMS aborts one side.

### Exercise 14. Retry After Serialization Failure

**Question:** Should you re-run only the final `UPDATE` or the entire transaction?

**Answer:** Usually the entire transaction must re-run to re-read current state and recompute from the beginning; retrying only the last statement risks using stale results.

### Exercise 15. Commit Timeout

**Scenario:** The client loses connection while sending `COMMIT`. Can you conclude the transaction rolled back?

**Answer:** No. The server may have committed while the response was lost. Use an idempotency key and status query to reconcile.

### Exercise 16. Idempotency Key

**Question:** Why must a retried request reuse the same key?

**Answer:** So the database recognizes it as the same request and avoids creating a duplicate transaction. The key must be `UNIQUE` and matched against request payload.

### Exercise 17. External Email

**Scenario:** A transaction updates an order, sends an email, and then rolls back. Does the email disappear?

**Answer:** No. Email sits outside the database transaction. Write to an outbox inside the transaction and send after commit.

### Exercise 18. SQL Server

**Question:** Do nested `BEGIN TRANSACTION` and an inner `COMMIT` create an independent durable commit?

**Answer:** No. SQL Server increments/decrements `@@TRANCOUNT`; inner `COMMIT` does not commit data independently ahead of the outer transaction.

### Exercise 19. Oracle

**Question:** Do you use `BEGIN TRANSACTION` like PostgreSQL to start an Oracle transaction?

**Answer:** Not that way. Oracle typically starts a transaction implicitly when qualifying DML executes; it ends with `COMMIT`/`ROLLBACK`.

### Exercise 20. MySQL

**Question:** Can multi-statement transactions roll back on every MySQL storage engine?

**Answer:** No. You must use a transactional engine, normally InnoDB, and account for implicit commits on DDL.

### Exercise 21. SQLite

**Question:** What does `BEGIN IMMEDIATE` help with?

**Answer:** It requests write-transaction ownership upfront, catching or waiting on writer conflicts at the start rather than mid-transaction at a later write statement.

### Exercise 22. Async Context

**Question:** Does a helper service function calling the global pool automatically join the caller's transaction?

**Answer:** No. You must pass the transaction-bound client/connection or context. If the helper borrows another connection, it runs outside the transaction.

### Exercise 23. Long Transactions

**Scenario:** Opening a transaction and waiting 5 minutes for user confirmation. Recommended?

**Answer:** Not recommended. It holds connections/snapshots/locks and increases timeout risk. Use durable workflow states with short transactions per step.

### Exercise 24. Transfers and Lock Ordering

**Prompt:** Concurrent `1 → 2` and `2 → 1` transfers. How do you reduce deadlocks?

**Answer:** Lock both accounts in the same order (e.g., `ORDER BY id`) before updating; still handle deadlocks from other resources.

### Exercise 25. Checking the Whole Workflow

**Question:** What if the transfer succeeds but no history row exists because the log `INSERT` failed?

**Answer:** If history is mandatory, roll back the entire transaction. Never commit the balance updates when a mandatory logging step fails.

## 28. Application Transaction Deployment Checklist

Before shipping a multi-statement workflow to production, verify:

1. Who is the **transaction owner**—service, repository, ORM, or another layer?
2. Is **one connection/client** used for the entire transaction?
3. Is autocommit configured properly for the driver?
4. Are `BEGIN`/commit/rollback executed on the same connection?
5. Are interdependent statements awaited/executed sequentially?
6. Does any command open a new connection and escape transaction scope?
7. Are affected rows/`RETURNING`/generated keys checked after every mandatory step?
8. Is rollback triggered on errors as well as runtime exceptions/cancellations?
9. If rollback fails, is the connection discarded from the pool?
10. Is the connection reset before returning to the pool?
11. Are transactions ever held open across network/API/user waits?
12. Does the isolation level match business invariants?
13. Are the right rows locked in a consistent lock order?
14. Do deadlock/serialization failures retry the entire transaction?
15. Do retries use backoff, limits, and idempotency keys?
16. Is there a reconciliation flow for commit timeouts/dropped connections?
17. Are external side effects handled via outbox/saga?
18. Are savepoints used only for sub-steps permitted to roll back independently?
19. Does DDL trigger implicit commits in your DBMS?
20. Have two concurrent sessions and a real connection pool been tested?
21. Are statement, lock, and transaction timeouts configured?
22. Do logs/traces capture correlation ID, transaction duration, `SQLState`, and affected rows?
23. Is sensitive data excluded from logs?
24. Is it verified that the driver/ORM actually binds commands to the transaction object?
25. Are DBMS/version differences and semantics documented when targeting multiple databases?

## 29. Official Reference Documentation

Transaction syntax and semantics vary by DBMS, driver, and version. Consult the documentation for your actual runtime environment:

- **PostgreSQL:** [Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html), [BEGIN](https://www.postgresql.org/docs/current/sql-begin.html), [COMMIT](https://www.postgresql.org/docs/current/sql-commit.html), [ROLLBACK](https://www.postgresql.org/docs/current/sql-rollback.html), [Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html), [Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html).
- **Java JDBC:** [Connection](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/Connection.html), [Savepoint](https://docs.oracle.com/en/java/javase/21/docs/api/java.sql/java/sql/Savepoint.html).
- **Python DB-API:** [PEP 249](https://peps.python.org/pep-0249/), [Psycopg transactions](https://www.psycopg.org/psycopg3/docs/basic/transactions.html).
- **Node.js pg:** [Transactions](https://node-postgres.com/features/transactions), [Pool API](https://node-postgres.com/apis/pool).
- **MySQL:** [START TRANSACTION, COMMIT, and ROLLBACK](https://dev.mysql.com/doc/refman/8.4/en/commit.html), [InnoDB Transaction Model](https://dev.mysql.com/doc/refman/8.4/en/innodb-transaction-model.html).
- **SQL Server:** [Transactions](https://learn.microsoft.com/en-us/sql/t-sql/language-elements/transactions-transact-sql), [COMMIT TRANSACTION](https://learn.microsoft.com/en-us/sql/t-sql/language-elements/commit-transaction-transact-sql), [XACT_STATE](https://learn.microsoft.com/en-us/sql/t-sql/functions/xact-state-transact-sql).
- **Oracle:** [Managing Transactions](https://docs.oracle.com/en/database/oracle/oracle-database/19/lnpls/transaction-processing-and-control.html), [COMMIT](https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/COMMIT.html), [ROLLBACK](https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/ROLLBACK.html).
- **SQLite:** [Transactions](https://www.sqlite.org/lang_transaction.html), [Isolation](https://www.sqlite.org/isolation.html).

## 30. Conclusion

When a business operation comprises multiple SQL statements that must succeed together, the application must run them inside **one transaction on the same connection/session**:

- Check out one connection from the pool.
- Start a transaction or disable autocommit per driver.
- Send all statements over that exact connection.
- Check results and affected row counts at every step.
- `COMMIT` when all mandatory conditions are met.
- `ROLLBACK` on error; release the connection only after the transaction is resolved or safely discard broken connections.
- Choose isolation, locking, retries, and idempotency based on business requirements.
- Use outbox/worker patterns for side effects outside the transaction.

**Do not confuse three concepts:** a pooled connection object, a transaction on that session, and a business workflow that may span multiple requests. The connection must be held for the duration of the transaction; transactions should be short; long workflows require their own durable state and orchestration.

A well-written transaction has more than `BEGIN` and `COMMIT`. It also includes **result validation, rollback paths, concurrency handling, safe retries, and clear connection ownership**.
