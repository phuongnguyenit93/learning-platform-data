# Resource Hierarchy — Resource Hierarchies in Authorization Systems

## Learning Objectives

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, a *resource* is an object on which a *principal* wants to perform an action. This lesson belongs to the **Resource (supplement 2)** chapter and focuses on the question: **how do parent–child relationships between resources affect authorization decisions?**

After this lesson, you can:

1. Identify resource trees and distinguish **containment relationships**, **ownership relationships**, and **reference links** from **access permission inheritance**.
2. Design explicit permission inheritance rules, covering permissions on parent resources, permissions on child resources, exceptions, and inheritance-stopping boundaries.
3. Apply RBAC, ABAC, and object-level permissions in a multi-tenant system without leaking permissions across resource branches.
4. Verify ancestor chains from server data, check permissions on read/write/move operations, and handle **deny-by-default** policies.
5. Write tests for BOLA/IDOR, resource move operations, parent permission changes, and cross-tenant links; record audits sufficient to explain decisions.

## 1. What Is a Resource Hierarchy?

A **resource hierarchy** is a model that organizes resources into levels or directed relationships, typically from **parent** to **child**. For example, a document management system has organizations (*tenants*), workspaces, projects, folders, and files.

```mermaid
flowchart TD
    T["Tenant: Company A"] --> W["Workspace: Engineering"]
    W --> P["Project: Apollo"]
    P --> F["Folder: Design"]
    F --> D1["Document: API.md"]
    F --> D2["Document: schema.sql"]
    T --> H["Workspace: HR"]
    H --> S["Document: Contracts"]
```

Each node in the diagram is a resource that can have its own identity, type, tenant, and permission policy. Parent–child relationships help the system determine which folder contains a file, which workspace owns a project, or which project owns a task.

In authorization, hierarchical structures typically serve two purposes:

- **Scoping:** a principal allowed to manage resources in workspace A does not automatically manage workspace B.
- **Centralized permission management:** instead of granting permissions manually on thousands of files, a policy can allow a read grant on a folder to apply down to child files.

Crucially, **a resource tree does not create permissions by itself**. Whether permissions are inherited is determined by the **authorization policy**. A document placed inside a folder a user can read is not necessarily readable if it is a confidential document with its own rules.

## 2. Distinguishing Types of Relationships Between Resources

Many authorization bugs arise from confusing one type of relationship with another.

| Relationship | Example | Implication for authorization |
| --- | --- | --- |
| **Containment / parent–child** | Folder `design` contains `api.md` | Can serve as a basis for permission inheritance if policy permits |
| **Ownership** | `usr_12` created `api.md` | Grants rights only when policy defines owner permissions; not inferred from file location |
| **Membership** | User belongs to project `apollo` | Can confer permissions via RBAC or relationships, depending on project policy |
| **Reference / link** | Document A contains a URL pointing to Document B | Does not automatically grant permission to read B |
| **Dependency** | Task X depends on task Y | Does not automatically grant permission to act on Y |
| **Share / delegation** | Document owner shares directly with `usr_31` | Object-level grant; must verify the granter has sharing rights |

**Example:** A report from tenant B is linked on a wiki page in tenant A. A user permitted to view wiki A is **not** automatically allowed to read report B. If the system supports cross-tenant sharing, it needs a dedicated sharing mechanism with controlled target, scope, granter, and expiration. A URL or foreign-key reference is never enough to cross tenant boundaries.

### 2.1. Trees, DAGs, and General Graphs

Not every application uses the same structure:

- **Tree:** each child node has at most one parent; there is a single ancestor path between a node and the root. Fits tenant → workspace → project → folder → file.
- **DAG (directed acyclic graph):** a resource can have multiple parents, such as a document appearing in multiple collections. You must decide whether permissions derive from **one** or **all** ancestor paths, whether `DENY` takes precedence, and how to prevent unintended exposure.
- **General graph:** relationships may contain cycles or multiple edge types. Policies must control path traversal and edge types; never blindly apply tree-style inheritance across arbitrary edges.

This lesson chooses a **single-parent tree** as the working model. When an application needs multiple parents, you must define the exact semantics of each relationship and prevent cycles before implementing permission derivation.

## 3. Permission Inheritance Rules: Design Before Writing Code

