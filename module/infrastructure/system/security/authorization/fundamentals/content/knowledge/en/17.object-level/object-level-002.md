# Object Ownership Checks — Verifying Ownership per Object

## Learning Objectives

After this lesson, learners can:

1. Explain **object ownership** in authorization, distinguishing `ownerId` from `createdBy`, role, tenant, sharing permissions, and caller identity.
2. Identify **Broken Object Level Authorization (BOLA)** vulnerabilities, often called **IDOR** in direct ID-access scenarios, and explain why being logged in or holding a role is insufficient to access a specific object.
3. Define ownership policies using **subject – action – resource – context**, combining RBAC, ABAC, object-level grants, and tenant isolation.
4. Enforce ownership on the server and in trusted database queries; use **conditional writes/transactions** to reduce **time-of-check/time-of-use (TOCTOU)** risk.
5. Test wrong-owner access, cross-tenant access, parent–child resources, lists, bulk operations, exports, ownership transfers, delegation tokens, and PDP/PIP failures under **deny by default**.

## 1. What is object ownership?

**Object ownership** is the relationship between **a subject designated as owner** and **a specific resource object**. In a document management app, each document may store an `ownerId` representing who is currently permitted to manage certain actions on that document.

Example of a SaaS system with two tenants:

| Document | Tenant | Current owner | Creator | Status |
| --- | --- | --- | --- | --- |
| `D-101` | `T-A` | Minh | Minh | draft |
| `D-102` | `T-A` | Lan | Minh | draft |
| `D-201` | `T-B` | Hoa | Hoa | approved |

Minh and Lan are both `editor`s in `T-A`. If the `document.update` policy specifies *an active editor may only edit documents they own while the document is a draft*, Minh can edit `D-101`, **not** `D-102`, even though Minh created `D-102` before transferring ownership to Lan.

**Owner is an object-level relationship**, not a system-wide role. The system must explicitly define **which actions an owner may perform**, rather than assuming "if you are the owner, you can do everything."

### Subject, action, resource, and context

~~~text
Subject:  authenticated user-minh
Action:   document.update
Resource: document D-101 (tenant T-A, owner user-minh, draft)
Context:  active membership, editor role in T-A

PERMIT if:
  subject authenticated
  AND membership(subject, resource.tenantId) active
  AND role in that tenant has document.update
  AND resource.ownerId == subject.id
  AND resource.status == draft

Otherwise: no Permit for this action.
~~~

In this example, **role** indicates whether Minh may request the `document.update` action type; **ownership** determines **which document** Minh may act upon; **ABAC** checks the `draft` state; **tenant** enforces organizational boundaries.

## 2. Distinguishing Owner, Creator, Assignee, and Tenant

Many vulnerabilities arise because similar-looking fields represent **different authorization relationships**.

| Attribute/relationship | Meaning | Automatically grants update? |
| --- | --- | --- |
| `ownerId` | Current business owner of the resource | Only if policy allows the owner to perform that action |
| `createdBy` | Original creator, typically for history and audit | No; ownership may have been transferred |
| `updatedBy` | Last modifier | No; not a basis for ownership |
| `assigneeId` | Person assigned to handle a workflow step | Only if policy allows the assignee to perform the corresponding action |
| `tenantId` | Owning organization/data partition | Proving same tenant is necessary but may not be sufficient |
| `projectId` | Project or parent resource | Must verify project/ACL relationship if policy depends on project |
| `sharedWith` / ACL | Specific access grants/relationships | Only for the verified action and validity window of the grant |
| `actorId` | Caller actually issuing the request | Not necessarily the effective subject if valid delegation exists |

**Do not** use `createdBy == currentUser.id` in place of `ownerId == currentUser.id` when the business rule refers to the "current owner." A document may be created by person A and transferred to B, after which A no longer has edit rights.

### An Owner Does Not Have to Be a Single User

Some models allow the owner to be a **group, organization, or service**, for example:

- A document belongs to a **project/team**; users with a `project_editor` relationship may edit it.
- A record belongs to a **tenant**; staff with appropriate permissions and data scope may act on it.
- A resource created by a service whose **accountable owner** is a team or tenant.

In those cases, a raw comparison `resource.ownerId === user.id` is no longer enough. The policy must describe **owner type**, membership relationships, and how permissions are reliably resolved. Never allow clients to write `ownerType` or add owner relationships to gain Permit.

## 3. Why Object-Level Checks Matter: BOLA/IDOR

An endpoint such as `GET /documents/D-101` typically receives a client-chosen ID. If the handler only checks "the caller is logged in" and then runs `findById(documentId)`, a user can try a different ID and access a document outside their authority.

