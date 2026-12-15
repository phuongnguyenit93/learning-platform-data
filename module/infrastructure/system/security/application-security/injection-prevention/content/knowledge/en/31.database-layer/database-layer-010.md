# Injection does not bypass authorization

## Learning objectives

After this lesson, you can:

- Distinguish **injection prevention** from **authorization**: parameterization prevents data from being interpreted as commands; authorization decides **which resources** the caller may read/modify/delete.
- Explain why **a SQL query using prepared statements can still leak data** if tenant/owner conditions are omitted or an unauthorized object is accessed.
- Recognize **BOLA/IDOR**, **broken function-level authorization**, field-level access control flaws, mass assignment, and cross-tenant data exposure at the database layer.
- Design **authorization invariants** across principal, tenant, resource, and action; embed permission conditions into repository queries without taking `tenantId` or `ownerId` from requests as authority.
- Understand how injection can subvert a permission check when SQL/NoSQL queries are built unsafely, while **preventing injection does not automatically supply missing authorization conditions**.
- Combine parameter binding, explicit SQL identifiers, row/column scoping, database grants, Row-Level Security (RLS), transactions, and auditing appropriately.
- Review Node.js, Python, ORM, GraphQL, and MongoDB examples; spot traps around `findUnique`, `UPDATE`/`DELETE`, nested relations, query builders, stored procedures, and caches.
- Write a test matrix covering same-tenant/cross-tenant, same-role/cross-role, read/write/delete, pagination, exports, searches, bulk operations, and permission errors.

This lesson belongs to the **Database layer** chapter of module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. The module examines injection when untrusted data is interpreted as commands, queries, or executable syntax: SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, alongside parameterization, output encoding, testing, and context-aware defenses. Here, **database queries are sinks** and **data authorization is a business invariant** that must be upheld even when queries have zero injection. No additional notes from `SPECIAL_NOTE`.

## 1. Understanding the title accurately: two boundaries not to confuse

**"Injection does not bypass authorization"** is a design goal: untrusted data must never alter query logic to circumvent authorization barriers. However, that phrase **does not mean** an application that prevents SQL injection automatically has proper authorization, nor that injection can never bypass permission checks.

There are two independent questions:

1. **Injection safety:** Can user data be interpreted as unintended SQL/NoSQL syntax, operators, identifiers, or commands?
2. **Authorization:** Even after building a valid query, is the caller permitted to access **each row, field, and action** the query touches?

A secure system must achieve **both**. Failing either one can still lead to unauthorized data exposure or modification.

## 2. First example: fully parameterized SQL with broken authorization

An API:

~~~http
GET /api/orders/o_200
Authorization: Bearer [user-A-token]
~~~

Repository:

~~~js
// Properly parameterized, YET missing owner/tenant check.
async function loadOrder(db, orderId) {
  const result = await db.query(
    "SELECT id, customer_id, total_cents FROM orders WHERE id = $1",
    [orderId]
  );

  return result.rows[0] ?? null;
}
~~~

The client cannot inject arbitrary SQL strings through `$1`, yet if ID `o_200` belongs to user B, user A can still read B's order unless the database enforces an additional policy.

This is **Broken Object Level Authorization (BOLA)**, often called **IDOR** when object IDs are caller-specified. No SQL injection is needed for the flaw to occur.

Missing permission condition: **the order must lie within the set of orders the caller is permitted to view**.

## 3. A fix: deriving scope from trusted context

A safer approach:

~~~js
async function loadVisibleOrder(db, orderId, principal) {
  if (!principal?.authenticated ||
      !principal.tenantId ||
      !principal.userId) {
    throw new Error("Authentication required");
  }

  const result = await db.query(
    `SELECT o.id, o.customer_id, o.total_cents
       FROM orders o
      WHERE o.id = $1
        AND o.tenant_id = $2
        AND o.customer_id = $3`,
    [orderId, principal.tenantId, principal.userId]
  );

  return result.rows[0] ?? null;
}
~~~

Here, all three values are bound as data:

- `orderId`: target resource identifier from the request.
- `principal.tenantId`: backend-authenticated/issued tenant, never taken from query/body as a self-declared authority.
- `principal.userId`: authenticated principal holding ownership under the assumed business model.

This is only **one example permission model**: support staff, administrators, or shared-order collaborators may need different rules. Instead of letting arbitrary roles drop conditions carelessly, model permissions explicitly in the service/repository or policy engine.

## 4. Diagram: injection control and authorization control are independent

~~~mermaid
flowchart TD
  C["Client sends ID, filter, sort, payload"] --> P["Parser + schema validation"]
  P --> S["Authenticated principal from trusted context"]
  S --> A{"Is principal allowed action on resource?"}
  A -->|"No"| X["Reject / no data"]
  A -->|"Yes"| Q["Repository with tenant/owner scope"]
  Q --> B["Parameterized values + allowlisted SQL structure"]
  B --> DB["Database; RLS/grants if present"]
  DB --> O["Return only approved rows/fields"]
  C -. "Never chooses" .-> T["tenant/owner/role authority"]
  C -. "Never becomes syntax" .-> Y["Raw SQL/NoSQL source"]
~~~

In practice, **authorization** may be evaluated **before the query** (action/tenant permissions), **inside the query** (row scoping), and **after resolving the record** (record-specific policies). What matters is not a single location, but ensuring **no access path skips required checks**.

## 5. Four questions when evaluating any data access path

| Question | Example | Control |
| --- | --- | --- |
| **Who?** | Which principal, which tenant? | Verify identity and scope server-side |
| **What?** | Which order, invoice, customer? | Resolve resource and check tenant/owner/ACL |
| **Action?** | Read, update, delete, export, approve? | RBAC/ABAC/capabilities per action |
| **How?** | How is SQL/NoSQL constructed? | Parameters, identifier allowlists, safe query APIs |

Even when every query value is safely bound, a caller is not automatically allowed to invoke `approveInvoice` or read `supplierCost`.

**Permission is a relation among principal, action, and resource**, not a blanket checkbox on a request.

## 6. SQL injection can subvert permission checks when queries are unsafe

Compare a SQL statement concatenated from input:

~~~js
// INTENTIONALLY FLAWED: client id becomes SQL syntax.
const sql =
  "SELECT * FROM orders WHERE tenant_id = '" +
  trustedTenantId + "' AND id = '" + rawId + "'";
~~~

This can break query grammar if `rawId` contains characters parsed as SQL syntax. In such cases, injection can alter boolean expressions and **bypass part of the permission filter**.

No exploit payload is needed to spot the flaw: any input capable of escaping the **data literal context** signals that SQL modification power has been handed to the caller.

Proper approach:

~~~js
const sql =
  "SELECT * FROM orders WHERE tenant_id = $1 AND id = $2";

const result = await db.query(sql, [
  trustedTenantId,
  validatedOrderId
]);
~~~

Parameter binding stops raw `id` from becoming SQL operators. Yet removing `tenant_id = $1` leaves the **prepared statement still capable of accessing wrong rows**.

## 7. Comparing both flaw classes on the same query

| State | Injection safety | Authorization | Outcome |
| --- | --- | --- | --- |
| Concatenated raw SQL, no tenant check | Broken | Broken | Exposed on both boundaries |
| Prepared query, no tenant check | Sound in value context | Broken | Vulnerable to BOLA/IDOR |
| Concatenated raw SQL with `WHERE tenant_id = ...` | Broken | Intended yet bypassable | Insufficiently safe |
| Prepared query + right row scope | Sound for values | Sound per evaluated policy | Desired direction |
| Prepared + row scope, yet public reads secret field | Sound | Broken at field level | Still leaks data |
| Prepared + right read scope, mutation skips action check | Sound | Broken at function level | Still modifies unauthorized data |

This table illustrates **principles**, not proof that an entire system is safe. NoSQL operators, dynamic identifiers, relational authorization, DB privileges, and concurrency also require review.

## 8. BOLA/IDOR at the database layer

**Broken Object Level Authorization** happens when an API accepts an object identifier without verifying the caller is permitted to access the specified object.

Example:

~~~http
GET /api/customers/c_100
GET /api/customers/c_101
GET /api/customers/c_102
~~~

If the API checks only "is logged in" and runs `WHERE id = $1`, a user can access other customers' IDs. **Random, UUID, or hard-to-guess IDs do not replace authorization.**

Checkpoints:

- How does each record relate to owner/tenant/ACL?
- If a customer belongs to multiple organizations, which membership scopes access?
- Do list/detail/download routes enforce matching policies?
- Can nested relations expose a customer via another order or report?
- Do caches and exports strip tenant scope?

**Never rely on ID secrecy**: UIs, logs, links, browser histories, or notifications can disclose completely valid IDs.

## 9. RBAC, ABAC, and row-level permissions

Common models:

- **RBAC:** Roles `viewer`, `editor`, `admin` allow actions by role group.
- **ABAC:** Decisions based on attributes like tenant, department, owner, object status, resource region.
- **ACL/relationship-based:** Who has shared rights on a specific resource, e.g., project members.
- **Capability-based:** Specific scoped, time-bound rights attached to a token/identifier; must be verified.

Example policy:

~~~text
CanReadOrder(principal, order):
  principal.authenticated
  AND principal.tenantId == order.tenantId
  AND (
    order.customerId == principal.userId
    OR principal holds SUPPORT role for orders in that tenant
    OR has explicit share permission
  )
~~~

**Never promote client-supplied roles or ownerIds into principal attributes.** Those attributes must come from server-controlled authentication/session/authorization services.

## 10. Authentication is a prerequisite, not a sufficient condition

Code like:

~~~js
if (!req.user) {
  return res.status(401).end();
}

return repository.getById(req.params.id);
~~~

only confirms the user logged in; it **does not prove** `req.user` is authorized for `req.params.id`.

Distinction:

~~~text
Authentication:
  Who are you?

Authorization:
  Are you allowed to perform this action on this object?

Injection prevention:
  Can the data you supply be interpreted as query syntax?
~~~

Never write in a review "the endpoint has JWT middleware so it's safe" when repository queries omit tenant/owner scoping.

## 11. Tenant scope must not come from body or query params as authority

Example request:

~~~json
{
  "tenantId": "tenant-other",
  "orderId": "o_200"
}
~~~

Wrong:

~~~js
const result = await db.query(
  "SELECT * FROM orders WHERE tenant_id = $1 AND id = $2",
  [req.body.tenantId, req.body.orderId]
);
~~~

The SQL is safely bound, yet **the tenant scope is self-declared by the attacker**. If callers are allowed to switch between tenants, the backend must determine the principal's valid tenant set and select the active tenant only after verifying membership.

Proper pattern:

~~~js
const tenantId = await authorization.resolveAllowedTenant({
  principal: req.principal,
  requestedTenantId: req.body.tenantId
});

// tenantId has passed membership/permission checks.
const result = await repository.findVisible({
  tenantId,
  orderId: req.body.orderId
});
~~~

If the product uses one tenant per session, take the tenant from trusted context. **Never treat a client-sent `tenantId` as authority merely because it is parameterized.**

## 12. Field-level authorization is independent of row-level scope

Suppose table `customers` contains:

~~~text
id | tenant_id | display_name | email | internal_note | risk_score
~~~

A member may read `display_name`, while `internal_note` and `risk_score` belong exclusively to a restricted group.

Even a tenant-scoped query:

~~~sql
SELECT *
FROM customers
WHERE tenant_id = $1 AND id = $2;
~~~

still risks leaking data if the response serializer forwards **all columns**.

Prefer:

~~~sql
SELECT id, display_name
FROM customers
WHERE tenant_id = $1 AND id = $2;
~~~

and build a response DTO containing only allowed fields. With multiple roles, use explicit projections or authorized field resolvers. **Never equate permission to read a row with permission to view every column in that row.**

**Foundational takeaway:** Syntactically valid queries cannot replace authorization checks. Row selection, column selection, action, and subject permissions must all hold.

## 13. UPDATE must also scope resource and action

A parameterized update missing an owner predicate:

~~~sql
UPDATE orders
SET shipping_note = $1
WHERE id = $2;
~~~

Has no injection via `$1`/`$2`, yet any caller permitted to reach the endpoint can edit any order by ID unless another check blocks it.

A concrete model allowing a customer to edit the shipping note on **their own draft order**:

~~~sql
UPDATE orders
SET shipping_note = $1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = $2
  AND tenant_id = $3
  AND customer_id = $4
  AND status = 'DRAFT'
RETURNING id, shipping_note;
~~~

`status = 'DRAFT'` is a **server-enforced business rule**, not a client-selectable flag to skip workflows. `tenant_id`/`customer_id` come from trusted context.

**Important:** For `approve`, `refund`, or `delete` actions, policies differ completely. Never reuse one `WHERE` clause and assume all mutations are safe.

## 14. DELETE and affected row counts

A Node.js snippet using `pg`:

~~~js
async function deleteOwnDraftOrder(db, principal, orderId) {
  if (!principal?.tenantId || !principal?.userId) {
    throw new Error("Unauthenticated");
  }

  const result = await db.query(
    `DELETE FROM orders
      WHERE id = $1
        AND tenant_id = $2
        AND customer_id = $3
        AND status = 'DRAFT'
    RETURNING id`,
    [orderId, principal.tenantId, principal.userId]
  );

  if (result.rowCount === 0) {
    // Avoid disclosing whether ID is nonexistent or belongs to another user.
    return {deleted: false};
  }

  return {deleted: true};
}
~~~

Depending on the API contract, return `404`, `403`, or an idempotent outcome without revealing whether unauthorized resources exist. **Never return raw SQL/params or unauthorized row contents** in error responses.

When using soft delete, substitute `UPDATE ... SET deleted_at = ...` while preserving **permission conditions in WHERE** and consistent state checks.

## 15. Never check permissions after an UPDATE has already run

An anti-pattern:

~~~js
// WRONG: data was already modified before checking permissions.
await db.query(
  "UPDATE invoices SET status = $1 WHERE id = $2",
  ["APPROVED", invoiceId]
);

const authorized = await authz.canApprove(
  principal, invoiceId
);

if (!authorized) throw new Error("Forbidden");
~~~

Without a transaction, the side effect already happened. Even inside a transaction, misplaced check-after-action patterns invite races and gaps along other code paths.

Proper design:

1. Verify the caller holds **action permission** at the service layer.
2. Execute the **tenant/resource/state-scoped** mutation inside a transaction where needed.
3. If permission depends on record status/ownership, reverify inside the transaction or embed conditions straight into `WHERE`.
4. Check `rowCount`/`RETURNING` and never treat zero affected rows as silent success.
5. Never emit external side effects (email/webhooks) before transaction commit; consider a transactional outbox where fitting.

## 16. Bulk operations must account for every ID

An API:

~~~json
{
  "ids": ["o_1", "o_2", "o_3"],
  "action": "archive"
}
~~~

Wrong despite parameter binding:

~~~sql
UPDATE orders
SET archived_at = CURRENT_TIMESTAMP
WHERE id = ANY($1);
~~~

If `ids` includes an out-of-tenant order, the database can modify it. Constrain **tenant, role, state, and owner** across the entire set:

~~~sql
UPDATE orders
SET archived_at = CURRENT_TIMESTAMP
WHERE id = ANY($1)
  AND tenant_id = $2
  AND customer_id = $3
  AND status IN ('FULFILLED', 'CANCELLED')
RETURNING id;
~~~

Mandatory business decisions:

- Is **partial success** acceptable, or must the whole batch fail if one ID is unauthorized?
- Should duplicate IDs be rejected?
- Are ID counts, byte sizes, and execution duration capped?
- Does the response reveal which unauthorized IDs exist?
- If all-or-nothing is required, use a transaction and verify matched row counts/scoping properly to prevent races.
- Audits log caller, action, and valid resource counts without leaking unauthorized details.

**Parameterizing a list of IDs does not replace per-ID permission checks.**

## 17. ORMs do not automatically solve object authorization

Prisma-style TypeScript example:

~~~ts
// Insufficient: ID is input and can belong to another tenant.
const order = await prisma.order.findUnique({
  where: {id: input.id}
});
~~~

An explicitly scoped query:

~~~ts
const order = await prisma.order.findFirst({
  where: {
    id: input.id,
    tenantId: principal.tenantId,
    customerId: principal.userId,
    deletedAt: null
  },
  select: {
    id: true,
    status: true,
    totalCents: true
  }
});
~~~

Notes:

- `principal.tenantId` and `principal.userId` are **already authenticated**; never take them raw from requests.
- `findFirst`/`findUnique` depend on ORM schema/version and unique constraints; the goal is ensuring **scope predicates** take effect.
- `select` restricts returned fields; never treat a raw entity object as a response DTO.
- ORMs prevent many SQL injection classes when their APIs are used right, yet `rawQuery`, dynamic sorts/fields, and unsafe interpolation still require review.
- When supporting **admin scope**, define permitted tasks and tenants explicitly; never casually pass `undefined` to drop every filter.

## 18. ORM scopes, global filters, and soft deletes

Some ORMs offer global query filters or scopes adding defaults like:

~~~text
tenant_id = trustedTenant
deleted_at IS NULL
~~~

These help as **defense in depth**, yet inspect:

- Do raw SQL queries bypass the filter?
- Do eager-loaded relations apply the same tenant scope?
- Do bulk updates/deletes apply the filter?
- Do background jobs/migrations run under broader scopes?
- Are admin `unscoped()` or `ignoreQueryFilters()` escapes called carelessly?
- Do caches and DataLoaders respect tenant scope?
- Are soft-deleted records still exposed in search/export/count APIs?

Never assume "because we use an ORM, every repository enforces authorization." Test paths that **intentionally bypass scopes** and ensure only authorized, audited code can use them.

## 19. Relation access: parent–child ownership must be verified

Suppose `order_lines` stores `order_id`, while `orders` stores tenant/owner. An endpoint:

~~~http
GET /api/order-lines/line_123
~~~

Wrong if running only:

~~~sql
SELECT *
FROM order_lines
WHERE id = $1;
~~~

One way to bind scope via the parent:

~~~sql
SELECT l.id, l.sku, l.quantity
FROM order_lines AS l
JOIN orders AS o ON o.id = l.order_id
WHERE l.id = $1
  AND o.tenant_id = $2
  AND o.customer_id = $3;
~~~

Permissions depend on **the parent order**, as lines need not carry `tenant_id` directly. If lines can be shared via group/project ACLs, join against the matching membership/permissions table.

**Never assume parent ownership just because the URL contains a parent ID.** Endpoint `GET /orders/:orderId/lines/:lineId` must verify `lineId` **genuinely belongs to the authorized `orderId`**.

## 20. Pagination, search, counts, and exports also need scope

An app might guard detail views yet overlook lists/exports:

~~~sql
-- Wrong for multi-tenant unless guarded at another layer.
SELECT id, status
FROM invoices
ORDER BY created_at DESC
LIMIT $1;
~~~

Must be scoped:

~~~sql
SELECT id, status
FROM invoices
WHERE tenant_id = $1
  AND owner_id = $2
ORDER BY created_at DESC, id DESC
LIMIT $3;
~~~

Never overlook:

- Search autocomplete and full-text search.
- `COUNT(*)`, aggregate sums, dashboard metrics.
- CSV/XLSX exports, scheduled reports, and email attachments.
- Pagination cursors potentially holding IDs from another tenant.
- GraphQL list fields, nested connections, DataLoader fetches.
- Archive/history endpoints and audit events.
- Row counts/errors/statuses potentially revealing existence of unauthorized data.

Even when responses omit item details, aggregates or total counts can still expose another tenant's activity.

