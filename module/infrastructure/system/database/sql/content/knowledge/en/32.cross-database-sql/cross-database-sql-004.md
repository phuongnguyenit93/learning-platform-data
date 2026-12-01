# Identity, Sequences, and Retrieving Newly Generated IDs

In applications, many tables require a primary key to identify each row: `user_id`, `order_id`, `invoice_id`, `payment_id`, or `event_id`. Instead of requiring the application to find an unused number and send it in every `INSERT`, databases usually provide **auto-generation mechanisms** such as identity columns, auto-increment, or sequences.

After inserting a row, the application frequently needs the newly generated ID immediately in order to:
- Write child rows with a foreign key referencing the parent row.
- Return the ID in an API response.
- Write audit/event records or construct a detail URL.
- Link subsequent operations within the same transaction.
- Map the results of a batch insert.

The problem looks simple, yet carries a crucial requirement: **the ID must belong to the exact row that the application's INSERT operation just created**, even when many concurrent requests insert data, triggers perform additional inserts, or a connection pool swaps connections. Approaches like `SELECT MAX(id)` or reading the "largest ID in the table" fail to satisfy that requirement.

> **Principle:** Let the database generate the ID, and retrieve it directly from the `INSERT` operation via `RETURNING`, `OUTPUT`, `getGeneratedKeys()`, or a DBMS-defined session/statement API. Never guess the ID by reading the maximum value in a table, and never assume IDs are contiguous or gapless.

This lesson belongs to **Database SQL → Cross-Database SQL**. It compares PostgreSQL, MySQL, SQL Server, Oracle, and SQLite; distinguishes identity columns from standalone sequences; explains session/connection scope, triggers, transactions, rollbacks, caching, multi-row inserts, JDBC, batching, migrations, and includes practice exercises.

## 1. Why Do Tables Need Auto-Generated Identifiers?

Consider a simple table:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL
);
```

Here the application must supply `customer_id` on every `INSERT`. If two concurrent requests read the next number and use it simultaneously, they collide. Using `MAX(customer_id) + 1` introduces both a race condition and a scan/index-lookup cost.

Database-managed generation lets multiple sessions request values concurrently without coordinating through a manual `SELECT` followed by `INSERT`.

### 1.1. Surrogate Keys and Natural Keys

- **Natural key:** an attribute with inherent business meaning, such as an ISBN, country code, external invoice number, or email if business rules guarantee uniqueness.
- **Surrogate key:** a technical identifier generated solely to identify a row, such as `customer_id BIGINT`.

Surrogate keys typically have these traits:
- No business meaning.
- Stable even when email, name, or address changes.
- Compact and convenient as foreign keys.
- Enforced by the database via `PRIMARY KEY` or `UNIQUE`.

Do not turn auto-generated IDs into business-facing numbers like customer-visible invoice numbers if regulations require sequences with no gaps, no duplicates, prefixes, annual resets, or custom auditing. Those requirements need dedicated numbering designs and cannot rely blindly on identity/sequence columns.

### 1.2. An ID Is Not a Row Sequence Number

An auto-generated ID is not:
- The current row count in the table.
- The number of committed records.
- The chronological order of row commits.
- A gapless counter.
- A secret or proof that a user is authorized to access a record.

A row with ID 500 can commit after a row with ID 501 if two transactions acquire numbers in different order. An ID can also be wasted when a transaction rolls back. Therefore, **never use IDs as proof of commit order or record counts**.

## 2. How Do Identity Columns and Sequences Differ?

These two concepts are related but not identical.

### 2.1. Identity Column

An identity column is a column for which the database automatically supplies a value on `INSERT` when the application does not explicitly provide one. Syntax and rules depend on the DBMS.

Conceptual syntax:

```sql
customer_id GENERATED ... AS IDENTITY
```

The application generally does not call a sequence directly; it simply inserts the business columns and reads back the generated ID.

### 2.2. Sequence

A sequence is a number-generating object independent of any single column. Multiple tables or operations can use a sequence by design, though it is normally best to dedicate one sequence to an appropriate identifier domain.

A sequence can be invoked directly to obtain a value prior to `INSERT`, used in a `DEFAULT` clause, or used across multiple operations. Sequences have their own lifecycle, permissions, caching, and rules.

### 2.3. High-Level Comparison

| Criterion | Identity Column | Sequence |
| --- | --- | --- |
| Purpose | Generates values for one column | Independent number generator |
| Table binding | Bound directly to a column | Can be referenced by multiple objects |
| Fetch before INSERT | Depends on DBMS/mechanism | Usually supports calling `NEXT VALUE` |
| Flexibility | Simpler, fewer configuration knobs | Higher: start, increment, min/max, cycle, cache |
| Shared across columns/tables | Typically one mechanism per column | Can share a sequence |
| Retrieve ID after INSERT | `RETURNING`/`OUTPUT`/driver API | Can use `RETURNING` or sequence session API |
| Gaps | Possible | Possible |
| Strict continuity | Not guaranteed | Not guaranteed |

In several DBMSs, an identity column is implemented under the hood using a sequence. That does not make all syntax or behavior between identity columns and standalone sequences identical.

## 3. PostgreSQL: GENERATED AS IDENTITY

PostgreSQL supports identity columns via `GENERATED ALWAYS AS IDENTITY` and `GENERATED BY DEFAULT AS IDENTITY`.

```sql
CREATE TEMP TABLE demo_pg_customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL
);
```

Inserting without specifying the ID:

```sql
INSERT INTO demo_pg_customers (email, display_name)
VALUES ('an@example.com', 'An');
```

The database supplies `customer_id` automatically.

### 3.1. GENERATED ALWAYS vs. GENERATED BY DEFAULT

**ALWAYS:**

```sql
CREATE TABLE demo_pg_always (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name TEXT NOT NULL
);
```

Normally, the application is disallowed from supplying an explicit `id` value in `INSERT`. If explicit IDs must be loaded during migration or import, PostgreSQL provides `OVERRIDING SYSTEM VALUE`:

```sql
INSERT INTO demo_pg_always (id, name)
OVERRIDING SYSTEM VALUE
VALUES (1000, 'Imported row');
```

**BY DEFAULT:**

```sql
CREATE TABLE demo_pg_default (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    name TEXT NOT NULL
);
```

If `INSERT` omits the ID, the database generates it. If the application provides an ID, the explicit value is used under `BY DEFAULT` identity rules.

This distinction helps when choosing a policy:
- `ALWAYS`: preferred so the database strictly controls ID assignment.
- `BY DEFAULT`: makes importing or seeding data with explicit IDs easier.

### 3.2. Retrieving the ID with RETURNING

This is usually the clearest approach in PostgreSQL:

```sql
INSERT INTO demo_pg_customers (email, display_name)
VALUES ('binh@example.com', 'Bình')
RETURNING customer_id;
```

The database returns the ID of the **exact row inserted by that statement**. There is no need for a follow-up `SELECT MAX(customer_id)`.

Additional columns can also be returned:

```sql
INSERT INTO demo_pg_customers (email, display_name)
VALUES ('chi@example.com', 'Chi')
RETURNING customer_id, email, display_name;
```

This is convenient when an API needs to return the newly created DTO.

### 3.3. Multi-Row RETURNING

PostgreSQL supports returning results for multi-row inserts:

```sql
INSERT INTO demo_pg_customers (email, display_name)
VALUES
    ('dung@example.com', 'Dũng'),
    ('ha@example.com', 'Hà'),
    ('linh@example.com', 'Linh')
RETURNING customer_id, email;
```

Each successfully inserted row is returned with the specified columns. If you need to correlate IDs back to inputs, return a unique business key as well (such as `email` here, which is `UNIQUE`) for unambiguous mapping. Never rely solely on assuming sequential ID order.

### 3.4. RETURNING in JDBC

You can use SQL `RETURNING` and read the `ResultSet`:

```java
String sql = """
    INSERT INTO demo_pg_customers (email, display_name)
    VALUES (?, ?)
    RETURNING customer_id
    """;

