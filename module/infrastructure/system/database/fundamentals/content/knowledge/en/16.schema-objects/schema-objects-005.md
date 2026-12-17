# Sequences and Identifier Generation Mechanisms

> **Chapter:** Schema Objects  
> **Scope:** `DATABASE_FUNDAMENTALS` — building foundations in database management systems, relational and non-relational models, table structures, keys and integrity constraints, normalization, SQL fundamentals, transactions, concurrency, indexing, and principles for selecting, connecting, and operating data stores.

## 1. Why Do We Need an Identifier Generation Mechanism?

A `customers` table needs a stable identifier for each customer. An `orders` table needs a distinct order ID. If the application computes the next ID itself by reading the current maximum number and adding one:

```sql
SELECT MAX(order_id) + 1
FROM orders;
```

then two nearly simultaneous requests can read the exact same maximum value and compute the exact same new ID. One request may fail due to a primary key collision; without a uniqueness constraint, the data itself can become corrupted.

Databases provide **sequences** to dispense values according to a deterministic rule. Multiple sessions can request the next value concurrently without manually coordinating by reading the table and adding one.

For example, an ascending sequence might dispense:

```text
1000, 1001, 1002, 1003, 1004, ...
```

A table can use these values as a **surrogate key**, such as `order_id` or `invoice_id`. A sequence supplies values; **PRIMARY KEY / UNIQUE is the constraint that protects data uniqueness**.

Three concepts must be distinguished:

- **Identifier:** a value used to identify a record or object.
- **Sequence:** a schema object dedicated to dispensing sequential values.
- **Key constraint:** a DBMS rule enforced on a column or column combination to protect uniqueness and row identity.

### Learning Objectives

After this lesson, you will be able to:

1. Explain what a sequence is and why `MAX(id) + 1` should not be used to assign IDs in concurrent applications.
2. Create, configure, invoke, and manage sequences using SQL.
3. Distinguish `nextval`, `currval`, `lastval`, and `setval` in PostgreSQL.
4. Distinguish standalone sequences, `SERIAL`, and `IDENTITY` columns.
5. Safely retrieve newly generated IDs from the write operation's output.
6. Explain why sequences can have gaps and do not guarantee commit ordering or unbroken series.
7. Understand the effects of `CACHE`, `CYCLE`, range limits, permissions, and concurrency.
8. Choose suitable identifier mechanisms, handle data imports, and operate sequences as systems scale.

## 2. A Sequence Is a Schema Object

A **sequence** is a stateful database object that tracks its current value and rules for producing the next value. In PostgreSQL, a sequence can be created independently of any table and called via functions such as `nextval()`.

A sequence typically has these properties:

| Property | Meaning |
|---|---|
| Name and schema | Identifies the sequence object within the database |
| Numeric type | E.g., `smallint`, `integer`, or `bigint` |
| `START WITH` | Starting value |
| `INCREMENT BY` | Step size (positive or negative) |
| `MINVALUE` | Minimum permitted value |
| `MAXVALUE` | Maximum permitted value |
| `CACHE` | Number of values preallocated to reduce access overhead |
| `CYCLE` / `NO CYCLE` | Whether to wrap around to the beginning upon hitting the limit |
| Called state | Distinguishes an uncalled start state from already-dispensed values |

A sequence is a **schema object**, not an ordinary data row. Calling a sequence does not require inserting a temporary record into an application table. It can be used in column `DEFAULT` expressions, SQL statements, stored procedures, or dedicated ID-allocation flows.

### 2.1. A sequence and an ID column are two different things

For example:

- `public.order_id_seq` is the sequence.
- `public.orders.order_id` is the column storing each order's ID.
- `PRIMARY KEY (order_id)` is the primary key constraint.
- `DEFAULT nextval('public.order_id_seq')` is the mechanism pulling a sequence value when no ID is supplied.

One sequence can supply values to one or multiple columns, though sharing a sequence across multiple tables causes them to share one numbering stream. That may fit system-wide IDs, yet is usually unnecessary when each table has its own identifier.

### 2.2. Sequences do not automatically enforce uniqueness

Suppose a sequence has dispensed 100, 101, 102. If an application later inserts `order_id = 101` manually, the sequence does not stop the column from accepting the duplicate value. If the column has `PRIMARY KEY` or `UNIQUE`, the DBMS rejects the duplicate row; otherwise, duplicate data can occur.

**Sequences generate values; constraints protect data.** The two mechanisms complement each other rather than replacing one another.

## 3. Creating and Using Sequences in PostgreSQL

This lesson uses **PostgreSQL** syntax for illustration. Other DBMSs have their own syntax and rules for creating and invoking sequences.

### 3.1. Creating an ascending sequence

```sql
CREATE SEQUENCE public.order_id_seq
    AS BIGINT
    START WITH 1000
    INCREMENT BY 1
    MINVALUE 1000
    NO MAXVALUE
    CACHE 20
    NO CYCLE;
```

Explanation:

- The sequence uses the `BIGINT` type.
- The first value dispensed is 1000.
- Each subsequent call increments by 1.
- Values cannot go below 1000.
- `NO MAXVALUE` uses the default maximum bound for the numeric type.
- `CACHE 20` lets the DBMS preallocate a batch of values to reduce allocation overhead.
- `NO CYCLE` prevents wrapping back to the start upon reaching the limit.

