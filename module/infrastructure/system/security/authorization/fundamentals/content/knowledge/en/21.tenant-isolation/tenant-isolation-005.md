# Tenant data query: querying data within the exact tenant scope

In a SaaS application sharing a database, tenant A and tenant B each have their own invoices, projects, and users. Lan is an accountant for tenant A, is successfully authenticated, and holds the `invoice.read` permission. When Lan calls:

```http
GET /tenants/A/invoices/INV-17
```

the API returns A's invoice properly. However, if Lan alters the URL to `/tenants/B/invoices/INV-18` and the backend merely executes `SELECT * FROM invoices WHERE id = :invoiceId`, Lan could receive B's invoice. The vulnerability persists even if IDs are hard to guess, tokens are valid, or the UI displays only tenant A.

**Tenant data query** is the practice of structuring queries so that **every read, write, search, aggregation, and data processing operation affects only the tenant scope the request is authorized to access**. Tenant isolation is a **security invariant**: no filter, JOIN, cache, job, export, or error branch may accidentally allow another tenant's data into results or be modified.

This lesson belongs to the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, aiming at enforcing authorization via **subject–action–resource–context**, combining RBAC, ABAC, per-object permissions, and server-side tenant controls. The focus here is **query and data flow design**; the SQL/TypeScript examples are for learning and must be adapted for real deployments.

## 1. Why isn't tenant isolation just adding a WHERE clause?

A SaaS typically has multiple tenants sharing infrastructure, yet each tenant is a separate security boundary:

```mermaid
flowchart TD
    U["Lan: user of tenant A"] --> S["API / Policy Enforcement Point"]
    S --> CTX["Verify membership and tenant context"]
    CTX --> DB["Shared database"]
    DB --> A["Tenant A invoices and projects"]
    DB --> B["Tenant B invoices and projects"]
    CTX -. "Restricts all allowed queries" .-> A
    CTX -. "Must not read/write" .-> B
```

A properly protected query must answer several questions:

1. **Who** is calling? Authenticate the user, service, or delegated subject principal.
2. **Which tenant** is selected? Is it raw client input or already verified by the server?
3. **Does the principal have valid membership** in that tenant? What are the current role and status?
4. **Which action** is being performed? `invoice.read` differs from `invoice.approve`, `invoice.export`, or `permission.grant`.
5. **Which tenant does the resource actually belong to** per the database, not per the URL?
6. **Do object-level permissions** allow that action? Same tenant does not imply reading every invoice.
7. **Do queries, JOINs, batches, caches, and responses** preserve scope through the end of the flow?

**Being logged in does not mean being able to query every tenant.** Holding `tenant_admin` in A does not grant rights in B either. Even after a tenant is verified, permissions still need checking by project, owner, status, and business policy.

### Multi-tenant data deployment models

| Model | Storage layout | Typical query risk |
| --- | --- | --- |
| **Shared database, shared schema** | Shared `invoices` table with `tenant_id` column | Forgetting to filter `tenant_id` in a query or JOIN |
| **Shared database, separate schemas** | `tenant_a.invoices`, `tenant_b.invoices` | Picking the wrong schema/`search_path` from client input |
| **Dedicated database per tenant** | Connections routed by tenant | Connecting to the wrong database; unfiltered shared caches/analytics |
| **Hybrid / sharding** | Some tenants shared, others isolated | Sync/index/jobs crossing boundaries or picking wrong shard |
| **Shared external services** | Shared object storage, search index, queue, cache | DB queries are safe yet exports, files, search, or caches leak data |

Having dedicated databases **reduces one class of risks**, yet does not automatically guarantee all flows stay within tenant boundaries. Conversely, shared tables **can be secure** if control layers are properly designed and tested.

## 2. Tenant context must come from a trusted source

A client can send a tenant ID to **request working in that tenant**:

```http
GET /tenants/A/projects/P-10/invoices
X-Tenant-Id: A
```

However, `A` in the URL/header **is not proof of permission**. Someone can change it to `B`.

Safe flow:

1. Server authenticates the user/service and obtains `principal.id` from a verified session/token.
2. Parse the selected tenant ID as a **request parameter**, never blindly trusting it as an authorized tenant.
3. Query the authoritative membership store to confirm the user has an `active` membership in that tenant; verify required roles/actions.
4. Construct a **trusted tenant context** for the request: principal, verified tenant, membership, and needed sub-scopes/roles.
5. Every data query reads the tenant ID from the **trusted context**, never repeating `req.body.tenantId` or an unverified header.
6. On each resource, confirm the real tenant in the database matches the trusted context and specific permission policies still hold.

```text
Untrusted request tenantId: "tenant-A"
          |
          v
authenticated principal: user-lan
          |
          v
membership(user-lan, tenant-A) active?
          |
          +-- NO --> Do not issue trusted tenant context
          |
          +-- YES -> trustedCtx.tenantId = tenant-A
                     (does not automatically grant every action on every resource)
```

### Are JWT claims sufficient?

A token with verified signature, issuer, audience, and expiration may carry tenant or membership claims. However:

- Claims may reflect the **time of token issuance**, not current membership.
- The user may have left the tenant or been downgraded before the token expired.
- A user may belong to multiple tenants; current tenant selection must be clearly determined.
- A token for another service audience or scope cannot automatically serve as access across all tenants.

Choose a **freshness, revocation, and re-verification** strategy aligned with sensitivity; never treat client-sent `tenantId` as trusted simply because the user holds a token.

### Tenant context does not replace object authorization

For example, Lan is an accountant for tenant A but manages only project P-10. Invoice `INV-21` belongs to A/P-20. A query filtering `tenant_id='A'` is a necessary condition, yet if policy allows accountants to read invoices only in assigned projects, Lan must still be Denied for `INV-21`.

This can be separated into layers:

```text
Tenant boundary:      invoice.tenantId == trustedTenantId
Project/object scope: subject is allowed to read invoice.projectId
Action permission:    subject has invoice.read
ABAC:                 status, classification, purpose... satisfied
Result:               PERMIT only if all mandatory conditions hold
```

## 3. Basic queries: always bind tenant on the resource

### The single-ID query mistake

```sql
-- UNSAFE in a multi-tenant table if tenant check is missing.
SELECT id, total_minor, status
FROM invoices
WHERE id = :invoiceId;
```

Even when `id` is a global UUID, an actor knowing an ID belonging to tenant B can read B. A unique ID identifies a record; it **does not prove the caller is allowed to access that record**.

Constrained query:

```sql
-- :trustedTenantId was verified by the server from membership/context.
SELECT id, tenant_id, project_id, total_minor, status, version
FROM invoices
WHERE tenant_id = :trustedTenantId
  AND id = :invoiceId
  AND deleted_at IS NULL;
```

If zero rows are returned, the endpoint may return `404` per policy to avoid disclosing unauthorized invoices. **A matching row is not itself a PERMIT**: continue checking `invoice.read`, project/owner, classification, and other conditions.

### Tenant-scoped primary keys and duplicate IDs

Some products allow `invoice_id` to be unique only **within each tenant**:

```text
(A, INV-17) -> A's invoice
(B, INV-17) -> another invoice of B
```

In that case, querying by `id` alone can even return **multiple records** or modify the wrong one. Data key designs usually prefer `(tenant_id, id)`, or global IDs while still enforcing tenant binding in policies and queries.

Example:

```sql
CREATE TABLE invoices (
  tenant_id UUID NOT NULL,
  id UUID NOT NULL,
  project_id UUID NOT NULL,
  total_minor BIGINT NOT NULL,
  status TEXT NOT NULL,
  version BIGINT NOT NULL,
  deleted_at TIMESTAMPTZ,
  PRIMARY KEY (tenant_id, id)
);
```

This DDL illustrates PostgreSQL; specific ID/currency/status types depend on the application. **Composite keys do not check the caller's membership by themselves**, but help preserve relational data invariants when tenant is part of the key.

## 4. JOINs are where tenant boundaries are easily dropped

An invoice belongs to a project. Assume:

```text
projects(tenant_id, id, name)
invoices(tenant_id, id, project_id, ...)
project_memberships(tenant_id, project_id, user_id, role, active)
```

An under-constrained JOIN:

```sql
-- DANGEROUS if project IDs can overlap across tenants.
SELECT i.id, p.name
FROM invoices i
JOIN projects p ON p.id = i.project_id
WHERE i.tenant_id = :trustedTenantId;
```

Even though the invoice belongs to A, `p.id` could accidentally match B's project if IDs are issued per tenant. The JOIN can mix names/metadata from another tenant.

A JOIN preserving tenant relationships:

```sql
SELECT i.id, i.total_minor, p.name AS project_name
FROM invoices AS i
JOIN projects AS p
  ON p.id = i.project_id
 AND p.tenant_id = i.tenant_id
WHERE i.tenant_id = :trustedTenantId
  AND i.id = :invoiceId
  AND i.deleted_at IS NULL;
```

**Rule of practice:** at every tenant-scoped data edge, ensure the join relationship **preserves the tenant**. A tenant condition on the root table is insufficient if a joined table or subquery is not appropriately constrained.

### JOINing with membership both preserves tenant and restricts project

```sql
SELECT i.id, i.total_minor, i.status
FROM invoices AS i
JOIN project_memberships AS m
  ON m.tenant_id = i.tenant_id
 AND m.project_id = i.project_id
 AND m.user_id = :verifiedActorId
 AND m.active = TRUE
WHERE i.tenant_id = :trustedTenantId
  AND i.id = :invoiceId;
```

This query verifies the actor is a project member for the invoice. **It is not enough to grant `invoice.approve` or `invoice.export`**: role, action, invoice status, SoD, and other conditions must be evaluated.

### Foreign keys should guard cross-tenant relationships

Relational design:

```sql
-- Assume projects has PRIMARY KEY (tenant_id, id).
ALTER TABLE invoices
ADD CONSTRAINT fk_invoice_project_in_tenant
FOREIGN KEY (tenant_id, project_id)
REFERENCES projects (tenant_id, id);
```

This constraint prevents a tenant A invoice from referencing a tenant B project by mistake. If the schema only has a `project_id` foreign key, evaluate the risk of **cross-tenant references** and ID rules. Foreign keys protect relational integrity; they **do not replace request-level authorization**.

### Avoid OR conditions that break the boundary

```sql
-- WRONG: the OR branch can bypass the tenant guard.
SELECT *
FROM invoices
WHERE tenant_id = :trustedTenantId
  AND status = 'submitted'
   OR created_by = :verifiedActorId;
```

Due to operator precedence, rows from another tenant created by the actor can appear. Group the authorization predicates under one shared tenant condition:

```sql
SELECT id, status
FROM invoices
WHERE tenant_id = :trustedTenantId
  AND deleted_at IS NULL
  AND (
    status = 'submitted'
    OR created_by = :verifiedActorId
  );
```

The second query illustrates **placement of the tenant guard**; it does not prove `status OR created_by` matches your business rules. A user who created a record in tenant B must also not read it after losing B membership.

## 5. Nested resources: project, invoice, line item

URLs often contain a chain of IDs:

```http
GET /tenants/A/projects/P-10/invoices/INV-17/lines/L-2
```

The backend must verify **every real relationship**:

```text
line L-2 -> invoice INV-17
invoice INV-17 -> project P-10
project P-10 -> tenant A
actor -> membership and permissions in A/P-10
```

Changing `lineId` in the URL can cause Broken Object Level Authorization (BOLA/IDOR) if the API looks up only the line item's ID and returns it.

Illustrative SQL:

```sql
SELECT l.id, l.description, l.amount_minor
FROM invoice_lines AS l
JOIN invoices AS i
  ON i.id = l.invoice_id
 AND i.tenant_id = l.tenant_id
JOIN projects AS p
  ON p.id = i.project_id
 AND p.tenant_id = i.tenant_id
WHERE l.tenant_id = :trustedTenantId
  AND l.id = :lineId
  AND i.id = :invoiceId
  AND p.id = :projectId
  AND i.deleted_at IS NULL;
```

If the line ID belongs to a different invoice, the query returns no rows. Afterward, still verify `invoice.line.read` on the target resource, tenant, project, and required object/field conditions.

**Never trust parent IDs declared in the URL as real relationships.** The database must verify the links. When creating a line item, tenant and parent invoice must also be derived from the trusted parent rather than letting the client assign them.

## 6. Tenant-scoped list, pagination, filter, and count

A list endpoint:

```http
GET /tenants/A/invoices?status=submitted&pageSize=20
```

If the `invoices` table is shared, never run a system-wide query and filter on the frontend.

```sql
-- Example: actor already has invoice.list permission on active projects.
SELECT i.id, i.project_id, i.status, i.total_minor
FROM invoices AS i
JOIN project_memberships AS m
  ON m.tenant_id = i.tenant_id
 AND m.project_id = i.project_id
 AND m.user_id = :verifiedActorId
 AND m.active = TRUE
WHERE i.tenant_id = :trustedTenantId
  AND i.deleted_at IS NULL
  AND i.status = :validatedStatus
ORDER BY i.id
LIMIT :validatedPageSize;
```

If pagination uses a cursor, the cursor must be **verified or bound** to the tenant scope, filters, and sort order per contract. Do not let a cursor from tenant B act as a key to view A/B data.

### Record counts can also leak data

```sql
-- INSUFFICIENT if the actor can view only certain projects in the tenant.
SELECT COUNT(*) FROM invoices
WHERE tenant_id = :trustedTenantId;
```

This query filters by tenant, yet can reveal the **tenant-wide invoice count** to someone permitted to view only P-10. Apply **the same object-level scope** to `COUNT(*)`, totals, charts, facets, pagination, and autocomplete.

Search indices, data warehouses, BI reports, and caches also need equivalent boundaries. A safe detail-read query does not protect an aggregate report path running under a full-privilege service account.

### Field-level visibility in lists

`invoice.read` on a record does not necessarily include `bankAccount` or `taxId`. When building lists, project only permitted fields. Forbid sorting/filtering on sensitive fields or require separate permissions if they can indirectly disclose values.

## 7. Writing data: UPDATE, DELETE, INSERT, and UPSERT

Tenant isolation must apply to **all data-modifying operations**, not just SELECT.

### UPDATE by tenant and version

```sql
UPDATE invoices
SET status = 'approved',
    approved_by = :verifiedActorId,
    version = version + 1
WHERE tenant_id = :trustedTenantId
  AND id = :invoiceId
  AND project_id = :verifiedProjectId
  AND status = 'submitted'
  AND version = :expectedVersion
  AND deleted_at IS NULL;
```

Check that **the affected row count is exactly 1**; if 0, handle not-found/conflict/deny per contract and **never report approved**. Additionally, verify `invoice.approve` permission, SoD, limits, and policy at commit time as required. An UPDATE with a tenant WHERE clause does not by itself prove the actor has approval permission.

### DELETE must never rely solely on ID

```sql
-- UNSAFE:
DELETE FROM invoices WHERE id = :invoiceId;

-- Must scope tenant and delete policy for the specific resource:
DELETE FROM invoices
WHERE tenant_id = :trustedTenantId
  AND id = :invoiceId
  AND status = 'draft';
```

Real systems may use soft delete and transactions, handling child records, retention, auditing, and preventing unauthorized bulk deletion. Both `DELETE` and `soft-delete` require authorization.

### INSERT: tenant comes from trusted context/parent

```ts
// WRONG: body gets to decide the record's tenant.
await db.invoices.create({ data: request.body });

// RIGHT IN PRINCIPLE: construct server-owned fields.
const invoiceDraft = {
  tenantId: trustedContext.tenantId,
  projectId: verifiedProject.id,
  createdByUserId: trustedContext.principalId,
  totalMinor: validatedTotalMinor,
  status: "draft" as const,
};
```

Verify `invoice.create` permission in the project, quotas, and business rules before inserting. A request setting `tenantId=B` in JSON must not create an invoice in B when the principal has permission only in A.

### UPSERT and unique conflicts

Assume the application adds an `external_ref` column and a `UNIQUE (tenant_id, external_ref)` constraint on `invoices`; this is an additional field and constraint not present in the basic DDL in Section 3. Before implementing, check existing records and handle unique conflicts per business policy.

```sql
-- Illustrative only if external_ref is unique within each tenant.
INSERT INTO invoices (tenant_id, id, external_ref, total_minor,
                      status, version)
VALUES (:trustedTenantId, :newInvoiceId, :validatedRef,
        :validatedTotalMinor, 'draft', 1)
ON CONFLICT (tenant_id, external_ref)
DO UPDATE SET total_minor = EXCLUDED.total_minor;
```

**Warning:** Having tenant in the conflict key is necessary, yet **insufficient**. The `DO UPDATE` branch modifies an existing invoice, so it requires `invoice.update` authorization as well as status and ownership/version checks; never infer update rights from create permission. For complex cases, use a separate flow inspecting conflicting records before performing an upsert.

**Never leave a global unique key without tenant** such that tenant A requests collide with, block, or overwrite tenant B data, unless it is genuinely a platform-wide invariant with clear justification.

## 8. TypeScript: constructing trusted tenant context on the server

This section uses **framework- and ORM-independent TypeScript pseudocode**. The goal is to illustrate the boundary **client input → verified membership → scoped query → action/resource authorization**.

Assume a user may belong to multiple tenants. The URL carries the selected tenant, yet the server **issues trusted context only** if the user has an `active` membership in that tenant.

### 8.1. Data types

