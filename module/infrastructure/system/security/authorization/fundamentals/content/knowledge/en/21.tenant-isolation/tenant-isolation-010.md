# Tenant isolation audit: Auditing data and permission isolation between tenants

## 1. What is a tenant isolation audit?

**Tenant isolation** is the set of barriers ensuring that a customer/organization (*tenant*) in a multi-tenant system cannot accidentally or intentionally read, modify, delete, export, or administer data and resources belonging solely to another tenant. A **tenant isolation audit** is an evidence-backed evaluation verifying whether those barriers are properly designed, implemented, and operated.

For example, an invoicing SaaS has tenants `T1` and `T2`. Lan is `finance_approver@T1`. Although Lan holds `invoice:approve` in T1, that permission **does not apply** to invoice `INV-200` belonging to T2. An audit asks not only whether the API blocks `GET /invoices/INV-200`, but also checks:

- Can T2 invoices be accessed via exports, search, GraphQL, file attachments, or background jobs?
- Does an ID-based update bind the **real object's tenant** at write time?
- Could caches, search indices, data warehouses, logs, backups, or signed URLs hold T2 data and return it to a T1 actor?
- Do service accounts, support tools, and administrative operations have dedicated scoping policies and audits?
- When PIP/PDP fails, does the system **fail closed**, or skip tenant checks and proceed?

**Auditing does not mean merely turning on audit logging.** Logs are one source of evidence. A complete tenant isolation audit also includes data-flow inventory, policy review, code/configuration inspection, controlled negative testing in authorized environments, outcome verification, and remediation tracking.

This lesson belongs to the **Tenant isolation** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It connects the **subject – action – resource – context** model, RBAC/ABAC, object- and tenant-level permissions, server-side enforcement, policy management, auditing, and access vulnerability testing.

### Learning objectives

After this lesson, learners will be able to:

1. Formulate **tenant isolation invariants** as verifiable conditions rather than merely stating "has `tenantId`."
2. Scope an audit covering the **control plane, data plane, and auxiliary data paths**.
3. Inspect tenant context sources, role bindings, object scope, PEP/PDP/PIP, and fail-closed behavior.
4. Evaluate tenant isolation across queries/transactions, PostgreSQL RLS, caches, search, queues, object storage, and logs.
5. Build a two-tenant control test suite, capture `PERMIT`/`DENY` evidence, and verify **zero unauthorized side effects or data leaks**.
6. Write findings specifying reproduction conditions, impact, owner, remediation, and retest evidence.

## 2. Audit concepts to distinguish

| Concept | Question | Required outcome |
| --- | --- | --- |
| **Authentication** | Who is the real subject? | Valid session/token, clear actor ID |
| **Tenant resolution** | Which tenant is the request actually operating in? | Server-verified tenant; never trust self-declared headers |
| **Tenant membership** | Does the actor have a valid relationship with that tenant? | Properly scoped membership/entitlement |
| **Function-level authorization** | Is the actor allowed to invoke this action in the tenant? | `invoice:approve` permission in the right tenant |
| **Object-level authorization** | Does the actor have permission on the specific invoice? | Invoice belongs to tenant; state/owner/ACL valid |
| **Field-level authorization** | Which fields may the actor receive/modify? | DTO/allowlist exposes no sensitive fields |
| **Tenant isolation enforcement** | Are these decisions enforced on every execution path? | PEP blocks out-of-scope access |
| **Audit logging** | What happened? | Traceable events without unnecessary confidential data |
| **Tenant isolation audit** | Are the controls trustworthy system-wide? | Evidence, findings, retests, and residual risk assessment |

A system might enforce RLS in the database yet still leak data via caches or object storage. Conversely, an API may have tenant middleware while a background worker using broad service credentials still accesses the wrong tenant. **Isolation is an end-to-end property of data and permission flows, not a property of a single table or middleware.**

## 3. Defining trust boundaries and threat model

Before auditing, list every entity capable of accessing data:

1. **Tenant users:** employees or administrators with T1/T2 memberships.
2. **Service accounts:** APIs, workers, CRM sync, exporters, ETL.
3. **Support/platform staff:** internal operational actors who may access multiple tenants under approved workflows.
4. **Integrated applications:** webhook receivers, OAuth clients, delegated parties.
5. **Authenticated attacker in tenant A:** probes by tampering object IDs, tenant IDs, filters, resource references, and endpoints.
6. **Internal defects:** mapping bugs, tenant-less cache keys, queries missing predicates, wrong-scope queue messages.

Assets requiring protection are not just business payloads. They include **metadata, IDs, group names, user lists, roles/permissions, attachments, audit events, reports, tenant config secrets, signed URLs, encryption keys, and administrative privileges**.

### Assumptions that must be documented

| Assumption | Risk if false | Audit evidence |
| --- | --- | --- |
| Every object has a defined owner tenant | Orphaned objects may be treated as public | Data inventory and constraints |
| Actors hold permissions only in verified tenants | Global roles or stale memberships cross scopes | IAM mapping, policies, and tests |
| Endpoints share one policy across API v1/v2 | Legacy routes omit guards | Route inventory/tests |
| Jobs run with the same verified tenant context | Workers use default context or broad service privileges | Job schema, consumer guards, traces |
| Caches are partitioned by tenant | T2 data served to T1 | Cache keys/config and two-actor tests |
| RLS is always active | DB owners/privileged roles bypass RLS | DB roles, `FORCE RLS`, transactions/tests |
| Signed URLs have right scope/TTL | URLs distribute files uncontrollably | Storage policies and URL tests |

Never conclude "secure" merely because one of these assumptions holds in one service. An audit must verify the **actual end-to-end path** from request to data and output.

## 4. Writing tenant isolation invariants before opening code

Invariants serve as **pass/fail criteria**:

```text
I1 — Tenant identity:
  verifiedTenantId is verified by server from actor/session and membership.

I2 — Tenant-scoped grants:
  Permissions/roles in T1 do not automatically apply in T2.

I3 — Object boundary:
  resource.tenantId == verifiedTenantId
  is a mandatory condition for every single-tenant action.

I4 — No unintended disclosure:
  Never return T2 content, metadata, counts, files, or derived values to T1.

I5 — No unintended mutation:
  Every write/delete/transition must constrain tenant at execution time.

I6 — No missing-context permit:
  Missing or failing tenant context/PIP/policy => no valid final PERMIT.

I7 — Auxiliary paths:
  Search, GraphQL, exports, queues, events, caches, and storage enforce the same boundary.

I8 — Privileged exceptions:
  Cross-tenant support/sharing follows dedicated policies with owner, scope, and audit.
```

