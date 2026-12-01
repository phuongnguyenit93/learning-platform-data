# Access Permissions Through Views and Execution Context

In **Database SQL**, a `VIEW` is not just a way to name a long `SELECT` statement. In many database management systems (DBMSs), a view is also an **independently grantable access point**: an application or user can be allowed to read the view's output without necessarily having permission to read the underlying base tables. However, the question "who has permission to do what?" does not end at `GRANT SELECT ON view`. Effective access depends on the **execution context**, object owner, *definer/invoker* mechanics, schema privileges, row-level security policies, called functions, and each DBMS's specific rules.

This lesson belongs to the **Views and Intermediate Tables** chapter and focuses on **access permissions through views and execution context**: understanding the authorization model, writing test scenarios in PostgreSQL, spotting pitfalls when moving across MySQL/MariaDB, SQL Server, Oracle, and SQLite, and distinguishing ordinary views from temporary tables and materialized views.

> **Scope note:** Examples creating roles, schemas, tables, views, and grants should only run in a **learning database you control**. Never use high-privilege admin accounts for real application connections, and never revoke privileges on production tables without checking dependencies first.

## 1. Why Control Access Through a View?

Suppose an `orders` table contains:

| order_id | region | customer_name | customer_email | amount | status |
| ---: | --- | --- | --- | ---: | --- |
| 1 | Bắc | An | an@example.invalid | 120.00 | PAID |
| 2 | Bắc | Bình | binh@example.invalid | 80.00 | PAID |
| 3 | Bắc | Chi | chi@example.invalid | 60.00 | CANCELLED |
| 4 | Nam | Dũng | dung@example.invalid | 200.00 | PAID |

Reporting staff only need to view **paid order revenue by region**, not customer names or email addresses. If you grant:

```sql
-- Conceptual illustration only; syntax and grant behavior vary by DBMS.
GRANT SELECT ON orders TO report_reader;
```

then the reporting role can read personal information columns as well, unless another restriction blocks it.

Instead, create a view:

```sql
CREATE VIEW v_paid_revenue AS
SELECT
    region,
    COUNT(*) AS paid_orders,
    SUM(amount) AS paid_amount
FROM orders
WHERE status = 'PAID'
GROUP BY region;
```

and grant readers access only to `v_paid_revenue`.

The application then sees data shaped like:

| region | paid_orders | paid_amount |
| --- | ---: | ---: |
| Bắc | 2 | 200.00 |
| Nam | 1 | 200.00 |

The view provides a **narrower data interface than the source table**:

- **Column restriction:** omits `customer_name` and `customer_email`.
- **Row restriction:** includes only rows with `status = 'PAID'`.
- **Granularity restriction:** aggregates to regional metrics rather than returning individual orders.
- **Interface stability:** applications query the view name instead of coupling directly to every base-table column.

Still, a view **does not guarantee secrecy** if users retain privileges to query the base table, have another access path to the data, or if the execution context is misconfigured.

## 2. Distinguishing Three Privilege Layers

When a user runs:

```sql
SELECT region, paid_amount
FROM reporting.v_paid_revenue;
```

at least three layers must be checked.

| Layer | Check question | Example |
| --- | --- | --- |
| Connection and schema | Can the user connect to the database and reference the schema holding the view? | `CONNECT`, `USAGE ON SCHEMA` in PostgreSQL |
| View object | Does the user have privilege for the operation on the view? | `GRANT SELECT ON reporting.v_paid_revenue` |
| Underlying objects | Under whose identity does the DBMS check base-table read privileges? | View owner, caller, or ownership chain depending on DBMS and configuration |

From a security standpoint, the core question is:

**When `report_reader` executes `SELECT` on the view, does the DBMS check base-table access using `report_reader`'s privileges or the view owner/definer's privileges?**

There is no single answer valid for **every** DBMS and **every** configuration.

### Conceptual model

```text
User / application: report_reader
              |
              | schema visibility + SELECT on view
              v
        reporting.v_paid_revenue
              |
              | DBMS determines context for checking
              | privileges on underlying relations
              v
        private_data.orders
              |
              v
        View output rows/columns
```

A common pattern is **the reader has `SELECT` on the view but not `SELECT` on the base table**. That pattern works only when the DBMS allows the view to read base tables under the view owner/definer's privileges or an equivalent mechanism.

## 3. Core Vocabulary: Principal, Role, Owner, Grant

**Principal:** an identity recognized by the authorization system: user, login, role, or related entity, depending on the DBMS.

**Role:** a bundle of privileges grantable to users or other roles. Generally, grant permissions to **application roles** rather than scattering grants across hundreds of individual accounts.

**Owner:** the principal that owns an object. Owners typically hold special administrative privileges over objects they own.

**`GRANT`** assigns privileges; **`REVOKE`** removes granted privileges. Yet revoking one grant **does not necessarily remove all effective access**, because the account may inherit the same privilege via another role, `PUBLIC`, or administrative roles.

**`PUBLIC`** generally refers to all users/roles per DBMS rules—not a private reporting role. A grant to `PUBLIC` can make a targeted `REVOKE` from one role insufficient.

**Definer:** the identity whose privileges or context apply when executing an object under *definer* semantics. **Invoker:** the user/role calling the object under *invoker* semantics. Both terms appear across views, procedures, and functions, though **how they apply varies by object type and DBMS**.

Example minimal policy:

| Principal | Reporting view | Private data table | DDL/structural privileges |
| --- | --- | --- | --- |
| `report_reader` | `SELECT` | No direct `SELECT` | None |
| `report_view_owner` | Owns view | Holds required privileges to create/run view | Only on assigned schema |
| Administrator | Per admin duties | Per admin duties | Per admin duties |

This is a design goal, **not the automatic default** of `CREATE VIEW` on every system.

## 4. How Ordinary Views Differ from Intermediate Tables in Security

| Object | Where does data live? | Separately grantable? | Key security checks |
| --- | --- | --- | --- |
| **Ordinary view** | Stores query definition, not a separate copy of result data | Yes on many DBMSs | Caller privileges, view owner, and source objects |
| **Materialized view** | Stores **materialized results** as of last refresh | Usually has separate read grants per DBMS | Who can read the copy, who refreshes it, whether data is stale or sensitive |
| **Regular staging/intermediate table** | Data written into physical table | Yes | Staging table grants, lifecycle, copied data |
| **Temporary table** | Session- or scope-limited temp table per DBMS | Separate rules, usually session-bound | Create privilege, source read access at creation, lifetime |
| **CTE / derived table** | Scoped to one SQL statement; engine may materialize internally | Not an independent object for `GRANT SELECT` | Privileges of the query and referenced tables/functions |

