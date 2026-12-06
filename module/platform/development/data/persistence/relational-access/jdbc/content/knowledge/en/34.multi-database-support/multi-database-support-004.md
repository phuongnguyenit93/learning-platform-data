# Comparing Generated Keys, Sequences, and Returning Syntax in JDBC

In the **Multi-Database Support** chapter, Java applications using **JDBC** can send similar `INSERT` statements to PostgreSQL, MySQL, SQL Server, Oracle, SQLite, or H2. However, **database-generated primary keys (generated keys)** and the ways to retrieve newly generated values **are not entirely identical**.

A program may run fine on one driver when calling `PreparedStatement.getGeneratedKeys()`, while another driver requires explicit column names, returns different results for batches, or lacks support in certain scenarios. Beyond JDBC, each DBMS also has its own syntax such as `RETURNING`, `OUTPUT INSERTED`, `RETURNING ... INTO`, or functions returning the last identity on **the same connection**. Choosing the wrong approach can link an order to the wrong ID, insert child rows with invalid foreign keys, or cause retries to create duplicate orders.

This lesson connects foundational JDBC knowledge—drivers, `DataSource`, `PreparedStatement`, `ResultSet`, CRUD, transactions, and batching—with how generated keys work across **multiple database management systems**. The goal is not merely memorizing syntax, but **knowing which boundaries can be programmed with standard APIs and which ones must be verified per DBMS/driver**.

After this lesson, you will be able to:

- Distinguish **IDENTITY/AUTO_INCREMENT**, **SEQUENCE**, and application-generated keys.
- Use `Statement.RETURN_GENERATED_KEYS`, `prepareStatement(sql, columnNames)`, and `getGeneratedKeys()` with the proper lifecycle.
- Compare returning syntax across PostgreSQL, MySQL, SQL Server, Oracle, and SQLite.
- Understand why sequences/identities can **have gaps**, even when a transaction rolls back.
- Avoid dangerous assumptions when retrieving keys for **multiple rows or JDBC batches**.
- Design transactions, idempotency, multi-driver tests, and clear fallback strategies.

## 1. What problem do auto-generated primary keys solve?

Suppose the application stores orders:

~~~sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    external_ref VARCHAR(80) NOT NULL UNIQUE,
    total_cents BIGINT NOT NULL
);
~~~

With the SQL above, the application must supply `id` on `INSERT`. There are several ways to generate it:

1. **DBMS auto-generates on INSERT**: an IDENTITY or AUTO_INCREMENT column, or another DBMS-specific mechanism.
2. **DBMS issues values via a SEQUENCE**: the application or a default expression fetches `NEXTVAL` and inserts it.
3. **Application generates the key**: e.g., UUID/ULID or a dedicated ID generator; the DBMS simply enforces uniqueness.
4. **Existing natural/business key**: e.g., an identifier already guaranteed unique by the data contract.

This lesson focuses on **(1) and (2)**, while noting the other two options when choosing a strategy for multi-DBMS support.

| Term | Meaning | Notes |
| --- | --- | --- |
| **Generated key** | Key value generated or determined during INSERT that the application needs to read back | Can be returned via JDBC APIs or native SQL syntax |
| **IDENTITY** | Column whose value is automatically assigned by the DBMS on insert | Syntax, seed, increment, and explicit-insert rules vary |
| **AUTO_INCREMENT** | Mechanism commonly seen in MySQL/MariaDB | Not a portable SQL keyword across all DBMSs |
| **SEQUENCE** | DBMS object producing a numeric series via `NEXTVAL` or equivalent | Typically independent of the row's transaction |
| **RETURNING/OUTPUT** | Syntax returning columns from rows affected by INSERT/UPDATE/DELETE | Very useful when multiple columns—not just ID—are needed |
| **JDBC `getGeneratedKeys()`** | API for reading generated keys reported by the driver | Support level and result structure depend on the driver |

**Generated keys do not necessarily increase monotonically in commit order**, nor do they prove an order was paid, a transaction committed, or a user is authorized to access a record.

## 2. Overview of differences across DBMSs

The table below focuses on common implementations; syntax and limitations must be verified against your **actual server version and JDBC driver**.

| DBMS | Common Key Column Definition | Common Key/Data Retrieval Mechanism |
| --- | --- | --- |
| **PostgreSQL** | `GENERATED ... AS IDENTITY`, older `SERIAL`; or sequence with `nextval` | `INSERT ... RETURNING id, ...`; JDBC `getGeneratedKeys()` via pgJDBC |
| **MySQL / InnoDB** | `AUTO_INCREMENT` | JDBC `getGeneratedKeys()`; `LAST_INSERT_ID()` on the same connection |
| **MariaDB** | `AUTO_INCREMENT`, also supports sequences depending on version | JDBC generated keys; some versions support `INSERT ... RETURNING` |
| **SQL Server** | `IDENTITY(seed, increment)`; also supports `SEQUENCE` | `OUTPUT INSERTED.id, ...`; `SCOPE_IDENTITY()`; JDBC generated keys |
| **Oracle Database** | `GENERATED ... AS IDENTITY` or `SEQUENCE` | `INSERT ... RETURNING id INTO ...` with output binding; JDBC generated keys per driver |
| **SQLite** | `INTEGER PRIMARY KEY` aliased to `rowid`; optional `AUTOINCREMENT` | `INSERT ... RETURNING id` on supported versions; `last_insert_rowid()` on the same connection |
| **H2** | `GENERATED ... AS IDENTITY` or sequence | JDBC generated keys and H2-supported syntax; not fully representative of other DBMSs |

Never treat this table as a guarantee that **every JDBC overload is always supported**. For example, returning key columns from an upsert or multi-row statement may behave differently from a single-row INSERT.

## 3. Most portable starting point: JDBC `getGeneratedKeys()`

JDBC provides an API to request newly generated keys from the driver.

### 3.1. Using `Statement.RETURN_GENERATED_KEYS`

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