For an ascending sequence, if it hits the maximum limit without `CYCLE`, the next call raises an error rather than wrapping around.

### 3.2. Retrieving the next value with nextval

```sql
SELECT nextval('public.order_id_seq');
```

The first call on the new sequence returns 1000. Subsequent calls return 1001, 1002, 1003... assuming no other sessions or administrative actions modify sequence state.

Every call to `nextval()` **consumes a new value**. To inspect the value already obtained in the current session without advancing the sequence, use `currval()`.

### 3.3. Using a sequence as a column DEFAULT

```sql
CREATE TABLE public.orders (
    order_id BIGINT NOT NULL
        DEFAULT nextval('public.order_id_seq'),
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (order_id)
);
```

When inserting an order without specifying `order_id`:

```sql
INSERT INTO public.orders (customer_id)
VALUES (42);
```

The DBMS invokes `nextval('public.order_id_seq')` via the default expression and stores the value in `order_id`.

To retrieve the newly generated ID, prefer:

```sql
INSERT INTO public.orders (customer_id)
VALUES (42)
RETURNING order_id;
```

`RETURNING` returns the ID of the exact row inserted in the same operation. This is the clearest and most reliable approach in PostgreSQL.

### 3.4. Binding sequence lifecycle to a column

A standalone sequence like the one above is not initially tied to a column's lifecycle. You can declare ownership:

```sql
ALTER SEQUENCE public.order_id_seq
    OWNED BY public.orders.order_id;
```

When a sequence is owned by a column, the DBMS records the schema dependency. For example, when the owning column or table is dropped, the owned sequence is managed alongside that dependency lifecycle. Understand this relationship before running `DROP TABLE` or `DROP SEQUENCE`.

**Note:** The sequence name in the `DEFAULT` expression and the linked sequence object must stay consistent. Do not drop a sequence used in a column's default without updating the schema or handling dependencies.

## 4. Key Sequence Functions in PostgreSQL

PostgreSQL provides common functions for dispensing and inspecting sequence values.

### 4.1. nextval: dispense a new value

```sql
SELECT nextval('public.order_id_seq');
```

- Returns the next configured value.
- Advances sequence state.
- Can be called concurrently by many sessions; the DBMS ensures each call receives a distinct value per sequence rules.
- Does not wait for an application table row to commit.

`nextval` is the primary operation for generating new values.

### 4.2. currval: inspect the most recent value for a sequence in the session

```sql
SELECT currval('public.order_id_seq');
```

`currval` returns the most recent value that **the current session** obtained from the specified sequence via `nextval`. If the session has not yet called `nextval` on that sequence, PostgreSQL raises an error because no current session value exists.

One session may hold sequence value 1002 while another session has already been dispensed 1003 or 1004. `currval` in the first session still reflects the value that session itself most recently obtained, not the global latest value.

### 4.3. lastval: most recently called sequence in the session

```sql
SELECT lastval();
```

`lastval()` returns the value from whichever sequence the current session **called `nextval` on most recently**. It takes no sequence name.

This can cause mistakes if another statement, trigger, or side operation invoked a different sequence after your primary ID was generated. When you need the value of a specific sequence, `currval('sequence_name')` is clearer; during PostgreSQL inserts, `RETURNING` is usually even better.

### 4.4. setval: adjust sequence state

`setval` resets sequence state, typically during maintenance or post-import synchronization. Syntax:

```sql
SELECT setval('public.order_id_seq', 1500);
```

With two arguments, the sequence is marked as already called at 1500; the next `nextval` will dispense the following value per increment, e.g., 1501 if `INCREMENT BY 1`.

The three-argument form specifies the `is_called` flag explicitly:

```sql
-- Set state to 1500 and mark it as not yet called:
SELECT setval('public.order_id_seq', 1500, false);
```

When `is_called = false`, the next `nextval` returns the exact value set—1500 in this example. This distinction is vital when initializing or syncing ranges.

**Operational warning:** `setval` changes sequence state immediately, and that change is not rolled back like a regular table update if a transaction rolls back. Only authorized personnel who understand current data should adjust sequences; never run it arbitrarily on a system experiencing concurrent writes.

### 4.5. Function comparison

| Function | Purpose | Dispenses a new value? | State scope |
|---|---|---:|---|
| `nextval(seq)` | Obtain the next value | Yes | Entire sequence |
| `currval(seq)` | Inspect the session's last value from that sequence | No | Current session |
| `lastval()` | Inspect the value from the session's most recently called sequence | No | Current session |
| `setval(seq, value)` | Set sequence state value | Not a normal dispensing call | Entire sequence |
| `setval(seq, value, false)` | Set state so the next call returns `value` itself | Not a normal dispensing call | Entire sequence |

## 5. Sequences in Transactions: Why Do Gaps Occur?

A common misconception is thinking obtained IDs are returned if a transaction rolls back. In PostgreSQL, **values dispensed by `nextval` are not rolled back when a transaction aborts**.

### 5.1. Rollback still consumes numbers

```sql
BEGIN;

SELECT nextval('public.order_id_seq');

ROLLBACK;
```

Suppose `nextval` returned 1005. Even though the transaction rolls back, the sequence has advanced. The next call can dispense 1006 (ignoring other sessions or caching in a simple example).

The reason: sequences are designed for low-overhead concurrent allocation, not to participate in rollbacks like ordinary table rows. Reclaiming an issued number could cause conflicts if another session already acquired and used subsequent values.

