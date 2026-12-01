# Unique Indexes, Expression Indexes, and Conditional Indexes Across DBMSs

An index in SQL is often mentioned as a tool to find rows faster. However, not every index exists solely for speed. A **unique index** also protects a data integrity rule: preventing two rows from sharing the same defined key. An **expression/functional index** stores or organizes keys computed from an expression such as `lower(email)`; it can accelerate searches or enforce uniqueness on **transformed values**. A **partial/filtered index** applies only to **a subset of rows** matching a predicate, making the index smaller or enforcing uniqueness exclusively on active rows.

These three ideas can be combined. Consider a business rule:

> Within each tenant, an email may have at most **one non-soft-deleted account**, compared case-insensitively. Soft-deleted accounts remain in history and may share duplicate emails.

That rule is not cleanly solved by a plain index on `email`. In PostgreSQL, you can use:

```sql
CREATE UNIQUE INDEX ux_live_email_per_tenant
ON contacts (tenant_id, lower(email))
WHERE deleted_at IS NULL;
```

This single short SQL statement combines **three dimensions**:

1. `UNIQUE`: identical keys within the indexed subset cannot appear twice.
2. `lower(email)`: compares using the lowercased email value.
3. `WHERE deleted_at IS NULL`: checks only records that are **not soft-deleted**.

However, this syntax **does not work verbatim across every DBMS**. PostgreSQL/SQLite support partial indexes with `WHERE`; SQL Server has filtered indexes, though indexing an expression usually requires a **computed column**; MySQL/MariaDB lack such a general filtered index syntax and commonly use a **generated column combined with UNIQUE and NULL**; Oracle has **function-based indexes** and can emulate conditional uniqueness using a `CASE` expression.

This lesson belongs to the **Indexes and Query Plans** chapter of the **Database SQL** module. You will learn how indexes protect data, when the optimizer can use them, how to design them per DBMS, and common pitfalls regarding `NULL`, collation, query predicates, performance, and schema migrations.

> The primary hands-on examples use **PostgreSQL**. The MySQL, MariaDB, SQL Server, Oracle, and SQLite snippets are labeled separately and assume corresponding tables exist; they are **alternative approaches**, not statements to run verbatim together on one database. Creating a unique index can fail if existing data contains duplicate keys; test in an isolated environment before modifying production.

## 1. What Is an Index and Why Does It Relate to Query Plans?

A table may be stored in a way that requires checking many rows to locate a specific key. An index builds an auxiliary structure—typically a B-tree for these examples—so the DBMS can look up organized keys.

Example:

```sql
SELECT customer_id, customer_name
FROM customers
WHERE email = 'an@example.test';
```

If a suitable index exists on `email`, the optimizer **may** use the index to find the target row locations. Still, there is **no guarantee** that every query with a `WHERE` clause will use the index. If the table is tiny, most rows must be returned, or statistics indicate a sequential scan is cheaper, the optimizer may pick a scan.

Clearly distinguish three layers:

| Concept | Question It Answers |
|---|---|
| **Index definition** | Which keys are stored and which rows are indexed? |
| **Constraint/uniqueness enforcement** | Will new data be rejected for violating key uniqueness? |
| **Query plan** | Will a read query use an index or scan, in what order, and at what estimated cost? |

A **unique index** may still be enforcing a no-duplicates rule even when a corresponding `SELECT` **does not use** it. Integrity enforcement and query plan selection are related yet distinct concerns.

### 1.1. Indexes Do Not Change the Logical Result of SELECT

Given the same data state and SQL semantics, adding or removing a **regular index** only changes how data is located, without adding or removing rows from `SELECT`. The important exception in this lesson is that a **unique index** also restricts **which data states are permitted to exist in the future**.

Do not rely on accidental ordering from an index for displaying data:

```sql
-- Result order is not guaranteed merely because an index exists on email.
SELECT customer_id, email FROM customers;

-- Use ORDER BY if the UI requires a deterministic order.
SELECT customer_id, email
FROM customers
ORDER BY email, customer_id;
```

## 2. Comparing the Three Index Types

| Index Type | Key Definition | Indexed Row Set | Primary Effect |
|---|---|---|---|
| Regular index | Column/column set | Usually the whole table | Supports queries, JOINs, filtering, sorting |
| **Unique index** | Column/column set | Usually the whole table | Prevents equal keys from coexisting |
| **Expression index** | Expression like `lower(email)` | Usually the whole table | Supports conditions on expression results |
| **Partial/filtered index** | Columns or expressions | Only rows matching `WHERE` predicate | Smaller; can optimize the active subset |
| **Unique expression + partial** | Columns and expressions, with `UNIQUE` | Subset matching `WHERE` | Uniqueness on **transformed keys** over **a subset of data** |

The types in this table are not mutually exclusive. One index can be **simultaneously unique, expression-based, and partial**, as in `tenant_id, lower(email) WHERE deleted_at IS NULL`.

### 2.1. Indexes vs. Constraints at the Data Modeling Level

Writing:

```sql
CREATE TABLE users (
    user_id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE
);
```

expresses **business constraints**: primary key must be unique, and email must also be unique. Many DBMSs use a unique index behind the scenes to enforce that constraint.

Writing:

```sql
CREATE UNIQUE INDEX ux_users_email ON users(email);
```

directly creates a **unique index**. While both forms enforce uniqueness similarly for simple keys, they are not always interchangeable regarding **constraint metadata, object names, foreign keys, deferrable semantics, or migration tools**.

In PostgreSQL, a `UNIQUE` constraint automatically generates a unique B-tree index. **Do not create an identical duplicate unique index just "to make it faster"**: duplicate indexes add maintenance and storage overhead with no new rule.

## 3. PostgreSQL Practice Dataset

We need a table with multiple tenants, emails, and a soft-delete mechanism:

```sql
-- PostgreSQL; TEMP table exists for the current session.
CREATE TEMP TABLE demo_contacts (
    contact_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    email TEXT NOT NULL,
    display_name TEXT NOT NULL,
    contact_status TEXT NOT NULL
        CHECK (contact_status IN ('ACTIVE', 'INACTIVE')),
    deleted_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO demo_contacts
    (tenant_id, email, display_name, contact_status, deleted_at)
VALUES
    (10, 'An@Example.test',   'An',         'ACTIVE',   NULL),
    (10, 'binh@example.test', 'Bình',       'ACTIVE',   NULL),
    (10, 'CHI@example.test',  'Chi',        'INACTIVE', NULL),
    (20, 'an@example.test',   'An tenant20','ACTIVE',   NULL),
    (10, 'an@example.test',   'Old An',     'INACTIVE',
         TIMESTAMPTZ '2026-10-01 00:00:00+00'),
    (10, 'old@example.test',  'Old record', 'INACTIVE',
         TIMESTAMPTZ '2026-09-01 00:00:00+00');

SELECT
    contact_id, tenant_id, email, contact_status, deleted_at
FROM demo_contacts
ORDER BY contact_id;
```

Logical view of the table:

| tenant_id | email | Status | deleted_at |
|---:|---|---|---|
| 10 | An@Example.test | ACTIVE | `NULL` |
| 10 | binh@example.test | ACTIVE | `NULL` |
| 10 | CHI@example.test | INACTIVE | `NULL` |
| 20 | an@example.test | ACTIVE | `NULL` |
| 10 | an@example.test | INACTIVE | 2026-10-01 |
| 10 | old@example.test | INACTIVE | 2026-09-01 |

Observations:

- Two tenants can use the same email `an@example.test`.
- Tenant 10 also retains a **soft-deleted historical row** using An's email.
- `contact_status = 'INACTIVE'` **does not mean** `deleted_at IS NOT NULL`. Chi has not been soft-deleted, so it remains in the protected email set.
- IDs are generated by PostgreSQL; do not rely on guessed IDs when checking results.

**Business rule to enforce:** within each tenant, **only rows with `deleted_at IS NULL`** may claim a given email, case-insensitively.

## 4. Basic Unique Indexes: Single-Column and Composite Keys

Create another table to test simple uniqueness:

```sql
CREATE TEMP TABLE demo_skus (
    sku_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL,
    sku_name TEXT NOT NULL
);

CREATE UNIQUE INDEX ux_demo_skus_sku
ON demo_skus (sku);

INSERT INTO demo_skus (sku, sku_name)
VALUES ('SKU-001', 'Mouse'),
       ('SKU-002', 'Keyboard');
```

If you run:

```sql
-- PostgreSQL: TEST SEPARATELY; rejected due to duplicate SKU.
INSERT INTO demo_skus (sku, sku_name)
VALUES ('SKU-001', 'Mouse imported twice');
```

PostgreSQL detects the existing `sku = 'SKU-001'` in the unique index and raises a unique violation error, typically SQLSTATE `23505`.

### 4.1. Do Not Use a Prior SELECT as Your Only Duplicate Guard

An unsafe workflow:

```text
SELECT ... WHERE sku = 'SKU-001'
If not found:
    INSERT ...
```

Two transactions can both observe "not found" and both execute `INSERT`. The **database unique index** is the decisive arbiter under concurrent writes. Depending on business needs, PostgreSQL can use `INSERT ... ON CONFLICT` to ignore or update on conflict.

### 4.2. Multi-Column Unique Indexes

Suppose a SKU code only needs to be unique **within each tenant**, not system-wide:

```sql
CREATE TEMP TABLE demo_tenant_skus (
    tenant_id INTEGER NOT NULL,
    sku TEXT NOT NULL,
    sku_name TEXT NOT NULL
);

CREATE UNIQUE INDEX ux_demo_tenant_skus
ON demo_tenant_skus (tenant_id, sku);

INSERT INTO demo_tenant_skus (tenant_id, sku, sku_name)
VALUES (10, 'SKU-001', 'Mouse tenant10'),
       (20, 'SKU-001', 'Mouse tenant20');
```

Both rows are valid because the key is the **pair `(tenant_id, sku)`**, not `sku` alone.

However:

