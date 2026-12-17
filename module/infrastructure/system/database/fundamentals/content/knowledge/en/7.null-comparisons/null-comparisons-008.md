# NULL in Keys, Unique Constraints, and Differences Across DBMSs

When designing a database, a column may not yet have a value when a record is created. For example, a customer may not have provided a secondary email, an employee may not have been assigned a manager yet, and a shipment may not have a tracking code yet. SQL uses **`NULL`** to represent the absence of a value in such situations.

Issues arise when `NULL` is used in keys and constraints: **“do two `NULL` values collide?”, “can `NULL` be placed in a primary key?”, “if a column has `UNIQUE`, can multiple `NULL` rows be stored?”, “if one component of a composite foreign key is `NULL`, how does the DBMS check it?”**. These questions directly impact data integrity and have answers that **differ across database management systems (DBMSs)**.

This lesson belongs to the **NULL and Comparisons** chapter of **DATABASE_FUNDAMENTALS**, connecting knowledge of tables, keys, and constraints in the relational model with normalization, basic SQL, transactions, concurrency, and DBMS selection. We will use **PostgreSQL** for runnable hands-on examples, while comparing with **SQL Server, MySQL, SQLite, and Oracle** on points requiring special attention when designing or migrating systems.

## 1. Understanding `NULL` Properly Before Discussing Keys

In SQL, `NULL` represents an **unavailable or unknown value in the data context**. It is **not** the number `0`, empty string `''`, space `' '`, boolean `FALSE`, or string `'NULL'`.

Example users table:

| `user_id` | `email` | `middle_name` | Meaning |
| ---: | --- | --- | --- |
| 1 | `'an@example.test'` | `NULL` | Email known, no middle name yet |
| 2 | `NULL` | `'Thị'` | No email yet, middle name known |
| 3 | `''` | `NULL` | Has an empty email string, **distinct** from `NULL` in many DBMSs |

The third row is solely to distinguish two kinds of values: an empty email is usually **business-invalid**, yet the DBMS does not deduce that automatically if no rule is declared. Notably, **current Oracle treats zero-length character strings as `NULL`** in many character data types; this is a difference to consider when migrating applications.

The same `NULL` can carry multiple business meanings:

- **Unknown:** customer has not declared an email yet.
- **Not applicable:** a digital product has no package dimensions.
- **Not yet occurred:** delivery timestamp `delivered_at` is blank because the order has not been delivered yet.
- **Pending determination:** tracking code has not been supplied by the carrier yet.

SQL stores only the `NULL` state; it **does not automatically distinguish reasons**. If business logic needs to know why a value is missing, add a status or appropriate rule instead of inferring from `NULL`.

### 1.1. SQL Uses Three-Valued Logic

In ordinary logic, conditions are true or false. For expressions with `NULL`, SQL also has **`UNKNOWN`**. Ordinary comparisons like `=`, `<>`, `>`, `<`, `>=`, `<=` with a `NULL` operand usually yield `UNKNOWN`.

```sql
-- PostgreSQL: result columns of the comparisons below are SQL NULL
-- (representing UNKNOWN in conditional logic).
SELECT
    NULL = NULL    AS equal_nulls,
    NULL <> NULL   AS different_nulls,
    10 = NULL      AS equal_number,
    10 <> NULL     AS different_number;
```

Thus **`NULL = NULL` is not `TRUE`**, nor is it `FALSE`: it is `UNKNOWN`. You cannot use `= NULL` to filter rows missing values.

Use specialized tests:

```sql
SELECT
    NULL IS NULL       AS is_missing,   -- TRUE
    10 IS NOT NULL     AS has_value,    -- TRUE
    NULL IS NOT NULL   AS has_no_value; -- FALSE
```

The `IS NULL` and `IS NOT NULL` operators produce definite boolean results, with no `UNKNOWN` arising from the `NULL` test itself.

### 1.2. Truth Table for AND, OR, NOT

| A | B | `A AND B` | `A OR B` |
| --- | --- | --- | --- |
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

And `NOT UNKNOWN` remains `UNKNOWN`. This is why some expressions that appear to “negate to get the rest” do not behave as expected when data contains `NULL`.

One way to visualize it:

```mermaid
flowchart TD
    A["SQL condition is evaluated"] --> B{"Result"}
    B -->|TRUE| C["WHERE keeps the row"]
    B -->|FALSE| D["WHERE excludes the row"]
    B -->|UNKNOWN| E["WHERE also excludes the row"]
    E --> F["Check NULL with IS NULL<br/>or use a NULL-safe comparison operator"]
```

In `WHERE` and `HAVING`, **only rows evaluating to `TRUE` are kept**; rows with `FALSE` or `UNKNOWN` conditions are excluded. This directly affects key filtering, finding unfilled data, and joins.

## 2. `PRIMARY KEY`: Does Not Allow `NULL`

A **primary key** uniquely identifies each row of a table. In SQL, a primary key encompasses two fundamental requirements:

1. **Unique:** no two rows share the same key value.
2. **Non-`NULL`:** every component of the primary key must have a valid, non-missing value.

PostgreSQL example:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name   TEXT NOT NULL,
    email       TEXT
);
```

The following statements distinguish success/failure cases:

```sql
-- Succeeds:
INSERT INTO customers (customer_id, full_name, email)
VALUES (1, 'An', 'an@example.test');

-- Fails because customer_id is PRIMARY KEY:
-- INSERT INTO customers (customer_id, full_name)
-- VALUES (NULL, 'Bình');