```ts
type InvoiceAction =
  | "invoice.read"
  | "invoice.list"
  | "invoice.approve"
  | "invoice.export";

type Role = "viewer" | "accountant" | "approver";

type Membership = {
  userId: string;
  tenantId: string;
  active: boolean;
  role: Role;
  projectIds: readonly string[];
};

type TrustedTenantContext = {
  principalId: string;
  tenantId: string;
  membership: Membership;
};

type Invoice = {
  id: string;
  tenantId: string;
  projectId: string;
  totalMinor: number;
  status: "draft" | "submitted" | "approved";
  createdByUserId: string;
  version: number;
};

type Decision =
  | { effect: "ALLOW"; reason: "POLICY_MATCHED" }
  | { effect: "DENY"; reason: string };

const ROLE_ACTIONS: Record<Role, ReadonlySet<InvoiceAction>> = {
  viewer: new Set(["invoice.read", "invoice.list"]),
  accountant: new Set([
    "invoice.read", "invoice.list", "invoice.export",
  ]),
  approver: new Set([
    "invoice.read", "invoice.list", "invoice.approve",
  ]),
};

function deny(reason: string): Decision {
  return { effect: "DENY", reason };
}
```

`TrustedTenantContext` represents a **guarantee that values were verified by the server**, not a type to cast freely from JSON. Validate real data at the network boundary and let only a trusted function construct this context.

### 8.2. Verifying the selected tenant

```ts
async function resolveTenantContext(input: {
  principalId: string;
  requestedTenantId: string; // Untrusted selector from URL.
}): Promise<TrustedTenantContext | null> {
  const requestedTenantId = parseTenantId(input.requestedTenantId);
  if (!requestedTenantId) return null;

  // Read authoritative membership store; never trust req.body.role.
  const member = await membershipRepository.findActive({
    userId: input.principalId,
    tenantId: requestedTenantId,
  });
  if (!member || !member.active ||
      member.userId !== input.principalId ||
      member.tenantId !== requestedTenantId) {
    return null;
  }

  return {
    principalId: input.principalId,
    tenantId: member.tenantId,
    membership: member,
  };
}
```

If the membership database fails, never write `catch { return {tenantId: requestedTenantId} }`. That is **fail-open**. Exceptions must be treated as operational errors and never create permissions.

### 8.3. Authorization by tenant and specific invoice

```ts
function authorizeInvoice(
  context: TrustedTenantContext,
  action: InvoiceAction,
  invoice: Invoice | null,
): Decision {
  const { membership, tenantId, principalId } = context;

  if (!membership.active ||
      membership.userId !== principalId ||
      membership.tenantId !== tenantId) {
    return deny("MEMBERSHIP_INVALID");
  }

  if (ROLE_ACTIONS[membership.role]?.has(action) !== true) {
    return deny("ACTION_NOT_GRANTED");
  }

  // invoice.list has no single invoice ID;
  // project conditions are applied directly in the list query.
  if (action === "invoice.list") {
    return { effect: "ALLOW", reason: "POLICY_MATCHED" };
  }

  if (!invoice || invoice.tenantId !== tenantId) {
    return deny("INVOICE_TENANT_MISMATCH");
  }
  if (!membership.projectIds.includes(invoice.projectId)) {
    return deny("PROJECT_SCOPE_DENIED");
  }

  if (action === "invoice.approve") {
    if (invoice.status !== "submitted") {
      return deny("INVOICE_NOT_SUBMITTED");
    }
    if (invoice.createdByUserId === principalId) {
      return deny("SELF_APPROVAL_FORBIDDEN");
    }
  }

  // Export may require additional purpose/MFA/field-level checks
  // in real policy; do not assume they are handled here.
  return { effect: "ALLOW", reason: "POLICY_MATCHED" };
}
```

This is a short policy illustrating tenant/project/action checks. For exports, additional conditions for `invoice.export` must be checked before execution; never treat the illustrative output as a complete production engine.

### 8.4. Safe PEP for reading a single invoice

```ts
async function readInvoiceEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  try {
    const ctx = await resolveTenantContext({
      principalId: principal.id,
      requestedTenantId: request.params.tenantId,
    });
    if (!ctx) return forbidden();

    // Query must restrict tenant from the VERIFIED ctx.
    const invoice = await invoiceRepository.findOneScoped({
      tenantId: ctx.tenantId,
      invoiceId: request.params.invoiceId,
    });
    if (!invoice) return notFound();

    const decision = authorizeInvoice(ctx, "invoice.read", invoice);
    if (decision.effect !== "ALLOW") return forbidden();

    // DTO includes only fields permitted by read/field-level policy.
    const response = await buildAuthorizedInvoiceView(ctx, invoice);
    await writeMandatoryInvoiceReadAudit({
      actorId: principal.id,
      tenantId: ctx.tenantId,
      invoiceId: invoice.id,
      action: "invoice.read",
    });
    return ok(response);
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable(); // Errors never turn into PERMIT.
  }
}
```

The `findOneScoped` contract must be **verified by integration tests**, not trusted by function name. A buggy implementation like `findById(invoiceId)` ignoring tenant could feed an out-of-scope row to the policy before sending a response. Even if the PDP later Denies, loading the wrong data still introduces log/side-effect risks. Prefer scoped queries right at the data-access layer.

### 8.5. List query without loading all and filtering on the client

```ts
async function listInvoicesEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  try {
    const ctx = await resolveTenantContext({
      principalId: principal.id,
      requestedTenantId: request.params.tenantId,
    });
    if (!ctx) return forbidden();

    const decision = authorizeInvoice(ctx, "invoice.list", null);
    if (decision.effect !== "ALLOW") return forbidden();

    const pageSize = parseBoundedPageSize(request.query.pageSize);
    if (pageSize === null) return badRequest();

    // Repository must filter tenant AND project before LIMIT/count.
    const data = await invoiceRepository.listScoped({
      tenantId: ctx.tenantId,
      projectIds: ctx.membership.projectIds,
      limit: pageSize,
    });

    // Select only fields the actor is permitted to read/view.
    return ok(await buildAuthorizedInvoiceList(ctx, data));
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable();
  }
}
```

