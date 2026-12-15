# Owner relationship: ownership relationships in relationship-based access control

Lan creates document D-17 in project P-10 of tenant A. Lan is allowed to edit the draft and view the document contents. Bình, in the same project, has the `editor` role, but **is not the owner of D-17**. If business rules stipulate that only the owner can share or transfer ownership, Bình cannot perform those two operations merely by holding the editor role.

One day later, Lan transfers D-17 to Mai to take over. If the API simply reads `ownerId` from JSON and updates the database without verifying the transferor, recipient, tenant, approval conditions, and consistency, a user could **assign themselves as owner** to seize control over the document.

**Owner relationship** is a relationship indicating **which subject is recorded as the owner or responsible party for a specific resource**. This relationship is often a key input to **Relationship-Based Access Control (ReBAC)**, but **an ownership relationship does not automatically imply every permission**.

Lesson objective: understand how to safely model, verify, use, modify, and revoke an owner relationship when making authorization decisions based on **subject–action–resource–context**, combining RBAC, ABAC, object-level permissions, tenant isolation, and server-side enforcement.

## 1. What is an owner relationship in authorization?

In the ReBAC model, policies rely on **relationship paths between subjects and resources**. A simple relationship looks like:

```text
user:Lan --[owner]--> document:D-17
```

Or represented as relationship triples/quads:

```text
(document:D-17, owner, user:Lan)
(document:D-17, editor, user:Binh)
(project:P-10, member, user:Lan)
(project:P-10, member, user:Binh)
```

Meaning:

- **Subject:** `user:Lan` is the authenticated subject looked up from an authoritative source.
- **Resource:** `document:D-17` is a specific object, not merely a generic document type.
- **Relation:** `owner` indicates that Lan currently holds an ownership relationship to D-17.
- **Action:** `document.read`, `document.update`, `document.share`, and `document.transfer_owner` each require **separate authorization rules**.
- **Context:** tenant, project, document state, sensitivity classification, timestamp, approvals, and MFA can further constrain permission validity.

An illustrative policy may specify:

```text
document.read:
  owner OR editor OR someone with read permission via project/ACL
  AND valid tenant/resource/context

document.update:
  (owner OR explicitly granted editor)
  AND document.state == draft
  AND valid tenant/resource/context

document.share:
  owner
  AND document.classification != restricted
  AND valid recipient
  AND sharing obligations fulfilled

document.transfer_owner:
  owner or an administrator authorized to perform independent transfer
  AND recipient within an acceptable scope
  AND approval/MFA/audit per policy
```

The rules above are **examples**, not mandatory properties of every ReBAC product. Some products allow editors to share; others allow owners only to read without exporting or deleting. It is necessary to specify **which permissions `owner` grants** instead of relying on an intuitive interpretation of the word "ownership".

## 2. Owner differs from role, creator, and tenant admin

A common design mistake is treating the following concepts as identical:

| Concept | Question it answers | Example |
| --- | --- | --- |
| **Creator / createdBy** | Who created the initial record? | Lan created D-17 on 12/11 |
| **Owner relationship** | Who is currently recorded as the owner per policy? | Mai owns D-17 after handover |
| **RBAC role** | Which role does the user hold within a scope? | Bình is an editor in P-10 |
| **ACL / direct grant** | Who is granted a specific action on the resource? | Bình has `document.read` permission on D-17 |
| **Tenant membership** | Who is a member of the tenant, and in what status? | Lan belongs to A, not B |
| **Tenant administrator** | Who manages the functions permitted by policy in the tenant? | Hạnh can manage memberships of A |
| **Business owner / data steward** | Who is responsible for data/processes from a business standpoint? | The Legal department is responsible for contracts |
| **Storage owner / service account** | Which infrastructure account owns the file or process? | `document-service` owns the object in storage |

**`createdBy` is not automatically the current `owner`.** After handover, `createdBy` may remain Lan in history, while the `owner` relationship becomes Mai. If the policy always uses `createdBy` to grant permissions, Lan could continue editing the document after ownership has been transferred.

Similarly, **the owner of D-17 is not a tenant admin**. Owning a document does not grant permission to assign tenant-wide roles, edit policies, read other users' documents, or access tenant B.

### Is ownership business data or a security permission?

An owner relationship can be both **a business fact** (the person responsible for maintaining the document) and **a basis for authorization**. Separate clearly:

1. **Stored relationship:** does the edge `D-17#owner@Lan` or `D-17#owner@Mai` currently exist?
2. **Permission definition:** which actions does the `owner` relation allow?
3. **Additional conditions:** is that action restricted by tenant, classification, state, SoD, or emergency policy?

Putting `ownerId` in the database without using it when making decisions does not establish an owner-based policy. Conversely, letting any user modify `ownerId` turns relationship data into a privilege escalation path.

## 3. Direct owner, group owner, and derived permissions

Not every application has a single human owner for each resource.

| Model | Representation | When appropriate | Warning |
| --- | --- | --- | --- |
| **Single direct owner** | D-17 has one owner, Lan | Personal documents, private drafts | Transfer must be atomic to avoid unintentionally having no owner |
| **Multiple owners** | Lan and Mai are co-owners | Business co-ownership | Must define who can transfer/remove another owner |
| **Group owner** | Legal group owns the contract | Departmental work | Group membership must be verified and revocable |
| **Inherited owner relation** | Project owner has administrative rights over child documents per policy | Project-level repository administration | Do not assume parent rights apply to all children by default |
| **Delegated permission** | Owner grants read permission to Bình | Sharing with restricted actions and duration | The share recipient **does not become an owner** |
| **Organization-level stewardship** | Data steward reviews data policies | Compliance governance | Business responsibility does not inherently grant all data permissions |

Example ReBAC diagram:

```mermaid
flowchart TD
    T["Tenant A"] --> P["Project P-10"]
    P --> D["Document D-17"]
    L["User Lan"] -- "owner" --> D
    B["User Bình"] -- "editor" --> D
    G["Group Legal"] -- "project member" --> P
    M["User Mai"] -- "group member" --> G
    P -. "parent; inherited only if policy defines" .-> D
```

A relationship path such as `Mai → Group Legal → Project P-10 → Document D-17` only creates a permission if **the policy enables the corresponding derivation**. The mere existence of a path in the graph does not equal Permit.

### Relationship syntax and derived permissions

Some graph-based policy models represent edges as:

```text
document:D-17#owner@user:Lan
document:D-17#editor@user:Binh
project:P-10#member@user:Mai
document:D-17#parent@project:P-10
```

And an illustrative definition:

```text
permission read  = owner OR editor OR (parent.member if visibility=project)
permission edit  = owner OR editor
permission share = owner
```

This is an **illustrative notation for relationships**, which does not mean every ReBAC tool accepts this syntax or combines ABAC conditions the same way. When using a specific engine, verify the semantics of relations, inheritance, conditions, edge deletion, and data consistency.

## 4. Tenant boundary and object-level permissions must always be checked

Lan is the owner of D-17 in tenant A. Lan does not automatically become the owner of another D-17 in tenant B, even if both tenants happen to use the same display ID string.

A secure decision must verify:

1. The subject is authenticated, and the account/membership is still valid.
2. Which tenant and project the document actually belongs to **according to the database**.
3. The owner relationship links to the **exact document and tenant**.
4. The actor is still permitted to use that relationship under the current policy.
5. The requested action falls within the permission set granted by `owner`.
6. Classification, state, time, and mandatory obligations meet requirements.

Do not accept the following fields from the client as proof:

```json
{
  "documentId": "D-17",
  "tenantId": "tenant-A",
  "ownerId": "user-lan",
  "isOwner": true,
  "canTransfer": true
}
```

The client can modify JSON arbitrarily. `ownerId` in a payload can only serve as **request input** in a dedicated API, such as "who to transfer ownership to"; it must never automatically become a **verified relationship**.

### Parent owner does not inherently hold all permissions on children

```text
Tenant A → Project P-10 → Folder F-7 → Document D-17 → Attachment A-3
```

The owner of P-10 may be allowed to manage the project member list, yet **does not** automatically have permission to read attachment A-3 labeled `restricted`. A document owner may edit document content, yet not download an attachment under legal hold.

If the policy specifies permission inheritance, it must define **which relations are inherited, which actions, how many levels, inheritance-blocking conditions, tenant boundaries, and the impact of moving resources**.

An old link to D-17 does not prove the owner relationship still holds after D-17 is moved to another project or after ownership has been revoked.

## 5. Resource creation: determining the owner server-side

When a user creates a document:

```http
POST /tenants/A/projects/P-10/documents
Content-Type: application/json

{
  "title": "Q4 Plan",
  "ownerUserId": "user-admin",
  "tenantId": "tenant-B"
}
```

If the API automatically persists every field into the database, a user can spoof ownership or tenant at creation time.

Sample flow:

1. Authenticate the principal, verify membership in the tenant and project.
2. Check the `document.create` action and project conditions.
3. Validate creatable content; **reject/ignore** `ownerUserId`, `tenantId`, and `createdBy` from the body on standard endpoints.
4. Create the document within the verified tenant/project.
5. Create the owner edge for the authenticated principal **or the recipient authorized by a create-on-behalf-of policy**, within the same transaction.
6. Write mandatory audit and outbox events; return the ID only after commit.
7. For systems synchronizing relationships outside the database, establish a clear effective state and avoid falsely reporting that permissions are already granted.

```ts
const documentDraft = {
  tenantId: verifiedProject.tenantId,
  projectId: verifiedProject.id,
  title: validatedTitle,
  createdByUserId: authenticatedPrincipal.id,
};

const ownerRelation = {
  documentId: newDocument.id,
  tenantId: verifiedProject.tenantId,
  subjectId: authenticatedPrincipal.id,
  relation: "owner" as const,
};
```

A business workflow like "assistant creates a document on behalf of a manager" requires an additional `document.create_for_other` action or an explicit delegation policy. Never allow changing the owner by default merely because the client can pass `ownerId`.

## 6. How must owner policies combine with RBAC/ABAC?

Assume a multi-tenant document system:

- The user must be an **active member of tenant A and the document's project**.
- Must have a direct `owner` relationship, direct `editor` relationship, or read access via project membership when the document has `project` visibility.
- Owner can `document.read`, `document.update` when the document is in `draft`, and `document.share` when classification is not `restricted`.
- Editor can `document.read` and `document.update` when `draft`.
- Project viewer can `document.read` if the document has `project` visibility.
- `document.transfer_owner` requires the owner, a valid target in the same tenant/project, transfer approval, and recent MFA per the example risk level.
- Every action must obey classification/clearance and tenant isolation.
- Relationship data, membership, approvals, and MFA evidence must come from **the server or a trusted service**, not from the request body.

| User and relationship | Action | State/context | Result |
| --- | --- | --- | --- |
| Lan is owner of D-17 | `document.read` | Correct tenant, sufficient clearance | ALLOW |
| Lan is owner of D-17 | `document.update` | D-17 is draft | ALLOW |
| Lan is owner of D-17 | `document.update` | D-17 is locked | **DENY** |
| Bình is editor of D-17 | `document.update` | D-17 is draft | ALLOW per policy |
| Bình is only project viewer | `document.update` | D-17 project visibility | **DENY** |
| Mai is project viewer | `document.read` | D-17 project visibility | ALLOW if clearance suffices |
| Mai is project viewer | `document.read` | D-17 private visibility | **DENY** without a dedicated relation |
| Lan is owner of D-17 | `document.share` | D-17 restricted | **DENY** per policy |
| Lan is owner of D-17 | `document.transfer_owner` | No valid approval/MFA | **Do not perform transfer** |
| Lan is owner in A | Any action on D-20 in B | Cross-tenant | **DENY** |

