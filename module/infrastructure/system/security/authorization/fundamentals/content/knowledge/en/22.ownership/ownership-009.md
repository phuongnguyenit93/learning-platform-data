# Owner versus administrator — Distinguishing owners from administrators

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, access decisions must evaluate **subject, action, resource, and context**. Merely being logged in, holding an administrative role, or being listed on a document is **never enough** to perform any arbitrary operation. The **Owner versus administrator** lesson in the **Ownership** chapter clarifies two frequently conflated sources of authority: **an ownership relationship on a specific object** and **administrative privileges over a system scope**.

For example, Alice owns document `doc_42` in `org_a`; Minh holds `tenant_admin@org_a`. Under an illustrative policy, Alice may edit document contents, whereas Minh can manage members and reassign ownership when an owner leaves—yet **is not implicitly allowed to read Alice's private contents**. Conversely, Alice cannot alter tenant roles merely because she owns a document.

> **Principle:** An **owner** is a *relationship to a specific resource*; an **administrator** is a *scoped role/permission assignment*. Only the policy for each specific action dictates what authority either source grants. Never infer "owner = all permissions" or "admin = all permissions across all tenants".

## 1. Exact definitions

### Owner: a subject bound to a specific object

An **owner** is a subject linked to a resource via a relation such as `document:doc_42#owner@user:alice`. In one product, the owner relation may enable reading, editing, sharing, or proposing ownership transfers. In another, the owner is merely the business-accountable person with **no** permission to delete or downgrade security labels.

Attributes to distinguish:

- `ownerId`: current owning user or principal per **server-verified** relation.
- `createdBy`: initial creator of the resource. This is an **audit trail**, not necessarily the current owner.
- `lastModifiedBy`: most recent editor; confers **no** ownership.
- `assigneeId`: user assigned to handle a task; may differ from owner.
- `tenantId`: organizational boundary containing the resource; distinct from the owner's ID.
- **Business owner** vs. **technical custodian**: may be two distinct roles requiring separate modeling.

For instance, after Alice hands a document over to Lan, `createdBy=alice` stays intact for auditing while `ownerId=lan`. Checking permissions against `createdBy` instead of `ownerId` would let Alice continue editing a document she no longer owns.

### Administrator: a principal with scoped privileges

An **administrator** is a role or permission set assigned to perform **authorized administrative functions**. Always specify which kind:

- **Project admin:** administers a project and resources inside that project per policy.
- **Tenant admin:** manages members, settings, and resource lifecycles of **one tenant**.
- **Platform admin/operator:** operates infrastructure or tenant lifecycles within strict authorization scopes; does not automatically hold customer-content read rights.
- **Security/policy admin:** manages rules, grants, or approval workflows within delegated scope.
- **Delegated admin:** granted a subset of actions—such as inviting members or recovering documents—with bounded scope and expiration.

The role name `admin` **does not express full scope**. Holding `tenant_admin@org_a` does not make someone `tenant_admin@org_b`, and a configuration-managing service account does not automatically read private data.

## 2. Ownership, roles, and permissions are distinct concepts

A system can represent:

```text
SUBJECT:
  user:alice
  tenant membership = member@org_a

RESOURCE:
  document:doc_42
  tenant = org_a
  owner = user:alice
  classification = internal

ACTION:
  document:update-content

CONTEXT:
  serverTime, sessionAssurance, tenantPolicyVersion, ...

RELATION:
  document:doc_42#owner@user:alice

DECISION:
  Permit when owner relation + update-content policy
  + resource/tenant state + context are all valid.
```

Swapping subject to `user:minh` holding `tenant_admin@org_a` does not automatically yield Permit. Policy may grant Minh `document:read-metadata` and `document:transfer-owner`, while denying `document:update-content` unless Minh is also owner or explicitly granted content access.

### Alongside RBAC, ABAC, ACL, and ReBAC

| Mechanism | Decision input | Example |
| --- | --- | --- |
| **RBAC** | Scoped role assignments | `tenant_admin@org_a` handles recovery requests in `org_a` |
| **ReBAC** | Subject–resource relationships | `user:alice` owns `doc_42` |
| **ACL/object grant** | Per-object/action allow/deny | Lan holds `document:read-content` on `doc_42` |
| **ABAC** | User, resource, environment attributes | `restricted` document requires matching clearance and MFA |
| **Tenant isolation** | Organizational and membership boundaries | Admin role in A grants no access to resources in B |

These mechanisms **compose** under policy; never let a client-side `isOwner` or `isAdmin` flag substitute for all other checks.

## 3. Comparing owners and administrators per action

To establish a concrete example, assume a document management system applies the following policy. This is an **illustrative policy**, not a mandatory standard for every application.

| Action | Document owner | Same-tenant admin who is not owner | Specific conditions |
| --- | --- | --- | --- |
| `document:read-metadata` | Allowed | Allowed | Must hold membership in exact tenant |
| `document:read-content` | Allowed per classification | **Not by default** | ACL or owner relation; clearance for restricted |
| `document:update-content` | Allowed per classification | **Not by default** | Update ACL or owner, active state |
| `document:share` | May allow for internal docs | **Not by default** | Recipient, share action, scope must be valid |
| `document:archive` | May allow | Not by default | State guard, retention/workflow |
| `document:restore` | Not by default | May allow | Archived document, recovery record |
| `document:transfer-owner` | Cannot transfer unilaterally | May allow within tenant | Eligible recipient, transaction, audit |
| `document:delete-permanent` | Not by default | Not by default | Dedicated workflow, retention/legal hold, approval |
| `member:grant-role` | Not determined by ownership | Allowed per scope and role ceiling | Separate member-governance action |
| `authorization-policy:update` | No | Not by default | Security/policy admin with matching authority |

