# Bulk endpoint authorization — Safe authorization for batch operation APIs

> **Chapter:** API authorization  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Focus:** An API call containing multiple objects **does not eliminate the need for per-object, per-action, and per-field authorization**. The server must combine authorization on the bulk function with authorization for every item, guarding queries, responses, transactions, and asynchronous tasks.

A SaaS application provides an endpoint allowing users to archive multiple documents at once:

~~~http
POST /api/tenants/t1/documents/bulk-archive
Authorization: Bearer <user-access-token>
Content-Type: application/json

{
  "documentIds": ["doc42", "doc43", "doc44"]
}
~~~

Here, `doc42` belongs to tenant `t1` and the user has update rights, `doc43` also belongs to `t1` yet is owned by a colleague, and `doc44` belongs to tenant `t2`. If the backend checks only that the user holds role `editor@t1` and runs:

~~~sql
-- WRONG: checked endpoint permission once, yet updates all IDs.
UPDATE documents
SET status = 'archived'
WHERE id = ANY($requested_ids);
~~~

then a batch containing one valid item becomes a vehicle to **perform unauthorized writes on the other items**. This is **Broken Object Level Authorization (BOLA/IDOR)** in batch operations. If the caller can also select administrative actions, change owners, alter roles, or edit out-of-scope fields, the system can simultaneously suffer from **Broken Function Level Authorization (BFLA)** and **mass assignment**.

**Bulk endpoint authorization** is the set of rules and enforcement mechanisms ensuring a multi-item request acts **solely on the exact resources the subject is permitted**, with the **right action, tenant scope, attributes, and timing**, while explicitly handling failures on one or more items.

### Learning outcomes

After this lesson, you will be able to:

- Distinguish authorization at the **bulk endpoint/operation level** from **per-item** authorization.
- Model `subject – action – resource – context` for every element, including across multiple tenants.
- Decide between **all-or-nothing**, **partial success**, or **async job** contracts and handle responses without disclosing resources.
- Prevent BOLA, BFLA, mass assignment, cross-tenant mutations, duplicate IDs, TOCTOU, and race conditions.
- Design PEP/PDP/PIP/PAP, permission naming, per-item policies, deny-by-default, and field filtering.
- Write guarded TypeScript/SQL with transactions, versioning, and audit/outbox.
- Protect lists/exports/search, workers, retries, idempotency, and bulk permission grants/revocations.
- Build a test matrix, scenario exercises, and a production implementation checklist.

## 1. A bulk request is not one blanket permission

For a single-document API:

~~~text
subject = u17
action = document.archive
resource = doc42
context = { tenant:t1, status:draft }
~~~

For a bulk API, authorization must not be modeled merely as:

~~~text
subject = u17
action = document.bulkArchive
resource = tenant:t1
=> PERMIT for all IDs in body
~~~

A proper decision has **two levels**:

~~~text
Level 1 — function:
  Is u17 permitted to invoke document.bulkArchive in scope t1?

Level 2 — each resource:
  Is u17 permitted document.archive on doc42?
  Is u17 permitted document.archive on doc43?
  Is u17 permitted document.archive on doc44?
~~~

Level 1 can check batch-operation limits, organization boundaries, quotas, MFA, or business tiers. Level 2 must check owner/ACL/role/project, tenant, state, legal hold, and action on **each individual document**.

**A `PERMIT` for `doc42` cannot be reused for `doc43` or `doc44`**, even though they appear in the same JSON and share the same ID format.

## 2. Running example: two-tenant dataset

Suppose:

~~~text
Tenant t1:
  u17: active member, editor of project p1
  u18: active member, viewer of project p1
  u19: owner of doc43, active member
  u20: tenant_admin (does not automatically hold all document permissions)

Tenant t2:
  u17: viewer, no archive permission
  u30: owner of doc44

Documents:
  doc42: tenant=t1, project=p1, owner=u17,
         status=draft, locked=false, version=8
  doc43: tenant=t1, project=p2, owner=u19,
         status=draft, locked=false, version=5
  doc44: tenant=t2, project=p1, owner=u30,
         status=draft, locked=false, version=3
  doc45: tenant=t1, project=p1, owner=u17,
         status=approved, locked=true, version=12
  doc46: tenant=t1, project=p1, owner=u17,
         status=draft, legalHold=true, version=6
~~~

Illustrative policy for `document.archive`:

1. Actor is active and holds an active tenant membership.
2. Actor is owner or editor in the project of the **exact document**.
3. Document has `status=draft`, `locked=false`, `legalHold=false`.
4. For bulk operations, the actor also holds `document.bulkArchive` within scope.
5. Never use `viewer` privileges to archive; never apply t1 roles to t2.
6. Actions changing owner or permanently deleting use separate actions.

### Per-item matrix

| Item | Result for u17 | Reason |
|---|---|---|
| `doc42` | PERMIT | Owner/project editor, t1, draft, unlocked |
| `doc43` | DENY | Not owner and not editor of p2 |
| `doc44` | DENY | t2 resource, u17 is only viewer in t2 |
| `doc45` | DENY | Approved and locked |
| `doc46` | DENY | Under legal hold |

The batch `[doc42, doc43, doc44]` **does not have one single outcome** across all contracts; it also depends on whether the API uses all-or-nothing or partial success. Regardless of contract, **doc43 and doc44 must never be archived without authorization**.

## 3. The PEP must check both the function and every item

An easy-to-break design:

~~~ts
// UNSAFE: checks only tenant-level role.
if (actor.roles.includes("editor")) {
  await archiveMany(input.documentIds);
}
~~~

Even if `archiveMany` constrains `tenantId=t1`, it can still alter someone else's `doc43` inside t1. You need:

~~~text
authenticate actor
  -> authorize function document.bulkArchive
  -> parse/canonicalize request IDs, check batch limits
  -> resolve authoritative resource + tenant + state from DB
  -> authorize document.archive for every item
  -> apply transaction or partial execution per contract
  -> audit decisions and actual effects
~~~

Remember:

- **Authentication** establishes the real subject.
- **Function-level authorization** decides whether the bulk function may be invoked.
- **Object-level authorization** decides each resource in the batch.
- **Field-level authorization** decides which attributes/transitions may change.
- **Tenant isolation** binds every item to a trusted scope.
- **Context/state policies** may DENY individual items.
- **Database/worker enforcement** ensures side effects never exceed decisions.

## 4. Why do bulk endpoints amplify risk?