static long insertOrder(
        Connection conn, String externalRef, long totalCents
) throws SQLException {

    String sql = """
        INSERT INTO orders (external_ref, total_cents)
        VALUES (?, ?)
        """;

    try (PreparedStatement ps = conn.prepareStatement(
            sql, Statement.RETURN_GENERATED_KEYS)) {

        ps.setString(1, externalRef);
        ps.setLong(2, totalCents);

        int affected = ps.executeUpdate();
        if (affected != 1) {
            throw new SQLException(
                "INSERT did not affect exactly one row"
            );
        }

        try (ResultSet keys = ps.getGeneratedKeys()) {
            if (!keys.next()) {
                throw new SQLException(
                    "Driver did not return a generated key"
                );
            }

            long id = keys.getLong(1);
            if (keys.wasNull()) {
                throw new SQLException(
                    "Generated key is SQL NULL"
                );
            }

            return id;
        }
    }
}
~~~

Key points:

1. `RETURN_GENERATED_KEYS` is passed when **creating the `PreparedStatement`**, not after execution.
2. `getGeneratedKeys()` is called **after `executeUpdate()`**.
3. Returned keys come in a `ResultSet`, so you must call `next()` and close the resource.
4. Column count, column order, and data types **must not be assumed identical across all drivers**.
5. For a new order created by a single INSERT, the application expects one ID; if the driver returns nothing, fail rather than guessing.

This code assumes `orders.id` is DBMS-generated and has a 64-bit integer type compatible with `getLong()`. If the key is a UUID or the DBMS returns another type, read it with the appropriate JDBC type.

### 3.2. Requesting key columns explicitly by name

A more explicit approach supported by many drivers:

~~~java
String sql = """
    INSERT INTO orders (external_ref, total_cents)
    VALUES (?, ?)
    """;

try (PreparedStatement ps = conn.prepareStatement(
        sql, new String[] {"id"})) {

    ps.setString(1, "ORDER-2026-0001");
    ps.setLong(2, 125_000L);

    if (ps.executeUpdate() != 1) {
        throw new SQLException("INSERT failed");
    }

    try (ResultSet keys = ps.getGeneratedKeys()) {
        if (!keys.next()) {
            throw new SQLException("No ID returned");
        }
        long id = keys.getLong(1);
        System.out.println("Generated ID: " + id);
    }
}
~~~

The `prepareStatement(sql, String[] columnNames)` overload specifies **which columns the driver should return**. When supported, it avoids relying on the driver's default choice of columns.

However:

- Not all drivers or statement types support specifying a column list.
- Column names may be subject to DBMS case-folding and quoted-identifier rules.
- Some drivers support `RETURN_GENERATED_KEYS` without supporting the column-name overload in the same way.
- The column list must be defined by **trusted code**; never build column names from arbitrary request input.
- Even when passing `{"id"}`, test the actual `ResultSet` structure to ensure `getLong(1)` yields the expected ID.

### 3.3. Checking driver-advertised support

~~~java
import java.sql.DatabaseMetaData;

DatabaseMetaData meta = conn.getMetaData();
System.out.println(
    "DBMS: " + meta.getDatabaseProductName());
System.out.println(
    "Driver: " + meta.getDriverName());
System.out.println(
    "Supports generated keys: "
        + meta.supportsGetGeneratedKeys());
~~~

`supportsGetGeneratedKeys()` is a **starting point**, not proof that every INSERT variant, batch, upsert, and column type will succeed.

A driver may support generated keys for single-row INSERTs while returning different results for `INSERT ... SELECT` or batches. Always test **your exact SQL and workload**.

## 4. PostgreSQL: IDENTITY, SEQUENCE, and `RETURNING`

PostgreSQL supports modern SQL-standard identity column declarations:

~~~sql
CREATE TABLE orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    external_ref VARCHAR(80) NOT NULL UNIQUE,
    total_cents BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

### 4.1. `GENERATED ALWAYS` vs. `BY DEFAULT`

- `GENERATED ALWAYS AS IDENTITY`: the DBMS normally requires generating the ID itself; supplying an explicit ID requires an allowed override mechanism.
- `GENERATED BY DEFAULT AS IDENTITY`: the DBMS generates a value if the INSERT omits it, while allowing explicit values to be supplied.
- `SERIAL`/`BIGSERIAL` is legacy PostgreSQL syntax that creates a sequence tied to a default expression. They are not standard SQL types and are not strictly identical to identity columns in metadata or management rules.

When an application genuinely needs auto-generated IDs, prefer the appropriate **IDENTITY** mechanism instead of computing `MAX(id) + 1`.

### 4.2. Returning written values immediately with `RETURNING`

~~~sql
INSERT INTO orders (external_ref, total_cents)
VALUES (?, ?)
RETURNING id, created_at;
~~~

`RETURNING` is PostgreSQL syntax for returning values from rows modified by DML. It can return:

- IDs generated by an identity or sequence.
- Default timestamps assigned by the DBMS.
- Values adjusted by default expressions or triggers per DBMS semantics.
- Multiple rows and multiple columns when the DML affects multiple rows.

JDBC example using `PreparedStatement.executeQuery()` for PostgreSQL:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

static long insertPgReturning(
        Connection conn, String externalRef, long totalCents
) throws SQLException {
    String sql = """
        INSERT INTO orders (external_ref, total_cents)
        VALUES (?, ?)
        RETURNING id
        """;

    try (PreparedStatement ps = conn.prepareStatement(sql)) {
        ps.setString(1, externalRef);
        ps.setLong(2, totalCents);

        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                throw new SQLException(
                    "INSERT RETURNING returned no row"
                );
            }

            long id = rs.getLong("id");
            if (rs.wasNull()) {
                throw new SQLException("ID was NULL");
            }
            return id;
        }
    }
}
~~~

**Do not call `executeUpdate()` and assume `RETURNING` will always be readable via `getGeneratedKeys()`**. Once the SQL includes a returning clause, result handling depends on the driver. In PostgreSQL, treating `INSERT ... RETURNING` as a statement returning a `ResultSet` via `executeQuery()` is the clearest pattern.

### 4.3. Explicit sequences

PostgreSQL supports:

~~~sql
CREATE SEQUENCE order_number_seq
    START WITH 1
    INCREMENT BY 1;

SELECT nextval('order_number_seq');
~~~

Or assigning the ID inside the INSERT:

~~~sql
INSERT INTO orders (id, external_ref, total_cents)
VALUES (nextval('order_number_seq'), ?, ?)
RETURNING id;
~~~

**Caution:** If the table already uses an IDENTITY column with an implicit sequence, the snippet above uses a **separate sequence** and therefore requires careful synchronization. Never arbitrarily create an extra sequence to generate IDs for the same column without clarifying defaults and ownership.

