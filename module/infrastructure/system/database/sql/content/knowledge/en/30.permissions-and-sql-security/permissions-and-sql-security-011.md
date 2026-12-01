# Row, Column, and View Protection Policies by DBMS Capability

A customer-management application may store names, emails, tax IDs, and order history inside the same database. Support staff need to see names and emails for customers they assist; reporting only needs names and totals; and each customer may only view orders belonging to their own tenant.

If you only grant `SELECT` on the entire table, users can see more rows and columns than their job requires. If you only create a filtering view while leaving direct access to the base table open, that filter can be bypassed. Therefore, data protection requires coordinating multiple layers:

- **Object privileges:** who may `SELECT`, `INSERT`, `UPDATE`, `DELETE`, or `EXECUTE`.
- **Column privileges:** which columns a user may read or modify.
- **Row policies:** which rows a user may view or alter.
- **Views:** expose a curated data interface with selected columns, renames, calculations, or row filters.
- **Identity and context:** how the database identifies the caller via roles, session context, or application context.

The lesson **"Row, Column, and View Protection Policies by DBMS Capability"** belongs to the **Permissions and Secure SQL** chapter of the **Database SQL** module. The primary hands-on section uses **PostgreSQL 15+** to explain `GRANT`, column privileges, Row-Level Security (RLS), `USING`, `WITH CHECK`, `FORCE ROW LEVEL SECURITY`, `security_invoker`, and `security_barrier`. Later sections compare **SQL Server RLS, MySQL views/column grants, Oracle VPD/`DBMS_RLS`, and SQLite's security limits**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish privileges at database/schema/table/column/view/routine levels from row-filtering policies.
2. Apply the principle of **least privilege**: granting only the rights required for each role.
3. Use `GRANT`/`REVOKE` to restrict `SELECT` or `UPDATE` columns when supported by the DBMS.
4. Create views exposing safe column subsets and understand why views are not automatically security boundaries.
5. Configure PostgreSQL RLS using `CREATE POLICY`, `USING`, and `WITH CHECK`.
6. Distinguish existing-row policies from new-row checks during `INSERT`/`UPDATE`.
7. Understand `FORCE ROW LEVEL SECURITY`, table owners, superusers, and `BYPASSRLS`.
8. Distinguish view-owner privileges from caller privileges via `security_invoker`.
9. Explain what level of predicate-evaluation ordering `security_barrier` protects.
10. Test permissions using exact application roles, including denied row and column accesses.
11. Compare RLS, column privileges, views, dynamic masking, and VPD across RDBMSs.
12. Avoid trusting user-set session variables as proof of tenant authentication.
13. Design permissions for multi-tenant apps, connection pools, and safe dynamic SQL.

## 2. Data Protection Has Multiple Layers

Suppose a `customers` table has `customer_id`, `tenant_id`, `display_name`, `email`, `tax_id`, and `internal_note`. An `orders` table has `order_id`, `tenant_id`, `customer_id`, `amount`, `status`, and `internal_note`.

There are three independent questions:

1. **Which rows?** Tenant 10 users only see tenant 10 rows.
2. **Which columns?** Public users only see `display_name`, never `email` or `tax_id`.
3. **Through which interface?** The application reads a designed view rather than the base table containing internal notes.

~~~text
              Identity / role
                      |
                      v
               Object privileges
                SELECT / UPDATE
                      |
                      v
               Column privileges
             customer_id, display_name
                      |
                      v
                  Row policies
                tenant_id = 10
                      |
                      v
                     VIEW
           exposes only needed data
                      |
                      v
                  Application
~~~

This is a layered view. Within each DBMS, evaluation order and privilege-check details vary; not every database supports every layer natively.

### 2.1. Privileges and Policies Do Not Replace One Another

| Mechanism | Question addressed | Example |
| --- | --- | --- |
| `GRANT SELECT` | May the role read the object? | Allow `report_reader` to read reporting tables |
| Column privilege | Which columns may the role read/edit? | Read only `customer_id`, `display_name` |
| Row-Level Security | Which rows may the role see or affect? | `tenant_id` matches session tenant |
| View | Which data interface is exposed? | Hide `tax_id` and `internal_note` |
| Data masking/redaction | How are displayed values masked? | Return email in masked form |
| Transactions/constraints | Is written data valid? | `FK`, `CHECK`, `UNIQUE` |

**Masking does not imply access control**, and **views do not automatically replace RLS**. You must understand how the DBMS checks base-table privileges when reading a view.

## 3. Least Privilege and Privilege Categories

Principle of **least privilege**: a role receives only the permissions required for its job.

| Role | Appropriate permissions |
| --- | --- |
| `customer_reader` | Read public view, only rows of its own tenant |
| `support_agent` | Read name/email and update selected support fields |
| `finance_reader` | Read published aggregated finance views |
| `app_writer` | Call business routines to update orders |
| `migration_owner` | Manage schemas/DDL, never used as an app runtime account |
| `audit_reader` | Read audit data within authorized scope |

Never grant `SUPERUSER`, `db_owner`, schema `ALTER`, or full-table read rights to a regular API account merely to reduce permission errors.

### 3.1. GRANT and REVOKE

~~~sql
GRANT SELECT ON some_table TO report_reader;
REVOKE SELECT ON some_table FROM report_reader;
~~~

Privileges can come from multiple sources: direct grants to a user/role, inherited role memberships, grants to `PUBLIC`, object ownership or special system privileges, ownership chaining, or routine/view execution contexts.

Consequently, **revoking a direct grant does not necessarily remove access if the role still inherits privileges from another role**. Security audits must trace all grant paths and role memberships.

### 3.2. Roles and Users Differ Across RDBMSs

PostgreSQL uses roles for both login users and permission groups; SQL Server separates server logins and database users/roles; MySQL uses `user@host` accounts; Oracle uses users and roles. Never port `CREATE ROLE` commands verbatim across engines.

## 4. Column-Level Privileges

A table can hold both public data and sensitive fields. **Column-level privileges** allow granting access on a specific subset of columns when supported by the DBMS.

~~~text
app_reader:
  SELECT customer_id, display_name

support_reader:
  SELECT customer_id, display_name, email

Regular app roles:
  no SELECT on tax_id, internal_note
~~~

### 4.1. Column Privileges Differ From Masking Values

- **No SELECT on `tax_id`:** querying that column directly is denied.
- **Has SELECT on `tax_id`, but value is masked:** the query is permitted, yet returned output is obfuscated per system rules.

Column privileges are **authorization**; masking/redaction controls data presentation. Some engines support dynamic data masking, yet privileged users or indirect query predicates can still infer or read true values.

## 5. Views for Exposing a Column Subset