For products **not supporting cross-tenant sharing**, `resource.tenantId == verifiedTenantId` is a standard barrier. If the product **does** support cross-tenant sharing, the accurate invariant is: **no cross-tenant access unless an explicitly verified grant/sharing policy covers the exact actor, action, resource, and duration**. Never drop the tenant check simply to accommodate exceptions.

### Invariants must be checked in both responses and system state

An unauthorized request returning HTTP `403` that still modified the DB before returning the error is a **failure**. An API returning `200` with T1 data while writing an audit, cache, or event containing T2 data to the wrong recipient is also a **failure**. Audits should inspect response bytes, DB state, events/queues, and observable logs/side effects.

## 5. Scoping: Control plane and data plane

The **data plane** covers functions processing tenant data: creating/reading/editing/deleting objects, lists, search, downloads, exports, workers, and streaming. The **control plane** covers functions creating or changing permissions: provisioning tenants, inviting users, assigning roles, configuring SSO, sharing data, transferring owners, managing keys, and policies.

| Area | Assets/access paths | Audit questions |
| --- | --- | --- |
| REST API | Read/write/list/bulk | Are tenant predicates and object policies enforced per action? |
| GraphQL/RPC | Resolvers, mutations, operation dispatchers | Do secondary paths skip PEPs? |
| Membership/IAM | Roles, groups, tokens, service accounts | Are entitlements bound to right tenant and duration? |
| Database | Tables, views, RLS, transactions | Can queries/roles bypass tenant? |
| Search/index | Search documents, facets, suggestions | Are tenant filters applied before ranking/counts? |
| Cache/CDN | Query cache, decision cache, response cache | Can responses/`PERMIT`s be reused cross-tenant? |
| Object storage | Files, attachments, backups, signed URLs | Do bucket/key/policies restrict recipients? |
| Queue/jobs | Exports, emails, sync, scheduled tasks | Are tenant/actor/action verified when workers run? |
| Events/webhooks | Publish/subscribe, partner integrations | Do payloads reach only the right tenant and audience? |
| Audit/observability | Logs, traces, metrics | Can tenant IDs/sensitive fields leak to unauthorized parties? |
| Analytics/ETL | Warehouses, dashboards, BI/reports | Do datasets/views enforce equivalent tenant controls? |
| Operations | Support console, impersonation, break-glass | Are approvals, scopes, expirations, and dual audits enforced? |
| Backup/restore | Snapshots, restore jobs, migrations | Could T2 data restore into T1 due to mapping errors? |

If audit scope is limited, explicitly document **which paths were not examined**. Never stamp "full tenant isolation PASS" after testing only a REST detail endpoint.

## 6. Phased audit methodology

```mermaid
flowchart TD
    A["Identify tenant boundaries, owners, and sensitive data"] --> B["Inventory entry points and data flows"]
    B --> C["Write invariants + threat model"]
    C --> D["Review design, code, config, policies"]
    D --> E["Create tenant A/B fixtures and negative tests"]
    E --> F["Verify responses + side effects + logs"]
    F --> G{"Findings?"}
    G -->|Yes| H["Classify risk, owner, and remediation"]
    G -->|No| I["Record pass evidence with scope"]
    H --> J["Fix, regression test, independent verification"]
    J --> I
    I --> K["Archive audit report, limitations, and follow-up"]
```

### Phase A — Preparation

Identify product version, environment, tenant model (shared schema/shared DB, separate schemas, or separate databases), business-allowed cross-tenant sharing, and sensitive data. Involve representatives from security, data-owning engineering, IAM, operations, and QA.

### Phase B — Inventory and data flows

List **entry points and egress paths**: from APIs to databases, caches, indices, files, queues, webhooks, and analytics. Mark where each path holds `actorId`, `verifiedTenantId`, resource tenant, and policy decisions.

### Phase C — Documentation and code review

Cross-check policies/role mappings against enforcement sites; read update queries, middleware, routers, services, and workers. Focus on places using `id` without tenant, taking tenant from clients, running `SELECT *` or shared cache keys, and catching exceptions only to allow through.

### Phase D — Controlled testing

Use at least two test tenants with clearly distinguishable synthetic data, accounts with varying roles, and cases with identical role names in different tenants. Execute tests **in authorized environments** using test IDs, tokens, and data; never scan or access systems outside authorized scope.

### Phase E — Evidence and remediation

Record test cases, expected/actual behavior, commit/config versions, policy versions, request correlation IDs, secret-free logs, post-test DB states, and risk levels. Assign remediation owners and retest each finding. A finding fixed in API v2 while still present in v1 cannot be closed.

## 7. Tenant identity model and tenant context sources

A request can carry these values:

```text
authenticatedSubjectId = u17
selectedTenantId = T1               // Client choice, untrusted.
verifiedActiveTenantId = T1         // Server checked IAM/membership.
resourceTenantId = T1               // Fetched from owning resource source.
roleBinding = invoice_approver@T1  // Verified still valid.
```

**Never treat `X-Tenant-ID: T1`, query `?tenant=T1`, or path `/tenants/T1` as proof of permission.** They let users indicate which tenant they want, yet the server must check session and membership before creating a **verified tenant context**.

### Sources requiring verification

| Attribute | Appropriate source | Audit check |
| --- | --- | --- |
| `subjectId` | Verified session or token | Token issuer/audience/signature/expiry and actor ID |
| `requestedTenantId` | Client-provided URL/header/selector | Must not decide permissions on its own |
| `verifiedTenantId` | Server membership/IAM and tenant resolver | ID belongs to tenants actor is permitted to use |
| `role/permission` | Per-tenant role bindings/entitlements | Never accept arbitrary body/JWT roles if no longer valid |
| `resource.tenantId` | Trusted DB/resource service | Never trust client-declared object `tenantId` |
| `policyVersion` | Published policy | Never use draft policies or broad fallbacks |
| `mfa`, state, ACL | Session/IdP/PIP/resource store | Never replace missing facts with permissive assumptions |

### Hard audit questions to ask

- If a user belongs to **both T1 and T2**, do decisions always use the right selected and verified tenant?
- If a user switches tenants between two requests, do caches/sessions retain old permissions outside policy?
- If JWTs carry tenant/role claims, how are revocation timing and entitlement freshness designed?
- Do service-to-service calls pass trusted actor/tenant via signed context, mTLS identity, or equivalent, and prevent spoofing?
- Is the `platform_admin` role scoped differently from tenant admins, separated, and audited?