-- Fails because key 1 already exists:
-- INSERT INTO customers (customer_id, full_name)
-- VALUES (1, 'Chi');
```

Here `email` is not a primary key, so it can be `NULL` if business rules allow. Blocking `NULL` for `customer_id` is the DBMS's responsibility via the primary key, independent of the user interface.

### 2.1. Composite Primary Key: Every Column Must Have a Value

```sql
CREATE TABLE order_items (
    order_id   BIGINT NOT NULL,
    line_no    INTEGER NOT NULL,
    product_id BIGINT NOT NULL,
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, line_no)
);
```

The composite primary key `(order_id, line_no)` identifies a line item by order and line number. The DBMS forbids both:

- Two rows having the same `order_id` **and** `line_no`.
- A row having `order_id` or `line_no` equal to `NULL`.

Declaring `NOT NULL` in the example improves readability; `PRIMARY KEY` already implies the non-`NULL` rule for key columns in common relational DBMSs.

### 2.2. Natural Keys and Surrogate Keys

You can use email as a natural key if the business domain truly guarantees email is **always present, immutable, and unique**. Yet when email can be missing or change, do not force it as the primary key merely because it currently happens to distinguish customers.

A common design:

```sql
CREATE TABLE app_users (
    user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email   TEXT,
    name    TEXT NOT NULL
);
```

`user_id` is a stable **surrogate key**. `email` is a business attribute to which a separate constraint can be added when the rule “each email may be used by at most one account” applies.

**Relational theory note:** a *candidate key* in the strict sense must uniquely identify each tuple and have definite values. In SQL, a `UNIQUE` constraint on a nullable column does not necessarily create a candidate key in that strict sense. Thus, “a column with `UNIQUE`” and “primary key” are not interchangeable labels for the same guarantee.

## 3. `UNIQUE` on a Nullable Column: The Most Important Question

A `UNIQUE` constraint prevents duplicate values according to the **uniqueness comparison semantics applied by the DBMS**. For non-`NULL` values, the idea is usually clear: two identical emails cannot coexist when uniqueness is required.

But what if two rows both have `email = NULL`?

In **default PostgreSQL**, two `NULL`s are treated as **distinct for `UNIQUE` checking purposes** (*NULLS DISTINCT*). Hence a `UNIQUE` column can still have **multiple `NULL` rows**. MySQL and SQLite also commonly allow multiple `NULL`s in a unique constraint. **SQL Server** behaves differently: `UNIQUE` on a nullable column usually allows **only one `NULL` row**. In Oracle, a single-column unique constraint allows multiple `NULL`s, while empty strings follow specific rules.

Do not deduce `UNIQUE` behavior from the result of `NULL = NULL`. **Comparing `NULL` in SQL expressions and checking uniqueness are two different rules.**

### 3.1. PostgreSQL Example: Multiple `NULL`s Remain Valid Under Default `UNIQUE`

```sql
CREATE TABLE customer_contacts (
    contact_id BIGINT PRIMARY KEY,
    email      TEXT UNIQUE
);

INSERT INTO customer_contacts (contact_id, email) VALUES
    (1, 'an@example.test'),
    (2, NULL),
    (3, NULL);

-- Succeeds: two NULL rows in the email column are permitted.
SELECT contact_id, email
FROM customer_contacts
ORDER BY contact_id;
```

Result:

| `contact_id` | `email` |
| ---: | --- |
| 1 | an@example.test |
| 2 | `NULL` |
| 3 | `NULL` |

If you also run:

```sql
-- Error: 'an@example.test' already exists.
-- INSERT INTO customer_contacts (contact_id, email)
-- VALUES (4, 'an@example.test');
```

the `UNIQUE` constraint rejects it because of duplicating a known email value.

**Business meaning:** “An email, **if present**, may belong to only one contact” is a different rule from “Every contact must have an email”. If an email is mandatory, add `NOT NULL`; `UNIQUE` **does not replace `NOT NULL`**.

### 3.2. Combining `NOT NULL` and `UNIQUE`

```sql
CREATE TABLE required_contacts (
    contact_id BIGINT PRIMARY KEY,
    email      TEXT NOT NULL UNIQUE
);
```

This design expresses three things:

- `contact_id` identifies each row.
- `email IS NOT NULL` is an invariant.
- Two emails cannot duplicate under the comparison rules applied by the DBMS/index.

The constraint does not by itself verify whether the email has valid syntax or whether the user owns it. If you want to disallow empty or whitespace-only strings, additional normalization/checks are needed.

```sql
CREATE TABLE verified_contact_candidates (
    contact_id BIGINT PRIMARY KEY,
    email      TEXT NOT NULL UNIQUE,
    CONSTRAINT email_not_blank CHECK (btrim(email) <> '')
);
```

In PostgreSQL, `btrim` strips spaces from both ends using the default character set; real-world email rules can be more complex. **Do not treat `UNIQUE` or `NOT NULL` as a full email validator.**

## 4. How Do Different DBMSs Differ?

The following table describes only **a unique constraint on *a single nullable column*** in standard mode. Composite keys, collations, filtered indexes, and versions introduce additional specifics.

| DBMS | `UNIQUE(email)` with multiple `email = NULL` rows | Handling to Remember |
| --- | --- | --- |
| **PostgreSQL** | Allowed under default behavior | Since PostgreSQL **15**, `NULLS NOT DISTINCT` syntax is available to opt into treating `NULL`s as duplicates for `UNIQUE`. |
| **MySQL / InnoDB** | Allows multiple `NULL`s | `UNIQUE` does not make a nullable column required; options simulating “`NULL`s collide” require custom design. |
| **SQLite** | Allows multiple `NULL`s | Expression `UNIQUE` indexes or partial indexes can be used for advanced rules. |
| **Oracle Database** | Allows multiple `NULL`s in a single-column unique key | For common character types, **empty strings are treated as `NULL`**; composite keys have specific rules that must be tested for the exact case. |
| **Microsoft SQL Server** | `UNIQUE` constraint on a nullable single column **allows only one `NULL`** | To achieve “unique if present, multiple `NULL`s allowed”, commonly use a **filtered unique index** with `WHERE email IS NOT NULL`. |

**Applicability:** the table above covers the basic case of **one column**. Behavior is also influenced by data types, collations, index types, and product/version capabilities. Do not take this table as a guarantee that all composite keys containing `NULL` behave identically.

### 4.1. PostgreSQL 15 and Above: `NULLS NOT DISTINCT`

If business rules require **at most one `NULL` row** in the `email` column, PostgreSQL 15+ allows declaring:

```sql
CREATE TABLE limited_null_contacts (
    contact_id BIGINT PRIMARY KEY,
    email      TEXT UNIQUE NULLS NOT DISTINCT
);