Suppose a document system supports two actions, `resource.read` and `resource.update`, with grants assigned at individual nodes. Several valid models exist, but **you must select and document one exact model**.

| Model | Meaning | Considerations |
| --- | --- | --- |
| **No inheritance** | A grant on a folder applies only to the folder itself | Strict, but requires separate grants on each child or another group mechanism |
| **Downward inheritance** | An `ALLOW` grant on a parent applies to children unless restricted by another policy | Convenient administration; easy to over-grant if admins misunderstand the scope |
| **Bounded inheritance** | A branch sets a boundary and evaluates only grants below that boundary | Suits sensitive folders; requires explicit implementation and testing |
| **Combined ALLOW and DENY** | Inherited permissions from a parent can be explicitly denied at a child | Requires consistent precedence and conflict-resolution rules |

For our running examples, we choose an **illustrative policy**:

1. An `ALLOW` grant on a node applies to that node and its descendants along valid parent–child edges.
2. An explicit `DENY` grant on any node along the evaluated ancestor chain **overrides** `ALLOW` for the same principal and action.
3. Without a matching `ALLOW`, default to **DENY** (*deny by default*).
4. Any node may set `inheritPermissions = false` to **stop evaluating grants from ancestors above it**. Grants on that node itself and below are still evaluated.
5. Never evaluate grants from resources belonging to another tenant. Cross-tenant sharing is a separate flow and must never be simulated by attaching a node to another tenant's tree.

These are **rules chosen for this exercise**, not the universal default behavior of every database, framework, or identity provider. Some systems support denial only on the current node; some lack explicit `DENY` altogether. Never mix semantics within the same API.

### 3.1. Concrete Inheritance Example

```mermaid
flowchart TD
    T["Tenant A"] --> W["Workspace Engineering<br/>ALLOW usr_12: resource.read"]
    W --> F["Folder Public"]
    F --> D["File guide.md"]
    W --> S["Folder Secrets<br/>inheritPermissions=false"]
    S --> K["File keys.md"]
    W --> R["File roadmap.md<br/>DENY usr_12: resource.read"]
```

Under the chosen model:

| Request from `usr_12` | Result | Explanation |
| --- | --- | --- |
| Read `guide.md` | `ALLOW` | Inherits `ALLOW` from workspace |
| Read `roadmap.md` | `DENY` | Direct `DENY` on the file takes precedence |
| Read `keys.md` | `DENY` | The `Secrets` branch stops inheritance; no `ALLOW` exists below |
| Read `keys.md` after granting `ALLOW` on `Secrets` | `ALLOW` | New grant sits within the evaluated portion of the chain, assuming no `DENY` applies |

**Distinguishing two check styles:** some systems require `traverse` or `list` permission on each intermediate folder to walk a path; others let users open a file directly when they hold `read` on the file itself. *Traversal* rules must be defined independently and cannot be universally inferred from `read`.

## 4. Principal, Action, Resource, and Context in a Resource Tree

For a request, the authorization checker receives four categories of input:

```text
authorize(principal, action, resource, context) -> ALLOW | DENY
```

For example, a developer sends a request to read a document:

```http
GET /api/tenants/tenant-a/workspaces/eng/documents/doc-708 HTTP/1.1
Authorization: Bearer <access-token>
```

- **Principal:** the user or service mapped from an **authenticated** session or token.
- **Action:** `resource.read` (or a normalized permission for the actual resource type).
- **Resource:** `doc-708` along with attributes loaded from the server data store: `tenantId`, `parentId`, `classification`, status.
- **Context:** proposed active tenant, timestamp, authentication level, policy version, environmental conditions, or task association.

The path `/tenants/tenant-a/...` is only a **client-proposed scope**. The server must verify which tenant the principal is permitted to operate in, the actual tenant of the document, and all ancestor nodes; never accept the path as proof of permission.

### 4.1. Scoped RBAC Within a Hierarchy

Roles can be assigned at the tenant, workspace, or project level. For example:

| Principal | Scope | Role | Expected applicable scope |
| --- | --- | --- | --- |
| `usr_12` | Workspace `eng` of tenant A | `viewer` | Only resources within `eng` where policy permits inheritance |
| `usr_30` | Project `apollo` of tenant A | `editor` | Resources belonging to `apollo` per role definition |
| `usr_70` | Tenant B | `tenant_admin` | Tenant B resources; does not apply to tenant A |