### 5.2. Common causes of gaps

- A transaction acquires an ID and then rolls back.
- An insert fails after the default expression already called `nextval`.
- `INSERT ... ON CONFLICT DO NOTHING` may still consume sequence values before detecting the conflict.
- A row is created and later deleted.
- The sequence uses `CACHE` and the DBMS stops abnormally, skipping preallocated unused values on restart.
- An administrator runs `setval` or modifies sequence settings.
- An application fetches a value ahead of time and never uses it to write a record.

**Gaps do not prove data was lost.** They are a normal characteristic of sequences.

### 5.3. Do not use sequences for strictly gapless document numbers

Sequences fit technical keys requiring uniqueness, yet **do not guarantee a continuous, gap-free series**. If legal or audit rules demand strictly sequential document numbers under specific rules, analyze the exact requirements, numbering scope, cancellation handling, and serialized transaction design. Never use a standard sequence and assume it guarantees zero gaps.

Also distinguish:
- **Technical ID:** used to reference records; gaps are acceptable.
- **Business document number:** may follow specialized issuance, voiding, and audit rules.
- **Chronological order:** a sequence is not a clock and does not guarantee commit order.

## 6. Sequences and Concurrency

A major reason to use sequences is that multiple transactions can request IDs simultaneously.

### 6.1. Two sessions requesting values

Suppose the sequence is near 2000:

```text
Session A                 Sequence                  Session B
    |                         |                         |
    |---- nextval() --------->|                         |
    |<------- 2000 -----------|                         |
    |                         |<-------- nextval() -----|
    |                         |--------- 2001 --------->|
    |                         |                         |
    |---- INSERT order 2000   |   INSERT order 2001 ----|
```

Each `nextval` call issues a distinct value without requiring two sessions to read `MAX(id)` and compute values manually. This is the sequence's safe concurrent allocation mechanism.

### 6.2. Allocation order differs from commit order

Suppose:

1. Transaction A gets ID 2002 and performs further work.
2. Transaction B gets ID 2003 and commits first.
3. Transaction A commits later.

As a result, row ID 2003 may become visible as committed before row ID 2002. Therefore:

> **Increasing IDs do not equate to commit order or business order.**

Do not rely on `ORDER BY id` as absolute proof of creation time or payment time. When business ordering is required, store appropriate timestamps/events and define explicit sorting rules; timestamps must also consider clock sources and precision.

### 6.3. Sequences do not eliminate the need for a primary key

Even when a sequence issues distinct values, the ID column should still declare:

```sql
PRIMARY KEY (order_id)
```

This constraint protects data when:
- Importing manual data containing existing IDs.
- A program inserts explicit IDs directly.
- A sequence is misconfigured or out of sync.
- A migration transfers data from another system.

Sequences handle allocation; primary keys enforce integrity.

## 7. CACHE, CYCLE, and Range Limits

Sequence parameters affect performance, numeric headroom, and behavior at bounds.

### 7.1. CACHE: preallocating values

```sql
CREATE SEQUENCE public.event_id_seq
    AS BIGINT
    START WITH 1
    INCREMENT BY 1
    CACHE 50
    NO CYCLE;
```

With `CACHE 50`, the DBMS can preallocate a batch of sequence values in memory rather than updating durable state on every single fetch. This reduces overhead when multiple sessions allocate IDs rapidly.

However, caching has implications:

- On an abnormal DBMS shutdown, preallocated but unused values may be skipped.
- Inspecting sequence metadata may not reflect the exact value most recently committed by a given session.
- Allocation across sessions does not establish a global commit order.
- Larger cache sizes make skipped blocks after restarts more noticeable.

`CACHE 1` minimizes preallocation, yet **does not make a sequence gapless** because rollbacks, insert errors, and deletions still produce gaps.

### 7.2. CYCLE: wrapping around to the beginning

```sql
CREATE SEQUENCE public.temporary_slot_seq
    START WITH 1
    INCREMENT BY 1
    MINVALUE 1
    MAXVALUE 5
    CYCLE;
```

Once past 5, the sequence wraps back to the beginning as configured. This is appropriate only when **value reuse is intentional**, such as a temporary slot ring in a workflow that does not require permanent uniqueness.

Never use `CYCLE` for the primary key of a long-lived table where old IDs still exist. When the sequence wraps back to 1, the DBMS will re-issue previously used numbers; `PRIMARY KEY` will reject duplicate inserts. Without a uniqueness constraint, records become ambiguous.

### 7.3. MINVALUE, MAXVALUE, and numeric types

Sequences in PostgreSQL can use `SMALLINT`, `INTEGER`, or `BIGINT`. The numeric type and min/max bounds must be large enough for the expected lifetime.

An ascending sequence can hit `MAXVALUE`; a descending sequence can hit `MINVALUE`. With `NO CYCLE`, the DBMS raises an error once no valid values remain.

Before finalizing design, estimate:
- IDs allocated per second/day/year.
- Data retention period.
- Whether multiple tenants or systems share the sequence.
- Whether IDs will be imported from external systems.
- Whether upgrading from `INTEGER` to `BIGINT` might be needed.

Do not wait until a sequence nears exhaustion before planning a type migration.

## 8. SERIAL and BIGSERIAL: Legacy Shorthand in PostgreSQL

PostgreSQL provides pseudo-types:

- `SMALLSERIAL`
- `SERIAL`
- `BIGSERIAL`