~~~ts
// WRONG: checks authentication but does not check object-level access.
async function getDocumentVulnerable(request: Request, id: string) {
  await requireAuthenticatedSubject(request);
  return db.findDocumentById(id);
}
~~~

This can cause **BOLA** (missing object-level access control). **IDOR** describes how an identifier directly referencing an object is exploited for unauthorized access; in many APIs, this is the concrete manifestation of BOLA.

### Common Misconceptions

- **"The ID is a hard-to-guess UUID, so it's safe."** Hard-to-guess UUIDs reduce random discovery, but IDs can leak via email, logs, links, or history. An ID is not proof of authorization.
- **"Users with the same role share the same data."** Having the `editor` role does not mean they own the same documents.
- **"Anyone in the same tenant can edit tenant documents."** Tenant is the **minimum boundary**; ownership can restrict further.
- **"The UI only shows the user's own documents."** Users can edit URLs or call the API directly; enforcement must be on the server.
- **"Ownership was already checked when loading the list."** Detail, export, download, update, and worker endpoints must still enforce their corresponding policies.

### BOLA Can Occur Across Many Actions

| Surface | Typical object-level flaw |
| --- | --- |
| `GET /documents/:id` | Reading content belonging to another owner |
| `PATCH /documents/:id` | Editing a document outside one's authority |
| `DELETE /documents/:id` | Deleting someone else's document |
| `POST /documents/:id/share` | Granting access to a third party without permission |
| `GET /attachments/:id/download` | Downloading a file belonging to a forbidden document |
| `POST /documents/bulk-update` | Submitting a list of IDs containing unauthorized objects |
| `POST /reports/export` | Exporting documents outside the allowed set |
| GraphQL nested resolver | Parent is readable but automatically exposes restricted children |

**Enforce permissions per action and per object**: Permit to read does not implicitly grant Permit to update, delete, share, transfer ownership, or export.

## 4. Defining Clear Ownership Policies

No single "owner can always do everything" rule fits every product. Define each action from business requirements.

Example:

| Action | Who may receive Permit? | Additional mandatory conditions |
| --- | --- | --- |
| `document.read` | Active tenant members for normal documents; active owner for restricted | Valid resource/tenant and field restrictions |
| `document.update` | Active editor who is the current owner | Draft status, valid content fields |
| `document.share` | Owner with share permission | Valid recipient, grant scope, possibly step-up auth |
| `document.transferOwnership` | Subject authorized to transfer ownership | Valid new owner, appropriate status, audit, and concurrency checks |
| `document.delete` | User with delete permission under dedicated rule | Retention/legal hold/status per business rules |
| `attachment.download` | Subject with download access on both real attachment and parent | Matching tenant/relationship, scoped URL |

A simple explicit allow rule:

~~~text
PERMIT document.update WHEN
  authenticated(subject)
  AND activeMembership(subject, resource.tenantId)
  AND roleGrants(subject, resource.tenantId, document.update)
  AND resource.ownerId == subject.id
  AND resource.status == draft

OTHERWISE: do not execute.
~~~

With sharing, another branch can be added:

~~~text
PERMIT document.read WHEN
  activeMembership(subject, resource.tenantId)
  AND (
    resource.classification == normal
    OR resource.ownerId == subject.id
    OR validReadGrant(subject, resource)
  )
  AND no mandatory prohibition applies.
~~~

**Be careful with OR:** alternative branches must be **intentional authorization grounds**, not a way to bypass tenant checks. Tenant isolation, authentication, and mandatory constraints should sit **outside** the OR and apply to every branch.

## 5. Source of Truth: Resolving Owner on the Server

For a `PATCH /documents/D-101` request, the client might send a body:

~~~json
{
  "title": "Updated plan",
  "ownerId": "user-minh",
  "tenantId": "T-A",
  "role": "editor"
}
~~~

The `ownerId`, `tenantId`, and `role` fields in the body are **not evidence of permission**. A user can tamper with the JSON. The system must obtain:

| Component | Appropriate source | Must not trust |
| --- | --- | --- |
| `subject.id` | Authentication middleware verifying session/token | Self-asserted `userId` from client |
| `resource.id` | ID from path used to look up the object, then verify real resource | ID as proof of ownership |
| `resource.ownerId` | Database/source of truth for the object | `ownerId` from body |
| `resource.tenantId` | Object record or trusted parent relation | Tenant from query/body used as authorization proof |
| `membership.role/status` | Membership in the **object's real tenant** | `role=editor` from client |
| `resource.status` | Current state in DB | Self-asserted `status=draft` |
| `grant/relationship` | Verified object-level permission store | Caller-supplied `sharedWith` list |
| `context.stepUp` | Session's additional authentication evidence | `stepUp=true` flag sent by browser |