**Key takeaway:** a tenant admin may **manage object lifecycles** without permission to read confidential content. Governance can operate via metadata, approved workflows, and operations that never expose content.

### Can an owner bypass roles?

Depends on policy. One application may treat owner as a **separate allow branch** for `document:update-content`, allowing a member with `viewer` role to update documents they own. Another application may require even owners to hold `editor`. There is no single default.

In this lesson's example, **owner is a separate allow branch** for certain content actions, yet still requires active membership, same tenant, zero explicit denies, and ABAC compliance. Document this intentionally rather than letting it emerge accidentally from `if (ownerId == userId) return true`.

### Can an admin bypass owners?

Again, only when policy **explicitly permits it**. A tenant admin may need to recover a document belonging to a departed employee without automatically reading or sharing it. Admin roles are not an "inherited owner permission".

## 4. Distinguishing multiple kinds of ownership

In real designs, the word "owner" covers distinct relationships:

| Relation kind | Meaning | Appropriate permissions |
| --- | --- | --- |
| **Object owner** | Principal directly responsible for an object | Read/edit/share per object policy |
| **Project owner** | Manages a project | Manage project/members; does not automatically read all child docs |
| **Tenant owner** | Account holder or primary tenant steward | Billing/tenant lifecycle; not necessarily data access |
| **Billing owner** | Manages payments | Necessary invoice/subscription actions only |
| **Data steward** | Governs data quality/classification | Classification/review permissions per policy |
| **Custodian/operator** | Operates storage infrastructure | Backup/restore; does not implicitly decrypt content |
| **Resource creator** | Initial creator principal | Audit trail; does not retain perpetual permissions |

**Never collapse all of these into one `ownerId` column shared across workflows.** Someone who "owns the tenant" because they pay the bill does not automatically gain access to HR files, medical records, or restricted tenant documents.

### Group or multi-person ownership

A resource can have:

- **Single owner**: `ownerId` references one principal with an owner-transfer workflow.
- **Multiple co-owners**: `owner@user:A` and `owner@user:B`; adding/removing owners requires dedicated rules.
- **Group owner**: `owner@group:team`; must evaluate group membership, tenant, expiry, and revocation.
- **Organization owner**: tenant owns the asset while users act as delegated stewards.

The code example below **intentionally uses a single user owner** for clarity. When systems support co-owners or group owners, a single `ownerId` equality check is insufficient; use relation engines/schemas with consistent rules.

## 5. False assumptions that cause vulnerabilities

| False assumption | Risk | What to verify |
| --- | --- | --- |
| "Creator stays owner" | Creator edits after handover | Current owner relation and version |
| "Tenant admin sees everything" | Restricted/private data leaks | Dedicated actions, ACLs, and classification |
| "Owner can delete anything" | Loss of records under retention/legal hold | Separate archive/delete policies |
| "Admin A has authority over B" | Cross-tenant BOLA | Membership in the object's exact tenant |
| "`isOwner` in request body suffices" | Caller claims ownership | Owner from repository/relationship store |
| "`isAdmin` in token is always current" | Revoked privilege still accepted | Token validity, policy version, membership freshness |
| "Same org means content access" | Reading/editing coworkers' objects | Object permissions, field permissions |
| "Read access allows sharing" | Escalation and uncontrolled spread | Dedicated `document:share` |
| "Changing `ownerId` is like editing title" | Hijacking ownership or leaking rights | Transfer workflow + guards |
| "Platform admin is superuser" | Crossing customer boundaries | Explicit support/break-glass conditions |

### Authentication is not ownership

An access token proves the authenticated principal; it **does not** prove `document.ownerId` currently matches the actor. Especially with long-lived tokens, owners, memberships, groups, and grants can change before the token expires.

## 6. Combined policy: roles, owners, tenants, ACLs, and ABAC

Illustrative model for `document:read-content`:

```text
Permit iff
  subject authenticated AND subject.active
  AND subject has active membership at resource.tenantId
  AND resource is active
  AND no applicable explicit deny
  AND classification/clearance/context requirements are satisfied
  AND (
       resource.ownerId == subject.id
       OR direct ACL grants read-content to subject
      )

Tenant admin role by itself is NOT in the OR expression.
```

For `document:transfer-owner`:

```text
Permit iff
  subject active
  AND tenant_admin at document's REAL tenant
  AND document active
  AND no applicable explicit deny
  AND destination owner has eligible membership in same tenant
  AND destination principal is allowed by transfer policy
  AND required approval/retention guards are met

The owner alone is NOT granted unilateral transfer by this policy.
```

Both rules can apply to the same document and yield different outcomes. **Never write one generic `isAdmin || isOwner` check across all actions.**

### Evaluation flow

```mermaid
flowchart TD
    A["Request actor + action + document ID"] --> B{"Actor authenticated?"}
    B -->|No| U["401 / stop"]
    B -->|Yes| C["Repository/PIP loads real document, tenant, owner"]
    C --> D{"Trusted data, active membership in tenant?"}
    D -->|No or error| X["Deny/Indeterminate, no execution"]
    D -->|Yes| E{"Explicit deny or ABAC block?"}
    E -->|Yes| X
    E -->|No| F{"Requested action?"}
    F -->|read-content / update| G{"Owner or eligible ACL?"}
    F -->|transfer-owner / restore| H{"Tenant admin + workflow?"}
    F -->|grant-role / policy-update| K["Dedicated functional policy"]
    G -->|Yes| P["Permit with guards"]
    G -->|No| X
    H -->|Yes| P
    H -->|No| X
    K --> L{"Dedicated policy Permits?"}
    L -->|Yes| P
    L -->|No| X
    P --> M["PEP executes with transaction/audit"]
```