Example:

```sql
CREATE TABLE legacy_orders (
    order_id BIGSERIAL PRIMARY KEY,
    customer_id BIGINT NOT NULL
);
```

`BIGSERIAL` is not a distinct numeric storage type stored in each row. It is shorthand instructing PostgreSQL to create a large integer column, an associated sequence, and a default expression calling that sequence.

Conceptually, the structure corresponds roughly to:

```sql
CREATE SEQUENCE legacy_orders_order_id_seq AS BIGINT;

CREATE TABLE legacy_orders (
    order_id BIGINT NOT NULL
        DEFAULT nextval('legacy_orders_order_id_seq'),
    customer_id BIGINT NOT NULL,
    PRIMARY KEY (order_id)
);

ALTER SEQUENCE legacy_orders_order_id_seq
    OWNED BY legacy_orders.order_id;
```

This expansion is for learning purposes—not advice to define both on the same table simultaneously. When you use `BIGSERIAL`, PostgreSQL creates these components for you.

### 8.1. Does SERIAL automatically create a PRIMARY KEY?

No. `SERIAL`/`BIGSERIAL` creates the default value mechanism and corresponding column, but **does not automatically make the column a primary key**. You must declare `PRIMARY KEY` or `UNIQUE` when required by design.

Example:

```sql
CREATE TABLE sample_records (
    record_id BIGSERIAL,
    description TEXT
);
```

The `record_id` column defaults to sequence values, yet this schema declares no primary key. If unique row identity is needed, fix the design.

### 8.2. When to use SERIAL?

`SERIAL` appears frequently in older PostgreSQL schemas and existing codebases. When reading code, understanding that a sequence backs it is sufficient to manage and troubleshoot it.

For new schemas, consider SQL-standard `IDENTITY` columns supported by PostgreSQL; the next section explains the differences. You do not need to rewrite stable existing schemas purely because they use legacy pseudo-types if there is no clear migration goal.

## 9. IDENTITY Columns: Column-Integrated Identification

PostgreSQL supports SQL-standard **identity columns**. A column marked as identity automatically draws values from an internal DBMS-managed sequence.

Example:

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL
);
```

Inserting a customer without passing an ID:

```sql
INSERT INTO customers (customer_name)
VALUES ('Mai Anh')
RETURNING customer_id;
```

The DBMS supplies the ID automatically.

### 9.1. GENERATED ALWAYS AS IDENTITY

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
);
```

`GENERATED ALWAYS` normally forces the DBMS to generate the value. If you attempt to pass an explicit `order_id`, PostgreSQL rejects it unless the statement uses an explicit override such as `OVERRIDING SYSTEM VALUE` for intentional imports.

Syntax example:

```sql
INSERT INTO orders (order_id, customer_id)
OVERRIDING SYSTEM VALUE
VALUES (9000, 42);
```

This is a special operation; control permissions, duplicate checks, and post-import sequence alignment carefully.

### 9.2. GENERATED BY DEFAULT AS IDENTITY

```sql
CREATE TABLE imported_orders (
    order_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
);
```

`GENERATED BY DEFAULT` lets the DBMS generate an ID when omitted, while also accepting an explicit ID supplied in the insert statement. This is useful when loading records that already have IDs from another source, provided you avoid duplicates and synchronize the sequence afterward.

### 9.3. Comparing ALWAYS and BY DEFAULT

| Characteristic | `GENERATED ALWAYS` | `GENERATED BY DEFAULT` |
|---|---|---|
| ID omitted | DBMS generates automatically | DBMS generates automatically |
| Explicit ID supplied | Normally rejected | Accepted |
| Best suited for | Enforcing DBMS control over day-to-day ID issuance | Workflows requiring manual IDs or data migration |
| Risk to manage | Requires override syntax for special imports | Manual IDs can collide with or surpass the sequence |

In both cases, an identity column **does not replace** `PRIMARY KEY`/`UNIQUE` constraints. The DDL examples include `PRIMARY KEY` to enforce row uniqueness.

### 9.4. Is an identity column backed by a sequence?

In PostgreSQL, an identity column is implemented using an internal sequence attached to the column. However, users interact with it via `GENERATED ... AS IDENTITY` syntax, and the DBMS manages the internal relationship. This differs from manually creating a standalone sequence and assigning `DEFAULT nextval(...)`.

During administration, you can locate the associated sequence with:

```sql
SELECT pg_get_serial_sequence('public.customers', 'customer_id');
```

Although the function name contains “serial,” PostgreSQL uses it to find the sequence bound to either a serial or an identity column.

## 10. Retrieving Newly Generated IDs Properly

A common design mistake is inserting a row and then querying:

```sql
SELECT MAX(order_id)
FROM orders;
```

This is **unsafe** for retrieving the ID generated by the current session. Another session may have inserted a newer order right after yours, causing `MAX` to return someone else's ID.

### 10.1. PostgreSQL: INSERT ... RETURNING

```sql
INSERT INTO orders (customer_id)
VALUES (42)
RETURNING order_id;
```

This is typically the best option in PostgreSQL: the returned value belongs strictly to the row just inserted.

You can retrieve multiple columns:

```sql
INSERT INTO orders (customer_id)
VALUES (42)
RETURNING order_id, created_at;
```

### 10.2. currval in the same session

If the application called `nextval` or inserted into a column using a sequence default, you can call `currval('sequence_name')` within the **same session/connection**:

```sql
SELECT currval('public.order_id_seq');
```

However, keep in mind:

- A prior `nextval` call for that sequence must have occurred in the same session.
- A connection pool might hand out a different physical connection on the next query if the application does not pin the connection.
- A trigger or side operation may have called another sequence; `lastval()` might not return the ID you want.
- `RETURNING` is usually clearer and avoids relying on a follow-up query.

### 10.3. Different DBMSs have different retrieval mechanisms

| DBMS | Common mechanism |
|---|---|
| PostgreSQL | `INSERT ... RETURNING id`; `currval(sequence)` when needed |
| MySQL | `AUTO_INCREMENT` and `LAST_INSERT_ID()` on the same connection |
| SQL Server | `OUTPUT INSERTED.id`; `IDENTITY` columns |
| Oracle | Sequence `sequence_name.NEXTVAL`, `CURRVAL`; identity columns on supported versions |
| SQLite | `INTEGER PRIMARY KEY` aliased to rowid and connection-scoped last-insert ID API |

Never port an ID-retrieval function from one DBMS to another without checking syntax and session scoping.

## 11. Synchronizing Sequences After Imports or Manual ID Loads

Suppose the `orders` table already holds IDs 1000, 1001, 1002 loaded from a legacy system while the internal sequence is still at 1000. If the application inserts normally, the sequence will dispense existing IDs and trigger primary key violations.

### 11.1. Checking the highest existing ID

```sql
SELECT MAX(order_id) AS current_max_id
FROM public.orders;
```

This is a **diagnostic query on stored data**, not a way to generate IDs for normal inserts.

### 11.2. Syncing a sequence with existing data

For a serial/identity column in PostgreSQL, you can combine `pg_get_serial_sequence` and `setval` to align the sequence with the maximum existing value. Example for `order_id`:

```sql
SELECT setval(
    pg_get_serial_sequence('public.orders', 'order_id'),
    COALESCE((SELECT MAX(order_id) FROM public.orders), 1),
    EXISTS (SELECT 1 FROM public.orders)
);
```

Meaning for an ascending sequence starting at 1:

- If the table has data, set the sequence to the highest ID and mark it as called; the next call returns one past that maximum.
- If the table is empty, set the value to 1 and mark it uncalled; the next call returns 1.

**This example assumes a sequence starting at 1 and incrementing by 1.** If the sequence has a different start, minimum, or increment, compute the initial state accordingly. Also verify the returned sequence name and required privileges.

### 11.3. Why maintenance must happen in a controlled window

If the application continues inserting concurrently while an administrator reads `MAX` and calls `setval`, a request can acquire an ID between those two steps. Adjusting at the wrong time can cause collisions or unnecessarily skip a range.

A realistic import workflow should:
1. Identify the exact table and sequence/identity.
2. Halt or coordinate write paths during import and sync.
3. Check for duplicate IDs, NULLs, and related FKs.
4. Load data deliberately, using override syntax if identity is `ALWAYS`.
5. Synchronize the sequence after loading.
6. Test a fresh insert and verify no ID collision occurs.
7. Re-enable write traffic and monitor for unique constraint errors.

Never run `setval` casually on a table under uncontrolled concurrent writes simply because manual IDs were added.

## 12. Sequences and IDENTITY in Key Design

An auto-generated ID column is commonly used as a **surrogate key** instead of a mutable business attribute.

Example:

```sql
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    product_name VARCHAR(150) NOT NULL
);
```

- `product_id` is a stable internal identifier.
- `sku` is a business code that may be printed, entered, or changed per business policy.
- FKs from other tables reference `product_id`.
- `UNIQUE(sku)` protects SKU uniqueness.

### 12.1. Technical IDs are not secrets

Do not treat an unpredictable sequence ID as an **authentication token or proof of authorization**. If an API exposes `/orders/1001`, a user guessing `/orders/1002` must not be able to read another customer's order. The backend must still verify user identity and object-level permissions.

Ascending sequences are easy to guess. That is not a flaw in sequences; they simply were never designed as a security control.

### 12.2. Sequences vs. UUIDs

The two identification mechanisms have different trade-offs:

| Criterion | Integer sequence | UUID |
|---|---|---|
| Typical size | 4 or 8 bytes depending on type | 16 bytes |
| Where generated | Typically by the DBMS via a sequence | Can be generated in DB, application, or service |
| Uniqueness | Sequence issues distinct values; PK/UNIQUE protects column | Extremely low collision probability for standard UUIDs; constraints still recommended |
| Multi-node independent generation | Requires range partitioning or central DB coordination | Can be generated independently across nodes |
| Predictability | Easily guessed when sequential | Harder to guess for random UUIDs, though never replaces authorization |
| Index size | Generally smaller | Generally larger |
| Physical ordering | Increasing values can aid locality, depending on DB/index | Random UUIDs can scatter writes; UUIDv7 offers time-ordered locality |

The choice depends on requirements: internal identifiers, multi-node writes, index footprint, importability, ID exposure, and tech stack. There is no universal rule that “sequences are always better than UUIDs” or vice versa.

## 13. Sequence Permissions and Administration

A sequence is a schema object with its own privileges. In PostgreSQL, sequence privileges are not identical to table privileges.

Example granting sequence usage to an application role:

```sql
GRANT USAGE ON SEQUENCE public.order_id_seq TO app_writer;
```

