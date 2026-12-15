# Ownership inheritance — Inheriting ownership permissions in object-level authorization

## Learning objectives

After this lesson, learners can:

1. Distinguish **direct resource ownership** from **access inherited from an ancestor resource's owner**; never conflate the two concepts.
2. Construct inheritance rules across **projects, folders, documents, teams**, and **actions**; specify where to break inheritance, handle exceptions, or apply explicit denies.
3. Combine **RBAC, ABAC, ReBAC/ACLs, tenant isolation**, and ownership inheritance to evaluate **subject – action – resource – context** requests.
4. Verify ancestor chains from trusted server sources, preventing **BOLA/IDOR, cross-tenant access, privilege escalation, graph cycles, and stale permission data**.
5. Apply SQL, TypeScript, PEP/PDP/PIP, transactions, and testing so that when an owner or parent changes, no unauthorized action occurs.

## 1. What does ownership inheritance mean?

In applications with hierarchical resources such as **workspace → project → folder → document**, an object may be directly owned by a person or organization; at the same time, policy may grant the owner of a parent resource **certain permissions** on child resources.

That is the concept of **ownership inheritance**: permissions or responsibilities tied to ownership may be **derived through parent–child relationships** when permitted by system policy.

**Key point:** *Inheriting permissions from ownership does not necessarily mean inheriting the `ownerId` field itself.* If document `D-1` has `ownerId=Minh` and parent folder `F-1` has `ownerId=Lan`, policy may allow Lan to read `D-1` via folder ownership **without altering the direct owner of `D-1`**.

### Hierarchy example

~~~text
Tenant T-A
└── Project P-1 (owner: Lan)
    └── Folder F-1 (owner: Lan)
        ├── Document D-1 (owner: Minh, normal, draft)
        └── Document D-2 (owner: Minh, restricted, draft)

Tenant T-B
└── Project P-9 (owner: Hoa)
    └── Document D-9 (owner: Hoa, normal)
~~~

Suppose an **illustrative policy** lets a project/folder owner:

- Read `normal` documents at child levels where inheritance remains enabled.
- Not automatically edit, delete, share, or transfer ownership of documents.
- Not read `restricted` documents without dedicated sensitive-read permission.
- Never access documents in another tenant.

Then Lan can read `D-1` through her relationship to `F-1` or `P-1`, yet **cannot automatically edit** `D-1` or read `D-2`. Minh can edit `D-1` if he holds `document.update`, belongs to the same tenant, and the document is still `draft`.

### Two interpretations to distinguish

| Interpretation | Meaning | Design consequence |
| --- | --- | --- |
| **Ownership metadata inheritance** | Child stores no separate owner, resolving effective owner from parent | Requires clear rules for resolving owner and lifecycle when parent changes |
| **Inherited access from owner relationship** | Child has its own owner; ancestor's owner receives **specific actions** per policy | Does not overwrite `child.ownerId`; evaluates relation path per request |

This lesson primarily illustrates the second approach because it cleanly separates **true ownership** from **inherited permissions**. If a product uses the first approach, specify which field holds the effective value, override rules, parent-change behavior, and how audits record changes to derived owners.

## 2. Why does ownership inheritance arise?

Not every organization wants to manage grants on every single document. A project lead typically needs to view many documents across subfolders to operate. Manually assigning `document.read` per ID leads to:

- **Permission/grant explosion:** thousands of repetitive grants across individual documents.
- **Inconsistency:** newly created documents miss required grants; moved documents retain stale permissions.
- **Hard revocation:** when a project lead changes, every individual ACL must be hunted down.
- **Hard auditing:** unclear whether a Permit came from direct ownership, ancestor ownership, or an exceptional grant.

Inheritance solves part of this, yet also risks **unintended privilege expansion**. Becoming a project owner should not automatically grant access to salary records, secret keys, or restricted files buried inside the project if business rules forbid it.

**Proper design must express precisely: who inherits which permissions, from which ancestor level, in which tenant, for which resource types, and when that permission ceases.**

## 3. Ownership does not imply holding every permission

One user may simultaneously hold:

- **Role `editor`** in tenant `T-A`: supplies the required `document.update` action permission.
- **Direct ownership** of document `D-1`.
- **Ownership of folder `F-1`:** may grant inherited **read** access to child documents.
- **Project editor grant:** may grant update rights in certain permitted states.
- **Delegation/acting owner:** temporary authority with bounded scope and expiration.

Each authorization basis has distinct semantics. An example rule:

~~~text
PERMIT document.read IF
  actor is authenticated
  AND active membership in document's tenant
  AND role grants document.read in that tenant
  AND (
    actor is direct owner of document
    OR (
      document.classification == normal
      AND actor is valid owner of an ancestor
      AND inheritance path is unbroken
    )
  )
  AND no mandatory explicit deny applies

PERMIT document.update IF
  actor is authenticated
  AND active membership in same tenant
  AND role grants document.update
  AND actor is direct owner of document
  AND document.status == draft
  AND no mandatory explicit deny applies

OTHERWISE: refuse execution.
~~~

**Conclusion:** A project owner can read normal documents via inheritance, while `document.update` still requires direct ownership. Another product might let project owners edit child documents, but that requires an **explicit, reviewed rule**, never inferred from read access or role names.

## 4. Parent–child relationships that may support inheritance

| Structure | Parent resource | Child resource | What must be specified |
| --- | --- | --- | --- |
| Project – folder | Project | Folder | Does folder inherit owner-access from project? |
| Folder – document | Folder | Document | Can document break inheritance; does it have separate classification? |
| Team – project | Team | Project | Does team lead own the project or merely hold a management role? |
| Workspace – repository | Workspace | Repository | Does read inherit differently from admin permissions? |
| Organization – subunit | Org unit | Child unit | Which ancestors can view sensitive fields? |
| Account – payment method | Account | Payment method | Should inheriting permission to alter payment methods be **forbidden by default**? |

Not every relationship is an **ownership relationship**. Edges like `document.references(otherDocument)`, `project.taggedWith(label)`, or `user.follows(user)` must not confer ownership simply because they exist in the graph. Inheritance traverses only **edge types allowed by policy**.

### Diagram and scope

~~~mermaid
flowchart TD
    T["Tenant T-A"] --> P["Project P-1 — owner Lan"]
    P --> F["Folder F-1 — owner Lan"]
    F --> D1["D-1 normal — owner Minh"]
    F --> D2["D-2 restricted — owner Minh"]
    T2["Tenant T-B"] --> P9["Project P-9 — owner Hoa"]
    P9 --> D9["D-9 — owner Hoa"]
~~~

If Lan holds a role with `document.read` in `T-A` and inheritance is unbroken, Lan can read `D-1` under the illustrative rule; Lan must never receive access to `D-9`. A parent edge pointing from `T-A` to `T-B` is **out-of-bounds data** if the model does not support cross-tenant relations; block it across schema, policy, and mutation workflows.

## 5. Three questions before enabling inheritance

### 5.1. Which **permissions** are inherited?

Actions carry different risks:

| Action | Example inheritance policy | Risk if inherited too broadly |
| --- | --- | --- |
| `document.read` | May inherit for normal documents | Exposes data beyond actual scope |
| `document.update` | Not inherited in example | Project owner unintentionally edits employee docs |
| `document.delete` | Not inherited by default | Mass deletion of critical data |
| `document.share` | Not inherited by default | Grants access to third parties |
| `document.transferOwnership` | Separate action, never auto-inherited | Hijacking or unlawful ownership transfer |
| `attachment.download` | Check separate permission on file and parent doc | Downloading restricted files despite only metadata read |
| `report.export` | Separate action, rows and fields filtered | Bulk export of out-of-scope data |
| `policy.manage` | Never inherited merely via project ownership | Alters system-wide policies |

**Never use a blanket `inheritAllPermissions=true` flag** without checking action and data classification. Inheriting metadata read does not imply inheriting sharing or approval.

### 5.2. To what **depth** does inheritance apply?

- **Direct parent only:** only the owner of the immediate parent folder.
- **All ancestors:** project owners several levels up also receive permissions.
- **Bounded depth:** at most N levels, e.g., project → folder → document.
- **Typed ancestry:** traverse only `contains` edges matching a specific set of resource types.

Depth limits are **policy rules**, not merely performance optimizations. If policy specifies direct parent only, never enable a recursive query across all ancestors and feed its output to sensitive actions.

### 5.3. When does inheritance **stop**?

Examples:

- Document has `restricted` classification.
- Folder has `inheritanceMode=break`.
- Resource moved to an out-of-scope project.
- Ancestor owner suspended or tenant membership revoked.
- Parent–child edge expired, moved, or unverifiable.
- Policy imposes an explicit deny or legal hold.

When a child blocks inheritance, **owners of ancestors above the break point no longer receive Permit through that path**. Meanwhile, the **direct owner of the child** may still retain permissions under their own rule.

## 6. Direct owner, inherited owner, and effective permissions

Example:

~~~text
Project P-1 owner Lan
  Folder F-1 owner An, mode = inherit
    Document D-1 owner Minh, mode = inherit
    Document D-2 owner Minh, mode = break
~~~

For `document.read` on normal documents:

| Actor | `D-1` | `D-2` | Explanation |
| --- | --- | --- | --- |
| Minh | May Permit | May Permit | Direct owner, if role and tenant are valid |
| An | May Permit | Not via inheritance | Folder owner; `D-2` breaks inheritance |
| Lan | May Permit | Not via inheritance | Project owner; `D-1` traverses up ancestors |
| Hoa (other tenant) | Deny | Deny | Tenant guard blocks cross-tenant access |
| User lacking read permission | Deny | Deny | Ownership does not replace action permission |

If `F-1` sets `inheritanceMode=break`, An remains the **direct owner of F-1**, while Lan no longer inherits through `F-1` down to `D-1`. When modeling `mode` on the child, upward traversal from the document must **stop when encountering a current resource whose mode is break**.

### Never overwrite child owners with ancestor owners

An anti-pattern:

~~~text
When project P-1 changes owner from Lan to Ha:
  run UPDATE across every document in the tree
  SET ownerId = Ha
~~~

If `D-1` belonged to Minh, this operation **wipes out the direct owner** merely because the project owner changed. Unless business logic strictly defines metadata ownership as fully inherited, **preserve each child's actual owner**, compute inherited permissions over the graph, and re-evaluate after tree changes.

### Direct owner is not creator

`createdBy` records who created the resource; `ownerId` is the current ownership relation. After transferring a document from Minh to Lan, Minh may remain `createdBy` yet lose direct-ownership permissions. Ancestor ownership is yet another distinct relationship and must not be conflated with creator.

## 7. Inheritance can be blocked by independent policies

Inheritance provides **one positive basis**, yet the system can enforce **mandatory restrictions**:

- Tenant isolation.
- Data classification.
- Active membership and valid role/permission.
- Not under legal hold / record lock for edit/delete actions.
- Step-up authentication for restricted fields or exports.
- Explicit deny on the resource or an ancestor per defined precedence rules.
- Separation of duties for approvals.

Crucially, **define the policy-combining algorithm** so a Permit from an inherited owner never overrides a prohibition.

### Illustrative policy

~~~text
function canReadDocument(actor, document):
  if actor not authenticated              -> Deny
  if not active in document.tenant        -> Deny
  if role lacks document.read             -> Deny
  if applicable explicit deny exists      -> Deny
  if actor is direct owner                -> Permit
  if document restricted                  -> Deny inherited read
  if ancestor path invalid                -> Deny
  if actor owns a valid ancestor          -> Permit
  otherwise                               -> Deny
~~~

This **condition ordering** ensures direct owners must still pass membership/permission checks and explicit denies. Another business model might let direct owners read `restricted` items after step-up; add an explicit step-up check in that case.

### Where does explicit deny apply?

Sample data:

~~~text
Project P-1: owner Lan
  Folder F-1: inherit
    Document D-1: inherit, explicit deny Lan on document.read
~~~

A *deny-overrides* mechanism blocks Lan from reading `D-1` despite Lan owning `P-1`. However, **whether a parent's deny propagates down to children** must be defined independently: if non-inheritable, it applies only to that resource; if inheritable, evaluate it across the entire verified path.

**There is no single inheritance/deny algorithm across all engines.** Document deny types, scopes, precedence, and tests; if data needed to verify a mandatory deny is unavailable, never assume `false` and Permit.

## 8. Parent chains and trusted data sources

For `GET /documents/D-1`, a client could send:

~~~json
{
  "documentId": "D-1",
  "folderId": "F-1",
  "projectId": "P-1",
  "ownerId": "user-lan",
  "inheritanceMode": "inherit"
}
~~~

This is **not permission evidence**. A user can forge `folderId` and `ownerId`. The server must:

1. Authenticate the actor.
2. Resolve `D-1` within the verified tenant from the database.
3. Follow the object's **real `parentId`** upward to find ancestors, enforcing tenant bounds and edge types.
4. Load owners, memberships, roles, and explicit denies from authoritative PIP sources.
5. Evaluate policy over actor/action/document/context.
6. Execute only if the PDP returns a valid final Permit.

### Graphs can be broken or incomplete

Cases:

- Parent was deleted while child keeps a dangling `parentId`.
- Child points to a parent in another tenant.
- Parent path contains a cycle `A → B → C → A`.
- Parent path changes mid-request.
- A node is modeled with multiple parents unsupported by policy.
- Cache serves stale owner/parent after a resource move.

For actions relying on inherited ownership, **failing to find a trusted path means no basis for Permit**. Never assign a default parent from the URL or pick an arbitrary edge to let the request through.

## 9. PEP–PDP–PIP: checking inherited permissions

~~~mermaid
sequenceDiagram
    participant U as Client
    participant E as Server / PEP
    participant R as Resource Repository
    participant I as Membership + Ownership PIP
    participant D as PDP
    U->>E: GET /documents/D-1
    E->>E: Authenticate actor, action=document.read
    E->>R: Resolve real document + tenant
    R-->>E: D-1, tenant T-A, owner, parent, mode
    E->>I: Membership, role, ancestry + deny/ACL
    I-->>E: Trusted parent path + owner/grant state
    E->>D: Subject/action/resource/context
    D-->>E: Permit / Deny / Indeterminate + obligations
    alt Valid scoped Permit
        E->>E: Projection/masking/audit if mandatory
        E-->>U: Authorized data only
    else No trustworthy Permit
        E-->>U: Do not disclose resource
    end
~~~

### Responsibilities of each component