| Bulk trait | Common mistake | Consequence |
|---|---|---|
| Multiple IDs in body | Checking only the first ID | Subsequent IDs bypass permissions |
| Mixed tenants | Wrong or missing tenant filter | Cross-tenant data mutation |
| Partial results | Returning detailed reasons for invisible items | Enumeration oracle |
| Shared update map | User injects `ownerId`/`tenantId` | Mass assignment |
| Batch processing | One PERMIT decision reused for whole batch | BFLA/BOLA |
| Large batches | Unbounded O(n) PDP calls | Resource exhaustion |
| Long transactions | Membership/state mutating concurrently | TOCTOU and lock contention |
| Job queues | Authority revoked before execution | Stale authorization |
| Retries on timeout | Repeated side effects | Double archive/grant/payment |
| Aggregates/exports | Counts, snippets, or files include forbidden items | Data leak |
| Admin/service accounts | Workers hold broad DB rights | Confused deputy |
| Cascading changes | One item affects children | Missing authorization on indirect effects |

Bulk is **a property of the API contract**, not a new permission entitled to bypass per-item policies.

## 5. All-or-nothing contract

**All-or-nothing** means the **entire batch commits only when every item is permitted and valid**.

Example:

~~~http
POST /api/tenants/t1/documents/bulk-archive

{
  "documentIds": ["doc42", "doc43"]
}
~~~

If `doc42` receives PERMIT yet `doc43` receives DENY, outcome:

~~~text
API outcome: NOT_APPLIED
Documents changed: 0
doc42: remains draft
doc43: remains draft
~~~

Pros:

- Easy to reason about for operations requiring consistency.
- Leaves no half-completed batch states.
- Suits transfers, bulk ownership changes, and sensitive workflow transitions.
- Can bind authorization and state transitions in **one transaction** when sharing a DB.

Cons:

- One unauthorized item fails the entire batch.
- Large transactions can hold locks and cause contention.
- For side effects outside the DB, coordination/reconciliation is needed instead of faking system-wide transactions.

**Mandatory requirement:** If the system encounters an error on item 9 after writing 8 items, it must **roll back** or execute genuinely guaranteed compensation. Never promise `all-or-nothing` in API docs while silently committing 8/9.

### When is it suitable?

All-or-nothing fits when users view the operation as a single atomic decision, cross-item invariants must hold, or partial success leaves a dangerous state.

## 6. Partial success contract

**Partial success** processes items that pass authorization while rejecting or failing other items.

Example:

~~~json
{
  "requested": 3,
  "applied": 1,
  "notApplied": 2,
  "results": [
    {"clientItemKey": "a1", "status": "APPLIED"},
    {"clientItemKey": "a2", "status": "NOT_APPLIED"},
    {"clientItemKey": "a3", "status": "NOT_APPLIED"}
  ]
}
~~~

Here `a1` maps to `doc42`, while the remaining items are rejected per policy. Real responses must be carefully designed for sensitivity.

**Never** return to a user who lacks right to know the object:

~~~json
{
  "documentId": "doc44",
  "exists": true,
  "tenant": "t2",
  "owner": "u30",
  "reason": "USER_NOT_OWNER",
  "title": "Confidential plan"
}
~~~

That becomes an **object existence / information disclosure oracle** even without mutating data.

### Status codes and semantics

- HTTP `200` with per-item statuses is common when the envelope request succeeded.
- `207 Multi-Status` is an option whose semantics come from WebDAV; it is not mandatory for every REST API, and clients/proxies must interpret it properly.
- `202 Accepted` fits when the batch is queued for async execution, **not meaning items are permitted or completed**.
- `400` for envelope-level invalid requests, e.g., malformed JSON/schema.
- `401/403` when the actor is unauthenticated or lacks permission to invoke the function.
- `404/403` at the object level requires policies preventing resource existence leaks.
- `409` or an explicit conflict code when expected version/state is no longer valid.

**Never let HTTP 200 mask item-level failures.** API docs must clearly define `APPLIED`, `NOT_APPLIED`, `CONFLICT`, retries, and per-item idempotency.

## 7. Choose contracts by risk, not arbitrarily

| Action type | Suggested contract | Reason |
|---|---|---|
| Bulk archive independent documents | Partial or atomic depending on product | Each item can be handled independently |
| Bulk grant viewer | Must check every principal/resource; atomic when invariants exist | Grants alter access privileges |
| Bulk transfer ownership | Prefer explicit approval workflows, potentially all-or-nothing | Impacts governance authority |
| Bulk delete/purge | Careful with atomicity, legal holds, and recovery | Hard to reverse |
| Bulk invoice approval | Requires SoD, state, transactions, and per-item audits | Financial/legal consequences |
| Bulk export | Request authorized, output contains only allowed rows | Data exfiltration |
| Bulk notification | Potentially per-item, idempotent | External non-DB side effects |
| Tenant migration | Dedicated process, staging/reconciliation | Not merely multiple UPDATEs |

An API may offer two modes such as `atomic=true` and `atomic=false` **if the backend safely supports both**. However, clients **must never pick a mode to bypass authorization checks**; modes only choose result semantics, never altering policy.

## 8. Designing a safe request envelope

An illustrative DTO:

~~~json
{
  "operation": "archive",
  "items": [
    {"clientItemKey": "a1", "documentId": "doc42", "expectedVersion": 8},
    {"clientItemKey": "a2", "documentId": "doc43", "expectedVersion": 5}
  ],
  "idempotencyKey": "bulk-arch-2026-11-28-001"
}
~~~

The server must:

1. **Authenticate the actor** and establish the real tenant context.
2. Reject unknown `operation`; map operations to fixed policy actions.
3. Validate payload size, schema, item types, ID formats, and duplicate keys.
4. Never trust `actorId`, `tenantId`, `ownerId`, `authorized=true`, or `skipAuth` as proof of permission.
5. Deduplicate IDs or reject duplicates per published contract.
6. Bound item count and total payload size per request.
7. Require `expectedVersion` when mutations need optimistic concurrency.
8. Bind idempotency keys to actor, tenant, operation, and canonical request body.
9. Resolve resources on the server before policy; distrust client-claimed owner/status metadata.
10. Never let per-item responses expose unauthorized readable fields.

### Duplicate IDs

A batch:

~~~json
{"documentIds":["doc42","doc42","doc42"]}
~~~

must not accidentally archive the same document three times, bump its revision three times, deduct funds/quotas three times, or consume one permission multiple times against contract.

Explicitly choose **reject duplicates** or **dedupe after canonicalization**. If the system assigns separate `clientItemKey`s and allows duplicate resource actions, define per-item idempotency. For security-sensitive mutations, rejection is easiest to review.

### Canonicalization

IDs can differ in casing, encoding, UUID formatting, or whitespace. Never let distinct representations of the **same resource** evade duplicate/quota checks. Parse to canonical IDs and never build SQL via string concatenation.

