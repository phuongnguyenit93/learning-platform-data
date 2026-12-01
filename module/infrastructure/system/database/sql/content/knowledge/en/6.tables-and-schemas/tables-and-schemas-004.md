# Identity, Sequence, and Key-Generation Mechanisms Across DBMSs

When creating a table, we usually want each row to have a unique identifying key without the application having to count numbers manually. Some DBMSs use `IDENTITY` columns, some use `AUTO_INCREMENT`, some provide `SEQUENCE` objects, and SQLite ties number generation to `ROWID`. These mechanisms all solve the need to **supply a new key value**, yet they differ in syntax, lifecycle, transactional behavior, ability to share a generator, and how the generated key is retrieved after `INSERT`.

For example, an application creates a new customer and then needs the newly generated `customer_id` to create an order. If the application manually runs `SELECT MAX(customer_id) + 1`, two concurrent write sessions can pick the same number, leading to duplicate keys. DBMS key-generation mechanisms handle **value allocation** in concurrent environments, though primary keys, constraints, and transactions are still needed to guarantee correctness.

This lesson belongs to the **Tables and Schemas** chapter of Database SQL. Examples are organized by DBMS and **syntax should not be mixed across engines**. The focus is on understanding the models, creating tables, retrieving generated keys, handling data imports, and spotting false assumptions about ID continuity.

## 1. Primary keys and key generators are two different concepts

A **primary key** is a table constraint: the key value must uniquely identify each row and cannot be `NULL`. A **key generator** is the mechanism that supplies new values for the application to put into a key column.

The two mechanisms often appear together:

```sql
-- PostgreSQL 10+:
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name   TEXT NOT NULL
);
```

Here:

- `BIGINT` is the **data type** of the key column.
- `GENERATED ALWAYS AS IDENTITY` instructs the DBMS to **generate default values** for the column using an associated sequence.
- `PRIMARY KEY` is the **uniqueness and non-NULL** constraint applied to the key values.

An identity column does not automatically imply a primary key in every DBMS. In PostgreSQL, an identity declaration by itself **does not guarantee uniqueness**; you must add `PRIMARY KEY` or `UNIQUE` when needed. Conversely, you can have a **non-generated** primary key, such as a country code `'VN'` or a two-column composite key.

### 1.1. Surrogate keys and business keys

| Key type | Meaning | Example | Considerations |
| --- | --- | --- | --- |
| **Surrogate key** | Technical ID carrying no business meaning | `customer_id = 1042` | Convenient for foreign keys; does not replace business constraints |
| **Natural key** | Data that inherently serves as an identifier | Standard country code; governed product code | May change or have specific normalization rules |
| **Composite key** | Combination of multiple columns uniquely identifying a row | `(order_id, product_id)` | Does not necessarily need an extra auto-generated ID column |

For instance, a customer table may use `customer_id` as its primary key while also placing `UNIQUE(email)` if system policy requires unique emails. The identity generator only ensures new key values are dispensed according to its mechanism; it does **not** prevent two customers from sharing an email without the proper constraint.

An increasing key is also **not** proof of creation time, transaction state, or commit order. Those require dedicated timestamp columns and business rules.

## 2. The big picture: Identity, sequence, serial, auto-increment, and ROWID

| Mechanism | Concept | Commonly found in |
| --- | --- | --- |
| **Identity column** | Column declared so the DBMS auto-generates values per options | PostgreSQL, SQL Server, Oracle |
| **Sequence object** | Standalone object dispensing values from a configured numeric series | PostgreSQL, SQL Server, Oracle |
| **`SERIAL` / `BIGSERIAL`** | Legacy PostgreSQL convenience syntax creating an integer column + sequence + `nextval` default | PostgreSQL |
| **`AUTO_INCREMENT`** | Numeric column attribute generating incrementing values | MySQL, MariaDB |
| **`INTEGER PRIMARY KEY` backed by `ROWID`** | Table's integer key becomes an alias for `ROWID` | SQLite |
| **Database/app-generated UUID** | Large-value-space identifier requiring no central counter | Available across systems via functions or libraries |

**Sequence** and **identity** are not complete synonyms. In PostgreSQL, an identity column is **backed by a sequence** managed by the DBMS alongside the column. However, a sequence can also exist independently, be called directly, and serve needs beyond primary keys.

Mental model:

```mermaid
flowchart TD
    A["Application requests INSERT"] --> B{"Is key column given a value?"}
    B -- "No, use DEFAULT" --> C["DBMS key generator"]
    B -- "Yes, if mechanism allows" --> D["Application-supplied value"]
    C --> E["INSERT checks table constraints"]
    D --> E
    E --> F{"Constraints valid?"}
    F -- "Yes" --> G["Store row and return generated key"]
    F -- "No" --> H["INSERT fails"]
```

This diagram illustrates the conceptual flow, not a fixed physical order across all engines. **A value dispensed by a generator can still be wasted** even if the `INSERT` fails; this is an important property analyzed in the transaction section.

## 3. PostgreSQL: `GENERATED ... AS IDENTITY`

PostgreSQL has supported identity columns since version 10, with two common modes:

- `GENERATED ALWAYS AS IDENTITY`: the DBMS actively generates values; supplying a specific value requires explicit override syntax.
- `GENERATED BY DEFAULT AS IDENTITY`: the DBMS generates a value when omitted by the caller; the caller may supply an explicit key directly.

### 3.1. Creating a table and retrieving keys with `RETURNING`

Run in a PostgreSQL practice database:

```sql
CREATE TABLE identity_customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email       TEXT NOT NULL UNIQUE,
    full_name   TEXT NOT NULL
);

INSERT INTO identity_customers (email, full_name)
VALUES ('an@example.test', 'An')
RETURNING customer_id, email, full_name;
```