`currval('order_number_seq')` returns the latest value **issued by `nextval` in the current session**, failing if the session has not yet called `nextval` on it. `lastval()` refers to whichever sequence was called most recently in the session, which may not be the sequence you intended.

**The reliable way to obtain the key of a newly inserted row is `RETURNING id` or JDBC generated keys**, rather than issuing a separate "get current sequence value" query decoupled from the INSERT.

## 5. MySQL/InnoDB: `AUTO_INCREMENT` and `LAST_INSERT_ID()`

MySQL typically declares:

~~~sql
CREATE TABLE orders (
    id BIGINT NOT NULL AUTO_INCREMENT,
    external_ref VARCHAR(80) NOT NULL,
    total_cents BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL
        DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_orders_external_ref (external_ref)
) ENGINE = InnoDB;
~~~

When an INSERT omits the ID column, InnoDB automatically assigns an ID:

~~~sql
INSERT INTO orders (external_ref, total_cents)
VALUES (?, ?);
~~~

With MySQL Connector/J, applications commonly use `Statement.RETURN_GENERATED_KEYS` or the column-name overload, depending on driver version and statement type.

### 5.1. `LAST_INSERT_ID()` is scoped to the session/connection

MySQL supports:

~~~sql
SELECT LAST_INSERT_ID();
~~~

This value is tied to the **connection/session** that executed the INSERT. Therefore:

- Call it on **the exact same connection that ran the INSERT**—never borrow a new connection from the pool.
- Do not allow shared connection code to run another statement that could alter the value before reading it.
- Never substitute `SELECT MAX(id)`: another transaction may insert a row and produce a higher ID.
- When inserting multiple rows, never infer all keys by taking one value and adding `+1` by default.

Conceptual example:

~~~java
// Must keep the same Connection for both INSERT and SELECT.
try (PreparedStatement ps = conn.prepareStatement(
        "INSERT INTO orders(external_ref, total_cents) "
        + "VALUES (?, ?)")) {

    ps.setString(1, externalRef);
    ps.setLong(2, totalCents);
    ps.executeUpdate();
}

try (PreparedStatement ps = conn.prepareStatement(
        "SELECT LAST_INSERT_ID()");
     ResultSet rs = ps.executeQuery()) {

    if (!rs.next()) {
        throw new SQLException("No LAST_INSERT_ID");
    }

    long id = rs.getLong(1);
}
~~~

This snippet demonstrates session association, not a reason to prefer two round-trips over `getGeneratedKeys()`. Across many statements and drivers, `getGeneratedKeys()` is more convenient and expresses intent more clearly.

### 5.2. Notes on upserts and multi-row INSERTs

MySQL provides `INSERT ... ON DUPLICATE KEY UPDATE`. When both **INSERT** and **UPDATE** paths are possible, generated keys, update counts, and `LAST_INSERT_ID()` semantics must be **tested explicitly** against your target driver and server version.

With multiple rows:

~~~sql
INSERT INTO orders (external_ref, total_cents)
VALUES (?, ?), (?, ?), (?, ?);
~~~

Never assume taking the first ID and incrementing by one yields all generated IDs. Server increment settings, triggers, skipped IDs, concurrent inserts, or allocation differences can break that assumption.

**MariaDB is a distinct product from MySQL** even though they share much syntax. Some MariaDB versions support `INSERT ... RETURNING`; do not blindly port that syntax to MySQL or assume identical features across versions. Verify your exact server and JDBC driver before relying on it.

## 6. SQL Server: `IDENTITY`, `OUTPUT INSERTED`, and `SCOPE_IDENTITY()`

SQL Server example:

~~~sql
CREATE TABLE orders (
    id BIGINT IDENTITY(1, 1) NOT NULL PRIMARY KEY,
    external_ref VARCHAR(80) NOT NULL UNIQUE,
    total_cents BIGINT NOT NULL,
    created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);
~~~

`IDENTITY(1, 1)` specifies the seed and increment. Values can develop **gaps** after rollbacks, server restarts, caching, or concurrent operations.

### 6.1. `OUTPUT INSERTED`

SQL Server supports returning values from rows modified by DML:

~~~sql
INSERT INTO orders (external_ref, total_cents)
OUTPUT INSERTED.id, INSERTED.created_at
VALUES (?, ?);
~~~

The `OUTPUT` clause can return data for multiple rows in a single statement, not just one ID. However:

- SQL Server syntax differs from PostgreSQL `RETURNING`.
- `OUTPUT` without `INTO` has restrictions when the target table has enabled DML triggers; in such cases `OUTPUT ... INTO` or another approach may be needed.
- **Do not rely on the row order of `OUTPUT`** to match input order unless guaranteed by contract.
- `INSERTED` values reflect SQL Server's observation point and semantics; if triggers later modify data, verify actual results.

When using the Microsoft SQL Server JDBC driver, `getGeneratedKeys()` support and how JDBC receives `OUTPUT` must be tested on the actual driver version.

### 6.2. `SCOPE_IDENTITY()` vs. `@@IDENTITY`

SQL Server supports:

~~~sql
SELECT SCOPE_IDENTITY();
~~~

This function returns the last identity generated **in the current scope**, with a numeric type following SQL Server rules. By contrast, `@@IDENTITY` tracks the last identity on the session, **which may come from a trigger** inserting into another table.

Therefore, **avoid `@@IDENTITY` for retrieving the main table's key whenever triggers may exist**. Also avoid `IDENT_CURRENT('orders')` for fetching your own transaction's ID: it is not scoped to your session or scope.

For multiple rows or when multiple columns are needed, `OUTPUT INSERTED...` is clearer. For single-row inserts, JDBC generated keys is a solid option worth testing.

**Important:** `SCOPE_IDENTITY()` must run in the exact right SQL Server scope; placing it in **a separate statement or batch** does not automatically preserve the previous INSERT's scope. Do not assume sharing a `Connection` means every `SCOPE_IDENTITY()` query sees the intended value. Prefer `OUTPUT` or generated keys for clarity.

## 7. Oracle Database: IDENTITY, SEQUENCE, and `RETURNING ... INTO`

Modern Oracle versions support identity columns:

~~~sql
CREATE TABLE orders (
    id NUMBER(19)
        GENERATED BY DEFAULT AS IDENTITY
        PRIMARY KEY,
    external_ref VARCHAR2(80) NOT NULL UNIQUE,
    total_cents NUMBER(19) NOT NULL
);
~~~

