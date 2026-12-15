# Parent-child relationship — Parent–child relationships in ReBAC authorization

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, authorization answers: which **subject** may perform which **action** on which **resource**, under which **context**. The **Parent-child relationship** lesson in the **Relationship-based** chapter focuses on a pattern common in real-world applications: permissions derived from **relationships between a parent object and a child object**.

For example, folder `folder_5` contains document `doc_17`. If the QA group has permission to view documents under that folder, QA members may be permitted to read `doc_17` **without needing a separate ACL on every document**. However, the system may derive this permission only when **policy allows inheritance**, parent–child relationships and memberships are loaded from trusted sources, tenant boundaries match, and no active deny rule overrides it.

> **Core idea:** a `child → parent` relationship does not automatically mean "the child inherits all permissions of the parent". It is merely a **fact** for the Policy Decision Point (PDP) to evaluate explicitly modeled permissions, following the exact relationship paths, scopes, and policy combining order.

## 1. What is a parent-child relationship?

A **parent-child relationship** is a directed edge in the resource model: **child belongs to parent**, **child resides in parent folder**, **comment belongs to document**, **task belongs to project**, or **invoice line belongs to invoice**.

Objects can form a tree or a graph:

```mermaid
flowchart TD
    T["Tenant org_a"] --> P["Project p_7"]
    P --> F1["Folder f_5"]
    F1 --> F2["Folder f_6"]
    F2 --> D1["Document doc_17"]
    F2 --> D2["Document doc_18"]
    D1 --> C1["Comment comment_9"]
    QA["Group QA"] -. "viewer of f_5" .-> F1
    Minh["Minh"] -. "member of QA" .-> QA
```

In this model:

- `doc_17.parent = folder:f_6` is a **structural relationship**.
- `folder:f_6.parent = folder:f_5` allows walking from the document to ancestors.
- `group:qa.viewer_of = folder:f_5` is a **permission-granting relationship**.
- `user:minh.member_of = group:qa` is a **subject relationship**.
- Minh's permission to read `doc_17` arises only if a rule **allows reading child documents via an ancestor folder's viewer**, alongside other conditions.

Parent–child relationships may be stored via foreign keys, a `parent_of` edge table, a graph store, or tuples in an authorization service. **How they are stored does not automatically define authorization semantics.**

### Examples of parent–child pairs

| Parent | Child | Permission potentially derived if policy allows | What must not be assumed by default |
| --- | --- | --- | --- |
| Project | Folder | Project viewer may view folder names | Project viewer can delete any folder |
| Folder | Document | Folder viewer may read child document contents | Read permission equals edit/share permission |
| Document | Comment | Document viewer may view ordinary comments | Viewer can edit another person's comment |
| Organization / Tenant | Project | Tenant membership can be a prerequisite to access projects | Tenant member can view every private project |
| Invoice | Invoice line | Invoice viewer may view permitted line items | Viewer can change prices/taxes |

**Do not confuse structural relationships with authorization relationships.** A document residing in a project does not mean every project member can edit that document; derivation rules must be part of an approved policy.

## 2. ReBAC compared to RBAC, ABAC, and direct ACLs

**ReBAC (Relationship-Based Access Control)** decides permissions based on relationships between subjects and resources, or among resources themselves.

| Model | Typical basis | For `doc_17` |
| --- | --- | --- |
| **RBAC** | Role assigned within a scope | `editor@project_p7` may be required for update rights |
| **ABAC** | Subject/resource/environment attributes | `classification=internal` and fresh MFA |
| **Direct ACL** | Grant attached to an object | `user:lan can_read doc_17` |
| **ReBAC** | Policy-recognized relationship path | Minh is in QA; QA can view parent folder; doc_17 is a descendant of folder |

Real-world systems usually **combine** models: roles constrain actions; ReBAC/ACLs identify **which objects**; ABAC checks resource state and context; tenants bound scope. There is no need to pick one model exclusively.

### Reading relationships is not the same as reading permissions

```text
FACTS (relationship evidence):
  document:doc_17 parent folder:f_6
  folder:f_6 parent folder:f_5
  group:qa viewer folder:f_5
  user:minh member group:qa

POLICY (defined separately):
  can_read(document) =
      directly_allowed(document)
      OR can_view_ancestor_folder(document)
      provided actor, tenant, resource, and context are all valid

DECISION:
  subject=minh, action=document:read, resource=doc_17
  => Permit / Deny / NotApplicable / Indeterminate
```

If the `group:qa viewer folder:f_5` relationship is revoked or `doc_17` is moved to another folder, the decision can change even though the document ID and Minh's role remain unchanged.

## 3. Explicitly defining the inheritance mechanism

Before writing code, answer five questions:

1. **Which actions are inherited?** For example, only `document:read`, while `document:update`, `document:delete`, and `document:share` require direct grants.
2. **How far does inheritance reach?** Direct children only or all descendants?
3. **Who receives it?** Direct users, group members, roles assigned at parent, or owner relations?
4. **How are conflicts resolved?** `allow` at parent and `deny` at child; `deny` at parent and `allow` at child — which wins?
5. **What are the security bounds?** Can it cross tenants, switch resource types, enter `restricted` areas, cross unverified edges, or traverse deleted/archived resources?

### An illustrative policy throughout the lesson

A multi-tenant document app chooses the following **assumed** rules:

- Each document/folder has **at most one parent** and shares the same tenant across the entire parent–child tree.
- The actor must be authenticated, active, and hold active membership in the document's **real tenant**.
- `document:read` may be **allowed** via a direct grant on the document, an owner relationship, or a `read` grant on an ancestor folder with `descendants` scope.
- An active `deny` grant on the document itself or inherited from an ancestor folder with `descendants` scope **takes precedence over allow** (*deny-overrides* in this example).
- `document:update`, `document:delete`, and `document:share` **are not inherited** from folder `read` permissions; they have separate policies/actions.
- An `archived`/inactive parent resource or an incompletely verified ancestor path cannot be used to grant access.
- Group memberships, ACLs, parent links, tenants, and policies must all come from **trusted server sources** with appropriate freshness.