The **PIP** supplies owner, tenant, membership, ACLs, and resource attributes; the **PDP** decides per action; the **PEP** enforces server-side. Client UI details such as owner names or tenant IDs hold zero authority over backend data.

## 7. Deny policies, restricted data, and overrides

**Explicit deny** can apply to a principal or group, action, and resource. In this illustrative policy, an effective deny **overrides** owner or admin allows.

Example:

```text
user:alice owns doc_42
ACL: deny document:read-content to user:alice
=> Deny (under lesson's deny-overrides)

user:minh is tenant_admin@org_a
ACL: deny document:transfer-owner to user:minh on doc_42
=> Deny
```

Not every authorization engine supports explicit deny or uses the same rule-combining algorithm. If an engine only supports allow relations, express prohibitions via appropriate policy conditions and **never assume deny-overrides works automatically**.

### Classification and clearance

`restricted` documents may require approved clearance even for the owner. `tenant_admin` does not bypass this rule. For example:

| Principal | Document classification | Principal clearance | `read-content` action |
| --- | --- | --- | --- |
| Alice owner | internal | internal | May Permit |
| Alice owner | restricted | internal | Deny |
| Alice owner | restricted | restricted | May Permit if not denied |
| Minh tenant admin, no ACL | internal | restricted | **Deny** for content |
| Minh tenant admin, granted read ACL | restricted | restricted | May Permit via ACL |

Clearance is an attribute from a verified identity/governance workflow; never accept `clearance="restricted"` from request bodies. The table does not imply checking clearance alone suffices: resource, role/owner, ACL, state, and context must still hold.

### Break-glass may exist, yet must remain separate

Some products require **emergency access** for incident response or legal orders. Never implement `if (isPlatformAdmin) return true`. Instead, build an **explicit action/capability** with justification, resource/tenant scope, expiration, step-up authentication, risk-based approval, alerting, and tamper-resistant auditing.

"Break-glass" applies strictly when exceptional conditions are verified. It does not automatically override laws, contracts, privacy terms, or compliance processes.

## 8. Administrative permissions must have explicit scope

A principal may hold multiple assignments simultaneously:

```text
user:minh
  role = tenant_admin@org_a
  role = viewer@org_b
  role = project_owner@org_a/project_7
```

When handling `doc_b1` in `org_b`, the server must select **`org_b` membership** rather than picking the highest role from a flat list. `tenant_admin@org_a` cannot transfer owners of `org_b` documents.

### Questions every admin role must answer

1. Is this admin scoped to **tenant, project, department, resource**, or global platform?
2. Which actions are allowed: member management, restore, billing, sharing, export, auditing, policy updates?
3. Are there constraints on object types, classifications, or states?
4. How far can the admin modify roles? Can they self-escalate?
5. Are MFA, dual approval, or a support ticket required?
6. How do admin rights expire or get revoked; how are caches handled?
7. Which metadata may be read while operating without **reading content**?

A `tenant_admin` string in an HR table does not answer any of these questions by itself.

## 9. Ownership has no effect outside the tenant

Suppose Alice once owned a document in `org_a`. Alice's account leaves the tenant, yet `ownerId` on the record was not updated.

**Under the illustrative policy, Alice loses read/update access** because active membership in the tenant is mandatory, even though the old owner reference remains.

```text
resource.tenantId = org_a
resource.ownerId  = alice
membership(alice, org_a).active = false

isOwner = true
tenantMembershipActive = false
=> Deny
```

If a product genuinely lets external users read shared data, build a dedicated **cross-tenant grant** with audience, expiry, actions, and revocation. Never make exceptions by removing tenant checks for all owners.

### Platform operator is not "owner of every tenant"

An operator may hold `tenant:suspend` or `tenant:restore-backup` without holding `document:read-content`. Hosting customer data and operating storage does not grant operators plaintext read rights to every document.

To support data-access troubleshooting, design an **approved support workflow** separated from routine ops permissions and never spanning all tenants.

## 10. TypeScript example: policy separating owner and admin

This is a **hypothetical teaching policy**, not a drop-in model for every product. The system:

- Loads document, owner, tenant, and state from the server repository.
- Loads the actor's membership **in the document's real tenant**; missing membership differs from PIP errors.
- Uses a complete list of direct grants including explicit denies; owner comes from `document.ownerId`.
- Applies `internal/restricted` clearance to `read-content` and `update-content`.
- Allows tenant admins only `read-metadata`, `restore`, and `transfer-owner` under state rules; admins **hold no automatic content rights**.
- Owners can read/update/archive active documents if ABAC passes; share applies only to `internal` documents.
- `delete-permanent` requires a separate workflow, never Permitted here.

### Data types

```ts
type Action =
  | "document:read-metadata"
  | "document:read-content"
  | "document:update-content"
  | "document:share"
  | "document:archive"
  | "document:restore"
  | "document:transfer-owner"
  | "document:delete-permanent";

type Role = "viewer" | "editor" | "tenant_admin";
type Clearance = "internal" | "restricted";

type Actor = {
  id: string;
  active: boolean;
};

type Membership = {
  principalId: string;
  tenantId: string;
  role: Role;
  clearance: Clearance;
  active: boolean;
  authzVersion: number;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string | null;
  state: "active" | "archived";
  classification: Clearance;
  authzVersion: number;
};

type ObjectGrant = {
  resourceId: string;
  tenantId: string;
  granteeId: string;
  action: Action;
  effect: "allow" | "deny";
  revoked: boolean;
  expiresAtMs: number | null;
};

type Lookup<T> =
  | { kind: "found"; value: T }
  | { kind: "not_found" }
  | { kind: "unavailable" };

type GrantSnapshot =
  | { kind: "complete"; entries: readonly ObjectGrant[]; version: string }
  | { kind: "unavailable" };

type Decision =
  | { effect: "Permit"; reason: "OWNER" | "OBJECT_GRANT" | "TENANT_ADMIN" }
  | { effect: "Deny"; reason:
      "INACTIVE_OR_WRONG_TENANT" | "RESTRICTED_OR_STATE" |
      "EXPLICIT_DENY" | "NOT_AUTHORIZED" | "WORKFLOW_REQUIRED" }
  | { effect: "Indeterminate"; reason: "AUTHZ_FACTS_UNAVAILABLE" };
```