These facts are typically supplied by the PIP to the PDP. If owner or membership fails to load due to an error, never default the owner to the caller to issue Permit: **fail closed**.

### Visualizing the Check Flow

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as API / PEP
    participant R as Resource DB / PIP
    participant D as PDP
    C->>E: PATCH /documents/D-101
    E->>E: Authenticate actor and determine canonical action
    E->>R: Resolve D-101 + owner/tenant/status
    R-->>E: D-101, owner Minh, tenant T-A, draft
    E->>R: Load membership(actor, tenant T-A)
    R-->>E: role and status
    E->>D: subject + document.update + D-101 + context
    D-->>E: Permit / Deny / Indeterminate
    alt Valid final Permit
        E->>R: UPDATE with tenant + owner + status + version
        R-->>E: Success or 0 rows
    else No Permit
        E-->>C: Do not execute
    end
~~~

Do not treat a Permit from an RBAC rule as the final decision if ownership or tenant policies have not yet been evaluated. The PEP may execute only when there is a **trusted final Permit** matching subject/action/resource/context with all mandatory obligations met.

## 6. TypeScript: Object Ownership Decision Function

The following example models a document-app policy:

1. The user must be authenticated and hold an `active` membership in the document's tenant.
2. `document.read`: `normal` documents may be read by active members; `restricted` only by the owner.
3. `document.update`: an active editor may edit only `draft` documents they currently own.
4. Undefined actions such as `document.transferOwnership` do not automatically receive Permit.

~~~ts
type Subject = {
  id: string;
  authenticated: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: "viewer" | "editor";
  status: "active" | "suspended";
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  createdBy: string;
  classification: "normal" | "restricted";
  status: "draft" | "approved" | "archived";
  version: number;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reasonCode: string };

type AuthorizationInput = {
  subject: Subject;
  action: string;
  resource: Document;
  membership: Membership | null;
};

function decideDocumentAccess(input: AuthorizationInput): Decision {
  const { subject, action, resource, membership } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (!subject.authenticated) return deny("UNAUTHENTICATED");
  if (!membership ||
      membership.userId !== subject.id ||
      membership.tenantId !== resource.tenantId ||
      membership.status !== "active") {
    return deny("INVALID_TENANT_MEMBERSHIP");
  }

  if (action === "document.read") {
    if (resource.classification === "normal" ||
        resource.ownerId === subject.id) {
      return { effect: "Permit", ruleId: "read-allowed-document.v1" };
    }
    return deny("NOT_ALLOWED_TO_READ");
  }

  if (action === "document.update") {
    if (membership.role !== "editor") {
      return deny("EDITOR_ROLE_REQUIRED");
    }
    if (resource.ownerId !== subject.id) {
      return deny("NOT_CURRENT_OWNER");
    }
    if (resource.status !== "draft") {
      return deny("DOCUMENT_NOT_DRAFT");
    }
    return { effect: "Permit", ruleId: "update-owned-draft.v1" };
  }

  return deny("NO_EXPLICIT_ALLOW_FOR_ACTION");
}
~~~

This is an **illustrative policy function**, not a complete authorization framework. It assumes `Document` and `Membership` are loaded and type-checked from **trusted sources**; TypeScript types do not validate JSON at runtime. If role, status, or owner is missing/invalid, the adapter must reject or return an evaluation error rather than silently granting Permit.

### Why Checking `createdBy` Is Wrong

Suppose `D-102` was created by Minh but ownership was transferred to Lan:

~~~ts
const doc = {
  id: "D-102",
  tenantId: "T-A",
  createdBy: "minh",
  ownerId: "lan",
  classification: "normal" as const,
  status: "draft" as const,
  version: 4
};

const minh = { id: "minh", authenticated: true };
const membership = {
  userId: "minh",
  tenantId: "T-A",
  role: "editor" as const,
  status: "active" as const
};

// Expected: disallow Minh from editing D-102 under current-owner policy.
const decision = decideDocumentAccess({
  subject: minh,
  action: "document.update",
  resource: doc,
  membership
});
// decision.effect === "Deny"
~~~

After ownership transfer, `createdBy` remains Minh to preserve history, but **owner-based authorization must use current `ownerId`**. If the business truly lets the creator perform a dedicated action, define an explicit allow for it rather than treating every creator as owner.

## 7. API PEP: Checking After Resolving the Resource

A safe handler must obtain the actor from authentication, fetch the resource and membership on the server, and **perform the operation only on Permit**:

~~~ts
async function updateDocument(request: Request, documentId: string) {
  // auth, db, audit, and response are illustrative interfaces.
  const actor = await requireAuthenticatedSubject(request);

  let document: Document | null;
  let membership: Membership | null;
  try {
    document = await db.findDocumentById(documentId);
    if (!document) return notFound();
    // Look up by the resource's REAL tenant, do not use tenantId from body.
    membership = await db.findMembership(actor.id, document.tenantId);
  } catch {
    return serviceUnavailable();
  }

  const decision = decideDocumentAccess({
    subject: { id: actor.id, authenticated: true },
    action: "document.update", // Server determines the action.
    resource: document,
    membership
  });

  // Distinguish authorization decision from execution outcome.
  await auditAuthorizationDecision({
    actorId: actor.id,
    action: "document.update",
    resourceId: document.id,
    tenantId: document.tenantId,
    decision
  });

  if (decision.effect !== "Permit") {
    // Product strategy may return 404 to avoid revealing the object.
    return forbidden();
  }

  // Field allowlist: prevent client from altering owner, tenant, or status.
  const changes = validateDocumentContentFields(request);

  const updated = await db.updateOwnedDraftConditionally({
    documentId: document.id,
    tenantId: document.tenantId,
    expectedOwnerId: actor.id,
    expectedVersion: document.version,
    changes
  });
  if (!updated) return conflictOrNotFound();
  return ok(toAuthorizedDocumentView(updated));
}
~~~

**Scope limits of this example:** `updateOwnedDraftConditionally` must enforce checks for owner, tenant, status, version, and active membership at the write point; you cannot rely solely on the handler having called the policy. Failures after Permit must be handled transactionally and never assumed successful. If auditing is a mandatory obligation, audit failures must be handled before commit or via an appropriate transaction/outbox.

### When to Return 403, 404, or 503

| Situation | Reference response | Key requirement |
| --- | --- | --- |
| Unauthenticated | `401` | Do not execute action |
| Authenticated but not owner | `403` or `404` | Response must not leak unauthorized content/metadata |
| Document does not exist | `404` | Do not disclose extra information |
| PIP/PDP error, cannot verify owner | `503` or appropriate transient code | Never default to Permit |
| Owner/status/version changed between check and write | `409` or safe conflict response | Do not report update success |

The system may return `404` for denied objects so users cannot infer existence. Apply this consistently per API contract; **do not expose detailed reasons like "not owner of document in T-B" in public responses**.

## 8. Mitigating TOCTOU: Ownership Can Change After the Check

**Time-of-check/time-of-use (TOCTOU)** happens when an authorization decision is valid at T1 but conditions change before the write at T2.

~~~text
T1: Minh owns D-101, draft -> PDP returns Permit.
T2: Another transaction transfers D-101 ownership to Lan.
T3: Older API request still executes UPDATE on D-101 using T1 Permit.
=> Unauthorized edit can occur if conditions are not re-verified at write time.
~~~

One protective pattern is a **conditional update** guarding owner, tenant, status, version, and membership:

~~~sql
UPDATE documents AS d
SET title = :validated_title,
    version = version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.owner_id = :authenticated_subject_id
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.user_id = :authenticated_subject_id
      AND m.tenant_id = d.tenant_id
      AND m.role = 'editor'
      AND m.status = 'active'
  )
RETURNING d.id, d.version;
~~~

**If UPDATE returns 0 rows, the operation has not succeeded.** With PostgreSQL or other DBMSs, determine the isolation level/locking and transactional guarantees needed for revocation policies. This illustrative SQL does not automatically resolve every race with concurrent membership changes or external permission stores.

### Resource Versioning and Revocation Policies

The `version` field detects stale reads/writes. When ownership transfers, status changes, or content updates, increment `version` per contract. However, if **membership** is revoked after T1, the document's `version` may not change; therefore, the write also needs the membership predicate or another synchronization mechanism.

If the policy requires near-instant revocation, design appropriate transactions/locking or shared versioning. You cannot promise that a previously cached Permit remains valid after owner/grant/role changes.

## 9. Checking Ownership Directly in Queries: Reducing Risk

For owner-only actions, queries can constrain **ID + tenant + owner** immediately:

~~~sql
SELECT d.id, d.tenant_id, d.owner_id, d.status
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.user_id = :authenticated_subject_id
 AND m.tenant_id = d.tenant_id
 AND m.status = 'active'
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.owner_id = :authenticated_subject_id;
~~~

Returning zero rows **does not mean the document does not exist**: it may exist while the user lacks access. The API may intentionally collapse these cases into `404` to avoid existence disclosure.

If the read policy allows all active tenant members to view `normal` documents and only owners to view `restricted`, the query must accurately encode **the policy branches**:

~~~sql
SELECT d.id, d.title, d.status
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.user_id = :authenticated_subject_id
 AND m.tenant_id = d.tenant_id
 AND m.status = 'active'
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND (
      d.classification = 'normal'
      OR d.owner_id = :authenticated_subject_id
  );
~~~

These are **two distinct policies**: an owner-only policy and a normal/owner-restricted read policy. Never merge or swap queries when the business action does not match. For shared documents, add controlled grant/ACL conditions and **keep tenant isolation outside the OR branch**.

### Query-Level Enforcement and Row-Level Security

An ORM can perform scoped queries such as `findFirst({ where: { id, tenantId, ownerId } })`. Database Row-Level Security (RLS) provides an extra defensive layer when configured with proper tenant/subject context and bypass controls. Both still require role/action, state, and obligation checks at the appropriate layer.

Do not use `findUnique({ where: { id } })` and assume every caller was already protected by middleware, especially when other APIs or background workers invoke the repository directly.

## 10. Object Ownership in List, Search, Count, and Bulk Operations

### Listing Only Authorized Objects

For an owner-only list, filter in the database **before pagination and counting**:

~~~sql
SELECT d.id, d.title, d.status
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = :authenticated_subject_id
 AND m.status = 'active'
WHERE d.tenant_id = :verified_tenant_id
  AND d.owner_id = :authenticated_subject_id
ORDER BY d.created_at DESC
LIMIT :page_size OFFSET :offset;
~~~

If the list policy also permits shared or normal tenant documents, use the matching predicate and protect sensitive fields. Never load all documents and filter on the client or **count everything before filtering**, which can leak unauthorized IDs, titles, counts, or statistics.

### Bulk Update

Suppose Minh submits:

~~~json
{
  "documentIds": ["D-101", "D-102", "D-201"],
  "titlePrefix": "Updated"
}
~~~

The three IDs may belong to three different owners/tenants. Never check ownership of only the first element and then update the entire list.

Two contracts are valid if explicitly designed:

| Contract | Condition | Response behavior |
| --- | --- | --- |
| **All-or-nothing** | All objects must have Permit and valid write preconditions | One unauthorized ID → commit nothing in the batch |
| **Partial success** | Check each object, write only valid ones | Return information only within permitted scope; never leak unauthorized objects |

Tests must verify **no unauthorized rows changed**, not merely check HTTP status. For exports/reports, scope must apply to the **actual resource set** and be checked when the worker runs or upon download per the defined policy.

## 11. Parent–Child Relationships: Do Not Infer Permissions from Simple IDs or Parents

A document has many attachments; a project has many documents. When a request arrives at `GET /attachments/A-77/download`, the server must verify:

1. Attachment `A-77` actually exists and which document it belongs to.
2. Which tenant the parent document resides in, and which owner/relationship rules apply.
3. The subject has **`attachment.download`** permission and satisfies policies for **both** the attachment and parent.
4. Any file-specific classification or retention rules are checked.
5. The download URL has proper audience, expiration, resource scope, and revocation controls.

Never accept a client-supplied `documentId` alongside `attachmentId` and assume the two are linked. **Query the real relationship**:

~~~sql
SELECT a.id, a.storage_key, d.id AS document_id,
       d.tenant_id, d.owner_id, d.classification
FROM attachments AS a
JOIN documents AS d ON d.id = a.document_id
WHERE a.id = :attachment_id
  AND d.tenant_id = :verified_tenant_id;
~~~

This query only **resolves the relationship**; it is not yet a Permit. The PEP must apply the `attachment.download` policy to the result and ensure `storage_key` is never exposed to unauthorized callers.

### Multi-Owner or Shared Resources

Some systems have co-owners, team-owned, project-owned, or share-grant resources:

- If a document is **team-owned**, policy must verify team membership and action permissions for that team role.
- If **co-owners** exist, define the permission effect of each relationship and who may add/remove owners.
- If a user holds only a **read grant**, do not infer update or transfer.
- If permissions are **inherited from a project**, specify inheritance direction, exceptions, and impact when a document moves projects.

**Ownership is business data requiring explicit design**, not a single uniform ID comparison applied to every resource type.

## 12. Changing the Owner Must Be a Dedicated Action

Transferring ownership can cause the current holder to **lose access** and the recipient to **gain new access**. It is a sensitive action requiring its own policy.

A `document.transferOwnership` rule might require:

~~~text
PERMIT document.transferOwnership if:
  actor is authenticated
  AND membership(actor, document.tenantId) active
  AND actor is granted transfer-owner permission in that tenant
  AND document is in a transferable status
  AND newOwner has active membership in the same tenant
  AND step-up/approval satisfied if policy requires
  AND no legal hold/blocking constraint applies

