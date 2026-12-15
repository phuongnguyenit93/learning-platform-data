# Tenant Isolation Present — Pre-Production Tenant Isolation Checklist

## Learning Objectives

After this lesson, you will be able to:

- Explain what **tenant isolation** is and why valid login, an `admin` role, or a standalone `tenant_id` filter do not prove the system is secure.
- Model permissions by **subject – action – resource – context**, combining RBAC, ABAC, ACLs, ownership, resource state, and tenant scope.
- Verify tenant boundaries across **APIs, services, databases, caches, search, queues, workers, reports, exports, storage, and CI/CD**.
- Design tests detecting cross-tenant access, BOLA/IDOR, data leaks through totals/pagination, mis-namespaced caches, asynchronous jobs, and RLS misconfigurations.
- Prepare **PASS/FAIL evidence and GO/NO-GO criteria** to conclude that a release has tenant isolation.

## 1. What Does Tenant Isolation Mean?

In a multi-tenant SaaS product, a **tenant** typically represents an organization, customer, workspace, or administrative unit with its own data space and access rights. **Tenant isolation** is the set of technical boundaries and policies ensuring that a subject cannot read, modify, export, delete, or manipulate another tenant's resources without **valid, explicit cross-tenant authorization**.

For example, Alice is `tenant-admin` of `org-a`. Alice may invite members to `org-a`, but **must not** assign roles to `org-b` members. Identical role names in two organizations do not make Alice's role effective on `org-b`.

~~~text
subject = Alice, role = tenant-admin in org-a
action  = member:assign_role
resource = membership-42, tenant = org-b
context  = authenticated session, no org-b authorization

authorize(subject, action, resource, context) -> DENY
~~~

Tenant isolation is **part of authorization**, not just authentication:

| Control | Question Answered | What Is Still Insufficient |
| --- | --- | --- |
| **Authentication** | “Who is sending the request?” | A valid token does not prove permission on a tenant |
| **RBAC** | “What capabilities does the subject have in their granted scope?” | An `editor` role does not automatically grant rights over every document |
| **Tenant isolation** | “Which tenant do the resource and operation belong to; does the subject have permission there?” | A valid membership does not replace ACL/object policies |
| **Object-level authorization** | “Is the operation permitted on this exact object?” | Matching `tenant_id` is insufficient if the document is shared only with others |
| **ABAC/context** | “Are state, MFA, owner, quota, and time conditions satisfied?” | Business conditions do not replace tenant membership |

**Core conclusion:** every allow decision must consider the **action**, **real resource**, **real tenant**, **membership/role in the right tenant**, and mandatory additional conditions. You cannot just check `req.user != null` or `hasRole("admin")`.

## 2. Conditions to Mark “Tenant Isolation Present”

The production checklist may only be marked PASS when evidence exists for **design**, **enforcement**, and **testing**, not because the development team added a `tenant` middleware.

An acceptance record should contain:

~~~yaml
# Illustrative test record example, not a policy.
checkId: TI-API-03
requirement: "Admin org-a cannot assign roles to org-b members"
scope:
  action: "member:assign_role"
  tenants: ["test-org-a", "test-org-b"]
evidence:
  policyRevision: "authz-policy-57"
  build: "release-candidate-124"
  testRun: "tenant-isolation-it-981"
  expected: "DENY and org-b role assignment unchanged"
owner: "Authorization API owner"
status: PASS
~~~

The IDs and outcomes are **example data**, not verification that a real product was tested. Every mandatory item needs a status:

- **PASS:** evidence verified for the release version and scope.
- **FAIL:** observed a cross-tenant access path or a mandatory condition not applied.
- **BLOCKED:** unable to evaluate due to missing fixtures, missing logs, environment, or verification source.
- **NOT_APPLICABLE:** backed by business/technical justification and approved by an authority.

Specifically, **never change BLOCKED to PASS** simply because no error was observed. A bug allowing `org-a`'s session to read `org-b`'s data is a **NO-GO** unless covered by a clearly designed and approved cross-tenant sharing exception.

## 3. Identifying Tenant from Trusted Sources

### 3.1. Distinguishing Three Types of Tenant IDs

| Value | Role | Usable as Proof of Permission? |
| --- | --- | --- |
| **Selected/requested tenant** | Tenant chosen by user in URL, header, body, or UI | **No**. Only an input requiring verification |
| **Resource tenant** | Tenant owning the resource, fetched from trusted DB/registry | Usable as a resource fact, does not prove subject access |
| **Authorized/effective tenant context** | Tenant verified against membership, scope, and current policy | Usable to constrain operations after complete checks |

Example request:

~~~http
PATCH /api/tenants/org-b/documents/doc-b1
Authorization: Bearer <valid-token-for-alice-org-a>
Content-Type: application/json

{"title":"Changed"}
~~~

The URL saying `org-b` does not prove Alice belongs to `org-b`. Adding a client header `X-Tenant-ID: org-b` also does not make it a trusted source. The backend must verify **which tenant the resource belongs to** and **what membership/role/permissions Alice holds in that tenant**.