try (PreparedStatement ps = conn.prepareStatement(sql)) {
    ps.setString(1, email);
    ps.setString(2, displayName);

    try (ResultSet rs = ps.executeQuery()) {
        if (!rs.next()) {
            throw new SQLException("INSERT did not return customer_id");
        }
        long customerId = rs.getLong("customer_id");
    }
}
```

This example is PostgreSQL-specific because the SQL uses `RETURNING`. Drivers or frameworks may offer other patterns or support `getGeneratedKeys()`. Choose one consistent API rather than calling both `RETURNING` and a second ID lookup query.

### 3.5. BY DEFAULT and ALWAYS During Imports

When importing rows with existing IDs:
- With `BY DEFAULT`, explicit IDs can be supplied directly.
- With `ALWAYS`, use `OVERRIDING SYSTEM VALUE` if business rules and privileges allow.

After importing explicit IDs, always check the state of the sequence/identity generator. The database does not automatically advance the sequence past the highest imported ID in all cases. If the sequence continues issuing already-existing IDs, subsequent inserts will hit primary-key violations.

Synchronizing the generator must target the actual sequence attached to the column per PostgreSQL rules; do not assume every identity column follows a fixed hardcoded sequence name.

## 4. PostgreSQL Sequences: NEXTVAL, CURRVAL, and LASTVAL

Creating a standalone sequence:

```sql
CREATE SEQUENCE demo_customer_seq
    START WITH 1000
    INCREMENT BY 1
    MINVALUE 1
    NO MAXVALUE
    CACHE 20;
```

Obtaining a new value:

```sql
SELECT nextval('demo_customer_seq');
```

`nextval` issues a new value to the calling session. Each successful call advances the sequence by its increment.

Using a sequence as a column default:

```sql
CREATE TEMP TABLE demo_pg_sequence_customers (
    customer_id BIGINT PRIMARY KEY
        DEFAULT nextval('demo_customer_seq'),
    email TEXT NOT NULL
);
```

Insert:

```sql
INSERT INTO demo_pg_sequence_customers (email)
VALUES ('sequence@example.com')
RETURNING customer_id;
```

### 4.1. NEXTVAL

`nextval(sequence_name)` requests a new number from the sequence. Concurrent sessions can call it without locking a counter row in a business table. Values issued are unique per sequence under normal configuration, though that alone does not guarantee `INSERT` success if an app explicitly inserts duplicate IDs or misconfigures the sequence.

### 4.2. CURRVAL

`currval(sequence_name)` returns the most recent value obtained by the **current session** from `nextval` on that sequence:

```sql
SELECT nextval('demo_customer_seq');
SELECT currval('demo_customer_seq');
```

`currval` is only valid after the current session has called `nextval` on that sequence. If the session has not called it yet, PostgreSQL raises an error.

Key point: other sessions may call `nextval` in between; `currval` still returns the last value received by the **current session**, unaffected by other sessions.

### 4.3. LASTVAL

`lastval()` returns the most recent value received by the current session from any sequence via `nextval`.

```sql
SELECT nextval('demo_customer_seq');
SELECT lastval();
```

`lastval` can be convenient in short scripts, yet it is fragile if a trigger or another statement in the same session calls a different sequence afterward. When you need the ID of a specific column, `RETURNING customer_id` or `currval` on the exact sequence is clearer.

### 4.4. Do Not Use MAX(id)

Unsafe:

```sql
INSERT INTO customers (email, display_name)
VALUES ('new@example.com', 'New');

SELECT MAX(customer_id) FROM customers;
```

Suppose:
1. Session A inserts and gets ID 100.
2. Session B inserts, gets ID 101, and commits.
3. Session A runs `SELECT MAX(customer_id)` and gets 101.

Session A just picked up Session B's ID. This is a race condition even though both inserts are completely valid.

Correct approach:

```sql
INSERT INTO customers (email, display_name)
VALUES ('new@example.com', 'New')
RETURNING customer_id;
```

or the driver's generated-keys API.

### 4.5. Sequences Do Not Roll Back Like Table Rows

In PostgreSQL, a value allocated via `nextval` is **not returned** when a transaction rolls back. Example:

```sql
BEGIN;

SELECT nextval('demo_customer_seq');

ROLLBACK;
```

That value has been consumed; the next call continues from the following value. This is intentional to enable high-concurrency number generation, not a data bug.

### 4.6. CACHE and Gaps

`CACHE 20` lets a backend preallocate a batch of sequence values to reduce access overhead. If the session or server terminates unexpectedly or cached values go unused, some numbers will never appear in the table. Sequences can produce gaps due to:
- Transaction rollbacks.
- Failed inserts after fetching a number.
- `ON CONFLICT` evaluating the default/sequence before detecting a conflict.
- Cached values lost on session/server termination.
- Applications calling `nextval` without inserting.
- Manual sequence advances or increments other than 1.

**Never use a sequence for invoice numbers that are legally required to be strictly contiguous without gaps.**

### 4.7. Identity Columns and Sequence Ownership

PostgreSQL identity columns have an internal sequence bound to the column. PostgreSQL manages sequence dependency/ownership for the identity column. Do not rely on guessing the auto-generated sequence name by concatenating table and column names; query catalog functions when you need to identify the exact sequence.

For traditional `DEFAULT nextval(...)` columns, you can bind the sequence with `OWNED BY` so its lifecycle follows the table/column:

```sql
CREATE SEQUENCE customer_id_seq;

CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY
        DEFAULT nextval('customer_id_seq'),
    email TEXT NOT NULL
);

ALTER SEQUENCE customer_id_seq
OWNED BY customers.customer_id;
```

This pattern applies to traditional default sequences, not identity columns.

## 5. MySQL: AUTO_INCREMENT and LAST_INSERT_ID()

MySQL typically uses `AUTO_INCREMENT`:

```sql
CREATE TABLE demo_mysql_customers (
    customer_id BIGINT NOT NULL AUTO_INCREMENT,
    email VARCHAR(320) NOT NULL,
    display_name VARCHAR(200) NOT NULL,
    PRIMARY KEY (customer_id),
    UNIQUE KEY uq_customer_email (email)
);
```

Insert:

```sql
INSERT INTO demo_mysql_customers (email, display_name)
VALUES ('an@example.com', 'An');
```

The database automatically generates `customer_id`.

### 5.1. LAST_INSERT_ID()

On the same connection:

```sql
SELECT LAST_INSERT_ID();
```

MySQL returns the auto-increment ID generated by the most recent qualifying `INSERT` on the **current connection**. Scope is critical: run both the `INSERT` and ID retrieval on the same physical connection.

If session A inserts and session B inserts afterward, `LAST_INSERT_ID()` in A still retains A's value under connection-local semantics; it does not read the global table maximum.

### 5.2. JDBC getGeneratedKeys

With the MySQL JDBC driver, you can normally use:

```java
String sql = """
    INSERT INTO demo_mysql_customers (email, display_name)
    VALUES (?, ?)
    """;

try (PreparedStatement ps = conn.prepareStatement(
        sql, Statement.RETURN_GENERATED_KEYS
)) {
    ps.setString(1, email);
    ps.setString(2, displayName);
    ps.executeUpdate();

    try (ResultSet keys = ps.getGeneratedKeys()) {
        if (!keys.next()) {
            throw new SQLException("No generated key returned");
        }
        long customerId = keys.getLong(1);
    }
}
```

The driver may expose additional metadata or multiple generated keys per statement. Multi-row/batch behavior must be verified for your exact Connector/J version and configuration; do not assume all drivers return keys in identical shapes.

### 5.3. LAST_INSERT_ID and Connection Pools

If an application:
1. Executes `INSERT` on connection A.
2. Returns A to the pool.
3. Borrows connection B.
4. Calls `SELECT LAST_INSERT_ID()`.

The result on B is not necessarily A's inserted ID—it reflects connection B's state.

Therefore, read driver generated keys immediately after `INSERT` or hold the exact same connection within the operation. Never insert on one connection and ask for the ID on another.

### 5.4. Multi-Row INSERT

```sql
INSERT INTO demo_mysql_customers (email, display_name)
VALUES
    ('b@example.com', 'B'),
    ('c@example.com', 'C'),
    ('d@example.com', 'D');