This **is not the default behavior of every ReBAC system**. Some products do not support explicit deny, some let owners override deny, or let folder editors edit all child documents. Such choices are safe only when consistently defined, tested, and audited.

### Action inheritance table for the example

| Base permission on folder | Child object | Outcome under assumed policy |
| --- | --- | --- |
| `read` with `scope=descendants` | Direct document | Can inherit `document:read` |
| `read` with `scope=descendants` | Multi-level nested document | Can inherit `document:read` |
| `read` with `scope=self` | Child document | Not inherited |
| `update` on folder | Child document | Does not derive `document:update` |
| `share` on folder | Child document | Does not derive `document:share` |
| `deny read`, `scope=descendants` | Child document | Read blocked per deny-overrides |
| `read` on tenant A folder | Tenant B document | Not inherited; out-of-scope relationship |

## 4. Direct inheritance vs. transitive inheritance

**Single-level inheritance** applies grants only from the immediate parent to the child. **Transitive inheritance** allows walking across multiple parent levels:

```text
folder f_1  (allow read descendants for group QA)
  -> folder f_2
       -> folder f_3
            -> document doc_17
```

If policy uses `descendants` and parent–child edges are valid, a grant at `f_1` can apply to `doc_17`. If policy allows only `directChildren`, derivation through `f_2` and `f_3` must be blocked. Having a path in the graph **does not determine the allowed depth automatically**.

### Evaluating multi-level deny

Suppose:

```text
f_1  allow read descendants: group QA
  f_2  deny  read descendants: user Minh
    doc_17
```

Minh belongs to QA. Under the illustrative **deny-overrides** policy, the `deny` at `f_2` beats the `allow` from `f_1`, so `doc_17` cannot be read.

Conversely, if there is a `deny` at the parent and a direct `allow` at the child, the example policy still denies. If a product wants "a child allow exception overrides parent deny", that is **a different precedence algorithm** requiring clear specification of hierarchy levels, scopes, risks, and tests; never let code pick one arbitrarily depending on query order.

### Broken relationship paths

If `doc_17.parentId=f_3` yet `f_3` cannot be found due to a DB error, corrupted data, or an under-scoped query, **never treat a missing parent as a valid tree root**. A valid root must have `parentId=null` in the verified model; "failed to load parent" differs from "this is the root".

## 5. Group, owner, and tenant relationships within one chain

To derive permission from an ancestor, the PDP may have to traverse **two independent chains**:

```mermaid
flowchart LR
    U["user:minh"] -->|"member_of"| G["group:qa"]
    G -->|"viewer_of"| F["folder:f_5"]
    D["document:doc_17"] -->|"parent"| F2["folder:f_6"]
    F2 -->|"parent"| F
    F -->|"tenant"| T["org_a"]
    U -. "membership@org_a" .-> T
```

The **subject chain** proves Minh is genuinely a member of QA in the matching tenant. The **resource chain** proves `doc_17` sits under `f_5`. Permission arises only when the policy accepts this combination.

Essential considerations:

- Group IDs must be explicitly namespaced/tenant-qualified; `group:qa` in `org_a` is not `group:qa` in `org_b`.
- Group memberships must be active, including nested group relationships if supported by policy.
- Direct owner of a document is not inherently owner of the entire parent folder or project.
- Someone permitted to **view a folder** is not permitted by default to **reparent** a document into an area where they have access.
- An actor with memberships in multiple tenants must be evaluated against **the object's actual tenant**, not whichever tenant was selected in the UI.

**Note:** When multiple paths reach a resource (multi-parent, shortcuts, symlinks), define whether "at least one allow path" or "every path must be safe" applies, how denies combine, and how cycles are handled. The programming example below intentionally uses a **single-parent tree** to avoid implying multi-parent semantics.

## 6. Parent-child data model and relation tuples

A simple structural storage layout:

```text
resources
  (tenant_id, resource_type, resource_id)
  parent_type?, parent_id?, state, authz_version

resource_grants
  tenant_id, resource_type, resource_id,
  principal_type, principal_id,
  permission, effect, scope, expires_at, revoked_at

tenant_memberships
  tenant_id, principal_id, role, active, authz_version

group_memberships
  tenant_id, group_id, principal_id, active, authz_version
```

Depending on the schema, relationships can be written as tuples:

```text
document:doc_17#parent@folder:f_6
folder:f_6#parent@folder:f_5
folder:f_5#viewer@group:qa#member
group:qa#member@user:minh
```

This is an **illustrative relationship-tuple syntax**, not an executable policy file for a specific engine. `#` indicates a relation; semantics for inheriting `viewer` via `parent` must be defined in that system's schema/policy.

### Recommended data constraints

1. Each resource has a globally unique key or unambiguous composite key `(tenant_id, id)`.
2. `parentId` exists or is `null` when it is a valid root; prevent children from pointing to arbitrarily deleted parents.
3. Parent and child must share the same tenant when internal policy requires it; cross-tenant sharing must use separate relationships/grants.
4. Forbid cycles: `A.parent=B` and `B.parent=A`, or longer cycles.
5. Every parent creation/move operation must be authorized, validate allowed resource types, and update/invalidate relevant permission versions.
6. Provide sufficient indexes to look up ancestors/descendants and load grants within the exact tenant.
7. Specify what happens when a folder is deleted/archived: are children deleted too, moved, or stripped of inherited permissions?
8. Grant records must carry validity, expiration, valid subjects, and an authorized grantor.