Alternatively, use an independent sequence:

~~~sql
CREATE SEQUENCE orders_seq
    START WITH 1
    INCREMENT BY 1;
~~~

Supplying the ID directly during INSERT:

~~~sql
INSERT INTO orders (id, external_ref, total_cents)
VALUES (orders_seq.NEXTVAL, ?, ?);
~~~

Fetching the next value beforehand:

~~~sql
SELECT orders_seq.NEXTVAL FROM dual;
~~~

Reading `NEXTVAL` before the INSERT lets the application know the ID while preparing related records. However, **obtaining an ID does not mean the INSERT succeeded**, and sequences can still leave gaps if the transaction rolls back.

### 7.1. Oracle returning syntax

Oracle uses DML returning syntax:

~~~sql
INSERT INTO orders (external_ref, total_cents)
VALUES (:external_ref, :total_cents)
RETURNING id INTO :out_id;
~~~

The `:external_ref`, `:total_cents`, and `:out_id` placeholders here illustrate **bind variables in Oracle syntax**, not a portable JDBC `PreparedStatement` snippet you can paste verbatim.

To receive `:out_id`, the application must register an **output parameter** or use the returning mechanism supported by the Oracle driver. Depending on driver version and API, you can use `OraclePreparedStatement.registerReturnParameter(...)` or a suitable `CallableStatement`/PLSQL approach.

**Do not assume `PreparedStatement.executeQuery()` with `INSERT ... RETURNING ... INTO` works like PostgreSQL.** Oracle requires its own output-binding mechanism; consult the target driver's documentation and test it directly.

### 7.2. Using `getGeneratedKeys()` with Oracle

The Oracle JDBC driver supports generated keys under specific conditions. However, statement types, column-name overloads, column-name casing, and returned columns can differ from other drivers.

One approach to test:

~~~java
String sql = """
    INSERT INTO orders (external_ref, total_cents)
    VALUES (?, ?)
    """;

try (PreparedStatement ps = conn.prepareStatement(
        sql, new String[] {"ID"})) {
    // Bind inputs, executeUpdate(), getGeneratedKeys().
}
~~~

Match the exact column casing required by Oracle/schema identifier rules. This is an illustrative skeleton only: **verify** that `getGeneratedKeys()` returns the right ID in your real Oracle environment.

For `NUMBER(19)` keys, drivers sometimes return `BigDecimal`. Choose conversions that avoid precision loss or overflow; never use `int` for keys exceeding 32-bit range.

## 8. SQLite: `INTEGER PRIMARY KEY`, `AUTOINCREMENT`, and `RETURNING`

SQLite has unique `rowid` semantics. In a standard rowid table:

~~~sql
CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    external_ref TEXT NOT NULL UNIQUE,
    total_cents INTEGER NOT NULL
);
~~~

An `INTEGER PRIMARY KEY` column (matching SQLite's exact declaration rules) aliases `rowid`. When an INSERT omits the ID, SQLite normally picks an available rowid.

### Is `AUTOINCREMENT` necessary?

SQLite allows:

~~~sql
CREATE TABLE orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    external_ref TEXT NOT NULL UNIQUE,
    total_cents INTEGER NOT NULL
);
~~~

In SQLite, `AUTOINCREMENT` **does not simply mean "enable auto-ID generation."** It alters the rowid selection algorithm to prevent reusing previously deleted rowids according to SQLite rules, incurring extra management overhead.

- `INTEGER PRIMARY KEY` already suffices for most ID-generation needs.
- `AUTOINCREMENT` adds storage and performance overhead; do not add it just out of habit from MySQL.
- It **does not guarantee gapless IDs**.
- `WITHOUT ROWID` tables use a different key mechanism; you cannot assume `last_insert_rowid()` returns keys for them.

### SQLite `RETURNING`

SQLite supports the `RETURNING` clause on many DML statements starting with **SQLite 3.35.0**:

~~~sql
INSERT INTO orders (external_ref, total_cents)
VALUES (?, ?)
RETURNING id;
~~~

When using an SQLite JDBC driver backed by a compatible SQLite version, you can read a `ResultSet` from this statement as supported by the driver. Test whether `executeQuery()` or `execute()` works with your actual driver; never assume all SQLite drivers handle DML returning identically.

### `last_insert_rowid()`

~~~sql
SELECT last_insert_rowid();
~~~

This returns the rowid of the qualifying INSERT on **the current connection**. Never call it over a new connection from a pool. It has subtleties involving triggers, virtual tables, and concurrent work on the same connection; read SQLite's documentation carefully if you rely on it.

**Never use `SELECT MAX(id)`** instead of `last_insert_rowid()`: `MAX` is not scoped to the inserting session and can return another transaction's key.

## 9. Why do `SEQUENCE` and `IDENTITY` frequently have gaps?

Many business bugs stem from the assumption:

> "If order 10 exists, the next order must be 11."

This assumption is false in typical sequence/identity-based systems.

### Example: sequences do not roll back

PostgreSQL:

~~~sql
BEGIN;

SELECT nextval('order_number_seq'); -- Suppose this returns 101.

ROLLBACK;

SELECT nextval('order_number_seq'); -- May return 102.
~~~

Issued sequence values **are generally not reclaimed** when a transaction rolls back. Similarly, identity/auto-increment columns can leave gaps due to:

- Rolled-back transactions or failed INSERTs after an ID was allocated.
- Values discarded by constraints or triggers.
- Partially lost sequence/identity caches upon server restart or failover.
- Concurrent sessions allocating IDs.
- Increments other than 1 or allocation configuration.
- Deleting rows whose IDs were already issued.

**Consequence:** Generated IDs are **identifying keys**, not gapless business counters or sequence numbers confirming completion.

### Commit order cannot be inferred from IDs

Two transactions:

~~~text
Tx A: assigned id=100, not yet committed.
Tx B: assigned id=101, commits first.
Tx A: commits later, or rolls back.
~~~

Even though 100 is less than 101, you cannot conclude A committed before B. If business logic requires completion order, design an explicit event or ordering model.

### When the business demands continuous invoice numbers

Legal invoice or document numbers may have regulatory rules **distinct from technical primary keys**. Do not try to force standard sequences to promise "no gaps"; build a dedicated numbering mechanism with transactions, locking, and cancellation policies that satisfy regulations.

