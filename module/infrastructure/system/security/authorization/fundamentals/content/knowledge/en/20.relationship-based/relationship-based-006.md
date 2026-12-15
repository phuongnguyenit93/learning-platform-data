# Resource collaborator: authorization based on collaboration relationships with resources

In a document management app, Lan creates document `DOC-42` in tenant `T1` and invites Bình to co-edit. Bình does not necessarily need the `editor` role for **every document in the tenant**; Bình only needs editing rights on `DOC-42` once the collaboration relationship has been accepted and is active. Conversely, An, who was invited as a viewer but has not yet accepted the invitation, should not automatically gain access to the private document.

A **resource collaborator** is a subject with an **authenticated and currently valid collaboration relationship with a specific resource**, for example `Bình --editor--> DOC-42`. Instead of asking only "Does Bình have the tenant-wide editor role?", the system asks **"What relationship does Bình have with DOC-42, which actions does that relationship grant, and is it still valid?"**. This is an implementation pattern of **Relationship-Based Access Control (ReBAC)**, typically combined with RBAC and ABAC.

This lesson belongs to the **Relationship-based** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It applies the **subject – action – resource – context** model, separates authentication from authorization decisions, and emphasizes object-level permissions, tenant isolation, server-side enforcement, policies, auditing, and testing access control vulnerabilities.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain **owner**, **collaborator**, **relation**, and **permission/action**, and distinguish them from tenant-wide roles.
2. Model direct relationships and inherited relationships (via project, folder, group), specifying clearly when inheritance is permitted.
3. Build rules for reading, commenting, editing, and sharing resources with membership, state, sensitivity, and expiration conditions.
4. Design the collaborator lifecycle: invite, accept, upgrade/downgrade permissions, revoke, expire, leave tenant, and delete resource.
5. Practice SQL, TypeScript/PDP, and PEP APIs, understand risks of stale caches, TOCTOU, and BOLA/IDOR, and test object-level permissions.

## 2. What is a resource collaborator in practice?

An application typically has three distinct types of relationships:

| Relationship | Example | Meaning |
| --- | --- | --- |
| **Owner** | `Lan owner DOC-42` | Ownership or primary responsibility established by business logic |
| **Collaborator** | `Bình editor DOC-42` | Someone collaborating on a resource with specific actions |
| **Tenant/project membership** | `Bình member T1`, `Bình member project A` | User belongs to a group/scope; does not inherently grant access to all private resources |

In the illustrative model, a collaborator relationship may carry a role label **bound to the resource**:

```text
(subject: user/Bình, relation: editor, object: document/DOC-42)
(subject: user/An,   relation: viewer, object: document/DOC-42)
```

`editor` here is a **relationship on DOC-42**, distinct from tenant-level `editor` in RBAC. One person can be `viewer` on `DOC-42`, `editor` on `DOC-43`, and have no relationship with `DOC-44`, even though all three documents belong to `T1`.

### 2.1. Collaborator does not equal owner

The owner may be permitted to manage collaborators, whereas an editor can only edit content. Never infer that an editor automatically gets `document:share`, `document:delete`, `document:transfer-owner`, or `member:assign-role`.

Even the owner cannot bypass mandatory rules: valid tenant, active account, document classification, legal hold, or policies preventing operations when a document is locked. **An ownership relationship is one basis for authorization, not a license to bypass every policy.**

### 2.2. How does collaborator differ from RBAC and ABAC?

| Model | Primary question | Example |
| --- | --- | --- |
| **RBAC** | Which permissions does the user hold via roles, in which scope? | Does Bình have role `tenant_editor` in `T1`? |
| **ABAC** | Do subject/action/resource/context attributes satisfy the rule? | `status=draft`, unlocked document, fresh MFA? |
| **ReBAC** | Is there a valid relationship connecting the user to the object? | Does Bình have a direct `editor` relationship to `DOC-42`? |

These models can **combine** rather than exclude each other. An example policy: only `T1` members may collaborate; Bình must have an `editor` relationship on `DOC-42`; the document must be `draft`; and Bình's account must not be disabled. Another tenant admin role may be allowed to approve invitations yet **does not inherently have permission to read private document contents**.

## 3. Representing relationships as an authorization graph

ReBAC models commonly treat subjects and resources as **nodes** and relationships as **edges**. For a private document:

```mermaid
flowchart LR
    A[Lan] -->|owner| D[DOC-42 in T1]
    B[Bình] -->|editor: active| D
    C[An] -.->|viewer: invited, not active| D
    B -->|member| T[Tenant T1]
    A -->|member| T
    D -->|belongs_to| T
    T2[Tenant T2] -.->|out of scope| D
```

