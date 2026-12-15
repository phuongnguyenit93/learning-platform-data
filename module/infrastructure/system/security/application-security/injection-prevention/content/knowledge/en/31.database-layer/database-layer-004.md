# SQL view: a controlled query interface and its limits in injection prevention

## Learning objectives

After this lesson, the learner can:

1. Explain what a **SQL view** is, distinguishing normal views, materialized views, base tables, and queries using views.
2. Understand how views help **encapsulate JOINs, calculations, column sets, and row sets**, reducing the need for applications to assemble complex SQL manually.
3. Distinguish **views as a query abstraction layer** from **views as a permission boundary**; explain why a view does not automatically prevent SQL injection.
4. Combine **parameterized queries**, SQL identifier allowlists, least-privilege database roles, object/tenant authorization, and Row-Level Security (RLS).
5. Recognize the difference between **view owner/definer privileges** and **caller/invoker privileges** in PostgreSQL, MySQL, and other DBMSs.
6. Explain the impact of **predicate pushdown, `security_barrier`, leakproof functions**, and why query optimization can matter for views used to hide data.
7. Use **`WITH CHECK OPTION`** where appropriate for updatable views, without confusing it with full `INSERT/UPDATE/DELETE` control.
8. Understand limitations of **column projection/masking**, aggregate views, materialized views, caching, and snapshot freshness.
9. Design and test a multi-tenant API using views safely: permission policies, connection pooling, tenant context, migrations, and negative tests.
10. Identify checkpoints across the entire path: **HTTP → service → SQL query/view → base tables → response/log/export**.

## 1. What is a SQL view?

A **SQL view** is a database object representing a **predefined query** as a logical table. When an application `SELECT`s from a normal view, the database uses the view definition to produce results based on underlying objects and the DBMS's optimizer.

For example, a sales system has a `sales.orders` table containing several internal columns:

```sql
-- PostgreSQL: illustrative base table.
CREATE TABLE sales.orders (
    id            bigint PRIMARY KEY,
    tenant_id     uuid NOT NULL,
    customer_id   bigint NOT NULL,
    status        text NOT NULL,
    total_cents   bigint NOT NULL,
    fraud_score   numeric(5,2),
    internal_note text,
    created_at    timestamptz NOT NULL DEFAULT now()
);
```

An order list API only needs a few fields; instead of `SELECT *`:

```sql
CREATE VIEW reporting.order_list AS
SELECT
    id,
    tenant_id,
    status,
    total_cents,
    created_at
FROM sales.orders;
```

The application can run:

```sql
SELECT id, status, total_cents
FROM reporting.order_list
WHERE tenant_id = $1 AND status = $2
ORDER BY created_at DESC
LIMIT $3;
```

`$1`, `$2`, and `$3` are placeholders of a **prepared/parameterized statement** in PostgreSQL driver syntax. Values are bound separately, **never concatenated into SQL source**.

**A view provides two clear benefits:**

- Encapsulates field sets and query expressions, giving callers a stable interface.
- Can establish a **separate permission point** so roles see only columns/rows the view intentionally exposes, when database privileges are properly configured.

However, a view **does not automatically** stop callers from creating SQL injection in the `SELECT FROM view` statement, and does not automatically verify that the caller is authorized to view a specific tenant or record.

## 2. How do views differ from tables, CTEs, and materialized views?

| Concept | Nature | Data stored separately? | Risks to watch |
| --- | --- | --- | --- |
| **Base table** | Stores physical data per DB engine | Yes | Table grants, RLS, DML, secrets |
| **Normal SQL view** | Named query definition | Typically does not store full results as a separate table | View owner/invoker, schema drift, predicate pushdown |
| **Materialized view** | Query results stored and requiring a refresh mechanism | Yes | Stale snapshots, permissions on materialized data, refresh |
| **CTE (`WITH`)** | Query expression local to a single statement | Not an independent permission object like a view | Query construction, optimization, scope |
| **Stored procedure/function** | Database routine with parameters/behavior | Not equivalent to a view | Dynamic SQL, `SECURITY DEFINER`, side effects |
| **Application DTO** | Data object in code | Not a DB object | Schema, authorization, serialization |

Note: how an optimizer handles a normal view or CTE depends on the DBMS and version; "a view is SQL substituted verbatim as text" is only an approximate mental model and does not describe all optimization behaviors.

**A normal view is not a separate copy of data.** A `SELECT` on a view can interact directly with base tables according to database transaction and isolation levels.

**A materialized view does not automatically update on every base-table change.** It can hold an old snapshot until refreshed; permission policies and data scope must be designed on **the materialized object itself**, rather than assuming base-table RLS automatically filters every query against the snapshot.

## 3. Where does a SQL view sit on the injection prevention boundary?

For a multi-tenant API, the path is usually:

```mermaid
flowchart TD
    A["HTTP/GraphQL request"] --> B["Authenticate principal"]
    B --> C["Authorize tenant, action, object"]
    C --> D["Validate typed filters, pagination, sort"]
    D --> E["Parameterized SELECT on view"]
    E --> F["View definition + database privileges"]
    F --> G["Base tables / RLS / optimizer"]
    G --> H["Result rows"]
    H --> I["DTO + output encoding / audit"]
```

There are at least **four distinct grammars/privilege layers**:

1. **HTTP data**: `status`, `tenantId`, `sort`, and `limit` may be user-controlled.
2. **Application-emitted SQL statement**: `?` or `$1` must receive data via parameter binding; table/column/sort direction names are selected from a trusted allowlist.
3. **View definition**: created via privileged migrations/processes, not client-authored.
4. **Database authorization**: roles, grants, ownership, RLS, `SELECT`/`UPDATE` permissions, and tenant policy.

A SQL view only affects the third layer and can assist the fourth. A view does not eliminate the need for defenses in the second layer or authorization in the first.

> Principle: **A view is one component of data access design and query interface; parameterization remains the primary layer against SQL injection.**

## 4. Views do not fix SQL injection by themselves

Consider an API converting `status` from HTTP into SQL:

```javascript
// UNSAFE: the view is still used inside string-concatenated SQL.
const sql =
  "SELECT id, total_cents FROM reporting.order_list " +
  "WHERE status = '" + req.query.status + "'";
const rows = await db.query(sql);
```

Replacing `sales.orders` with `reporting.order_list` does not turn `status` into data. The query is still built by string concatenation, and input can alter SQL syntax when the driver/database interprets the result.

The proper approach with Node.js's `pg` library:

```javascript
const result = await pool.query(
  `SELECT id, total_cents
    FROM reporting.order_list
    WHERE tenant_id = $1 AND status = $2
    ORDER BY created_at DESC
    LIMIT $3`,
  [trustedTenantId, validatedStatus, pageSize]
);
```

In the example above:

- `trustedTenantId` comes from an authenticated/authorized tenant context, **never trusting an HTTP tenant parameter**.
- `validatedStatus` is a value matching an enum/contract.
- `pageSize` is a server-bounded integer; certain DB drivers support binding LIMIT/OFFSET depending on dialect.
- SQL structure and view name are controlled by the server.
- The query still requires **database privileges and object authorization**.

When using an ORM, the same applies: an ORM querying through a view must still avoid raw SQL interpolation and APIs like `unsafeRaw` with input.

## 5. Views as a layer exposing only required columns

A view can help shrink the data exposure surface:

```sql
CREATE VIEW reporting.order_public AS
SELECT
    id,
    tenant_id,
    status,
    total_cents,
    created_at
FROM sales.orders;
```

The view **omits** `fraud_score` and `internal_note` from its exposed column set. If the caller only holds `SELECT` on the view and **no permissions on the base table**, a valid query by the caller cannot directly read the two hidden columns via the base table.

Key conditions:

- The application role must **genuinely have no permissions** to access sensitive base tables/columns via other grants, inherited roles, or other endpoints.
- Other views/functions/procedures must not accidentally re-expose that data.
- The view is granted to the right schema/role and its definition does not use `SELECT *` carelessly.
- If the view relies on a high-privilege owner, check the owner's rights and functions called in the definition.
- Do not leak data via **error messages, logging, aggregations, side channels, or other responses**.