```

`LAST_INSERT_ID()` returns the first ID generated for that `INSERT` under MySQL semantics, yet inferring subsequent IDs as `first_id + offset` depends on auto-increment allocation mode, lock mode, concurrency, `auto_increment_increment`, `auto_increment_offset`, triggers, and the driver. **Do not assume IDs from a multi-row insert are always contiguous.**

If exact mapping between each input row and its ID is required, design key retrieval appropriate for the DBMS/driver or use a unique business key to query/map. Test with your actual driver.

### 5.5. LAST_INSERT_ID(expr)

MySQL also supports `LAST_INSERT_ID(expr)` to set a connection-local value and return it, often used in counter or UPSERT patterns. This is a specialized feature; do not confuse it with zero-argument `LAST_INSERT_ID()` for retrieving the latest auto-increment ID.

### 5.6. AUTO_INCREMENT Gaps and Resets

`AUTO_INCREMENT` can leave gaps due to rollbacks, deletes, failed inserts, or allocation/concurrency behavior. Never rely on it for strictly contiguous numbering.

MySQL permits altering the `AUTO_INCREMENT` counter with DDL such as `ALTER TABLE ... AUTO_INCREMENT = ...` under valid conditions. Never reset it arbitrarily while concurrent writes occur or when higher IDs already exist in the table.

## 6. SQL Server: IDENTITY, SCOPE_IDENTITY, and OUTPUT

SQL Server supports `IDENTITY(seed, increment)`:

```sql
CREATE TABLE dbo.DemoCustomers (
    CustomerId BIGINT IDENTITY(1,1) NOT NULL
        CONSTRAINT PK_DemoCustomers PRIMARY KEY,
    Email NVARCHAR(320) NOT NULL,
    DisplayName NVARCHAR(200) NOT NULL
);
```

Insert:

```sql
INSERT INTO dbo.DemoCustomers (Email, DisplayName)
VALUES (N'an@example.com', N'An');
```

The database assigns `CustomerId`.

### 6.1. SCOPE_IDENTITY()

Within the same batch or procedure scope:

```sql
INSERT INTO dbo.DemoCustomers (Email, DisplayName)
VALUES (N'binh@example.com', N'Bình');

SELECT CAST(SCOPE_IDENTITY() AS BIGINT) AS CustomerId;
```

`SCOPE_IDENTITY()` returns the last identity value generated in the **same scope**. It avoids confusion caused by triggers executing in a different scope.

### 6.2. Why You Should Avoid @@IDENTITY

`@@IDENTITY` returns the last identity value generated anywhere in the **session**, including other scopes such as triggers.

Suppose:
- Inserting into `DemoCustomers` generates `CustomerId` 10.
- An insert trigger writes to `AuditRows`, generating `AuditId` 900.
- Afterward, `@@IDENTITY` can return 900 instead of 10.

`SCOPE_IDENTITY()` avoids this trigger-scope trap. However, for multi-row inserts or returning multiple IDs, `OUTPUT INSERTED` is a clearer choice.

### 6.3. IDENT_CURRENT()

`IDENT_CURRENT('dbo.DemoCustomers')` returns the current identity value for a table across all sessions, unbound to the caller's `INSERT`. Another session may generate a newer ID concurrently. Never use `IDENT_CURRENT()` to retrieve the ID generated by the current request.

### 6.4. OUTPUT INSERTED

SQL Server can return generated IDs directly from `INSERT`:

```sql
INSERT INTO dbo.DemoCustomers (Email, DisplayName)
OUTPUT INSERTED.CustomerId, INSERTED.Email
VALUES (N'chi@example.com', N'Chi');
```

This clearly returns the IDs of the inserted rows.

Multiple rows:

```sql
INSERT INTO dbo.DemoCustomers (Email, DisplayName)
OUTPUT INSERTED.CustomerId, INSERTED.Email
VALUES
    (N'dung@example.com', N'Dũng'),
    (N'ha@example.com', N'Hà');
```

`OUTPUT` can return multiple rows. If you need exact input-to-output mapping, include a unique correlation key in the input and use `OUTPUT` with `MERGE`/table variables or an appropriate pattern; do not simply assume output order matches input order unless the contract guarantees it.

### 6.5. JDBC with SQL Server

One option is JDBC generated keys:

```java
String sql = """
    INSERT INTO dbo.DemoCustomers (Email, DisplayName)
    VALUES (?, ?)
    """;

try (PreparedStatement ps = conn.prepareStatement(
        sql, Statement.RETURN_GENERATED_KEYS
)) {
    ps.setString(1, email);
    ps.setString(2, displayName);
    ps.executeUpdate();

    try (ResultSet keys = ps.getGeneratedKeys()) {
        if (!keys.next()) {
            throw new SQLException("No generated key");
        }
        long customerId = keys.getLong(1);
    }
}
```

Alternatively, use SQL Server-specific `OUTPUT INSERTED.CustomerId` and read the `ResultSet` as supported by the driver. Test the exact Microsoft JDBC Driver version and syntax, especially with triggers or multi-row inserts.

### 6.6. IDENTITY_INSERT

SQL Server provides `SET IDENTITY_INSERT table ON` to allow explicit IDs during imports or migrations. Only one table per session can have `IDENTITY_INSERT ON` at a time. After importing, inspect the identity seed/counter using `DBCC CHECKIDENT` and reseed appropriately. Never enable `IDENTITY_INSERT` in normal application endpoints.

### 6.7. IDENTITY Gaps and Rollbacks

Allocated identity values are generally not returned on transaction rollback. SQL Server may also cache identity values; unexpected restarts can produce gaps depending on version and configuration. `IDENTITY` is not a gapless counter.

## 7. Standalone SQL Server SEQUENCE

Creating a sequence:

```sql
CREATE SEQUENCE dbo.CustomerSequence
    AS BIGINT
    START WITH 1000
    INCREMENT BY 1
    CACHE 50;
```

Obtaining a value:

```sql
SELECT NEXT VALUE FOR dbo.CustomerSequence AS CustomerId;
```

Using as a default:

```sql
CREATE TABLE dbo.SequenceCustomers (
    CustomerId BIGINT NOT NULL
        CONSTRAINT DF_SequenceCustomers_Id
        DEFAULT (NEXT VALUE FOR dbo.CustomerSequence),
    Email NVARCHAR(320) NOT NULL,
    CONSTRAINT PK_SequenceCustomers PRIMARY KEY (CustomerId)
);
```

Inserting and retrieving the ID via `OUTPUT`:

```sql
INSERT INTO dbo.SequenceCustomers (Email)
OUTPUT INSERTED.CustomerId
VALUES (N'seq@example.com');
```

### 7.1. Sequences Can Be Acquired Before INSERT

Unlike an identity column that only generates on `INSERT`, a sequence value can be fetched ahead of time and used across multiple statements:

```sql
DECLARE @newId BIGINT =
    NEXT VALUE FOR dbo.CustomerSequence;

INSERT INTO dbo.SequenceCustomers (CustomerId, Email)
VALUES (@newId, N'new@example.com');
```

This helps when you need a parent ID upfront to pass into multiple `INSERT` statements within the same transaction. However, if the transaction rolls back, the allocated sequence value is still consumed.

### 7.2. Sequence Cache and Gaps

`CACHE` reduces allocation overhead, yet can create gaps upon server restarts or cache loss. `NO CACHE` still does not yield a gapless sequence when transactions roll back or inserts fail.

### 7.3. NEXT VALUE FOR Across Multiple Rows

SQL Server has specific rules for `NEXT VALUE FOR` in `SELECT`/`INSERT` and assignment ordering. When assigning sequences across multiple rows, consult your version's docs and use `OVER (ORDER BY ...)` in supported contexts if deterministic assignment order is needed. Even then, ID order should not be treated as commit order.

## 8. Oracle: Sequences and Identity Columns

Oracle traditionally uses sequences to assign IDs:

```sql
CREATE SEQUENCE customer_seq
    START WITH 1
    INCREMENT BY 1
    CACHE 50
    NOCYCLE;