~~~sql
CREATE VIEW v_customer_directory AS
SELECT customer_id, display_name
FROM customers;

GRANT SELECT ON v_customer_directory TO customer_reader;
~~~

The view exposes only `customer_id` and `display_name`. However, if `customer_reader` still holds direct `SELECT` on `customers`, it can bypass the view. Revoke base-table access or design privileges per DBMS mechanics.

A row-filtering view has the same limitation:

~~~sql
CREATE VIEW v_active_customers AS
SELECT customer_id, display_name
FROM customers
WHERE is_active = TRUE;
~~~

The view restricts rows **through the view**. If users can still `SELECT` `customers`, they can read inactive customers directly.

A view becomes a reliable access layer only when users lack unintended broader access to source tables, view/source-table privilege semantics are properly understood, and row conditions are backed by database policies where needed.

### 5.1. A View Is Not a Copy of Data

A standard view stores a `SELECT` definition. When base tables change, subsequent reads reflect source data as of the query snapshot. Views can rename columns, limit columns/rows, and encapsulate calculations; they do not by default create an isolated security snapshot.

## 6. PostgreSQL: Preparing Multi-Tenant Data

The practice section uses PostgreSQL 15+. Goals:

- Tenant 10 and tenant 20 have separate customers and orders.
- Each tenant role sees only rows mapped to its tenant.
- Tenant 10's support role can also read email.
- Views expose only selected columns.
- RLS protects tables even under direct queries.

### 6.1. Create Roles and Schemas

Run as an admin account on a **learning database**. Do not reuse these role names if they already exist.

~~~sql
CREATE ROLE data_owner NOLOGIN;
CREATE ROLE security_owner NOLOGIN;
CREATE ROLE view_owner NOLOGIN;

CREATE ROLE tenant10_login LOGIN;
CREATE ROLE tenant20_login LOGIN;
CREATE ROLE tenant10_support_login LOGIN;

CREATE SCHEMA secure_demo AUTHORIZATION data_owner;
CREATE SCHEMA security AUTHORIZATION security_owner;

REVOKE CREATE ON SCHEMA security FROM PUBLIC;

GRANT USAGE ON SCHEMA secure_demo
TO tenant10_login, tenant20_login, tenant10_support_login, view_owner;

GRANT USAGE ON SCHEMA security
TO tenant10_login, tenant20_login, tenant10_support_login, view_owner;
~~~

Each `LOGIN` role is a separate database identity per tenant. This lesson omits passwords; administrators provision credentials per environment policy. `NOLOGIN` roles own objects and are not application accounts.

### 6.2. Create Customers and Orders Tables

~~~sql
CREATE TABLE secure_demo.customers (
    tenant_id     INTEGER NOT NULL,
    customer_id   INTEGER NOT NULL,
    display_name  TEXT NOT NULL,
    email         TEXT,
    tax_id        TEXT,
    internal_note TEXT,
    PRIMARY KEY (tenant_id, customer_id)
);

CREATE TABLE secure_demo.orders (
    order_id      INTEGER PRIMARY KEY,
    tenant_id     INTEGER NOT NULL,
    customer_id   INTEGER NOT NULL,
    amount_vnd    NUMERIC(14,2) NOT NULL CHECK (amount_vnd >= 0),
    status        TEXT NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    internal_note TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES secure_demo.customers(tenant_id, customer_id)
);

ALTER TABLE secure_demo.customers OWNER TO data_owner;
ALTER TABLE secure_demo.orders OWNER TO data_owner;
~~~

The composite foreign key **(tenant_id, customer_id)** prevents tenant 10's order from referencing tenant 20's `customer_id`. RLS is still required to restrict row visibility and writes; the FK enforces referential integrity only.

### 6.3. Load Data Before Enabling RLS

~~~sql
INSERT INTO secure_demo.customers
    (tenant_id, customer_id, display_name, email, tax_id, internal_note)
VALUES
    (10, 1, 'An Nguyen', 'an@example.test', 'TAX-10-A', 'VIP account'),
    (10, 2, 'Binh Tran', 'binh@example.test', 'TAX-10-B', 'Call after 5pm'),
    (20, 1, 'Chi Le', 'chi@example.test', 'TAX-20-C', 'Review pending');

INSERT INTO secure_demo.orders
    (order_id, tenant_id, customer_id, amount_vnd, status, internal_note)
VALUES
    (1001, 10, 1, 120000, 'PAID', 'Priority shipment'),
    (1002, 10, 2,  50000, 'NEW',  'Check address'),
    (2001, 20, 1, 250000, 'PAID', 'Internal fraud review');
~~~

Verify under the admin account:

~~~sql
SELECT tenant_id, customer_id, display_name
FROM secure_demo.customers
ORDER BY tenant_id, customer_id;

SELECT order_id, tenant_id, amount_vnd, status
FROM secure_demo.orders
ORDER BY order_id;
~~~

The seeding admin account sees both tenants. After enabling RLS, test using **actual application login roles**, never drawing conclusions from superuser output.

## 7. PostgreSQL: Column-Level GRANT

Revoke broad grants from `PUBLIC` (if present) and grant only required columns:

~~~sql
REVOKE ALL ON secure_demo.customers FROM PUBLIC;
REVOKE ALL ON secure_demo.orders FROM PUBLIC;

GRANT SELECT (
    tenant_id,
    customer_id,
    display_name
)
ON secure_demo.customers
TO tenant10_login, tenant20_login;

GRANT SELECT (
    tenant_id,
    customer_id,
    display_name,
    email
)
ON secure_demo.customers
TO tenant10_support_login;

GRANT SELECT, INSERT, UPDATE, DELETE
ON secure_demo.orders
TO tenant10_login, tenant20_login, tenant10_support_login;

GRANT UPDATE (display_name)
ON secure_demo.customers
TO tenant10_support_login;
~~~

Expected result:

- Tenant logins can read `tenant_id`, `customer_id`, `display_name`.
- Support login can also read `email` and update `display_name`.
- None of the example roles can read `tax_id` or `internal_note`.

### 7.1. Table-Level GRANT Warning

~~~sql
GRANT SELECT ON secure_demo.customers TO tenant10_login;
~~~

Granting table-wide SELECT as above overrides the intended column restriction. **Do not grant table-level SELECT to a role meant to be column-restricted**, unless another design intentionally requires it.

Privileges can also arrive via role membership, `PUBLIC`, or ownership. Evaluate the **union of all effective privileges**, not just a single GRANT statement.

### 7.2. Column Privileges Do Not Filter Rows

The `tenant10` role can SELECT `display_name`, yet without RLS it could still read `display_name` across **every tenant**. Column privileges and row policies govern two orthogonal dimensions.

## 8. PostgreSQL: Mapping Database Identity to Tenant