**Trust boundary assumption:** TypeScript types **do not validate at runtime**. `Actor` must be server-authenticated, `Membership` must come from the membership service, `Document` from the repository, and `GrantSnapshot.kind="complete"` is meaningful only if the PIP truly fetched **every relevant grant** within consistent scope and version. Never construct these objects from `request.body`.

### Decision function

```ts
function decideDocumentAction(
  actor: Actor,
  action: Action,
  doc: Document,
  membership: Lookup<Membership>,
  grants: GrantSnapshot,
  nowMs: number
): Decision {
  if (!actor.active || !actor.id || !doc.id || !doc.tenantId) {
    return { effect: "Deny", reason: "INACTIVE_OR_WRONG_TENANT" };
  }
  if (membership.kind === "unavailable" || grants.kind === "unavailable") {
    return { effect: "Indeterminate", reason: "AUTHZ_FACTS_UNAVAILABLE" };
  }
  if (membership.kind === "not_found") {
    return { effect: "Deny", reason: "INACTIVE_OR_WRONG_TENANT" };
  }

  const m = membership.value;
  if (!m.active || m.principalId !== actor.id ||
      m.tenantId !== doc.tenantId) {
    return { effect: "Deny", reason: "INACTIVE_OR_WRONG_TENANT" };
  }
  // Detect ACL snapshots mixing resources or tenants.
  if (grants.entries.some(g =>
    g.tenantId !== doc.tenantId || g.resourceId !== doc.id
  )) {
    return { effect: "Indeterminate", reason: "AUTHZ_FACTS_UNAVAILABLE" };
  }

  const applicable = grants.entries.filter(g =>
    g.granteeId === actor.id &&
    g.action === action &&
    !g.revoked &&
    (g.expiresAtMs === null || nowMs < g.expiresAtMs)
  );
  if (applicable.some(g => g.effect === "deny")) {
    return { effect: "Deny", reason: "EXPLICIT_DENY" };
  }

  const isOwner = doc.ownerId !== null && doc.ownerId === actor.id;
  const isTenantAdmin = m.role === "tenant_admin";
  const hasDirectAllow = applicable.some(g => g.effect === "allow");
  const canUseRestricted =
    doc.classification !== "restricted" || m.clearance === "restricted";

  // Must go through a separate workflow; never inferred from owner/admin.
  if (action === "document:delete-permanent") {
    return { effect: "Deny", reason: "WORKFLOW_REQUIRED" };
  }

  if (action === "document:read-metadata") {
    if (isOwner) return { effect: "Permit", reason: "OWNER" };
    if (isTenantAdmin) return { effect: "Permit", reason: "TENANT_ADMIN" };
    if (hasDirectAllow) return { effect: "Permit", reason: "OBJECT_GRANT" };
    return { effect: "Deny", reason: "NOT_AUTHORIZED" };
  }

  if (action === "document:restore") {
    if (doc.state !== "archived") {
      return { effect: "Deny", reason: "RESTRICTED_OR_STATE" };
    }
    return isTenantAdmin
      ? { effect: "Permit", reason: "TENANT_ADMIN" }
      : { effect: "Deny", reason: "NOT_AUTHORIZED" };
  }

  // Subsequent operations apply only to active documents.
  if (doc.state !== "active") {
    return { effect: "Deny", reason: "RESTRICTED_OR_STATE" };
  }

  if (action === "document:transfer-owner") {
    // Excludes target-owner/workflow checks; PEP must verify additionally.
    return isTenantAdmin
      ? { effect: "Permit", reason: "TENANT_ADMIN" }
      : { effect: "Deny", reason: "NOT_AUTHORIZED" };
  }

  if (action === "document:read-content" ||
      action === "document:update-content") {
    if (!canUseRestricted) {
      return { effect: "Deny", reason: "RESTRICTED_OR_STATE" };
    }
    if (isOwner) return { effect: "Permit", reason: "OWNER" };
    if (hasDirectAllow &&
        (action === "document:read-content" ||
         m.role === "editor" || m.role === "tenant_admin")) {
      return { effect: "Permit", reason: "OBJECT_GRANT" };
    }
    return { effect: "Deny", reason: "NOT_AUTHORIZED" };
  }

  if (action === "document:share") {
    if (doc.classification !== "internal") {
      return { effect: "Deny", reason: "RESTRICTED_OR_STATE" };
    }
    return isOwner
      ? { effect: "Permit", reason: "OWNER" }
      : { effect: "Deny", reason: "NOT_AUTHORIZED" };
  }

  if (action === "document:archive") {
    return isOwner
      ? { effect: "Permit", reason: "OWNER" }
      : { effect: "Deny", reason: "NOT_AUTHORIZED" };
  }

  // No default Permit branch for new actions.
  return { effect: "Deny", reason: "NOT_AUTHORIZED" };
}
```

### Reading outcomes from the example