Example:

```sql
WITH paid AS (
    SELECT region, amount
    FROM orders
    WHERE status = 'PAID'
)
SELECT region, SUM(amount)
FROM paid
GROUP BY region;
```

The `paid` CTE exists only inside that query. You cannot treat `paid` as an independent view to grant to another role.

If you create:

```sql
-- Conceptual illustration; CREATE TEMP TABLE syntax varies by DBMS.
CREATE TEMP TABLE paid_snapshot AS
SELECT region, amount
FROM orders
WHERE status = 'PAID';
```

the **executor** needs read access on source data at table creation time, after which queries on `paid_snapshot` read the copy without re-checking `orders` permissions on every read. The copy can persist even after source privileges are revoked until the temp table's lifetime ends. Thus **copying data is not equivalent to centralized access control via a view**.

## 5. PostgreSQL Hands-On: Preparing Two Roles and Two Schemas

This section uses **PostgreSQL**. Run the script using a learning-database admin account with `CREATE ROLE`, `CREATE SCHEMA`, and `SET ROLE` privileges over the created roles. Never run on production databases.

We create:

- `sql316_owner`: a **`NOLOGIN`** role owning the sample tables and views.
- `sql316_reader`: a **`NOLOGIN`** role allowed to read only the public views.
- `sql316_private`: schema holding sensitive base tables.
- `sql316_api`: schema holding reporting views.

Using `NOLOGIN` roles lets us simulate roles via `SET ROLE` inside an admin session; real applications use a login role granted appropriate membership or privileges, never sharing the table-owner account.

### 5.1. Creating roles and schemas

```sql
-- PostgreSQL; run once in a learning database
-- using an account with sufficient admin privileges.

CREATE ROLE sql316_owner NOLOGIN;
CREATE ROLE sql316_reader NOLOGIN;

CREATE SCHEMA sql316_private AUTHORIZATION sql316_owner;
CREATE SCHEMA sql316_api AUTHORIZATION sql316_owner;
```

If roles/schemas remain from an earlier run, creation will fail. Complete the exercise or clean up those exact test objects before re-running; never drop objects solely on name collisions without verifying ownership.

### 5.2. Switching to the owner role and creating the base table

```sql
SET ROLE sql316_owner;

CREATE TABLE sql316_private.orders (
    order_id INTEGER PRIMARY KEY,
    sold_on DATE NOT NULL,
    region TEXT NOT NULL,
    customer_name TEXT NOT NULL,
    customer_email TEXT NOT NULL,
    amount NUMERIC(12,2) NOT NULL CHECK (amount >= 0),
    status TEXT NOT NULL
        CHECK (status IN ('PAID', 'PENDING', 'CANCELLED'))
);

INSERT INTO sql316_private.orders
    (order_id, sold_on, region, customer_name, customer_email,
     amount, status)
VALUES
    (1, DATE '2026-01-03', 'Bắc',   'An',   'an@example.invalid',
     120.00, 'PAID'),
    (2, DATE '2026-01-04', 'Bắc',   'Bình', 'binh@example.invalid',
      80.00, 'PAID'),
    (3, DATE '2026-01-05', 'Bắc',   'Chi',  'chi@example.invalid',
      60.00, 'CANCELLED'),
    (4, DATE '2026-01-07', 'Nam',   'Dũng', 'dung@example.invalid',
     200.00, 'PAID'),
    (5, DATE '2026-01-08', 'Nam',   'Hà',   'ha@example.invalid',
     100.00, 'PAID'),
    (6, DATE '2026-01-09', 'Trung', 'Lan',  'lan@example.invalid',
      70.00, 'PENDING');
```

The `example.invalid` addresses are synthetic learning data, not real emails.

### 5.3. Creating two views at two levels of detail

**View A:** list of `PAID` orders **without exposing names/emails**.

```sql
CREATE VIEW sql316_api.v_paid_orders
WITH (security_barrier = true)
AS
SELECT
    order_id,
    sold_on,
    region,
    amount
FROM sql316_private.orders
WHERE status = 'PAID';
```

**View B:** `PAID` revenue aggregated by region.

```sql
CREATE VIEW sql316_api.v_paid_by_region
WITH (security_barrier = true)
AS
SELECT
    region,
    COUNT(*) AS paid_orders,
    SUM(amount) AS paid_amount
FROM sql316_private.orders
WHERE status = 'PAID'
GROUP BY region;
```

Depending on the DBMS, `security_barrier` may not exist or may use different syntax. In PostgreSQL, it is a dedicated view option covered in detail in Section 11. **It is not an automatic switch replacing authorization design.**

Expected output of `v_paid_by_region`:

| region | paid_orders | paid_amount |
| --- | ---: | ---: |
| Bắc | 2 | 200.00 |
| Nam | 2 | 300.00 |

There is no `Trung` row because the source table only has a `PENDING` order in `Trung`.

## 6. Granting Permissions Only on the View Layer

Still under `SET ROLE sql316_owner`, execute:

```sql
-- Revoke any privileges that might have been granted to PUBLIC on sample objects.
-- This step is defensive illustration;
-- PostgreSQL does not grant SELECT on new tables to PUBLIC by default.
REVOKE ALL ON SCHEMA sql316_private FROM PUBLIC;
REVOKE ALL ON TABLE sql316_private.orders FROM PUBLIC;
REVOKE ALL ON TABLE sql316_api.v_paid_orders,
                    sql316_api.v_paid_by_region
FROM PUBLIC;

-- Allow the reader role to reference the schema holding the views.
GRANT USAGE ON SCHEMA sql316_api TO sql316_reader;

-- Allow SELECT on both views.
GRANT SELECT ON sql316_api.v_paid_orders,
                sql316_api.v_paid_by_region
TO sql316_reader;

-- Do NOT GRANT USAGE on sql316_private.
-- Do NOT GRANT SELECT on sql316_private.orders.

RESET ROLE;
```

Intended privilege path:

```text
sql316_reader
   |
   +-- USAGE --> sql316_api
   |                  |
   +-- SELECT --------+--> v_paid_orders
   |                  +--> v_paid_by_region
   |
   X-- USAGE --> sql316_private
   X-- SELECT --> sql316_private.orders

sql316_owner: owns the views and the base table.
PostgreSQL checks read privileges on underlying relations
against the view owner by default unless security_invoker=true is set.
```

A **role without direct read permission on the base table** can still query the view because PostgreSQL checks access to **underlying relations** using the view owner's privileges by default. This is the central takeaway of the example.

Do not conclude from this that every function called inside a view automatically "runs as the view owner"; function privileges and `SECURITY DEFINER` are separate rules (Section 12).

## 7. Testing Permissions with SET ROLE

Using the admin session that can run `SET ROLE`, execute:

```sql
SET ROLE sql316_reader;

SELECT order_id, sold_on, region, amount
FROM sql316_api.v_paid_orders
ORDER BY order_id;
```

The result has four `PAID` orders: 1, 2, 4, 5. Neither `customer_name`, `customer_email`, nor `status` exists in the view's columns.

```sql
SELECT region, paid_orders, paid_amount
FROM sql316_api.v_paid_by_region
ORDER BY region;
```

The result is Bắc: 2 orders, 200; Nam: 2 orders, 300.

**Intentionally test unauthorized access in a separate command:**

```sql
-- Expected: permission denied error
-- (on schema or table depending on check order).
SELECT *
FROM sql316_private.orders;
```

The expected outcome is a **permission denied error**, not a table showing personal data. Do not run this failing test inside a long transaction in a client that aborts on error; run it standalone or handle transaction reset cleanly.

Also test:

```sql
-- Expected: cannot query a column not exposed by the view.
SELECT customer_email
FROM sql316_api.v_paid_orders;
```

This fails because the view has no `customer_email` column. That is a **missing-column interface error**, distinct from a base-table permission error.

Restore the session role afterward:

```sql
RESET ROLE;
```

### Checking effective privileges using PostgreSQL functions

An admin account can inspect `sql316_reader`'s effective privileges:

```sql
SELECT
    has_schema_privilege(
        'sql316_reader', 'sql316_api', 'USAGE'
    ) AS can_use_api_schema,
    has_table_privilege(
        'sql316_reader', 'sql316_api.v_paid_orders', 'SELECT'
    ) AS can_select_view,
    has_table_privilege(
        'sql316_reader', 'sql316_private.orders', 'SELECT'
    ) AS can_select_base_table;
```

Expected:

| can_use_api_schema | can_select_view | can_select_base_table |
| --- | --- | --- |
| true | true | false |

These functions inspect **the role's direct/inherited privileges**, yet you should still run actual queries to catch missing secondary privileges, RLS policies, helper functions, or context issues in complex views.

## 8. Schema USAGE Is Not Table SELECT

In PostgreSQL, to execute:

```sql
SELECT * FROM sql316_api.v_paid_orders;
```

the role needs **`USAGE` on schema `sql316_api`** and **`SELECT` on the view** (besides database `CONNECT`).

For example, if you run only:

```sql
GRANT SELECT ON sql316_api.v_paid_orders TO sql316_reader;
```

and forget `GRANT USAGE ON SCHEMA sql316_api`, querying via qualified name will still fail with permission denied on the schema.

Under the default owner-checked view model, the view reader **does not need direct access to the schema holding the base table** merely to read through the view. That is why `sql316_private` and `sql316_api` are separated.

**Never grant `USAGE` or `SELECT` "just to be safe" across the entire private schema.** Doing so undermines the least-privilege purpose of the API schema.

### Do not overlook membership and PUBLIC grants

If `sql316_reader` is a member of another role holding base-table access, or holds indirect grants, running:

```sql
REVOKE SELECT ON sql316_private.orders FROM sql316_reader;
```

is not enough to block access. Always audit **effective privileges** across role memberships, `PUBLIC`, and admin roles rather than looking for a single direct `GRANT`.

## 9. Execution Context: Who Logged In vs. Who Is Executing?

In PostgreSQL, two expressions are very useful:

```sql
SELECT session_user, current_user;
```

- `session_user`: the original session identity, usually the login role.
- `current_user`: the active role currently used for most privilege checks in normal SQL context; changed by `SET ROLE` or special function contexts.

Test:

```sql
SELECT session_user, current_user;

SET ROLE sql316_reader;

SELECT session_user, current_user;

RESET ROLE;

SELECT session_user, current_user;
```

After `SET ROLE sql316_reader`, `current_user` becomes `sql316_reader`, while `session_user` remains the original login role.

**Common pitfall:** PostgreSQL checks base-table access inside a view using the **view owner**, even though `current_user` inside a normal SQL expression does not change to the view owner. Never rely on printing `current_user` alone as proof of how view privileges are checked; distinguish **session identity** from **the identity used for each specific privilege check**.

For instance, if a view calls a function with its own privilege checks, or a `SECURITY DEFINER` function, you must examine that function's security model as well.

## 10. PostgreSQL: Owner-Default vs. security_invoker

In PostgreSQL, ordinary views have two key privilege modes.

### 10.1. Default behavior

For an ordinary view **without** `security_invoker`:

- The caller needs `SELECT` on the view.
- Privileges on **underlying tables/relations** are checked against the **view owner**.
- Therefore, the caller does not necessarily need direct `SELECT` on base tables.

Our hands-on `sql316_api.v_paid_orders` relies on this model.

This pattern is ideal for exposing selected columns and filtered rows to reporting roles **not permitted to read base tables**.

### 10.2. security_invoker = true (PostgreSQL 15+)

PostgreSQL 15 and later support:

```sql
-- Runs only on PostgreSQL 15+.
SET ROLE sql316_owner;

CREATE VIEW sql316_api.v_paid_orders_invoker
WITH (security_invoker = true)
AS
SELECT order_id, sold_on, region, amount
FROM sql316_private.orders
WHERE status = 'PAID';

GRANT SELECT ON sql316_api.v_paid_orders_invoker
TO sql316_reader;

RESET ROLE;
```

Now test with the reader role:

```sql
SET ROLE sql316_reader;

-- Expected to fail because the role lacks required
-- privileges on the underlying table.
SELECT *
FROM sql316_api.v_paid_orders_invoker;

RESET ROLE;
```