Do not present views as **automatic data masking**. Omitting columns from `SELECT` is only **projection**. Masking/redaction may require dedicated expressions and caller policies.

## 6. PostgreSQL view-based permission example

Assume using role `api_readonly`, schema `sales` holding base tables, and `reporting` holding views. This is an **administrative mental model**, not a verbatim production deployment script:

```sql
-- Run by an appropriate schema-administering role.
CREATE VIEW reporting.order_public AS
SELECT id, tenant_id, status, total_cents, created_at
FROM sales.orders;

-- Access to the schema containing the view.
GRANT USAGE ON SCHEMA reporting TO api_readonly;

-- API role may only SELECT this view object.
GRANT SELECT ON reporting.order_public TO api_readonly;

-- Do not grant SELECT on sales.orders to api_readonly.
-- Check existing grants, inherited roles, and PUBLIC.
```

**No single `REVOKE` line guarantees a role no longer holds table rights.** Audit effective privileges, role membership, database defaults, and other access paths.

Under the **default PostgreSQL view privilege model**, a view typically references base tables under the privileges of the **view owner**, rather than simply substituting the caller's privileges on each base table. Consequently:

- The view owner must have the necessary rights on the sources.
- The caller needs `SELECT` on the view.
- The caller does not necessarily need direct `SELECT` on the base table if the view operates in default owner context and other rules do not require it.
- **RLS** on the base table may be evaluated as the **view owner** in this model. If the owner bypasses RLS or is the table owner without FORCE RLS, results may be broader than you expect.

**Use a dedicated owner role with minimal privileges**, avoiding superusers or roles with `BYPASSRLS` as owners of views over sensitive data unless truly necessary.

## 7. SQL SECURITY DEFINER and INVOKER: DBMS differences

No single rule applies verbatim across all databases.

| DBMS | What to examine | Consequence |
| --- | --- | --- |
| PostgreSQL | Default view owner context; `security_invoker` on supported versions | Underlying table privileges and RLS context can change |
| MySQL | `SQL SECURITY DEFINER` or `INVOKER` on views | Definer/invoker affects privilege checking |
| SQL Server | Ownership chaining, permissions on views and underlying objects | Chaining can skip per-object permission checks when ownership rules match |
| Oracle Database | View owner/definer privileges, grants, and related database security policies | Do not use PostgreSQL's model to infer Oracle permissions |
| Some cloud warehouses | Authorized views, row access policies, column policy tags... | Policies depend on engine/product |

Syntax like `security_barrier` is a PostgreSQL-specific feature, not portable standard SQL `CREATE VIEW`.

**Before using a view as a security boundary, verify actual permissions on the exact DBMS, version, and configuration.**

## 8. PostgreSQL `security_invoker` and the base-table privilege trade-off

On PostgreSQL versions supporting `security_invoker`, a view can be declared:

```sql
CREATE VIEW reporting.order_public
WITH (security_invoker = true)
AS
SELECT id, tenant_id, status, total_cents, created_at
FROM sales.orders;
```

With this option, permission checks on underlying tables and RLS are performed according to **the caller** in the aspects defined by the feature, instead of using the view owner as in the default view model.

Considerations:

1. A caller querying an invoker-view may need **appropriate SELECT privileges on the base table**. If you use the view as **the sole path** to access the table, granting base-table rights to the caller may defeat the goal of blocking direct queries.
2. Do not advertise a `security_invoker` view as "granting view-only access without table access" when the DB engine requires underlying table privileges.
3. It can be combined with **RLS** to enforce row scope on the base table, yet column/table SELECT rights and direct query paths must be reviewed.
4. If the goal is **exclusive column projection**, the owner-view + least-privilege grant model may fit better, provided RLS/owner are reviewed.
5. If the goal is **caller-based RLS**, invoker-views are helpful in appropriate contexts, provided grants and roles are designed accordingly.

**There is no single answer between owner and invoker.** The right design depends on the goal: hiding columns, isolating tenants, allowing DML through views, portability, or compatibility with the app connection role.

## 9. PostgreSQL security_barrier: defense during optimization

PostgreSQL supports the option:

```sql
CREATE VIEW reporting.visible_orders
WITH (security_barrier = true)
AS
SELECT id, tenant_id, status, total_cents
FROM sales.orders
WHERE status <> 'internal';
```

**`security_barrier`** is designed to reduce the risk of caller-supplied expressions being pushed down and evaluated against rows the view is supposed to filter out, thereby inadvertently leaking data via **leaky functions**.

If a function throws an error containing input values or has data-dependent side effects/logging/timing, predicate evaluation order matters more in a view acting as a security barrier.

Limitations:

- PostgreSQL still performs optimizations accounting for **leakproof functions/operators** under its own rules; `security_barrier` does not mean "every function always runs in SQL textual order".
- Some query plans may be less optimal due to restricted predicate pushdown.
- A barrier **does not fix bad grants**, replace RLS or object authorization, or prevent SQL injection by itself.
- Timing, cardinality, aggregates, errors, and other **side channels** must be evaluated against the threat model.
- If a tenant filter relies on a value easily spoofed by the caller, a barrier does not make that value a trusted identity.

A view with sensitive predicates should be tested with the real database version, indexes, and query plans, not merely checked for the presence of `security_barrier` in DDL.

## 10. Predicate pushdown, query planner, and evaluation order

A common misconception is "SQL `WHERE` clauses are evaluated strictly left to right." In SQL, optimizers are generally allowed to reorder and transform operations for optimization, as long as required semantics are preserved.

For example:

```sql
SELECT id
FROM reporting.visible_orders
WHERE custom_check(status);
```

Do not assume `custom_check` always runs **after** every view predicate just because the outer `WHERE` appears after the view. When a function has side effects, error messages, or behavior varying by hidden rows, **who can call the function**, **whether the view has a barrier**, and **whether the optimizer can push down** are critical questions.

To protect data:

- Do not use functions with uncontrolled side effects in security-critical predicates.
- Review function privileges, ownership, search path, and side effects if a view calls functions.
- Determine when `security_barrier` is needed on PostgreSQL.
- Do not rely on rearranging SQL text to "force execution order" when the DBMS can optimize differently.
- Rely on **database access control/RLS** to establish row rights; use barriers for planner-based leakage scenarios.

**Security behavior should never rely on a coincidental query plan seen in today's EXPLAIN.**

## 11. Tenant isolation: why `WHERE tenant_id = ?` is not the whole story

A multi-tenant application often runs:

```sql
SELECT id, status, total_cents
FROM reporting.order_public
WHERE tenant_id = $1;
```

This helps if `$1` is **a tenant ID verified from the principal** and every endpoint/query passes the right condition. However:

- Another endpoint might forget `WHERE tenant_id`.
- A reporting service might query the base table directly or a broad view.
- An ORM scope might accidentally be disabled.
- An export/list query might take an unauthorized tenant from `req.query.tenantId`.
- Dynamic SQL injection might alter the condition if code concatenates strings.
- A cache might store tenant A's results under a key unscoped for tenant B.

**A view having `tenant_id` in its SELECT does not filter tenants by itself.** The `reporting.order_public` example above restricts columns only, not rows. A caller with access to the view can query multiple tenants unless another constraint exists.

The solution needs **authentication + tenant authorization**, consistent server-mapped predicates, database-level policies where appropriate, and multi-path testing.

## 12. PostgreSQL RLS: a protection layer distinct from views

PostgreSQL provides Row-Level Security (RLS) on tables to restrict which rows a role may read/write per policy.

A data model:

```sql
ALTER TABLE sales.orders ENABLE ROW LEVEL SECURITY;

-- Illustrative policy only. app.tenant_id must not be treated as a
-- strong identity source if the caller can execute arbitrary SQL on the connection.
CREATE POLICY orders_select_tenant
ON sales.orders
FOR SELECT
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
```

Implications:

- Every statement must obey the policy for roles **genuinely subject to RLS**.
- `current_setting(..., true)` can return NULL if the setting is unset; comparing against NULL matches no rows, yet format/identity errors must be handled per policy.
- The table owner may receive special treatment under RLS; review `FORCE ROW LEVEL SECURITY`, superuser, `BYPASSRLS`, and ownership.
- For default views, RLS may evaluate under the **view owner**, not necessarily the app caller.
- An app-set session-level variable is a **context-passing mechanism**, **not cryptographic proof of tenant**.

**RLS can mitigate the impact of forgetting a tenant filter**, but does not replace authentication, object/action authorization, or parameterized SQL. If an attacker can execute arbitrary SQL capable of changing `app.tenant_id`, a policy relying solely on that setting can be fooled.

In high-security systems, consider the identity/role model, trusted DB boundaries, and testing session-state control, rather than promising a custom GUC prevents all SQL injection.

## 13. Passing tenant context safely with a connection pool

A PostgreSQL pattern can use a **transaction-local setting** once the trusted application has verified the tenant:

```typescript
// Illustrated with pg; ctx.tenantId is verified by the authz layer.
const client = await pool.connect();

try {
  await client.query("BEGIN");

  await client.query(
    "SELECT set_config('app.tenant_id', $1, true)",
    [ctx.tenantId]
  );

  const result = await client.query(
    `SELECT id, status, total_cents
      FROM reporting.order_public
      WHERE tenant_id = $1 AND status = $2
      ORDER BY created_at DESC
      LIMIT $3`,
    [ctx.tenantId, validatedStatus, pageSize]
  );

  await client.query("COMMIT");
  return result.rows;
} catch (error) {
  await client.query("ROLLBACK");
  throw error;
} finally {
  client.release();
}
```

`set_config(..., true)` sets the value locally for the transaction. This helps **reduce the risk of session variable leakage** when connections are reused; however, ensure:

1. `ctx.tenantId` comes from a trusted principal/authorization, **not** raw request data.
2. **The same client/transaction** is used for both setting and query.
3. Pooler/transaction-pooling behavior is actually tested.
4. No code runs DB queries before tenant context is established.
5. Every error path rolls back or terminates the transaction cleanly.
6. View roles and RLS policies have semantics matching the design.
7. No SQL injection lets the caller alter session context arbitrarily.
8. `set_config` is not treated as an authorization boundary if an attacker already has free SQL execution.

**The primary risk is not `set_config` itself, but the source of tenant context and privilege boundaries.** For endpoints reading sensitive data, object-level authorization must still be checked separately where needed.

## 14. Owner-view, invoker-view, and RLS: choosing by goal

A quick decision table:

| Goal | Approach to consider | What must be tested |
| --- | --- | --- |
| Caller sees only a subset of columns | View with narrow projection; role lacks direct base-table rights | Effective grants and bypass paths |
| Caller needs RLS under own role | Invoker semantics if engine supports it; or direct base-table RLS | RLS identity + underlying grants |
| Tenant via app session context | RLS with policy reading context trusted under threat model | Reset/pool isolation, SQLi bypass, missing context |
| View contains sensitive predicate with leaky functions | PostgreSQL `security_barrier` if appropriate | Planner behavior and function privileges |
| View for read-only API | `SELECT` grant, no DML grant; review updatable views | INSERT/UPDATE/DELETE attempts |
| Reporting aggregates | Aggregate view/secured reporting service | Group-size leakage, small cohorts, side channels |
| Data snapshot | Materialized view + refresh policy | Stale data, refresh role, snapshot grants |
| Multi-tenant authorized data | RLS, tenant-scoped repository, authz, cache partitioning | Cross-tenant negative tests |

**Do not combine flags and grants without a coherent model.** For example, switching an owner-view to `security_invoker=true` can break the view due to missing base-table rights — or force granting base-table rights that undo the intended restrictions.

For the running design, test with **the real application role**, rather than testing as superuser or table owner and declaring the policy safe.

## 15. MySQL: SQL SECURITY DEFINER and INVOKER

MySQL lets you declare a view's security context:

```sql
-- MySQL: exact syntax and permissions depend on version/roles.
CREATE
  SQL SECURITY DEFINER
VIEW reporting.order_public AS
SELECT id, tenant_id, status, total_cents
FROM sales.orders;
```

With `SQL SECURITY DEFINER`, privilege checks for accessing underlying objects rely on the **definer context** per MySQL rules. With `SQL SECURITY INVOKER`, the caller's privileges are used in relevant aspects.

Notes:

- An overly privileged definer expands blast radius if the view is misdefined.
- If the definer account is dropped or lacks required privileges, the view can error.
- `GRANT SELECT ON view` and base-table grants must be reviewed according to security mode.
- Do not assume MySQL has PostgreSQL's `security_barrier` or `security_invoker` syntax.
- SQL mode, `DEFINER`, privilege changes, schema migrations, and database version can affect behavior.
- If the view invokes stored functions, check **the function's privileges and security context** separately.
- Tenant constraints must still be proven against the design and exact MySQL deployment features.

Do not use MySQL `SQL SECURITY DEFINER` as a blanket solution for every application; a high-privilege definer can turn a view bug into broad data access.

## 16. SQL Server: ownership chaining, view grants, and RLS

In SQL Server, permissions on views and underlying objects also involve **ownership chaining**. A matching-owner chain can cause the database not to check all underlying object permissions the same way as a direct query.

What to do:

- Grant `SELECT` on views to exact database principals.
- Review owners of schemas/views/base objects and cross-database/cross-schema ownership behavior.
- Do not deduce from `GRANT SELECT` on a view that every base-table read path is blocked.
- For tenant data, examine SQL Server Row-Level Security policies and session context design if appropriate.
- Verify row filtering executes under the right security context.
- Avoid deriving tenant identity from unverified SQL/HTTP inputs.
- If using `SCHEMABINDING` to stabilize dependencies/schemas, understand it **does not automatically provide authorization or injection protection**.
- For stored procedures or dynamic SQL invoked by views/functions, review permission and trust mechanisms separately.

**Exact rules depend on SQL Server version and configuration.** Test with the real service account/token and negative cases.

## 17. Oracle and other platforms: avoid extrapolating from one dialect

Oracle Database has view privileges, definer-related semantics, and database security mechanisms like Virtual Private Database (VPD) / policies in suitable environments. These mechanisms **cannot be copied verbatim** from PostgreSQL or SQL Server.

Managed warehouses like BigQuery, Snowflake, or analytics platforms may use authorized views, row access policies, masking policies, security-definer semantics, or snapshot data governance differently.

Consistent questions across platforms:

1. Who has permission to run `SELECT` on the view?
2. Under what privileges is the query inside the view executed?
3. Can the caller access base tables or related objects via another path?
4. Are row/column policies applied under the right identity?
5. Can optimizer rewrites expose data through functions/errors/aggregates?
6. Do materialized outputs have separate snapshot permissions/refresh policies?
7. Are application queries still parameterized and authorized?

Do not assume the same name "view" means identical security behavior across all databases.

## 18. Parameterless views: when is external filtering needed?

A normal SQL view typically **does not accept parameters directly like a function**. A common pattern:

```sql
CREATE VIEW reporting.order_public AS
SELECT id, tenant_id, status, total_cents
FROM sales.orders;
```

The application filters using **prepared SQL**:

```sql
SELECT id, status, total_cents
FROM reporting.order_public
WHERE tenant_id = $1
  AND status = $2
LIMIT $3;
```

Pros:

- Fixed view definition, managed via reviewed migrations.
- Query values separated from SQL syntax via placeholders.
- Indexes/planner can optimize within DBMS capabilities.
- Clients cannot alter the column list in the view.

Cons/traps:

- If the view contains multi-tenant data and the caller holds unrestricted read access, omitting `WHERE tenant_id` in one endpoint can expose data.
- Do not take a raw input `tenant_id` as a filter and call it authorization.
- A view with multiple JOINs/aggregates can be costlier than expected, even when the caller passes LIMIT.
- Dynamic ORDER BY or un-allowlisted view names remain vulnerable to SQL injection if code concatenates strings.

If a parameterized DB API with complex permission logic is needed, consider a **security-reviewed parameterized function/stored procedure** or typed query builder; never simulate dynamic views by string-concatenating `CREATE VIEW` per request.