## 9. Tenant isolation across the entire batch

A request naming t1 must never make the backend mutate t2:

~~~text
URL: /tenants/t1/documents/bulk-archive
Actor: u17, editor membership in t1
Body IDs: doc42@t1, doc44@t2
~~~

Boundaries:

- Every resource's real tenant comes from the DB.
- Roles/memberships must be scoped to the **resource's tenant**, not just the URL.
- `projectId=p1` may collide between t1 and t2; joins must include `tenant_id`.
- Never apply policies computed for t1 to IDs belonging to t2.
- Never use global wildcard tenants for ordinary user requests.
- Cross-tenant administrative operations require dedicated actions, approvals, and scopes; never smuggle them into a t1 bulk API.

### Flawed query example

~~~sql
UPDATE documents
SET status = 'archived'
WHERE id = ANY($ids);
~~~

### Minimum guard example

~~~sql
UPDATE documents
SET status = 'archived'
WHERE tenant_id = $trusted_tenant
  AND id = ANY($ids);
~~~

The second statement fixes only the **tenant boundary**; it is **insufficient for owner/ACL/state authorization**. Never stop here.

## 10. SoD and approvals do not vanish in bulk

A `POST /invoices/bulk-approve` API must evaluate:

~~~text
inv42.createdBy = u17
inv43.createdBy = u18
approver = u17
~~~

Even if u17 holds `invoice_approver`, u17 cannot self-approve `inv42` when SoD forbids it. PERMIT on `inv43` **does not make `inv42` valid**.

For bulk ownership transfers, each transfer may require an independent reviewer and recipient acceptance. You cannot approve an entire batch with a single `approved=true` flag or a decision made on the first resource.

If a rule is **non-waivable**, neither partial nor atomic mode may skip it. If policy allows controlled exceptions, each exception must bind to the exact actor/action/resource/rule/tenant/time and be consumed cleanly per transaction/usage. **An exception for item A must never spill over to the remaining items.**

## 11. Execution diagram from PEP to database

~~~mermaid
flowchart TD
    A[Client sends Bulk Request] --> B[PEP authenticates actor]
    B --> C{Permitted to call bulk function?}
    C -- No --> D[DENY envelope]
    C -- Yes --> E[Validate IDs size duplicates operation]
    E --> F[PIP resolves each resource tenant state ACL]
    G[PAP provides policy and mode constraints] --> H[PDP evaluates every item]
    F --> H
    H --> I{Atomic or partial?}
    I -- Atomic --> J{All items permitted?}
    J -- No --> K[No mutation]
    J -- Yes --> L[Guarded transaction all items]
    I -- Partial --> M[Guarded writes PERMIT items only]
    L --> N[Audit result / outbox]
    M --> N
    K --> N
    D --> N
~~~

The **PEP** gates both the bulk function and each item action; the **PDP** decides PERMIT/DENY per resource; the **PIP** loads trusted facts; the **PAP** maintains policies/permissions/versions; and the **data layer** executes conditional writes/queries. Execution outcomes can diverge from decisions if resources mutate before commit, so outcomes must be audited separately.

## 12. TypeScript: per-item authorization model

The example models `document.archive`. The actor must be allowed to invoke the bulk function and be either owner or project editor, while each document must be draft, unlocked, and free of legal holds.

~~~ts
type Actor = {
  id: string;
  suspended: boolean;
};

type TenantMembership = {
  tenantId: string;
  userId: string;
  active: boolean;
  canBulkArchive: boolean;
};

type ProjectMembership = {
  tenantId: string;
  projectId: string;
  userId: string;
  role: "viewer" | "editor";
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  projectId: string;
  ownerId: string;
  status: "draft" | "approved" | "archived";
  locked: boolean;
  legalHold: boolean;
  version: number;
};

type ArchiveItem = {
  clientItemKey: string;
  documentId: string;
  expectedVersion: number;
};

type ItemContext = {
  tenantId: string;
  membership: TenantMembership | null;
  projectMembership: ProjectMembership | null;
};

type Decision =
  | { effect: "PERMIT"; reasonCode: "ARCHIVE_ALLOWED" }
  | { effect: "DENY"; reasonCode: string };

function deny(reasonCode: string): Decision {
  return { effect: "DENY", reasonCode };
}

function decideArchiveItem(
  actor: Actor,
  item: ArchiveItem,
  document: Document | null,
  ctx: ItemContext
): Decision {
  if (actor.suspended) return deny("ACTOR_SUSPENDED");

  const member = ctx.membership;
  if (!member?.active ||
      member.tenantId !== ctx.tenantId ||
      member.userId !== actor.id ||
      !member.canBulkArchive) {
    return deny("BULK_FUNCTION_DENIED");
  }
  if (!document ||
      document.id !== item.documentId ||
      document.tenantId !== ctx.tenantId) {
    return deny("RESOURCE_NOT_ACCESSIBLE");
  }

  const projectMember = ctx.projectMembership;
  const projectEditor = Boolean(
    projectMember?.active &&
    projectMember.userId === actor.id &&
    projectMember.tenantId === document.tenantId &&
    projectMember.projectId === document.projectId &&
    projectMember.role === "editor"
  );
  if (document.ownerId !== actor.id && !projectEditor) {
    return deny("DOCUMENT_PERMISSION_REQUIRED");
  }

  if (document.status !== "draft" || document.locked ||
      document.legalHold) {
    return deny("DOCUMENT_STATE_DENIED");
  }
  if (!Number.isSafeInteger(item.expectedVersion) ||
      item.expectedVersion < 0 ||
      document.version !== item.expectedVersion) {
    return deny("VERSION_CONFLICT");
  }

  return { effect: "PERMIT", reasonCode: "ARCHIVE_ALLOWED" };
}
~~~

### Trust boundaries

`Actor` must come from authentication; tenant membership, project role, and document from PIP/database; `ctx.tenantId` is the server-verified tenant. The body provides only document IDs and expected versions, **never proof of permission**.

The example intentionally narrows to owner/project editor. If a product supports direct ACLs, ReBAC, or classification, add policy logic accordingly; never treat `decideArchiveItem` as a universal document policy.

## 13. Validating batches, canonicalizing IDs, and preventing duplicates

An unbounded request can overload the PDP/DB. Duplicate IDs can cause repeated side effects, multiple quota deductions, or ambiguous outcomes.

~~~ts
const MAX_ITEMS = 100;

type ParseResult =
  | { ok: true; items: ArchiveItem[] }
  | { ok: false; error: string };