`security_invoker = true` checks underlying relation privileges using the **view caller's** privileges instead of the view owner's. Since `sql316_reader` lacks `SELECT` on `sql316_private.orders`, the query is denied.

**Do not confuse the goal:** `security_invoker = true` is **not** appropriate if your goal is "reader lacks base-table privileges yet can read the view." It is meant for when base-table permissions and RLS policies should follow the **invoker**.

If you grant base-table read access to the reader so a `security_invoker` view can run, you must enforce proper restrictions at the source table; you cannot assume the reader is restricted only to the rows filtered by the view.

### 10.3. Quick comparison

| Question | Default view | `security_invoker = true` |
| --- | --- | --- |
| Who needs `SELECT` on the view? | Caller | Caller |
| Whose base-table privileges are checked? | Normally the view owner | Caller |
| Can a reader without base-table `SELECT` query the view? | Yes, if the view owner has privileges | Typically no |
| Under whose context do base-table RLS policies run? | Normally the view owner's context | Caller's context |
| Fits publishing restricted reports when hiding base tables? | Usually yes | Only if source-level policies allow it |

**Version note:** SQL using `security_invoker` will not run on PostgreSQL versions older than 15. Do not treat this option as generic MySQL or SQL Server syntax.

## 11. security_barrier: Optimizer Barrier, Not SELECT Privilege

When a view enforces a security filter, such as:

```sql
CREATE VIEW sql316_api.v_paid_orders
WITH (security_barrier = true)
AS
SELECT order_id, sold_on, region, amount
FROM sql316_private.orders
WHERE status = 'PAID';
```

PostgreSQL can optimize queries by **pushing predicates from the outer query inside the view**. In certain scenarios, a caller-supplied expression or function can raise errors or leak side-channel info about rows the view's filter intended to hide.

Setting `security_barrier = true` restricts certain predicate pushdowns across the view boundary so the view acts as a **security barrier** against potentially *leaky expressions*. PostgreSQL enforces dedicated rules around functions/operators marked `LEAKPROOF`.

Distinguish:

| Option | Question it answers |
| --- | --- |
| `GRANT SELECT` | Is the caller permitted to read the view? |
| `security_invoker` | Are base-table permissions and RLS checked as the view owner or the caller? |
| `security_barrier` | May the optimizer reorder potentially leaky caller predicates across the view boundary? |

`security_invoker` and `security_barrier` are **semantically independent**. Enabling one does not automatically enable the other.

**Limits:** `security_barrier` does not encrypt data, replace authorization, prevent all inference from valid results, and may inhibit query optimization. When protecting sensitive tenants or rows, combine privilege design, Row-Level Security where suitable, testing, and side-channel assessment.

## 12. Functions in Views: SECURITY DEFINER Is a Separate Mechanism

In PostgreSQL, functions run as **`SECURITY INVOKER`** by default. A function can be declared **`SECURITY DEFINER`** to execute with the function owner's privileges.

This is **distinct** from how an ordinary view checks base-relation privileges as the view owner by default.

A view calling a function introduces additional questions:

- Does the caller have `EXECUTE` privilege on the function?
- Was the function created as `SECURITY INVOKER` or `SECURITY DEFINER`?
- Does the function read extra tables not visible in the view's `FROM` clause?
- Does the function use dynamic SQL, schema-unqualified names, or untrusted caller input?
- Could `search_path` allow object-name hijacking/shadowing?

### 12.1. A function reading revenue with the function owner's privileges

PostgreSQL example, assuming the roles and tables created earlier:

```sql
BEGIN;

SET ROLE sql316_owner;

CREATE FUNCTION sql316_api.paid_total_for_region(p_region TEXT)
RETURNS NUMERIC
LANGUAGE sql
SECURITY DEFINER
SET search_path = pg_catalog, sql316_private, pg_temp
AS $$
    SELECT COALESCE(SUM(amount), 0)
    FROM sql316_private.orders
    WHERE status = 'PAID'
      AND region = p_region;
$$;

-- PostgreSQL grants EXECUTE on new functions to PUBLIC by default.
-- Revoke and grant within the same transaction to avoid an exposure window.
REVOKE ALL ON FUNCTION sql316_api.paid_total_for_region(TEXT)
FROM PUBLIC;

GRANT EXECUTE ON FUNCTION sql316_api.paid_total_for_region(TEXT)
TO sql316_reader;

RESET ROLE;

COMMIT;
```

Test:

```sql
SET ROLE sql316_reader;

SELECT sql316_api.paid_total_for_region('Bắc')
    AS north_paid_total;

RESET ROLE;
```

Expected output: **200.00**.

Explanation:

- The reader has `USAGE` on the API schema and `EXECUTE` on the function.
- The function runs with the privileges of `sql316_owner`, who owns the base table.
- The reader still has no direct `SELECT` on `sql316_private.orders`.
- The function returns only the designed aggregate value.

### 12.2. Risks of SECURITY DEFINER

**`SECURITY DEFINER` is a privileged mechanism—do not apply it carelessly.** If a function constructs dynamic SQL from caller strings, references unqualified tables/functions with an unsafe `search_path`, or fails to validate inputs, callers can abuse the owner's privileges for unintended access.

Guidelines:

1. The function owner should hold **least privilege** needed for its task.
2. Lock down `search_path` so caller-writable schemas never precede trusted schemas; place `pg_temp` last and schema-qualify all table names.
3. Use strongly typed parameters; never concatenate untrusted input into dynamic SQL.
4. Revoke `EXECUTE` from `PUBLIC` and grant only to needed roles, ideally in the same transaction as `CREATE FUNCTION`.
5. Validate **business scope**: the function above lets callers pass `'Bắc'` or `'Nam'` freely. If callers may view only their own region's revenue, add authorization checks rather than trusting the `p_region` parameter.
6. Test using low-privilege roles, never solely as superuser.

**Do not convert every view into a `SECURITY DEFINER` function.** If a direct view already provides a safe read API, adding privileged functions only widens the attack surface.

## 13. Row-Level Security (RLS) and View Ownership

RLS (*Row-Level Security*) attaches policies to base tables specifying **which rows a role may read or modify** per operation. In *multi-tenant* systems, RLS can be a vital layer of defense.

In PostgreSQL, keep these specifics in mind:

1. Default views check base-relation access as the **view owner**; associated RLS policies normally evaluate in that context too.
2. A `security_invoker = true` view evaluates base-table privileges and RLS policies as the **caller**.
3. **Table owners** normally **bypass RLS** on tables they own unless configured with `FORCE ROW LEVEL SECURITY`; superusers and roles with `BYPASSRLS` have separate exemptions.
4. Therefore, if the view owner **is also the table owner** and the view uses default mode, **never assume caller-specific RLS policies protect rows the same way they do on direct `SELECT`s**.
5. Tenant isolation must be designed and tested holistically: ownership, RLS policies, tenant derivation, direct grants, privileged functions, and views.

### Thinking clearly about RLS

If User A may only see tenant A's orders and User B only tenant B's, never create a default owner-run view owned by a role that reads all tenants and assume each caller's RLS policy will automatically filter it.

Instead, choose explicitly:

- Use **base-table RLS tied to caller identity** paired with `security_invoker` views (callers hold appropriate source privileges), **or**
- Use **owner-executed views** with tightly guarded filters that never trust spoofable caller parameters, **or**
- Use an API function/procedure validating tenant and role via a trustworthy mechanism under least privilege.

**Beware client-set session variables** such as "current `tenant_id`": if a client can modify the setting freely while the database trusts it as authenticated identity, `WHERE tenant_id = current_setting(...)` alone cannot isolate tenants.

Our hands-on lab in Sections 5–7 **did not enable RLS** in order to focus on view grants. Never cite that lab setup as proof that a multi-tenant system is secured.

## 14. Row Filtering and Column Hiding Are Not Always Enough

A view:

```sql
CREATE VIEW v_public_orders AS
SELECT order_id, region, amount
FROM orders
WHERE status = 'PAID';
```

returns a subset of data, yet check for leakage paths:

- **Other direct grants:** a user might still hold `SELECT` on the base table through another role.
- **Other views or APIs:** another view might expose emails, or a privileged function might return full records.
- **Small-group aggregates:** revenue for a group containing a single customer reveals that customer's order amount.
- **Cross-report differencing:** comparing totals across overlapping times or filters can infer private values (*differencing*).
- **Error messages and timing:** certain expressions/functions can create side channels beyond returned values.
- **Copied data:** materialized views, export tables, or caches may retain data after base-table policies tighten.

For sensitive data, ask not only "is the email column hidden?" but also **can a recipient infer restricted facts from valid outputs?**

Controls such as minimum group thresholds, query restrictions, auditing, and purpose-based access may be required, though a lone `HAVING COUNT(*) >= 5` threshold **does not prevent** inference if users can issue multiple differencing queries.

## 15. Why SELECT * in a View Should Not Be a Security Contract

Easy to write:

```sql
CREATE VIEW v_all_orders AS
SELECT *
FROM orders;
```

Yet if the table has or later gains sensitive columns, `SELECT *` makes it unclear **which columns are intentionally published**. DBMSs also differ in how they store/resolve view column lists when base schemas evolve.

Prefer:

```sql
CREATE VIEW v_paid_orders AS
SELECT
    order_id,
    sold_on,
    region,
    amount
FROM orders
WHERE status = 'PAID';
```

Benefits:

- The column list is **explicitly approved**.
- Changes are easy to review via diffs.
- Prevents accidentally exposing newly added emails/identifiers to the data API.
- Reduces client coupling to the entire base-table structure.

Renaming or changing base-column types can still affect the view; manage schema migrations properly. Views **reduce coupling** rather than eliminating all dependencies.

## 16. Can Permissions Be Granted on Individual View Columns?

Some DBMSs, including PostgreSQL, support column-level `SELECT` privileges. Conceptual PostgreSQL example:

```sql
-- Privilege model illustration; applies to an existing view.
GRANT SELECT (region, paid_amount)
ON sql316_api.v_paid_by_region
TO sql316_reader;
```

In our lab, however, `sql316_reader` **already holds table-level `SELECT` on the whole view**, so adding column grants **does not narrow** whole-view access. To restrict to specific columns, **revoke whole-view `SELECT` first** and check all other grant paths.

A more maintainable alternative is creating **separate views for different reader groups**, each exposing the exact columns and aggregation level intended.

**Note:** Column privileges are a DBMS mechanism; they do not enforce row-level policies or replace `WHERE`/RLS.

## 17. Can Views Allow INSERT, UPDATE, and DELETE?

Reporting views normally need only `SELECT`. However, some **simple updatable views** permit `INSERT`, `UPDATE`, or `DELETE` when the DBMS supports it and callers hold appropriate privileges.

PostgreSQL example, purely illustrative on a simple view over our practice table; `sql316_reader` is **not granted `UPDATE`**:

```sql
SET ROLE sql316_owner;

CREATE VIEW sql316_api.v_paid_for_edit AS
SELECT
    order_id,
    sold_on,
    region,
    customer_name,
    customer_email,
    amount,
    status
FROM sql316_private.orders
WHERE status = 'PAID'
WITH LOCAL CHECK OPTION;

RESET ROLE;
```

`WITH CHECK OPTION` requires writes performed **through the view** to continue satisfying the view's filter condition within DBMS updatability rules.

For example, if updates through the view were permitted:

```sql
-- Illustrative scenario only for a role holding UPDATE privilege.
UPDATE sql316_api.v_paid_for_edit
SET status = 'PENDING'
WHERE order_id = 1;
```

Because the updated row no longer satisfies `status = 'PAID'`, `WITH CHECK OPTION` rejects it.

**Key points:**

- `WITH CHECK OPTION` **does not replace `GRANT`/`REVOKE` privileges**.
- It **does not prevent** another account with base-table access from editing the base table directly.
- Views with `GROUP BY`, aggregates, or complex transformations are normally **not automatically updatable** like simple views.
- `LOCAL`/`CASCADED` rules, `INSTEAD OF` triggers, and view updatability vary by DBMS.

For read-only views, **not granting `INSERT`/`UPDATE`/`DELETE`** to reporting roles is the cleanest and clearest approach.

## 18. MySQL and MariaDB: SQL SECURITY DEFINER / INVOKER

MySQL/MariaDB let you specify a view's security context explicitly:

```sql
-- Illustrates MySQL/MariaDB syntax.
-- Requires matching schemas, tables, and accounts/privileges.
CREATE SQL SECURITY DEFINER VIEW reporting.v_paid_orders AS
SELECT
    order_id,
    region,
    amount
FROM sales_private.orders
WHERE status = 'PAID';
```