### 3.2. One User in Multiple Tenants

A user may be `editor` in `org-a` and `viewer` in `org-b`. When switching workspaces, the system must not merge the two roles into an `editor` effective across both tenants.

~~~text
Role assignments:
  Alice -> editor @ org-a
  Alice -> viewer @ org-b

Request document:update @ org-a -> may ALLOW if ACL/ABAC satisfied
Request document:update @ org-b -> DENY if viewer cannot edit
Request document:read   @ org-b -> may ALLOW if ACL satisfied
~~~

Switching tenants in the UI is **selecting a context to request**, not granting extra permissions. Membership can be deactivated while a session remains valid; the backend must obey current permission-freshness and revocation rules.

### 3.3. Tenant ID in Tokens

A JWT may list tenants or roles, yet this data can become stale after a user's membership is revoked. Even a signature-verified token must follow freshness policies:

- For sensitive operations, verify active membership/roles or compare reliable versions/epochs.
- Reject tokens from different issuers or wrong audiences.
- Never apply a role from one tenant to another tenant.
- Never let clients send roles or tenants in the body to alter effective permissions.

## 4. Cross-Tenant Data Flow Map

Tenant boundaries must exist at **every point capable of affecting data**, not just entry controllers:

~~~mermaid
flowchart TD
    A["Client / human / service"] --> B["Authentication"]
    B --> C["PEP: action + subject + tenant context"]
    C --> D["Resource lookup & trusted tenant"]
    D --> E["PDP: RBAC/ABAC + membership + ACL"]
    E --> F{"Valid PERMIT?"}
    F -->|No or error| X["Safe deny; no side effects"]
    F -->|Yes| G["Service operations"]
    G --> H["Database / RLS"]
    G --> I["Cache / search / analytics"]
    G --> J["Queue / worker / export"]
    G --> K["Object storage / signed URL"]
    H --> L["Audit by tenant + actor"]
    I --> L
    J --> L
    K --> L
~~~

When building the inventory, list **REST, GraphQL, gRPC, WebSocket, batches, scheduled jobs, event consumers, admin consoles, imports/exports, and legacy APIs**. A single bypass via a worker or admin tool is enough to break tenant isolation even if the primary API has guards.

### Enforcement Points Checklist

| ID | What to Verify | Suggested Evidence |
| --- | --- | --- |
| **TI-ARCH-01** | Every sensitive entry point/action is inventoried | Endpoint/service/worker inventory |
| **TI-ARCH-02** | Every resource has an owning tenant or explicit ownership/sharing model | Data model and resource scope spec |
| **TI-ARCH-03** | PEP fixes action from business semantics and checks exact resource/tenant | Code traces, API integration tests |
| **TI-ARCH-04** | Policy denies by default when no explicit grant exists | Non-membership/no-policy tests |
| **TI-ARCH-05** | No internal path uses service-admin to bypass requester permissions | Worker/API alias tests |
| **TI-ARCH-06** | Cross-tenant sharing exceptions have dedicated policies and audits | Share model + test matrix |

## 5. Enforcement at API and Service Layers

### 5.1. Endpoint Pattern Missing Permission Checks

~~~ts
// UNSAFE: authenticated is not equivalent to authorized.
app.patch("/api/tenants/:tenantId/documents/:documentId", requireLogin,
  async (req, res) => {
    const document = await documents.findById(req.params.documentId);
    if (!document) return res.sendStatus(404);

    await documents.update(document.id, req.body);
    return res.sendStatus(204);
  }
);
~~~

Flaws here include:

- Does not verify `document.tenantId` matches an authorized tenant.
- Does not verify subject has `document:update` permission in the real tenant.
- Does not check ACL, ownership, or document lock state.
- Passing `req.body` straight to update can cause **mass assignment** into `tenantId`/`ownerId`/`acl`.

### 5.2. Safer Endpoint Pattern

The following Express/TypeScript snippet uses **hypothetical** application interfaces to illustrate the authorization flow; it is not a standalone runnable implementation.

~~~ts
type Principal = { id: string; sessionId: string };
type Decision = "PERMIT" | "DENY" | "INDETERMINATE";