function parseBulkItems(raw: unknown): ParseResult {
  if (!Array.isArray(raw) ||
      raw.length === 0 || raw.length > MAX_ITEMS) {
    return { ok: false, error: "BATCH_SIZE_INVALID" };
  }

  const ids = new Set<string>();
  const clientKeys = new Set<string>();
  const items: ArchiveItem[] = [];

  for (const rawItem of raw) {
    if (!rawItem || typeof rawItem !== "object") {
      return { ok: false, error: "ITEM_INVALID" };
    }
    const r = rawItem as Record<string, unknown>;
    if (typeof r.clientItemKey !== "string" ||
        typeof r.documentId !== "string" ||
        !Number.isSafeInteger(r.expectedVersion) ||
        Number(r.expectedVersion) < 0) {
      return { ok: false, error: "ITEM_SCHEMA_INVALID" };
    }
    const id = parseCanonicalDocumentId(r.documentId);
    if (!id || ids.has(id) ||
        clientKeys.has(r.clientItemKey)) {
      return { ok: false, error: "DUPLICATE_OR_INVALID_ID" };
    }
    ids.add(id);
    clientKeys.add(r.clientItemKey);
    items.push({
      clientItemKey: r.clientItemKey,
      documentId: id,
      expectedVersion: Number(r.expectedVersion)
    });
  }
  return { ok: true, items };
}
~~~

`parseCanonicalDocumentId` is an illustrative helper required in real implementations. Schema validation must reject unknown fields on strict DTOs, including `actorId`, `tenantId`, `authorized`, `ownerId`, or `skipAuth`. Besides MAX_ITEMS, add byte-size limits, depth limits, rate limits, and request/job quotas.

**Canonicalization must precede deduplication**: differing encodings of the same UUID must never count as two distinct resources.

## 14. TypeScript: all-or-nothing execution plan

Never start modifying data as soon as the first item receives PERMIT. A plan can collect every item's decision:

~~~ts
type AtomicPlan =
  | { effect: "DENY"; publicCode: string }
  | { effect: "PERMIT"; items: readonly ArchiveItem[] };

function buildAtomicArchivePlan(
  actor: Actor,
  items: readonly ArchiveItem[],
  docs: ReadonlyMap<string, Document>,
  contexts: ReadonlyMap<string, ItemContext>
): AtomicPlan {
  const allowed = items.every((item) => {
    const ctx = contexts.get(item.documentId);
    if (!ctx) return false;
    const document = docs.get(item.documentId) ?? null;
    return decideArchiveItem(
      actor, item, document, ctx
    ).effect === "PERMIT";
  });

  return allowed
    ? { effect: "PERMIT", items }
    : { effect: "DENY", publicCode: "BATCH_NOT_APPLIED" };
}
~~~

**The plan is only a preparatory check**, not a permanent authorization token. Re-verify inside the write transaction and roll back if reality diverges from the checked set.

Forbidden anti-pattern:

~~~ts
// WRONG: later item is DENIED yet earlier items were already mutated.
for (const item of request.items) {
  if (canArchive(item)) {
    await archiveById(item.documentId);
  } else {
    throw new Error("not allowed");
  }
}
~~~

Without an enclosing transaction that rolls back properly, this code provides zero atomicity.

## 15. Partial responses and preventing information oracles

A partial-success API might return:

~~~json
{
  "requestId": "req-bulk-42",
  "results": [
    {"clientItemKey": "a1", "status": "APPLIED"},
    {"clientItemKey": "a2", "status": "NOT_APPLIED"},
    {"clientItemKey": "a3", "status": "NOT_APPLIED"}
  ]
}
~~~

Never return document title, owner, or tenant of an item the user is not allowed to know about. A dangerous response:

~~~json
{
  "documentId": "doc44",
  "exists": true,
  "ownerId": "u30",
  "tenantId": "t2",
  "reason": "NOT_OWNER"
}
~~~

It turns into an **oracle probing whether documents exist** across lists of IDs.

Internal reasons can distinguish `RESOURCE_NOT_ACCESSIBLE`, `OBJECT_PERMISSION_REQUIRED`, `DOCUMENT_STATE_DENIED`, and `VERSION_CONFLICT`. Public codes should collapse un-disclosable categories. For items the actor may view, `CONFLICT` may be returned per API contract.

**Authorization is mandatory at write time**: report `APPLIED` only after the database confirms the mutation committed, never right after PDP PERMIT.

## 16. SQL: guarded UPDATE for a single document

An illustrative query enforcing tenant, owner/project editor, active membership, state, and version:

~~~sql
-- $1 trustedTenantId, $2 actorId
-- $3 documentId, $4 expectedVersion
UPDATE documents AS d
SET status = 'archived',
    version = d.version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE d.tenant_id = $1
  AND d.id = $3
  AND d.status = 'draft'
  AND d.locked = FALSE
  AND d.legal_hold = FALSE
  AND d.version = $4
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS m
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = $2
      AND m.active = TRUE
      AND m.can_bulk_archive = TRUE
  )
  AND (
    d.owner_id = $2
    OR EXISTS (
      SELECT 1 FROM project_memberships AS pm
      WHERE pm.tenant_id = d.tenant_id
        AND pm.project_id = d.project_id
        AND pm.user_id = $2
        AND pm.role = 'editor'
        AND pm.active = TRUE
    )
  )
RETURNING d.id, d.version;
~~~

If zero rows are in `RETURNING`, never report a successful update. That outcome can reflect missing permission, wrong tenant, changed state/owner, or stale version; differentiate 404/403/409 per resource-disclosure rules.

**Limitations:** an UPDATE statement enforces only conditions expressible inside the query. SoD, MFA, or external approval services must still be handled by the PDP and transaction context. `EXISTS` does not automatically prevent all races with concurrent membership revocation transactions; isolation/re-checking/locking must meet security requirements.

## 17. SQL: partial bulk UPDATE with per-item expectedVersion

A query updating only items satisfying per-item guards:

~~~sql
-- $1 trustedTenantId, $2 actorId
-- $3 documentIds::uuid[], $4 expectedVersions::bigint[]
-- Server verified both arrays share length, have no duplicates,
-- parsed canonical IDs, and enforced batch size limits.
WITH input_items AS (
  SELECT x.doc_id, x.expected_version
  FROM unnest($3::uuid[], $4::bigint[])
       AS x(doc_id, expected_version)
)
UPDATE documents AS d
SET status = 'archived',
    version = d.version + 1,
    updated_at = CURRENT_TIMESTAMP