```sql
-- TEST SEPARATELY: invalid because pair (10, SKU-001) already exists.
INSERT INTO demo_tenant_skus (tenant_id, sku, sku_name)
VALUES (10, 'SKU-001', 'Duplicate mouse');
```

violates the unique index.

**Multi-tenant principle:** if a business ID is only unique within a tenant, include **the full scoping key** in the unique index, JOIN conditions, `ON CONFLICT`, and authorization checks. A unique index does not magically know the active tenant from the application session.

### 4.3. Unique Is Not Primary Key

`PRIMARY KEY` typically requires non-NULL keys and a table has only one primary key declaration; whereas a table can have **multiple independent UNIQUE rules**, for example:

```sql
CREATE TABLE example_users (
    user_id BIGINT PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    external_id TEXT UNIQUE
);
```

A table needs both a stable primary key and other candidate keys. Do not pick an arbitrary expression unique index as a primary key if the DBMS forbids it or if the expression does not represent proper row identity.

## 5. UNIQUE and NULL Across Dialects

`NULL` is not an ordinary value like 0 or an empty string. DBMSs handle `NULL` inside unique indexes/constraints **in subtly different ways**.

### 5.1. PostgreSQL: Multiple NULLs Permitted by Default

```sql
CREATE TEMP TABLE demo_external_ids (
    row_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_id TEXT UNIQUE,
    description TEXT NOT NULL
);

INSERT INTO demo_external_ids (external_id, description)
VALUES (NULL, 'No code A'),
       (NULL, 'No code B'),
       ('X-1', 'Has code');
```

In PostgreSQL, two rows with `external_id NULL` are permitted under the default unique constraint. Adding another row with `external_id = 'X-1'`, however, is blocked.

When you only want to enforce uniqueness on known values, this policy usually makes sense: **multiple rows without a code yet** can coexist.

### 5.2. PostgreSQL 15+: NULLS NOT DISTINCT

If business rules require **at most one row with `external_id NULL`**, PostgreSQL 15+ allows:

```sql
-- PostgreSQL 15+
CREATE TEMP TABLE demo_single_missing_code (
    row_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_id TEXT,
    CONSTRAINT uq_single_missing_code
        UNIQUE NULLS NOT DISTINCT (external_id)
);
```

`NULLS NOT DISTINCT` forces the system to treat `NULL` values as **not distinct** for uniqueness checks. Once one `external_id NULL` row exists, inserting a second `NULL` row conflicts.

A standalone unique index can also specify this policy:

```sql
-- PostgreSQL 15+
CREATE UNIQUE INDEX ux_demo_code_null_equal
ON demo_external_ids (external_id) NULLS NOT DISTINCT;
```

**Do not run the second statement directly on `demo_external_ids` while it already holds two NULLs**, as index creation will fail because existing data violates the new policy. This illustrates **syntax and migration requirements**, not an immediate next step on the current rows.

### 5.3. SQL Server: NULL in UNIQUE Differs from PostgreSQL

In SQL Server, a standard `UNIQUE` index/constraint on **a single nullable column** normally allows only **one row with `NULL`** in that column.

If you need "email is optional, but known emails must be unique", you can use a **unique filtered index**:

```sql
-- SQL Server: assuming dbo.optional_emails exists.
CREATE UNIQUE NONCLUSTERED INDEX ux_known_email
ON dbo.optional_emails (email)
WHERE email IS NOT NULL;
```

Then `email IS NULL` rows are excluded from the index; non-NULL emails must be unique. For multi-column keys, SQL Server's NULL/filter rules have specific nuances; avoid generalizing blindly from the single-column case.

### 5.4. MySQL/MariaDB and SQLite

MySQL/MariaDB and SQLite normally allow **multiple `NULL`s** in unique keys under their common design. That behavior is frequently leveraged to emulate conditional uniqueness using a **generated column returning NULL** for rows outside the constrained subset.

### 5.5. Oracle: Watch Out for Composite Keys with NULL

In Oracle, standard B-tree indexes do not store entries where **all key expressions are NULL**, and uniqueness rules for composite keys containing partial `NULL`s differ from other DBMSs. Therefore, **never assume** every DBMS allows the same number of NULLs in a unique composite key.

When emulating conditional uniqueness in Oracle using `CASE`, a safe pattern is to make **all key expressions evaluate to NULL** for rows outside the constrained subset, and give clear non-NULL key values for rows inside the constrained subset.

## 6. Expression Indexes: Indexing Computed Values

Suppose the application searches emails case-insensitively:

```sql
SELECT contact_id, tenant_id, email
FROM demo_contacts
WHERE lower(email) = 'an@example.test';
```

A regular index on `email` does not necessarily optimize `lower(email)` the way it optimizes raw key lookups, because the query **applies a function to the column**. PostgreSQL supports **indexes on expressions**:

```sql
CREATE INDEX ix_demo_contacts_lower_email
ON demo_contacts (lower(email));
```

With this index, PostgreSQL can use the precomputed `lower(email)` values to serve search queries.

### 6.1. Expression Indexes vs. Separately Stored Columns

Without an expression index, the DBMS may have to evaluate `lower(email)` across many rows during query execution. With an expression index, the expression key value is **maintained when data is written/updated**, and queries can look it up via the index.

Trade-offs:

- **Reads:** can be faster when predicates/plans align.
- **Writes:** INSERT/UPDATE must recompute expression keys and maintain the index when needed.
- **Storage:** the index adds data and metadata.
- **Expression rules:** functions must satisfy stability/deterministic/immutable requirements depending on the DBMS.

Do not create a separate index for every function on every column. Create them only for clear query or constraint needs.

### 6.2. UNIQUE Expression Indexes

Beyond faster lookups, you can prevent two emails differing only in case:

```sql
-- PostgreSQL
CREATE UNIQUE INDEX ux_demo_unique_lower_email
ON some_contacts (lower(email));
```

Assuming `some_contacts` exists, holds compliant data, and needs **table-wide uniqueness**. If `'An@Example.test'` exists, inserting `'an@example.test'` conflicts.

**Do not create this table-wide unique index directly on `demo_contacts`**, because our sample dataset intentionally contains An's email across multiple tenants and in soft-deleted history. For our stated problem, you must **combine tenant and the deleted_at condition**, shown below.

### 6.3. Multi-Column Expressions

PostgreSQL supports:

```sql
-- Syntax example; assuming a suitable people table.
CREATE INDEX ix_people_full_name
ON people ((lower(first_name) || ' ' || lower(last_name)));
```

The outer parentheses around the compound expression are required by parser syntax. Queries with a matching expression can use the index:

```sql
SELECT *
FROM people
WHERE lower(first_name) || ' ' || lower(last_name)
    = 'nguyen van an';
```

**Do not equate this expression with a full-featured person-name search system:** diacritics, double spaces, multiple surnames, locale/collation, and punctuation can alter string concatenation semantics. Indexes must align with business-approved normalization rules.

### 6.4. The Expression Must Match the Query

If the index stores `lower(email)` while the query writes:

```sql
WHERE email = 'an@example.test'
```

that condition **differs semantically** from `lower(email) = ...` under a case-sensitive collation. The optimizer has no obligation to use an expression index for a query that does not express the matching condition.

Similarly:

```sql
WHERE upper(email) = 'AN@EXAMPLE.TEST'
```

is not automatically equivalent in every locale/collation to `lower(email) = ...` for optimization purposes.

## 7. Expression Immutability and Unsafe Functions

An expression index assumes the key computed from a row has **stable meaning** while stored in the index.

PostgreSQL example:

```sql
-- Illustrating what NOT to do:
CREATE INDEX ix_bad_recent
ON events ((created_at < CURRENT_TIMESTAMP));
```

`CURRENT_TIMESTAMP` changes over time. A row could flip from "recent" to "old" without any UPDATE on that row. An index cannot automatically rewrite its keys just because the clock ticked forward a minute. PostgreSQL generally requires functions in expression index definitions to be **IMMUTABLE**; using current-time functions is invalid and rejected.

Similarly, a partial index:

```sql
-- Do not create with dynamic time bounds:
CREATE INDEX ix_bad_expiry
ON sessions (expires_at)
WHERE expires_at < CURRENT_TIMESTAMP;
```

lacks stable storage semantics and is rejected by PostgreSQL's immutability rules.

### 7.1. Solution for "Records Expired as of Today"

Build a regular index on `expires_at`:

```sql
CREATE INDEX ix_sessions_expires_at
ON sessions (expires_at);
```

then query:

```sql
SELECT session_id
FROM sessions
WHERE expires_at < CURRENT_TIMESTAMP;
```

An index on the timestamp column can support comparing against **the time value at query runtime**, without rebuilding the index every second.

If you genuinely need a fixed "currently active" subset, you can maintain a status column updated by a controlled workflow or use a suitable partitioning/retention design. Still, you must define status refresh lag and data consistency requirements.

### 7.2. Never Fake Immutability by Labeling Functions Arbitrarily

PostgreSQL classifies functions as `IMMUTABLE`, `STABLE`, and `VOLATILE`. Never mark a function as `IMMUTABLE` if it depends on session timezone, other tables, or the clock just to bypass a `CREATE INDEX` error. Index contents can silently become corrupted relative to table data.

Similarly, SQLite restricts expression/partial indexes to **deterministic functions**; MySQL/MariaDB restrict functions in generated columns/functional key parts; SQL Server enforces **deterministic/precise** rules for indexed computed columns; Oracle also enforces function-based index rules.

## 8. Partial Indexes: Storing Keys Only for a Subset

A PostgreSQL partial index includes a `WHERE` clause:

```sql
CREATE INDEX ix_demo_live_tenant
ON demo_contacts (tenant_id)
WHERE deleted_at IS NULL;
```

Only rows with `deleted_at IS NULL` are entered into this index. Soft-deleted rows have no entries here.

This is a **conditional read index**, not UNIQUE yet. It can assist the query:

```sql
SELECT contact_id, email
FROM demo_contacts
WHERE tenant_id = 10
  AND deleted_at IS NULL;
```

### 8.1. Why Can a Partial Index Be Smaller?