OTHERWISE: do not execute.
~~~

The SQL example only illustrates part of the write-time check:

~~~sql
UPDATE documents AS d
SET owner_id = :verified_new_owner_id,
    version = version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.version = :expected_version
  AND d.status = 'draft'
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS new_m
    WHERE new_m.user_id = :verified_new_owner_id
      AND new_m.tenant_id = d.tenant_id
      AND new_m.status = 'active'
  )
RETURNING d.id, d.owner_id, d.version;
~~~

**Insufficient on its own:** the SQL above only constrains the resource and recipient; it **does not prove the actor has `transferOwnership` permission**. The PEP/PDP must verify the actor's permission, and the write must be consistently guarded against permission revocation between check and commit (via transactions/locks or equivalent architectural mechanisms). On successful transfer, audit logs must record `oldOwnerId`, `newOwnerId`, real actor, reason, and transaction result; invalidate permissions/caches per contract.

**Never allow `document.update` to modify `ownerId`.** Using a content-field allowlist in the API and a separate action for `transferOwnership` prevents *mass assignment* from escalating a low-privilege edit right into ownership control.

## 13. Ownership Under Delegation, Impersonation, and Service Accounts

Not every request is sent directly by the owning subject.

### Valid Delegation

Minh may delegate an assistant to edit a document for a specific period. Policy must evaluate:

- Who is the **real actor**? Which assistant is calling?
- Who is the **effective subject**? Who is being represented?
- Who issued the delegation, for which action, tenant/resource, time window, and revocation conditions?
- Is the actor permitted to perform the action **on behalf of the owner**?

When delegation exists, the policy can allow it via an **explicit grant/relationship**. Never assume `subject.id = ownerId` merely because a client sends an impersonation header.

### Service Accounts and Background Jobs

A worker running under a service account may hold broad database access to process queues. However, a service account **must not automatically gain authority** to export or modify any customer's documents. Jobs must preserve the requester's scope, tenant, action, permitted resource set, and appropriate permission re-evaluation.

### Orphaned Objects

If an owner is deleted or membership is suspended, a business process is needed to transfer or reclaim objects. Never assign ownership to the first visitor or let arbitrary admins claim ownership when data is missing. Recovery workflows must follow an approved policy that is scoped, authenticated, and audited.

## 14. Caching and Timing of Ownership Checks

A Permit on `D-101` may have been cached, yet:

- `ownerId` may have transferred from Minh to Lan.
- `tenantId` or parent relationship may have changed via an authorized migration.
- Minh's editor membership was suspended.
- A share grant was revoked.
- The policy changed from "creator can edit" to "only current owner can edit."

When caching decisions, include **subject, action, resource, tenant, relevant context, and policy version** in the key, paired with risk-appropriate TTL/invalidation. For sensitive actions, require fresh evaluation and atomic write-time checks. A cache keyed solely on `role=editor` cannot represent per-object ownership.

### Fail-Closed Rules

| Situation | Safe behavior |
| --- | --- |
| No policy found for action | No Permit |
| PDP returns final Deny or NotApplicable | Do not execute |
| PDP returns Indeterminate | Do not execute; log evaluation error |
| PIP fails to return owner/tenant/membership | Do not infer permissions |
| Permit decision for another object | Do not reuse |
| Expired Permit or mismatched policy version | Do not use as authorization basis |
| Owner changes while request is in flight | Conditional write prevents unauthorized update |
| Mandatory audit requirement unmet | Block action if it is a policy obligation |

Not every failure should return HTTP 403; for instance, an unavailable PDP can return 503. **Deny by default** means **do not execute** without a trusted Permit, not forcing every error to share the same HTTP status code.

## 15. Testing Ownership: From Unit to Integration

Suppose we have this dataset:

| Document | Tenant | Owner | Created by | Status | Classification |
| --- | --- | --- | --- | --- | --- |
| `D-1` | `T-A` | Minh | Minh | draft | normal |
| `D-2` | `T-A` | Lan | Minh | draft | normal |
| `D-3` | `T-B` | Hoa | Hoa | draft | normal |
| `D-4` | `T-A` | Minh | Minh | approved | normal |
| `D-5` | `T-A` | Lan | Lan | draft | restricted |

Minh and Lan both hold active editor memberships in `T-A`; Hoa is an active editor in `T-B`. Nobody holds membership in another tenant in this example.

### Decision Matrix