Or:

```sql
CREATE SQL SECURITY INVOKER VIEW reporting.v_paid_orders_invoker AS
SELECT
    order_id,
    region,
    amount
FROM sales_private.orders
WHERE status = 'PAID';
```

General semantics:

- `SQL SECURITY DEFINER`: privileges on objects referenced by the view are checked using the **`DEFINER`**.
- `SQL SECURITY INVOKER`: privileges are checked using the **view caller**.
- The view itself must still be granted to callers; `SQL SECURITY` does not mean anyone can query it.
- With `DEFINER`, **the definer account's existence and privileges** are critical. Dropping/altering the account or revoking its privileges can break the view.
- Specifying a `DEFINER` different from the view creator typically requires elevated privileges; never assume regular application accounts can set arbitrary definers.

Definition specifying an explicit definer:

```sql
-- Illustrative only; account report_owner must exist
-- and the creator must hold appropriate privileges.
CREATE
    DEFINER = 'report_owner'@'localhost'
    SQL SECURITY DEFINER
VIEW reporting.v_paid_orders AS
SELECT order_id, region, amount
FROM sales_private.orders
WHERE status = 'PAID';
```

**Do not copy literal accounts** like `'report_owner'@'localhost'` across environments without verifying host/user setup. MySQL uses `'user'@'host'` account syntax; PostgreSQL has no equivalent syntax inside `CREATE VIEW`.

In MySQL, `CURRENT_USER()` inside a `SQL SECURITY DEFINER` view reflects the definer per server rules, while connection login info is checked via other functions. When debugging, distinguish **the connected client** from **the account used for object privilege checks**.

## 19. SQL Server: View Permissions and Ownership Chaining

SQL Server has an important mechanism called **ownership chaining**. When a view accesses underlying tables with **the same owner** per SQL Server rules, the DBMS checks permissions on the view and **skips re-checking the caller's `SELECT` privilege on underlying tables** along an unbroken ownership chain.

Conceptual example:

```sql
-- SQL Server: create view in a database with prepared schemas.
CREATE VIEW report.v_paid_orders
AS
SELECT
    order_id,
    region,
    amount
FROM private_data.orders
WHERE status = 'PAID';
GO

GRANT SELECT ON OBJECT::report.v_paid_orders
TO report_reader;
```

`GO` is a batch separator recognized by certain SQL Server tools, **not a T-SQL engine statement**. `CREATE VIEW` generally must sit at the start of a batch, which is why examples separate it with `GO` for SSMS/`sqlcmd`.

Distinguish:

- **Same owner:** ownership chaining allows callers to read the view without `SELECT` on the base table.
- **Different owners:** the ownership chain breaks; the DBMS requires explicit permissions on the underlying objects.
- **Dynamic SQL** and certain other access forms do not follow ownership chaining in the same way.
- `EXECUTE AS CALLER`, `EXECUTE AS OWNER`, etc. belong to **modules such as stored procedures/functions** per SQL Server rules; **never place `SQL SECURITY` directly inside `CREATE VIEW` like MySQL**.
- SQL Server also provides Row-Level Security, schema/object grants, module signing, and other controls; never assume ownership chaining solves all row-level policies.

When porting designs from PostgreSQL/MySQL to SQL Server, inspect the **actual owners of schemas and objects** rather than only looking at who logged in to create the view.

## 20. Oracle Database: Direct Privileges to Create Views

Oracle typically checks access on tables referenced by a view against the **view owner**. A crucial deployment detail is that **privileges required to define a view over someone else's object** must normally be granted **directly to the view-creating user**, not solely inherited through an enabled role.

Privilege chain example:

```text
private_owner.orders
        |
        | qualifying direct SELECT grant
        v
report_owner.v_paid_orders
        |
        | GRANT SELECT on view
        v
    report_reader
```

If the view owner does not own the base table and wants to grant access on the view to others, verify Oracle's base-table privilege requirements and **`WITH GRANT OPTION`** rules carefully, along with system restrictions. Never assume a role having `SELECT` on a table lets a user create and re-grant a view on top of it.

Oracle also provides **`BEQUEATH DEFINER` / `BEQUEATH CURRENT_USER`** governing the context of certain functions invoked via views; this mechanism is **not equivalent** to switching all base-table access checks to the caller like MySQL's `SQL SECURITY INVOKER`.

Always consult documentation for your **exact running Oracle version** for special syntax and rules; never mix `DEFINER` and `INVOKER` keywords from different DBMSs into one `CREATE VIEW`.

## 21. SQLite: Views Are Not Role Boundaries Like Server DBMSs

SQLite is an embedded database; **it has no built-in user/role model or `GRANT SELECT ON VIEW` like PostgreSQL, MySQL, SQL Server, or Oracle**.

You can write:

```sql
CREATE VIEW v_paid_orders AS
SELECT order_id, region, amount
FROM orders
WHERE status = 'PAID';
```

yet **creating a view does not stop** an application with database-file access from running:

```sql
SELECT *
FROM orders;
```

In SQLite, access separation relies on **file permissions, application architecture, separate connections, and authorizer/API encapsulation**. Never use a view as the sole protection for sensitive data against clients permitted to execute arbitrary SQL against the database file.

### Summary comparison table

| DBMS | Primary mechanism when SELECTing a view | Key reminders |
| --- | --- | --- |
| PostgreSQL | Default views use view owner's privileges for base relations; `security_invoker=true` since PostgreSQL 15+ | `security_barrier` is a separate topic; watch RLS and functions |
| MySQL/MariaDB | `SQL SECURITY DEFINER` or `INVOKER` | Manage the definer account and its privileges |
| SQL Server | Object permissions and ownership chaining | Same vs. different owners changes required permissions |
| Oracle | View-creation privileges and view owner's source grants; direct-grant rules | Check `WITH GRANT OPTION` when granting views to others; `BEQUEATH` has specific scope |
| SQLite | No equivalent built-in SQL `GRANT`/roles | Views are primarily query abstractions, not user security boundaries |

## 22. View Lifecycle: Changing Ownership, Altering Schemas, Revoking Grants

Secure view deployment requires managing the **entire lifecycle**, not just initial creation.

### 22.1. Editing a view definition can widen data exposure

Suppose a view initially contains:

```sql
SELECT order_id, region, amount
FROM private_data.orders;
```

After an edit to:

```sql
SELECT order_id, region, amount, customer_email
FROM private_data.orders;
```

anyone holding whole-view `SELECT` starts receiving email addresses (subject to DBMS definition-update and grant rules). Therefore, **a view migration is both an API change and a potential security change**—review exposed columns carefully.

In PostgreSQL, `CREATE OR REPLACE VIEW` enforces restrictions on existing columns; not every structural change applies directly. Post-migration verification should inspect the resulting view schema, not just confirm "the script ran without errors."

### 22.2. Changing owner/definer changes execution privileges

A view owned by an over-privileged role can touch more tables than intended. Changing the owner/definer can break the view or alter which data/RLS rules apply.

Use a **dedicated, non-login, least-privilege role** to own API objects where the DBMS supports it, rather than owning every view as superuser.

### 22.3. Revoking privileges does not erase copied data

If a user has already:

- Exported view output to CSV;
- Copied data into a staging table;
- Loaded data into a cache;
- Built an authorized report or materialized view;

then `REVOKE SELECT ON view` **does not delete those copies**. Data retention, storage lifecycle, and cache invalidation must be managed separately.

### 22.4. Materialized views need refresh policies

A materialized view holds **physically stored data**: readers see the snapshot from the most recent refresh. Verify:

- Who holds `SELECT` on the materialized copy?
- Who is allowed to refresh it, and under whose privileges does refresh run?
- Could results retain data that source policies forbade after the last refresh?
- Are source privilege revocations or RLS updates reflected upon refresh?
- Are retention limits and cleanup mechanisms in place?

Never assume `SELECT` on a materialized view re-checks all source-table privileges and RLS on every read; it stores materialized results, unlike a live ordinary view.

## 23. Practical Privilege Design Checklist

Before shipping a view to an application, answer:

1. **Who is calling?** Which login/service accounts? Which roles do they belong to?
2. **What is the interface?** Does the view expose only approved columns and granularity?
3. **Which schema exposes it?** Can callers access the view schema without unnecessary access to private schemas?
4. **Which view privileges?** `SELECT` only, or `UPDATE`/`INSERT`/`DELETE` as well?
5. **What about source privileges?** Is owner/definer/invoker checked? Are there alternate direct `SELECT` paths?
6. **What about RLS?** Do policies apply as owner or caller? Do owner/bypass/force rules alter expectations?
7. **Are functions called?** Are there `SECURITY DEFINER`, dynamic SQL, unqualified names, public `EXECUTE`, or elevated contexts?
8. **What about the optimizer?** Does a security-filtering view need `security_barrier` or equivalent protection?
9. **What about aggregations?** Could small groups or cross-report queries leak individual values?
10. **What about lifecycle?** Are migrations, owner/definer changes, revocations, copies/caches, and refreshes governed?
11. **How was it tested?** Did you test with the **actual low-privilege application role**, verifying both allowed queries and denied access?
12. **How is it operated?** Is access logging/auditing active, and are deployment accounts separated from runtime accounts?

For a read-only API role, the default goal is to **grant strictly what the API queries require**, rather than granting access across all tables in a schema to silence development errors.

## 24. Common Mistakes

| Symptom or misconception | Why it is wrong / risky | How to fix |
| --- | --- | --- |
| "`GRANT SELECT` on the view completes security" | Users may still access base tables via another role or function | Audit all effective privilege paths |
| Holds `SELECT` on view yet gets permission denied | Missing schema `USAGE`, base privileges under invoker mode, functions, or broken ownership chain | Pinpoint the exact failing object and execution context |
| Reader lacks base-table `SELECT` yet can read the view | Expected under owner/definer semantics | Verify the view exposes strictly permitted data |
| Enabling `security_invoker` to "hide" base tables | Invoker views normally require callers to have base-table access | Choose the right privilege model; check RLS and column grants |
| Enabling `security_barrier` instead of `GRANT` | It does not grant or revoke privileges | Combine authorization with predicate-barrier protection |
| Relying purely on caller RLS through a default view | View owner/table owner semantics can bypass caller RLS | Align RLS design with owner vs. invoker mode |
| Checking `current_user` to prove view checks run as caller | PostgreSQL checks view source privileges independently of normal session `current_user` | Distinguish session identity from object privilege context |
| Privileged function using unchecked dynamic SQL | Allows arbitrary execution under owner privileges | Validate inputs, lock `search_path`, and apply least privilege |
| `SELECT *` in reporting views | Obscures the column contract; hard to audit exposed fields | List columns explicitly |
| Treating small-group `COUNT`/`SUM` as harmless | Values can be inferred from tiny groups or differencing queries | Assess inference risk and constrain reporting |
| Assuming materialized views always enforce latest source policies | Data is pre-stored; reads do not re-evaluate source tables | Govern copy access and refresh policies |
| Treating SQLite views as role boundaries | SQLite lacks server-style `GRANT` | Enforce access at file/application/authorizer layers |
| Copying `CREATE VIEW` verbatim across DBMSs | `DEFINER`, `PIVOT`, `security_invoker`, ownership chaining differ | Match syntax and semantics to target dialect and version |

## 25. Practice Exercises

All questions use `sql316_private.orders` and the two `sql316_api` views from Sections 5–7 unless noted otherwise. You do not need to grant real permissions to additional users for theory questions.

### Exercise 1 — Reading the privilege diagram

In our lab model, `sql316_reader` has `USAGE ON SCHEMA sql316_api` and `SELECT ON sql316_api.v_paid_orders`, but no `SELECT` on `sql316_private.orders`. Why can the reader still query `v_paid_orders`? Under what conditions would this stop working?

### Exercise 2 — Missing USAGE

A role already has `SELECT` on a view in `sql316_api`, yet querying by qualified name raises schema permission denied. Which PostgreSQL command is missing? Does `sql316_reader` need `USAGE` on `sql316_private` if the view runs in default owner mode?

### Exercise 3 — Filtering PAID orders

How many rows does querying `v_paid_orders` in the lab return? Why are orders 3 and 6 absent? Why can't you run `SELECT customer_email` directly from this view?

### Exercise 4 — Aggregate results

What `paid_orders` and `paid_amount` values does `v_paid_by_region` return for `Bắc` and `Nam`? Why is `Trung` missing?

### Exercise 5 — security_invoker