**Owner relationship** is a meaningful authorization condition, not a pass to bypass all ABAC conditions. If a document is locked under a legal policy, even the owner can be blocked from `update` or `delete`.

### Separation of Duties and owner

The creator of a payment request may simultaneously be the owner of the record, yet **must not self-approve that request**. For the `approve` action, a maker–checker policy must take precedence:

```text
owner(invoice) does not imply invoice.approve

ALLOW invoice.approve when:
  subject has approver role and scope
  AND invoice.state == submitted
  AND subject.id != invoice.submittedBy
  AND other threshold/approval conditions are valid
```

Do not design "owner gets every action", because it can nullify separation of duties or independent approval controls.

## 7. PDP and PEP: checking real relationships before execution

The **Policy Decision Point (PDP)** evaluates owner and other relationships. The **Policy Enforcement Point (PEP)** ensures the handler does not execute the action before receiving a valid allow decision.

```mermaid
sequenceDiagram
    actor U as User
    participant API as API / PEP
    participant DB as Resource + relationships
    participant PDP as Policy decision
    U->>API: PATCH /documents/D-17
    API->>API: Authenticate principal and action
    API->>DB: Load real document, tenant, membership, owner/editor
    DB-->>API: Verified data
    API->>PDP: subject + document.update + document + relations + context
    alt Unauthorized or evaluation error
        PDP-->>API: DENY / INDETERMINATE
        API-->>U: Do not edit; appropriate 403/404/error
    else PERMIT
        PDP-->>API: PERMIT with obligations if any
        API->>DB: Transaction, verify version and required permissions
        alt Commit succeeds
            DB-->>API: Updated
            API-->>U: Result containing only allowed fields
        else Conflict/error
            DB-->>API: Rollback
            API-->>U: Error/conflict, do not report success
        end
    end
```

Ensure **the PDP is invoked on every path capable of performing the action**: REST, GraphQL, RPC, WebSocket, file download, bulk export, background jobs, and list queries. Merely hiding a "Share" button in the frontend does not stop users from calling the API directly.

## 8. TypeScript: making permission decisions with the owner relationship

This section builds **framework-independent TypeScript pseudocode**. A real application must validate data from HTTP, the database, and policy services at runtime.

### 8.1. Data types and relationship source

```ts
type Action =
  | "document.read"
  | "document.update"
  | "document.share"
  | "document.transfer_owner";

type Role = "viewer" | "editor" | "manager";
type Clearance = "internal" | "restricted";

type Membership = {
  userId: string;
  tenantId: string;
  projectId: string;
  role: Role;
  clearance: Clearance;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  projectId: string;
  visibility: "private" | "project";
  classification: Clearance;
  state: "draft" | "locked";
  version: number;
};

type VerifiedRelation = {
  documentId: string;
  tenantId: string;
  subjectId: string;
  relation: "owner" | "editor";
  status: "active" | "revoked";
  version: number;
};

type VerifiedTransferTarget = {
  userId: string;
  tenantId: string;
  projectId: string;
  active: boolean;
};

type Context = {
  nowMs: number;
  sessionMfaAtMs: number | null;
  transferApproved: boolean;
  requestedTransferTargetId: string | null;
  target: VerifiedTransferTarget | null;
};

type Decision =
  | { effect: "ALLOW"; reason: "POLICY_MATCHED" }
  | { effect: "DENY"; reason: string };

const CLASSIFICATION_LEVEL: Record<Clearance, number> = {
  internal: 0,
  restricted: 1,
};

const TRANSFER_MFA_MAX_AGE_MS = 5 * 60 * 1000;
const deny = (reason: string): Decision => ({
  effect: "DENY", reason,
});
```

`VerifiedRelation` describes an edge **loaded from an authoritative relationship source**; not `{ relation: "owner" }` sent by the client. `VerifiedTransferTarget` must be queried for the target user and actual tenant/project. The `Verified...` prefix is only a **design contract** and does not confer trust by itself if the caller constructs objects from unverified JSON.

This example models a single direct owner per document; multiple owners or group owners require separate policies and invariants, and should not be added haphazardly by changing a type field.

### 8.2. Policy function by relationship and action