## 10. `getGeneratedKeys()` vs. returning/output syntax

| Perspective | JDBC Generated Keys | Returning/Output SQL Syntax |
| --- | --- | --- |
| Programming interface | `prepareStatement(..., RETURN_GENERATED_KEYS)` or column names; `getGeneratedKeys()` | SQL with `RETURNING`/`OUTPUT`/`RETURNING INTO` |
| Scope | Driver decides which keys can be returned | Can return any number of columns supported by the DBMS |
| Portability | Standard JDBC API; support varies by driver | Dialect-specific SQL |
| Needing server-default timestamps | May require requesting extra columns, not always portable | Easy to express in DBMSs with `RETURNING id, created_at` |
| Multi-row | Must test key count and ordering | Usually expresses multiple rows clearly, with own limits/ordering rules |
| Trigger impact | Behavior determined by driver/DBMS | DBMS-specific observation timing and restrictions |
| How to read | `getGeneratedKeys()` returns a `ResultSet` | `executeQuery()`/`execute()` or output parameters depending on DBMS |

**API selection strategy:**

1. If you only need **one ID** and the driver supports it, try `getGeneratedKeys()` first.
2. If you need **multiple columns from the written row**, consider dialect-specific returning/output SQL.
3. If you need the ID **before INSERT**, use an explicit sequence where supported or application-generated keys.
4. If supporting multiple DBMSs, encapsulate differences in a dedicated adapter/repository layer—**never scatter vendor-specific SQL across services**.

## 11. Inserting a parent record and using its generated key for a child record

Business example: create `orders`, then create an `order_items` row referencing the newly generated order ID.

~~~sql
-- Logical structure example; exact DDL varies by DBMS.
CREATE TABLE order_items (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    product_code VARCHAR(80) NOT NULL,
    quantity INT NOT NULL
);
~~~

When the DBMS auto-generates `orders.id`, the proper flow is:

~~~mermaid
flowchart TD
    A["Acquire one Connection from DataSource"] --> B["autoCommit=false"]
    B --> C["INSERT orders"]
    C --> D["Read generated id on the same Connection"]
    D --> E["INSERT order_items with received order_id"]
    E --> F{"All statements succeeded?"}
    F -- "Yes" --> G["COMMIT"]
    F -- "No" --> H["ROLLBACK"]
    G --> I["Return ID after commit succeeds"]
    H --> J["Report error; do not publish order"]
~~~

Example JDBC code:

~~~java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class OrderService {
    private final DataSource dataSource;

    public OrderService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long createOrderWithItem(
            String externalRef, long totalCents,
            String productCode, int quantity
    ) throws SQLException {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }

        try (Connection conn = dataSource.getConnection()) {
            conn.setAutoCommit(false);

            try {
                long orderId =
                    insertOrder(conn, externalRef, totalCents);

                String itemSql = """
                    INSERT INTO order_items (
                        order_id, product_code, quantity
                    ) VALUES (?, ?, ?)
                    """;

                try (PreparedStatement ps =
                         conn.prepareStatement(itemSql)) {
                    ps.setLong(1, orderId);
                    ps.setString(2, productCode);
                    ps.setInt(3, quantity);

                    if (ps.executeUpdate() != 1) {
                        throw new SQLException(
                            "Failed to insert order item"
                        );
                    }
                }

                conn.commit();
                return orderId;

            } catch (SQLException | RuntimeException failure) {
                try {
                    conn.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }

    private static long insertOrder(
            Connection conn, String ref, long cents
    ) throws SQLException {
        String sql = """
            INSERT INTO orders (external_ref, total_cents)
            VALUES (?, ?)
            """;

        try (PreparedStatement ps = conn.prepareStatement(
                sql, new String[] {"id"})) {
            ps.setString(1, ref);
            ps.setLong(2, cents);

            if (ps.executeUpdate() != 1) {
                throw new SQLException(
                    "INSERT orders failed"
                );
            }

            try (var rs = ps.getGeneratedKeys()) {
                if (!rs.next()) {
                    throw new SQLException(
                        "Unable to retrieve order ID"
                    );
                }

                long id = rs.getLong(1);
                if (rs.wasNull()) {
                    throw new SQLException("Order ID is NULL");
                }
                return id;
            }
        }
    }
}
~~~

**Code scope:** this example assumes both `orders` and `order_items` have matching keys/constraints in the target schema, and `order_items.id` is also auto-generated by the target DBMS (or handled by the schema), since the item INSERT omits `id`.

In production code, add the foreign key `order_items.order_id → orders.id`, input limits, unique/idempotency keys, and proper `autoCommit`/rollback/connection pool management.

**Key reminders:**

- Retrieve the ID and insert the child item within **the same transaction and connection**.
- Read `getGeneratedKeys()` immediately after the order INSERT, before closing the statement.
- Having the ID in Java **does not mean the transaction has committed**.
- Publish success only after `commit()` completes.
- If `commit()` throws `SQLException` due to a lost connection, **you do not always know whether the server committed or not**. Do not retry blindly.

### Do not mix key retrieval with conflicting transaction management

If an application uses Spring `@Transactional`, repositories must use the connection managed by the transaction manager (e.g., via `JdbcTemplate` or `DataSourceUtils`). Borrowing a fresh connection directly from `DataSource` inside a transactional service can place parent and child INSERTs in separate transactions.

## 12. Multi-row inserts and JDBC batches: do not "zip" keys by position

Scenario:

~~~java
try (PreparedStatement ps = conn.prepareStatement(
        """
        INSERT INTO orders (external_ref, total_cents)
        VALUES (?, ?)
        """,
        Statement.RETURN_GENERATED_KEYS)) {

    for (OrderInput order : ordersToCreate) {
        ps.setString(1, order.externalRef());
        ps.setLong(2, order.totalCents());
        ps.addBatch();
    }

    int[] counts = ps.executeBatch();
    // Never assume getGeneratedKeys returns exactly N rows
    // matching addBatch order 1-to-1 across every driver.
}
~~~

`OrderInput` and `ordersToCreate` are illustrative domain types. This code highlights **the risk point**, not a complete batch-processing function.

What varies across drivers and DBMSs:

- `getGeneratedKeys()` may return one, multiple, or incomplete keys for a given batch.
- When a driver rewrites a batch into a multi-row INSERT, result structure and ordering can change.
- `executeBatch()` returns update counts; `Statement.SUCCESS_NO_INFO` means success with an unknown row count, and `EXECUTE_FAILED` may appear in some modes.
- If an item fails, the driver may stop or continue executing parts of the batch; `BatchUpdateException.getUpdateCounts()` does not mean earlier commands were committed.
- Triggers, upserts, or default expressions can affect which values you actually receive.

**Never write `generatedIds[i]` matching `inputs[i]` without an explicit driver guarantee and real tests.**

### 12.1. A more reliable mapping technique: correlation keys

If every input has a unique `external_ref` (client reference), PostgreSQL can return both it and the ID:

~~~sql
INSERT INTO orders (external_ref, total_cents)
VALUES (?, ?), (?, ?), (?, ?)
RETURNING external_ref, id;
~~~

Java builds a map keyed by `external_ref`, **independent of returned row order**:

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, Long> idsByRef = new HashMap<>();

try (PreparedStatement ps = conn.prepareStatement(sql)) {
    // Bind parameters for every input.
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            String ref = rs.getString("external_ref");
            long id = rs.getLong("id");

            if (idsByRef.putIfAbsent(ref, id) != null) {
                throw new SQLException(
                    "Duplicate external_ref in results"
                );
            }
        }
    }
}