This is **pseudocode**: helpers for authentication, membership, repository, DTOs, and auditing must be implemented. Production lists also require checking filters, cursors, sorts, caching, and field-specific policies. `invoice.list` does not grant viewing all invoices if project scope covers only part of the tenant.

## 9. Transactional updates: never rely unconditionally on stale Permits

An approve request may be Permitted at T1, yet the invoice changes status or membership is revoked before T2 when writing.

```text
T1: User has approver role in tenant A/P-10.
T2: Admin revokes role or invoice moves to approved.
T3: Handler executes unconditional UPDATE based on T1's decision.
```

This is a **time-of-check to time-of-use (TOCTOU)** risk. For write actions, state and permissions must hold under the application's consistency guarantees:

- Load the invoice **in the right tenant** inside the transaction.
- Verify the actor's role/project/action using consistent authorization data.
- Verify the invoice is `submitted`, the actor is not self-approving, and approval limits hold.
- Use `UPDATE ... WHERE tenant_id = ... AND version = ... AND status = ...`, verifying affected row count.
- When row count is 0, handle conflict/deny and do not log a success audit.
- If membership/role relations can change concurrently, apply locking, versions, or re-checks appropriately rather than relying solely on the invoice version.
- Write mandatory audit/outbox records in the same transaction so rollbacks never produce false proof of success.

```ts
// Pseudocode: real transactions and locking depend on DB/ORM.
async function approveInvoiceEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  try {
    return await db.transaction(async (tx) => {
      const ctx = await resolveTenantContextForUpdate(tx, {
        principalId: principal.id,
        requestedTenantId: request.params.tenantId,
      });
      if (!ctx) return forbidden();

      const invoice = await tx.invoices.findScopedForUpdate({
        tenantId: ctx.tenantId,
        invoiceId: request.params.invoiceId,
      });
      if (!invoice) return notFound();

      const decision = authorizeInvoice(ctx, "invoice.approve", invoice);
      if (decision.effect !== "ALLOW") return forbidden();

      // Beyond the sample policy, production checks approval limits,
      // full SoD, and per-tenant obligations.
      const changed = await tx.invoices.approveConditionally({
        tenantId: ctx.tenantId,
        id: invoice.id,
        projectId: invoice.projectId,
        expectedStatus: "submitted",
        expectedVersion: invoice.version,
        approvedBy: principal.id,
      });
      if (changed !== 1) throw new Error("INVOICE_STATE_CONFLICT");

      await tx.audit.insert({
        actorId: principal.id,
        tenantId: ctx.tenantId,
        invoiceId: invoice.id,
        action: "invoice.approve",
        result: "SUCCESS",
      });
      await tx.outbox.insert({
        type: "invoice.approved",
        tenantId: ctx.tenantId,
        invoiceId: invoice.id,
      });

      return ok({ invoiceId: invoice.id });
    });
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable();
  }
}
```

**Limitation:** helpers like `resolveTenantContextForUpdate`, `findScopedForUpdate`, and `approveConditionally` must be implemented so tenant context and membership are verified **within the same transaction** as the update or under a defined consistency strategy. The database service account also needs least privilege. Never assume an ORM's default transaction suffices for concurrent revocations.

A system may choose to return `409 Conflict` when version/state no longer match instead of `503` as in this simple pseudocode; the vital outcome is **never committing an unauthorized operation**.

## 10. Row-Level Security (RLS) is a supplemental layer, not a PEP replacement

Some databases like PostgreSQL support **Row-Level Security** to apply data filters at the table level. With multiple tenants sharing a schema, RLS helps stop an application query that forgot `WHERE tenant_id = ...` from returning out-of-tenant data.

Illustrative SQL description:

```sql
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoices FORCE ROW LEVEL SECURITY;

-- DB role used by the app must lack BYPASSRLS,
-- not be superuser, and be designed properly with FORCE RLS.
CREATE POLICY invoice_tenant_scope ON invoices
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
```

`USING` restricts rows visible/modifiable/deletable under the policy; `WITH CHECK` governs new or updated rows. If `app.tenant_id` is absent, comparing with `NULL` Permits zero rows under SQL three-valued logic. Thoroughly test behavior across all command types, other policies, and your specific DB version.

**Extremely important:** `current_setting('app.tenant_id')` **is not an authentication source**. If the app lets clients inject arbitrary tenant IDs into the DB session variable without checking membership, RLS merely enforces a **forged** tenant context.

### Connection pools and session variables

The typical execution flow is:

1. Authenticate principal.
2. Verify tenant context.
3. Open transaction.
4. Bind tenant on the connection **only for that transaction**.
5. Execute queries and commit/rollback.

PostgreSQL example:

```sql
BEGIN;

-- Execute only after tenant context has been verified.
SELECT set_config('app.tenant_id', :trustedTenantId, true);

SELECT id, total_minor
FROM invoices
WHERE id = :invoiceId;

COMMIT;
```

The `true` parameter in `set_config` requests transaction-local scope. In a pool, **every query relying on RLS must run on the exact connection/transaction where context was set**; never set the variable on one connection and query via another.

Avoid:

- Using session-level `SET` and returning the connection to the pool without resetting, causing tenant B requests to inherit tenant A's context.
- Granting the app role `BYPASSRLS` or running as superuser, bypassing policies.
- Using the table owner without understanding RLS exceptions; `FORCE ROW LEVEL SECURITY` affects table owners, yet cannot constrain superusers/`BYPASSRLS`.
- Assuming tenant-only RLS handles RBAC, project membership, field-level authorization, or `invoice.approve`.
- Enabling policy on `invoices` while forgetting auxiliary tables, materialized views, search indices, export jobs, or privileged functions.

