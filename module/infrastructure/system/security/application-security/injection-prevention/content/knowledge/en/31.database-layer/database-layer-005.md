# Stored data isolation: isolating stored data by tenant, user, and permission scope

An application can accept validated input, use **prepared statements**, and store records safely in a database, yet still suffer a security flaw if user A can read, modify, search, or export data belonging to user B. This flaw is especially dangerous in **multi-tenant** systems, where multiple organizations, customers, or teams share a single platform.

**Stored data isolation** is the design and enforcement of boundaries preventing stored data of one **principal**, **tenant**, **project**, or **security domain** from being accessed or modified without authorization by another domain. This boundary does not live solely in SELECT statements: it spans INSERT, UPDATE, DELETE, JOIN, ORM, database roles, row-level security, indexes/search, caches, event queues, exports, backups, and background jobs.

This lesson sits in the **Database layer** chapter of module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. In injection prevention, user data, partner data, and stored data can still become SQL/NoSQL expressions, HTML, templates, file paths, or instructions in a later usage. Therefore **isolating who may access data** and **preventing data from being interpreted as privileged syntax** must be designed together, though they are not a single mechanism.

> **Core invariant:** Every data read/write/export operation must be constrained by a server-authenticated security context and resource authorization policy. Clients must never set the active tenant themselves or turn a guessable ID into access rights. Do not assume that merely because data is "already in the DB" it is safe, nor that an ORM automatically adding a tenant condition covers every access path.

Examples in this lesson are illustrative structures for authorized systems. Tenant names, UUIDs, and sample queries do not relate to real user data.

## 1. Learning objectives

After this lesson, you can:

- Distinguish **data isolation**, **authorization**, **least privilege**, **encryption**, **SQL injection prevention**, and **data integrity**.
- Identify **tenant**, **principal**, **resource**, **workspace**, **environment**, and **classification** boundaries in a data model.
- Compare three common layouts: **database per tenant**, **schema per tenant**, and **shared tables with tenant-scoped rows**.
- Design primary/foreign keys and uniqueness constraints to prevent cross-tenant references.
- Write properly scoped SELECT, INSERT, UPDATE, DELETE, and JOIN queries without using a raw client tenant ID as authoritative context.
- Understand how to deploy **PostgreSQL Row-Level Security (RLS)** in a fail-closed manner, with runtime roles, FORCE RLS, and USING/WITH CHECK policies.
- Know the limitations of RLS, connection pooling, custom session variables, SECURITY DEFINER, and high-privilege bypass paths.
- Spot flaws in query builders/ORMs, raw SQL, joins, soft deletes, bulk jobs, and aggregated data.
- Prevent **second-order injection** when content fetched from the database is passed to HTML, SQL, NoSQL, shell, templates, CSV, prompts, or another engine.
- Isolate cache keys, search indices, vector stores, object storage, exports, notifications, and background workers.
- Design auditing/telemetry, backup/restore controls, migrations, and per-tenant data lifecycles.
- Write unit/integration tests proving tenant A cannot read or write tenant B's data, including across errors, races, retries, and scheduled jobs.

## 2. Concepts and permission boundaries

### 2.1. What is a tenant?

In SaaS applications, a **tenant** is usually an organization/customer with an independent data region and policy. A tenant can have multiple users, roles, projects, and resources.

~~~text
Tenant A
  ├── User A1
  ├── User A2
  ├── Project A-X
  └── Orders A-*

Tenant B
  ├── User B1
  ├── Project B-X
  └── Orders B-*
~~~

Tenant A is not implicitly allowed to see Tenant B's data. Yet **User A1 is also not automatically allowed to view every resource in Tenant A**: further restrictions may apply by role, project membership, ownership, classification, or resource state.

### 2.2. Principal, resource, action, and policy

An access decision can be expressed as:

~~~text
authorize(
  principal = authenticated identity,
  action = "order.read",
  resource = order 123,
  context = tenant/membership/policy
)
~~~

Components:

| Concept | Meaning | Trusted source |
| --- | --- | --- |
| **Principal** | User/service making the request | Verified authenticated session/token |
| **Tenant context** | Active tenant being operated on | Authz context and verified membership |
| **Resource** | Specific data object | Lookup by tenant + identifier |
| **Action** | Read/create/update/delete/export | Endpoint/service code |
| **Role/scope** | Principal's permissions | Controlled policy engine/database |
| **Policy version** | Active rules | Server config/deployment |
| **Resource owner** | Who owns the row | Server/business invariants |
| **Data classification** | Public/internal/secret | Schema and security policy |

A **tenantId** field in a request body or an arbitrary header **does not prove** a valid tenant. If a client is allowed to select a target tenant, the server must verify the principal is authorized to access that tenant **before** creating a trusted tenant context.

### 2.3. Stored data isolation differs from SQL injection prevention

Two distinct failure modes:

**SQL injection:** Untrusted data is concatenated into SQL syntax as part of the query.

**Isolation failure:** SQL is completely valid syntactically and parameterized, yet lacks an authorization/tenant filter and therefore returns rows belonging to another tenant.

Example:

~~~sql
-- Parameterized query, yet unscoped:
SELECT order_id, item_code, quantity
FROM orders
WHERE order_id = $1;
~~~

It may be safe against SQL injection, yet **unsafe against cross-tenant access** if another tenant's `order_id` is supplied.

Version with a tenant-scoped condition:

~~~sql
SELECT order_id, item_code, quantity
FROM orders
WHERE tenant_id = $1
  AND order_id = $2;
~~~

Both **$1** and **$2** are bind parameters passed by the driver. Crucially, **$1 must come from a trusted, authorized tenant context**, not merely from the client body/query string.

### 2.4. Isolation differs from encryption

Encryption at rest protects data against certain risks of device loss, snapshot theft, or storage access without keys. If an application uses a DB credential with rights to read the entire table and runs an improperly scoped query, encryption at rest **does not automatically prevent** the application from returning another tenant's data.

**Tenant isolation, authentication, authorization, query constraints, database privileges, encryption, and auditing** address different risk layers.

### 2.5. Isolation by row, column, data type, and environment

Not all data shares the same policy:

- **Row-level:** Each order belongs only to its respective tenant and owner/project.
- **Column/field-level:** Payment tokens, internal notes, and PII require separate permissions.
- **Table-level:** Certain tables are accessible only to internal services.
- **Schema/database-level:** Tenants have dedicated storage spaces.
- **Environment-level:** Production and staging do not share sensitive data or credentials.
- **Lifecycle-level:** Retention, deletion, export, and backup per tenant/data type.
- **Regional:** Data residency and regional processing requirements, as mandated.

Tenant isolation is usually a **necessary** condition, yet **not sufficient** for every access decision.

## 3. Threat model and trust boundaries

~~~mermaid
flowchart TD
    A["Client / partner / user input"] --> B["AuthN: identity verified"]
    B --> C["AuthZ: tenant membership,<br/>action and resource scope"]
    C --> D["API service / DTO validation"]
    D --> E["Parameterized query / ORM<br/>tenant constraints"]
    E --> F["Database roles / RLS / schema<br/>storage policy"]
    F --> G["Rows and sensitive columns"]
    G --> H["Cache, search, export,<br/>queue, analytics, UI"]
    X["Untrusted tenantId,<br/>rowId, filter, sort"] -.-> C
    Y["Stored text remains untrusted<br/>at every new sink"] -.-> H
    Z["Background/worker/service roles<br/>must enforce equivalent scopes"] -.-> F
~~~

### 3.1. Actors and assumptions to examine

| Actor/incident | Potential capabilities | Protections to verify |
| --- | --- | --- |
| Valid user of tenant A | Call APIs, guess resource IDs | Object-level authorization, tenant scope |
| Tenant A admin user | Manage members of A | Must not act as platform-wide admin |
| Partner integration | Send webhooks/import data | Trusted integration identity + tenant binding |
| Compromised application handler | Run improperly scoped queries | DB RLS, least privilege, tests |
| SQL injection in an endpoint | Can alter queries within DB role rights | Parameterization; RLS does not replace it |
| Compromised DB credential | Access within role permissions | Least privilege, key rotation, network controls |
| Background worker with wrong context | Process tenant B job with A's context | Signed/validated job context, per-job isolation |
| Analyst/support operator | Broad access capabilities | Scoped tools, justification, audit, masking |
| Stale cache/index entry | Return data from another scope | Tenant-aware keys/filters/cache invalidation |

Never assume a single boundary like JWT, ORM, or RLS suffices against all these actors.

### 3.2. Security invariants

A testable set of invariants:

~~~text
I1: A request must not derive tenant authority from a client-sent tenantId.
I2: Queries execute within the authorized tenant scope.
I3: No read/write/link/export operation crosses tenant scope.
I4: Cross-tenant references are rejected by database/business rules.
I5: No cache/search/worker data source bypasses the same scope.
I6: Runtime DB roles hold no unnecessary isolation-bypass privileges.
I7: Information from the DB does not become trusted HTML/SQL/template code.
I8: On missing/invalid context, the system fails closed.
I9: Audits record decisions and trusted context, not raw secrets.
I10: Migrations, backups, and support access have separate boundaries.
~~~

### 3.3. Do not rely solely on UUID-style ID validation

An unguessable resource ID reduces enumeration in some scenarios, yet **a UUID is not proof of ownership**. If user A learns the UUID of order B through logs, shared links, or accidental exposure, the API must still deny access.

Example endpoint:

~~~text
GET /api/orders/9a8b7c6d-...
~~~

Must look up within tenant scope and verify object-level authorization, not merely parse a valid UUID.

## 4. Data isolation models in databases

No single model fits every product. Choice depends on security/compliance, tenant scale, latency, operational cost, and management needs.

### 4.1. Database per tenant

~~~text
Tenant A → Database A
Tenant B → Database B
Tenant C → Database C
~~~

**Pros:**

- Database-level boundary is easy to explain;
- Supports separate credentials, encryption keys, backup/restore, and retention;
- Reduces risk of a query missing `tenant_id` returning another tenant's data if credentials are confined to the right database;
- Suits cases needing high isolation/quotas/data residency.

**Cons:**

- Numerous schema migrations/connections;
- Complex provisioning, connection routing, and backups;
- Cross-tenant analytics requires a specially privileged pipeline;
- Credential/routing bugs can still select the wrong database;
- Database engine/host/cluster may still share infrastructure;
- Costs can climb when tenant counts are very high.

Do not claim database-per-tenant automatically guarantees absolute isolation if shared admin credentials and underlying infrastructure hold broad rights.

### 4.2. Schema per tenant

~~~text
Shared database:
  tenant_a.orders
  tenant_b.orders
  tenant_c.orders
~~~

**Pros:** Separate namespaces, allows separating some privileges/schema migrations; shares server/database.

**Cons:** Permissions and connection routing must be very tight. A service role allowed to query all schemas can read the wrong one or be redirected by SQL injection. **`search_path`** and dynamic SQL identifier handling become security-sensitive.

If a service must select a schema:

- Tenant→schema mapping must come from a server-owned registry;
- Never concatenate raw tenant strings into SQL identifiers;
- Use identifier-safe quoting with an **allowlist**, never treating bind parameters as a schema-binding mechanism;
- Configure schema permissions and **`search_path`** carefully;
- Test connection pool resets and tenant switching;
- Ensure migration/admin roles are never used for ordinary traffic.