| Request | Expected outcome | Explanation |
| --- | --- | --- |
| Minh updates `D-1` | **Permit** | Active editor, owner, draft, matching tenant |
| Minh updates `D-2` | **Deny** | Minh is creator, but Lan is current owner |
| Lan updates `D-2` | **Permit** | Lan is owner and active editor |
| Hoa updates `D-1` | **Deny** | Role in `T-B` has no effect in `T-A` |
| Minh updates `D-3` | **Deny** | Different tenant and different owner |
| Minh updates `D-4` | **Deny** | Already approved |
| Minh reads `D-2` | **Permit** per normal-read rule | Ownership unnecessary when document is normal and same tenant |
| Minh reads `D-5` | **Deny** | Restricted and not the owner |
| Lan reads `D-5` | **Permit** | Lan is active owner of restricted document |
| Minh calls `document.transferOwnership` with no rule | **Deny** | Transfer permission cannot be inferred from update |
| Minh sends body with `ownerId=Minh` when updating `D-2` | **Deny** | Owner must be loaded from database |
| Minh sends bulk `D-1` and `D-2` | Under all-or-nothing: **commit nothing** | One element lacks Permit |
| `D-1` owner changes to Lan between check and write | **No update**, conflict | TOCTOU protection |
| PIP times out while loading owner | **Do not execute** | No trusted authorization facts |

### Unit Tests with `node:test`

The example below tests the **policy function** from Section 6:

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const minh: Subject = { id: "minh", authenticated: true };
const membership: Membership = {
  userId: "minh",
  tenantId: "T-A",
  role: "editor",
  status: "active"
};
const ownDraft: Document = {
  id: "D-1", tenantId: "T-A",
  ownerId: "minh", createdBy: "minh",
  status: "draft", classification: "normal", version: 1
};

function check(resource: Document, action = "document.update") {
  return decideDocumentAccess({
    subject: minh, action, resource, membership
  });
}

test("editor may edit a draft document they own", () => {
  assert.equal(check(ownDraft).effect, "Permit");
});

test("creator who is no longer owner: Deny", () => {
  const transferred: Document = {
    ...ownDraft, id: "D-2", ownerId: "lan"
  };
  assert.equal(check(transferred).effect, "Deny");
});

test("different tenant or non-draft: Deny", () => {
  assert.equal(check({
    ...ownDraft, tenantId: "T-B"
  }).effect, "Deny");
  assert.equal(check({
    ...ownDraft, status: "approved"
  }).effect, "Deny");
});

test("action without explicit allow is not executed", () => {
  assert.equal(
    check(ownDraft, "document.transferOwnership").effect, "Deny"
  );
});

test("suspended membership: Deny", () => {
  const result = decideDocumentAccess({
    subject: minh,
    action: "document.update",
    resource: ownDraft,
    membership: { ...membership, status: "suspended" }
  });
  assert.equal(result.effect, "Deny");
});
~~~

Unit tests alone do not prove the repository uses trusted `ownerId` or causes zero side effects. **Integration tests** must call the real API using someone else's ID while inspecting the database, event queue, object storage, and audit logs.

### What Integration Tests Should Observe

1. **All Deny cases:** zero rows modified/deleted, no new owner, no unauthorized events or signed URLs emitted.
2. **Read/list/search:** no unauthorized content, metadata, counts, previews, or child resources returned.
3. **Concurrency:** use a barrier to change owner or status after Permit but before UPDATE; verify 0 rows committed.
4. **Mass assignment:** send `ownerId`, `tenantId`, `status` in PATCH; handler must ignore/reject these fields per contract.
5. **Grant/revocation:** revoke share or project grant; subsequent requests must not use stale cache to bypass policy.
6. **Failure injection:** PDP/PIP timeout, out-of-scope response, missing owner; no Permit and no side effects.
7. **Bulk:** request spanning objects of multiple owners/tenants; verify exact all-or-nothing or defined partial-success semantics.
8. **Jobs/files:** permissions checked at job creation and file download per actor scope; service account must not bypass.

## 16. Auditing and Investigating Ownership Incidents

Audits should answer: *Who attempted which action on which object, where were owner/tenant verified from, what effect did policy return, and did the operation actually happen?*