| Component | Role |
| --- | --- |
| **PEP** | Blocks every access path lacking Permit; never merely hide UI |
| **PDP** | Combines RBAC, direct owner, inherited owner, tenant, deny, context |
| **PIP** | Loads membership, parent chain, owner, inheritance state, ACLs |
| **PAP** | Governs policies, inheritable action scopes, versions, and rollouts |
| **Database** | Enforces tenant/parent integrity, supports scoped queries and conditional updates |

Do not turn `hasInheritedOwner()` into middleware returning `true` while skipping role, status, tenant, or classification checks. It is solely **one relationship condition** in a composite decision.

## 10. SQL: modeling a resource tree within one tenant

PostgreSQL example using a shared `resources` table for projects, folders, and documents. These tables are a **learning model**, not a mandatory schema for every application.

~~~sql
CREATE TABLE tenant_memberships (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (user_id, tenant_id)
);

CREATE TABLE resources (
    tenant_id TEXT NOT NULL,
    id TEXT NOT NULL,
    resource_type TEXT NOT NULL
      CHECK (resource_type IN ('project', 'folder', 'document')),
    parent_id TEXT,
    owner_user_id TEXT NOT NULL,
    inheritance_mode TEXT NOT NULL DEFAULT 'inherit'
      CHECK (inheritance_mode IN ('inherit', 'break')),
    classification TEXT NOT NULL DEFAULT 'normal'
      CHECK (classification IN ('normal', 'restricted')),
    lifecycle_status TEXT NOT NULL DEFAULT 'draft'
      CHECK (lifecycle_status IN ('draft', 'approved', 'archived')),
    version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, id),
    CHECK (parent_id IS NULL OR parent_id <> id),
    FOREIGN KEY (tenant_id, parent_id)
      REFERENCES resources(tenant_id, id),
    FOREIGN KEY (owner_user_id, tenant_id)
      REFERENCES tenant_memberships(user_id, tenant_id)
);

CREATE INDEX idx_resources_parent
    ON resources (tenant_id, parent_id, resource_type);
~~~

**Composite foreign key** `(tenant_id,parent_id)` referencing `(tenant_id,id)` helps prevent a resource in `T-A` from pointing directly to a parent in `T-B` when IDs share the schema. By itself, it does not prevent:

- Cycles longer than one edge.
- Invalid type relationships (a document parenting a project).
- Suspended owner users.
- Uncontrolled edits to parent/owner.
- Invalid policy states or concurrent changes.

In PostgreSQL when `parent_id` is NULL, composite FKs handle NULL root nodes cleanly by default; review migrations, on-delete behavior, and real constraints. Never cascade-delete entire resource trees simply because a project is deleted unless business rules allow it.

### Parent type conventions

Example policy:

~~~text
Project.parentId = NULL.
Folder.parentType ∈ {project, folder}.
Document.parentType ∈ {project, folder}.
Document never parents any node.
~~~

The schema above **does not enforce** all parent-type constraints; enforce them in transactions, triggers, or specialized tables depending on architecture. An ancestor chain that passes FKs yet violates type rules must still be rejected by the data source or policy.

## 11. SQL recursive CTE: controlled ancestor traversal

To resolve owners of valid ancestors, you can use a recursive CTE. The pattern below **walks upward from target to parent**, stops at `break` nodes, forbids crossing tenants, and breaks cycles.

~~~sql
WITH RECURSIVE ancestors AS (
  SELECT r.tenant_id,
         r.id,
         r.parent_id,
         r.owner_user_id,
         r.inheritance_mode,
         r.resource_type,
         ARRAY[r.id]::text[] AS visited,
         0 AS depth
  FROM resources AS r
  WHERE r.tenant_id = :verified_tenant_id
    AND r.id = :target_document_id

  UNION ALL

  SELECT p.tenant_id,
         p.id,
         p.parent_id,
         p.owner_user_id,
         p.inheritance_mode,
         p.resource_type,
         a.visited || p.id,
         a.depth + 1
  FROM ancestors AS a
  JOIN resources AS p
    ON p.tenant_id = a.tenant_id
   AND p.id = a.parent_id
  WHERE a.inheritance_mode = 'inherit'
    AND p.id <> ALL(a.visited)
    AND a.depth < 15
)
SELECT id, parent_id, owner_user_id,
       inheritance_mode, resource_type, depth
FROM ancestors
ORDER BY depth;
~~~

**Result semantics:**

- `depth=0` is the target document with its direct owner.
- `depth=1` is the immediate parent **only if the child allows inheritance**.
- `depth≥2` are higher ancestors when every edge along the path allows continuation.
- A `break` node may still appear in results as the closest eligible ancestor; traversal **upward from that node** is what stops.

### Critical warning: returning a path does not equal Permit

The CTE returns ancestry data, **not an authorization decision**. Granting Permit to an inherited owner still requires verifying:

1. Actor is authenticated with active membership in the resource's tenant.
2. Actor's role grants `document.read` in that tenant.
3. Resource is a document whose classification permits inheritance.
4. Ancestor owner holds a valid relationship on the path within permitted depth.
5. No blocking deny/ACL/context condition applies.

Specifically, the CTE **cuts off at depth 15**. If the true path is deeper or cyclic, the query returns an **incomplete path**. **Never treat that as sufficient for Permit** if policy requires scanning the full chain for denies, breaks, or other constraints. Adapters should verify the path terminates naturally at root or break and reject incomplete paths, unless policy explicitly specifies a cap without requiring higher-level checks.

### An inherited-read relationship check

~~~sql
-- Only an owner-ancestor condition, NOT a final decision.
WITH RECURSIVE a AS (
  SELECT tenant_id, id, parent_id, owner_user_id,
         inheritance_mode, ARRAY[id]::text[] AS path, 0 AS depth
  FROM resources
  WHERE tenant_id = :verified_tenant_id
    AND id = :target_document_id
  UNION ALL
  SELECT p.tenant_id, p.id, p.parent_id, p.owner_user_id,
         p.inheritance_mode, a.path || p.id, a.depth + 1
  FROM a
  JOIN resources p
    ON p.tenant_id = a.tenant_id
   AND p.id = a.parent_id
  WHERE a.inheritance_mode = 'inherit'
    AND p.id <> ALL(a.path)
    AND a.depth < 15
)
SELECT EXISTS (
  SELECT 1 FROM a
  WHERE depth > 0
    AND owner_user_id = :authenticated_actor_id
) AS has_inherited_owner_candidate;
~~~

Never use this boolean to allow update/delete/share. Nor does it **verify path completeness**; on missing parents, cycles, or depth limits, the PIP must fail safely before supplying Permit evidence.

## 12. SQL: local permissions, overrides, and explicit denies

Organizations frequently need **local grants** on documents independent of ancestor owners. This can be modeled as:

~~~sql
CREATE TABLE resource_grants (
    tenant_id TEXT NOT NULL,
    resource_id TEXT NOT NULL,
    subject_user_id TEXT NOT NULL,
    action_name TEXT NOT NULL,
    effect TEXT NOT NULL CHECK (effect IN ('allow', 'deny')),
    expires_at TIMESTAMPTZ,
    created_by TEXT NOT NULL,
    PRIMARY KEY (tenant_id, resource_id, subject_user_id,
                 action_name, effect),
    FOREIGN KEY (tenant_id, resource_id)
      REFERENCES resources(tenant_id, id),
    FOREIGN KEY (subject_user_id, tenant_id)
      REFERENCES tenant_memberships(user_id, tenant_id)
);
~~~

