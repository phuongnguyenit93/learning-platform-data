# Exposing Reporting Data Through Views and Least-Privilege Access

A reporting application typically needs only a slice of a system's data: a few stably named columns, derived calculations, business filters, and read-only access. Granting a reporting account `SELECT` across all base tables exposes unnecessary columns and tables while coupling the application directly to internal database structures.

A **view** defines a named result set via a `SELECT` query. You can create dedicated reporting views exposing only approved columns, and then grant `SELECT` on those views to a reporting reader role. That role does not necessarily need direct read permissions on the underlying base tables.

~~~text
Business tables
     |
     v
Reporting view with selected columns and logic
     |
     v
Role with SELECT only on view
     |
     v
Reporting account / BI / dashboard
~~~

Views encapsulate queries and narrow the exposed data surface. Access control still requires careful design: who owns the view, under whose identity underlying table permissions are checked, whether row-level security applies, and whether the reporting role inherits indirect privileges through another role.

This lesson belongs to the **Database SQL** module, **Hands-on Project** chapter, topic **“Exposing Reporting Data Through Views and Least-Privilege Access”**. The primary hands-on section uses PostgreSQL; the closing section compares MySQL/MariaDB, SQL Server, Oracle, and SQLite.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what a view is, where data lives, and when a view's query executes.
2. Design reporting views with stable aliases, data types, and grain.
3. Distinguish standard views from materialized views.
4. Create a reporting schema separate from the transactional application schema.
5. Structure a `NOLOGIN` owner role and a read-only reader role.
6. Grant `USAGE` on schemas and `SELECT` on views accurately.
7. Restrict base-table access following the principle of least privilege.
8. Understand how base-table permissions are evaluated for views across DBMSs.
9. Recognize the effects of RLS, `security_invoker`, and `security_barrier` in PostgreSQL.
10. Audit effective privileges, role memberships, and `PUBLIC` grants.
11. Avoid bugs from `SELECT *`, updatable views, unsafe functions, and stale materialized data.
12. Design tests verifying that a reporting account can read views yet cannot read base tables.
13. Handle view and permission changes safely during migrations.
14. Complete practice exercises with worked solutions.

## 2. What Is a View?

A view is a named database object defined by a query. Example:

~~~sql
CREATE VIEW reporting.v_order_report AS
SELECT
    o.id AS order_id,
    o.created_at AS order_date,
    c.display_name AS customer_name,
    o.status AS order_status,
    o.total_amount
FROM app.orders AS o
JOIN app.customers AS c
    ON c.id = o.customer_id;
~~~

Applications can then query:

~~~sql
SELECT
    order_id,
    order_date,
    customer_name,
    order_status,
    total_amount
FROM reporting.v_order_report
WHERE order_date >= DATE '2026-01-01'
ORDER BY order_date DESC, order_id DESC;
~~~

The application no longer repeats the join between `orders` and `customers`. The view name becomes a data contract shared by dashboards, BI tools, export jobs, or repositories.

### 2.1. Standard Views Do Not Store Result Copies

For a standard view, the database stores the query definition. When the view is queried, the DBMS merges that definition with the caller's `SELECT` and executes an integrated query plan.

A view does not automatically create a table holding precomputed results. When base tables change, the next query against the view observes updated data under the current snapshot/transaction.

This means:

- Views eliminate duplicate SQL and provide a named data interface.
- Views do not automatically make queries faster.
- Views are not independent copies of data.
- Performance depends on the underlying query, indexes, statistics, and caller filters.

### 2.2. A View Is Not a Separate Data-Storing Table

~~~sql
SELECT COUNT(*)
FROM reporting.v_order_report;
~~~

The DBMS reads the base tables per the view definition. If the view joins large tables or runs heavy aggregations, queries still incur the full execution cost.

### 2.3. Views Can Be Nested

One view can query another view:

~~~sql
CREATE VIEW reporting.v_paid_orders AS
SELECT order_id, order_date, customer_name, total_amount
FROM reporting.v_order_report
WHERE order_status = 'PAID';
~~~

Nesting layers logic cleanly, though you must manage dependencies and avoid deep chains that are hard to trace. When debugging, inspect the definitions and execution plan of the entire chain.

## 3. Standard View vs. Materialized View vs. Reporting Table

| Characteristic | Standard View | Materialized View | Pipeline-Loaded Reporting Table |
|---|---|---|---|
| Stores result data | No | Yes | Yes |
| Reads base tables at query time | Usually yes | No need to recompute each time | No need to recompute each time |
| Data freshness | Current snapshot | Potentially stale until refresh | Per batch/job schedule |
| Read cost | Depends on source query | Typically lower for stored aggregates | Typically low if well designed |
| Update cost | Mostly at read time | Refresh / recompute | ETL/ELT or application job |
| Access control | Grant on view | Grant on materialized view | Grant on table |

### 3.1. When to Use a Standard View?

- Reports need near-real-time data.
- Join and filter logic is reasonably lightweight.
- You want to publish a stable column contract.
- You want to decouple read permissions from base tables.
- You want to avoid copying sensitive data into another reporting table.

### 3.2. When to Use a Materialized View?

- Reports rely on expensive aggregations.
- Data does not need instant updates after every transaction.
- A refresh schedule is acceptable.
- Repeated dashboard reads need fast response times.

PostgreSQL:

~~~sql
CREATE MATERIALIZED VIEW reporting.mv_monthly_sales AS
SELECT
    date_trunc('month', o.created_at)::date AS sales_month,
    COUNT(*) AS order_count,
    SUM(o.total_amount) AS gross_amount
FROM app.orders AS o
WHERE o.status = 'PAID'
GROUP BY date_trunc('month', o.created_at)::date;
~~~

Refresh:

~~~sql
REFRESH MATERIALIZED VIEW reporting.mv_monthly_sales;
~~~

PostgreSQL supports `REFRESH MATERIALIZED VIEW CONCURRENTLY` once the materialized view is populated and has a qualifying unique index covering all rows as required by PostgreSQL. Consult your version's documentation before selecting a refresh strategy.

Materialized views store a copy of computed data. If they contain sensitive columns, `SELECT` privileges on the materialized view must be guarded too. View permissions do not replace controlling refresh privileges and ownership.

### 3.3. When to Use a Reporting Table?