With a new table and default sequence, the first key is usually `1`. Applications should use **the exact value returned**, rather than assuming it is always 1 or always increments by exactly one from the previous row.

Key distinctions:

```sql
-- Allowed: ask the system to generate an ID.
INSERT INTO identity_customers (email, full_name)
VALUES ('binh@example.test', 'Binh');

-- Allowed: explicitly request the default.
INSERT INTO identity_customers (customer_id, email, full_name)
VALUES (DEFAULT, 'chi@example.test', 'Chi');

-- With GENERATED ALWAYS: supplying a normal explicit ID is rejected.
INSERT INTO identity_customers (customer_id, email, full_name)
VALUES (500, 'dung@example.test', 'Dung');
```

The last case is an **intentional error** example. When you genuinely need to import legacy data carrying existing IDs, PostgreSQL allows a deliberate override:

```sql
INSERT INTO identity_customers (customer_id, email, full_name)
OVERRIDING SYSTEM VALUE
VALUES (500, 'dung@example.test', 'Dung')
RETURNING customer_id;
```

**Warning about sequence state:** Writing an explicit ID such as `500` does not mean the sequence automatically advances to `501`. If the sequence reaches that range later, it can generate an already-existing value and the primary key constraint will raise a duplicate error. During imports, plan to synchronize the key generator afterward.

### 3.2. `BY DEFAULT` mode

```sql
CREATE TABLE identity_imports (
    import_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    source_ref TEXT NOT NULL
);

-- DBMS assigns the value.
INSERT INTO identity_imports (source_ref)
VALUES ('file-a')
RETURNING import_id;

-- Application explicitly supplies a value, which is allowed.
INSERT INTO identity_imports (import_id, source_ref)
VALUES (9000, 'file-legacy')
RETURNING import_id;
```

`BY DEFAULT` suits some import workflows that need to retain legacy IDs; however, because it permits arbitrary IDs to be written, permissions, import procedures, and generator state must be controlled. If normal operations should forbid manual keys, `ALWAYS` communicates that intent more clearly.

### 3.3. Start and increment options

```sql
CREATE TABLE ticket_identity (
    ticket_id BIGINT GENERATED ALWAYS AS IDENTITY (
        START WITH 1000
        INCREMENT BY 5
        MINVALUE 1000
        CACHE 10
        NO CYCLE
    ) PRIMARY KEY,
    title TEXT NOT NULL
);

INSERT INTO ticket_identity (title)
VALUES ('Request A'), ('Request B')
RETURNING ticket_id;
```

With a fresh table, the series is configured to start at `1000` and step by `5`. With `CACHE` or concurrent sessions, do not rely on observing consecutive IDs in commit order. `NO CYCLE` prevents wrapping back to the beginning when values run out; it does not eliminate exhaustion risk nor turn a sequence into a uniqueness constraint.

Common options include:

| Option | Meaning |
| --- | --- |
| `START WITH n` | Starting value when the generator is first used |
| `INCREMENT BY n` | Step size, which may be other than 1 |
| `MINVALUE` / `MAXVALUE` | Bounds of the sequence |
| `CACHE n` | Preallocates a batch of values to reduce allocation overhead; can widen gaps after crashes/session changes |
| `CYCLE` / `NO CYCLE` | Whether to wrap around when hitting a bound |

Do not use `CYCLE` on a primary key that retains historical values unless your design actively handles collisions. Sequences dispense numbers; the `PRIMARY KEY` constraint rejects existing values.

## 4. PostgreSQL: standalone sequences and `nextval`

### 4.1. Creating a sequence and using it in a default value

```sql
CREATE SEQUENCE invoice_no_seq
    AS BIGINT
    START WITH 10000
    INCREMENT BY 1
    CACHE 20
    NO CYCLE;

CREATE TABLE invoices_seq (
    invoice_id BIGINT PRIMARY KEY
        DEFAULT nextval('invoice_no_seq'::regclass),
    description TEXT NOT NULL
);

-- Tie the sequence lifecycle to the column using it.
ALTER SEQUENCE invoice_no_seq OWNED BY invoices_seq.invoice_id;

INSERT INTO invoices_seq (description)
VALUES ('First invoice')
RETURNING invoice_id;
```

`CREATE SEQUENCE` creates an independent schema object. `nextval('invoice_no_seq')` requests the next value and **advances the sequence state**. Each successful call typically consumes a value even if the caller never inserts a row with it. `ALTER SEQUENCE ... OWNED BY ...` creates an ownership link for lifecycle management; it is not a `FOREIGN KEY` constraint.

One sequence can be shared across multiple statements or tables if the design needs a unified number range. Conversely, when each table needs its own generator, each table usually has its own identity or sequence.

### 4.2. `nextval`, `currval`, and `lastval`

```sql
-- Each call requests a new value.
SELECT nextval('invoice_no_seq');

-- Last value obtained by the current session from this sequence.
SELECT currval('invoice_no_seq');

-- Last value obtained by the current session from any sequence.
SELECT lastval();
```

| PostgreSQL function | Meaning | Notes |
| --- | --- | --- |
| `nextval(seq)` | Dispenses the next number | Can introduce gaps in IDs |
| `currval(seq)` | Most recent value dispensed **to the current session** from the specified sequence | Raises an error if the session has not yet called `nextval` on that sequence |
| `lastval()` | Value from the most recent `nextval` call in the session, regardless of sequence | Easy to misread if statements/triggers touch multiple sequences |
| `setval(seq, value[, is_called])` | Sets sequence state | For controlled sync/recovery; not for routine CRUD flows |

PostgreSQL's `currval` is scoped to the **session**, not generically "the key created by the previous `INSERT`." In applications with connection pools, multiple sequences, and triggers, the safest and clearest way is to retrieve the value via:

```sql
INSERT INTO invoices_seq (description)
VALUES ('Next invoice')
RETURNING invoice_id;
```

This value belongs directly to **the row just inserted**, avoiding any guesswork about which sequence was called last.

### 4.3. `SERIAL` / `BIGSERIAL`: legacy syntax

PostgreSQL still supports:

```sql
CREATE TABLE legacy_customers (
    customer_id BIGSERIAL PRIMARY KEY,
    email TEXT NOT NULL UNIQUE
);
```

`BIGSERIAL` is **not a true standalone integer type** like `BIGINT`. It is shorthand syntax telling PostgreSQL to build a `BIGINT NOT NULL` column, an associated sequence, and a `nextval` default. This produces an "auto-increment" effect similar to many identity needs, though metadata and explicit-ID semantics are not identical to `GENERATED ALWAYS AS IDENTITY`.

| PostgreSQL identity | PostgreSQL serial |
| --- | --- |
| Standard SQL `GENERATED ... AS IDENTITY` syntax | PostgreSQL-specific shorthand |
| Sequence linked via the column's identity mechanism | Sequence created with a `DEFAULT nextval(...)` expression |
| `ALWAYS` restricts explicit value writes | Normally permits explicit ID writes |
| Usually preferred for new schemas to express value origin clearly | Common in legacy schemas and existing codebases |

When maintaining older projects, do not mass-convert `SERIAL` to identity just because the two look similar. Check dependencies, privileges, and how the application performs imports or explicit ID writes.

## 5. Sequences and transactions: why can IDs "skip numbers"?

**A sequence's value is not a transactional counter that rolls back.** In PostgreSQL, state changes from `nextval` and `setval` are not undone the way normal table changes are undone on `ROLLBACK`.

Example in a practice environment:

```sql
BEGIN;

INSERT INTO invoices_seq (description)
VALUES ('Will be rolled back')
RETURNING invoice_id;

ROLLBACK;

INSERT INTO invoices_seq (description)
VALUES ('Kept')
RETURNING invoice_id;
```

The row created in the first transaction is rolled back, but the **dispensed number** is generally not reused. Thus, one or more numbers may be missing between two surviving IDs.

Beyond rollbacks, gaps can also occur due to:

- An insert failing on `PRIMARY KEY`, `UNIQUE`, or another constraint after the generator already dispensed a value.
- `INSERT ... ON CONFLICT DO NOTHING` in PostgreSQL evaluating the default before detecting a conflict in many scenarios.
- An application calling `nextval` without using that number to save a row.
- `CACHE` causing preallocated values to be discarded after crashes or session/process changes.
- An administrator modifying the start point, increment, or generator state.

### 5.1. Do not infer row counts from ID ranges

Suppose a table contains IDs `1, 2, 5, 9`. You cannot conclude that the table has 9 rows, that 5 rows were deleted, or that exactly 5 transactions failed. All you know is that the table currently holds 4 rows with those keys.

Count rows with `COUNT(*)`; verify business metrics with business data. **Gaps in auto-generated IDs are normal.**

### 5.2. ID values do not reflect commit order

Consider a schedule with two concurrent sessions:

| Step | Session A | Session B |
| --- | --- | --- |
| 1 | `BEGIN`; receives ID `100` | |
| 2 | Not yet committed | `BEGIN`; receives ID `101` |
| 3 | | `COMMIT` row ID `101` |
| 4 | `COMMIT` row ID `100` | |

Row `101` completes before row `100` despite having a higher ID. With per-session sequence caching, the observed value order across sessions can be even more complex.

Do not use `ORDER BY id DESC` as a guarantee of "most recently committed row." If chronological order is required, define dedicated timestamp, event, or commit-ordering mechanisms; even application-generated timestamps are not automatically identical to commit time.

### 5.3. Can sequences be used for gapless invoice numbers?

Do not default to identity/sequences for **legally required gapless, sequential document numbers**. They optimize concurrent allocation efficiency and do not guarantee a gap-free post-commit series.

If the business requires no skipped numbers or full accountability for every number, design a dedicated model: define when a number is "issued," cancellation states, issuance logs, serialized locking/transactions, and audit rules. In many systems, a document number is a **business field** separate from the technical primary key. Exact design depends on organizational policy and applicable regulations.

## 6. Synchronizing sequences after import, restore, or explicit ID writes

A real-world bug: restored data contains keys higher than the generator's current state.

For example, `identity_imports` has a row with `import_id = 9000` from an explicit import; the sequence might still be ready to dispense `2`, `3`, ... and eventually collide with existing values. Manual adjustment must happen during an **administrative window** with concurrent writes stopped or controlled.

### 6.1. The `setval` mechanism in PostgreSQL

```sql
-- Standalone example of function semantics:
SELECT setval('invoice_no_seq', 20000, true);

-- With INCREMENT BY 1, the next nextval normally returns 20001.
SELECT nextval('invoice_no_seq');
```

The third parameter `is_called` is especially important:

- `setval('some_seq', 20000, true)`: records that `20000` has already been dispensed; the next `nextval` advances by one step.
- `setval('some_seq', 20000, false)`: the next `nextval` returns `20000` itself.

You can locate the sequence linked to a serial/identity column with:

```sql
SELECT pg_get_serial_sequence(
    'identity_imports',
    'import_id'
) AS owned_sequence;
```

In principle, after an import, adjust the generator so the next value **does not conflict with existing keys**. Formulas like `MAX(id) + 1` should only be used during sequence resynchronization **when no concurrent writes are running**, which is completely different from using it to generate keys per `INSERT`.

**Do not blindly run `setval` on a table receiving concurrent writes.** Sequence adjustments in PostgreSQL may not roll back like normal row edits; cached sessions may still hold previously allocated numbers. Account for ownership, increment step, negative values, `MINVALUE`/`MAXVALUE`, potential duplicate keys, and backup/restore procedures before changing a sequence.