An explicit deny on `D-1` can block inherited allow under policy:

~~~sql
SELECT EXISTS (
  SELECT 1
  FROM resource_grants AS g
  WHERE g.tenant_id = :verified_tenant_id
    AND g.resource_id = :verified_document_id
    AND g.subject_user_id = :authenticated_actor_id
    AND g.action_name = 'document.read'
    AND g.effect = 'deny'
    AND (g.expires_at IS NULL OR
         g.expires_at > CURRENT_TIMESTAMP)
) AS explicitly_denied_on_document;
~~~

This checks only **denies on the document itself**. If the product supports denies inherited from ancestors, queries and policies must evaluate **every applicable ancestor where the deny holds**, including break, depth, and deny-scope rules. Never run the snippet above and claim all denies were checked.

### Differences between "break inheritance" and "deny"

| Mechanism | Meaning | Example |
| --- | --- | --- |
| **Break** | Stops propagating ancestor permissions through this node | Private folder stops inheriting project owner |
| **Explicit deny** | Actively forbids a specified actor/action/scope | Lan is forbidden from reading `D-1` despite other allow paths |
| **No grant** | Lacks any allow basis | Actor has no role, grant, or ownership |
| **Local allow grant** | Adds specific permission for an actor | Minh shares `D-1` read-only with Hoa per policy |

**Break does not necessarily block direct owners or local grants.** Conversely, explicit deny can override even the direct owner if the system uses deny-overrides. Document these distinctions before writing queries.

## 13. TypeScript: pure ownership inheritance policy

The following example illustrates:

- `document.read`: active viewer/editor in the same tenant; **direct owner** may read; **ancestor owner** may read `normal` documents when the path is valid and unbroken.
- `document.update`: only an active editor who is the **direct owner** may update a `draft` document.
- Explicit denies from a trusted source take precedence.
- Missing paths, invalid path data, tenant mismatches, or undefined actions all result in **Deny**.

~~~ts
type Action = "document.read" | "document.update";
type Role = "viewer" | "editor";

type Actor = {
  id: string;
  authenticated: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
  roles: readonly Role[];
};

type ResourceNode = {
  id: string;
  tenantId: string;
  type: "project" | "folder" | "document";
  parentId: string | null;
  ownerId: string;
  inheritanceMode: "inherit" | "break";
  classification: "normal" | "restricted";
  status: "draft" | "approved";
  version: number;
};

type VerifiedContext = {
  activeTenantId: string;
  // Null = deny source unverified; never default to false.
  explicitDeny: boolean | null;
};

type Decision =
  | { effect: "Permit"; ruleId: string; basis: string }
  | { effect: "Deny"; reasonCode: string };

const ROLE_PERMISSIONS: Readonly<Record<Role, readonly Action[]>> = {
  viewer: ["document.read"],
  editor: ["document.read", "document.update"]
};

const MAX_PATH_NODES = 16;

// path[0] = target, path[1] = parent, ...; PIP constructs path via
// verified queries, never from a client-submitted array.
function isCompleteTrustedPath(
  path: readonly ResourceNode[]
): boolean {
  if (path.length < 1 || path.length > MAX_PATH_NODES) return false;

  const seen = new Set<string>();
  const tenantId = path[0].tenantId;
  for (let i = 0; i < path.length; i++) {
    const node = path[i];
    if (!node.id || !node.ownerId ||
        node.tenantId !== tenantId || seen.has(node.id)) {
      return false;
    }
    seen.add(node.id);

    if (i + 1 < path.length) {
      // Traverse edge only when child enables inheritance.
      if (node.inheritanceMode !== "inherit" ||
          node.parentId !== path[i + 1].id) {
        return false;
      }
    } else {
      // Path must terminate naturally at root or break point.
      if (node.parentId !== null &&
          node.inheritanceMode !== "break") {
        return false;
      }
    }
  }
  return true;
}

function decideDocumentAccess(input: {
  actor: Actor;
  action: string;
  path: readonly ResourceNode[] | null;
  membership: Membership | null;
  context: VerifiedContext;
}): Decision {
  const { actor, action, path, membership, context } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (!actor.authenticated) return deny("UNAUTHENTICATED");
  if (!path || !isCompleteTrustedPath(path)) {
    return deny("INVALID_OR_INCOMPLETE_ANCESTRY");
  }

  const target = path[0];
  if (target.type !== "document") {
    return deny("WRONG_RESOURCE_TYPE");
  }
  if (context.activeTenantId !== target.tenantId ||
      !membership ||
      membership.userId !== actor.id ||
      membership.tenantId !== target.tenantId ||
      membership.status !== "active") {
    return deny("TENANT_OR_MEMBERSHIP_MISMATCH");
  }

  if (context.explicitDeny === null) {
    return deny("DENY_POLICY_UNVERIFIED");
  }
  if (context.explicitDeny) return deny("EXPLICIT_DENY");

  if (action !== "document.read" && action !== "document.update") {
    return deny("UNSUPPORTED_ACTION");
  }
  const allowedByRole = membership.roles.some(role =>
    ROLE_PERMISSIONS[role]?.includes(action) === true
  );
  if (!allowedByRole) return deny("ROLE_LACKS_PERMISSION");

  const directOwner = target.ownerId === actor.id;
  const inheritedOwner = path.slice(1).some(
    ancestor => ancestor.ownerId === actor.id
  );

  if (action === "document.read") {
    if (directOwner) {
      return { effect: "Permit", ruleId: "read-direct-owner.v1",
        basis: "direct-owner" };
    }
    if (target.classification === "normal" && inheritedOwner) {
      return { effect: "Permit", ruleId: "read-ancestor-owner.v1",
        basis: "inherited-owner" };
    }
    return deny("NO_READ_RELATION");
  }

  if (action === "document.update") {
    if (!directOwner) return deny("DIRECT_OWNER_REQUIRED");
    if (target.status !== "draft") return deny("NOT_DRAFT");
    return { effect: "Permit", ruleId: "update-owned-draft.v1",
      basis: "direct-owner" };
  }

  return deny("NO_EXPLICIT_ALLOW");
}
~~~

**Important assumptions:**

1. The function receives a **complete path queried, integrity-verified, and runtime-schema-validated by the PIP**. TypeScript types do not guarantee the array came from a trusted source.
2. `context.explicitDeny` is computed per **agreed deny policy**, never a client-sent boolean. If denies can sit on ancestors, the adapter must inspect the entire applicable scope.
3. The sample permits direct owners to read `restricted` documents if they hold `document.read`; real products may require step-up, masking, or a separate `readSensitive` permission.
4. Membership must have valid, active roles. Multiple roles, role hierarchies, or exceptional grants require corresponding policy extensions.
5. Any stale, malformed, or partial path that could affect the decision must be treated as an evaluation error and **never yield Permit**.

### Why check path completeness?

Scenario:

~~~text
D-1 -> F-1 -> P-1 -> root (parent changed)
PIP only returns [D-1, F-1] due to query timeout.

If Lan owns F-1:
  Do not treat a truncated path as sufficient evidence for Permit
  if policy might enforce inherited denies from P-1/root or graph constraints.
~~~

Here, `isCompleteTrustedPath` rejects truncated paths where the last node still wants to inherit and has a non-null `parentId`. **Even this is only a data-structure check.** An attacker could forge a "well-formed" path if the PEP trusted client input; the PIP source and transaction/freshness establish the real trust boundary.

