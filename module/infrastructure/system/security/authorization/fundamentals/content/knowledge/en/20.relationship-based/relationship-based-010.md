# Server-side relationship checks — Enforcing relationship-based access control on the server

## Learning objectives

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, the system must decide whether a **principal** may perform an **action** on a **resource** under the current **context**. This lesson, **Server-side relationship checks**, belonging to the **Relationship-based** chapter, focuses on using relationships among users, groups, organizations, projects, and objects to reach an authorization decision, and then **enforcing that decision on the server** instead of trusting the UI or client-claimed data.

After completing this lesson, you will be able to:

1. Explain **Relationship-Based Access Control (ReBAC)** and distinguish **relationships** from **permissions/actions** and **role bindings**.
2. Model direct, indirect, nested-group, and resource-inherited relationships using graphs or tenant-scoped relationship tuples.
3. Build a server-side check pipeline from subject authentication, loading real resources, querying relationships, and policy evaluation to PEP blocking/execution.
4. Recognize risks when trusting **ownerId, memberIds, parentId, tenantId** from clients or allowing self-creation of relationships without management checks.
5. Design bounded evaluation with cycle limits, depth limits, data versioning, and rules for missing/stale relationships while combining RBAC, ABAC, and DENY.
6. Test BOLA/IDOR, escalation via groups/shares, cross-tenant access, graph cycles, permission revocation, and TOCTOU across APIs, batches, search, and async jobs.

## 1. What question does ReBAC answer?

**Relationship-Based Access Control (ReBAC)** decides permissions based on **verified relationships between a subject and a resource**, possibly through intermediate nodes such as teams, groups, workspaces, projects, or folders.

Example:

~~~text
usr-an --member_of--> group-finance
group-finance --viewer_of--> folder-budget
folder-budget --parent_of--> document-budget-81
~~~

If policy defines that **viewer on a folder** has read permission on child documents, user An can read **document-budget-81** through this relationship chain. However, the graph supplies only **relationship evidence**; the final permission also depends on action, tenant, resource state, ABAC conditions, and inheritance policy.

ReBAC generally suits collaboration systems, document sharing, project management, multi-tier organizations, and products where permissions emerge from dynamic relationships.

A proper check must express all parameters:

~~~text
canAccess(
  principal = user:usr-an,
  action = document.read,
  resource = document:doc-81,
  context = {tenant: north, session: verified, time: trusted}
)
    -> PERMIT | DENY | NOT_APPLICABLE | INDETERMINATE
~~~

**A relationship does not equal a permission.** A user with a **member** relationship to a project is not inherently allowed to **delete** every document in the project. You must specify **which relation grants which action**, and within what scope.

### 1.1. Comparing ReBAC, RBAC, and ABAC

| Model | Core characteristic | Example |
| --- | --- | --- |
| **RBAC** | Principal is assigned a role; role contains permissions | `usr-an` is `project_editor` on `project-7` |
| **ABAC** | Permission also depends on attributes and conditions | Export only with valid MFA and unlocked document |
| **ReBAC** | Permission derived from relationship chains among objects | An is a member of a group shared on the folder containing the doc |
| **Direct ACL** | Lists who has a relationship/permission on an object | `doc-81` has viewer `usr-an` |
| **Scope** | Bounds the set of resources covered by a grant/role/relation | Viewer permission on `project-7` in tenant `north` |

Models can **combine**. A ReBAC graph can represent groups and organizations, and then an ABAC policy checks **classification**, **legalHold**, **MFA**, or **device posture** before issuing PERMIT.

## 2. Modeling relationships with tuples

A common approach represents relationships as:

~~~text
object#relation@subject
~~~

Illustrative examples:

~~~text
group:finance#member@user:usr-an
project:project-7#viewer@group:finance
document:doc-81#editor@user:usr-binh
document:doc-81#parent@folder:folder-7
folder:folder-7#viewer@group:finance
~~~

Meaning:

- **group:finance#member@user:usr-an:** An is a member of the finance group.
- **project:project-7#viewer@group:finance:** the finance group has a viewer relation on project-7.
- **document:doc-81#editor@user:usr-binh:** Bình has a direct editor relation on doc-81.
- **document:doc-81#parent@folder:folder-7:** doc-81 resides under folder-7.
- **folder:folder-7#viewer@group:finance:** the finance group is a viewer on folder-7.

This is an **academic syntax** to illustrate tuples; it is not a statement about the DSL of any specific engine. Different graph authorization systems have their own syntax, userset semantics, subject-relation handling, and consistency tokens.

### 2.1. A bare tuple is insufficient to describe full permissions

A tuple containing only object, relation, and subject is usually insufficient for multi-tenant environments or lifecycles. A real record may require:

~~~json
{
  "tupleId": "rel-981",
  "tenantId": "north",
  "object": {
    "type": "document",
    "id": "doc-81"
  },
  "relation": "viewer",
  "subject": {
    "type": "group",
    "id": "finance"
  },
  "status": "active",
  "grantedAt": "2026-11-10T08:00:00Z",
  "expiresAt": null,
  "version": 6,
  "grantedBy": "usr-admin-1"
}
~~~

Not every engine stores these fields in a single table, yet **tenant, version, grantor, status, and freshness** must come from trusted sources for evaluation and auditing when needed.

**Never let clients submit tuples and treat them as existing relationships.** Permission-granting relationships must be written and verified by an authoritative system.

## 3. From relationship to permission requires explicit policy

Suppose a document app defines this table:

| Relation to document/folder | `document.read` | `document.update` | `document.delete` |
| --- | --- | --- | --- |
| **viewer** | May permit | No | No |
| **editor** | May permit | May permit | Not by default |
| **owner** | May permit | May permit | May permit per policy |
| **blocked** | Denies per precedence rule | Denies | Denies |
| **parent** | Structural description only | Does not grant access | Does not grant access |
| **member** of group | Membership relation only | Depends on object/folder grants | Depends on object/folder grants |

The phrase **may permit** stresses that this is a **candidate ALLOW source**, not the final decision. The user might be inactive, the resource might belong to another tenant, a DENY rule might exist, or the document might be under legal hold.

Example policy:

~~~text
PERMIT document.update WHEN
    principal.active
    AND principal holds valid tenant/resource membership
    AND (
        direct_relation(document, principal, editor)
        OR direct_relation(document, principal, owner)
        OR allowed_inherited_relation(document.parent, principal, editor)
    )
    AND resource.locked == false
    AND no applicable DENY exists
~~~

Which relationship paths are accepted, across how many levels they inherit, and whether a **folder editor relation** applies to child documents must all be explicitly defined.

### 3.1. Inheritance is not automatic by default

A document belonging to a folder does not automatically mean every folder right is inherited. Distinguish:

- **Containment:** folder contains document.
- **Relationship grant:** user or group holds a viewer/editor relation to the folder.
- **Inheritance rule:** policy allows folder relations to apply down to child documents for specific actions.

Without an **inheritance rule**, a parent tuple represents only **data structure**, not proof of permission.

### 3.2. Direct relations and indirect paths

~~~mermaid
flowchart TD
    U["User: usr-an"] -->|"member"| G["Group: finance"]
    G -->|"viewer"| F["Folder: budget"]
    F -->|"parent of"| D["Document: doc-81"]
    U -->|"direct owner"| D2["Document: doc-82"]
    G -->|"nested member"| G2["Group: department"]
    G2 -->|"editor"| P["Project: proj-7"]
    P -->|"contains per model"| D3["Document: doc-83"]