**A role is a permission assignment relationship, not an ancestor path.** A design may translate roles into appropriate grants during evaluation, but must preserve scope and action boundaries: having permission to edit a document does not imply permission to change ACLs, move folders, or administer a tenant.

### 4.2. ABAC and Object-Level Permissions

ABAC can forbid reading documents with `classification=restricted` if the principal lacks qualifying group membership, or require MFA for export operations. Such conditions can **restrict an inherited `ALLOW`**; permissions on a parent folder must never override security constraints on child resources.

Object-level permissions allow sharing `doc-708` directly with `usr_44`. A direct grant on a file must still pass through the same authentication, tenant checks, and ABAC restrictions. When sharing directly, the system must verify that **the sharer has permission to grant permissions** (`resource.share`) on that exact object; holding `read` does not imply holding `share`.

## 5. Data Model for Resource Trees

In relational databases, a common approach is an **adjacency list**: each node has a `parent_id` pointing to its immediate parent.

```sql
CREATE TABLE resources (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    parent_id TEXT NULL REFERENCES resources(id),
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    inherit_permissions BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE INDEX resources_parent_idx ON resources(parent_id);
CREATE INDEX resources_tenant_parent_idx ON resources(tenant_id, parent_id);

CREATE TABLE resource_acl (
    resource_id TEXT NOT NULL REFERENCES resources(id),
    principal_id TEXT NOT NULL,
    action TEXT NOT NULL,
    effect TEXT NOT NULL CHECK (effect IN ('ALLOW', 'DENY')),
    PRIMARY KEY (resource_id, principal_id, action)
);
```

This is a simplified schema for learning purposes. Production systems need constraints or transactional logic to enforce **same-tenant consistency**, **no cycles**, **valid parent types**, and **no parent on root resources**. The `parent_id` foreign key above **does not automatically enforce** all of these conditions. If IDs are not globally unique, keys and references must include `tenant_id`.

### 5.1. Retrieving a Trusted Ancestor Chain

The following PostgreSQL query retrieves a resource's ancestors **bottom-up**, constrained to the same tenant. The `visited` array prevents infinite loops if data contains an accidental cycle; it is not a replacement for write-time validation.

```sql
WITH RECURSIVE chain AS (
    SELECT id, parent_id, tenant_id, inherit_permissions,
           ARRAY[id] AS visited, 0 AS depth
    FROM resources
    WHERE id = $1 AND tenant_id = $2

    UNION ALL

    SELECT p.id, p.parent_id, p.tenant_id, p.inherit_permissions,
           c.visited || p.id, c.depth + 1
    FROM resources AS p
    JOIN chain AS c ON p.id = c.parent_id
    WHERE p.tenant_id = $2
      AND NOT p.id = ANY(c.visited)
      AND c.depth < 100
      -- If the current node stops inheritance, do not read grants from upper parents.
      AND c.inherit_permissions = TRUE
)
SELECT id, tenant_id, parent_id, inherit_permissions, depth
FROM chain
ORDER BY depth ASC;
```

Note two separate points:

1. **Fetching the ancestor chain** only prepares data for the authorization evaluator; it does not prove the principal has permission on any node.
2. If the chain is broken due to malformed structure, cross-tenant parent, exceeded depth limit, or a detected cycle, the system must **deny** and report a data/policy error. Never treat an abnormally truncated chain as sufficient evidence to allow access.

In practice, closure tables, materialized paths, or native database hierarchy mechanisms can improve performance. Each approach must preserve tenant boundaries and permission consistency when parents change. Client-supplied path strings such as `/tenant-a/eng/apollo/` must never be treated as authoritative sources for deriving permissions.

## 6. Implementing Server-Side Inheritance Checks

The TypeScript example below implements the exact policy from Section 3: **`DENY` precedence**, `inheritPermissions=false`, and **deny by default**. The system has already authenticated the principal before calling this function; nodes and grants are loaded by the server from the database, never taken directly from the request body.

