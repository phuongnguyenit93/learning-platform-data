# Resource ownership in authorization

## Learning objectives

After this lesson, learners can:

1. Explain **resource ownership** and distinguish the owner from the creator, the acting user, the administrator, and the tenant containing the resource.
2. Model object-level ownership relationships and understand why an **owner** is not implicitly permitted to perform every action.
3. Combine ownership with **subject, action, resource, context**, RBAC, ABAC, resource sharing, and tenant scope to make server-side authorization decisions.
4. Design APIs to create, read, update, transfer ownership, and delete resources without trusting client-asserted attributes.
5. Test horizontal object access, cross-tenant access, ownership hijacking, and defects that occur when authorization state changes concurrently.

## 1. What is resource ownership?

In an authorization system, **resource ownership** is the relationship that determines **which subject is considered the owner of a specific resource**, according to the application's business rules. This relationship is typically represented by an attribute such as `ownerId`, a relation in an authorization table, or a group/organization ownership structure.

For example, in a multi-tenant enterprise document management application:

- Minh is an active member of tenant `T-A`.
- Minh creates document `D-101`, and the system records `D-101.ownerId = user-minh`.
- Lan is also a member of `T-A`, has the `editor` role, but is not the owner of `D-101`.
- Hoa is a member of `T-B` and does not belong to `T-A`.

If the policy states that *an editor may only update a document they own while the document is in draft status*, Minh can be granted permission to update `D-101`, whereas Lan and Hoa are not permitted under this policy. The fact that both Minh and Lan are `editor` does not erase the owner relationship.

A specific authorization decision can be expressed as:

~~~text
authorize(
  subject = Minh,
  action = document.update,
  resource = D-101,
  context = {tenant: T-A, status: draft}
) -> Permit
~~~

**Ownership is an attribute used for authorization decisions, not proof of authentication.** Knowing a document's `ownerId` does not prove that the request sender is the owner; the server must authenticate the subject and verify it against the actual ownership relationship.

### “Ownership” in an application differs from legal ownership

`ownerId` usually represents **business management authority** or an assigned stewardship relationship in software. It is not necessarily proof of intellectual property rights or legal property ownership. For example, an employee who creates a company report may be the `ownerId` for application access control, while the data still belongs to the organization under contracts and regulations. Avoid inferring legal rights from a database column.

## 2. Distinguishing the owner from related roles

The fields below may hold overlapping values, yet carry different meanings:

| Concept | Question answered | Example |
| --- | --- | --- |
| **Owner** | Who currently holds the business ownership relationship for the object? | `D-101.ownerId = Minh` |
| **Creator / createdBy** | Who actually created the object initially? | `D-101.createdBy = Lan` |
| **Actor / authenticated principal** | Who is sending this request? | Lan calls the API to read `D-101` |
| **Tenant / organization** | Within which organizational boundary does the resource reside? | `D-101.tenantId = T-A` |
| **Role** | Which functional permission group is assigned to the subject, and in what scope? | Minh is an `editor` in `T-A` |
| **Assignee / custodian** | Who is assigned to handle or care for the object? | Lan is responsible for reviewing the document |
| **Shared user / collaborator** | Who has been granted specific permissions on the object? | Binh is shared `document.read` |
| **Parent owner** | Who owns the parent resource? | The project containing `D-101` has an owner other than Minh |

In particular, **`createdBy` is not equivalent to `ownerId`**. A service account might create a document on behalf of a user; the initial creator is not necessarily the current owner. After a document's ownership is transferred, `createdBy` should remain unchanged for traceability, while `ownerId` may change according to business rules.

### An owner can be a person, group, or organization

Some systems define an owner as **a single user**; other systems define an owner as a **team, project, or organization**, or allow multiple co-owners. This must be clearly defined:

- **Single owner:** each resource has exactly one owner; for example, `owner_user_id`.
- **Group ownership:** permissions derive from group membership; for example, `owner_team_id`.
- **Co-ownership:** multiple relationships are managed separately with defined validity and scope.
- **Indirect ownership:** the owner is inferred through a parent resource relationship, such as `document -> project -> workspace`.