~~~

A policy may accept both direct and indirect paths via groups/projects/folders, yet must specify **which edge types** grant permissions. A **document references task** link cannot arbitrarily be treated as a parent relationship to open access.

## 4. Multi-tenant: relationships must stay inside boundaries

Suppose user An is assigned viewer of the finance group in tenant **north**, while document **doc-s-99** belongs to **south**. A graph lookup finding an identical group name in south does not mean An has permissions in south.

~~~text
tenant north:
  group:finance#member@user:usr-an
  folder:budget#viewer@group:finance

tenant south:
  group:finance (ID or display name may collide)
  document:doc-s-99 belongs to tenant south

Never join edges across two tenants to form an ALLOW path.
~~~

Minimum requirements:

1. Principal is authenticated; active tenant membership is verified.
2. The resource's **actual tenant** is loaded from the database or an authoritative PIP.
3. Tuples used to derive permissions have **consistent tenant/scope** with the resource and relationship schema.
4. IDs are canonicalized/qualified with namespace/tenant where needed to prevent ID collisions.
5. If **cross-tenant** sharing is supported, build dedicated policies and edge types instead of dropping tenant filters for query convenience.

A user with an **admin** role in north also does not inherently gain permission to manage south's relationships.

### 4.1. Never trust tenantId or ownerId in requests

Example client request:

~~~http
GET /api/tenants/north/documents/doc-s-99 HTTP/1.1
Authorization: Bearer <verified-token>
X-Resource-Tenant: north
X-Owner-Id: usr-an
~~~

Paths and headers are **caller-controlled data**, proving neither that `doc-s-99` belongs to north nor that An owns it. The server must load real metadata by ID and authoritative tenant/scope constraints, then decide.

If disclosing document existence is disallowed, the endpoint may return **404** instead of **403** per policy, while still ensuring no unauthorized resource is read or returned.

## 5. Relationships and the client–server trust boundary

An anti-pattern:

~~~typescript
// WRONG: caller self-declares permission-granting relationship.
if (request.body.isOwner || request.body.relationship === "editor") {
  await updateDocument(request.body.documentId, request.body.patch);
}
~~~

Similarly, the UI displaying an **Edit** button because it once fetched a member list is not a trustworthy authorization decision for a write API.

Principles:

- **Clients only request actions, select IDs, or propose creating/deleting relationships**.
- **The server authenticates the actor**, verifies the real resource and graph data.
- **The PDP/authorization service** evaluates policies and relations from trusted sources.
- **The PEP/route handler** executes only with a **valid PERMIT for the exact principal–action–resource–context**.
- **Auditing** records both the decision result and the execution/commit outcome.

**Client-side graph traversal serves UI/UX only**, not security protection. Clients can modify JavaScript, call APIs directly, swap object IDs, or tamper with request bodies.

## 6. Lifecycle of a server-side relationship check request

A secure flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as API / PEP
    participant R as Resource store / PIP
    participant P as PDP / Relationship service
    participant D as Database
    participant L as Audit

    C->>E: PATCH /documents/doc-81
    E->>E: Authenticate principal from session
    E->>R: Load doc-81 and real tenant, parent, state
    R-->>E: Authoritative resource metadata
    E->>P: Check(user, document.update, doc-81, context)
    P->>R: Relationship graph, groups, policy, ABAC
    R-->>P: Snapshot/version and relevant tuples
    P-->>E: PERMIT or non-PERMIT
    alt Valid PERMIT
        E->>D: Conditional UPDATE within scope/transaction
        D-->>E: committed or conflict
    else DENY / NOT_APPLICABLE / INDETERMINATE
        E->>E: Do not execute mutation
    end
    E->>L: actor/action/resource/decision/outcome
    E-->>C: Response per API contract
~~~

In real architectures, **PIP** may be a resource/membership lookup service, and the relationship engine may also serve as the PDP; the three components need not run in three separate processes. What matters is that **each data source knows who is authorized to supply and update it**.

### 6.1. Mandatory steps at the PEP

1. **Authenticate:** identify the principal from a token/session with valid issuer, audience, expiry, and signature, or an equivalent mechanism.
2. **Resolve action:** map **PATCH document** to the specific action **document.update**, never trusting an action string claimed in the body.
3. **Resolve resource:** verify ID, tenant, parent, owner, and state of the exact object from server sources.
4. **Evaluate:** query the PDP regarding permission for principal, action, resource, context, and scope.
5. **Enforce:** block if the result is not a trusted PERMIT or mandatory obligations cannot be fulfilled.
6. **Execute safely:** use transactions/conditional writes and re-verify relevant conditions at commit time per consistency commitments.
7. **Audit:** distinguish authorization decision, enforcement outcome, and business execution outcome.

Crucial point: **a PERMIT for `document.read` cannot be reused for `document.update`**; a PERMIT for `doc-81` never authorizes editing `doc-82`.

### 6.2. PEP, PDP, PIP, and PAP

| Component | Role in ReBAC |
| --- | --- |
| **PEP** | Blocks/allows actions on the server and enforces obligations |
| **PDP** | Evaluates whether a valid relation chain yields permission for this action |
| **PIP** | Supplies tuples, memberships, ancestry, object/tenant state, and ABAC attributes |
| **PAP** | Defines and publishes relation → permission policies; controls graph modification rights |
| **Resource store** | Source of truth for resource metadata; can itself act as a PIP |
| **Relationship store** | Stores relationships granted via authoritative APIs/workflows |
| **Audit pipeline** | Proves which relationships were used, policy version, and execution outcome |

Never assume the **relationship store** is automatically safe just because it runs on the backend. A graph-management API lacking actor checks can create forged relationships, making all subsequent requests "validly" PERMIT against poisoned data.

## 7. Creating/deleting relationships requires separate authorization

A sharing management endpoint:

~~~http
POST /api/tenants/north/documents/doc-81/relationships HTTP/1.1
Authorization: Bearer <verified-token>
Content-Type: application/json

{
  "relation": "viewer",
  "subjectType": "user",
  "subjectId": "usr-binh"
}
~~~

Never automatically write a tuple merely because the caller is logged in or holds read access to the document.

The server must:

1. Verify the caller has **document.share** or **relationship.manage** in the exact scope of `doc-81`, not merely **document.read**.
2. Load `doc-81` and its real tenant; verify the target subject exists and is eligible to receive access per policy.
3. Check that the relation is supported (e.g., viewer/editor) and the actor is allowed to grant that relation; prevent editors from granting `owner` without authority.
4. Block creating cross-tenant edges unless an approved cross-tenant sharing mechanism applies.
5. Check graph invariants: no parent cycles, no workflow-bypassing owner/tenant transfers, no scope violations.
6. Write the tuple in a transaction with version/idempotency checks, auditing actor–subject–object–relation–scope–reason.
7. Emit invalidation events for PDP/PEP/caches/search and monitor propagation state per SLA.

**Permission to manage relationships differs from permission to use resources.** Someone permitted to edit document content cannot automatically add owners, wipe all ACLs, or change tenants.

### 7.1. Revoking and removing group membership

Revoking a relationship:

~~~text
group:finance#member@user:usr-an   -> revoked
~~~