### 6.2. `TRUNCATE ... RESTART IDENTITY`

PostgreSQL supports:

```sql
-- Use only on test tables when you want to wipe all data.
TRUNCATE TABLE identity_imports RESTART IDENTITY;
```

`RESTART IDENTITY` resets sequences **owned by columns of the truncated table**; it does not arbitrarily reset standalone sequences in the schema. In PostgreSQL, the sequence restart performed by `TRUNCATE ... RESTART IDENTITY` has its own transactional semantics and rolls back if the truncate is rolled back, unlike normal `nextval`/`setval` behavior.

Because this destroys data, use it only in practice/test demonstrations. On live tables, wiping all data to "fix ID numbers" is the wrong solution and can break foreign keys.

## 7. MySQL/MariaDB: `AUTO_INCREMENT`

MySQL uses the `AUTO_INCREMENT` column attribute. Example on MySQL with InnoDB:

```sql
CREATE TABLE mysql_customers (
    customer_id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    email VARCHAR(255) NOT NULL,
    full_name VARCHAR(100) NOT NULL,
    PRIMARY KEY (customer_id),
    UNIQUE KEY uq_mysql_customers_email (email)
) ENGINE = InnoDB;

INSERT INTO mysql_customers (email, full_name)
VALUES ('an@example.test', 'An');

SELECT LAST_INSERT_ID() AS new_customer_id;
```

Characteristics:

- `AUTO_INCREMENT` is normally attached to an indexed integer column, typically at most one auto-increment column per table.
- If no ID value is provided, the engine assigns a number from the table's generator state.
- `LAST_INSERT_ID()` is **connection-scoped**, preventing another connection from altering the result observed by the current session.
- For multi-row `INSERT`s, `LAST_INSERT_ID()` typically returns **the first auto-generated value** from that statement; do not simply assume it is the last ID.
- `AUTO_INCREMENT` can leave gaps due to conflicts, rollbacks, upserts, allocation modes, and crashes depending on engine/version.

### 7.1. Multi-row inserts and key retrieval

```sql
INSERT INTO mysql_customers (email, full_name)
VALUES
    ('binh@example.test', 'Binh'),
    ('chi@example.test', 'Chi');

SELECT LAST_INSERT_ID() AS first_generated_id;
```

Do not blindly compute the ID set as `first_generated_id + 1`, `+2` across all environments and statement shapes. Multi-row allocation, triggers, auto-increment lock modes, and engine/version settings can invalidate continuity assumptions. Drivers or application APIs should retrieve generated keys for the rows as needed; verify actual driver behavior before relying on it.

### 7.2. Explicit key writes and changing the starting point

```sql
INSERT INTO mysql_customers (customer_id, email, full_name)
VALUES (5000, 'legacy@example.test', 'Legacy data');
```

MySQL usually allows explicit numbers into an `AUTO_INCREMENT` column when no primary key violation occurs. How the next auto-increment value updates depends on the engine and the written value; manual ID writes are not harmless to the automatic counter.

You can set a future auto-increment value:

```sql
ALTER TABLE mysql_customers AUTO_INCREMENT = 10000;
```

This alters schema/generator state, so use it carefully; the engine will not necessarily let the counter drop below the current maximum existing value.

**Distinguish MySQL and MariaDB:** Both use `AUTO_INCREMENT`, while MariaDB also supports standalone sequences in supported versions; do not assume every MariaDB `CREATE SEQUENCE` syntax runs on MySQL.

### 7.3. Do not confuse `LAST_INSERT_ID()` with `MAX(id)`

```sql
-- Wrong in multi-session environments: may see an ID from another writer.
SELECT MAX(customer_id) FROM mysql_customers;

-- Right direction for the INSERT that just generated a key on the same connection:
SELECT LAST_INSERT_ID();
```

`MAX(id)` reports the largest ID currently in the table, not "which row did this session's statement just insert?". Applications should read the key returned by the `INSERT` or provided by the driver.

## 8. Microsoft SQL Server: `IDENTITY(seed, increment)`

SQL Server declares identity with `IDENTITY(seed, increment)`:

```sql
CREATE TABLE dbo.CustomersIdentity (
    CustomerId BIGINT IDENTITY(1, 1) NOT NULL
        CONSTRAINT PK_CustomersIdentity PRIMARY KEY,
    Email NVARCHAR(255) NOT NULL
        CONSTRAINT UQ_CustomersIdentity_Email UNIQUE,
    FullName NVARCHAR(100) NOT NULL
);
```

`IDENTITY(1, 1)` means seed `1` and increment `1`. As in other engines, add `PRIMARY KEY`/`UNIQUE` to enforce uniqueness; `IDENTITY` alone does not replace constraints.

### 8.1. Retrieving IDs with `OUTPUT INSERTED`

```sql
DECLARE @NewCustomers TABLE (CustomerId BIGINT);

INSERT INTO dbo.CustomersIdentity (Email, FullName)
OUTPUT INSERTED.CustomerId INTO @NewCustomers(CustomerId)
VALUES (N'an@example.test', N'An');

SELECT CustomerId FROM @NewCustomers;
```

`OUTPUT INSERTED.CustomerId` binds returned keys directly to the rows created by that `INSERT` statement; this works cleanly for multiple rows. SQL Server also offers `SCOPE_IDENTITY()` for the last identity generated in the **current scope** of the session, though you must understand scope boundaries, triggers, and cases where no identity was generated.

Avoid confusion:

| Way to get ID in SQL Server | Meaning |
| --- | --- |
| `SCOPE_IDENTITY()` | Last identity generated in the current scope |
| `@@IDENTITY` | Last identity generated in the session, including operations inside triggers in another scope |
| `IDENT_CURRENT('table')` | Last identity value for the specified table, **not scoped to the current session** |
| `OUTPUT INSERTED.Id` | ID value(s) of the row(s) created by the executing statement |