The graph illustrates that **the collaborator edge must be active** to be considered. A pending invitation is not the same as an active `viewer: active` edge. Furthermore, valid membership in the matching tenant remains a prerequisite in the example policy; having an editor edge to DOC-42 **does not automatically permit crossing tenants**.

### 3.1. Direct relationships

**Direct relationship** binds a specific principal to an object:

```text
document:DOC-42#owner     @ user:lan
document:DOC-42#editor    @ user:binh
document:DOC-42#viewer    @ user:an      (invited, not active)
```

The `object#relation @ subject` syntax is only an illustrative notation. Relationships need additional metadata such as tenant, status, expiration, grantor, and version. A table of "who was invited" **must not be equated** with a table of "who currently has permission".

### 3.2. Indirect relationships and inheritance

An application might decide: members of the editorial group for project `P1` can edit documents belonging to `P1`, for instance:

```text
user/Bình -> member_of -> group/G-Editors
group/G-Editors -> editor_of -> project/P1
document/DOC-42 -> belongs_to -> project/P1
```

Logically, an allowed relationship path can lead to `document:update` permission. However, **never automatically infer inheritance merely because a graph path exists**. The policy must explicitly specify which edges carry authorization semantics, how many hops are permitted, tenant conditions, and exceptions for private documents. For example, `member_of_project` might grant read access to project-public documents yet **not grant access to every private document**.

**Caution:** when a document is moved to another project, inherited permissions may change. Modifying `projectId`, `folderId`, `ownerId`, or group relationships is a separate sensitive operation, not a field freely editable via `document:update`.

### 3.3. A graph path is not the sole proof

A graph engine may establish that `user:binh` is a member of a shared group, yet the PEP must still verify:

- The user is authenticated and the account is active.
- The object's and subject's tenants are verified, or a separately approved guest/cross-tenant workflow applies.
- The relation is active, unexpired, unrevoked, and the policy version is still valid.
- The action is granted by the relation (`read`, `comment`, `update`, `share`, etc.), not guessed from an arbitrary label.
- The object still exists, is not locked/deleted, and ABAC/classification rules still pass.

## 4. From relation to permission: explicitly defining collaborator permissions

Assume `DOC-42` is a private document owned by Lan. The product defines these collaborator relations:

| Relation on document | `document:read` | `document:comment` | `document:update` | `document:share` |
| --- | --- | --- | --- | --- |
| `viewer` | Yes | No | No | No |
| `commenter` | Yes | Yes | No | No |
| `editor` | Yes | Yes | Yes when editable | No |
| `owner` | Yes | Yes | Yes when editable | Yes when eligible |

This is an **illustrative application permission map**, not a mandatory standard. A product might have a separate `can-share` role or allow inviting collaborators only via an approval workflow. Regardless of policy, **never let an editor automatically escalate to owner or self-grant share rights** simply because they can edit content.

### 4.1. Tenant-shared documents vs. private documents

A document with `visibility=tenant` can allow all active members of the tenant to read **per designed policy**, even without a direct collaborator edge. However, that does not automatically grant comment, edit, or invite permissions. For `visibility=private` documents, only the owner, active collaborators, or policy-approved relationship branches may read.

| Requester | Document | Relationship | Action | Expected |
| --- | --- | --- | --- | --- |
| Bình in `T1` | Private draft DOC-42 | Active `editor` | `update` | **ALLOW** if object/context pass |
| Bình in `T1` | Private DOC-43 | None | `read` | **DENY** |
| An in `T1` | Private DOC-42 | Invited `viewer` | `read` | **DENY** until invitation becomes active |
| An in `T1` | Private DOC-42 | Active `viewer` | `read` | **ALLOW** |
| An in `T1` | Private DOC-42 | Active `viewer` | `update` | **DENY** |
| Bình in `T2` | DOC-42 in `T1` | Stale `editor` edge | `update` | **DENY** due to tenant scope |
| Lan owner | Archived DOC-42 | Owner | `update` | **DENY** per state policy |

### 4.2. Relationships do not replace context

For example, an `editor` collaborator can edit only when `status=draft` and `locked=false`; an owner inviting others must have recent step-up authentication; someone lacking proper clearance cannot read a `restricted` document merely because they hold an editor edge. This combines **ReBAC for relationships**, **ABAC for state and context**, and optionally **RBAC for invitation administration rights**.