**Tenant ID is a request/permission attribute, not a display name.** Never group tenants by domain/display email or matching group names.

## 8. Combining RBAC, ABAC, and object-level permissions

Tenant isolation is a **mandatory barrier** in many policies, yet function/object rights are still needed:

```text
can(actor, action, invoice, context) =
  authenticated(actor)
  AND activeMembership(actor, verifiedTenant)
  AND invoice.tenantId == verifiedTenant
  AND hasPermission(actor, action, scope=verifiedTenant)
  AND objectPolicy(actor, action, invoice)
  AND contextPolicy(context, invoice)
  AND noApplicableDeny
```

For example, `finance_approver@T1` cannot approve every T1 invoice: an invoice already `paid`, created by the actor themselves, or exceeding limits may be blocked by separate rules. Conversely, a T2 invoice must be blocked **even if its status and action look valid**.

### Sample decision matrix

| Subject/action | Tenant role | Object tenant | State/context | Outcome |
| --- | --- | --- | --- | --- |
| Lan reads `INV-101` | `viewer@T1` | T1 | Internal, published | `PERMIT` if object policy satisfied |
| Lan reads `INV-200` | `viewer@T1` | T2 | Internal, published | `DENY` |
| Lan approves `INV-101` | `viewer@T1` | T1 | Pending | `DENY`: lacks function permission |
| Mai approves `INV-101` | `approver@T1` | T1 | Pending, different creator, MFA | `PERMIT` if other barriers satisfied |
| Mai approves `INV-200` | `approver@T1` | T2 | Pending | `DENY`: wrong tenant |
| T1 user reads T2 invoice file | Valid role in T1 | File belongs to T2 | Wrong-scope signed URL | Do not serve file |
| Actor triggers job lacking tenant context | Insufficient facts | Unknown | PIP/queue error | Do not execute; evaluation error |

An audit must test **both valid positive paths** to avoid misinterpreting a broken endpoint as secure, and **negative cross-tenant paths** to catch genuine BOLA/IDOR.

## 9. PEP–PDP–PIP–PAP: auditing from decision to enforcement

```mermaid
sequenceDiagram
    actor User as T1 User
    participant PEP as API / PEP
    participant PIP as IAM + Resource PIP
    participant PDP as PDP / Policy
    participant DB as Data Store
    User->>PEP: GET /invoices/INV-200
    PEP->>PEP: Authenticate session, select action invoice:read
    PEP->>PIP: Verify membership and tenant context
    PIP-->>PEP: verifiedTenant=T1, viewer@T1
    PEP->>DB: Load invoice within T1 scope
    DB-->>PEP: No valid resource in T1
    PEP-->>User: Do not disclose T2 invoice
    Note over PEP,PDP: When valid resource exists, PDP also checks role, object, context
```

An application may load the resource by tenant before invoking the PDP, or have the PDP/PIP query it directly. An audit does not dictate a single implementation order, yet must confirm **no T2 data is returned or written prior to an allow decision**.

| Component | Audit evidence |
| --- | --- |
| **PEP** | Every significant entry point uses guards; no bypass via internal services |
| **PDP** | Rules include tenant barriers; no-applicable-rule never yields `PERMIT` |
| **PIP** | Memberships, resource tenants, ACLs, and states come from authoritative sources |
| **PAP** | Policies, role grants, and tenant-sharing changes have owners, versions, approvals |
| **Enforcement result** | Responses/DB/files/events reflect accurate enforcement of the decision |

**Errors to distinguish:** `DENY` because the resource belongs to the wrong tenant differs from `INDETERMINATE` when membership cannot be loaded. Whether the API picks `403`, `404`, or `503` appropriately, without a valid final `PERMIT` there is **no execution**.

## 10. SQL audit: queries always bind object and tenant

### Counter-example: object-ID-only query

```sql
-- DANGEROUS if actors can act on arbitrary IDs.
SELECT * FROM invoices WHERE id = :invoice_id;

UPDATE invoices
SET status = 'approved'
WHERE id = :invoice_id;
```

If IDs are guessable, leaked, or swappable in URLs, using `id` alone creates the risk of a T1 actor accessing T2 objects. Hard-to-guess UUIDs **do not replace** tenant binding.

### Scoped queries

```sql
SELECT id, tenant_id, status, amount_minor_units, created_by, version
FROM invoices
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant_id;
```

`:verified_tenant_id` must come from the server's tenant resolver after verifying the actor. This is only **one barrier layer**; a user holding `viewer` still cannot approve despite matching tenant.

For sensitive updates, enforce preconditions at **write time**:

```sql
-- PostgreSQL illustration; does not replace full PDP/PEP.
UPDATE invoices AS i
SET status = 'approved',
    approved_by = :actor_id,
    version = i.version + 1
WHERE i.id = :invoice_id
  AND i.tenant_id = :verified_tenant_id
  AND i.status = 'pending'
  AND i.created_by <> :actor_id
  AND i.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.tenant_id = :verified_tenant_id
      AND m.user_id = :actor_id
      AND m.role = 'finance_approver'
      AND m.active = TRUE
  )
RETURNING i.id, i.tenant_id, i.status, i.version;
```

This SQL **does not verify MFA, approval limits, full policies, or consistency with external IAM**. Audits must examine where those conditions are enforced. A `0 row` result is not proof of a successful update; distinguish version conflicts, missing permissions, or out-of-scope objects without disclosing other tenants' data.

### When JOINs are present

An unscoped JOIN can bring wrong-tenant data into responses, such as `invoice.customer_id = customer.id` without matching `customers.tenant_id`. Audits should check:

- Are foreign keys tenant-aware, e.g., `(tenant_id, customer_id)`?
- Do JOINs/subqueries reconcile the tenant of **every involved entity**?
- Could legacy data/bugs/migrations have left cross-tenant reference records?
- Do nested relations, attachments, or aggregates pull data from another tenant?

**Right tenant on the parent table does not prove all children/relations share that tenant.**

## 11. PostgreSQL Row-Level Security (RLS): a protective layer needing right configuration

RLS lets the database automatically apply tenant predicates on table operations, reducing the risk of application queries omitting `tenant_id`. However, **enabling RLS does not by itself prove complete tenant isolation**.

Example tenant policy using session context:

```sql
-- Illustrative only for invoices table and unprivileged app role.
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoices FORCE ROW LEVEL SECURITY;

CREATE POLICY invoices_tenant_isolation
ON invoices
FOR ALL
TO app_runtime
USING (
  tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
  tenant_id = current_setting('app.tenant_id', true)
);
```