In applications, `OUTPUT INSERTED...` is generally clearer when tying exact IDs to records of the current statement. Never use `IDENT_CURRENT` to "find the ID I just created" in multi-connection environments.

### 8.2. Importing data with explicit IDs

SQL Server requires enabling manual identity insertion mode:

```sql
SET IDENTITY_INSERT dbo.CustomersIdentity ON;

INSERT INTO dbo.CustomersIdentity
    (CustomerId, Email, FullName)
VALUES
    (500, N'legacy@example.test', N'Legacy data');

SET IDENTITY_INSERT dbo.CustomersIdentity OFF;
```

Only **one table per session** can have `IDENTITY_INSERT ON` at a time. If an insert errors before `OFF` runs, the session may remain in that state; import pipelines must handle errors and ensure the mode is turned off when finished. Writing an explicit ID can shift the current identity value if the new ID is higher, depending on state.

To inspect or reseed the current identity, SQL Server provides `DBCC CHECKIDENT`. This is an administrative operation requiring careful inspection of data and concurrency, not a substitute for standard key generation.

### 8.3. SQL Server also has standalone `SEQUENCE`

```sql
CREATE SEQUENCE dbo.InvoiceNumberSeq
    AS BIGINT
    START WITH 1000
    INCREMENT BY 1
    CACHE 20
    NO CYCLE;

CREATE TABLE dbo.InvoicesFromSequence (
    InvoiceId BIGINT NOT NULL
        CONSTRAINT DF_InvoicesFromSequence_Id
        DEFAULT (NEXT VALUE FOR dbo.InvoiceNumberSeq),
    Description NVARCHAR(255) NOT NULL,
    CONSTRAINT PK_InvoicesFromSequence PRIMARY KEY (InvoiceId)
);

INSERT INTO dbo.InvoicesFromSequence (Description)
VALUES (N'Invoice A');
```

`NEXT VALUE FOR` retrieves the sequence's next value. SQL Server sequences are managed independently of any single table, making them suitable for shared generators; gaps can still appear from rollbacks, errors, and caching.

## 9. Oracle Database: `IDENTITY` and `SEQUENCE.NEXTVAL`

Oracle has long supported sequences; starting with Oracle Database 12c, you can declare identity columns. Example:

```sql
CREATE TABLE oracle_customers (
    customer_id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR2(255) NOT NULL UNIQUE,
    full_name VARCHAR2(100) NOT NULL
);

INSERT INTO oracle_customers (email, full_name)
VALUES ('an@example.test', 'An');
```

Oracle supports `GENERATED ALWAYS`, `GENERATED BY DEFAULT`, and `GENERATED BY DEFAULT ON NULL`. The `ON NULL` variant generates a number even when the caller explicitly passes `NULL`, whereas plain `BY DEFAULT` applies when the column is omitted. Verify exact version and semantics when building cross-database applications.

### 9.1. Standalone sequences

```sql
CREATE SEQUENCE oracle_invoice_seq
    START WITH 1000
    INCREMENT BY 1
    CACHE 20
    NOCYCLE;

CREATE TABLE oracle_invoices (
    invoice_id NUMBER PRIMARY KEY,
    description VARCHAR2(255) NOT NULL
);

INSERT INTO oracle_invoices (invoice_id, description)
VALUES (oracle_invoice_seq.NEXTVAL, 'Invoice A');
```

`oracle_invoice_seq.NEXTVAL` dispenses the next number. `oracle_invoice_seq.CURRVAL` reads the most recent number dispensed to the **current session**, after that session has called `NEXTVAL`. Gap and transaction behavior follows the general principle: a dispensed number does not automatically revert when a table operation rolls back.

### 9.2. Retrieving newly created keys with `RETURNING INTO`

Oracle supports `RETURNING ... INTO`. PL/SQL block example:

```sql
DECLARE
    v_customer_id NUMBER;
BEGIN
    INSERT INTO oracle_customers (email, full_name)
    VALUES ('binh@example.test', 'Binh')
    RETURNING customer_id INTO v_customer_id;

    DBMS_OUTPUT.PUT_LINE('Created ID: ' || v_customer_id);
END;
/
```

The `/` line is an execution marker in Oracle tools such as SQL*Plus/SQLcl; it is not general SQL syntax. In applications, drivers may support output bind variables or generated-keys APIs. Do not replace `RETURNING` with `SELECT MAX(customer_id)`.

## 10. SQLite: `ROWID`, `INTEGER PRIMARY KEY`, and `AUTOINCREMENT`

SQLite uses its own model. In a standard *rowid table*, each row has a 64-bit signed integer `ROWID`. A column declared exactly as `INTEGER PRIMARY KEY` normally becomes an **alias for ROWID**.

```sql
CREATE TABLE sqlite_customers (
    customer_id INTEGER PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL
);

INSERT INTO sqlite_customers (email, full_name)
VALUES ('an@example.test', 'An');

SELECT last_insert_rowid() AS new_customer_id;
```

If `customer_id` is omitted or `NULL` is passed in eligible cases, SQLite picks an unused ROWID using its algorithm. Under the default mechanism, after certain rows are deleted, older ROWIDs **may be reused**, particularly if the largest value was deleted.

### 10.1. When to add `AUTOINCREMENT`?

```sql
CREATE TABLE sqlite_events (
    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
    message TEXT NOT NULL
);
```

SQLite's `AUTOINCREMENT` changes the ROWID selection algorithm to **prevent reusing ROWIDs that were previously committed in the same table**. It does not guarantee consecutive numbers, does not prevent gaps, and adds extra overhead to track the highest value ever used. Therefore, **do not automatically add `AUTOINCREMENT` to every SQLite table**.