```ts
function authorizeDocument(input: {
  actorId: string;
  membership: Membership | null;
  document: Document | null;
  relations: readonly VerifiedRelation[];
  action: Action;
  context: Context;
}): Decision {
  const {
    actorId, membership, document, relations, action, context,
  } = input;

  if (!membership || !membership.active || !document ||
      membership.userId !== actorId) {
    return deny("SUBJECT_OR_RESOURCE_INVALID");
  }

  if (membership.tenantId !== document.tenantId ||
      membership.projectId !== document.projectId) {
    return deny("TENANT_OR_PROJECT_MISMATCH");
  }

  const userLevel = CLASSIFICATION_LEVEL[membership.clearance];
  const resourceLevel = CLASSIFICATION_LEVEL[document.classification];
  if (userLevel === undefined || resourceLevel === undefined ||
      userLevel < resourceLevel) {
    return deny("CLASSIFICATION_DENIED");
  }

  // Only active relations on the exact document/tenant/user are effective.
  const hasRelation = (relation: VerifiedRelation["relation"]) =>
    relations.some((r) =>
      r.relation === relation &&
      r.status === "active" &&
      r.documentId === document.id &&
      r.tenantId === document.tenantId &&
      r.subjectId === actorId
    );

  const isOwner = hasRelation("owner");
  const isEditor = hasRelation("editor");
  const isProjectReader = document.visibility === "project" &&
    ["viewer", "editor", "manager"].includes(membership.role);

  if (action === "document.read") {
    if (isOwner || isEditor || isProjectReader) {
      return { effect: "ALLOW", reason: "POLICY_MATCHED" };
    }
    return deny("READ_RELATION_NOT_GRANTED");
  }

  if (action === "document.update") {
    if (document.state !== "draft") {
      return deny("DOCUMENT_LOCKED");
    }
    if (isOwner || isEditor) {
      return { effect: "ALLOW", reason: "POLICY_MATCHED" };
    }
    return deny("EDIT_RELATION_NOT_GRANTED");
  }

  if (action === "document.share") {
    if (!isOwner) return deny("ONLY_OWNER_CAN_SHARE");
    if (document.classification === "restricted") {
      return deny("RESTRICTED_SHARE_FORBIDDEN");
    }
    // Share permission must still check recipient, scope, and specific grant
    // in the provisioning action; never write ACLs directly from client body.
    return { effect: "ALLOW", reason: "POLICY_MATCHED" };
  }

  if (action === "document.transfer_owner") {
    if (!isOwner) return deny("ONLY_OWNER_CAN_TRANSFER");
    if (document.state === "locked") {
      return deny("DOCUMENT_LOCKED");
    }
    if (!context.transferApproved) {
      return deny("TRANSFER_APPROVAL_REQUIRED");
    }

    const target = context.target;
    if (!target || !target.active ||
        target.tenantId !== document.tenantId ||
        target.projectId !== document.projectId ||
        target.userId !== context.requestedTransferTargetId ||
        target.userId === actorId) {
      return deny("INVALID_TRANSFER_TARGET");
    }

    if (!Number.isSafeInteger(context.nowMs) ||
        context.nowMs <= 0 ||
        context.sessionMfaAtMs === null ||
        !Number.isSafeInteger(context.sessionMfaAtMs) ||
        context.sessionMfaAtMs > context.nowMs ||
        context.nowMs - context.sessionMfaAtMs >
          TRANSFER_MFA_MAX_AGE_MS) {
      return deny("RECENT_MFA_REQUIRED");
    }

    return { effect: "ALLOW", reason: "POLICY_MATCHED" };
  }

  return deny("UNKNOWN_ACTION");
}
```

**Key takeaways:**

1. Relations are matched against the **actual document ID and tenant ID**, not only `actorId`.
2. Owner does not automatically bypass clearance, membership, or project scope.
3. Editor cannot share or transfer merely because they have update permission.
4. A project `viewer` only reads `visibility=project` documents; private documents require a separate relation.
5. Reading does not imply updating, and sharing does not imply granting admin roles.
6. MFA/approval and recipient must be **server-verified** when transferring ownership.
7. Unrecognized actions or insufficient data must never default to Allow.

The function above evaluates only **the core conditions**. When executing `document.share`, the PEP/provisioning layer must specifically check the **recipient, shared permissions, duration, and grant obligations**; using only the Permit from `document.share` and writing arbitrary ACLs from the client would be a security flaw. Likewise, if policy forbids changing owner in other legal states, add explicit rules rather than relying on role names.

## 9. SQL: verifying owner relationships in the exact tenant/document

Assume the tables:

```text
documents(id, tenant_id, project_id, state, classification, version)
project_memberships(user_id, tenant_id, project_id, active, role)
document_relations(id, document_id, tenant_id, relation, subject_id, status, version)
```

A dangerous query:

```sql
-- Insufficient: knowing a document ID without verifying owner/tenant.
SELECT *
FROM documents
WHERE id = :documentId;
```

A query checking the **actor's active owner relationship** on the document within the tenant/project:

```sql
SELECT
  d.id,
  d.tenant_id,
  d.project_id,
  d.state,
  d.classification,
  d.version,
  dr.id AS owner_relation_id,
  dr.version AS owner_relation_version
FROM documents AS d
JOIN document_relations AS dr
  ON dr.document_id = d.id
 AND dr.tenant_id = d.tenant_id
 AND dr.relation = 'owner'
 AND dr.status = 'active'
 AND dr.subject_id = :verifiedActorId
JOIN project_memberships AS m
  ON m.user_id = :verifiedActorId
 AND m.tenant_id = d.tenant_id
 AND m.project_id = d.project_id
 AND m.active = TRUE
WHERE d.id = :documentId
  AND d.tenant_id = :verifiedTenantId
  AND d.project_id = :verifiedProjectId;
```

The query above verifies the baseline link. **It does not yet prove ALLOW for every action.** You must still check `document.state`, classification/clearance, approvals, MFA, and the specific rules of `document.update/share/transfer_owner`.

The keys `:verifiedActorId`, `:verifiedTenantId`, and `:verifiedProjectId` must come from server-verified identity and scope. The client-chosen resource ID is a **lookup input**, not a self-issued permission grant.

### Avoiding OR clauses that leak across tenants

```sql
-- WRONG: the owner branch is not explicitly bound to the tenant.
WHERE d.tenant_id = :tenantId AND m.role = 'editor'
   OR dr.subject_id = :userId;
```

Due to operator precedence, the `OR` branch can let an out-of-scope relation bypass the tenant condition. Conditions must be designed with **shared scoping**, proper parentheses, and tested against identical IDs/roles in other tenants.

Database foreign keys and unique constraints are also important: preventing relations from pointing to deleted documents, duplicate owners violating policy, or a tenant A relation attached to a tenant B document. In multi-tenant systems, a composite foreign key on `(tenant_id, document_id)` helps protect consistency at the storage layer.