can remove permissions across many documents/projects. Yet the user may still receive the same permission from:

~~~text
document:doc-81#viewer@user:usr-an
group:other-group#member@user:usr-an
folder:budget#editor@group:other-group
~~~

**Revoking one tuple is not guaranteed to remove effective permission.** After revocation, re-evaluate remaining relationship paths and PERMIT/DENY results per policy.

### 7.2. Do not use relationship grants as ambiguous privilege workflows

For instance, a client tries assigning **owner** to itself via the share API, or moving a document into a folder where the user is a viewer to manufacture an access path. Actions like **share, move, reparent, transfer ownership, add group membership** can all widen effective permission sets. They require dedicated permissions and business controls, not just updating a foreign key column.

## 8. Querying the graph: right relationship paths, right scope

A graph checker must know **edge-traversal rules**, not merely "does a path exist from user to document?".

For example:

~~~text
user --member--> group
group --viewer--> folder
folder --parent-of--> document
~~~

is accepted for `document.read` **only when** policy defines inheriting viewer from folder down to document.

However:

~~~text
user --member--> group
group --follows--> project
project --references--> document
~~~

does not automatically grant permission to read the document. **follows/references** relations are not grant relations unless policy defines them as such.

### 8.1. Cycles and traversal limits

One group can contain another group:

~~~text
group:dept#member@group:team-a
group:team-a#member@group:dept    (cycle)
~~~

If recursive traversal lacks cycle detection, the checker can loop forever or suffer DoS.

Required controls:

- Track a **visited set** of processed nodes/edges.
- Bound depth, node/edge counts, deadlines, and compute resources.
- Ensure every traversed edge matches valid relation types and tenant.
- Define clear semantics when a query hits limits: **never PERMIT**, typically INDETERMINATE and fail closed.
- Use indexes, caches, or optimized adjacency queries for common paths.
- Never allow users to submit arbitrary traversal DSLs to read raw graphs or probe hidden objects.

### 8.2. ReBAC does not mean traversing the entire graph

Many systems allow permission expressions such as **viewer = direct viewer OR group member OR parent viewer**, restricted strictly to policy-approved edges. Finding every reachable node does not prove a valid **permission**.

A **deny-overrides** rule can also block a valid ALLOW path, such as when a document is locked or marked non-exportable. Define combining algorithms explicitly instead of assuming "finding one ALLOW path ignores every DENY".

## 9. TypeScript example: bounded, fail-closed relationship evaluator

This example implements a **simplified ReBAC model**:

- **Tenant** has verified memberships; all grant-bearing tuples reside in the same tenant.
- **Group membership** supports nested groups with **group:outer#member@group:inner**.
- **Document** has one **parent folder** verified by the resource authority.
- Viewer, editor, and owner can be assigned directly on the document or on its containing folder.
- **Blocked** on the document or folder overrides all ALLOWs under this example's **deny-overrides** rule.
- Read accepts viewer/editor/owner; update accepts editor/owner; delete accepts only **direct owner on the document**, without inheriting folder owner.
- For **document.delete**, `legalHold` must be false.
- Read on restricted documents additionally requires verified MFA per policy.

These are **lesson-defined semantics**, not the syntax or default behavior of a specific relationship authorization product.

### 9.1. Trusted data types

~~~typescript
type Action =
  | "document.read"
  | "document.update"
  | "document.delete";

type Decision =
  | "PERMIT"
  | "DENY"
  | "NOT_APPLICABLE"
  | "INDETERMINATE";

type SubjectType = "user" | "group";
type ObjectType = "group" | "document" | "folder";
type Relation = "member" | "viewer" | "editor" | "owner" | "blocked";

type VerifiedPrincipal = {
  id: string;
  active: boolean;
  activeTenantId: string;
};

type TenantMembership = {
  userId: string;
  tenantId: string;
  active: boolean;
};

type DocumentResource = {
  id: string;
  tenantId: string;
  folderId: string | null;
  classification: "public" | "internal" | "restricted";
  legalHold: boolean;
  deleted: boolean;
  version: number;
};

type RelationTuple = {
  tenantId: string;
  objectType: ObjectType;
  objectId: string;
  relation: Relation;
  subjectType: SubjectType;
  subjectId: string;
  active: boolean;
  expiresAtMs: number | null;
};

type VerifiedGraphSnapshot = {
  tenantId: string;
  policyVersion: string;
  graphVersion: string;
  complete: boolean;
  expiresAtMs: number;
  tuples: readonly RelationTuple[];
};

type RequestContext = {
  nowMs: number;           // Server clock.
  mfaVerified: boolean;    // Verified from session.
};

type EvaluationInput = {
  principal: VerifiedPrincipal;
  membership: TenantMembership | null;
  document: DocumentResource;
  action: Action;
  graph: VerifiedGraphSnapshot;
  context: RequestContext;
};
~~~

**Critical condition:** the word **Verified** in type names describes only a contract. It **does not prove** the object was verified. Data must be checked by a server adapter for source, runtime schema, tenant, state, version, and completeness before calling the evaluator.

If the PIP returns **only a partial graph** yet sets **complete=true**, the evaluator can yield wrong decisions. **complete** must be a guaranteed property of the read path, never accepted from a client body.

### 9.2. Resolving nested group membership

Group membership relations can look like:

~~~text
group:finance#member@user:usr-an
group:department#member@group:finance
group:regional#member@group:department
~~~

User An is then a direct member of finance and an indirect member of department and regional **if** policy permits nested membership. The function below uses a visited set and processing cap to avoid infinite loops.

~~~typescript
function tupleActive(
  tuple: RelationTuple,
  tenantId: string,
  nowMs: number
): boolean {
  return (
    tuple.tenantId === tenantId &&
    tuple.active &&
    (tuple.expiresAtMs === null || tuple.expiresAtMs > nowMs)
  );
}

type SubjectRef = {
  type: SubjectType;
  id: string;
};

function resolveGroups(
  principalId: string,
  tenantId: string,
  graph: VerifiedGraphSnapshot,
  nowMs: number
): Set<string> | null {
  const result = new Set<string>();
  const seenSubjects = new Set<string>(["user:" + principalId]);
  const queue: SubjectRef[] = [{ type: "user", id: principalId }];

  const MAX_VISITED = 300;
  let visited = 0;

  while (queue.length > 0) {
    if (++visited > MAX_VISITED) {
      // Do not allow when traversal exceeds safety limit.
      return null;
    }
    const subject = queue.shift()!;

    for (const tuple of graph.tuples) {
      if (!tupleActive(tuple, tenantId, nowMs)) continue;
      if (tuple.objectType !== "group" || tuple.relation !== "member") {
        continue;
      }
      if (tuple.subjectType !== subject.type) continue;
      if (tuple.subjectId !== subject.id) continue;

      const groupId = tuple.objectId;
      const key = "group:" + groupId;
      if (!seenSubjects.has(key)) {
        seenSubjects.add(key);
        result.add(groupId);
        queue.push({ type: "group", id: groupId });
      }
    }
  }

  return result;
}
~~~

Key takeaways:

- The function **does not** permit if graph traversal exceeds the limit; `null` means **inconclusive**, not a proven empty group set.
- Traversal follows only **member** relations on **group** objects within the matching tenant; it does not follow arbitrary edges.
- The function uses simple loops scanning tuples repeatedly, which is suboptimal for large graphs. Production should use adjacency indexes, graph queries, or dedicated engines with deadlines/limits.
- **Group cycles** are halted by the visited set. This does not replace validating graph data integrity when granting relationships.
- If the graph snapshot is under-paginated, lacks consistency guarantees, or lost data, handle as **INDETERMINATE/fail closed** rather than returning an empty `Set` as complete truth.

### 9.3. From relationships to document decisions

~~~typescript
function subjectMatches(
  tuple: RelationTuple,
  principalId: string,
  groups: ReadonlySet<string>
): boolean {
  return (
    (tuple.subjectType === "user" && tuple.subjectId === principalId)
    || (tuple.subjectType === "group" && groups.has(tuple.subjectId))
  );
}

function relationCanGrant(
  relation: Relation,
  action: Action,
  inheritedFromFolder: boolean
): boolean {
  switch (action) {
    case "document.read":
      return relation === "viewer"
        || relation === "editor"
        || relation === "owner";
    case "document.update":
      return relation === "editor" || relation === "owner";
    case "document.delete":
      // Do not inherit delete permission from folder in this policy.
      return !inheritedFromFolder && relation === "owner";
  }
}

function evaluateRelationshipAccess(
  input: EvaluationInput
): Decision {
  const { principal, membership, document, graph, context, action } = input;

  if (!principal.active || document.deleted) return "DENY";
  if (!Number.isFinite(context.nowMs)) return "INDETERMINATE";

  if (
    principal.activeTenantId !== document.tenantId ||
    !membership?.active ||
    membership.userId !== principal.id ||
    membership.tenantId !== document.tenantId
  ) return "DENY";

  if (
    !graph.complete ||
    graph.tenantId !== document.tenantId ||
    !Number.isFinite(graph.expiresAtMs) ||
    graph.expiresAtMs <= context.nowMs ||
    !graph.policyVersion ||
    !graph.graphVersion
  ) return "INDETERMINATE";

  if (action === "document.delete" && document.legalHold) {
    return "DENY";
  }

  const groups = resolveGroups(
    principal.id, document.tenantId, graph, context.nowMs
  );
  if (groups === null) return "INDETERMINATE";

  const applicable = graph.tuples.filter(tuple => {
    if (!tupleActive(tuple, document.tenantId, context.nowMs)) {
      return false;
    }

    const direct = tuple.objectType === "document"
      && tuple.objectId === document.id;
    const viaFolder = tuple.objectType === "folder"
      && document.folderId !== null
      && tuple.objectId === document.folderId;

    return (direct || viaFolder)
      && subjectMatches(tuple, principal.id, groups);
  });

  // DENY is defined as a guard spanning both object and folder.
  if (applicable.some(tuple => tuple.relation === "blocked")) {
    return "DENY";
  }

  const hasAllow = applicable.some(tuple => {
    const viaFolder = tuple.objectType === "folder";
    return relationCanGrant(tuple.relation, action, viaFolder);
  });
  if (!hasAllow) return "NOT_APPLICABLE";

  // ABAC guardrail independent of relationship path.
  if (document.classification === "restricted" && !context.mfaVerified) {
    return "DENY";
  }

  return "PERMIT";
}
~~~

Illustrative behaviors:

| Condition | Result |
| --- | --- |
| An is member of group with viewer on folder containing doc-81 | Can PERMIT `document.read` |
| Same viewer relationship yet calls `document.update` | `NOT_APPLICABLE`, PEP blocks |
| An is direct editor on doc-81 | Can PERMIT read/update |
| An is owner of folder, calls delete on doc-81 | Cannot delete automatically per example rule |
| An is direct owner of doc-81, no legal hold | Can PERMIT delete if other conditions pass |
| `blocked` exists on document or folder | DENY despite remaining ALLOW |
| Restricted document without MFA | DENY |
| Missing graph/expired snapshot | INDETERMINATE, PEP blocks |
| User holds all relations in north while document is in south | DENY |

### 9.4. Evaluator limitations to state clearly

The code above **is not a production engine** because:

1. It supports only one parent folder, not **multi-level folders/projects** or multi-parent graphs.
2. It assumes resource metadata, `folderId`, and tuples **were verified by the PIP/server**, with valid runtime schemas and zero cross-tenant edges. Production must verify the folder belongs to the resource's tenant and was not modified unlawfully.
3. Snapshot `complete=true` is not verified by the function itself; the adapter must ensure it includes all relevant edges, including `blocked`, group memberships, and grants.
4. It does not handle **policy combining** across multiple systems/tenants or other deny styles; it applies only lesson-defined deny-overrides.
5. It lacks direct per-action grants beyond viewer/editor/owner; other permissions need explicit definitions.
6. It omits field-level projections, obligations, purpose-of-use, owner transfers, and approval workflows.
7. Graph membership changes after snapshot capture could let stale PERMITs work during the freshness window; set SLAs and revocation sync mechanisms.
8. If data arrives via public APIs, TypeScript does not protect runtime against spoofed JSON; validate sources, signatures/channels, and tenant isolation.
9. A relationship check returning PERMIT does not guarantee a mutation happens before permissions change; address **TOCTOU**.
10. The illustrative membership-lookup loop is expensive. Large-scale graphs require indexed lookups and complexity/deadline bounds.

### 9.5. PEP executes only when PERMIT matches the exact request

~~~typescript
async function updateProtectedDocument(
  principal: VerifiedPrincipal,
  documentId: string,
  validatedPatch: { title: string },
  services: {
    loadResourceAndContext: (
      id: string, principal: VerifiedPrincipal
    ) => Promise<EvaluationInput>;
    updateAtVersion: (
      id: string, tenantId: string, version: number,
      patch: { title: string }
    ) => Promise<"committed" | "conflict">;
  }
): Promise<"committed" | "conflict" | "denied"> {
  const input = await services.loadResourceAndContext(documentId, principal);

  // Do not trust action from body; action is determined server-side.
  input.action = "document.update";
  if (input.principal.id !== principal.id ||
      input.document.id !== documentId) {
    return "denied";
  }

  const decision = evaluateRelationshipAccess(input);
  if (decision !== "PERMIT") return "denied";

  // In production, updateAtVersion must enforce consistency for concurrent
  // relation/grant changes as well, not just document.version.
  return services.updateAtVersion(
    input.document.id,
    input.document.tenantId,
    input.document.version,
    validatedPatch
  );
}
~~~

**The function illustrates enforcement only.** Callers must ensure `loadResourceAndContext` fetches resource, tenant, membership, graph, and MFA from authoritative sources; **never** build inputs from the request body. In real implementations, action, principal, and resource bindings should be server-created immutable values rather than mutating the policy input object as in the short snippet above.

Never implement **catch all errors -> return PERMIT**. Graph service timeouts, membership query failures, incomplete snapshots, and `INDETERMINATE` decisions must **fail closed**.

## 10. PostgreSQL example: relationship authorization via nested groups

To illustrate how relationships are queried server-side, assume an app stores:

- **documents(id, tenant_id, folder_id, deleted_at)**.
- **tenant_memberships(tenant_id, user_id, active)**.
- **group_memberships(tenant_id, group_id, subject_type, subject_id, active, expires_at)**.
- **document_relations(tenant_id, document_id, relation, subject_type, subject_id, active, expires_at)**.
- **folder_relations(tenant_id, folder_id, relation, subject_type, subject_id, active, expires_at)**.