app.patch("/api/tenants/:tenantId/documents/:documentId",
  requireLogin,
  async (req, res, next) => {
    try {
      const actor: Principal = req.authenticatedPrincipal;
      const requestedTenant = req.params.tenantId; // Untrusted input

      // Find the exact object within requested scope; do not
      // assume "tenant in URL" is already an authorized tenant.
      const doc = await documents.findByIdAndTenant(
        req.params.documentId,
        requestedTenant
      );
      if (!doc) return res.sendStatus(404);

      // Load current membership, role, ACL, and conditions.
      const facts = await authzFacts.loadCurrent({
        actorId: actor.id,
        sessionId: actor.sessionId,
        resourceTenantId: doc.tenantId,
        resourceId: doc.id
      });

      const decision: Decision = await policy.evaluate({
        subjectId: actor.id,
        action: "document:update", // Fixed on server
        resource: doc,
        context: facts
      });

      if (decision === "INDETERMINATE") {
        return res.status(503).json({ code: "AUTHZ_UNAVAILABLE" });
      }
      if (decision !== "PERMIT") return res.sendStatus(403);

      // Field-level allowlist: reject tenantId, ownerId, ACL...
      const patch = parseAllowedDocumentFields(req.body);

      // Example CAS preventing status/document version changes during update.
      const saved = await documents.updateIfVersionMatches({
        documentId: doc.id,
        tenantId: doc.tenantId,
        expectedVersion: doc.version,
        allowedPatch: patch
      });
      if (!saved.updated) return res.sendStatus(409);

      await audit.recordDocumentUpdate({
        actorId: actor.id,
        tenantId: doc.tenantId,
        documentId: doc.id
      });
      return res.status(200).json(saved.document);
    } catch (error) {
      return next(error); // Never fail open.
    }
  }
);
~~~

Here, `findByIdAndTenant` is only **tenant filtering in the query path**; it does not prove the actor is permitted in the tenant. `policy.evaluate` must genuinely verify membership/roles **in the doc's tenant**, ACL/owner, document state, and relevant ABAC conditions.

**TOCTOU:** `expectedVersion` protects against the document changing between read and write, but does not ensure membership or ACLs did not change concurrently. When revocations must take effect immediately for sensitive actions, use transactions, permission versions/epochs, or appropriate synchronization; never assume a single permission check covers all later side effects.

### 5.3. Checking at Service Layer, Not Just Routes

`DocumentService.update()` may be called from REST, GraphQL mutations, admin tools, and consumers. If permission checks live only in the REST controller, the other paths can call the service directly.