A role must hold the exact privileges needed for actual operations. A role allowed to insert into a table but lacking the required privilege on the sequence used in the column's default expression will fail on insert.

PostgreSQL sequence privileges include `USAGE`, `SELECT`, and `UPDATE`, each with specific semantics across sequence functions. Follow the **least privilege** principle: grant only what is needed, and do not grant sequence-alteration (`UPDATE`) rights to ordinary application accounts without cause.

### 13.1. Schemas and search_path

When using an unqualified name:

```sql
SELECT nextval('order_id_seq');
```

PostgreSQL resolves the sequence name using the session's schema search path. Two schemas can contain sequences with the same name, creating confusion or resolution risks.

In operational code and critical migrations, prefer schema-qualified names:

```sql
SELECT nextval('public.order_id_seq');
```

Control object creation/modification privileges in schemas, `search_path`, and sequence permissions—especially when multiple applications or tenants share one database.

### 13.2. DROP, ALTER, and dependencies

Common maintenance commands:

```sql
ALTER SEQUENCE public.order_id_seq
    INCREMENT BY 1
    CACHE 50
    NO CYCLE;
```

```sql
DROP SEQUENCE public.order_id_seq;
```

Never drop a sequence currently referenced by a column's `DEFAULT nextval(...)` or another object without handling dependencies first. The DBMS may reject the drop due to dependencies; using `CASCADE` carelessly can drop additional dependent objects.

Before altering or dropping:
- Identify which columns use the sequence.
- Check whether the sequence is owned by a column.
- Inspect defaults, identity settings, and dependencies.
- Plan migrations, permissions, and impact windows.
- Test rollback/recovery in your environment.

### 13.3. Inspecting state and monitoring exhaustion

Operators should track:
- Numeric type and min/max bounds.
- Increment, cache, and cycle settings.
- Current issued value / remaining headroom via DBMS metadata.
- Any manual ID imports or `setval` adjustments.
- Allocation rate and projected time until hitting limits.
- Insert errors due to duplicates or sequence exhaustion.

PostgreSQL system views like `pg_sequences` expose sequence metadata. Visibility and `last_value` values can depend on permissions and cache state; do not read one sequence metadata number and assume it equals the highest committed ID in the table.

## 14. Sequences and SERIAL/IDENTITY in Other DBMSs

Concept names are similar, while syntax and operational details vary.

| DBMS | Common mechanism | Illustrative usage |
|---|---|---|
| PostgreSQL | Standalone sequence, `SERIAL`, identity column | `nextval('seq')`; `GENERATED ... AS IDENTITY` |
| Oracle | Standalone sequence, identity column | `seq_name.NEXTVAL`, `seq_name.CURRVAL` |
| SQL Server | Standalone sequence, identity column | `NEXT VALUE FOR seq_name`; `IDENTITY` |
| MySQL | `AUTO_INCREMENT` on a column | Auto-incrementing column value; `LAST_INSERT_ID()` per connection |
| SQLite | `INTEGER PRIMARY KEY` bound to rowid; optional `AUTOINCREMENT` | SQLite rowid mechanism, not fully equivalent to a standalone sequence |

### 14.1. SQL Server: CREATE SEQUENCE

Conceptual example:

```sql
CREATE SEQUENCE dbo.order_id_seq
    AS BIGINT
    START WITH 1000
    INCREMENT BY 1;

SELECT NEXT VALUE FOR dbo.order_id_seq;
```

SQL Server has standalone sequence objects and uses `NEXT VALUE FOR`, unlike PostgreSQL's `nextval()`.

### 14.2. Oracle: NEXTVAL and CURRVAL

Example:

```sql
CREATE SEQUENCE order_id_seq
    START WITH 1000
    INCREMENT BY 1
    NOCYCLE;

SELECT order_id_seq.NEXTVAL
FROM dual;
```

Oracle uses sequence pseudo-column syntax like `NEXTVAL`/`CURRVAL`. Check version-specific documentation for caching, `ORDER`, privileges, and identity columns.

### 14.3. MySQL: AUTO_INCREMENT

Example:

```sql
CREATE TABLE orders (
    order_id BIGINT NOT NULL AUTO_INCREMENT,
    customer_id BIGINT NOT NULL,
    PRIMARY KEY (order_id)
);
```

MySQL typically uses `AUTO_INCREMENT` on an integer column rather than standalone sequence objects as in PostgreSQL/Oracle/SQL Server. Allocation, resetting, concurrency, and gap behavior depend on the storage engine, configuration, and version.

### 14.4. SQLite: rowid and AUTOINCREMENT

In SQLite, `INTEGER PRIMARY KEY` is normally an alias for `rowid`. The `AUTOINCREMENT` keyword adds specific semantics preventing reuse of previously used rowids per SQLite rules at extra cost; it **is not** a promise of a gapless sequence.

Never copy PostgreSQL sequence concepts directly onto SQLite or MySQL expecting identical behavior.

## 15. Common Misconceptions and Mistakes

**“A sequence is a primary key.”** No. A sequence is a value dispenser; a primary key is a constraint on a column or column set.

**“Using a sequence makes duplicate IDs impossible.”** Sequences issue distinct values under normal operation, yet manual IDs, mis-synced sequences, cycling, or misconfiguration can still cause collisions. You still need PK/UNIQUE.

**“Rollback returns the ID.”** Not for PostgreSQL sequences. Dispensed values remain consumed.