```ts
type Action = "resource.read" | "resource.update";
type Effect = "ALLOW" | "DENY";

type Principal = {
  id: string;
  activeTenantId: string;
  tenantMembershipActive: boolean; // Queried from an authoritative source.
};

type ResourceNode = {
  id: string;
  tenantId: string;
  parentId: string | null;
  inheritPermissions: boolean;
};

type Grant = {
  resourceId: string;
  principalId: string;
  action: Action;
  effect: Effect;
};

type AuthorizationData = {
  // Every node in the map is loaded by the server from a trusted data store.
  nodesById: ReadonlyMap<string, ResourceNode>;
  grants: readonly Grant[];
};

function canAccess(
  principal: Principal,
  action: Action,
  resourceId: string,
  data: AuthorizationData
): boolean {
  if (!principal.tenantMembershipActive) return false;

  const seen = new Set<string>();
  const lineage: ResourceNode[] = [];
  let currentId: string | null = resourceId;

  while (currentId !== null) {
    if (seen.has(currentId) || lineage.length >= 100) return false;
    seen.add(currentId);

    const node: ResourceNode | undefined = data.nodesById.get(currentId);
    if (!node || node.tenantId !== principal.activeTenantId) return false;
    lineage.push(node);

    // Grants on this node still apply; grants above it no longer apply.
    if (!node.inheritPermissions) break;
    currentId = node.parentId;
  }

  const applicableIds = new Set(lineage.map(node => node.id));
  const applicableGrants = data.grants.filter(grant =>
    applicableIds.has(grant.resourceId) &&
    grant.principalId === principal.id &&
    grant.action === action
  );

  if (applicableGrants.some(grant => grant.effect === "DENY")) return false;
  return applicableGrants.some(grant => grant.effect === "ALLOW");
}
```

**Example assumptions:** `nodesById` contains all ancestors to evaluate; a valid root node has `parentId=null`. When a node stops inheritance, the chain terminates intentionally. This code **does not yet** implement ABAC policies, roles, or groups; additional conditions must be evaluated by the overall authorization engine before executing an action. A resource marked private or requiring MFA cannot be permitted solely because `canAccess` returns `true`.

In production systems, load and verify the entire chain under an appropriate transaction/snapshot, detect incomplete chains, and validate structural integrity; never let callers construct `nodesById` or `grants`. If using RLS (*Row-Level Security*), treat it as an extra defense layer while still defining explicit API access policies; a query returning empty results does not replace complete business authorization checks.

### 6.1. Additional Conditions Before Returning `ALLOW`

A realistic flow can be structured as follows:

```mermaid
flowchart TD
    A["Receive request"] --> B["Authenticate token/session"]
    B -->|Invalid| U["401 Unauthorized"]
    B -->|Valid| C["Identify principal and permitted tenant"]
    C --> D["Load resource + ancestor chain from server"]
    D -->|Wrong tenant/structure| X["DENY"]
    D --> E["Evaluate grants and permission inheritance"]
    E -->|No ALLOW / has DENY| X
    E --> F["Check ABAC, resource type, and context conditions"]
    F -->|Not satisfied| X
    F --> G["Execute action within verified scope"]
```

When a resource is not found, the API may return `404 Not Found`; when authentication is valid but permission is missing, it may return `403 Forbidden` or `404` to hide resource existence, depending on data-disclosure policy. Denials must still be enforced consistently on the backend.

## 7. Structural Changes Must Re-Trigger Permission Checks

A resource hierarchy is not immutable data. Operations that modify the tree can alter permissions across an **entire subtree**, even when ACLs remain unchanged.

### 7.1. Moving Resources (`move`)

Suppose `folder-private` is readable only by administrators. Someone with permission to edit `folder-private`'s metadata attempts to move it into `folder-public`, where all employees inherit `resource.read`. If the system automatically inherits permissions from the new parent, every file in the private folder could be exposed.

Before a `move`, the server must verify at minimum:

1. The principal has permission to move the resource under policies for both **source** and **destination** (e.g., `resource.move`, `resource.attach`), not inferred from `read`.
2. The source node and new parent are compatible types; never move a node under one of its own descendants.
3. Tenant/scope boundaries are preserved; forbid cross-tenant moves unless a dedicated workflow exists.
4. Classification levels, inheritance boundaries, and effective ACLs of the **post-move subtree** do not introduce unintended access.
5. Parent–child relationships and related indexes/caches are updated **consistently**, with before/after move audits recorded.