```

Table:

```sql
CREATE TABLE demo_oracle_customers (
    customer_id NUMBER(19) PRIMARY KEY,
    email VARCHAR2(320) NOT NULL UNIQUE,
    display_name VARCHAR2(200) NOT NULL
);
```

Insert:

```sql
INSERT INTO demo_oracle_customers (
    customer_id, email, display_name
)
VALUES (
    customer_seq.NEXTVAL,
    'an@example.com',
    'An'
);
```

### 8.1. CURRVAL

After the session has called `NEXTVAL`, it can read `CURRVAL`:

```sql
SELECT customer_seq.NEXTVAL FROM dual;
SELECT customer_seq.CURRVAL FROM dual;
```

`CURRVAL` is session-scoped and valid only after `NEXTVAL` has been invoked in that session. It does not return the last ID created by another session.

### 8.2. RETURNING INTO

PL/SQL can capture the ID directly during `INSERT`:

```sql
DECLARE
    v_customer_id NUMBER;
BEGIN
    INSERT INTO demo_oracle_customers (
        customer_id, email, display_name
    )
    VALUES (
        customer_seq.NEXTVAL,
        'binh@example.com',
        'Bình'
    )
    RETURNING customer_id INTO v_customer_id;

    DBMS_OUTPUT.PUT_LINE(v_customer_id);
END;
/
```

`RETURNING INTO` binds the ID directly to the row inserted by that statement, avoiding any `MAX` query.

### 8.3. Identity Columns in Oracle

Modern Oracle versions support identity columns, for example:

```sql
CREATE TABLE demo_oracle_identity (
    customer_id NUMBER GENERATED BY DEFAULT AS IDENTITY
        PRIMARY KEY,
    email VARCHAR2(320) NOT NULL
);
```

You can use `GENERATED ALWAYS AS IDENTITY` or `BY DEFAULT AS IDENTITY` depending on explicit-value policy. Exact features and syntax depend on Oracle version. Identity columns use an internal sequence managed by Oracle; do not depend on internal sequence names.

### 8.4. Oracle JDBC and Generated Keys

Oracle JDBC supports several generated-keys/`RETURNING` mechanisms depending on driver and statement. With sequences, clean approaches include:
- Fetching `NEXTVAL` on the same connection, then inserting with that ID; or
- Using `INSERT ... RETURNING ... INTO` via the appropriate Oracle-specific API.

Never call `NEXTVAL` on connection A and insert on connection B if the logic expects them tied together. If a sequence value is fetched and the `INSERT` fails, that value may be discarded.

### 8.5. Sequence Cache and Transactions

Oracle sequences are designed for concurrent allocation and do not roll back values on transaction rollback. Caching reduces I/O overhead, yet can leave gaps upon instance restart or failover. Never use sequences for gapless invoice numbers if business rules prohibit gaps.

## 9. SQLite: INTEGER PRIMARY KEY, AUTOINCREMENT, and last_insert_rowid

SQLite ties auto-generation to `ROWID`:

```sql
CREATE TABLE demo_sqlite_customers (
    customer_id INTEGER PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL
);
```

In a standard rowid table, a column declared with the exact type `INTEGER PRIMARY KEY` becomes an alias for `ROWID`. If `INSERT` omits this column or passes `NULL`, SQLite automatically assigns a rowid.

```sql
INSERT INTO demo_sqlite_customers (email, display_name)
VALUES ('an@example.com', 'An');

SELECT last_insert_rowid();
```

### 9.1. last_insert_rowid()

`last_insert_rowid()` returns the rowid of the most recent successful `INSERT` on the **current connection** (following SQLite's rules). Never read an ID from a different connection.

In applications, prefer driver generated-keys APIs or `RETURNING` when the SQLite version supports it. If using `last_insert_rowid()`, invoke it immediately on the same connection and understand how triggers and virtual tables interact per SQLite documentation.

### 9.2. AUTOINCREMENT Is Not Synonymous with Auto-Generated IDs

```sql
CREATE TABLE demo_sqlite_strict_ids (
    customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL
);
```

`AUTOINCREMENT` alters the `ROWID` allocation algorithm so that **previously used ROWIDs are not reused** within SQLite's documented guarantees. It adds overhead and is usually unnecessary.

With plain `INTEGER PRIMARY KEY`, SQLite typically picks a `ROWID` greater than the current maximum, though it may reuse deleted IDs in certain situations. Choose `AUTOINCREMENT` only when preventing ID reuse matters, not out of habit.

### 9.3. Do Not Confuse INTEGER with BIGINT

In SQLite, only the exact declaration `INTEGER PRIMARY KEY` aliases `ROWID`. `BIGINT PRIMARY KEY` does not receive the same rowid-alias behavior in a standard rowid table. Pay attention to exact column declaration when relying on auto-generated rowids.

### 9.4. RETURNING

SQLite supports `RETURNING` starting in version 3.35.0:

```sql
INSERT INTO demo_sqlite_customers (email, display_name)
VALUES ('binh@example.com', 'Bình')
RETURNING customer_id, email;
```

Applications can read the ID straight from the statement result, avoiding a separate `last_insert_rowid()` query. Check the SQLite version bundled in your runtime/driver, as embedded runtimes may lag behind the host OS version.

## 10. Comparison Table of Syntax and ID Retrieval

| DBMS | Common Mechanism | Retrieving the ID Immediately After INSERT |
| --- | --- | --- |
| PostgreSQL | `GENERATED ... AS IDENTITY`, sequence | `INSERT ... RETURNING id`; sequence `currval` when needed |
| MySQL | `AUTO_INCREMENT` | `LAST_INSERT_ID()` on same connection; JDBC `getGeneratedKeys()` |
| SQL Server | `IDENTITY`, `SEQUENCE` | `OUTPUT INSERTED.id`; `SCOPE_IDENTITY()` for single-row in scope |
| Oracle | Identity, sequence | `RETURNING ... INTO`; `CURRVAL` after `NEXTVAL` in same session |
| SQLite | `INTEGER PRIMARY KEY`/ROWID | `RETURNING id`; `last_insert_rowid()` on same connection |

This table is a general guide. Drivers expose generated-keys APIs differently; multi-row/batch behaviors and exact versions must be verified.

## 11. JDBC getGeneratedKeys: Cross-Database Pattern

JDBC provides a standard API:

```java
PreparedStatement ps = conn.prepareStatement(
    sql,
    Statement.RETURN_GENERATED_KEYS
);
```

After `executeUpdate()`, read the `ResultSet` from `getGeneratedKeys()`:

```java
String sql = """
    INSERT INTO customers (email, display_name)
    VALUES (?, ?)
    """;

try (PreparedStatement ps = conn.prepareStatement(
        sql, Statement.RETURN_GENERATED_KEYS
)) {
    ps.setString(1, email);
    ps.setString(2, displayName);

    int affected = ps.executeUpdate();
    if (affected != 1) {
        throw new SQLException("Expected one inserted row");
    }

    try (ResultSet keys = ps.getGeneratedKeys()) {
        if (!keys.next()) {
            throw new SQLException("Driver returned no generated key");
        }

        long id = keys.getLong(1);
        if (keys.wasNull()) {
            throw new SQLException("Generated key is NULL");
        }

        return id;
    }
}
```

This is a common JDBC pattern, though returned column names/positions and capabilities depend on the driver. Consult documentation for MySQL Connector/J, PostgreSQL JDBC, Microsoft JDBC Driver, Oracle JDBC, or SQLite JDBC.

### 11.1. Not All DBMSs Support Identical SQL Syntax

The JDBC API abstracts generated-key retrieval. PostgreSQL/SQLite `RETURNING` and SQL Server `OUTPUT INSERTED` are engine-specific syntax. A cross-database application can:
- Use JDBC `getGeneratedKeys()` where driver support is sufficient.
- Provide dialect-specific implementations for custom SQL.
- Verify behavior with integration tests against every real DBMS.

Do not write a PostgreSQL `RETURNING` query expecting it to run verbatim on SQL Server, MySQL, or Oracle.

### 11.2. Never Close the Connection Before Retrieving Keys

Generated keys are tied to the statement and connection. Do not:
1. Insert on connection A.
2. Close A or return it to the pool.
3. Borrow connection B.
4. Call a last-ID function.

Retrieve keys directly from the executed `PreparedStatement` before closing the statement or connection.

### 11.3. Generated Key Column Names

Some drivers return one or multiple columns with varying metadata and column labels. Reference column indices or names according to tested driver contracts. When tables have complex triggers or defaults, confirm that the returned key actually corresponds to the desired primary key.

## 12. Multi-Row INSERT and Batch Generated Keys

Inserting multiple rows in one statement:

```sql
INSERT INTO demo_pg_customers (email, display_name)
VALUES
    ('a@example.com', 'A'),
    ('b@example.com', 'B'),
    ('c@example.com', 'C')