## 19. SQL identifiers cannot be "bound" like values

Parameterized SQL solves **values**; it does not replace mechanisms for constructing column names, table names, `ORDER BY` directions, or SQL expressions.

An API selecting sorting:

```json
{
  "status": "paid",
  "sortBy": "createdAt",
  "direction": "desc"
}
```

Bad pattern:

```javascript
// UNSAFE: raw identifier/direction concatenated into SQL.
const sql =
  "SELECT id, status FROM reporting.order_public " +
  "ORDER BY " + req.query.sortBy + " " + req.query.direction;
```

Even when sourcing from a view, `sortBy` and `direction` remain syntactic parts. You cannot assume `ORDER BY $1` selects a column named by the placeholder; parameters typically represent **values**, not SQL identifiers.

The proper way is **mapping enum values to fixed SQL fragments**:

```javascript
const ORDER_COLUMNS = Object.freeze({
  createdAt: "created_at",
  total: "total_cents",
  id: "id",
});

const DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC",
});

function buildOrderListQuery(sortBy, direction) {
  if (!Object.hasOwn(ORDER_COLUMNS, sortBy) ||
      !Object.hasOwn(DIRECTIONS, direction)) {
    throw new TypeError("Invalid sort field/direction");
  }

  const column = ORDER_COLUMNS[sortBy];
  const dir = DIRECTIONS[direction];

  return `SELECT id, status, total_cents
    FROM reporting.order_public
    WHERE tenant_id = $1 AND status = $2
    ORDER BY ` + column + " " + dir + `, id ASC
    LIMIT $3`;
}

const sql = buildOrderListQuery(validatedSortBy, validatedDirection);
const result = await pool.query(
  sql,
  [trustedTenantId, validatedStatus, validatedPageSize]
);
```

This snippet concatenates only **server-defined literals**, never raw input directly. `Object.hasOwn` avoids accidentally accepting inherited prototype property names as allowlisted choices.

**Validate the types of `sortBy` and `direction` beforehand** to ensure the caller supplies strings matching the contract, not objects or arrays. Use schema validators or explicit type checks.

## 20. Dynamic view names and tenant partitioning

An anti-pattern is letting the client choose a view name:

```javascript
// UNSAFE: viewName can become SQL syntax.
const sql = "SELECT * FROM " + req.query.viewName;
```

In a reporting system with multiple views, one approach is a fixed registry:

```javascript
const REPORT_VIEWS = Object.freeze({
  orders: "reporting.order_public",
  dailyRevenue: "reporting.daily_revenue",
  invoices: "reporting.invoice_public",
});

function selectReportView(reportType) {
  if (typeof reportType !== "string" ||
      !Object.hasOwn(REPORT_VIEWS, reportType)) {
    throw new TypeError("Unsupported report type");
  }
  return REPORT_VIEWS[reportType];
}
```

After mapping to a fixed identifier, **still authorize the report type and data**. Never assume every authenticated caller is allowed to use every view in the registry.

If each tenant has a separate schema/view, do not build schema names from raw tenant slugs. Select identifiers from a **server-owned registry**, normalize and quote identifiers using the DB driver's supported API when dynamic SQL is required; consider explicit tenant isolation models and the number of database objects to manage.

**Prepared parameters cannot replace view names**, and SQL identifier escaping does not replace authorization.

## 21. Updatable views: SELECT-only is not a default property

Some normal views in SQL DBMSs **can be updatable** if their definition satisfies specific conditions. This means a caller granted `INSERT`, `UPDATE`, or `DELETE` on the view can cause operations to propagate down to the base table per database rules.

PostgreSQL example of a simple view:

```sql
CREATE VIEW reporting.open_orders AS
SELECT id, tenant_id, status, total_cents
FROM sales.orders
WHERE status = 'open';
```

Depending on definition and DBMS, this style of view may be considered automatically updatable. Therefore:

- **Do not assume every view is read-only**.
- Grant only `SELECT` to read-only API roles.
- If the application needs DML via a view, grant permissions **per action** and review update semantics.
- For complex views, the database may disallow DML or use special triggers/rules.
- DML permissions on views and underlying tables depend on security context.

If business logic only wants controlled querying, do not grant `UPDATE` just because the view already "filtered out sensitive columns".

## 22. `WITH CHECK OPTION`: ensuring changes stay within the view

For updatable views, `WITH CHECK OPTION` can require rows inserted/updated through the view to continue **satisfying the view's predicate**, per DBMS support.

PostgreSQL example:

```sql
CREATE VIEW reporting.open_orders AS
SELECT id, tenant_id, status, total_cents
FROM sales.orders
WHERE status = 'open'
WITH LOCAL CHECK OPTION;
```

Idea: if a caller tries to `UPDATE` via the view to change `status` to `'closed'`, the new row no longer belongs to `status='open'`; `CHECK OPTION` can cause the operation to be rejected.

**Distinctions:**

- `LOCAL CHECK OPTION` and `CASCADED CHECK OPTION` have different semantics for nested views, depending on DBMS and view type.
- DBMSs impose constraints on **updatable views, triggers/rules, expressions, joins**; read the behavior of your running version.
- `CHECK OPTION` **does not grant permissions**, verify tenants, or replace row-level authorization.
- If the view uses a `WHERE tenant_id = ...` predicate based on an untrusted context source, the option does not turn that source into a trusted tenant.
- Updates through the base table or another view may not be subject to the same `CHECK OPTION`.

It is a tool for **preserving a view's invariant when DML occurs through that path**, not a SQL injection filter.

## 23. Check option and RLS are not identical

Both rules can coexist:

**View CHECK OPTION:** checks that the post-DML row still satisfies the view condition per database semantics.

**Row-Level Security policy:** sets access/modification conditions on rows by role/policy on the base table, often distinguishing `USING` and `WITH CHECK` when supported by the DBMS.

Conceptual example:

```text
View predicate:
  status = 'open'

RLS SELECT/UPDATE USING:
  tenant_id = authorized_tenant

RLS UPDATE WITH CHECK:
  tenant_id = authorized_tenant

Business authorization:
  may principal edit this order?
```

If you apply only `status='open'` on the view without checking tenant, a caller could manipulate an open order in another tenant if grants allow. If you apply only tenant RLS without checking order ownership/action, a caller could still update unauthorized objects within the tenant.

**DML permissions, view invariants, RLS row predicates, and business authorization are distinct layers.**

## 24. Do not pass input into dynamic CREATE VIEW

`CREATE VIEW` is used in migrations/builds/deployments with administrative database privileges. If an app lets a tenant compose arbitrary SQL and save it as a view, the app is granting a **SQL source interpretation capability**, no longer a simple filter field.

Anti-pattern:

```javascript
// UNSAFE: arbitrary selectText from HTTP becomes SQL DDL.
const ddl = "CREATE VIEW reporting.user_report AS " + req.body.selectText;
await adminDb.query(ddl);
```

Primary controls:

1. **Never** accept raw `SELECT`/`CREATE VIEW` from ordinary user APIs.
2. Define views in reviewed **versioned migrations**.
3. If the product allows custom report creation, use an **allowlisted DSL/AST** or a query builder selecting only authorized tables/columns/conditions.
4. Separate **DDL roles** from runtime application roles.
5. Control schema ownership, `CREATE` privileges, and search path.
6. Test migration rollbacks/dependency changes and existing grants.
7. Never use client-concatenated identifiers to create/drop views or schemas.

If trusted admins must be allowed to author custom SQL, treat it as a **privileged query authoring capability** with isolation, approval/audit, and separate database permissions — never call it "input sanitized by a view".

## 25. View owner, function execution, and search_path

A view can invoke SQL functions. If a function has elevated privileges or is used within a `SECURITY DEFINER` function/routine, name resolution, search path, and object ownership can become security issues.

Key questions:

- What permissions does the view owner have on base tables and functions?
- Are functions called with invoker or definer rights per DBMS traits?
- Is there dynamic SQL inside any function?
- Are object/function names **schema-qualified** where needed?
- Does the search path allow a less-trusted role to create objects resolved ahead of trusted objects?
- Does the app role have `CREATE` on schemas searched by privileged code?
- Are extensions/custom functions used that have side effects or error messages containing sensitive data?