## 21. Dynamic sorting, projections, and query structure

Binding data values is mandatory, yet bind placeholders cannot directly replace **SQL identifiers** or keywords.

Wrong example:

~~~js
const sql =
  "SELECT " + req.query.columns +
  " FROM invoices ORDER BY " + req.query.sort;
~~~

An allowlist mapping:

~~~js
const SORT_SQL = Object.freeze({
  NEWEST: "i.created_at DESC, i.id DESC",
  AMOUNT_ASC: "i.total_cents ASC, i.id ASC",
  AMOUNT_DESC: "i.total_cents DESC, i.id DESC"
});

function buildOrderBy(sort) {
  if (!Object.hasOwn(SORT_SQL, sort)) {
    throw new Error("Unsupported sort");
  }
  return SORT_SQL[sort];
}

async function listInvoices(db, principal, {sort, limit}) {
  if (!Number.isInteger(limit) || limit < 1 || limit > 100) {
    throw new Error("Invalid limit");
  }

  const sql = `
    SELECT i.id, i.status, i.total_cents
      FROM invoices i
     WHERE i.tenant_id = $1 AND i.owner_id = $2
     ORDER BY ${buildOrderBy(sort)}
     LIMIT $3
  `;

  return (await db.query(sql, [
    principal.tenantId, principal.userId, limit
  ])).rows;
}
~~~

Here interpolation inserts only one of **three controlled constant SQL literals**, never raw user strings. `limit` and resource identifiers remain bound values.

**A sort allowlist does not grant permission to read sensitive fields**: a field might be omitted from output, yet letting callers sort/filter by it still lets them infer data. Review **search/sort/filter permissions** separately.

## 22. Data integrity: INSERT must assign owner from server

A parameterized INSERT can still violate permissions:

~~~sql
INSERT INTO invoices (tenant_id, owner_id, amount_cents)
VALUES ($1, $2, $3);
~~~

If `$1` and `$2` come from the client, a user can create records under another tenant or owner. That is not SQL injection; it is **mass assignment / broken authorization**.

Proper direction:

~~~js
async function createInvoice(db, principal, input) {
  // principal is authenticated; amount is schema-validated.
  if (!Number.isSafeInteger(input.amountCents) ||
      input.amountCents <= 0 ||
      input.amountCents > 10_000_000) {
    throw new Error("Invalid amount");
  }

  return (await db.query(
    `INSERT INTO invoices
       (tenant_id, owner_id, amount_cents, status)
     VALUES ($1, $2, $3, 'DRAFT')
     RETURNING id, amount_cents, status`,
    [principal.tenantId, principal.userId, input.amountCents]
  )).rows[0];
}
~~~

**Never include `tenantId`, `ownerId`, `approved`, `role`, or `isAdmin` in generic create DTOs** when they are server-managed fields. If business rules allow creating on someone else's behalf, make that a separate action with dedicated permission checks.

## 23. Transactions and TOCTOU: permissions can change between check and write

A flow:

~~~text
T0: read order and verify user has permission to edit
T1: someone else changes owner/status/permission
T2: UPDATE by id alone
~~~

The T0–T2 window creates a race when permission relies on mutable state.

Mitigations:

- Embed scope and state checks straight into the **actual UPDATE/DELETE statement**.
- Use transactions when multiple operations require consistency.
- Consider row locks (`SELECT ... FOR UPDATE`) when business logic requires it, then update inside the same transaction.
- Use optimistic concurrency with `version` where appropriate.
- Check affected rows; never rely solely on stale pre-transaction checks.
- Avoid external side effects (email/payments) before commit; use outbox/idempotency where needed.

Not every route needs locking, yet whenever ownership or state changes can grant/revoke permissions mid-mutation, **authorization must still hold at the moment of the side effect**.

## 24. Database least privilege as a complementary defense layer

Applications should never connect to the database as superuser/owner with broad rights by default.

Separate into:

- Read-only reporting service: `SELECT` on needed views/tables only.
- Application service: `SELECT/INSERT/UPDATE` within required scope; restrict `DELETE` if unneeded.
- Migration/admin jobs: separate DB role, credentials kept out of API runtime.
- Public query services: no access to secrets tables or sensitive audit internals.
- Database functions/procedures: audit `EXECUTE` grants and owner/definer rights.

Restricting DB rights shrinks impact if injection or an app-layer authorization bug occurs. Yet **`GRANT SELECT ON orders` does not verify per-row ownership**; row-level policies or matching WHERE/auth logic are still needed.

## 25. PostgreSQL RLS: blocking cross-tenant access at a deeper layer

PostgreSQL **Row-Level Security (RLS)** lets the database automatically append row access conditions per policy. It is a strong option for multi-tenant systems when deployed properly.

Example assuming `orders.tenant_id` is a UUID and the application sets trusted tenant context inside a transaction:

~~~sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_policy
ON orders
FOR ALL
USING (
  tenant_id = NULLIF(
    current_setting('app.tenant_id', true), ''
  )::uuid
)
WITH CHECK (
  tenant_id = NULLIF(
    current_setting('app.tenant_id', true), ''
  )::uuid
);
~~~

Meaning:

- `USING`: rows a role can see/modify/delete under policy.
- `WITH CHECK`: **new row values** produced by `INSERT`/`UPDATE` must satisfy the condition.
- If context is unset, comparing against `NULL` is not true, so the example policy tends to **fail closed** for RLS-enforced roles.
- RLS applies per **executing database role**, with exemptions for table owners/privileged roles as noted next.
- This is an **illustrative policy skeleton**, insufficient alone for role/customer/sharing models and not proof all DB objects are RLS-protected.

Test every action — `SELECT`, `INSERT`, `UPDATE`, `DELETE` — plus nested views/functions, not just one read query.

## 26. PostgreSQL: setting tenant context inside the right transaction

When a connection pool reuses database connections, **session-scoped** context easily corrupts unless reset. One PostgreSQL pattern sets a **transaction-local** custom setting:

~~~python
def load_order_in_tenant(conn, trusted_tenant_id, order_id):
    # trusted_tenant_id comes from authz context, never raw request data.
    with conn.transaction():
        conn.execute(
            "SELECT set_config('app.tenant_id', %s, true)",
            (str(trusted_tenant_id),)
        )
        row = conn.execute(
            "SELECT id, status FROM orders WHERE id = %s",
            (order_id,)
        ).fetchone()
        return row
~~~

This snippet illustrates **psycopg 3** and PostgreSQL syntax:

- Third argument `true` requests transaction-local `set_config`.
- The `SELECT` must run **in the same transaction/connection** for context to apply.
- Never let callers pick `trusted_tenant_id` outside verified membership/permissions.
- Avoid leaving stale custom tenant contexts on pooled connections.
- If a request makes multiple DB calls, every operation needing that policy must run under valid context.
- Catch errors/missing tenants and roll back via the transaction wrapper.

**RLS relying on app-set variables does not authenticate identity by itself**: if a DB connection/role can arbitrarily set tenant and an attacker controls context or SQL, the policy can be bypassed. It is a supplementary layer, not a replacement for the identity boundary.

## 27. Cases where RLS is easily overestimated

Check these conditions before claiming "the database handles authorization automatically":

1. DB superusers or roles with **`BYPASSRLS`** bypass RLS.
2. Ordinary table owners can bypass without `FORCE ROW LEVEL SECURITY` where applicable.
3. `SECURITY DEFINER` functions can run with definer rights; review RLS effectiveness and data access.
4. Views carry differing owner/permission semantics across PostgreSQL versions/configs.
5. An overly broad policy like `USING (true)` for the app role fails to isolate tenants.
6. Having `USING` without verifying **write semantics** can break or open inserts/updates in multi-branch policies.
7. Migration jobs, reporting roles, and background workers may run with high-privilege DB credentials.
8. RLS does not hide **sensitive columns** within an authorized row.
9. RLS does not check **function-level permissions** like approving refunds unless additional policies exist.
10. SQL injection under an overly privileged role remains dangerous even when other tables enable RLS.

To subject the table-owner role to RLS, you can use:

~~~sql
ALTER TABLE orders FORCE ROW LEVEL SECURITY;
~~~

Yet a table option cannot replace **using a restricted application role**; superusers and special-privilege roles still require separation. Test with the **exact production credentials/roles**, not migration admin.

## 28. Stored procedures, SECURITY DEFINER, and dynamic SQL

Stored procedures/functions help encapsulate access logic, yet fail to guarantee authorization if:

- API callers can invoke any procedure under overly broad privileges.
- Procedures omit principal/tenant checks.
- Procedures build dynamic SQL via string concatenation.
- `SECURITY DEFINER` runs with higher privileges than the caller without checking actions.
- `EXECUTE` privileges are granted too broadly.
- Functions use uncontrolled `search_path` and dynamic object resolution.
- Triggers/side effects fire even when input data is unauthorized.

An **injection-safe** stored procedure can still delete an unauthorized record if authorization logic is missing. Conversely, a procedure checking ownership yet building unsafe dynamic SQL still has injection risks.

In PostgreSQL, sensitive functions need careful review of `SECURITY INVOKER` vs. `SECURITY DEFINER`, `search_path`, roles/grants, row policies, and proper parameterized dynamic SQL. Never pass untrusted SQL identifiers without allowlists/grammar-appropriate quoting.

**The strongest barrier is withholding the capability to execute sensitive actions from unauthorized callers**, paired with scoped data predicates right on database operations.

## 29. NoSQL: structured APIs do not mean automatic authorization

A MongoDB query can be syntactically safe yet unauthorized:

~~~js
// Broken authorization: knowing an object ID lets anyone read it.
const invoice = await invoices.findOne({
  _id: new ObjectId(rawId)
});
~~~

Proper scope:

~~~js
function requireObjectId(raw) {
  if (typeof raw !== "string" ||
      !/^[a-fA-F0-9]{24}$/u.test(raw)) {
    throw new Error("Invalid invoice ID");
  }
  return new ObjectId(raw);
}

async function findVisibleInvoice(collection, principal, rawId) {
  if (!principal?.tenantId || !principal?.userId) {
    throw new Error("Unauthenticated");
  }

  return collection.findOne(
    {
      _id: requireObjectId(rawId),
      tenantId: principal.tenantId,
      ownerId: principal.userId
    },
    {
      projection: {
        _id: 1,
        status: 1,
        totalCents: 1
      }
    }
  );
}
~~~

This illustrates MongoDB's driver with `ObjectId` imported from the library. Checking 24 hex characters is an example ID policy; real schemas may differ.

**Two separate layers:**

- Queries use only **code-defined operators and fields**, never letting raw inputs become `$where`, `$or`, aggregation stages, or arbitrary filter objects.
- Queries take `tenantId`/`ownerId` from a **trusted principal**, never client bodies/queries.

A query document `{tenantId: ...}` built as an object literal still provides zero authorization if the tenant value is self-declared by the client.

## 30. NoSQL object spread can erase or overwrite scope

Anti-pattern:

~~~js
// Wrong: client keys can overwrite tenantId or inject operators.
const filter = {
  tenantId: principal.tenantId,
  ...request.body.filter
};

const results = await collection.find(filter).toArray();
~~~

Depending on data and driver, a raw filter object can also inject operators altering query semantics. **Never spread unvalidated data into security-sensitive queries.**

Proper direction:

~~~js
function buildSearchFilter(principal, input) {
  const filter = {
    tenantId: principal.tenantId,
    deletedAt: null
  };

  if (input.status !== undefined) {
    if (!["DRAFT", "PAID"].includes(input.status)) {
      throw new Error("Unsupported status");
    }
    filter.status = input.status;
  }

  if (input.minTotal !== undefined) {
    if (!Number.isSafeInteger(input.minTotal) ||
        input.minTotal < 0) {
      throw new Error("Invalid minTotal");
    }
    filter.totalCents = {$gte: input.minTotal};
  }

  return filter;
}
~~~

`$gte` is a **code-constructed operator**, not a raw client-supplied key. Still verify caller permissions for search and this collection, plus limits/pagination.

## 31. GraphQL resolvers: a valid field can still read the wrong record

GraphQL schema validation confirms fields exist on a type, yet **never verifies whether a user is permitted to access every record**.

Example:

~~~graphql
type Query {
  invoice(id: ID!): Invoice
}

type Invoice {
  id: ID!
  totalCents: Int!
  customerEmail: String
  internalNote: String
}
~~~

Insufficient resolver:

~~~js
const resolvers = {
  Query: {
    invoice: (_, {id}, ctx) =>
      ctx.db.invoice.findUnique({where: {id}})
  }
};
~~~

For multi-tenant apps, call an explicitly scoped data service:

~~~js
const resolvers = {
  Query: {
    invoice: (_, {id}, ctx) =>
      ctx.services.invoices.findVisibleById({
        invoiceId: id,
        principal: ctx.principal,
        tenantId: ctx.principal.tenantId
      })
  },
  Invoice: {
    internalNote: (invoice, _, ctx) =>
      ctx.permissions.canReadInternalNote(ctx.principal, invoice)
        ? invoice.internalNote
        : null
  }
};
~~~