If you need periodic snapshots, immutable historical reports, or data merged from multiple systems, a pipeline-populated reporting table may fit better. You must then manage load schedules, safe idempotency, lineage, as-of timestamps, and access controls.

## 4. Designing a View as a Reporting Contract

A view should expose only what consumers require. Define:

- What does one row represent (grain)?
- Which columns are allowed to be exposed?
- Are aliases stable?
- Which columns can be NULL?
- What are the exact data types and precisions?
- Do business filters belong inside the view definition?
- Should callers filter by date, status, or business unit themselves?
- Is the view shared across reports or tailored to one specific report?

### 4.1. List Columns Explicitly

Avoid:

~~~sql
CREATE VIEW reporting.v_orders AS
SELECT *
FROM app.orders;
~~~

If `orders` later gains `email`, `token`, `internal_note`, or sensitive attributes, `SELECT *` can inadvertently expose them—or break consumers upon view recreation/migration.

Instead write:

~~~sql
CREATE VIEW reporting.v_orders AS
SELECT
    id AS order_id,
    created_at AS order_date,
    status AS order_status,
    total_amount
FROM app.orders;
~~~

### 4.2. Use Meaningful Aliases

Reporting column names should communicate business meaning:

~~~sql
SELECT
    o.id AS order_id,
    o.total_amount AS gross_amount,
    o.created_at AS ordered_at
FROM app.orders AS o;
~~~

Avoid vague aliases like `value`, `data`, or `result` when a view contains multiple metrics. Aliases form part of the consumer contract.

### 4.3. Establish Explicit Grain

Examples:

- `v_order_report`: one row per order.
- `v_customer_order_summary`: one row per customer.
- `v_monthly_sales`: one row per month and status.
- `v_product_sales`: one row per product and reporting period.

Joining `order_items` into an order-grain view turns it into one row per item, repeating order totals. Pre-aggregate child data before joining, or keep line-grain views distinctly named.

### 4.4. Do Not Rely on ORDER BY Inside a View

A view must not be assumed to guarantee a fixed row order. Consumers should always specify `ORDER BY` in their `SELECT`:

~~~sql
SELECT *
FROM reporting.v_orders
ORDER BY order_date DESC, order_id DESC;
~~~

Even if a view definition contains `ORDER BY` in certain DBMSs/contexts, outer queries should explicitly request the ordering the report requires.

## 5. Sample Business Schema

Suppose an application uses two schemas:

- `app`: operational tables, including `customers` and `orders`.
- `reporting`: views published for reporting consumers.

Sample schema:

~~~sql
CREATE TABLE app.customers (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(150) NOT NULL,
    email VARCHAR(255),
    tax_identifier VARCHAR(50)
);

CREATE TABLE app.orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES app.customers(id),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount NUMERIC(14,2) NOT NULL
);
~~~

`email` and `tax_identifier` are unnecessary for revenue summary reports. Do not include them in the view simply because they exist in the table.

### 5.1. Order Detail View

~~~sql
CREATE VIEW reporting.v_order_report AS
SELECT
    o.id AS order_id,
    o.created_at AS order_created_at,
    c.display_name AS customer_name,
    o.status AS order_status,
    o.total_amount
FROM app.orders AS o
JOIN app.customers AS c
    ON c.id = o.customer_id;
~~~

This view outputs one row per order when each order references one customer and `customer.id` is unique.

### 5.2. Monthly Sales View

~~~sql
CREATE VIEW reporting.v_monthly_sales AS
SELECT
    date_trunc('month', o.created_at)::date AS sales_month,
    o.status AS order_status,
    COUNT(*)::bigint AS order_count,
    SUM(o.total_amount)::numeric(16,2) AS gross_amount
FROM app.orders AS o
WHERE o.status IN ('PAID', 'SHIPPED')
GROUP BY
    date_trunc('month', o.created_at)::date,
    o.status;
~~~

Report query:

~~~sql
SELECT
    sales_month,
    order_status,
    order_count,
    gross_amount
FROM reporting.v_monthly_sales
WHERE sales_month >= DATE '2026-01-01'
ORDER BY sales_month, order_status;
~~~

The view restricts which order statuses enter the report. If users need to analyze cancelled orders too, create a separate view/contract or update the logic per approved requirements.

### 5.3. Watch Out for Timezones in Monthly Views

The example calls `date_trunc('month', created_at)` on PostgreSQL `timestamptz`. The resulting month depends on the session timezone. If business rules define months in Vietnam time or a specific financial timezone, convert explicitly before grouping:

~~~sql
SELECT
    date_trunc(
        'month',
        o.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )::date AS sales_month,
    COUNT(*) AS order_count,
    SUM(o.total_amount) AS gross_amount
FROM app.orders AS o
WHERE o.status = 'PAID'
GROUP BY 1;
~~~

Never let a connection's implicit default timezone dictate reporting periods without explicit specification.

## 6. The Principle of Least Privilege

Least privilege means every principal receives only the permissions required to perform its job.

A reporting account typically needs:

- Database connection access.
- Access to the schema holding the views.
- `SELECT` on published views.
- Read access on approved materialized views if applicable.

That account typically does **not** need:

- `SELECT` across all operational tables.
- `INSERT`, `UPDATE`, `DELETE`, or `TRUNCATE`.
- `CREATE`/`ALTER`/`DROP` on schemas or tables.
- Table ownership.
- Privileges to create roles or grant permissions to others.
- Superuser, DBA, or `BYPASSRLS` privileges.

### 6.1. Distinguishing CONNECT, USAGE, and SELECT

In PostgreSQL:

- `CONNECT` permits connecting to the database.
- `USAGE` on a schema permits looking up/resolving objects within that schema subject to object-level privileges.
- `SELECT` on a view permits reading the view's results.
- `SELECT` on a base table permits reading that table directly.

`USAGE` on a schema does not grant `SELECT` on every object inside it. `SELECT` on a view does not grant `SELECT` on base tables in other schemas either.

### 6.2. Effective Privileges Come from Multiple Sources

A role can acquire permissions via:

- Direct `GRANT`s.
- Membership in another role.
- Privileges granted to `PUBLIC`.
- Default privileges on databases, schemas, or objects.
- Object ownership.
- Special mechanisms such as ownership chaining or `SECURITY DEFINER` execution.

Inspecting only a single newly executed `GRANT` is insufficient. Always verify the actual account's effective privileges.

## 7. Recommended Role Model in PostgreSQL