## 10. Transferring owner is a dedicated action, not an arbitrary PATCH

An easily overlooked vulnerability:

```http
PATCH /documents/D-17
Content-Type: application/json

{
  "title": "New plan",
  "ownerUserId": "user-attacker"
}
```

If a generic update endpoint permits modifying `ownerUserId`, an attacker can grant themselves the owner relationship. **Disallow mass assignment of ownership fields** and use a dedicated action:

```http
POST /tenants/A/projects/P-10/documents/D-17/transfer-owner
Content-Type: application/json

{ "newOwnerUserId": "user-mai", "approvalRequestId": "AR-77" }
```

**This request only expresses intent**, not proof that `AR-77` is approved or that Mai belongs to the project. The server must load trusted approval and membership records.

### Ownership transfer lifecycle

```mermaid
stateDiagram-v2
    [*] --> owned_by_lan
    owned_by_lan --> transfer_requested: request transfer to Mai
    transfer_requested --> rejected: ineligible
    transfer_requested --> approved: valid reviewer approves
    approved --> owned_by_mai: transaction replaces relation
    approved --> failed: conflict / persistence failure
    failed --> approved: authorized retry
    rejected --> owned_by_lan: owner unchanged
```

Transfer requires a clear effective point: after commit, the former owner no longer holds permissions **derived from the owner relationship**. The former owner may still retain other permissions if an independent `editor` grant exists; revoking all permissions requires checking and handling **those other relationships**, not just deleting one edge.

### TypeScript PEP for ownership transfer

```ts
// Pseudocode. DB/auth/approval helpers are defined by the application.
async function transferDocumentOwnerEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  const targetUserId = parseUserId(request.body.newOwnerUserId);
  const approvalRequestId = parseApprovalId(
    request.body.approvalRequestId,
  );
  if (!targetUserId || !approvalRequestId) return badRequest();

  try {
    return await db.transaction(async (tx) => {
      // Lock document, owner relation, and related data per the
      // defined consistency strategy.
      const document = await tx.documents.findForUpdate({
        id: request.params.documentId,
        tenantId: request.params.tenantId,
        projectId: request.params.projectId,
      });
      if (!document) return notFound();

      const membership = await tx.memberships.findActiveForUpdate({
        userId: principal.id,
        tenantId: document.tenantId,
        projectId: document.projectId,
      });

      const relations = await tx.relations.findForDocumentForUpdate({
        documentId: document.id,
        tenantId: document.tenantId,
      });

      const target = await tx.memberships.loadVerifiedTransferTarget({
        userId: targetUserId,
        tenantId: document.tenantId,
        projectId: document.projectId,
      });

      // Do not trust approval ID as proof of approval.
      const approved = await tx.approvals.verifyTransfer({
        requestId: approvalRequestId,
        actorId: principal.id,
        documentId: document.id,
        currentOwnerId: principal.id,
        newOwnerId: targetUserId,
        tenantId: document.tenantId,
      });

      const session = await loadTrustedSessionAssurance(principal);
      const decision = authorizeDocument({
        actorId: principal.id,
        membership,
        document,
        relations,
        action: "document.transfer_owner",
        context: {
          nowMs: Date.now(),
          sessionMfaAtMs: session.lastVerifiedMfaAtMs,
          transferApproved: approved,
          requestedTransferTargetId: targetUserId,
          target,
        },
      });
      if (decision.effect !== "ALLOW") return forbidden();

      const priorOwner = relations.find((r) =>
        r.relation === "owner" &&
        r.status === "active" &&
        r.subjectId === principal.id
      );
      if (!priorOwner) return conflict();

      // A single DB statement/transaction must swap the owner atomically.
      // Unique constraint / version condition prevents two owners violating policy.
      const changed = await tx.relations.replaceSingleOwner({
        documentId: document.id,
        tenantId: document.tenantId,
        expectedOwnerRelationVersion: priorOwner.version,
        oldOwnerId: principal.id,
        newOwnerId: targetUserId,
      });
      if (changed !== 1) throw new Error("STALE_OWNER_RELATION");

      await tx.audit.insert({
        actorId: principal.id,
        action: "document.transfer_owner",
        documentId: document.id,
        tenantId: document.tenantId,
        oldOwnerId: principal.id,
        newOwnerId: targetUserId,
        approvalRequestId,
        result: "SUCCESS",
      });

      await tx.outbox.insert({
        type: "document.owner_transferred",
        documentId: document.id,
        tenantId: document.tenantId,
        newOwnerId: targetUserId,
      });

      return ok({ documentId: document.id });
    });
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable();
  }
}
```

**This is pseudocode**, not the API of a specific ORM or framework. In production:

- `replaceSingleOwner` must preserve the **only one active owner** invariant if the product chooses single-owner, or apply clear rules for multi-owner.
- Approval must be bound to the **exact actor, document, former owner, recipient, tenant, revision, and expiration**; never reuse an "approved" ticket for another operation.
- If policy requires an independent approver, verify SoD using trusted identities and address users holding multiple accounts.
- The transaction must ensure membership, ownership, and approval cannot be modified contrary to policy before commit; locking only the document may be insufficient.
- Audit/outbox must be consistent with the transfer; never record a "transferred" event if the transaction rolls back.
- Retries must be idempotent, never transferring ownership twice from one approval or from a stale relation record.
- When permissions live in an external policy graph/service outside the DB, implement state synchronization and verification so the new owner is not reported as effective until updates complete.

Specifically, **changing the owner is not an allowed PATCH field** of `document.update`. If transfer without approval is desired for certain low-sensitivity documents, that must be a **dedicated, reviewed, and tested policy**, never a skipped check when the approval service fails.

## 11. Revocation, stale relationships, and consistency