Policies must know which tenant belongs to the current session. This example uses **a dedicated database login per tenant** and maps **`session_user`** to a tenant.

~~~sql
CREATE TABLE security.role_tenants (
    login_role NAME PRIMARY KEY,
    tenant_id  INTEGER NOT NULL
);

ALTER TABLE security.role_tenants OWNER TO security_owner;

INSERT INTO security.role_tenants(login_role, tenant_id)
VALUES
    ('tenant10_login', 10),
    ('tenant20_login', 20),
    ('tenant10_support_login', 10);
~~~

Function to look up the login's tenant:

~~~sql
CREATE FUNCTION security.current_tenant_id()
RETURNS INTEGER
LANGUAGE SQL
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, security
AS $$
    SELECT rt.tenant_id
    FROM security.role_tenants AS rt
    WHERE rt.login_role = session_user;
$$;

ALTER FUNCTION security.current_tenant_id()
OWNER TO security_owner;

REVOKE ALL ON FUNCTION security.current_tenant_id() FROM PUBLIC;

GRANT EXECUTE ON FUNCTION security.current_tenant_id()
TO tenant10_login, tenant20_login, tenant10_support_login, view_owner;
~~~

Explanation:

- **`session_user`** is the initial login identity of the connection, unlike `current_user`, which changes during `SET ROLE` or inside `SECURITY DEFINER`.
- The `SECURITY DEFINER` function reads the mapping table with owner rights.
- `search_path` is pinned and schema `security` denies `PUBLIC` object creation, reducing search-path spoofing risk.
- The function returns `NULL` if a login is unmapped; comparing `tenant_id` to `NULL` never yields TRUE, so the policy exposes zero rows.
- Grant `EXECUTE` only to roles that need the function.

**This models the per-tenant database-login pattern.** If an app uses one shared login, `session_user` is identical across all requests and cannot distinguish tenants on its own. In that case you need a context set from an authenticated identity under tight controls; never treat user-settable variables as authentication proof.

## 9. PostgreSQL: Enabling Row-Level Security

**Row-Level Security (RLS)** lets the database restrict which rows a role can view or modify.

~~~sql
ALTER TABLE secure_demo.customers ENABLE ROW LEVEL SECURITY;
ALTER TABLE secure_demo.orders ENABLE ROW LEVEL SECURITY;

ALTER TABLE secure_demo.customers FORCE ROW LEVEL SECURITY;
ALTER TABLE secure_demo.orders FORCE ROW LEVEL SECURITY;
~~~

- **ENABLE ROW LEVEL SECURITY** turns on policy checks for the table.
- **FORCE ROW LEVEL SECURITY** subjects the table owner to policies in normal cases too.
- **Superusers** and roles with **`BYPASSRLS`** still bypass RLS.
- If RLS is enabled with no matching policy, the default behavior is **default deny**: zero rows are allowed by policy.

### 9.1. Create Per-Tenant Policies

~~~sql
CREATE POLICY customers_tenant_isolation
ON secure_demo.customers
AS PERMISSIVE
FOR ALL
TO PUBLIC
USING (
    tenant_id = security.current_tenant_id()
)
WITH CHECK (
    tenant_id = security.current_tenant_id()
);

CREATE POLICY orders_tenant_isolation
ON secure_demo.orders
AS PERMISSIVE
FOR ALL
TO PUBLIC
USING (
    tenant_id = security.current_tenant_id()
)
WITH CHECK (
    tenant_id = security.current_tenant_id()
);
~~~

The policies target **TO PUBLIC** so they also apply when queried via `view_owner` later; the mapping function reads `session_user`, not the view owner. Unmapped roles receive `NULL` and see zero rows.

In production, you can target specific roles instead of `PUBLIC`, provided you include every role participating in queries—including `view_owner` if views run with owner rights.

### 9.2. USING and WITH CHECK Differ

| Clause | What does it check? | Used during |
| --- | --- | --- |
| `USING` | Can existing rows be seen or targeted? | `SELECT`, `DELETE`, `UPDATE` and applicable contexts |
| `WITH CHECK` | Does the new row after `INSERT`/`UPDATE` satisfy policy? | `INSERT` and new values of `UPDATE` |

Examples:

- Tenant 10's role `SELECT`s only tenant 10 rows.
- `UPDATE` targets only tenant 10 rows visible to the role.
- `INSERT`ing a tenant 20 row is blocked because the new row fails `WITH CHECK`.
- `UPDATE`ing `tenant_id` from 10 to 20 is blocked because the post-update row fails `WITH CHECK`.

**`USING` does not replace `WITH CHECK`.** Checking only existing rows without checking new rows lets users attempt moving rows to another tenant via `UPDATE` if no constraint prevents it.

### 9.3. Separate Policies Per Command

~~~sql
CREATE POLICY orders_read_tenant
ON secure_demo.orders
FOR SELECT
TO tenant10_login, tenant20_login
USING (tenant_id = security.current_tenant_id());

CREATE POLICY orders_insert_tenant
ON secure_demo.orders
FOR INSERT
TO tenant10_login, tenant20_login
WITH CHECK (tenant_id = security.current_tenant_id());
~~~

This is an **alternative pattern** to the `FOR ALL` policy above; do not stack it on top of the earlier policy without evaluating how they combine. Separating read, insert, update, and delete policies can make reviews clearer.

## 10. Rules for Combining Multiple RLS Policies

PostgreSQL has two policy types:

- **PERMISSIVE:** applicable policies combine using logical **OR**.
- **RESTRICTIVE:** applicable policies combine using logical **AND**.

Example:

~~~text
Policy A (PERMISSIVE): tenant_id = current_tenant
Policy B (PERMISSIVE): is_public = TRUE

Allowed condition:
  tenant_id = current_tenant OR is_public = TRUE
~~~

If a second policy must add a mandatory constraint, use `RESTRICTIVE`:

~~~text
Tenant policy (PERMISSIVE):
  tenant_id = current_tenant

Published policy (RESTRICTIVE):
  published = TRUE

Final condition:
  tenant_id = current_tenant AND published = TRUE
~~~

A restrictive policy does not grant access on its own when no permissive policy applies. Always test combined policies rather than reading each `WHERE` in isolation.

## 11. Testing PostgreSQL With Exact Roles

**Never test RLS solely as superuser or table owner.** Those privileged roles can bypass policies.

### 11.1. Grant Schema and Table Privileges

~~~sql
GRANT USAGE ON SCHEMA secure_demo
TO tenant10_login, tenant20_login, tenant10_support_login;

GRANT SELECT, INSERT, UPDATE, DELETE
ON secure_demo.orders
TO tenant10_login, tenant20_login, tenant10_support_login;
~~~