| Actor and state | Action | Expected outcome |
| --- | --- | --- |
| Alice owns internal `doc_42`, active member of A | `read-content` | `Permit: OWNER` if no deny |
| Minh admin in A, non-owner/no ACL on `doc_42` | `read-metadata` | `Permit: TENANT_ADMIN` |
| Minh admin in A, non-owner/no ACL on `doc_42` | `read-content` | `Deny` |
| Minh admin in A, holds read-content grant on doc | `read-content` | `Permit: OBJECT_GRANT` if clearance suffices |
| Alice owns restricted doc, internal clearance | `read-content` | `Deny` due to clearance |
| Alice active owner, membership in A disabled | `update-content` | `Deny` |
| Admin of `org_a`, doc in `org_b` | `transfer-owner` | `Deny` |
| Minh admin in A, archived doc in A | `restore` | `Permit` if no deny |
| Alice owner, archived doc in A | `restore` | `Deny` per policy |
| Alice owner, internal doc in A | `delete-permanent` | `Deny: WORKFLOW_REQUIRED` |
| Minh admin in A, internal doc in A | `delete-permanent` | `Deny: WORKFLOW_REQUIRED` |
| Alice owner with explicit deny on `read-content` | `read-content` | `Deny` under deny-overrides |
| PIP fails fetching membership or grants | Any action | `Indeterminate`; PEP refuses execution |

**Limitations to state explicitly:** the function evaluates only **direct user grants**, omitting group/parent-folder grants, co-owners, delegations, or cross-tenant shares. If a product uses those relationships, PIP/PDP must evaluate them fully; never deploy a simplified model and claim it covers ReBAC. The function also omits legal holds, MFA, session expiry, approval workflows, and service owners; add appropriate policy/guards for those.

**Freshness:** `grants.kind="complete"` and `membership.kind="found"` do not remain current forever. Use revisions, expirations, and consistency models; owner/role mutations can invalidate prior evaluations immediately.

## 11. Server-side PEP enforcement: avoid generic `isOwner || isAdmin`

Suppose the API defines:

```text
GET  /documents/:id/content         -> document:read-content
GET  /documents/:id/metadata        -> document:read-metadata
PATCH /documents/:id/content        -> document:update-content
POST /documents/:id/transfer-owner  -> document:transfer-owner
POST /documents/:id/restore         -> document:restore
```

Each route must bind a **fixed server-side action**, never reading `action` from the request body. The PEP loads the real object, tenant, owner, and evidence prior to executing:

```ts
// Pseudocode; Request, Reply, repositories, and PDP are app-defined.
async function readDocumentContent(req: Request, reply: Reply) {
  const requestId = newTrustedRequestId();
  const principal = await authenticateRequest(req);
  if (!principal) {
    return reply.status(401).send({ error: "UNAUTHENTICATED", requestId });
  }

  const docId = parseDocumentId(req.params.id);
  if (!docId) {
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  // Example assumes globally unique document IDs.
  // When IDs are tenant-scoped only, key by (tenantId, docId).
  let doc: Document | null;
  let m: Lookup<Membership>;
  let acl: GrantSnapshot;
  try {
    doc = await documents.loadTrustedById(docId);
    if (!doc) {
      return reply.status(404).send({ error: "NOT_FOUND", requestId });
    }
    m = await memberships.forPrincipalAndTenant(principal.id, doc.tenantId);
    acl = await grants.loadCompleteForObject(doc.tenantId, doc.id);
  } catch {
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }

  const decision = decideDocumentAction(
    principal, "document:read-content", doc, m, acl, Date.now()
  );
  await auditAuthorization({
    requestId, principalId: principal.id,
    action: "document:read-content",
    tenantId: doc.tenantId, resourceId: doc.id,
    effect: decision.effect, reason: decision.reason
  });

  if (decision.effect === "Indeterminate") {
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }
  if (decision.effect !== "Permit") {
    // Conceal private objects when required by policy.
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  reply.header("Cache-Control", "no-store");
  return reply.status(200).send({
    data: await documents.loadAuthorizedContent(doc.id, doc.tenantId),
    requestId
  });
}
```

This is **architectural pseudocode**, not standalone production code. A production route must ensure `documents.loadAuthorizedContent` returns the **exact document and tenant**, handle audit/DB errors safely, and avoid returning unauthorized fields. If strict revocation consistency is required, tie content loading to a snapshot/guard or revalidate right before responding.

**Never write this:**

```ts
// WRONG: the same check reused across every action!
if (document.ownerId === actor.id || actor.isAdmin) {
  return purgeOrShareOrRead(document);
}
```

For `document:delete-permanent`, section 10 grants permission to neither plain owners nor tenant admins. Substituting an `isAdmin` check for an action-specific decision causes **Broken Function Level Authorization (BFLA)**.

## 12. Owner transfer: workflow requires both source and destination validation

**Transfer ownership** is a high-impact operation: one person loses owner rights, another gains them, altering read/edit/share access and cached decisions.

Suppose Minh (`tenant_admin` of `org_a`) transfers `doc_42` from Alice to Lan when Alice leaves:

```text
POST /documents/doc_42/transfer-owner
{
  "newOwnerId": "user_lan"
}
```

`newOwnerId` is merely a **proposed parameter**, not proof Lan is eligible. The server must check:

1. Actor is authenticated and holds `document:transfer-owner` on **`doc_42` in the real tenant**.
2. Document, current owner, and tenant come from trusted sources; never trust `oldOwnerId` in body.
3. New owner is a valid, active principal with eligible membership in the **same tenant**, or handled via a dedicated cross-tenant flow if supported.
4. Document is not locked by retention/legal hold/workflow; transfer violates neither classification nor separation of duties.
5. Recipient confirmation/acceptance or approval exists when mandated by policy.
6. Write uses proper transactions/versions/locks; recheck permissions and current owner prior to commit.
7. Update relations/grants, audits, outbox, and cache invalidation consistently; never let old owners retain cached access past revocation SLAs.
8. Responses never disclose cross-tenant details to unauthorized actors.