An owner permission can change at T2 while a request was permitted at T1:

```text
T1: Lan is still owner of D-17, PDP returns PERMIT for document.update.
T2: Ownership of D-17 is transferred to Mai.
T3: Request handler from T1 still runs UPDATE D-17 based on the stale Permit.
```

If policy requires permissions to remain valid at commit time, the system must address **time-of-check to time-of-use (TOCTOU)**:

- Use appropriate transactions/locks and versions on the relation, document, and membership.
- Re-verify that the subject is still owner or editor immediately before writing if the contract requires it.
- Conditional write statements must be bound to the checked resource and state.
- On conflict, roll back/retry **with a fresh permission evaluation**, rather than continuing on the stale Permit.
- For background jobs, check grants/ownership at worker execution time per policy.

**Caching owner relations** is also a risk area. If Lan is no longer owner yet the cache still holds `D-17#owner@Lan`, Lan could continue editing the document. Apply TTLs, invalidation, versions/epochs, or consistency mechanisms aligned with action risk.

### Do not derive permanent permissions from past events

An event like `DOCUMENT_CREATED_BY_LAN` or `OWNER_TRANSFERRED_TO_MAI` in the audit log is historical evidence; it does not replace the **currently active owner relationship**. Permissions must rely on an authoritative data source at the time of request, with a clear consistency strategy.

### Owner disabled or leaving the tenant

If an owner leaves the organization:

1. Inactive membership must be respected immediately by the PEP per policy.
2. Define who has permission to **reassign orphaned documents**.
3. Administrative reassignment must have its own action, scope, approval/audit.
4. Avoid letting high-privilege service accounts arbitrarily claim ownership "to keep the system running".
5. Review grants and sharing links issued by the former owner if business rules require it.

An ownerless document may require an `unassigned` state, a handover queue, or a group steward. **Never treat `ownerId=null` as a condition automatically allowing all members to edit.**

## 12. List, search, bulk, field, and descendant authorization

Owner relationships are frequently used in list filters:

```sql
-- List of documents where the actor is currently owner in the tenant.
SELECT d.id, d.project_id, d.title
FROM documents AS d
JOIN document_relations AS r
  ON r.document_id = d.id
 AND r.tenant_id = d.tenant_id
 AND r.relation = 'owner'
 AND r.status = 'active'
WHERE r.subject_id = :verifiedActorId
  AND d.tenant_id = :verifiedTenantId
ORDER BY d.id
LIMIT :pageSize;
```

This query only identifies the set of documents with an owner relationship. If classification, membership, state, or access-suspension conditions exist, they must still be applied before releasing data. For resources readable via viewer/editor/group, the complete list must combine **properly scoped** permission sources.

Commonly missed paths:

| Access path | Why an owner check alone is insufficient |
| --- | --- |
| `GET /documents/:id` | Owner may be blocked by tenant/clearance or resource state |
| `GET /documents` / search | Owner filter must combine membership, classification, and pagination |
| `POST /documents/bulk-export` | A Permit on D-17 does not authorize exporting the entire batch |
| `GET /documents/:id/attachments` | Document owner does not automatically have rights to sensitive files if policies differ |
| `GET /documents/:id/versions` | Older versions may contain secret fields or different owners |
| `PATCH /documents/:id` | Mass assignment of `ownerId` and sensitive fields can escalate privileges |
| GraphQL `document.owner` | May leak the owner's identity when the caller lacks permission to know |
| PDF/CSV worker | Service account may bypass current subject and owner checks |
| Signed download URL | Links issued before ownership revocation may remain usable |
| Shared cache | Payloads for the owner may leak to viewers if cache keys are incorrect |

Merely omitting the `ownerId` field from an API response does not protect update/share/transfer actions. Conversely, exposing the owner publicly also requires a dedicated policy if it is sensitive metadata.

### Permissions on child data

If the owner of D-17 has permission to read attachments, verify that the attachment actually belongs to D-17, belongs to the right tenant, and has an appropriate classification. Do not trust `documentId` in the URL if the actual file belongs to another document. When deleting or transferring ownership of a parent, evaluate the impact on child ACLs, owner caches, and previously issued signed URLs.

## 13. Security bugs related to the owner relationship

| Bug | Consequence | Prevention |
| --- | --- | --- |
| Trusting client-sent `isOwner=true` | User claims owner relationship | Look up relations from trusted server/database |
| Using `createdBy` as permanent owner | Creator retains access after transfer | Separate active owner relation; `createdBy` is historical only |
| Allowing users to PATCH `ownerId` | Document takeover, privilege escalation | Dedicated transfer action and field allowlist |
| Checking owner without checking tenant | Cross-tenant boundary bypass | Bind relation to real document/tenant |
| Treating owner as having all permissions | Owner self-approves, deletes, exports against policy | Action matrix and ABAC/SoD conditions |
| Treating project owner as having all child rights | Exposure of restricted attachments/comments | Explicit inheritance, object and field checks |
| Group owner without membership check | Former group members keep accessing | Active membership, cache invalidation |
| Granting share equals adding owner | Share recipient takes over | `viewer/editor` relations distinct from `owner` |
| Transfer without checking target membership | Document transferred to a user in another tenant | Validate user, tenant, project, and status |
| Approval not bound to revision or recipient | Swapping target after approval | Bind approval to content/version |
| Two owners violating single-owner invariant | Two people administer unintentionally | Transactions, unique constraints, conflict handling |
| Stale owner remaining in cache | Continues updating after ownership transfer | Appropriate TTL/invalidation/versioning |
| Reparenting without reviewing relations | Old project owner permissions still apply | Move policy and relation recalculation |
| Protecting REST while skipping GraphQL/jobs | Owner action check bypass | PEP at every execution boundary |
| PDP/relationship store error falls back to public | Failure turns into Permit | Deny by default/fail closed |
| List query filters only owner, not classification | Leakage of unauthorized metadata | Full policy before serialization/counting |
| Logs record tokens or document contents | Audit becomes a sensitive data store | Log metadata only, restrict access |