For `customers`, column privileges were already granted in section 7; do not grant table-wide `SELECT`.

### 11.2. Connect as tenant10_login

Open a **new connection** with `tenant10_login`'s database credentials:

~~~sql
SELECT session_user, current_user;

SELECT order_id, tenant_id, amount_vnd, status
FROM secure_demo.orders
ORDER BY order_id;
~~~

Result contains only orders **1001 and 1002**, with `tenant_id = 10`.

~~~sql
SELECT customer_id, tenant_id, display_name
FROM secure_demo.customers
ORDER BY customer_id;
~~~

Only **An Nguyen** and **Binh Tran** appear.

### 11.3. Connect as tenant20_login

~~~sql
SELECT order_id, tenant_id, amount_vnd, status
FROM secure_demo.orders
ORDER BY order_id;
~~~

Only order **2001**, `tenant_id = 20`, is visible.

### 11.4. Test Accessing an Ungranted Column

While connected as `tenant10_login`:

~~~sql
SELECT tax_id
FROM secure_demo.customers;
~~~

The query must be denied because the role lacks `SELECT` on `tax_id`.

### 11.5. Test Writing to Another Tenant

~~~sql
INSERT INTO secure_demo.orders
    (order_id, tenant_id, customer_id, amount_vnd, status)
VALUES
    (1010, 20, 1, 10000, 'NEW');
~~~

When run as `tenant10_login`, `WITH CHECK` must reject the insert because the new row belongs to tenant 20.

~~~sql
UPDATE secure_demo.orders
SET tenant_id = 20
WHERE order_id = 1001;
~~~

Row 1001 belongs to tenant 10 and the new value is tenant 20, so the policy rejects it.

### 11.6. Special Roles

| Role | Can bypass RLS? |
| --- | --- |
| Regular role covered by policy | No, restricted by policy |
| Default table owner | Usually bypasses RLS |
| Table owner with `FORCE RLS` | Subject to policy, barring special privilege exceptions |
| Superuser | Bypasses |
| Role with `BYPASSRLS` | Bypasses |

**`FORCE ROW LEVEL SECURITY` does not restrict superusers.** Administrative/migration accounts must be protected and never used for application queries.

## 12. PostgreSQL Views: Owner vs. Caller Privileges

Views are an important interface, yet you must understand **whose privileges apply to underlying tables when selecting a view**.

### 12.1. Default Views Use Owner Privileges

Normally, access to a view's source tables is checked against the **view owner**. This lets a role `SELECT` a view without holding direct `SELECT` on the entire base table.

Create a view exposing only selected columns:

~~~sql
CREATE VIEW secure_demo.v_customer_public
WITH (security_barrier = true)
AS
SELECT tenant_id, customer_id, display_name
FROM secure_demo.customers;
~~~

Assign owner and privileges:

~~~sql
GRANT SELECT (
    tenant_id,
    customer_id,
    display_name
)
ON secure_demo.customers
TO view_owner;

ALTER VIEW secure_demo.v_customer_public
OWNER TO view_owner;

GRANT SELECT ON secure_demo.v_customer_public
TO tenant10_login, tenant20_login;
~~~

The view owner needs read privileges on the columns referenced by the view. Callers only need `SELECT` on the view. In this example, `tax_id`, `email`, and `internal_note` are omitted from the public view.

### 12.2. RLS Through Default Views

With a default view, privileges and RLS on base tables are checked against the **view owner**. If the view owner is also the table owner or holds `BYPASSRLS`, rows could bypass RLS depending on `FORCE RLS` configuration.

When using views as a security layer:

1. Choose a dedicated view owner, never a superuser.
2. Never grant `BYPASSRLS` to the view owner.
3. Avoid making the view owner the table owner unless intentional; or enable `FORCE RLS` and audit policies.
4. Design policies that work correctly in the view owner's context.
5. Test with real tenant logins.

### 12.3. security_invoker in PostgreSQL 15+

~~~sql
CREATE VIEW secure_demo.v_customer_invoker
WITH (
    security_invoker = true,
    security_barrier = true
)
AS
SELECT tenant_id, customer_id, display_name
FROM secure_demo.customers;
~~~

With **`security_invoker = true`**, underlying table access is checked against the **view caller**; RLS is likewise evaluated under the caller per corresponding mechanics. The caller needs appropriate `SELECT` privileges on the base-table columns used by the view.

| Mode | Base-table privilege check | Base-table RLS |
| --- | --- | --- |
| Default view | View owner | Evaluated as view owner |
| `security_invoker = true` | Caller | Evaluated as caller |

`security_invoker` is helpful when a view must respect caller rights, though it does not grant base-table privileges itself. If a caller only holds `SELECT` on the view and lacks base-table rights, querying an invoker view will fail.

### 12.4. security_barrier Is Not GRANT or RLS

**`security_barrier = true`** influences how PostgreSQL optimizes and evaluates view predicates, preventing certain caller-supplied predicates or non-leakproof functions from running ahead of view filters and leaking rows via side channels.

It **does not restrict tenants**, hide columns, replace `SELECT` privileges, or replace RLS. Treat it as an optimizer safety property for views, not a complete access-control policy.

## 13. Combining Views, Column Privileges, and RLS

~~~text
Role tenant10_login
   |
   +-- SELECT on v_customer_public
   |
   +-- No SELECT on tax_id
   |
   +-- RLS allows only tenant_id = 10
   |
   +-- View exposes only customer_id/display_name
~~~

A separate view for support can expose email:

~~~sql
CREATE VIEW secure_demo.v_customer_support
WITH (security_barrier = true)
AS
SELECT tenant_id, customer_id, display_name, email
FROM secure_demo.customers;

ALTER VIEW secure_demo.v_customer_support
OWNER TO view_owner;

GRANT SELECT (
    tenant_id,
    customer_id,
    display_name,
    email
)
ON secure_demo.customers
TO view_owner;

GRANT SELECT ON secure_demo.v_customer_support
TO tenant10_support_login;
~~~

`tenant10_support_login` is mapped to tenant 10 in `role_tenants`. When connected under this role, the view returns emails for tenant 10 customers per policy.

Never create an all-columns view and rely on the application to hide fields. If an API runs `SELECT *` from a view containing `tax_id`/`internal_note` and merely omits those two fields during serialization, sensitive data has already crossed into the application tier. Restrict projection at the database itself.

## 14. Application Context and Tenant-Spoofing Risks

A common multi-tenant pattern sets `tenant_id` in session context:

~~~sql
SELECT set_config('app.tenant_id', '10', false);
~~~

And the policy reads:

~~~sql
tenant_id = current_setting('app.tenant_id', true)::INTEGER
~~~