INSERT INTO limited_null_contacts (contact_id, email)
VALUES (1, NULL);

-- Error: one NULL already exists and UNIQUE NULLS NOT DISTINCT
-- does not allow a second NULL.
-- INSERT INTO limited_null_contacts (contact_id, email)
-- VALUES (2, NULL);
```

Equivalent index-level syntax (on another suitable table):

```sql
-- Standalone index example, applicable to PostgreSQL 15+.
CREATE UNIQUE INDEX ux_limited_null_contacts_email
ON limited_null_contacts (email) NULLS NOT DISTINCT;
```

The second index in the example is **functionally unnecessary** if the table already has the `UNIQUE NULLS NOT DISTINCT` constraint; it is shown to introduce syntax, not as a recommendation to create two redundant indexes in production.

`NULLS NOT DISTINCT` governs uniqueness checking; it **does not change** how `NULL = NULL` works in SQL expressions. To compare in the sense of “same value or both `NULL`”, use a different operator introduced later.

### 4.2. SQL Server: Filtered Unique Index for Multiple `NULL`s

Suppose the requirement is “email may be missing, yet each **provided** email may be assigned to only one account”. Because SQL Server's nullable single-column `UNIQUE` allows only one `NULL`, you can write:

```sql
-- Microsoft SQL Server / T-SQL:
CREATE TABLE dbo.CustomerContacts (
    contact_id BIGINT NOT NULL PRIMARY KEY,
    email NVARCHAR(320) NULL
);

CREATE UNIQUE INDEX UX_CustomerContacts_EmailPresent
ON dbo.CustomerContacts(email)
WHERE email IS NOT NULL;
```

This filtered index protects rows **that have an email**, while rows with `NULL` email can appear multiple times. This is **SQL Server** syntax and will not run unmodified on PostgreSQL with `dbo`/`NVARCHAR` and T-SQL details.

### 4.3. Oracle: Empty Strings and Composite Unique Keys Require Care

In Oracle Database, for many character types such as `VARCHAR2`, `''` is handled as `NULL`. Therefore, an application migrating from PostgreSQL to Oracle may encounter differences:

- PostgreSQL normally distinguishes `''` and `NULL`; `UNIQUE` allows multiple `NULL`s yet only one duplicate empty-string value under the appropriate collation.
- Oracle may treat empty strings as `NULL`; a **single-column** unique constraint then does not enforce “only one empty string”, because those values become `NULL` under Oracle's handling.

For **composite unique keys**, Oracle has rules for `NULL` components that differ from simply “every row containing `NULL` automatically skips checking”: the case where **all components are `NULL`** differs from **only some components being `NULL`**. When migrating DBMSs or needing complex rules, write specific test cases for the exact engine and data types.

### 4.4. SQLite and MySQL: Multiple `NULL`s Do Not Imply Identical String Comparisons

SQLite and MySQL commonly allow multiple `NULL`s under `UNIQUE`. However, **equality of non-`NULL` values** also depends on collation and data type: for instance, the same pair of strings differing in letter case may be considered duplicates under one configuration, yet not under another.

Therefore, when saying “unique email”, also answer: **is it case-sensitive, is extra whitespace trimmed, is Unicode normalized, and what collation is in use?** The answer affects all engines, not solely `NULL` handling.

## 5. Multi-Column Composite `UNIQUE` Can Yield Surprises

A unique constraint can span multiple columns, such as `(tenant_id, external_ref)`. This design means: within each tenant, the external reference code must be unique.

On **PostgreSQL with default `NULLS DISTINCT` behavior**:

```sql
CREATE TABLE tenant_records (
    record_id    BIGINT PRIMARY KEY,
    tenant_id    INTEGER NOT NULL,
    external_ref TEXT,
    UNIQUE (tenant_id, external_ref)
);

INSERT INTO tenant_records (record_id, tenant_id, external_ref)
VALUES
    (1, 7, NULL),
    (2, 7, NULL),
    (3, 7, 'A-001'),
    (4, 8, 'A-001');
```

All four rows are valid:

- Two rows with `tenant_id = 7, external_ref = NULL` **are both allowed**.
- The same `external_ref = 'A-001'` in tenants 7 and 8 is allowed because the tenants differ.
- Adding `(5, 7, 'A-001')` will be rejected by the constraint due to duplicating **the full populated composite key**.

```sql
-- Error due to duplicate composite key (7, 'A-001'):
-- INSERT INTO tenant_records(record_id, tenant_id, external_ref)
-- VALUES (5, 7, 'A-001');
```

If business rules instead require **each tenant to have at most one record lacking `external_ref`**, default `UNIQUE` here is insufficient.

### 5.1. Expressing the Rule in PostgreSQL 15+

```sql
CREATE TABLE tenant_records_strict (
    record_id    BIGINT PRIMARY KEY,
    tenant_id    INTEGER NOT NULL,
    external_ref TEXT,
    CONSTRAINT uq_tenant_ref
        UNIQUE NULLS NOT DISTINCT (tenant_id, external_ref)
);
```

Now `(7, NULL)` can appear **only once** under this constraint; `(8, NULL)` can still appear because `tenant_id` differs. Two `(7, 'A-001')` records are still rejected as usual.

### 5.2. On Older PostgreSQL: Two Partial Indexes

Before `NULLS NOT DISTINCT` existed, we could separate the **code present** and **code missing** cases:

```sql
CREATE TABLE tenant_records_legacy (
    record_id    BIGINT PRIMARY KEY,
    tenant_id    INTEGER NOT NULL,
    external_ref TEXT
);

-- Populated code: unique per tenant.
CREATE UNIQUE INDEX ux_tenant_ref_present
ON tenant_records_legacy (tenant_id, external_ref)
WHERE external_ref IS NOT NULL;