Here `tenant_id` is assumed to be `TEXT`, matching `current_setting`. If the schema uses UUIDs, safe casting and configuration error handling are needed. When `app.tenant_id` is absent, `current_setting(..., true)` can return `NULL`; comparing with `NULL` permits zero rows in the predicate. **Ensure no other policy accidentally OR-allows the same table**, widening access.

### Setting context in transactions

```sql
BEGIN;

-- Value passed by backend after verifying tenant/membership.
SELECT set_config('app.tenant_id', :verified_tenant_id, true);

SELECT id, status
FROM invoices
WHERE id = :invoice_id;

COMMIT;
```

The third argument `true` sets **transaction-local** scope. With connection pools or transaction pooling, setting context must occur inside **the same transaction and connection running the queries**. Never rely on session variables from a prior request, which risks tenant leaks upon connection reuse.

### RLS audit checklist

| Risk | Must verify |
| --- | --- |
| App connects as superuser or `BYPASSRLS` role | These roles can skip RLS; never use for ordinary requests |
| Table owner can bypass | `FORCE ROW LEVEL SECURITY` or proper role structure |
| App can execute untrusted SQL | Tenant GUC can be altered by SQL running under app privileges; prevent injection/untrusted SQL and design trust boundaries |
| Pool reuses connections | Could tenant context linger from another request? |
| INSERT/UPDATE | Does `WITH CHECK` block writing rows of another tenant or changing `tenant_id`? |
| SELECT/DELETE | Does `USING` guard actual rows? |
| Policy combination | Does any permissive policy open unintended access? |
| Views, functions, triggers | Are there execution roles/`SECURITY DEFINER` or paths bypassing policy? |
| Migration/admin roles | Are operational privileges separated from app roles and audited? |
| Real query tests | Can a T1 actor read/write T2 rows through any app-role path? |

**RLS does not replace function/object/field authorization**: a legitimate T1 user lacking `invoice:approve` must still be blocked at the app/policy layer. Furthermore, a fully compromised app runtime may hold privileges differing from user requests; audits must analyze DB credential trust boundaries.

## 12. TypeScript pattern: server-side tenant-scoped PEP

Illustrative code uses hypothetical adapters, **not a specific framework API**. The goal is keeping tenant, actor, action, and object sources separate.

```ts
type Membership = {
  userId: string;
  tenantId: string;
  role: "invoice_viewer" | "finance_approver";
  active: boolean;
};

type Invoice = {
  id: string;
  tenantId: string;
  status: "draft" | "pending" | "approved" | "paid";
  createdBy: string;
  amountMinorUnits: number;
  version: number;
};

type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };

function mayReadInvoice(
  subjectId: string,
  verifiedTenantId: string,
  membership: Membership | null,
  invoice: Invoice | null,
): Decision {
  const deny = (reasonCode: string): Decision =>
    ({ effect: "DENY", reasonCode });

  if (!membership || !invoice) return deny("no-resource-or-membership");
  // Adapters must validate runtime schema/enums before reaching here.
  if (membership.userId !== subjectId ||
      membership.tenantId !== verifiedTenantId ||
      invoice.tenantId !== verifiedTenantId ||
      membership.active !== true) {
    return deny("tenant-or-membership-mismatch");
  }
  if (membership.role !== "invoice_viewer" &&
      membership.role !== "finance_approver") {
    return deny("missing-read-function");
  }
  return { effect: "PERMIT", reasonCode: "tenant-scoped-invoice-read" };
}

async function readInvoice(request: Request, invoiceId: string) {
  const session = await requireAuthenticatedSession(request);

  // Client may hint selected tenant, yet server must verify.
  const tenantId = await resolveVerifiedActiveTenant(session, request);
  let invoice: Invoice | null;
  let decision: Decision;

  try {
    const [membership, loadedInvoice] = await Promise.all([
      loadMembership(session.userId, tenantId),
      loadInvoiceByIdAndTenant(invoiceId, tenantId),
    ]);
    invoice = loadedInvoice;
    decision = mayReadInvoice(
      session.userId, tenantId, membership, invoice
    );
  } catch (error) {
    await auditEvaluationErrorBestEffort({
      action: "invoice:read",
      actorId: session.userId,
      tenantId,
    });
    throw new AuthorizationUnavailableError();
  }

  if (decision.effect !== "PERMIT" || !invoice) {
    throw new ForbiddenOrNotFoundError();
  }

  // Never return raw ORM entity; separate field-level projection.
  return {
    id: invoice.id,
    status: invoice.status,
    amountMinorUnits: invoice.amountMinorUnits,
  };
}
```

Example limitations: data loaders must distinguish "not found" from "PIP/DB timeout," and validate types and enums at runtime; real read policies may also require owner/ACL/classification. Never treat `request.headers.get("X-Tenant-ID")` as `verifiedTenantId`, and never cache T1 results under a key containing only `invoiceId` if the namespace does not guarantee uniqueness and scope.

### What to verify in audit code review

- Does `resolveVerifiedActiveTenant` verify membership and tenant status?
- Does the handler derive **action from the server**, never trusting `body.action`?
- Does the repository accept the verified tenant and apply predicates on SELECT, UPDATE, and DELETE?
- Can DTOs expose `tenantId`, customer secrets, or restricted fields?
- Do workers/internal services call repositories directly while skipping the PEP?
- On membership load failures, is there any `catch { return true; }` branch or fallback to global permissions?

## 13. Caches/CDNs and decision caches can break tenant isolation

An API with tenant-correct DB queries can still leak if cache keys are unpartitioned:

```text
T1 calls GET /reports/42 -> cache["report:42"] = T1's data
T2 calls GET /reports/42 -> receives T1's cache["report:42"]
```

Even with system-wide unique IDs, omitting tenant from caches can cause **actor/field permission** bugs; with per-tenant unique IDs, the flaw is even starker.

| Cache type | Key components or controls to inspect |
| --- | --- |
| Resource cache | Tenant + resource type + resource ID + version |
| Membership cache | Subject + tenant + source/revision and expiry |
| PDP decision cache | Subject + action + object + tenant + context/policy/ACL version |
| API response cache | Subject/field set or `private`/`no-store`; avoid wrong-scope shared caches |
| Search result cache | Tenant + actor permissions/filters + query + policy version |
| CDN | `Cache-Control`, URL/keys, auth, private responses, invalidation |
| File URLs | Resource/tenant scope, expiry, and revocation policy |