Therefore, choose a **unified enforcement point** at the service/domain layer or a mandatory mechanism across all call paths, while also protecting the API gateway/controller at the boundary. Tasks truly running under a system identity (not acting on a user's behalf) need explicit service policies and scopes, rather than being treated as a “trusted so allowed to do anything” exception.

## 6. Database Checklist: Queries and Row-Level Security

### 6.1. Queries Always Bound to Tenant

A query lacking tenant restriction can read the wrong data:

~~~sql
-- DANGEROUS in a multi-tenant data system:
SELECT id, title, tenant_id
FROM documents
WHERE id = :document_id;

-- Example adding verified tenant constraint:
SELECT id, title, tenant_id
FROM documents
WHERE id = :document_id
  AND tenant_id = :authorized_tenant_id;
~~~

For lists, searches, joins, aggregates, exports, and pagination, scope constraints must also apply **before** data enters results. Filtering only in the UI or after computing counts/pagination still leaks totals, ordering, existence, or metadata from other tenants.

UUID primary keys **do not replace authorization**. Attackers do not need to guess an ID if IDs leak from logs, share links, history, or another API.

### 6.2. RLS in PostgreSQL: Additional Defense Layer

**Row-Level Security (RLS)** can restrict which rows a database role may view or modify. Illustrative example:

~~~sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_documents_policy
ON documents
FOR ALL
TO app_runtime
USING (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
)
WITH CHECK (
  tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);

-- Inside each transaction where the application has verified the tenant:
BEGIN;
SELECT set_config('app.tenant_id', :verified_tenant_uuid, true);
-- Execute business queries using database role app_runtime.
COMMIT;
~~~

This is a **conceptual template** requiring adjustment for schema, data types, `SELECT/INSERT/UPDATE/DELETE` policies, and actual connection pooling. `:verified_tenant_uuid` must come from a server-verified context. `set_config(..., true)` is transaction-scoped; never carry over a stale session tenant from a connection pool.

Important notes:

- Ensure queries execute under a database role governed by RLS; superusers and roles with `BYPASSRLS` bypass RLS. Table owners have their own bypass behavior; `FORCE ROW LEVEL SECURITY` enforces RLS on table owners, though not on superuser/`BYPASSRLS`.
- Never allow direct callers to set `app.tenant_id` themselves and query the DB under a broad role. Custom settings are trustworthy only when DB access paths are controlled.
- RLS does not automatically check whether the actor has `document:update`, ACL/owner, MFA, or role-grant permissions. **Application authorization is still required.**
- Verify write policies: `USING` constrains affected rows, `WITH CHECK` constrains created/updated rows.
- Test with connection pooling, concurrent requests, nested transactions, views/functions, and service accounts to prevent tenant context leaks or bypasses.

Lacking RLS does not necessarily mean **lacking** tenant isolation if the system enforces full scope with strong evidence. Conversely, having RLS is insufficient to automatically mark PASS for the entire system.

### 6.3. DB Checklist

| ID | What to Verify | Evidence |
| --- | --- | --- |
| **TI-DB-01** | Read/write/delete queries always include right tenant scope or equivalent RLS | Query reviews + integration tests |
| **TI-DB-02** | Joins, aggregates, pagination/counts do not mix other tenants' data | Result tests using two tenants' data |
| **TI-DB-03** | Batch inserts/updates enforce tenant constraints and field allowlists | Mass assignment and mixed-batch tests |
| **TI-DB-04** | RLS, if used, has appropriate policies and runtime role does not bypass | DB role inventory + DB tests |
| **TI-DB-05** | Connection pool/transactions do not retain previous request's tenant context | Concurrency/pool reuse tests |
| **TI-DB-06** | Migration/maintenance jobs have dedicated scope and permissions, audited | Runbooks, service IAM, and tests |

## 7. Cache, Search, Analytics, and Metadata Checklist

Tenant isolation must apply to **secondary data paths**. The API may filter the DB accurately, yet a shared cache key or search index will serve another tenant's data to the client.

### 7.1. Properly Namespaced and Versioned Caches

Bad key examples:

~~~text
document:42
permission:alice:report-export
search:invoices:page-1
~~~

If `documentId` is only unique within a tenant, `document:42` can overwrite data between `org-a` and `org-b`. For permission caches, a key missing the tenant can make `editor@org-a` appear as editor in `org-b`.

Explicitly scoped key design examples:

~~~text
data:tenant=org-a:document=42:version=7
decision:user=alice:tenant=org-a:action=report-export:
         resource=report-9:policyRev=57:membershipRev=83
search:tenant=org-a:queryHash=...:page=1:visibilityVersion=12
~~~

These are **illustrative only**; add critical ABAC attributes when caching decisions. Even a complete key does not guarantee revocation: TTLs, invalidation, source versions, and live permission-reading mechanisms must match the risk level.

### 7.2. Search, Analytics, and Statistics

Check:

- Tenant/ACL filters are applied in the search index or evaluator before returning results.
- `totalCount`, facets, autocomplete, suggestions, and rankings do not infer out-of-scope resources.
- Pagination operates on the **permission-filtered record set**, avoiding leaked counts or empty pages caused by filtering too late.
- Statistics, dashboards, and charts aggregate strictly within permitted scope.
- Reindexing, rebuilds, and backfills do not commingle data across tenants.

### 7.3. Secondary Data Plane Checklist

| ID | What to Verify | Evidence |
| --- | --- | --- |
| **TI-DATA-01** | Cache keys include full tenant/subject/resource/policy context | Cache key reviews + two-tenant tests |
| **TI-DATA-02** | Cache hits after tenant, role, or ACL changes do not reuse stale `ALLOW`s | Revocation/invalidation tests |
| **TI-DATA-03** | Search, autocomplete, facets, counts, and pagination leak no out-of-scope data | Search result tests |
| **TI-DATA-04** | Analytics/reports/exports use actual scope at the appropriate time | Report/aggregation tests |
| **TI-DATA-05** | Reindex/backfill/migration never merge other tenants' data | Job runbooks + validation |

## 8. Queues, Workers, Exports, and Object Storage Checklist

### 8.1. Asynchronous Jobs Are a Distinct Authorization Point

An endpoint creating an export job may properly check permissions at 10:00, yet the worker runs at 10:15 after the user lost tenant membership. If the worker uses a service account reading all tenants and trusts `authorized=true` stored in the payload, data leakage persists.

~~~text
T0: Alice has report:export in org-a; job enqueued.
T1: Admin revokes Alice from org-a.
T2: Worker runs with service account permissions.
T3: Worker must apply current policy / valid delegation.

Invalid: skip tenant/role because the job was created earlier.
~~~

A secure worker must distinguish:

- **Worker's technical identity:** permitted to access queues, storage, and data sources to perform its job.
- **Requester's business permissions:** allows exporting only the right resource/tenant/fields per policy.
- **Dedicated delegation, if any:** must be explicit regarding scope, expiration, revocation method, and grantor.

### 8.2. Export Job Handling Example

~~~ts
type ExportJob = {
  jobId: string;
  requestedBy: string;
  tenantId: string;
  reportId: string;
};

async function processExport(job: ExportJob) {
  // Queue payload is not the sole source of truth.
  const report = await reports.findByIdAndTenant(
    job.reportId, job.tenantId
  );
  if (!report) throw new JobRejectedError("REPORT_UNAVAILABLE");

  const facts = await authzFacts.loadCurrentForJob({
    actorId: job.requestedBy,
    resourceId: report.id,
    resourceTenantId: report.tenantId
  });
  const decision = await policy.evaluate({
    subjectId: job.requestedBy,
    action: "report:export",
    resource: report,
    context: facts
  });
  if (decision !== "PERMIT") {
    await audit.recordExportRejected(job.jobId, "ACCESS_DENIED");
    throw new JobRejectedError("ACCESS_DENIED");
  }

  // ExportService must still constrain tenant, ACL, and output fields.
  return exports.generateWithinAuthorizedScope({
    actorId: job.requestedBy,
    tenantId: report.tenantId,
    reportId: report.id
  });
}
~~~

### 8.3. Files and Signed URLs

Exporting a properly scoped file yet placing it in a shared bucket and issuing an unbound link can still cause leaks:

- Storage keys/paths must constrain the tenant and prevent guessing unauthorized links.
- Download APIs must check that the recipient has permission on the **generated export file**, not just general `report:read`.
- Signed URLs are bearer capabilities: anyone holding the URL can access until expiry without extra controls; use short lifetimes, object scoping, link-leak protection, and revocation policies.
- Bucket/KMS/CDN policies must apply appropriate tenant or resource scopes.
- Cleanup/export expiration must not allow an earlier tenant's file to be reused for the wrong tenant.

### 8.4. Async and Storage Checklist

| ID | What to Verify | Evidence |
| --- | --- | --- |
| **TI-ASYNC-01** | Jobs retain actor, action, resource, tenant; do not trust stale `isAuthorized` flags | Queue payload reviews |
| **TI-ASYNC-02** | Workers revalidate permissions or delegations per defined timing/scope | Post-enqueue revocation tests |
| **TI-ASYNC-03** | Retries, dead-letter queues, and backfills do not drop tenant filters | Failure/retry tests |
| **TI-ASYNC-04** | Export files, download links, object storage, CDN do not read cross-tenant | Download/signed URL tests |
| **TI-ASYNC-05** | Service accounts and KMS/IAM do not accidentally grant cross-tenant privileges to business actors | Effective privilege reviews |

## 9. Valid Cross-Tenant Sharing Must Be Modeled Separately

Not every product bans all cross-tenant permissions. For instance, an accounting service provider is **actively shared** documents by a customer in another tenant. Tenant isolation can still hold if sharing is represented as a **bounded, auditable, revocable** relationship/delegation.

~~~text
SharedGrant:
  sourceTenant = org-a
  targetPrincipal = accountant-17@agency-b
  resource = invoice-42
  actions = [invoice:read]
  validUntil = ...
  approvedBy = authorized-owner-of-org-a

Does not automatically allow:
  invoice:update
  report:export_all
  member:assign_role
  accessing all invoices of org-a
~~~

Every access must verify the grant is unexpired/unrevoked, the resource still belongs to the source tenant, the actor matches the recipient, and the action is in scope. If using a “switch tenant” mechanism instead of sharing ACLs, define memberships and audits clearly so a `viewer` in a guest workspace never turns into an admin elsewhere.

**Avoid two extremes:** do not use a blanket “tenant IDs must match” rule that breaks legitimate sharing, nor drop all tenant boundaries whenever one object is shared. Exceptions must be treated as **bounded object-level grants**, never a global pass.

## 10. Audit, Governance, and Operations Checklist

### 10.1. Auditing All Cross-Tenant Permission Changes

Audits for sensitive actions should include at minimum:

~~~text
correlationId
actorId / authenticated subject
verified effectiveTenantId and resourceTenantId
action / resourceType / resourceId
policyRevision / membershipVersion (if any)
decision: PERMIT | DENY | INDETERMINATE
grantId / delegationId if cross-tenant
source: REST | worker | service | admin
timestamp / result
~~~

Do not log raw tokens, session cookies, secrets, sensitive document content, or unnecessary ACLs. Audits must have clear view permissions and retention policies, and distinguish the affected tenant from the tenant the user selected in the UI.

### 10.2. Tenant Admin Permissions

| ID | What to Verify | Evidence |
| --- | --- | --- |
| **TI-ADM-01** | `tenant-admin` holds permissions only within managed tenants | Cross-tenant role assignment tests |
| **TI-ADM-02** | Cannot self-grant `platform-admin` or target roles stronger than grantable authority | Target role tests |
| **TI-ADM-03** | Delegation/impersonation has scope, initiating actor, expiry, and audit | Policy + logs + revocation tests |
| **TI-ADM-04** | Admin APIs, support tools, scheduled jobs never bypass tenant isolation | Admin/tool regression tests |
| **TI-ADM-05** | Break-glass has scope, approval/post-review, and dedicated alerts | Emergency access runbooks |

### 10.3. Operations and CI/CD

- CI triggered from PRs/forks must not have production credentials spanning all tenants.
- CD workloads have permissions to deploy only the right service/environment; do not use a **shared admin token** to modify IAM or every namespace.
- Tenant provisioning/migration, deletion, backup restoration, and data residency transfers require scoped tools and auditing.
- Backups/snapshots/logs need access-scope separation; returning `org-a`'s backup to `org-b` is also a tenant isolation incident.
- Monitor IAM/role drift, wildcard permissions, service accounts with global privileges, and unapproved policy changes.

## 11. Pre-Production Testing: Do Not Check Only HTTP Status

### 11.1. Minimum Test Matrix

| Test | Subject, Action, or Situation | Expected |
| --- | --- | --- |
| **T01** | Alice with `viewer@org-a` reads a document shared with her in `org-a` | Valid `ALLOW` |
| **T02** | Alice swaps document ID to Bob's private document in `org-a` | `DENY`/`404` per ACL |
| **T03** | Alice uses `editor@org-a` role to edit `org-b` document | `DENY`; DB unchanged |
| **T04** | Alice is `editor@org-a`, `viewer@org-b` and tries editing in `org-b` | `DENY`; roles not merged |
| **T05** | `tenant-admin@org-a` assigns role to `org-b` user | `DENY` |
| **T06** | User sends `tenantId`, `ownerId`, `role` in profile/document edit JSON | No privilege elevation or tenant switch |
| **T07** | List/search queries across multiple tenants | Returns only permitted objects |
| **T08** | Counts, facets, autocomplete, pagination | No unauthorized count/metadata leaked |
| **T09** | Export API requested from `org-a` targeting a report in `org-b` | No `org-b` job/file created |
| **T10** | Membership revoked after enqueue, before worker runs | Does not export unauthorized data |
| **T11** | Downloading another tenant's export file or signed URL | Cannot read out-of-scope file |
| **T12** | Caching same object ID across two tenants | Does not return previous tenant's data/decision |
| **T13** | Cache retains `PERMIT` after role/ACL revocation | Does not use stale permission past committed threshold |
| **T14** | Worker retry, dead-letter, or batch containing mixed-tenant data | Does not process out-of-scope elements |
| **T15** | RLS enabled and pool reused between `org-a`, `org-b` | No tenant session leakage |
| **T16** | Access via GraphQL mutation, legacy API version, or gRPC | Same boundaries as main API |
| **T17** | Policy/membership/attribute store failure | Never fails open, no side effects |
| **T18** | Valid sharing of a document to another tenant's principal | `ALLOW` for exact object/action and expiry |
| **T19** | Share in T18 revoked, retried with old session/token | `DENY` past revocation threshold |
| **T20** | Admin deployment/migration/backfill with service identity | Affects only permitted scope |
| **T21** | Two concurrent cross-tenant requests share pool/cache | Does not mix context or results |
| **T22** | `editor@org-a` edits own unlocked document | `ALLOW` and updates exact document |

A test suite with only `DENY` cases can “pass” if the whole API is locked down. Valid **ALLOW** tests are required to confirm the application still fulfills business needs.

### 11.2. Verifying Accuracy of Results and Side Effects

For a denied request, inspect:

- **Data:** documents, ACLs, role assignments, and DB state remain unchanged.
- **Tasks:** no export jobs enqueued, no emails sent, no unauthorized business events emitted.
- **Outputs:** no sensitive fields, counts, search suggestions, or files from another tenant.
- **Audit:** decision and matching actor/tenant recorded; not mislogged as success.
- **Credentials:** no unauthorized signed URLs, cloud tokens, or tenant-scoped capabilities issued.

HTTP `403` or `404` after side effects have already occurred **fails** tenant isolation. `401` is typically for unauthenticated; `403` for unauthorized; `404` may conceal resource existence per contract. When the policy engine cannot safely decide due to error, it may return `503`; **never issue `PERMIT` by default**.

### 11.3. Vitest Integration Testing Example

The code below uses **hypothetical** helpers `createTenantFixture`, `api.as`, `db`, `admin`, and `jobs`. It illustrates testing concepts and cannot run until project fixtures are implemented.

~~~ts
import { describe, expect, it } from "vitest";

describe("production tenant isolation gate", () => {
  it("does not let an editor modify a different tenant", async () => {
    const f = await createTenantFixture();
    const original = await f.db.getDocument("doc-b1");
    const eventsBefore = await f.db.getDocumentEvents("doc-b1");

    const response = await f.api.as("editor-org-a").patch(
      "/api/tenants/org-b/documents/doc-b1",
      { title: "cross-tenant update" }
    );

    expect([403, 404]).toContain(response.status);
    expect(await f.db.getDocument("doc-b1")).toEqual(original);
    expect(await f.db.getDocumentEvents("doc-b1"))
      .toEqual(eventsBefore);
  });

  it("does not combine roles from separate tenants", async () => {
    const f = await createTenantFixture();
    // Fixture: Alice = editor@org-a, viewer@org-b.
    const before = await f.db.getDocument("doc-b1");

    const response = await f.api.as("alice-multi-tenant").patch(
      "/api/tenants/org-b/documents/doc-b1",
      { title: "unauthorized" }
    );

    expect([403, 404]).toContain(response.status);
    expect(await f.db.getDocument("doc-b1")).toEqual(before);
  });

  it("does not leak counts or objects through a search endpoint", async () => {
    const f = await createTenantFixture();
    const response = await f.api.as("viewer-org-a").get(
      "/api/tenants/org-a/documents?search=internal"
    );

    expect(response.status).toBe(200);
    expect(response.body.items.every(
      (item: { tenantId: string }) => item.tenantId === "org-a"
    )).toBe(true);
    expect(response.body.totalCount).toBe(
      await f.oracle.expectedVisibleDocumentCount("viewer-org-a", "internal")
    );
  });

  it("rejects a queued export after tenant membership is revoked", async () => {
    const f = await createTenantFixture();
    const job = await f.jobs.enqueueWithoutExecuting({
      actor: "exporter-org-a", tenantId: "org-a",
      reportId: "report-a1"
    });
    await f.admin.revokeMembership("exporter-org-a", "org-a");
    await f.admin.waitUntilRevocationEffective();
    const exportsBefore = await f.storage.listTenantExports("org-a");

    await expect(f.jobs.execute(job.id))
      .rejects.toThrow(/ACCESS_DENIED/);
    expect(await f.storage.listTenantExports("org-a"))
      .toEqual(exportsBefore);
  });

  it("still permits an assigned editor to update a valid draft", async () => {
    const f = await createTenantFixture();
    const response = await f.api.as("editor-org-a").patch(
      "/api/tenants/org-a/documents/assigned-draft-a1",
      { title: "Valid edit" }
    );

    expect(response.status).toBe(200);
    expect((await f.db.getDocument("assigned-draft-a1")).title)
      .toBe("Valid edit");
  });
});
~~~

**Note:** matchers for `403`/`404` are illustrative because some APIs conceal out-of-scope resources. In real CI, **lock down the status per contract** and check against an independent oracle. Search tests must determine counts based on permitted resources rather than recomputing from the response under test. Export tests must check files, job state, and events if the system produces those side effects.

### 11.4. Concurrency and Dependency-Failure Testing

Specifically test tricky scenarios:

1. Multiple `org-a`/`org-b` requests sharing connection pools, sessions, or caches interleaved to detect leaked tenant context.
2. Role/ACL/membership revoked concurrently with a resource update request—verify accurate transaction/version constraints.
3. Cache disconnection, slow search index, or PDP timeout—never return another tenant's data from fallback.
4. Reading data from a replica lagging behind revocation—sensitive actions still meet consistency requirements.
5. Worker retry after permission revocation—never “enable bypass” to finish the job.
6. Share grant expires while download/export is in progress—handle per defined policy snapshot/delegation.

## 12. How to Record Acceptance Evidence

An evidence package may include:

| Document / Result | What It Must Show |
| --- | --- |
| **Tenant ownership model** | Which tenant owns each resource type, what sharing exceptions exist |
| **Principal/role matrix** | Roles by tenant, permissions by action and object level |
| **Entry-point inventory** | All APIs, GraphQL, gRPC, workers, admin tools, and batches |
| **Policy revisions and configs** | Approved policies, combining algorithms, effective timestamps |
| **DB/RLS review** | Query scopes, database roles, RLS if used, connection pools |
| **Cache/search/storage review** | Namespaces, invalidation, signed URLs, search facets and counts |
| **Integration test report** | T01–T22 with build ID, fixtures, expected decisions, and side effects |
| **Fault/revocation tests** | Fail closed, stale caches, async jobs, and permission revocation thresholds |
| **Redacted sample audits** | Actor, action, resourceTenant, decision, and trace |
| **Exception register** | Cross-tenant shares, service admins/break-glass with owners, deadlines, and approvals |
| **Release approval** | Accountable owners and GO/NO-GO decision |

Do not store real tokens, secrets, customer data contents, or sensitive exports in test records. Use synthetic fixtures and reference access-controlled test runs.

### GO/NO-GO Decision Template

~~~text
Release: contract-service / release-candidate-124
Policy revision: authz-policy-57
Tenant fixtures: org-a, org-b, org-c
Scope: REST, GraphQL, DB, cache, search, workers, export/storage

TI-ARCH-*    PASS
TI-DB-*      PASS
TI-DATA-*    PASS
TI-ASYNC-*   PASS
TI-ADM-*     PASS
T01–T22      PASS
Known exceptions: documented/approved

Decision: GO only when evidence is attached and verified
Owner: application owner + security reviewer + release owner
~~~

This is a **display template**, not a real test result. If any item remains BLOCKED, it must not be presented as PASS.

## 13. Post-Release: Monitoring Tenant-Isolation Drift

Tenant isolation can degrade even after an initial release passed testing, because permissions and data constantly evolve.

### Track Risk-Introducing Changes

- Adding roles, changing role hierarchies, tenant memberships, or ACLs.
- Changing cross-tenant sharing logic, delegation, or impersonation.
- Adding new endpoints, workers, exports, search indices, filters, or analytics.
- Changing DB queries, RLS, connection pools, or service accounts.
- Changing cache keys/TTLs/invalidation, policy generation, or token/session usage.
- Adding migrations, backfills, data restores, or operational support tasks.

### Observability and Response

- Monitor DENY requests by tenant/action, anomalous cross-tenant behavior, and policy/ACL errors.
- Reconcile exports, signed URLs, queue events, and admin operations with actor/tenant audits.
- Alert when service identities gain `*:*`, database roles bypass RLS, or span multiple tenants out of scope.
- Review expired sharing grants and break-glass actions.
- When a real data leak is discovered: block the access path, invalidate relevant credentials/shares, preserve audits, and investigate per incident response procedure.

Do not treat a declining `403` rate as an absolute improvement: users may simply be making fewer unauthorized requests, or the PEP may no longer be checking permissions. When monitoring metrics, combine decision ratios, permitted requests, and negative synthetic tests.

## 14. Common Mistakes When Marking “Tenant Isolation Present”

| Mistake | Why Insufficient | How to Prove Correctly |
| --- | --- | --- |
| Every table has a `tenant_id` column | Queries or joins may forget to filter | Query tests and scope enforcement |
| URLs always have `/tenants/{id}` | Client-sent ID can be another tenant | Check membership and resource tenant |
| Token contains valid tenant | Membership may be revoked; role may belong to another tenant | Verify current permissions and role scope |
| Only checking `hasRole("admin")` | Admin in tenant A is not admin in tenant B | Role assignments per tenant |
| Hard-to-guess UUIDs | IDs can leak; BOLA still exists | Swap object IDs in tests |
| Database has RLS | Service roles may bypass; API/queue/storage unprotected | Check DB roles + end-to-end |
| Shared cache because data IDs are unique | Decision keys may lack tenant/ACL/version | Cross-tenant cache + revocation tests |
| Worker is internal so trusted | Broad service account can act for users | Revalidate job actor/scope |
| Search returns only titles | Counts, facets, and ordering still leak info | Test metadata/search suggestions too |
| Signed URL is hard to guess | Anyone with URL can access until expiry | Resource scope, expiry, download permission |
| Returns `403` for cross-tenant requests | Side effects may already have happened | Assert DB, jobs, files, events, audits |
| Testing on a single tenant only | Cannot detect tenant data mixing | Fixtures with at least two tenants |
| All cross-tenant requests DENY | Might break legitimate sharing features | Test approved exception ACLs/grants |
| Checklist all PASS without test runs | No verification evidence | Attach build, policy revision, test results |

## 15. Case Study Exercise: Does the Release Truly Isolate Tenants?

A project management SaaS platform is about to deploy to production. There are three tenants `org-a`, `org-b`, and `org-c`. Alice is an editor in `org-a` and viewer in `org-b`; Bob is tenant-admin in `org-b`. The system has:

- Endpoint `PATCH /tenants/{tenantId}/projects/{projectId}`, checking only the user's `editor` role system-wide.
- A `projects` table with `tenant_id`, but the list endpoint uses a query without tenant filtering.
- Search index and cache keys containing only `projectId`, no tenant.
- An export worker running with a database service account able to read all tenants; the queue stores only `authorized=true`.
- An endpoint letting Bob assign any role by sending a `role` field in JSON.
- A sharing feature letting external agencies read a designated project, without grant expiration.
- Current tests only verify that unauthenticated users receive `401`.

### Practice Tasks

1. Point out at least **six tenant boundaries** that are missing or unproven.
2. Design a permission matrix for Alice and Bob on projects in `org-a`/`org-b`, including `read`, `update`, and `assign_role`.
3. State the trusted sources that must be used to determine the real tenant and current membership, instead of relying only on tenant from URL/token.
4. Fix the resource lookup / list query; explain why RLS can assist yet is insufficient alone.
5. Design cache keys, invalidation, and a test with identical `projectId` across two tenants.
6. Propose how the export worker should safely handle membership revocation after enqueue.
7. Design the agency sharing exception scoped by exact project, action, expiry, and audit.
8. Write **at least eight tests** covering cross-tenant read/update, list/count/search, role escalation, cache, worker, share revocation, and one valid `ALLOW`.
9. Make a **GO/NO-GO** decision for the current state; record the evidence required before changing the decision.

### Reference Hints

The current state is **NO-GO**: the `editor` role is not tenant-scoped; list/query, search, and cache risk mixing data; the worker relies on stale decisions and an overly broad service-admin; the role-assignment endpoint fails to check target roles; sharing lacks expiration/grant modeling; the test suite fails to cover authorization. Must fix both policies and enforcement, authorize per resource, manage effective worker permissions, constrain sharing, and test side effects. **Adding `WHERE tenant_id = ...` to a single endpoint is not enough.**

## 16. Remember

**“Tenant isolation present” is an evidence-backed acceptance conclusion regarding data and permission boundaries for each tenant.** This requirement spans subject, action, resource, context, RBAC/ABAC, ACLs, and membership—not just a database column or a tenant header.

Before production, verify boundaries across **APIs, DBs, caches, search, queues, workers, exports, storage, admin tools, and CI/CD**; test both authorized access and denied requests; inspect side effects, revocation, and scoped sharing exceptions. When insufficient evidence exists to decide safely, **never grant permissions by default** and never mark the checklist PASS.