However, **a PostgreSQL custom setting does not prove the caller belongs to that tenant**. If a user can run arbitrary SQL on the connection, they can change `app.tenant_id` to another tenant. A sufficiently privileged SQL injection can also manipulate context.

### 14.1. When Can Session Context Be Used?

It can be part of a design when:

- End users cannot connect directly and cannot submit arbitrary SQL.
- Middleware authenticates identity before resolving the tenant.
- The connection pool sets the exact context before each request and resets on return.
- Users cannot influence the context-setting statement.
- SQL injection and cross-tenant tests are enforced.
- A clear trust boundary separates application and database.

If the database itself must authenticate tenants by login, per-tenant login/role mapping is clearer.

### 14.2. Connection Pools

~~~text
Request tenant 10 → connection A → set context 10
Request tenant 20 → connection A → set context 20
~~~

If the second request forgets to update or reset context, tenant 20 inherits tenant 10's context. Always set context upon borrowing a connection, never trust leftover state, reset state upon returning the connection, and test cross-tenant connection reuse.

**Seeing the right session variable in one query does not prove a connection pool is safe.**

## 15. SQL Server: Row-Level Security With Security Policies

SQL Server provides **Row-Level Security** via:

- An inline table-valued function acting as a security predicate.
- A security policy binding the predicate to a table.
- **Filter predicates** filtering rows during reads, updates, and deletes.
- **Block predicates** blocking writes that violate policy.

### 15.1. Predicate Based on SESSION_CONTEXT

SQL Server 2016+ example:

~~~sql
CREATE SCHEMA Security;
GO

CREATE FUNCTION Security.fn_tenant_access(
    @TenantId INT
)
RETURNS TABLE
WITH SCHEMABINDING
AS
RETURN
    SELECT 1 AS fn_securitypredicate_result
    WHERE @TenantId =
        TRY_CONVERT(INT, SESSION_CONTEXT(N'tenant_id'));
GO
~~~

If context is unset or fails integer conversion, the predicate is not TRUE and zero rows pass.

### 15.2. Attaching the Security Policy

~~~sql
CREATE SECURITY POLICY Security.TenantPolicy
ADD FILTER PREDICATE
    Security.fn_tenant_access(TenantId)
    ON dbo.Orders,
ADD BLOCK PREDICATE
    Security.fn_tenant_access(TenantId)
    ON dbo.Orders AFTER INSERT,
ADD BLOCK PREDICATE
    Security.fn_tenant_access(TenantId)
    ON dbo.Orders BEFORE UPDATE,
ADD BLOCK PREDICATE
    Security.fn_tenant_access(TenantId)
    ON dbo.Orders AFTER UPDATE
WITH (STATE = ON);
GO
~~~

- **FILTER PREDICATE:** users see/affect only rows permitted by the predicate for corresponding operations.
- **AFTER INSERT:** checks rows after `INSERT`.
- **BEFORE UPDATE:** guards existing rows being updated.
- **AFTER UPDATE:** checks post-update state to block transferring a row to another tenant.

Filter and block predicates serve distinct roles. Never add only a filter predicate and assume all `INSERT`/`UPDATE` paths are automatically blocked for wrong tenants.

### 15.3. Setting Session Context

A trusted application layer sets:

~~~sql
EXEC sys.sp_set_session_context
    @key = N'tenant_id',
    @value = 10;
~~~

Then:

~~~sql
SELECT OrderId, TenantId, Amount
FROM dbo.Orders;
~~~

The database applies the security policy to the table. **`SESSION_CONTEXT` does not authenticate users on its own**: if a principal can run arbitrary SQL and alter context, they can spoof tenants. Values must come from a trusted auth tier and sessions must be controlled.

The **`@read_only = 1`** option prevents modifying that key for the remainder of the logical connection. Connection pools must be designed accordingly—never reuse a context-locked connection for another tenant.

### 15.4. Column-Level Permissions in SQL Server

~~~sql
GRANT SELECT
ON OBJECT::dbo.Customers (CustomerId, DisplayName)
TO app_reader;

GRANT UPDATE (DisplayName)
ON OBJECT::dbo.Customers
TO support_agent;
~~~

If a role holds table-wide `SELECT` via another grant, the column restriction stops enforcing the intended limit. Check effective privileges, memberships, and ownership.

### 15.5. Views and Dynamic Data Masking

~~~sql
CREATE VIEW dbo.v_customer_public
AS
SELECT CustomerId, DisplayName
FROM dbo.Customers;
GO

GRANT SELECT ON dbo.v_customer_public TO app_reader;
~~~

SQL Server also provides **Dynamic Data Masking (DDM)**:

~~~sql
-- Pattern on an existing table; requires ALTER permission.
ALTER TABLE dbo.Customers
ALTER COLUMN Email
ADD MASKED WITH (FUNCTION = 'email()');
~~~

DDM masks values in query results for principals lacking `UNMASK`, yet **is not a strong security boundary replacing `SELECT` privileges**. Users can still infer values via filter predicates or other paths if granted table access, and privileged principals see real values.

## 16. MySQL: Column Privileges and Views Instead of Native RLS

MySQL supports **column-level privileges** and **view security**, yet lacks a native Row-Level Security feature equivalent to PostgreSQL `CREATE POLICY` or SQL Server Security Policies.

### 16.1. Column-Level Grants

~~~sql
GRANT SELECT (customer_id, display_name)
ON sales_db.customers
TO 'app_reader'@'%';

GRANT SELECT (customer_id, display_name, email)
ON sales_db.customers
TO 'support_agent'@'%';
~~~

Account `app_reader` can read only the listed columns provided no broader grant exists from another source.

### 16.2. Tenant-Specific Views

~~~sql
CREATE DEFINER = 'view_owner'@'localhost'
SQL SECURITY DEFINER
VIEW sales_db.v_tenant10_orders AS
SELECT order_id, tenant_id, amount, status
FROM sales_db.orders
WHERE tenant_id = 10;
~~~

Grant privilege:

~~~sql
GRANT SELECT
ON sales_db.v_tenant10_orders
TO 'tenant10_reader'@'%';
~~~

With **`SQL SECURITY DEFINER`**, access to underlying tables is checked against the definer per MySQL rules. View readers do not necessarily need direct `SELECT` on the base table.

This is a fixed view for tenant 10, not a dynamic policy resolving each request's tenant automatically. Creating one view per tenant scales object counts and migrations linearly with tenant count.

### 16.3. SQL SECURITY INVOKER

~~~sql
CREATE
    SQL SECURITY INVOKER
VIEW sales_db.v_order_summary AS
SELECT order_id, tenant_id, amount, status
FROM sales_db.orders;
~~~

With `INVOKER`, underlying table privileges are checked against the caller; callers need appropriate rights on the queried tables and columns.

