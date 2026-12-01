# Changing Column Types, Default Values, and Nullability

A *database schema* is not always static. As an application evolves, a column that originally stored prices as strings may need to become numeric; an order status may need a default value; or a field previously allowed to be blank may need to become required. These changes are typically made with **`ALTER TABLE`**, yet modifying the schema of a table that **already holds data** is very different from creating a brand-new table.

For example, changing `total_amount` from text to numeric will fail if a row contains an unconvertible value like `'unknown'`. Adding `NOT NULL` to a column that still contains `NULL` will also fail. Setting `DEFAULT 'NEW'` on status does not automatically fix old orders that currently have `NULL` status. Understanding the three mechanisms—**data types, defaults, and nullability**—helps you evolve tables in line with business meaning and avoid data loss.

This lesson uses **PostgreSQL** as the demonstration environment, with SQL that can be run sequentially in a dedicated practice database. The principles apply broadly across relational DBMSs, though `ALTER TABLE` syntax and type-conversion behavior are not identical across PostgreSQL, MySQL, SQL Server, and Oracle Database.

## 1. Three column properties to distinguish

A column typically has a name, **data type**, **default value**, and **nullability (`NULL`) rule**. These properties answer different questions:

| Property | Question it answers | Examples |
|---|---|---|
| **Data type** | What kind of values does the column store, and with what range and precision? | `VARCHAR(30)`, `INTEGER`, `NUMERIC(12,2)`, `DATE` |
| **DEFAULT** | If an `INSERT` statement **omits** a value for the column, what is used? | `DEFAULT 'NEW'`, `DEFAULT 0` |
| **NULL / NOT NULL** | Is the column allowed to lack a value? | `status VARCHAR(20) NOT NULL` |

Example:

```sql
CREATE TABLE example_orders (
    id INTEGER PRIMARY KEY,
    status VARCHAR(20) NOT NULL DEFAULT 'NEW',
    total_amount NUMERIC(12, 2) DEFAULT 0
);
```

From this definition:

- `status` stores strings up to 20 characters, **disallows `NULL`**, and defaults to `'NEW'` when omitted in `INSERT`.
- `total_amount` stores decimal numbers with up to 12 digits total including 2 fractional digits; it defaults to `0` yet **still allows `NULL`** because `NOT NULL` is not declared.
- `DEFAULT` and `NOT NULL` are **two independent rules**. A column having a default does not mean it is guaranteed to be non-NULL in every situation.

Operations that change types, defaults, and nullability are primarily expressed using `ALTER TABLE`, part of the Data Definition Language (DDL).

## 2. Creating a sample table and data to track changes

Run the examples in a **dedicated learning database**, avoiding production tables or real data. First create `orders_demo` with an imperfect initial design:

```sql
CREATE TABLE orders_demo (
    order_id INTEGER PRIMARY KEY,
    status VARCHAR(20),
    total_text VARCHAR(20),
    customer_email VARCHAR(120)
);

INSERT INTO orders_demo (order_id, status, total_text, customer_email)
VALUES
    (101, 'PAID',    '120000.50', 'an@example.com'),
    (102, NULL,      '0',         NULL),
    (103, 'PENDING', NULL,        'chi@example.com');

SELECT order_id, status, total_text, customer_email
FROM orders_demo
ORDER BY order_id;
```

| order_id | status | total_text | customer_email |
|---:|---|---|---|
| 101 | PAID | `'120000.50'` | an@example.com |
| 102 | `NULL` | `'0'` | `NULL` |
| 103 | PENDING | `NULL` | chi@example.com |

The table has three areas to improve:

1. `total_text` is `VARCHAR(20)` even though the data represents monetary amounts; it should become `NUMERIC(12,2)` for proper arithmetic and numeric storage rules.
2. `status` currently has no default; new orders should default to `'NEW'` when the application omits status.
3. `status` currently contains `NULL`; once handling of existing records is decided, it should become **`NOT NULL`**.

`customer_email` remains optional; this example will not fabricate fake email addresses just to satisfy a constraint.

## 3. Changing a column's data type

### 3.1. PostgreSQL syntax

To alter a column's type:

```sql
ALTER TABLE ten_bang
ALTER COLUMN ten_cot TYPE kieu_moi;
```

When you need to specify how old values are transformed, PostgreSQL supports a `USING` expression:

```sql
ALTER TABLE ten_bang
ALTER COLUMN ten_cot TYPE kieu_moi
USING bieu_thuc_chuyen_doi;
```

`USING` describes **how to compute the new value for each row from the old value**. It is especially useful when the DBMS cannot infer an automatic conversion on its own.

For the sample table, first verify that the text values can convert to numbers:

```sql
SELECT order_id, total_text
FROM orders_demo
ORDER BY order_id;
```

The three initial values are `'120000.50'`, `'0'`, and `NULL`, all of which convert cleanly to `NUMERIC(12,2)`; `NULL` stays `NULL` after the type change. Run:

```sql
ALTER TABLE orders_demo
ALTER COLUMN total_text TYPE NUMERIC(12, 2)
USING total_text::NUMERIC(12, 2);
```

The `::` operator is PostgreSQL's shorthand cast, equivalent to `CAST(total_text AS NUMERIC(12,2))`. Once the type conversion succeeds, rename the column to reflect its new meaning:

```sql
ALTER TABLE orders_demo
RENAME COLUMN total_text TO total_amount;

SELECT order_id, total_amount
FROM orders_demo
ORDER BY order_id;
```

Result:

| order_id | total_amount |
|---:|---:|
| 101 | 120000.50 |
| 102 | 0.00 |
| 103 | `NULL` |

Now `total_amount` can participate in `SUM`, numeric comparisons, and value constraints. Renaming is shown here because `total_text` no longer reflects the column's type; in real applications, all SQL, ORM mappings, views, and consumers referencing the old name must be updated.

### 3.2. Unconvertible values cause the operation to fail

Suppose a row contains `total_text = 'N/A'`. The expression `'N/A'::NUMERIC` has no valid numeric result, so the type change raises an error. PostgreSQL does not automatically interpret `'N/A'` as `0` or `NULL`.

Before applying the change, clearly decide:

- Do the strings follow the expected numeric format convention?
- Does an empty string `''` mean missing data, or an input error?
- Are there negative numbers, thousands-separator commas, currency symbols, or whitespace?
- Does the target type have enough range and precision for every existing value?

Specifically when **the business confirms empty strings simply mean "unknown"**, you can use an expression like:

```sql
-- Alternative example (run on the text column before changing its type):
ALTER TABLE orders_demo
ALTER COLUMN total_text TYPE NUMERIC(12, 2)
USING NULLIF(BTRIM(total_text), '')::NUMERIC(12, 2);
```

`BTRIM` strips leading and trailing spaces; `NULLIF(x, '')` returns `NULL` when `x` equals the empty string. **This is an alternative to the command in Section 3.1, not something to run after the column has already been renamed and converted.** It does not handle arbitrary strings like `'N/A'`. Never turn "unknown" data into `0` without an explicit business rule.

### 3.3. Changing types can alter values or lose information

Not every type conversion preserves all data intact:

| Change | What to watch out for |
|---|---|
| `VARCHAR(20)` → `VARCHAR(40)` | Increasing character limits is generally less risky than narrowing |
| `VARCHAR(40)` → `VARCHAR(10)` | Rows with longer strings may fail or require truncation rules; never truncate silently |
| `VARCHAR` → `INTEGER` | Non-integer strings cannot convert |
| `NUMERIC(14,4)` → `NUMERIC(12,2)` | May round fractional digits or overflow the integer part |
| `TIMESTAMP` ↔ `TIMESTAMPTZ` | Must define time zone and point-in-time semantics |
| `TEXT` → `DATE` | Requires consistent formatting and handling invalid dates |

Even when a statement succeeds, a type change must preserve the **meaning** of the data. Never convert from dollars to cents, or seconds to milliseconds, merely by altering a column type; apply an explicit value conversion as well.

### 3.4. When the new type is directly compatible

To widen the `status` length limit from 20 to 30 characters:

```sql
ALTER TABLE orders_demo
ALTER COLUMN status TYPE VARCHAR(30);
```

For simple widenings, PostgreSQL can usually infer the conversion without `USING`. Still, no matter how short the statement is, check impacts on application SQL, indexes, constraints, and dependent objects.

## 4. Changing default values with SET DEFAULT and DROP DEFAULT

### 4.1. Setting a default for new rows