~~~text
report_owner  NOLOGIN
    | owns reporting schema/views
    | has minimal SELECT on source tables
    v
reporting.v_order_report
reporting.v_monthly_sales
    ^
    | GRANT SELECT
report_reader  NOLOGIN
    ^
    | membership
analyst_login  LOGIN
~~~

Roles:

- `report_owner`: owns the views; not used for day-to-day logins.
- `report_reader`: group role receiving read access solely on views.
- `analyst_login`: individual or service login granted membership in `report_reader`.

Never use a superuser account for dashboards. Never use the same owner role for both creating views and running everyday reporting queries.

## 8. Step-by-Step Privilege Setup in PostgreSQL

The steps below assume schema `app` and tables `app.orders` and `app.customers` exist, and the deployment session has appropriate administrative privileges.

### 8.1. Create Roles

~~~sql
CREATE ROLE report_owner NOLOGIN;
CREATE ROLE report_reader NOLOGIN;
CREATE ROLE analyst_login LOGIN;
~~~

Never commit real passwords into migrations or source control. Provision login credentials via a secret manager or environment provisioning pipeline.

### 8.2. Create the Reporting Schema Owned by report_owner

~~~sql
CREATE SCHEMA reporting AUTHORIZATION report_owner;
~~~

A dedicated schema cleanly separates consumer-facing objects from operational tables.

### 8.3. Grant Minimal Base-Table Privileges to the Owner

~~~sql
GRANT USAGE ON SCHEMA app TO report_owner;

GRANT SELECT
ON TABLE app.orders, app.customers
TO report_owner;
~~~

If a view references tables in another schema, grant `USAGE` on that schema and `SELECT` only on the required tables. Never grant `SELECT ON ALL TABLES` if the view needs just two tables.

`report_owner` does not need `UPDATE` or `DELETE` on operational tables to define read-only views.

### 8.4. Create Views as the Owner

In a deployment session with sufficient privileges:

~~~sql
SET ROLE report_owner;

CREATE VIEW reporting.v_order_report AS
SELECT
    o.id AS order_id,
    o.created_at AS order_created_at,
    c.display_name AS customer_name,
    o.status AS order_status,
    o.total_amount
FROM app.orders AS o
JOIN app.customers AS c
    ON c.id = o.customer_id;

CREATE VIEW reporting.v_monthly_sales AS
SELECT
    date_trunc('month', o.created_at)::date AS sales_month,
    o.status AS order_status,
    COUNT(*)::bigint AS order_count,
    SUM(o.total_amount)::numeric(16,2) AS gross_amount
FROM app.orders AS o
WHERE o.status IN ('PAID', 'SHIPPED')
GROUP BY
    date_trunc('month', o.created_at)::date,
    o.status;

RESET ROLE;
~~~

The views are created under `report_owner`. That role must hold the necessary privileges on the source tables and schema.

In real migration pipelines, connect directly as the owner role or use a controlled deployment role. Never let day-to-day application accounts own views.

### 8.5. Grant Privileges to the Reader Role

~~~sql
REVOKE ALL ON SCHEMA reporting FROM PUBLIC;

REVOKE ALL
ON reporting.v_order_report, reporting.v_monthly_sales
FROM PUBLIC;

GRANT USAGE ON SCHEMA reporting TO report_reader;

GRANT SELECT
ON reporting.v_order_report, reporting.v_monthly_sales
TO report_reader;

GRANT report_reader TO analyst_login;
~~~

If `CONNECT` has been revoked from `PUBLIC` on the database, grant `CONNECT` explicitly to the reader role:

~~~sql
GRANT CONNECT ON DATABASE reporting_db TO report_reader;
~~~

Replace the database name with your actual database name.

### 8.6. Do Not Grant Base-Table Privileges to report_reader

In PostgreSQL's default view model, permissions on a view's underlying relations are checked against the **view owner**. Consequently, consumers can hold `SELECT` on the view without holding direct `SELECT` on the base tables.

This is the key mechanism allowing views to act as a curated publishing layer. Because it depends on view security semantics, never assume identical behavior verbatim across every DBMS.

## 9. Why Must View Owner and Reader Be Separate Roles?

If an analyst account both owns and queries a view, it gains administrative capabilities and object powers that normal consumers should never have.

Separating owner and reader ensures:

- Consumers cannot alter view definitions.
- Consumers cannot grant permissions to others.
- The owner role requires no `LOGIN` capability.
- Audits clearly distinguish who defines objects from who reads them.
- Migrations can update views without giving analysts DDL privileges.

Keep the owner role minimal: `SELECT` only on needed base tables plus `CREATE` on `reporting`. Never grant `BYPASSRLS` or superuser.

## 10. View Privileges vs. Base-Table Privileges in PostgreSQL

By default, PostgreSQL views follow semantics akin to security definer for underlying relations: base-table permissions are checked as the view owner. Callers need privileges on the view itself and `USAGE` on its schema.

| Principal | Schema `app` | Table `app.orders` | View `reporting.v_order_report` |
|---|---|---|---|
| `report_owner` | `USAGE` | `SELECT` | `OWNER` |
| `report_reader` | `USAGE` not needed for view-only access | No `SELECT` | `SELECT` |
| `analyst_login` | Via `report_reader` | No `SELECT` | `SELECT` via membership |

This matrix reflects the expected setup assuming no extra grants via `PUBLIC` or other role memberships.

### 10.1. Source Schema Need Not Be Opened to View-Only Consumers

When a view in `reporting` queries `app.orders`, readers need `USAGE` on `reporting` and `SELECT` on the view. Under PostgreSQL's default view model, readers do not need direct access to `app.orders`.

If views or functions use non-default security options, consult the docs and test with real accounts.

### 10.2. Ownership Is a Powerful Privilege

A view owner can `ALTER` or `DROP` the view and manage its privileges. Never grant the owner role to reporting users just to let them run `SELECT`.

### 10.3. Audit PUBLIC Grants

A user without a direct `GRANT` can still read a table if access was granted to `PUBLIC` or another inherited role. Revoking from one role does not remove privileges inherited from other sources.

## 11. Auditing Effective Privileges

After applying grants, verify using catalog functions:

~~~sql
SELECT
    has_schema_privilege(
        'report_reader',
        'reporting',
        'USAGE'
    ) AS can_use_reporting_schema,
    has_table_privilege(
        'report_reader',
        'reporting.v_order_report',
        'SELECT'
    ) AS can_read_report_view,
    has_schema_privilege(
        'report_reader',
        'app',
        'USAGE'
    ) AS can_use_app_schema,
    has_table_privilege(
        'report_reader',
        'app.orders',
        'SELECT'
    ) AS can_read_orders;
~~~

In our least-privilege model, expected results are:

| Check | Result |
|---|---|
| `USAGE reporting` | `true` |
| `SELECT reporting.v_order_report` | `true` |
| `USAGE app` | `false` (absent other grants) |
| `SELECT app.orders` | `false` (absent other grants) |

The `has_*_privilege` functions evaluate effective privileges across relevant grant paths. Real results may differ if `PUBLIC` or other role memberships grant additional access.

### 11.1. Testing Queries as the Reader Role

~~~sql
SET ROLE report_reader;

SELECT *
FROM reporting.v_order_report
LIMIT 10;

SELECT *
FROM app.orders;
-- Expected: permission denied if no other privileges exist.

RESET ROLE;
~~~

An even better test is opening a real connection as `analyst_login` from the application or BI tool. `SET ROLE` is handy in admin sessions, yet it does not replace verifying real login settings, role memberships, and database `CONNECT` grants.

### 11.2. Auditing Role Memberships

~~~sql
SELECT
    member.rolname AS member_role,
    granted.rolname AS granted_role
FROM pg_auth_members AS m
JOIN pg_roles AS member
    ON member.oid = m.member
JOIN pg_roles AS granted
    ON granted.oid = m.roleid
WHERE member.rolname = 'analyst_login';
~~~

If `analyst_login` belongs to another role holding `SELECT` on `app.orders`, checking only `report_reader` grants is not enough.

### 11.3. Inspecting PUBLIC and Default Privileges

Use catalog queries or `psql` meta-commands to inspect ACLs. In `psql`:

~~~text
\dp app.*
\dp reporting.*
\dn+
\du+
~~~

`PUBLIC` is a pseudo-role representing every role. Any privilege granted to `PUBLIC` applies to every account in the database.

## 12. Views Filtering Columns and Rows

Views restrict data along two axes:

- **Column projection:** selecting only approved columns.
- **Row predicate:** selecting only in-scope rows.

Example view hiding `email` and `tax_identifier`:

~~~sql
CREATE VIEW reporting.v_customer_directory AS
SELECT
    id AS customer_id,
    display_name AS customer_name
FROM app.customers;
~~~

Unselected columns are omitted from the view's public interface.

### 12.1. Status-Filtering View

~~~sql
CREATE VIEW reporting.v_paid_orders AS
SELECT
    id AS order_id,
    customer_id,
    created_at,
    total_amount
FROM app.orders
WHERE status = 'PAID';
~~~

Readers querying this view see only rows matching the predicate. Still, audit every alternative access path: ensure readers lack privileges on the base table, broader views, or functions returning unfiltered data.

### 12.2. Do Not Rely on a View Alone for Tenant Isolation

A static `WHERE` clause limits a single view's scope. When multiple tenants share a view, the predicate must identify the tenant reliably. Never trust a user-modifiable session variable as tenant authentication proof.

Row-level security, database identities, trusted application contexts, and role design must work together.

## 13. PostgreSQL Row-Level Security and Views

RLS enables row-filtering policies directly on tables:

~~~sql
ALTER TABLE app.orders ENABLE ROW LEVEL SECURITY;
~~~

Illustrative policy comparing a tenant attribute:

~~~sql
CREATE POLICY orders_tenant_policy
ON app.orders
USING (tenant_id = current_setting('app.tenant_id', true)::bigint);
~~~

This policy only illustrates the tenant predicate. In production, verify that the source of `app.tenant_id` is trustworthy. A custom GUC that clients can freely `SET` is not tenant authentication. Context must be set by a trusted backend or controlled identity mechanism, with safe fail-closed behavior when unset.

### 13.1. Whose Identity Evaluates RLS Through a View?

In PostgreSQL's default view mode, base-table permissions and RLS policies are evaluated under the **view owner**. If the view owner is also the table owner, the owner bypasses RLS unless `FORCE ROW LEVEL SECURITY` is enabled on the table. Roles with `BYPASSRLS` also bypass policies.

Therefore, having a `WHERE` clause on a view or enabling RLS on a table does not automatically prove readers are restricted by their own RLS policy.

### 13.2. security_invoker

PostgreSQL 15+ supports:

~~~sql
CREATE VIEW reporting.v_orders_invoker
WITH (security_invoker = true)
AS
SELECT
    id AS order_id,
    tenant_id,
    total_amount
FROM app.orders;
~~~

With `security_invoker = true`, underlying relation permissions and RLS are evaluated as the invoking caller. That means callers need read permissions on the base tables and schemas, which usually conflicts with hiding base tables entirely in a view-only `SELECT` design.

Pick semantics matching your actual security model and test with distinct tenant roles. Never toggle this option blindly just because its name contains “security”.

### 13.3. security_barrier

PostgreSQL supports the `security_barrier` view option:

~~~sql
CREATE VIEW reporting.v_visible_orders
WITH (security_barrier = true)
AS
SELECT
    id AS order_id,
    tenant_id,
    total_amount
FROM app.orders
WHERE is_reportable = true;
~~~

A security barrier forces the DBMS to evaluate the view's predicates before caller-supplied conditions that are not marked `LEAKPROOF` in relevant contexts. This reduces the risk of caller functions leaking filtered rows through side channels.

`security_barrier` does not replace `GRANT`, RLS, function controls, ownership discipline, or tenant checks. It is not an all-in-one security switch.

### 13.4. RLS and Views Must Be Tested Together

Verify at minimum:

- Does the view owner also own the base table?
- Does the owner hold `BYPASSRLS`?
- Has the table enabled RLS and `FORCE ROW LEVEL SECURITY` where required?
- Under which role is the policy evaluated during view queries?
- Does the caller hold direct privileges on the base table?
- Where is tenant context authenticated and set?
- Do any other views or functions bypass this boundary?

## 14. Can Views Allow Writes?

Some simple views are updatable. For instance, a single-table view with simple column projections may permit `UPDATE` depending on the DBMS and query structure. Views using `JOIN`, aggregates, `GROUP BY`, or `DISTINCT` are generally restricted or non-updatable.