### 4.3. Rules for combining multiple relationships

If a user holds both `viewer` and `editor` through different grant sources, the system must explicitly specify how permissions combine. In the direct example in this lesson, there is **one current relationship per user–document**, so role merging is unnecessary. With group/project inheritance, approved grants can be unioned, yet **an ALLOW must never override tenant, classification, or mandatory DENY rules**.

When explicit deny rules exist (e.g., `document:blocked-user`), define a combining algorithm such as deny-overrides rather than arbitrarily letting editor always win.

## 5. Collaboration relationship lifecycle

A collaborator has more than a role; the relationship also carries **state and duration**. For example:

```text
ABSENT -> INVITED -> ACTIVE -> REVOKED
                     |           ^
                     +-> EXPIRED -+
INVITED -> DECLINED / EXPIRED
```

This is a **semantic diagram**; the database might store only `state` and `expiresAt`, while `EXPIRED` is derived on read. The critical point is that **an inactive edge must never yield a permission**.

### 5.1. Inviting a collaborator

The owner (or a subject explicitly granted the share action) requests to invite someone to a document. The server must:

1. Authenticate the inviter, load the document from the repository, and verify the `document:share` action.
2. Check tenant or guest policies for the invitee; never trust a client-claimed `tenantId`.
3. Restrict invitable roles (`viewer`, `commenter`, `editor`), disallowing arbitrary assignment of `owner` or `admin`.
4. Check document state, data classification, collaborator count limits, and valid expiration.
5. Create an **invitation** with an ID, pending state, and audit; do not activate permissions automatically if policy requires recipient acceptance.

### 5.2. Accepting an invitation

The recipient must be verified as the exact invited identity, the invitation must be unexpired/unrevoked, and current tenant/policy rules must still pass. Never accept `inviteeId` from the request body as proof of being the recipient. After checks, transition `INVITED → ACTIVE` via a conditional operation; never allow a revoked or already-used invitation to be re-accepted via an old request.

### 5.3. Upgrading, downgrading, and revoking permissions

Changing `viewer → editor` is a **privilege expansion** requiring policy authorization, impact checks, and auditing. Changing `editor → viewer` or `ACTIVE → REVOKED` is a **privilege reduction**; PDPs, decision caches, relation-based tokens, and workers must reflect the committed revocation window.

**Revoking a collaborator does not mean canceling all other access:** the person may still read `visibility=tenant` documents or hold valid grants via groups/projects. Audit **every grant path** if the goal is to block access completely. Never declare "revoked" solely because one edge was deleted while inherited edges remain.

### 5.4. Leaving tenant, changing owner, and deleting resources

When a collaborator leaves a tenant, document edges must stop granting access under internal-only tenant policies. When a document changes owner or project, inherited collaboration rights must be recomputed; never let clients freely alter `ownerId`/`projectId` to open new grant paths. When a document is deleted/archived, apply state policy, clean up unused edges, and retain history/audits as regulated.

## 6. SQL data model for direct collaborators

An illustrative schema using active/pending/revoked states and composite keys ensuring collaborators belong to the exact document within the tenant. The SQL below is only a model; actual data types, migrations, key constraints, and invitation flows depend on the database and system.

```sql
CREATE TABLE tenant_memberships (
  tenant_id VARCHAR(64) NOT NULL,
  user_id VARCHAR(64) NOT NULL,
  active BOOLEAN NOT NULL,
  PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE documents (
  tenant_id VARCHAR(64) NOT NULL,
  id VARCHAR(64) NOT NULL,
  owner_user_id VARCHAR(64) NOT NULL,
  visibility VARCHAR(16) NOT NULL,
  status VARCHAR(16) NOT NULL,
  version BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE document_collaborators (
  tenant_id VARCHAR(64) NOT NULL,
  document_id VARCHAR(64) NOT NULL,
  user_id VARCHAR(64) NOT NULL,
  relation VARCHAR(16) NOT NULL,
  state VARCHAR(16) NOT NULL,
  expires_at TIMESTAMP NULL,
  grant_version BIGINT NOT NULL,
  invited_by VARCHAR(64) NOT NULL,
  PRIMARY KEY (tenant_id, document_id, user_id),
  FOREIGN KEY (tenant_id, document_id)
    REFERENCES documents(tenant_id, id),
  FOREIGN KEY (tenant_id, user_id)
    REFERENCES tenant_memberships(tenant_id, user_id),
  CHECK (relation IN ('viewer', 'commenter', 'editor')),
  CHECK (state IN ('INVITED', 'ACTIVE', 'REVOKED'))
);
```