Suppose a table has 10 million historical rows, but only 500,000 active rows. A full-table index on `tenant_id` holds entries for every row. A partial index `WHERE deleted_at IS NULL` only keeps entries for active rows.

Potential benefits:

- Smaller index footprint.
- Fewer index pages read when queries only target active rows.
- Potentially lower maintenance overhead for rows outside the predicate, depending on update patterns.
- Subset statistics and selectivity may better match the workload.

There are also costs: when `deleted_at` changes from `NULL` to a timestamp, the index must remove/adjust the entry; when restoring a row, it must re-insert the entry and may hit a unique conflict. **There is no guarantee a partial index is always faster**; always examine data distributions and query plans.

### 8.2. Index Predicate vs. Query WHERE Clause

`WHERE` at the end of `CREATE INDEX` decides **which rows enter the index**.

`WHERE` in `SELECT` decides **which rows the query wants returned**.

For the optimizer to use a partial index, query conditions must suffice to prove **every required row lies within the indexed subset**.

Example:

```sql
-- Index contains only deleted_at IS NULL.
CREATE INDEX ix_demo_live_email
ON demo_contacts (email)
WHERE deleted_at IS NULL;

-- Query A: compatible condition, can use index.
SELECT contact_id, email
FROM demo_contacts
WHERE email = 'binh@example.test'
  AND deleted_at IS NULL;

-- Query B: no deleted_at condition.
SELECT contact_id, email
FROM demo_contacts
WHERE email = 'binh@example.test';
```

Query B may need both active **and** soft-deleted rows, so the partial index does not contain all candidates. It cannot substitute for a full-table index for that query.

### 8.3. Compatible Predicates Still Do Not Guarantee Partial Index Selection

Even Query A might still be planned with a sequential scan if the table is tiny, selectivity is low, or other costs favor a scan.

**Partial index eligibility ≠ index chosen by optimizer.**

## 9. Unique Partial Expression Index: Combining All Three Ideas

Applying the main business rule to `demo_contacts`:

```sql
CREATE UNIQUE INDEX ux_demo_live_email_tenant
ON demo_contacts (tenant_id, lower(email))
WHERE deleted_at IS NULL;
```

Meaning:

- Indexed row set: only `deleted_at IS NULL`.
- Index key: pair `(tenant_id, lower(email))`.
- Property: no two rows in that subset can share the same key pair.

### 9.1. Is Existing Data Valid?

| Case | Allowed to Coexist? | Reason |
|---|---|---|
| Tenant 10 `An@Example.test`, not deleted | Yes | One active row already exists |
| Tenant 20 `an@example.test`, not deleted | Yes | Different tenant, different key pair |
| Tenant 10 `an@example.test`, soft-deleted | Yes | Outside the partial index |
| Tenant 10 `AN@example.test`, another live row | **No** | Duplicate `lower(email)` within same tenant |
| Tenant 10 `chi@example.test`, another live row | **No** | Conflicts with live `CHI@example.test` |
| Tenant 10 `old@example.test`, not deleted | Yes, if no live copy exists | Deleted history does not occupy the live key |

### 9.2. Testing a Case-Colliding Duplicate Insert

```sql
-- PostgreSQL: TEST SEPARATELY; rejected by unique index.
INSERT INTO demo_contacts
    (tenant_id, email, display_name, contact_status)
VALUES
    (10, 'aN@eXample.test', 'Another An', 'ACTIVE');
```

Although the string is not byte-for-byte identical to `An@Example.test`, `lower(email)` produces the same key in the same tenant under the active lower/collation rules.

### 9.3. Testing the Same Email in Another Tenant

```sql
BEGIN;

INSERT INTO demo_contacts
    (tenant_id, email, display_name, contact_status)
VALUES
    (30, 'AN@example.test', 'An tenant30', 'ACTIVE');

-- Different tenant, so no conflict with tenant 10/20.
ROLLBACK;
```

### 9.4. Testing Inserting Another Historical Row

```sql
BEGIN;

INSERT INTO demo_contacts
    (tenant_id, email, display_name, contact_status, deleted_at)
VALUES
    (10, 'AN@example.test', 'Old imported copy', 'INACTIVE',
     TIMESTAMPTZ '2026-11-01 00:00:00+00');

-- Non-NULL deleted_at: excluded from partial unique index.
ROLLBACK;
```

Historical rows can share keys because the business rule only constrains non-soft-deleted rows. If the system must not allow two historical copies with the same email, **another constraint is required**; a partial unique index does not govern rows outside its predicate.

### 9.5. Restoring a Soft-Deleted Row Can Cause a Unique Violation

For example, attempting to restore `Old An` in tenant 10 via:

```sql
-- TEST SEPARATELY: fails because an active An already exists in tenant 10.
UPDATE demo_contacts
SET deleted_at = NULL
WHERE tenant_id = 10
  AND display_name = 'Old An';
```

Before the UPDATE, the historical row was not in the index. After the UPDATE, it enters the partial index, where `lower(email)` collides with the existing live key. PostgreSQL rejects it to preserve the rule.

This is a crucial feature of unique partial indexes: they enforce uniqueness not only on `INSERT`s, but also on `UPDATE`s **that move a row into the indexed set**.

### 9.6. Soft-Deleting a Live Row Releases the Unique Key

Inside a transaction:

```sql
BEGIN;

UPDATE demo_contacts
SET deleted_at = TIMESTAMPTZ '2026-11-14 00:00:00+00'
WHERE tenant_id = 10
  AND email = 'An@Example.test'
  AND deleted_at IS NULL;

INSERT INTO demo_contacts
    (tenant_id, email, display_name, contact_status)
VALUES
    (10, 'an@example.test', 'Replacement An', 'ACTIVE');

-- New INSERT succeeds because the old row left the live set.
ROLLBACK;
```

Under concurrency, two transactions cannot safely coordinate live-key takeover via a preceding `SELECT` alone. The system must rely on the unique index and handle conflicts/locking. If foreign keys or external references exist, "replacing an account" also requires dedicated identity and linking rules.

## 10. Partial Unique Index vs. UNIQUE Constraint

In PostgreSQL:

```sql
ALTER TABLE demo_tenant_skus
ADD CONSTRAINT uq_tenant_sku UNIQUE (tenant_id, sku);
```

is a regular unique constraint that creates a supporting index. **However**, `demo_tenant_skus` already has a unique index on that exact key pair: adding this constraint creates an unnecessary duplicate unique structure; this snippet illustrates **syntax differences**, **not an instruction to add it to the sample table**.

For the rule "unique if deleted_at IS NULL":

```sql
CREATE UNIQUE INDEX ux_demo_live_email_tenant
ON demo_contacts (tenant_id, lower(email))
WHERE deleted_at IS NULL;
```

this is a **unique partial expression index**. There is no equivalent PostgreSQL table constraint syntax:

```sql
-- INVALID: UNIQUE constraints do not support WHERE predicates like this.
ALTER TABLE demo_contacts
ADD CONSTRAINT unique_live_email
UNIQUE (tenant_id, lower(email))
WHERE deleted_at IS NULL;
```

A standard unique constraint requires plain columns and cannot carry a partial filter predicate like a unique partial index. Nor can an expression index simply be rewritten into a column-level UNIQUE constraint by swapping keywords.

### 10.1. Impact on Foreign Keys

In PostgreSQL, a foreign key targeting a referenced table must target a suitable full unique key under FK rules (PK, unique constraint, or suitable non-partial unique index). **Do not use a unique partial index as a general FK target** because it does not guarantee uniqueness for rows outside its predicate.

If an FK must reference a stable unique entity, use the table-wide primary key `contact_id` or an appropriate full candidate key, not an email that is only "unique among un-deleted rows".

### 10.2. Impact on ON CONFLICT

A partial unique index is not a constraint you can name in `ON CONFLICT ON CONSTRAINT`. Instead, use **index inference** via the expression and predicate:

```sql
INSERT INTO demo_contacts AS c
    (tenant_id, email, display_name, contact_status)
VALUES
    (10, 'AN@example.test', 'An updated', 'ACTIVE')
ON CONFLICT (tenant_id, lower(email))
    WHERE deleted_at IS NULL
DO UPDATE
SET display_name = EXCLUDED.display_name;
```

This lets PostgreSQL infer the matching unique index from `tenant_id`, `lower(email)`, and the predicate. It can update the existing live row in tenant 10.

**Do not write:**

```sql
-- Not the way to reference a partial unique INDEX in PostgreSQL.
ON CONFLICT ON CONSTRAINT ux_demo_live_email_tenant
DO UPDATE ...
```

because `ux_demo_live_email_tenant` is an **index name**, not a constraint name valid for `ON CONSTRAINT`.

### 10.3. DO UPDATE Does Not Automatically Update Every Field

In `DO UPDATE SET display_name = EXCLUDED.display_name`, only `display_name` is updated; the existing row's email and tenant do not change automatically. If you want to update additional columns or enforce version checks, write the corresponding `SET`/`WHERE` clauses.

## 11. Predicate Implication: Why Might the Optimizer Skip a Partial Index?

Consider the index:

```sql
CREATE INDEX ix_demo_active_tenant
ON demo_contacts (tenant_id, email)
WHERE deleted_at IS NULL;
```

The query:

```sql
SELECT contact_id
FROM demo_contacts
WHERE tenant_id = 10
  AND deleted_at IS NULL;
```

can use the index at the row-set level because the query condition **implies** the index predicate.

By contrast:

```sql
SELECT contact_id
FROM demo_contacts
WHERE tenant_id = 10;
```

cannot use the partial index as the sole source for all rows, because the query also wants historical `deleted_at IS NOT NULL` rows.

### 11.1. Mathematically Equivalent Conditions Are Not Always Recognized

An optimizer is not obligated to prove every equivalence via complex algebraic transformations. PostgreSQL only recognizes certain straightforward implications between query predicates and index predicates at **planning time**.

Partial index example:

```sql
CREATE INDEX ix_demo_inactive
ON demo_contacts (tenant_id)
WHERE contact_status = 'INACTIVE';
```

Query:

```sql
SELECT contact_id
FROM demo_contacts
WHERE tenant_id = 10
  AND contact_status = 'INACTIVE';
```

has a predicate clearly matching the index. Yet a query using obscurely equivalent expressions, such as a convoluted `CASE`, may prevent the optimizer from proving the implication. When performance depends on a partial index, write predicates **clearly and consistently** with the index definition.

### 11.2. Prepared Statements and Parameters

Suppose a partial index has:

```sql
WHERE contact_status = 'ACTIVE'
```

while the query writes:

```sql
WHERE contact_status = $1
```

When the optimizer generates a **generic plan** valid for all values of `$1`, it cannot prove `$1` will always be `'ACTIVE'`, so the partial index may be deemed ineligible. PostgreSQL does have a **custom plan** mechanism when parameter values are known in certain situations, so never claim prepared statements **never** use partial indexes.

To avoid relying on parameter-value inference, if the app always queries the active subset, place the fixed predicate literally in SQL:

```sql
WHERE contact_status = 'ACTIVE'
  AND tenant_id = $1
```

while keeping `tenant_id` parameterized. Plans still depend on cost and statistics, but the partial index condition is transparent.

### 11.3. OR Can Make a Partial Index Insufficient

```sql
WHERE deleted_at IS NULL
   OR tenant_id = 20
```

This query also needs deleted rows for tenant 20, so a partial index `WHERE deleted_at IS NULL` cannot cover the full result by itself. A plan might combine multiple access paths or fall back to a scan.

**Do not alter a SELECT query to fit an index if doing so changes business meaning.** Correct data always takes priority over forcing the optimizer to use a particular index.

## 12. EXPLAIN and Statistics: Verifying the Plan

After creating the index, inspect it in PostgreSQL:

```sql
EXPLAIN
SELECT contact_id, email
FROM demo_contacts
WHERE tenant_id = 10
  AND deleted_at IS NULL
  AND lower(email) = 'an@example.test';
```

An index like `ux_demo_live_email_tenant` can be a great candidate for this condition. However, our sample dataset has only a handful of rows, so PostgreSQL **may completely reasonably choose `Seq Scan`**.

With sufficiently large test data and a safe environment:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT contact_id, email
FROM demo_contacts
WHERE tenant_id = 10
  AND deleted_at IS NULL
  AND lower(email) = 'an@example.test';
```

Inspect:

- `Index Scan`, `Index Only Scan`, `Bitmap Index Scan`, or `Seq Scan`.
- `Index Cond`, `Filter`, and rows removed.
- `actual rows` vs. `estimated rows`.
- `Buffers` and execution time.
- Data scope: number of tenants, percentage of live rows, and skew.

### 12.1. ANALYZE Updates Statistics

```sql
ANALYZE demo_contacts;
```

PostgreSQL updates statistics used for cost estimation. A new index does not magically make every plan optimal immediately; table statistics and expression distributions affect estimates.

### 12.2. Do Not Benchmark Speed Using a Tiny Temporary Table

On a 6-row table, sequential scanning is usually faster. On a 10-million-row table where only 1% are live, a partial index can be far more effective. Still, row width, cache, key distribution, concurrency, and DML ratio govern real performance.

Measure real workloads before and after under identical conditions, rather than adding indexes purely from an intuition like "there's a WHERE clause so we should index it".

## 13. PostgreSQL: INCLUDE and Index-Only Scan

An index can carry **non-key columns** to help queries read values without always hitting the heap.

```sql
-- PostgreSQL 11+; example on a separate table to avoid duplicate indexes.
CREATE INDEX ix_demo_live_lookup_covering
ON demo_contacts (tenant_id, lower(email))
INCLUDE (display_name)
WHERE deleted_at IS NULL;
```

`display_name` is an `INCLUDE` column for reads, **not** part of the index search key. On a unique index, `INCLUDE` columns **do not participate in uniqueness checks**:

```sql
-- Syntax example: uniqueness is over tenant_id and lower(email),
-- NOT over display_name.
CREATE UNIQUE INDEX ux_demo_live_covering
ON demo_contacts (tenant_id, lower(email))
INCLUDE (display_name)
WHERE deleted_at IS NULL;
```

**Do not create both indexes on a real table just from this example.** They largely overlap in functionality and increase write/storage cost. Pick only the structure fitting your workload.

An `Index Only Scan` is not guaranteed just because an index has `INCLUDE` columns: PostgreSQL still checks MVCC visibility (visibility map), plan costs, and all columns requested by the query.

## 14. PostgreSQL: Building Indexes on Populated Tables

Creating a unique index means the DBMS **verifies existing data**. If two rows share a key, index creation fails under the requested rule.

### 14.1. Find Duplicates First

For live uniqueness by tenant + lower-cased email:

```sql
SELECT
    tenant_id,
    lower(email) AS normalized_email,
    COUNT(*) AS duplicate_count
FROM demo_contacts
WHERE deleted_at IS NULL
GROUP BY tenant_id, lower(email)
HAVING COUNT(*) > 1
ORDER BY tenant_id, normalized_email;
```

If this query returns rows, define an auditable deduplication policy: merge records, change emails, decide which row to keep, or soft-delete duplicates. Never delete a surviving record arbitrarily without checking foreign keys and audit history.

### 14.2. CREATE INDEX and Locking

A normal `CREATE INDEX` can lock/block writes on a table while building according to PostgreSQL locking rules. For large active tables, PostgreSQL offers:

```sql
-- PostgreSQL: cannot run inside a transaction block.
CREATE UNIQUE INDEX CONCURRENTLY ux_live_email
ON contacts (tenant_id, lower(email))
WHERE deleted_at IS NULL;
```

`CONCURRENTLY` is designed to reduce DML blocking during index builds, yet:

- Cannot run inside an ordinary transaction block.
- Can take longer and requires multiple scan/wait phases.
- Detecting duplicates during a concurrent unique build still causes it to fail.
- On failure, can leave an **INVALID index** requiring cleanup.
- Is not a "zero-lock" or "zero-production-impact" operation.

**This example only describes the feature; do not run on production tables without a migration and monitoring plan.**

### 14.3. Unique Indexes Also Cause Contention Under Concurrent Writes

If two transactions attempt to insert the same `(tenant_id, lower(email))` into the live set concurrently, the unique index must arbitrate. One transaction may wait on the other; ultimately one can succeed while the other fails with `23505` or follows its `ON CONFLICT` branch.

Never rely on a single `SELECT NOT EXISTS` as durable duplicate protection. **Database constraints** are the critical layer protecting uniqueness under concurrent writes.

## 15. SQL Server: UNIQUE and Filtered Indexes

SQL Server provides **filtered indexes**, similar in purpose to PostgreSQL partial indexes, though with different predicate limits and expression rules.

### 15.1. Standard Unique Index

```sql
-- SQL Server, assuming dbo.contact_codes has a code column.
CREATE UNIQUE NONCLUSTERED INDEX ux_contact_codes_code
ON dbo.contact_codes (code);
```

On a single nullable column, SQL Server normally treats `NULL` as one value in a unique constraint, allowing only one `NULL`. If you want to allow multiple `NULL`s and only constrain known values:

```sql
CREATE UNIQUE NONCLUSTERED INDEX ux_contact_codes_not_null
ON dbo.contact_codes (code)
WHERE code IS NOT NULL;
```

Pick **one** index matching your policy; do not add both if the unfiltered unique index already blocks NULLs in a way you do not want.

### 15.2. Filtered Unique Index for Soft Delete

Suppose the table is:

```sql
-- SQL Server: equivalent schema example.
CREATE TABLE dbo.contacts (
    contact_id BIGINT IDENTITY(1,1) PRIMARY KEY,
    tenant_id INT NOT NULL,
    email NVARCHAR(255) NOT NULL,
    display_name NVARCHAR(200) NOT NULL,
    deleted_at DATETIME2 NULL
);
```

We want unique emails for non-deleted rows:

```sql
CREATE UNIQUE NONCLUSTERED INDEX ux_live_email_tenant
ON dbo.contacts (tenant_id, email)
WHERE deleted_at IS NULL;
```

This is a **unique filtered index**. It prevents duplicate `(tenant_id, email)` within `deleted_at IS NULL`.

**However, case comparison depends on collation.** If the `email` column uses a case-insensitive collation, calling `LOWER` may not be necessary. If it uses a case-sensitive collation and business rules require ignoring case, design an explicit normalized key.

### 15.3. Expression Indexes in SQL Server: Computed Columns

SQL Server does not use PostgreSQL syntax:

```sql
-- NOT SQL Server syntax:
CREATE INDEX ix_email ON dbo.contacts (LOWER(email));
```

A common approach is adding a **computed column**:

```sql
ALTER TABLE dbo.contacts
ADD email_key AS LOWER(email) PERSISTED;
```

then indexing that column:

```sql
CREATE UNIQUE NONCLUSTERED INDEX ux_live_email_key
ON dbo.contacts (tenant_id, email_key)
WHERE deleted_at IS NULL;
```

This step requires checking SQL Server's rules for **indexed computed columns**: determinism, precision, data types/collation, SET options, and permissions. `PERSISTED` is an option to store the computed value in the schema; not every expression is eligible for indexing merely by adding that keyword.

### 15.4. Filtered Index Predicates Have Restrictions

SQL Server filtered indexes fit relatively **simple** single-table predicates. Microsoft's documentation notes they do not support `LIKE` in the filter, cannot reference computed columns in the **filter definition**, and cannot apply filters directly to a `PRIMARY KEY/UNIQUE constraint`, though you can create an **index with the UNIQUE property** and `WHERE`.

Specifically: a computed column can be in the **key or INCLUDE**, while the filter should reference base columns supporting conditions like `deleted_at IS NULL`. Do not write:

```sql
-- Do not use expressions like this directly as keys in
-- SQL Server CREATE INDEX, or assume arbitrary filters.
CREATE UNIQUE INDEX ux_bad
ON dbo.contacts (LOWER(email))
WHERE LOWER(email) LIKE 'a%';
```

### 15.5. SQL Server Query Planner and Filtered Indexes

With:

```sql
SELECT contact_id, email
FROM dbo.contacts
WHERE tenant_id = 10
  AND deleted_at IS NULL;