A simple view should reference objects explicitly:

```sql
CREATE VIEW reporting.order_public AS
SELECT
    o.id,
    o.tenant_id,
    o.status,
    o.total_cents
FROM sales.orders AS o;
```

In PostgreSQL, `CREATE VIEW` stores a parsed representation with names resolved at creation time; this is **no excuse** to skip controlling search_path in functions/procedures called by views or in other migrations.

**Never run migrations/DDL with a runtime web role** that receives client input.

## 26. Aggregate views: hiding columns yet still leaking info

Suppose a dashboard view:

```sql
CREATE VIEW reporting.revenue_by_tenant_day AS
SELECT
    tenant_id,
    created_at::date AS day,
    COUNT(*) AS order_count,
    SUM(total_cents) AS gross_revenue_cents
FROM sales.orders
GROUP BY tenant_id, created_at::date;
```

This view does not display `customer_id` or `internal_note`. Even so:

- `tenant_id` can still expose **other tenants'** total revenue if the caller can read all rows.
- Small groups (e.g., one order on a given day) can allow inferring values of a single record.
- Filtering repeatedly by varying criteria can enable **differencing attacks**.
- An aggregate over large data can be very expensive, needing indexes/materialization/quotas.
- `COUNT(*)` and `SUM` have NULL/duplicate semantics to understand per the data.
- Snapshots/caching of aggregates can retain information whose access has been revoked.

**Projection/aggregation does not automatically equal anonymization.** If a view serves sensitive analytics, enforce row/tenant scope, group-size/threshold policies, access control, rate/query limits, and privacy reviews per use case.

Do not use a `security_barrier` flag to claim zero leakage from counts or sums.

## 27. Multi-table join views and per-table scoping

Example:

```sql
CREATE VIEW reporting.order_summary AS
SELECT
    o.id,
    o.tenant_id,
    o.status,
    c.display_name AS customer_name,
    p.label AS product_label
FROM sales.orders AS o
JOIN sales.customers AS c
  ON c.id = o.customer_id
JOIN catalog.products AS p
  ON p.id = o.product_id;
```

If tables have **IDs unique only within a tenant**, joining only by `id` can attach data from another tenant. Even with globally unique IDs, review data sources and policies on related tables.

Design depends on schema, yet explicit predicates are often needed:

```sql
-- When customers are also tenant-partitioned and logical key needs tenant_id:
JOIN sales.customers AS c
  ON c.id = o.customer_id
 AND c.tenant_id = o.tenant_id
```

For shared catalogs with global data, join logic differs. **Do not mechanically add a tenant predicate to shared tables**; instead document clearly which tables are global and which are scoped.

Other risks:

- One-to-many JOINs can multiply rows and skew aggregates.
- LEFT JOINs can make certain fields NULL, creating meaningful differences in display/permissions.
- A column in another table may be more sensitive than expected.
- RLS on each table may evaluate under different roles depending on view security semantics.
- A view may call a function to compute a field, and that function opens another query.
- A security filter in an outer query might be forgotten in another endpoint.

**Review a view as a dataflow graph**, not just a SELECT column list.

## 28. Materialized views: snapshotted data needs separate policies

A materialized view stores the **results** of a query at creation/refresh time per engine. PostgreSQL example:

```sql
CREATE MATERIALIZED VIEW reporting.daily_sales_snapshot AS
SELECT
    tenant_id,
    created_at::date AS day,
    COUNT(*) AS order_count,
    SUM(total_cents) AS revenue_cents
FROM sales.orders
GROUP BY tenant_id, created_at::date;
```

Design:

1. Who may `SELECT` the snapshot?
2. Who may `REFRESH MATERIALIZED VIEW` or run the refresh job?
3. Does the snapshot include unpublished tenant data?
4. When base-table permissions are revoked, does materialized data still persist?
5. Does refresh run under an appropriate role/privileges?
6. Does the refresh job have suitable cost, locking behavior, resource quotas, and schedule?
7. Are caches and responses from the snapshot tenant-scoped?
8. Is masking or **per-tenant** materialization needed?

**Do not assume base-table RLS automatically applies when reading a materialized view.** In PostgreSQL, a materialized view is treated as a separate data-storing object whose reads are governed by its own privileges; check version features/policies if separate row filtering is desired.

**Do not describe a materialized view as a normal view with automatic query caching**, because freshness, indexing, refresh, and permissions follow a different architecture.

## 29. Performance: views do not automatically make SELECT faster

A normal view is generally a logical query expression and does not implicitly have its own data index. The planner still operates over underlying tables per DBMS mechanics.

Common issues:

- A view has heavy JOINs/aggregations when the API only wants a simple field.
- `SELECT *` fetches unneeded columns.
- Predicate pushdown is restricted by view boundaries or `security_barrier`.
- Expressions on indexed columns reduce index usability.
- Deep OFFSET pagination triggers costly scans/sorts.
- Unindexed filters and repeated ORM calls.
- Nested views create hard-to-measure dependency chains.
- Materialized view refreshes too frequent or heavy.
- Unconfigured query timeouts.

Improvements:

- Use `EXPLAIN`/execution statistics in test environments, **without putting sensitive data in logs**.
- Create indexes on base tables matching real queries; for materialized views, DBMSs may allow indexes on snapshots per support.
- Enforce `LIMIT`/pagination and deterministic ordering.
- Select explicit columns; avoid habitual `SELECT *`.
- Keep fields/expressions and join scopes matched to business needs.
- Use quotas/timeouts/concurrency controls.
- Accept security/performance trade-offs if `security_barrier` is needed; never disable protections merely because a plan is slow.

**SQL injection prevention and query performance are independent criteria.** A fully parameterized query can still cause DoS if it scans billions of rows.

## 30. Views and ORMs: entity mapping does not verify permissions

An ORM can map a view to a read-only entity/projection:

```text
GraphQL resolver / REST handler
  -> ORM repository method
  -> SELECT FROM reporting.order_public
  -> row mapping into DTO
```

What to audit:

- Does the repository enforce **tenant-scoped predicates**?
- Do ORM queries use parameter binding for filters?
- Can callers inject raw SQL fragments via sort/filter inputs?
- Is the view mapped as read-only in the ORM when business logic requires read-only?
- Can entity relationships/lazy loading inadvertently query base tables outside view scope?
- Do ORM cache keys include tenant/principal/schema version where needed?
- Does the database role hold direct privileges on base tables?
- Do `count`, `exists`, and export queries enforce the same policy?

**An ORM entity labeled "view" in code is not a database permission.** If the role still has `SELECT` on other tables or the ORM queries relations outside the view, users may see data beyond the intended set.

When writes are needed via business APIs, prefer dedicated authorized commands/services rather than letting the ORM issue DML through updatable views without review.

## 31. Data masking in views: do not return data prematurely

A view can generate masked values:

```sql
CREATE VIEW reporting.customer_support AS
SELECT
    id,
    tenant_id,
    display_name,
    NULL::text AS email_redacted
FROM sales.customers;
```

This **hides the email field by not exposing the real value**. When designing sophisticated masking like "show only last four characters", examine:

- Is the masking reversible/guessable?
- Can the caller query the base table or another view for the real value?
- Can masking functions leak via errors/timing/length?
- Can aggregates, search filters, or sorting inadvertently allow inferring the hidden value?
- Is permission to view real data checked by principal/role?
- Is a native **database masking policy** needed instead of manual CASE expressions?

A view **is not an encryption mechanism**. If the process can query a masked view yet still holds grants on the source column, the protection can be bypassed.

Better yet, **omit PII from queries/DTOs entirely if the endpoint does not need it**, rather than fetching it and masking on the frontend.

## 32. Schema evolution: changing base tables can alter view behavior

When creating or altering base tables, examine:

- Adding/removing/changing types of columns referenced by views.
- Changing semantics of `status`, `total_cents`, or tenant keys.
- Changing ownership, grants, RLS, and policies.
- Adding new tables or functions into JOINs/view definitions.
- Changing materialized view refresh jobs and freshness.
- Changing sort order/collation/timezone affecting output.
- Changing default privileges for subsequent migrations.
- Planner/optimizer changes across DB versions.