**Meaning of constraints:** the composite foreign key `(tenant_id, document_id)` prevents an edge from linking to a document in another tenant due to data bugs. The foreign key to membership ensures a membership record *exists*, yet **does not prove `active=true`**; that condition must still be evaluated at authorization time. This schema stores **one current relationship per user–document**; repeated invitations and history must be modeled via separate history/audit or invitation tables if needed.

### 6.1. Querying an active direct relationship

```sql
SELECT c.relation
FROM document_collaborators AS c
JOIN tenant_memberships AS m
  ON m.tenant_id = c.tenant_id AND m.user_id = c.user_id
WHERE c.tenant_id = :resource_tenant_id
  AND c.document_id = :resource_id
  AND c.user_id = :authenticated_user_id
  AND c.state = 'ACTIVE'
  AND m.active = TRUE
  AND (c.expires_at IS NULL OR c.expires_at > CURRENT_TIMESTAMP);
```

`resource_tenant_id` must come from a verified document or a query scoped to an authenticated tenant; `authenticated_user_id` comes from the server-authenticated principal. Never take it from `req.body.userId`. The result returns only the **baseline relation**, and does not replace checks on document status, classification, action, and other deny policies.

### 6.2. Preventing uniqueness bugs and edge updates

Use transactions/conditional updates when two administrators concurrently update the same collaborator. `grant_version` can reject overwriting newer changes with stale requests. Never apply "upsert unconditionally" logic that lets an old invite request reactivate a revoked relationship. Permission change events should record actor, resource, old/new relation, tenant, version, and final state.

## 7. TypeScript example: deciding permissions via direct collaborators

The following example applies a **no cross-tenant collaboration** policy. The user must be active and hold membership in the document's tenant. `owner` is taken from the document, collaborators from verified active relationships, and `read/comment/update/share` carry individual constraints.

### 7.1. Type definitions and policy

```ts
type Action =
  | "document:read"
  | "document:comment"
  | "document:update"
  | "document:share";
type CollaboratorRole = "viewer" | "commenter" | "editor";

type Principal = Readonly<{
  id: string;
  active: boolean;
  activeTenantIds: readonly string[];
  restrictedClearance: boolean;
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "private" | "tenant";
  classification: "standard" | "restricted";
  status: "draft" | "published" | "archived";
  locked: boolean;
  version: number;
}>;

type Collaboration = Readonly<{
  userId: string;
  documentId: string;
  tenantId: string;
  role: CollaboratorRole;
  state: "INVITED" | "ACTIVE" | "REVOKED";
  expiresAtMs: number | null;
}>;

type Context = Readonly<{
  nowMs: number;
  verifiedMfaAtMs: number | null;
}>;

type Decision =
  | { effect: "PERMIT"; basis: "owner" | "collaborator" | "tenant" }
  | { effect: "DENY"; reason: string };

const RELATION_PERMISSIONS: Readonly<
  Record<CollaboratorRole, readonly Action[]>
> = {
  viewer: ["document:read"],
  commenter: ["document:read", "document:comment"],
  editor: ["document:read", "document:comment", "document:update"],
};

function freshMfa(atMs: number | null, nowMs: number): boolean {
  return atMs !== null && Number.isFinite(atMs) &&
    Number.isFinite(nowMs) && atMs <= nowMs &&
    nowMs - atMs <= 10 * 60_000;
}

function authorizeDocument(
  subject: Principal | null,
  action: Action,
  resource: Document,
  relations: readonly Collaboration[],
  context: Context,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  const permit = (basis: "owner" | "collaborator" | "tenant"): Decision =>
    ({ effect: "PERMIT", basis });

  if (!subject?.active || !Number.isFinite(context.nowMs)) {
    return deny("INVALID_SUBJECT_OR_CLOCK");
  }
  if (!subject.activeTenantIds.includes(resource.tenantId)) {
    return deny("NO_ACTIVE_TENANT_MEMBERSHIP");
  }
  if (resource.status === "archived") return deny("DOCUMENT_ARCHIVED");
  if (resource.classification === "restricted" &&
      !subject.restrictedClearance) {
    return deny("CLASSIFICATION_NOT_ALLOWED");
  }

  const isOwner = subject.id === resource.ownerId;
  const activeRelations = relations.filter(r =>
    r.userId === subject.id &&
    r.documentId === resource.id &&
    r.tenantId === resource.tenantId &&
    r.state === "ACTIVE" &&
    (r.expiresAtMs === null ||
      (Number.isFinite(r.expiresAtMs) && context.nowMs < r.expiresAtMs))
  );
  const has = (required: Action): boolean =>
    activeRelations.some(r =>
      RELATION_PERMISSIONS[r.role]?.includes(required) === true
    );

  const tenantReadable = resource.visibility === "tenant";
  const canRead = isOwner || has("document:read") || tenantReadable;

  if (action === "document:read") {
    if (!canRead) return deny("READ_RELATION_MISSING");
    return permit(isOwner ? "owner" : has("document:read")
      ? "collaborator" : "tenant");
  }
  if (!canRead) return deny("OBJECT_ACCESS_DENIED");

  if (action === "document:comment") {
    if (!isOwner && !has("document:comment")) {
      return deny("COMMENT_RELATION_MISSING");
    }
    return permit(isOwner ? "owner" : "collaborator");
  }
  if (action === "document:update") {
    if (resource.status !== "draft" || resource.locked) {
      return deny("DOCUMENT_NOT_EDITABLE");
    }
    if (!isOwner && !has("document:update")) {
      return deny("UPDATE_RELATION_MISSING");
    }
    return permit(isOwner ? "owner" : "collaborator");
  }
  if (action === "document:share") {
    if (!isOwner) return deny("SHARE_RESERVED_FOR_OWNER");
    if (resource.locked) return deny("LOCKED_DOCUMENT_CANNOT_SHARE");
    if (!freshMfa(context.verifiedMfaAtMs, context.nowMs)) {
      return deny("FRESH_MFA_REQUIRED");
    }
    return permit("owner");
  }

  return deny("UNKNOWN_ACTION");
}
```