Composite foreign keys, application checks, constraints, or triggers provide **defense in depth**. However, a DB constraint enforcing same-tenant parents **does not prove the actor is permitted to read/edit the child**.

## 7. Querying the ancestor tree: never ignore path completeness

With a relational database supporting **recursive CTEs** like PostgreSQL, ancestors can be queried from the document:

```sql
-- Conceptual example: id/parent_id are UUIDs and id is unique only within a tenant.
WITH RECURSIVE lineage AS (
  SELECT
    r.id, r.parent_id, r.tenant_id,
    0 AS depth,
    ARRAY[r.id] AS visited
  FROM resources r
  WHERE r.tenant_id = :verified_tenant_id
    AND r.id = :document_id

  UNION ALL

  SELECT
    parent.id, parent.parent_id, parent.tenant_id,
    l.depth + 1,
    l.visited || parent.id
  FROM resources parent
  JOIN lineage l
    ON parent.tenant_id = l.tenant_id
   AND parent.id = l.parent_id
  WHERE l.depth < :max_depth
    AND NOT (parent.id = ANY(l.visited))
)
SELECT id, parent_id, tenant_id, depth
FROM lineage
ORDER BY depth ASC;
```

**Important warning:** returning a set of rows **does not prove the tree is complete**. Results may stop early due to cycles, `max_depth` limits, missing parents, or tenant mismatches. The query/PIP layer must verify:

- The first row matches the requested document in the verified tenant.
- Every ancestor pair satisfies `child.parentId = parent.id` in the same tenant.
- The final node is genuinely a valid root (`parentId=null`) in this model.
- No duplicate IDs, cycles, or depth-limit overflows occurred.
- All grants/relations needed by the policy were loaded in full, not just "a partial subset".
- DB errors, timeouts, or inconsistent snapshot reads never turn into "empty tree, so access is probably allowed".

If completeness cannot be guaranteed, return **unavailable/indeterminate**; the PEP must not execute the action without a trusted `Permit`.

### Alternative techniques

Beyond recursive CTEs, systems may use closure tables, materialized paths, graph databases, or authorization services supporting relation traversal. Each introduces its own pitfalls: stale cached paths after moves, huge path counts, depth caps, sync lag, and permissions bound to graph versions. **Query optimizations must never alter policy semantics.**

## 8. PDP workflow for `document:read` via parent

The illustrative policy in section 3 can be implemented as a pipeline:

```mermaid
flowchart TD
    A["subject, action=document:read, document"] --> B{"Actor, tenant membership, resource valid?"}
    B -->|"No"| D["Deny"]
    B -->|"Yes"| C{"Lineage/ACL snapshot complete?"}
    C -->|"No / PIP error"| I["Indeterminate; do not execute"]
    C -->|"Yes"| E{"Applicable deny directly or from ancestor?"}
    E -->|"Yes"| D
    E -->|"No"| F{"Owner or direct / inherited allow?"}
    F -->|"Yes"| P["Conditional Permit"]
    F -->|"No"| D
```

Some PDP designs distinguish `Permit`, `Deny`, `NotApplicable`, and `Indeterminate`; exact values depend on the engine. Regardless of model, **NotApplicable/Indeterminate never turn into Permit**. Failure to load relationships is a data-source reliability issue; never fall back to "if no parent is found, ignore parent denies".

### Inputs requiring strict control

| PDP input | Trusted source | Why it matters |
| --- | --- | --- |
| Subject ID, session | Server-side authentication | Prevents caller impersonation |
| Action | Mapped from endpoint/service | Never trust `action=read` sent in body on a delete endpoint |
| Document ID | Request lookup key | An ID is not proof of permission |
| Document tenant | Trusted server repository | Prevents using roles from another tenant |
| Parent chain | Trusted data store/graph | Proves real relationship path |
| ACLs of all involved nodes | Full, properly scoped PIP query | Avoids missing denies or allows |
| Group memberships | Trusted identity/relations service | Never trust `groupIds` from client |
| Environment | Server time, verified session, risk when needed | Evaluates expirations and conditional policies |
| Policy version | PAP/PDP | Reproduces/audits decisions |

## 9. TypeScript example: computing read permissions along a parent–child chain

The following is a **pure policy example** for learning, independent of frameworks. The input is a server-verified snapshot:

- `nodes` ordered **document → parent → ... → root**.
- `grants` includes **all** applicable grants on nodes in this chain, including `deny`.
- `actor.groupIds` and `tenantMembershipActive` are verified by the PIP/identity service.
- `scope="self"` applies only to the granted node itself; `scope="descendants"` may propagate down to descendants.
- Decides only `document:read`. `update`, `share`, and `delete` are separate actions and must not be inferred from this result.

### Data types and snapshot

```ts
type NodeKind = "folder" | "document";
type ResourceNode = {
  id: string;
  kind: NodeKind;
  tenantId: string;
  parentId: string | null;
  ownerId: string | null;          // server source; used only for target
  state: "active" | "archived";
  authzVersion: number;
};

type Actor = {
  id: string;
  active: boolean;
  tenantId: string;               // membership in real tenant
  tenantMembershipActive: boolean;
  groupIds: readonly string[];    // trusted server source
};

type Grant = {
  resourceId: string;
  resourceKind: NodeKind;
  tenantId: string;
  principal: { kind: "user" | "group"; id: string };
  permission: "read" | "update" | "share";
  effect: "allow" | "deny";
  scope: "self" | "descendants";
  revoked: boolean;
  expiresAtMs: number | null;
};

type GraphSnapshot =
  | {
      kind: "complete";
      nodes: readonly ResourceNode[]; // target first, root last
      grants: readonly Grant[];
      relationRevision: string;
    }
  | { kind: "unavailable" };

type Decision =
  | { effect: "Permit"; reason: "OWNER_OR_RELATION" }
  | {
      effect: "Deny";
      reason: "INVALID_SCOPE" | "INACTIVE" |
              "EXPLICIT_DENY" | "NO_APPLICABLE_ALLOW";
    }
  | { effect: "Indeterminate"; reason: "GRAPH_UNAVAILABLE_OR_INVALID" };

const MAX_LINEAGE_NODES = 32; // example: must be chosen per product
```