In production, field resolvers may need async authorization and GraphQL nullability/error contracts; this illustrates the **logic model**. If `internalNote` should never exist for public users, consider removing it from the public schema instead of returning null.

**GraphQL variables, query validation, and aliases/fragments do not replace authorization inside nested resolvers.**

## 32. Caches or DataLoaders can break tenant isolation

Example of a shared cache keyed solely by:

~~~text
cache key: invoice:i_123
cached value: Invoice owner=tenant-A, internal fields...
~~~

If tenant B can look up that same ID and receive the cached result, the repository query may be properly scoped while **the cache layer bypassed scope**.

Principles:

1. Include tenant/permission scope in cache keys or namespaces **whenever results depend on scope**.
2. Prefer request-scoped DataLoaders for authorization-sensitive data.
3. Never treat `invoiceId` alone as proof the caller may view it.
4. When authorization changes, verify cache invalidation and revocation behavior.
5. If caches hold domain objects with internal fields, response serializers/field resolvers must still enforce permissions.
6. Test A reading first, B reading second, and vice versa; warm caches as admin then call as an ordinary user.

A **completely safe SQL query** provides zero protection if responses are served from a cross-tenant cache entry.

## 33. Background jobs and exports do not inherit request permissions automatically

A workflow:

~~~text
HTTP request "export invoices"
    ↓
Queue message: tenantId, requested filters, userId
    ↓
Background worker
    ↓
SELECT / CSV / upload object storage
    ↓
Download link / email attachment
~~~

Common flaws:

- Worker accepts `tenantId` from the message without verifying origin or ownership.
- Worker runs under an overly broad DB service role and omits scope.
- Export runs a different ORM query from the list API.
- Download links omit principal/resource checks.
- Job was created while the user held rights, yet executes after rights were revoked.
- Aggregate report computes across all tenants due to missing `WHERE`.
- Filenames/CSV fields introduce downstream spreadsheet injection.

Design:

- Authenticate and authorize the requester **at job creation time**.
- Job messages carry server-issued resource IDs/scope and provenance, never trusting raw client claims.
- Where policy requires active permissions at execution or download time, **recheck** at those moments.
- Worker queries must enforce tenant/owner scope, even if credentials can read more broadly.
- Download mechanisms enforce authorization/expiry or appropriate signed URLs.
- Audit actor, action, data scope, and time.

## 34. Security context across microservices

An API may call multiple services:

~~~mermaid
flowchart LR
  U["Client"] --> G["API gateway"]
  G --> O["Orders service"]
  O --> C["Customers service"]
  O --> D["Database"]
  C --> DB["Customer DB"]
~~~

Each service may require:

- Authenticated user/tenant identity, or propagation through a trusted mechanism.
- Service-to-service authentication for callers.
- **Resource** authorization at the data-owning service.
- Bound parameters/structured queries in local repositories.
- Bounded scope across retries, async jobs, and shared caches.
- Never trusting raw `X-Tenant-ID` or `X-User-ID` forwarded from the Internet unless the gateway authenticates and strips/controls headers.

A service called from "inside the VPC" is not automatically entitled to read every tenant. In zero-trust or multi-tenant models, **identity and permissions must be evaluated at the data-owning boundary**.

## 35. Authorization in database views and materialized views

A view can expose only selected columns:

~~~sql
CREATE VIEW public_invoice_summary AS
SELECT id, tenant_id, owner_id, total_cents, status
FROM invoices;
~~~

Yet this view **does not restrict tenants automatically**. A role with `SELECT` on the view can see multiple tenants unless RLS/policies or extra filters apply.

Notes:

- Permissions on views, base tables, and execution contexts vary by DB/version.
- Materialized views may store aggregated snapshots no longer enforcing base-table row policies at read time.
- Broad reporting roles can cause leaks via dashboards/exports.
- Aggregates can leak via side channels even when raw rows are hidden.
- Views/CTEs do not replace tenant/role policies when conditions are omitted.

**A view named `public` or `secure` proves nothing about query authorization.** Review GRANTs, owners, RLS/view semantics, and real caller identities.

## 36. Multi-tenant auth differs from database/schema separation

Models:

| Multi-tenancy style | Strengths | Risks to evaluate |
| --- | --- | --- |
| Shared tables, `tenant_id` | Easy ops, flexible queries | Omitted scope/ORM filters, leaked aggregates |
| Shared DB, separate schemas | Reduces some data-mixing risks | Dynamic `search_path`/schema selection and grants |
| Database per tenant | Better operational boundaries | Picking DB connections from client-declared tenant, credential routing |
| Hybrid systems | Tailored to product and scale | Caches, exports, migrations, cross-tenant admin |

**Separating databases/schemas does not prove authorization.** If a router selects connections using raw `tenantId` from requests, callers can still hop to another tenant's data.

Principle: determine authorized tenants at the trusted authentication/authorization boundary, then select connections/schemas only via server-managed mappings. For dynamic schema/table names, use allowlists/identifier APIs; data parameter binding does not protect SQL identifiers.

## 37. Authorization errors must not leak out-of-scope data

When a properly scoped query finds no matching row, the backend may choose a public response:

~~~json
{
  "code": "NOT_FOUND",
  "message": "Resource not found."
}
~~~

Depending on business rules, not distinguishing "ID nonexistent" from "ID in another tenant" mitigates enumeration. For resources the caller **is permitted to know exist**, returning `403` can make sense; specify the choice in your error policy.

Never return:

~~~json
{
  "message": "Order o_999 belongs to tenant-B, you are tenant-A",
  "sql": "SELECT * FROM orders WHERE id='o_999'",
  "debugUserId": "u_456"
}
~~~

Authorization errors must never expose raw DB queries, other owners, internal columns, or secrets. **Hiding error text does not replace permissions**; queries must first refuse unauthorized rows, and error outputs are then minimized per context.

## 38. Test matrix: one ID, multiple principals, multiple actions

Fixtures should contain at least:

~~~text
tenant-A:
  user-A1 → order-A1 (owner)
  user-A2 → order-A2 (non-owner relative to user-A1)
  manager-A → manages an assigned set of orders

tenant-B:
  user-B1 → order-B1
  manager-B → manages tenant-B only
~~~

Then test:

| Principal | Resource | Read | Update | Delete | Requirement |
| --- | --- | --- | --- | --- | --- |
| User A1 | Own Order A1 | Yes | Per state | Per policy | No internal fields leaked |
| User A1 | Same-tenant Order A2 | Not by default | No | No | Check beyond tenant alone |
| User A1 | Cross-tenant Order B1 | No | No | No | No cross-tenant access |
| Manager A | Assigned Order A | Per role/ACL | Per action | Per action | Not global admin |
| Manager A | Order B | No | No | No | No cross-tenant access |
| User B1 | Order A1 | No | No | No | Test order irrelevant |
| Anonymous | Any private order | No | No | No | Authentication required |

