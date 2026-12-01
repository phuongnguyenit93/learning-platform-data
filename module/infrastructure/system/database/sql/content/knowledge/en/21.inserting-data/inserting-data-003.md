# Default Values, NULL, and Auto-Generated Columns When Inserting Rows

## 1. Why Can the Same INSERT Produce Different Values?

When inserting a row into a table using `INSERT`, you do not always supply values for **every** column. The database may:

- Use the **`DEFAULT`** value declared for a column;
- Store **`NULL`** if the column is omitted, has no default, and allows missing data;
- Auto-generate an **identity/auto-increment key**;
- Compute a **generated/computed column** from an expression;
- Or reject the statement for violating `NOT NULL`, `PRIMARY KEY`, `UNIQUE`, `CHECK`, `FOREIGN KEY`, or other rules.

It is essential to understand **three patterns that are not necessarily equivalent**:

~~~sql
-- Pattern A: omit the note column.
INSERT INTO inventory_items (sku, item_name)
VALUES ('BK-001', 'Notebook');

-- Pattern B: explicitly request the note column's DEFAULT.
INSERT INTO inventory_items (sku, item_name, note)
VALUES ('BK-002', 'Planner', DEFAULT);

-- Pattern C: explicitly store NULL in the note column.
INSERT INTO inventory_items (sku, item_name, note)
VALUES ('BK-003', 'Memo Pad', NULL);
~~~

If `note` has `DEFAULT 'No notes yet'` and allows `NULL`, patterns A and B store the default string, whereas pattern C stores **`NULL`**, not the default string.

Another example is an auto-increment primary key: applications typically **do not pass** a new ID and let the DBMS generate it. Yet the mechanism for generating IDs differs from how a column is computed from other columns. Therefore, you must clearly distinguish **default values**, **missing data**, and **auto-generated values**.

Learning objectives under **Database SQL → Inserting Data (`INSERT`)**:

1. Correctly interpret what happens when a column is omitted from `INSERT`.
2. Understand the difference between **omitting a column**, `DEFAULT`, and `NULL`.
3. Combine `DEFAULT` with `NOT NULL`, `CHECK`, and other constraints.
4. Understand **identity/auto-increment/sequences**, retrieving newly generated IDs, and their limitations.
5. Distinguish auto-generated keys from **generated/computed columns**.
6. Write statements suited to each DBMS and handle input data safely.

## 2. Sample Data: Products Table with Defaults and Auto-Generated Key

The main examples use **PostgreSQL**. Later sections compare MySQL, SQL Server, SQLite, and Oracle, because key-generation syntax differs across DBMSs.

~~~sql
CREATE TABLE inventory_items (
    item_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku           VARCHAR(30) NOT NULL UNIQUE,
    item_name     VARCHAR(120) NOT NULL,
    stock_qty     INTEGER NOT NULL DEFAULT 0,
    item_status   VARCHAR(20) NOT NULL DEFAULT 'DRAFT',
    note          TEXT DEFAULT 'No notes yet',
    created_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_inventory_stock
        CHECK (stock_qty >= 0),
    CONSTRAINT chk_inventory_status
        CHECK (item_status IN ('DRAFT', 'ACTIVE', 'ARCHIVED'))
);
~~~

Meaning of each column:

| Column | Type / Constraint | When No Value Is Passed |
| --- | --- | --- |
| `item_id` | `BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY` | DBMS generates an identifier via identity |
| `sku` | `VARCHAR(30) NOT NULL UNIQUE` | No default, so omitting it causes a `NOT NULL` error |
| `item_name` | `VARCHAR(120) NOT NULL` | No default, so omitting it causes a `NOT NULL` error |
| `stock_qty` | `INTEGER NOT NULL DEFAULT 0` | Uses `0` |
| `item_status` | `VARCHAR(20) NOT NULL DEFAULT 'DRAFT'` | Uses `'DRAFT'` |
| `note` | `TEXT DEFAULT 'No notes yet'`, no `NOT NULL` | Uses default string; **explicit `NULL` is still allowed** |
| `created_at` | `TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP` | Uses timestamp value determined by DBMS semantics |

The `CHECK` constraints on `stock_qty` and `item_status` still run whether values come directly from `INSERT` or from `DEFAULT`.

**Note:** Table/column names and PostgreSQL examples are for a practice environment. Do not re-run `CREATE TABLE` over an existing table of the same name in a real database without an appropriate migration plan.

### 2.1. INSERT Listing Only Required Columns

~~~sql
INSERT INTO inventory_items (sku, item_name)
VALUES ('BK-001', 'Notebook')
RETURNING
    item_id,
    sku,
    item_name,
    stock_qty,
    item_status,
    note,
    created_at;
~~~

Typical output:

| item_id | sku | item_name | stock_qty | item_status | note | created_at |
| ---: | --- | --- | ---: | --- | --- | --- |
| *DBMS-generated* | BK-001 | Notebook | 0 | DRAFT | No notes yet | *default timestamp* |

In PostgreSQL, `RETURNING` returns the values of the **inserted row**; when working with identity and defaults, this is a convenient way to observe actual results.

We **do not predict a specific `item_id` number** like 1 or 2, because the identity sequence may already have been used, have gaps, or have prior runs in the practice environment. Likewise, `created_at` depends on transaction timing and session/system clock settings.

### 2.2. INSERT with a Column List Differing from Table Order

~~~sql
INSERT INTO inventory_items (
    item_name,
    sku,
    item_status,
    stock_qty
)
VALUES (
    'Ballpoint Pen',
    'PN-002',
    'ACTIVE',
    12
)
RETURNING item_id, sku, item_name, item_status, stock_qty;
~~~

SQL maps values according to the **order of columns listed in the INSERT statement**, not the physical definition order in the table:

~~~text
item_name   ← 'Ballpoint Pen'
sku         ← 'PN-002'
item_status ← 'ACTIVE'
stock_qty   ← 12
~~~

The columns `item_id`, `note`, and `created_at` omitted from the list are handled by their respective auto-generation/default mechanisms.

You should **always list column names explicitly** in applications to avoid depending on schema column order, especially when columns are added or reordered later.

## 3. Omitting Columns in INSERT: What Does the DBMS Fill In?

Suppose we run:

~~~sql
INSERT INTO inventory_items (sku, item_name)
VALUES ('BK-004', 'Exercise Book');
~~~

The SQL does not explicitly mention `stock_qty`, `item_status`, `note`, or `created_at`. The engine pulls the **declared defaults** for those columns. Meanwhile, `item_id` is an identity column generated by the system.

You can visualize it as:

~~~text
Is the column provided in INSERT?
    |
    +-- Yes --> Explicit column expression/value
    |             |
    |             +-- DEFAULT --> Use default or auto-generation mechanism
    |             +-- NULL    --> Pass NULL; check constraints
    |             +-- Value   --> Check data type and constraints
    |
    +-- No  --> Use default/auto-generation if defined
                  or NULL when no default exists;
                  then check all constraints
~~~

If a column has no declared default and no auto-generation mechanism, SQL's fallback is normally **`NULL`**. A `NOT NULL` column rejects the row if it ends up with `NULL`.

Remember: **omitting a column does not mean SQL skips validating that column**. The new row must still satisfy all constraints declared across the table.

### 3.1. Omitting a Required Column Without a Default

~~~sql
-- ERROR: item_name is NOT NULL with no DEFAULT.
INSERT INTO inventory_items (sku)
VALUES ('BK-ERR-01');
~~~

Once the DBMS sees `item_name` has no value, it falls back to `NULL` and violates `NOT NULL`. Thus the row is not inserted.

~~~sql
-- ERROR: sku is also required and has no DEFAULT.
INSERT INTO inventory_items (item_name)
VALUES ('Item Without SKU');
~~~

**Solution:** supply valid values for required columns, or adjust the schema design if there genuinely is a valid business default. Never stuff a dummy string like `'UNKNOWN'` into an SKU column just to “make it run” if that creates collisions or destroys row identity.

### 3.2. Column Without DEFAULT That Allows NULL