Do not allow both `owner_user_id` and `owner_team_id` without defining **precedence rules**: which field wins if both are populated, who is permitted to transfer ownership, and how permissions change when a group member is revoked.

## 3. Owner does not imply full permissions

An important principle: **“is owner” is only a potentially necessary condition, not implicitly a sufficient condition**.

| Action | Illustrative policy | Is the owner permitted by default? |
| --- | --- | --- |
| `document.read` | Active members in the same tenant read normal documents; restricted documents can only be read by the owner or explicitly shared users | Must check tenant, state, and read policy |
| `document.update` | Active editor, is owner, document is `draft` | No, if role/status does not match |
| `document.delete` | Active editor, is owner, draft, and no retention constraints | No, if a legal hold or policy forbids deletion |
| `document.share` | Owner can share within the tenant scope under dedicated rules | Cannot share to another tenant if policy forbids it |
| `document.transferOwnership` | Active owner, authorized to transfer, valid recipient, satisfies approval workflow | Cannot arbitrarily change `ownerId` |
| `document.approve` | Only an assigned reviewer, not the author if separation of duties applies | The owner may **not** be permitted to approve |
| `attachment.download` | Download permission after evaluating relationship with the document | Ownership of the document does not necessarily permit downloading every file |

These rules are **illustrative**. In real design, business requirements must answer for each action: how far the owner can read or edit, when they can delete, who can transfer ownership, and whether exceptions exist for administrators.

The difference between role-based and owner-based authorization:

- **RBAC:** “Does Minh have the `editor` role in tenant `T-A`?”
- **Object-level relationship:** “Is Minh actually the owner of `D-101`?”
- **ABAC:** “Is the document currently in `draft` status and unlocked?”
- **Tenant isolation:** “Does Minh have an active membership in the tenant containing `D-101`?”

`Permit` is issued only when **all required conditions for the action** are simultaneously satisfied.

## 4. Determining the owner from trusted data

The client is allowed to send `documentId` to specify which document is being requested, but must not self-assert:

~~~json
{
  "documentId": "D-101",
  "ownerId": "user-minh",
  "tenantId": "T-A",
  "role": "editor"
}
~~~

The `ownerId`, `tenantId`, and `role` attributes in the payload above are **not authorization evidence**. If the server uses them directly to determine permissions, an attacker can change `ownerId` to themselves or change the tenant to access another object.

Instead, the server:

1. Authenticates the request to determine the **real subject**.
2. Looks up the resource by ID and reads the **real owner and tenant** from the database.
3. Reads the subject's membership/role in the **resource's real tenant** from a trusted source.
4. Determines the canonical action on the server and reads additional context such as document status, classification, and lock policy.
5. Evaluates the policy; only an explicit **Permit** is executed.
6. Ensures the query/write result stays within the permitted boundary and records an audit log.

~~~mermaid
flowchart TD
    A["Request: subject + action + resourceId"] --> B["Authenticate subject"]
    B --> C["Look up resource on server"]
    C --> D["Read owner, tenant, status, parent relationships"]
    D --> E["Read role/membership and policy"]
    E --> F{"All action conditions satisfied?"}
    F -->|No| G["Deny and audit"]
    F -->|Yes| H["Permit: execute within constraints"]
    H --> I["Filter results, audit"]
~~~

### Parent–child relationships do not automatically grant all permissions

Suppose `Attachment F-9` belongs to `Document D-101`, the document belongs to `Project P-4`, and the project belongs to `T-A`. When downloading the file, the server must verify `F-9.documentId = D-101`, `D-101.projectId = P-4`, and the actual tenant of the relationship, **not merely compare IDs appearing in the URL**.

Project owner permissions extend to documents/attachments only if an **explicit inheritance policy** exists. For example, a project owner may be allowed to view the document list but not read files containing payroll information. Every access path—such as file download, search, CSV export, and background jobs—must perform checks at the appropriate granularity.

## 5. Data modeling for ownership