When real business rules differ (e.g., all tenant members may view all tenant orders), adapt expected cells to the **confirmed policy**. The table does not force a single rigid owner model on every app.

## 39. Integration test: prepared queries still need tenant and owner

Illustrative test with `node:test` and `supertest`, assuming an application factory configuring principals, repositories, and database fixtures:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");
const request = require("supertest");

// createTestApp()/loginAs() are project-supplied test helpers.
test("user A cannot read tenant B order", async () => {
  const app = await createTestApp();
  const tokenA = await loginAs("user-A");

  const response = await request(app)
    .get("/api/orders/order-B1")
    .set("Authorization", "Bearer " + tokenA);

  assert.ok([403, 404].includes(response.status));
  assert.equal(response.body?.customerEmail, undefined);
  assert.equal(response.body?.internalNote, undefined);
});

test("owner reads exact permitted projection", async () => {
  const app = await createTestApp();
  const tokenA = await loginAs("user-A");

  const response = await request(app)
    .get("/api/orders/order-A1")
    .set("Authorization", "Bearer " + tokenA);

  assert.equal(response.status, 200);
  assert.equal(response.body.id, "order-A1");
  assert.equal(response.body.internalNote, undefined);
});

test("same tenant but different owner gets no automatic access", async () => {
  const app = await createTestApp();
  const tokenA = await loginAs("user-A");

  const response = await request(app)
    .get("/api/orders/order-A2")
    .set("Authorization", "Bearer " + tokenA);

  assert.ok([403, 404].includes(response.status));
});
~~~

This is a **test skeleton**, not standalone runnable code, as the project must supply the app factory, test DB, identities, and routes. Run through full HTTP/auth middleware/ORM/database integration to verify real invariants rather than mocking functions returning true/false.

## 40. Testing UPDATE/DELETE: permissions and state at write time

A mutation test suite should verify:

~~~text
1. Owner edits own DRAFT order → succeeds.
2. Owner edits LOCKED/PAID order → rejected per workflow.
3. User A edits user B's same-tenant order → data unchanged.
4. User A edits tenant B's order → data unchanged.
5. User A deletes unauthorized ID → zero rows deleted.
6. Manager A attempts to approve tenant B order → rejected.
7. Client sends different ownerId/tenantId in body → authority unchanged.
8. Two concurrent updates with stale version → conflict, no overwrite.
9. Bulk request mixing authorized and unauthorized IDs → matches all-or-nothing/partial policy.
10. Error messages disclose neither other owners/tenants nor raw SQL.
~~~

Use **read-after-write from a trusted test connection** to prove zero unauthorized modifications:

~~~js
const before = await testDb.getOrder("order-B1");

await attemptUpdateAs("user-A", "order-B1", {
  shippingNote: "new note"
});

const after = await testDb.getOrder("order-B1");

assert.equal(after.shippingNote, before.shippingNote);
~~~

Do not check only that the API returned `403`: code might have written data before throwing. Verify actual database state, audit events, and external side effects.

## 41. Testing injection prevention and authorization separately

Both test groups target distinct goals:

**Group A — Injection safety:**

- An ID containing quotes or special characters binds as a **data value**, never altering the SQL AST.
- Sort/filter/column names outside allowlists are rejected.
- NoSQL operator-like inputs are never spread into query operators.
- ORM raw SQL/custom query builders never concatenate untrusted content.
- SQL errors never return raw queries/bind parameters in responses.

**Group B — Authorization:**

- Authenticated non-owners cannot view/edit.
- Users with the same role in another tenant are denied.
- Internal fields never enter responses even for authorized rows.
- Nested relations, counts, searches, exports, and downloads never bypass scope.
- Services/workers/caches never drop scope.
- Admin/support roles hold access strictly within assigned bounds.

Combined tests can also confirm special characters from tenant A never touch tenant B; however, **"cannot exploit injection" does not prove full authorization**, and vice versa.

## 42. PostgreSQL RLS: testing with the restricted application role

RLS tests must use the application role's real connection/credentials, never a migration/owner role with bypass rights.

A test scenario:

~~~text
BEGIN
  Set trusted tenant context = tenant-A
  SELECT orders              → only tenant-A rows
  UPDATE tenant-B order      → 0 rows or policy rejection
  INSERT tenant-B row        → WITH CHECK rejection
ROLLBACK

BEGIN
  Unset tenant context
  SELECT orders              → zero rows per fail-closed policy
ROLLBACK

BEGIN
  Set trusted tenant context = tenant-B
  SELECT orders              → only tenant-B rows
ROLLBACK
~~~

Depending on the actual policy, a non-matching `UPDATE` may return 0 instead of raising an exception, while an `INSERT` failing `WITH CHECK` is rejected by policy. **Never base tests solely on one exact error message**; verify zero unauthorized data is read or modified.

Additional tests:

- Pooled connection A then B leaks no tenant context.
- Background workers/transactions lacking context fail per policy.
- `FORCE ROW LEVEL SECURITY`, table owner, `BYPASSRLS`/privileged roles behave as intended.
- Views/functions with different execution contexts do not accidentally bypass RLS.
- New tables added in migrations do not lack policies.
- GRANT/REVOKE privileges match the least-privileged runtime role.

## 43. Scenarios to analyze yourself

**A — SQL query uses `$1` yet filters only `WHERE id = $1`.** User A reads B's record.

*Analysis:* Injection prevention works, yet object-level authorization is missing. Add owner/tenant/ACL scope from the trusted principal.

**B — Query has `tenant_id = $1` yet `$1` comes from request JSON.**

*Analysis:* SQL condition is syntactically sound, yet tenant is a self-declared authority. Verify tenant membership and derive scope from the backend.

**C — API uses ORM `findUnique({id})`.** The team concludes the ORM prevents SQL injection so the endpoint is safe.

*Analysis:* Safe ORM APIs do not check object ownership automatically; add scope and restrict fields.

**D — `UPDATE` by ID followed by permission check afterward.**

*Analysis:* The mutation may already have happened. Check permissions before and inside the mutation/transaction; verify affected rows.

**E — Order owner can view the `internal_note` column.**

*Analysis:* Row-level authorization is right yet field-level authorization is broken. Use explicit projections and response DTOs.

**F — Sort key comes straight from request.**

*Analysis:* Even with parameterized WHERE values, dynamic `ORDER BY` remains SQL structure. Use enum → literal mappings.

**G — NoSQL filter uses `{tenantId, ...userFilter}`.**