Note: `GraphSnapshot.kind="complete"` **must never come from client JSON**. It is valid only when the PIP layer confirms it has loaded all relationships and grants needed by current rules over an appropriate snapshot/consistency model. TypeScript types themselves do not validate runtime data.

### Decision function with chain integrity verification

```ts
function decideDocumentRead(
  actor: Actor,
  target: ResourceNode,
  snapshot: GraphSnapshot,
  nowMs: number
): Decision {
  if (!actor.active || !actor.tenantMembershipActive ||
      actor.tenantId !== target.tenantId) {
    return { effect: "Deny", reason: "INVALID_SCOPE" };
  }

  if (target.kind !== "document" || target.state !== "active") {
    return { effect: "Deny", reason: "INACTIVE" };
  }

  if (snapshot.kind !== "complete") {
    return {
      effect: "Indeterminate",
      reason: "GRAPH_UNAVAILABLE_OR_INVALID"
    };
  }

  const nodes = snapshot.nodes;
  if (nodes.length < 1 || nodes.length > MAX_LINEAGE_NODES ||
      nodes[0].id !== target.id ||
      nodes[0].kind !== target.kind ||
      nodes[0].parentId !== target.parentId ||
      nodes[0].tenantId !== target.tenantId ||
      nodes[0].authzVersion !== target.authzVersion) {
    return {
      effect: "Indeterminate",
      reason: "GRAPH_UNAVAILABLE_OR_INVALID"
    };
  }

  const visited = new Set<string>();
  for (let i = 0; i < nodes.length; i++) {
    const node = nodes[i];
    const key = node.kind + ":" + node.id;
    if (!node.id || visited.has(key) ||
        node.tenantId !== target.tenantId ||
        node.state !== "active" ||
        (i > 0 && node.kind !== "folder")) {
      return {
        effect: "Indeterminate",
        reason: "GRAPH_UNAVAILABLE_OR_INVALID"
      };
    }
    visited.add(key);

    const expectedParentId =
      i + 1 < nodes.length ? nodes[i + 1].id : null;
    if (node.parentId !== expectedParentId) {
      // A genuine root has parentId=null; missing parent is not a root.
      return {
        effect: "Indeterminate",
        reason: "GRAPH_UNAVAILABLE_OR_INVALID"
      };
    }
  }

  if (snapshot.grants.some(g =>
    !visited.has(g.resourceKind + ":" + g.resourceId) ||
    g.tenantId !== target.tenantId
  )) {
    return {
      effect: "Indeterminate",
      reason: "GRAPH_UNAVAILABLE_OR_INVALID"
    };
  }

  const appliesToActor = (g: Grant): boolean =>
    (g.principal.kind === "user" && g.principal.id === actor.id) ||
    (g.principal.kind === "group" &&
      actor.groupIds.includes(g.principal.id));

  const matching = snapshot.grants.filter(g => {
    if (g.permission !== "read" || g.revoked ||
        (g.expiresAtMs !== null && nowMs >= g.expiresAtMs) ||
        !appliesToActor(g)) {
      return false;
    }
    // Direct grants on the document always apply to the document.
    // Ancestor grants apply only when scoped to descendants.
    return (g.resourceKind === target.kind &&
      g.resourceId === target.id) ||
      g.scope === "descendants";
  });

  if (matching.some(g => g.effect === "deny")) {
    return { effect: "Deny", reason: "EXPLICIT_DENY" };
  }

  // Owner is a direct relation; still subject to deny-overrides per policy.
  // ownerId comes from server's document record, NEVER from request body.
  const hasDirectOrInheritedAllow =
    target.ownerId === actor.id ||
    matching.some(g => g.effect === "allow");

  if (hasDirectOrInheritedAllow) {
    return { effect: "Permit", reason: "OWNER_OR_RELATION" };
  }
  return { effect: "Deny", reason: "NO_APPLICABLE_ALLOW" };
}
```

This example considers **direct owner** (via `target.ownerId` from the repository), **direct grants**, and **inherited grants**. The owner still cannot override explicit denies; ownership can alternatively be represented as a verified relationship tuple inside `grants` if the authorization architecture uses a unified graph. Using `resourceKind` in grants and `kind:id` keys in `visited` avoids confusing a document with a folder if their IDs collide. `parentId` in this example always points to a **folder**; systems with polymorphic parents must represent and validate `parentKind` as well.

### Limitations of the example function

- `nodes` must be constructed by the PIP along **same-tenant parent–child relationships**, never from a caller-supplied ID array.
- `target.ownerId`, `target.parentId`, `target.authzVersion`, and the snapshot must come from **the same trusted state**; if values conflict, do not use them to grant permissions.
- `groupIds` must be checked for tenant scope, expiration, group nesting, and revocation per policy; groups from other tenants must never be used even if IDs match.
- `matching` assumes `snapshot.grants` is the complete set of grants across every node in the lineage. The PIP must guarantee completeness; omitting an ancestor `deny` produces wrong results.
- An `archived` node causes the function to return `Indeterminate` because the snapshot cannot serve as a permission-granting path. A system may choose `Deny` if it knows the state is valid and policy forbids reading archived resources; **neither grants access**.
- `snapshot.nodes[0]` and `target` should come from the same consistent snapshot; if the target changed parents between reads, detect it with version/consistency guards.
- `relationRevision` is useful for auditing/caching, yet the code cannot verify the backend revision on its own; the PIP source must guarantee it.
- The function reflects a decision at **one point in time**; write operations require transactions/guards to handle TOCTOU.