Relation tables allow only subject types **user** or **group** and relations **viewer/editor/owner/blocked**; group memberships can reference groups. Real schemas need appropriate FKs/checks/indexes protecting tenants and relation types.

Illustrative query for **document.read** on a server-verified document and tenant:

~~~sql
-- $1 = verified_user_id from session
-- $2 = verified_active_tenant_id
-- $3 = requested_document_id (client-chosen, still checked by server)
WITH RECURSIVE member_groups(group_id) AS (
    SELECT gm.group_id
    FROM group_memberships AS gm
    WHERE gm.tenant_id = $2
      AND gm.subject_type = 'user'
      AND gm.subject_id = $1
      AND gm.active = TRUE
      AND (gm.expires_at IS NULL OR gm.expires_at > CURRENT_TIMESTAMP)

    UNION

    SELECT gm.group_id
    FROM group_memberships AS gm
    JOIN member_groups AS mg
      ON gm.subject_type = 'group'
     AND gm.subject_id = mg.group_id
    WHERE gm.tenant_id = $2
      AND gm.active = TRUE
      AND (gm.expires_at IS NULL OR gm.expires_at > CURRENT_TIMESTAMP)
),
authorized_subjects AS (
    SELECT 'user'::text AS subject_type, $1::text AS subject_id
    UNION ALL
    SELECT 'group'::text, group_id FROM member_groups
),
applicable_relations AS (
    SELECT dr.relation
    FROM document_relations AS dr
    JOIN authorized_subjects AS s
      ON s.subject_type = dr.subject_type
     AND s.subject_id = dr.subject_id
    WHERE dr.tenant_id = $2
      AND dr.document_id = $3
      AND dr.active = TRUE
      AND (dr.expires_at IS NULL OR dr.expires_at > CURRENT_TIMESTAMP)

    UNION ALL

    SELECT fr.relation
    FROM documents AS d
    JOIN folder_relations AS fr
      ON fr.tenant_id = d.tenant_id
     AND fr.folder_id = d.folder_id
    JOIN authorized_subjects AS s
      ON s.subject_type = fr.subject_type
     AND s.subject_id = fr.subject_id
    WHERE d.id = $3
      AND d.tenant_id = $2
      AND fr.active = TRUE
      AND (fr.expires_at IS NULL OR fr.expires_at > CURRENT_TIMESTAMP)
)
SELECT d.id
FROM documents AS d
WHERE d.id = $3
  AND d.tenant_id = $2
  AND d.deleted_at IS NULL
  AND EXISTS (
      SELECT 1
      FROM tenant_memberships AS m
      WHERE m.tenant_id = d.tenant_id
        AND m.user_id = $1
        AND m.active = TRUE
  )
  AND NOT EXISTS (
      SELECT 1
      FROM applicable_relations AS ar
      WHERE ar.relation = 'blocked'
  )
  AND EXISTS (
      SELECT 1
      FROM applicable_relations AS ar
      WHERE ar.relation IN ('viewer', 'editor', 'owner')
  );
~~~

Explanation:

1. **member_groups** computes the set of groups to which the user belongs directly or indirectly. Recursive **UNION** deduplicates entries, preventing simple cycles from generating infinite group ID copies; query resource limits are still required.
2. **authorized_subjects** includes the user directly and the groups they are members of.
3. **applicable_relations** gathers permissions from the document and parent folder; the model assumes viewer/editor/owner on the folder inherits read permission down to documents.
4. **NOT EXISTS blocked** enforces deny-overrides per the example.
5. **Tenant membership and d.tenant_id** are mandatory. Relations in another tenant can never grant permissions on the current document.
6. If no viewer/editor/owner path exists, the query returns 0 rows => **no PERMIT evidence**.

**Limitations:** This is solely an educational query for `document.read`. It does not handle custom nested-group role policies, multi-level resource hierarchies, other action permissions, ABAC classification/MFA, legal holds, disabled user states, tenant membership expiration, delegation, valid cross-tenant sharing, or other deny rules. Do not use it directly as a substitute for a production authorization engine.

Ensure **statement timeouts, complexity limits**, indexes on tenant/object/relation/subject, schema validation, and separate verification of whether query results match current grant state per SLA. This query does not replace transactions or strong guarantees under concurrent updates.

### 10.1. Never let clients control relation queries

Wrong:

~~~typescript
// WRONG: client can choose subject/relation and omit tenant filter.
const allow = await graph.hasRelation({
  userId: request.body.userId,
  objectId: request.body.objectId,
  relation: request.body.relation
});
~~~

Right principle:

~~~typescript
const allow = await authorization.check({
  principalId: verifiedSession.userId,
  action: "document.read",
  resourceId: verifiedDocument.id,
  tenantId: verifiedDocument.tenantId,
  context: trustedServerContext
});
~~~

This is a **pseudocode contract**. Passing parameters with the right names is insufficient if `verifiedSession`, `verifiedDocument`, or `authorization` still receive forged data; verify exact sources, results, and trust boundaries.

### 10.2. Relation store and resource store in separate databases

A system may store the relationship graph in a service separate from the database holding documents. Then no single SQL transaction covers both. Define:

- Which source is authoritative for parent, owner, and tenant.
- When creating or deleting a resource, the update order between graph and data store.
- When share permissions lapse or a document moves folders, how in-flight requests during propagation are handled.
- Whether **consistency tokens, graph revisions, authz epochs**, or online checks satisfy requirements.
- When a step fails, which operations must fail closed and which require retry/reconciliation.

You cannot infer from **a graph query returning ALLOW at one snapshot** that the resource store remains in that corresponding state when a mutation commits.

## 11. Relationship-changing operations require protected workflows

Not all relationship writes are equal:

| Change | Risk | Permission/workflow to examine |
| --- | --- | --- |
| Add viewer to document | Opens document read access | `document.share` and eligible recipient constraints |
| Add editor | Opens edit access | Permission to share editor may differ from viewer |
| Promote viewer to owner | Escalates admin/sharing rights | Dedicated ownership transfer, approval if needed |
| Add user to group | User gains group's indirect rights | `group.member.manage` and group scope |
| Assign group as member of another group | Opens multi-level permissions | Check cycles, tenant, blast radius |
| Change parent folder/project | Can shift inherited permissions | Move/reparent rights on both source and destination |
| Add `blocked` relation | Blocks access despite ALLOW | Policy/ACL management, impact audit |
| Remove `blocked` relation | Can re-enable existing ALLOWs | Controlled privilege-opening action |
| Revoke group membership | Removes indirect permissions | Revoke + re-evaluate many related objects |
| Offboard user from tenant | Must stop access via old paths | Coordinated membership/revoke/delegation/credential handling |

**Never treat deleting a DENY as less sensitive than adding an ALLOW.** Under deny-overrides, removing `blocked` can reactivate old ALLOWs.

### 11.1. Safety when adding an edge

A solid processing pipeline:

~~~text
REQUEST add document:doc-81#editor@user:usr-binh
  -> Authenticate actor
  -> Resolve doc-81 + real tenant
  -> Check actor is allowed to grant editor in this scope
  -> Check subject is eligible to receive in exact tenant
  -> Validate relation type and graph invariants
  -> Commit tuple + audit/outbox in available transaction
  -> Propagate invalidation / update graph snapshot
  -> Report committed, propagating, or verified per real status