Since this lesson builds reporting views, grant `SELECT` only:

~~~sql
GRANT SELECT ON reporting.v_order_report TO report_reader;
~~~

Never grant `INSERT`, `UPDATE`, `DELETE`, `TRUNCATE`, or DDL privileges to reader roles.

### 14.1. WITH CHECK OPTION

For updatable views with predicates, `WITH CHECK OPTION` prevents writes through the view from creating rows that violate the view's predicate:

~~~sql
CREATE VIEW app.v_active_customers AS
SELECT id, display_name, is_active
FROM app.customers
WHERE is_active = true
WITH CHECK OPTION;
~~~

Syntax and support vary by DBMS. `CHECK OPTION` does not turn a view into a full authorization layer; write privileges on both views and tables must still be controlled.

### 14.2. Read-Only Views vs. Read-Only Transactions

Granting `SELECT` on a view restricts object permissions. A read-only transaction is a property of a transaction/connection. A BI tool may open read-only transactions to reduce write risks, yet that never replaces proper `GRANT`s and ownership.

## 15. Protecting View Definitions and Dependencies

A view is part of an internal API. Modifying a view can break downstream consumers.

### 15.1. Do Not Rename Aliases Arbitrarily

If a dashboard relies on `gross_amount`, renaming the alias to `revenue` breaks it. Treat column names, data types, nullability, and grain as a versioned contract.

### 15.2. Backward-Compatible Changes

When adding columns, check whether any consumer relies on `SELECT *`. When changing column types or semantics, consider creating a new versioned view:

- `v_order_report_v1`
- `v_order_report_v2`

Retain `v1` while consumers migrate, then deprecate and drop it on schedule.

### 15.3. Dependencies and Owner Privileges

The owner role needs ongoing privileges on source tables for the view to work. Renaming, dropping, or altering columns on source tables can invalidate views or require coordinated migrations. Never grant DDL on source schemas to readers so they can fix dependencies themselves.

### 15.4. Do Not Put Unsafe Functions Inside Views

Views can invoke functions. If a function runs as `SECURITY DEFINER`, builds dynamic SQL, or produces side effects, the view's security surface widens unexpectedly. Audit function owners, `SECURITY DEFINER`, `search_path`, and `EXECUTE` grants. Never assume every function called inside a view is harmless.

## 16. Default Privileges for New Views

In PostgreSQL, you can configure default privileges for objects created by a specific role in a schema:

~~~sql
ALTER DEFAULT PRIVILEGES
FOR ROLE report_owner
IN SCHEMA reporting
GRANT SELECT ON TABLES TO report_reader;
~~~

Notes:

- Default privileges apply only to objects created by the named role, not automatically to every owner.
- `ON TABLES` covers both tables and views in PostgreSQL.
- If `reporting` might ever hold internal tables, default grants could expose more than intended.
- Default privileges do not retroactively update already-existing objects.
- Role memberships/inheritance and `PUBLIC` grants must still be audited.

If `reporting` holds exclusively approved views, default grants can be convenient. If the schema holds mixed object types, explicit per-view grants offer tighter control.

## 17. Materialized Views and Refresh Privileges

PostgreSQL example:

~~~sql
CREATE MATERIALIZED VIEW reporting.mv_monthly_sales AS
SELECT
    date_trunc('month', created_at)::date AS sales_month,
    COUNT(*) AS order_count,
    SUM(total_amount) AS gross_amount
FROM app.orders
WHERE status = 'PAID'
GROUP BY date_trunc('month', created_at)::date;
~~~

Grant read access:

~~~sql
GRANT SELECT
ON reporting.mv_monthly_sales
TO report_reader;
~~~

`report_reader` does not need `SELECT` on base tables merely to read a populated materialized view, absent other grant paths. Refreshing is a separate operation typically requiring ownership of the materialized view in PostgreSQL; never grant refresh rights to analysts just because they read dashboards.

### 17.1. Refresh Workflow

An operational job can:

1. Connect using an authorized refresh role.
2. Run `REFRESH` on schedule.
3. Log start/end timestamps and status.
4. Monitor failures and data lag.
5. Expose or display the latest refresh timestamp.

### 17.2. Exposing Freshness

When dashboards query materialized views, publish the refresh timestamp via a metadata table or pipeline column so users know how current the data is.

### 17.3. Protecting Materialized Copies

Materialized views can retain sensitive data even after base rows are updated or deleted. Include them in data retention, backup, access control, and deletion workflows.

## 18. Differences Across DBMSs

Granting `SELECT` on views while restricting base tables works across major DBMSs, though permission semantics and mechanics differ.

### 18.1. PostgreSQL

- Standard views default to checking base-table permissions as the view owner.
- Consumers need `SELECT` on the view and `USAGE` on its schema.
- `security_invoker` is supported starting in PostgreSQL 15.
- RLS interacts with view owner, `BYPASSRLS`, and `FORCE ROW LEVEL SECURITY`.
- `security_barrier` enforces predicate evaluation boundaries.
- Materialized views persist results and manage refresh permissions separately.

### 18.2. MySQL and MariaDB

MySQL/MariaDB views support security contexts:

~~~sql
CREATE
    ALGORITHM = UNDEFINED
    SQL SECURITY DEFINER
VIEW reporting.v_order_report AS
SELECT
    o.id AS order_id,
    o.created_at AS order_date,
    o.status AS order_status,
    o.total_amount
FROM app.orders AS o;
~~~

`SQL SECURITY DEFINER` checks base-table access using the definer's privileges; `SQL SECURITY INVOKER` uses the caller's privileges. The default is typically `DEFINER`, though verify your version's docs and view metadata.

Granting view read access:

~~~sql
GRANT SELECT
ON reporting.v_order_report
TO 'analyst'@'%';
~~~

Notes:

- Manage the definer safely; avoid broad DBA accounts as definers.
- Consumers need `SELECT` on the view.
- With `SQL SECURITY INVOKER`, callers need underlying table privileges.
- Verify the definer account exists after backup/restore or migration.
- MySQL/MariaDB have specific rules on view updatability and `CHECK OPTION`.
- Account names include host components; always verify host scoping when granting.

### 18.3. SQL Server

Creating a view:

~~~sql
CREATE VIEW reporting.v_order_report
AS
SELECT
    o.Id AS order_id,
    o.CreatedAt AS order_date,
    c.DisplayName AS customer_name,
    o.Status AS order_status,
    o.TotalAmount AS total_amount