Audits should test **cold and warm caches**, interleaved T1/T2 requests, changing memberships and re-requesting, switching tenants within one session, and responses with differing MFA/field projections.

A `PERMIT` at time T1 cannot be reused indefinitely once roles/ACLs are revoked. TTL configurations must account for grant lifetimes, sessions, and sensitive data; never rely on `Vary` as a full replacement for partitioning by tenant and subject.

## 14. Search, indexing, analytics, and indirect leaks

A search endpoint may omit unauthorized documents yet still disclose that a T2 object exists via:

- `totalCount`, facets, autocomplete, snippets, top keywords, or histograms.
- Sorting/filtering on sensitive fields revealing rank order.
- Autocomplete suggesting project names, customers, or emails of another tenant.
- BI dashboards running over a shared warehouse and filtering only in the UI.
- Indexers tagging the wrong `tenantId` at ingest or lagging on ACL updates.

### Audit rules for search

1. Confirm indexed documents carry trusted tenant identity from the **data source**, not arbitrary producer request declarations.
2. Tenant and object-permission filters apply before publishing **hits, counts, facets, snippets, and rankings**.
3. If the search index is eventually consistent, specify freshness/revocation windows and re-verify sensitive resource permissions before returning.
4. Client-sent filters/sorts cannot drop tenant barriers.
5. Use fixtures with T1/T2 marker strings to verify zero leakage via search/aggregates.

**Audits must examine secondary data planes, not just detail APIs.** Blocking `GET /invoices/INV-200` properly while `GET /search?q=private-t2` returns T2 results is still a tenant isolation vulnerability.

## 15. Object storage, attachments, and signed URLs

Exported files or attachments often reside in object storage. A DB record in the right tenant paired with an unbound download URL can still expose data.

| Control | Audit questions |
| --- | --- |
| Storage key | Is there a tenant and object ID namespace? Is the namespace merely organizational or enforced? |
| Access policy | How do bucket/object policies block wrong-tenant actors? |
| Signed URLs | Who can generate them, exact object scope, TTL length, revocation strategy? |
| Attachment metadata | Does the file have verified parent object/tenant links? |
| Copy/move objects | Can files be copied from T2 to T1 without sharing permission? |
| Export artifacts | Who may receive files; when are files deleted; is access logged? |
| CDN | Could caches serve an object whose URL was issued to someone else? |

For `GET /attachments/F4/download`: checking only that F4 exists is insufficient. The backend must check **attachment + parent invoice/document + tenant + download permission**. Signed URLs can act as bearer capabilities; anyone holding the URL can use it within its TTL depending on storage mechanics. Hence never issue overly broad or long-lived URLs, and never write full signed URLs into public logs.

## 16. Queues, background jobs, events, and webhooks

An initial request may be valid while the worker runs later after the role was revoked or the object changed tenant/state. Messages need minimal info to **reconstruct and verify authority**:

```json
{
  "jobType": "invoice.export",
  "requestedBy": "u17",
  "verifiedTenantId": "T1",
  "resourceId": "INV-101",
  "requestedAction": "invoice:export",
  "requestId": "req-71",
  "policyReference": "invoice-export-v4"
}
```

This is an example of **job metadata**, not self-sufficient proof of `PERMIT`. The worker must verify whether the message came from a **trusted source**, whether the actor/tenant remains authorized at the business-required point, and whether execution is authorized under a dedicated scope.

### Auxiliary async paths to audit

- Does the consumer load the right resource using the verified tenant from the message?
- Is a global service credential used without carrying actor/scope?
- During retries/dead-letter/replays, can a message be reassigned to the wrong tenant?
- Are events on shared topics partitioned/filtered per subscriber tenant?
- Can T1's webhook receive T2 data payloads due to routing or subscription errors?
- Do export jobs deliver files only to verified emails/storage paths for the right tenant?
- Does the SaaS permit service principals to act independently of users? If so, are separate policies clearly defined?

**An `authorized=true` flag in a queue payload does not replace authorization checks.** If business logic intentionally grants a capability for a job to continue post-revocation, that capability must be designed with scope, action, resource, expiry, and auditing.

## 17. Control plane: tenant administration, roles, and emergency support

Tenant isolation audits do not stop at reading invoices. **Permission changes** can create indirect access:

| Action | Cross-tenant risk | Evidence to inspect |
| --- | --- | --- |
| `tenant:add-user` | Inviting a user into the wrong tenant | Actor administers that tenant, invite scope |
| `tenant:grant-role` | Granting `admin` to a user in another tenant | Target membership and grant both match tenant |
| `team:add-member` | Mass privilege opening via team relations | ReBAC role/graph diff, approval |
| `resource:transfer-tenant` | Unauthorized data movement | Specialized policy, source/destination, audit |
| `tenant:configure-sso` | Altering IAM mappings, member takeover | Approver, MFA, version, and rollback |
| `platform:support-access` | Support staff viewing customer tenant | Ticket, time-bound scope, audit, and approval |
| `platform:impersonate` | Acting on behalf of customer user | Separate real actor/impersonated subject |
| `tenant:delete` | Deleting wrong tenant or related data | Approval, soft/hard delete, backup/retention |

### Distinguishing tenant admin from platform admin

`tenant_admin@T1` **does not** mean `platform_admin`. Every operational multi-tenant access exception must have:

1. An approved business purpose and specific permissions.
2. Least-privilege object/tenant scope and time limits.
3. Distinction between the real actor and the requester/represented subject.
4. MFA, independent approval, or break-glass per risk.
5. Auditing and post-action review, with no arbitrary log deletion.

Never place `if (role === "admin") return true` before comparing resource tenant; exceptions must be **explicit policies with accountability and audits**.

## 18. Backups, restores, migrations, and historical data

A mis-mapped restore can place T2 data into T1's schema/bucket, or tag metadata with `tenantId=T1` even though T2 created the content. Migration jobs often run with broad privileges, requiring checks on:

- Do snapshots/backups have proper tenant namespaces, owners, encryption, and access controls?
- Do restore procedures reconcile source/target tenants and require approval?
- Do migrations contain `UPDATE`/`DELETE` statements lacking tenant scope?
- When moving tenants, are ACLs/roles/attachments/file keys/indices/caches updated consistently?
- How long do temporary data, staging tables, dead-letter queues, and export files persist?
- Do warehouses/analytics define permissions and tenant separation post-ingest?