Create a view with `security_invoker = true` using the same `SELECT` as `v_paid_orders` on PostgreSQL 15+. Grant `SELECT` on the view to the reader, without base-table grants. What happens when the reader queries it? What must be reviewed if an invoker view needs to succeed?

### Exercise 6 — security_barrier and RLS

True or false, and explain: "Enabling `security_barrier = true` causes PostgreSQL to check base-table privileges as the caller and always apply the caller's RLS."

### Exercise 7 — SET ROLE

Log in as an admin account able to run `SET ROLE sql316_reader`. After `SET ROLE`, how do `session_user` and `current_user` differ? Does that alone prove all base-relation checks inside views run as the reader?

### Exercise 8 — SECURITY DEFINER

Under whose privileges does `paid_total_for_region` run? Why should you `REVOKE ... FROM PUBLIC`, set a controlled `search_path`, and avoid letting callers pick arbitrary tenants if tenant isolation is required?

### Exercise 9 — DBMS differences

Match each DBMS with its mechanism: (a) ownership chaining, (b) `SQL SECURITY DEFINER/INVOKER` on views, (c) `security_invoker = true` since PostgreSQL 15+, (d) no built-in server-style `GRANT SELECT ON VIEW`.

### Exercise 10 — Temp/staging tables vs. views

Why is reading a staging table that already copied data different from `SELECT`ing an ordinary view? If source-table read privileges are revoked, does the staging copy vanish automatically?

### Exercise 11 — Group/role inheritance

A user holds `SELECT` on a base table via membership in role `data_admin`. If you revoke `SELECT` directly from the user and grant only a view, have you blocked direct base-table access? What must you check?

### Exercise 12 — Designing a reporting API

A system has a table with `order_id`, `tenant_id`, `email`, `amount`, and `status`; each tenant may see only its own total revenue. Outline a sound security design specifying how tenant identity is verified, view/table grants, and why client-supplied tenant values must never be trusted as proof of authorization.

## 26. Answer Hints

**Exercise 1.** PostgreSQL ordinary views check base-relation privileges as the **view owner** by default, so the reader only needs access to the exposed view/schema. This changes with `security_invoker = true` (PostgreSQL 15+), or when helper functions, missing owner privileges, or other policies apply.

**Exercise 2.**

```sql
GRANT USAGE ON SCHEMA sql316_api TO sql316_reader;
```

No direct privilege on `sql316_private` is needed just because a default-mode view references a table inside that schema.

**Exercise 3.** **4** `PAID` orders: 1, 2, 4, 5. Order 3 is `CANCELLED` and order 6 is `PENDING`. The view does not expose `customer_email`, so that column is not part of the view's interface.

**Exercise 4.** Bắc: `paid_orders = 2`, `paid_amount = 200`. Nam: `paid_orders = 2`, `paid_amount = 300`. `Trung` has no `PAID` orders, so `GROUP BY region` over the filtered set produces no `Trung` group.

**Exercise 5.** Querying the invoker view is denied because the reader lacks source privileges. To make it run, design appropriate base-table read privileges and check RLS/column controls so you do not accidentally expose full raw data.

**Exercise 6.** **False.** `security_barrier` controls predicate pushdown/reordering across the view boundary. `security_invoker` is the option governing whether base-relation privileges and RLS context follow the caller.

**Exercise 7.** `session_user` keeps the original login role, while `current_user` changes to `sql316_reader` after `SET ROLE`. That value does not override view, function, or RLS privilege evaluation rules.

**Exercise 8.** A `SECURITY DEFINER` function runs with its owner's (`sql316_owner`) privileges. Revoke public `EXECUTE`, pin `search_path`, and enforce tenant checks so callers cannot turn the function into an unauthorized data reader.

**Exercise 9.** (a) **SQL Server**; (b) **MySQL/MariaDB**; (c) **PostgreSQL**; (d) **SQLite**.

**Exercise 10.** Ordinary views evaluate their query definition on read, whereas staging tables physically store copied data; granting/revoking source privileges does not delete existing copies, which require separate cleanup policies.

**Exercise 11.** **No.** The user retains effective access through `data_admin` and any other inherited paths. Audit role memberships, effective privileges, `PUBLIC`, admin roles, schemas, and base-table grants.

**Exercise 12.** A solid design includes: withholding direct `SELECT` on base tables from application roles; using RLS tied to verified identity or strictly guarded server-side views/functions; granting only required API permissions; auditing owner/definer and bypass privileges; returning aggregates without emails; and testing with real tenant A/B accounts including cross-tenant attempts. **Client-supplied tenant IDs are untrusted input** and must be bound to verified server-side identity/authorization.

## 27. Cleaning Up the Practice Environment

When finished, clean up **only objects created by this lab**, inside the learning database using an appropriate admin account. If you also created the optional function, invoker view, and editable view, the `CASCADE` schema drops below remove them as well. **Never run this on schemas holding other real objects.**

```sql
-- PostgreSQL: run only in the confirmed practice environment.
RESET ROLE;

DROP SCHEMA sql316_api CASCADE;
DROP SCHEMA sql316_private CASCADE;

DROP ROLE sql316_reader;
DROP ROLE sql316_owner;
```

If a role is still referenced or granted elsewhere, `DROP ROLE` will fail and require dependency inspection. Never run `DROP OWNED` or `CASCADE` on shared roles/schemas merely to force cleanup.

## 28. Conclusion

**Views are independently grantable query interfaces across many DBMSs**, yet whether they are secure depends on the running engine's privilege-checking model. In PostgreSQL, default views check underlying relations as the view owner, whereas `security_invoker = true` (since version 15) shifts base checks to the invoker; `security_barrier` serves a separate role protecting filter predicates. MySQL/MariaDB provide `SQL SECURITY DEFINER`/`INVOKER`; SQL Server relies on ownership chaining; Oracle enforces direct-grant rules for view owners; SQLite lacks server-style SQL roles/`GRANT`s altogether.

When designing access, start from **what data may be exposed**, place views in an API schema, **grant least privilege**, audit **effective privileges on base tables**, understand **owner/definer/invoker** contexts, and test using **actual low-privilege roles**. For multi-tenant or sensitive datasets, also account for row-level policies, function contexts, inference risks, and data-copy lifecycles. **Views help build an intentional access boundary; they never replace end-to-end security design and testing.**