FROM dbo.Orders AS o
JOIN dbo.Customers AS c
    ON c.Id = o.CustomerId;
~~~

Granting access:

~~~sql
GRANT SELECT
ON OBJECT::reporting.v_order_report
TO report_reader;
~~~

SQL Server uses ownership chaining. When a view and its referenced objects share the same owner along an unbroken chain, callers can query the view without direct permissions on the underlying tables. If ownership differs or the query breaks the chain, permissions are checked again. Never assume dynamic SQL or external modules stay inside the chain.

Assign clear owners to schemas and roles. SQL Server also offers module signing and `EXECUTE AS` for specialized designs; never grant `sysadmin` to reporting accounts.

### 18.4. Oracle

Creating a view:

~~~sql
CREATE OR REPLACE VIEW reporting.v_order_report AS
SELECT
    o.id AS order_id,
    o.created_at AS order_date,
    c.display_name AS customer_name,
    o.status AS order_status,
    o.total_amount
FROM app.orders o
JOIN app.customers c
    ON c.id = o.customer_id;
~~~

Granting access:

~~~sql
GRANT SELECT
ON reporting.v_order_report
TO report_reader;
~~~

The view owner needs direct privileges on referenced objects (under Oracle rules, grants used in view definitions must be granted directly to the owner rather than solely through roles). Consumers granted `SELECT` on the view can query within the view's scope.

Oracle supports `WITH READ ONLY` on views when blocking DML through the view. Verify edition/version, direct grants, and object dependencies in your environment.

### 18.5. SQLite

SQLite supports views:

~~~sql
CREATE VIEW v_order_report AS
SELECT
    o.id AS order_id,
    o.created_at AS order_date,
    o.status AS order_status,
    o.total_amount
FROM orders AS o;
~~~

However, SQLite has no server-side user/role or `GRANT`/`REVOKE` model like PostgreSQL, MySQL, SQL Server, or Oracle. File-system permissions and application process isolation serve as the primary boundary. Applications can register an authorizer callback per connection to restrict operations, which is an embedded/application-layer control rather than SQL role security.

SQLite views are generally not natively updatable; `INSTEAD OF` triggers define write behavior if desired. For read-only reporting, control file access, connections, and APIs at the application layer.

## 19. Common Security Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Granting `SELECT` on entire source schema | Readers access unneeded columns/tables | Grant on specific views |
| Using `SELECT *` in views | New columns can leak unexpectedly | List columns explicitly |
| Letting analysts own views | Can `ALTER`/`DROP` or grant access | Use `NOLOGIN` owner role |
| Using superuser as view owner | View runs with overly broad privileges | Dedicated owner, minimal source grants |
| Overlooking `PUBLIC` grants | Every role inherits the grant | Audit and `REVOKE` appropriately |
| Ignoring role memberships | Indirect grants expose base tables | Audit effective privileges |
| Confusing `security_barrier` with authorization | Permissions may still be misconfigured | Enforce proper `GRANT`/RLS/ownership |
| Assuming RLS always runs as the reader | View owner may be the RLS principal | Check `security_invoker` and ownership |
| Trusting client-set session variables for tenant proof | Clients can spoof data scope | Trusted context or verified identity |
| Granting `UPDATE` on reporting views | Consumers may write through updatable views | Grant `SELECT` only |
| Unprotected materialized views containing sensitive data | Stored data copy exposed unexpectedly | Apply grants, retention, and refresh controls |
| View calling unsafe `SECURITY DEFINER` function | Expands privilege surface | Audit function owner, `search_path`, and `EXECUTE` |

## 20. End-to-End Testing with the Reporting Account

Testing must verify more than just query output—it must prove access boundaries hold.

### 20.1. Cases That Must Succeed

- `report_reader` / `analyst_login` connects to the database.
- Account can resolve the `reporting` schema.
- Account can `SELECT` from granted views.
- Filters and aliases match the contract.
- Views expose no sensitive columns.
- Views return expected row counts and grain on fixture data.

### 20.2. Cases That Must Be Denied

- Direct `SELECT` on `app.orders`.
- Direct `SELECT` on `app.customers`.
- `INSERT`/`UPDATE`/`DELETE` on reporting views.
- `CREATE`/`ALTER`/`DROP` on views or tables.
- Granting privileges to other roles.
- Reading ungranted views.
- Accessing unpublished internal schemas.

### 20.3. SQL Verification

~~~sql
-- Run with analyst_login or SET ROLE report_reader
SELECT * FROM reporting.v_order_report LIMIT 5;

-- The following must be denied under the least-privilege model
SELECT * FROM app.orders;
INSERT INTO reporting.v_order_report (...) VALUES (...);
UPDATE reporting.v_order_report SET ...;
DELETE FROM reporting.v_order_report;
~~~

Never run destructive DML in production just to test permissions. Test in a staging/test database or verify via catalog privilege functions.

### 20.4. Verifying Exposed Columns

PostgreSQL:

~~~sql
SELECT
    column_name,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_schema = 'reporting'
  AND table_name = 'v_order_report'
ORDER BY ordinal_position;
~~~

Compare metadata against the expected contract. Confirm `email`, `tax_identifier`, or internal columns did not sneak in.

### 20.5. Reconciling Data

If the view is one row per order:

~~~sql
SELECT
    COUNT(*) AS report_rows,
    COUNT(DISTINCT order_id) AS distinct_orders
FROM reporting.v_order_report;
~~~

Both counts must match when `order_id` is non-NULL and the view is order-grain. Reconcile monetary totals against source tables in the same scope and snapshot.

## 21. Performance of Reporting Views

Views do not automatically accelerate queries. Always inspect the execution plan of `SELECT` statements against the view, not just the view definition.

### 21.1. Base-Table Indexes

Example for queries filtering by status and time:

~~~sql
CREATE INDEX ix_orders_status_created_at
ON app.orders(status, created_at);
~~~

Appropriate indexes depend on predicates, cardinality, data distribution, and DBMS. Never add an index merely because a column appears in a view; inspect real queries and plans.

### 21.2. Predicate Pushdown

Consumer query:

~~~sql
SELECT *
FROM reporting.v_order_report
WHERE order_date >= TIMESTAMPTZ '2026-01-01 00:00:00+00';
~~~