For a document application with a single user owner, a simple model is:

~~~sql
CREATE TABLE documents (
    id           UUID PRIMARY KEY,
    tenant_id    UUID NOT NULL,
    owner_id     UUID NOT NULL,
    created_by   UUID NOT NULL,
    title        TEXT NOT NULL,
    status       TEXT NOT NULL,
    version      BIGINT NOT NULL DEFAULT 1,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Foreign keys and domain constraints should be added according to the actual schema.
-- Membership determines whether the user belongs to the right tenant and is active.
~~~

Key schema decisions:

- **`tenant_id`:** defines the data isolation boundary; must not change accidentally just because the owner changes.
- **`owner_id`:** represents current ownership; must point to a valid subject according to business rules.
- **`created_by`:** stores the initial creating actor for traceability; do not overwrite whenever the owner changes.
- **`version`:** supports detecting concurrent overwrites or concurrent ownership transfers.
- **`status`:** affects state-based permissions; for example, approved documents cannot be edited.

If the constraint “the owner must be a member of the tenant” is a data invariant, protect it with appropriate relational design (a composite foreign key to membership where the schema allows), transactions, and application checks. **Active membership**, in particular, changes over time; it must be specified what happens if an owner is deactivated: whether the resource remains frozen, is transferred to a manager, or goes through a revocation/handover workflow.

### Relationship-based ownership instead of a single column

When a system allows multiple owners or different subject types, a relationship table can be used:

~~~text
resources(id, tenant_id, type, ...)
resource_relations(resource_id, subject_type, subject_id, relation, ...)

Example:
  (D-101, user, Minh, owner)
  (D-101, user, Lan, editor)
  (D-101, team, Platform, viewer)
~~~

This is the foundation of **Relationship-Based Access Control (ReBAC)**. The system can derive permissions from relationship edges such as `owner`, `editor`, and `member`, but still must check role, tenant, action, and context. When using a relationship model, the server must prevent clients from directly writing `owner` or `admin` relations without passing through an authorization policy.

## 6. Server-side ownership checks

Consider an illustrative policy for `document.update`:

> A user may update a document when the user is authenticated, has an active membership in the tenant containing the document, has the `editor` role, is the current owner, and the document is still in `draft` status.

### Policy function with explicit inputs

~~~ts
type Subject = { id: string; authenticated: boolean };

type Membership = {
  userId: string;
  tenantId: string;
  role: "viewer" | "editor" | "admin";
  status: "active" | "suspended";
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  createdBy: string;
  status: "draft" | "approved" | "archived";
  version: number;
};

type Decision =
  | { effect: "Permit"; policyId: string }
  | { effect: "Deny"; reason: string };

function canUpdateOwnedDocument(
  subject: Subject,
  membership: Membership | null,
  document: Document
): Decision {
  if (!subject.authenticated) {
    return { effect: "Deny", reason: "UNAUTHENTICATED" };
  }
  if (!membership ||
      membership.userId !== subject.id ||
      membership.status !== "active" ||
      membership.tenantId !== document.tenantId) {
    return { effect: "Deny", reason: "INVALID_TENANT_MEMBERSHIP" };
  }
  if (membership.role !== "editor") {
    return { effect: "Deny", reason: "ROLE_NOT_ALLOWED" };
  }
  if (document.ownerId !== subject.id) {
    return { effect: "Deny", reason: "NOT_OWNER" };
  }
  if (document.status !== "draft") {
    return { effect: "Deny", reason: "DOCUMENT_LOCKED" };
  }
  return { effect: "Permit", policyId: "document.update-owned-draft.v1" };
}
~~~

The key point: `subject.id` comes from the authenticated identity, `document.ownerId` and `document.tenantId` come from the server-looked-up record, and `membership` is loaded from the tenant management system. This function evaluates only **a single action**; reading, deleting, approving, and transferring the owner require separate policies.

### Handler protecting both before and during the write

~~~ts
async function patchDocument(request: Request, documentId: string) {
  // Repository/response/validation functions are illustrative examples.
  const subject = await requireAuthenticatedSubject(request);
  const document = await repository.getDocument(documentId);
  if (!document) return notFound();

  const membership = await repository.getMembership(
    subject.id,
    document.tenantId
  );
  const decision = canUpdateOwnedDocument(
    { id: subject.id, authenticated: true },
    membership,
    document
  );

  await auditDecision({
    actorId: subject.id,
    action: "document.update",
    resourceId: document.id,
    tenantId: document.tenantId,
    decision: decision.effect
  });
  if (decision.effect !== "Permit") return forbidden();

  // Do not allow regular PATCH to update ownerId, tenantId, createdBy.
  const changes = validateEditableFields(request);

  const result = await repository.updateOwnedDraft({
    documentId: document.id,
    expectedTenantId: document.tenantId,
    expectedOwnerId: subject.id,
    expectedVersion: document.version,
    changes
  });
  if (!result) return conflictOrNotFound();
  return ok(toAuthorizedDocumentView(result));
}
~~~

`validateEditableFields` must use an allowlist of permitted fields, such as `title` and `body`, rather than spreading the entire request body into the update statement. If a client sends `ownerId`, `tenantId`, `createdBy`, or `role` via PATCH, those fields **must not affect protected state**.

### Increasing safety with SQL-level conditions

Checking ownership before the update statement still carries a **time-of-check/time-of-use (TOCTOU)** risk: the document's owner, status, or version might change between the two steps. Example constrained update query:

~~~sql
UPDATE documents AS d
SET title   = :validated_title,
    version = version + 1
WHERE d.id = :document_id
  AND d.tenant_id = :verified_tenant_id
  AND d.owner_id = :authenticated_user_id
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND EXISTS (
      SELECT 1
      FROM tenant_memberships AS m
      WHERE m.user_id = :authenticated_user_id
        AND m.tenant_id = d.tenant_id
        AND m.role = 'editor'
        AND m.status = 'active'
  )
RETURNING d.id, d.version;
~~~

If zero rows are updated, the server must not treat it as a success; it must return an appropriate denial/conflict response without leaking information about resources belonging to others. In systems with concurrent membership revocation, the consistency point between reading membership and writing data also depends on isolation level/transactions; locking, versioning, or synchronization mechanisms may be needed depending on the specific data model.

**Defense in depth:** PostgreSQL Row-Level Security (RLS) or database-level filtering mechanisms can add an extra layer of protection, but tenant/user context must be configured on the connection from trusted data, service account bypass privileges must be accounted for, and RLS must not be treated as a reason to omit business policies.

## 7. Creation: who gets set as the initial owner?

In resource creation requests, `ownerId` does not yet exist in the database. Therefore, an **initial owner assignment rule** must be defined instead of accepting arbitrary values from the client.

Example when an editor creates a document for themselves:

~~~ts
async function createDocument(request: Request) {
  const actor = await requireAuthenticatedSubject(request);
  const tenant = await requireActiveTenantForActor(actor);
  await requirePermission(actor, "document.create", tenant);

  const input = validateCreateDocumentFields(request);
  const document = await repository.createDocument({
    tenantId: tenant.id,        // Tenant verified by the server.
    ownerId: actor.id,          // Per policy: creator is the initial owner.
    createdBy: actor.id,        // Actual creating subject.
    title: input.title,
    status: "draft"
  });
  return created(document);
}
~~~

If the business logic allows an admin to create a document **on behalf of someone else**, a separate action such as `document.createForUser` is needed, verifying that the target has a valid membership in the exact tenant, the actor has permission to assign an owner, and any approval workflow is satisfied. Everyone must not be allowed to pick an arbitrary `ownerId` simply because they can call `document.create`.

For background jobs running under a service account, distinguish between the **technical actor** that created the record, the **business requester**, and the **intended owner**. Do not assume a service account has blanket authority to assign ownership to any user or tenant.

## 8. Ownership transfer

Changing `ownerId` is a **sensitive privilege-granting operation**: the recipient may gain additional abilities to view, edit, share, or delete the resource. Therefore, a dedicated endpoint and policy should be used, such as `POST /documents/:id/transfer-ownership`.

### Conditions that must be defined

A secure ownership transfer workflow typically verifies:

1. **Actor is authorized to request transfer:** the current owner or an appropriately scoped administrator has `document.transferOwnership` permission.
2. **Valid target:** the target account/recipient exists, has an active membership in the document's tenant, and has a subject type matching the ownership model.
3. **Scope is not silently altered:** transferring ownership within the same tenant does not mean moving the document to another tenant.
4. **Permitted state:** the document may need to be in `draft`, unlocked, without a legal hold, or have passed approval.
5. **Authentication and confirmation requirements:** sensitive transfers may require step-up authentication, recipient acceptance, or an approval workflow.
6. **Atomicity:** verify conditions and change the owner within a single transaction; record an audit entry and emit appropriate events upon successful transfer.

Example sequence diagram:

~~~mermaid
sequenceDiagram
    participant A as Actor
    participant S as Server
    participant DB as Database
    A->>S: POST transfer(ownerTargetId)
    S->>S: Authenticate actor and resolve document
    S->>DB: Check owner/tenant/membership/status
    DB-->>S: Trusted attributes
    S->>S: Evaluate transfer policy
    alt Deny or missing conditions
        S-->>A: 403/404 or valid error
    else Permit
        S->>DB: Transaction: conditional owner update
        DB-->>S: Row count and new state
        S->>S: Audit actor, oldOwner, newOwner, resource
        S-->>A: Transfer status
    end
~~~

### Preventing two conflicting transfer requests

Suppose Minh is currently the owner of `D-101`. Minh sends a command to transfer it to Lan, while another process concurrently transfers the document to Binh. If the server reads the owner first and then unconditionally writes `ownerId = Lan`, the result can overwrite a valid change.

One way to reduce risk is **compare-and-swap** on owner, version, and status:

~~~sql
-- Illustrates the update part; in practice, the actor's transfer permission
-- and the target's membership must also be checked inside the transaction.
UPDATE documents
SET owner_id = :validated_new_owner_id,
    version = version + 1
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND owner_id = :expected_current_owner_id
  AND status = 'draft'
  AND version = :expected_version
RETURNING id, owner_id, version;
~~~

If 0 rows are returned, the transaction must treat this as **conditions no longer met**; do not retry by dropping `owner_id` or `version`. Using an appropriate transaction or lock is critical if membership/approval verification conditions can also change concurrently.

**Ownership transfer is not tenant transfer.** Moving a resource from `T-A` to `T-B` is a different sensitive workflow that must account for child data, shared users, encryption keys, search indexes, replicas, export jobs, audit logs, retention requirements, and both tenants' policies. Do not perform it by changing `tenantId` in a regular PATCH.

## 9. List, search, export, and indirect access paths

A detail read endpoint might check ownership properly yet still leak data through lists and secondary paths. Policies must be enforced across the **entire result set**.

### Example: only the owner can view restricted documents

Suppose the read policy states: active tenant members can view `normal` documents; `restricted` documents can only be viewed by the owner or users with a valid read share. For a minimal version **without sharing yet**, a query is:

~~~sql
SELECT d.id, d.title, d.status
FROM documents AS d
JOIN tenant_memberships AS m
  ON m.tenant_id = d.tenant_id
 AND m.user_id = :authenticated_user_id
 AND m.status = 'active'
WHERE d.tenant_id = :verified_tenant_id
  AND (d.classification = 'normal'
       OR d.owner_id = :authenticated_user_id)
ORDER BY d.created_at DESC
LIMIT :limit OFFSET :offset;
~~~

When adding document sharing, the policy/query must be extended for **actual share permissions** rather than dropping the owner condition. Count queries, autocomplete, search, exports, and GraphQL resolvers must also restrict to the same scope **before** pagination or aggregation.

Signed URLs to object storage must not be issued merely because the client knows `fileId`. The server must check the file's relationship to the real document and the `attachment.download` action per policy. Export jobs must be restricted to the authorized resource set when the job is created and have validation rules when downloading results, even if ownership changed afterward.

### Caching and revoked permissions

If a Permit result “Minh can view `D-101`” is cached, after document ownership transfers to Lan, a stale cache may still grant Minh access even though the new policy no longer allows it. Authorization caches must be keyed by subject, action, resource, tenant, permission/ownership version, and affecting attributes, with expiration and invalidation mechanisms when they change. Do not share response caches between two users with different permissions simply because they call the same URL.

## 10. Audit and accountability

Every ownership change should have a minimal audit trail:

~~~json
{
  "event": "document.owner.transferred",
  "actorId": "user-minh",
  "resourceType": "document",
  "resourceId": "D-101",
  "tenantId": "T-A",
  "oldOwnerId": "user-minh",
  "newOwnerId": "user-lan",
  "decision": "Permit",
  "policyId": "document.transfer-ownership.v1",
  "requestId": "req-83d",
  "occurredAt": "2026-11-28T10:00:00Z"
}
~~~

IDs and timestamps are illustrative only. If the actor is an admin transferring the document on Minh's behalf, `actorId` is the admin and **must not be misrecorded as the old owner**. For impersonation/delegation cases, both the real actor and the effective subject must be recorded separately so investigators can trace who made the request.

The system should also log **deny decisions** with appropriate reason codes, while omitting tokens, passwords, sensitive content, or excessive personal data from logs. When durable auditing alongside writes is required, use a transaction + outbox event or equivalent mechanism; avoid reporting a successful ownership transfer if the record has not been updated.

## 11. Common security mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Trusting client-sent `ownerId` for authorization | User changes the ID to themselves to view/edit others' documents | Retrieve the owner from the real resource on the server |
| Checking only “logged in” or the editor role | **BOLA/IDOR**: an editor updates documents they do not own | Verify owner per resource and action |
| Comparing owner while omitting tenant | Permissions may cross organizational boundaries | Verify membership in the resource's tenant |
| Allowing PATCH on all fields, including `ownerId` | **Mass assignment / broken object property authorization** leading to ownership takeover | Allowlist updatable fields and use a dedicated transfer endpoint |
| Treating `createdBy` as always being the owner | Wrong permissions granted after ownership transfer or creation on behalf of another | Store and use the current owner properly |
| Assuming the owner gets every action | Owner can approve/delete/share when policy forbids it | Policy by action, state, and business rules |
| Not constraining state in the write statement | TOCTOU: editing a locked record or transferred owner | Conditional update, version/transaction |
| Transferring owner without checking recipient | Assigning resource to a disabled user or another tenant | Verify target and approval within scope |
| Protecting only the detail API | List/search/export/attachments still leak data | Uniform enforcement across all access paths |
| Caching Permit too long | Former owner continues reading data after losing access | Invalidate cache when ownership/policy changes |

In particular, **Insecure Direct Object Reference (IDOR)** is often a manifestation of **Broken Object Level Authorization (BOLA)**: a user replaces `D-101` in the URL with another document's ID and the server fails to check the target object's owner/tenant. Random UUIDs make ID guessing harder, but **do not replace authorization checks**.

## 12. Hands-on exercise and test matrix

Apply the example policy:

- All active tenant users can read `normal` documents in the tenant.
- `restricted` documents can only be read by the owner (in this scenario, no sharing exists yet).
- Only an active `editor` who is the owner can update a `draft` document.
- Ownership transfer is allowed only for an active `editor` owner, on a `draft` document, to an active recipient **in the same tenant** with the `editor` role; the transfer API is separately protected.
- All cases not matching the rules above are denied by default.

**Data:**

| Document | Tenant | Owner | Creator | Classification | Status |
| --- | --- | --- | --- | --- | --- |
| `D-1` | `T-A` | Minh | Minh | normal | draft |
| `D-2` | `T-A` | Lan | Minh | restricted | draft |
| `D-3` | `T-A` | Minh | Lan | normal | approved |
| `D-4` | `T-B` | Hoa | Hoa | normal | draft |

Minh and Lan are active `editor`s in `T-A`. Binh is an active `viewer` in `T-A`. Hoa is an active `editor` in `T-B`. No one is assigned membership in another tenant.

| Request | Expected | Reason |
| --- | --- | --- |
| Minh reads `D-1` | **Permit** | Same tenant, normal |
| Binh reads `D-1` | **Permit** | Active viewer can read normal |
| Minh reads `D-2` | **Deny** | Restricted, Minh is creator but **not owner** |
| Lan reads `D-2` | **Permit** | Lan is owner, active in tenant |
| Minh updates `D-1` | **Permit** | Active editor, owner, draft |
| Lan updates `D-1` | **Deny** | Editor in same tenant, but not owner |
| Minh updates `D-3` | **Deny** | Owner, but document is approved |
| Hoa reads `D-1` | **Deny** | Cross-tenant |
| Binh sends PATCH changing `D-1.ownerId` to Binh | **Deny** | PATCH has no permission to change owner |
| Minh transfers owner of `D-1` to Lan | **Permit** | Satisfies transfer policy |
| Minh transfers owner of `D-1` to Hoa | **Deny** | Recipient belongs to another tenant |
| Minh updates `D-1` after transferring to Lan | **Deny** | Minh is no longer the owner |
| Lan updates `D-1` after receiving ownership | **Permit** | Lan is new owner, active editor, draft |
| Minh transfers ownership of `D-3` | **Deny** | Approved does not allow transfer per policy |

### Scenario questions

1. Why is Minh having created `D-2` insufficient to grant read access to that restricted document?
2. If `GET /documents/:id` denies Minh access to `D-2` while `GET /documents` returns the name of `D-2`, where is the missing control?
3. If two requests to transfer `D-1` to Lan and Binh run concurrently, what condition must be guaranteed to avoid inadvertently overwriting the owner?
4. If the API allows `PATCH /documents/D-1` with body `{"ownerId":"user-minh"}`, is checking “Minh has the editor role” sufficient?
5. If ownership is transferred to Lan, which caches, exports, signed URLs, or running tasks must have their policies re-evaluated?

**Reference answers:** (1) Decisions use the current owner, not the creator as a default privilege. (2) The list query does not filter by per-resource permissions. (3) Constrain expected owner/version, verify the target, and execute within an appropriate transaction. (4) Not sufficient, because callers must not modify the owner attribute via regular PATCH and policy must evaluate the exact resource. (5) All access paths cached or granted based on the old ownership must be invalidated or re-evaluated per policy to prevent stale permissions from persisting unexpectedly.

### Authorization testing checklist

Test both **decision outcomes** and **actual effects on data**:

1. **Horizontal access:** two editors in the same tenant but different owners; only the true owner can edit.
2. **Cross-tenant:** owner/actor/target in different tenants; deny properly by scope.
3. **Mass assignment:** send `ownerId`, `tenantId`, or `createdBy` in PATCH; protected data remains unchanged.
4. **Creation:** attempt to specify another owner on creation; permit only via a defined owner-assignment action and policy.
5. **Transfer:** new/old owner, inactive recipient, two concurrent commands, and non-transferable resources.
6. **Status/context:** from `draft` to `approved`, role or membership changing while a session remains active.
7. **Derived data:** list/search/count, export, attachments, signed URLs, and job results must not leak unauthorized data.
8. **Audit:** record actual actor, before/after owner, resource, tenant, action, outcome, and policy; never lose trace when ownership changes.

## 13. Key takeaways

**Resource ownership is an object-level relationship used to make authorization decisions.** Systems must distinguish the current owner from the creator, actor, assignee, shared group, and tenant. Being the owner does not implicitly grant every permission: **subject + action + resource + context** together with RBAC, ABAC, ownership relationships, and tenant policies determine Permit or Deny. Retrieve owner and tenant from trusted server-side data, protect creation and ownership transfer with dedicated policies, bind changes inside transactions, and test both direct APIs and indirect access paths. When no valid Permit exists, **deny by default**.