// Then match all input keys against idsByRef.
~~~

This is a **structural pattern**: you must define `sql` and perform actual parameter binding. Inputs must have unique `external_ref` values; PostgreSQL `RETURNING` outputs only rows actually modified according to the SQL. With `ON CONFLICT DO NOTHING`, skipped inputs may **produce no returned row**.

### 12.2. When you cannot rely on batch generated keys

Options include:

1. Insert row by row within a single transaction and read the key after each statement. Trades extra round-trips for straightforward exact mapping.
2. Use SQL returning/output **returning a correlation key** where supported by the DBMS.
3. Generate IDs in the application or preallocate from a sequence before batching, then bind IDs explicitly per row (when architecture and DBMS allow).
4. Load into a staging table with correlation keys, then merge into the main table using a DBMS-appropriate mechanism.

Choose based on **required reliability and benchmarks**, not merely fewest SQL statements.

## 13. `INSERT ... RETURNING` does not solve every upsert case on its own

Some DBMSs support INSERTs with an update branch on conflict:

~~~sql
-- PostgreSQL:
INSERT INTO orders (external_ref, total_cents)
VALUES (?, ?)
ON CONFLICT (external_ref)
DO UPDATE SET total_cents = EXCLUDED.total_cents
RETURNING id, external_ref;
~~~

The returned row may carry the **ID of an existing updated record**, not a newly generated ID. Therefore:

- Never assume a returned ID means "a new record was created."
- `ON CONFLICT DO NOTHING RETURNING ...` can return **zero rows** on conflict.
- If the business needs to distinguish CREATED vs. UPDATED, define a verifiable rule, status column, or syntax supported by the target DBMS.
- With MySQL `ON DUPLICATE KEY UPDATE`, update counts and identity semantics must be tested separately; do not copy PostgreSQL assumptions.
- Never catch a unique constraint violation to retry an INSERT endlessly without checking whether a prior request already created the record.

When using upserts in multi-tenant systems, unique keys and predicates must ensure **one tenant cannot overwrite another tenant's data**. A generated ID is a technical value, not an authorization control.

## 14. Transaction failures, rollbacks, and ambiguous commit outcomes

Suppose code does:

1. INSERT order, receiving generated ID 501.
2. INSERT item successfully.
3. Call `commit()`.
4. Lose the connection and receive an `SQLException`.

Two critical possibilities exist:

- The DBMS did not commit, and the transaction rolled back.
- The DBMS **did commit**, yet the commit acknowledgment never reached Java.

From a network exception thrown by `commit()` alone, the application **cannot always tell** which happened.

Retrying without idempotency can create **two orders** with two different generated IDs.

### Using an idempotency key / external reference

In our example, the column:

~~~sql
external_ref VARCHAR(80) NOT NULL UNIQUE
~~~

holds a server-verified request identifier. When a write encounters an ambiguous commit outcome:

1. Do not treat the exception as proof that rollback occurred.
2. Use a **fresh, healthy connection** to query by `external_ref` (and tenant if applicable).
3. If the record exists with the expected data and postconditions, respond according to your designed policy.
4. If it does not exist, evaluate whether it is safe to retry in a new transaction.
5. If state remains uncertain or external side effects occurred, route it to reconciliation.

**Never rely on `getGeneratedKeys()` to confirm a commit.** An ID can be issued to a transaction that ultimately rolls back. Likewise, sequence gaps do not prove an order was deleted or lost.

## 15. How does `DatabaseMetaData` help when supporting multiple DBMSs?

`DatabaseMetaData` exposes general details about the DBMS, driver, and JDBC capabilities:

~~~java
import java.sql.DatabaseMetaData;

DatabaseMetaData meta = conn.getMetaData();

System.out.println("Product: "
    + meta.getDatabaseProductName());
System.out.println("Version: "
    + meta.getDatabaseProductVersion());
System.out.println("Driver: "
    + meta.getDriverName());
System.out.println("Driver version: "
    + meta.getDriverVersion());
System.out.println("getGeneratedKeys: "
    + meta.supportsGetGeneratedKeys());
~~~

However, metadata provides no universal API like:

~~~text
giveMePortableReturningClauseForAllDatabases()
~~~

Differences in `RETURNING`, `OUTPUT INSERTED`, `RETURNING INTO`, sequences, and column types still require **dialects/adapters** and integration tests.

### Avoid string-matching the DBMS everywhere

A more maintainable design introduces a small abstraction:

~~~java
interface OrderInsertStrategy {
    long insertOrder(
        java.sql.Connection conn,
        String externalRef,
        long totalCents
    ) throws java.sql.SQLException;
}
~~~

Implementations could include:

- `JdbcGeneratedKeysOrderInsertStrategy` using `getGeneratedKeys()` where proven.
- `PostgresReturningOrderInsertStrategy` using `INSERT ... RETURNING id`.
- `SqlServerOutputOrderInsertStrategy` using `OUTPUT INSERTED.id`.
- `OracleReturningOrderInsertStrategy` using the mechanism supported by the Oracle driver.