In the current table, `status` is nullable and has no default. Suppose the business rule is that **new orders without a provided status start at `NEW`**:

```sql
ALTER TABLE orders_demo
ALTER COLUMN status SET DEFAULT 'NEW';
```

Another example: if business rules allow treating **an unentered amount at order creation as 0**, you can set:

```sql
ALTER TABLE orders_demo
ALTER COLUMN total_amount SET DEFAULT 0.00;
```

Choose `0` only when "zero money" is genuinely valid in that scenario. If "total not calculated yet" differs from "total equals 0," keeping `NULL` may represent the data more accurately.

After setting both defaults, insert an order **without specifying** `status` and `total_amount`:

```sql
INSERT INTO orders_demo (order_id, customer_email)
VALUES (104, 'dung@example.com');

SELECT order_id, status, total_amount
FROM orders_demo
WHERE order_id = 104;
```

Result:

| order_id | status | total_amount |
|---:|---|---:|
| 104 | NEW | 0.00 |

The DBMS applies the default values because those two columns were **absent from the `INSERT` column list**. You can also request defaults explicitly with the `DEFAULT` keyword:

```sql
INSERT INTO orders_demo (order_id, status, total_amount)
VALUES (106, DEFAULT, DEFAULT);
```

When run in the sample environment, this likewise produces status `NEW` and amount `0.00`.

### 4.2. DEFAULT does not replace an explicitly passed NULL

Setting a default is **not** equivalent to "every time a column receives `NULL`, turn it into the default." The following example still stores `NULL` because the statement specifies them explicitly:

```sql
INSERT INTO orders_demo (order_id, status, total_amount)
VALUES (105, NULL, NULL);
```

At this stage, both columns still permit `NULL`, so record 105 succeeds. A subsequent `NOT NULL` rule will block explicit `NULL`s on that column regardless of whether a default exists.

### 4.3. SET DEFAULT does not modify already stored data

After setting `DEFAULT 'NEW'`, order **102** still has `status = NULL`; order **103** still has `total_amount = NULL`. `ALTER COLUMN ... SET DEFAULT` affects **future write behavior**, not an `UPDATE` on existing rows.

| Situation | Does DEFAULT apply? |
|---|---|
| `INSERT` omits a column that has a default | **Yes** |
| `INSERT` uses the `DEFAULT` keyword | **Yes** |
| `INSERT` passes a normal value | **No**, uses the passed value |
| `INSERT` explicitly passes `NULL` | **No**, uses `NULL` if allowed |
| `UPDATE ... SET col = DEFAULT` | **Yes**, uses the current default expression |
| `UPDATE` does not mention the column | **No**, keeps the old value |
| Rows existing before DEFAULT was added | **Not** updated automatically |

For example, once a default exists:

```sql
UPDATE orders_demo
SET status = DEFAULT
WHERE order_id = 102;
```

This statement **explicitly updates** order 102's status to `NEW`. It is a data-manipulation (DML) operation, distinct from `SET DEFAULT` which only edits the column definition.

### 4.4. Dropping a default

When you no longer want the DBMS to supply a value automatically:

```sql
-- Standalone example; running it changes future INSERT behavior.
ALTER TABLE orders_demo
ALTER COLUMN status DROP DEFAULT;
```

`DROP DEFAULT` **does not delete existing values** and does not alter the `NOT NULL` property. If the column remains `NOT NULL` without a default, an `INSERT` omitting the column will fail because no valid value can be supplied; the application must provide the column (or another mechanism must supply it).

In our running scenario, **keep `DEFAULT 'NEW'`**; the `DROP DEFAULT` snippet here is only for syntax illustration. If you ran it while practicing, restore `SET DEFAULT 'NEW'` before continuing.

## 5. Changing nullability: SET NOT NULL and DROP NOT NULL

### 5.1. Before setting NOT NULL, existing data must be valid

Suppose a new requirement states: **every order must have a status**. We want to make `status` required:

```sql
ALTER TABLE orders_demo
ALTER COLUMN status SET NOT NULL;
```

If run right now, the operation will fail because orders with `status = NULL` still exist (at least order 105 if you ran Section 4.2, and also order 102 before updating it). The `NOT NULL` constraint does not decide how to fill missing values on its own.

Inspect the rows that must be resolved:

```sql
SELECT order_id, status
FROM orders_demo
WHERE status IS NULL
ORDER BY order_id;
```

In a table where Sections 4's examples ran sequentially, after updating order 102 via `DEFAULT`, row **105** remains; if you skipped that `UPDATE`, rows **102 and 105** remain. When preparing a deployment, always verify the **actual state of the data** rather than relying on assumptions.

### 5.2. Handle NULLs intentionally, then set NOT NULL

For this exercise, assume the rule is confirmed: **records without a status are treated as new orders**. Backfill the missing values:

```sql
UPDATE orders_demo
SET status = 'NEW'
WHERE status IS NULL;
```

Re-check:

```sql
SELECT COUNT(*) AS remaining_null_status
FROM orders_demo
WHERE status IS NULL;
-- Expected: 0
```

Only now execute:

```sql
ALTER TABLE orders_demo
ALTER COLUMN status SET NOT NULL;
```

After this change, the following statements behave differently:

```sql
-- Valid because DEFAULT 'NEW' is used:
INSERT INTO orders_demo (order_id) VALUES (107);

-- Invalid because explicit NULL violates NOT NULL:
-- INSERT INTO orders_demo (order_id, status)
-- VALUES (108, NULL);
```

**In real systems, never blindly turn "unknown" status into "NEW."** Determine backfill values from business rules, history, or authoritative sources. If the true status cannot be determined, you may need an `UNKNOWN` state or allow `NULL` temporarily; enforcing `NOT NULL` must wait until data and applications are ready.

### 5.3. Allowing NULL again with DROP NOT NULL

If requirements change and the column should accept missing values again:

```sql
-- Standalone example:
ALTER TABLE orders_demo
ALTER COLUMN status DROP NOT NULL;
```

`DROP NOT NULL` only removes the required constraint; **it does not turn existing statuses into `NULL`**. If the column still has `DEFAULT 'NEW'`, an `INSERT` omitting the column still gets `'NEW'`, while an `INSERT` passing `NULL` explicitly is allowed again (unless another constraint forbids it).

Conversely, adding `NOT NULL` to `customer_email` fails while customers without emails exist. Whether email is optional or required is a business decision; never invent a dummy email just to pass a check.

### 5.4. DEFAULT, NULL, and CHECK are different

If the business requires **non-negative amounts**, a constraint might be:

```sql
ALTER TABLE orders_demo
ADD CONSTRAINT orders_demo_total_nonnegative
CHECK (total_amount >= 0);
```

In SQL, a `CHECK` condition typically rejects rows only when the expression evaluates to `FALSE`; when `total_amount = NULL`, `NULL >= 0` evaluates to `UNKNOWN` and the row is still accepted. If an amount must be **both required and non-negative**, also add `NOT NULL`:

```sql
-- Run only after all NULLs have been handled per business rules:
ALTER TABLE orders_demo
ALTER COLUMN total_amount SET NOT NULL;
```

**`DEFAULT` does not replace `NOT NULL`; `CHECK (col >= 0)` does not replace `NOT NULL` either.** The three mechanisms complement one another: default supplies omitted values on writes, `NOT NULL` enforces presence, and `CHECK` enforces the valid domain.

## 6. Workflow for changing columns when a table already has data

Modifying a table's structure in a live environment should be treated as a **controlled migration**, covering both the data and the applications reading/writing it.

### Step 1 — Assess the current state

In PostgreSQL, inspect column definitions via `information_schema.columns`:

```sql
SELECT
    column_name,
    data_type,
    character_maximum_length,
    numeric_precision,
    numeric_scale,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'orders_demo'
ORDER BY ordinal_position;
```

This query reports current data types, character limits, numeric precision, nullability, and defaults. Also check row counts and value distribution:

```sql
SELECT COUNT(*) AS total_rows,
       COUNT(*) FILTER (WHERE status IS NULL) AS missing_status
FROM orders_demo;
```

`FILTER` on an aggregate function here is PostgreSQL syntax. In other DBMSs, use `SUM(CASE WHEN status IS NULL THEN 1 ELSE 0 END)`.

### Step 2 — Clarify data meaning and intended changes

Before changing a type or enforcing `NOT NULL`, answer:

- Does existing data convert cleanly to the new type? Are there outlier values?
- Should a default apply only to new records, or should old records be updated as well?
- How should rows with `NULL` be filled? Can they legitimately map to a single fixed value?
- Do APIs, SQL queries, ORMs, reports, views, triggers, indexes, or other apps depend on the old column type or name?
- If rolling back to the previous version, can the data still fit the old type?

For example, converting `VARCHAR` to `NUMERIC` may require data cleansing; converting `NUMERIC(14,4)` to `NUMERIC(12,2)` can round or lose precision. Never assume every `ALTER TABLE` is lossless and reversible.

### Step 3 — Apply changes in the right order

For the `orders_demo` example, a sensible order is:

```text
Inspect data and take backup/snapshot if needed
    |
    v
Convert total_text from VARCHAR to NUMERIC
    |
    v
Rename total_text to total_amount
    |
    v
Set DEFAULT for status, total_amount
    |
    v
Backfill NULL statuses per business decision
    |
    v
Re-verify data
    |
    v
Set status NOT NULL
    |
    v
Verify schema and INSERT behavior
```

On a live table with active write traffic, the application could continue inserting `NULL` during the backfill. **Setting the default first** helps `INSERT`s that omit status, but does not block applications from explicitly passing `NULL`. Therefore coordinate application updates, data synchronization, and `NOT NULL` enforcement to avoid race conditions.

### Step 4 — Re-verify definition and behavior

With the sample data converted and missing statuses backfilled:

```sql
SELECT order_id, status, total_amount, customer_email
FROM orders_demo
ORDER BY order_id;
```

If you ran the illustrative `INSERT`s in Sections 4 and 5, you will see the new rows with their defaults; the critical point is that **no `status = NULL` remains**, `total_amount` has type `NUMERIC(12,2)`, and old records retain their known amounts.

Re-run the `information_schema.columns` query to verify `status` shows `is_nullable = 'NO'`, its default is `'NEW'`, and `total_amount`'s type changed as expected.

## 7. Compact migration example from the initial table

To apply all described changes starting from **the initial three-row table state in Section 2**, the following sequence can run in order in PostgreSQL:

```sql
BEGIN;

-- 1. Convert type and rename column.
ALTER TABLE orders_demo
ALTER COLUMN total_text TYPE NUMERIC(12, 2)
USING total_text::NUMERIC(12, 2);

ALTER TABLE orders_demo
RENAME COLUMN total_text TO total_amount;

-- 2. Defaults for subsequent INSERTs.
ALTER TABLE orders_demo
ALTER COLUMN status SET DEFAULT 'NEW';

ALTER TABLE orders_demo
ALTER COLUMN total_amount SET DEFAULT 0.00;

-- 3. Fill missing statuses after business policy is confirmed.
UPDATE orders_demo
SET status = 'NEW'
WHERE status IS NULL;

-- 4. Apply constraint once no NULL statuses remain.
ALTER TABLE orders_demo
ALTER COLUMN status SET NOT NULL;

COMMIT;
```

This snippet **is meant for a table freshly created as in Section 2 before running Sections 3–5**. If you followed the lesson step by step, do not re-run the `total_text` conversion because that column was already renamed. To restart from scratch, create a fresh practice table with the setup script rather than dropping a table with data you need to keep.

PostgreSQL allows multiple DDL statements like these inside a transaction: if one fails, uncommitted changes can be `ROLLBACK`ed. However, **a successful transaction does not guarantee a migration preserved business meaning**, and transactional DDL capabilities vary across DBMSs.

## 8. Changing schemas while applications are running

In small development environments, a few `ALTER TABLE` commands run nearly instantaneously. On tables with millions of rows or continuous traffic, impacts can be significant:

- **Type changes** may need to read/rewrite large amounts of data, rebuild indexes, or touch dependent objects. Runtime and mechanics depend on PostgreSQL version, old type, and new type.
- **Setting `NOT NULL`** may scan existing data and interfere with concurrent operations.
- Many `ALTER TABLE` operations take **table locks** while running; simple syntax does not mean zero waiting or zero blocking of other transactions.
- **Setting `DEFAULT`** alters future write defaults; older application code might still pass explicit `NULL` or apply a different application-side default.
- Changing types, names, or required constraints can make **old SQL and ORM code** incompatible.

A multi-phase deployment strategy is usually safer than changing everything at once:

1. **Compatible expansion:** prepare the new column, conversion logic, or dual-write handling so old and new application versions can operate together.
2. **Backfill data:** update old rows in batches if needed, tracking progress without holding an overly long transaction.
3. **Update applications:** roll out versions using the new data type, default value, or required field.
4. **Tighten constraints:** once data and write paths obey the rules, enforce `NOT NULL`, retire legacy write paths, and clean up unused structures.

This pattern is commonly called **expand–migrate–contract**. For a small practice table, a single transaction suffices; in production, plan backups, rollback procedures, lock timeouts, dependent objects, and coordinated application rollouts.

## 9. Syntax differences across DBMSs

Do not copy PostgreSQL syntax directly to another DBMS. A few illustrative examples for the same needs:

| Need | PostgreSQL | MySQL | SQL Server |
|---|---|---|---|
| Change column type | `ALTER TABLE t ALTER COLUMN col TYPE NUMERIC(12,2);` | `ALTER TABLE t MODIFY COLUMN col DECIMAL(12,2);` | `ALTER TABLE t ALTER COLUMN col DECIMAL(12,2) NULL;` |
| Set default | `ALTER TABLE t ALTER COLUMN col SET DEFAULT 0;` | `ALTER TABLE t ALTER COLUMN col SET DEFAULT 0;` | Usually adds a `DEFAULT` constraint via `ADD CONSTRAINT ... DEFAULT ... FOR col` |
| Require value | `ALTER TABLE t ALTER COLUMN col SET NOT NULL;` | `ALTER TABLE t MODIFY COLUMN col DECIMAL(12,2) NOT NULL;` | `ALTER TABLE t ALTER COLUMN col DECIMAL(12,2) NOT NULL;` |
| Allow NULL | `ALTER TABLE t ALTER COLUMN col DROP NOT NULL;` | `ALTER TABLE t MODIFY COLUMN col DECIMAL(12,2) NULL;` | `ALTER TABLE t ALTER COLUMN col DECIMAL(12,2) NULL;` |

The snippets in this table show **general syntax**, not drop-in commands for every table: current column types, other attributes, constraint names, dependencies, and DBMS versions must be checked first. Specifically, in MySQL `MODIFY COLUMN` may require restating attributes you want to keep such as `NOT NULL` and `DEFAULT`; in SQL Server, `DEFAULT` is typically a separate named constraint. Oracle Database uses `ALTER TABLE ... MODIFY (...)` variants. For real deployments, always consult the official documentation for your exact DBMS version.

## 10. Common mistakes and right mental models

**"I ran `SET DEFAULT 'NEW'`, yet old rows are still NULL."** That is expected behavior: defaults apply when writing/supplying values per `DEFAULT` rules, not as a backfill command. To update existing rows, run an appropriate `UPDATE`.

**"If it has `DEFAULT 0`, I don't need `NOT NULL`."** Incorrect. If the column allows `NULL`, applications can explicitly insert `NULL`. Default values and nullability are two separate rules.

**"`ALTER COLUMN ... SET NOT NULL` will automatically fill in values."** Incorrect. If `NULL`s remain, the DBMS rejects the change or requires handling them first, depending on the DBMS and context.

**"Changing `VARCHAR` to numeric is just changing a type label."** Incorrect. The DBMS must convert stored values; malformed strings, oversized values, or precision mismatches can cause errors or data loss.

**"`NULL` and 0 are the same for monetary columns."** Incorrect. `NULL` normally represents unknown or not applicable; `0` is a defined numeric value. Every backfill must respect that distinction.

**"Dropping `NOT NULL` turns old values into NULL."** Incorrect. `DROP NOT NULL` only changes the acceptance rule for subsequent writes.

**"DDL can always be rolled back on every DBMS."** Incorrect. PostgreSQL supports transactions for many standard DDL operations, while MySQL and other systems have their own commit rules; understand your specific DBMS and command behavior.

**"If the migration succeeded, the application will definitely work."** Not necessarily. SQL inside applications, Java/JPA type mappings, serialization, reports, and other clients may still expect the old name or type. Schema changes must be coordinated with the software using them.

## 11. Practice exercises

### Exercise 1 — Controlled type change

Create this table:

```sql
CREATE TABLE scores_demo (
    id INTEGER PRIMARY KEY,
    score_text VARCHAR(10)
);

INSERT INTO scores_demo (id, score_text)
VALUES (1, '95'), (2, '80'), (3, NULL);
```

Requirement: convert `score_text` to `INTEGER`, preserve `NULL`, and rename it to `score`.

Hint:

```sql
ALTER TABLE scores_demo
ALTER COLUMN score_text TYPE INTEGER
USING score_text::INTEGER;

ALTER TABLE scores_demo
RENAME COLUMN score_text TO score;
```

If you insert `(4, 'absent')` before changing the type, predict the error and explain why `'absent'` should not automatically be treated as `0`.

### Exercise 2 — Distinguishing DEFAULT and NULL

Create:

```sql
CREATE TABLE tickets_demo (
    ticket_id INTEGER PRIMARY KEY,
    priority VARCHAR(10)
);

ALTER TABLE tickets_demo
ALTER COLUMN priority SET DEFAULT 'NORMAL';
```

Compare the outcomes of three statements:

```sql
INSERT INTO tickets_demo (ticket_id) VALUES (1);
INSERT INTO tickets_demo (ticket_id, priority) VALUES (2, NULL);
INSERT INTO tickets_demo (ticket_id, priority) VALUES (3, DEFAULT);

SELECT * FROM tickets_demo ORDER BY ticket_id;
```

Answer: tickets 1 and 3 receive `'NORMAL'`; ticket 2 keeps `NULL`. If you subsequently add `NOT NULL` without fixing ticket 2, the statement fails.

### Exercise 3 — Setting NOT NULL in the right order

Using `tickets_demo` from Exercise 2:

1. Count rows where `priority IS NULL`.
2. Assuming it is confirmed that all tickets lacking a priority should carry `'NORMAL'`, update them.
3. Apply `ALTER COLUMN priority SET NOT NULL`.
4. Try one `INSERT` omitting `priority` and one `INSERT` explicitly passing `NULL`. Explain why they produce different outcomes.

Hint for steps 2 and 3:

```sql
UPDATE tickets_demo
SET priority = 'NORMAL'
WHERE priority IS NULL;

ALTER TABLE tickets_demo
ALTER COLUMN priority SET NOT NULL;
```

### Exercise 4 — Choosing data type and missing-value rules

A system has a `delivery_fee` column. Requirement: "The delivery fee may not be determined yet. Once known, it cannot be negative." Which column definition would you choose?

```sql
-- Option A
delivery_fee NUMERIC(12,2) DEFAULT 0 NOT NULL

-- Option B
delivery_fee NUMERIC(12,2) CHECK (delivery_fee >= 0)
```

For the stated requirement, **B** expresses it more accurately: `NULL` represents undetermined, while `CHECK` blocks negative fees once a number is present. Option A sets a default of 0 and forbids `NULL`, fitting a different requirement: "delivery is free by default and must always have a value."

### Exercise 5 — Planning a migration for a large table

Suppose a table has one million rows with nullable `status VARCHAR(20)`. A new feature requires `status NOT NULL DEFAULT 'NEW'`. Describe:

- How to check how many rows are still `NULL` and investigate why missing values occurred.
- How to ensure applications stop writing `NULL` during the transition.
- How to backfill existing rows per business rules and re-verify.
- When to enforce `NOT NULL`, and what to plan for regarding table locks or execution time.

Suggested direction: update applications and set the appropriate default, run a controlled backfill, verify zero `NULL`s remain, and only then tighten the constraint; the plan must account for concurrent writes and maintenance windows or multi-phase rollout.

## Conclusion

In SQL, **changing data types**, **changing default values**, and **changing nullability** are three distinct operations on a column definition:

- **`ALTER COLUMN ... TYPE ... [USING ...]`** changes representation and can transform existing data.
- **`SET DEFAULT` / `DROP DEFAULT`** changes the value used when write operations omit the column; they do not modify old rows automatically.
- **`SET NOT NULL` / `DROP NOT NULL`** controls whether a column may lack a value; when tightening to `NOT NULL`, missing rows must be handled first.

The most important rule when altering a populated table is to **confirm exact data semantics before changing the schema**. Inspect existing data, prepare conversions and backfills, coordinate applications, and verify both structure and write behavior after the migration so changes deploy predictably without corrupting data meaning.