```

a filtered index can help. However, SQL Server has specific nuances around parameterization, filtered statistics, and whether the index covers queried columns.

For instance, Microsoft documentation notes that in certain `IS NULL` query plans, a filtered index may not be used if the filtered column `deleted_at` is absent from key/INCLUDE when required. Never treat "matching predicate" as a guarantee the plan always picks the index.

For a specific query, inspect the **actual execution plan**, I/O/timing, and filtered index statistics.

## 16. MySQL 8.0.13+: Functional Key Parts

MySQL 8.0.13+ supports **functional key parts** in indexes. Unlike PostgreSQL, expressions require an extra pair of parentheses:

```sql
-- MySQL 8.0.13+, assuming contacts.email is a suitable VARCHAR.
CREATE INDEX ix_contacts_lower_email
ON contacts ((LOWER(email)));
```

Creating a unique functional index:

```sql
CREATE UNIQUE INDEX ux_contacts_lower_email
ON contacts ((LOWER(email)));
```

Meaning: prevents two rows from sharing the same `LOWER(email)` result table-wide, under the active collation/type/NULL semantics.

### 16.1. MySQL Functional Indexes Inherit Generated Column Constraints

MySQL implements functional key parts via **hidden virtual generated columns**, so:

- The expression must be wrapped in extra parentheses.
- Non-deterministic functions, session variables, subqueries, and parameters cannot be used arbitrarily.
- The expression and result type must meet index key limits.
- JSON expressions may require `CAST` to a bounded-length key type.
- Unique indexes can contain functional key parts, whereas primary keys cannot directly use functional key parts like a stored PK column.

### 16.2. MySQL Lacks General Filtered CREATE INDEX ... WHERE

Do not copy:

```sql
-- Not standard MySQL 8.0 filtered index syntax:
CREATE UNIQUE INDEX ux_live_email
ON contacts (tenant_id, (LOWER(email)))
WHERE deleted_at IS NULL;
```

MySQL does not support a `WHERE` clause after `CREATE INDEX` like PostgreSQL/SQLite/SQL Server filtered indexes. If you need uniqueness only for non-deleted rows, **emulate it with a generated column returning NULL for historical rows**.

### 16.3. Emulating via Generated Column + Unique Key

Suppose `contacts` has `tenant_id INT NOT NULL`, `email VARCHAR(255) NOT NULL`, and `deleted_at DATETIME NULL`:

```sql
-- MySQL: design adding a generated column.
ALTER TABLE contacts
ADD COLUMN live_email_key VARCHAR(255)
    GENERATED ALWAYS AS (
        CASE
            WHEN deleted_at IS NULL THEN LOWER(email)
            ELSE NULL
        END
    ) STORED,
ADD UNIQUE KEY ux_live_email_per_tenant
    (tenant_id, live_email_key);
```

What happens?

- Live rows: `live_email_key = LOWER(email)`, so each tenant allows only one copy of that key.
- Deleted rows: `live_email_key = NULL`, so multiple historical rows with the same email can coexist under MySQL's NULL uniqueness rules.
- When restoring a historical row via `UPDATE deleted_at = NULL`, the generated column changes from `NULL` to the lower-cased email; the unique key blocks it if a live duplicate exists.

This emulates **conditional uniqueness**, and is not identical to a partial index in size or read optimization: the unique index on `(tenant_id, live_email_key)` still stores entries containing `NULL` per MySQL mechanics. Never claim it indexes only the live set like PostgreSQL.

**Requirements:** the generated column's type/length/collation must match the expression, the server version must support it, and existing data must be clean. With case-insensitive collations, `LOWER` may be redundant for comparisons, though you still need a consistent policy.

### 16.4. Prefix Indexes Do Not Enforce Whole-String Uniqueness

MySQL supports indexing by string **prefix** in certain cases:

```sql
CREATE INDEX ix_email_prefix
ON contacts (email(20));
```

If declared UNIQUE, uniqueness checks only **the indexed prefix**, which can falsely reject two distinct emails sharing the first 20 characters. Never use a unique prefix index as a substitute for full-email uniqueness unless business rules explicitly compare by prefix.

### 16.5. MySQL Collation and Functional Expressions

A MySQL `VARCHAR` column can use a case-insensitive/accent-insensitive collation. Then a regular unique index on the column itself can block case variants under that collation without `LOWER`.

Still, **do not equate "case-insensitive" with "business-identical email"**; Vietnamese diacritics, Unicode normalization, whitespace, or email provider rules can be subtler. Pick collations/normalization deliberately and test against real application data.

## 17. MariaDB: Indexed Generated Columns Instead of Direct Functional Key Parts

MariaDB has **generated columns** in `VIRTUAL` and `PERSISTENT`/`STORED` forms. Across many MariaDB versions, the documented approach for indexing expressions is to **define a generated column and index that column**; do not assume MySQL 8.0.13+'s `((LOWER(email)))` functional key part syntax works verbatim.

MariaDB example:

```sql
-- MariaDB: assuming contacts has matching structure.
ALTER TABLE contacts
ADD COLUMN email_key VARCHAR(255)
    GENERATED ALWAYS AS (LOWER(email)) PERSISTENT,
ADD INDEX ix_contacts_email_key (email_key);
```

For soft-delete conditional uniqueness:

```sql
ALTER TABLE contacts
ADD COLUMN live_email_key VARCHAR(255)
    GENERATED ALWAYS AS (
        CASE
            WHEN deleted_at IS NULL THEN LOWER(email)
            ELSE NULL
        END
    ) PERSISTENT,
ADD UNIQUE KEY ux_live_email_tenant
    (tenant_id, live_email_key);
```

These are **alternative designs for matching schemas**. If a table already has `email_key` or `live_email_key`, write proper migrations; do not run sequentially and create duplicate columns.

### 17.1. Why Must Generated Column Definitions Be Stable?

MariaDB enforces **determinism** and `sql_mode` consistency rules when indexing generated columns. A key expression whose behavior shifts with session settings can corrupt indexes or be rejected depending on version.

MariaDB 11.8+ improves optimizer matching of expressions against indexed generated columns; on older versions, writing queries that **reference the generated column directly** makes index usage much more predictable.

Example:

```sql
SELECT contact_id, email
FROM contacts
WHERE tenant_id = 10
  AND live_email_key = 'an@example.test';
```

Do not assume that because PostgreSQL matches `lower(email)` indexes, all MariaDB versions automatically map `WHERE LOWER(email)=...` onto generated-column indexes.

### 17.2. MariaDB Lacks General PostgreSQL-Style Partial-Index WHERE

The syntax:

```sql
CREATE INDEX ... ON contacts (...) WHERE deleted_at IS NULL;
```

cannot be assumed to work in MariaDB. Use generated columns + unique indexes when you need **conditional uniqueness**, and regular indexes or suitable partitioning if your main goal is **accelerating subset queries**.

## 18. Oracle: Function-Based Indexes and Conditional Uniqueness via CASE

Oracle Database supports **function-based indexes**:

```sql
-- Oracle: assuming CONTACTS has an EMAIL column.
CREATE INDEX ix_contacts_lower_email
ON contacts (LOWER(email));
```

A function-based unique index can also constrain transformed values:

```sql
CREATE UNIQUE INDEX ux_contacts_lower_email
ON contacts (LOWER(email));
```

For uniqueness **only when not deleted**, Oracle does not support general `CREATE INDEX ... WHERE deleted_at IS NULL` in PostgreSQL syntax. A longstanding technique is creating a **unique function-based index on a `CASE` expression**.

### 18.1. CASE Generates Keys Only for Live Rows

```sql
-- Oracle: assuming TENANT_ID, EMAIL NOT NULL,
-- DELETED_AT nullable.
CREATE UNIQUE INDEX ux_live_email_tenant
ON contacts (
    CASE WHEN deleted_at IS NULL THEN tenant_id ELSE NULL END,
    CASE WHEN deleted_at IS NULL THEN LOWER(email) ELSE NULL END
);
```

For live rows:

```text
(tenant_id, LOWER(email))
```

For soft-deleted rows:

```text
(NULL, NULL)
```

Oracle B-trees do not store entries when **all key expressions are NULL**. Historical rows occupy no index entries; uniqueness is enforced on live rows with non-NULL keys. Thus `CASE` expressions can act as **conditional uniqueness**, without partial-index `WHERE` syntax.

### 18.2. Why Apply CASE to tenant_id Too?

If you only wrote:

```sql
-- Not the desired pattern for all Oracle cases:
CREATE UNIQUE INDEX ux_bad
ON contacts (
    tenant_id,
    CASE WHEN deleted_at IS NULL THEN LOWER(email) END
);
```

deleted rows still have a non-NULL `tenant_id`, so the composite key is not all-NULL. Depending on Oracle NULL semantics for composite unique keys, this may **fail to allow duplicate historical rows as intended**.

To clearly express "deleted rows sit outside the constraint", make **all key expressions return NULL** for deleted rows.

### 18.3. Oracle Partition Partial Indexes Are Not Arbitrary WHERE Clauses

Oracle has **partial indexes for partitioned tables** in specific contexts. Do not confuse that concept with flexible `CREATE INDEX ... WHERE predicate` in PostgreSQL/SQLite. Row-state conditional uniqueness can be implemented via function-based `CASE` as shown above.

### 18.4. Query Plans and Function-Based Index Statistics

Oracle has its own optimizer and statistics/analysis requirements for function-based indexes. Do not assume every `WHERE LOWER(email) = ...` query automatically picks the index. Inspect execution plans, selectivity, function determinism, NLS/collation settings, and privileges on called functions.

If using custom application functions in an index, guarantee true determinism; modifying the function or its semantics can cause the index to diverge from row keys.

## 19. SQLite: Expression Indexes and Partial Indexes

SQLite provides two very handy features:

- **Partial indexes** since version **3.8.0**.
- **Indexes on expressions** since version **3.9.0**.

So on a sufficiently recent SQLite, you can write syntax close to PostgreSQL:

```sql
-- SQLite 3.9.0+ (for both partial and expression indexes).
CREATE UNIQUE INDEX ux_live_email_tenant
ON contacts (tenant_id, lower(email))
WHERE deleted_at IS NULL;
```

Uniqueness applies only within `deleted_at IS NULL`, over the key pair `tenant_id` and `lower(email)`.

### 19.1. SQLite Requires Deterministic Expressions

SQLite forbids non-deterministic functions or expressions depending on external data in expression indexes or partial index predicates. Restricted constructs include subqueries, bind parameters, and non-deterministic functions.

In SQLite, an application registering a user-defined function as deterministic must ensure it is **truly deterministic**, or the index can become inconsistent with table data.

### 19.2. The SQLite Optimizer Does Not Rewrite Every Algebraic Expression

SQLite notes that its planner typically requires **the query expression to structurally match the index expression** to use an expression index.

Example:

```sql
CREATE TABLE demo_numbers (
    x INTEGER NOT NULL,
    y INTEGER NOT NULL
);