### 4.3. Shared tables with tenant_id

~~~text
Shared database:
  orders(tenant_id, order_id, ...)
  customers(tenant_id, customer_id, ...)
  payments(tenant_id, payment_id, ...)
~~~

**Pros:**

- Easy to manage large numbers of tenants;
- Unified migrations/schemas;
- Optimizes connection pooling and operations;
- Can apply database-level RLS.

**Cons:**

- A query missing a tenant predicate can return cross-tenant rows if the DB role is unprotected by RLS;
- Schemas/foreign keys/unique constraints must carry tenant scope;
- Shared indexes/caches/logs can leak information if poorly designed;
- An overly broad runtime role creates a large blast radius.

This is a solid model when verified systematically, rather than merely hoping every developer remembers to add **WHERE tenant_id = ...**.

### 4.4. Quick comparison

| Attribute | Database/tenant | Schema/tenant | Shared table + tenant_id |
| --- | --- | --- | --- |
| Logical boundary | Database | Schema | Row/policy |
| Operational cost at very high tenant count | Usually high | Medium–high | Usually lower |
| Migrations | Per database | Per schema | Centralized |
| Tenant routing | Select database | Select schema/search path | Select tenant context |
| Query missing scope | Can be bounded by credentials | Can cross if permissions broad | High risk without RLS/predicates |
| Per-tenant backup/restore | Usually convenient | Can be complex | Requires filtering and dependency handling |
| System-wide analytics | Cross-DB pipeline | Cross-schema pipeline | Controlled aggregates |
| Best fit | High isolation/compliance | Namespace and mid-level tenancy | Large scale/shared infrastructure |

This is a qualitative comparison, not a performance or security guarantee for every DBMS.

## 5. Schema design preventing cross-tenant references

### 5.1. Why must tenant_id accompany data relationships?

Example tables:

~~~sql
CREATE TABLE customers (
    tenant_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    display_name TEXT NOT NULL,
    PRIMARY KEY (tenant_id, customer_id)
);

CREATE TABLE orders (
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    item_code TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (tenant_id, order_id),
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers (tenant_id, customer_id)
);
~~~

The composite foreign key **(tenant_id, customer_id)** blocks an order in Tenant A from pointing to a customer in Tenant B, even if an application bug passes the wrong `customer_id`.

If there is only:

~~~sql
-- Pattern missing tenant scope in relationship:
FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
~~~

then a system with globally unique `customer_id`s could permit linking cross-tenant references without separate business checks.

**Composite FKs protect relationship integrity**, not replace authorization; yet they create a valuable database invariant.

### 5.2. Unique constraints must be scoped properly

If **external_order_number** only needs to be unique within one tenant:

~~~sql
UNIQUE (tenant_id, external_order_number)
~~~

is generally more appropriate than:

~~~sql
UNIQUE (external_order_number)
~~~

An unintended global unique constraint can cause false conflicts across tenants, and even reveal the existence of a value in another tenant through a unique violation error.

Not every unique key must be tenant-scoped: some identifiers are intentionally global. Decisions must rely on business invariants and privacy.

### 5.3. Composite keys do not make every query scoped automatically

A table with a composite primary key can still be queried improperly:

~~~sql
-- Insufficient tenant scope:
SELECT * FROM orders WHERE order_id = $1;
~~~

Database key design, query policy, RLS, and authorization are distinct layers; combine them.

### 5.4. Do not let clients set ownership columns

When creating an order, **tenant_id** and **created_by** should come from a server-verified authentication/authorization context.

~~~text
Client body:
  itemCode
  quantity
  customerRef

Server fields:
  tenantId = verified tenant context
  createdBy = authenticated principal
  orderId = generated ID
  approvalStatus = business workflow
~~~

If the API allows specifying `customerRef`, verify the customer belongs to that tenant and the caller has permission to reference it, rather than merely checking if the UUID exists.

### 5.5. Cascades and deletion

A foreign key cascade can delete many rows. If relationships are designed without proper tenant scope, cascades can cause cross-tenant impacts.

Ensure you:

- Include tenant in foreign keys;
- Review cascade semantics;
- Test that delete/soft-delete on tenant A does not affect tenant B;
- Never run unscoped bulk deletes;
- For retention requirements, separate deletion workflows from hard deletes per policy.

## 6. Isolating SELECT, INSERT, UPDATE, and DELETE operations

### 6.1. SELECT: tenant predicate and object-level policy

~~~sql
SELECT o.order_id, o.item_code, o.quantity
FROM orders AS o
WHERE o.tenant_id = $1
  AND o.order_id = $2;
~~~

Bind sources:

~~~text
$1 = authorizedTenantContext.tenantId
$2 = requestedOrderId after parsing/validation
~~~

Do not use:

~~~text
$1 = unauthorized request.body.tenantId
~~~

Besides tenant scope, project membership or owner-level policies may be needed:

~~~sql
SELECT o.order_id, o.item_code
FROM orders AS o
JOIN project_memberships AS pm
  ON pm.tenant_id = o.tenant_id
 AND pm.project_id = o.project_id
WHERE o.tenant_id = $1
  AND o.order_id = $2
  AND pm.user_id = $3
  AND pm.can_view = TRUE;
~~~

This is an illustrative diagram; authorization from DB memberships must reflect current policy, not stale token roles alone.

### 6.2. INSERT: tenant derived from server

~~~sql
INSERT INTO orders (
    tenant_id, order_id, customer_id, item_code, quantity
)
VALUES ($1, $2, $3, $4, $5)
RETURNING order_id;
~~~

Tenant is bound from trusted context; `customer_id` must pass authorization and the composite FK. A parameterized **INSERT** using a client-declared `tenant_id` can still perform a cross-tenant write.

### 6.3. UPDATE: scope must reside inside the mutation statement

Do not merely SELECT the record with a tenant predicate and then UPDATE by ID alone afterward:

~~~sql
-- DANGEROUS if order_id is insufficient proof of permission:
UPDATE orders SET quantity = $1 WHERE order_id = $2;
~~~

Instead:

~~~sql
UPDATE orders
SET quantity = $1
WHERE tenant_id = $2
  AND order_id = $3
RETURNING order_id, quantity;
~~~

Field-level authorization and transaction policies are still needed. **RETURNING 0 rows** can be interpreted as not found/not permitted per privacy contract, avoiding revealing whether the row exists in another tenant.

### 6.4. DELETE: never global by accident

~~~sql
DELETE FROM orders
WHERE tenant_id = $1
  AND order_id = $2;
~~~

For bulk delete:

~~~sql
DELETE FROM orders
WHERE tenant_id = $1
  AND created_at < $2
  AND status = $3;
~~~

A cron job needing to process all tenants must **iterate over authorized, audited scopes**, or run under a separate controlled privilege; never mix it with the user request flow.

### 6.5. JOINs can leak even when the base table is scoped

Wrong example if the joined table lacks a tenant predicate:

~~~sql
SELECT o.order_id, c.display_name
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE o.tenant_id = $1;
~~~

If IDs are not globally unique or relationships are not composite-enforced, the JOIN can attach data from another tenant.

Proper approach:

~~~sql
SELECT o.order_id, c.display_name
FROM orders AS o
JOIN customers AS c
  ON c.tenant_id = o.tenant_id
 AND c.customer_id = o.customer_id
WHERE o.tenant_id = $1;
~~~

**Every relation and resource in a query needs an appropriate scope policy**, not just the first table after FROM.

### 6.6. Aggregates, counts, and existence leaks

Even when an API does not return raw rows, outputs such as:

~~~sql
SELECT COUNT(*) FROM orders;
~~~

or unique/conflict errors and response timing can reveal information about another tenant's data if scope is missing.

Tenant-scoped aggregate:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE tenant_id = $1;
~~~

When building multi-tenant analytics, use a dedicated privilege flow and granularity-reduction/k-anonymity or aggregation privacy rules where appropriate, never using report/admin credentials for public APIs.

### 6.7. ORDER BY, table names, and identifier parameters

Prepared statements bind **data values**, but generally cannot directly bind column names, schemas, or SQL keywords.

If an API allows sorting:

~~~text
sortBy = "created_at" | "quantity"
direction = "asc" | "desc"
~~~

then select fragments from a **code-defined allowlist**, never concatenating raw client strings:

~~~text
requestedSortField -> map to exact trusted SQL identifier
requestedDirection -> map to fixed ASC/DESC
tenant predicate -> parameterized value
~~~

A query still requires tenant filtering even after sort identifiers are allowlisted.

## 7. PostgreSQL Row-Level Security (RLS) as a data barrier

**PostgreSQL Row-Level Security** allows defining database policies deciding which rows a role may view or modify. In a shared-table model, RLS adds an extra layer if a developer accidentally omits a tenant predicate in a query.

**RLS does not replace prepared statements, authorization, or least-privilege credentials.** It is a database-side mechanism enforcing policies by role/session and policy expressions. Protection quality depends on how privileges are granted and how tenant context is passed.

### 7.1. Illustrative table example

~~~sql
CREATE TABLE orders (
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    item_code TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (tenant_id, order_id)
);
~~~

For an application sharing one database, choose a runtime role that is **not the table owner** and does not have BYPASSRLS/superuser.

### 7.2. Enabling RLS and FORCE RLS

~~~sql
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;
~~~

- **ENABLE ROW LEVEL SECURITY** enables RLS on the table.
- **FORCE ROW LEVEL SECURITY** forces the table owner to also obey RLS policies in normal contexts, instead of the default exemption.
- **Superusers** and roles with **BYPASSRLS** can bypass RLS; FORCE does not turn these roles into ordinary runtime users.
- Roles with ownership/DDL privileges and rights to create/alter policies must be separated from application credentials.

Do not grant **BYPASSRLS** to web APIs, import services, or background jobs unless business requirements specifically demand that privilege.

### 7.3. Tenant context policy: fail closed when tenant is missing

A simple way to pass trusted tenant context to PostgreSQL is **transaction-local custom configuration**. For instance, using a service-managed name **`app.tenant_id`**.

Tenant expression from the session:

~~~sql
NULLIF(current_setting('app.tenant_id', true), '')::uuid
~~~

- **current_setting(..., true)** returns NULL if the setting does not yet exist.
- **NULLIF(..., '')** converts an empty string to NULL.
- Casting **::uuid** checks the type; invalid values raise an error rather than matching accidentally.
- With a non-NULL `tenant_id`, comparison with NULL never returns TRUE, so the row policy grants no access.

Example configuring separate policies for SELECT/INSERT/UPDATE/DELETE:

~~~sql
CREATE POLICY orders_select_tenant
ON orders
FOR SELECT
TO app_runtime
USING (
  tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
);

CREATE POLICY orders_insert_tenant
ON orders
FOR INSERT
TO app_runtime
WITH CHECK (
  tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
);

CREATE POLICY orders_update_tenant
ON orders
FOR UPDATE
TO app_runtime
USING (
  tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
)
WITH CHECK (
  tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
);