Select the implementation via **validated deployment configuration** and an integration test suite rather than guessing from driver names on every request. Do not build a complex SQL dialect framework if your product targets only one DBMS.

## 16. Multi-driver test scenarios for generated keys

To state confidently that code works on PostgreSQL, MySQL, SQL Server, or Oracle, run tests **against every real DBMS you claim to support**. An embedded DB like H2 can exercise APIs, but it does not replace the sequence mechanisms and drivers of target DBMSs.

### Minimum test matrix

| Test Case | Postconditions to Verify |
| --- | --- |
| Single-row INSERT | Correct ID received; row exists with expected `external_ref` |
| Two INSERTs | Two distinct IDs; do not assert consecutive IDs |
| INSERT in transaction then rollback | Row does not exist after rollback; do not assert gapless IDs |
| INSERT parent then child row | Foreign key references the right parent row upon commit |
| Unique constraint failure | Error is not treated as a valid ID; transaction is cleaned up |
| Generated key with explicit column names | Driver returns expected column/type; fallback/error handled if unsupported |
| Multi-row INSERT | Row/key counts and mapping verified independently of order |
| JDBC batch | Update counts, keys, rollback after failure, and driver rewrite |
| Triggers | Did a trigger-inserted audit row hijack the returned ID? |
| Upsert | Distinguish created vs. updated; verify which row's ID returned |
| Connection pool | Session-scoped functions never run on a different connection |
| Crash/commit failure | Idempotency key, reconciliation, and safe retry |
| Unicode and key types | No truncation or overflow when converting `NUMBER`/`BIGINT`/UUID |

### Single-row contract test example

This JUnit 5 code assumes the `orders` test table has been created with the **target DBMS's DDL** and has a unique `external_ref`:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.util.UUID;

class GeneratedKeyContractTest {
    private final DataSource dataSource;