CREATE INDEX ix_demo_sum ON demo_numbers (x + y);
```

Query:

```sql
SELECT * FROM demo_numbers
WHERE x + y = 100;
```

can use `ix_demo_sum`. However:

```sql
SELECT * FROM demo_numbers
WHERE y + x = 100;
```

even though `x+y` and `y+x` are mathematically equal for integers, SQLite does not automatically treat them as **the same index expression** for optimization. A query planner is not a general algebraic theorem prover.

### 19.3. Partial-Index Implication in SQLite Has Recognition Limits

Example:

```sql
CREATE INDEX ix_demo_active
ON contacts (tenant_id, email)
WHERE deleted_at IS NULL;
```

A query with `WHERE deleted_at IS NULL` can use the index. If the query leaves `deleted_at` unconstrained, the partial index cannot cover it. SQLite uses specific predicate implication rules and may not recognize differently phrased equivalent conditions.

### 19.4. SQLite LOWER and NOCASE Have Unicode Caveats

SQLite's built-in `LOWER` and `NOCASE` mainly handle ASCII by default, unless extended with features/collations like ICU. Do not assume `lower(email)` in SQLite produces identical Unicode behavior to PostgreSQL, Oracle, or MySQL across all languages.

If your system has strict Unicode case-folding requirements, pick normalization and collations with a **versioned contract** and test against real data.

### 19.5. Checking with EXPLAIN QUERY PLAN

```sql
EXPLAIN QUERY PLAN
SELECT contact_id, email
FROM contacts
WHERE tenant_id = 10
  AND deleted_at IS NULL
  AND lower(email) = 'an@example.test';
```

SQLite may show `SEARCH ... USING INDEX` when picking the index. Do not force a specific EXPLAIN output on tiny tables; SQLite also uses statistics and plans that evolve across versions.

## 20. Quick Dialect Comparison Table

| DBMS | Unique Index | Expression / Functional Index | Partial / Filtered via `WHERE` | Implementing Unique Live Email |
|---|---|---|---|---|
| **PostgreSQL** | Yes; UNIQUE constraint auto-generates index | Yes, `lower(email)`, expression B-tree | Yes, `CREATE INDEX ... WHERE ...` | `UNIQUE (tenant_id, lower(email)) WHERE deleted_at IS NULL` |
| **SQL Server** | Yes; NULL semantics differ from PG | Usually **indexed computed column** | Yes, **filtered index** | Computed `email_key` + `UNIQUE INDEX ... WHERE deleted_at IS NULL` |
| **MySQL 8.0.13+** | Yes | Has **functional key parts** `((expr))` | No general filtered WHERE form | Generated `live_email_key` returning NULL when deleted + UNIQUE |
| **MariaDB** | Yes | Uses **indexed generated column** by version | No general filtered WHERE form | Generated `live_email_key` + UNIQUE |
| **Oracle** | Yes | Has **function-based index** | No arbitrary PG-style WHERE; partition partial is separate | Unique function-based index with `CASE` returning all-NULL when deleted |
| **SQLite 3.9.0+** | Yes | Has expression index | Has partial index since 3.8.0 | `UNIQUE (tenant_id, lower(email)) WHERE deleted_at IS NULL` |

This table summarizes **core capabilities**, not every storage engine, table type, or version caveat. For example, MariaDB branches and MySQL storage engines/collations vary; verify exact syntax, privileges, and server versions before deploying migrations to production.

## 21. Designing Case-Insensitive Uniqueness: Collation or LOWER?

Using `lower(email)` is easy to teach, yet not always the optimal way to define "the same email" in international applications.

### 21.1. Approach A: Uniqueness via Collation

In **case-insensitive** DBMSs/collations, a regular unique index on `email` can already treat `'An@Example.test'` and `'an@example.test'` as duplicates depending on collation.

For example, in SQL Server, collation names containing `_CI` usually indicate case-insensitivity, though accent/width/kana sensitivity and Unicode rules also apply. MySQL similarly has `_ci` and `_ai_ci` collations governing comparisons.

Pros: may require no extra columns or expressions. Cons: semantics depend on DB settings and collation upgrades, and rule tables vary across systems.

### 21.2. Approach B: Expression Index on LOWER

In PostgreSQL:

```sql
CREATE UNIQUE INDEX ux_demo_lower_email
ON some_contacts (lower(email));
```

Pros: the rule is explicit in the index definition. However, `lower` still depends on locale/collation and does not solve all email normalization issues by itself.

### 21.3. Approach C: Store email_normalized Generated by App/DB

```sql
-- Conceptual model:
email_original   = 'An@Example.test'
email_normalized = 'an@example.test'
```

The original input is preserved for display, while the normalized column serves searches and uniqueness under a well-defined policy.

You must keep both columns synchronized (via generated column, trigger, or controlled application logic), version the normalization algorithm, and manage backfills whenever policies change.

### 21.4. Emails Have Rules Beyond SQL

DNS domains are case-insensitive, while the local-part specification is subtler and many providers have custom dot-ignoring or `+tag` rules. Never strip dots or `+tag` suffixes from arbitrary emails without an explicit business contract.

This lesson uses `lower(email)` as an **expression index** example, not as a complete email normalization library for every system.

## 22. Partial Unique Indexes and Soft Delete: Data Races

A race condition scenario:

```text
Transaction A: checks no live email exists for tenant 10
Transaction B: checks no live email exists for tenant 10
Transaction A: INSERTs new email
Transaction B: INSERTs same email
```

With only `SELECT NOT EXISTS`, both transactions can observe "not found" depending on timing and isolation. The unique index is the arbiter that prevents two live rows from sharing the same key.

### 22.1. Upsert and Partial Conflict Targets

PostgreSQL can use:

```sql
INSERT INTO demo_contacts AS c
    (tenant_id, email, display_name, contact_status)
VALUES
    (10, 'an@example.test', 'Updated An', 'ACTIVE')
ON CONFLICT (tenant_id, lower(email))
    WHERE deleted_at IS NULL
DO UPDATE SET display_name = EXCLUDED.display_name
RETURNING contact_id, tenant_id, email, display_name;
```

If a live row with that key exists, it updates that row's display name as declared. Still, if you wanted a **brand-new record** rather than overwriting an old profile, `DO UPDATE` may violate business intent; decide the policy beforehand.

### 22.2. Handling Duplicates Within a Single Multi-Row Upsert

```sql
-- PostgreSQL: TEST SEPARATELY; may raise cardinality error.
INSERT INTO demo_contacts AS c
    (tenant_id, email, display_name, contact_status)
VALUES
    (10, 'new@example.test', 'New A', 'ACTIVE'),
    (10, 'NEW@example.test', 'New B', 'ACTIVE')
ON CONFLICT (tenant_id, lower(email))
    WHERE deleted_at IS NULL
DO UPDATE SET display_name = EXCLUDED.display_name;
```

Two rows in the same statement share the same normalized key, which could force `ON CONFLICT DO UPDATE` to modify the same target row twice; PostgreSQL raises a **cardinality violation** rather than silently letting "the last row win".

You must **deduplicate** the input source by `(tenant_id, lower(email))` and versioning rules before upserting.

### 22.3. Soft Delete Does Not Erase Data Everywhere

A row with `deleted_at` set still occupies space in historical tables and remains visible to authorized audit/backup queries. A partial index only **frees the live-set unique key**; it does not implement personal data erasure or retention compliance.

Never treat soft delete + partial unique indexes as fulfilling legal data-deletion mandates; implement dedicated retention/purging workflows.

## 23. Which Indexes Help ORDER BY, LIMIT, and Multi-Condition Queries?

Beyond uniqueness, index structure also dictates filtering and sorting support.

Suppose a common query is:

```sql
SELECT contact_id, email, created_at
FROM demo_contacts
WHERE tenant_id = 10
  AND deleted_at IS NULL
ORDER BY created_at DESC, contact_id DESC
LIMIT 20;
```

The unique partial index `(tenant_id, lower(email)) WHERE deleted_at IS NULL` mainly helps email lookups, **and does not naturally optimize `created_at` ordering**.

You can consider **another index** tailored for top-N queries:

```sql
CREATE INDEX ix_demo_live_recent_per_tenant
ON demo_contacts (tenant_id, created_at DESC, contact_id DESC)
WHERE deleted_at IS NULL;
```

Components:

- `tenant_id` first, matching the tenant filter.
- `created_at DESC, contact_id DESC` supports recent-first order with a tie-breaker key.
- `WHERE deleted_at IS NULL` shrinks the index to non-deleted rows.

**There is no "one index solves every query" formula.** The email unique index and the recent-by-tenant index serve two distinct workloads; adding indexes increases DML overhead, so justify each with real query volume.

### 23.1. Column Position in Composite Indexes

With:

```sql
WHERE tenant_id = 10
  AND lower(email) = 'an@example.test'