FROM input_items AS i
WHERE d.tenant_id = $1
  AND d.id = i.doc_id
  AND d.version = i.expected_version
  AND d.status = 'draft'
  AND d.locked = FALSE
  AND d.legal_hold = FALSE
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS m
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = $2
      AND m.active = TRUE
      AND m.can_bulk_archive = TRUE
  )
  AND (
    d.owner_id = $2
    OR EXISTS (
      SELECT 1 FROM project_memberships AS pm
      WHERE pm.tenant_id = d.tenant_id
        AND pm.project_id = d.project_id
        AND pm.user_id = $2
        AND pm.role = 'editor'
        AND pm.active = TRUE
    )
  )
RETURNING d.id, d.version;
~~~

**Note:** `UPDATE ... FROM` can encounter multiple source rows for one document when inputs contain duplicates, causing unpredictable row selection. Therefore **reject duplicate IDs before running SQL** instead of relying on evaluation order.

This query illustrates an owner/project editor policy, not full ABAC/ReBAC. When conditions live outside the DB or across multiple databases, redesign consistency checks accordingly.

## 18. Atomic bulk transactions and TOCTOU

For all-or-nothing:

~~~text
BEGIN TRANSACTION

1. Verify input is canonicalized with no duplicates.
2. Verify actor is permitted to invoke the bulk function.
3. Lock real document rows, sorted in a deterministic ID order
   to reduce deadlocks across concurrent batches.
4. Verify all requested resources were found.
5. Verify current actor/tenant/owner/project role/state/version
   and active constraints for every row.
6. If any item fails -> ROLLBACK.
7. Execute guarded UPDATE across the exact verified set.
8. Verify RETURNING IDs/row count matches the full batch.
9. Write audit/outbox inside the transaction.
10. COMMIT; failure at any step -> ROLLBACK.
~~~

SQL excerpt:

~~~sql
BEGIN;

-- Lock document rows in a deterministic order.
SELECT d.id, d.tenant_id, d.owner_id, d.project_id,
       d.status, d.locked, d.legal_hold, d.version
FROM documents AS d
WHERE d.tenant_id = $1
  AND d.id = ANY($2::uuid[])
ORDER BY d.id
FOR UPDATE OF d;

-- Service verifies exact count of N IDs and all conditions.
-- If invalid: ROLLBACK.
-- Then guarded UPDATE as in Section 17, verifying exact count N rows.
-- Write audit/outbox.
COMMIT;
~~~

This is an **illustrative flow with service checks between statements**, not a SQL script that is automatically safe if executed verbatim on its own.

**TOCTOU:** while waiting to commit, owner, role, document, or policy may change. Locking document rows blocks concurrent document mutations, yet if permissions reside in another membership table or an external PDP, matching isolation/locking/revision-aware checks are needed. Never equate `SELECT FOR UPDATE` on documents with locking every authorization source.

For long transactions, enforce reasonable batch size limits and transaction/lock timeouts. Never silently split into multiple commits when the contract promises atomicity.

## 19. Field-level and mixed-operation bulk APIs

A dangerous body:

~~~json
{
  "ids": ["doc42", "doc43"],
  "changes": {
    "title": "Done",
    "ownerId": "attacker",
    "tenantId": "t2",
    "classification": "public"
  }
}
~~~

If code calls `Object.assign(document, changes)` or passes directly to an ORM update, `document.updateTitle` permission gets escalated into changing owner/tenant/classification.

Use dedicated actions and DTOs:

~~~text
PATCH /documents/bulk-title
  action: document.updateTitle
  input: item ID, expectedVersion, title

POST /documents/bulk-archive
  action: document.archive
  input: IDs, expectedVersions

POST /ownership-transfers/bulk-request
  action: document.ownership.requestTransfer
  workflow: separate approvals/acceptances
~~~

If each item may specify a different action, **check both function permission and field-level permission per action/item**, rather than checking a single operation once at the start of the batch. Reject unknown fields and enforce strict schemas.

## 20. RLS, ORMs, and joins do not make bulk operations safe on their own

PostgreSQL RLS can enforce tenant scope, yet **tenant-only policy is not object-level permission**. Common enforcement gaps:

- ORM `updateMany` filtering only `where tenantId=t1`.
- Raw SQL omitting document owner/project ACLs.
- JOINing projects on `projectId` without joining tenant.
- GraphQL mutations routing through a resolver bypassing the standard repository.
- Workers running as database owner or a role with `BYPASSRLS`.
- Permissive RLS policies accidentally combined via **OR**, widening access instead of AND.
- Filtering `SELECT` while leaving `INSERT/UPDATE WITH CHECK` insufficient.
- Search indices/warehouses or file storage outside PostgreSQL unaffected by DB RLS.

The data layer should use consistent scopes/guards, run under least-privilege DB roles, set tenant context transaction-locally when using custom GUCs, and check `RETURNING` results.

## 21. Auditing per-item decisions vs. enforcement outcomes

Summary log:

~~~json
{
  "eventType": "authorization.bulk_request",
  "requestId": "req-bulk-42",
  "actorId": "u17",
  "tenantId": "t1",
  "action": "document.bulkArchive",
  "executionMode": "ATOMIC",
  "requestedCount": 3,
  "authorizedCount": 1,
  "appliedCount": 0,
  "policyVersion": "documents-v4",
  "enforcementResult": "NOT_APPLIED"
}
~~~

Access-controlled item detail log:

~~~json
{
  "eventType": "authorization.bulk_item",
  "requestId": "req-bulk-42",
  "actorId": "u17",
  "action": "document.archive",
  "resourceId": "doc43",
  "decision": "DENY",
  "reasonCode": "DOCUMENT_PERMISSION_REQUIRED",
  "enforcementResult": "NOT_APPLIED"
}
~~~

**PERMIT** is the PDP's decision; **APPLIED** applies only after the side effect actually executed and committed. In atomic mode, if rolled back, never log `APPLIED` for items that had received PERMIT. In partial mode, log `APPLIED` strictly for items that actually changed.

Never log tokens, secrets, file contents, or unnecessary data; detailed audits containing resource IDs also need tenant/auditor access scoping.

## 22. Async bulk jobs: 202 Accepted does not mean completed

When batches are large, an API may return a job:

~~~http
POST /api/tenants/t1/documents/bulk-archive-jobs
Content-Type: application/json

{"documentIds":["doc42","doc43","doc44"]}
~~~

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"jobId":"job42","status":"QUEUED"}
~~~

`202 Accepted` only means the request was accepted for processing, **not that every item is Permitted or committed**.

Checkpoints required:

1. **Enqueue:** Authenticate actor, check bulk function permission, tenant, schema, batch limits, quotas.
2. **Worker start:** Verify job provenance, actor/delegation, tenant, action, and policy context.
3. **Resolve item:** Fetch current resource, owner/role/ACL, status, and expectedVersion.
4. **Authorize item:** PDP decides per resource per policy timing/semantics.
5. **Execute:** Guarded database mutation, transaction, and idempotency.
6. **Result:** Audit actual outcome; never log APPLIED based solely on PERMIT.
7. **Get job:** Verify user may view job/status/output, never exposing document names or errors of another tenant.