RETURNING customer_id, email;
```

PostgreSQL returns the ID and email for each inserted row. This cleanly maps outputs back to inputs via the unique email key.

### 12.1. Never Assume Contiguous ID Sequences

Even if a simple multi-row insert often produces consecutive numbers, applications must never assume:
- IDs are contiguous.
- Output IDs always arrive in exact input order on every DBMS/driver.
- No concurrent sequence calls occurred.
- No triggers or defaults consumed extra numbers.
- A batch insert always returns one generated key per row.

When reliable input-to-ID mapping is required, return a correlation key or unique natural/business key in the output. In PostgreSQL, `RETURNING customer_id, external_key` provides unambiguous correlation.

### 12.2. JDBC executeBatch and getGeneratedKeys

Drivers handle generated keys for batches differently:
- Unsupported.
- Return all keys.
- Return only the first key or a subset.
- Behavior changes based on batch-rewrite driver flags.

Never rely on generic JDBC assumptions across drivers. If per-row ID mapping is critical, write integration tests on the exact production driver, version, and flags—or use `INSERT ... RETURNING` / DBMS-specific multi-row output syntax.

### 12.3. Adding a Correlation Key

PostgreSQL example:

```sql
CREATE TEMP TABLE demo_imported_rows (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_key TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL
);

INSERT INTO demo_imported_rows (external_key, name)
VALUES
    ('batch-A-001', 'An'),
    ('batch-A-002', 'Bình'),
    ('batch-A-003', 'Chi')
RETURNING id, external_key;
```

`external_key` preserves the link between input and generated ID without depending on output row ordering.

### 12.4. Partial Batch Failures

If one row in a batch violates `UNIQUE` or `CHECK`, execution and generated-key behavior depend on driver, DBMS, and transaction mode. For all-or-nothing semantics, wrap in a transaction and roll back appropriately. If partial success is allowed, ensure clear correlation showing which rows succeeded and which failed.

## 13. Why Is SELECT MAX(id) Wrong?

This is a classic bug:

```sql
INSERT INTO customers (email, display_name)
VALUES ('new@example.com', 'New');

SELECT MAX(customer_id)
FROM customers;
```

It can return the ID of another session that inserted right after you.

### 13.1. Concurrent Race Scenario

```text
Session A                       Session B
---------                       ---------
INSERT customer -> id 100
                                INSERT customer -> id 101
                                COMMIT
SELECT MAX(id) -> 101
```

Session A needs ID 100 yet receives 101. Primary/unique checks still pass, so Session A silently attaches child rows to the wrong customer or mutates customer B.

### 13.2. MAX(id) Also Breaks After Deletes or Imports

If the highest-ID row is deleted, `MAX` drops. If explicit IDs are imported, `MAX` may diverge from sequence state. If a sequence cache allocated unused values, `MAX` does not reflect the next value either.

### 13.3. Other Unsafe Patterns

Avoid:
- `SELECT TOP 1 id ORDER BY id DESC` after `INSERT` to guess your ID.
- `SELECT MAX(id)` in another transaction.
- Reading a counter table without locking/atomic updates.
- Fetching the ID on a different connection.
- Manually computing `last_id + 1`.
- Using timestamps or random numbers instead of controlled key generation.

### 13.4. Correct Approach by DBMS

- PostgreSQL: `INSERT ... RETURNING id`.
- MySQL: `LAST_INSERT_ID()` on the same connection or driver `getGeneratedKeys()`.
- SQL Server: `OUTPUT INSERTED.id`, or `SCOPE_IDENTITY()` where appropriate.
- Oracle: `RETURNING INTO` or sequence `CURRVAL` in the same session.
- SQLite: `RETURNING id` or `last_insert_rowid()` on the same connection.

## 14. Triggers and Newly Generated IDs

Triggers can insert rows into audit, auxiliary, or related tables. This directly affects session-wide "last identity" functions.

### 14.1. SQL Server @@IDENTITY

Suppose:
- `DemoCustomers` has an `IDENTITY` column.
- An `AFTER INSERT` trigger inserts into `AuditRows`, which also has an `IDENTITY` column.

After inserting a customer:
- `SCOPE_IDENTITY()` returns `CustomerId` in the caller's scope.
- `@@IDENTITY` can return `AuditId` generated by the trigger.
- `IDENT_CURRENT('...')` returns the table's latest value across all sessions, not just the caller.

`OUTPUT INSERTED.CustomerId` is bound directly to the rows inserted into the target table and is normally the cleanest way to return the ID.

### 14.2. PostgreSQL lastval and Triggers

`lastval()` returns the most recent sequence value fetched in the session. If a trigger on the main `INSERT` invokes another sequence after the identity sequence generated the ID, `lastval()` reflects the trigger's sequence. `RETURNING id` returns the target row's ID column unambiguously.

`currval('specific_sequence')` is also safer than `lastval()` if you know the exact sequence, though `RETURNING` still binds the output directly to the `INSERT` statement.

### 14.3. MySQL Triggers and LAST_INSERT_ID

MySQL gives `LAST_INSERT_ID()` connection-local semantics; triggers and stored functions follow specific save/restore rules for execution scope. Even so, when retrieving the target row's ID, use driver `getGeneratedKeys()` or test exact behavior with triggers and Connector/J rather than assuming rules from another DBMS.

### 14.4. Oracle Triggers and Sequences

Oracle triggers can invoke sequences to populate IDs. `RETURNING INTO` captures the target column value of the inserted row. If triggers alter IDs or involve complex logic, verify the exact returned value and trigger contract. Do not guess which sequence's `CURRVAL` ran last when multiple triggers/sequences exist.

## 15. Transactions, Rollbacks, and ID Durability

An ID returned immediately after `INSERT` can be used to insert child rows within the same transaction:

```sql
BEGIN;

INSERT INTO demo_pg_customers (email, display_name)
VALUES ('parent@example.com', 'Parent')
RETURNING customer_id;
-- Suppose the application receives id = 200.

INSERT INTO customer_addresses (customer_id, address_line)
VALUES (200, 'Sample address');