~~~

**Never turn a client-sent relation name into an arbitrary SQL/graph expression.** Use enums/allowlists and dedicated policies defining which tier manages which relations.

### 11.2. Eventual consistency and revoked permissions

When a user is removed from a group, permissions at the PDP may linger if caches hold an old snapshot. Track:

- **Revocation commit time:** when did the relationship source change?
- **Propagation lag:** have PDPs/PEPs/caches received the change?
- **Time to enforce:** do new requests still receive PERMIT via the old relationship path?
- **Alternative grants:** does effective permission remain via another relation?

Never declare **effective permissions fully revoked** merely because one tuple was deleted. Account for remaining relationship paths and cache/version mechanisms.

## 12. Caching and freshness of relationship decisions

Wrong cache examples:

~~~text
cache["doc-81"] = PERMIT
cache["document.read"] = true
~~~

These two keys fail to separate **user, tenant, action, relationship revision, or context**. User B could inherit permissions from user A's decision.

Fields to consider:

~~~text
principalId, effectivePrincipalId, action,
resourceType, resourceId, tenantId,
graphRevision, policyVersion, resourceVersion,
membershipVersion, relevantABACContext,
delegationScope, authzEpoch
~~~

Not every system puts every field into the key; invalidation/revalidation can substitute. However, **every attribute affecting the decision** must be protected from unsafe cache reuse.

### 12.1. Group changes have a wide blast radius

When the finance group changes membership, thousands of documents may be affected. Invalidating cache entries for just one document or one user is insufficient when group relationships span many recipients.

You need dependency tracking, group/tenant version epochs, or an authorization service layer guaranteeing freshness. If the graph is too complex to pinpoint all cache keys, consider **shorter TTLs or online rechecks** for sensitive actions.

### 12.2. A PERMIT decision is not an unbounded bearer capability

A PERMIT at `t0` is valid only for the evaluated request/scope and conditions within the committed consistency window. It must never be reused to:

- update another resource;
- download files through another path;
- alter relationships;
- execute a job hours later without checking permissions/delegation;
- operate in another tenant;
- bypass a new ABAC rule such as legal hold or classification.

**A valid authentication token** also does not prove underlying group memberships and grants remain valid. For sensitive revocations, maintain current entitlement resolution.

## 13. TOCTOU: Relationships change while an action is running

A classic race:

1. A `PATCH doc-81` request checks that user An belongs to the finance group.
2. Based on graph revision v45, the PDP returns PERMIT.
3. Admin removes An from the group; graph revision advances to v46.
4. The request uses PERMIT v45 and still writes `doc-81` after revocation.

This is **time-of-check to time-of-use (TOCTOU)**. A `document.version` condition in the DB detects only resource edits; it does not necessarily detect graph membership changes in another system.

Guarantee tiers to distinguish:

| Commitment | Requirement | Limitation |
| --- | --- | --- |
| New permissions apply within a maximum lag | TTL, event invalidation, revalidation, lag monitoring | Window of stale PERMIT exists |
| Requests starting after revoke commits must DENY | Fresh revision check/online graph at request start | Requires graph/PEP synchronization |
| Mutations committing after revoke must DENY | Coordinated transactions, locking, commit-time authz epoch/check | Harder when graph and DB live in separate services |
| Jobs running after revoke must not proceed | Re-evaluate permissions at run time or explicitly revocable delegation | Never infer from enqueue-time PERMIT |

**Calling the PDP a second time does not guarantee zero races** if revocation can still occur between the final check and commit. Choose a consistency model matching the action and state guarantees accurately.

When high consistency is required, permissions and data may need to share the same transaction domain or use a verifiable coordination protocol. If the product guarantees only eventual consistency, never claim "immediate revocation".

## 14. Service principals, delegation, and asynchronous tasks

In backend environments, not every request arrives directly from a user's browser. A service may query the graph to run reports, sync files, or send notifications. Distinguish:

- **Actor:** executing service identity, e.g., **svc-export-worker**.
- **Effective principal:** user on whose behalf the service is allowed to act, e.g., **usr-an**.
- **Delegated scope:** delegated action, resource/tenant, duration, and conditions.
- **Relationship evidence:** groups, owner, ACLs, and grants belonging to the user or workload required by policy.

A worker holding technical rights to read many documents for system tasks **must never use that privilege to run an export requested by an unauthorized user**. This is a **confused deputy** risk.

Example:

~~~text
job-901:
  actor = service:svc-export-worker
  effectiveUser = user:usr-an
  requestedAction = document.export
  target = document:doc-81
  tenant = north
  submittedAt = t0
  executesAt = t1

Policy must define:
  at t1 check current user permissions?
  or does the job carry a pre-locked delegated grant with scope/expiry/revocation?
~~~

If policy requires permissions **at execution time**, removing the user from the group between `t0` and `t1` must cause the worker to **DENY**. If the organization allows pre-locked delegated grants at enqueue time, keep separate proof of delegation, duration, revocability, and exact object/action limits; never reuse an indefinite old PERMIT.

### 14.1. Batch and list authorization

A bulk download API receives an array of documents:

~~~json
{
  "documentIds": ["doc-81", "doc-82", "doc-s-99"]
}
~~~

Check:

1. Does the user/service have permission to invoke **document.download** or **document.export**?
2. What are each document's real tenant, project, parent, and state?
3. Does the relationship graph yield PERMIT for each document/action?
4. Do ABAC/field-level and classification policies block any item?
5. Does the API process the batch **atomically** or allow partial results per contract, never silently exporting DENIED items?

**Never check `doc-81` and treat the entire array as authorized.** A PERMIT for one object does not apply to another.

### 14.2. Search and discover permission

Search APIs may use group/folder/project relationships to filter candidates, yet **must protect every result**, including titles, snippets, counts, facets, and autocomplete if those fields can leak data.

Example:

~~~text
user -> member of group-finance
group-finance -> viewer folder-budget
folder-budget -> parent_of doc-81

Search result doc-81 may appear if discover/read policy passes.
Search result doc-s-99 from tenant south must be blocked.
~~~

The graph may suffice for **discover permission** yet be insufficient for **document.read** or **document.export**. Never pull raw records from an index and merely hide the **Open** button, because titles/snippets have already leaked.

If the search index uses a stale ACL snapshot after group membership revocation, apply prefiltering/reauthorization/versioning or restrict features like exact counts/facets when freshness cannot be guaranteed.

### 14.3. Direct shares, signed URLs, and exported data

A **viewer@user** relation is only one of many access paths. A pre-signed file download URL or an already-sent CSV can remain usable for the URL's lifetime even after the tuple is revoked.

When designing revocation, account for off-graph capabilities: signed URLs, sessions, download tokens, browser caches, webhooks, emails, and downloaded data. **Revoking a relationship does not automatically invalidate every issued capability**; manage TTLs, revocation, and commitment scopes accordingly.

## 15. Auditing, relationship tracing, and privacy

A decision based on multiple graph edges is hard to explain if logged merely as **allowed=true**. Audits can record **reasons and provenance** safely:

~~~json
{
  "requestId": "req-702",
  "actorPrincipalId": "usr-an",
  "action": "document.read",
  "resourceType": "document",
  "resourceId": "doc-81",
  "resourceTenantId": "north",
  "policyVersion": "rebac-policy-v8",
  "graphRevision": "graph-rev-146",
  "authorizationDecision": "PERMIT",
  "decisionReason": "folder_viewer_via_group",
  "relationEvidence": {
    "groupReference": "group-finance",
    "folderReference": "folder-budget",
    "pathLength": 3
  },
  "enforcementOutcome": "allowed",
  "executionOutcome": "completed"
}
~~~

**You do not need to log the entire graph path** if it contains sensitive details about members, organizations, or personal profiles. Log reference IDs or appropriate reason codes; restrict detailed provenance views to authorized auditors. For some use cases, store full evidence in a more strictly protected audit store.

Auditing relationship-management actions needs additional fields:

| Field | Example | Purpose |
| --- | --- | --- |
| **actorPrincipalId** | `usr-admin` | Who created/deleted the relation |
| **targetSubject** | `user:usr-binh` | Person/group gaining or losing the relation |
| **object/relation** | `document:doc-81#editor` | Modified permission |
| **tenantId** | `north` | Trusted scope |
| **operation** | `relation.add` / `relation.revoke` | Operation |
| **authorizationDecision** | `PERMIT` | Was actor permitted to manage the relation |
| **graphRevision** | `v146 → v147` | Graph version tracking |
| **changeOutcome** | `committed/pending/conflict` | Distinguishes authorized vs. persisted |
| **propagationStatus** | `pending/acknowledged` | Synchronization status |
| **reason/approvalReference** | `project_handover` | Business justification when needed |

**PERMIT for `relation.add` does not mean the tuple committed.** Separate the authorization decision, database result, and propagation status across caches/PDPs.

### 15.1. Metrics and alerts

| Metric or signal | Meaning |
| --- | --- |
| **rebac_checks_total** by action/decision | Relationship evaluation volume |
| **rebac_indeterminate_total** | Graph/PIP errors, exceeded query limits, or missing snapshots |
| **rebac_traversal_depth** | Complexity of relationship paths; helps detect abnormal graphs |
| **rebac_pdp_latency_ms** | Decision latency |
| **rebac_cache_stale_total** | Decisions using stale or unverifiable revisions |
| **relationship_grants_total** | New permission relationships created by relation type |
| **relationship_revocations_total** | Relationship revocation volume |
| **rebac_cross_tenant_denied_total** | Requests blocked due to invalid cross-tenant relation/scope |
| **rebac_enforcement_mismatch_total** | PDP returned DENY yet a side effect still occurred |
| **graph_propagation_lag_seconds** | Lag from commit to enforcement points |
| **sensitive_relation_changes_total** | Owner transfers, adding group admins, removing `blocked` |

Never use unbounded **userId/groupId/documentId** as metric labels if that causes cardinality explosion; keep such details in access-controlled audits/logs.

Alerts deserving special attention:

- User adds themselves to an admin group and immediately exercises sensitive privileges.
- A group is attached to another group with broader scope than expected.
- Document is reparented into a folder where the actor holds rights, creating a new read path.
- Grant revoked yet PERMIT still appears via stale snapshots or another relationship path.
- A service principal repeatedly checks or loads objects outside its delegated scope.
- Repeated graph lookups failing due to depth caps or cycles.
- **DENY** event yet database committed the action: potential PEP bypass.

**An alert is an investigative signal, not proof of an attack.** Inspect resource metadata, group memberships, policy revisions, and other active grant paths before confirming a privilege escalation.

## 16. Testing server-side relationship checks

For hands-on testing, configure:

- Tenants **north** and **south**.
- Users **usr-an**, **usr-binh**, **usr-chi**, and service **svc-export**.
- Group **finance** in north and group **legal** in south.
- Group **finance** is a member of group **department** in north.
- Folder **budget** in north; `doc-81` sits inside folder budget.
- Document `doc-82` belongs to another project in north; `doc-s-99` belongs to south.
- An is a member of finance; finance holds viewer on folder budget.
- Bình holds direct editor on `doc-81`.
- Chi has no grant on `doc-81`.
- A `blocked` relation added specifically for a user/group to test deny-overrides.

Test matrix:

| Scenario | Expected |
| --- | --- |
| An reads doc-81 via group finance and folder budget | Can PERMIT per inheritance rule |
| An edits doc-81 while only viewer | Do not PERMIT |
| Bình edits doc-81 via direct editor | Can PERMIT if other conditions pass |
| Chi reads doc-81 with no qualifying relationship | `NOT_APPLICABLE`, PEP blocks |
| An attempts to read doc-s-99 in south | DENY due to invalid tenant/scope |
| Client alters `tenantId` header to south | Does not open access; real tenant from server |
| Client sends `isOwner=true` | Does not yield PERMIT |
| Client sends `viewer` graph tuple in body | Never treat body tuples as authoritative |
| Client swaps `read` action for `delete` in payload | Server still resolves action from business endpoint |
| User has nested groups finance and department | Result matches defined membership path |
| Graph has cycle finance ↔ department | No infinite loop; visited set/limit protects |
| Graph traversal exceeds limit | INDETERMINATE/fail closed, metric emitted |
| `link/reference` relation added between documents | Does not open access unless policy defines it |
| Folder is parent of document without inheritance rule | Parent does not automatically grant access |
| User has both `blocked` and `viewer` on same doc | DENY per deny-overrides policy |
| `blocked` on folder and direct ALLOW on document | Result follows defined precedence, e.g., DENY |
| Folder owner tries to delete document | Cannot automatically delete if policy forbids inheriting |
| Direct document owner with legal hold | DENY delete |
| Restricted document without MFA | DENY per ABAC |
| Tenant membership disabled | DENY even if viewer relation still exists |
| Account disabled | DENY even if group membership remains |
| Relation expires at exact `expiresAt` boundary | No PERMIT past expiration boundary |
| Group membership revoked while cache not invalidated | Must not reuse stale PERMIT past revocation SLA |
| User retains direct viewer after removal from group | Verify effective permission from remaining grant |
| Client attempts to add self as document owner | Share API checks `relation.manage`, rejects self-grant |
| Editor shares owner with another user without authority | DENY |
| North admin manages relationships of a south document | DENY |
| Deleting `blocked` reactivates prior ALLOW | Treated as privilege-opening change; requires authz/audit |
| Adding group as member of another creates a cycle | Validation blocks or safe checker handles per policy |
| Reparent document to another folder | Recomputes scope/ACLs and checks source/dest permissions |
| Incomplete graph snapshot | INDETERMINATE, never infer PERMIT |
| Relationship PDP timeout | PEP fails closed |
| PDP PERMIT for doc-81 reused for doc-82 | Blocked; decision must bind to resource |
| PDP PERMIT for read reused for update | Blocked; action must match |
| Bulk request includes doc-81 and doc-s-99 | Does not process doc-s-99 per batch policy |
| Search returns snippet of doc-s-99 | Blocked per discover/read and tenant |
| Worker uses service grant to export for user who lost rights | Cannot exceed delegated scope/authorization at run time |
| Signed URL continues working after revocation | Check TTL/revocation per capability contract |
| Graph revision changes between check and mutation | Handled per defined TOCTOU SLA/transaction/version |
| Audit lacks principal, tenant, relation provenance | Test catches missing investigative evidence |
| UI hides Share button yet API still allows `relation.add` | Integration test catches server-side vulnerability |