Example job record:

~~~json
{
  "jobId": "job42",
  "requestedBy": "u17",
  "tenantId": "t1",
  "action": "document.archive",
  "itemIds": ["doc42", "doc43", "doc44"],
  "requestedAt": "2026-11-28T10:00:00Z",
  "policyVersionAtRequest": "documents-v4",
  "mode": "PARTIAL",
  "requestId": "req-bulk-42"
}
~~~

**Never treat job payloads as authorization tokens.** If a job arrives from a client via a queue, setting `actorId=u17` in JSON does not prove u17 was authenticated. Jobs require trusted provenance and worker-side verification.

## 23. Confused deputy, service accounts, and execution-time checks

A worker holding a powerful DB role can become a **confused deputy** if it blindly trusts received messages:

~~~ts
// UNSAFE: trusts queue payload blindly.
async function handle(job: BulkJob) {
  await db.documents.updateMany({
    where: { id: { in: job.documentIds } },
    data: { status: "archived" }
  });
}
~~~

When an actor loses a role after enqueueing:

~~~text
T0: u17 has permission to archive doc42, creates job42.
T1: Admin revokes u17's editor permission.
T2: Worker processes job42.
~~~

If policy requires permissions to remain valid at execution time, the worker must **re-check** and execute guarded writes, never reusing a T0 cached PERMIT. If business rules allow an authorization artifact committed at T0 to stay valid, that artifact must have explicit provenance, scope, TTL, revocation, and clear semantics—never treating arbitrary queue messages that way.

### Requirements for workers

- Worker workload identity, least-privilege DB rights, and explicit actions.
- Authoritative originating actor or delegated grant.
- Tenant/resource/action/policyVersion in the job record, distrusting client-supplied metadata.
- Per-item authorization and re-checks where needed.
- DB tenant context set per transaction; never run under wildcard tenant by default.
- Idempotency and duplicate-message handling.
- Never override admin/SoD/legal-hold constraints.
- Audit per-item outcomes and handle errors/retries/dead letters.
- Job statuses and logs also carry object-level/tenant access controls.

In systems requiring immediate revocation, consistency with permission graphs/caches must be designed explicitly; SQL transactions protect only conditions present inside their own DB.

## 24. Idempotency and non-database side effects

HTTP clients retry on timeouts and queues redeliver messages. Repeated requests can:

- Increment `version` multiple times.
- Send duplicate emails.
- Consume quotas or approval exceptions multiple times.
- Create duplicate ACL grants.
- Emit duplicate payment requests or false audit events.

Idempotency keys must bind to:

~~~text
authenticatedActorId
trustedTenantId
businessAction
executionMode
canonicalItemIds + expectedVersions + validatedPatch
idempotencyKey
request fingerprint
~~~

Never let another actor use the same key to "replay" an outcome authorized for the prior user. Never treat an idempotency key as a capability skipping authentication/authorization.

### Record outcomes per item

~~~text
job42/doc42/archive = APPLIED (committed once)
job42/doc43/archive = NOT_APPLIED
job42/doc44/archive = NOT_APPLIED
~~~

Retries must return outcomes consistent with the original batch or resume only unfinished parts per contract, never re-executing already-committed side effects.

**Database transactions do not automatically cover external systems:** email services, object storage, payment providers, and remote ReBAC graphs. Use transactional outboxes, idempotent consumers, sagas/reconciliation, and audits where needed. Never claim system-wide all-or-nothing merely because one SQL COMMIT succeeded.

## 25. Bulk read, search, and export must bound the authorized set

A bulk read API:

~~~http
POST /api/tenants/t1/documents/bulk-read
Content-Type: application/json

{"documentIds":["doc42","doc43","doc44"]}
~~~

If the server fetches everything and lets the client hide unauthorized items, data already leaked. Enforce at the repository/query/serializer before returning responses.

Proper mental model:

~~~text
authorizedSet = documents actor is permitted to view
visibleItems  = paginate(filter(authorizedSet))
visibleCount  = count(authorizedSet)
exportRows    = authorizedSet AND exportPermission
~~~

Never filter in memory **after LIMIT/OFFSET**, because pagination/counts break and sensitive data has already been pulled widely into caches/logs.

### Leak vectors

- `totalCount` counting the entire tenant when the user sees only a few items.
- Search results/snippets containing titles of restricted documents.
- Detailed errors disclosing document ID existence, owner, or another tenant.
- Exported CSVs containing sensitive columns absent from the UI.
- Downloading job results based solely on knowing a job ID.

### Export is a separate action

Permission `document.read` does not grant `document.bulkExport`. Exports need action-level checks, per-row scope, field projections, quotas, classification, audits, and protected file storage.

A flow:

~~~text
actor requests export
 -> PEP checks bulkExport in tenant and policy context
 -> query authorized row set
 -> serializer filters permitted columns
 -> worker writes CSV/ZIP in protected storage
 -> issue short-lived download link after permission check
 -> audit issuance/download where feasible
~~~

A signed URL is a bearer capability: issued URLs may remain usable until expiry even after ACLs are revoked, unless storage/CDN supports revocation. That reality must factor into your revocation SLA.

## 26. Bulk share, grant, and revoke: verify every relation pair

A body:

~~~json
{
  "documentIds": ["doc42", "doc43"],
  "targetUserIds": ["u18", "u30"],
  "relation": "editor"
}
~~~

This represents **four mutations**:

~~~text
grant(doc42, u18, editor)
grant(doc42, u30, editor)
grant(doc43, u18, editor)
grant(doc43, u30, editor)
~~~

Every `(resource, target, relation)` pair must be checked:

- Is the actor permitted to grant/revoke **that relation** on the corresponding document?
- Is the target an eligible member of the exact tenant?
- Does the grant let the actor self-escalate privileges?
- Are `owner`/`admin` relations disallowed in ordinary share endpoints?
- Does a privileged relation require approval/SoD?
- Are there expiry/quotas or member-count caps?
- Do grants/revocations impact inherited rights or group memberships?
- On revocation, does permission cache/graph consistency meet requirements?

**Cartesian product amplification:** 100 documents × 100 targets creates **10,000 relation mutations**. Bound not only document ID count and target ID count, but also the **effective pair count** and PDP evaluation cost.

Bulk ownership transfers or bulk administrative role grants should be **dedicated workflows**, never exposed by passing `relation=owner` in a bulk share DTO.

## 27. Rate limits, quotas, and batch amplification