Optimizers can push predicates down through views when safe. However, functions, casts, or certain query structures can inhibit index usage. Check the plan rather than assuming pushdown happens.

### 21.3. Avoid Overly Broad Views

A single mega-view packed with joins, subqueries, window functions, and aggregates is hard to optimize for every dashboard. Split views by grain and use case for clearer plans and tighter purpose-built grants.

### 21.4. Monitor Consumers

When multiple dashboards share a view, a small edit can affect many workloads. Monitor query latency, rows scanned, plan regressions, and downstream consumers before changing view logic.

## 22. Workflow for Deploying and Updating Views

A safe migration workflow:

1. Identify active consumers and current contract.
2. Write the view definition with explicit columns.
3. Grant minimal base-table privileges to the owner.
4. Create/replace the view via migration.
5. Grant `SELECT` to the reader role.
6. Audit effective privileges and memberships.
7. Verify tests pass for reading the view and fail for reading base tables.
8. Verify metadata, grain, NULLs, and aggregates.
9. Inspect execution plans on representative data.
10. Deploy consumers and monitor for errors.

### 22.1. Adding Columns

Adding a new column is usually backward-compatible if consumers select columns explicitly. Consumers using `SELECT *` may break when new columns appear. Never design dashboards relying on undocumented column positions.

### 22.2. Changing Types or Semantics

Changing `NUMERIC` to `FLOAT`, local timestamps to `timestamptz`, or order grain to item grain is a breaking change beyond simple renaming. Use versioned views or coordinated consumer migrations.

### 22.3. Retiring Old Views

Before running `DROP`:

- Check whether any consumer still queries the view.
- Check dependencies from other views.
- Revoke grants cleanly.
- Maintain a rollback or deprecation compatibility window.
- Never drop base tables just because a view replaced direct table queries.

## 23. Complete Example: Providing Read-Only Reporting

Assume base tables already exist in schema `app`. The script below illustrates setting up roles, schema, views, and privileges:

~~~sql
-- 1. Roles
CREATE ROLE report_owner NOLOGIN;
CREATE ROLE report_reader NOLOGIN;
CREATE ROLE analyst_login LOGIN;

-- 2. Schema
CREATE SCHEMA reporting AUTHORIZATION report_owner;

-- 3. Owner may read only the exact source tables
GRANT USAGE ON SCHEMA app TO report_owner;
GRANT SELECT ON app.orders, app.customers TO report_owner;

-- 4. Create views under owner role
SET ROLE report_owner;

CREATE VIEW reporting.v_order_report AS
SELECT
    o.id AS order_id,
    o.created_at AS order_created_at,
    c.display_name AS customer_name,
    o.status AS order_status,
    o.total_amount
FROM app.orders AS o
JOIN app.customers AS c
    ON c.id = o.customer_id;

CREATE VIEW reporting.v_monthly_sales AS
SELECT
    date_trunc('month', o.created_at)::date AS sales_month,
    o.status AS order_status,
    COUNT(*)::bigint AS order_count,
    SUM(o.total_amount)::numeric(16,2) AS gross_amount
FROM app.orders AS o
WHERE o.status IN ('PAID', 'SHIPPED')
GROUP BY
    date_trunc('month', o.created_at)::date,
    o.status;

RESET ROLE;

-- 5. Expose only the views
REVOKE ALL ON SCHEMA reporting FROM PUBLIC;
REVOKE ALL ON reporting.v_order_report,
              reporting.v_monthly_sales
FROM PUBLIC;

GRANT USAGE ON SCHEMA reporting TO report_reader;
GRANT SELECT ON reporting.v_order_report,
                reporting.v_monthly_sales
TO report_reader;

-- 6. Grant reader role to login account
GRANT report_reader TO analyst_login;

-- 7. If CONNECT is not granted via PUBLIC
GRANT CONNECT ON DATABASE reporting_db TO report_reader;
~~~

This example targets a fresh database or test environment where these object names do not yet exist. In production migrations, handle idempotency, existing roles, current ownership, and legacy grants through your migration process rather than blindly re-running `CREATE ROLE`/`CREATE SCHEMA`.

### 23.1. Verification

~~~sql
SELECT
    has_table_privilege(
        'report_reader',
        'reporting.v_order_report',
        'SELECT'
    ) AS can_read_view,
    has_table_privilege(
        'report_reader',
        'app.orders',
        'SELECT'
    ) AS can_read_base_table;
~~~

Expected: `can_read_view = true` and `can_read_base_table = false`, provided no additional access comes from `PUBLIC` or other role memberships.

### 23.2. Querying the Report

~~~sql
SELECT
    sales_month,
    order_status,
    order_count,
    gross_amount
FROM reporting.v_monthly_sales
WHERE sales_month >= DATE '2026-01-01'
ORDER BY sales_month, order_status;
~~~

`analyst_login` queries the published view without needing to know about the internal join between `orders` and `customers`.

## 24. Practice Exercises with Answers

### Exercise 1. Does a standard view store data or a definition?

**Answer:** a standard view stores the query definition; when queried, the DBMS executes that logic against the base tables. A materialized view stores computed results.

### Exercise 2. Why use views for reporting?

**Answer:** views establish a named contract, encapsulate join/filter logic, and allow granting access on curated columns/rows instead of exposing entire base tables.

### Exercise 3. Should reporting views use `SELECT *`?

**Answer:** no. New base-table columns could be exposed unintentionally. List columns and aliases explicitly.

### Exercise 4. Does a view need `ORDER BY` so dashboards receive sorted rows?

**Answer:** consumers must specify `ORDER BY` in their `SELECT`. Views must not be relied upon to guarantee ordering.

### Exercise 5. What is a `NOLOGIN` role used for?

**Answer:** as a group role or object-owning role that cannot log in directly. Individual/service login accounts receive membership as needed.

### Exercise 6. Which privileges does a reader role need to query a view in PostgreSQL?

**Answer:** `USAGE` on the view's schema and `SELECT` on the view, plus `CONNECT` on the database if `CONNECT` is restricted. Under the default view model, callers do not need direct `SELECT` on underlying tables.

### Exercise 7. Why does `report_owner` need `SELECT` on base tables?

**Answer:** PostgreSQL evaluates base-table permissions under the view owner under default semantics. The owner needs source privileges for the view to execute.

### Exercise 8. Should a superuser own reporting views?

