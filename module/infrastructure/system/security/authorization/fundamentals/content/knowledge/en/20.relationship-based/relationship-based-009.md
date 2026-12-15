# Relationship change — Changing relationships in relationship-based access control

> **Chapter:** Relationship-based  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Topic:** Safely managing **creating, updating, revoking, and expiring permission relationships** in ReBAC, from policies deciding who may modify an edge to post-change consistency.

In a collaboration system, `u17` owns document `doc42` and shares it with `u18`. The system creates a relationship:

~~~text
document:doc42#viewer@user:u18
~~~

Using that relationship, the **Relationship-Based Access Control (ReBAC)** engine can decide that `u18` may read the document. However, if an API allows callers to submit and store arbitrary relationships, `u18` could create:

~~~text
document:doc42#owner@user:u18
~~~

At that point, a read permission check may still behave **correctly against the stored data**, while the permission data itself was **altered without authorization**. Protecting ReBAC therefore requires asking not only "who currently has what relationship?" but also **"who is allowed to create, delete, or replace which relationship, on which object, in which tenant?"**

**Relationship change** means modifying edges in the relationship graph used by the PDP to derive permissions. These operations are **sensitive operations** and must go through subject authentication, action resolution, resource resolution, policy evaluation, server-side enforcement, consistency controls, and auditing. This lesson connects the **subject – action – resource – context** model, RBAC, ABAC, object-level permissions, tenant isolation, and BFLA/BOLA flaws.

After this lesson, you will be able to:

- Distinguish a **permission check** from a **relationship mutation**.
- Model user, group, project, and document relationships using tuples/graphs.
- Design policies for **who may add/revoke which relation** and prevent self-granting.
- Handle inherited permissions, group memberships, parent changes, ownership transfers, and cross-tenant sharing.
- Design transactions, revisions, consistency, cache invalidation, idempotency, and auditing.
- Write TypeScript, SQL examples, and tests for realistic grant/revoke scenarios.

## 1. What are relations and relationship changes?

A *relation* describes a link between entities:

~~~text
document:doc42#owner@user:u17
document:doc42#viewer@user:u18
group:g7#member@user:u19
project:p1#viewer@group:g7#member
document:doc42#parent@project:p1
~~~

This is an **illustrative tuple syntax**: resource type/ID, relation name, subject type/ID. Zanzibar-like engines, graph-policy services, or custom implementations each have their own schemas and semantics.

In a specific policy, permissions can be derived from relationships:

~~~text
document.readContent =
  owner
  OR direct viewer
  OR viewer of parent project

document.updateContent =
  owner OR editor
  AND document.status = draft
  AND document.locked = false
~~~

A **relationship change** can alter effective permissions immediately without changing role or permission code:

| Change type | Example | Effect |
|---|---|---|
| Add/grant | Add viewer@u20 to doc42 | Opens a read path |
| Remove/revoke | Remove viewer@u18 from doc42 | Revokes one permission path |
| Promote/demote | Viewer to editor | Changes permission level |
| Group membership | Add u20 to g7 | Inherits permissions of the whole group |
| Parent change | Move doc42 from p1 to p2 | Switches inherited permission set |
| Ownership transfer | Transfer owner from u17 to u20 | Transfers administrative rights |
| Expiration | Viewer share expires | Access lapses over time |
| Delegation | Limited share delegation | Enables granting access to others |

**A relation is a policy fact**, not an unconditional permit. `viewer` may contribute to read access, yet tenant, account status, classification, and other conditions are still evaluated when an actual request arrives.

## 2. Checking permissions and mutating relations are two distinct actions

Reading a document:

~~~text
CHECK:
  subject = u18
  action = document.readContent
  resource = doc42

PDP uses the current relationship graph to PERMIT/DENY.
~~~

Sharing a document:

~~~text
MUTATE:
  actor = u17
  action = document.shareViewer
  resource = doc42
  operation = add
  relation = viewer
  target = u20

PDP checks whether actor may create the edge; PEP writes only on PERMIT.
~~~

**Dedicated permissions** are required:

~~~text
document.readContent
document.shareViewer
document.grantEditor
document.revokeShare
document.transferOwnership
group.manageMembers
project.manageRelations
~~~

A holder of `document.readContent` **does not inherently hold** `document.shareViewer`. A holder of `document.shareViewer` **cannot automatically add an owner**. Someone allowed to delete a direct share also **cannot automatically edit group membership**.

If an API checks only login status before adding a relation, that is **Broken Function Level Authorization (BFLA)**. If the mutation targets another document outside management authority, it can also be **Broken Object Level Authorization (BOLA/IDOR)**.

## 3. What components make up a relation tuple?

A typical tuple:

~~~text
<objectType>:<objectId>#<relation>@<subjectType>:<subjectId>
~~~

Some systems support set subjects, such as `group:g7#member`, and time-based conditions. Store metadata depending on the model:

| Attribute | Example | Protection |
|---|---|---|
| Object type/ID | document/doc42 | Must resolve the real resource |
| Relation | viewer/editor/owner | Allowlist per action |
| Subject type/ID | user/u20 or group/g7 | Validate exact type and identifier |
| Tenant/scope | t1, p1 | Never accept as self-evident from client |
| Condition | expiresAt, caveat | Trusted data and clear semantics |
| Policy schema version | document-policy-v4 | Check compatibility on policy changes |
| Writer/creator | actor u17 | Auditing, grant governance |
| Relation revision | 12 | Consistency and concurrency |