**Do not test only `evaluateRelationshipAccess` in isolation.** Test real APIs, DB access, GraphQL, search, export, file storage, webhooks, and background jobs if used in the product.

### 16.1. Negative tests and tenant invariants

An invariant to preserve:

~~~text
Every edge used as evidence for PERMIT:
  must be valid under the relationship schema,
  must come from an authoritative source,
  must still be active at the policy-required time,
  must lie within the permitted scope/tenant,
  must match the exact action and resource,
  and must not be overridden by an active DENY.
~~~

In test data generation, intentionally construct **colliding IDs across tenants**, graph cycles, parent relations pointing across tenants, expired permissions, parallel ALLOW paths, and corrupted PIP responses. The engine must never produce PERMIT from invalid edges or unknown data.

### 16.2. Testing asynchronous conditions

For example, an export job queued before revocation:

~~~text
t0  usr-an has viewer relationship via finance
t1  API receives request, job is queued
t2  admin revokes usr-an's membership
t3  worker begins export
~~~

If policy requires permissions at `t3`, the worker must **re-check** and DENY when no other ALLOW path exists. If using delegated authorization locked at `t1`, verify delegation proof is unexpired, scoped to exact action/resource, and unrevoked under the corresponding policy.

## 17. Case study: team member reads cross-tenant document

**Context:** A document platform has two tenants, **atlas** and **nova**.

- User An has atlas membership and belongs to atlas's **finance** group.
- Group finance is viewer on folder **budget** in atlas.
- Document **budget-2026** belongs to folder budget.
- Document **acquisition-secret** belongs to tenant nova, with a guessable ID.
- User Bình is direct editor of `budget-2026`, lacking permission to change owners.
- User Chi is shared document `budget-2026` as viewer.
- Folder budget and a child group are permitted to inherit viewer per policy.
- API **GET /documents/{id}** uses `tenantId` and `parentId` supplied by the frontend.
- API **POST /relationships** lets users submit `relation` and `subject` without checking `relation.manage`.
- A PDP caches PERMIT by `documentId` alone, without binding principal/tenant/action.
- An export job is queued before An is removed from group finance.

**Questions:**

1. Via which relationships can An read `budget-2026`? Which other conditions must still be checked?
2. Can An read nova's `acquisition-secret` merely because the client sent `tenantId=atlas`?
3. Why is `parentId` from the frontend not evidence permitting inheritance?
4. If Bình has editor, can Bình grant themselves owner via the relationship API?
5. Does Chi, granted direct viewer, have permission to delete `budget-2026`?
6. If An is removed from group finance, is the read decision guaranteed to become DENY immediately?
7. What vulnerability does caching solely by `documentId` create?
8. If the graph has a group loop A → B → A, what must the checker do?
9. When a user moves a document to another folder, which permissions must be checked and what must be recomputed?
10. Can an export job running after revocation use an enqueue-time PERMIT indefinitely?
11. If the graph PIP times out, should the API trust `isOwner` from the body to proceed?
12. Which fields does an audit event need to reconstruct the permission-granting relationship path?
13. If PDP returns PERMIT yet the mutation commits after the relationship was revoked, what consistency issue arises?
14. Which tests prove `relation.add` cannot be used for broad self-escalation?

**Suggested solutions:**

1. The **member finance → viewer folder budget → document in folder** chain forms a read path if policy allows inheritance. Still requires active principal, tenant membership, real resource/parent, and all ABAC/denies.
2. **No.** The real resource belongs to nova; client-supplied tenant does not define scope; An has no grant in nova.
3. Parent belongs to authoritative resource metadata; trusting the client lets an attacker attach a sensitive document to a folder they can view.
4. **No.** Content editor permission does not equal **relationship.manage/ownership transfer**; dedicated APIs and policies are required.
5. **No**, viewer only contributes a candidate ALLOW for read under the example relation mapping.
6. **Not guaranteed** if An still holds a direct viewer ACL or another group/role path. Furthermore, caches/indexes may lag; check effective permissions and revocation SLAs.
7. One user/tenant/action's PERMIT can be reused by another user or action; bind cache keys and invalidate/revalidate.
8. Track visited nodes and bound graph traversal; fail closed when exceeding limits or unable to evaluate.
9. Check **move/reparent** on source and destination, tenant, inherited rights, ACLs, caches, indexes, and audits; never assume old rights remain valid.
10. **No.** Requires execution-time permission checks or pre-locked delegated grants with explicit scope/expiry/revocation.
11. **No.** Unverifiable PIP data is unknown/`INDETERMINATE`; the PEP must block.
12. Principal/actor, real tenant, action, resource, policy version, graph revision, relation reason/provenance, decision, enforcement outcome, execution outcome, timestamp, and `requestId`.
13. **TOCTOU**; requires transactions/versions/authorization epochs or coordination protocols meeting consistency commitments.
14. Test users with read/editor only trying to self-grant owner, cross tenants, add themselves to admin groups, remove `blocked`, and create cycles; every unauthorized attempt must be blocked server-side with zero tuples written.

## 18. Server-side relationship check implementation checklist

- [ ] Subject authenticated by server; never trust self-claimed `userId`, role, or relation in body/headers.
- [ ] Server/PIP loads **real resource and tenant**, parent/owner, and state from authoritative sources.
- [ ] Relationship schema defines object types, relation types, subject types, and tenant scopes.
- [ ] **Relation → action** mappings and inheritance rules are documented, reviewed, and tested.
- [ ] Never assume every graph path implies authorization.
- [ ] Evaluate nested groups, group memberships, direct ACLs, and other grant sources per policy.
- [ ] Enforce cycle detection, node/edge caps, depth bounds, deadlines, and query cost limits.
- [ ] Missing, erroneous, or expired-snapshot graph data never produces PERMIT.
- [ ] Bind every decision to **principal, action, resource, context, tenant, policy/revision**.
- [ ] Mandatory DENY/ABAC rules apply even when an ALLOW path is found.
- [ ] PEP enforces on the server, never relying on UI or client-side checks.
- [ ] Share, membership, reparent, owner transfer, and revoke APIs are authorized separately.
- [ ] Tuple revocation is reconciled against remaining effective permission paths and cache/graph freshness.
- [ ] Mutations handle TOCTOU, resource versions, graph revisions, and consistency as required.
- [ ] List/search/bulk/export/download/jobs enforce permissions on every protected object/action.
- [ ] Service principals require delegated scopes when acting on behalf of users; prevent confused deputy.
- [ ] Audit relation changes, authorization decisions, and execution outcomes with appropriate access control.
- [ ] Test cross-tenant, BOLA/IDOR, cycles, stale graphs, explicit denies, caches, revocations, and API bypasses.

## Key takeaways

**Server-side relationship checks prove that a principal holds a policy-permitted relationship path to the exact resource for the current action and context, and then enforce the outcome at the server's PEP.** Relationship tuples, group memberships, parent hierarchies, and direct sharing are only **data inputs to the decision**, never unrestricted privileges. The server must verify **tenant, resource, subject, relation type, graph-management authority, policy version, and data freshness**, combining RBAC/ABAC, ACLs, DENY, and BOLA/IDOR testing. **Without a trusted PERMIT or when the graph cannot be verified, deny by default and fail closed.** Control relationship creation/revocation, caching, cycles, TOCTOU, and asynchronous tasks carefully so a path valid at one moment never becomes a vulnerability at another.