**“Increasing IDs equal commit order.”** No. A transaction that drew an ID earlier may commit after a transaction that drew the next ID.

**“`MAX(id) + 1` is how you get a newly created ID.”** Unsafe under concurrent writes. Use `RETURNING`, DBMS identity mechanisms, or properly session-scoped APIs.

**“`currval` returns the database-wide maximum.”** No. It returns the most recent value the current session obtained from the specified sequence.

**“`lastval` always returns the ID of the row I just inserted.”** No. A trigger or another operation in the same session may have called a different sequence.

**“`CACHE 1` guarantees no gaps.”** No. Rollbacks, insert errors, deleted rows, and other causes still create gaps.

**“`CYCLE` is safe for primary keys.”** Not if older values still exist; the sequence can wrap around and re-issue old numbers, causing PK rejections.

**“`SERIAL` automatically creates a `PRIMARY KEY`.”** No. You must declare PK/UNIQUE explicitly to enforce uniqueness.

**“`IDENTITY` and manual sequences are completely identical.”** Identity integrates into the column and lets the DBMS manage the internal sequence; standalone sequences offer more flexible reuse while requiring explicit default/ownership management.

**“Hard-to-guess IDs are security.”** No. Sequences are predictable, and even UUIDs do not replace authorization; APIs must enforce per-object access checks.

**“Setting a sequence to `MAX(id)` is harmless.”** It can introduce race conditions during concurrent inserts; follow controlled maintenance and verification procedures.

**“Sequences produce contiguous document numbers.”** No. If business rules require gapless numbering or special audit trails, build a dedicated numbering design meeting approved requirements.

## 16. Designing and Operating an Identifier Column

When designing an auto-generated ID column, answer step by step:

1. **What entity is identified?** A customer, order, event, or line item?
2. **Uniqueness scope?** Whole table, tenant, organization, period, or partition?
3. **Key type?** Surrogate key or natural business key?
4. **Generation mechanism?** Identity, standalone sequence, UUID, or another mechanism?
5. **Uniqueness rule?** Which PK/UNIQUE protects the column?
6. **Manual IDs needed?** Do imports, migrations, or synced data require explicit IDs?
7. **Numeric range?** Type, start, increment, min/max, cache, and cycle?
8. **Concurrency?** Will multiple apps/nodes allocate simultaneously?
9. **ID retrieval?** Use DBMS `RETURNING`/`OUTPUT`/API or session functions?
10. **Are gaps acceptable?** If not, what specific business constraints exist?
11. **Permissions and lifecycle?** Who can call, reset, alter, or drop the sequence?
12. **Operations?** Who monitors exhaustion, imports, sequence drift, and duplicate errors?

### 16.1. Design decision example

An e-commerce system uses PostgreSQL and its `orders` table needs an internal ID:
- Gapless IDs are not needed.
- Rollbacks and retries can happen.
- One database serves IDs for many concurrent transactions.
- Historical data with legacy IDs occasionally needs importing.
- Newly inserted IDs must be returned immediately.

A reasonable design:

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Normal flow:

```sql
INSERT INTO orders (customer_id)
VALUES (42)
RETURNING order_id;
```

Controlled special import flow with proper privileges and procedure:

```sql
INSERT INTO orders (order_id, customer_id)
OVERRIDING SYSTEM VALUE
VALUES (9000, 42);
```

After importing, synchronize the internal sequence with loaded data under controlled maintenance; do not resume normal inserts until verifying there is no ID collision risk.

## 17. Self-Practice Exercises

### Exercise 1. Distinguish three objects

A table has an `order_id` column using `nextval('order_seq')` and declares `PRIMARY KEY`. **Which is the sequence, which is the data column, and which is the constraint?**

*Answer:* `order_seq` is the sequence; `orders.order_id` is the column storing values; `PRIMARY KEY(order_id)` is the constraint.

### Exercise 2. Why is MAX + 1 dangerous?

Two sessions simultaneously read `MAX(order_id)=50` and compute ID 51. What can happen?

*Answer:* Both may attempt to insert ID 51. One insert fails due to PK/UNIQUE, or duplicate data is stored if no constraint exists. Sequences allocate concurrently without manual coordination.

### Exercise 3. nextval and rollback

A transaction calls `nextval`, receives 100, and rolls back. Will the next call necessarily return 100 again?

*Answer:* No. Dispensed values are not returned; for a simple increment-by-1 sequence with no other sessions or resets, the next value will be 101.

### Exercise 4. currval

A session has never called `nextval('order_seq')`. What happens if it calls `currval('order_seq')`?

*Answer:* PostgreSQL raises an error because no current session value exists for that sequence yet.

### Exercise 5. lastval

A trigger invokes `audit_id_seq` right after the main insert called `order_id_seq`. Which sequence might `lastval()` return?

*Answer:* Whichever sequence received the most recent `nextval` in the session—potentially `audit_id_seq`. Use `RETURNING order_id` to retrieve the exact row ID reliably.

### Exercise 6. Does SERIAL auto-create a PK?

Does `id BIGSERIAL` enforce value uniqueness at the constraint level?

*Answer:* No. It sets up sequence-backed value generation; you need `PRIMARY KEY` or `UNIQUE` to protect uniqueness.

### Exercise 7. Identity ALWAYS vs. BY DEFAULT

When importing explicit IDs, how do the two modes differ?