**How to read the code:** a collaborator edge is evaluated only when `state=ACTIVE`, matching `subject`, matching document/tenant, and unexpired. Read permission from `visibility=tenant` **does not automatically** become `comment` or `update`. Even the owner is blocked when the document is archived, clearance is lacking, or share conditions fail. The `editor` edge **does not include** the share action.

**Limitations:** this is an illustrative policy evaluator, without group/project inheritance, advanced deny rules, legal holds, custom workflows, or tenant guest access. `relations` and `activeTenantIds` must be **server-loaded and verified** from current sources; if read from cache, ensure proper update/revocation mechanisms. TypeScript types do not validate runtime data, so validate schemas, enums, relations, and states at I/O boundaries.

### 7.2. Result examples

```ts
const now = Date.parse("2026-11-28T03:00:00Z");
const binh: Principal = {
  id: "usr_binh", active: true,
  activeTenantIds: ["T1"], restrictedClearance: false,
};
const doc: Document = {
  id: "DOC-42", tenantId: "T1", ownerId: "usr_lan",
  visibility: "private", classification: "standard",
  status: "draft", locked: false, version: 12,
};
const collaborator: Collaboration = {
  userId: "usr_binh", documentId: "DOC-42", tenantId: "T1",
  role: "editor", state: "ACTIVE", expiresAtMs: null,
};
const env: Context = { nowMs: now, verifiedMfaAtMs: null };

authorizeDocument(binh, "document:update", doc, [collaborator], env);
// PERMIT: Bình is active editor on DOC-42 and document is still draft.

authorizeDocument(binh, "document:share", doc, [collaborator], env);
// DENY: SHARE_RESERVED_FOR_OWNER.

authorizeDocument(binh, "document:update", doc,
  [{ ...collaborator, state: "INVITED" }], env);
// DENY: OBJECT_ACCESS_DENIED (invitation has not created permission).

authorizeDocument(binh, "document:update",
  { ...doc, status: "published" }, [collaborator], env);
// DENY: DOCUMENT_NOT_EDITABLE.

authorizeDocument(binh, "document:read", { ...doc, tenantId: "T2" },
  [collaborator], env);
// DENY: NO_ACTIVE_TENANT_MEMBERSHIP.

authorizeDocument(binh, "document:update", doc,
  [{ ...collaborator, state: "REVOKED" }], env);
// DENY: OBJECT_ACCESS_DENIED.
```

In the example, `Bình` has direct access to **one document**, not a tenant-wide `document:update` permission. When tenant editors need to edit all documents, build a **separately reviewed policy branch** and verify all tenant/ABAC conditions remain intact rather than quietly inferring it from document edges.

## 8. Protecting collaborator-add APIs and document read/edit APIs

### 8.1. API for inviting collaborators