## 14. Server-side PEP: checking permissions before returning documents

~~~ts
async function readDocument(request: Request, documentId: string) {
  // auth/db/ownershipPip/policy/audit/response are illustrative APIs.
  const actor = await requireAuthenticatedActor(request);
  const activeTenantId = await resolveVerifiedTenantContext({
    actorId: actor.id, request
  });

  let path: readonly ResourceNode[] | null;
  let membership: Membership | null;
  let explicitDeny: boolean | null;

  try {
    path = await ownershipPip.loadCompleteVerifiedAncestorPath({
      documentId, tenantId: activeTenantId
    });
    if (!path) return notFound();
    membership = await db.loadActiveMembershipWithRoles({
      actorId: actor.id, tenantId: activeTenantId
    });
    explicitDeny = await ownershipPip.checkApplicableDeny({
      actorId: actor.id, tenantId: activeTenantId,
      targetId: documentId, action: "document.read", path
    });
  } catch {
    // No trustworthy attributes/decisions available.
    return serviceUnavailable();
  }

  const decision = decideDocumentAccess({
    actor: { id: actor.id, authenticated: true },
    action: "document.read",
    path,
    membership,
    context: { activeTenantId, explicitDeny }
  });

  await auditAuthorizationDecision({
    actorId: actor.id,
    resourceId: documentId,
    tenantId: activeTenantId,
    action: "document.read",
    decision
  });

  if (decision.effect !== "Permit") {
    return notFoundOrForbidden();
  }

  // Load/return only allowed fields; do not serialize raw entity.
  const document = await db.loadDocumentInTenant({
    id: documentId, tenantId: activeTenantId
  });
  if (!document) return notFound();
  return ok(toAuthorizedDocumentView(actor, document, decision));
}
~~~

This is **pseudocode**: real implementations must ensure the decision remains valid for the current resource, avoiding races where parent/tenant/owner changes after the path is fetched. For sensitive data or reads requiring consistent snapshots, query and evaluate inside one transaction/snapshot, use version pinning, or apply an equivalent mechanism; never treat an early-request Permit as permanent.

**Reads also have TOCTOU:** If a document is moved out of an allowed folder mid-request, the PEP must not inadvertently return data under stale ancestry when policy demands evaluation at serving time. Define decision freshness and consistency requirements according to risk.

## 15. How do parent, owner, and tenant changes affect permissions?

Inheritance allows permissions to change **without modifying any role or ACL on the document**.

### Moving folders scenario

~~~text
T1: Project P-1 owner Lan
      Folder F-1
        Document D-1 (owner Minh, inherit)

T2: Document D-1 is moved to Project P-2 (owner Hoa)

After move:
  Lan no longer has inherited access to D-1 via P-1.
  Hoa may gain inherited read via P-2, if policy allows.
  Minh remains direct owner of D-1 absent an ownership transfer.
~~~

If the system caches `canRead(Lan,D-1)=true`, it must invalidate or expire per policy when `D-1.parentId` changes. Never let stale permissions linger indefinitely just because roles and direct owner did not change.

### Changing project owner

`P-1` transfers ownership from Lan to Ha:

- Lan's inherited permissions on child documents may become invalid.
- Ha may gain inherited read permissions per rules.
- `D-1`'s direct owner remains Minh unless business rules require transferring children.
- Decision caches depending on ancestry must be updated/invalidated.
- Audits must record *who* changed the project owner, old/new owners, and related policy impact.

### Changing tenant

**Never allow changing tenants via a generic `tenantId` PATCH.** If cross-tenant resource movement exists, verify permissions in source and destination tenants, parent–child constraints, owners/memberships/grants, sensitive data, retention, auditing, and copies. Inheritance **must never cross tenants** simply because a parent ID exists in the database.

### Deleting parent or owner leaving organization

When an owner is suspended or loses membership, the system needs an orphan governance workflow:

- Do not automatically assign ownership to the first accessor.
- Do not let every tenant admin "claim" all objects unless policy permits it.
- Provide reassignment workflows, approvals, auditing, and retention policies.
- Re-evaluate inherited grants when a parent is deleted, moved, or archived.

## 16. Permission inheritance with multiple parents or shortcuts

Some systems let a document appear in multiple folders via shortcuts/aliases. **Seeing a link inside a folder does not prove the document belongs to that folder for ownership purposes.**

### Single-parent model

Each resource has at most one `parentId`; the ancestry path is a single chain. Inheritance rules are simple to define and queries are easy to control.

### Multi-parent or DAG model

If a resource has multiple parents:

~~~text
Folder F-1 (owner Lan) ---\
                           Document D-1 (owner Minh)
Folder F-2 (owner Hoa) ---/
~~~

Must answer:

- Is **one** parent granting read enough for Permit, or must all paths be checked?
- Does an explicit deny on one branch block an allow from the other branch?
- Is a shortcut a **display relation** or an **ownership relation**?
- When removing one parent, are permissions from that branch revoked?
- If one parent belongs to another tenant, is that link explicitly authorized by a cross-tenant policy?

A safe option is **never inheriting across shortcuts** unless explicit sharing grants apply; if supporting DAGs, define path-combining algorithms, visited sets, and deny-precedence. **Never pick the first path** and ignore branches carrying mandatory denies.

## 17. Preventing cycles, excessive depth, and graph errors

An invalid graph:

~~~text
P-1 -> F-1 -> F-2 -> P-1
~~~

If a recursive engine lacks a visited set, it can:

- Loop infinitely or cause overload.
- Return unstable results.
- Construct false ownership paths yielding unauthorized Permits.

Countermeasures:

1. **Validation on parent create/move**: forbid making a node an ancestor of itself.
2. **Composite tenant foreign keys**: forbid cross-tenant parents in single-tenant tree models.
3. **Visited sets** during graph traversal.
4. **Explicit max depth/timeout**, rejecting incomplete graph resolution.
5. **Parent/owner version records** to detect mid-evaluation changes.
6. **Monitoring** for graph cycles, orphans, invalid parent types, or abnormal depths.

**Depth limits must never become a "truncate the graph and Permit anyway" mechanism.** If policy requires inspecting the full chain, incomplete data means no trustworthy decision.

## 18. Caching, revocation, and consistency of inherited permissions

Inherited permissions are especially sensitive to changes **at an ancestor node**: transferring ownership of a project can affect thousands of child documents.

### Cache keys need sufficient dimensions

~~~text
Insufficient:
  canRead:user-lan:document-D1

Minimum dimensions to consider:
  actor / effective subject
  action
  resource + tenant
  parent/owner/ACL lineage version
  role/membership version
  policy version
  relevant context (classification, status, step-up...)
~~~

You do not necessarily have to concatenate everything into one giant key string; you can use version stamps, invalidation events, or TTLs. Still, caches **must never omit facts** that alter the decision.

### Revoking effect

When Ha transfers project ownership, designs may choose:

- **Versioned ancestry:** record parent relation version and check it before using cached Permits.
- **Event invalidation:** emit `resource.parent.changed` or `resource.owner.changed` events and purge affected caches.
- **Short TTL:** narrows the staleness window without guaranteeing instant revocation.
- **Fresh check:** sensitive actions re-evaluate on every request or at commit time.