    GeneratedKeyContractTest(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @Test
    void generatedKeyReferencesExactlyInsertedRow()
            throws Exception {

        String ref = "test-" + UUID.randomUUID();

        try (Connection conn = dataSource.getConnection()) {
            conn.setAutoCommit(false);

            try {
                long id = insertOrder(conn, ref, 500L);

                try (PreparedStatement ps =
                         conn.prepareStatement(
                    """
                    SELECT external_ref, total_cents
                    FROM orders
                    WHERE id = ?
                    """)) {

                    ps.setLong(1, id);

                    try (ResultSet rs = ps.executeQuery()) {
                        assertTrue(rs.next());
                        assertEquals(ref,
                            rs.getString("external_ref"));
                        assertEquals(500L,
                            rs.getLong("total_cents"));
                        assertFalse(rs.next());
                    }
                }
            } finally {
                conn.rollback(); // Clean up test fixture.
            }
        }
    }
}
~~~

In this snippet, `insertOrder(conn, ...)` is the JDBC helper introduced in Section 3, which can live in a utility class imported by the test. Since the test constructor takes a `DataSource`, it must be wired/injected by the test framework; it is **not a fully wired standalone JUnit file**.

**Why `rollback()` in the test?** So the test does not leave fixture rows behind when it finishes. It **does not cause the ID to be reused**. Never assert that the next INSERT receives an adjacent ID, because sequences and identities may advance permanently.

### Additional things to observe

1. Use `DatabaseMetaData.supportsGetGeneratedKeys()` to record driver capabilities, while still running real execution tests.
2. If the driver throws `SQLFeatureNotSupportedException` for the column-name overload, record it and switch to a verified strategy.
3. Inspect `ResultSetMetaData` of `getGeneratedKeys()` whenever results differ from expectations; do not guess that all drivers return the same column names.
4. When using DML `RETURNING`/`OUTPUT`, test with **the exact production SQL**, not a substitute syntax on H2.
5. For batches and triggers, validate results against **`external_ref`** or a correlation key, not just the count of returned keys.
6. Test both rollback paths and ambiguous commit outcomes using controlled failure injection in test environments.
7. Run with DBMS roles/versions matching production, not solely with superusers or different schemas.

## 17. Performance and trade-offs when choosing an approach

Several approaches can return valid IDs at different costs:

| Approach | Advantage | Trade-off |
| --- | --- | --- |
| `getGeneratedKeys()` for single-row INSERT | Common JDBC API, usually simple | Driver support and metadata differ |
| PostgreSQL `RETURNING` | Returns multiple columns in the same DML | Tied to PostgreSQL dialect |
| MySQL `LAST_INSERT_ID()` | Useful session-scoped function when needed | Usually costs an extra round-trip; error-prone if connections change |
| SQL Server `OUTPUT INSERTED` | Can return multiple columns/rows | Must consider trigger restrictions and result-set semantics |
| Oracle `RETURNING INTO` | Retrieves output directly from DML | Requires driver-specific output binding |
| Sequence preallocation | Know IDs before INSERT; helps link batches | Extra allocation step; may create gaps |
| Application-generated UUID | No DB round-trip to mint keys | Must design index/storage/ordering/format and distribution |

### Do not optimize based on false assumptions

For instance, assuming "a 500-row batch always returns generated keys in input order" may save round-trips, yet if wrong it silently corrupts data relationships. Benchmark only after establishing **accurate mapping tests**.

When high-throughput inserts are required, consider:

- Multi-row INSERT with returning plus correlation keys.
- Staging tables and chunked data ingestion.
- Controlled sequence allocation on supported DBMSs.
- Batching with transactions and a verified key-retrieval strategy.
- Application-assigned IDs when cross-DBMS requirements fit well.

Never sacrifice transactional integrity just to keep IDs looking sequential; sequence gaps and commit-order discrepancies are normal properties to accept or isolate from technical keys.

## 18. Common misconceptions

| Misconception | Why Is It Wrong? | Proper Practice |
| --- | --- | --- |
| JDBC has `RETURN_GENERATED_KEYS`, so all drivers return the same format | Shared API, different driver implementations | Test driver and overloads |
| `getGeneratedKeys()` returning an ID means the transaction committed | IDs can be issued before commit | Publish success only after transaction completion |
| `SELECT MAX(id)` finds the newly inserted ID | Concurrent transactions can insert higher IDs | Use `getGeneratedKeys()`/`RETURNING`/session APIs |
| `LAST_INSERT_ID()` works on a newly borrowed connection | It is session-specific | Use the same connection as the INSERT |
| `@@IDENTITY` is always the main SQL Server table's ID | Triggers can overwrite it with another identity | Use `OUTPUT INSERTED` or properly scoped mechanisms |
| `SCOPE_IDENTITY()` works in any SQL statement on the connection | Scope has strict boundaries | Prefer `OUTPUT` or generated keys |
| Oracle `RETURNING INTO` works like PostgreSQL `RETURNING` | Oracle requires dedicated output binding | Follow Oracle driver rules |
| SQLite requires `AUTOINCREMENT` to generate IDs | `INTEGER PRIMARY KEY` usually suffices | Use `AUTOINCREMENT` only when its semantics are needed |
| Rolling back a sequence returns the issued number | Sequences are typically non-transactional | Accept gaps |
| IDs increase strictly in commit order | Transactions can commit out of ID-allocation order | Never use IDs as a commit timestamp |
| Batch keys always match `addBatch()` order | Drivers may rewrite or return keys in different order | Use correlation keys or single-row INSERTs |
| `SUCCESS_NO_INFO` means failure | It indicates success without a specific row count | Handle per batch contract |
| An upsert returning a key means a new row was created | It may be an existing updated row | Distinguish created vs. updated explicitly |
| One H2 test suffices for PostgreSQL/Oracle | Engines, drivers, and dialects differ | Test on target DBMSs |
| Unpredictable IDs act as authorization | Users can still access rows across tenants | Enforce scope/authorization in SQL |
| Retrying an INSERT after a commit error is always safe | The commit might have succeeded | Use idempotency keys and reconcile |

## 19. Self-check scenarios

**Scenario A.** A PostgreSQL `INSERT` calls `getGeneratedKeys()` and gets `id=2001`; immediately afterward the transaction rolls back. Can we assume order `2001` exists or that the sequence will reissue `2001` next?

**Answer:** No. The ID was allocated, yet the row does not exist after rollback. Sequences generally do not roll back issued values; the next call can return a different ID.

**Scenario B.** Two concurrent requests insert orders. Request A calls `SELECT MAX(id)` to discover its new ID. Is this correct?

**Answer:** No. `MAX(id)` can return another request's key. Use generated keys, returning clauses, or session-scoped APIs.

**Scenario C.** MySQL `LAST_INSERT_ID()` runs on a new connection borrowed from the pool. Will it reliably return the previous INSERT's ID?

**Answer:** There is no guarantee. The function is scoped to the current session, so you must use the exact connection that ran the INSERT.

**Scenario D.** A SQL Server table has a trigger inserting into an audit table that also uses `IDENTITY`. Should you read `@@IDENTITY` to get the order's ID?

**Answer:** No. It may return the ID generated by the trigger. Prefer `OUTPUT INSERTED.id` or tested generated-key retrieval.

**Scenario E.** Oracle uses `RETURNING id INTO :id`. Can you paste that SQL into `PreparedStatement.executeQuery()` and read a `ResultSet` like PostgreSQL?

**Answer:** Never assume so. Oracle uses JDBC driver-specific output binding; register and read output parameters per Oracle documentation.

**Scenario F.** SQLite `id INTEGER PRIMARY KEY` omits `AUTOINCREMENT`. Can SQLite still auto-generate the rowid when INSERT omits the ID?

**Answer:** Yes, for standard rowid tables with the proper column declaration. `AUTOINCREMENT` changes ID-reuse semantics and adds overhead; it is not required for basic ID generation.

**Scenario G.** `getGeneratedKeys()` for a JDBC batch returns 10 IDs for 10 inputs. Can you immediately zip them by array index?

**Answer:** Only if your target driver, SQL form, and version **guarantee and have been tested for it**. Otherwise, use correlation keys or row-by-row inserts for reliable mapping.

**Scenario H.** PostgreSQL `INSERT ... ON CONFLICT DO NOTHING RETURNING id` returns no rows. Does that mean the driver is broken?

**Answer:** No. The INSERT may have been skipped due to a conflict; `RETURNING` outputs only rows actually modified under the SQL semantics.

**Scenario I.** You need an order's ID to insert items and commit both together. Should you open a separate connection to insert the items?

**Answer:** No. Use **the same connection and transaction** so order and items commit or roll back atomically.

**Scenario J.** `commit()` throws a network error, but earlier the application received a generated ID. Should you immediately recreate the order with a new `external_ref`?

**Answer:** No. It is unknown whether the DBMS committed. Use a stable `external_ref`/idempotency key and reconcile on a fresh connection before retrying.

**Scenario K.** A table's sequence has an increment greater than 1. Can you predict all IDs after a multi-row INSERT by adding 1 repeatedly?

**Answer:** No. Increments and allocation depend on configuration; concurrent sessions, caching, and drivers also introduce differences.

**Scenario L.** An application must support PostgreSQL, SQL Server, and Oracle, each with different syntax. What code organization is easiest to maintain?

**Answer:** Place DBMS-specific behavior inside per-DBMS adapters/strategies, standardize the business contract, and run integration tests on every supported engine/driver; never scatter dialect SQL strings throughout controllers.

## Key takeaways

- **JDBC `getGeneratedKeys()` is a common API**, yet it does not guarantee every DBMS/driver returns the same structure, column names, or batch key counts.
- **IDENTITY/AUTO_INCREMENT and SEQUENCE differ** in configuration, retrieval, explicit inserts, and transactional behavior.
- **PostgreSQL uses `RETURNING`; SQL Server uses `OUTPUT INSERTED`; Oracle uses `RETURNING ... INTO`; modern SQLite also supports `RETURNING`; MySQL commonly uses `getGeneratedKeys()`/`LAST_INSERT_ID()`.** Never copy syntax blindly across DBMSs.
- **Never use `MAX(id)` to guess a newly inserted ID**, never call session-scoped functions on a different connection, and never treat a generated key as proof of commit.
- **Sequences and identities commonly have gaps** due to rollbacks, errors, concurrency, and caching; IDs do not reflect commit order or provide gapless business numbering.
- **For multi-row inserts and batches, map keys according to driver guarantees** or use a correlation key; never assume `getGeneratedKeys()` order matches input order.
- **Keep parent/child inserts in the same transaction**, use idempotency keys, reconcile after ambiguous commit failures, and test against every real DBMS and driver.