### Policy test matrix

| Actor / relationship | Expected `document:read` result |
| --- | --- |
| Minh in QA; QA has `allow read descendants` on ancestor folder | `Permit` if no deny and all other conditions pass |
| Minh has allow on ancestor yet deny on document | `Deny` |
| Minh has direct allow on document yet deny on ancestor with `descendants` | `Deny` |
| QA has only `allow read self` on ancestor folder | `Deny` if no other allow exists |
| Minh in tenant B, document in tenant A | `Deny` |
| Parent chain missing a node or containing a cycle | `Indeterminate`, disallow read |
| PIP returns incomplete ACL/lineage | `Indeterminate`, disallow read |
| `update` permission on folder while requesting `read` on document | Do not infer `read` unless policy has an explicit rule |
| Expired or revoked grant | No longer applies |

## 10. Server-side PEP: checking before releasing data

Example endpoint `GET /documents/:id`:

```ts
// Pseudocode: dependencies, Request, and Reply are defined by the application.
async function getDocument(request: Request, reply: Reply) {
  const requestId = createTrustedRequestId();
  const principal = await authenticateRequest(request);
  if (!principal) {
    return reply.status(401).send({ error: "UNAUTHENTICATED", requestId });
  }

  const documentId = parseDocumentId(request.params.id);
  if (!documentId) {
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  // Example assumes documentId is globally unique.
  // If ID is unique only within a tenant: use key (tenantId, documentId)
  // after verifying tenant scope; never do bare loadById.
  const document = await documents.loadTrustedById(documentId);
  if (!document) {
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  let actor: Actor;
  let snapshot: GraphSnapshot;
  try {
    actor = await principalAttributes.forTenant(
      principal.id, document.tenantId
    );
    snapshot = await graphPip.loadCompleteLineageWithGrants({
      tenantId: document.tenantId,
      documentId: document.id,
      requiredPermission: "read"
    });
  } catch {
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }

  const decision = decideDocumentRead(
    actor, document, snapshot, Date.now()
  );
  await auditDecision({
    requestId, actorId: principal.id, action: "document:read",
    resourceId: document.id, tenantId: document.tenantId,
    effect: decision.effect, reason: decision.reason
  });

  if (decision.effect === "Indeterminate") {
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }
  if (decision.effect !== "Permit") {
    // Private APIs may conceal object existence.
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  reply.header("Cache-Control", "no-store");
  return reply.status(200).send({
    data: toAuthorizedDocumentReadDto(document),
    requestId
  });
}
```

**Pseudocode does not run standalone.** `documents.loadTrustedById`, `principalAttributes`, `graphPip`, `auditDecision`, and the DTO mapper are unimplemented integration points. In production, document-load errors must be caught and handled safely without leaking data. If the graph/PIP lacks data, fails queries, or cannot prove the relationship path, **return no content**.

`document:read` is an **object-level** permission and does not grant access to all attributes. The DTO may need to restrict `body`, `ownerEmail`, ACLs, and sensitive fields via **field-level authorization**. Even before streaming files, returning `ETag`/`Last-Modified`, or returning `304`, check the corresponding permissions.

### A note on `principalAttributes.forTenant`

If the actor **lacks membership** in the tenant while the PIP operates normally, model the result as `inactive/not_found` (deny), distinct from **PIP unreachable**. Never construct a valid `Actor` with `tenantMembershipActive=true` as a default fallback on source errors.

## 11. Moving objects: changing parents also changes permission boundaries

A **Move document** feature is often more dangerous than it looks:

```text
Before:
  folder public_to_project    (QA has read descendants)
      doc_17

After:
  folder restricted           (QA not granted read)
      doc_17
```

Merely changing `parentId` alters derived permissions. Conversely, moving a restricted document into a folder with broad `allow read descendants` can inadvertently expose data to many users.

### Permissions to check when reparenting

For `POST /documents/doc_17/move`, policy may require:

1. The actor has **move** permission on the target document, not just `document:read`.
2. The actor has appropriate permissions on both the **source parent** and **destination parent**; permission to "add into folder" differs from "remove from folder".
3. Actual source/destination tenants are verified; in single-tenant policies, **never** connect parent–child edges across tenants.
4. Destination is neither the document itself nor a descendant of the moved node (prevent cycles).
5. Classification, retention, owner, explicit deny, and current/post-move permission constraints are verified.
6. A transaction updates the parent link, graph/relation revisions, and cache invalidation/audit (or outbox) consistently.
7. Where cross-tenant moves are explicitly supported, use a **dedicated workflow** to migrate ACLs, owners, grants, and dependent data rather than just updating `tenantId`.

**Never use raw `newParentId` from the request as proof the caller has permission on that folder.** It is only a lookup ID for server verification.

### Pseudo-transaction for reparenting

```ts
// Algorithmic pseudocode, not full production transaction code.
async function moveDocument(cmd: MoveDocumentCommand, actor: Principal) {
  return database.transaction(async tx => {
    const document = await tx.loadDocumentForUpdate(cmd.documentId);
    const oldParent = await tx.loadParentForUpdate(document.parentId);
    const newParent = await tx.loadFolderForUpdate(cmd.newParentId);

    assertSameTenant(document, oldParent, newParent);
    await requirePermit(actor, "document:move", document, tx);
    await requirePermit(actor, "folder:remove-child", oldParent, tx);
    await requirePermit(actor, "folder:add-child", newParent, tx);
    await requireNoCycleOrInvalidDescendant(document, newParent, tx);
    await requireClassificationAndStateRules(document, newParent, tx);

    await tx.changeParentWithVersionGuard({
      documentId: document.id,
      expectedParentId: oldParent.id,
      expectedVersion: document.authzVersion,
      newParentId: newParent.id
    });
    await tx.bumpRelationRevisions(document.id, oldParent.id, newParent.id);
    await tx.enqueueAuditAndInvalidationOutbox({
      actorId: actor.id, action: "document:move",
      documentId: document.id,
      sourceParentId: oldParent.id,
      destinationParentId: newParent.id
    });
  });
}
```