*Analysis:* Input can overwrite scope or inject operators. Build query objects from allowed keys/values, never spreading raw input.

**H — GraphQL `invoice(id)` is exposed along multiple paths.**

*Analysis:* Every resolver/nested path must enforce tenant/resource rights; schema validation does not do that.

**I — RLS is enabled yet API uses the DB table owner.**

*Analysis:* May bypass RLS depending on role/config. Test with a restricted runtime role and review FORCE RLS/privileges.

**J — Managers may view only their own team's orders.** The query filters only by tenant.

*Analysis:* Tenant membership does not grant all resources. Enforce ACL/team relations or fitting ABAC.

**K — CSV export runs in a job with broad DB rights.**

*Analysis:* Workers must carry original principal/scope, reverify where fitting, and never dump all data simply because the job was enqueued validly.

**L — Global cache keyed only by `invoiceId`.** A reads first, B receives the cached entity.

*Analysis:* Even when the origin SQL is properly scoped, caches can drop permissions. Isolate keys/request scopes and verify response authorization.

**M — A count query returns total records across all tenants.**

*Analysis:* Aggregates are information and also need row scope. Never treat counts as harmless just because individual rows are omitted.

**N — Stored procedure has `SECURITY DEFINER` and broad `EXECUTE` grants.**

*Analysis:* Inspect definer capabilities, search_path, permission checks, and query construction; never assume procedures are safe by default.

## 44. Common anti-patterns

| Anti-pattern | Why it is insufficient |
| --- | --- |
| "Prepared statements mean no auth needed" | Does not prevent BOLA/IDOR |
| "JWT middleware means any ID can be viewed" | Authentication is not object authorization |
| "IDs are unguessable UUIDs so it's safe" | IDs are not permissions |
| "WHERE tenant_id, yet taken from client" | Client self-declares scope |
| "Check tenant only, skip owner/ACL" | Broken when permissions are tighter than tenant |
| "SELECT * and return ORM entity" | Can expose sensitive columns |
| "Check auth after UPDATE" | Side effect already occurred |
| "Bulk IDs are parameterized" | Per-row permissions unchecked |
| "ORM automatically adds global filter everywhere" | Raw/bulk/admin/unscoped can bypass |
| "Sort field was bound" | SQL identifiers/ORDER BY need allowlists |
| "With RLS, app authorization isn't needed" | RLS does not check business actions/fields |
| "Test RLS as superuser" | Tests the wrong execution role |
| "Admin role skips tenant scope on all actions" | Roles still normally have boundaries |
| "Shared cache needs object ID key only" | Can leak data across principals/tenants |
| "Internal queue workers are inherently trusted" | Stored requests/producers may be untrusted |
| "Hiding 403 errors makes it safe" | The database may already have changed |
| "Stored procedures always stop injection" | Dynamic SQL and definer rights still exist |
| "Database view named secure checks permissions" | Must verify grants/RLS/view semantics |
| "One test reading a valid order is enough" | Missing negative cross-tenant tests |

## 45. Design and code review checklist

- [ ] Principal, tenant, resource, action, and scope are explicitly defined for every endpoint.
- [ ] Principal attributes come from trusted authentication/authorization, never raw client bodies.
- [ ] Authentication, authorization, and injection prevention are distinguished in design/tests.
- [ ] BOLA/IDOR is checked across detail/list/nested endpoints.
- [ ] SQL values use parameterized queries, never string concatenation.
- [ ] SQL identifiers/sorts/projections come from allowlisted literal mappings.
- [ ] NoSQL filter/operator keys never take arbitrary client objects directly.
- [ ] `WHERE`/repository scope matches tenant/owner/ACL and resource type.
- [ ] Read, create, edit, delete, approve, and export rights are checked per action.
- [ ] `SELECT *` is avoided when responses need only specific public fields.
- [ ] Field-level authorization and response DTOs expose no internal fields.
- [ ] `INSERT` sets owner/tenant via server context per policy.
- [ ] `UPDATE`/`DELETE` enforce scoped predicates and state constraints.
- [ ] Affected rows/RETURNING are verified; zero rows is not silent success.
- [ ] Bulk mutations define all-or-nothing/partial semantics and per-ID permissions.
- [ ] Transactions/locks/version checks handle state-dependent permissions and races.
- [ ] Nested relations and parent-child ownership are thoroughly verified.
- [ ] Searches/counts/aggregates/pagination/reports/exports all preserve row scope.
- [ ] Caches/DataLoaders never serve data from another principal/tenant.
- [ ] Background jobs/retries/downstream services preserve or recheck scope per policy.
- [ ] Database runtime roles hold minimal GRANTs, separate from migration/admin roles.
- [ ] If PostgreSQL RLS is used, `USING`/`WITH CHECK`, fail-closed defaults, and real tests exist.
- [ ] RLS tests run under the restricted application role, not superuser alone.
- [ ] `SECURITY DEFINER`, `search_path`, views, and stored procedure grants are evaluated.
- [ ] Pool connections never leak tenant/session context across requests.
- [ ] API errors expose no raw SQL, parameters, other owners/tenants, or stack traces.
- [ ] Audits/logs record actor/action/resource without over-logging private data.
- [ ] Negative tests cover cross-user, cross-tenant, cross-role, and action denials.
- [ ] Database state is verified after unauthorized mutations, not just HTTP statuses.
- [ ] Tests cover concurrent updates, cached data, raw SQL/ORM bypasses, and bulk operations.
- [ ] Every schema, permission policy, ORM, or DB role change runs regression tests.

## 46. Takeaways

- **Injection prevention does not equal authorization.** Parameterized SQL stops data from turning into SQL syntax, yet queries can still lack owner/tenant/ACL predicates.
- **Injection can warp permission checks if queries are unsafe.** Preventing bypass requires both separating data from syntax and upholding permission invariants in every query.
- **Object-level, function-level, and field-level authorization are three distinct scopes.** Being allowed to view one's own order does not mean being allowed to approve/refund it or read internal notes.
- **Scope must come from a backend-verified principal/tenant**, never from self-declared `tenantId`, `ownerId`, or roles in JSON.
- **Both reads and writes need scope:** `SELECT`, `INSERT`, `UPDATE`, `DELETE`, bulk, relations, search, counts, exports, and background jobs.
- **ORMs, RLS, DB GRANTs, and caching** are layers that reinforce one another; none replaces comprehensive business policy.
- **Negative testing is mandatory:** a secure request must block unauthorized users from reading or modifying data, even when IDs are valid and SQL is parameterized.
- Robust design combines **trusted identity + explicit authorization + scoped repositories + parameterized/allowlisted queries + least privilege + negative end-to-end tests**.