-- Missing code: only one NULL row per tenant.
CREATE UNIQUE INDEX ux_tenant_ref_missing
ON tenant_records_legacy (tenant_id)
WHERE external_ref IS NULL;
```

The two indexes cover two **disjoint** sets of rows. The first prevents duplicate populated codes; the second prevents multiple missing-code rows for the same tenant. The design assumes `tenant_id NOT NULL` and requires measuring index maintenance overhead on writes.

**Do not mechanically copy** this two-index solution to every DBMS: syntax and partial/filtered index capabilities vary.

## 6. `FOREIGN KEY` Containing `NULL`: Is Referential Integrity Checked?

A foreign key (FK) ensures a value references a permitted target key in the referenced table, **when referential checking is required**. A nullable foreign key can mean “the record is not currently linked to any entity”.

Example of an employee without a manager yet:

```sql
CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    full_name   TEXT NOT NULL,
    manager_id  BIGINT NULL REFERENCES employees(employee_id)
);

INSERT INTO employees (employee_id, full_name, manager_id) VALUES
    (1, 'An', NULL),
    (2, 'Bình', 1);
```

- `manager_id = 1` is valid because `employee_id = 1` exists.
- `manager_id = NULL` is valid because the column allows having no manager yet.
- `manager_id = 999` will be rejected if employee 999 does not exist (assuming no constraint-check configuration exceptions).

**Do not interpret `NULL` in an FK as “referencing a record whose primary key equals `NULL`”.** The target table's primary key cannot be `NULL`; here it simply means **no reference value is declared**.

### 6.1. Composite Foreign Keys and `MATCH SIMPLE`

Suppose each warehouse is identified by `(region_code, warehouse_code)`. A shipment record has two referencing columns:

```sql
CREATE TABLE warehouses (
    region_code    TEXT NOT NULL,
    warehouse_code TEXT NOT NULL,
    warehouse_name TEXT NOT NULL,
    PRIMARY KEY (region_code, warehouse_code)
);

INSERT INTO warehouses VALUES
    ('N', 'WH-1', 'Kho miền Bắc'),
    ('S', 'WH-2', 'Kho miền Nam');

CREATE TABLE shipments_simple (
    shipment_id    BIGINT PRIMARY KEY,
    region_code    TEXT,
    warehouse_code TEXT,
    FOREIGN KEY (region_code, warehouse_code)
        REFERENCES warehouses (region_code, warehouse_code)
        MATCH SIMPLE
);
```

In PostgreSQL, `MATCH SIMPLE` is the default mode: **if any component of a composite foreign key is `NULL`, referential checking does not require finding a corresponding target row**.

```sql
-- Both permitted under MATCH SIMPLE:
INSERT INTO shipments_simple VALUES
    (1, NULL, NULL),
    (2, 'N', NULL);

-- Rejected: no pair ('N', 'WH-999') exists
-- and both columns are non-NULL.
-- INSERT INTO shipments_simple VALUES
--     (3, 'N', 'WH-999');
```

The row `('N', NULL)` can be confusing: the region is known, yet the warehouse code is unknown, while the reference is still considered valid under `MATCH SIMPLE`. If business rules **do not want to allow partial references**, another option is needed.

### 6.2. `MATCH FULL`: Either All Have Values, or All Are `NULL`

PostgreSQL supports `MATCH FULL`:

```sql
CREATE TABLE shipments_full (
    shipment_id    BIGINT PRIMARY KEY,
    region_code    TEXT,
    warehouse_code TEXT,
    FOREIGN KEY (region_code, warehouse_code)
        REFERENCES warehouses (region_code, warehouse_code)
        MATCH FULL
);
```

With `MATCH FULL`:

| `region_code` | `warehouse_code` | Valid? | Reason |
| --- | --- | --- | --- |
| `NULL` | `NULL` | Yes | No reference declared |
| `'N'` | `'WH-1'` | Yes | Key pair exists |
| `'N'` | `'WH-999'` | No | Key pair does not exist |
| `'N'` | `NULL` | No | Composite reference is only partial |
| `NULL` | `'WH-1'` | No | Composite reference is only partial |

```sql
INSERT INTO shipments_full VALUES
    (1, NULL, NULL),
    (2, 'N', 'WH-1');

-- Error with MATCH FULL:
-- INSERT INTO shipments_full VALUES (3, 'N', NULL);
```

This is a **PostgreSQL** example; support for `MATCH FULL` and other `MATCH` options differs across DBMSs. When a product lacks suitable `MATCH FULL`, the application may need an extra `CHECK` plus an FK in the manner supported by the DBMS.

Example `CHECK` guarding “all present or all missing” in PostgreSQL:

```sql
CHECK (
    (region_code IS NULL AND warehouse_code IS NULL)
    OR
    (region_code IS NOT NULL AND warehouse_code IS NOT NULL)
)
```

Using this `CHECK` alone **does not replace an FK**: it verifies two-column completeness, not whether the key pair exists in `warehouses`.

## 7. `CHECK` with `NULL`: A Data Integrity Trap

Many people think `CHECK (quantity > 0)` blocks all invalid values, including `NULL`. In fact, in PostgreSQL and SQL DBMSs following ordinary `CHECK` semantics, **a `CHECK` constraint rejects only when the expression evaluates to `FALSE`**; `TRUE` or `UNKNOWN` results are not rejected by that `CHECK` itself.

```sql
CREATE TABLE stock_checks (
    stock_id BIGINT PRIMARY KEY,
    quantity INTEGER CHECK (quantity > 0)
);

INSERT INTO stock_checks VALUES
    (1, 5),
    (2, NULL);  -- Permitted, because CHECK(NULL > 0) is UNKNOWN.