Pre-write permission checks and tree updates should run within a transaction or appropriate consistency mechanism to prevent *time-of-check to time-of-use* (TOCTOU) issues. If post-move policy consequences cannot be evaluated safely, **denying the operation** is the reasonable choice.

### 7.2. Changing Permissions on a Parent Node

Adding `ALLOW` on a root folder can open access to thousands of child nodes. Revoking a grant on a parent removes inherited access across the entire subtree, though direct grants on children may still allow access under the chosen policy. Clarify the business meaning of **revoking permissions**: revoking a single parent grant versus revoking all permissions across the subtree. Those two operations are not identical.

If the system caches authorization decisions, it must have invalidation or time-to-live bounds when ACLs, memberships, tenants, parent–child links, or resource attributes change. A cache keyed on `resourceId` while ignoring `principalId`, `tenantId`, `action`, or policy version easily serves wrong permissions.

### 7.3. Deleting, Restoring, and Copying

- **Deleting:** deleting a parent node must define the fate of child nodes and required permissions; `delete` on a parent does not automatically imply permission to delete the entire subtree.
- **Restoring:** returning a resource to its old or a new location requires re-evaluating effective ACLs and tenant scope.
- **Copying:** do not automatically copy sensitive ACLs to a new resource unless policy permits it; determine ownership and inheritance rules at the destination.

## 8. Common Vulnerabilities in Hierarchical Authorization

| Vulnerability | Example | Prevention |
| --- | --- | --- |
| **BOLA/IDOR** | Changing `/documents/doc-708` to another user's document ID | Check permissions on the actual object rather than relying on login alone |
| **Permission-level path traversal** | Caller passes `/workspace/public/../private/secret` | Canonicalize paths safely and resolve via resource ID/server-side hierarchy; never infer permissions from self-reported path strings |
| **Inheritance across wrong relationship types** | Having a link to a report grants read access to the report | Only policy-defined parent–child edges participate in inheritance; links grant no rights |
| **Cross-tenant leakage** | Grant in tenant A is evaluated for a file in tenant B | Verify tenant on principal, resource, and the entire ancestor chain |
| **Missing boundary on sensitive branches** | Secret file inherits `ALLOW` from a public folder | Define explicit inheritance stops and ABAC/deny rules |
| **Moving resources to escalate access** | Moving a private document into a broadly shared folder | Validate move permissions, target parent, and effective post-move permissions |
| **Hierarchy cycles** | Making A a child of B when B is already a descendant of A | Prevent cycles on write; queries must also bound/detect cycles |
| **Stale permission cache** | ACL revoked, yet cached `ALLOW` remains valid | Include full context in cache keys, use invalidation/versioning, and set appropriate TTLs |
| **UI checks replacing server enforcement** | Hiding the delete button while the API still deletes child resources | Enforce authorization in the API/trusted tier for every action |

**Principle:** missing information or inability to prove a valid ancestor chain must result in `DENY` (*fail closed*). Having no matching grant must result in `DENY` (*deny by default*). HTTP status codes and audit details must be designed to avoid disclosing sensitive resources.

## 9. Auditing Hierarchical Decisions

Audits that log only `principalId` and `resourceId` are sometimes insufficient to explain why a document was readable. For inheritance policies, decision logs should record or reference in a controlled manner:

| Field | Example | Purpose |
| --- | --- | --- |
| `principalId` | `usr_12` | Identifies the subject |
| `action` | `resource.read` | Requested action |
| `resourceId`, `tenantId` | `doc-708`, `tenant-a` | Identifies the resource and scope |
| `decision` | `DENY` | Final decision |
| `matchedRule` | `acl-deny-doc-708` | Explains the deciding rule (if any) |
| `policyVersion` | `v12` | Reproduces the policy version used |
| `hierarchyVersion` | `tree-341` | Identifies tree structure at evaluation time |
| `requestId`, `timestamp` | `req-981`, processing time | Supports incident investigation and request correlation |

Systems may also log the inherited grant ID and originating node, balancing traceability, log volume, and security. Never log access tokens, passwords, secrets, or sensitive resource contents. For `move` operations, record dedicated entries for **source, destination, actor, and relationship changes**.