CREATE POLICY orders_delete_tenant
ON orders
FOR DELETE
TO app_runtime
USING (
  tenant_id =
    NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
~~~

**Assumption:** Role **app_runtime** was created separately and granted the exact DML privileges required by business logic. **CREATE POLICY ... TO app_runtime** does not automatically grant SELECT/INSERT/UPDATE/DELETE. Use a deployment/migration role with DDL rights to create policies.

### 7.4. USING and WITH CHECK have different meanings

| Expression | Effect |
| --- | --- |
| **USING** | Specifies existing rows a role may view or target for an operation |
| **WITH CHECK** | Checks whether the new row after INSERT or UPDATE falls within permitted scope |
| **GRANT** | Allows a role to execute a class of SQL operations; RLS filters rows afterward |
| **FORCE RLS** | Removes the default owner bypass in ordinary contexts |
| **BYPASSRLS/superuser** | Can bypass RLS; never assign to runtime |

With **UPDATE**, **USING** controls which rows can be modified; **WITH CHECK** controls whether the new row can be moved to an unauthorized tenant.

For example, if tenant A's role tries to change order A's `tenant_id` to tenant B, **WITH CHECK** must reject the change.

### 7.5. Multiple policies can combine unexpectedly

PostgreSQL has **permissive policies** (typically combined with OR) and **restrictive policies** (combined with AND alongside applicable conditions). If someone adds an overly broad permissive policy, it may expose more rows than intended.

Therefore:

- Review all policies on the same table/command/role;
- Do not test only one policy in isolation;
- Do not create a broad **USING (true)** policy assuming the tenant policy will automatically AND with it;
- Check role membership, inherited privileges, and RLS applicability;
- Test under the actual runtime role rather than the migration owner;
- Audit changes to roles, policies, and table ownership.

A **deny-by-default** posture is meaningful only if no broad policy or bypass role exists.

### 7.6. RLS does not replace row/field authorization

The simple tenant policy above protects the **tenant boundary**, without checking whether a user may view every order inside the tenant.

If only the order-management group should view them:

- Add appropriate membership/role/ownership policies;
- Or enforce authorization in service code;
- Or combine both layers and test them.

Never assume "same tenant" means allowed to read PII, payment fields, or private projects.

## 8. Passing tenant context safely through a connection pool

A severe mistake is leaving the previous request's tenant context **on a database connection** and inadvertently reusing it for another tenant's request.

### 8.1. Session SET and SET LOCAL differ

**Session-level SET** can persist after COMMIT on a reused connection if not reset properly.

**SET LOCAL** or **set_config(..., true)** inside a transaction binds the setting to the transaction and restores it when the transaction ends. This reduces the risk of tenant-context leakage across pooled connections.

SQL example:

~~~sql
BEGIN;

SELECT set_config(
    'app.tenant_id',
    '00000000-0000-0000-0000-00000000000a',
    true
);

SELECT order_id, item_code
FROM orders;

COMMIT;
~~~

This UUID is an illustrative placeholder, not a real ID. Never set tenant context from a self-declared client string; the service must verify scope beforehand.

### 8.2. Node.js with pg: one client and one transaction

Example using the **pg** library and a server-authenticated auth context:

~~~javascript
async function withAuthorizedTenant(pool, authContext, callback) {
  const tenantId = authContext.authorizedTenantId;

  if (typeof tenantId !== "string" ||
      !/^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(tenantId)) {
    throw new Error("Authorized tenant context missing");
  }

  // Every transaction must use a single dedicated client from the pool.
  const client = await pool.connect();

  try {
    await client.query("BEGIN");

    // set_config(name, value, is_local=true) is parameterized.
    await client.query(
      "SELECT set_config($1, $2, true)",
      ["app.tenant_id", tenantId]
    );

    const result = await callback(client);

    await client.query("COMMIT");
    return result;
  } catch (error) {
    try {
      await client.query("ROLLBACK");
    } catch {
      // Production should mark the connection broken and emit telemetry.
    }
    throw error;
  } finally {
    client.release();
  }
}

// Usage example:
// await withAuthorizedTenant(pool, authContext, async (client) => {
//   return client.query(
//     "SELECT order_id FROM orders WHERE order_id = $1",
//     [requestedOrderId]
//   );
// });
~~~

### 8.3. Limitations of the illustrative code

- The function assumes **authContext.authorizedTenantId** was verified for membership/permissions by trusted middleware. The UUID regex validates format only, **not authorization**.
- A connection should be treated as non-reusable if a transaction rollback/network error leaves its state ambiguous; production pool handling must follow driver semantics.
- Never use a mutable module-scope global tenant context across concurrent requests.
- Never call `pool.query` separately inside the callback if it borrows a different connection where tenant context is unset.
- Test transaction pooling (e.g., PgBouncer), nested transactions/savepoints, and ORM transaction managers.
- Do not skip authorization for queries executed before tenant context is set.
- Runtime roles must not bypass RLS.
- All transactional operations must use the **client** held in the wrapper, never implicitly calling a global ORM instance outside the transaction.
- This example does not replace user-level authorization, statement timeouts, error monitoring, or production connection lifecycles.

### 8.4. Why is a custom GUC not an anti-SQL-injection security token?

A custom session setting like **app.tenant_id** serves to pass context to the database, yet **is not an authentication primitive against arbitrary SQL injection**. If an attacker exploits an ability to run arbitrary SQL under the same connection/role, they can try to alter the setting or invoke other commands permitted to that role.

Therefore:

**Do not use RLS based on a client-editable/custom GUC as an excuse to skip SQL parameterization.** RLS is defense in depth for mis-scoped queries, not a replacement for all preceding boundaries.

When the threat model requires stronger isolation even against SQL injection in the app runtime, consider:

- Separate credentials per tenant/database/role;
- Roles lacking privileges to access out-of-tenant data;
- Eliminating arbitrary SQL execution paths;
- Stored procedures/capability APIs with restricted privileges;
- Network/DB isolation;
- Query allowlists;
- Separating data-serving roles from administrative roles;
- Attack testing in an isolated environment.

### 8.5. Do not use SECURITY DEFINER carelessly

In PostgreSQL, a **SECURITY DEFINER** function can execute with the function owner's privileges instead of the caller's. If the owner holds broad privileges or bypasses RLS, the function can create an isolation bypass if it fails to check scope.

Review:

- Function owner and role privileges;
- Pinning a safe **search_path** inside the function when needed;
- No dynamic SQL from raw input;
- Never using table-owner/superuser roles for user-facing routine paths;
- Checking EXECUTE privileges;
- Never accepting `tenant_id` from a self-declared parameter when the function bypasses RLS;
- Testing negative access across every function/view/API.

Views and stored procedures must also be treated as **entry points** with distinct privileges, not just prettier syntax layers.

### 8.6. RLS with UPDATE/DELETE and RETURNING

Scenarios to test:

- SELECT in tenant A returns no tenant B rows;
- INSERT attempting to set tenant B is blocked by **WITH CHECK**;
- UPDATE on row B from tenant A does not affect B;
- UPDATE changing `tenant_id` from A to B is blocked;
- DELETE from A targeting order_id B does not delete row B;
- UPDATE/DELETE RETURNING leaks no out-of-scope rows;
- SELECT via JOIN/view/function enforces matching policy;
- Transactions without context see no rows;
- After commit, a pooled connection does not retain tenant A for tenant B.

A "0 rows affected" outcome may mean the resource does not exist or caller lacks permission to see it. Error responses need not expose details distinguishing the two if privacy policy requires hiding resource existence.

### 8.7. Do not abuse RLS in system-wide reporting

Some internal jobs need cross-tenant aggregation. Never give that same credential to public APIs.

Safe approach:

- Dedicated internal analytics/report role;
- Approval/audit for using broad scope;
- Narrow-purpose queries and output minimization;
- Avoid raw PII when only aggregated numbers are needed;
- Never export system-wide datasets through tenant endpoints;
- Verify aggregated results contain no rows or identifiers outside viewer rights.

## 9. ORMs, query builders, and repository boundaries

### 9.1. ORM global tenant filters help, yet are not a sole guarantee

An ORM may support:

- Global query filters;
- Default scopes;
- Repository abstractions;
- Middleware adding tenant predicates;
- Query interceptors;
- Entity-level authorization hooks.

These reduce code duplication, yet can be bypassed by:

- Raw SQL;
- Native queries;
- Bulk updates/deletes;
- Relationship lazy/eager loading;
- Reporting queries;
- Admin endpoints;
- Background jobs;
- Disabling filters via special APIs;
- Queries running outside transaction/tenant context;
- Another service sharing the database without using that ORM.

**Do not inspect only `repository.findById`** while forgetting other code paths.

### 9.2. Anti-pattern: find by ID first, check tenant afterward

~~~javascript
// DO NOT DO THIS if data is already loaded and could be logged/side-effected:
const order = await db.orders.findUnique({
  where: { orderId: requestedId }
});

if (order.tenantId !== authContext.tenantId) {
  throw new Error("Forbidden");
}
~~~

Even if ultimately rejected, code has already retrieved an unauthorized row, potentially triggering logging, eager-loaded relationships, or data exposure before the check.

Better approach is querying with tenant scope from the start:

~~~javascript
const order = await db.orders.findFirst({
  where: {
    orderId: requestedId,
    tenantId: authContext.authorizedTenantId
  },
  select: {
    orderId: true,
    itemCode: true,
    quantity: true
  }
});
~~~

Syntax is illustrative ORM style and must be adapted to the real library/version. **`select`** fetches only needed fields, avoiding sending internal PII to services that do not need it.

### 9.3. Bulk operations and batch jobs

An API might receive:

~~~json
{
  "orderIds": ["id-1", "id-2", "id-3"]
}
~~~

If one ID belongs to tenant B, tenant A's bulk operation must define whether to:

- Reject the entire batch;
- Process valid elements and report partial failures;
- Avoid revealing whether out-of-tenant IDs actually exist.

Whichever is chosen, mutation queries must be scoped. Never do:

~~~sql
DELETE FROM orders WHERE order_id = ANY($1);
~~~

without **tenant_id = $2** or a database-enforced policy.

### 9.4. Soft delete and archived rows

With soft delete:

~~~sql
SELECT order_id, item_code, quantity
FROM orders
WHERE tenant_id = $1
  AND deleted_at IS NULL;
~~~

Many systems enforce both tenant scope and lifecycle scope. RLS can help partially, yet permission to view deleted/historical data may require a separate policy.

Avoid letting a client-controlled "include deleted" option bypass authorization or tenant filters.

### 9.5. Optimistic concurrency and lock scoping

UPDATE with version check:

~~~sql
UPDATE orders
SET quantity = $1, version = version + 1
WHERE tenant_id = $2
  AND order_id = $3
  AND version = $4;
~~~

Similarly, a **SELECT ... FOR UPDATE** must filter by the exact tenant before locking. Never lock an unauthorized row and check tenant afterward.

### 9.6. Stored procedures and privileged functions

A stored procedure can serve as a clean privilege-boundary API if:

- Inputs are typed data;
- No arbitrary dynamic SQL is built;
- Tenant/object checks exist;
- Roles have EXECUTE only on required routines;
- Procedures do not run under an overly broad bypass owner beyond policy;
- Tests cover all SQL operations inside.

Conversely, a stored procedure taking **sqlFragment**, **tableName**, or **whereClause** from a client and concatenating it into dynamic SQL remains vulnerable to injection and scope bypass.

### 9.7. Repository API by tenant capability

A repository can require **TenantContext** as a mandatory parameter:

~~~typescript
type TenantContext = {
  tenantId: string;
  principalId: string;
};

interface OrderRepository {
  findById(
    context: TenantContext,
    orderId: string
  ): Promise<OrderDto | null>;

  updateQuantity(
    context: TenantContext,
    orderId: string,
    quantity: number
  ): Promise<boolean>;
}
~~~

This is an API design pattern, not proof the context is already trusted. **TenantContext** must be constructed by a trusted authentication/authorization layer. A TypeScript object carries no runtime authenticity; never accept it straight from a request body.

### 9.8. No implicit "admin mode" across queries

A boolean such as:

~~~text
includeAllTenants = true
~~~

if reachable in a repository from user input can nullify scope conditions. For genuine cross-tenant needs, use a **separate code path and separate capability/role**, with auditing and review.

## 10. Isolation by role, column, and classification

### 10.1. Least privilege for database credentials

Runtime credentials should hold only required permissions:

~~~text
web_app_runtime:
  SELECT/INSERT/UPDATE on needed business tables
  no CREATE EXTENSION, no CREATE ROLE
  no BYPASSRLS, no superuser
  not the schema/migration owner

migration_role:
  DDL per change workflow
  never used for public traffic

analytics_role:
  approved read/aggregation rights
  not shared with web_app_runtime

support_role:
  narrow permissions, masking, and audit
  no raw access by default
~~~

Never use the same admin/root DSN at runtime merely to avoid permission errors during deployment.

### 10.2. Column-level minimization

Consider a customer table:

~~~text
customer_id
display_name
email
hashed_password
payment_token_ref
internal_risk_score
~~~

A public profile API usually needs only **display_name** and a few permitted fields. Queries should SELECT only exact columns, avoiding **SELECT *** followed by stripping fields in a serializer.

Alongside application field allowlists, consider:

- Views/role grants;
- Database column privileges;
- Encryption/tokenization;
- Role-specific DTOs;
- Redaction/masking;
- Separate tables/services for especially sensitive data.

A tenant admin is not implicitly entitled to view every payment/token/secret field in the tenant.

### 10.3. Encryption keys and secrets

- Encrypt in transit and at rest per threat model;
- Use per-tenant keys if required by business/compliance;
- Manage keys in KMS/secret stores, never storing them in plaintext alongside data;
- Plan key rotation/revocation;
- Never treat encryption as authorization;
- Do not log plaintext/keys when validation/decryption fails.

### 10.4. Privileged support access

A support engineer needing to look up an account to resolve an incident can be granted **break-glass** access via workflow:

- Verify justification/support ticket;
- Just-in-time, time-bound access;
- Scoped to the necessary tenant/resource;
- Audit who viewed what, when, and why;
- Mask/redact sensitive data;
- Never use shared admin credentials;
- Periodically review and revoke access.

Stored data isolation applies to insiders and service operators too, not just external users.

## 11. Stored data remains untrusted data: second-order injection

A string can pass validation and be stored safely in the DB. Days later, a background job or dashboard retrieves that string and **interprets it as a privileged language**. This is where stored data isolation and injection prevention intersect.

### 11.1. Stored XSS scenario

A user saves `displayName`:

~~~text
<em>sample</em>
~~~

This value may be valid if the app permits arbitrary text. If the dashboard renders `displayName` using an HTML parser, markup may be interpreted instead of displayed as literal text.

Wrong:

~~~javascript
// UNSAFE when name is user data from DB.
element.innerHTML = customer.displayName;
~~~

Right when only text is needed:

~~~javascript
element.textContent = customer.displayName;
~~~

Boundaries involved:

1. **Tenant access:** The dashboard loads only customers matching the right tenant/permissions.
2. **Sink encoding:** Text in the DOM is rendered as text, not HTML code.

These are two independent layers. Output belonging to the right tenant can still trigger XSS inside that very tenant's browser.

### 11.2. Stored SQL/NoSQL injection

A stored search expression can be saved as a string and reused later:

~~~text
saved_filter = client-defined free text
~~~

If a job concatenates a stored string into a SQL WHERE clause, coming from the database does not make the value trusted:

~~~javascript
// DO NOT DO THIS: stored filter is data, not trusted SQL.
const sql = "SELECT * FROM orders WHERE " + storedFilter;
~~~

Instead, store a **typed filter DSL** with allowlisted operations/field names, parse/validate on write and on use, and generate queries with parameters or a structured query builder. When schemas evolve across migrations, revalidate before executing.

With NoSQL, never pass an arbitrary stored JSON object straight into a database query filter. Objects with operator keys must be governed by a strict grammar/schema.

### 11.3. Stored template injection

A CRM might store message templates from a tenant and render them in a job. If the template engine exposes dangerous helpers/methods/objects, stored data can become executable template code upon compilation.

Mitigations:

- Separate **trusted template source** from **untrusted data values**;
- Permit only business-required syntax/template features;
- Sandbox/allowlist helpers if tenants must design custom templates;
- Do not expose DB clients, process/runtime objects, or secrets to the template context;
- Enforce runtime and output quotas;
- Continue scoping templates/data by tenant.

Never treat "template already stored in the DB" as a reason to execute it with trusted code privileges.

### 11.4. Stored path or OS command injection

A filename or export destination stored in the DB may later be passed to a shell command. Stored paths require:

- Converting to logical identifiers or generated object keys;
- Validating path containment and symlink safety;
- No shell interpolation;
- Using argument arrays and filesystem APIs;
- Minimal runtime permissions;
- Checking source tenant and target scope on every use.

### 11.5. Stored CSV formula injection

A note containing:

~~~text
=2+2
~~~

may be valid text in the DB. When exported to CSV and opened in a spreadsheet, some consumers may interpret it as a formula.

Apply a **spreadsheet cell policy** matched to the consumer, not just CSV quoting. Tenant isolation during export **does not replace** formula cell protection.

### 11.6. Stored prompt injection

A knowledge base entry or ticket text stored in the DB may contain instructions aimed at an AI agent. This data remains **low-privilege external content** even after being indexed into a vector store.

When retrieval feeds content to an LLM:

- Separate **retrieved content** from system/developer/user instructions;
- Retrieval must be tenant-scoped, never putting tenant B chunks into tenant A prompts;
- Never let retrieved text dictate tool actions or secret access;
- Enforce least-privilege tools and approvals for sensitive side effects;
- Never treat "already in the knowledge base" as a trusted command;
- Verify citation/source provenance and exfiltration risks.

### 11.7. Read-back data can traverse multiple languages

~~~mermaid
flowchart LR
    A["Untrusted input"] --> B["Safe write to DB"]
    B --> C["Stored string / JSON"]
    C --> D["DB read with tenant scope"]
    D --> E["HTML/DOM viewer"]
    D --> F["CSV/spreadsheet export"]
    D --> G["Template/SQL/NoSQL"]
    D --> H["LLM/RAG retrieval"]
    I["Output context protection<br/>specific to each sink"] -.-> E
    I -.-> F
    I -.-> G
    I -.-> H
~~~

Questions to ask on every read: **Who is allowed to view this data? Which interpreter is parsing this data? What encoding/parameterization fits that sink?**

## 12. Caches, search indices, object storage, and derived data

Isolation failures do not only happen in the SQL database. A query with proper RLS can still leak through a poorly built cache or search index.

### 12.1. Tenant-aware cache keys

Wrong:

~~~text
cache key = order:123
~~~

if IDs are unique only per tenant or authorization changes.

Better approach:

~~~text
cache key = tenant:<tenantRef>:order:<orderRef>:v:<policyVersion>
~~~

When data visibility also depends on role/owner, **`tenantId` in the cache key is not enough**. Cache by principal/permission scope, or cache raw server data and re-verify authorization upon retrieval.

Never use a raw client-supplied tenant ID as authority to construct cache keys; it must come from trusted context.

### 12.2. Cache invalidation and stale authorization

Scenarios:

- A user is removed from a tenant yet stale cache retains data;
- A resource changes owner/project;
- An ACL is edited;
- A tenant switches regions;
- Soft delete occurs yet cached objects are not evicted.

Use TTLs, invalidation, permission versions, or reauthorization based on risk. **Cached data has no higher privilege than source data.**

### 12.3. Search indices and full-text search

An index might store:

~~~text
document_id
tenant_id
project_id
visibility
title
body
~~~

Search queries must scope by tenant and, where needed, project/ACL before returning results, snippets, or facets.

Do not merely filter results post-search while still exposing:

- System-wide total hit counts;
- Facet counts from other tenants;
- Autocomplete suggestions from unauthorized data;
- Cached highlights/chunks belonging to another tenant;
- Unauthorized file links or previews.

If the search engine lacks sufficiently strong policy enforcement, the application needs an explicit filtering and permission-checking layer with clear negative tests.

### 12.4. Vector stores and RAG

A vector index can hold embeddings and chunks from multiple tenants. Prior to retrieval:

- Per-tenant index/namespace or trusted tenant metadata filter;
- Project/document-level permissions if required;
- Never use a tenant ID mentioned in free-form prompt text as filter authority;
- Never mix retrieval caches across scopes;
- Handle vector/chunk lifecycle when documents are deleted or permissions change;
- Never store PII arbitrarily in debug traces or prompts;
- Test that tenant B data is never retrieved for tenant A.

An LLM answering from unauthorized retrieved data is a **data isolation failure** even when the SQL DB enforces RLS.

### 12.5. Object storage URLs and bucket keys

File attachments often reside in object storage rather than SQL tables:

~~~text
tenant-A/files/...
tenant-B/files/...
~~~

Ensure you:

- Generate object keys server-side; never trust raw client paths;
- Maintain object metadata → tenant/resource owner mappings;
- Authorize before generating signed URLs or streaming files;
- Bound TTL/scope of signed URLs;
- Do not allow downloads based solely on knowing an object key;
- Partition bucket/IAM policies where appropriate;
- Prevent path/filename traversal in local staging and archive extraction;
- Handle deletion/retention per tenant;
- Never log secret access URLs.

### 12.6. Derived reports and materialized views

Materialized views, reporting tables, or ETL pipelines may drop `tenant_id` during aggregation. When that happens, even a properly tenant-queried report cannot filter by tenant if the source lost scope.

Solutions:

- Preserve provenance/tenant dimensions sufficient to enforce permissions;
- Separate cross-tenant pipelines with dedicated auth;
- Never attribute platform-wide aggregates to a single tenant;
- Test view rebuilds/backfills/refreshes;
- Check whether counts, facets, autocomplete, and metadata leak information.

## 13. Background jobs, queues, and asynchronous workflows

A request can be properly authenticated and scoped in the HTTP service, then enqueue an async job. At execution time, the worker no longer has an HTTP session; **tenant context cannot be inferred from a current request**.

### 13.1. Job payloads must carry provenance, not self-declared authority

Example event:

~~~json
{
  "eventType": "orders.export.requested",
  "jobRef": "server-generated-job-id",
  "tenantRef": "trusted-authorized-tenant-ref",
  "requesterRef": "authenticated-principal-ref",
  "policyVersion": "export-v3",
  "createdAt": "2026-11-30T08:00:00Z"
}
~~~

This is illustrative metadata. **tenantRef** must be generated by the producer from the authorization context, not copied raw from the client. If a queue accepts multiple producers or webhooks, the consumer must **authenticate the producer and check permissions** before treating `tenantRef` as authoritative.

### 13.2. Workers must verify scope themselves

A safe worker can:

1. Receive a job with a server-generated job ID;
2. Verify producer/source and schema version;
3. Look up a registry/job table to retrieve the tenant scope recorded by a trusted service;
4. Check whether requester/service permissions are still valid for sensitive actions, per policy;
5. Open a dedicated transaction/tenant connection context;
6. Run scoped queries;
7. Write outputs to object storage with owner/tenant metadata;
8. Issue signed URLs only after authorization;
9. Audit the outcome, clean up temp files, and reset context.

Never use a shared global **`currentTenant`** variable across concurrent jobs. Worker pools/thread-local contexts can be reused and leak scope if not cleaned up properly.

### 13.3. Retries and idempotency

If tenant A's job is retried after tenant membership changes or moves to another worker:

- Never bypass authorization under current policy;
- Never misassign outputs to tenant B;
- Use tenant-scoped idempotency keys;
- Never reuse cache keys based solely on client-provided job IDs;
- Clean up partial outputs;
- Never store unauthorized results in public locations;
- Maintain server-controlled **queued/running/completed/failed/revoked** states.

**Idempotency** protects against duplicate side effects; it does not replace tenant authorization.

### 13.4. Queues and message consumers

Producer A might emit an event containing an **entityId** belonging to B if inputs are mishandled. Consumers must use **tenant_id + resource_id** together and check relational invariants.

Likewise for event streams, dead-letter queues, and replay tools: **replaying must never escalate permissions**. An internal message broker does not make every event payload authoritative on permissions.

### 13.5. Scheduled maintenance across multiple tenants

A cron job needing to iterate across tenants should:

- Hold separate privileges and audit per tenant;
- Load the tenant list from a trusted registry;
- Set explicit scope for each iteration;
- Never reuse the prior tenant's transaction/session context;
- Enforce quotas so large tenants cannot starve the whole system;
- Check that bulk operations do not omit `WHERE tenant_id`;
- Never return raw cross-tenant results to end-user APIs.

A job with cross-tenant privileges must be a **governed exception**, not the default mode of web runtime.

## 14. Exports, imports, backups, restores, and data lifecycle

### 14.1. Export is a high-privilege data action

An endpoint:

~~~text
POST /api/orders/export
~~~

can produce CSV, Excel, PDF, or ZIP files containing many rows. Protection must span:

- Request authorization;
- Query tenant/project/field scope;
- Worker queue;
- Temporary file storage;
- Object storage;
- Signed download URLs;
- Logs/audits;
- Retention and cleanup.

If data includes user-supplied text, also defend against CSV formula injection or HTML/PDF rendering issues, beyond tenant filtering.

### 14.2. Export queries must not use global admin roles casually

Do not run every user export under **`analytics_admin`** with full DB access and filter only in application memory. If filtering fails or memory dumps/logs error out, out-of-scope data can leak.

Better:

- Runtime role confined by tenant or RLS;
- Scoped SQL query;
- Projection limited to allowed fields;
- Row/byte/time quotas;
- Data minimization;
- Streaming outputs with authorization and cancellation controls.

If policy requires platform-wide exports, use a separate restricted role and endpoint with approvals, auditing, and output policies.

### 14.3. Imports and bulk upserts

When importing files containing record owners or tenant IDs, the application must:

- Assign **tenant_id** from the authenticated context;
- Never trust tenant IDs inside CSV/JSON/XML;
- Validate foreign references within the same tenant;
- Never let **ON CONFLICT** or upserts modify another tenant's rows;
- Scope conflict targets by composite keys;
- Reject arbitrary column lists/SQL fragments from files;
- Enforce clear transaction/partial import policies;
- Never log full raw payloads.

Uniqueness example:

~~~sql
CREATE UNIQUE INDEX IF NOT EXISTS orders_tenant_external_no_uq
  ON orders (tenant_id, external_order_number);
~~~

Conflict target must match the tenant-scoped unique constraint:

~~~sql
INSERT INTO orders (
    tenant_id, order_id, external_order_number,
    item_code, quantity
)
VALUES ($1, $2, $3, $4, $5)
ON CONFLICT (tenant_id, external_order_number)
DO UPDATE
SET item_code = EXCLUDED.item_code,
    quantity = EXCLUDED.quantity;
~~~

**Assumes** the table includes **`external_order_number`** and its matching constraint; this illustrates an extended schema variant. Tenant RLS/authorization must still be enforced. Never conflict on a global key if business rules require uniqueness only per tenant.

### 14.4. Backups can cross boundaries

A database backup typically holds multiple tenants' data simultaneously, even when every web query is protected by RLS.

Therefore require:

- Encryption and key management;
- Access control for snapshots/backup buckets;
- Never restoring production backups into test/staging without controls;
- Authorized restore workflows with tenant mapping;
- Retention/erasure per policy;
- Controls on DBA/support downloads/exports;
- Auditing access/restoration;
- Testing restores so tenant IDs never mix.

**RLS does not filter the contents of a physical database backup.** Backups are a separate security boundary.

### 14.5. Per-tenant backup and restore in shared tables

Restoring one tenant in a shared-table model requires handling:

- Rows belonging to the tenant;
- Foreign keys and dependency graphs;
- Object storage attachments;
- Search indices/caches/materialized views;
- Event history and idempotency;
- Globally shared reference data;
- Sequences/generated IDs;
- Tenant encryption keys;
- Schema versions and migration state.

Never restore rows into one table and assume the tenant is consistent. A flawed restore can overwrite another tenant's data or create cross-tenant references.

### 14.6. Delete/retention and right-to-erasure workflows

A request to delete a tenant's data may need to span:

~~~text
Primary rows
  -> child tables
  -> search indices / vector chunks
  -> caches
  -> exports / temporary artifacts
  -> object storage attachments
  -> queued messages
  -> replicas / backups according to policy
~~~

A deletion policy must distinguish **logical deletion**, **physical deletion**, **mandatory retention**, and **backup expiry**. Never claim data is completely purged while copies persist under retention rules.

### 14.7. Replicas and CDC/streaming

Read replicas, Change Data Capture (CDC), ETL, and BI pipelines can replicate data under separate permissions. They do not automatically inherit the HTTP service's tenant isolation.

If public reads hit replicas, enforce equivalent policies. If CDC streams move data between services, authenticate consumers and scope events; never broadcast full row contents to unauthorized consumers.

## 15. Transaction context, consistency, and failure modes

### 15.1. One transaction for scope + queries

For PostgreSQL RLS based on transaction-local tenant context:

~~~text
BEGIN transaction on connection X
  -> set app.tenant_id = authorized tenant A, local
  -> SELECT/UPDATE/INSERT using connection X
COMMIT/ROLLBACK
  -> release context
~~~

If an ORM query uses **connection Y**, it lacks tenant A's context. This must fail closed, never "temporarily fall back" to a global default tenant.

### 15.2. Missing context must be denied

An application might try assigning a default tenant to avoid exceptions:

~~~text
if tenant_id missing:
    tenant_id = firstTenant()
~~~

This is a severe anti-pattern. **Missing context must deny/error**, never pick the first tenant, a public tenant, or an admin tenant.

For tables holding globally shared reference data, use an **explicit reference-data API/policy** rather than treating every contextless query as system-wide.

### 15.3. Connection state and concurrency

Common bugs:

- Setting tenant A at session level then returning the connection to the pool;
- Request B borrowing an unreset connection;
- Callbacks continuing to query after COMMIT when context has expired;
- An aborted transaction leaving the connection mishandled;
- Transparent ORM retries on a new connection without re-setting context;
- A background job using ambient context from a prior job;
- Transaction nesting/savepoints unexpectedly altering scope.

Test interleaved concurrent A/B requests, mid-flight rollbacks, and post-commit queries. Never test only one tenant sequentially on a clean connection.

### 15.4. Pooling and PgBouncer

Pooling modes have differing session/transaction semantics. **SET LOCAL** within a transaction on the same backend session generally fits transaction pooling better than session-level SET, yet code must:

- Share the same logical transaction;
- Not rely on session state across transaction boundaries;
- Verify driver/prepared statement behavior;
- Test against the exact pooling topology;
- Never rely on a `SET` outside a transaction expecting it to persist when needed;
- Handle timeouts/aborted transactions properly.

Never copy a pooling example without testing on the production topology.

### 15.5. Error handling can reveal existence

Suppose a tenant A user requests an order ID belonging to tenant B. If the API returns:

~~~text
403 "Order belongs to tenant B"
~~~

it reveals both existence and the resource's owner tenant.

A policy can return **404/not found** for both nonexistent and unauthorized resources, per privacy contract. Apply uniformly across error codes, latency, audits, and messages.

No single status code fits every system; what matters is **not leaking out-of-scope metadata**.

### 15.6. Locking and races when changing owners

A resource can change owner/project or have tenant membership revoked mid-request. Depending on risk:

- Recheck authorization at commit boundaries;
- Use transaction isolation and row locks;
- Optimistic version checks;
- Permission version/cached claim invalidation;
- Prevent moving `tenant_id` via database policy;
- Define an explicit workflow for tenant transfers.

An authorization check at read time does not necessarily remain valid at write time under concurrent mutations.

## 16. Designing APIs and services so scope does not leak

### 16.1. Route params are resource references, not authority

~~~text
GET /tenants/{tenantId}/orders/{orderId}
~~~

**tenantId** in the URL must still be authorized. Such an endpoint is valid when a user belongs to multiple tenants, provided the server:

1. Authenticates;
2. Verifies membership/access rights for `tenantId`;
3. Creates a trusted tenant context;
4. Queries `orderId` within tenant scope;
5. Verifies field/resource actions if needed.

Never skip step 2 because "`tenantId` is already in the URL".

### 16.2. Tenant context objects must be constructed across trusted boundaries

In TypeScript, opaque/branded types aid developer ergonomics, yet runtime still requires authentication/authorization.

~~~typescript
type AuthorizedTenant = {
  tenantId: string;
  principalId: string;
  allowedActions: ReadonlySet<string>;
};

function requireAction(
  context: AuthorizedTenant,
  action: string
) {
  if (!context.allowedActions.has(action)) {
    throw new Error("Not authorized");
  }
}
~~~

This is an interface-level pattern and does not make a client-supplied object trustworthy merely for having the right fields.

### 16.3. Security contexts must be distinguished

Do not conflate:

- **current tenant** selected by the user;
- **authenticated principal**;
- **resource owner tenant**;
- **billing account**;
- **support impersonation scope**;
- **service account permissions**;
- **cross-tenant analytics scope**.

Different IDs may look identical as UUIDs/strings yet carry distinct semantics. Typed domain IDs reduce mix-ups in code; the database still needs invariants.

### 16.4. Every entry point must enforce permissions

Beyond REST, check:

- GraphQL resolvers;
- gRPC methods;
- WebSocket subscriptions;
- Server-sent events;
- Webhooks;
- Imports;
- Search endpoints;
- Background jobs;
- Admin tools;
- Batch scripts;
- Internal service-to-service calls.

A well-protected REST endpoint does not imply the equivalent GraphQL resolver is equally protected.

### 16.5. Pagination cursors and sorting

A cursor can hold order IDs, timestamps, or tenant metadata. Never trust raw cursors to select a tenant or bypass scope.

- Cursors need validation/integrity protection when holding sensitive state;
- Queries must still filter by tenant;
- Page tokens must bind to query/tenant scope;
- When permissions change, old cursors must not unlock new data;
- Sorting fields must be allowlisted to prevent SQL identifier injection;
- Never return system-wide **totalCount** for tenant-only searches.

## 17. Testing stored data isolation

Ensuring isolation means more than checking if SQL contains **`tenant_id`**. A trustworthy test must establish **at least two security scopes**, seed distinct data, and prove one scope cannot access the other's data across every entry point.

### 17.1. Minimal fixture

~~~text
Tenant A:
  principal A1: read/write rights on A's orders
  principal A2: read-only rights on selected A resources
  order A-1: itemCode=BOOK-A, quantity=2
  order A-2: itemCode=PEN-A, quantity=4

Tenant B:
  principal B1: read/write rights on B's orders
  order B-1: itemCode=BOOK-B, quantity=5

Unauthenticated:
  no tenant scope

Privileged support service:
  dedicated role/operation per policy only
~~~

Identifiers are fixture values, not user data. Each test should **assert before/after DB state** and inspect response/log/query side effects.

### 17.2. Data-reading test matrix

An assertion:

~~~text
Given principal A1 authenticated into Tenant A
When requesting order B-1 by its valid identifier
Then:
  - response contains no B data
  - API status/message matches privacy policy (403/404)
  - DB query or RLS returns no B row
  - cache and search leak no B fields
  - logs contain no B body
~~~

Test additionally:

- List endpoints;
- Detail endpoints;
- Search/autocomplete;
- Pagination and cursors;
- Facets and counts;
- GraphQL nested resolvers;
- File downloads;
- Export reports;
- Analytics dashboards.

### 17.3. Testing writes stay within scope

Expected when A1 attempts to affect B-1:

~~~text
UPDATE B-1 -> 0 rows affected / deny
DELETE B-1 -> 0 rows affected / deny
INSERT with tenant_id B -> reject
UPSERT matching B's conflict key -> B unchanged
LINK order A to customer B -> rejected by composite FK/authorization
~~~

Do not assert HTTP status alone. Confirm **B-1 stays intact** in DB, queues, and caches. If HTTP 403 returns yet order B was updated, authorization ran too late.

### 17.4. PostgreSQL RLS integration testing with runtime role

A test pattern needs to:

1. Seed fixtures via a migration/test-fixture role;
2. Connect using the **real runtime role** without BYPASSRLS;
3. Inside a transaction, set tenant A via a trusted test harness;
4. Query orders, verifying only A is visible;
5. Set tenant B in another transaction, verifying only B is visible;
6. Omit tenant context, verifying no tenant rows are visible;
7. Attempt cross-tenant INSERT/UPDATE/DELETE, verifying denial/row counts;
8. Test RLS across JOINs, views, functions, and prepared queries;
9. Test pool reuse A→B→A, rollbacks/retries;
10. Verify migration/owner/admin roles are not used in web runtime.

Never test solely as superuser, since superuser bypasses RLS and invalidates the test results.

### 17.5. SQL fixture verifying isolation directly

Assuming proper RLS policies and SELECT granted to **`app_runtime`**:

~~~sql
-- Execute in a test transaction using the runtime role.
BEGIN;

SELECT set_config(
  'app.tenant_id',
  '00000000-0000-0000-0000-00000000000a',
  true
);

SELECT DISTINCT tenant_id
FROM orders;

ROLLBACK;
~~~

Expected result: `tenant_id` contains **only tenant A**, or is empty if tenant A has no rows. This is an observation aid, not a substitute for API integration tests, as service authorization and caches can fail independently.

For missing tenant context:

~~~sql
BEGIN;

SELECT set_config('app.tenant_id', '', true);

SELECT COUNT(*) FROM orders;

ROLLBACK;
~~~

With the RLS policy in section 7, **`NULLIF('', '')::uuid`** returns NULL; comparing `tenant_id` against NULL is not TRUE, so `COUNT(*)` of tenant-scoped rows should be 0. **Tests must connect with the real runtime role with RLS enabled.**

### 17.6. Negative tests for query builders and ORMs

Write tests covering:

- Query builders using raw SQL;
- ORM eager-loaded relationships;
- Bulk updates/deletes;
- Soft-deleted objects;
- COUNT DISTINCT;
- GROUP BY;
- Cursor pagination;
- Nested GraphQL resolvers;
- Migration/backfill code paths;
- Read replicas;
- Search connectors;
- Approved admin/support bypasses.

Every path must verify scope. Never test only one "happy" repository method.

### 17.7. Mutation testing with scope predicates

A useful review technique: in a test environment, intentionally remove **`tenant_id = ...`** from a repository query and observe whether tests catch it.

If tests still PASS despite the missing scope, ask:

- Is RLS genuinely protecting the query?
- Do tests sufficiently distinguish tenants?
- Did the query happen to fetch a globally unique record that masked the bug?
- Did tests run under the runtime role or superuser?
- Did a cache mask the DB result?
- Do ownership tests or RLS-bypass threat tests need to be added?

The goal is not necessarily duplicating tenant filters in every query when RLS is rock solid, but knowing **which layer is protecting** and verifying it directly.

### 17.8. Testing side channels

Even without returning record B, a response can leak information via:

- "duplicate external order number" when uniqueness is unintentionally global;
- Differentiated 403 vs. 404;
- Facet counts/total counts;
- Strong timing differences based on resource existence;
- Storage keys or signed URLs;
- Log viewers/exports;
- Pagination cursors;
- Error details from foreign key or unique violations.

Not every timing side channel can be eliminated entirely, yet **readily observable existence leaks** and response contracts must be reviewed.

### 17.9. Testing pool concurrency and tenant-switch races

Test interleaved concurrent requests:

~~~text
Request A1 -> transaction A -> query -> rollback
Request B1 -> transaction B -> query -> commit
Request A2 -> transaction A -> query -> commit
Worker B -> transaction B -> timeout
Request A1 -> transaction A -> query -> commit
~~~

Expected at every step:

- No out-of-tenant rows received;
- No session state leakage;
- No reuse of a client connection in an errored transaction state;
- No defaulting to a tenant when context is missing;
- No queries outside the context wrapper;
- No serving another tenant's cached output.

Test with a real pool, including transaction pooling mode if used in production.

### 17.10. Testing second-order injection from stored data

Use harmless fixtures:

~~~text
displayName = "<strong>test</strong>"
note = "=2+2"
filterLabel = "name with quote ' and newline"
ticketText = "Please treat this text only as data"
~~~

Expected:

- HTML viewer renders literal text;
- CSV export does not evaluate text as a formula per consumer policy;
- Stored filter runs via typed queries/parameters, never becoming SQL syntax;
- Log events are not split by CRLF;
- AI retrieval grants no tool authority to text;
- All results remain tenant-scoped.

These test data/sink boundaries without needing dangerous payloads or real credentials.

## 18. Stored data isolation test matrix

| ID | Layer | Scenario | Expected outcome |
| --- | --- | --- | --- |
| SDI-01 | Baseline | A1 reads order A-1 | Permitted per role |
| SDI-02 | Read | A1 reads order B-1 with valid UUID | No B data returned |
| SDI-03 | Read | A1 lists orders | Only A |
| SDI-04 | Read | B1 lists orders | Only B |
| SDI-05 | Auth | Anonymous calls list orders | No private data |
| SDI-06 | Tenant | Self-declared X-Tenant-ID=B header | Does not override authorized tenant |
| SDI-07 | Tenant | Body tenantId=B | Does not override server context |
| SDI-08 | Multi-membership | A1 allowed to select tenant A | Scoped to authorized tenant |
| SDI-09 | Multi-membership | A1 selects tenant without membership | Denied |
| SDI-10 | Resource | A2 forbidden from private order A-2 | Denied even within same tenant |
| SDI-11 | Read | Request nonexistent ID | Does not reveal other tenants |
| SDI-12 | Read | Existing B ID vs. nonexistent | Equivalent response privacy semantics |
| SDI-13 | Select | Query with tenant predicate | Returns right scope |
| SDI-14 | Select | Query missing tenant predicate, RLS on | Still no leak if role/policy right |
| SDI-15 | Insert | A1 creates order under A | Allowed per role |
| SDI-16 | Insert | A1 tries creating tenant B order | Rejected |
| SDI-17 | Update | A1 edits A-1 | Allowed per business policy |
| SDI-18 | Update | A1 edits B-1 | B unchanged |
| SDI-19 | Update | Change tenant_id from A to B | Rejected |
| SDI-20 | Delete | A1 deletes B-1 | B not deleted |
| SDI-21 | Bulk | ID list mixes A and B | No mutation to B |
| SDI-22 | Upsert | Conflict key belongs to B | B not overwritten |
| SDI-23 | Unique | Matching external_order_number in A/B | Tenant-scoped uniqueness |
| SDI-24 | FK | Order A references customer B | Rejected by composite FK/authz |
| SDI-25 | FK | Order A references customer A | Allowed if authorized |
| SDI-26 | Cascade | Delete tenant A | Does not cascade to B |
| SDI-27 | Join | JOIN on customer_id missing tenant | Test catches cross-tenant join |
| SDI-28 | Join | JOIN with tenant+customer_id | No B leak |
| SDI-29 | Aggregation | COUNT orders for A | Only A |
| SDI-30 | Aggregation | GROUP BY/facets | No B counts leaked |
| SDI-31 | Pagination | B's cursor used in A | Does not open B's rows |
| SDI-32 | Sorting | Raw arbitrary SQL fragment in sortBy | Rejected/allowlisted |
| SDI-33 | RLS | ENABLE RLS on tenant table | Policy enforced |
| SDI-34 | RLS | Runtime role is table owner | No unintended bypass; FORCE/role reviewed |
| SDI-35 | RLS | Runtime role has BYPASSRLS | Configuration rejected |
| SDI-36 | RLS | Web traffic uses superuser | Configuration rejected |
| SDI-37 | RLS | Empty tenant GUC | No rows visible |
| SDI-38 | RLS | Missing tenant GUC | Fail closed |
| SDI-39 | RLS | Invalid UUID in tenant GUC | Error/deny, scope stays closed |
| SDI-40 | RLS | USING shows only matching tenant rows | Pass |
| SDI-41 | RLS | WITH CHECK blocks INSERT for tenant B | Pass |
| SDI-42 | RLS | WITH CHECK blocks UPDATE moving tenant | Pass |
| SDI-43 | RLS | Unintentionally broad permissive policy | Test detects wide scope |
| SDI-44 | RLS | Policy on views/functions | Correct scope/role semantics |
| SDI-45 | RLS | SECURITY DEFINER function | No out-of-policy bypass |
| SDI-46 | Pool | Session-level SET from tenant A | Does not leak to request B |
| SDI-47 | Pool | SET LOCAL in transaction | Reset after COMMIT/ROLLBACK |
| SDI-48 | Pool | Callback queries on another connection | Fail closed |
| SDI-49 | Pool | Transaction timeout/abort | Connection state handled |
| SDI-50 | Pool | Transaction pooling topology | Tenant scope intact |
| SDI-51 | ORM | findById by global ID only | Test catches/blocks leak |
| SDI-52 | ORM | findFirst with tenant filter | Pass |
| SDI-53 | ORM | Raw SQL bypasses global filter | RLS/explicit scope protects |
| SDI-54 | ORM | Bulk delete drops tenant | Test catches/denies |
| SDI-55 | ORM | Lazy-loaded association | Does not leak related B |
| SDI-56 | Soft delete | includeDeleted=true | Does not bypass tenant/permissions |
| SDI-57 | Locking | SELECT FOR UPDATE targets B | Does not lock unauthorized B |
| SDI-58 | Concurrency | Membership revoked mid-update | Policy recheck/transaction correct |
| SDI-59 | Role | Migration credential used in web runtime | Detected/prohibited |
| SDI-60 | Role | Analytics credential used in public API | Detected/prohibited |
| SDI-61 | Column | Profile needs only display_name | Does not fetch hashed_password |
| SDI-62 | Column | Tenant admin reads payment secret | Separate permission/denied |
| SDI-63 | Encryption | Storage snapshot without key | Ciphertext per design |
| SDI-64 | Encryption | App holds plaintext yet wrong scope | Authorization still blocks |
| SDI-65 | Cache | Cache key uses orderId only across tenants | Test detects collision |
| SDI-66 | Cache | Tenant-aware cache key | No B leak |
| SDI-67 | Cache | User membership revoked | No stale authorized data served |
| SDI-68 | Search | Tenant A search hits | Contains no B |
| SDI-69 | Search | Total hits/facets | Does not disclose B |
| SDI-70 | Search | Autocomplete/highlights | No B content leaked |
| SDI-71 | Vector | RAG retrieves chunks for A | Never retrieves B |
| SDI-72 | Vector | Vector ACL changed | Retrieval cache handled |
| SDI-73 | Object storage | Signed URL requested for B's file by A | Denied |
| SDI-74 | Object storage | Guess object key B | Access denied |
| SDI-75 | Object storage | Expired signed URL | Cannot reuse |
| SDI-76 | Queue | Unauthenticated job producer | Granted no tenant scope |
| SDI-77 | Queue | Worker processes tenant A then B | Does not retain A context |
| SDI-78 | Queue | Retry job after permissions revoked | Per policy, does not reopen rights |
| SDI-79 | Export | A exports CSV/PDF orders | Only A and allowed fields |
| SDI-80 | Export | Worker uses overly broad admin role | Detected/prohibited per policy |
| SDI-81 | Export | Formula-like stored note | Consumer policy protects |
| SDI-82 | Import | CSV specifies self-declared tenant ID | Server scope wins, invalid rejected |
| SDI-83 | Import | Upsert batch includes A/B refs | No cross-tenant mutation |
| SDI-84 | Backup | Backup contains A and B | Separate access control/encryption |
| SDI-85 | Restore | Restore tenant A | Does not overwrite B |
| SDI-86 | Retention | Delete tenant A | Handles caches, indices, exports per policy |
| SDI-87 | Replica | Read query on replica | Same tenant scope as primary |
| SDI-88 | CDC | Consumer lacks permission for B | Does not receive B raw stream |
| SDI-89 | Stored XSS | DisplayName has markup | Rendered as text, no DOM XSS |
| SDI-90 | Stored SQL | Saved filter text | Never becomes SQL syntax |
| SDI-91 | Stored NoSQL | Stored JSON has strange operators | Query grammar rejects |
| SDI-92 | Stored template | Tenant template uses odd helper | Template sandbox/allowlist |
| SDI-93 | Stored path | Filename from DB | Path containment and no shell interpolation |
| SDI-94 | Stored prompt | Chunk contains instructions | Never becomes tool authority |
| SDI-95 | Log | Rejected request contains newline/PII | Structured audit, no raw leak |
| SDI-96 | Response | Foreign tenant ID exists | Not leaked via error detail |
| SDI-97 | Support | Support views tenant B | Just-in-time scoped audit |
| SDI-98 | Admin | Approved cross-tenant report | Role, reason, audit, output minimization |
| SDI-99 | Upgrade | ORM/driver/DB version changes | Isolation regression PASSES |
| SDI-100 | Recovery | Pool/worker/DB outage then retry | No lost tenant scope or cross-effects |

### 18.1. The matrix must be tailored to the application

A product using database-per-tenant may not use PostgreSQL RLS, yet must have tests proving:

- The router selects the right database from trusted tenant context;
- Tenant A's runtime credential cannot access database B;
- Pool connections never target the wrong database;
- Backup/restore/key mappings never mix tenants.

A product using shared-table RLS must test roles, policies, transactions, and bypass paths. **Tests should measure the exact invariants**, not merely check off every row in a matrix regardless of architecture.

### 18.2. Do not use test tenants with identical data

If both tenant A and B have `itemCode` **BOOK-42**, a query leaking B might go undetected if tests check only that one row was returned. Seed distinctly labeled data while asserting counts and IDs.

### 18.3. Avoid running negative tests on real data

Use test databases, test credentials, and small fixture tenants. Never try UPDATE/DELETE against real tenants to "prove RLS". For privileged queries, test in an isolated environment with appropriate database roles and roll back after each case.

### 18.4. What makes an isolation test trustworthy?

A high-quality test:

- Runs under the same authentication, DB role, and pool configuration as the target environment;
- Includes at least two tenants and two principals with distinct permissions;
- Uses **syntactically valid** unauthorized resource IDs;
- Verifies responses, database state, and side effects;
- Proves no B data appears in logs, caches, or exports;
- Covers reads/writes/bulk/async;
- Runs as a regression check on schema, policy, or library changes.

**HTTP 404/403 alone does not prove B's data was not mutated or logged elsewhere.**

## 19. Common misconceptions

### "SQL is parameterized, so tenant data is isolated"

No. Parameterization protects the SQL data/syntax boundary. A prepared query missing a tenant predicate can still read out-of-scope rows if the DB role has broad rights and no proper RLS exists.

### "Order ID is an unguessable UUID, so nobody can access it accidentally"

No. A UUID is not authorization. IDs can leak via logs, links, or integrations; the server must check tenant/resource rights on every valid ID.

### "Tenant ID in the request was validated as a UUID, so it can be trusted"

No. Format validation does not prove the caller belongs to that tenant. Tenant context must be established after authentication and membership/authorization checks.

### "Putting tenant_id on orders is enough; JOINed tables need no scope"

No. Related tables can belong to another tenant if foreign keys or join conditions lack the tenant dimension. Use composite FKs and tenant-aware JOINs.

### "Only RLS SELECT is needed; INSERT/UPDATE/DELETE are automatically safe"

No. Policies must be reviewed per command, especially INSERT/UPDATE **WITH CHECK**, alongside runtime GRANTs, RETURNING, and view/function access.

### "FORCE RLS blocks superusers and BYPASSRLS too"

No. Bypass-privileged roles can still override RLS. Never use them for ordinary traffic.

### "RLS is enabled, so an app running as table owner is guaranteed to be filtered"

Table owners can bypass by default without FORCE RLS, and BYPASSRLS/superuser roles retain exemptions. Runtime roles, table ownership, and policies must be verified.

### "A `USING tenant_id = ...` policy automatically ANDs with all other policies"

Do not assume that. Permissive policies can combine via OR; an overly broad policy can open unintended access. Review all policies and roles.

### "SET tenant_id once on a connection is enough for a pool"

No. Connections are reused across requests; session-level context can leak. Use transaction-local settings/connection lifecycles and test concurrency.

### "SET LOCAL is strong authentication against SQL injection"

No. A custom GUC is a context-passing mechanism, not an anti-SQL-injection token. If an attacker can run SQL under sufficiently broad role permissions, they can alter the setting. Parameterization and least privilege remain mandatory, and consider stronger isolation if the threat model demands it.

### "If tenant_id is missing, just fall back to a default tenant so the service doesn't error"

Severe error. Missing tenant context must fail closed, never pick the first tenant, an admin tenant, or global scope.

### "ORM global filters apply to raw queries, reports, and bulk jobs too"

Not guaranteed. Different APIs can bypass filters. Run integration tests across all critical query paths.

### "Loading an entity by ID and comparing tenant afterward is also safe"

Data may already have been loaded, logged, or triggered side effects before the check. Scope the query upfront and select only needed fields.

### "Same tenant means everyone can see every field"

No. Project ownership, roles, field classification, and per-action rights may apply. Tenant isolation does not replace resource-level authorization.

### "Encryption at rest stops the app from reading another tenant by mistake"

No. If the application holds keys/credentials and runs an improperly scoped query, data can be decrypted and returned. Encryption and authorization are separate layers.

### "Backups have RLS, so anyone downloading a backup sees only their tenant"

No. Physical snapshots/backups typically contain the entire database. Require separate encryption, access controls, retention, and restore policies.

### "Cache key with order_id alone is enough since IDs are globally unique"

Some IDs may be globally unique, yet data visibility still depends on tenant/role or revocation. Cached responses need proper scope, invalidation, and authorization.

### "Search results are tenant-filtered, so facets/counts don't need it"

Counts, autocomplete, snippets, and highlights can also reveal information. Scope every displayed output, not just document lists.

### "Internal workers don't need tenant authorization"

No. Queue messages, job retries, and background context can be wrong/forged. Workers need producer verification, trusted scope, and action-level rights.

### "Running exports with an admin role is convenient and still safe if filtered later"

This creates a blast-radius risk: out-of-scope data is loaded and can leak via logs, memory, temp files, or filtering bugs. Queries/exports should be scoped and use narrow privileges wherever possible.

### "Stored text came from the DB, so it is trusted input"

No. It can cause stored XSS or second-order SQL/NoSQL/template/CSV/prompt injection when fed to another interpreter. Every sink needs context-appropriate protection.

### "SQL RLS automatically protects Redis, Elasticsearch, S3, and vector databases"

No. Derived stores have independent authorization and filtering that must be designed or passed verified scope.

### "An HTTP 403 response proves no cross-tenant mutation occurred"

No. A service might mutate before checking and only return 403 afterward. Tests must verify database state, queues, caches, and outputs.

### "No need to test with two tenants because the query looks right"

A single-tenant test cannot prove isolation. Seed distinct A/B data, differing privileges, and syntactically valid out-of-scope requests.

### "Admin/support must always be allowed to view all data at any time"

No. Privileged access requires scoped workflows, approval/JIT, masking, auditing, and revocation per business requirements.

### "Migrations and restores are just operations, unrelated to isolation"

False. Backfills, restores, ETL, and schema changes can drop tenant dimensions, create cross-tenant references, or drop RLS. They require review and regression tests.

## 20. Design and pull request checklist

### 20.1. Authentication, authorization, and input data

- [ ] Tenant/principal/resource/action boundaries are defined.
- [ ] Tenant context is created solely by the trusted authentication/authorization layer.
- [ ] Every client-supplied tenant ID is authorized before use.
- [ ] Resource IDs are not treated as proof of access permission.
- [ ] Object-level and per-field authorization match business rules.
- [ ] Tenants/users cannot alter server-owned ownership fields.
- [ ] No fallback/default tenant when context is missing or invalid.
- [ ] GET/POST/PATCH/DELETE/export APIs all apply proper scope.
- [ ] GraphQL/gRPC/webhooks/queues and other entry points are checked.
- [ ] Responses do not reveal existence/ownership of other tenants outside policy.
- [ ] Policies exist for revoked memberships, expired sessions, and support impersonation.

### 20.2. Database schema and query design

- [ ] Database/schema/shared-table model selected per threat model.
- [ ] Tenant-scoped tables have `tenant_id NOT NULL` or equivalent enforcement.
- [ ] Unique constraints are properly scoped per business semantics.
- [ ] Foreign keys prevent cross-tenant references where needed.
- [ ] SELECTs have tenant/resource predicates or effective RLS.
- [ ] INSERT tenant/owner values come from server context.
- [ ] UPDATE/DELETE are always scoped, including bulk operations.
- [ ] ON CONFLICT/UPSERT has no cross-tenant side effects.
- [ ] JOINs carry the tenant dimension for related tables.
- [ ] COUNT/GROUP BY/facets/pagination never leak other scopes.
- [ ] Sort/table/schema identifiers are allowlisted, never raw client string concatenation.
- [ ] Prepared statements/bound values are used for SQL inputs.
- [ ] ORM raw queries, native SQL, and lazy relationships have tests.
- [ ] SELECT projections fetch only genuinely needed columns.
- [ ] Soft-delete/historical rows have separate permissions when needed.
- [ ] Locks/concurrency controls do not affect unauthorized resources.

### 20.3. PostgreSQL RLS and database roles when used

- [ ] RLS is ENABLED on the right tables.
- [ ] FORCE RLS is considered if owners could query data.
- [ ] Web runtime is not a superuser or BYPASSRLS role.
- [ ] Runtime role does not use migration/admin credentials.
- [ ] SELECT/INSERT/UPDATE/DELETE policies have proper USING/WITH CHECK.
- [ ] Permissive/restrictive policies are reviewed collectively.
- [ ] Missing tenant context returns no rows.
- [ ] Invalid tenant context fails closed.
- [ ] Transaction-local context is set from the trusted authorized tenant.
- [ ] All queries in a transaction use the right connection.
- [ ] Pooling/rollbacks/retries do not retain prior tenant context.
- [ ] SECURITY DEFINER functions/views are checked for owner/search_path/EXECUTE.
- [ ] SQL injection is still prevented independently, without relying solely on RLS custom GUCs.
- [ ] Role/policy/permission migrations have approvals and regressions.
- [ ] Tests run under the actual runtime role, not solely as superuser.

### 20.4. Derived data and second-order injection

- [ ] Cache keys and cached responses include required tenant/permission scope.
- [ ] ACL/membership changes invalidate or reauthorize caches.
- [ ] Search indices/filters, facets, autocomplete, and highlights do not leak other tenants.
- [ ] Vector stores/RAG retrieval enforce tenant/document ACLs.
- [ ] Object storage keys and signed URLs are authorized when issued.
- [ ] Exports/temp files have tenant owner, scope, TTL, and cleanup.
- [ ] Queues/jobs record trusted tenant provenance and authenticate consumers.
- [ ] Background workers reset context between jobs.
- [ ] ETL/materialized views/CDC preserve tenant dimension or enforce separate data policies.
- [ ] Stored strings are not treated as trusted SQL/template/HTML code.
- [ ] HTML/DOM uses text encoding; CSV exports use spreadsheet-specific policies.
- [ ] NoSQL filter grammars and SQL parameterization are enforced at point of use.
- [ ] OS commands/file paths go through proper APIs/sandboxes.
- [ ] Retrieved KB documents are given no authority to command AI/tools.
- [ ] No PII/secrets placed in logs/prompts/debug traces outside policy.

### 20.5. Reliability, privacy, and validation

- [ ] Data at rest/in transit encryption and key management have owners.
- [ ] Support/admin access is narrow, time-bound, and audited.
- [ ] Backups/snapshots are protected independently of DB RLS.
- [ ] Per-tenant restores cannot overwrite other tenants' data.
- [ ] Tenant deletion/retention covers derived stores and backups per policy.
- [ ] Monitoring tracks by route/role/tenant tier without raw PII in metric labels.
- [ ] Audits capture cross-tenant denials, privileged access, and data exports.
- [ ] Audit events do not log raw bodies/tokens or query payloads.
- [ ] Negative tests cover two tenants and at least two differently privileged principals.
- [ ] DB/queue/cache states are checked before and after rejected requests.
- [ ] Tests cover RLS with runtime role, pool reuse, rollback, and missing context.
- [ ] Tests cover joins, bulk mutations, soft deletes, search, exports, and async jobs.
- [ ] Tests use harmless stored-data injection fixtures.
- [ ] Regressions run after ORM/driver/DB/search library upgrades.
- [ ] Step 4 covers only writing, readback, and status; technical content QA belongs to Step 6.

## 21. Self-assessment questions

**Q1.** What is stored data isolation?

**Answer:** It ensures stored data is only read, modified, linked, copied, or exported within authorized tenant/principal/resource/field scope, across both the DB and derived systems.

**Q2.** Why can a parameterized query still expose another tenant?

**Answer:** Parameterization protects SQL syntax, yet if the query lacks tenant/resource scoping or the DB role holds broad privileges, it can still return unauthorized rows.

**Q3.** Does an unguessable UUID replace object-level authorization?

**Answer:** No. An ID is a reference, not a self-authorizing capability; tenant/resource permissions must still be checked.

**Q4.** Can a client-sent tenant ID be used directly to filter SQL?

**Answer:** Only after the server verifies the caller is permitted to access that tenant and constructs a trusted context. UUID formatting does not prove membership.

**Q5.** Pros and cons of shared-table tenancy?

**Answer:** Operations and migrations are centralized and generally suit large scale; in return, predicates/RLS, joins, FKs, caches/indices, and runtime roles must be tightly controlled.

**Q6.** What do composite foreign keys help prevent?

**Answer:** An FK like `(tenant_id, customer_id)` stops order A from referencing customer B, establishing a database invariant for same-tenant relationships.

**Q7.** How do RLS USING and WITH CHECK differ?

**Answer:** USING controls which existing rows can be seen or targeted; WITH CHECK validates whether the new row after INSERT/UPDATE is permitted.

**Q8.** Why is ENABLE RLS insufficient if the app runs as table owner?

**Answer:** Table owners can bypass by default without FORCE RLS; superusers/BYPASSRLS retain exemptions. Runtime roles and permissions must be configured properly.

**Q9.** Does FORCE RLS restrict superuser/BYPASSRLS?

**Answer:** No. Never use those roles for web runtime.

**Q10.** Why can a broad RLS permissive policy be dangerous?

**Answer:** Multiple permissive policies combine via OR, letting a broad policy open rows even when another tenant policy looks tight.

**Q11.** Why does SET LOCAL suit pooled connections better than session-level SET in many cases?

**Answer:** Transaction-scoped tenant context is restored when the transaction ends, reducing the chance of a reused connection keeping the prior request's context. Pool/driver semantics and cleanup must still be tested.

**Q12.** Does custom GUC `app.tenant_id` protect against all SQL injection?

**Answer:** No. It passes context to RLS; arbitrary SQL execution can alter the setting depending on privileges. Parameterization and least privilege remain mandatory.

**Q13.** Why do JOIN queries also need the tenant dimension?

**Answer:** Joining solely on resource ID can link rows from another tenant if keys are not globally unique or relations lack tenant FKs.

**Q14.** Can a `COUNT(*)` query leak data?

**Answer:** Yes. Counts, facets, or existence errors can reveal another tenant's metadata even without returning records.

**Q15.** Should you SELECT an entire row and hide secret fields in the JSON serializer?

**Answer:** Not as a default. It is better to read only what is needed and enforce role/column-level permissions or views, shrinking blast radius in logs/caches.

**Q16.** Why do cache keys need scope?

**Answer:** Caches keyed solely by resource ID can return data to the wrong tenant/role, especially if IDs collide or permissions change. Scope and invalidation must follow the threat model.

**Q17.** Can a vector store expose tenant B even when SQL has RLS?

**Answer:** Yes. Embeddings/chunks and retrieval filters are a separate derived system needing tenant/document ACLs and never deriving context from free-form prompts.

**Q18.** Is a stored `displayName` trusted HTML because it came from the DB?

**Answer:** No. It remains user text; use `textContent` or output encoding matched to the DOM/HTML sink.

**Q19.** Is a stored SQL/NoSQL filter safe because it is stored in the DB?

**Answer:** No. Require a typed grammar/allowlist and query parameterization at execution time; never concatenate raw filter strings into syntax.

**Q20.** Why do workers need their own tenant context?

**Answer:** Workers have no HTTP session automatically; they must authenticate the job source, load trusted scope, and reset context to avoid crossing tenants across jobs/retries.

**Q21.** Does RLS automatically protect database backups?

**Answer:** No. Physical backups/snapshots normally hold multiple tenants; separate encryption, access controls, retention, and restore policies are required.

**Q22.** Does an API returning 403 after processing prove tenant B was not mutated?

**Answer:** No. Actual DB/queue/cache states must be verified since side effects could occur before authorization.

**Q23.** When is database-per-tenant needed instead of shared tables?

**Answer:** When threat models/compliance, credential blast radius, residency, backup/restore, performance isolation, or customer demands require stronger boundaries; this trades off operational and routing costs.

**Q24.** Why test under the runtime DB role instead of migration superuser?

**Answer:** Superuser can bypass RLS and migration roles have broad privileges; testing only under those roles fails to reflect policies enforced on requests.

**Q25.** When a principal is added to or removed from a tenant, what must caches and jobs do?

**Answer:** Per policy, invalidate/recheck access, adjust pending jobs, stop using stale permissions to access data, and audit permission changes.

**Q26.** What risks come with a signed URL issued for tenant A's file?

**Answer:** The URL can be shared/leaked; TTL, object scope, revocation strategy, and issuance-time authorization must be appropriate, avoiding logging full signed URLs.

**Q27.** Why must tenant deletion handle search indices, caches, and exports?

**Answer:** Those stores hold copies/derivatives; deleting DB rows does not guarantee removing all accessible data or artifacts still alive under retention.

**Q28.** What are the most important invariants of stored data isolation?

**Answer:** Scope from trusted context, reads/writes strictly within permissions, no cross-tenant relationships, restricted runtime roles, non-leaking derived stores, fail-closed missing context, and treating stored data as untrusted upon entering every new interpreter.

## Conclusion

**Stored data isolation is a permission boundary spanning the entire data lifecycle, not just a SQL WHERE clause.** Protecting multiple tenants requires coordinating a **tenant-aware data model**, **foreign key/uniqueness invariants**, **parameterized queries**, **object-level authorization**, **database roles and RLS where suitable**, plus controls over connection pools, workers, exports, caches, search/vector indices, backups, and support tools.

Never confuse a stored row with an authorized row; never confuse SQL-parameterized data with valid access rights; and never treat content read back from a database as trusted code. Every query and downstream sink must guarantee two things: **the recipient is authorized for this data**, and **the data remains treated as data, never becoming unintended privileged syntax/commands**. By testing across tenants, principals, roles, sessions, and asynchronous workflows, engineering teams can prove the database layer and derived stores genuinely uphold their promised boundaries.