### Do not let every owner unilaterally choose any successor

An application may permit owners to transfer documents under approved rules. That is a separately defined **transfer permission**, never automatically derived from `document:update-content`. Likewise, a tenant admin permitted to transfer ownership does not automatically gain content-read or arbitrary ACL-editing powers.

### Transaction sequence diagram

```mermaid
sequenceDiagram
    participant A as Tenant admin
    participant E as PEP / Service
    participant T as Transaction DB
    participant P as PDP / PIP
    participant O as Audit / Outbox
    A->>E: POST transfer-owner doc_42 -> Lan
    E->>E: Authenticate actor, validate IDs
    E->>T: Read/lock document, tenant, current owner
    E->>P: Check actor action + target owner eligibility
    P-->>E: Permit / Deny / Indeterminate
    alt Permit and guards still hold
      E->>T: Update owner relation/version
      E->>O: Record audit + invalidate in same commit pattern
      T-->>E: Commit
      E-->>A: Success
    else Not Permit or conflict
      E-->>A: Refuse execution, safe error
    end
```

Audits/outbox must be persisted or reliably emitted according to the system's transactional design; never emit an "owner changed" event and then roll back the database.

## 13. SQL and TOCTOU in owner updates

An **illustrative** query binding version and tenant:

```sql
UPDATE documents
SET owner_id = :verified_new_owner_id,
    authz_version = authz_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :document_id
  AND tenant_id = :verified_tenant_id
  AND owner_id IS NOT DISTINCT FROM :expected_old_owner_id
  AND authz_version = :expected_version
  AND state = 'active'
RETURNING id, tenant_id, owner_id, authz_version;
```

This query **cannot authorize on its own**. Policies must verify tenant admin rights, recipient membership, status, and workflow obligations. `verified_tenant_id` and `verified_new_owner_id` must originate from server-verified steps, never raw client permissions.

**TOCTOU:** if the admin role is revoked after `Permit` or the recipient leaves the tenant before commit, checking `documents.authz_version` alone will miss it. Options include:

- Transactions/locking with consistent snapshots across documents and related permission tables.
- Version/consistency tokens for memberships/ACLs/owners enforced at commit time.
- Re-evaluating right before commit combined with strong DB isolation.
- Bounded lifetimes for decisions/capabilities with defined revocation mechanisms.

For applications spanning asynchronous services, specify **acceptable consistency guarantees and revocation lag**, rather than claiming a generic "recheck" while leaving a race window open.

## 14. Sharing, delegation, and ownership

**Sharing** is not **transferring ownership**:

```text
document:doc_42
  owner = alice

Grant:
  grantee = lan
  action = document:read-content
  scope = doc_42
  expiresAt = controlled timestamp

After share:
  owner remains alice
  Lan gets read-content within grant bounds
  Lan does not gain update/share/transfer-owner
```

Share grants require an authorized issuer, grantee, action, resource, tenant, expiry, and revocability. Never assume "granted read share" means "allowed to re-share" or "holds ownership".

### Delegated administrator

A tenant admin may delegate `member:invite` to an HR specialist for seven days. That is a **scoped, time-bounded action grant**, not data ownership or blanket admin rights. When delegating privileges, block self-escalation, unbounded re-delegation, and granting above the delegator's ceiling.

### Cross-tenant sharing

If Alice in `org_a` is shared a document from `org_b`, **never turn that exception into admin membership or ownership across `org_b`**. Enforce grants per exact action/object, and distinguish content read from changing owners or migrating resources across tenants.

## 15. When owner is absent, disabled, or the resource is "orphaned"

A document may:

- Lack an owner (`ownerId=null`) due to service creation or unassigned creation.
- Have a disabled, deleted, or departed owner.
- Have a replaced service account owner.
- Have co-owners with unclear governance rules.
- Reference a nonexistent owner ID due to data corruption.

**Never** turn `ownerId=null` into "every tenant admin is owner" or "everyone can read". Handle via a **controlled owner-reassignment workflow** with authorization, eligible recipients, and auditing.

### Illustrative orphaned-object workflow

1. Service detects an invalid owner and **flags it for review**.
2. Tenant admin holding `document:transfer-owner` or an authorized stewardship group is notified.
3. Server verifies object tenant, workflow/legal hold, candidate owner, and actor permission.
4. Update owner relation inside a version-guarded transaction.
5. Invalidate caches and update relationship indexes/ACLs if design requires.
6. Audit proposer, approver, old/new owner, and commit outcome.

When data is encrypted with owner-specific keys, transfer may require **re-keying or a dedicated recovery workflow**. Changing `ownerId` does not automatically let the recipient decrypt encrypted contents, nor do admins automatically hold decryption keys.

## 16. Admin is a privileged actor: auditing and privacy

Administrative privileges must be governed as a **dedicated risk**, especially for actions like:

- Transferring ownership of sensitive documents.
- Granting admin roles, editing policies, or weakening MFA requirements.
- Restoring/deleting documents under retention bounds.
- Running bulk exports or unlocking data.
- Using support/break-glass mechanisms.

Illustrative audit event:

```json
{
  "requestId": "req_1027",
  "actorId": "user_minh",
  "actorRoleScope": "tenant_admin@org_a",
  "action": "document:transfer-owner",
  "resourceId": "doc_42",
  "resourceTenantId": "org_a",
  "oldOwnerId": "user_alice",
  "newOwnerId": "user_lan",
  "policyVersion": "ownership-v3",
  "decisionEffect": "Permit",
  "enforcementOutcome": "COMMITTED",
  "reasonCode": "APPROVED_TRANSFER"
}
```

