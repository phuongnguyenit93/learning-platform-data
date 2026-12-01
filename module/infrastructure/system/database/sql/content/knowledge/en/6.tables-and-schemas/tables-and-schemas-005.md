# Expression-Generated Columns and Dialect Limitations in SQL

In table design, some values do not need to be entered independently because they can be **calculated from other columns in the same row**. For example, if an order line already has quantity and unit price, the line total can be calculated as **quantity × unit price**. SQL provides a mechanism to embed that calculation rule directly into the **table schema**: a *generated column* (sometimes called a *computed column*).

This mechanism ensures multiple queries and applications use the exact same calculation definition. However, **syntax, storage behavior, allowed expressions, indexing capabilities, and schema alteration rules are not identical across database management systems**. Therefore, when designing tables, you need to understand both the concept of generated columns and their **dialect limitations**.

This lesson belongs to the **Tables and Schemas** chapter of the **Database SQL** module. The primary examples are written for **PostgreSQL 16–17**, using **STORED** generated columns. The comparison section presents equivalent approaches in MySQL 8.0, SQLite 3.31+, and SQL Server; do not run one system's example verbatim on another.

## 1. What should you master after this lesson?

You will learn how to:

1. Distinguish regular columns, **DEFAULT** columns, **IDENTITY** columns, and **generated/computed** columns.
2. Create columns whose values are derived from source columns in the same row.
3. Understand the two common storage modes: **STORED/PERSISTED** and **VIRTUAL**.
4. Predict how data changes when you **INSERT** or **UPDATE** source columns.
5. Identify expressions unsuitable for generated columns: non-deterministic functions, cross-table queries, multi-row aggregations, etc.
6. Read differences in syntax and support across PostgreSQL, MySQL, SQLite, and SQL Server.
7. Choose between a generated column, a **SELECT** expression, a **VIEW**, an **expression INDEX**, or other business-processing mechanisms.

## 2. What is an expression-generated column?

Suppose a table holds the following data:

| line_id | quantity | unit_price | line_total |
| ---: | ---: | ---: | ---: |
| 1 | 2 | 125.000 | 250.000 |
| 2 | 3 | 40.000 | 120.000 |

If **line_total** were stored as a manually entered column, an application might accidentally write **quantity = 2**, **unit_price = 125000**, and **line_total = 240000**. That makes the data inconsistent.

With a generated column, instead of letting the application enter line_total arbitrarily, we **declare the formula directly inside CREATE TABLE**:

~~~sql
line_total NUMERIC(14, 2)
    GENERATED ALWAYS AS (quantity * unit_price) STORED
~~~

The DBMS is responsible for computing line_total from quantity and unit_price. When either source column changes, the generated value is updated according to the DBMS's rules.

You can visualize the dependency relationship as:

~~~text
quantity ────┐
             ├──► quantity * unit_price ──► line_total
unit_price ──┘
~~~

The key point is that **line_total depends on source data**, rather than being an independent source of truth. This property is called *derived data*.

A generated column is typically:

- Declared with an expression inside the table definition.
- Computed automatically when needed according to the DBMS mechanism.
- Read with **SELECT** like a normal column.
- Disallowed from accepting arbitrary values via **INSERT/UPDATE**.
- Eligible for indexes or constraints if the dialect and expression meet requirements.

**Do not confuse a generated column with a value computed only in SELECT.** For example:

~~~sql
SELECT quantity, unit_price,
       quantity * unit_price AS line_total
FROM order_lines;
~~~

In the query above, **line_total** is merely an **alias for an expression in the result set**. It does not add a column to the table schema. A generated column is defined in **CREATE TABLE** or **ALTER TABLE**.

## 3. Distinguishing generated, DEFAULT, IDENTITY, and VIEW

The following mechanisms are often loosely grouped together as "automatic columns," yet their purposes and semantics differ:

| Mechanism | How the value is produced | When source columns change | Example |
| --- | --- | --- | --- |
| **DEFAULT** | Fills a default value when INSERT omits the column | Does not recalculate from other columns | created_at defaulting to current time |
| **IDENTITY/AUTO_INCREMENT** | DBMS assigns incrementing numbers via identifier generator | Unrelated to remaining data columns | order_id |
| **Generated/computed column** | Applies a declared expression over the row's data | Derived value reflects updated source data | quantity × unit_price |
| **Expression in SELECT** | Computed when running a specific query | Subsequent queries reading new data recompute it | SELECT price * qty |
| **VIEW** | Reusable query definition exposed as a logical table | Regular view queries read current source data | VIEW containing line_total |
| **TRIGGER** | Runs code on data events, able to write multiple columns or tables | Depends on trigger code and configured events | Logging price changes |