```

an index `(tenant_id, lower(email))` fits well. If most queries filter solely by `lower(email)` without tenant, this index is not necessarily optimal. Column order, selectivity, and each optimizer's scan strategies all matter.

Never strip tenant from an index solely to speed up one query if tenant-scoped uniqueness is a core business rule. Separate the **constraint index** from **a read-workload index** when needed.

### 23.2. Expression Indexes and ORDER BY

An index on `lower(email)` can assist some `ORDER BY lower(email)` queries when sort order and collation align. However, if users want `ORDER BY email` under case-sensitive ordering, the sort keys are no longer equivalent.

Rely on index-backed ORDER BY only after EXPLAIN confirms a suitable plan.

## 24. Indexes on Non-Static State: Never Use Dynamic Time in Predicates

A tempting idea is:

```sql
-- Invalid / unsafe as an immutable predicate:
CREATE INDEX ix_current_orders
ON orders (customer_id)
WHERE created_at >= CURRENT_DATE - INTERVAL '30 days';
```

Yet after 30 days, a row shifts from "recent" to "old" without any UPDATE occurring. Conditional indexes must rely on permitted expressions that are **immutable relative to row data**.

Better approach:

```sql
CREATE INDEX ix_orders_created_at
ON orders (created_at);
```

then query with the dynamic time cutoff:

```sql
SELECT *
FROM orders
WHERE created_at >= CURRENT_DATE - INTERVAL '30 days';
```

If historical data grows huge, consider date/month partitioning and retention policies; never attempt dynamic clock-based unique partial indexes.

## 25. Partial Indexes When Predicates Involve NULL or Uncovered Values

Suppose you have an index:

```sql
CREATE INDEX ix_pending
ON tickets (tenant_id)
WHERE status = 'PENDING';
```

Rows with `status NULL` or `status = 'DONE'` are excluded from the index.

If the query writes:

```sql
WHERE status <> 'DONE'
```

under three-valued SQL logic, `NULL <> 'DONE'` evaluates to `UNKNOWN`, so `NULL` rows are excluded. Still, `status <> 'DONE'` can match both `PENDING` and `CANCELLED`, so a partial index containing only `PENDING` is insufficient.

If business logic means "not DONE including NULL", write it explicitly:

```sql
WHERE status <> 'DONE' OR status IS NULL
```

and consider an index covering **that exact subset**. Naming an index `ix_pending` does not teach the DBMS your application's definition of "unfinished".

### 25.1. Using CASE in Indexes for Conditional Constraints

MySQL/MariaDB/Oracle often use `CASE` in generated/function-based indexes to produce conditional key values. When `CASE` returns `NULL` for excluded rows, correctness depends on each DBMS's **unique-index NULL semantics**.

For example, Oracle generally requires all expression keys to be NULL for excluded rows; MySQL uses composite unique keys with a nullable generated key allowing multiple NULLs. Never assume the same `CASE` pattern yields identical guarantees in SQL Server.

## 26. Write Costs and Index Maintenance

Having 10 indexes on a table does not make queries 10x faster. Every write operation may have to update multiple index structures.

| Operation | Commonly Affected Costs |
|---|---|
| `INSERT` | Evaluates index expressions, checks uniqueness, inserts index entries |
| `UPDATE` changing key/predicate columns | Deletes/replaces old entries, inserts new entries, recomputes expressions |
| `UPDATE` not changing indexed columns | May still incur MVCC/index overhead depending on DBMS and update path |
| `DELETE` | Writes/marks/removes index entries per storage engine mechanics |
| `CREATE UNIQUE INDEX` | Scans data, builds structure, detects duplicates |
| `REINDEX/REBUILD` | I/O, CPU, lock, and WAL/log overhead depending on DBMS |
| `ANALYZE/UPDATE STATISTICS` | Updates optimizer metrics |

### 26.1. Unique Indexes Consume CPU/Locks Even When SELECT Skips Them

A unique index on `(tenant_id, lower(email))` must be maintained on writes to prevent duplicates. Even if no read query currently uses it, **the uniqueness constraint retains real value**.

Conversely, a regular index created solely to accelerate reads may no longer be worth keeping if the workload changes.

### 26.2. Duplicate Indexes

If a table already has:

```sql
UNIQUE (email)
```

and the DBMS already created a supporting index, adding:

```sql
CREATE INDEX ix_email_again ON contacts(email);
```

usually creates a nearly duplicate structure. Before adding an index, check existing schema/indexes and verify what queries actually need.

### 26.3. Low Selectivity Does Not Automatically Mean Useless

An index on a `status` column with only three values may perform poorly for queries returning most of the table. Yet a **partial index** holding only the 1% of rows that are `PENDING` can be very effective when the app focuses on that subset.

What matters is **the fraction of rows in the filtered subset, query shape, and table size**, not just a column's distinct value count.

## 27. Safe Migrations When Adding Unique Expression/Partial Indexes

Adding a unique index to a production table changes **data validity rules**, not just query speed.

A safe workflow typically includes:

1. **Define the business rule**: table-wide or per-tenant, raw email or normalized email, excluding soft-deleted rows?
2. **Audit existing data** using the exact expression and predicate.
3. **Resolve duplicates** via an auditable policy; never blindly delete one record without checking foreign keys and history.
4. **Verify NULL/collation/normalization** behavior on the target DBMS.
5. **Estimate index size, build duration, locks, and log generation**.
6. **Choose online/concurrent build options** if supported and required by the workload.
7. **Update application code to handle unique errors**, `ON CONFLICT`, or appropriate upsert logic.
8. **Monitor query plans and write overhead** after deployment.
9. **Prepare a schema/migration rollback plan** per DBMS; DDL rollback behavior differs across PostgreSQL/MySQL/Oracle/SQL Server.
10. **Maintain consistent rules when restoring rows** from soft delete.

### 27.1. SQL to Find Duplicates Matching the Exact Index

PostgreSQL:

```sql
SELECT tenant_id, lower(email) AS email_key,
       COUNT(*) AS n
FROM demo_contacts
WHERE deleted_at IS NULL
GROUP BY tenant_id, lower(email)
HAVING COUNT(*) > 1;
```

This audits the exact rule. Changing collation or expression can change which rows collide; always use **the exact normalization intended for the index**.

### 27.2. Migrations and Collation Versions

When a DBMS upgrades Unicode/collation libraries or an app changes its normalization algorithm, two strings that previously differed can become equal or vice versa. Unique expression indexes may require **rebuilding/reindexing** and resolving newly exposed duplicates per DBMS upgrade guides after collation changes.

Do not assume `lower(email)` is permanently immutable in meaning if underlying collation/locale definitions change externally.

## 28. Practice Exercises with Answers

The exercises below use **PostgreSQL** unless labeled for another system. Index-creation or data-deletion exercises are **independent scenarios**, not meant to be run sequentially if reusing the same names/indexes from earlier exercises.

### Exercise 1. Simple Uniqueness

**Task:** on `products(sku, product_name)`, ensure no two rows share the same SKU.

**Answer:**

```sql
CREATE UNIQUE INDEX ux_products_sku
ON products (sku);
```

If `products.sku` already has duplicates, index creation fails. To express the rule at schema level, a suitable `UNIQUE(sku)` constraint can be used.

### Exercise 2. Tenant-Scoped Uniqueness

**Task:** the same SKU is allowed across two different tenants, but must not repeat within one tenant.

**Answer:**

```sql
CREATE UNIQUE INDEX ux_tenant_sku
ON products (tenant_id, sku);
```

This is a **composite unique key**. Ensure `tenant_id` and `sku` have `NOT NULL` constraints if identity requires them.

### Exercise 3. How Many NULLs Does PostgreSQL Allow?

**Scenario:** nullable column `external_id TEXT UNIQUE`.

**Answer:** by default PostgreSQL allows **multiple rows with external_id NULL**. To treat multiple NULLs as duplicates, PostgreSQL 15+ provides `UNIQUE NULLS NOT DISTINCT`.

### Exercise 4. Distinguishing SQL Server NULL Behavior

**Question:** why might `UNIQUE(email)` on a nullable column in SQL Server reject two NULL emails, while PostgreSQL allows them?

**Answer:** DBMSs have **different NULL semantics** for unique constraints. In SQL Server, a single-column unique key normally permits only one NULL; use `CREATE UNIQUE INDEX ... WHERE email IS NOT NULL` if you only want to constrain known values.

### Exercise 5. Expression Index on Email

**Task:** PostgreSQL frequently queries `WHERE lower(email) = ?`; propose an index.

**Answer:**

```sql
CREATE INDEX ix_contacts_lower_email
ON contacts (lower(email));
```

The index can assist the query, though the optimizer may still pick a scan if statistics/costs favor it.

### Exercise 6. Case-Insensitive Uniqueness

**Task:** emails must not repeat by `lower(email)` across the entire PostgreSQL table.

**Answer:**

```sql
CREATE UNIQUE INDEX ux_contacts_email_ci
ON contacts (lower(email));
```

This is a table-wide uniqueness rule; if tenants are independent, include `tenant_id` in the key.

### Exercise 7. Uniqueness Only for Non-Deleted Rows

**Task:** each tenant may have only one live email by `lower(email)`.

**Answer:**

```sql
CREATE UNIQUE INDEX ux_contacts_live_email
ON contacts (tenant_id, lower(email))
WHERE deleted_at IS NULL;
```

Deleted rows are excluded from this index. Inserting a live row with the same tenant and lower-cased email will violate it.

### Exercise 8. Predicting Soft-Delete Restoration Behavior

**Scenario:** tenant 10 has a live row `An@Example.test`. A deleted row in the same tenant with email `an@example.test` gets `UPDATE deleted_at = NULL`.

**Answer:** the historical row enters the `deleted_at IS NULL` set and creates a duplicate key pair. The unique partial expression index rejects the update unless another change resolves the conflict.

### Exercise 9. Why Not Create a Unique Partial Constraint with ALTER TABLE?

**Task:** write `ALTER TABLE contacts ADD CONSTRAINT ... UNIQUE (...) WHERE deleted_at IS NULL`.

**Answer:** PostgreSQL has no **UNIQUE constraint with a WHERE predicate** like this. Use **`CREATE UNIQUE INDEX ... WHERE ...`** to enforce conditional uniqueness.

### Exercise 10. ON CONFLICT for a Partial Unique Index

**Task:** in PostgreSQL, upsert a live email per tenant with expression index `(tenant_id, lower(email)) WHERE deleted_at IS NULL`.

**Answer:**

```sql
INSERT INTO contacts AS c
    (tenant_id, email, display_name, deleted_at)