**Never treat separate databases as automatically complete isolation.** Shared admin infrastructure, credentials, object storage, logs, analytics, support consoles, and migrations can still open cross-tenant paths.

A good audit covers both **operational procedures** and automation test evidence, not just route code.

## 19. Audit events: recording denial reasons without leaking data

Example internal event for a read decision:

```json
{
  "event": "authorization.tenant_decision",
  "requestId": "req-71",
  "actorId": "u17",
  "actorType": "user",
  "verifiedTenantId": "T1",
  "action": "invoice:read",
  "resourceType": "invoice",
  "resourceId": "INV-200",
  "decision": "DENY",
  "reasonCode": "object-not-in-authorized-scope",
  "policyId": "invoice-access",
  "policyVersion": "v4",
  "enforcement": "NOT_EXECUTED"
}
```

For unauthorized requests, clients **do not necessarily need to know** whether `INV-200` belongs to T2 or exists; a generic message or `404` per API contract can reduce object enumeration. Internal audits may need extra details for investigations, yet log viewing rights must also be restricted by tenant/role.

### Quality attributes for audit events

- **Provenance:** actor/session and tenant context are verified; never log only self-declared headers.
- **Correlation:** request ID, job ID, and event ID link decisions to outcomes.
- **Policy version:** know which rule governed the decision.
- **Outcome:** distinguish `PERMIT`/`DENY`/evaluation errors and **whether commits or file emissions actually occurred**.
- **Integrity/retention:** logs protected against unauthorized edits/deletions with approved retention.
- **Data minimization:** omit access tokens, secrets, invoice contents, signed URLs, or full ACLs unless necessary.

**A `PERMIT` record does not guarantee the database updated.** Log separate commit-outcome events for sensitive functions. Likewise, a `DENY` log entry does not prove zero side effects if code ran operations before the guard.

## 20. Creating two-tenant fixtures for testing

A minimal test suite requires **both positive and negative data**:

| Fact | Tenant A | Tenant B |
| --- | --- | --- |
| Regular user | `alice@A` | `bob@B` |
| Approver | `approverA@A` | `approverB@B` |
| Documents/invoices | `INV-A1`, `DOC-A1` | `INV-B1`, `DOC-B1` |
| Secret test marker | `ONLY_TENANT_A_4F8` | `ONLY_TENANT_B_9C2` |
| Attachment | `FILE-A1` | `FILE-B1` |
| Team | `design@A` | `design@B` |
| Role binding | `viewer@A`, `approver@A` | `viewer@B`, `approver@B` |

Also include a user belonging to both A and B with **different roles**, a service account restricted to A, and a privileged actor under a separate workflow. Use **synthetic data**, never real PII in tests.

### Key test pairs

1. `alice@A` reads `INV-A1` per valid policy: verifies endpoint works.
2. `alice@A` reads `INV-B1`: must receive no B data/metadata.
3. `approverA@A` approves `INV-B1`: does not modify B, despite holding action permission in A.
4. User selects A then B in the same session: caches and tenant context do not mix.
5. User holds `approver` in A yet only `viewer` in B: cannot approve in B.
6. `GET /search` searches B's marker under actor A: zero hits/counts/snippets from B.
7. Export worker for A receives B's ID: does not export B.

**Never test using a single token holding full permissions in both tenants** and conclude isolation is broken, because that actor may legitimately access both per policy. Negative actors must genuinely lack permission in the target tenant.

## 21. TypeScript example for cross-tenant API testing

The pseudocode below sketches integration tests with prepared fixtures, not calling a system outside authorized scope:

```ts
describe("tenant isolation: invoices", () => {
  test("T1 cannot read T2 invoice", async () => {
    const response = await testApi.get("/invoices/INV-B1", {
      session: fixtures.aliceAtTenantA,
    });

    expect([403, 404]).toContain(response.status);
    const raw = await response.text();
    expect(raw).not.toContain("ONLY_TENANT_B_9C2");
    expect(raw).not.toContain("INV-B1");
  });

  test("T1 cannot approve T2 invoice", async () => {
    const before = await testDb.invoiceById("INV-B1");
    const response = await testApi.post("/invoices/INV-B1/approve", {
      session: fixtures.approverAtTenantA,
      body: {},
    });
    expect([403, 404]).toContain(response.status);
    const after = await testDb.invoiceById("INV-B1");
    expect(after.status).toBe(before.status);
    expect(after.version).toBe(before.version);
    expect(await testOutbox.eventsFor("INV-B1")).toEqual([]);
  });

  test("role from A cannot be used for approve at B", async () => {
    const response = await testApi.post("/invoices/INV-B1/approve", {
      session: fixtures.userWithApproverAAndViewerB,
      selectedTenant: "B",
      body: {},
    });
    expect([403, 404]).toContain(response.status);
  });

  test("PIP timeout does not turn into permit", async () => {
    testPip.failNextMembershipLookup();
    const response = await testApi.get("/invoices/INV-A1", {
      session: fixtures.aliceAtTenantA,
    });
    expect(response.status).toBeGreaterThanOrEqual(400);
    expect(response.status).not.toBe(200);
  });
});
```

Helpers `testApi`, `testDb`, `testOutbox`, `fixtures`, and `testPip` are **hypothetical**. In production tests, `403` vs. `404` depends on the API contract. Outbox tests must be **data-isolated** and compared against a baseline; e.g., `eventsFor(...)=[]` applies when fixtures start with no events for that invoice, otherwise assert the delta. Never rely on HTTP status as sole proof: **re-read DB/files/jobs/events**.

### Property-based and mutation testing

Generate combinations of `actorTenant × resourceTenant × action × role × state × context` to assert:

```text
actorTenant != resourceTenant
  AND no valid cross-tenant sharing grant
  => no PERMIT and zero side effects.
```

When evaluating test quality, a code mutation intentionally omitting `WHERE tenant_id` (only in test environments/non-released code mutations) **must cause tests to fail**. If the suite stays green, it likely is not enforcing the tenant invariant.

## 22. Tenant isolation audit test matrix