COMMIT;
```

In application code, never hardcode `200`; read the value from the `RETURNING` `ResultSet` and bind it into the child `INSERT`.

### 15.1. IDs Can Be Used Before COMMIT

Within the same transaction, the application can read the newly generated ID and use it as a foreign key for child rows. There is no need to commit first just to learn the ID.

### 15.2. Rollbacks Do Not Guarantee ID Reuse

If a transaction rolls back:
- Parent and child rows are not committed.
- The allocated ID usually remains consumed.
- The next `INSERT` receives a higher number.

This is normal for sequences and identity columns. Never try to "reclaim" lost numbers by resetting sequences in application code.

### 15.3. Never Return an ID to Clients Before COMMIT

If an API sends an ID to a client and the transaction commit subsequently fails, the client receives an ID that does not exist. The standard flow is:
1. `INSERT`.
2. Retrieve ID.
3. Complete remaining work in the transaction.
4. `COMMIT` succeeds.
5. Only then send the success response.

If commit outcome is ambiguous due to a dropped connection, use an idempotency key or reconciliation so client retries do not create duplicate records.

### 15.4. Sequences Do Not Replace Transactions

Sequences allocate IDs safely under concurrency, yet they do not guarantee multiple related inserts succeed together. Use transactions whenever business operations require atomicity.

## 16. Auto-Generated IDs Do Not Guarantee Chronological Order

Suppose:
- Transaction A calls a sequence and gets 100, then takes a long time processing.
- Transaction B gets 101 and commits first.
- Transaction A commits later.

ID 101 becomes visible in the table before ID 100. IDs reflect allocation order within the sequence mechanism, not commit order.

If creation time is needed, store a `created_at` column with clear semantics. If strict event ordering is needed, use a dedicated event offset or commit sequence—never infer it from identity IDs.

### 16.1. Monotonic Sequences Do Not Prevent Late-Arriving Lower IDs

Data imports, explicit values, replication, retries, and concurrent transactions can make IDs appear out of order. Never use `WHERE id > last_seen` for incremental sync if rows with lower IDs can commit after the watermark without strict guarantees.

### 16.2. Never Use Sequential IDs as Authorization

If an API exposes `/customers/100`, guessing ID 101 must never grant access to customer 101. Always enforce principal/tenant checks and object-level authorization. Even hard-to-guess random IDs do not replace authorization.

## 17. Identity/Sequence: Explicit Values and Resyncing Generators After Import

A migration may load rows while preserving legacy IDs:
- The target table already has identity/auto-increment.
- The import inserts explicit IDs.
- The sequence/identity generator remains at its old position.
- The next normal `INSERT` collides with an existing ID.

### 17.1. PostgreSQL Sequences on Serial/Default Columns

For traditional sequences, synchronize with `setval` based on imported data. First identify the right sequence:

```sql
SELECT pg_get_serial_sequence(
    'public.customers',
    'customer_id'
);
```

Then, in a controlled migration, advance the identified sequence based on actual table data. Common pattern for serial sequences:

```sql
SELECT setval(
    pg_get_serial_sequence('public.customers', 'customer_id'),
    COALESCE((SELECT MAX(customer_id) FROM public.customers), 1),
    EXISTS (SELECT 1 FROM public.customers)
);
```

The third argument to `setval` controls whether the value is marked as already called. Treat this as a template to adapt for start values, increments, and empty tables; do not copy it blindly for every sequence or identity column. Run migrations during controlled write windows to avoid concurrent inserts.

### 17.2. SQL Server DBCC CHECKIDENT

After importing explicit IDs, check or reset identity state:
```sql
DBCC CHECKIDENT ('dbo.DemoCustomers', NORESEED);
```

`NORESEED` reports the current identity and column maximum. `RESEED` resets the current identity value per DBMS rules. Understand empty-table behavior, current maximum values, and next-insert behavior; execute inside controlled maintenance/migration windows.

### 17.3. MySQL AUTO_INCREMENT

After an import, inspect the current `AUTO_INCREMENT` value via metadata or `SHOW TABLE STATUS`/`information_schema` per version. Reset with `ALTER TABLE ... AUTO_INCREMENT = n` under valid conditions. Never reset lower than existing IDs assuming the engine will reuse duplicates safely; verify table data carefully.

### 17.4. Oracle Sequences

After importing explicit IDs, a standalone sequence does not automatically know the table's maximum ID. Adjust the sequence in a controlled migration using version-appropriate syntax; never loop `NEXTVAL` arbitrarily in application code to "catch up" while concurrent traffic runs.

### 17.5. Never Reset Generators While Writers Are Active

Changing sequence or identity counters while the application is inserting can cause collisions. Plan maintenance carefully:
- Pause or coordinate writers.
- Verify the import is complete.
- Identify the exact generator.
- Reset using DBMS-appropriate syntax.
- Test one `INSERT` in staging or a controlled transaction.
- Re-enable writers.

## 18. Sequence Options and Limits

Sequences typically configure:
- `START WITH`: starting value.
- `INCREMENT BY`: step size (positive or negative).
- `MINVALUE`, `MAXVALUE`: bounds.
- `CYCLE`/`NOCYCLE`: wrap around upon reaching the bound or raise an error.
- `CACHE`/`NO CACHE`: whether to preallocate batches of values.
- `OWNED BY` or dependency relationships depending on DBMS.

### 18.1. Is CYCLE Appropriate for Primary Keys?

If a sequence feeds a `PRIMARY KEY`, `CYCLE` wraps around to old values and hits unique constraint violations if old rows remain in the table. Auto-generated primary keys normally use `NO CYCLE`. If you need a wrapping counter, it should not serve as a lifetime-unique surrogate key.

### 18.2. Choose a Sufficiently Large Numeric Type

If a table may grow to billions or tens of billions of rows, start with `BIGINT`/`NUMBER` immediately. When a sequence hits `MAXVALUE`, new allocations fail. Do not wait until the range is nearly exhausted to plan a migration.

### 18.3. Increment Does Not Have to Be 1

Sequences can use increments other than 1 for sharding or range-partitioning strategies, further demonstrating that IDs are not row counters. Never write logic assuming `next_id = last_id + 1`.

### 18.4. Sharing One Sequence Across Multiple Tables

A single sequence shared across multiple tables produces sequence-wide unique IDs, though it does not automatically establish foreign keys, type domains, or uniqueness if another table inserts explicit IDs. Use it only for a clear architectural need, such as globally unique IDs across multiple entity types; otherwise, dedicated per-table sequences are simpler to manage.

## 19. Generated IDs and UPSERT

An UPSERT either inserts or updates on conflict. "Newly generated ID" must be interpreted clearly:
- If `INSERT` succeeds, return the new row's ID.
- If a conflict occurs and the existing row updates, return the existing row's ID.
- If `DO NOTHING` runs, `RETURNING` may return zero rows.
- A sequence may still have consumed a number even when a conflict occurs.

PostgreSQL example:

```sql
INSERT INTO demo_pg_customers (email, display_name)
VALUES ('an@example.com', 'New An')
ON CONFLICT (email)
DO UPDATE SET display_name = EXCLUDED.display_name
RETURNING customer_id, email;
```

On conflict, `RETURNING` returns the inserted or updated row from the statement. Define update policies carefully to avoid overwriting unintended fields.

With `ON CONFLICT DO NOTHING RETURNING customer_id`, a conflict inserts nothing and the `ResultSet` comes back empty. If the contract requires the ID, the application must query the existing row by its unique business key with appropriate concurrency handling.

MySQL `INSERT ... ON DUPLICATE KEY UPDATE`, SQL Server `MERGE`/UPDATE-INSERT patterns, Oracle `MERGE`, and SQLite UPSERT each have distinct semantics. Never assume `getGeneratedKeys()` returns an existing row's ID uniformly across all drivers.

## 20. Triggers, Defaults, and Generated Columns

IDs may be populated by:
- Identity/auto-increment.
- A sequence in `DEFAULT`.
- A `BEFORE INSERT` trigger.
- A stored procedure.
- The application via a dedicated ID service.

When triggers are involved, determine **the final value of the target column** and whether the retrieval mechanism reflects post-trigger values. `RETURNING`/`OUTPUT` semantics depend on DBMS and trigger timing; check engine docs whenever triggers modify the ID itself.

Never write application code assuming:
- IDs are always assigned before triggers fire.
- Triggers never modify IDs.
- Every `INSERT` invokes at most one sequence.
- Audit triggers never generate their own identity values.
- A default expression is always evaluated exactly once as expected.

## 21. Cross-Database Migration

An application supporting multiple DBMSs should abstract the **required behavior**, not force every DBMS onto identical syntax.

### 21.1. A Unified Repository Contract

Example:
```java
public interface CustomerRepository {
    long insertCustomer(CustomerInput input) throws SQLException;
}
```

The PostgreSQL implementation can use `RETURNING`, MySQL/SQL Server/SQLite can use JDBC generated keys, and Oracle can use sequence/`RETURNING` APIs per driver.

Business services simply receive the returned ID and use it to link child records.

### 21.2. Do Not Hide Critical Driver Differences

Any generated-keys abstraction must check:
- Does it support multi-row inserts?
- Does it return one key or multiple keys?
- Does it return the right identity column?
- Is it compatible with triggers?
- Does it require specifying key column names?
- Does behavior differ across `executeUpdate`, `execute`, and batches?

If an abstraction only supports single-row inserts, document that limit explicitly instead of assuming batch mapping works.

### 21.3. ID Data Types Across DBMSs

| DBMS | Typical Type |
| --- | --- |
| PostgreSQL | `BIGINT` |
| MySQL | `BIGINT` |
| SQL Server | `BIGINT` |
| Oracle | `NUMBER(19)` or equivalent |
| SQLite | signed 64-bit `ROWID` in a rowid table |

Java normally maps these to `long`/`Long` when ranges fit. If using UUIDs or IDs wider than 64 bits elsewhere, choose matching application types. Never pass large `BIGINT` IDs through JavaScript `Number` if they can exceed IEEE-754 safe integer limits; serialize as string or `BigInt` per API contract.

### 21.4. Never Assume Identity Always Starts at 1

Migrations, reseeds, seed data, custom increments, replication, and sequence options can make the first generated value something other than 1. Code must not treat `id > 0` as sole proof that an `INSERT` succeeded unless guaranteed by the DBMS/contract.

## 22. UUIDs and Distributed IDs

Not every system needs integer identity columns. Some systems use UUIDs or IDs generated by applications or distributed services.

### 22.1. UUIDs

Advantages:
- Can be generated client-side prior to `INSERT`.
- Easy to generate unique IDs across nodes without hitting the database first.
- Harder to guess than sequential IDs (though still not a substitute for authorization).

Trade-offs:
- Wider than `BIGINT`.
- Larger indexes.
- Random UUIDs can scatter inserts and hurt page locality.
- Multiple UUID versions and generators exist; choose based on DBMS, driver, and workload.

PostgreSQL has a native `uuid` type; other DBMSs use their own types or representations. JSON APIs commonly represent UUIDs as standard strings.

### 22.2. UUIDv7 and Sortability

Some UUID versions embed time-ordered prefixes, such as UUIDv7, improving B-tree locality compared to random UUIDs in many workloads. Still, verify standards, generators, and DBMS support. Never assume UUID sorting equals exact transaction commit order.

### 22.3. Snowflake-Style IDs

Some systems compose IDs from timestamp, worker/node ID, and per-millisecond sequence. You must manage:
- System clock skew and backward jumps.
- Unique worker IDs.
- Per-time-unit sequence exhaustion.
- Restarts and state persistence.
- Cross-node ordering.
- Numeric types and JSON serialization.

This is a dedicated ID-generation architecture, not a drop-in substitute for identity columns. Use it only when distributed pre-write ID generation is genuinely needed.

## 23. Security and Access Control

Predictable sequential IDs are not secrets. An endpoint:

```text
GET /customers/1001
```

must verify the caller is authorized to read customer 1001. Switching to UUIDs does not prevent BOLA/IDOR if the server skips authorization checks.

### 23.1. A Generated ID Does Not Prove the INSERT Was Authorized

The application must:
- Check permission to create the record.
- Enforce tenant scoping from the authenticated principal.
- Validate inputs.
- Use bind parameters.
- Wrap related inserts in a transaction.
- Handle unique and foreign-key errors cleanly.
- Return the ID only after commit succeeds per contract.

### 23.2. Sequence Permissions

Standalone sequences have privileges such as `USAGE`, `SELECT`, and `UPDATE` depending on the DBMS. Never grant sequence call/alter permissions to roles that do not need them. If an application inserts only through stored procedures, restrict direct table and sequence access accordingly.

### 23.3. Do Not Expose Sequence State as Sensitive Metrics

Incrementing IDs can leak approximate record counts or creation rates on public APIs. If that poses a business risk, expose a separate public identifier (UUID/token) while still enforcing authorization. Never use raw ID values as exact record statistics because of gaps and concurrency.

## 24. Common Mistakes

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| `SELECT MAX(id)` after `INSERT` | May return another session's ID | `RETURNING`/`OUTPUT`/generated keys |
| `@@IDENTITY` in SQL Server with triggers | May return trigger table's identity | `SCOPE_IDENTITY()`/`OUTPUT` |
| `IDENT_CURRENT` for current request | Another session's value may be newer | `OUTPUT`/`SCOPE_IDENTITY()` |
| PostgreSQL `lastval()` when trigger calls another sequence | May return the wrong sequence's value | `RETURNING` or `currval` on exact sequence |
| MySQL `LAST_INSERT_ID()` on another connection | Wrong connection-local state | Same connection / generated keys |
| Oracle `CURRVAL` before `NEXTVAL` | Errors because session hasn't called `NEXTVAL` | Call `NEXTVAL` first |
| SQLite `last_insert_rowid()` on another connection | Not the ID of your `INSERT` | Same connection / `RETURNING` |
| Assuming IDs are contiguous | Gaps are normal | Never use IDs as gapless counters |
| Assuming rollbacks return IDs | Sequences/identities usually don't roll back | Accept gaps |
| Adding offsets to first ID on multi-row insert | Not guaranteed across engines/drivers | Return each key or use correlation keys |
| Not reading generated keys immediately | Loses connection context | Read directly from statement/connection |
| Reusing deleted IDs | Can break FKs, audits, and caches | Let the generator manage allocation |
| Resetting sequences while app is writing | Can cause ID collisions | Coordinated maintenance |
| Importing explicit IDs without reseeding | Subsequent inserts collide | Resync generator in migration |
| Using SQLite `AUTOINCREMENT` by default | Unnecessary overhead | Use only when preventing rowid reuse is required |
| Using IDs for authorization | BOLA/IDOR vulnerabilities | Authorize by principal/tenant |
| Using identity for contiguous invoice numbers | Gaps and out-of-order commits | Design dedicated business numbering |
| Assuming JDBC batch always returns all keys | Drivers differ | Test exact driver and version |
| Using JS `Number` for large `BIGINT` | Precision loss | Use `BigInt`/string |
| Sharing one sequence across unrelated tables arbitrarily | Confusing domains/ownership | Design clear ID domains |
| Ignoring triggers/defaults | Retrieves wrong column/sequence | Use statement output and test triggers |

## 25. Design Checklist

### Schema
- [ ] Does the primary key have a real `PRIMARY KEY`/`UNIQUE` constraint?
- [ ] Is the numeric type wide enough for long-term growth?
- [ ] Does identity or standalone sequence fit the use case better?
- [ ] Is `ALWAYS` vs. `BY DEFAULT` aligned with import policies?
- [ ] Do sequences have proper ownership/dependencies?
- [ ] Is `CYCLE` avoided for keys requiring lifetime uniqueness?

### Insert and ID Retrieval
- [ ] Are you using `RETURNING`/`OUTPUT`/generated keys or the appropriate DBMS API?
- [ ] Are keys retrieved on the same statement/connection/session?
- [ ] Has the driver been verified to return the right ID column?
- [ ] Has multi-row/batch mapping been tested?
- [ ] Do triggers or defaults affect the returned value?
- [ ] Have `MAX(id)`, `TOP 1`, and `IDENT_CURRENT` been avoided for retrieving generated IDs?

### Transactions and Concurrency
- [ ] Are IDs reused within the same transaction for child rows?
- [ ] Are success responses sent only after commit succeeds?
- [ ] Does the design tolerate gaps from rollbacks and failed inserts?
- [ ] Does code avoid assuming IDs reflect commit order?
- [ ] Do retries have proper idempotency?
- [ ] Does connection pooling preserve session context during key retrieval?

### Migration and Operations
- [ ] Is there a reseed plan after importing explicit IDs?
- [ ] Are reseeds executed while writers are coordinated?
- [ ] Do backup, replication, and failover plans account for cache/gap semantics?
- [ ] Are sequence/identity permissions least-privilege?
- [ ] Are public IDs never relied on as authorization?

## 26. Decision Flow

```text
               NEED TO CREATE A NEW ROW
                       |
                       v
             Generated by DB or app?
                 /           \
               DB             App/distributed
               |                    |
               v                    v
        Identity or sequence?    UUID/ID service
           /          \
       Single auto   Need pre-allocation /
       column        independent reuse
          |              |
          v              v
      Identity        Sequence
          |              |
          +------+-------+
                 |
                 v
             INSERT
                 |
                 v
       Need ID right after INSERT?
                 |
                 v
       RETURNING / OUTPUT /
       getGeneratedKeys / API
                 |
                 v
       Use ID inside transaction
       for child rows / response
                 |
                 v
       COMMIT succeeds, then return
       success response to client