### 403, 404, and system errors

A cross-tenant document may return `404` per contract to avoid disclosing existence; an authenticated actor lacking permission may receive `403`. If the relationship store or PDP fails, return an appropriate service error (such as `503`) and **do not execute the action**. Never turn a failure to read the owner into `owner = everyone` or `defaultAllow = true`.

## 14. Testing the owner relationship: positive, negative, and fault injection

A test suite should include multiple users, multiple documents, two tenants, and a real ownership transfer.

Fixture:

```text
Tenant A / Project P-10
  Lan: active member, restricted clearance
  Bình: active member, internal clearance
  Mai: active member, restricted clearance
  An: active member, internal clearance

D-17: tenant A, P-10, private, internal, draft
  owner = Lan, editor = Bình
D-18: tenant A, P-10, project-visible, internal, draft
  owner = Mai
D-19: tenant A, P-10, private, restricted, locked
  owner = Lan

Tenant A / Project P-20
  D-20: owner = An
Tenant B / Project P-30
  D-30: owner = Another user in B
```

| Case | Request | Expected |
| --- | --- | --- |
| 1 | Lan reads D-17 she owns | ALLOW |
| 2 | Lan updates D-17 while draft | ALLOW |
| 3 | Bình with editor relation updates draft D-17 | ALLOW |
| 4 | Bình uses editor to transfer owner of D-17 | **DENY** |
| 5 | Mai reads project-visible D-18 | ALLOW if policy conditions met |
| 6 | An in same project with no relation reads private D-17 | **DENY** |
| 7 | Lan edits D-19 despite being owner, while locked | **DENY** |
| 8 | Bình reads restricted D-19 even with hypothetical editor grant | **DENY** due to insufficient clearance |
| 9 | Lan accesses D-30 in tenant B | **DENY** |
| 10 | Lan uses D-17 owner relation to operate on D-20 | **DENY** |
| 11 | Client sends `isOwner=true` without an existing relation | Does not become Allow |
| 12 | Client sends `ownerId=Lan` in PATCH D-18 body | Owner unchanged |
| 13 | Lan shares internal D-17 using owner permission | ALLOW if recipient and grant policy valid |
| 14 | Lan shares restricted D-19 | **DENY** per policy |
| 15 | Lan transfers D-17 to Mai with valid approval/MFA | ALLOW and only one active owner |
| 16 | Lan transfers D-17 to tenant B user | **DENY** |
| 17 | Lan transfers D-17 to user outside P-10 | **DENY** per policy |
| 18 | Lan transfers D-17 using approval for another recipient | **DENY** |
| 19 | Lan transfers D-17 with stale MFA | **DENY** |
| 20 | Bình tries using editor to spoof owner on transfer API | **DENY** |
| 21 | After transfer, Lan is no longer owner and has no independent grant | Owner-only actions must **DENY** |
| 22 | After transfer, Bình still has independent editor | Can still update if policy allows |
| 23 | Two concurrent transfer requests from Lan to two targets | Does not create two owners violating invariant |
| 24 | Owner swap transaction fails during audit write | Roll back, do not report transferred |
| 25 | Retry after commit when client lost response | Does not transfer a second time unintentionally |
| 26 | Relation store times out while verifying owner | Fail closed, do not release or modify document |
| 27 | Cache still holds old owner after revocation | Does not grant Permit beyond consistency commitment |
| 28 | Group owner: user has left the group | Cannot use expired group-based access |
| 29 | Document moved to another project before update commit | Does not use old owner scope contrary to policy |
| 30 | List/search for Lan | Does not return D-30 or unauthorized restricted metadata |
| 31 | GraphQL nested owner/attachment | Does not leak unauthorized owner or files |
| 32 | Bulk export containing D-17 and D-30 | Does not export tenant B's D-30 |
| 33 | Worker processes job after ownership changes | Re-evaluates relationship/grant per policy |
| 34 | User with tenant admin role lacking `document.transfer_owner` | Cannot transfer unless policy grants it |
| 35 | Soft-delete document then request operation via old owner relation | Does not treat resource as active if policy forbids |
| 36 | Policy engine returns `NOT_APPLICABLE` or `INDETERMINATE` | Does not execute action |

For **DENY**, check more than status codes: confirm the document/relations are **unchanged**, no files are released, the outbox has no success event, and unauthorized data is not leaked in responses or logs.

### Integration test pseudocode

```ts
test("cannot self-assign owner via generic PATCH", async () => {
  const response = await api.patch("/documents/D-18")
    .asUser("user-lan")
    .withBody({ title: "X", ownerUserId: "user-lan" });

  expect(response.status).not.toBe(200);
  expect(await relations.ownerOf("D-18")).toBe("user-mai");
});

test("owner of D-17 cannot edit D-20", async () => {
  const response = await api.patch("/documents/D-20")
    .asUser("user-lan")
    .withBody({ title: "Invalid" });

  expect(response.status).not.toBe(200);
  expect(await documents.titleOf("D-20")).not.toBe("Invalid");
});

test("owner transfer does not commit if mandatory audit fails",
  async () => {
    auditRepository.failNextInsert();

    const response = await api.post(
      "/documents/D-17/transfer-owner",
    ).asUser("user-lan")
     .withApprovedTransferTo("user-mai")
     .withFreshMfa();

    expect(response.status).not.toBe(200);
    expect(await relations.ownerOf("D-17")).toBe("user-lan");
    expect(await outbox.countFor("D-17", "owner_transferred"))
      .toBe(0);
  }
);
```