### 16.4. WITH CHECK OPTION Is Not RLS

~~~sql
CREATE VIEW sales_db.v_tenant10_open_orders AS
SELECT order_id, tenant_id, amount, status
FROM sales_db.orders
WHERE tenant_id = 10
  AND status = 'NEW'
WITH CASCADED CHECK OPTION;
~~~

For updatable views, **`CHECK OPTION`** ensures writes through the view produce rows satisfying the view's condition. However, it is not general RLS, does not stop users with direct `UPDATE` on the base table from bypassing the view, and does not authenticate tenant identity.

### 16.5. Multi-Tenant Design in MySQL

You can use separate database accounts and per-tenant views, or an application layer verifying tenant identity alongside restricted table privileges. If relying on session variables or view predicates tied to caller-supplied values, strictly control trusted sources. **Lacking native RLS does not mean `WHERE tenant_id` alone is automatically safe.**

## 17. Oracle: VPD / Virtual Private Database

Oracle provides **Virtual Private Database (VPD)**, also called **Fine-Grained Access Control (FGAC)**, through the **`DBMS_RLS`** package. The database automatically appends predicates to queries via a policy function.

### 17.1. Application Context

Conceptual pattern:

~~~sql
CREATE OR REPLACE PACKAGE security_ctx_pkg AS
    PROCEDURE set_tenant(p_tenant_id NUMBER);
END;
/

CREATE OR REPLACE PACKAGE BODY security_ctx_pkg AS
    PROCEDURE set_tenant(p_tenant_id NUMBER) IS
    BEGIN
        DBMS_SESSION.SET_CONTEXT(
            'APP_CTX',
            'TENANT_ID',
            TO_CHAR(p_tenant_id)
        );
    END;
END;
/

CREATE CONTEXT APP_CTX
USING security_ctx_pkg;
/
~~~

**`CREATE CONTEXT`** binds the `APP_CTX` namespace to a trusted package. In a real application, the package must verify identity/tenant from a trusted source before setting context. Never expose an unchecked setter letting end users pick any tenant.

### 17.2. Policy Function

~~~sql
CREATE OR REPLACE FUNCTION security_tenant_predicate(
    p_schema IN VARCHAR2,
    p_object IN VARCHAR2
)
RETURN VARCHAR2
AS
BEGIN
    RETURN
        'tenant_id = SYS_CONTEXT(''APP_CTX'', ''TENANT_ID'')';
END;
/
~~~

The function returns a **SQL predicate fragment** that VPD attaches to queries. When the context attribute is unset, comparing against `NULL` never yields TRUE, so no rows pass the predicate.

### 17.3. Attaching a Policy With DBMS_RLS

~~~sql
BEGIN
    DBMS_RLS.ADD_POLICY(
        object_schema   => 'APP',
        object_name     => 'ORDERS',
        policy_name     => 'ORDERS_TENANT_POLICY',
        function_schema => 'SECURITY',
        policy_function => 'SECURITY_TENANT_PREDICATE',
        statement_types => 'SELECT,INSERT,UPDATE,DELETE',
        update_check    => TRUE
    );
END;
/
~~~

This example assumes schema `APP`, table `ORDERS`, and function `SECURITY_TENANT_PREDICATE` exist with proper privileges. **`update_check => TRUE`** enforces the predicate on resulting row values after write operations per VPD mechanics.

### 17.4. VPD Is Not a View

VPD enforces policy predicates directly on objects; applications query tables directly while the database restricts rows transparently. This differs from a static view with `WHERE tenant_id = 10`.

Oracle also offers options per statement type, policy type, and relevant columns. Check Oracle Database/`DBMS_RLS` docs for your exact version and privileges before deploying.

### 17.5. Column-Level SELECT and Views in Oracle

Oracle supports column-level privileges for operations such as **`INSERT`, `UPDATE`, `REFERENCES`**, yet lacks a **general column-level `SELECT` privilege** like PostgreSQL, MySQL, or SQL Server. To restrict readable columns, the standard approach is creating a **view projecting only permitted columns** and granting `SELECT` on the view.

### 17.6. Data Redaction

Oracle offers **Data Redaction** via `DBMS_REDACT` to mask selected column values in output based on policies. This is a presentation-layer control; distinguish it from VPD row filtering and `SELECT` grants. Never treat redaction as a substitute for access control, as privileged users or alternative query paths may view real values depending on configuration.

## 18. SQLite: Limits on Privileges and RLS

SQLite is an embedded database typically accessed via an in-process library. **SQLite core has no server users/roles, `GRANT`/`REVOKE`, or native Row-Level Security** like PostgreSQL, SQL Server, or Oracle.

### 18.1. Views Restrict Projection, Not Direct File Access

~~~sql
CREATE VIEW v_customer_public AS
SELECT customer_id, display_name
FROM customers;
~~~

An application can use this view as a read interface. However, if another user or process can open the database file directly and issue arbitrary SQL, they can query `customers` directly unless protected at another layer.

### 18.2. Authorizer Callback

SQLite provides **`sqlite3_set_authorizer()`** in its C API so a callback decides whether prepared SQL operations are allowed based on action, table, column, trigger, or view source.

The authorizer helps block a connection from running `SELECT` on specific tables or columns, yet **is not a per-row filter** replacing RLS. It generally evaluates action permissions when a statement is parsed/prepared.

### 18.3. File Protection and Application Layer

With SQLite, protection layers typically include:

- OS file permissions on the database file, directory, journal/WAL files, and backups.
- File encryption via appropriate extensions/solutions when required.
- Preventing untrusted users from opening the database file directly.
- Using prepared statements and checking tenant inside repositories/services.
- Separating files per tenant when architecture and operations allow.
- Using an authorizer to constrain SQL allowed on a connection.
- Auditing backups, exports, logs, and alternative access paths.

**`WHERE tenant_id = ?` inside app code is not SQLite RLS.** It is only safe if the application boundary genuinely controls every access path.

## 19. Comparing Row, Column, and View Protection Capabilities

| Capability | PostgreSQL | SQL Server | MySQL 8.0 | Oracle | SQLite core |
| --- | --- | --- | --- | --- | --- |
| Column-level `SELECT` | Yes | Yes | Yes | No general model; use views | No `GRANT` |
| Column-level `UPDATE` | Yes | Yes | Yes | Yes | No `GRANT` |
| Native row-level policy | RLS | RLS Security Policy | No equivalent native RLS | VPD/`DBMS_RLS` | No |
| Column-restricting views | Yes | Yes | Yes | Yes | Yes |
| View invoker/definer | `security_invoker` option (PG15+) and default owner rights | Ownership chaining/`EXECUTE AS` by context | `SQL SECURITY DEFINER`/`INVOKER` | PL/SQL definer/invoker rights; views have own rules | No server-RDBMS-style `GRANT` on views |
| Dynamic masking/redaction | No core DDM equivalent; use views/logic | Dynamic Data Masking | Views/app logic | Data Redaction | App/extensions |
| Tenant context | Role mapping or controlled context | `SESSION_CONTEXT` | Account/view/application context | `SYS_CONTEXT`/Application Context | Host application |
| Direct DB file protection | Not primary server model | Not primary server model | Not primary server model | Not primary server model | Critical |