`requireNoCycleOrInvalidDescendant` must check against a **sufficiently fresh graph** and protect against concurrent edge modifications. For multi-node moves, use locking/serialization or version guards covering the whole relationship chain. Checking once and updating via `WHERE id=?` risks **TOCTOU (time-of-check to time-of-use)**.

## 12. Policy conflicts and inheritance exceptions

Designs must avoid inferring permissions "by intuition":

| Scenario | Must specify explicitly |
| --- | --- |
| Folder grants read descendants, child doc is restricted | Allow, or require additional clearance? |
| Ancestor folder allows, intermediate folder denies | Does deny override allow? |
| Document has direct allow, parent denies descendants | Is there an exception for direct allow? |
| Document owner differs from folder owner | Does ownership span across the two resources? |
| Folder grants share, child doc forbids share | Is share action inherited? |
| Document sits under two folders (multi-parent) | Any-path allow or all-path/deny-overrides? |
| Folder switches tenants | Are inherited ACLs revoked, migrated, or re-approved? |
| Folder is archived while document remains active | Can traversal pass through an archived parent to read child? |
| Principal is removed from group | When do derived permissions stop taking effect? |

In this lesson's example, **deny-overrides** and **action-scoped inheritance** were chosen upfront; if an organization adopts a different algorithm, document it as versioned rules with corresponding negative tests.

### "Stop inheritance" and special boundaries

Some systems support folders marked `inheritanceBoundary=true`, or `confidential` documents that block allows from parent folders. That is a valid rule when explicitly designed. While traversing ancestors, the algorithm must stop or adjust semantics at the boundary **without skipping mandatory denies** required by policy. Never assume a missing `inheritanceBoundary` field means `false` if required data failed to load.

**Non-monotonic rules:** adding an `allow` relationship can increase permissions, whereas adding a `deny` can remove them. If an engine optimizes solely for allows and cannot represent denies, document the limitation and implement compatible enforcement rather than assuming deny-overrides is built in.

## 13. Caching, revisions, and revoking inherited permissions

ReBAC permissions depend on **multiple distinct resources**. A `Permit` on `doc_17` can be invalidated by:

- Minh leaving group QA or group QA losing access on an ancestor folder.
- An intermediate folder being moved, deleted, archived, or changing tenants.
- A new `deny` grant added to an ancestor.
- The document changing owner, classification, or state.
- Policy changes altering inheritance rules or max depth.
- Grant expiration, group membership expiration, or session revocation.

Therefore, cache keys should never be just `subjectId:documentId`. Consider:

```text
principal + action + resourceType/id + tenant
+ policyVersion
+ resourceAuthzVersion
+ lineage/relationRevision
+ membership/groupRevision
+ relevant grantRevision
+ context / expiry / consistency token
```

You do not necessarily put the entire graph path and PII into the key; versions/digests from the authorization system can be used. Define the **maximum acceptable revocation lag**. If the project demands immediate revocation, long TTLs are insufficient; use invalidation, versions, consistent reads, or skip caching `Permit` for sensitive actions.

### Descendant-wide invalidation

When permissions on folder `f_5` change, **every descendant document** may be affected. Invalidating only `f_5`'s cache entry is insufficient. Strategies include subtree revisions, graph versions, reverse dependencies, cache generations, or re-evaluation on relationship changes.

Never fall back to an old `Permit` if fresh lineage or ACLs fail to load without proving the result remains valid. `PIP unavailable` differs from `no allow grant`.

### Permissions at enqueue vs. execute

An export job enqueued while Minh had folder read access may execute after Minh leaves QA. Policy must specify whether to **re-verify at run time** or use a time/scope-bounded revocable capability. `202 Accepted` does not grant permanent read access to contents; endpoints downloading outputs or viewing job status must enforce separate checks.

## 14. Multi-tenant environments and relationship-shared resources

In SaaS, identical folder IDs can appear across tenants if the schema uses composite keys. Every `child.parent`, `group.member`, and `grant` edge must be resolved **within the exact namespace**.

**Anti-pattern:**

```ts
// WRONG: document and folder loaded by ID alone, ignoring tenant.
const document = await db.documents.findById(documentId);
const folder = await db.folders.findById(document.parentId);
if (folder.viewerUserIds.includes(currentUser.id)) {
  return document;
}
```

If data is cross-tenant, IDs collide, or parent links are forged, this code can grant access via a folder not belonging to the actual object. In internal single-tenant models, verify `document.tenantId === folder.tenantId` across **every edge**.

### Cross-tenant sharing is a separate policy

A platform might allow an `org_a` user to view an `org_b` document via a specific invitation/grant. That permission must bind to **grantee, action, resource, issuer, expiry, scope, and revocation rules**. Never auto-grant tenant-B-wide rights or allow arbitrary public parent links between tenants A and B.

Between the **resource owner tenant** and the receiving tenant, clarify:

- Who can edit content, change parents, delete, and revoke?
- Does the receiving tenant's permission propagate to children or stay on one resource?
- When the object moves, does the grant continue or expire?
- Which fields/metadata may the receiving tenant view?

If the system does not support cross-tenant inheritance, any cross-tenant parent–child path must be treated as invalid data and **grant no permission**.