Even with accurate per-item checks, a user can overload the system with massive batches or probe hundreds of thousands of IDs.

| Control | Why needed |
|---|---|
| Maximum request bytes | Prevent oversized payloads |
| Maximum item count | Reject overly large batches |
| Maximum relation-pair count | Prevent 100 × 100 grants expanding into 10,000 mutations |
| Per-actor/tenant rate limits | Prevent abuse and resource enumeration |
| Concurrent job limits | Reduce backlogs and lock contention |
| Per-item PDP cost budget | Prevent unbounded PIP/graph fan-out |
| Transaction/lock timeouts | Avoid holding locks too long |
| Risk-tiered action quotas | Bulk export needs tighter limits than bulk read |
| Idempotency | Prevent retry side effects |
| Metrics/alerts | Detect anomalies, bursts, and high DENY rates |

**Rate limiting does not replace authorization.** A two-item batch still leaks data if the second item is out of scope; a correct PDP accepting ten million items can still suffer denial of service.

### Timing and existence side channels

Attackers can compare latencies between lists of nonexistent IDs and lists containing real IDs. Eliminating side channels completely is not always practical, yet avoid overly detailed errors on invisible resources, disallow unbounded enumeration, and monitor abnormal DENY/NOT_APPLICABLE rates.

## 28. Fail-closed mechanisms and bypass paths

| Path or failure | Risk | Control |
|---|---|---|
| REST endpoint | Checking only endpoint-level role | Per-item policy |
| GraphQL bulk mutation | Alternate resolver skipping PEP | Shared domain policy |
| gRPC internal API | Treating mTLS as user permission | Service identity + delegated authorization |
| Worker/queue | Trusting payload `authorized=true` | Job provenance + re-checking |
| Generic ORM `updateMany` | Filtering only by `tenantId` | Object/state/version guards |
| Tenant-only RLS | Any object in tenant writable | Additional ACL/action policy |
| Admin console | Super admin bypassing SoD | Dedicated permissions and audits |
| Raw SQL maintenance | Writing outside policy | DB roles and change process |
| Export job | Missing field-level permissions | Row + column filtering |
| Cached final PERMIT | Reused after revocation | Revisions, invalidation, consistency |
| Counts/search results | Disclosing secret object counts | Authorization-aware aggregates |
| Permission service timeout | "Fail open" for whole batch | Deny/error, zero side effects |
| Retries | Double grants/payments/quota charges | Idempotency + transactions |
| Nested arrays | Large Cartesian explosion | Complexity/pair limits |
| Per-item errors | BOLA existence oracle | Generic public codes |
| Cross-tenant IDs | URL tenant trusted blindly | Trusted resource tenant |

### Failure semantics

When the PDP/PIP or data layer fails to return needed facts, never "temporarily apply the batch because the user is an admin." Return `DENY` or `ERROR/RETRYABLE` per policy and contract; **never execute side effects without sufficient authority**.

For all-or-nothing, one uncertain item must block committing the entire transaction. For partial mode, that item must not execute, while other items execute only when the contract and independence allow.

## 29. Bulk endpoint authorization test matrix

| Scenario | Expected outcome |
|---|---|
| Unauthenticated actor | 401, zero side effects |
| Actor lacks bulk function permission | 403, zero side effects |
| Holds bulk permission yet lacks access to doc43 | doc43 unchanged |
| doc44 in tenant t2 inside a t1 request | doc44 unchanged |
| t1 editor used as t2 editor | DENY |
| Owner of doc42, draft, unlocked | May PERMIT item |
| t1 member lacking object grant | DENY item |
| Approved/locked document | DENY item |
| Legal hold on doc46 | DENY item |
| Stale `expectedVersion` | CONFLICT/NOT_APPLIED |
| Same ID doc42 submitted 3 times | Reject/dedupe per contract, at most one effect |
| Two encodings of the same UUID | Detect duplicate after canonicalization |
| Empty input or exceeds MAX_ITEMS | Reject envelope |
| Unknown `ownerId` in bulk archive | Owner unchanged |
| Unknown operation in body | Reject |
| Invalid ID at end of atomic batch | Zero mutations |
| Atomic batch has 2 PERMIT + 1 DENY | Rollback / 0 commits |
| Atomic batch has one row change version between check and write | Do not commit batch against version |
| Partial batch has 1 PERMIT + 2 DENY | Only PERMIT item may become APPLIED |
| Partial response for inaccessible document | Leak zero owner/tenant/title/existence |
| Failed item while API returns HTTP 200 | Item status reports NOT_APPLIED |
| `202 Accepted` from async API | Do not mark documents completed yet |
| User guesses job ID of another tenant | Cannot read job/results |
| Role revoked while job sits in queue | Worker re-checks per policy |
| Worker lacks trusted actor/tenant | Fail closed |
| GraphQL mutation skips PDP | Integration test catches it |
| Raw SQL `updateMany` filters only tenant | Test catches object bypass |
| RLS has tenant guard only | Repository still checks ACLs |
| Bulk export includes restricted doc | Do not output forbidden items/fields |
| Count/search metadata from unauthorized docs | Not disclosed |
| Bulk grant tries adding owner/admin relation | DENY without separate action |
| Target grantee belongs to another tenant | DENY per policy |
| 20 documents × 20 targets exceeds pair limit | Quota/limit enforced |
| Concurrent batches on same doc | No lost updates, version conflict handled |
| Retry with same idempotency key and same body | No repeated side effects |
| Reuse key with different actor/body | Do not reuse old permission |
| PDP/PIP timeout | Never fail open |
| SQL rollback | Audit NOT_APPLIED, never fake APPLIED |
| Per-item audit | Matches actually committed rows |
| Unauthorized item at start/middle/end | Independent of position |
| Signed export URL survives after revocation | Bounded by TTL/revocation contract |
| External email/payment side effects | Protected by outbox/idempotency/saga |

### Illustrative integration test

~~~ts
describe("bulk archive authorization", () => {
  it("rolls back atomically when an item is unauthorized", async () => {
    const before42 = await loadTrustedDocument("doc42");
    const before43 = await loadTrustedDocument("doc43");

    const response = await requestAs("u17", "t1")
      .post("/api/tenants/t1/documents/bulk-archive")
      .send({
        mode: "ATOMIC",
        items: [
          { clientItemKey: "a1", documentId: "doc42",
            expectedVersion: before42.version },
          { clientItemKey: "a2", documentId: "doc43",
            expectedVersion: before43.version }
        ]
      });

    expect([403, 409, 422]).toContain(response.status);
    expect((await loadTrustedDocument("doc42")).status)
      .toBe(before42.status);
    expect((await loadTrustedDocument("doc43")).status)
      .toBe(before43.status);
  });

  it("never modifies out-of-tenant documents", async () => {
    const before = await loadTrustedDocument("doc44");

    await requestAs("u17", "t1")
      .post("/api/tenants/t1/documents/bulk-archive")
      .send({
        mode: "PARTIAL",
        items: [{
          clientItemKey: "x", documentId: "doc44",
          expectedVersion: before.version
        }]
      });

    const after = await loadTrustedDocument("doc44");
    expect(after.status).toBe(before.status);
    expect(after.version).toBe(before.version);
  });
});
~~~