Audits must separate **PDP decisions** from **actual outcomes**: `Permit` does not mean DB committed. Record membership/grant versions when needed for explainability; restrict log access by tenant and duty. Never log access tokens, cookies, secrets, document contents, or unnecessary PII.

### Prevent admins from deleting their own history

If an admin can transfer owners or use break-glass while also deleting audit logs, traceability collapses. Separate operational roles from log/retention management, using append-only storage or equivalent compliance controls.

## 17. Responses, caches, and permission transition timing

Owner/admin rights change over time:

- Alice transfers ownership to Lan.
- Minh's `tenant_admin@org_a` is revoked.
- Document migrates across tenants under an authorized workflow.
- An ACL deny is added or a read grant is revoked.
- Policy changes how ownership applies to `restricted` data.
- Resource is archived or restored.

Therefore, **decision caches** should account for principal, action, resource ID/type, **real tenant**, owner/grant/role version, policy version, and context/expiry. Alice's old `Permit` must not outlive committed revocation-latency bounds after transfer.

### Response data also has separate permissions

- `GET /documents/:id/metadata` may let a tenant admin view minimal name and state.
- `GET /documents/:id/content` requires dedicated content access.
- `GET /documents/:id/acl`, owner email, classification, or audits may need distinct action/field permissions.
- Search, lists, counts, exports, thumbnails, and file downloads must enforce matching permissions; metadata read never implies content download.

Caches/CDNs for private content must never serve an old owner's cached response to an admin or another user. `Cache-Control: no-store` is a solid choice for sensitive APIs, paired with key/permission guards and invalidation. Cache headers never replace server-side authorization.

### Async jobs and ongoing execution

If a tenant admin queues a bulk transfer and then loses permissions before workers run, workers require **execution rules**: re-evaluate permissions or enforce scoped/expiring/revocable capabilities. A `202 Accepted` response is not a permanent license to alter ownership across all documents.

## 18. Owner versus administrator test matrix

Create at least two tenants and resources with distinct owners, `internal`/`restricted` documents, an archived document, and allow/deny grants. Test across multiple roles; **never** test solely with admin accounts.

| # | Scenario | Expected under sample policy |
| --- | --- | --- |
| 1 | Alice active owner, member of A, reads internal content | Permit if no deny |
| 2 | Minh tenant admin A (non-owner/no ACL), reads internal metadata in A | Permit |
| 3 | Minh tenant admin A (non-owner/no ACL), reads internal content in A | Deny |
| 4 | Minh admin A holds `read-content` grant on doc A | May Permit |
| 5 | Alice owns restricted doc yet holds internal clearance | Deny `read-content` |
| 6 | Alice owns restricted doc and holds restricted clearance | May Permit if no deny |
| 7 | Minh admin A holds restricted clearance yet lacks ACL/owner | Deny `read-content` |
| 8 | Alice owner has explicit deny on `read-content` | Deny |
| 9 | Minh admin A has explicit deny on `transfer-owner` | Deny |
| 10 | Alice is creator, yet owner transferred to Lan | Alice no longer holds owner rights |
| 11 | Alice owns doc A, membership in A inactive | Deny |
| 12 | Minh admin A calls restore on doc B | Deny due to tenant mismatch |
| 13 | Minh admin A restores archived doc A | May Permit |
| 14 | Alice owns archived doc A and self-restores | Deny per policy |
| 15 | Alice owns active doc A and archives it | May Permit |
| 16 | Minh admin A (non-owner) archives doc A | Deny per policy |
| 17 | Alice owner calls `delete-permanent` | Deny; requires dedicated workflow |
| 18 | Minh admin A calls `delete-permanent` | Deny; requires dedicated workflow |
| 19 | Alice owns internal doc, shares read with Lan | Permit if recipient eligible |
| 20 | Alice shares restricted doc arbitrarily | Deny per policy |
| 21 | Lan receives read share, calls update/share | Deny unless grant includes those actions |
| 22 | Alice owner alters `tenantId` in regular PATCH | Tenant unchanged |
| 23 | Minh admin A transfers doc A to out-of-tenant principal | Deny, no commit |
| 24 | Minh admin A transfers doc A to eligible Lan in A | May Permit via workflow/guards |
| 25 | Minh admin A loses role before transfer commits | Refuse unauthorized commit |
| 26 | Former owner Alice hits cached Permit post-transfer | Refuse past revocation window |
| 27 | User sends `isAdmin=true` or `ownerId=me` | Grants no permissions |
| 28 | PIP times out fetching owner/membership/ACL | Indeterminate; PEP refuses execution |
| 29 | Doc has `ownerId=null` | Never treat as public or all-admin-owned |
| 30 | Alice holds owner role on project A; doc B is outside project | No rights inferred from project A |
| 31 | Minh admin in A, viewer in B, calls update on doc B | Cannot use A's admin to escalate in B |
| 32 | Platform operator exports customer A's content | Not Permitted by default |
| 33 | Break-glass missing justification or approval | Refuses access per workflow |
| 34 | `read-metadata` API also returns `content`/ACL | Test catches field-level leak |
| 35 | `GET /documents` count includes unauthorized private docs | Test catches metadata leak |
| 36 | Transfer owner to disabled user with valid ID | Deny |
| 37 | Transfer job queued before actor revocation | Worker enforces execute/revoke rules |
| 38 | Successful transfer audit logs old/new owner and outcome | Minimal evidence, zero data leaks |
| 39 | Server returns `403` yet DB owner changed | Test fails: unauthorized side effect |
| 40 | ACL and owner change concurrently before commit | Transaction/guard blocks stale write |

### Illustrative integration tests