**Do not trust a client-constructed tuple string as valid merely because it parses.** Schema checks must verify object type, relation, target type, and tenant boundaries. For example, `parent` may accept only projects as subjects; `owner` may accept only users, and changing them must go through dedicated actions.

## 4. Running scenario: two tenants and one document

Suppose:

~~~text
Tenant t1 / Project p1:
  u17: project member, owner of doc42
  u18: project member, direct viewer of doc42
  u19: project manager
  u20: project member, not yet shared

Tenant t2 / Project p1:
  u17: viewer, not a manager
  u30: project manager

Documents:
  doc42: t1/p1, owner=u17, draft, unlocked
  doc43: t1/p1, owner=u20, draft, unlocked
  doc44: t2/p1, owner=u30, draft, unlocked
  doc45: t1/p1, owner=u17, archived, locked

Direct tuple:
  doc42#viewer@u18
~~~

**Illustrative share-management policy:**

- The actor must be authenticated, active, and a member of the resource's real tenant.
- Owners may add or revoke **viewer** on their own documents when not locked/archived.
- Project managers may add or revoke **viewer/editor** on documents in the exact project they manage.
- When newly granted, the target must be an active user in the **same tenant**.
- Creating/deleting `owner` via the share API is forbidden.
- Group, project parent, and cross-tenant share relationships have dedicated actions.
- Without a trusted PERMIT, **do not write**.

| Request | Result | Explanation |
|---|---|---|
| u17 adds viewer@u20 on doc42 | PERMIT | Owner, matching tenant |
| u17 adds editor@u20 on doc42 | DENY | Owner manages only viewer |
| u19 adds editor@u20 on doc42 | PERMIT | Manager at t1/p1 |
| u17 adds viewer@u20 on doc43 | DENY | Not owner/manager of doc43 |
| u18 adds viewer@u20 on doc42 | DENY | Read access does not equal share permission |
| u17 adds owner@u20 on doc42 | DENY | Owner transfer must use a separate action |
| u17 adds viewer@u20 on doc44 | DENY | Resource belongs to t2 |
| u17 adds viewer@u30 on doc42 | DENY | Target does not belong to t1 |
| u19 adds viewer@u20 on doc45 | DENY | Document archived/locked |
| u19 revokes viewer@u18 from doc42 | PERMIT | Manager of exact project has revoke right |

When the target exercises the permission afterward, the PDP must still check action, object, and context. A new relation does not grant access to other documents or other tenants.

## 5. Relationships can grant permissions indirectly

Example:

~~~mermaid
flowchart TD
  U18["user:u18"] -->|"member"| G7["group:g7"]
  G7 -->|"viewer"| P1["project:p1"]
  P1 -->|"parent"| D42["document:doc42"]
  U17["user:u17"] -->|"owner"| D42
  U20["user:u20"] -->|"direct viewer"| D42
~~~

If policy lets members of a project's viewer group read child documents, **a single operation adding `u21` to g7 can grant access to hundreds of documents**.

Therefore, designers must inspect all of:

- Which **direct edge** is created/deleted?
- Which **permission derivation paths** will appear or vanish?
- **Fan-out:** how many resources does the change affect?
- Does inheritance traverse multiple groups/parents?
- Are there cycles or overly deep graphs?
- Does it cross tenants or classifications?

Before large changes, admin tools can display **projected effective-access gains/losses**. This is a useful review step, though it does not replace commit-time policy evaluation.

## 6. Is the actor allowed to change that relationship?

An API must never blindly accept:

~~~http
POST /relations
Content-Type: application/json

{
  "object": "document:doc42",
  "relation": "owner",
  "subject": "user:u18"
}
~~~

without checking actor/action.

General policy:

~~~text
authorizeRelationChange(
  actor,
  operation,        // add or remove
  resource,
  relation,
  target,
  context
)
~~~

Must verify:

1. Actor is validly authenticated and not suspended.
2. Operation and relation **are supported by the registry**.
3. Resource is resolved server-side within the exact tenant/project/parent.
4. Actor has permission to **manage that specific relation** on the resource.
5. Target type/ID and membership qualify.
6. Resource/status/classification permits the modification.
7. Tenant, SoD, approval, and MFA conditions pass if required by policy.
8. No blocking rule applies; PIP/PDP failures do not fail-open.
9. Write to the graph through the PEP and a transaction protecting commit-time state.

**Grant and revoke do not necessarily carry the same permissions.** An owner might grant viewer yet not remove mandatory auditor access; a project manager might revoke editor yet not transfer ownership. Each relation type must be modeled explicitly.

## 7. Self-grant and indirect privilege escalation paths

A user with viewer might try:

~~~text
u18 -> add(doc42#owner@u18)
~~~

Or:

~~~text
u18 -> add(group:g7#member@u18)
g7 has viewer on project p1
=> u18 can read every document in p1
~~~

Protecting the document share API while leaving the group management API unprotected allows users to escalate **through another relationship**.

Defenses:

- Every mutation on **authorization-relevant relationships** requires its own action/policy.
- Never use read access to grant grant-management rights.
- Restrict relation types; disallow arbitrary `owner` or `admin` selection.
- Resolve target tenant/group and project independently.
- Bound delegations by action, duration, scope, and grantable permission level.
- Enforce SoD/approvals when granting strong roles or changing policies.
- Audit self-grants or mutations arising from multi-hop indirect paths.

**Foundational rule:** A person may delegate **only within the scope allowed by policy**, not everything they currently hold.

## 8. Tenant, project, and object boundaries

A mutation might declare:

~~~text
tenantId=t1
documentId=doc42
targetUserId=u30
relation=viewer
~~~

Yet the server must determine independently:

~~~text
doc42.tenantId = t1
u30.membership(t1) = none
=> DENY per intra-tenant sharing policy
~~~

Similarly, `projectId=p1` may collide between t1 and t2; never look up project ID alone while forgetting tenant. Actor `manager@t1/p1` does not become manager in `t2/p1`.

For **cross-tenant collaboration**, provide an explicit feature such as `document.inviteExternalViewer` with invitee identity verification, expiration, scope, approval, and revocation. Never "temporarily skip tenant checks" in the generic share API.

### Parent-child relationships

Documents can inherit permissions from projects/folders. Changing `document#parent` from `p1` to `p2` is **a permission change**, not just metadata editing. The server must verify **permission to leave source**, **permission to enter destination**, tenant, classification, current resource state, inherited rights, and whether the move is atomic.

## 9. Cycles and limits in the relationship graph

Groups can nest:

~~~text
group:g1#member@group:g2
group:g2#member@group:g3
group:g3#member@group:g1
~~~

A cyclic configuration can send a custom resolver into infinite recursion. Some engines have dedicated semantics and algorithms for handling graphs; applications **must never assume invalid configurations will always be handled safely**.

When receiving a relationship mutation:

- Validate subject/object/relation types against the schema.
- Check for cycles on **relationships required to be a DAG or tree**.
- Limit depth, fan-out, and total edge counts where appropriate.
- Reject relationships to deleted resources or other tenants.
- Use visited sets and cost bounds in custom graph traversals.
- Ensure closures/caches update with versions when the graph changes.
- Test self-containing groups, duplicate paths, and indirect cycles.

Cycle detection protects correctness and availability, yet **does not replace authorization**.

## 10. PEP – PDP – PIP – PAP for relationship-change operations

~~~mermaid
flowchart TD
  A[Client requests add or revoke] --> B[Authentication identifies actor]
  B --> C[PEP determines action, relation, target]
  C --> D[PIP loads resource, tenant, membership, owner]
  E[PAP supplies schema and policy version] --> F[PDP evaluates mutation]
  D --> F
  F --> G{Final PERMIT?}
  G -- No --> H[Do not write graph]
  G -- Yes --> I[Transaction updates relation and revision]
  I --> J[Outbox and cache invalidation]
  H --> K[Audit decision and outcome]
  J --> K
~~~

| Role | Responsibility |
|---|---|
| PEP | Enforces across REST, GraphQL, gRPC, workers, admin APIs |
| PDP | Decides who may modify which edge on which object |
| PIP | Loads current relations, owner, roles, groups, projects, tenant |
| PAP | Manages schemas, policy versions, change reviews |
| Relation store | Persists edges and revisions with transaction/integrity |
| Audit/outbox | Records actor, change, validity, outcome |
| Graph evaluator/cache | Reads exact version and handles invalidation |

Roles may coexist within one backend. What matters is **no tuple write path bypasses the PEP/PDP**.

## 11. TypeScript: fact model for mutations

The code below applies the section 4 policy and **supports only direct shares to same-tenant users**. Group, parent, and owner-transfer relationships are separate operations.

~~~ts
type Relation = "viewer" | "editor";
type Operation = "add" | "remove";
type ProjectRole = "member" | "manager";

type Subject = { id: string; suspended: boolean };

type Membership = {
  userId: string;
  tenantId: string;
  active: boolean;
};

type ProjectMembership = {
  userId: string;
  tenantId: string;
  projectId: string;
  role: ProjectRole;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  projectId: string;
  ownerId: string;
  status: "draft" | "published" | "archived";
  locked: boolean;
  aclRevision: number;
};

type ShareChange = {
  operation: Operation;
  relation: Relation;
  targetUserId: string;
};

type EvaluationContext = {
  requestedTenantId: string;
  actorTenant: Membership | null;
  actorProject: ProjectMembership | null;
  targetTenant: Membership | null;
};

type Decision = {
  effect: "PERMIT" | "DENY";
  reasonCode: string;
  policyVersion: string;
};

const POLICY_VERSION = "document-share-v3";

function decision(
  effect: Decision["effect"],
  reasonCode: string
): Decision {
  return { effect, reasonCode, policyVersion: POLICY_VERSION };
}

const permit = (code: string) => decision("PERMIT", code);
const deny = (code: string) => decision("DENY", code);
~~~

**Trust boundary:** `Subject` must come from authentication; `Document` and memberships must come from authoritative server/PIP sources. `ShareChange` is a client **request**, not a granted right. Runtime still requires parsing and validating enums/IDs; TypeScript types alone cannot stop arbitrary JSON.

## 12. TypeScript: evaluating add/revoke share

~~~ts
function decideShareChange(
  actor: Subject,
  document: Document,
  change: ShareChange,
  ctx: EvaluationContext
): Decision {
  if (actor.suspended) return deny("ACCOUNT_SUSPENDED");

  const actorTenant = ctx.actorTenant;
  if (
    !actorTenant?.active ||
    actorTenant.userId !== actor.id ||
    actorTenant.tenantId !== document.tenantId ||
    document.tenantId !== ctx.requestedTenantId
  ) return deny("ACTOR_TENANT_MISMATCH");

  if (change.operation !== "add" && change.operation !== "remove") {
    return deny("UNKNOWN_OPERATION");
  }
  if (change.relation !== "viewer" && change.relation !== "editor") {
    return deny("RELATION_NOT_MANAGEABLE");
  }

  if (document.locked || document.status === "archived") {
    return deny("DOCUMENT_NOT_SHAREABLE");
  }

  const project = ctx.actorProject;
  const isManager =
    project?.active === true &&
    project.userId === actor.id &&
    project.tenantId === document.tenantId &&
    project.projectId === document.projectId &&
    project.role === "manager";

  const isOwner = document.ownerId === actor.id;
  if (!isOwner && !isManager) {
    return deny("SHARE_MANAGEMENT_NOT_GRANTED");
  }

  // Owner manages only viewer; editor requires manager.
  if (change.relation === "editor" && !isManager) {
    return deny("EDITOR_REQUIRES_MANAGER");
  }

  // Add requires target to be an active member in the same tenant.
  if (change.operation === "add") {
    const target = ctx.targetTenant;
    if (
      !target?.active ||
      target.userId !== change.targetUserId ||
      target.tenantId !== document.tenantId
    ) return deny("TARGET_NOT_ELIGIBLE");
  }

  // Revoke does not require target to remain active: old grants still need cleanup.
  return permit(change.operation === "add"
    ? "SHARE_ADD_ALLOWED" : "SHARE_REMOVE_ALLOWED");
}
~~~

Explanation:

1. Actor and resource must belong to the requested tenant.
2. Owner and project manager have distinct levels of authority.
3. Disallow `owner` or `parent` relations via this API.
4. Disallow mutations on locked/archived documents per illustrative policy.
5. Target on new grants must be active in the same tenant.
6. Revoke can still delete old grants after the target leaves the tenant.
7. Invalid inputs and unknown relations always DENY.

**Limitations:** This is an educational PDP function; it does not handle concurrent changes to owner/membership, nor group shares or auditing. The repository/transaction must guard commit-time conditions.

### Unit tests

~~~ts
const owner: Subject = { id: "u17", suspended: false };
const doc: Document = {
  id: "doc42", tenantId: "t1", projectId: "p1",
  ownerId: "u17", status: "draft", locked: false,
  aclRevision: 7
};
const ctx: EvaluationContext = {
  requestedTenantId: "t1",
  actorTenant: {
    userId: "u17", tenantId: "t1", active: true
  },
  actorProject: {
    userId: "u17", tenantId: "t1", projectId: "p1",
    role: "member", active: true
  },
  targetTenant: {
    userId: "u20", tenantId: "t1", active: true
  }
};

expect(decideShareChange(
  owner, doc,
  { operation: "add", relation: "viewer", targetUserId: "u20" },
  ctx
).effect).toBe("PERMIT");

expect(decideShareChange(
  owner, doc,
  { operation: "add", relation: "editor", targetUserId: "u20" },
  ctx
).effect).toBe("DENY");

expect(decideShareChange(
  owner, { ...doc, tenantId: "t2" },
  { operation: "add", relation: "viewer", targetUserId: "u20" },
  ctx
).effect).toBe("DENY");
~~~

These are policy unit tests and do not prove the API or relation store enforces everything accurately.

## 13. Mutation endpoints: use explicit commands, never free-form tuples

Example:

~~~http
POST /tenants/t1/documents/doc42/shares
Content-Type: application/json

{"relation":"viewer","targetUserId":"u20"}
~~~

Revoke can use:

~~~http
DELETE /tenants/t1/documents/doc42/shares/u20/viewer
~~~

The server determines actor and action itself. Never accept client-claimed `actorId`, `isManager`, or `ownerId` as proof.

~~~ts
async function addShare(request: Request) {
  const actor = request.authenticatedUser;
  if (!actor) return http(401);

  const tenantId = parseTenantId(request.params.tenantId);
  const documentId = parseDocumentId(request.params.documentId);
  const parsed = parseSharePayload(request.body);
  if (!tenantId || !documentId || !parsed.ok) return http(400);

  const policyInputs = await loadTrustedShareContext({
    actorId: actor.id,
    tenantId,
    documentId,
    targetUserId: parsed.value.targetUserId
  });

  if (!policyInputs.document) return http(404);

  const result = decideShareChange(
    actor,
    policyInputs.document,
    {
      operation: "add",
      relation: parsed.value.relation,
      targetUserId: parsed.value.targetUserId
    },
    policyInputs.context
  );

  if (result.effect !== "PERMIT") return http(403);

  // Recheck permissions/revision and write atomically in repository.
  const outcome = await relationStore.addIfAuthorized({
    actorId: actor.id,
    tenantId,
    documentId,
    relation: parsed.value.relation,
    targetUserId: parsed.value.targetUserId,
    expectedRevision: policyInputs.document.aclRevision
  });

  return outcome.applied ? http(204) : http(409);
}
~~~

This is **architectural pseudocode**: `http`, `parse...`, repository, and PIP adapters depend on the framework. A PEP receiving a PERMIT decision **cannot** guarantee the subsequent mutation remains valid if underlying facts changed.

## 14. SQL: storing direct shares and protecting integrity

An illustrative schema:

~~~sql
CREATE TABLE document_shares (
  tenant_id       text NOT NULL,
  document_id     text NOT NULL,
  target_user_id  text NOT NULL,
  relation        text NOT NULL
      CHECK (relation IN ('viewer', 'editor')),
  created_by      text NOT NULL,
  created_at      timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
  expires_at      timestamptz NULL,
  PRIMARY KEY (
    tenant_id, document_id, target_user_id, relation
  )
);

CREATE TABLE document_acl_state (
  tenant_id       text NOT NULL,
  document_id     text NOT NULL,
  revision        bigint NOT NULL DEFAULT 0,
  PRIMARY KEY (tenant_id, document_id)
);
~~~

Production requires **foreign keys/composite tenant constraints**, indexing, DB permissions, history/audit, target-deletion policies, and expiration checks. This table stores direct shares; omit `owner` to prevent altering ownership via regular APIs.

### Guarded INSERT for viewer

~~~sql
-- $1 documentId, $2 tenantId
-- $3 targetUserId, $4 authenticated actorId
INSERT INTO document_shares (
  tenant_id, document_id, target_user_id, relation, created_by
)
SELECT d.tenant_id, d.id, target.user_id, 'viewer', $4
FROM documents AS d
JOIN tenant_memberships AS actor
  ON actor.user_id = $4
 AND actor.tenant_id = d.tenant_id
 AND actor.active = TRUE
JOIN users AS au
  ON au.id = $4
 AND au.suspended = FALSE
JOIN tenant_memberships AS target
  ON target.user_id = $3
 AND target.tenant_id = d.tenant_id
 AND target.active = TRUE
WHERE d.id = $1
  AND d.tenant_id = $2
  AND d.locked = FALSE
  AND d.status <> 'archived'
  AND (
    d.owner_id = $4
    OR EXISTS (
      SELECT 1
      FROM project_memberships AS pm
      WHERE pm.user_id = $4
        AND pm.tenant_id = d.tenant_id
        AND pm.project_id = d.project_id
        AND pm.role = 'manager'
        AND pm.active = TRUE
    )
  )
ON CONFLICT DO NOTHING
RETURNING tenant_id, document_id, target_user_id, relation;
~~~

**Never** replace the `'viewer'` literal with an arbitrary relation string to create a single API for all privilege levels. Granting `editor` requires a manager-only guard. `ON CONFLICT DO NOTHING` prevents duplicate rows without replacing authorization or retry rules.

### Guarded DELETE

~~~sql
-- $1 documentId, $2 tenantId, $3 targetUserId
-- $4 authenticated actorId, $5 allowlisted relation
DELETE FROM document_shares AS s
USING documents AS d,
      tenant_memberships AS m,
      users AS u
WHERE s.document_id = $1
  AND s.tenant_id = $2
  AND s.target_user_id = $3
  AND s.relation = $5
  AND d.id = s.document_id
  AND d.tenant_id = s.tenant_id
  AND d.locked = FALSE
  AND d.status <> 'archived'
  AND m.user_id = $4
  AND m.tenant_id = d.tenant_id
  AND m.active = TRUE
  AND u.id = $4
  AND u.suspended = FALSE
  AND (
    (d.owner_id = $4 AND s.relation = 'viewer')
    OR EXISTS (
      SELECT 1
      FROM project_memberships AS pm
      WHERE pm.user_id = $4
        AND pm.tenant_id = d.tenant_id
        AND pm.project_id = d.project_id
        AND pm.role = 'manager'
        AND pm.active = TRUE
    )
  )
RETURNING s.document_id, s.target_user_id, s.relation;
~~~

This query illustrates **revoking direct viewer/editor**, disallowing removal of `owner`. `$5` must pass runtime validation for `viewer|editor`. When the target has left the tenant, revoke can still clean up direct shares; do not require the target to remain active.

**Appropriate transactions or locking are required** if concurrent revocations/owner transfers must take effect atomically; a single conditional query under an inadequate isolation level may not suffice against races across tables.

## 15. Revoking one tuple does not necessarily remove effective permission

Suppose:

~~~text
doc42#viewer@user:u18
group:g7#member@user:u18
project:p1#viewer@group:g7#member
doc42#parent@project:p1
~~~

Deleting the direct relation `doc42#viewer@u18` does not remove the viewer path through group `g7` and parent project `p1`.

Distinguish:

- **Revoking a direct grant**: removing one tuple.
- **Revoking all access**: requires evaluating *all* grant paths and holding authority to change the relevant relationships.

Never let an actor with direct-share-revoke rights automatically delete someone else's group membership or project role to achieve "no access remaining"; those are separate administrative actions.

An explain tool may return grant paths:

~~~text
u18 has read on doc42 via:
  A. doc42 direct viewer from u17
  B. member of group g7 -> project p1 viewer -> doc42
~~~

After revoking A, B remains. Explain tools also need authorization so they do not disclose sensitive tenant/group structures.

## 16. Transferring ownership: do not use generic share mutations

Transferring owner from u17 to u20 is a special operation:

~~~text
document.transferOwnership(
  actor=u17,
  resource=doc42,
  target=u20
)
~~~

Using two separate steps `remove owner u17` then `add owner u20` risks an interval with **no owner**. Reversing the order can temporarily create **two owners** in a single-owner system.

A valid transfer command requires:

1. Ownership-transfer permission, eligible actor and target.
2. Tenant/project, document state, classification, and SoD checks.
3. MFA/acceptance/approval if required by policy.
4. **Atomic** replacement of owner and related relationships.
5. Preserving the **last-owner invariant** if design requires exactly one owner.
6. Updating revisions, audits, and caches.
7. Disallowing regular PATCH calls from modifying `ownerId`.

If the system allows multiple co-owners, define the corresponding invariants rather than mechanically forcing a "single-owner" rule on every product.

## 17. TOCTOU and transactions when relationships change

Example:

~~~text
T0: u17 is owner of doc42, PDP -> PERMIT share.
T1: admin transfers owner to u20.
T2: u17 sends INSERT based on the stale decision.
T3: u18 gains new access even though u17 lost authority.
~~~

This is **time-of-check to time-of-use (TOCTOU)**. A safe transaction should consider:

- Locking/re-reading document, memberships, and current relations under appropriate isolation.
- Using revisions/`expectedRevision` to detect concurrent modifications.
- Re-checking actor, tenant, owner, and status conditions before commit.
- Writing relation + revision + audit/outbox inside a consistent transaction.
- Returning conflict when state changed, never falsely reporting a successful mutation.
- In distributed systems, defining consistency between the authorization service and resource store.

A pre-computed PERMIT **is not a permanent mutation token**. Client retries must undergo the same policy and concurrency rules.

### Idempotency

Unique constraints prevent duplicate adds. Revoking a non-existent tuple can be an idempotent no-op per API contract, yet distinguish `APPLIED` from `ALREADY_ABSENT`. Idempotency never makes an unauthorized request valid.

## 18. Consistency after grant and revoke

In systems with multiple replicas/caches:

~~~text
T0: u17 revokes viewer@u18 on doc42; transaction commits.
T1: u18 calls GET doc42.
T2: PDP reads an old snapshot -> PERMIT violates guarantees.
~~~

Consistency levels must be specified according to security requirements:

| Measure | Benefit | Limitation |
|---|---|---|
| Revision-aware check | Evaluates at an appropriate minimum version | Engine must genuinely support it |
| Stronger consistency read | Reduces reading stale graphs | May increase latency |
| Cache invalidation | Removes stale decisions | Not always propagated instantaneously |
| Short TTL | Bounds staleness window | Does not guarantee immediate revocation |
| Session/role revalidation | Reflects new memberships | Insufficient for all relationship paths |
| Transaction/locking | Protects concurrency at write time | Does not eliminate replica lag by itself |

Some Zanzibar-style policy engines provide a **consistency token/revision**; naming and guarantees vary by product. This token **is not a permission** and is meaningful only when write and check paths actually honor its semantics.

For requirements like "revocation takes effect immediately on new accesses", choose checks meeting that goal rather than picking an arbitrary cache TTL and assuming safety.

### Grant lag differs from revoke lag

A newly created grant not yet visible on a replica can cause a temporary **DENY**. A stale un-updated revoke can cause an unintended **PERMIT**, which is a larger security risk. Policies should clearly specify fail-closed rules and revision-waiting behavior.

## 19. Permission caching when the graph changes

A flawed cache:

~~~text
permissionCache[userId + ":document.readContent"] = PERMIT
~~~

fails to separate object and tenant. An ALLOW on doc42 could be reused for doc43.

Decision caches must account for:

~~~text
subject
action
resourceType/resourceId
tenantId
policyVersion
relevant relationship revision
relevant context and expiry
~~~

Yet proper cache keys alone do not solve **indirect invalidation**:

- Adding a user to a group can affect every resource granted to that group.
- Parent moves alter the inherited permission set.
- Owner transfers alter grant/revoke authority.
- Expiring relations invalidate prior ALLOWs.
- Policy changes alter the meaning of viewer/editor even when tuples stay unchanged.

For sensitive actions, bypass cached final decisions or force stronger-consistency snapshot reads.

## 20. Expiring shares, invitations, and share links

### Expiring direct shares

~~~text
document:doc42#viewer@user:u18
expiresAt = 2026-12-01T00:00:00Z
~~~

The PDP must enforce expiration using an authoritative clock. **Delayed cleanup jobs must never justify continuing to PERMIT** past expiry.

### Invitations

A `pending` invitation does not necessarily create a grant. Once the target accepts and identity/scope are verified, the server creates the relation. Invitations require expirations, revocability, and binding to the exact target person/tenant.

### Share links

A signed share link can act as a **bearer capability**. Anyone holding the link can access under its conditions; therefore require a dedicated link-creation permission, object binding, TTL, classification rules, revocation methods, and token-exposure controls. Never equate public links with direct user shares.

### Delegation

If users are delegated sharing rights for a period, policy must restrict them to granting relations/scopes no broader than their delegation. Never allow someone to **re-delegate unboundedly** unless explicitly permitted.

## 21. Bulk mutations, workers, and service accounts

Example bulk API:

~~~json
{
  "documentIds": ["doc42","doc43","doc44"],
  "targets": ["u18","u20"],
  "relation": "viewer"
}
~~~

You cannot check the first document and grant shares for the whole batch. Each **(resource, relation, target)** tuple must be evaluated or filtered by an equivalent predicate. Two contracts:

- **All-or-nothing:** if one tuple is invalid, commit none of the batch.
- **Per-item:** process valid items and report results without disclosing out-of-scope documents.

A worker holding a service account privileged to write relations must not use that privilege to process messages submitted by low-privilege users blindly. Authenticate service identity, original actor, permitted operation, tenant, resource, target, validity window, and re-check timing.

This is a **confused deputy** risk: a privileged service is tricked into granting unauthorized permissions for someone else.

## 22. Auditing decisions and mutation outcomes

A typical event:

~~~json
{
  "eventType": "authorization.relationship_change",
  "timestamp": "2026-11-28T10:00:00Z",
  "requestId": "req-share-91",
  "actorId": "u17",
  "tenantId": "t1",
  "action": "document.shareViewer",
  "resourceType": "document",
  "resourceId": "doc42",
  "operation": "add",
  "relation": "viewer",
  "targetType": "user",
  "targetId": "u20",
  "decision": "PERMIT",
  "reasonCode": "OWNER_CAN_SHARE_VIEWER",
  "policyVersion": "document-share-v3",
  "previousAclRevision": 7,
  "newAclRevision": 8,
  "enforcementResult": "APPLIED"
}
~~~

If the PDP returns PERMIT yet the DB transaction conflicts or the tuple already exists, the outcome must reflect `CONFLICT`/`ALREADY_PRESENT`, never a false `APPLIED`.

Audits should answer:

- Who requested changing which relationship on which object/tenant?
- Why did the actor hold relationship-management authority (owner, manager, or delegation)?
- Which tuple actually changed?
- Which policy version, graph revision, and consistency context were used?
- After revocation, which grant paths remain?
- Are there signs of self-grants, anomalous owner/editor grants, or mass changes?
- Have caches/replicas met consistency requirements?

Never log tokens, cookies, secret links, or document contents. User–group relationships can also be sensitive data requiring appropriate audit access control and retention.

## 23. Common mistakes

| Mistake | Impact | Defense |
|---|---|---|
| Arbitrary tuple-writing API | Self-grant of owner/editor | Action/relation allowlists and PDP |
| Using read permission to grant share | Viewer grants permissions | Separate share permission |
| Trusting `actorId` from body | Spoofs owner/manager | Authentication |
| Trusting tenant from URL | Cross-tenant grant | Resolve object and target |
| Skipping target eligibility checks | Shares with invalid user/group | Membership/scope |
| Owner relation in viewer API | Privilege escalation | Dedicated ownership transfer |
| Unprotected group membership | Bypass via inherited permissions | `group.manageMembers` |
| Treating parent move as plain metadata | Alters inherited permission set | Dedicated move/parent permission |
| Unhandled cycles | Resolver failure/DoS | Graph schemas and cycle limits |
| Assuming revoking one tuple removes all access | Access remains via other paths | Effective-access explanation |
| Cache reads stale snapshots | Revoked access still PERMITs | Consistency/invalidation |
| No commit-time recheck | TOCTOU | Transactions and revisions |
| Retries create duplicate side effects | Inconsistent audits/permissions | Uniqueness/idempotency |
| Expiration depends on cleanup jobs | Grants outlive expiry | PDP checks `expiresAt` |
| Pending invite treated as grant | Unverified subject gets access | Acceptance workflow |
| Bulk checks only one resource | Out-of-scope grants | Per-tuple checks |
| Worker trusts queue message | Confused deputy | Verify authority/delegation |
| Audit records only PERMIT | Actual mutation outcome unknown | Separate decision and outcome |

## 24. Test matrix

| Scenario | Expected outcome |
|---|---|
| t1 owner adds viewer@u20 on doc42 | PERMIT, tuple written |
| t1 owner adds editor@u20 | DENY |
| t1/p1 manager adds editor@u20 | PERMIT if scope valid |
| Viewer u18 tries adding viewer@u20 | DENY |
| u17 grants on unowned doc43 | DENY |
| Actor spoofs u19 in body | No privilege escalation |
| Owner relation via share API | Reject/DENY |
| t2 object on t1 route | DENY |
| Target not a member of t1 | DENY |
| Locked/archived document | DENY per policy |
| Add duplicate tuple | No duplicate write; clear outcome |
| Revoke non-existent tuple | Idempotent/no-op per contract |
| Revoke direct viewer while group path remains | User may still read |
| Group membership creates indirect permission | Only via valid group policy |
| Parent moved to another project | Check source/dest and inherited rights |
| Invalid graph cycle | Reject |
| Ownership transfer fails mid-way | Preserves last-owner invariant |
| Owner changes before add commit | Does not write under stale authority |
| Actor membership revoked | No mutation |
| Target leaves tenant before add | Do not add |
| Target leaves tenant before revoke | Can clean up per policy |
| Revoke followed by PDP reading stale replica | Satisfies consistency requirements |
| Expired share | No PERMIT despite pending cleanup |
| Bulk includes t2 object | No out-of-scope mutation |
| Worker runs after permissions change | Re-evaluates per contract |
| PIP/PDP error | No PERMIT |
| Audit PERMIT yet transaction conflicts | Outcome CONFLICT, no false APPLIED |
| GraphQL/admin API mutates tuple | Same PEP policy |

### TypeScript unit tests

~~~ts
const subject: Subject = { id: "u17", suspended: false };
const doc: Document = {
  id: "doc42", tenantId: "t1", projectId: "p1",
  ownerId: "u17", status: "draft",
  locked: false, aclRevision: 7
};
const ctx: EvaluationContext = {
  requestedTenantId: "t1",
  actorTenant: {
    userId: "u17", tenantId: "t1", active: true
  },
  actorProject: null,
  targetTenant: {
    userId: "u20", tenantId: "t1", active: true
  }
};

expect(decideShareChange(
  subject, doc,
  { operation: "add", relation: "viewer", targetUserId: "u20" },
  ctx
).effect).toBe("PERMIT");

expect(decideShareChange(
  subject, doc,
  { operation: "add", relation: "editor", targetUserId: "u20" },
  ctx
).effect).toBe("DENY");

expect(decideShareChange(
  subject, { ...doc, locked: true },
  { operation: "add", relation: "viewer", targetUserId: "u20" },
  ctx
).effect).toBe("DENY");
~~~

Unit tests are not enough; integration tests must verify the **relation store, revisions, audits, caches, and actual post-mutation CHECK results**, especially after revocation.

## 25. Practical exercise

Data:

~~~text
Tenant t1 / Project p1:
  u17: owner doc42
  u18: viewer doc42; member g7
  u19: project manager
  u20: project member
  group g7: viewer project p1

Tenant t2:
  u30: no membership in t1

Documents:
  doc42: t1/p1, draft, unlocked
  doc43: t1/p1, owner=u20
  doc44: t2/p1, owner=u30
~~~

**Answer:**

1. Can u17 grant viewer@u20 on doc42?
2. Can u17 grant editor@u20 on doc42?
3. Can u19 grant editor@u20 on doc42?
4. u18 can already read doc42; can u18 share it with u20?
5. Does u17 have grant rights on doc43 or doc44?
6. Why is target u30 ineligible for direct share on doc42 under the policy?
7. Client sends `relation=owner` to the share endpoint; what must happen?
8. When revoking direct viewer@u18, is u18 guaranteed to lose read access?
9. Adding u21 to g7 can affect how many documents?
10. Why can moving the parent of doc42 be a sensitive operation?
11. Why does ownership transfer require a dedicated transaction?
12. If owner changes before commit, how does the system handle it?
13. What risk does a stale cache after revocation pose?
14. Grant expired yet cleanup has not run: does access remain?
15. Can idempotency replace authorization?
16. A batch contains doc42 and cross-tenant doc44; how should it be checked?
17. A worker has permission to write tuples yet receives messages from low-privilege users; what is the risk?
18. When PDP returns PERMIT yet the DB conflicts, what must the audit record?

**Suggested answers:**

1. **Yes**, if account, resource, and target remain valid.
2. **No**, owner manages only viewer under the example policy.
3. **Yes**, if manager role matches scope and no blocking rule applies.
4. **No**, read permission does not grant share permission.
5. **No**, one is unowned and the other belongs to a different tenant.
6. Lacks membership in t1; policy permits intra-tenant direct shares only.
7. **Reject/DENY**; changing owner requires a dedicated action.
8. **Not necessarily**, because the `group g7 → project p1` path remains.
9. Potentially every child document of p1 under inheritance rules.
10. Because it alters the set of users inheriting permissions from the parent project.
11. To avoid states with zero owners or multiple owners violating invariants.
12. Re-check, lock/verify revision, and reject stale transactions.
13. Revoked permissions could continue yielding PERMIT outside SLA.
14. **No**, the PDP must check `expiresAt`.
15. **No**, idempotency only prevents duplicate side effects.
16. Check every object/target, or reject the entire batch.
17. **Confused deputy**: the service could grant unauthorized access if it skips verifying actor/delegation.
18. Decision PERMIT, outcome CONFLICT/NOT_APPLIED, never a false APPLIED.

## 26. Relationship change checklist

- [ ] Distinguish permission CHECK from relation MUTATE; separate add/revoke/transfer/move permissions.
- [ ] Derive actor from authentication; owner/tenant/project/target membership from trusted server sources.
- [ ] Accept relation/action/target types strictly per registry/schema.
- [ ] Prevent self-grants, role escalation via groups, delegated grants, and parent changes.
- [ ] Check object tenant and target tenant independently; cross-tenant only via dedicated policy.
- [ ] Ownership transfer uses dedicated command/transaction and preserves invariants.
- [ ] Group/parent relationships check cycles, depth, and fan-out.
- [ ] Expiring shares are evaluated by PDP without relying on cleanup jobs.
- [ ] PEP/PDP cover REST, GraphQL, workers, admin APIs, and batch endpoints.
- [ ] Transactions re-check owner/role/status/revision before writing.
- [ ] Relations, revisions, and audit/outbox remain consistent per contract.
- [ ] Caches/replicas/consistency meet revocation objectives.
- [ ] After revocation, analyze all grant paths; never assume access vanished from deleting one tuple.
- [ ] Clear idempotency and conflict outcomes without duplicate tuples/events.
- [ ] Audit actor, target, relation, scope, `policyVersion`, decision, and outcome.
- [ ] Test self-grant, cross-tenant, granting owner, group fan-out, cycles, stale cache, concurrency, and secondary APIs.
- [ ] Changes to relation schemas/permission inheritance require impact review and regression testing.

**Key takeaway:** **Changing relationships modifies the foundational data of authorization policies.** Safe ReBAC must verify **who may create, delete, transfer, or delegate which edge, on which resource and tenant**, enforce server-side with **deny by default**, maintain consistency after grant/revoke, and audit effective permission paths.