The relationship-creation API is a more sensitive attack surface than read operations. If an editor can freely invite anyone else, they can **expand the set of people with access** without the owner's knowledge.

```ts
// Pseudocode; dependencies from server, not a standalone service.
app.post("/tenants/:tenantId/documents/:id/collaborators", requireAuth,
  async (req, res) => {
    try {
      const actor = await directory.loadVerifiedPrincipal(req.auth.userId);
      const resource = await documents.findWithinTenant(
        req.params.tenantId, req.params.id,
      );
      if (!resource) return res.sendStatus(404);

      const relation = req.body?.role;
      if (!["viewer", "commenter", "editor"].includes(relation)) {
        return res.sendStatus(400);
      }
      const target = await directory.findActiveMember(
        resource.tenantId, req.body?.targetUserId,
      );
      if (!target || target.id === actor?.id) return res.sendStatus(400);

      const context = await identity.loadVerifiedContext(req.auth.sessionId);
      const decision = authorizeDocument(
        actor, "document:share", resource, [], context,
      );
      await audit.authorizationAttempt(actor?.id, resource.id, decision);
      if (decision.effect !== "PERMIT") return res.sendStatus(403);

      // Transaction: re-check owner, document version, tenant, and
      // state, creating INVITED (not ACTIVE) with standard scope/expiry.
      const invitation = await collaborators.inviteConditionally({
        tenantId: resource.tenantId,
        documentId: resource.id,
        targetUserId: target.id,
        relation,
        invitedBy: actor!.id,
        expectedDocumentVersion: resource.version,
      });
      if (!invitation) return res.sendStatus(409);
      return res.status(202).json({ invitationId: invitation.id });
    } catch (error) {
      reportPolicyDependencyFailure(error);
      return res.sendStatus(503);
    }
  });
```

**This is integration pseudocode**: validate request shape, role and duration bounds, rate limits, idempotency, duplicate invitation prevention, and audit protection. `relation` at runtime may be used only after allowlist validation; the repository must actually write `INVITED` without auto-activating permissions. `findActiveMember()` returning a same-tenant user does not automatically allow inviting them to sensitive documents; classification, consent, and approval rules may also be required.

**Consistency note:** If authorization succeeds at `t1` yet owner/tenant/policy changes before the invitation is saved, the repository must verify invariants using a transaction/version fence or reject. If the operation commits yet auditing subsequently fails, an error code cannot substitute for rollback; systems requiring mandatory auditing need a transaction/outbox or equivalently durable mechanism.

### 8.2. Read/edit APIs must verify per resource

```ts
// Pseudocode for PATCH document; validate patch fields and persist conditionally.
app.patch("/tenants/:tenantId/documents/:id", requireAuth,
  async (req, res) => {
    const subject = await directory.loadVerifiedPrincipal(req.auth.userId);
    const resource = await documents.findWithinTenant(
      req.params.tenantId, req.params.id,
    );
    if (!resource) return res.sendStatus(404);

    const relations = await collaborators.currentRelations(
      resource.tenantId, resource.id, subject?.id,
    );
    const context = await identity.loadVerifiedContext(req.auth.sessionId);
    const decision = authorizeDocument(
      subject, "document:update", resource, relations, context,
    );
    await audit.authorizationAttempt(subject?.id, resource.id, decision);
    if (decision.effect !== "PERMIT") return res.sendStatus(403);

    // Write only allowed fields and check conditions at commit.
    const changed = await documents.updateDraftConditionally({
      resource, expectedVersion: resource.version,
      patch: validateEditableDocumentFields(req.body),
      authorizationFence: await policy.currentFence(),
    });
    if (!changed) return res.sendStatus(409);
    return res.sendStatus(204);
  });
```

This snippet is a **code sketch**, not handling all network or transaction failures. `validateEditableDocumentFields` must block `tenantId`, `ownerId`, `projectId`, `acl`, `collaborators`, and `status` if the endpoint lacks permission to change them; prevent **mass assignment**. `authorizationFence` does not prove authorization by itself if the repository does not check grant versions and relations at the promised consistency level. Real PEPs must abort when PDP/PIP fails to load rather than letting an exception fall through to the write command.

### 8.3. Protecting the invitation acceptance endpoint

`POST /invitations/:id/accept` must verify **the invitation's recipient is the current subject**, the invitation is still `INVITED`/unexpired/unrevoked, the subject holds membership in the matching tenant, and the resource still permits sharing. Clients must never set `acceptedBy` or `targetUserId` arbitrarily. Updates should use **compare-and-set** so a revoked or already-used invitation cannot be replayed into active state.