## 15. Protecting other execution paths: list, GraphQL, batch, export

Having a correct policy on `GET /documents/:id` does not guarantee the entire system is secure. Other paths must enforce equivalent inheritance logic:

| Execution path | Required controls |
| --- | --- |
| `GET /folders/:id/children` | Permission to list a folder does not automatically grant reading every child's contents |
| `GET /documents` with project filter | Return only items permitted for the actor; counts/facets must not leak out-of-scope data |
| Search index | Search results must reflect current permissions, including after reparent/revoke |
| GraphQL nested resolver | Queries like `folder { documents { content } }` must check permissions per document/field |
| Export/Download | Check permissions on the object and exported subset; never rely solely on job ID |
| Batch delete/move | Check each object, source/destination, and atomic/per-item policy |
| gRPC/microservice | Never trust service network location to bypass tenant/ACL relations |
| WebSocket/SSE subscription | Check at subscription time and when permissions change per product mechanism |

**Authorization-aware filtering:** filter the resource set by permissions before computing `total`, pagination, sorting, or facets if that metadata is sensitive. Filtering `items[]` at the end after counting across the whole system can still leak information.

For batch operations, explicitly design **all-or-nothing** or **per-item** semantics; never let one unauthorized child reveal the branch structure in error responses.

## 16. Auditing and investigating relationship-based decisions

An audit event can record **sufficient explanatory evidence for traceability** without necessarily storing the entire graph:

```json
{
  "requestId": "req_620",
  "subjectId": "usr_minh",
  "action": "document:read",
  "resourceId": "doc_17",
  "resourceTenantId": "org_a",
  "decisionEffect": "Permit",
  "policyVersion": "doc-access-v7",
  "relationRevision": "graph-org-a-204",
  "evidenceSummary": {
    "matchedGrantResource": "folder:f_5",
    "matchedRelation": "group:qa#viewer",
    "ancestorDepth": 2
  },
  "enforcementOutcome": "RESPONSE_ALLOWED"
}
```

This is illustrative data. When investigating `Deny` or `Indeterminate`, log reasons such as `EXPLICIT_DENY`, `MISSING_PARENT`, `GRAPH_UNAVAILABLE`, or `WRONG_TENANT`. Never return unauthorized ACLs/groups/owners/tenants to the client. Audits require access control, retention periods, and integrity protection; avoid logging tokens, secrets, or unnecessary full document contents.

### Decision, enforcement, and business outcome differ

`Permit` only authorizes **execution**. A `document:move` operation may receive `Permit` yet roll back in the DB due to a conflict; audits must distinguish `DECISION_PERMIT` from `TRANSACTION_ROLLED_BACK`. A read query can also be rejected by redaction obligations or PEP errors even when the PDP returned `Permit`.

## 17. Common implementation mistakes

| Mistake | Symptom | Remediation |
| --- | --- | --- |
| Inheriting all actions | `read folder` becomes `delete document` | Explicit action inheritance matrix |
| Trusting client-supplied parent ID | Request attaches document to an accessible folder | Load real relationships from DB/graph |
| Checking only direct parent | Misses deny on higher ancestors | Traverse full depth per policy |
| Confusing root with missing parent | Failed query turns into `parentId=null` | Snapshot completeness; fail closed |
| Not checking tenant on every edge | Derives access from `org_b` folder to `org_a` doc | Tenant-bound graph traversal/constraints |
| Ignoring cycles | Traversal loops infinitely or skips policy | Visited sets, max depth, consistency |
| Loading only allows | Misses explicit deny on ancestor | Load complete grants per policy |
| Reading stale ACLs | Revoked group access persists | Revision/TTL/invalidation matching SLA |
| Move without checking destination | Moves restricted doc into public folder | Authorize move + old/new parents |
| Locking only the document | Parent/grant changes between check and commit | Transaction/guards covering all permission sources |
| Returning raw entities | Exposes owner, group, ACL, and classification | DTO/field-level projections |
| List query filters after counting | Leaks total count of unauthorized docs | Filter/aggregate over authorized set |
| Trusting client group claims | User claims `memberOf=qa` | PIP verifies tenant-scoped memberships |
| Treating share links as memberships | Single doc read grant becomes folder-wide right | Explicit grantee/action/resource scoping |
| Owner overrides deny outside policy | Same request returns Permit in one service, Deny in another | Unified combining rules/tests |

## 18. Parent-child relationship test matrix

Set up fixtures with **two tenants**, multiple folder levels, a document owner, a QA group, allow/deny grants, resource states, and revisions. Test both **decisions** and **side effects**, especially when relationships change.