If the application needs multi-tenant admin workers, design controlled and audited **service privileges**; never let all APIs share a database account that bypasses all RLS for convenience.

## 11. ORMs and repositories must enforce a scoped query contract

ORMs make SQL convenient, yet **do not automatically add tenant guards to every query**.

Hypothetical example:

```ts
// Insufficient:
const invoice = await db.invoice.findUnique({
  where: { id: request.params.invoiceId },
});

// With tenant guard:
const invoice = await db.invoice.findFirst({
  where: {
    id: request.params.invoiceId,
    tenantId: trustedContext.tenantId,
  },
});
```

Methods are **ORM-style illustrative code**; exact syntax depends on schema/indexes and library. If the DB has a unique constraint on `(tenantId, id)`, composite keys can make queries cleaner.

### ORM pitfalls to check

| Operation type | Issue | Required safeguard |
| --- | --- | --- |
| `findUnique({id})` | Omits tenant | Tenant predicate or composite key |
| `include: { project: true }` | Relation/project lacks tenant binding | Relational constraints and scope-checking queries |
| `update({id})` | May write out-of-tenant rows | Conditional update by tenant/action/state/version |
| `deleteMany({status})` | May delete across all tenants | Tenant + object scope + action policy |
| `count()` | Leaks system-wide statistics | Same scope as list queries |
| `groupBy()` | Leaks unauthorized aggregates or groups | Tenant, object/field-level, and aggregate policies |
| Raw SQL | Ad-hoc query forgets filter | Parameterized, controlled via PR/review/tests |
| Batch/N+1 loader | Mixes tenant data via cache | Scoped keys and per-resource authz |
| Background migration | Runs with high privileges outside API flow | Limit tasks, audit, validate target tenants |

A `tenantRepository(ctx)` wrapper can enforce passing a mandatory tenant into operations, yet if a service can still call `db.invoice.findMany()` directly, the wrapper is not an enforced boundary. Combine code reviews, static checks, database policies, and integration tests.

## 12. Search, caching, analytics, files, and background jobs

Tenant data queries do not live solely inside relational databases.

### Search engine / index

A keyword search query can return results from multiple tenants if the index is shared. Queries must apply a **verified tenant filter**, then filter further by project/owner/classification permissions on matching documents.

Snippets, highlights, facets, and match counts can also disclose information. Filtering only after fetching the top 20 from the whole index skews pagination/ranking and leaks unauthorized metadata.

### Cache

Example unsafe key:

```text
invoice:INV-17
```

If `INV-17` is unique only per tenant, cache can serve A's invoice to B. Even with globally unique IDs, caching a high-privilege DTO can expose data beyond field permissions.

Cache keys and strategies must include **tenant, resource, action, and attributes affecting the dataset**. Alternatively, cache raw data only in a trusted server zone and **always check authorization and field projection** before returning. Never expose tenant-mixed shared caches directly on unguarded API paths.

### Background jobs and service accounts

An `exportInvoices` job may run minutes after the user's request:

```json
{
  "jobId": "job-501",
  "tenantId": "tenant-A",
  "requestedBy": "user-lan",
  "action": "invoice.export",
  "projectIds": ["P-10"]
}
```

Queue payloads are data **requiring verification**, not self-authorizing. Workers must:

- Authenticate the job source and bind to the right tenant/actor/delegation.
- Verify export permissions remain valid at the policy-required point.
- Never use a full-privilege service account to bypass tenant boundaries.
- Apply tenant guards to **every query**, including batch chunks.
- Filter each invoice and field, fulfilling audit/watermark obligations before emitting files.
- Protect download URLs, object storage keys, retention, and file deletion.
- Record direct actor (service) and delegated subject where traceability is needed.

### Analytics and derived data

A dashboard showing daily `SUM(total_minor)` might be aggregated by a system-wide pipeline. If an endpoint forgets a tenant filter when reading the aggregate table, user A can view B's revenue even though the raw `invoices` API is safe.

Preserve **tenant dimension and provenance** across ETL, materialized views, event streams, and dashboards, or design cross-tenant aggregates with explicit disclosure policies. Never assume aggregated data is inherently non-sensitive.

### Object storage and signed URLs

A key like `reports/INV-17.pdf` does not inherently contain a tenant. The URL-issuing API must verify tenant, resource, download action, and export status; storage paths/metadata must avoid collisions. Issued download links can stay valid after permissions are revoked; align TTL and revocation strategies with risk.

## 13. Cross-tenant sharing and special administrative privileges

Some products need document sharing or collaboration between tenants A and B. That **does not mean dropping tenant guards**.

A legitimate exception must be modeled explicitly:

```text
tenant A owns document D-17
user in tenant B has an approved cross-tenant grant
grant applies to: document.read on D-17
grant expires at: predefined time
other actions: DENY
audit: origin tenant A + recipient tenant B
```

The PEP must verify both the resource's **owner tenant** and the **specific cross-tenant grant**, never tacking `OR user.isAdmin` or `OR shared=true` onto the end of a query where it bypasses other checks. Cross-tenant sharing may require consent, data policies, expirations, and separate export limits.

### Support admins and break-glass

An operations staff member troubleshooting an issue for tenant B must not log in with an account permanently allowed to read all tenants. When support access is needed, use **dedicated support actions/roles**, approval, time bounds, explicit target tenant, stated reason, and auditing. Once support ends, permissions must expire per policy.

**Break-glass** also requires conditions and auditing; never turn membership/PDP errors into "allow because this is an admin."

## 14. Error codes, metadata leaks, and auditing

An API may choose:

- `401` if not validly authenticated.
- `403` if the user lacks permission in the tenant/action.
- `404` if the resource does not exist or to avoid disclosing unauthorized resources.
- `409` when state/version no longer matches.
- `503` or another operational error if the membership store, policy engine, or DB is unavailable.

Avoid letting differences in status codes, response times, or error messages act as an **oracle** confirming tenant B's invoice exists. Client messages can stay neutral; internal audits store exact reasons where possible and permitted by policy.