## 9. Indirect relationships, groups, and tenant inheritance

At scale, maintaining every user–document edge can be costly. Inheritance via groups/projects/folders reduces grant volume yet creates less obvious permission paths:

```text
user:binh --member--> group:team-A
group:team-A --editor--> project:P1
document:DOC-42 --parent--> project:P1

If policy lets project editors inherit document:update:
  Bình can edit DOC-42 (when tenant/object/status conditions pass).
```

### 9.1. Never let relationship paths cross tenant boundaries

A group in `T1` does not automatically become an editor on a project in `T2` merely because group names match or a project was misreferenced. Every edge requires tenant/scope binding or **explicitly designed** cross-tenant rules, never relying on display names. If external guests are invited, use a guest membership system or clearly bounded capabilities, and treat that as a separate policy from internal tenant examples.

### 9.2. Graph traversal cycles and depth

In models with nested groups or nested folders, the engine must detect cycles, bound depth/runtime, or use algorithms with **visited sets**, quotas, and clear semantics. When a valid permission path cannot be determined due to timeout, never treat graph errors as `ALLOW`. Never send the entire relationship graph or private group info to clients so they can evaluate permissions themselves.

### 9.3. Deleting one edge does not guarantee access is gone

When revoking the direct edge `Bình --editor--> DOC-42`, Bình may still edit via `team-A --editor--> project:P1`, if policy allows inheritance. Answer **"Which paths does Bình still have to `document:update` on DOC-42?"** rather than checking only one collaborator record. This is why audits or decision-explain tools should surface **grant sources** and policy versions, bounded to prevent leaking sensitive data.

## 10. Caching, revocation, consistency, and auditing

### 10.1. Decision caches must account for relationships

If a cache stores `canRead[user] = true`, a permit on `DOC-42` could mistakenly authorize `DOC-43`. Keys/scopes must include factors changing the decision such as `subject`, `action`, `document`, `tenant`, relation/ACL version, policy version, and context. TTLs or invalidation must reflect revocation requirements. Expired relationships **must not** keep granting access merely because a permit was previously cached.

### 10.2. Revocation and TOCTOU

A PATCH request may receive PERMIT at `t1`; at `t2` the owner revokes the collaborator; at `t3` a worker writes. If the business contract requires revocation to take effect before `t3`, use transactions, version/epoch fences, or appropriate synchronization so commits never proceed on stale grants.

**Never assume deleting an edge from the database updates all caches/PDPs/tokens instantly.** Define the acceptable staleness window, invalidation strategy, offline-node handling, and fail-closed behavior when current versions cannot be verified.

### 10.3. Audits must log the relationship path that decided access

```json
{
  "event": "authorization.decision",
  "requestId": "req_842",
  "subjectId": "usr_binh",
  "tenantId": "T1",
  "resourceId": "DOC-42",
  "action": "document:update",
  "decision": "PERMIT",
  "basis": "collaborator:editor",
  "relationVersion": 15,
  "policyVersion": "doc-collaboration-v3"
}
```

This is a **log example adding metadata beyond the minimal `Decision`** in the TypeScript section; `relationVersion` must be verified from the store, not fabricated. Change events should log who invited/accepted/upgraded/revoked, affected people and documents, tenant, before/after state, timestamp, and commit result. Never log access tokens, invitation secrets, document contents, or unnecessary sensitive values. For group inheritance, log a **compact relation path** for explanation and auditing, while controlling read access to logs.

## 11. Resource collaborator test matrix

Tests must traverse **real authorization** and confirm **no unauthorized data/side effects**, not merely inspect HTTP status codes. The cases below cover direct relations, tenants, ABAC, lifecycles, and graph inheritance.