A stale decision may continue being used briefly with asynchronous caches. Acceptable risk and revocation targets must be defined; **never promise absolute immediacy if the architecture does not enforce it**.

### Exports or background jobs

An export job created while Lan owned the project may execute after the project transferred to Ha. Define policy:

- Are permissions frozen at job creation time or re-evaluated when the worker runs?
- If parent/owner changed, should the job be cancelled or the dataset narrowed?
- Does downloading the result file require checking current permissions?
- Which TTL, encryption, ACL, and deletion contracts govern already-exported files?

Never use a broad-privilege DB service account to bypass lineage checks or hand entire datasets to a user.

## 19. TOCTOU at write time

Suppose another application allows **project owners to update metadata on some child documents**. Build a separate policy for `document.updateMetadataInherited` rather than borrowing `document.read`.

~~~text
T1: Lan owns project P-1 containing D-1 -> PDP Permit.
T2: D-1 moves to Hoa's project P-2.
T3: Handler still updates D-1 metadata using the T1 decision.
~~~

If an action allows inherited writes, **conditional updates must bind to the evaluated ancestry or snapshot/version**, while checking role, tenant, status, deny, and real resource.

### Updates restricted to direct owners in the main example

~~~sql
UPDATE resources AS d
SET lifecycle_status = 'approved',
    version = version + 1
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :verified_document_id
  AND d.resource_type = 'document'
  AND d.owner_user_id = :authenticated_actor_id
  AND d.lifecycle_status = 'draft'
  AND d.version = :expected_document_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.user_id = :authenticated_actor_id
      AND m.tenant_id = d.tenant_id
      AND m.status = 'active'
  )
RETURNING d.id, d.version;
~~~

This **is not a complete policy**: you must check that the actor is allowed to perform the **state-transition action** at the role/permission layer alongside SoD/workflow constraints. Never treat `document.update` as implying `document.approve`. The SQL only illustrates **owner/tenant/state/version binding** on write; if business rules use `document.approve`, add proper action guards.

If UPDATE returns 0 rows, the PEP must not report success. When roles/ACLs live outside the database, design transactions, locking, policy freshness, and synchronization mechanisms to stop stale Permits from causing side effects.

### Changing parent must be a controlled action

Moving a document between folders can **alter permission grounds**. A `document.move` action should verify:

1. Actor holds move permission on the **source document**.
2. Actor holds permission to place the document into the **destination parent**.
3. Parent and document belong to the right tenant, or an authorized cross-tenant workflow applies.
4. No cycles or invalid parent types are created.
5. No violations of classification, retention, legal hold, or resource locks.
6. Transaction updates parent + version, audits old/new parent, and invalidates caches/ACLs.

Never let an ordinary content PATCH modify `parentId` unless that action is explicitly granted.

## 20. List/search, files, and field-level controls under inheritance

### Authorized listings

An API `GET /projects/P-1/documents` must not return **every document** merely because Lan owns `P-1`. If an intermediate folder uses `break` or a document is restricted, those resources may be Denied.

~~~text
Insufficient:
  SELECT * FROM documents WHERE project_id = 'P-1';
  returned to the project owner.

Required:
  verify tenant/role/action;
  find the set of documents with valid inherited access paths;
  exclude explicit denies and disallowed restricted items;
  apply field-level projection;
  only then count, sort, paginate, aggregate, and respond.
~~~

Filtering permissions **after** pagination leaks restricted counts or leaves incomplete pages. Enforce authorization predicates inside the database/search index prior to aggregations and pagination, or use an engine with equivalent consistency.

### Attachments and child resources

`attachment.download` **does not come for free** from `document.read`:

- Attachments must truly belong to the parent document within the exact tenant.
- Policy must specify whether downloads are inherited.
- Restricted files may carry stricter rules than the document itself.
- Signed URLs require audience, expiry, and revocation rules.
- Never return `storageKey` or URLs without a Permit.

### Sensitive fields

A project owner may read document titles while **being forbidden from viewing `salary`, `bankAccount`, or `riskNote`** inside the document. Enforce field-level policies after confirming object-level access rather than serializing the whole object just because a parent owner received Permit.

### Search and statistics

Autocomplete, snippets, facets, counts, and aggregations can reveal break-inheritance resources. Do not filter only detail views; **every data-returning channel** must share the same tenant, ancestry, deny, and field scopes.

## 21. Sharing, delegation, and ownership inheritance

### Resource sharing differs from ownership inheritance

Someone can share document `D-1` read-only with Hoa. That grant **does not make Hoa owner of `D-1` or its parent folder**, nor does it spread to sibling documents.

~~~json
{
  "tenantId": "T-A",
  "resourceId": "D-1",
  "subjectId": "user-hoa",
  "relation": "viewer",
  "allowedActions": ["document.read"],
  "inheritsToDescendants": false,
  "expiresAt": "2026-12-31T00:00:00Z"
}
~~~

This grant is an example; `inheritsToDescendants` must be governed by PAP/policy, never set arbitrarily by the recipient.

### Acting owner / delegation

Lan may temporarily delegate folder management to Ha while on leave. A delegation should specify:

- Delegator, delegate, tenant, and resource scope.
- Specific allowed actions.
- Expiration, approval status, and revocability.
- Whether it inherits down to descendants.
- Audit logging of actual actor, effective subject if applicable, and delegator.

**Do not confuse delegation with changing the real owner.** For permanent ownership changes, use a controlled, audited `transferOwnership` action.

### Cross-tenant sharing

A document from `T-A` may be shared with partner `T-B` under a separate grant. That must never grant `T-B` project owners inherited access over **the entire `T-A` tree**. Cross-tenant access requires dedicated policies on subject/resource/action/field/expiry, never arbitrary cross-tenant parent links.

## 22. Auditing and managing inheritance changes

When the PDP grants access via inherited ownership, audit logs should record the **permission basis** to explain the decision.