Matching feature names do not mean identical semantics. View owners, RLS predicates, definer rights, and session contexts must all be verified for your exact engine and version.

## 20. Testing Data-Protection Policies

A policy is verified only after testing with **real principals**, covering both queries that must succeed and queries that must be denied.

### 20.1. Row Test Matrix

| Principal | Action | Tenant 10 rows | Tenant 20 rows |
| --- | --- | --- | --- |
| `tenant10_login` | `SELECT` | Allowed | Not visible |
| `tenant20_login` | `SELECT` | Not visible | Allowed |
| `tenant10_login` | `INSERT` tenant 10 | Allowed if privileges/constraints pass | — |
| `tenant10_login` | `INSERT` tenant 20 | Denied by `WITH CHECK` | — |
| `tenant10_login` | `UPDATE` tenant 10 row to tenant 20 | Denied | — |
| Unmapped role | `SELECT` | Not visible | Not visible |
| `superuser`/`BYPASSRLS` | `SELECT` | Can bypass | Can bypass |

### 20.2. Column Test Matrix

| Principal | `display_name` | `email` | `tax_id` |
| --- | --- | --- | --- |
| `tenant10_login` | Allowed | Direct access denied | Denied |
| `tenant10_support_login` | Allowed | Allowed | Denied |
| `app_reader` via public view | Present in view | Absent from view | Absent from view |

Test `SELECT` on allowed and forbidden columns, `SELECT *` on base tables, `SELECT *` on views, view joins with other tables, other routines/views, and inherited rights via role membership.

### 20.3. View Testing

1. Can the user `SELECT` the view?
2. Can the user `SELECT` the base table directly?
3. Does the view accidentally expose sensitive columns?
4. Is RLS applied under owner or invoker rights?
5. Is the view owner also the table owner or `BYPASSRLS`?
6. Does `security_invoker` require callers to hold base-table rights?
7. Is `security_barrier` used properly, rather than mistaken for `GRANT`/RLS?

### 20.4. Testing Session Context and Connection Pools

1. Run a tenant 10 request on connection A.
2. Return connection A to the pool.
3. Have a tenant 20 request borrow connection A.
4. Confirm context is reset/reapplied before querying.
5. Simulate a mid-request error and verify cleanup/reset still runs.
6. Test SQL injection to evaluate context-tampering risk.

This is a high-impact multi-tenant failure mode: **one request's context leaking into the next request**.

## 21. SQL Injection and Access Control

Bind parameters separate data from SQL syntax:

~~~sql
SELECT order_id, amount_vnd
FROM secure_demo.orders
WHERE tenant_id = $1
  AND status = $2;
~~~

However, **bind parameters do not authenticate the tenant**. If an app reads an unverified `tenant_id` from a request and binds it to `$1`, users can still request another tenant's data.

A secure design requires:

- Authenticating identity on the server.
- Deriving tenant from verified claims/relationships.
- Setting role/context through a trusted workflow.
- Using prepared statements.
- Never granting broad base-table read rights to app roles.
- Enforcing RLS/VPD or equivalent controls.
- Testing direct, view, function, and export paths.

**Prepared statements stop syntax-level injection; they do not replace authorization.**

## 22. Common Mistakes

| Mistake / Misconception | Consequence | Remediation |
| --- | --- | --- |
| Creating a view while leaving base-table `GRANT SELECT` | Users bypass the view | Revoke source privileges or enforce policy |
| Granting table-wide `SELECT` then adding column grants | Broad grant remains active | Audit total grants, remove broad grant |
| Using column privileges to isolate tenants | Columns visible across all tenants | Combine with RLS/VPD/row controls |
| Using RLS to hide columns | Sensitive columns readable on allowed rows | Column grants or view projection |
| Forgetting `WITH CHECK` | New rows / tenant transfers violate policy | Validate post-`INSERT`/`UPDATE` rows too |
| Thinking `FORCE RLS` blocks superuser | Superuser/`BYPASSRLS` still bypass | Never run apps with privileged accounts |
| Testing RLS as table owner | Owner may bypass by default | Test with actual application roles |
| View owner bypasses RLS | Rows leak through view | Dedicated owner, `FORCE`/policies, test |
| Mistaking `security_barrier` for access control | Provides no row/column limits | Use `GRANT`/RLS and views properly |
| `SECURITY DEFINER` with untrusted `search_path` | Object spoofing / privilege escalation | Pin `search_path`, schema-qualify |
| Trusting custom GUC/session context as identity | Callers may switch tenant themselves | Login mapping or trusted context |
| Forgetting to reset context in pool | Next request uses stale tenant | Set/reset on every borrow and return |
| Treating MySQL views as native RLS | No dynamic policy across all tables | Manage views/accounts or app authorization |
| Treating MySQL `CHECK OPTION` as base-table defense | Direct DML bypasses view | Revoke source rights, govern writes |
| Treating Oracle Data Redaction as VPD | Masks values without filtering rows | Distinguish VPD, grants, redaction |
| Letting clients choose Oracle VPD context | Callers can spoof tenant | Trusted context package |
| Treating SQLite views as file security boundaries | File holders can read base tables | OS/file security and app controls |
| Treating SQLite authorizer as RLS | Does not filter individual rows | Host layer or separate databases |
| Testing only `SELECT` | Misses cross-tenant `INSERT`/`UPDATE` | Test block/check policies |
| Ignoring inherited privileges | Role retains access via another group | Audit memberships/`PUBLIC`/owners |
| Overlooking backups/logs/exports | Data leaks outside query paths | Protect the entire data lifecycle |

## 23. Practice Exercises

PostgreSQL exercises use schema **`secure_demo`** from section 6. Run them in a learning database using dedicated login roles to observe RLS. Dialect-specific exercises require the corresponding DBMS.