Key points to remember:

- `INTEGER PRIMARY KEY` aliases `ROWID` in standard rowid tables; `BIGINT PRIMARY KEY` does not trigger that exact mechanism.
- `AUTOINCREMENT` is only valid on an `INTEGER PRIMARY KEY` of a rowid table; it cannot be used on `WITHOUT ROWID` tables.
- `last_insert_rowid()` returns the most recent ROWID created on the **same connection**, with nuances around triggers and shared connections. Never use it to find an ID created by another connection.
- SQLite has supported `RETURNING` since version 3.35.0, allowing direct retrieval of new keys in the `INSERT` statement.

Example on supported versions:

```sql
INSERT INTO sqlite_customers (email, full_name)
VALUES ('binh@example.test', 'Binh')
RETURNING customer_id;
```

SQLite has no standalone `CREATE SEQUENCE` syntax like PostgreSQL/Oracle/SQL Server. If an application needs a shared generator across multiple tables, it must design a mechanism suited to SQLite's transaction and locking model.

## 11. Quick comparison of key creation and retrieval across DBMSs

| DBMS | Common key declaration | Retrieving ID tied to INSERT | Notes |
| --- | --- | --- | --- |
| **PostgreSQL** | `BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY` | `INSERT ... RETURNING id` | Identity backed by sequence; `SERIAL` is legacy syntax |
| **MySQL/InnoDB** | `BIGINT AUTO_INCREMENT PRIMARY KEY` | `LAST_INSERT_ID()` on the same connection or driver API | Do not assume every multi-row INSERT produces a contiguous range |
| **SQL Server** | `BIGINT IDENTITY(1,1) PRIMARY KEY` | `OUTPUT INSERTED.Id`; or `SCOPE_IDENTITY()` depending on context | Also has standalone `SEQUENCE` with `NEXT VALUE FOR` |
| **Oracle** | `NUMBER GENERATED ... AS IDENTITY PRIMARY KEY` | `RETURNING id INTO ...` | Sequences use `seq.NEXTVAL`; identity available since 12c |
| **SQLite** | `INTEGER PRIMARY KEY` | `INSERT ... RETURNING id` (3.35+) or `last_insert_rowid()` | `AUTOINCREMENT` is an optional mode with extra overhead |

This table only summarizes common patterns; it does not replace checking your specific version and driver. Features like `RETURNING`, batch inserts, and generated-key behavior can vary by version or driver.

## 12. Inserting parent then child rows: how to retrieve the key properly?

Problem: create a customer and immediately create an order referencing the newly generated customer key. In PostgreSQL:

```sql
CREATE TABLE parent_customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL UNIQUE
);

CREATE TABLE child_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES parent_customers(customer_id),
    placed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Both can run in the same transaction, passing the key from the parent creation step. In PostgreSQL, a CTE with `INSERT ... RETURNING` lets you pass the key between two operations in **one SQL statement**:

```sql
WITH new_customer AS (
    INSERT INTO parent_customers (email)
    VALUES ('new@example.test')
    RETURNING customer_id
)
INSERT INTO child_orders (customer_id)
SELECT customer_id
FROM new_customer
RETURNING order_id, customer_id, placed_at;
```

This creates one customer and one related order. If the child insert fails due to a constraint, row changes within that statement are rolled back according to PostgreSQL statement/transaction semantics; **dispensed sequence numbers may still leave gaps**.

Real-world applications usually involve more business steps and need explicit transaction management:

```text
BEGIN TRANSACTION
    INSERT customer → receive customer_id
    INSERT order using customer_id
    INSERT order details using order_id
COMMIT

If a step fails:
    ROLLBACK table changes of the transaction
    (Dispensed IDs are not necessarily reused)
```

**Principle:** Obtain the generated key directly from the executing `INSERT` statement or driver API, then pass it to the child table. Never read `MAX(id)` or guess the next number to build relationships.

## 13. Java/JDBC applications retrieving generated keys

For Java applications, JDBC provides `getGeneratedKeys()`. Conceptual example with the PostgreSQL `parent_customers` table above:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

public class CustomerRepository {
    public long createCustomer(Connection connection, String email)
            throws SQLException {

        String sql = "INSERT INTO parent_customers (email) VALUES (?)";

        try (PreparedStatement statement = connection.prepareStatement(
                sql, Statement.RETURN_GENERATED_KEYS)) {

            statement.setString(1, email);

            int changed = statement.executeUpdate();
            if (changed != 1) {
                throw new SQLException("Expected one inserted customer");
            }

            try (ResultSet keys = statement.getGeneratedKeys()) {
                if (!keys.next()) {
                    throw new SQLException("No generated key returned");
                }
                return keys.getLong(1);
            }
        }
    }
}
```

Some drivers allow specifying column names via `prepareStatement(sql, new String[] {"customer_id"})` to avoid ambiguity when multiple columns are returned. In PostgreSQL, applications can also use `INSERT ... RETURNING customer_id` and read the result through the query API. Support and return shape of `getGeneratedKeys()` depend on the driver, so test with your exact driver version.

When creating parent and child together, the service layer should manage **one transaction** spanning both operations. Also watch connection pooling: any "last ID of the session" function is only reliable when called on the **exact same connection** as the preceding `INSERT`.

### 13.1. Why not self-generate with `MAX(id) + 1`?

Two transactions can interleave as follows:

```text
T1: SELECT MAX(id) → 100
T2: SELECT MAX(id) → 100
T1: INSERT id = 101 → succeeds
T2: INSERT id = 101 → duplicate key or conflict
```

Using a sequence/identity avoids having two sessions independently choose the same "maximum value + 1" without synchronization. For application-generated IDs, use an algorithm explicitly designed for collision avoidance; adding `SELECT MAX` alone is insufficient.