PostgreSQL example:

~~~sql
CREATE TABLE demo_distinctions (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL,
    line_total NUMERIC(14, 2)
        GENERATED ALWAYS AS (quantity * unit_price) STORED
);
~~~

Here there are **three different kinds of automation**:

1. **id** is an identifier column numbered by the DBMS.
2. **created_at** has DEFAULT set to row insertion time, and **does not change automatically on UPDATE**.
3. **line_total** is recalculated from quantity and unit_price whenever source values change.

Specifically, **GENERATED ALWAYS AS IDENTITY** creates an **identity** column, whereas **GENERATED ALWAYS AS (expression) STORED** creates a **generated column**. They share keywords but are **two completely different features**.

## 4. STORED, VIRTUAL, and PERSISTED

Dialects generally distinguish how a generated column's value is kept:

**STORED (physically stored):** The value is computed when inserting or updating a row and saved in the table data. When reading, the DBMS can retrieve the stored value. This typically uses more storage space while reducing expression computation at read time.

**VIRTUAL (computed on read):** The value is not stored as regular column data; the DBMS computes it from source columns during queries. This saves storage for column values at the potential cost of extra read-time work. When an index exists on a virtual column, the index may still store values for lookup depending on the DBMS.

**PERSISTED (SQL Server):** A keyword close to the **STORED** concept: saves the computed column's result according to SQL Server rules.

| Criterion | STORED/PERSISTED | VIRTUAL |
| --- | --- | --- |
| Column value stored in row | Yes | Typically no |
| When source column changes | Recalculated to store derived value | Next read reflects updated source |
| Write cost | May be higher due to computation and storage | Usually avoids storing derived value |
| Read cost | May be lower if expression is expensive | May need to recompute expression |
| Table storage size | Increases with stored value size | Holds no extra physical value in the row |
| Indexing | Depends on DBMS and expression | Depends on DBMS; not supported in every case |

Neither mode is universally faster. **Expression complexity, read/write ratio, indexing, data size, and the DBMS optimizer** all affect the choice.

## 5. Practice with PostgreSQL: defining a table with two generated columns

For self-contained practice, create a PostgreSQL **temporary table** in a connection session. This example uses **NUMERIC** for money, avoiding floating-point rounding hazards.

~~~sql
CREATE TEMP TABLE demo_order_lines (
    line_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_code VARCHAR(20) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    discount_percent NUMERIC(5, 2) NOT NULL DEFAULT 0
        CHECK (discount_percent BETWEEN 0 AND 100),

    gross_amount NUMERIC(14, 2)
        GENERATED ALWAYS AS (
            quantity * unit_price
        ) STORED,

    payable_amount NUMERIC(14, 2)
        GENERATED ALWAYS AS (
            ROUND(
                quantity * unit_price
                * (100 - discount_percent) / 100,
                2
            )
        ) STORED
);
~~~

Meaning of the two generated columns:

- **gross_amount**: pre-discount amount, equal to quantity × unit_price.
- **payable_amount**: post-discount amount based on percentage, rounded to two decimal places.

Because of **NOT NULL** and **CHECK** constraints on the source columns, quantity, unit_price, and discount_percent all have well-defined values. All price examples in this lesson are understood to be in **VND**, excluding taxes, shipping fees, or complex accounting rules.

**Why doesn't payable_amount use gross_amount in its formula?** In PostgreSQL 16–17, a generated column expression **cannot reference another generated column**. Therefore, payable_amount's formula must directly use the source columns **quantity**, **unit_price**, and **discount_percent**, even though part of the expression is repeated.

### 5.1. INSERT only writes input columns

~~~sql
INSERT INTO demo_order_lines
    (product_code, quantity, unit_price, discount_percent)
VALUES
    ('P001', 2, 125000, 10),
    ('P002', 3,  40000,  0),
    ('P003', 1,  99900,  5);

SELECT
    line_id,
    product_code,
    quantity,
    unit_price,
    discount_percent,
    gross_amount,
    payable_amount
FROM demo_order_lines
ORDER BY line_id;
~~~

Expected result when the temporary table is freshly created:

| line_id | product_code | quantity | unit_price | discount_percent | gross_amount | payable_amount |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 1 | P001 | 2 | 125000.00 | 10.00 | 250000.00 | 225000.00 |
| 2 | P002 | 3 | 40000.00 | 0.00 | 120000.00 | 120000.00 |
| 3 | P003 | 1 | 99900.00 | 5.00 | 99900.00 | 94905.00 |

Neither gross_amount nor payable_amount appears in the INSERT column list, yet SELECT reads their derived values.

### 5.2. UPDATing a source column updates the generated columns

~~~sql
UPDATE demo_order_lines
SET unit_price = 135000
WHERE product_code = 'P001';

SELECT
    product_code,
    quantity,
    unit_price,
    gross_amount,
    payable_amount
FROM demo_order_lines
WHERE product_code = 'P001';
~~~

Row P001 now has **gross_amount = 270000.00** and **payable_amount = 243000.00**. The DBMS computes the derived values from **2 × 135000** and the **10%** discount without the application sending extra UPDATE statements for the two generated columns.

This also shows why product price semantics matter: in an **order line** table, unit_price should be the price at transaction time. You should not automatically overwrite historical order prices with current catalog list prices.

### 5.3. Do not arbitrarily assign values to generated columns

The syntax below illustrates an **invalid** operation and should only be viewed as an error example:

~~~sql
-- Error example: cannot manually supply an arbitrary value to a generated column.
INSERT INTO demo_order_lines
    (product_code, quantity, unit_price, gross_amount)
VALUES
    ('P004', 2, 100000, 1);
~~~

PostgreSQL rejects it because **gross_amount** is governed by its generation expression. The right way is to supply only the source columns:

~~~sql
INSERT INTO demo_order_lines
    (product_code, quantity, unit_price)
VALUES
    ('P004', 2, 100000);
~~~

In PostgreSQL, the **DEFAULT** keyword can appear in a generated column's position during INSERT/UPDATE, though that does not mean the application can supply arbitrary values for it. Normally, **omit generated columns completely from write lists** to keep intent clear.

### 5.4. Using generated columns in queries

~~~sql
SELECT product_code, gross_amount, payable_amount
FROM demo_order_lines
WHERE payable_amount >= 100000
ORDER BY payable_amount DESC, product_code;
~~~

Applications can use **SELECT, WHERE, ORDER BY, GROUP BY** on generated values just like regular columns, within the syntax and rules of the DBMS.

Example summing line amounts:

~~~sql
SELECT
    SUM(gross_amount) AS total_before_discount,
    SUM(payable_amount) AS total_after_discount
FROM demo_order_lines;
~~~

Here **SUM** sits inside the **SELECT query**, not inside the column definition expression. payable_amount computes for **one row**; totaling multiple rows happens at query time.

## 6. Which expressions are allowed in a generated column?

The general principle is that a generated column formula must describe a **deterministic value from the row's own data**, while exact limits depend on the DBMS and version.

### 6.1. Typically suitable expressions

The following examples are straightforward and fairly common (exact function syntax varies by dialect):

| Source data | Derived expression | Meaning |
| --- | --- | --- |
| quantity, unit_price | quantity * unit_price | Line total |
| first_name, last_name | string concatenation and whitespace normalization | Full name |
| email | LOWER(email) | Normalized email for lookups |
| width, height | width * height | Rectangle area |
| start_date, end_date | difference computed per supported rules | Duration |
| a numeric column | arithmetic and deterministic CASE | Threshold classification |

PostgreSQL example with a normalized email column:

~~~sql
CREATE TEMP TABLE demo_contacts (
    contact_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT NOT NULL,
    email_key TEXT GENERATED ALWAYS AS (
        LOWER(TRIM(email))
    ) STORED
);

INSERT INTO demo_contacts (email)
VALUES ('  Student@Example.Test  ');

SELECT email, email_key
FROM demo_contacts;
~~~

The original **email** is preserved intact, while **email_key** becomes **student@example.test**. email_key can support certain lookups or uniqueness constraints depending on requirements. However, real-world email normalization must consider case-sensitivity rules, domain rules, Unicode, and address verification; LOWER/TRIM alone does not cover every case.

### 6.2. Common restrictions