*Answer:* `GENERATED ALWAYS` normally rejects explicit values unless appropriate override syntax is used; `GENERATED BY DEFAULT` accepts supplied values. Both require duplicate checks and sequence synchronization post-import.

### Exercise 8. CACHE 1

If configured with `CACHE 1`, does a sequence guarantee zero gaps?

*Answer:* No. Rollbacks, failed inserts, deleted rows, conflicts, and administrative actions can still create gaps.

### Exercise 9. CYCLE with PK

A sequence `MINVALUE 1 MAXVALUE 5 CYCLE` issues IDs for a long-lived table. After IDs 1–5 are used, what can happen?

*Answer:* The sequence can wrap back to 1. If old rows still exist, PK rejects duplicate inserts. Do not use `CYCLE` for durable primary keys unless a reuse model is explicitly designed.

### Exercise 10. Retrieving IDs after INSERT

Why is `SELECT MAX(order_id) FROM orders` unsuitable for obtaining the current request's ID? What is better in PostgreSQL?

*Answer:* Another session may have inserted a larger ID in between. Use `INSERT ... RETURNING order_id` to get the ID of the exact row created.

### Exercise 11. Sequences and commit order

Transaction A gets ID 10; transaction B gets ID 11 and commits before A. Can row 11 be committed before row 10?

*Answer:* Yes. Sequences dispense numbers; they do not order commits. Never treat IDs as absolute proof of business sequence.

### Exercise 12. Data import

A table has maximum ID 9000, while its internal sequence has only reached 100. What is the risk if normal inserts resume?

*Answer:* The sequence may dispense IDs already present in the table. Synchronize the sequence post-import during controlled maintenance, then test an insert and verify.

### Exercise 13. Is Identity a primary key?

Does a `GENERATED ALWAYS AS IDENTITY` column automatically prevent duplicates when administrators import data manually?

*Answer:* Identity generates values; PK/UNIQUE constraints protect uniqueness, particularly when explicit values or overrides are used.

### Exercise 14. Sequence vs. UUID

A multi-node application needs to generate IDs while temporarily disconnected from the central database. Why might UUIDs fit better than a centralized sequence?

*Answer:* Each node can generate UUIDs independently without contacting a shared sequence. Trade-offs include size, indexing, sortability, and ID management; choose based on system requirements.

### Exercise 15. Are sequences security?

An API accepts `/orders/1001` and a user guesses `/orders/1002`. Can hard-to-guess IDs alone protect orders?

*Answer:* No. Sequences are predictable, and even UUIDs do not replace authorization. The backend must verify whether the user is authorized to access each order.

## 18. Pre-Release Checklist

- [ ] Clearly defined what entity the ID identifies and its uniqueness scope.
- [ ] Selected sequence, identity, UUID, or another mechanism based on requirements rather than habit.
- [ ] `PRIMARY KEY` or `UNIQUE` protects the ID column.
- [ ] Numeric type and range limits suffice for the expected lifetime.
- [ ] Decided `START`, `INCREMENT`, `MINVALUE`, `MAXVALUE`, `CACHE`, and `CYCLE`.
- [ ] Decided standalone sequence vs. column-bound identity; dependencies/ownership are clear.
- [ ] Application retrieves IDs via the proper DBMS mechanism, preferring direct outputs like `RETURNING`.
- [ ] Never using `MAX(id) + 1` in concurrent write paths.
- [ ] Gaps from rollbacks, failures, deletions, and cache accepted; technical IDs not confused with contiguous document numbers.
- [ ] Manual ID imports include sequence synchronization and duplicate checks.
- [ ] Sequence permissions follow least privilege.
- [ ] IDs are not used as secrets or substitutes for authorization checks.
- [ ] Monitoring plan covers range exhaustion, cache behavior, allocation failures, and schema changes.
- [ ] Migrations/drops/alters checked dependencies and have rollback plans.

## 19. Key Takeaways

- A **sequence** is a schema object that dispenses sequential values; it decouples ID allocation from reading a table's current maximum.
- **A sequence is not a primary key.** Use `PRIMARY KEY` or `UNIQUE` to protect data uniqueness.
- In PostgreSQL, `nextval` dispenses a new number; `currval` reads the session's latest number from a sequence; `lastval` reads the most recently called sequence; `setval` adjusts sequence state.
- **Sequence values are not returned on transaction rollback**; gaps are normal behavior.
- Sequences **do not guarantee commit order, chronological order, or gapless series**. Do not use technical keys as strictly gapless document numbers.
- `CACHE` can improve allocation throughput, though unused cached values may be lost on crashes; `CYCLE` reuses numbers and is dangerous on primary keys.
- `SERIAL`/`BIGSERIAL` is PostgreSQL shorthand backed by a sequence; `IDENTITY` columns integrate generation into column definitions.
- **Retrieve newly inserted IDs from the write command's output** such as `INSERT ... RETURNING` in PostgreSQL; avoid `SELECT MAX(id)`.
- After manual ID imports, synchronize sequences within controlled maintenance workflows.
- **IDs are not authorization mechanisms or secrets**; always verify object access permissions in the application/DBMS.

When you understand sequences and identifier generation properly, you can build stable surrogate keys, handle concurrent transactions safely, and run data loads reliably. Most importantly, you know clearly **what a sequence guarantees, what it does not guarantee, and which constraints are still required to keep data intact**.