An audit event:

```json
{
  "eventType": "AUTHORIZATION_DECIDED",
  "actorId": "user-lan",
  "selectedTenantId": "tenant-B",
  "action": "invoice.read",
  "resourceType": "invoice",
  "resourceId": "INV-18",
  "decision": "DENY",
  "reasonCode": "TENANT_MEMBERSHIP_NOT_GRANTED",
  "policyVersion": "tenant-isolation-v4",
  "correlationId": "req-1904"
}
```

**Selected tenant** is the requested value, not automatically a verified tenant. If tenant membership is invalid, do not log it as `verifiedTenantId`. Similarly, log the real resource tenant only once loaded from a trusted source, and restrict who can view audit details.

Never log tokens, cookies, passwords, invoice contents, account numbers, or raw queries containing confidential data. Audit logs themselves require tenant/object access control and integrity protection.

### What should be logged on out-of-scope queries?

Monitor:

- Actors probing multiple tenant IDs outside their memberships.
- Requests with tenant A in URL yet resource ID belonging to B.
- JOINs or repositories returning rows whose `tenantId` differs from trusted context (critical event).
- Search/cache/export/workers returning data from the wrong tenant source.
- Queries missing tenant predicates caught in tests, reviews, or monitoring.
- RLS bypasses, service role abuse, or improper connection pool context reuse.

Distinguish **policy-driven Deny** from **technical errors preventing evaluation**; neither executes the action, yet their operational and audit meanings differ.

## 15. Matrix-based testing for tenant data queries

A solid test suite must include at least **two tenants**, multiple projects, and intentionally colliding IDs to catch JOINs or caches missing tenant guards.

Fixture:

```text
Tenant A:
  Lan = accountant, active membership, project P-10
  Mai = approver, active membership, project P-10
  INV-17 -> P-10, submitted, createdBy Lan
  INV-21 -> P-20, submitted, createdBy someone else

Tenant B:
  Binh = accountant, active membership, project P-10 (colliding ID with A)
  INV-17 -> P-10, draft (colliding ID with A if composite key)
  INV-18 -> P-30, submitted

Tenant C:
  Dung = former member, inactive membership
  INV-31 -> P-40
```

| Case | Operation | Expected |
| --- | --- | --- |
| 1 | Lan reads INV-17/A via scoped GET | ALLOW if `invoice.read` holds in scope |
| 2 | Lan alters URL to tenant B / INV-18 | DENY/404; no data leaked |
| 3 | Lan sends body `tenantId=B` on tenant A API | B must not be used as trusted tenant |
| 4 | Lan reads INV-21/A belonging to P-20 outside membership | DENY despite same tenant |
| 5 | Binh reads INV-17/B when A also has INV-17 | Receives only B's invoice |
| 6 | Query JOINs project P-10 when A/B share ID | Does not mix projects of the two tenants |
| 7 | User loses A membership while old JWT still claims A | Cannot use stale rights beyond revocation contract |
| 8 | User selects tenant without membership | No trusted tenant context granted |
| 9 | Two tabs open for A and B | Each request uses its own trusted context; no cross-tab bleed |
| 10 | List invoices A for Lan | Returns only Lan's projects in A |
| 11 | `COUNT(*)` invoices A for Lan | Counts only scope granted by policy |
| 12 | Query uses `OR created_by` without parentheses | Test catches out-of-tenant rows |
| 13 | Nested invoice line L belongs to another invoice | Returns no data when parent chain mismatches |
| 14 | Tenant B user updates INV-17/A | Does not modify A's row |
| 15 | Approver Mai self-approves invoice she created | DENY per SoD (separate test) |
| 16 | UPDATE status with stale version | Does not commit; proper conflict |
| 17 | DELETE by B's ID from tenant A API | Does not delete B's invoice |
| 18 | INSERT with `tenantId=B` while principal only has A | Creates only in permitted tenant or rejects |
| 19 | UPSERT conflict key outside tenant | Does not modify another tenant's row |
| 20 | UPSERT conflict same tenant yet lacks update permission | Does not auto-update merely due to create permission |
| 21 | Membership database timeout | Does not default to Permit |
| 22 | PDP returns `NOT_APPLICABLE`/`INDETERMINATE` | Does not execute |
| 23 | RLS missing `app.tenant_id` | Returns no rows per defined policy |
| 24 | Pool reuses connection after A request for B | Does not leak A's context into B |
| 25 | App DB role unintentionally has bypass RLS | Test/config catches and removes it |
| 26 | Shared search index for A/B | Returns only authorized results, counts, and snippets |
| 27 | Cache uses same invoice ID in A/B | Does not mix payloads of the two tenants |
| 28 | Export job has forged tenant B payload | Worker re-verifies scope/delegation |
| 29 | Job initiated in A yet membership revoked before run | Does not execute against current policy |
| 30 | Signed URL for invoice B requested by actor A | Does not issue URL |
| 31 | GraphQL resolvers for invoice and line items | Tenant/object scope at every level |
| 32 | Raw SQL query in an admin route | Does not omit tenant guard unless explicit admin policy applies |
| 33 | Audit insert fails during approve | Does not commit if audit is a mandatory obligation |
| 34 | Bulk export includes valid A invoice and unauthorized B | Does not export B; clear partial/all-or-nothing contract |
| 35 | Soft-deleted invoice, query missing `deleted_at` | Does not return deleted data violating policy |
| 36 | Resource transfers project/tenant between check and commit | Does not use stale scope violating consistency requirements |
| 37 | Error response contains B's invoice name | Does not disclose unauthorized metadata |
| 38 | Tenants A and B share project/invoice IDs in fixture | Query still selects right composite key |
| 39 | Support admin lacking grant handles tenant B | Does not bypass tenant isolation |
| 40 | RLS policy is right yet data warehouse dashboard lacks tenant filter | Integration test catches derived data leak |

### Integration test pseudocode