| Case | Expected |
| --- | --- |
| User has allow `read descendants` on nearest parent folder | Can `Permit` reading child document |
| User has allow on grandparent folder across levels | `Permit` if policy is transitive and no deny exists |
| Parent folder has only `scope=self` | Access does not propagate down to document |
| User is in QA and group holds viewer grant | Applied per verified group membership |
| User not in QA despite client claiming QA | No permission via group relationship |
| Direct allow grant on document | Can `Permit` if remaining rules pass |
| Direct deny on document and allow on ancestor | `Deny` per deny-overrides |
| Deny on ancestor and direct allow on document | `Deny` per example |
| Update permission on folder when requesting document read | Do not infer wrong action |
| Folder read permission when requesting document delete | `Deny` without separate delete permission |
| Group membership revoked | Inherited permission stops within revocation window |
| Ancestor grant expired | Allow stops applying after expiry |
| Actor in `org_b`, document/folder in `org_a` | `Deny` |
| Actual parent in `org_b`, child in `org_a` | Grant no permission; invalid data |
| Duplicate folder ID across two tenants | Does not confuse folder from another tenant |
| Parent ID missing data due to broken relation | `Indeterminate`/safe error, never `Permit` |
| PIP timeout loading lineage or ACL | No `Permit` |
| Parent chain has a cycle | Detected and blocked; no infinite loop |
| Parent chain exceeds depth bound | Disallowed on incomplete snapshot |
| Ancestor folder `archived` or inactive | Inherited access not applied contrary to policy |
| Document moved to folder without allow | Permissions recomputed; stale cache does not grant access |
| Document moved to folder with broad allow | Move requires authorization and classification checks |
| User can only add child to destination, not move source | Move is not executed |
| Move creates parent–child cycle | Blocked even under concurrent races |
| Parent/grant modified between PDP and transaction | Guard/recheck blocks write if permission lapsed |
| Graph cache not invalidated after reparent | Test catches stale `Permit` |
| List/count/search includes unauthorized documents | No unauthorized items or metadata leaked |
| GraphQL resolver reads documents via folder | Does not bypass object- and field-level checks |
| Export worker runs after group revocation | Enforces policy at execution or clearly scoped capability |
| Cross-tenant share grants read on one document | Does not open entire folder/tenant or other actions |
| Error response contains secret ancestor list | Test detects leakage |
| Audit decision records matched relation/version | Sufficient traceability evidence without logging secrets |

### Case study

**Scenario A — Wrong action inheritance.** QA has `read descendants` on `folder:f_5`. Endpoint `DELETE /documents/doc_17` calls the same `canReadViaParent` helper and deletes the document. What is wrong?

**Answer:** Read permission does not grant delete permission. A `document:delete` action and its own inheritance policy (if any) are needed, along with object/tenant authorization and transactions.

**Scenario B — Allow on grandparent, deny on parent.** Group QA is allowed to read the root folder; Minh has `deny read descendants` on an intermediate folder. Can Minh read documents beneath the intermediate folder?

**Answer:** No under the illustrative `deny-overrides` policy. Load all ancestors and grants rather than stopping at the first allow.

**Scenario C — Missing parent.** `doc_17.parentId=f_6` yet the PIP fails to load `f_6`. The developer treats `doc_17` as a root and lets the owner read it. Should they do this?

**Answer:** Never **infer** root from a parent-load failure; distinguish confirmed non-existence, a genuine `parentId=null` root, and an unavailable source. If policy must check ancestor denies, a missing parent path means insufficient proof to authorize.

**Scenario D — Moving a document.** An actor can edit a document and add children to a public folder. The actor moves a `restricted` document into that folder, making it readable to all folder viewers. What controls are missing?

**Answer:** Move is a sensitive action: verify source/destination permissions, classification/visibility, relationship-change rights, tenant boundaries, cycles, and transactions/invalidation before commit.

**Scenario E — One user in two tenants.** Lan is an editor in `org_a` and a viewer in `org_b`. A document belongs to `org_b`, yet the request passes a `parentId` from an `org_a` folder. Can permissions from `org_a` be used to read the `org_b` document?

**Answer:** No. Load the real parent server-side and verify matching tenants on every edge. Roles and grants in `org_a` create no access in `org_b`.

**Scenario F — Caching after group revocation.** Minh leaves QA, yet response and authorization caches continue serving contents from old permissions for an hour. What must change?

**Answer:** Caches must incorporate group/grant/relation revisions, TTLs, and revocation latency commitments; sensitive data may require direct re-evaluation, descendant invalidation, and response caches keyed by principal/tenant.

## 19. Implementation checklist

- [ ] Are parent–child relationships identified with the exact resource, tenant, and relation type?
- [ ] Are rules specifying **which actions**, depth, and `self/descendants` scope can inherit declared explicitly?
- [ ] Are conflict resolution for allow/deny, owner, groups, and exception rules unambiguous?
- [ ] Does the PIP load complete ancestor paths and grants with consistent provenance/versions?
- [ ] Does the system distinguish a genuine root from a missing parent, DB/PIP timeout, and incomplete snapshot?
- [ ] Are depth limits, visited/cycle checks, and multi-parent test cases (if supported) implemented?
- [ ] Are memberships/roles/groups verified server-side within the resource's tenant?
- [ ] Do parent–child edges enforce integrity for same tenant, parent type, and parent–child hierarchy?
- [ ] Does the PEP block `Deny`, `NotApplicable`, `Indeterminate`, and errors before releasing data or writing to DB?
- [ ] Does move/reparent check source/destination permissions, classification, cycles, and race conditions?
- [ ] Are graph/ACL caches invalidated when ancestors, grants, groups, owners, or policies change?
- [ ] Do list/search/GraphQL/batch/download/worker paths apply equivalent object- and field-level policies?
- [ ] Do error responses avoid disclosing ancestors/ACLs/owners/tenants while audits keep minimal evidence?
- [ ] Do negative tests cover inherited denies, cross-tenant, missing parents, stale grants, and TOCTOU?

## 20. Conclusion

**Parent-child relationship** is the foundation of many **Relationship-Based Access Control (ReBAC)** systems: permissions can be derived along paths from child resources up to parent folders/projects/tenants, combined with verified user–group or role relationships. However, **relationship edges are data**, not automatic authorization commands. Only policy-specified actions inherit, within the exact scope, state, tenant, and rule-combining algorithm.

To implement safely, verify **complete and consistent parent–child paths**, prevent cycles, evaluate denies/allows alongside group memberships, enforce tenant binding on every edge, treat move/reparent as a sensitive action, invalidate cached decisions on relationship changes, and enforce at the **server-side PEP**. Combined with RBAC, ABAC, object-level permissions, auditing, and BOLA/IDOR testing, the parent–child model reduces manual grant administration while preserving **least privilege**, **deny by default**, and **fail closed**.