## 14. When to choose identity, standalone sequence, or UUID?

No single mechanism fits every problem. Start from key properties and deployment requirements.

| Need | Selection direction | Reason |
| --- | --- | --- |
| Auto-incrementing numeric surrogate primary key for one table | Engine-appropriate identity/auto-increment/ROWID | Simple syntax, tightly integrated with INSERT |
| One number generator shared across multiple tables or a custom workflow | Standalone sequence (if supported by engine) | Can be called directly, configured, and shared |
| Import needing to preserve legacy IDs | Controlled override mode + state synchronization | Preserves relationships among legacy data |
| Generating IDs before writing to the database or across multiple services | UUID or managed distributed ID algorithm | Reduces reliance on a single centralized number issuer |
| Structured business codes with dedicated issuance rules | Business code field + dedicated issuance controller | Separates business semantics from internal keys |
| Clear creation/transaction ordering needed | Timestamp/event columns and dedicated ordering policy | Incrementing IDs do not reliably reflect commit order |

### 14.1. UUID is not just a "random identity"

UUIDs have a vast value space and can be generated prior to insertion. For instance, PostgreSQL offers `gen_random_uuid()` in supported environments:

```sql
CREATE TABLE uuid_customers (
    customer_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email TEXT NOT NULL UNIQUE
);

INSERT INTO uuid_customers (email)
VALUES ('uuid@example.test')
RETURNING customer_id;
```

UUIDs have an extremely low collision probability with proper generators, though not zero; `PRIMARY KEY` remains the constraint enforcing table uniqueness. UUID v4 is random, whereas UUID v7 embeds a timestamp component per its specification; ordering properties and availability depend on libraries/DBMSs.

Do not assume a UUID serves as a secret or authorization check: any ID exposed in an API must still enforce user- and object-level access control.

### 14.2. Cases requiring distributed numeric IDs

Some systems use numeric ID algorithms such as Snowflake-style IDs, combining a timestamp, node ID, and local sequence counter. These allow multiple services to generate IDs without hitting a single shared sequence, but require managing **node ID collisions**, **system clocks**, **clock rollback**, **bit widths**, and **allocation rates**. This is a dedicated distributed design, not a built-in feature of `IDENTITY` or `AUTO_INCREMENT`.

If a system runs on a single relational database, identity columns usually cover surrogate-key needs. Introduce distributed generators only when key-allocation scope and availability explicitly demand them.

## 15. Uniqueness constraints, numeric ranges, and generator lifecycle

### 15.1. Avoiding ID exhaustion

A 32-bit signed `INTEGER` tops out around 2.1 billion positive numbers in common implementations. For high write throughput or long-lived tables, consider 64-bit `BIGINT` at design time. Exact limits also depend on configured bounds, step size, and engine storage.

Do not assume `BIGINT` can "never run out." If a series sets `MAXVALUE`, uses `CYCLE`, or wastes large blocks of numbers, monitor range consumption. Migrating from `INT` to `BIGINT` once many foreign keys depend on it can be a complex migration.

### 15.2. Identity does not replace `UNIQUE` and `FOREIGN KEY`

```sql
-- PostgreSQL:
CREATE TABLE customer_addresses (
    address_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES parent_customers(customer_id),
    address_line TEXT NOT NULL
);
```

`address_id` is the address's ID. `customer_id` is a foreign key; it **must take the value of a genuinely existing customer**. Making `customer_id` in the address table an identity column would generate new numbers that no longer point to the right customer.

### 15.3. Privileges on sequences

Sequences are separately permissioned objects in DBMSs that support them. In PostgreSQL, privileges such as `USAGE`, `SELECT`, and `UPDATE` govern different sequence operations; table write permission does not mean every standalone sequence privilege is automatically granted as the application expects. When an `INSERT` calling `nextval` hits a permission error, check privileges on both the table and the associated sequence.

Applications generally need only minimal privileges to insert and obtain keys; privileges to alter state via `setval` or change `START WITH` should be restricted to authorized admin/migration roles.

### 15.4. Renaming tables, dropping tables, and dependencies

An identity column typically has an engine-managed sequence attached. A standalone sequence can outlive the table using it if no ownership/dependency link is established. When writing migrations:

- Distinguish **the table owning a sequence** from tables that merely **reference a sequence**.
- Check whether a sequence is shared across multiple tables or processes.
- Never drop or reset a sequence solely because its name resembles a table name.
- Have a data recovery plan and coordinate schema changes with active writing sessions.

## 16. Common misconceptions

| Common misconception | Reality |
| --- | --- |
| "Having identity guarantees no duplicates." | Appropriate primary/unique constraints are still needed; explicit IDs, state resets, or `CYCLE` can still cause collisions. |
| "Rollback must return the number." | Sequences and most generators do not guarantee restoring dispensed values; gaps are normal. |
| "ID 200 always committed after ID 199." | Allocation time is not commit time, especially with concurrent transactions. |
| "Deleting rows allows reusing IDs." | Depends on engine and mechanism; never build business assumptions on reuse. |
| "`SELECT MAX(id)` gives the ID I just inserted." | It may belong to another session and is not tied to the current INSERT. |
| "PostgreSQL's `SERIAL` is a numeric type." | It is convenience syntax creating an integer column + sequence + default. |
| "Identity and sequence are always identical." | Identity is a column property; a sequence can be an independent number-dispensing object. |
| "Adding `CACHE` guarantees speed with gapless numbers." | Caching can create larger gaps and affect observed ordering across sessions. |
| "`AUTO_INCREMENT` works the same everywhere." | MySQL, SQL Server, PostgreSQL, Oracle, and SQLite have distinct syntax and detailed semantics. |
| "An incrementing number is enough for an invoice number." | Document numbers have separate issuance/audit requirements; do not conflate with technical keys. |
| "If an ID is unguessable, authorization checks aren't needed." | Access control must remain independent of ID format. |