```ts
test("cannot read tenant B invoice with tenant A token", async () => {
  const response = await api.get("/tenants/B/invoices/INV-18")
    .asUser("lan-tenant-A");

  expect(response.status).not.toBe(200);
  expect(response.body).not.toContain("B-secret");
});

test("JOIN does not mix projects with identical IDs across two tenants", async () => {
  const response = await api.get("/tenants/A/invoices/INV-17")
    .asUser("lan-tenant-A");

  expect(response.status).toBe(200);
  expect(response.body.projectName).toBe("A Project P-10");
  expect(response.body.projectName).not.toBe("B Project P-10");
});

test("cannot modify invoice B when UPDATE is sent from tenant A", async () => {
  const before = await invoices.snapshot("B", "INV-17");
  const response = await api.patch("/tenants/A/invoices/INV-17")
    .asUser("lan-tenant-A")
    .withBody({ id: "INV-17", tenantId: "B", status: "approved" });

  // Request may be rejected for input/status/action;
  // what matters is invoice B remains unmodified.
  expect(await invoices.snapshot("B", "INV-17")).toEqual(before);
  expect(response.body).not.toContain("B-secret");
});

test("tenant B request does not inherit tenant A RLS context", async () => {
  await api.get("/tenants/A/invoices/INV-17").asUser("lan-tenant-A");
  const response = await api.get("/tenants/B/invoices/INV-17")
    .asUser("binh-tenant-B");

  expect(response.status).toBe(200);
  expect(response.body.tenantId).toBe("B");
});
```

This is pseudocode; helpers/fixtures must be adapted to your framework. Test cases should verify **responses, database, caches, search, outbox, export files, and audits**, not only HTTP status. For Denied actions, confirm no side effects ran before policy checks.

## 16. Case study

A B2B order management platform shares tables:

```text
tenants(id)
projects(tenant_id, id)
orders(tenant_id, id, project_id, owner_user_id, status)
order_lines(tenant_id, id, order_id, amount_minor)
project_memberships(tenant_id, project_id, user_id, role, active)
```

Rules:

- Members view only orders belonging to projects they participate in within the active tenant.
- `order.update` requires the `editor` role and order status `draft`.
- `order.approve` requires the `approver` role, order status `submitted`, and no self-approval.
- `order.export` is a separate action permitting only authorized order/field sets and audited.
- No route, GraphQL, job, or cache may expose data across tenants.
- When membership/policy data is missing, the system must not execute.

Data:

| Person/resource | Scope |
| --- | --- |
| An | Editor tenant A, project P-1 |
| Binh | Approver tenant A, project P-1 |
| Chi | Viewer tenant B, project P-1 |
| O-10 | Order tenant A/P-1, draft, owner An |
| O-20 | Order tenant A/P-2, submitted |
| O-30 | Order tenant B/P-1, submitted |
| L-10 | Line of O-10/A |
| L-30 | Line of O-30/B |

**Determine the outcome:**

| Request | Expected |
| --- | --- |
| An reads O-10/A | **ALLOW** if all remaining conditions hold |
| An reads O-20/A despite not belonging to P-2 | **DENY** |
| An uses tenant A URL with line ID L-30/B | **Must not return L-30** |
| An updates O-10/A while draft | **ALLOW** if update action is valid |
| An uses update to change order to approved herself | **DENY**, approve is a separate action |
| Binh approves O-10 while still draft | **DENY**, wrong status |
| Binh approves a submitted order he created | **DENY** due to SoD |
| Chi uses role B to read tenant A's O-10 | **DENY**, cross-tenant |
| Query JOINs lines by `order_id` alone, omitting `tenant_id` | **Risk of mixing data**, must fix JOIN |
| API counts all A orders for An | Must not count projects outside permission |
| Worker exports O-10/A along with L-30/B | **Must not export tenant B lines** |
| Client sends `tenantId=B` to create a new order in B | Must not create outside authorized scope |
| Membership service fails during approval | **Do not approve**, handle fail closed |
| Cache shares key `order:O-10` across A/B | Risk of leak; must bind tenant/permission |

### SQL practice exercise

Write a query returning **lines of a specific order** given inputs:

```text
:trustedTenantId, :verifiedActorId, :orderId
```

Conditions: order belongs to that tenant, actor has active membership in the order's project, line actually belongs to the order, order is not deleted. One solution:

```sql
SELECT l.id, l.amount_minor, l.order_id
FROM order_lines AS l
JOIN orders AS o
  ON o.id = l.order_id
 AND o.tenant_id = l.tenant_id
JOIN project_memberships AS m
  ON m.tenant_id = o.tenant_id
 AND m.project_id = o.project_id
 AND m.user_id = :verifiedActorId
 AND m.active = TRUE
WHERE o.tenant_id = :trustedTenantId
  AND o.id = :orderId
  AND o.deleted_at IS NULL;
```

Assume the `orders` table has `deleted_at`; if the actual schema differs, use the corresponding soft-delete column/status. This is **only the step constraining tenant, project, and line–order relationship**. If roles/ACLs/ABAC restrict the `order.line.read` action, add or enforce that decision before returning data. Never treat a SQL query as the entirety of authorization.

## Key takeaway

**Tenant data queries** must uphold tenant boundaries from principal/membership verification and creation of the **trusted tenant context**, all the way through SQL/ORM queries, JOINs, list/count, UPDATE/DELETE/UPSERT, job creation, exports, caching, and responses. The `tenant_id` condition must come from server-verified context and bind to **every table, relationship edge, and actual resource set**, not merely tenant values supplied by URL/body/header. Tenant isolation is a **necessary condition**; it does not replace RBAC, ABAC, and object-level permissions. Composite keys, foreign keys, RLS, scoped repositories, transactions/versioning, and auditing can be added to reduce bugs, yet each layer must be configured and tested properly. When permission data is missing or cannot be evaluated, **deny by default / fail closed**; no error or unscoped query may ever become a Permit.