~~~json
{
  "event": "authorization.object_check",
  "requestId": "req-205",
  "actorId": "user-minh",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "D-102",
  "tenantId": "T-A",
  "policyId": "update-owned-draft.v1",
  "effect": "Deny",
  "reasonCode": "NOT_CURRENT_OWNER",
  "executionOutcome": "NotExecuted",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

IDs and timestamps are illustrative. When impersonation/delegation occurs, audits must capture both the **real actor** and the **effective subject**, plus delegation scope. Ownership transfers must record **previous and new owner**, approver, and transaction outcome.

Do not expose detailed reasons revealing another tenant's resources in public responses; likewise, do not log tokens, cookies, secrets, or entire object contents in audit records. Monitor BOLA/IDOR attempt rates, Denies by action/tenant, PDP/PIP errors, and requests that produced side effects without a Permit — that last metric must always be **0**.

## 17. Case Study Exercise

An order management application has:

- `order.createdBy`: order creator.
- `order.ownerId`: currently assigned sales representative.
- `order.tenantId`: company owning the order.
- `order.status`: `draft`, `submitted`, or `fulfilled`.
- Role `sales_editor` may edit `draft` orders they own within the tenant.
- Role `sales_manager` may **reassign** orders through a separate `order.reassign` action.

An creates order `O-10` in `T-A`; the manager later transfers ownership to Binh. Both An and Binh are `sales_editor`s in `T-A`.

**Questions:**

1. Can An still edit `O-10` simply because An created it?
2. If An changes the URL to `/orders/O-10` and sets `ownerId=An` in the body, should it get Permit?
3. Can Binh transfer ownership back to An via a generic PATCH?
4. Can a `T-B` manager reassign order `O-10` belonging to `T-A`?
5. If order ownership transfers from Binh to An while Binh's edit request is waiting to run UPDATE, what must the write condition guard?
6. If the system allows shared collaborators to read orders, does that permission allow changing `ownerId` or exporting all tenant orders?

**Suggested Answers:**

1. **No**, if edit rules depend on current `ownerId`: Binh is now the owner, while `createdBy` remains historical.
2. **No**: the URL ID is only a lookup target; real ownership must come from the database, and self-asserted body fields grant no authority.
3. **No**: `order.reassign` is a separate action with manager permissions and conditions or an approved policy.
4. **No**: a role in tenant `T-B` does not apply to `T-A`.
5. The write must guard `order.id`, `tenantId`, `ownerId`, `status=draft`, `version`, and active membership at write time; if any fails to match, do not commit.
6. **No**: a read grant does not open ownership transfer or bulk export; each action and object set needs its own policy.

### Design Practice

Write your own `order.reassign` policy answering: who can transfer ownership, what conditions the new owner must satisfy, which order statuses are allowed, how cross-tenant attempts are handled, how old/new owners are audited, and how TOCTOU is prevented. Create at least six negative tests for that policy, including a recipient outside the tenant, a locked record, and a PDP timeout.

## 18. Object Ownership Verification Checklist

- [ ] Clearly defined semantics for `ownerId`, `createdBy`, assignee/team-owner, and sharing relationships.
- [ ] Client-supplied Object IDs are used only to **resolve** resources, never as proof of permission.
- [ ] Actor is authenticated; role/membership are loaded for the **resource's true tenant**.
- [ ] Owner/tenant/status/grants come from authoritative sources, never trusting client body/headers.
- [ ] Each action has an explicit policy; read/update/share/transfer/delete/export permissions are never inferred from one another.
- [ ] PEP verifies the **final Permit**, covering role, object-level, tenant, and context; errors or missing attributes fail closed.
- [ ] Detail APIs and list/search/count queries enforce the exact same authorized data scope.
- [ ] Attachments, project/parent–child chains, signed URLs, bulk, exports, GraphQL, and background jobs do not bypass ownership.
- [ ] All write operations use field allowlists; ownership transfer uses a separate audited action.
- [ ] Updates recheck owner, tenant, state, version, and membership via transactions/conditional writes.
- [ ] Caches/grants and permissions are invalidated when owner, role, tenant, or policy changes.
- [ ] BOLA/IDOR tests cover others' IDs, same-tenant, cross-tenant, leaked UUIDs, and identical roles.
- [ ] Tests cover concurrency/TOCTOU, mass assignment, out-of-scope responses, missing owners, and PDP/PIP timeouts.
- [ ] Verified **zero unauthorized side effects**, not just HTTP codes; audits separate decision from execution outcome.

## 19. Key Takeaways

**Object ownership is a relationship to a specific resource, not an automatic privilege derived from logging in or holding a role.** To enforce ownership properly, the server must fetch the **current owner** from a trusted resource record, match it against the **subject/effective subject**, and also evaluate **action, tenant membership, state, and object-level policies**. `createdBy` does not replace `ownerId`; sharing a tenant does not mean users can edit each other's documents; hard-to-guess UUIDs do not fix BOLA. The PEP must **deny by default** without a final Permit, enforce at query and write points to stop IDOR, mass assignment, and TOCTOU, and verify every API path, bulk operation, export, attachment, and background job. A system is secure only when **no unauthorized object can be read, modified, or cause side effects**.