This is **pseudocode**; API helpers and fixtures must be implemented according to the real framework. Add policy unit tests for every action, API/worker integration tests, and transaction/concurrency tests.

## 15. Auditing owner relationships and policy governance

Owner changes deserve structured audit logging because they can **alter the effective permissions of many people**.

Example event:

```json
{
  "eventType": "DOCUMENT_OWNER_TRANSFERRED",
  "actorId": "user-lan",
  "tenantId": "tenant-A",
  "resourceType": "document",
  "resourceId": "D-17",
  "oldOwnerId": "user-lan",
  "newOwnerId": "user-mai",
  "action": "document.transfer_owner",
  "approvalRequestId": "AR-77",
  "policyVersion": "document-rebac-v4",
  "relationVersion": 9,
  "result": "SUCCESS",
  "correlationId": "req-918"
}
```

Emit **TRANSFERRED/SUCCESS** only when the relationship-swap transaction has committed per contract. When an attempt is Denied or relationship evaluation fails, use corresponding events such as `AUTHORIZATION_DENIED` or `RELATIONSHIP_EVALUATION_FAILED`; never misreport a successful transfer.

Audits should help verify:

- **Who** requested the owner relationship change? Direct actor or delegated service?
- **On which resource**, in which tenant/project?
- **Before and after**, who is the owner?
- **Which action** was decided Permit/Deny under which policy version?
- **Who approved**, with what approval evidence, and was it tampered with afterward?
- **Did the transaction commit**, and have old permissions expired per contract?
- **Are there anomalies** such as self-claiming owner, bulk transfers, or cross-tenant transfers?

Audit logs must restrict read/write access and omit tokens, secrets, unnecessary document content, or raw MFA evidence. If the system logs sharing/access rights derived from ownership, distinguish **authorization decision events** from **relationship change events**.

### Governing ReBAC policies

When changing the meaning of `owner` from "can read and edit" to "can read, edit, and share", **every existing owner can gain expanded privileges** even though no relationship edges changed. Therefore, **owner-based permission definitions** must also undergo versioning, review, regression testing, and auditing.

A secure policy must specify which actions the owner relation grants, which child permissions it carries, whether classification or state exceptions apply, and how revocation/permission caching behave.

## 16. Case study

A contract management application has the structure:

```text
Tenant -> Project -> Contract -> Attachment
```

Policy:

1. `contract.owner` can read and edit **draft contracts** if tenant/project membership is active.
2. `contract.owner` may propose sharing the contract, yet **cannot share directly** if the contract is labeled `restricted`.
3. Transferring owner requires independent approval, a recipient who is a valid project member, and audit logging.
4. The owner **cannot self-approve** a contract they submitted; approval is an action with its own policy and SoD.
5. Permissions on attachments depend on parent–child relationships and classification; not all files are included by default.
6. Every request checks tenant, resource, and active relationships server-side; evaluation errors never become Permit.

Data:

| Subject/resource | Status |
| --- | --- |
| Lan | Member of tenant A, project P-1 |
| Bình | Member of tenant A, P-1, editor role |
| Mai | Member of tenant A, P-1, approver |
| Hà | Member of tenant B |
| C-10 | Contract in tenant A/P-1, owner Lan, `draft`, internal |
| C-20 | Contract in tenant A/P-1, owner Bình, `submitted`, restricted |
| C-30 | Contract in tenant B, owner Hà |
| A-7 | Restricted attachment belonging to C-10 |

**Decide according to the policy:**

| Request | Suggested answer |
| --- | --- |
| Lan reads C-10 | **ALLOW** if all other conditions are valid |
| Lan edits draft C-10 | **ALLOW** |
| Lan edits C-20 because same project | **Do not infer Allow** from project role or C-10 ownership |
| Bình self-approves submitted C-20 | **DENY** if Bình is the submitter, per SoD |
| Lan transfers owner of C-10 to Mai with valid approval | **ALLOW** if target/scope/audit are satisfied |
| Lan transfers C-10 to Hà in tenant B | **DENY** per cross-tenant policy |
| Lan changes `ownerId` via PATCH C-20 | **DENY**, mass assignment rejected |
| Lan downloads restricted A-7 without sufficient clearance | **DENY** despite owning the parent contract |
| Lan shares internal C-10 with a valid user | Can ALLOW if sharing permission/specific grant rules pass |
| Bình shares restricted C-20 | **DENY** per policy |
| After transferring C-10 to Mai, Lan uses old owner rights to edit | **DENY** if no other grant exists for the action |
| PDP cannot read the owner relationship | **Do not execute**, classify as an appropriate system error |

**Open question:** Mai is appointed "contract steward" in the task management system. Should we automatically assign the `contract.owner` relationship in the legal system and grant Mai all contract permissions?

**Hint:** Never automatically infer an authorization relationship from a business responsibility label. Verify the data source, relationship mapping between the two systems, tenant/project, approvals, derived permissions, and impact on the previous owner. Ownership synchronization must be a controlled provisioning process, not an arbitrary `ownerId` string swap.

## Key takeaways

**Owner relationship** indicates **which subject currently holds an ownership relationship to a specific resource** and is a cornerstone of ReBAC. Yet **owner does not equate to creator, admin role, rights over all resources, or all actions**. To make safe decisions, the server must verify the active relationship on the exact resource/tenant, check the action, membership, object scope, ABAC, SoD, and mandatory obligations. Creating, sharing, transferring, or revoking ownership must all go through dedicated actions with transactions, mass-assignment protection, cache/concurrency handling, and auditing. When no valid relationship exists or permissions cannot be verified, **deny by default and fail closed**; a Permit result is valid only at an enforcement point that has verified everything completely.