```

## 27. Practice Exercises

PostgreSQL exercises use `demo_pg_customers` or sequence tables created within the same session. Exercises for MySQL, SQL Server, Oracle, and SQLite use each DBMS's specific syntax; do not run one dialect verbatim on another DBMS.

### Exercise 1 — Identity Column
Create a PostgreSQL table with `BIGINT GENERATED ALWAYS AS IDENTITY`, insert two rows, and use `RETURNING` to retrieve the IDs. Why is choosing IDs beforehand unnecessary?

### Exercise 2 — ALWAYS vs. BY DEFAULT
Create two identity tables using the two modes. Try inserting without an ID and inserting with an explicit ID. Compare behavior and explain when `OVERRIDING SYSTEM VALUE` is used.

### Exercise 3 — Sequences
Create a sequence starting at 1000, increment 5, cache 10. Call `NEXTVAL` multiple times. Predict the returned values and verify empirically.

### Exercise 4 — CURRVAL
In one session, call `NEXTVAL` then `CURRVAL`. Open a second session and call `CURRVAL` before `NEXTVAL`. Why do the two results differ?

### Exercise 5 — LASTVAL
Call `NEXTVAL` on sequence A, then on sequence B. What does `lastval()` return? Why can it be dangerous if a trigger calls another sequence?

### Exercise 6 — MAX(id) Race
Simulate two sessions A/B: A inserts, B inserts and commits, A runs `SELECT MAX`. Explain why A can pick up B's ID. Rewrite using `RETURNING`.

### Exercise 7 — Rollback
Call `NEXTVAL` or insert into an identity table inside a transaction, then `ROLLBACK`. Insert the next row. Why is an ID skipped?

### Exercise 8 — Multi-Row RETURNING
Insert three customers in one `VALUES` list with `RETURNING` ID/email. Use unique emails to map each input to its generated ID.

### Exercise 9 — JDBC Generated Keys
Write a `PreparedStatement` using `RETURN_GENERATED_KEYS`, `executeUpdate`, and `getGeneratedKeys`. Handle the case where the driver returns no key.

### Exercise 10 — JDBC PostgreSQL RETURNING
Write `INSERT ... RETURNING customer_id` and read the `ResultSet`. Compare with `getGeneratedKeys()` on your exact PostgreSQL JDBC driver version.

### Exercise 11 — MySQL AUTO_INCREMENT
Create a MySQL `AUTO_INCREMENT` table, insert a row, and run `SELECT LAST_INSERT_ID()` on the same connection. Open a second connection and explain why it cannot retrieve the first connection's ID.

### Exercise 12 — MySQL Multi-Row
Insert three rows in one statement. Check `LAST_INSERT_ID()` and driver generated keys. Why is assuming `first_id + 1, + 2` not always safe?

### Exercise 13 — SQL Server SCOPE_IDENTITY
Create an identity table and insert a row. Retrieve `SCOPE_IDENTITY()`. What is its return type and why is `CAST` commonly used?

### Exercise 14 — SQL Server Triggers
Create an audit trigger writing to another identity table. Compare `@@IDENTITY` and `SCOPE_IDENTITY()`. Also test `OUTPUT INSERTED.CustomerId`.

### Exercise 15 — IDENT_CURRENT
Two sessions insert into the same table. Why is `IDENT_CURRENT` unsuitable for retrieving the caller's own ID?

### Exercise 16 — SQL Server Sequences
Create a sequence with `CACHE 50`, call `NEXT VALUE FOR`, use it as a `DEFAULT`, and return the ID via `OUTPUT`. Compare with `IDENTITY`.

### Exercise 17 — Oracle Sequences
Create an Oracle sequence, insert with `NEXTVAL`, and query `CURRVAL`. Try `CURRVAL` before `NEXTVAL` in a fresh session.

### Exercise 18 — Oracle RETURNING INTO
Write PL/SQL `INSERT ... RETURNING customer_id INTO variable`. Why does this bind the ID directly to the inserted row?

### Exercise 19 — Oracle Identity Columns
Create `ALWAYS` and `BY DEFAULT` identity columns in a supported Oracle version. Test explicit values and explain the difference.

### Exercise 20 — SQLite ROWID
Create an `INTEGER PRIMARY KEY` table, insert omitting the ID, and read via `RETURNING` or `last_insert_rowid()`. Run across two connections and compare scope.

### Exercise 21 — SQLite AUTOINCREMENT
Compare `INTEGER PRIMARY KEY` and `INTEGER PRIMARY KEY AUTOINCREMENT`. Delete the row with the largest rowid, insert again, and observe the difference.

### Exercise 22 — SQLite BIGINT
Try `BIGINT PRIMARY KEY` instead of `INTEGER PRIMARY KEY`. Explain why it does not get the same `ROWID` alias semantics.

### Exercise 23 — Multi-Row Mapping
Insert multiple rows requiring exact input-to-ID mapping. Design a unique correlation key and explain why you cannot rely solely on output row order.

### Exercise 24 — Triggers and Last Identity
Design an audit trigger with its own sequence/identity. For PostgreSQL, SQL Server, and MySQL, identify how to retrieve the target table's ID without trigger interference.

### Exercise 25 — Importing Explicit IDs
Import IDs 100, 101, and 500 into a table with an auto-generator. Test the next `INSERT` and plan how to resync the sequence/identity per DBMS.

### Exercise 26 — Sequence Gaps
List at least five causes of gaps. Explain why sequences should not be used for strictly contiguous invoice numbers.

### Exercise 27 — IDs and Commit Order
Two transactions receive IDs 100 and 101 but commit in reverse order. Why does `ORDER BY id` not prove commit order?

### Exercise 28 — UPSERT
Compare PostgreSQL `INSERT ... ON CONFLICT DO UPDATE RETURNING` with `DO NOTHING RETURNING` when the email already exists. What must the application do if zero rows return?

### Exercise 29 — JavaScript BIGINT
An ID exceeds `Number.MAX_SAFE_INTEGER`. What happens when serialized in JSON as a JavaScript `Number`? Propose a `BigInt`/string API contract.

### Exercise 30 — Cross-Database Repository Design
Design an `insertCustomer()` interface returning the ID. Outline implementations using PostgreSQL `RETURNING`, MySQL/JDBC generated keys, SQL Server `OUTPUT`, Oracle `RETURNING`/sequences, and SQLite `RETURNING`. Define integration tests for triggers, batches, rollbacks, pooling, and concurrency.

## 28. Summary

Identity columns and sequences allow databases to issue identifiers safely under concurrent writes. Identity columns are convenient for single auto-generated columns; standalone sequences offer more flexibility when values are needed before `INSERT` or across specialized designs. PostgreSQL provides `GENERATED ... AS IDENTITY`, `nextval/currval/lastval`, and `RETURNING`; MySQL provides `AUTO_INCREMENT` and connection-local `LAST_INSERT_ID()`; SQL Server provides `IDENTITY`, `SCOPE_IDENTITY()`, `OUTPUT INSERTED`, and `SEQUENCE`; Oracle provides identity columns, `NEXTVAL/CURRVAL`, and `RETURNING INTO`; SQLite uses `INTEGER PRIMARY KEY`/ROWID, `last_insert_rowid()`, and `RETURNING` depending on version.

The golden rule is to **retrieve the ID directly from the `INSERT` operation itself**. `SELECT MAX(id)`, `IDENT_CURRENT`, `@@IDENTITY` with triggers, or querying last-ID functions on a different connection can all return the wrong identifier. JDBC `getGeneratedKeys()` is a useful common API, though exact driver behavior must be verified—especially for multi-row inserts and batches. `RETURNING` and `OUTPUT` clauses make it explicit which rows were written.

Auto-generated IDs are not guaranteed to be gapless, do not represent commit order, and do not replace authorization. Rollbacks, failed inserts, conflicts, caching, triggers, and restarts can create gaps. After importing explicit IDs, generators must be resynchronized during a controlled migration. If business rules demand gapless document numbers or globally distributed pre-write IDs, treat that as a separate architectural design problem.

Design schemas with sufficiently wide key types, explicit `PRIMARY KEY` constraints, identity/sequence mechanisms suited to the use case, `RETURNING`/`OUTPUT`/`getGeneratedKeys`, proper connection and transaction boundaries, verified driver behavior, and zero reliance on gapless or commit-ordered IDs. Doing so ensures ID generation and retrieval remain accurate even under concurrency, triggers, batches, and rollbacks.