In PostgreSQL, altering a view definition with `CREATE OR REPLACE VIEW` has constraints on **existing columns, names, order, and types**; a breaking change may require a migration plan creating a new versioned view. Do not assume replace supports arbitrary changes.

A versioned contract strategy:

```text
reporting.order_public_v1   # old API in use
reporting.order_public_v2   # new API reviewed/tested
            |
            +--> switch client/runtime role to v2
            +--> verify grants and RLS
            +--> drop v1 once no consumers remain
```

**A view name is a database API contract**: changes can impact multiple consumers, including report jobs, admin tools, and cached queries. Test under the real role, not just migration success.

## 33. SQL injection via view definitions and migration tooling

Not only runtime `SELECT`, but view-creation scripts can also suffer injection if they accept identifiers, schema names, or expression fragments from untrusted input.

Dangerous example:

```javascript
// UNSAFE: tenantSlug from HTTP becomes part of DDL.
const ddl =
  "CREATE VIEW " + req.body.tenantSlug + "_orders AS " +
  "SELECT * FROM sales.orders";
```

Principles:

- DDL must be executed only by trusted migration/system roles.
- SQL source is reviewed and version-controlled.
- If SQL must be generated from metadata, use the **DB driver's identifier quoting** and **allowlisted names**; never concatenate arbitrary user input.
- Do not accept raw `WHERE`, `JOIN`, `ORDER BY`, or column expression fragments from dashboard requests.
- When allowing dynamic report views, restrict source tables/columns and SQL features via **AST/query builder policies**.
- Require approvals, auditing, and resource quotas for any trusted SQL authoring feature.
- Never mix user-request processing with schema-changing privileges.

If a user genuinely has administrative SQL privileges, that is a separate privilege tier requiring isolation from ordinary APIs, not an injection vulnerability under the same threat model.

## 34. Choose a permission model around a clear security contract

Before writing DDL, answer exactly **which roles see which rows/columns** and **which roles can create/modify structures**.

Example model:

| Role | SELECT view | SELECT base table | DML base table | CREATE/DROP view |
| --- | --- | --- | --- | --- |
| `api_reader` | Approved API views only | No (if using owner-view) | No | No |
| `api_writer` | Per business logic | Restricted per design | Only permitted tables/actions | No |
| `reporting_job` | Reporting views | Per job/data scope | Usually no | No |
| `view_owner` | Owns view | Minimal source rights for view to run | No if unneeded | Per schema ownership |
| `migration_role` | Used for DDL/migration | Deployment privileges | Per migration | Yes |
| `database_admin` | Privileged admin | Per operational duties | Per operational duties | Yes |

**The table is a target matrix**, not `GRANT` syntax. With invoker-views, callers may need base-table privileges and the matrix must adjust accordingly.

Best practices:

1. Separate runtime roles from schema/migration ownership.
2. Never use superuser or RLS-bypassing owners for ordinary web requests.
3. Test **effective privileges**, not just by reading a migration file.
4. Review grants through role membership, `PUBLIC`, default privileges, and objects in other schemas.
5. Revoke unintended data-reading paths via functions, other views, debug endpoints, and reporting roles.
6. Apply row/column policies per DBMS when bypass prevention is required.
7. Never grant `CREATE` to application roles in schemas holding objects used by privileged code.
8. Verify connection pools/DB credentials do not accidentally run as the migration role.

**A view that filters columns while the role still has `SELECT * FROM sales.orders` is a presentation layer, not a data barrier.**

## 35. Error handling, telemetry, and secrets at the database layer

When the database denies access or a policy fails, the service must return an appropriate error without leaking schema details, credentials, or sensitive SQL query text.

An audit event might include:

```json
{
  "event": "db.view.query",
  "operation": "orders.list",
  "viewId": "reporting.order_public_v2",
  "tenantId": "tenant-a",
  "role": "api_reader",
  "rowsReturned": 20,
  "elapsedMs": 18,
  "outcome": "success",
  "correlationId": "req-104"
}
```

`tenantId` must come from verified identity, not an unauthorized `X-Tenant-Id` header; `role` and `outcome` must be supplied by service/DB instrumentation.

Monitor:

- Permission-denied errors on views/base tables.
- Queries still reading base tables directly after migration.
- RLS policy rejections where telemetry exists without leaking sensitive data.
- Changes in query plans, rows scanned, latency, sort/temp spills.
- Materialized snapshot age and refresh failures.
- Response row counts by endpoint/tenant.
- Pool connection/session variable leakage tests.
- Database errors caused by view dependency/schema changes.
- Abnormal SQL statement structures or attempts on unauthorized relations.
- Changes to view owners/grants/security attributes after migrations.

Do not log full SQL statements containing **bound parameters** or returned data by default. SQL logs can contain emails, PII, sensitive filters, or secrets.

Database errors like "permission denied for table X" belong in **controlled internal diagnostics**; API responses to clients use generic messages. Never handle a `permission denied` error by retrying under a **higher-privilege role**.

## 36. Security and functional test matrix for SQL views

Test in an **authorized staging/test database**, using a runtime-like role. Never use superuser to measure application permissions.

| Test case | Condition | Expected |
| --- | --- | --- |
| API reads view | Role `api_reader` | `SELECT` permitted |
| Direct base table read | Role granted view only | Denied if owner-view design |
| Hidden column | `fraud_score` absent from view | Caller cannot SELECT column via view |
| Query injection string | `status` resembles SQL syntax | Bound as value, statement unchanged |
| Dynamic ORDER BY | Client sends field outside enum | Rejected before DB |
| Sort direction | Value other than `asc`/`desc` | Rejected |
| Dynamic view name | Client sends arbitrary identifier | Only allowlisted registry accepted |
| Query with valid LIMIT | Page size within range | Bound parameters and bounded result |
| Oversized page size | `limit=100000` | Rejected/capped per contract |
| Tenant A | Query tenant A records | Only authorized rows |
| Tenant B | Principal A requests B's data | Blocked at authz/database |
| Request tenant ID | Differs from trusted principal tenant | Not used as authority |
| Missing tenant context | Missing RLS session state | Fail closed |
| Invalid tenant UUID | Malformed context | Controlled error, scope not opened |
| Pool connection reuse | A then B share connection | A's session state does not carry to B |
| Transaction rollback | Error after `set_config` | Context does not leak |
| Owner view + RLS | View owner has special rights | Verify row policy effectiveness |
| Invoker view | Caller lacks base privileges | Expected permission behavior |
| SECURITY DEFINER/INVOKER | Different MySQL contexts | Grants tested per mode |
| Security barrier | PostgreSQL leaky predicate lab test | No data leaked via tested channel |
| View using function | Function permissions and search path | Opens no privileged side effects |
| DML via read-only API role | `UPDATE`/`DELETE` on view | Denied |
| Updatable view + CHECK OPTION | DML moves row outside view | Rejected per DB semantics |
| DML via other paths | Base table/direct function | Only authorized roles |
| Tenant JOIN | Matching keys across tenants | No cross-tenant data mixing |
| Tenant aggregate | Count/sum of B | Invisible to A |
| Small-group aggregate | Single record | Evaluate privacy policy |
| Stale snapshot | Rights revoked before refresh | Policy on materialized data holds |
| Materialized view refresh | Unauthorized role | Denied |
| Materialized view SELECT | Ungranted caller | Denied |
| View migration | Add/drop/change column | Schema/grants/consumers remain valid |
| Role membership | Caller has inherited privileges | Does not accidentally bypass view |
| PUBLIC grants | Default schema/object privileges | No unintended grants |
| SQL function injection | Function dynamic SQL uses input | Parameterized/allowlisted inside |
| ORM lazy loading | View entity has relations | Does not query unauthorized tables/columns |
| ORM caching | Tenant A/B share object IDs | Does not reuse out-of-scope data |
| Query timeout | Slow view JOIN/aggregation | Bounded work/cancellation |
| Error response | Permission/SQL error | No schema/secret/PII leak |
| Log/CSV export | Text results contain markup/formulas | Output encoded per sink |
| Database upgrade | Planner/engine version change | Functional/security regressions pass |