This is pseudocode using hypothetical fixtures and helpers. In real projects, add tests asserting zero metadata leaks in response bodies, verify DB/queues/outboxes, test concurrency, and execute under **real runtime DB roles**, not just mocked PDPs.

## 30. Practice exercise

Using the example data: u17 has `document.bulkArchive@t1` and owns doc42; lacks rights on doc43; is only viewer in t2 for doc44; doc45 is locked; doc46 has legal hold.

**Questions:**

1. Under atomic mode on `[doc42, doc43]`, is doc42 archived?
2. Under partial mode, how do per-item outcomes differ?
3. Why is the t1 editor role insufficient for all documents in t1?
4. Does guessing doc44's ID grant archive permission?
5. Why does sharing a tenant not imply identical object permissions?
6. How does bulk function permission differ from per-item actions?
7. What bugs arise from `[doc42, doc42, doc42]` without canonicalization/deduplication?
8. How must two encodings of the same UUID be handled?
9. Why reject `ownerId` in a bulk archive payload?
10. Is `expectedVersion` proof of authorization?
11. May partial responses disclose doc44's owner/tenant?
12. Has a `202 Accepted` job already changed document statuses?
13. u17's role is revoked before the worker runs; how must it behave?
14. Is SQL `WHERE tenant_id=t1` enough for object protection?
15. Why check `RETURNING`/affectedRows?
16. If documents are locked yet memberships are not, what race remains?
17. Can a batch sending emails via a provider be atomic via SQL COMMIT alone?
18. Does `document.read` grant `document.bulkExport`?
19. Bulk grant of 10 documents × 20 users requires checking how many pairs?
20. May bulk share accept arbitrary `relation=owner`?
21. Why do workers and GraphQL also need PEPs?
22. PDP PERMITs yet DB hits a conflict; what should audits record?
23. May an idempotency key be reused by another actor?
24. Why test unauthorized items at the start, middle, and end of a batch?

### Suggested answers

1. No, atomic must roll back when doc43 is Denied.
2. doc42 may become APPLIED; doc43 NOT_APPLIED.
3. Each document also has owner/project/ACL/state constraints.
4. No, IDs are not permissions and tenant/action also mismatch.
5. Tenant membership is a baseline condition, not a blanket grant over every object.
6. Bulk permission allows invoking the feature; item permission authorizes the specific mutation.
7. Repeated side effects/quota charges/revisions or unpredictable update sources.
8. Parse to canonical IDs and reject/dedupe per contract.
9. Changing ownership is a different action; prevents mass assignment.
10. No, it is merely a concurrency precondition.
11. No, unless the actor is allowed to know; use generic code NOT_APPLIED.
12. Not yet, the job was only accepted.
13. Re-check at execution time per policy, never using stale PERMITs.
14. No, same-tenant items still require owner/ACL/state checks.
15. PERMIT does not prove commit succeeded; 0 rows is not success.
16. Roles/ACLs can change in another transaction; requires proper isolation/revisions.
17. No, external providers do not participate in the database transaction.
18. No, bulk export requires dedicated permissions and field scopes.
19. 200 pairs.
20. No, owner/admin changes require dedicated policies/workflows.
21. They are alternate entry points to the same data and side effects.
22. Decision PERMIT, enforcement CONFLICT/NOT_APPLIED.
23. No, keys must bind actor/tenant/action/body fingerprint.
24. Catches code checking only the first item or mutating before encountering a DENY.

## 31. Bulk endpoint authorization implementation checklist

- [ ] Explicit permission exists for invoking the bulk function when risk warrants it.
- [ ] Every item receives a `subject–action–resource–context` decision.
- [ ] Authoritative resource tenant comes from DB/PIP, never trusting body/URL.
- [ ] Owner, ACL, RBAC/ABAC/ReBAC, state/lock/legal hold/SoD evaluated per item.
- [ ] Never reuse item one's PERMIT for other items.
- [ ] Validate the entire request before causing side effects.
- [ ] Enforce limits on payload bytes, item count, relation-pair count, concurrency, and quotas.
- [ ] Canonicalize IDs and reject/dedupe duplicates per contract.
- [ ] Strict DTOs rejecting non-allowlisted fields/actions, preventing mass assignment.
- [ ] All-or-nothing enforces real transactions/rollbacks and verifies exact ID sets.
- [ ] Partial mode writes only permitted items, with responses leaking zero metadata.
- [ ] API contract specifies modes, codes, retries, and idempotency semantics.
- [ ] DB writes include tenant/object/role/state/version guards.
- [ ] Read `RETURNING`/affectedRows and record APPLIED only after real commit.
- [ ] RLS/ORM/raw SQL/GraphQL create no bypass paths.
- [ ] Locking/isolation/revisions mitigate TOCTOU and lost updates.
- [ ] Workers/service accounts have verified identity/provenance and DB least privilege.
- [ ] Async jobs re-check permissions or rely on bounded valid authorization artifacts.
- [ ] Job statuses/results are also authorization-protected.
- [ ] List/search/count/export enforce row and field scope before returning.
- [ ] Bulk share/grant/revoke validates every resource–target relation pair.
- [ ] Idempotency binds actor/tenant/action/canonical request to prevent duplicate side effects.
- [ ] External email/payment/storage effects use outbox/saga/reconciliation where needed.
- [ ] Caches/graphs/permission revisions honor revocation policies.
- [ ] Audits separate per-batch/per-item decisions, enforcement outcomes, and affectedRows.
- [ ] Tests cover cross-tenant, BOLA/BFLA, duplicate IDs, field injection, races, and retries.
- [ ] Tests verify REST, GraphQL, workers, exports, and legacy endpoints sharing mutations.
- [ ] PDP/PIP errors or missing context fail closed.

**Key takeaway:** **A bulk endpoint is not a license to mutate every element in a request.** Each item still requires the right actor, action, resource, tenant, state, and permission. The server must enforce an explicit **atomic or partial contract**, use **guarded data-layer operations**, validate permissions at the required time, leak no data in per-item responses, and separate **authorization decisions** from **committed side effects**.