```ts
// Test runner pseudocode; not a standalone runnable script.
test("tenant admin cannot read content solely because admin", async () => {
  const response = await api.get("/documents/doc_42/content", {
    as: "minh_admin_org_a"
  });
  expect([403, 404]).toContain(response.status);
  expect(JSON.stringify(response.body)).not.toContain(
    "PRIVATE_CONTENT_MARKER"
  );
});

test("transfer requires admin action and eligible recipient", async () => {
  const before = await testDb.readDocumentAsFixtureAdmin("org_a", "doc_42");

  const response = await api.post(
    "/documents/doc_42/transfer-owner",
    { newOwnerId: "user_of_org_b" },
    { as: "minh_admin_org_a" }
  );

  expect([403, 404, 422]).toContain(response.status);
  const after = await testDb.readDocumentAsFixtureAdmin("org_a", "doc_42");
  expect(after.ownerId).toBe(before.ownerId);
  expect(after.authzVersion).toBe(before.authzVersion);
});
```

Include **positive controls**: e.g., owner Alice reading her internal document and eligible admin Minh completing a valid transfer in the fixture. If every request fails because the API isn't running, negative tests pass falsely. Assert **zero DB mutations, jobs, outbox rows, webhooks, or notifications** when requests are unauthorized.

## 19. Case studies

**Scenario A — Admin and confidential documents.** Minh is `tenant_admin@org_a`; Alice owns a restricted document in `org_a`. Must Minh read the content to reassign stewardship when Alice leaves?

**Answer:** Not by default. Policy can let Minh transfer ownership via metadata/workflows without granting content access. If business operations genuinely require reading content, require a separate audited action, approval, clearance, or break-glass flow.

**Scenario B — Creator differs from owner.** Alice creates `doc_42`, then ownership transfers to Lan. `PATCH /documents/doc_42` still checks `createdBy=alice`. What is wrong?

**Answer:** `createdBy` is creation history, not current ownership. The server must check current `ownerId`/relationship snapshot and ACLs; Alice's permissions may have terminated.

**Scenario C — Owner leaves tenant.** Alice remains listed as owner in DB while her `org_a` membership is disabled. Should Alice still read the document via `ownerId`?

**Answer:** No under the illustrative policy, because active same-tenant membership is mandatory. Use an authorized administrative reassignment workflow.

**Scenario D — Multi-tenant admin.** Minh is admin in `org_a` and viewer in `org_b`. Can Minh transfer ownership of an `org_b` document?

**Answer:** No. Check `document:transfer-owner` **in the document's real tenant (`org_b`)**, never borrowing Minh's stronger role from another tenant.

**Scenario E — Does a share become ownership?** Lan holds `document:read-content` on Alice's document and invokes `document:share` to invite others. Allowed?

**Answer:** Not automatically. Read access never implies share, update, or ownership. Delegable sharing requires separate permission, delegation ceilings, scopes, expiry, and auditing.

**Scenario F — Mutating before denying.** Backend updates `ownerId` to Lan and then calls PDP; PDP returns Deny and API responds `403`. Tests only assert status. Is it safe?

**Answer:** No. An unauthorized side effect already occurred. Evaluate before writing with transactions/guards, then assert owner, ACL/version, outbox/jobs **before–after**, not just HTTP status.

**Scenario G — Owner wants permanent deletion.** Alice owns a contract under mandatory retention; the UI shows a Delete button. Should it Permit because she is owner?

**Answer:** No. Ownership never overrides retention or legal holds. Permanent deletion requires a dedicated action and workflow; UI is just presentation, while server-side PEP enforces.

## 20. Implementation checklist

- [ ] Load `ownerId`/owner relations from trusted repositories/graphs, never from clients.
- [ ] Distinguish `createdBy`, `assigneeId`, `tenant owner`, `data steward`, and object owner.
- [ ] Declare owner permissions **per action**, with zero catch-all `isOwner` checks.
- [ ] Scope admin roles strictly by tenant/project/platform and specific actions.
- [ ] Prevent admins from reading private/restricted content or crossing tenants by default.
- [ ] Enforce active membership, real tenant, object state, and ABAC for both owners and admins.
- [ ] Document explicit deny/allow precedence, classification/clearance, and exceptions.
- [ ] Give owner transfers dedicated actions, scope, eligible recipients, approvals if needed, and transactions.
- [ ] Keep tenant migration, owner change, share grants, and permanent deletion as separate workflows.
- [ ] Safely handle orphaned owners, departed owners, and co-owners/group owners.
- [ ] Ensure PIP/PDP timeouts, missing owners, or missing ACLs never turn into `Permit`.
- [ ] Invalidate/guard decision caches on revocations, role changes, and transfers within SLAs.
- [ ] Enforce field-level permissions across read/metadata/content/audit DTOs.
- [ ] Enforce strict scope, expiration, strong auth, approval, and independent audits for break-glass/support.
- [ ] Test owners, non-owner admins, multi-tenant admins, wrong-tenant recipients, and concurrency.
- [ ] On Deny, verify **zero DB mutations, jobs, outbox rows, or data leaks**.

## 21. Conclusion

**Owner versus administrator** separates two **fundamentally different** authority sources: an owner binds to **a specific resource**, whereas an administrator binds to **a governance function and scope**. An owner may read/edit documents without granting roles; a tenant admin may manage staff, restore, or transfer owners without reading private content. Even when one person is both owner and admin, decisions must still evaluate exact **action, tenant, state, ACL, classification, and context**.

Secure design requires explicit policies, trusted owner/membership sources, **server-side PEPs**, dedicated transfer/delegation workflows, TOCTOU-safe transactions, cache/revocation handling, auditing, and negative tests. Never treat an `admin` role name, an `isOwner` flag, or a creator ID as a license to bypass **least privilege**, **deny by default**, object-level permissions, or **tenant isolation**.