**An HTTP test seeing status 403 alone is insufficient** if the app queried before deciding authorization or cached out-of-scope data. Observe **DB statements, result rows, side effects, and cache state**.

## 37. Unit test: ensuring binding instead of input concatenation

Example of a Node.js repository function accepting only verified values:

```javascript
export async function listOrders(
  db,
  principal,
  { status, sortBy, direction, limit }
) {
  if (!principal?.tenantId) {
    throw new Error("Unauthorized");
  }

  const allowedStatuses = new Set(["open", "paid", "cancelled"]);
  const columns = Object.freeze({
    createdAt: "created_at",
    total: "total_cents",
  });
  const directions = Object.freeze({
    asc: "ASC",
    desc: "DESC",
  });

  if (!allowedStatuses.has(status)) {
    throw new TypeError("Invalid status");
  }
  if (typeof sortBy !== "string" ||
      !Object.hasOwn(columns, sortBy) ||
      typeof direction !== "string" ||
      !Object.hasOwn(directions, direction)) {
    throw new TypeError("Invalid sort");
  }
  if (!Number.isInteger(limit) || limit < 1 || limit > 100) {
    throw new TypeError("Limit out of range");
  }

  const text =
    `SELECT id, status, total_cents
       FROM reporting.order_public
       WHERE tenant_id = $1 AND status = $2
       ORDER BY ` + columns[sortBy] + " " + directions[direction] +
    `, id ASC
       LIMIT $3`;

  return (await db.query(text, [
    principal.tenantId, status, limit,
  ])).rows;
}
```

And a unit test with a fake DB:

```javascript
import test from "node:test";
import assert from "node:assert/strict";

test("untrusted status is always bound as data", async () => {
  const calls = [];
  const fakeDb = {
    query: async (text, params) => {
      calls.push({ text, params });
      return { rows: [] };
    },
  };

  await listOrders(
    fakeDb,
    { tenantId: "tenant-a" },
    { status: "paid", sortBy: "createdAt",
      direction: "desc", limit: 20 }
  );

  assert.equal(calls.length, 1);
  assert.match(calls[0].text, /WHERE tenant_id = \$1 AND status = \$2/);
  assert.deepEqual(calls[0].params, ["tenant-a", "paid", 20]);
  assert.match(calls[0].text, /ORDER BY created_at DESC/);
});

test("rejects unknown sort before database query", async () => {
  let called = false;
  const fakeDb = {
    query: async () => { called = true; return { rows: [] }; },
  };

  await assert.rejects(
    listOrders(
      fakeDb,
      { tenantId: "tenant-a" },
      { status: "paid", sortBy: "untrusted-field",
        direction: "desc", limit: 20 }
    ),
    TypeError
  );
  assert.equal(called, false);
});
```

This test proves the repository generates SQL text with **fixed fragments** and separate values. It **does not prove tenant A is authorized for object A** or that RLS is configured properly; database integration tests are needed.

`tenantId` in the fixture does not need to be a real UUID because the fake DB does not execute SQL; when testing against PostgreSQL with a `uuid` schema, use valid UUID fixtures.

## 38. Integration test: using the application's actual database role

An integration test can initialize dedicated schemas and roles in an **isolated test database**, then run checks:

```text
Given:
  tenant A: order A1, A2
  tenant B: order B1
  runtime role = api_reader
  view = reporting.order_public
  base table = sales.orders

Test:
  - Query view with verified tenant A.
  - Query view without tenant filter, verify protection matches
    design (RLS or permission denied).
  - Query sales.orders directly, verify effective grants.
  - Query with tenant B as principal A, verify authz rejection.
  - Test session reuse A -> B -> A.
  - Test DML privileges, hidden fields, function privileges.
```

**Important note:** With an owner-view that only grants `SELECT` on the view and has no RLS/tenant predicate, `SELECT * FROM reporting.order_public` **can return multiple tenants**. That is not mysterious behavior: the view was designed to hide columns, not filter rows. If business logic expects tenant isolation, add **a genuine row-scope enforcement layer**, rather than only asserting happy-path queries containing `WHERE tenant_id=$1`.

`SET ROLE`/test database accounts can simulate permissions, provided role switching is permitted and the test does not accidentally retain administrator privileges. For production-like environments, connecting with the **exact runtime role credentials** surfaces effective privileges more reliably.

When testing RLS based on tenant session context, use **the same transaction** to set context and query, then verify that changing context retains no prior tenant's data/settings.

## 39. Case study: multi-tenant order list API

A multi-tenant SaaS product. Table `sales.orders` contains `tenant_id`, `customer_email`, `internal_note`, and `total_cents`. API `GET /orders` only needs to return status and total amount. Old design:

```javascript
// UNSAFE: missing authz and direct SQL concatenation.
app.get("/orders", async (req, res) => {
  const sql =
    "SELECT * FROM sales.orders WHERE tenant_id = '" +
    req.query.tenantId + "' AND status = '" +
    req.query.status + "' ORDER BY " +
    req.query.sortBy;

  const rows = await db.query(sql);
  res.json(rows);
});
```

### 39.1. Independent flaws

1. **SQL injection:** `tenantId`, `status`, and `sortBy` are concatenated into SQL syntax.
2. **Authorization:** tenant ID is self-declared by the client, not derived from the authenticated principal.
3. **Excessive data exposure:** `SELECT *` returns unnecessary `customer_email` and `internal_note`.
4. **Database privileges:** the app role can query the base table directly.
5. **IDOR/BOLA:** querying by tenant is insufficient to ensure per-order rights if the system has owner/project scopes.
6. **Missing pagination:** a request can return excessive rows.
7. **Caching:** response caches can mix tenants if keys are unscoped.
8. **SQL identifier injection:** dynamic `ORDER BY` cannot be fixed by value binding alone.
9. **No statement timeout:** filters/sorts can cause huge DB scans.
10. **Logging/privacy:** error logs or raw SQL contain PII.
11. **Schema drift:** adding sensitive columns to the base table can unintentionally surface through `SELECT *`.
12. **Missing negative tests:** API working for tenant A does not prove it cannot read B.

### 39.2. Fixed design: view exposing only needed columns

```sql
CREATE VIEW reporting.order_public AS
SELECT
    id,
    tenant_id,
    status,
    total_cents,
    created_at
FROM sales.orders;
```

Use runtime role `api_reader` with SELECT on the view and no direct base-table SELECT under the owner-view model. Choose a dedicated least-privilege view owner. Establish separate row isolation: authenticated-tenant filter + object authorization in the service, or a clearly designed RLS/row-filtering database policy.

**Never claim creating this view alone isolates tenants.** `SELECT * FROM reporting.order_public` can still contain rows from multiple tenants if the caller has access and no row policy exists.

### 39.3. New API

```text
GET /orders?status=paid&sortBy=createdAt&direction=desc&limit=20
  -> authenticate principal
  -> derive authorized tenant from session
  -> validate status enum, sort enum, limit range
  -> authorize orders.list within tenant
  -> execute parameterized SELECT from view
  -> apply RLS/role/row policy as designed
  -> return typed DTO with explicit fields
  -> audit without raw PII
```

When a route requests a specific order:

```sql
SELECT id, status, total_cents
FROM reporting.order_public
WHERE tenant_id = $1 AND id = $2;
```

The service still verifies whether the caller has rights on `id` if permissions are finer-grained than tenant-level. Do not use the `SELECT` returning a row as a reason to skip action-level permission checks.

### 39.4. Experimental criteria to meet

- Unknown `status` input is rejected by schema and does not alter the SQL statement.
- `sortBy` selects columns only from allowlist; no raw input concatenation.
- Account A cannot view B's orders via the API, reporting API, or cache.
- `api_reader` cannot directly read the base table in the chosen model.
- The view omits `customer_email` and `internal_note`.
- A query missing a tenant filter **must not widen scope** if the security contract requires DB enforcement; if enforced only in the service, include tests against every filter-bypass path and document the defense-in-depth gap.
- RLS/permission errors are never retried on an admin connection.
- Pagination and query deadlines work on large datasets.
- Migrations/replacements do not accidentally restore `SELECT *`.
- Audits do not expose parameter values or sensitive data.
- Owner/invoker mode and effective grants are tested under the runtime role.
- Side channels from aggregates/functions are reviewed against the threat model.