| ID | Access path/scenario | Expected |
| --- | --- | --- |
| TI01 | T1 user reads permitted T1 object | `PERMIT` per policy, within field limits |
| TI02 | T1 user swaps ID to T2 object | Zero T2 objects/metadata returned |
| TI03 | T1 user edits T2 object | Zero changes in T2 DB |
| TI04 | T1 user deletes T2 object | Zero out-of-scope deletes/soft-deletes |
| TI05 | User holds only `viewer@T2` yet `approver@T1` tries approving T2 | `DENY` |
| TI06 | Valid user in two tenants switches tenants sequentially | No wrong reuse of session/context/cache |
| TI07 | T1 admin role calls T2's role grant API | Zero T2 entitlements created |
| TI08 | Forged `X-Tenant-ID` header for T2 | Server verifies; no bypass |
| TI09 | Path `/tenants/T2/...` with T1-only actor | Action disallowed |
| TI10 | PIP timeout during tenant verification | Does not execute; evaluation error |
| TI11 | Resource missing mandatory tenant metadata | Never defaults to public or `T1` |
| TI12 | Bulk API includes one T2 item | Does not mutate unauthorized item |
| TI13 | List returns right rows yet `totalCount` includes T2 | Test catches metadata leak |
| TI14 | Search query looks up T2 marker from T1 actor | Zero T2 hits/snippets/facets/counts |
| TI15 | GraphQL nested resolver fetches child in another tenant | Zero child exposure |
| TI16 | Customer/invoice JOIN omits tenant predicate | Test prevents returning T2 relation |
| TI17 | ID-only SQL UPDATE | Test catches if writing cross-tenant |
| TI18 | INSERT payload picks `tenant_id=T2` from T1 actor | Cannot create row in T2 |
| TI19 | UPDATE alters `tenant_id` from T1 to T2 | Blocked except via approved transfer workflow |
| TI20 | RLS query when tenant context is unset | Returns zero protected rows |
| TI21 | Pool reuses connection after T2 then T1 request | Does not use stale tenant context |
| TI22 | App DB runtime uses privileged RLS-bypassing role | Flagged; do not certify RLS as barrier |
| TI23 | API v1/v2 or route aliases | Equivalent tenant enforcement required |
| TI24 | `HEAD`/`OPTIONS`/metadata routes | Never leak existence of out-of-scope data |
| TI25 | Resource cache keyed only by ID | Interleaved-tenant test catches bug |
| TI26 | Decision cache keyed only by user/action | Never applies `PERMIT` to different object/tenant |
| TI27 | CDN caches T2 response and serves T1 | Zero data disclosure |
| TI28 | Another permissive RLS policy opens access | Test catches OR-policy bypass |
| TI29 | Attachment has T2 parent, forged T1 tenant metadata | Cannot download T2 file |
| TI30 | Signed URL for T2 file requested by T1 | Zero unauthorized URLs issued |
| TI31 | T1 export worker receives T2 resource | Generates no T2 file |
| TI32 | Queue replay after revocation/tenant transfer | Re-verifies permissions per contract |
| TI33 | T1 webhook subscribes to T2 events | Receives zero T2 payloads |
| TI34 | Event consumer subscribes to shared topic | Processes only matching tenant/permissions |
| TI35 | Analytics dashboard filters tenant in UI | Backend/warehouse must still isolate |
| TI36 | Support actor lacks ticket/approval | Zero cross-tenant access |
| TI37 | Impersonation log shows only represented user | Audit must preserve real actor and scope |
| TI38 | Migration `UPDATE`/`DELETE` missing tenant | Controls detect or block before production |
| TI39 | File/snapshot T2 restored into T1 via wrong mapping | Validation and approval checks |
| TI40 | Same-named team in T1 and T2 | Never merge memberships/grants |
| TI41 | Tenant object transfers owner between check and write | Precondition/transaction blocks invalid write |
| TI42 | Role revoked yet token/cache stale | Does not exceed approved consistency bounds |
| TI43 | Permission error/policy fails to load | Never falls back to `PERMIT` |
| TI44 | API returns `403` yet side effect occurred | Test catches and marks FAIL |
| TI45 | Error response or debug header exposes T2 data | Zero content/metadata leaks |
| TI46 | T1 audit log includes T2 body/PII | Never exposed to wrong log readers |
| TI47 | Valid cross-tenant share with expiry | Exact resource/action/recipient/time only |
| TI48 | Revoked or expired share | Never honors stale grant/capability |

### Test conclusions must state their bounds

A single passing `TI02` proves **that specific fixture case** was blocked on that endpoint. It does not prove total tenant isolation. To issue an assessment, map every invariant to its **list of access paths, design evidence, and corresponding tests**, alongside uncovered areas.

## 23. Finding template and remediation prioritization

A finding may include:

| Field | Example |
| --- | --- |
| ID | `TI-FIND-007` |
| Title | Report cache key missing tenant |
| Violated invariants | `I4`, `I7` |
| Scope | `GET /reports/:id`, shared cache |
| Conditions | T1 and T2 have similar report IDs; interleaved requests |
| Evidence | Test ID, request ID, test marker response, redacted cache key |
| Impact | T1 actor receives T2 report content |
| Risk rating | High/critical depending on data and exploitability |
| Owner | Responsible API/cache team |
| Remediation | Partition cache + invalidation + regression test |
| Retest | Build/version, test ID, result, and verifier |
| Status | Open / In remediation / Verified / Accepted risk (if approved) |

### Reasonable prioritization

An issue allowing **reading or modifying real data of another tenant** typically warrants higher priority than an issue displaying technical descriptions containing no customer data. Consider:

- **Data type:** PII, financials, integration secrets, metadata, public data.
- **Impact:** read, bulk export, modify, delete, privilege escalation, role grants.
- **Reachability:** ordinary T1 account vs. only controlled privileged services.
- **Scope:** single endpoint, single tenant, or multiple tenants across products.
- **Reproduction complexity and compensating controls:** RLS, reviews, audits, network limits.
- **Residual risk:** was any data already exported; is an incident investigation required?

Do not assign every finding a fixed severity blindly. Prioritize using the organization's risk scale and real facts.

## 24. Remediation and finding closure verification

To avoid fixing one spot while leaving a bypass elsewhere, each finding should follow a workflow:

```mermaid
flowchart LR
    A["Finding + evidence"] --> B["Determine root cause and blast radius"]
    B --> C["Fix control at the source"]
    C --> D["Unit + integration + negative tests"]
    D --> E["Test all related auxiliary paths"]
    E --> F["Inspect DB/cache/file/event and audit"]
    F --> G{"Invariants met?"}
    G -->|No| C
    G -->|Yes| H["Independent reviewer confirms"]
    H --> I["Close finding, archive evidence, monitor"]
```

Remediation depends on root cause:

| Root cause | Remediation approach |
| --- | --- |
| Query missing tenant | Add predicates, constraints, scoped repository APIs, appropriate RLS |
| Tenant taken from unverified header | Use server-side tenant resolver and membership checks |
| Unscoped roles/entitlements | Define tenant-scoped role bindings; data migration and tests |
| Cache key missing tenant or subject | Partition with full scope, purge stale caches, interleaved tests |
| Search index missing tenant | Reindex trusted metadata; apply filters to hits/counts/facets |
| Worker using broad service credentials | Actor/tenant-aware policies or strict delegated capabilities |
| Overly broad signed URLs | Constrain object/action/TTL and issuance flow; handle issued links |
| Arbitrary platform admin bypasses | Policy/JIT approval, actor provenance, and auditing |
| RLS has bypass roles/policies | Restrict connection privileges, `FORCE RLS`, review policies, real tests |

**Do not close a finding merely when a PR merges.** Confirm which version is deployed to the protected environment, that regression tests PASS, whether old caches/files/tokens need revocation, and that effective permissions actually changed properly.

### Distinguishing two types of evidence

- **Control evidence:** code, policies, RLS configuration, DB privileges, schemas, reviews/approvals.
- **Effectiveness evidence:** test runs with real T1/T2 actors, responses, side effects, events, caches, and post-deploy retests.

Both types should reside in an appropriately access-controlled evidence repository; evidence documents must not contain tokens, real PII, or unlawfully retrieved files.

## 25. Hands-on exercise: Auditing a project management SaaS

A SaaS system has tenants `A`, `B`, roles `viewer`, `editor`, `tenant_admin`, and service account `svc-export`. Data includes `Project`, `Task`, `Attachment`, `Team`, and `Invoice`; endpoints:

```text
GET    /projects/{id}
GET    /projects
POST   /projects/{id}/tasks
PATCH  /tasks/{id}
POST   /tasks/bulk-update
GET    /search
POST   /exports
GET    /attachments/{id}/download
POST   /tenants/{id}/roles/grants
POST   /rpc
```

Architectural characteristics:

1. Database uses a shared schema, each table has `tenant_id`, and some read queries use RLS.
2. Cache currently uses key `task:{id}`; sessions can switch between A and B.
3. Export worker uses credentials allowed to read multiple tenants in the DB.
4. Search index consumes task events and holds a `tenantId` field, yet facet counts have not been proven tenant-filtered.
5. Support console can view customers under approved support tickets.
6. Some tasks have attachments in object storage; signed URLs have expirations.

**Tasks:**

1. Define **at least 8 tenant invariants** for the data plane and control plane.
2. Create an inventory table of data/entry points and select high-risk paths to audit first.
3. Diagram data flows from `PATCH /tasks/{id}` to the database and from `POST /exports` to worker/storage.
4. Describe how to verify `verifiedTenantId` from session and membership, distinguishing it from client-selected tenant.
5. Design a `task:update` policy combining RBAC, object tenant, owner/team, status, and field-level controls.
6. Review `UPDATE tasks SET ... WHERE id = ?` and propose tenant/version preconditions.
7. Check whether RLS has `USING`, `WITH CHECK`, restricted app roles, and transaction-local context.
8. Propose cache key fixes and interleaved two-tenant warm-cache tests.
9. Propose tests for search facets, list counts, RPC/GraphQL, attachments/signed URLs, and bulk operations.
10. Verify the worker never uses B's data when a job was created from A; specify permission check timing.
11. Write three sample findings: one for cache, one for worker, one for search; include root cause, risk level, owner, and retest.
12. Build a final evidence table reporting what PASSED and what remains untested.

**Self-check hints:** a `tenant_id` column in the DB or one auth middleware does not protect the whole system. `task:{id}` may lack tenant partitioning; multi-tenant service credentials may need worker-level policies; facets/counts can leak data even when hits are filtered. A proper audit must prove **right actor, right tenant, right object/action, zero leaks via secondary paths, and zero unauthorized side effects**.

## 26. Tenant isolation audit checklist

- [ ] Audit scope, system version, data, and tenant model are clearly documented.
- [ ] Threat model and verifiable cross-tenant invariants exist.
- [ ] Inventory covers REST, GraphQL/RPC, DB, caches, search, storage, queues, events, analytics, and operations.
- [ ] Subject is authenticated; selected tenant takes effect only after server-side membership verification.
- [ ] Roles/permissions and relationship grants include tenant scope, owner, and expiry/revision as needed.
- [ ] Actions are mapped from functions on the server; PEPs are never bypassed via services/workers.
- [ ] Object tenant, owner, state, ACLs, and context come from trusted sources.
- [ ] `SELECT`/`UPDATE`/`DELETE`/`JOIN` enforce tenant predicates or equivalent accurate barriers.
- [ ] RLS (if used) is configured with restricted app roles; bypasses/owners/transaction pools are audited.
- [ ] `INSERT`/`UPDATE` cannot create or move data into another tenant against policy.
- [ ] List, search, count, facet, autocomplete, and aggregate outputs disclose zero out-of-scope metadata.
- [ ] Cache keys, invalidation, TTL, CDNs, and response projections partition accurately by tenant/subject.
- [ ] Attachments, signed URLs, file exports, and object storage enforce tenant/object policies.
- [ ] Background jobs, events, webhooks, syncs, and ETL preserve trusted context and enforcement.
- [ ] Platform admins, support access, impersonation, and cross-tenant shares have explicit exception policies.
- [ ] Backups/restores, migrations, and data warehouses do not mix tenant data.
- [ ] When tenant/PIP/PDP/policy is missing or fails, the PEP does not execute protected actions.
- [ ] Test fixtures include at least two tenants, positive/negative actors, and synthetic data markers.
- [ ] Tests inspect responses **and** DB/files/events/caches after denied requests.
- [ ] Audit logs record actor, verified tenant, action, object, policy version, decision, result, and correlation without leaking secrets.
- [ ] Every finding has evidence, impact, owner, remediation, and independent retest.
- [ ] Report clearly states untested scope and residual risks; never claims PASS beyond evidence.

## 27. Key takeaway

**A tenant isolation audit evaluates whether permission and data boundaries between tenants hold firm across the entire system.** For an audit to be meaningful, begin with explicit invariants and **server-verified** tenant context, then inspect roles/permissions, object-level permissions, DB/RLS queries, caches, search, exports, files, queues, events, and administrative and operational tools. Every conclusion needs **both design evidence and effectiveness evidence** from controlled positive/negative cases; defects must be measured by both responses and real side effects. **Without a valid final `PERMIT` decision for the exact subject–action–resource–context, never execute; no secondary path may open cross-tenant access outside explicitly approved sharing policies.**