VALUES
    (10, 'an@example.test', 'Updated An', NULL)
ON CONFLICT (tenant_id, lower(email))
    WHERE deleted_at IS NULL
DO UPDATE SET display_name = EXCLUDED.display_name;
```

Do not use `ON CONFLICT ON CONSTRAINT index_name` with a partial unique index that is not a constraint.

### Exercise 11. Can a Partial Index Serve a Query Missing Its Predicate?

Index:

```sql
CREATE INDEX ix_live_tenant
ON contacts (tenant_id)
WHERE deleted_at IS NULL;
```

Query:

```sql
SELECT * FROM contacts WHERE tenant_id = 10;
```

**Answer:** this index cannot cover the entire result set because the query also requires soft-deleted rows, which are absent from the partial index. The optimizer may pick another index or scan.

### Exercise 12. Reading the Plan

**Task:** in PostgreSQL, check whether the active-email-per-tenant query uses an index.

**Answer:**

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT contact_id
FROM contacts
WHERE tenant_id = 10
  AND deleted_at IS NULL
  AND lower(email) = 'an@example.test';
```

This is a `SELECT`, so it does not modify data; exact plan output depends on table size, statistics, and PostgreSQL version.

### Exercise 13. SQL Server Filtered Index

**Task:** in SQL Server, ensure `external_id` is unique whenever non-NULL.

**Answer:**

```sql
CREATE UNIQUE NONCLUSTERED INDEX ux_external_id
ON dbo.contacts (external_id)
WHERE external_id IS NOT NULL;
```

Here, the filtered index predicate excludes rows lacking `external_id` from the uniqueness set.

### Exercise 14. SQL Server Expression Index

**Task:** SQL Server needs an index on lower-cased email where the column uses a case-sensitive collation.

**Illustrative Answer:**

```sql
ALTER TABLE dbo.contacts
ADD email_key AS LOWER(email) PERSISTED;

CREATE INDEX ix_contacts_email_key
ON dbo.contacts (email_key);
```

Verify deterministic/precise rules, types/collation, SET options, and whether queries reference the matching expression/column.

### Exercise 15. MySQL Functional Key Parts

**Task:** in MySQL 8.0.13+, create an index on `LOWER(email)`.

**Answer:**

```sql
CREATE INDEX ix_contacts_lower
ON contacts ((LOWER(email)));
```

MySQL requires extra parentheses around the functional expression; do not apply verbatim to older MariaDB versions.

### Exercise 16. MySQL/MariaDB Without CREATE INDEX WHERE

**Task:** emulate uniqueness only for non-deleted rows.

**Answer:** create a **generated column**:

```sql
-- MySQL: contacts table has tenant_id, email, deleted_at.
ALTER TABLE contacts
ADD COLUMN live_email_key VARCHAR(255)
GENERATED ALWAYS AS (
    CASE
        WHEN deleted_at IS NULL THEN LOWER(email)
        ELSE NULL
    END
) STORED,
ADD UNIQUE KEY ux_live_email (tenant_id, live_email_key);
```

In MariaDB, use the generated column syntax supported by your version, such as `PERSISTENT`. This leverages unique-key `NULL` rules so deleted rows do not claim live unique keys; it emulates uniqueness rather than acting as a PostgreSQL-equivalent physical partial index.

### Exercise 17. Oracle Conditional Uniqueness via CASE

**Task:** in Oracle, enforce unique live email per tenant without requiring deleted rows to be unique.

**Answer:**

```sql
CREATE UNIQUE INDEX ux_oracle_live_email
ON contacts (
    CASE WHEN deleted_at IS NULL THEN tenant_id ELSE NULL END,
    CASE WHEN deleted_at IS NULL THEN LOWER(email) ELSE NULL END
);
```

Deleted rows yield all-NULL index keys and thus occupy no entry in the Oracle B-tree. Live rows produce real keys and undergo uniqueness checks.

### Exercise 18. SQLite Expression and Partial Index

**Task:** in SQLite 3.9.0+, enforce one live lower-cased email per tenant.

**Answer:**

```sql
CREATE UNIQUE INDEX ux_sqlite_live_email
ON contacts (tenant_id, lower(email))
WHERE deleted_at IS NULL;
```

Note that SQLite's built-in `lower()` mainly handles ASCII; for complex Unicode, design appropriate normalization/collation.

### Exercise 19. Why Not Use NOW() in a Partial Index?

**Scenario:** wanting an index `WHERE expires_at < CURRENT_TIMESTAMP`.

**Answer:** the predicate depends on current time, so a row's eligibility could change without an UPDATE; PostgreSQL forbids non-immutable functions in index predicates. Instead, index `expires_at` and compare against current time at query execution.

### Exercise 20. Top-N Query Per Tenant

**Task:** fetch the 20 newest live contacts ordered by `created_at DESC, contact_id DESC` per tenant; propose a PostgreSQL index.

**Answer:**

```sql
CREATE INDEX ix_live_recent
ON contacts (tenant_id, created_at DESC, contact_id DESC)
WHERE deleted_at IS NULL;
```

This index serves time-based top-N workloads; it has a **different purpose** from the `lower(email)` unique index.

### Exercise 21. Duplicates Within One ON CONFLICT DO UPDATE

**Scenario:** a single PostgreSQL `INSERT` contains two rows for tenant 10, emails `An@...` and `an@...`, both live and sharing the same `lower(email)` key.

**Answer:** PostgreSQL can raise a **cardinality violation** when `DO UPDATE` attempts to modify the same target row twice. Deduplicate source rows by the normalized key prior to upserting.

### Exercise 22. Choosing an Index by Requirements

**Scenario:** the app frequently searches `PENDING` tickets by tenant, while 98% of tickets are `DONE`; status does not need to be unique.

**PostgreSQL Answer:**

```sql
CREATE INDEX ix_pending_tickets
ON tickets (tenant_id, created_at)
WHERE status = 'PENDING';
```

This is a **non-unique** partial index focusing queries on the small active subset. Verify with `EXPLAIN` and real statistics; never mark it `UNIQUE` if business rules permit multiple pending tickets per tenant.

## 29. Official Documentation for Version Verification

Syntax and technical limits in each DBMS should be checked against the exact version in production:

- **PostgreSQL — Unique Indexes:** https://www.postgresql.org/docs/current/indexes-unique.html
- **PostgreSQL — Indexes on Expressions:** https://www.postgresql.org/docs/current/indexes-expressional.html
- **PostgreSQL — Partial Indexes:** https://www.postgresql.org/docs/current/indexes-partial.html
- **PostgreSQL — CREATE INDEX:** https://www.postgresql.org/docs/current/sql-createindex.html
- **SQL Server — Create Filtered Indexes:** https://learn.microsoft.com/en-us/sql/relational-databases/indexes/create-filtered-indexes
- **SQL Server — CREATE INDEX (Transact-SQL):** https://learn.microsoft.com/en-us/sql/t-sql/statements/create-index-transact-sql
- **MySQL — CREATE INDEX and functional key parts:** https://dev.mysql.com/doc/refman/8.4/en/create-index.html
- **MariaDB — Generated Columns:** https://mariadb.com/docs/server/reference/sql-statements/data-definition/create/generated-columns
- **Oracle — CREATE INDEX / function-based indexes:** https://docs.oracle.com/en/database/oracle/oracle-database/19/sqlrf/CREATE-INDEX.html
- **SQLite — Indexes on Expressions:** https://www.sqlite.org/expridx.html
- **SQLite — Partial Indexes:** https://www.sqlite.org/partialindex.html

Certain features appeared at specific versions: PostgreSQL **15+** added `NULLS NOT DISTINCT`; MySQL **8.0.13+** added functional key parts; SQLite added partial indexes in **3.8.0** and expression indexes in **3.9.0**. Verify server version, storage engine, collation, index privileges, and client driver support before applying syntax in production.

## Conclusion

**Unique indexes, expression indexes, and partial/filtered indexes solve distinct problems yet combine cleanly.** A unique index **prevents duplicate keys**, an expression index **defines keys via an expression** such as `lower(email)`, and a partial/filtered index **covers only rows matching a predicate**. In a multi-tenant application with soft delete, `UNIQUE (tenant_id, lower(email)) WHERE deleted_at IS NULL` in PostgreSQL/SQLite is a classic example combining all three capabilities.

Key points to remember:

1. **Business correctness first, speed second:** establish keys, tenant scoping, soft-delete rules, NULL semantics, and normalization before choosing syntax.
2. **Unique enforcement differs from query plans:** the index protects data integrity even when SELECT does not use it, while the optimizer may pick a scan if the index is not economical.
3. **Predicates must match queries:** a partial index is only eligible when the optimizer knows query conditions imply the indexed subset; parameterization and expression mismatches affect eligibility.
4. **Never copy-paste syntax across DBMSs:** PostgreSQL/SQLite have partial indexes; SQL Server uses filtered indexes and computed columns; MySQL/MariaDB use generated columns for conditional uniqueness; Oracle uses function-based `CASE`.
5. **Do not assume identical NULL handling across systems:** PostgreSQL allows multiple NULLs by default, PostgreSQL 15+ adds `NULLS NOT DISTINCT`, SQL Server single-column unique keys normally permit one NULL, and MySQL/SQLite have their own rules.
6. **Measure and maintain:** adding indexes increases storage and write overhead. Use `EXPLAIN`/execution plans, statistics, and real workloads to pick sensible index counts and keys.
7. **Deploy safely:** check for existing duplicates, handle concurrent writes, plan locking/migrations, verify index builds, and prepare rollback paths.

A good schema is not the one with the most indexes, but the one using **the right index types for the right data constraints and query patterns**, with consistent semantics on the DBMS actually running in production.