| Test case | Condition | Expected |
| --- | --- | --- |
| Owner reads document | Lan owner, active tenant, standard | **PERMIT** when document valid |
| Editor reads private | Bình active editor on DOC-42 | **PERMIT** |
| Editor edits draft | Bình active editor, DOC-42 draft, unlocked | **PERMIT** |
| Editor edits published | Same relation, resource published | **DENY** |
| Editor invites someone | Bình editor but not owner | **DENY** `document:share` |
| Viewer reads private | An active viewer on exact DOC-42 | **PERMIT** |
| Viewer edits private | An active viewer | **DENY** |
| Commenter comments | Active commenter relation | **PERMIT** if state policy passes |
| Commenter edits | Active commenter relation | **DENY** |
| Unaccepted invitation | An invited, private document | **DENY** |
| Cancelled invitation | State REVOKED before accept | Cannot activate permission |
| Expired relation | `expiresAt <= now` | **DENY** if no other permission path |
| Collaborator removed | Relation deleted/REVOKED | **DENY** when no other grant |
| Collaborator leaves tenant | Inactive membership | **DENY** even if edge remains |
| Cross-tenant | Relation T1, resource T2 | **DENY** |
| Spoofed user ID | Client sends `userId` of another editor | Does not alter server-verified principal |
| Spoofed owner ID | PATCH body edits `ownerId` | **DENY**, owner relation unchanged |
| Spoofed relation | Client sends `relation=owner/admin` on invite | **DENY** or validation error |
| Another private document | Bình editor DOC-42 reads DOC-43 | **DENY** without separate grant |
| Tenant-visible document | T1 member without collaborator reads | **PERMIT** per tenant read rule |
| Restricted document | User lacks clearance despite collaborator/owner | **DENY** |
| Owner shares without MFA | Owner has valid relation but stale MFA | **DENY** per share policy |
| Archived resource | Owner/editor tries to update | **DENY** |
| Role upgraded viewer to editor | Authorized upgrade and valid state | Can edit after active/commit |
| Role downgraded editor to viewer | Cache still holds update permit | **DENY** once revocation takes effect |
| Concurrent change | Role revoked while PATCH awaits commit | Fence/transaction blocks unauthorized write |
| Valid project inherited edge | Group member, project editor, doc inherits | **PERMIT** when all conditions pass |
| Inherited edge removed | Direct relation missing, group remains | Outcome reflects all remaining active paths |
| Group cycle | Graph contains cycle | No infinite evaluation, no automatic PERMIT |
| PDP/PIP timeout | Unable to prove relationship | **Fail closed**, no execution |
| Multi-document bulk | User is editor on only some IDs | Does not modify/read unauthorized IDs |
| Export or stale signed URL | Collaboration revoked while link unexpired | Artifact/revocation policy enforced |
| Log and transaction | Relation commit succeeds, mandatory audit fails | Use durable audit design; do not misreport state |

**Unit tests** check relation-to-action maps, expirations, and tenant/resource conditions. **Integration tests** must run across REST/GraphQL, share/accept endpoints, storage, cache, workers, database, and graph engine (if any). For denied cases, verify the document is not leaked, not modified, invitations do not become active, and no erroneous grant events are emitted.

### Case study

Tenant `T1` has private document `DOC-42` in `draft` state, owned by Lan. Bình is an active `editor` collaborator; An has an unaccepted `viewer` invitation. Bình is also a member of `Team-A`, which holds an editor relationship on the project containing `DOC-42` if policy allows inheritance. Lan completed MFA 2 minutes ago. Lan then revokes Bình's direct editor relationship.

**Questions:** Before revocation, can Bình read, edit, and invite others to `DOC-42`? Can An read before accepting the invitation? After Lan revokes the direct edge, does Bình still have edit permission? What happens if Bình leaves `T1`?

**Answers:** Before revocation, Bình **can read/edit** if tenant, state, and clearance conditions pass, yet **cannot invite** because sharing is reserved for the owner in the example policy. An **cannot read** while the invitation remains `INVITED`. After revocation, Bình **may still have edit permission via the group/project edge** if policy genuinely enables inheritance and that path remains active; blocking completely requires addressing all grant paths. If Bình leaves `T1`, neither the direct relation nor project inheritance **grants permission** under the tenant-bounded policy of this lesson.

## 12. Key takeaways

- **Resource collaborator is a relationship scoped to a specific resource**: a user can be editor on document A yet only viewer or have no access on document B.
- **Owner, collaborator, and tenant/project membership are distinct relationships**. Never assume editors can share, transfer ownership, or manage roles.
- **ReBAC can use direct edges or inheritance via group/project/folder**, yet only policy-approved paths grant permissions; never cross tenants or mandatory ABAC rules.
- **Unaccepted invitations are not active permissions**. Upgrading/downgrading/revoking/expiring relationships require transactions, version control, cache handling, and auditing.
- **PEPs must check subject–action–resource–context server-side**. Never accept client-claimed `ownerId`, `tenantId`, relations, or permissions as proof of authorization.
- **Test both permission paths and actual outcomes**, including IDOR/BOLA, graph inheritance, revocation, stale permits, TOCTOU, workers, and derived resources; when permissions cannot be verified, **deny by default/fail closed**.