Consider an auxiliary table:

~~~sql
CREATE TABLE customer_contacts (
    contact_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name  VARCHAR(100) NOT NULL,
    phone      VARCHAR(30),
    email      VARCHAR(120)
);
~~~

Here `phone` and `email` have neither `DEFAULT` nor `NOT NULL`.

~~~sql
INSERT INTO customer_contacts (full_name)
VALUES ('Nguyen An')
RETURNING contact_id, full_name, phone, email;
~~~

Both `phone` and `email` result in **`NULL`**. No empty string or arbitrary default is invented automatically.

An equivalent way to write both nullable columns in this example is:

~~~sql
INSERT INTO customer_contacts (
    full_name, phone, email
)
VALUES (
    'Nguyen Binh', NULL, NULL
);
~~~

Both leave the data missing for columns without defaults. However, for a column **with a non-`NULL` default**, omitting it and passing `NULL` behave differently, as shown next.

## 4. DEFAULT vs. NULL: Where They Critically Differ

### 4.1. Default Is Not a Fallback for Every NULL

Given the column:

~~~sql
note TEXT DEFAULT 'No notes yet'
~~~

consider three cases:

~~~sql
-- A: do not specify note.
INSERT INTO inventory_items (sku, item_name)
VALUES ('BK-010', 'Book A');

-- B: explicitly write DEFAULT.
INSERT INTO inventory_items (
    sku, item_name, note
)
VALUES (
    'BK-011', 'Book B', DEFAULT
);

-- C: explicitly write NULL.
INSERT INTO inventory_items (
    sku, item_name, note
)
VALUES (
    'BK-012', 'Book C', NULL
);
~~~

Let's inspect them:

~~~sql
SELECT
    sku,
    note,
    note IS NULL AS note_is_null
FROM inventory_items
WHERE sku IN ('BK-010', 'BK-011', 'BK-012')
ORDER BY sku;
~~~

Result:

| sku | note | note_is_null |
| --- | --- | --- |
| BK-010 | No notes yet | FALSE |
| BK-011 | No notes yet | FALSE |
| BK-012 | NULL | TRUE |

**Most important lesson:** in PostgreSQL and standard SQL, **`DEFAULT` applies when a column is omitted or requested via the `DEFAULT` keyword; it does not automatically replace an explicitly passed `NULL`**.

Certain DBMS-specific features can change this rule—for example, Oracle supports `DEFAULT ON NULL` in supported syntax/versions. Do not assume that engine-specific behavior is a universal rule across all SQL systems.

### 4.2. NULL Is Not the String 'NULL', Zero, or an Empty String

In SQL, the following values carry distinct meanings:

| Value | Meaning |
| --- | --- |
| `NULL` | Missing or unknown value; not a concrete value |
| `'NULL'` | A four-character string N-U-L-L |
| `''` | Empty string in most DBMSs; Oracle has special rules for empty strings |
| `0` | A concrete numeric value |
| `'0'` | A character string representing the digit 0 |
| `DEFAULT` | Keyword requesting the default value defined for the column |

Example:

~~~sql
INSERT INTO inventory_items (
    sku, item_name, note, stock_qty
)
VALUES (
    'BK-013',
    'Book D',
    'NULL',
    0
);
~~~

In this row, `note = 'NULL'` is **text**, so:

~~~sql
note IS NULL
~~~

evaluates to `FALSE`.

For the numeric column `stock_qty`, `0` is a valid, known value. It does not mean the same thing as `NULL`.

### 4.3. DEFAULT for a NOT NULL Column

`stock_qty` is defined as:

~~~sql
stock_qty INTEGER NOT NULL DEFAULT 0
~~~

Valid inserts:

~~~sql
-- Valid: omit stock_qty -> uses 0.
INSERT INTO inventory_items (sku, item_name)
VALUES ('BK-014', 'Book E');

-- Valid: pass DEFAULT -> uses 0.
INSERT INTO inventory_items (
    sku, item_name, stock_qty
)
VALUES (
    'BK-015', 'Book F', DEFAULT
);

-- Valid: pass 7 -> uses 7.
INSERT INTO inventory_items (
    sku, item_name, stock_qty
)
VALUES (
    'BK-016', 'Book G', 7
);
~~~

However:

~~~sql
-- ERROR: explicit NULL violates NOT NULL.
INSERT INTO inventory_items (
    sku, item_name, stock_qty
)
VALUES (
    'BK-017', 'Book H', NULL
);
~~~

And:

~~~sql
-- ERROR: -1 violates CHECK (stock_qty >= 0).
INSERT INTO inventory_items (
    sku, item_name, stock_qty
)
VALUES (
    'BK-018', 'Book I', -1
);
~~~

`DEFAULT` only determines the **value source**. It never bypasses `NOT NULL`, `CHECK`, or any other constraint.

## 5. Ways to Use DEFAULT in INSERT

### 5.1. Omitting the Column from the List

~~~sql
INSERT INTO inventory_items (
    sku, item_name
)
VALUES (
    'BK-020', 'Practice Book'
);
~~~

This is usually the cleanest style when the application only needs to supply required business values.

### 5.2. Using DEFAULT Inside VALUES

~~~sql
INSERT INTO inventory_items (
    sku,
    item_name,
    stock_qty,
    item_status,
    note
)
VALUES (
    'BK-021',
    'Summary Book',
    DEFAULT,
    DEFAULT,
    DEFAULT
);
~~~

Correspondingly:

- `stock_qty = 0`;
- `item_status = 'DRAFT'`;
- `note = 'No notes yet'`.

Here `DEFAULT` is an **SQL keyword**, not the string `'DEFAULT'`. It must appear in a syntactic position permitted by the DBMS. Not every dialect allows `DEFAULT` as a general expression in every context.

### 5.3. DEFAULT VALUES: Letting the DBMS Fill Every Column

In PostgreSQL:

~~~sql
INSERT INTO <table_name> DEFAULT VALUES;
~~~

This statement inserts **one row using solely defaults/auto-generation mechanisms**. However, `inventory_items` has required columns `sku` and `item_name` **without defaults**, so:

~~~sql
-- ERROR against the current inventory_items schema.
INSERT INTO inventory_items DEFAULT VALUES;
~~~

To illustrate a valid case, create another table:

~~~sql
CREATE TABLE insert_events (
    event_id   BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    event_type VARCHAR(30) NOT NULL DEFAULT 'UNKNOWN',
    detail     TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO insert_events DEFAULT VALUES
RETURNING event_id, event_type, detail, created_at;
~~~

A typical result has:

- `event_id` generated by identity;
- `event_type = 'UNKNOWN'`;
- `detail = NULL` since it has no explicit default and allows `NULL`;
- `created_at` generated by the default timestamp expression.

Never use `DEFAULT VALUES` trying to “skip” required columns that lack a value source.

### 5.4. Inserting Multiple Rows with DEFAULT

PostgreSQL supports using `DEFAULT` in individual rows of a `VALUES` list:

~~~sql
INSERT INTO inventory_items (
    sku,
    item_name,
    stock_qty,
    item_status
)
VALUES
    ('BK-022', 'Book One',   DEFAULT, DEFAULT),
    ('BK-023', 'Book Two',   5,       'ACTIVE'),
    ('BK-024', 'Book Three', 0,       DEFAULT)
RETURNING
    item_id, sku, stock_qty, item_status;
~~~

This yields three new rows. `BK-022` gets quantity 0 and status DRAFT, `BK-023` gets explicit 5 and ACTIVE, and `BK-024` gets quantity 0 and default status DRAFT.

**Note:** keep the same number of columns across every `VALUES` tuple, with values in exact column order. When one row needs a default and another has an explicit value, `DEFAULT` is the clear, explicit choice.

### 5.5. DEFAULT in INSERT ... SELECT

With `INSERT INTO ... SELECT ...`, using the `DEFAULT` keyword inside the `SELECT` expressions **differs** from a `VALUES` list. In PostgreSQL, do not treat `DEFAULT` as an arbitrary expression you can place in `SELECT`; instead, **omit the defaulted column from the target column list** when all inserted rows should receive the default:

~~~sql
-- Structural example, assuming a table source_items(sku, item_name).
INSERT INTO inventory_items (sku, item_name)
SELECT
    s.sku,
    s.item_name
FROM source_items AS s;
~~~

`stock_qty`, `item_status`, `note`, and `created_at` are filled using their defaults for every inserted row. Here `source_items` is only a **hypothetical table** illustrating syntax, not one created in the sample data setup.

If you need a mix of explicit values and defaults within one `INSERT ... SELECT`, design the expression or split the statements according to data rules. **`COALESCE(s.some_value, 0)` is not automatically equivalent to the column's DEFAULT**, especially if the default changes later or is non-constant.

## 6. DEFAULT Can Be a Constant or an Expression

The declaration:

~~~sql
item_status VARCHAR(20) NOT NULL DEFAULT 'DRAFT'
~~~

uses a **constant**. Meanwhile:

~~~sql
created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
~~~

uses a **timestamp expression** evaluated by the DBMS under its rules. Some default columns can invoke UUID generators, sequences, or other expressions depending on the DBMS and enabled features.

### 6.1. Do Not Hardcode Timestamps in Application Code Unnecessarily

If you want the DBMS to record creation time:

~~~sql
INSERT INTO inventory_items (sku, item_name)
VALUES ('BK-030', 'Book with DB Timestamp')
RETURNING sku, created_at;
~~~

Omitting `created_at` lets the server apply the default expression. That differs from the application passing a timestamp itself:

~~~sql
INSERT INTO inventory_items (
    sku, item_name, created_at
)
VALUES (
    'BK-031',
    'Book with Client Timestamp',
    TIMESTAMPTZ '2026-11-14 08:00:00+07'
);
~~~

Both can be valid, but the time source differs. In PostgreSQL, `CURRENT_TIMESTAMP` reflects the **start time of the current transaction**, not necessarily a fresh wall-clock reading for each row. Other DBMSs and functions (such as PostgreSQL's `clock_timestamp()`) follow different rules.

**Never assume every row in a multi-row `INSERT` gets a distinct timestamp**, nor that `created_at` automatically updates on `UPDATE`. `DEFAULT` applies primarily on row creation or when `DEFAULT` is explicitly requested where supported; automatic `updated_at` updates normally require a separate mechanism.

### 6.2. DEFAULT Cannot Arbitrarily Read Other Columns of the Row

Suppose you want `line_total = quantity * unit_price`. In PostgreSQL, you cannot solve this with a `DEFAULT` directly referencing two columns of the same row like:

~~~sql
-- NOT a valid DEFAULT definition in PostgreSQL:
line_total NUMERIC(14, 2) DEFAULT (quantity * unit_price)
~~~

A PostgreSQL `DEFAULT` cannot depend on other columns of the row being inserted in this way. If you need a value always derived from columns in the same row, consider a **generated column** (Section 9) or another DBMS-supported mechanism.

### 6.3. Does Changing DEFAULT Affect Existing Rows?

In PostgreSQL:

~~~sql
ALTER TABLE inventory_items
ALTER COLUMN item_status SET DEFAULT 'ACTIVE';
~~~

This command changes the **default used for future inserts** or when `DEFAULT` is explicitly assigned in valid syntax; it **does not retroactively alter `item_status` on existing rows**.

Earlier rows that hold `'DRAFT'` stay `'DRAFT'`. If business rules require migrating old rows' status, that is a separate `UPDATE` with proper filtering and transaction control.

Example after changing the default:

~~~sql
INSERT INTO inventory_items (sku, item_name)
VALUES ('BK-032', 'Book After Default Change');
~~~

The new row receives `'ACTIVE'` unless another mechanism overrides it. If you want to preserve consistent results across the rest of these exercises, **do not run this `ALTER TABLE` before the other exercises**, or restore it afterward:

~~~sql
ALTER TABLE inventory_items
ALTER COLUMN item_status SET DEFAULT 'DRAFT';
~~~

## 7. DEFAULT and Constraints: NOT NULL, CHECK, UNIQUE, FOREIGN KEY

A successful `INSERT` must satisfy **all applicable constraints**, regardless of where each value originated.

### 7.1. DEFAULT Does Not “Beat” NOT NULL

Given:

~~~sql
item_status VARCHAR(20) NOT NULL DEFAULT 'DRAFT'
~~~

- Omit status → defaults to `'DRAFT'`, valid.
- Pass `DEFAULT` → `'DRAFT'`, valid.
- Pass `'ACTIVE'` → valid.
- Pass `NULL` → violates `NOT NULL`.
- Pass `'PAUSED'` → violates the sample table's `CHECK`.

A `NOT NULL` error is not “cured” by having a `DEFAULT` when the caller **explicitly passes `NULL`**.

### 7.2. CHECK Can Accept NULL If NOT NULL Is Missing

A broader SQL nuance: a typical `CHECK` constraint rejects a row only when the check expression evaluates to **`FALSE`**; when it evaluates to `UNKNOWN` due to `NULL`, the constraint may treat the row as valid.

Therefore, declaring:

~~~sql
stock_qty INTEGER CHECK (stock_qty >= 0)
~~~

does not prevent `stock_qty = NULL`. To prohibit missing values, add `NOT NULL` as in our sample table:

~~~sql
stock_qty INTEGER NOT NULL DEFAULT 0
    CHECK (stock_qty >= 0)
~~~

`DEFAULT 0` does not replace `NOT NULL` as a domain integrity rule.

### 7.3. DEFAULT Can Also Cause UNIQUE Violations

If you declare a business identifier with a fixed default:

~~~sql
-- Illustrates poor design only:
sku VARCHAR(30) NOT NULL UNIQUE DEFAULT 'UNKNOWN'
~~~

the first record can insert with SKU `'UNKNOWN'`, but the second insert will **violate `UNIQUE`**, because multiple rows end up sharing the same default value.

For a unique required SKU, require the business layer to supply it or use a safe generation mechanism. Never attach a fixed constant default to a column that must be unique across every row.

### 7.4. FOREIGN KEY and Default Values

If a `category_id` column has a `FOREIGN KEY` referencing a categories table, declaring `DEFAULT 1` **does not automatically make category 1 exist**. On insert, the system still checks whether `1` satisfies the FK (per the DBMS's constraint rules/state).

If the default violates the FK, `INSERT` fails. A default only supplies a value; it does not create the referenced parent row.

### 7.5. Triggers and Other Mechanisms Can Interfere

In real systems, `BEFORE INSERT`/`AFTER INSERT` triggers or DBMS-specific rules can populate, transform, or reject values. If an inserted row differs from its declared default expression, inspect **all write-path mechanisms on the table**, rather than blaming `DEFAULT` alone.

How triggers interact with identities and defaults varies across DBMSs. This lesson focuses on `INSERT` semantics and explicitly declared auto-generated columns.

## 8. IDENTITY: DBMS-Generated Identifier Columns

### 8.1. GENERATED ALWAYS AS IDENTITY in PostgreSQL

The sample table uses:

~~~sql
item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY
~~~

This is the SQL-standard style **identity** column declaration supported by PostgreSQL.

On insert:

~~~sql
INSERT INTO inventory_items (sku, item_name)
VALUES ('BK-040', 'Book with Auto ID')
RETURNING item_id, sku;
~~~

the caller does not supply `item_id`. The DBMS draws the value from the identity mechanism attached to the column.

Three related yet distinct concepts:

- **`IDENTITY`**: mechanism that generates identifier values per DBMS configuration.
- **`PRIMARY KEY`**: row-identification constraint forbidding `NULL` and duplicate keys.
- **`UNIQUE`**: constraint preventing duplicate values per DBMS type/collation/NULL rules.

`IDENTITY` **does not automatically replace all row-uniqueness constraints**. In PostgreSQL, identity alone does not guarantee uniqueness in every scenario; you still need `PRIMARY KEY` or `UNIQUE` to enforce uniqueness at the data level.

### 8.2. GENERATED ALWAYS vs. GENERATED BY DEFAULT

PostgreSQL supports two declarations:

~~~sql
CREATE TABLE identity_always_demo (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    label TEXT NOT NULL
);

CREATE TABLE identity_by_default_demo (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    label TEXT NOT NULL
);
~~~

**`GENERATED ALWAYS`**: the database generates the ID during normal `INSERT`s. To supply an explicit ID, PostgreSQL requires special override syntax as appropriate.

~~~sql
INSERT INTO identity_always_demo (label)
VALUES ('A')
RETURNING id;
~~~

Intentionally invalid example:

~~~sql
-- PostgreSQL: rejected without OVERRIDING SYSTEM VALUE.
INSERT INTO identity_always_demo (id, label)
VALUES (100, 'Manual ID Input');
~~~

PostgreSQL allows an override when genuinely needed for data migration:

~~~sql
INSERT INTO identity_always_demo (id, label)
OVERRIDING SYSTEM VALUE
VALUES (100, 'Migrated Data');
~~~

However, **only override IDs when there is a clear business or migration need**, because doing so can collide with keys or leave the underlying sequence out of sync with inserted data.

**`GENERATED BY DEFAULT`**: the system generates an ID when omitted or given `DEFAULT`, yet accepts an explicit value using normal syntax:

~~~sql
INSERT INTO identity_by_default_demo (label)
VALUES ('Auto-generated')
RETURNING id;

INSERT INTO identity_by_default_demo (id, label)
VALUES (100, 'Existing ID')
RETURNING id;
~~~

Even with `BY DEFAULT`, `PRIMARY KEY` still forbids two rows from having the same `id`.

### 8.3. SERIAL and Sequences in PostgreSQL

An older pattern still seen widely:

~~~sql
CREATE TABLE serial_demo (
    id BIGSERIAL PRIMARY KEY,
    label TEXT NOT NULL
);
~~~

In PostgreSQL, `SERIAL`/`BIGSERIAL` is **shorthand syntax** that creates an integer column whose default draws from a sequence; it is not a true standalone auto-increment type in the same sense as `IDENTITY`.

In new code, `GENERATED ... AS IDENTITY` usually expresses auto-generation intent more cleanly. Still, understand existing databases and migrations before converting an active `SERIAL` column to identity.

### 8.4. Never Generate IDs Using MAX(id) + 1

A dangerous mistake:

~~~sql
-- DO NOT use this to generate keys in concurrent applications.
INSERT INTO some_table (id, label)
SELECT COALESCE(MAX(id), 0) + 1, 'New'
FROM some_table;
~~~

When two transactions read `MAX(id)` before either commits, both can pick **the exact same ID**. At least one transaction will fail with a key error or require heavy locking.

Always use DBMS-managed identity, sequences, or auto-increment combined with `PRIMARY KEY`, rather than scanning `MAX(id)`.

## 9. Generated/Computed Columns: Distinct from IDENTITY and DEFAULT

In SQL, the phrase **“auto-generated column”** can refer to several technologies. Distinguish them carefully:

| Mechanism | Example | When Does It Get a Value? | Computation Source |
| --- | --- | --- | --- |
| `DEFAULT` | `stock_qty DEFAULT 0` | When omitted or given `DEFAULT` | Default expression |
| Identity/auto-increment | `id GENERATED ... AS IDENTITY` | DBMS generates identifier per configuration | ID generator / sequence / counter |
| Generated/computed column | `line_total GENERATED ALWAYS AS (qty * price) STORED` | DBMS computes from column expression | Values of the row itself |
| Trigger | Trigger on `INSERT` | When trigger event/condition fires | Trigger logic |
| Implicit row ID | SQLite rowid table | Per engine rules | Internal storage/key structure |

### 9.1. Example of a STORED Generated Column in PostgreSQL

Create an invoice line items table:

~~~sql
CREATE TABLE invoice_lines (
    line_id     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_code  VARCHAR(30) NOT NULL,
    quantity    INTEGER NOT NULL DEFAULT 1,
    unit_price  NUMERIC(12, 2) NOT NULL,
    line_total  NUMERIC(14, 2)
        GENERATED ALWAYS AS (quantity * unit_price) STORED,

    CONSTRAINT chk_line_quantity CHECK (quantity > 0),
    CONSTRAINT chk_line_unit_price CHECK (unit_price >= 0)
);
~~~

Here:

- `line_id` is an **identity** identifier.
- `quantity` has **DEFAULT 1**, applied if quantity is omitted.
- `unit_price` must be supplied by the application since it is `NOT NULL` with no default.
- `line_total` is a **generated column**, computed by the DBMS as `quantity * unit_price`.

Insert a line item:

~~~sql
INSERT INTO invoice_lines (order_code, unit_price)
VALUES ('ORD-001', 25000.00)
RETURNING
    line_id,
    order_code,
    quantity,
    unit_price,
    line_total;
~~~

The result looks like:

| line_id | order_code | quantity | unit_price | line_total |
| ---: | --- | ---: | ---: | ---: |
| *auto-generated* | ORD-001 | 1 | 25000.00 | 25000.00 |

Insert two units:

~~~sql
INSERT INTO invoice_lines (
    order_code, quantity, unit_price
)
VALUES (
    'ORD-002', 2, 15000.00
)
RETURNING quantity, unit_price, line_total;
-- 2, 15000.00, 30000.00
~~~

### 9.2. Do Not Pass Computed Values into a Generated Column

The following statement is invalid for a PostgreSQL generated column:

~~~sql
-- ERROR: attempting to manually pass line_total = 12345.
INSERT INTO invoice_lines (
    order_code,
    quantity,
    unit_price,
    line_total
)
VALUES (
    'ORD-003',
    2,
    15000.00,
    12345.00
);
~~~

The DBMS prevents callers from writing arbitrary values into `line_total` because it is defined as **GENERATED ALWAYS AS (...)**. In PostgreSQL, a generated column may accept `DEFAULT` in certain `INSERT` contexts, but never an arbitrary explicit computed value.

The right way is to **supply only the input columns** of the formula:

~~~sql
INSERT INTO invoice_lines (
    order_code, quantity, unit_price
)
VALUES (
    'ORD-003', 2, 15000.00
);
~~~

The DBMS calculates `line_total = 30000.00`.

### 9.3. Generated Columns Update When Inputs Are Updated

For a `STORED` generated column, changing `quantity` from `2` to `3` causes the system to recompute the stored value according to the generated column rule:

~~~sql
UPDATE invoice_lines
SET quantity = 3
WHERE order_code = 'ORD-003'
RETURNING quantity, unit_price, line_total;
-- quantity = 3, unit_price = 15000, line_total = 45000
~~~

This is where it differs from `DEFAULT`: a default does not re-run every time another column is updated. A generated column expresses a **computed dependency**, whereas a default is a **fallback value used on creation or explicit default assignment**.

### 9.4. STORED vs. VIRTUAL

Some DBMSs support two kinds of generated columns:

- **`STORED`/`PERSISTED`**: the value is computed and persisted per engine mechanics;
- **`VIRTUAL`/non-persisted**: the value is evaluated on read or via virtual engine rules.

PostgreSQL and other DBMSs differ in support by version; MySQL, SQLite, and SQL Server each have their own syntax. Do not assume every system shares the exact same `STORED`, `VIRTUAL`, or indexing rules for generated columns.

**In short:** an identity column auto-generates an **ID**; a generated/computed column auto-computes a **value from an expression**; a default provides a value **when no explicit data is supplied**.

## 10. Auto-Generated Columns Do Not Guarantee Contiguous ID Sequences

### 10.1. Why Do Gaps Appear in ID Sequences?

Suppose rows have `item_id` values 1, 2, 5, 8. That alone does not prove bad deletions or system corruption.

An identity/sequence mechanism can develop gaps due to:

- A transaction drew a sequence number and then rolled back (`ROLLBACK`);
- An `INSERT` failed due to `UNIQUE` or another constraint;
- Retries after errors, conflict resolution, or concurrent writes;
- DBMS pre-allocation / sequence caching;
- Deleted rows or administrative data imports/migrations.

In PostgreSQL, allocated sequence numbers are normally **not rolled back like transactional row data**. Never use identity columns when you require an **unbroken, gapless number series**.

### 10.2. Identity Is Not an Event Clock

A larger ID **does not necessarily** mean a transaction finished committing later in all cases. In systems with concurrent transactions, ID acquisition order can differ from commit order; manual overrides or historical data imports can also occur.

To find the newest order or most recently created row, define a **business timestamp column and tie-breaker**. An identity serves as a stable key, not an automatic proof of row creation time.

### 10.3. Do Not Promise Unbounded ID Growth

`INTEGER`/`BIGINT` columns have finite ranges; identities can exhaust their range. Step increments, max limits, or cycling settings can also affect sequences. Monitor high-volume systems and pick an integer width appropriate for long-term storage needs.

### 10.4. Auto-Generated IDs Do Not Replace Business Keys

`item_id` is a **surrogate key**. In `inventory_items`, `sku` is a business code that must stay unique and is protected by `UNIQUE`.

Two rows could easily end up with different `item_id` values yet identical SKUs if the schema lacked proper constraints. Using identity only guarantees a convenient identifier per row—it does not enforce other business uniqueness rules.

## 11. Retrieving Newly Generated Values After INSERT

### 11.1. PostgreSQL: RETURNING

Practical pattern:

~~~sql
INSERT INTO inventory_items (
    sku, item_name
)
VALUES (
    'BK-050', 'New Book'
)
RETURNING
    item_id,
    sku,
    stock_qty,
    item_status,
    created_at;
~~~

`RETURNING` lets the application receive generated/populated values right after `INSERT` creates the row.

Where supported by the engine/version, it can return multiple columns across multiple rows:

~~~sql
INSERT INTO inventory_items (
    sku, item_name
)
VALUES
    ('BK-051', 'Book One'),
    ('BK-052', 'Book Two')
RETURNING item_id, sku;
~~~

Do not assume the row order of `RETURNING` is a guaranteed ordering contract across every engine and query plan. Use `sku` or a business key to correlate results back to inputs when needed, or rely on an explicitly documented API contract.

### 11.2. JDBC: PreparedStatement and Generated Keys

In Java, JDBC provides a way to retrieve keys generated by an insert statement:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.Statement;

String sql = """
    INSERT INTO inventory_items (sku, item_name)
    VALUES (?, ?)
    """;

try (PreparedStatement ps = connection.prepareStatement(
        sql,
        Statement.RETURN_GENERATED_KEYS)) {

    ps.setString(1, "BK-060");
    ps.setString(2, "Book from JDBC");

    int changed = ps.executeUpdate();
    if (changed != 1) {
        throw new IllegalStateException("INSERT did not create exactly 1 row");
    }

    try (ResultSet keys = ps.getGeneratedKeys()) {
        if (keys.next()) {
            long newItemId = keys.getLong(1);
            System.out.println("New item ID = " + newItemId);
        } else {
            throw new IllegalStateException("No generated key returned");
        }
    }
}
~~~

Key retrieval support and returned columns/order in `getGeneratedKeys()` depend on the driver. Some drivers let you specify the exact column names to fetch to avoid ambiguity, such as `prepareStatement(sql, new String[]{"item_id"})` when supported.

With PostgreSQL JDBC, you can also use `INSERT ... RETURNING item_id` directly via `executeQuery()`:

~~~java
String sql = """
    INSERT INTO inventory_items (sku, item_name)
    VALUES (?, ?)
    RETURNING item_id
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "BK-061");
    ps.setString(2, "Book from RETURNING");

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            long itemId = rs.getLong("item_id");
            System.out.println(itemId);
        }
    }
}
~~~

**Important:** never insert a row and then run:

~~~sql
SELECT MAX(item_id) FROM inventory_items;
~~~

to guess the newly generated ID. In a multi-user system, another transaction may have inserted a newer row; `MAX` is not a key-retrieval API for **your own `INSERT` statement**.

### 11.3. Retrieving Keys Using DBMS-Specific Mechanisms

Common techniques:

- PostgreSQL: `INSERT ... RETURNING`.
- SQL Server: `OUTPUT INSERTED.id` (`OUTPUT` placed in its required position inside `INSERT`).
- Modern SQLite: `RETURNING` on supported versions.
- MySQL: driver generated-keys API or connection-scoped `LAST_INSERT_ID()`, subject to specific rules.
- Oracle: `RETURNING ... INTO` via API/PLSQL or driver generated keys.

Do not copy one engine's exact syntax into another. Above all, key retrieval must be safe within the **executing connection and statement context**, never relying on table-wide `MAX`.

## 12. Concurrent INSERTs, Errors, and Transactions

### 12.1. Constraint Errors Do Not Mean Allocated IDs Are Reused

In PostgreSQL, consider:

~~~sql
BEGIN;

INSERT INTO inventory_items (sku, item_name)
VALUES ('BK-070', 'Transaction Book')
RETURNING item_id;

ROLLBACK;
~~~

The row was created inside the transaction and rolled back, so **that row no longer exists** after rollback. Yet the identity/sequence value allocated during the insert **might not be returned** for reuse.

Therefore, do not test exercises assuming “the next insert will definitely reclaim the rolled-back ID.”

### 12.2. Multi-Row Inserts and Single-Row Errors

In DBMSs with statement-level transaction atomicity, a multi-row `INSERT` violating a constraint generally fails the entire statement. However, error handling, import modes, conflicts, and accepted row counts can vary across engines and settings.

PostgreSQL example:

~~~sql
-- Contains negative stock_qty -> CHECK error, the INSERT fails.
INSERT INTO inventory_items (
    sku, item_name, stock_qty
)
VALUES
    ('BK-071', 'Valid Book', 5),
    ('BK-072', 'Invalid Book', -3);
~~~

Do not use this pattern expecting rows to skip errors one by one. If you want to accept valid rows and reject invalid ones individually, build an explicit **validation and staged loading workflow**, or use a carefully controlled dialect feature.

### 12.3. ON CONFLICT Does Not Automatically Revert Sequences

PostgreSQL supports `ON CONFLICT` for handling key duplicates. Keep in mind that attempting an `INSERT` can consume an identity/sequence value **even when the conflict later takes an update or skip branch**, depending on the execution path.

Hence, never rely on contiguous identity numbers to count records, invoices, or order numbers. If you need **gapless** document numbering, build a dedicated business numbering mechanism with appropriate synchronization and trade-offs; identity columns are not gapless numbering tools.

## 13. Cross-DBMS Syntax: DEFAULT, Auto-Increment, and Generated Columns

The same requirement—“insert a row without passing a key”—takes different syntax across engines.

### 13.1. PostgreSQL

Key declaration:

~~~sql
CREATE TABLE pg_items (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    label TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Insert:

~~~sql
INSERT INTO pg_items (label)
VALUES ('A')
RETURNING id, created_at;
~~~

Characteristics:

- `GENERATED ALWAYS AS IDENTITY` or `GENERATED BY DEFAULT AS IDENTITY`;
- `SERIAL`/`BIGSERIAL` is the older sequence-backed shorthand;
- `DEFAULT VALUES` is supported;
- `RETURNING` retrieves post-insert values;
- Generated/computed columns use syntax like `GENERATED ALWAYS AS (expr) STORED` on supported versions.

### 13.2. MySQL

An equivalent design in purpose:

~~~sql
CREATE TABLE mysql_items (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    label VARCHAR(100) NOT NULL,
    quantity INT NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Insert:

~~~sql
INSERT INTO mysql_items (label)
VALUES ('A');
~~~

Characteristics:

- `AUTO_INCREMENT` is the standard key-generation mechanism;
- `DEFAULT` and `NULL` behavior depends on column types, constraints, and **SQL mode**;
- Strict vs. non-strict mode affects whether missing or mistyped values are rejected or coerced; never rely on permissive modes to sanitize bad inputs;
- `VIRTUAL`/`STORED` generated columns are available depending on version.

MySQL computed column example:

~~~sql
CREATE TABLE mysql_lines (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    quantity INT NOT NULL DEFAULT 1,
    unit_price DECIMAL(12, 2) NOT NULL,
    line_total DECIMAL(14, 2)
        GENERATED ALWAYS AS (quantity * unit_price) STORED
);
~~~

Details such as inserting `0`/`NULL` into an `AUTO_INCREMENT` column, how defaults are evaluated, and `DEFAULT VALUES` support should not be assumed from PostgreSQL; check your MySQL version and SQL mode.

### 13.3. SQL Server

SQL Server uses the `IDENTITY(seed, increment)` property:

~~~sql
CREATE TABLE dbo.sqlserver_items (
    id BIGINT IDENTITY(1, 1) PRIMARY KEY,
    label NVARCHAR(100) NOT NULL,
    quantity INT NOT NULL DEFAULT (0),
    created_at DATETIME2 NOT NULL DEFAULT (SYSDATETIME())
);
~~~

Insert and retrieve ID:

~~~sql
INSERT INTO dbo.sqlserver_items (label)
OUTPUT INSERTED.id, INSERTED.quantity
VALUES (N'A');
~~~

Key specifics:

- `IDENTITY(1,1)` specifies seed and increment;
- To insert explicit identity values during data imports, SQL Server provides `SET IDENTITY_INSERT ... ON` subject to specific rules;
- `OUTPUT INSERTED...` retrieves values from inserted rows;
- Computed columns use `AS (expression)`, optionally with `PERSISTED` when eligible.

SQL Server computed column example:

~~~sql
CREATE TABLE dbo.sqlserver_lines (
    id BIGINT IDENTITY(1,1) PRIMARY KEY,
    quantity INT NOT NULL DEFAULT (1),
    unit_price DECIMAL(12,2) NOT NULL,
    line_total AS (quantity * unit_price) PERSISTED
);
~~~

Do not use PostgreSQL's `GENERATED ALWAYS AS IDENTITY` as equivalent syntax for an `id` column in standard T-SQL.

### 13.4. SQLite

In a typical SQLite **rowid table**:

~~~sql
CREATE TABLE sqlite_items (
    id INTEGER PRIMARY KEY,
    label TEXT NOT NULL,
    quantity INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

When `id` is omitted, SQLite automatically assigns a `ROWID`, and `id INTEGER PRIMARY KEY` acts as an alias for the rowid in a rowid table. This mechanism **differs** from PostgreSQL's sequence-based identity.

SQLite also offers the keyword:

~~~sql
id INTEGER PRIMARY KEY AUTOINCREMENT
~~~

however, **`AUTOINCREMENT` is unnecessary in most cases**. It alters ROWID reuse rules, adds extra overhead, and **still does not guarantee a gapless sequence**. Understand `INTEGER PRIMARY KEY` behavior and your actual requirements before choosing it.

SQLite supports generated columns in modern versions with `VIRTUAL` or `STORED`:

~~~sql
CREATE TABLE sqlite_lines (
    id INTEGER PRIMARY KEY,
    quantity INTEGER NOT NULL DEFAULT 1,
    unit_price NUMERIC NOT NULL,
    line_total NUMERIC
        GENERATED ALWAYS AS (quantity * unit_price) STORED
);
~~~

SQLite supports `RETURNING` in newer releases; do not assume very old SQLite versions share that feature. SQLite's flexible type affinity also means you must pay attention to type/constraint enforcement rather than relying solely on column declarations.

### 13.5. Oracle

In Oracle Database versions supporting identity columns:

~~~sql
CREATE TABLE oracle_items (
    id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    label VARCHAR2(100) NOT NULL,
    quantity NUMBER DEFAULT 0 NOT NULL
);
~~~

Characteristics:

- Oracle supports identity clauses like `GENERATED ALWAYS` or `BY DEFAULT` depending on version;
- Oracle offers **`DEFAULT ON NULL`** when you want a default applied even on explicit `NULL`, though **that is engine-specific syntax/semantics**, not common across all DBMSs;
- Oracle has the well-known rule that empty strings in many character types are treated as `NULL`;
- Retrieving IDs after insert can use `RETURNING ... INTO` depending on runtime/driver.

Illustrative Oracle `DEFAULT ON NULL` example:

~~~sql
-- Oracle example on supporting versions:
CREATE TABLE oracle_defaults (
    id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    status_code VARCHAR2(20) DEFAULT ON NULL 'DRAFT' NOT NULL
);
~~~

For `status_code`, passing an explicit `NULL` is converted to the default value per `DEFAULT ON NULL`. **Do not port this expectation to PostgreSQL and assume `NULL` turns into a default automatically**.

### 13.6. Quick Comparison Table

| Requirement | PostgreSQL | MySQL | SQL Server | SQLite | Oracle |
| --- | --- | --- | --- | --- | --- |
| Generated numeric key | `GENERATED ... AS IDENTITY` / sequence | `AUTO_INCREMENT` | `IDENTITY(1,1)` | `INTEGER PRIMARY KEY` in rowid table | `GENERATED ... AS IDENTITY` |
| Constant default | `DEFAULT 0` | `DEFAULT 0` | `DEFAULT (0)` | `DEFAULT 0` | `DEFAULT 0` |
| Timestamp default | `DEFAULT CURRENT_TIMESTAMP` | `DEFAULT CURRENT_TIMESTAMP` (type-dependent) | `DEFAULT (SYSDATETIME())` | `DEFAULT CURRENT_TIMESTAMP` | Oracle type/function, e.g., `SYSTIMESTAMP` |
| Retrieve ID after INSERT | `RETURNING` | Driver generated keys / `LAST_INSERT_ID()` | `OUTPUT INSERTED.id` | `RETURNING` on supporting versions | `RETURNING ... INTO` / driver |
| Expression-computed column | Generated column by version | Generated `VIRTUAL`/`STORED` | Computed `AS (...)`, optionally `PERSISTED` | Generated `VIRTUAL`/`STORED` by version | Virtual/generated features by version |
| Does explicit `NULL` trigger a normal default? | No | Do not assume universally; depends on SQL mode and definition | No for standard defaults | No | Supports `DEFAULT ON NULL` if explicitly declared |

This table is meant for **orientation**, not as a replacement for exact version syntax documentation. When building multi-DBMS systems, check ID types, default timestamps, generated-key retrieval mechanisms, and generated-column support closely.

## 14. Applications and ORMs: Omitting a Field vs. Passing null

Not all bugs come from hand-written SQL. When using Java, ORMs, REST APIs, or import tools, the generated `INSERT` statement may differ from what you intended.

### 14.1. Similar JSON Can Lead to Different SQL

Two sample payloads:

~~~json
{
  "sku": "BK-080",
  "itemName": "REST Book"
}
~~~

and:

~~~json
{
  "sku": "BK-081",
  "itemName": "Another REST Book",
  "note": null
}
~~~

If the application enforces the policy:

- Missing field → **omit the column from INSERT**;
- Field present with `null` → **insert explicit `NULL`**;

then the outcome for `note DEFAULT 'No notes yet'` differs. The first payload receives the default; the second stores `NULL`.

However, some ORMs always list all columns and bind `NULL` for unset object fields, even when the client omitted the property. In that case, **database defaults may not be triggered** as expected.

**Never assume from JSON or an entity class that the database definitely sees an omitted column.** Inspect the actual SQL emitted by your driver/ORM, along with annotations, default mappings, and dynamic-insert settings in your framework.

### 14.2. Java Field Initializers Do Not Replace Database Defaults

For example, a class with:

~~~java
private int stockQty = 0;
private String status = "DRAFT";
~~~

provides **Java initialization values**. If the ORM includes them in `INSERT`, the database receives **explicit values** and never falls back to column defaults. That can work fine, yet you must decide where the **source of truth** for default rules lives.

When multiple applications write to the same table, database defaults enforce consistency whenever columns are omitted; application defaults keep domain logic explicit before sending data. Both layers can work together, as long as Java does not drift out of sync (e.g., `'DRAFT'` in Java vs. `'ACTIVE'` in the schema).

### 14.3. Do Not Pass Client-Chosen Identities

A product-creation API typically accepts:

~~~json
{
  "sku": "BK-082",
  "itemName": "App Book",
  "stockQty": 10
}
~~~

but should avoid letting clients supply an arbitrary `itemId` when the table uses `GENERATED ALWAYS AS IDENTITY`. The server/DBMS generates the key and **returns it in the response** after a successful `INSERT`.

Distinguish between the **internal DBMS-generated ID** and the **business code** `sku`, which users may provide subject to validation.

### 14.4. Use Parameterization with INSERT

JDBC example:

~~~java
String sql = """
    INSERT INTO inventory_items (sku, item_name, stock_qty)
    VALUES (?, ?, ?)
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "BK-083");
    ps.setString(2, "Safe Book");
    ps.setInt(3, 5);
    ps.executeUpdate();
}
~~~

Never concatenate user input into SQL strings. Also, never pass the string `"DEFAULT"` into a placeholder hoping the DBMS treats it as the `DEFAULT` keyword: placeholders bind **data values**, not SQL syntax tokens.

When a default is needed, **omit the column from the INSERT statement** or emit the explicit `DEFAULT` keyword from trusted structural code. If column lists vary per request, build dynamic SQL strictly from an **allowlisted set of column names** while still binding values via parameters.

## 15. Common Mistakes and Misconceptions

| Mistake / Misconception | Consequence | Correct Understanding |
| --- | --- | --- |
| “Omitting a column makes the database skip its constraints.” | `INSERT` can still fail `NOT NULL`/`CHECK` | The new row must be valid after the DBMS fills values |
| “With `DEFAULT`, passing `NULL` also uses the default.” | Nullable columns store explicit `NULL` | Omit the column or use `DEFAULT`; dialect exceptions like Oracle `DEFAULT ON NULL` |
| “`NULL` is the string `'NULL'`.” | Broken missing-data checks | Use `IS NULL`/`IS NOT NULL` |
| “`NOT NULL DEFAULT 0` allows passing NULL because 0 exists.” | `INSERT` fails `NOT NULL` | Default applies only when requested or column is omitted |
| “`CHECK (qty >= 0)` always forbids NULL.” | `UNKNOWN` passes `CHECK` | Add `NOT NULL` when a value is mandatory |
| “`DEFAULT VALUES` works on every table.” | Fails if required columns lack defaults | Only valid when every required value comes from defaults/generators |
| “Identity guarantees contiguous keys 1, 2, 3...” | Gaps can occur | Identity generates keys, not gapless numbering |
| “Identity guarantees uniqueness across all write paths.” | Overrides/sequences can collide | Keep `PRIMARY KEY` or `UNIQUE` |
| “The largest ID is the row I just inserted.” | Wrong under concurrent users | Use `RETURNING`/`OUTPUT`/generated keys |
| “A larger ID definitely committed later.” | False under concurrency/overrides | Store timestamps and explicit business ordering |
| “PostgreSQL `SERIAL` is completely identical to `IDENTITY`.” | Confuses sequence default with identity features | Understand sequence-backed defaults vs. identity |
| “Generated columns and DEFAULT are the same.” | Invalid formulas referencing columns | Use `GENERATED ... AS (...)` for same-row expressions |
| “You can pass any `line_total` into a generated column.” | Fails because only the DBMS computes it | Supply quantity/price and let the DBMS compute the total |
| “`DEFAULT CURRENT_TIMESTAMP` auto-updates on UPDATE.” | `updated_at` stays stale | Implement update logic separately per requirements |
| “Missing ORM field always omits the column from INSERT.” | ORM may explicitly bind `NULL` | Inspect generated SQL and ORM configuration |
| “`AUTO_INCREMENT`, `IDENTITY`, and `ROWID` share syntax.” | Fails on other DBMSs | Use exact syntax for your DBMS and version |
| “`INSERT ... SELECT` can put `DEFAULT` in any SELECT expression.” | Syntax error on many engines | Omit target columns that should take defaults |
| “`COALESCE(input, 0)` always equals the schema default.” | Diverges if schema default changes/differs from 0 | Define clear business fallbacks and source of truth |

## 16. Practice Exercises

These exercises use the `inventory_items`, `insert_events`, and `invoice_lines` tables from the lesson. To run them repeatedly, change SKUs/order codes to avoid `UNIQUE` collisions with existing data. Snippets marked **“error”** are for analysis only, not to be run in production.

### Exercise 1 — Predict Values When Columns Are Omitted

Given the initial `inventory_items` schema, what does this statement place into `stock_qty`, `item_status`, `note`, and `created_at`?

~~~sql
INSERT INTO inventory_items (sku, item_name)
VALUES ('EX-001', 'Exercise One')
RETURNING item_id, stock_qty, item_status, note, created_at;
~~~

**Solution:** `stock_qty = 0`; `item_status = 'DRAFT'`; `note = 'No notes yet'`; `created_at` from `CURRENT_TIMESTAMP` per DBMS/transaction; `item_id` generated by identity. Do not guess a specific `item_id` or timestamp.

### Exercise 2 — DEFAULT vs. NULL on note

Read both statements:

~~~sql
INSERT INTO inventory_items (sku, item_name, note)
VALUES ('EX-002', 'Exercise Two A', DEFAULT);

INSERT INTO inventory_items (sku, item_name, note)
VALUES ('EX-003', 'Exercise Two B', NULL);
~~~

**Question:** Which row has `note IS NULL = TRUE`?

**Solution:** Only `EX-003`. `EX-002` uses the default string `'No notes yet'`; `EX-003` explicitly stores `NULL` because `note` allows `NULL`.

### Exercise 3 — NULL into a NOT NULL Column

Predict the outcome:

~~~sql
INSERT INTO inventory_items (
    sku, item_name, stock_qty
)
VALUES ('EX-004', 'Exercise Three', NULL);
~~~

**Solution:** In PostgreSQL, the insert fails with a `NOT NULL` error because `stock_qty` requires a value. `DEFAULT 0` does not override an explicit `NULL`. To use the default, omit `stock_qty` or write `DEFAULT` instead of `NULL`.

### Exercise 4 — DEFAULT VALUES

Why does:

~~~sql
INSERT INTO inventory_items DEFAULT VALUES;
~~~

fail, whereas:

~~~sql
INSERT INTO insert_events DEFAULT VALUES;
~~~

can succeed?

**Solution:** `inventory_items` has `sku` and `item_name` marked `NOT NULL` with no default; a defaults-only row cannot satisfy the constraints. `insert_events` has defaults for `event_type` and `created_at`, identity for `event_id`, and `detail` is nullable with no default so it can receive `NULL`.

### Exercise 5 — Multiple Rows, Some Using DEFAULT

Write an `INSERT` adding two products:

- `EX-005`: default `stock_qty`, default status;
- `EX-006`: `stock_qty = 8`, `item_status = 'ACTIVE'`.

**Solution:**

~~~sql
INSERT INTO inventory_items (
    sku, item_name, stock_qty, item_status
)
VALUES
    ('EX-005', 'Exercise Five A', DEFAULT, DEFAULT),
    ('EX-006', 'Exercise Five B', 8, 'ACTIVE')
RETURNING sku, stock_qty, item_status;
~~~

Result: `EX-005` uses `0, DRAFT`, while `EX-006` uses `8, ACTIVE`.

### Exercise 6 — CHECK Does Not Replace NOT NULL

Suppose a column is:

~~~sql
quantity INTEGER CHECK (quantity >= 0)
~~~

**Question:** Does it definitely reject `quantity = NULL`?

**Solution:** **No.** `NULL >= 0` evaluates to `UNKNOWN`; SQL `CHECK` constraints typically reject `FALSE` but allow `UNKNOWN`. To require a quantity, declare `NOT NULL`; to default to 0 when omitted, add `DEFAULT 0`.

### Exercise 7 — GENERATED ALWAYS AS IDENTITY

Why is the following not a normal `INSERT` in PostgreSQL?

~~~sql
INSERT INTO inventory_items (
    item_id, sku, item_name
)
VALUES (900, 'EX-007', 'Exercise Seven');
~~~

**Solution:** `item_id` is declared `GENERATED ALWAYS AS IDENTITY`, so callers normally do not supply an explicit ID. If you genuinely need to import existing IDs, PostgreSQL provides `OVERRIDING SYSTEM VALUE` and you must handle key collisions and sequence syncing; never use overrides casually in regular application code.

### Exercise 8 — BY DEFAULT AS IDENTITY

Compare:

~~~sql
CREATE TABLE example_identity (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    label TEXT NOT NULL
);
~~~

with `GENERATED ALWAYS AS IDENTITY`.

**Solution:** `BY DEFAULT` lets the DBMS generate a key when omitted or given `DEFAULT`, while still accepting explicit IDs via normal syntax in PostgreSQL. `ALWAYS` enforces stricter control against explicit IDs and typically requires an override clause. Both still need `PRIMARY KEY` or a unique constraint.

### Exercise 9 — Generated Column Computing Amount

Against `invoice_lines`:

~~~sql
INSERT INTO invoice_lines (
    order_code, quantity, unit_price
)
VALUES (
    'EX-009', 3, 12000.00
)
RETURNING quantity, unit_price, line_total;
~~~

**Solution:** `quantity = 3`, `unit_price = 12000`, and `line_total = 36000` computed by the generated expression `quantity * unit_price`. You do not pass `line_total`.

### Exercise 10 — Generated Column vs. DEFAULT

Two people state:

- A: “`line_total` receives a single default value only at `INSERT` time.”
- B: “`line_total` is computed from `quantity` and `unit_price` per the generated column definition.”

Who is right?

**Solution:** **B.** `line_total` is a computed column. When source data `quantity`/`unit_price` changes via `UPDATE`, the system recomputes the `STORED` generated value per engine rules; a default does not re-evaluate automatically when another column changes.

### Exercise 11 — Why Not Use MAX(id)+1?

Suppose two applications concurrently create new products and both run:

~~~sql
SELECT MAX(item_id) + 1
FROM inventory_items;
~~~

**Solution:** Both transactions can read the same `MAX` and pick the same ID before either commits. That is a race condition; let the DBMS assign identity/sequence values protected by `PRIMARY KEY`, and retrieve the ID from the insert result or driver.

### Exercise 12 — Gaps in Identity Sequences

A transaction inserts a row, receives ID 25, and then executes `ROLLBACK`. The next insert receives ID 26. Can you conclude data was lost?

**Solution:** **No.** In PostgreSQL, sequences do not roll back allocated numbers; gaps happen naturally. Identity columns exist to identify rows, not to act as contiguous counters or gapless document numbers.

### Exercise 13 — Write INSERT and Retrieve ID in JDBC

Write Java/JDBC code to insert a new product, let the DBMS generate `item_id`, and retrieve the key.

**Suggested Solution:**

~~~java
String sql = """
    INSERT INTO inventory_items (sku, item_name)
    VALUES (?, ?)
    """;

try (PreparedStatement ps = connection.prepareStatement(
        sql,
        Statement.RETURN_GENERATED_KEYS)) {
    ps.setString(1, "EX-013");
    ps.setString(2, "Exercise Thirteen");
    ps.executeUpdate();

    try (ResultSet rs = ps.getGeneratedKeys()) {
        if (rs.next()) {
            long id = rs.getLong(1);
            System.out.println(id);
        }
    }
}
~~~

`getGeneratedKeys` support and returned columns depend on the driver; when targeting PostgreSQL specifically, you can also use `RETURNING item_id`.

### Exercise 14 — Distinguish Omitted Data vs. NULL from an API

One request omits the `note` property; another includes `"note": null`. Assuming the API maps these cleanly to “omit column” and “pass `NULL`,” what does the database store?

**Solution:** The first request gets the default `'No notes yet'`; the second stores `NULL` (since the column is nullable). However, if an ORM always includes the column in `INSERT` and binds `NULL`, both may end up `NULL`. Check the actual SQL and API/ORM conventions.

### Exercise 15 — Does Changing DEFAULT Modify Existing Rows?

Suppose after several `DRAFT` rows already exist, you run:

~~~sql
ALTER TABLE inventory_items
ALTER COLUMN item_status SET DEFAULT 'ACTIVE';
~~~

**Solution:** Existing rows storing `'DRAFT'` **do not automatically change** to `ACTIVE`. The new default applies to subsequent default assignments and inserts. To change existing rows' status, run an explicit `UPDATE` with clear filtering conditions.

### Exercise 16 — Pick the Right Mechanism

Choose the most appropriate mechanism for each requirement:

1. Generate a unique internal key per product;
2. Default stock quantity to 0 if omitted;
3. Compute invoice line amount as quantity times unit price;
4. Record database-supplied row creation timestamp;
5. Reject statuses outside `DRAFT`, `ACTIVE`, `ARCHIVED`.

**Suggested Solution:**

1. Identity/auto-increment paired with `PRIMARY KEY`;
2. `DEFAULT 0` paired with `NOT NULL` and an appropriate `CHECK`;
3. Generated/computed column or another consistent DBMS calculation mechanism;
4. `DEFAULT CURRENT_TIMESTAMP`/corresponding timestamp function, with time zone rules;
5. `CHECK`, enum/lookup table, or domain constraint designed for the business rules.

No single `DEFAULT` mechanism replaces all five of these requirements.

## 17. Checklist for Designing INSERTs with Defaults and Auto-Generated Columns

Before adding a new table or writing `INSERT` logic in an application, answer:

1. **Which columns must the application supply?** Are they `NOT NULL` without artificial defaults?
2. **Which columns have genuinely valid business defaults?** For example, quantity 0 or status `DRAFT`.
3. **Which columns should allow `NULL`?** Do you distinguish “unknown” from “0,” empty string, or “none yet”?
4. **When a caller passes explicit `NULL`, what is the policy?** Store `NULL`, reject it, or convert to default via a DBMS-specific feature?
5. **How is the primary key generated?** Identity, sequence, auto-increment, or another ID scheme?
6. **Where are unique business constraints enforced?** Should `sku UNIQUE` stay alongside the surrogate identity PK?
7. **Which values depend on other columns in the same row?** Do you need a generated column or a separate computation?
8. **Must newly created rows be returned to the client?** Use `RETURNING`, `OUTPUT`, or generated keys appropriately.
9. **When INSERT fails or rolls back, is anything assuming contiguous IDs?** If so, fix the design.
10. **Does the ORM omit unset columns or bind NULL?** Have you inspected the actual generated SQL?
11. **What are the semantics of default timestamps?** Transaction time, statement time, or clock time, plus time zone and precision?
12. **When defaults change, do existing rows need migration?** `ALTER DEFAULT` does not automatically update existing rows.
13. **Does your dialect/version support the chosen syntax?** `GENERATED AS IDENTITY`, `AUTO_INCREMENT`, `RETURNING`, `PERSISTED`, and `DEFAULT ON NULL` are not identical across engines.

## 18. Summary

When inserting rows into a table, **omitting a column**, using the **`DEFAULT`** keyword, and passing **`NULL`** are three distinct choices:

- **Omit the column or use `DEFAULT`:** the DBMS applies the corresponding default expression or generation mechanism; if no default exists, the column may receive `NULL`, and all constraints still apply.
- **Pass explicit `NULL`:** normally stores `NULL` or is rejected by `NOT NULL`; standard defaults **do not activate automatically**, except with engine-specific features like Oracle `DEFAULT ON NULL`.
- **Identity/auto-increment:** lets the DBMS generate identifiers, but does not guarantee gapless sequences, event ordering, or replace business constraints.
- **Generated/computed columns:** derive values from a row-level expression, unlike a default used when input is omitted.

Even when SQL looks brief, clarify the **value source**, **missing-data rules**, **constraints**, **ID-retrieval method**, and **SQL dialect**. Good design lets the database enforce data integrity rules while keeping the application unambiguous about **providing no value** versus **explicitly requesting `NULL`**.