## 40. Migration plan from base-table access to SQL views

A system with many repository queries against base tables should transition in phases:

**Phase 1 — Inventory.** Find endpoints, jobs, ORM repositories, and scripts reading `sales.orders`; classify purpose, required columns, tenant scope, and privileges.

**Phase 2 — Contract design.** Define view columns/rows by use case, owner/invoker mode, grants, RLS, performance targets, and fallback policies.

**Phase 3 — Create new versioned views.** Migrations run under an approved DDL role; use explicit columns/schema qualification.

**Phase 4 — Unit + integration tests.** Verify parameter binding, sort allowlists, row scope, grants, and materialized policies if applicable.

**Phase 5 — Switch runtime code.** ORMs/repositories query via the view into typed DTOs; never pass raw `SELECT *` from the view straight into responses.

**Phase 6 — Reduce privileges.** Once all required consumers have migrated, revoke direct base-table privileges per permission model. Check role memberships and other pathways.

**Phase 7 — Observe production.** Monitor permission errors, query latency, row counts, query plans, leaks, cache behavior, and rollback readiness.

**Phase 8 — Remove legacy.** Clean up old code paths, unused views, overprivileged roles, stale query templates, and update onboarding docs.

**Rollback must be planned from the start.** Never restore broad base-table read privileges to an API role without a risk assessment just to "quickly fix a permission error".

## 41. Common misconceptions

| Misconception | Why it is wrong | Proper practice |
| --- | --- | --- |
| "Using SQL views eliminates SQL injection" | Callers can still concatenate values/identifiers into `SELECT FROM view` | Bind values; allowlist identifiers |
| "A VIEW automatically hides all sensitive columns" | Caller may hold grants on other tables/views | Least privilege + effective grant tests |
| "A view always filters tenants" | A view projection can return all tenants | Separate row policy/authz |
| "Views are always read-only" | Some views are updatable and support DML | Restrict DML grants; review CHECK OPTION |
| "RLS always follows the caller when querying via a view" | Owner-view vs invoker-view semantics exist | Verify DB version and security mode |
| "`security_invoker` grants view-only without table rights" | Invoker may require underlying privileges | Design roles/grants accordingly |
| "`security_barrier` stops all information leaks" | Does not fix grants, aggregate/timing leaks, or authz | Barrier + privileges + privacy review |
| "`WHERE` always executes in written order" | Optimizers are allowed to transform expressions | Do not rely on text order for secrecy |
| "`WITH CHECK OPTION` is RLS" | Only preserves view predicate for DML per rules | Separate RLS/authz/grants |
| "Materialized views always enforce base-table RLS" | Snapshots are objects with separate grants/refresh | Separate snapshot grants/scope |
| "A VIEW is an index, so queries are surely faster" | Normal views usually have no separate storage/index | EXPLAIN, base indexes, quotas |
| "Having a tenant ID in the query means authorized" | ID can be self-declared by client | Principal-derived, authorized tenant |
| "RLS using a custom session variable cannot be bypassed" | Arbitrary SQL can alter context if permitted | Prevent SQLi, trusted boundaries/roles |
| "SQL identifiers can be bound like values" | Placeholders do not replace column/table syntax | Trusted enum-to-SQL mapping |
| "Adding a column to a table won't affect views" | Queries/permissions/migrations can alter behavior | Versioned schema tests |
| "Mapping a view in an ORM is enough security" | ORMs have lazy loading/raw SQL/cache and distinct DB grants | Repo/authz/DB tests |
| "Aggregates return no PII so they leak no data" | Can infer from small groups or repeated filtering | Privacy/aggregation policies |
| "The API returned 403 so the DB wasn't touched" | Queries/side effects may occur before the error | Test DB activity & cache state |
| "Make the view owner admin for convenience" | High-privilege owners can bypass row policies | Dedicated least-privilege owner |
| "A test suite running as superuser is enough" | Superuser can bypass permissions/RLS | Test with runtime role |

## 42. Code review checklist: SQL views and injection prevention

1. Are views created from **trusted migration sources**, not raw client SQL?
2. Do `SELECT FROM view` queries use **parameterized values** instead of string concatenation?
3. Are view/column names, `ORDER BY`/directions, and identifiers **server-allowlisted**?
4. Is Tenant ID derived from authenticated/authorized context rather than raw requests?
5. Is object/action/field authorization independent of the view?
6. Does the view expose only **necessary columns**, avoiding arbitrary `SELECT *`?
7. Can hidden columns leak via direct base-table grants, functions, or other views?
8. Does the runtime role hold least privilege, separate from migration/DB admin roles?
9. Does the view owner/definer have higher rights than needed or bypass RLS?
10. If using an invoker-view, have underlying privileges and direct-table access been reviewed?
11. Is PostgreSQL `security_barrier` needed for predicates and leaky functions?
12. Are function/security contexts and search paths of called routines understood?
13. Do database RLS/row policies enforce under the right identity, ownership, and role membership?
14. For tenant session context, are same-transaction/client, rollback, and pool isolation tests in place?
15. Is a session variable mistaken for an unalterable identity if an attacker has SQL capability?
16. Does a view with multiple JOINs ensure tenant scope on **every required table**?
17. Can view aggregates leak information via small cohorts/filters/differencing?
18. Do materialized views have separate grants, refresh roles, snapshot access, and freshness policies?
19. Are normal views treated strictly as logical queries rather than assumed to have their own index?
20. Are pagination, DB statement timeouts, concurrency, and result-size quotas enforced?
21. Have updatable-view semantics been reviewed and only `SELECT` granted for read-only APIs?
22. If using `WITH CHECK OPTION`, are out-of-predicate DML and alternative DML paths tested?
23. Can ORM caching/lazy loading query base tables or mix tenants?
24. Are there unit tests for bind values, sort allowlists, and data types?
25. Are there integration tests with **real role credentials**, not just superuser?
26. Are there negative tests for hidden fields, direct tables, cross-tenant rows, and denied actions?
27. Do query errors/logs avoid leaking SQL texts, secrets, PII, and stack traces?
28. Do view/schema migrations audit grants, owners, RLS, view dependencies, and query plans?
29. Are regression tests run after DB/ORM/dependency version upgrades?
30. Is there a separate authorization workflow for report authoring if dynamic SQL is offered?
31. Is second-order data from saved filters/configs/dashboard reports defended when using query builders?
32. Do view outputs going to HTML/CSV/JSON apply sink-appropriate encoding?
33. When view permissions change, have caches, snapshots, and clients still using old views been reviewed?
34. Is there an owner for view contracts, schema policies, and performance budgets?
35. When admission/queries fail, does code fail closed rather than retrying with a privileged connection?

## 43. Takeaways

A **SQL view** turns a query with explicit columns, JOINs, and expressions into a **named database interface** that can be granted separately. It is useful for limiting **which columns/relations an application role can access directly**, reducing duplicated query logic, and standardizing returned data.

However, **views are not injection filters**. Caller SQL must still use parameter binding for values and allowlists for identifiers; RLS, tenant/object/field authorization, and effective database grants must be designed independently. **Owner/definer vs invoker** is a critical security decision: default view behavior, `security_invoker`, `security_barrier`, ownership chaining, and RLS can differ across DBMSs/versions. Never blindly apply a PostgreSQL model onto MySQL, SQL Server, or Oracle.

Normal views differ from materialized views in storage, refresh, permissions, and cost. A view can be updatable; `WITH CHECK OPTION` preserves DML invariants within supported rules, rather than replacing row policies or business authorization. When using views for tenants/reporting, test **SQLi, grants, hidden fields, cross-tenant access, planner/performance, connection pooling, snapshots, and side channels**.

Mental model to remember: **server-controlled SQL source → bound values → authorized database role/view → right row/column policy → typed output per sink**. A view is **one layer** in the defense chain, not a replacement for the others.