**Answer:** no. Use a dedicated `NOLOGIN` role granted only `SELECT` on needed source tables and `CREATE` on the `reporting` schema.

### Exercise 9. Does `USAGE` on a schema grant `SELECT` on tables?

**Answer:** no. `USAGE` allows resolving object names within the schema subject to object privileges; `SELECT` must be granted explicitly.

### Exercise 10. Is `GRANT SELECT ON ALL TABLES IN SCHEMA` always safe?

**Answer:** no. It grants access to all tables and views in that schema. Use it only if every object in the schema is meant to be public; otherwise grant per view.

### Exercise 11. Why audit `PUBLIC`?

**Answer:** privileges granted to `PUBLIC` apply to every role. Revoking from `report_reader` does not remove access still inherited through `PUBLIC`.

### Exercise 12. Why audit role memberships?

**Answer:** an analyst might belong to another role that already holds `SELECT` on base tables. Effective privileges are the union of all grants and ownerships.

### Exercise 13. Can a view filter out an `email` column?

**Answer:** yes. Include only approved columns in the view's `SELECT` list, and verify readers have no alternative path to the table containing `email`.

### Exercise 14. Does a view automatically enforce tenant isolation?

**Answer:** not automatically. You need reliable predicates, RLS, or a proper identity/role model. Never treat a client-modifiable session variable as tenant proof.

### Exercise 15. What does PostgreSQL `security_invoker` do?

**Answer:** starting in PostgreSQL 15, `security_invoker` evaluates base-table permissions and RLS as the caller rather than the view owner. Because callers then need underlying table rights, it is usually unsuitable when hiding base tables completely.

### Exercise 16. Does `security_barrier` replace `GRANT` or RLS?

**Answer:** no. It controls predicate evaluation order around non-leakproof functions; it does not replace object grants or row-level policies.

### Exercise 17. Can views be writable?

**Answer:** some simple views are updatable depending on the DBMS. Views with joins or aggregates are generally restricted. For read-only reporting, grant `SELECT` only.

### Exercise 18. What does `WITH CHECK OPTION` do?

**Answer:** on updatable views with predicates, it prevents writes through the view from creating rows that violate the view's predicate. It does not replace `GRANT` or RLS.

### Exercise 19. When is a materialized view appropriate?

**Answer:** when queries compute heavy aggregates, consumers read repeatedly, and staleness between refreshes is acceptable. Access, refresh schedules, and freshness must be managed.

### Exercise 20. Do readers need refresh privileges on a materialized view?

**Answer:** not if they only read it. Refreshing is a separate operational task granted to a controlled role or job.

### Exercise 21. What does MySQL `SQL SECURITY DEFINER` mean?

**Answer:** underlying table permissions are checked using the definer's account under view semantics. Manage definers carefully and avoid high-privilege admin accounts.

### Exercise 22. What role does SQL Server ownership chaining play?

**Answer:** when a view and its source objects share the same owner along an unbroken chain, callers can query the view without direct permissions on base tables. Chains break across differing owners or dynamic SQL/external modules.

### Exercise 23. Does SQLite have `GRANT SELECT ON VIEW`?

**Answer:** SQLite has no server-side user/role or `GRANT`/`REVOKE` system like server DBMSs. Access is governed primarily by file permissions, process boundaries, and application/authorizer controls.

### Exercise 24. Why inspect view metadata after migrations?

**Answer:** to catch unintended exposed columns, changed aliases, or altered data types and nullability relative to the reporting contract.

### Exercise 25. What must a least-privilege test prove?

**Answer:** the reporting account can connect, read granted views, cannot read base tables or ungranted views, cannot write data, and cannot alter objects or grant privileges.

## 25. Pre-Publish Reporting View Checklist

1. Is the grain of each row explicitly defined?
2. Does the view expose only necessary columns?
3. Are aliases, data types, precision, and nullability stable?
4. Is `SELECT *` avoided and are sensitive columns excluded?
5. Do row predicates match business rules?
6. Are timezone and reporting periods clearly defined?
7. Does the view avoid joins that multiply rows or distort aggregates?
8. Is the view owner a dedicated `NOLOGIN` role?
9. Does the owner hold only minimum required `SELECT` on base tables?
10. Is the owner free of superuser, base-table ownership, and `BYPASSRLS`?
11. Does the reader hold schema `USAGE` and `SELECT` only on approved views?
12. Have `PUBLIC` and role memberships been checked so readers do not inherit base-table `SELECT`?
13. Are unintended DML/DDL privileges absent?
14. Under whose identity is RLS evaluated?
15. Are `security_invoker`/`security_barrier` chosen with full understanding of their semantics?
16. Do any functions inside the view use `SECURITY DEFINER` or side effects?
17. Are sensitive data and freshness controlled for materialized views?
18. Has the real BI/dashboard account been tested end-to-end?
19. Does view metadata still match the contract after migrations?
20. Are consumers and versioning/deprecation plans documented?

## 26. Summary

Views provide an effective publishing layer for reporting. They encapsulate query logic, explicitly define exposed columns and rows, and separate read access from operational base tables.

- **Design views around grain and contracts:** list columns explicitly, keep aliases stable, control NULLs, types, and timezones; avoid `SELECT *`.
- **Separate schemas and roles:** a `NOLOGIN` owner holds minimal read access on base tables; a `NOLOGIN` reader receives `SELECT` only on views; individual/service logins receive reader membership.
- **Distinguish schema vs. object privileges:** `USAGE` is not `SELECT`. Consumers need access on views, while base-table checks follow DBMS view semantics.
- **Audit effective privileges:** account for `PUBLIC`, role memberships, ownership, default privileges, and indirect grants.
- **Understand RLS and security options:** default PostgreSQL views check base tables as the owner; `security_invoker` shifts evaluation to the caller and usually requires base-table access; `security_barrier` does not replace `GRANT`/RLS.
- **Read-only means `SELECT` only:** never grant DML or DDL to reporting roles. Manage materialized view refreshes separately.
- **Test like a security contract:** verify real accounts can query views while failing on base tables, out-of-scope data, and write operations.
- **Manage changes intentionally:** aliases, grain, types, and nullability are contracts relied upon by dashboards and BI consumers.

A clean deployment flow is **business tables → minimal owner role → reporting view → reader role → effective privilege audit → consumer testing**. When every layer holds only the privileges it truly needs, reports stay consistent without opening the entire operational schema to readers.