1. Distinguish object privileges, column privileges, RLS, views, and data masking.
2. Create `NOLOGIN` owner roles and login roles for tenants 10 and 20.
3. Create `customers` with `display_name`, `email`, `tax_id`, and `internal_note`.
4. Create `orders` with `tenant_id` and a composite foreign key to `customers`.
5. Explain how the composite FK `(tenant_id, customer_id)` complements RLS.
6. Grant `SELECT` only on `customer_id`, `tenant_id`, and `display_name` for tenant logins.
7. Test adding table-wide `SELECT` and observe why column limits no longer hold.
8. Grant `UPDATE` only on `display_name` for the support role.
9. Create `security.role_tenants` and map `session_user` to tenant.
10. Write `security.current_tenant_id()` as `SECURITY DEFINER`, pin `search_path`, and revoke `EXECUTE` from `PUBLIC`.
11. Enable `ENABLE ROW LEVEL SECURITY` and `FORCE ROW LEVEL SECURITY` on `orders`.
12. Create a `FOR ALL` policy with both `USING` and `WITH CHECK`.
13. Connect as `tenant10_login` and verify only tenant 10 rows appear.
14. Connect as `tenant20_login` and verify only tenant 20 rows appear.
15. Try `INSERT`ing a tenant 20 row as `tenant10_login`; observe `WITH CHECK`.
16. Try `UPDATE`ing `tenant_id` of a tenant 10 row to 20.
17. Try `SELECT tax_id` as `tenant10_login`; explain the column privilege error.
18. Create two permissive policies A and B and predict the `OR`-combined row set.
19. Add a restrictive policy enforcing `published = TRUE`; explain the `AND` combination.
20. Create a public view without `email`/`tax_id` and grant `SELECT` only on the view.
21. Create a dedicated view owner; check base-table access and RLS when querying a default view.
22. Create a `security_invoker = true` view; explain why callers need base-table column privileges.
23. Enable `security_barrier` and describe its optimizer/predicate purpose.
24. Explain why a view owner being table owner or `BYPASSRLS` can break the design.
25. Compare queries run as superuser versus tenant login.
26. Design a shared application login model using context; list trust prerequisites.
27. Simulate a connection pool reusing session context for the wrong tenant.
28. Write a SQL Server inline TVF using `SESSION_CONTEXT` and a filter/block security policy.
29. Write a SQL Server column-level `GRANT SELECT` and a public view.
30. Enable Dynamic Data Masking on `Email`; explain why it does not replace `GRANT SELECT`.
31. Write MySQL column-level `GRANT`s for `app_reader` and `support_agent`.
32. Create a MySQL `SQL SECURITY DEFINER` view filtering a fixed tenant and grant `SELECT` on it.
33. Compare `SQL SECURITY DEFINER` with `INVOKER`; explain the role of `WITH CHECK OPTION`.
34. Write an Oracle application context package and `CREATE CONTEXT`.
35. Write a VPD policy function returning a `tenant_id` predicate and call `DBMS_RLS.ADD_POLICY`.
36. Explain how Oracle VPD differs from a view with `WHERE tenant_id = 10`.
37. Use an Oracle view to hide sensitive columns; distinguish Data Redaction from VPD.
38. Use a SQLite projection view and authorizer callback; explain row-level limitations.
39. Design protection for a multi-tenant SQLite file when users have filesystem access.
40. Build a test matrix covering `SELECT`/`INSERT`/`UPDATE`/`DELETE`, sensitive columns, wrong tenant, unmapped role, view owner, and reset context.

### Self-Check Questions

**Question 1.** Does `GRANT SELECT` on a view automatically stop users from reading the base table if they still hold `SELECT` on that table?

**Answer:** **No.** They can bypass the view and query the base table directly.

**Question 2.** Does a column-level `GRANT` automatically filter rows by tenant?

**Answer:** **No.** It restricts columns; RLS/VPD or row-level controls restrict tenants.

**Question 3.** In PostgreSQL RLS, do `USING` and `WITH CHECK` perform the same job?

**Answer:** **No.** `USING` checks existing/targetable rows; `WITH CHECK` validates new rows after `INSERT`/`UPDATE`.

**Question 4.** If RLS is enabled without any matching policy, are all rows allowed by default?

**Answer:** **No.** PostgreSQL enforces default deny.

**Question 5.** Does `FORCE ROW LEVEL SECURITY` restrict superusers?

**Answer:** **No.** Superusers and `BYPASSRLS` roles can still bypass policies.

**Question 6.** Whose privileges apply to underlying tables in a default PostgreSQL view?

**Answer:** Usually the **view owner**; with `security_invoker = true`, privileges are checked against the caller.

**Question 7.** Does `security_barrier` replace `GRANT` and RLS?

**Answer:** **No.** It governs safe predicate/optimizer evaluation ordering on views.

**Question 8.** Does a custom setting `app.tenant_id` prove on its own that the user belongs to that tenant?

**Answer:** **No.** Context values must come from a trusted source; anyone able to run arbitrary SQL could attempt to spoof it.

**Question 9.** Does MySQL 8.0 have native RLS policies like PostgreSQL's `CREATE POLICY`?

**Answer:** **No.** You can combine views, grants, and application checks, though it is not equivalent to native RLS.

**Question 10.** Does Oracle Data Redaction replace VPD?

**Answer:** **No.** Redaction masks displayed values; VPD filters rows via policy predicates.

**Question 11.** Is a SQLite view a security boundary if users can open the database file directly?

**Answer:** **No.** SQLite core lacks `GRANT`/RLS; protect the file and access paths at the OS/application layer.

**Question 12.** Does a prepared statement automatically authenticate the `tenant_id` passed into it?

**Answer:** **No.** It prevents data from being parsed as SQL syntax, while authorization must still be verified.

## 24. Core Takeaways

**Row, column, and view protection are three related yet distinct problems.**

- **Column privileges** decide which fields a role can read or edit.
- **RLS/VPD** decides which rows a role can see or affect.
- **Views** expose a data interface with chosen columns, aliases, filters, or calculations.
- **Masking/redaction** obfuscates displayed values in certain contexts; it does not replace authorization.

On **PostgreSQL**, coordinate `GRANT`/`REVOKE`, column privileges, RLS with **`USING`/`WITH CHECK`**, understand table owners and **`BYPASSRLS`**, and distinguish default views from **`security_invoker`** and **`security_barrier`**. On **SQL Server**, use Security Policies with filter/block predicates and govern `SESSION_CONTEXT`. On **MySQL**, use column grants, `DEFINER`/`INVOKER` views, and `CHECK OPTION`, without assuming native RLS exists. On **Oracle**, `VPD`/`DBMS_RLS` applies predicates via application context; views and Data Redaction serve separate purposes. On **SQLite**, file permissions and the application layer are central because core lacks users/`GRANT`/RLS.

Finally, **never test policies with an administrative account and assume data is safe**. Verify with real roles across both allowed and denied queries—covering base tables, views, routines, connection pools, exports, and backups. Bind parameters defeat SQL injection without replacing tenant authentication; session context is trustworthy only when bound from a verified identity. A secure design aligns every privilege layer with the application's access contract.