~~~json
{
  "event": "authorization.ownership_inheritance",
  "requestId": "req-1101",
  "actorId": "user-lan",
  "action": "document.read",
  "resourceId": "D-1",
  "tenantId": "T-A",
  "effect": "Permit",
  "basis": "inherited-owner",
  "matchedAncestorId": "P-1",
  "policyId": "document.read.inherited-owner.v1",
  "lineageVersion": "lineage-12",
  "executionOutcome": "Succeeded",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

An event when moving a parent:

~~~json
{
  "event": "resource.parent_changed",
  "actorId": "user-admin-7",
  "tenantId": "T-A",
  "resourceId": "D-1",
  "oldParentId": "F-1",
  "newParentId": "F-9",
  "reason": "Approved project transfer",
  "versionBefore": 4,
  "versionAfter": 5,
  "timestamp": "2026-11-28T10:05:00Z"
}
~~~

Never log sensitive contents or tokens merely to explain ownership. For Denies, distinguish `NO_INHERITED_OWNER`, `TENANT_MISMATCH`, `PATH_INCOMPLETE`, `EXPLICIT_DENY`, and `POLICY_UNAVAILABLE` in internal telemetry without necessarily leaking detailed reasons to clients if doing so reveals resource existence.

### Monitoring metrics

- Ratio of decisions using **direct owner** vs. **inherited owner**.
- Broken graph counts: cycles, orphans, cross-tenant parents, invalid child/parent types.
- Ancestor-lookup latency and PIP timeouts.
- Revocation propagation time after parent moves or ownership transfers.
- Requests hitting break-inheritance resources.
- **Side effects without a valid final Permit must equal zero**.

## 23. Ownership inheritance test matrix

Assume:

- Minh: active `editor` in `T-A`, owner of `D-1`, `D-2`.
- Lan: active `viewer` in `T-A`, owner of `P-1`.
- An: active `viewer` in `T-A`, owner of `F-1`.
- Hoa: active `editor` in `T-B`, no membership in `T-A`.
- `P-1` (T-A, owner Lan) → `F-1` (T-A, owner An) → `D-1` (T-A, owner Minh, normal, draft, inherit).
- `D-2` in same folder with `inheritanceMode=break`.
- `D-3` (T-A, restricted, owner Minh, inherit).
- `D-9` belongs to `T-B`.

| Request | Expected | Reason |
| --- | --- | --- |
| Minh reads `D-1` | **Permit** | Direct owner + read role + tenant |
| Lan reads `D-1` | **Permit** | Project ancestor owner, normal document, valid path |
| An reads `D-1` | **Permit** | Folder ancestor owner |
| Lan edits `D-1` | **Deny** | Viewer lacks update; inherited owner lacks update |
| An has editor role (non-direct-owner), edits `D-1` | **Deny** | Update policy requires direct owner |
| Minh edits `D-1` | **Permit** | Editor + direct owner + draft |
| Lan reads `D-2` | **Deny** | Inheritance broken at document |
| An reads `D-2` | **Deny** | Break blocks folder owner too |
| Minh reads `D-2` | **Permit** | Break does not block direct owner per example |
| Lan reads `D-3` | **Deny** | Restricted disallows inherited read |
| Hoa reads `D-1` despite owning a project in `T-B` | **Deny** | No membership in resource's tenant |
| Actor has role, yet path points into `T-B` | **Deny** | Invalid graph/tenant |
| Actor has inherited allow, yet explicit deny applies | **Deny** | Deny-overrides in example |
| Parent chain hits cycle/orphan | **Deny** inherited access | No complete trusted path |
| Lan holds cached Permit; `D-1` moves folders pre-response | Do not serve stale Permit against policy | Parent/version changed |
| PDP/PIP timeout | **No execution** | Fail closed |
| Lan tries to share `D-1` solely via inherited read | **Deny** | Lacks share permission |
| User submits forged `parentId=P-1` to read `D-9` | **Deny** | Real parent and tenant must come from database |

### TypeScript unit tests with `node:test`

Test examples for `decideDocumentAccess` in section 13:

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const actor: Actor = { id: "lan", authenticated: true };
const membership: Membership = {
  userId: "lan",
  tenantId: "T-A",
  status: "active",
  roles: ["viewer"]
};

const project: ResourceNode = {
  id: "P-1", tenantId: "T-A", type: "project",
  parentId: null, ownerId: "lan",
  inheritanceMode: "inherit", classification: "normal",
  status: "draft", version: 1
};
const folder: ResourceNode = {
  id: "F-1", tenantId: "T-A", type: "folder",
  parentId: "P-1", ownerId: "an",
  inheritanceMode: "inherit", classification: "normal",
  status: "draft", version: 1
};
const document: ResourceNode = {
  id: "D-1", tenantId: "T-A", type: "document",
  parentId: "F-1", ownerId: "minh",
  inheritanceMode: "inherit", classification: "normal",
  status: "draft", version: 1
};

const context: VerifiedContext = {
  activeTenantId: "T-A", explicitDeny: false
};

function effect(overrides: {
  actor?: Actor;
  action?: string;
  path?: readonly ResourceNode[] | null;
  membership?: Membership | null;
  context?: VerifiedContext;
} = {}): Decision["effect"] {
  return decideDocumentAccess({
    actor: overrides.actor ?? actor,
    action: overrides.action ?? "document.read",
    path: overrides.path === undefined
      ? [document, folder, project] : overrides.path,
    membership: overrides.membership === undefined
      ? membership : overrides.membership,
    context: overrides.context ?? context
  }).effect;
}

test("project owner can read normal document via inheritance", () => {
  assert.equal(effect(), "Permit");
});

test("break on document blocks ancestor owner", () => {
  assert.equal(effect({
    path: [{ ...document, inheritanceMode: "break" }]
  }), "Deny");
});

test("restricted document does not open inherited read", () => {
  assert.equal(effect({
    path: [{ ...document, classification: "restricted" },
      folder, project]
  }), "Deny");
});

test("ancestor owner does not automatically get update permission", () => {
  assert.equal(effect({ action: "document.update" }), "Deny");
  assert.equal(effect({
    action: "document.update",
    membership: { ...membership, roles: ["editor"] }
  }), "Deny");
});

test("direct owner with editor + draft can update", () => {
  assert.equal(effect({
    actor: { id: "minh", authenticated: true },
    action: "document.update",
    membership: { ...membership, userId: "minh", roles: ["editor"] }
  }), "Permit");
});

test("different tenant, explicit deny, and unverified deny", () => {
  assert.equal(effect({
    context: { ...context, activeTenantId: "T-B" }
  }), "Deny");
  assert.equal(effect({
    context: { ...context, explicitDeny: true }
  }), "Deny");
  assert.equal(effect({
    context: { ...context, explicitDeny: null }
  }), "Deny");
});

test("incomplete path, broken edge, and cycle are denied", () => {
  assert.equal(effect({ path: [document, folder] }), "Deny");
  assert.equal(effect({
    path: [document, { ...folder, id: "F-wrong" }, project]
  }), "Deny");
  assert.equal(effect({
    path: [document, { ...folder, parentId: "D-1" }, document]
  }), "Deny");
});

test("suspended role and undefined action are denied", () => {
  assert.equal(effect({
    membership: { ...membership, status: "suspended" }
  }), "Deny");
  assert.equal(effect({ action: "document.share" }), "Deny");
});
~~~

**Limitations of unit tests:** these `node:test` cases use fake objects controllable in code. Integration tests must prove **the PIP fetches only the real parent chain and rejects client-submitted chains**. Testing one policy function also does not prove every route/worker invokes the PEP.

## 24. Integration tests and concurrency testing

### Mandatory tests

1. **IDOR/BOLA:** user of folder `F-1` swaps ID to a document outside the tree; cannot read.
2. **Tenant boundary:** parent link in `T-A` pointing to `T-B` is rejected by schema or policy.
3. **Break inheritance:** ancestor owner loses read access after child switches to `break`.
4. **Direct owner not wrongly locked out:** break does not block direct owner when policy permits.
5. **Role permission:** project owner lacking `document.read` cannot read.
6. **Action separation:** `document.read` Permit does not grant `document.update/delete/share`.
7. **Sensitive fields:** readable document does not leak restricted fields in JSON, GraphQL, or exports.
8. **Recursive graph:** cycles, orphaned parents, depth overflow, or unsupported multi-parent all fail closed.
9. **Parent move:** post-move, old ancestor's cached inherited permission is not reused.
10. **Owner change:** new owner receives policy access; old owner is revoked within freshness goals.
11. **Explicit deny:** deny on resource/ancestor within scope blocks inherited allow.
12. **Bulk/list:** check every item and filter authorized set before counts/pagination.
13. **Attachments/signed URLs:** file cannot be downloaded merely via folder metadata read.
14. **Background export:** worker cannot use technical role to bypass inherited scope.
15. **PIP/PDP failure:** timeouts, malformed paths, stale snapshots produce zero Permits.
16. **Mass assignment:** PATCH body with `ownerId`, `parentId`, `tenantId` grants no access.
17. **TOCTOU:** role/grant/parent/owner/status changes between evaluation and commit.

### Barrier-based race condition test

~~~text
1. Create D-1 under F-1 in P-1 (owner Lan).
2. Lan's request R1 evaluates read on D-1 -> Permit via P-1.
3. Pause R1 right before returning sensitive data.
4. Request R2 moves D-1 to F-9 in Hoa's project, commits.
5. Resume R1.
6. Per defined consistency/freshness contract:
   - Re-evaluate and block if stale Permit is invalid, or
   - Enforce a policy-approved point-in-time snapshot.
7. Ensure audits do not falsely log the stale decision as current.
~~~

For **write actions**, enforce stricter conditions: if authorization relies on parent/ancestor, the transaction must ensure ancestry/permissions remain valid at commit time under the required consistency model. Never check only `document.version` if a parent can change without incrementing the document's version.

### Assert more than HTTP status codes

On Deny/Indeterminate, verify:

~~~text
Response:    No unauthorized document body/metadata.
Database:    No unauthorized rows updated/deleted/moved.
Queue:       No unauthorized events or jobs.
ObjectStore: No out-of-scope signed URLs or files issued.
Cache:       No Permit served from stale lineage.
Audit:       Decision/Execution reflect true state.
~~~

Returning `403` after already emitting an event or updating the database **is not proper security enforcement**.

## 25. Case study: project containing private folders

A design management application has:

~~~text
Tenant T-A
  Project Website P-W: owner Lan
    Folder Public F-P: owner Minh, inherit
      Document Specs D-S: owner Minh, normal, inherit
    Folder HR F-H: owner Ha, break
      Document Salary D-L: owner Ha, restricted, inherit

Tenant T-B
  Project Client P-C: owner Hoa
    Document Contract D-C: owner Hoa
~~~

Roles in `T-A`:

- Lan: viewer, has `document.read`.
- Minh: editor, has `document.read` and `document.update`.
- Ha: editor, plus permission to read her own `restricted` documents subject to policy conditions.
- Hoa holds roles only in `T-B`.

Policies:

1. Ancestor owner may read `normal` documents via unbroken `inherit` chains; no inherited update permission.
2. Folder `break` blocks all permissions from ancestors above, **without stripping direct owners or local grants**.
3. Restricted documents may be read only by direct owners meeting dedicated security conditions.
4. Roles/memberships must be active in the document's tenant.

### Questions

1. Can Lan read `D-S`? Why?
2. Can Lan read `D-L` as project owner?
3. Can Minh edit `D-S`?
4. Can Minh edit `D-L` if he knows its ID?
5. Can Hoa read `D-S` since she owns another project?
6. If `F-P` switches to `inheritanceMode=break`, how does Lan's access to `D-S` change?
7. If `D-S` moves to `F-H`, how do Lan/Minh/Ha's permissions change and what must be audited?
8. If Lan is delegated `document.share` on `F-P`, does that delegation allow sharing `D-L` or projects in other tenants?
9. If Lan's cached Permit persists after `F-P` transfers owner, what must happen?

### Suggested answers

1. **May Permit:** Lan holds `document.read` in `T-A`, owns `P-W`, `F-P` and `D-S` inherit, and `D-S` is `normal`.
2. **No:** `F-H` is a break point; `D-L` is also `restricted` and does not inherit from project owner.
3. **May Permit:** Minh directly owns `D-S`, has editor role in the right tenant, and document state permits update.
4. **No:** Minh neither owns `D-L` nor holds a valid permission/relationship.
5. **No:** `T-B` project ownership confers no rights in `T-A`; knowing IDs grants no access.
6. **Lan loses inherited read** through `F-P`; Minh retains direct-owner access to `D-S` per role/policy.
7. Re-evaluate the new ancestor path, `inheritanceMode` of document and target folder, and classification; audit old/new parents and invalidation. Moving must not implicitly change direct owner unless a separate rule says so.
8. **No:** delegations require explicit actions, resource scopes, tenants, expiry, and inheritance rules; never bleed past break folders or across tenants.
9. Invalidate or check lineage version/TTL and re-evaluate per action; never serve stale Permits past revocation tolerances.

### Practical assignment

Define an action `document.move` and a policy letting either the **source folder owner** or **direct document owner** propose a move, while only someone with write permission in the destination folder may confirm. Write at least eight negative test cases: cross-tenant, wrong parent type, cycle, missing role, restricted blocked, revoked permission, concurrent moves, and forged `parentId`.

## 26. Safe ownership inheritance design checklist

- [ ] Distinguish direct owner metadata from permissions inherited from parent resource owners.
- [ ] Explicitly list inheritable actions; never enable uncontrolled wildcard `inheritAll`.
- [ ] Define direct parent vs. all ancestors, depth cap, valid resource types, and valid edge types.
- [ ] Establish break-inheritance rules, explicit denies, and clear policy combining order.
- [ ] Tenant-scoped RBAC/permissions and object-level checks remain mandatory; ownership never grants global rights.
- [ ] Load parent, owner, tenant, and classification from authoritative sources; reject client body/header claims.
- [ ] Composite foreign keys protect same-tenant parent–child links when required by the model.
- [ ] Graph traversal enforces visited sets, cycle detection, max depth, and path completeness checks.
- [ ] Orphaned, malformed, or stale paths never produce an inherited Permit.
- [ ] Inheriting read never opens update, delete, share, `transferOwnership`, or export.
- [ ] Resource moves, owner/parent changes, and inheritance-mode edits require dedicated controlled actions.
- [ ] Delegations, local ACLs, and cross-tenant sharing each have bounded scope, expiry, grant rights, and revocation.
- [ ] Server-side PEPs cover REST, GraphQL, services, list/search/counts, files, exports, and background jobs.
- [ ] Restricted data and sensitive fields have dedicated rules and never leak via project owners.
- [ ] Decision caches key on actor, tenant, action, resource, lineage, policy version, and context.
- [ ] Re-evaluation/transactions/conditional writes prevent TOCTOU when parents or owners change.
- [ ] Missing PIP data, PDP errors, out-of-scope decisions, or unverified mandatory denies => **do not execute**.
- [ ] Audits log direct/inherited basis, matched ancestor, policy/lineage versions, and execution outcome.
- [ ] Tests verify BOLA/IDOR, cross-tenant, breaks, denies, graph cycles, moves, revocations, and negative side effects.
- [ ] Whenever adding a new resource type or action, review inheritance policies before allowing by default.

## 27. Key takeaways

**Ownership inheritance does not mean "a parent's owner has full control over every child".** It is a **parent–child permission rule** that exists only where policy explicitly defines the actions, direction and depth of inheritance, break points, exceptions, and tenant boundaries. A document's direct owner may still differ from the project owner; inherited read never turns into update, share, or transfer. To Permit, the server must combine **subject – action – resource – context**, roles/permissions, active tenant membership, trusted ancestry paths, classification, and mandatory denies/obligations. Parents, owners, and grants can change mid-flight, requiring freshness checks, transactions, and cache invalidation. Whenever paths are incomplete, tenants mismatch, or PDP/PIP fails, the PEP must **deny by default / fail closed**; tests must prove **no data or side effect escapes beyond granted ownership and inherited permissions**.