-- Rejected because quantity > 0 is FALSE:
-- INSERT INTO stock_checks VALUES (3, -1);
```

To require a quantity to exist and be positive, write:

```sql
CREATE TABLE strict_stock (
    stock_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
```

**Do not write `CHECK (quantity <> NULL)` to forbid `NULL`.** The expression `quantity <> NULL` yields `UNKNOWN` even when `quantity` has a value, so that constraint **does not** enforce the intended rule. Use `NOT NULL`, or `CHECK (quantity IS NOT NULL)` if there is a specific reason; `NOT NULL` is usually clearer and more appropriate.

`CHECK` constraints and primary/foreign keys have different responsibilities:

| Business Rule | Appropriate Constraint |
| --- | --- |
| Every customer has a definite, unique ID | `PRIMARY KEY` |
| Email must exist | `NOT NULL` |
| Email, when present, does not duplicate | `UNIQUE` or DBMS-appropriate unique index |
| Stock quantity must exist and be non-negative | `NOT NULL` + `CHECK (quantity >= 0)` |
| Declared manager ID must exist | `FOREIGN KEY` |
| Two reference components must be both present or both missing | `MATCH FULL` or appropriate logic check |
| No two orders with the same reference code in a tenant | `UNIQUE (tenant_id, reference_code)`, after clearly defining `NULL` handling |

A single business rule may require **multiple constraints together**. For instance, `UNIQUE` does not replace `NOT NULL`; `CHECK` does not by itself guard references to another table.

## 8. Querying `NULL` Properly: `IS NULL`, `IS DISTINCT FROM`

When querying data with optional keys, comparisons must align with the meaning of `NULL`.

### 8.1. `= NULL` Does Not Return Missing Rows

```sql
SELECT contact_id, email
FROM customer_contacts
WHERE email = NULL;
```

In PostgreSQL and most popular SQL DBMSs, the statement above **returns no rows** even when `email` has many `NULL`s. The condition evaluates to `UNKNOWN`, not `TRUE`.

Correct statement:

```sql
SELECT contact_id, email
FROM customer_contacts
WHERE email IS NULL
ORDER BY contact_id;
```

The result from Section 3 data includes `contact_id = 2` and `3`.

### 8.2. `IS [NOT] DISTINCT FROM`: Equality Comparison Including `NULL`

In PostgreSQL:

```sql
SELECT
    (NULL IS NOT DISTINCT FROM NULL) AS same_missing, -- TRUE
    (42   IS NOT DISTINCT FROM 42)   AS same_values,  -- TRUE
    (42   IS NOT DISTINCT FROM NULL) AS different,    -- FALSE
    (42   IS DISTINCT FROM NULL)     AS is_different; -- TRUE
```

`IS NOT DISTINCT FROM` can be understood as “same known value, **or both are `NULL`**”. It yields a deterministic result, useful when comparing two records or during synchronization operations.

Example finding contact pairs with equal emails, **including rows both missing an email**:

```sql
SELECT a.contact_id AS left_id, b.contact_id AS right_id
FROM customer_contacts AS a
JOIN customer_contacts AS b
  ON a.email IS NOT DISTINCT FROM b.email
WHERE a.contact_id < b.contact_id
ORDER BY left_id, right_id;
```

With the sample data, pair `(2, 3)` is considered a match because both `email`s are `NULL`. With `a.email = b.email`, that pair **does not appear**.

**Note:** treating two `NULL`s as equal for **query matching** does not mean two accounts lacking emails are actually the same person. That is query-selected semantics; business rules must decide whether missing values should count as “duplicates”.

DBMSs support `NULL`-safe comparison operators with different syntax. For instance, MySQL has `<=>` (*null-safe equal*); SQL Server has `IS [NOT] DISTINCT FROM` in supporting versions (such as SQL Server 2022 and later). Do not assume the PostgreSQL snippet above runs unmodified on all products.

## 9. Why Does a `JOIN` on Two `NULL` Columns Not Match Automatically?

Consider a self-relationship with an optional `manager_id`. With an ordinary join:

```sql
SELECT e.full_name, m.full_name AS manager_name
FROM employees AS e
LEFT JOIN employees AS m
    ON e.manager_id = m.employee_id
ORDER BY e.employee_id;
```

If `e.manager_id IS NULL`, the expression `e.manager_id = m.employee_id` cannot become `TRUE` when compared against any manager row's primary key. Thus there is no matching manager row; `LEFT JOIN` still preserves the employee and returns `NULL` for `manager_name`.

Distinguish:

- **`INNER JOIN`:** keeps only row pairs where the `ON` condition equals `TRUE`.
- **`LEFT JOIN`:** keeps all left rows; if no right row matches, right-side columns have `NULL` in the result.
- **`IS NOT DISTINCT FROM` in join condition:** can match two `NULL` values, yet use only when that is genuinely the business meaning.

Do not automatically replace all `=` signs in `JOIN` with `IS NOT DISTINCT FROM`. For identifying keys, `NULL` usually means **target entity unknown**, not a shared “default” key.

### 9.1. Be Careful with Conditions on the Right Table When Using `LEFT JOIN`

```sql
-- Can exclude rows without a manager:
SELECT e.employee_id, m.full_name
FROM employees AS e
LEFT JOIN employees AS m
    ON e.manager_id = m.employee_id
WHERE m.full_name = 'An';
```

The condition in `WHERE` evaluates to `UNKNOWN` for rows without a manager, so they are excluded. If the requirement is to keep all employees while joining only a specific manager when applicable, place the appropriate condition in `ON` or design a different query for the goal.

## 10. `NOT IN` and `NULL`: Common Filtering Bug

A query that looks right may return zero rows if the right-hand value set contains `NULL`.

Example:

```sql
WITH excluded_ids(id) AS (
    VALUES (2), (NULL::INTEGER)
)
SELECT x.id
FROM (VALUES (1), (2), (3)) AS x(id)
WHERE x.id NOT IN (SELECT id FROM excluded_ids)
ORDER BY x.id;
```

Many expect `1` and `3`, yet the statement above **returns zero rows**:

- `2` matches element 2, so `2 NOT IN (...)` is `FALSE`.
- `1` and `3` do not match 2, yet comparing against `NULL` yields `UNKNOWN`; after negation, the condition remains `UNKNOWN`.
- `WHERE` excludes both `FALSE` and `UNKNOWN`.

If the meaning is “get IDs not present in the valid ID list”, use `NOT EXISTS` with an explicit match condition:

```sql
WITH excluded_ids(id) AS (
    VALUES (2), (NULL::INTEGER)
)
SELECT x.id
FROM (VALUES (1), (2), (3)) AS x(id)
WHERE NOT EXISTS (
    SELECT 1
    FROM excluded_ids AS e
    WHERE e.id = x.id
)
ORDER BY x.id;
```

Result: **1 and 3**. The `NULL` in `excluded_ids` does not produce an equality match with `=`, so it does not wipe out the other IDs.

If the outer table's key can also be `NULL`, define whether outer `NULL` rows should be retained; `NOT EXISTS` above can keep them because `NULL` does not match `NULL` via `=`. When business logic wants to match missing values as well, choose an appropriate `IS NOT DISTINCT FROM` condition.

## 11. `DISTINCT`, `GROUP BY`, and `COUNT` View `NULL` Differently from `UNIQUE`

This is an easily surprising point: default PostgreSQL allows multiple `NULL`s in a `UNIQUE` column, yet `SELECT DISTINCT` usually returns only **one `NULL` row** when selecting that column. When grouping, `NULL` rows are also gathered into **one group**.

```sql
SELECT DISTINCT email
FROM customer_contacts
ORDER BY email NULLS LAST;
```

The result includes `'an@example.test'` and **one `NULL` row**, even though the base table has two contacts missing an email. `DISTINCT` deduplicates result-set semantics; it is **not re-enforcing the table's `UNIQUE` constraint**.

### 11.1. Counting Rows Differs from Counting Present Values

```sql
SELECT
    COUNT(*)              AS all_rows,
    COUNT(email)          AS nonnull_emails,
    COUNT(DISTINCT email) AS distinct_known_emails
FROM customer_contacts;
```

With the three rows from Section 3:

| all_rows | nonnull_emails | distinct_known_emails |
| ---: | ---: | ---: |
| 3 | 1 | 1 |

- `COUNT(*)` counts **every row**.
- `COUNT(email)` counts rows with **non-`NULL`** `email`.
- `COUNT(DISTINCT email)` counts distinct **non-`NULL`** emails.

If you want to count accounts missing an email, use:

```sql
SELECT COUNT(*) AS missing_email_count
FROM customer_contacts
WHERE email IS NULL;
```

The result is **2**.

### 11.2. `GROUP BY` Combines `NULL`s into One Group

```sql
SELECT email, COUNT(*) AS n
FROM customer_contacts
GROUP BY email
ORDER BY email NULLS LAST;
```

The result has one group `'an@example.test'` with `n = 1` and one `NULL` group with `n = 2`. This grouping serves **statistics**; it does not mean two `NULL` rows violated the default `UNIQUE` constraint.

### 11.3. `ORDER BY` with `NULL`

Default sort placement of `NULL` rows **differs across DBMSs**. PostgreSQL supports explicit syntax:

```sql
SELECT contact_id, email
FROM customer_contacts
ORDER BY email ASC NULLS LAST, contact_id ASC;
```

When deterministic results are needed for pagination and comparison, specify the placement requirement for `NULL`, then verify syntax on the actual product. Do not assume all DBMSs place `NULL` first or last by default in the same way.

## 12. Unique Constraints and Concurrent Access

In multi-user systems, the rule “an email may be granted to only one person” must be enforced by the DBMS even when two requests arrive simultaneously.

An approach that is **unsafe if used alone**:

1. Request A runs `SELECT` to check if the email already exists → not found yet.
2. Request B runs `SELECT` for the same email → also not found yet.
3. Both `INSERT` that email.

Without an appropriate unique constraint, both requests can write the duplicate email. Pre-checking in application code **cannot replace** `UNIQUE` because of the race-condition window (*race condition*).

### 12.1. Let the DBMS Be the Arbiter

Suppose `customer_contacts.email` has `UNIQUE`:

```sql
-- PostgreSQL; illustrates a simple INSERT statement.
INSERT INTO customer_contacts(contact_id, email)
VALUES (10, 'binh@example.test');
```

If two transactions attempt to write the same **non-`NULL`** email, the unique constraint lets the DBMS control the outcome; depending on timing and concurrency mechanisms, one transaction may wait and/or receive an error once conflict is confirmed. The application must handle this error and decide whether to notify the user or retry per policy.

If the goal is “insert if absent, ignore if duplicate”, PostgreSQL can use:

```sql
INSERT INTO customer_contacts(contact_id, email)
VALUES (11, 'an@example.test')
ON CONFLICT (email) DO NOTHING;
```

Because `'an@example.test'` already exists, PostgreSQL does not insert a new row. However, for `NULL`, default `UNIQUE` treats `NULL`s as distinct, so **`ON CONFLICT (email) DO NOTHING` does not automatically reject another `NULL` email**. If at-most-one-NULL is needed, design an appropriate constraint such as `NULLS NOT DISTINCT` in PostgreSQL 15+.

### 12.2. Do Not Automatically Replace `NULL` with a Dummy Value

Sometimes learners replace all missing emails with `'unknown'` or `''` to force `UNIQUE` to allow only one value. This mixes **missing data** with **real values** and typically causes false conflicts: thousands of users who did not declare an email do not share the email `'unknown'`.

To express constraints accurately:

- If email is **required**, use `NOT NULL`, format validation, and `UNIQUE`.
- If email is **optional and unique when present**, use `UNIQUE`/a unique index matching how the DBMS handles `NULL`.
- If business rules **allow only one row missing an email within a scope**, use the corresponding uniqueness rule (`NULLS NOT DISTINCT` or a filtered/partial index).
- If you must distinguish **not provided** from **not applicable**, add a status or data model with clear semantics rather than assigning a shared placeholder string.

## 13. Designing Optional Keys and Indexes for Query Needs

An enrollment system has two types of identifiers:

- `student_id`: internal ID, always present and unique.
- `external_student_code`: partner-system code, may not yet be issued.

In PostgreSQL:

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    external_student_code TEXT UNIQUE,
    display_name TEXT NOT NULL,
    CONSTRAINT external_code_not_blank
        CHECK (
            external_student_code IS NULL
            OR btrim(external_student_code) <> ''
        )
);
```

This design reflects:

1. Rows have a stable, non-`NULL` internal key.
2. The external code may be missing, and multiple students without codes remain valid.
3. A **populated** external code attaches to at most one student under the comparison applied by the DBMS/collation.
4. If the external code is non-`NULL`, it cannot be a whitespace-only string per `btrim`.

### 13.1. Normalizing Before Uniqueness Checks

Consider an application receiving `'  AB-12  '` and `'AB-12'`. If business rules treat them as the same code, `UNIQUE` on the raw column may not suffice under default comparison. Options:

- Normalize before writing, store the canonical value, and constrain it.
- Create an appropriate **unique expression index** on supporting DBMSs.
- Choose a collation/data type supporting the required behavior, after verification.

PostgreSQL example requiring case-insensitivity and ignoring leading/trailing whitespace:

```sql
CREATE TABLE partner_codes (
    id BIGINT PRIMARY KEY,
    external_code TEXT
);

CREATE UNIQUE INDEX ux_partner_code_normalized
ON partner_codes (lower(btrim(external_code)))
WHERE external_code IS NOT NULL;
```

This index causes `' AB-12 '` and `'ab-12'` to conflict under PostgreSQL's `lower(btrim(...))` transformation rules and current collation. It **does not automatically normalize all of Unicode or every business code standard**. This simple example also does not forbid `external_code = ''`; if empty strings are invalid, add an appropriate check.

### 13.2. Indexes and `NULL` in Large Datasets

A system with many `NULL` rows that rarely searches by “missing code” can consider a partial index containing only known values in PostgreSQL:

```sql
CREATE INDEX idx_students_external_present
ON students (external_student_code)
WHERE external_student_code IS NOT NULL;
```

This is an example of a **partial index for access optimization**. The `students` table already has `UNIQUE` on `external_student_code`, so before creating an additional index, inspect auto-generated indexes and execution plans; in many cases the new index **duplicates benefits and adds maintenance cost**.

Having many `NULL`s can affect value distribution and query estimates; `EXPLAIN` and DBMS statistics help decide whether optimization is worthwhile. An index does not replace the data rule of “whether `NULL` is permitted”.

## 14. When Migrating DBMSs: A Checklist on `NULL` Semantics

The following issues are especially important when migrating from PostgreSQL/MySQL to SQL Server or Oracle, or vice versa.

| Issue to Verify | Practical Question |
| --- | --- |
| **`UNIQUE` on nullable column** | Does the new DBMS accept multiple `NULL`s? If not, do you need a filtered/partial unique index or a constraint change? |
| **Composite keys containing `NULL`** | How is the rule “at most one missing value per group” implemented? |
| **Empty strings** | Does `''` differ from `NULL`? Oracle has special handling for empty character strings. |
| **Collation and case sensitivity** | Are two emails/codes `'Ab'` and `'ab'` considered duplicates? |
| **Composite foreign keys** | Are `MATCH SIMPLE`/`MATCH FULL` supported? How are partial reference pairs handled? |
| **NULL-safe comparison** | Does the product use `IS NOT DISTINCT FROM`, `<=>`, or different syntax? |
| **Conditional indexes** | Are partial/filtered indexes supported; does the planner use them for query predicates? |
| **Default when omitting column on INSERT** | Is there a `DEFAULT`; does passing explicit `NULL` differ from omitting the column? |
| **`COUNT`, `GROUP BY`, `ORDER BY`** | How is `NULL` grouped/counted; what is the default `NULL` sort position? |
| **Drivers and ORMs** | Does the API send missing values as SQL `NULL`, `DEFAULT`, or empty strings? Does it infer schemas/types automatically? |

### 14.1. `DEFAULT` Differs from Explicit `NULL`

PostgreSQL example:

```sql
CREATE TABLE order_status_examples (
    order_id BIGINT PRIMARY KEY,
    status TEXT DEFAULT 'pending'
);

INSERT INTO order_status_examples (order_id) VALUES (1);
INSERT INTO order_status_examples (order_id, status) VALUES (2, NULL);

SELECT order_id, status
FROM order_status_examples
ORDER BY order_id;
```

Result: order 1 has status `pending`; order 2 has SQL `NULL` status. **Omitting a column on insert** (or using the `DEFAULT` keyword) differs from **inserting an explicit `NULL`**. If status is always required, declare `NOT NULL` alongside `DEFAULT` if automatic population is desired.

### 14.2. Do Not Carry Over Key Assumptions from Old to New Systems

Suppose the legacy system allowed multiple customers without emails in a `UNIQUE(email)` table, yet when migrating to a DBMS whose nullable `UNIQUE` allows only one `NULL`, constraint creation or data copying will fail. Re-verify the **business rule** and translate it into an appropriate structure, rather than arbitrarily deleting `NULL` rows just to satisfy the constraint.

Conversely, if the old system allowed only one missing code yet the new system defaults to allowing multiple `NULL`s, the application may **silently accept multiple records previously forbidden**. This is a data integrity issue, not just a syntax difference.

## 15. Hands-On Practice with Prediction and Verification

The exercises use **PostgreSQL 15+** if you want to run the `NULLS NOT DISTINCT` example; the rest also work on many earlier PostgreSQL versions. Run them in a dedicated practice schema to avoid colliding with existing table names.

### Exercise 1 — Finding Rows with `NULL`

Using `customer_contacts` from Section 3, predict the row count of three queries:

```sql
SELECT contact_id FROM customer_contacts WHERE email = NULL;

SELECT contact_id FROM customer_contacts
WHERE email IS NULL ORDER BY contact_id;

SELECT contact_id FROM customer_contacts
WHERE email IS NOT NULL ORDER BY contact_id;
```

**Answer:** the first query returns 0 rows; the second returns IDs 2 and 3; the third returns ID 1. Explain using `UNKNOWN` logic.

### Exercise 2 — Testing `UNIQUE` with `NULL`

Execute:

```sql
INSERT INTO customer_contacts (contact_id, email)
VALUES (5, NULL);
```

On PostgreSQL default `UNIQUE`, the statement succeeds. Next, try inserting email `'an@example.test'` with a new `contact_id`: the DBMS rejects the duplicate email. Distinguish a row's **primary key** from the **unique constraint** on the email attribute.

### Exercise 3 — Composite Keys and the “At Most One Missing Value” Rule

With `tenant_records` from Section 5, explain why `(7,NULL)` can appear twice. Then create `tenant_records_strict` and test:

```sql
INSERT INTO tenant_records_strict
    (record_id, tenant_id, external_ref)
VALUES
    (1, 7, NULL),
    (2, 8, NULL);

-- Run separately to observe the error on pair (7, NULL):
-- INSERT INTO tenant_records_strict
--     (record_id, tenant_id, external_ref)
-- VALUES (3, 7, NULL);
```

**Answer:** the first two rows are valid because the tenants differ; the third row is rejected by `UNIQUE NULLS NOT DISTINCT`.

### Exercise 4 — Checking Composite Foreign Keys

With `shipments_simple` and `shipments_full`:

- Why can `('N', NULL)` be inserted into `shipments_simple`?
- Why is that same pair rejected in `shipments_full`?
- Is `(NULL, NULL)` allowed in both tables?
- If `('N', 'WH-999')` is not in the warehouses table, how do both modes handle it?

**Answer:** `MATCH SIMPLE` skips referential checking when at least one component is `NULL`; `MATCH FULL` permits only all `NULL` or all valid non-`NULL` values; a nonexistent key pair is rejected once all values are populated.

### Exercise 5 — Is `CHECK` Enough to Forbid `NULL`?

Run:

```sql
INSERT INTO stock_checks(stock_id, quantity)
VALUES (5, NULL);

SELECT stock_id, quantity
FROM stock_checks WHERE stock_id = 5;
```

**Answer:** succeeds on PostgreSQL because `CHECK (quantity > 0)` yields `UNKNOWN` for `NULL`. To forbid missing values, `NOT NULL` is required.

### Exercise 6 — Distinguishing `UNIQUE`, `DISTINCT`, and `COUNT`

From the initial three rows of `customer_contacts`, predict:

```sql
SELECT COUNT(*) AS a,
       COUNT(email) AS b,
       COUNT(DISTINCT email) AS c
FROM customer_contacts;
```

**Answer on the *initial* data, before doing Exercise 2:** `a = 3`, `b = 1`, `c = 1`. If `(5,NULL)` was inserted in Exercise 2, `a = 4`, while the other two columns remain 1. That is why exercises must state the dataset state clearly.

### Exercise 7 — `NOT IN` Bug with `NULL`

Execute both queries in Section 10, record results, and explain why `NOT EXISTS` returns IDs 1 and 3 while `NOT IN` returns 0 rows. Then remove `NULL` from `excluded_ids` and predict the change.

**Answer:** once the subset contains only `(2)`, `NOT IN` also returns 1 and 3 because there is no longer a `NULL` element making the condition undetermined.

### Exercise 8 — Designing Portable Business Rules Across DBMSs

A learning platform has a learners table with:

- `student_id` required, unique.
- `school_email` may be absent yet, but when present must be case-insensitively unique.
- `mentor_id` may be absent yet, and when present must reference an existing learner.
- `external_code` has a value only when issued by a partner; within each organization, populated codes must be unique.
- Each learner has a required `organization_id`.

Propose: appropriate PK/FK/`NOT NULL`/`UNIQUE` or indexes, how to normalize `school_email`, a query to detect missing data, and **what must change** when migrating from PostgreSQL to SQL Server.

**Evaluation hint:** the answer should cleanly separate “unique when present” from “required”, explain how emails are compared, avoid dummy strings for missing values, and explain SQL Server's filtered unique index difference.

## 16. Consolidated Principles for Accurate Design

1. **`NULL` is not an ordinary value.** The comparison `= NULL` returns `UNKNOWN`; use `IS NULL` or NULL-safe comparisons when needed.
2. **Primary keys always identify via present values:** no column in a `PRIMARY KEY` may be `NULL`.
3. **`UNIQUE` does not equate to `NOT NULL`.** On many DBMSs, nullable `UNIQUE` allows multiple `NULL`s, though SQL Server behaves differently; PostgreSQL 15+ provides `NULLS NOT DISTINCT` to choose the rule.
4. **Composite keys and composite foreign keys must explicitly govern partial absence.** `MATCH SIMPLE` and `MATCH FULL` have different meanings; check the actual capabilities of your DBMS.
5. **`CHECK` evaluating to `UNKNOWN` can still accept rows.** For required fields, explicitly declare `NOT NULL`.
6. **`SELECT DISTINCT`, `GROUP BY`, and `COUNT` have `NULL` semantics distinct from `UNIQUE`.** Do not infer storage rules from aggregation appearances.
7. **Integrity must be guarded against concurrent operations.** Use constraints or unique indexes rather than checking duplicates solely in application code.
8. **DBMS migrations require testing edge cases.** Create test data for `NULL`, empty strings, composite keys, collations, FKs, and filter conditions before assuming two engines are equivalent.

A good design does not start with the question “How many `NULL`s does this DBMS allow?”—it starts with **business rules**: is the attribute required, what does a missing value mean, within what scope must populated values be unique, and should missing cases count as duplicates? From those rules, you then select the **keys, constraints, and syntax appropriate for the DBMS in use**.