## 10. Practice Test Matrix

Set up two tenants `A` and `B`. Tenant A has `workspace-public` with `ALLOW resource.read` for `usr_12`, a child folder `private` with `inheritPermissions=false`, and a document `blocked.md` with `DENY resource.read` for `usr_12`. Tenant B has `workspace-b` and `doc-b`.

| Case | Expected outcome |
| --- | --- |
| `usr_12` reads an ordinary child file in `workspace-public` | `ALLOW` unless other restricting conditions apply |
| `usr_12` reads `blocked.md` | `DENY` because `DENY` rule takes precedence |
| `usr_12` reads a file in `private` with no grant below the boundary | `DENY` because it does not inherit from `workspace-public` |
| Grant `ALLOW` directly on `private`, then read a non-denied child file | `ALLOW` under the illustrative policy |
| Use a tenant A principal to read `doc-b` in tenant B | `DENY` without an explicitly granted cross-tenant sharing mechanism |
| Add a link pointing to `doc-b` inside a tenant A document | Does not grant permission to read `doc-b` |
| Attempt to move `private` into another folder without `resource.move` | `DENY`, parent–child relationship unchanged |
| Attempt to make a folder a child of its own descendant | Operation rejected; structure remains acyclic |
| Revoke `ALLOW` on workspace, then check child file | No longer holds inherited permission from that grant after effective time |
| Client sends spoofed path or `X-Tenant-Id` header | Does not alter actual server-side permissions |

For list APIs, do not check only the containing folder's permissions: results must be filtered by each item's visibility policy (and optionally `list` permission on the folder). File download paths, draft previews, version histories, data exports, background jobs, and direct-access APIs all require matching checks.

## 11. Scenario Exercise: Project Authorization

**Context:** Tenant `acme` has the following structure:

```text
acme/
└── workspace-engineering/       ALLOW usr_42: resource.read
    ├── project-portal/
    │   └── handbook.md
    ├── project-hr/               inheritPermissions=false
    │   └── salaries.xlsx
    └── release-plan.md           DENY usr_42: resource.read
```

An administrator wants to move `project-hr` into `workspace-shared`, which has a read grant for a broad set of employees. User `usr_42` currently only has a read grant on `workspace-engineering`.

Analyze the following:

1. Under the policy in Section 3, can `usr_42` read `handbook.md`, `salaries.xlsx`, and `release-plan.md`? Why?
2. If the administrator removes `inheritPermissions=false` on `project-hr`, how could effective permissions on `salaries.xlsx` change?
3. Before moving `project-hr` into `workspace-shared`, what must the server check besides permission to edit folder metadata?
4. If an employee adds a link from `handbook.md` to `salaries.xlsx`, does that link create permission to read the salary spreadsheet?
5. After revoking the read grant on `workspace-engineering`, why must you still inspect direct grants on child resources and permission caches?

**Suggested solution:**

1. `handbook.md`: `ALLOW` from the workspace unless other conditions restrict it; `salaries.xlsx`: `DENY` because the boundary stops inheritance and there is no `ALLOW` on the HR branch; `release-plan.md`: `DENY` due to the direct deny grant.
2. Without the boundary, the workspace read grant could propagate down to `salaries.xlsx`, exposing data. ABAC policies on sensitive data might still block it; never rely solely on a single structural flag.
3. Check the `move`/`attach` action, permissions on both source and target parent, same-tenant consistency, tree validity, classification context, and **the effective post-move permissions**; update consistently and write audit logs.
4. No. A reference link is not a grant and does not replace permission checks on the target document.
5. Revoking a parent grant may leave child grants intact; meanwhile, caches may retain old decisions until updated or expired.

## Key Takeaways

**A resource hierarchy describes resource structure; the authorization policy determines how permissions are inherited.** Every access decision must evaluate **principal, action, resource, and context**, verifying tenant scope and ancestor chains using trusted server data. Designs must clarify `ALLOW`/`DENY` precedence, inheritance boundaries, structural changes, object-level grants, and ABAC attributes. For sensitive data, safe policies default to deny when evidence is missing, while auditing and testing actions that modify or cross tree boundaries.