## 17. Practice: from table definitions to handling scenarios

The exercises below use PostgreSQL unless noted otherwise. Each exercise develops reasoning around key-generation mechanics, not just syntax memorization.

### Exercise 1 — Designing a primary key for an orders table

Requirement: each order has an auto-generated 64-bit numeric key; the business order code column must be unique; codes may contain letters and digits.

A suitable design:

```sql
CREATE TABLE shop_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_code TEXT NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Explanation: `order_id` is the technical key; `order_code` is the business code. The two columns can have separate lifecycles and controls. `UNIQUE` on the business code prevents duplicate codes, which identity alone cannot prevent.

### Exercise 2 — Which statement retrieves the right new key?

Suppose multiple sessions insert customers concurrently. Compare:

```sql
-- A: only reads the largest existing ID
SELECT MAX(customer_id) FROM identity_customers;

-- B: creates the record and returns its exact ID
INSERT INTO identity_customers (email, full_name)
VALUES ('ha@example.test', 'Ha')
RETURNING customer_id;
```

**Answer:** B directly returns the key of the newly inserted row. A does not identify which ID belongs to the current session, can be skewed by other sessions, and mishandles uncommitted or deleted rows.

### Exercise 3 — Why is an ID skipped after `ROLLBACK`?

```sql
BEGIN;

INSERT INTO identity_imports (source_ref)
VALUES ('test-rollback')
RETURNING import_id;

ROLLBACK;
```

**Answer:** The row is discarded; the identity value dispensed by the sequence may still remain consumed. `SELECT COUNT(*)` gives the remaining row count. There is no requirement for surviving rows' keys to be contiguous.

### Exercise 4 — Importing a large key into `BY DEFAULT`

```sql
INSERT INTO identity_imports (import_id, source_ref)
VALUES (15000, 'from-archive');
```

**Question:** Will the next generated value definitely be `15001`?

**Answer:** No. Writing an explicit ID may not advance the underlying sequence to the imported value. An import workflow needs a generator resynchronization step after controlling concurrent writes. The primary key constraint protects against duplicates, but if the generator hits an existing ID, writes will fail.

### Exercise 5 — Distinguishing identity from a shared sequence

Requirement: two different tables must have their own technical IDs, yet a system needs one shared reference number series across tasks in both tables. Which design should you pick?

**Suggested answer:** Each table still uses its own identity for its primary key; if the shared reference number only needs to be **a technical series that permits gaps**, it can be drawn from a shared standalone sequence (if supported by the engine). If the "reference number" is a business code that must be gapless or audited, a sequence alone cannot be chosen without analyzing requirements.

### Exercise 6 — Does SQLite need `AUTOINCREMENT`?

A SQLite table only needs a unique integer ID for currently existing rows, with no requirement prohibiting reuse of previously seen IDs. Declare:

```sql
CREATE TABLE notes (
    note_id INTEGER PRIMARY KEY,
    body TEXT NOT NULL
);
```

**Answer:** The form above is usually sufficient. Only consider `AUTOINCREMENT` if there is a specific requirement never to reuse previously committed ROWIDs; accept the extra overhead and note it still does not ensure consecutive IDs.

### Exercise 7 — Analyzing the order of two transactions

Transaction A receives `200`; transaction B receives `201`. B commits first; A commits later. `ORDER BY id DESC LIMIT 1` returns B. Can you conclude B is the most recently committed transaction?

**Answer:** No. The ID reflects part of the key allocation process, not commit order. In this example, A committed later despite having a smaller ID.

### Exercise 8 — Protecting a parent–child creation flow

Design the steps required when creating a customer, an order, and order line items:

1. Start a business transaction.
2. Create the customer and capture `customer_id` from the `INSERT` statement or driver API.
3. Create the order using that `customer_id`, capturing the generated `order_id`.
4. Create order details using that `order_id`.
5. `COMMIT` when all operations succeed; on error, `ROLLBACK` the table changes.

**Answer:** This flow protects relational consistency between parent and child tables. It does **not** require sequences to return numbers on rollback and does not rely on `MAX(id)`.

## 18. Methodology for selecting and operating key generators

When designing a new table, ask these questions in order:

1. **Is the value a technical key or a business code?** Never conflate the two when a business code has its own format, issuance rules, or lifecycle.
2. **What is the scope of uniqueness?** Single table, multiple tables, single database, multiple databases, or multiple services? Database constraints must match the scope they can actually enforce.
3. **Who allocates the value?** Does the database assign it at `INSERT`, or must the application generate it ahead of time to attach across systems?
4. **Are gaps acceptable?** For technical surrogate primary keys, they usually should be; if not, design a dedicated business/audit workflow.
5. **Is the numeric type large enough?** Consider allocation rate, lifespan, step size, cache, wasted numbers, and type capacity.
6. **How is the key retrieved after INSERT?** Prefer `RETURNING`/`OUTPUT`/driver APIs suited to the engine, statement, and connection.
7. **Are there explicit-ID import or restore flows?** Plan generator resynchronization and constraint checks during maintenance windows.
8. **Are privileges and ownership clear?** Restrict permissions to create, alter, reset sequences, and run migrations.
9. **When is changing the mechanism permitted?** Moving from `SERIAL` to identity, `INT` to `BIGINT`, or to UUID requires assessing foreign keys, existing data, APIs, and dependent services.

Good design is usually straightforward: **a clear primary key**, **key values supplied by an appropriate generator**, **INSERT returning the exact ID of the row just created**, and **constraints validating data correctness**. Identity, sequence, auto-increment, and ROWID differ in how values are dispensed; preserving table relationships, understanding transactions, and separating technical keys from business codes remain the responsibility of data design.