| Restriction category | Why pay attention? |
| --- | --- |
| **Time-dependent functions** such as current time | Same source data could yield different results over time |
| **Random functions** | Value is not uniquely determined by source columns |
| **Subqueries** or reading other tables | Formula is no longer a pure computation on the same row |
| **Aggregate functions** like SUM, COUNT, AVG | These require inspecting multiple rows |
| **Window functions** like ROW_NUMBER, RANK | Depend on a row set and ordering |
| **Referencing another generated column** | May be forbidden or dependency-restricted depending on dialect |
| **Modifying the generated column via UPDATE** | Conflicts with DBMS-managed computation |
| **Data type, length, precision** | Expression result must convert cleanly to column type without overflow |

In PostgreSQL 16–17, generated column expressions may only use **functions marked IMMUTABLE**, cannot contain subqueries, and cannot reference other rows. **CURRENT_TIMESTAMP**, **NOW()**, and **RANDOM()** are ineligible for generated expressions under this rule.

Example of an **invalid** idea:

~~~sql
-- Error illustration, DO NOT run when setting up practice tables:
CREATE TABLE invalid_example (
    created_at TIMESTAMP GENERATED ALWAYS AS (CURRENT_TIMESTAMP) STORED
);
~~~

If you need to record **record creation time**, use **DEFAULT CURRENT_TIMESTAMP**:

~~~sql
CREATE TEMP TABLE demo_events (
    event_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

If you need to compute **current age** from a birth date, do not store a generated column using today's date expecting it to increment every day. Compute age at query time or in the application layer using appropriate date/time rules.

### 6.3. Do not use a generated column to sum multiple rows

Suppose there are two tables:

~~~text
orders(order_id, customer_id, ...)
order_items(order_id, product_id, quantity, unit_price)
~~~

**SUM(quantity × unit_price) across all lines of an order** cannot be a normal generated column on the orders table: the calculation must read **multiple rows in order_items**, exceeding the single-row scope of a generated column.

Read-time calculation:

~~~sql
SELECT
    order_id,
    SUM(quantity * unit_price) AS order_total
FROM order_items
GROUP BY order_id;
~~~

In systems that must store multi-row totals for fast access, consider **summary tables, materialized views, triggers, or controlled update workflows**. Those options carry their own synchronization responsibilities and are not equivalent to a simple generated column.

## 7. NULL, data types, rounding, and CHECK

### 7.1. Generated expressions generally follow standard SQL NULL rules

If quantity or unit_price can be NULL, standard multiplication **quantity * unit_price** produces NULL when either operand is NULL. This is not a technical bug; it is the semantics of arithmetic when an input is unknown.

~~~sql
SELECT
    2 * NULL::NUMERIC        AS amount_unknown,
    2 * COALESCE(NULL::NUMERIC, 0) AS amount_assumed_zero;
~~~

The first column is NULL; the second is 0 because **we explicitly substituted 0 for NULL**. The two expressions carry **different business meanings**: "unit price unknown" is not necessarily equivalent to "unit price is 0."

In demo_order_lines, the three source columns are declared **NOT NULL** so the derived value is never missing due to those inputs.

### 7.2. Explicitly declare the generated column type

Do not assume the DBMS infers expression types identically across all platforms. Some dialects require explicit column types; others work differently. In PostgreSQL, declaring:

~~~sql
gross_amount NUMERIC(14, 2)
    GENERATED ALWAYS AS (quantity * unit_price) STORED
~~~

means the result must fit **NUMERIC(14,2)**. Out-of-range or unconvertible values raise an error when writing source data; results are rounded according to the expression and target type rules.

For money, **NUMERIC/DECIMAL** is usually better than **FLOAT/REAL/DOUBLE** when exact decimal representation is needed. In applications with strict rounding requirements, define clearly when rounding occurs, whether before or after tax/discounts, and how remainder cents are allocated.

### 7.3. Constraints on source data and generated data

~~~sql
quantity INTEGER NOT NULL CHECK (quantity > 0),
unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
discount_percent NUMERIC(5, 2) NOT NULL DEFAULT 0
    CHECK (discount_percent BETWEEN 0 AND 100)
~~~

These constraints block obviously invalid inputs. However, **CHECK** cannot replace all business validation: for instance, "promotions do not apply to certain products" requires information beyond these three columns.

A generated column can also participate in constraints or indexes when permitted by the DBMS, though you must examine NULL possibilities, comparison behavior, formula determinism, and dialect rules.

## 8. Indexes on generated columns vs. expression indexes

Suppose the system frequently filters rows with a large payable_amount:

~~~sql
SELECT *
FROM demo_order_lines
WHERE payable_amount >= 500000;
~~~

In PostgreSQL, you can create a B-tree index on a STORED generated column just like a regular data column:

~~~sql
CREATE INDEX idx_demo_order_lines_payable
    ON demo_order_lines (payable_amount);
~~~

An index can accelerate selective queries on large tables; on a tiny sample table of a few rows, the optimizer may skip it because a sequential scan is cheaper.

**If you only need to speed up searching by an expression without exposing a column in the schema, you can use an expression index**:

~~~sql
CREATE INDEX idx_demo_order_lines_gross_expression
    ON demo_order_lines ((quantity * unit_price));
~~~

The two mechanisms address slightly different needs:

| Need | Generated column | Expression index |
| --- | --- | --- |
| Want a column name for SELECT or reporting tools | Well-suited | Does not add an output column |
| Want a unified formula inside the schema | Well-suited | Definition lives inside the index expression |
| Want to optimize searching by an expression | Can be indexed if supported | Directly serves this purpose |
| Want to save row storage when no column is needed | VIRTUAL may help | No table column needed, though index still takes space |
| Comparing dialect portability | Generated column syntax differs | Expression index syntax/support also differs |

Never add indexes mechanically. **Indexes carry storage and update overhead**, so base decisions on real query patterns, selectivity, and execution plans.

## 9. Syntax by dialect

SQL has multiple dialects. The examples below are **separate dialect implementations**, not blocks to run sequentially in the same database.

### 9.1. PostgreSQL 16–17: GENERATED ALWAYS AS (...) STORED

~~~sql
CREATE TABLE order_line_pg (
    line_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL,
    line_total NUMERIC(14, 2)
        GENERATED ALWAYS AS (quantity * unit_price) STORED
);
~~~

In PostgreSQL 16–17:

- The generated column mode used is **STORED**.
- The formula must use **IMMUTABLE** functions/operators and only reference eligible columns in the same row.
- No subqueries, aggregates, or window functions are allowed in the generation expression.
- A generated column cannot also be declared **DEFAULT** or **IDENTITY** on that same column; separate columns in the table can be identity and generated respectively.
- Generated values cannot be overwritten by normal INSERT/UPDATE.

**Version note:** PostgreSQL's generated-column capabilities vary across versions. Examples here deliberately use **STORED** for PostgreSQL 16–17 compatibility; if using **VIRTUAL** in newer versions, check the exact documentation for your deployed version, especially restrictions on functions, data types, and expressions.

### 9.2. MySQL 8.0: VIRTUAL or STORED

~~~sql
CREATE TABLE order_line_mysql (
    line_id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    quantity INT NOT NULL,
    unit_price DECIMAL(12, 2) NOT NULL,
    line_total DECIMAL(14, 2)
        GENERATED ALWAYS AS (quantity * unit_price) STORED
);
~~~

MySQL also allows:

~~~sql
line_total DECIMAL(14, 2)
    GENERATED ALWAYS AS (quantity * unit_price) VIRTUAL
~~~

In MySQL 8.0, **VIRTUAL** is the default if VIRTUAL/STORED is omitted from a generated column definition. STORED persists computed values, while VIRTUAL computes them per MySQL's rules. MySQL supports indexing generated columns under allowed conditions, including many VIRTUAL cases.

MySQL enforces restrictions on expressions, notably non-deterministic functions and subqueries. Support for referencing other generated columns, constraints, and indexes depends on the **MySQL version** and **storage engine**. Avoid assuming everything valid in PostgreSQL works identically in MySQL.

### 9.3. SQLite 3.31+: VIRTUAL or STORED

~~~sql
CREATE TABLE order_line_sqlite (
    line_id INTEGER PRIMARY KEY,
    quantity INTEGER NOT NULL,
    unit_price INTEGER NOT NULL,
    line_total INTEGER
        GENERATED ALWAYS AS (quantity * unit_price) VIRTUAL
);
~~~

The SQLite example uses **integers in VND units** for illustration. SQLite has different type rules from SQL engines with fixed DECIMAL; if monetary calculations require exactness, storing in the smallest integer currency unit can be a sound design choice.

SQLite has supported **VIRTUAL** and **STORED** generated columns since version **3.31.0**. VIRTUAL is the default when unspecified. One notable limitation: **ALTER TABLE ... ADD COLUMN** can add a VIRTUAL generated column, but **cannot directly add a STORED generated column** with that syntax; adding a STORED column typically requires a table-rebuild migration.

Generated expressions in SQLite must follow deterministic scalar expression rules without subqueries, aggregates, window functions, or other-table access. SQLite allows indexing generated columns subject to its rules.

### 9.4. SQL Server: computed column, optional PERSISTED

~~~sql
CREATE TABLE dbo.order_line_sqlserver (
    line_id INT IDENTITY(1,1) PRIMARY KEY,
    quantity INT NOT NULL,
    unit_price DECIMAL(12, 2) NOT NULL,
    line_total AS CAST(
        quantity * unit_price AS DECIMAL(14, 2)
    ) PERSISTED
);
~~~

SQL Server commonly calls this a **computed column**, using **column_name AS expression** syntax. To store the result physically, add **PERSISTED** when the expression meets requirements. Without PERSISTED, the value is normally evaluated on demand per computed column mechanics.

Requirements for **determinism**, **precision**, data types, session options, and creating **indexes on computed columns** have specific rules. PostgreSQL's **GENERATED ALWAYS AS (...) STORED** syntax does not run verbatim on SQL Server.

### 9.5. Quick comparison table

| DBMS / illustrative version | Common feature name | Core syntax | Storage modes | Notable remarks |
| --- | --- | --- | --- | --- |
| PostgreSQL 16–17 | Generated column | GENERATED ALWAYS AS (...) STORED | STORED in these versions | IMMUTABLE expressions, same-row reference limits |
| MySQL 8.0 | Generated column | GENERATED ALWAYS AS (...) VIRTUAL/STORED | VIRTUAL, STORED | VIRTUAL is usually default; limits depend on expression and engine |
| SQLite 3.31+ | Generated column | GENERATED ALWAYS AS (...) VIRTUAL/STORED | VIRTUAL, STORED | Cannot directly ADD COLUMN STORED via ALTER TABLE ADD COLUMN |
| SQL Server | Computed column | column AS expression [PERSISTED] | Non-persisted or PERSISTED | Specific index/determinism/precision rules |

**Similar names do not guarantee identical behavior.** This table only maps concepts; implementation choices must rely on the **actual DBMS and version**, especially when an organization uses multiple databases or plans a migration.

## 10. Differences that commonly cause bugs when migrating schemas

### 10.1. Different column definition syntax

PostgreSQL example:

~~~sql
line_total NUMERIC(14, 2)
    GENERATED ALWAYS AS (quantity * unit_price) STORED
~~~

SQL Server example:

~~~sql
line_total AS CAST(quantity * unit_price AS DECIMAL(14, 2)) PERSISTED
~~~

Even with the exact same mathematical formula, type names, column declaration structure, and storage keywords differ. You cannot copy CREATE TABLE verbatim and just change the database name.

### 10.2. Differences in functions and determinism

**LOWER**, **TRIM**, date/time handling, rounding, and type casting can have different syntax or rules. One engine may allow a function in a generated expression while another rejects it, or evaluates it differently under different collations/data types.

For example, "current date" is a **time-varying** expression, unsuitable for a generated column that must be determined solely from source row data. If you need a timestamp snapshot at INSERT, use **DEFAULT** or an appropriate write mechanism.

### 10.3. Differences in numeric types and rounding

Computed values can be affected by:

- **DECIMAL/NUMERIC** versus floating-point types.
- Precision and scale (decimal digits).
- Integer division versus decimal division.
- Rounding rules of functions and target types.
- Maximum value storable in the column.

When migrating schemas across engines, align first on **business calculation rules** and **numeric precision**, not just syntactic translation.

### 10.4. Differences in NULL and constraints

**quantity * unit_price** normally yields NULL when an input is NULL. However, how nullability of computed columns is inferred, how NOT NULL applies, and how indexing works can differ across dialects.

Use **COALESCE** to coerce NULL to 0 only when the business explicitly confirms missing input means 0. Using COALESCE merely to make an expression "non-NULL" can hide missing prices.

### 10.5. Differences in indexes and indexability requirements

Some systems allow indexes on both STORED and VIRTUAL columns, yet rules on expressions, determinism, data types, and session settings differ. In particular, **computed columns in SQL Server** impose specific deterministic/precise expression rules and connection options when creating or using indexes.

During migration, never treat **CREATE TABLE succeeding** as proof that **all old indexes and constraints** will be supported equivalently.

### 10.6. Differences in ALTER TABLE and migrations

**Adding, changing an expression, switching VIRTUAL ↔ STORED, or dropping a generated column** has no single universal syntax supported everywhere. For instance, SQLite restricts adding STORED via ALTER TABLE ADD COLUMN; PostgreSQL and MySQL have their own mechanisms for adding or altering column definitions.

Systems storing values physically may have to recompute or rewrite values for existing rows. On large tables, this can take significant time, hold locks, or require multi-step rollouts. Therefore, treat generated column changes as **schema migrations requiring a plan**, not just tweaking a formula in application code.

## 11. Choosing a generated column vs. other solutions

| Scenario | Typically suitable solution | Reason |
| --- | --- | --- |
| Compute line total from quantity × unit_price on the same row | Generated column | Stable rule, easy to reuse across consumers |
| Generate auto-incrementing IDs | IDENTITY/AUTO_INCREMENT | Identifier allocation need, not a formula over source columns |
| Record creation timestamp on INSERT | DEFAULT CURRENT_TIMESTAMP | Needs event timestamp persisted, not recalculated on read |
| Compute current age from birth date | Expression in SELECT or application layer | Result depends on current date |
| Order total summed across multiple line items | SELECT with GROUP BY, view, or summary table | Requires multi-row/cross-table data |
| Need an expression only in one report | SELECT or VIEW | No need to add a column to the schema |
| Only need to speed up WHERE LOWER(email) | Expression index or generated + index per DBMS | Decision depends on query needs and portability |
| Automatically log every price change | Trigger or event mechanism | Needs to write new log records, not compute a same-row value |

**A generated column does not replace a business processing system.** It works best for clear, stable formulas depending only on same-row data and meeting the DBMS's expression rules.

## 12. A more realistic sales schema example

Suppose an order has multiple line items. We want to guarantee each line has a reliable line total, while the overall order total depends on multiple lines and payment state.

~~~text
products
  product_id, current_price
          │
          │ looked up when customer places order
          ▼
order_items
  order_id
  product_id
  quantity
  unit_price_at_order
  discount_percent
  line_amount  ◄── generated from three same-row columns
          │
          │ SUM(line_amount) by order_id
          ▼
SELECT / VIEW order total report
~~~

Minimal PostgreSQL schema example:

~~~sql
CREATE TABLE example_order_items (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_at_order NUMERIC(12, 2) NOT NULL
        CHECK (unit_price_at_order >= 0),
    discount_percent NUMERIC(5, 2) NOT NULL DEFAULT 0
        CHECK (discount_percent BETWEEN 0 AND 100),
    line_amount NUMERIC(14, 2)
        GENERATED ALWAYS AS (
            ROUND(
                quantity * unit_price_at_order
                * (100 - discount_percent) / 100,
                2
            )
        ) STORED,
    PRIMARY KEY (order_id, line_no)
);
~~~

**Note:** This example focuses solely on generated columns. In a complete database, order_id and product_id would normally carry **FOREIGN KEY** constraints referencing the corresponding orders/products tables.

Each line holds the price at order time in **unit_price_at_order**. When a product's catalog price changes, historical orders preserve their original price. From there:

~~~sql
SELECT order_id, SUM(line_amount) AS order_total
FROM example_order_items
GROUP BY order_id
ORDER BY order_id;
~~~

This query sums **accurately computed row-level line_amount values**, while SUM stays at the query layer because it must read **multiple rows**. If an order includes shipping fees, taxes, or refunds, define an appropriate total formula instead of assuming SUM(line_amount) equals the final payable amount in every system.

## 13. Common errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| INSERT complains cannot write to generated column | Passed a value directly to a system-computed column | Remove the generated column from the INSERT column list |
| UPDATE on generated column is rejected | Attempted to edit derived output | UPDATE source columns; review formula if the rule is wrong |
| CREATE TABLE complains invalid function | Formula uses non-deterministic or unsupported function | Use a deterministic/immutable expression supported by the dialect |
| CREATE TABLE fails on subquery or SUM | Formula reads multiple rows or another table | Move to SELECT, VIEW, summary table, or another mechanism |
| New column cannot reference prior generated column | DBMS restricts dependencies among generated columns | Reference source columns directly or redesign formula |
| Line amount becomes NULL | A source column is NULL or expression explicitly returns NULL | Check NOT NULL rules and meaning of missing data |
| Line amount differs due to rounding | Mismatched data types/rounding stage | Specify consistent DECIMAL types and rounding formula |
| PostgreSQL example fails on SQL Server | Different dialect and syntax | Rewrite as computed column AS ... PERSISTED |
| SQLite cannot add STORED via ALTER TABLE ADD COLUMN | SQLite schema migration limitation | Rebuild table following a supported migration workflow |
| Index exists but query stays slow | Low selectivity, mismatched expression, or tiny table | Inspect execution plan and real query patterns |
| Historical order price got altered | Used current product price as source instead of price at order time | Store unit_price_at_order in order_items |

## 14. Practice exercises

Exercises 1–7 use **PostgreSQL** and the **demo_order_lines** temporary table from Section 5:

1. Create table demo_order_lines with **gross_amount** and **payable_amount** as STORED generated columns.
2. Insert three rows P001, P002, P003 and read back the generated columns with SELECT. Explain why the application does not need to send line_total.
3. Update unit_price of P001 from 125000 to 135000. Observe how gross_amount and payable_amount change.
4. Try directly INSERTing a value into gross_amount. Record the error and explain why the operation is rejected.
5. Insert one row with discount_percent = 100 and one row with discount_percent = 0. Compare payable_amount for both rows.
6. Create an index on payable_amount, then write a query filtering rows with payable_amount >= 100000. Explain why creating an index does not guarantee it will be used in every query.
7. Design a new generated column calculating **discount amount** as quantity × unit_price × discount_percent / 100, rounded to two decimal places. Do not reference gross_amount or payable_amount in the expression when using PostgreSQL 16–17.

Dialect reasoning and comparison exercises:

8. Why is **CURRENT_TIMESTAMP** better suited for DEFAULT on created_at rather than a generated formula needing the current time?
9. An **order_total** column requires SUMming multiple order_items. Why can't it be replaced by a simple generated column on the orders table?
10. Rewrite the **line_total** column definition from PostgreSQL to **MySQL 8.0** with VIRTUAL, and then with STORED.
11. Write the equivalent column definition in **SQL Server** using a PERSISTED computed column. How does **IDENTITY** differ from PERSISTED?
12. Suppose you use **SQLite 3.31+** and need to add a STORED generated column to a table that already contains data. Why can't you simply use ALTER TABLE ADD COLUMN STORED?
13. When porting an application between PostgreSQL and SQLite, what factors should you review regarding monetary types, allowed functions, constraints, and schema changes?
14. For an email field frequently queried with WHERE LOWER(TRIM(email)) = ..., when should you choose an **expression index** versus a **generated column + index**?

## 15. Self-check questions

**Question 1.** Is a generated column simply a SELECT expression aliased with AS?

**Answer:** No. A SELECT alias exists only in the query result; a generated column is part of the **table schema** and is computed by the DBMS from its declared expression.

**Question 2.** Do DEFAULT CURRENT_TIMESTAMP and a generated column mean the same thing?

**Answer:** No. DEFAULT supplies a value when INSERT omits the column. A generated column depends on an expression and source data, updating alongside source changes.

**Question 3.** Can you store the SUM of all order_items rows in a generated column on orders?

**Answer:** Not directly via a standard generated column expression, because aggregation requires multiple rows and another table.

**Question 4.** Is STORED always better than VIRTUAL?

**Answer:** No. STORED typically uses extra storage and write-time computation; VIRTUAL may incur read-time computation. Weigh read/write workload, indexing, and DBMS support.

**Question 5.** Can PostgreSQL's GENERATED ALWAYS AS (...) STORED definition be used verbatim on SQL Server?

**Answer:** No. SQL Server uses **computed column AS expression** syntax, with an optional **PERSISTED** keyword and its own restrictions.

**Question 6.** If quantity = 2 and unit_price = NULL, what will quantity × unit_price evaluate to?

**Answer:** **NULL** under standard SQL multiplication. To disallow this, declare unit_price **NOT NULL**; only use COALESCE if the business genuinely accepts missing price as 0.

## 16. Core takeaways

**Expression-generated columns** embed a calculation rule directly into the **table schema**, keeping derived values synchronized with source columns and avoiding manual re-entry. They work best for **stable formulas computed from data within the same row**. **STORED/PERSISTED** and **VIRTUAL** differ in storage and computation cost.

Each dialect has its own **syntax, expression restrictions, data types, indexing rules, and ALTER TABLE capabilities**. Before implementing, verify the **exact DBMS and version**, check whether source columns can be NULL, align on rounding rules, and choose a generated column only when it genuinely fits business semantics. For calculations spanning **multiple rows, other tables, or current time**, consider SELECT, VIEW, DEFAULT, triggers, or appropriate aggregation mechanisms.
