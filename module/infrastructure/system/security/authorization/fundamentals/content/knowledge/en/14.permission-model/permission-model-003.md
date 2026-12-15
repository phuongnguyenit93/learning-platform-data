# Scope-Based Permissions — Limiting Access by Resource Boundary

## Learning Objectives

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, an authorization decision must bind to **principal**, **action**, **resource**, and **context**. The **Permission model** chapter explains how to represent permissions so the system knows not only *what can be done*, but also *on which part of the system it can be done*. The **Scope-Based Permissions** lesson focuses on the **effective boundary of a permission** (*permission scope*).

After this lesson, you can:

1. Distinguish permission names, grants, role bindings, and **scope**; explain why unscoped permissions easily create excessive privileges.
2. Design permission scopes for **tenant, workspace, project, folder, and specific object instances**, recognizing parent–child relationships and the limits of inheritance.
3. Combine scope with **RBAC**, **ABAC**, object-level ACLs, ownership, and context without conflating permissions across different tenants.
4. Build server-side authorization checks for individual resources and list queries, protecting against BOLA/IDOR, URL ID tampering, resource tree moves, and TOCTOU.
5. Test, audit, revoke, and review scope-based permissions in both synchronous requests and service principals or asynchronous jobs.

## 1. What Question Does Scope Answer?

A **Permission** describes an action that can be performed, such as **document.read** or **document.delete**. **Scope** describes the resource boundary within which a grant or role binding is effective.

Example: Minh is assigned the **editor** role in **project-7** of tenant **north**. Even though the editor role has the **document.update** permission, we cannot conclude Minh can edit every document in tenant north or in tenant south.

~~~text
Who?       principal = usr-minh
What?      action = document.update
Where?     scope = project:project-7 in tenant:north
Object?    resource = document:doc-42 belonging to project-7
Context?   account active, valid membership, current policy, ...
~~~

An illustrative grant can be represented as:

~~~json
{
  "principalId": "usr-minh",
  "role": "editor",
  "scope": {
    "type": "project",
    "id": "project-7",
    "tenantId": "north"
  },
  "status": "active"
}
~~~

This grant means the principal receives the role's permissions within the defined scope; it **does not mean** the principal has an editor role on every project.

**Mental formula:**

~~~text
Effective permission =
  principal and grant are valid
  AND action is in the grant's permissions
  AND resource falls within the scope covered by the grant
  AND tenant and object relationships are verified
  AND all relevant policy/context conditions are satisfied
  AND no overriding deny rule applies
~~~

Without valid **ALLOW** evidence, **DENY** (*deny by default*); when required data cannot be verified, **fail closed**.

## 2. Distinguishing Permission, Role, Binding, and Scope

| Concept | Meaning | Example |
| --- | --- | --- |
| **Permission / action** | Business capability under consideration | document.read, document.update, document.delete |
| **Role** | Group of permissions by responsibility | viewer, editor, project_admin |
| **Role binding** | Assignment of a role to a principal within a scope | usr-minh is editor at project-7 |
| **Direct grant / ACL** | Granting an action or role directly on a resource | usr-lan can read doc-42 |
| **Scope** | Resource boundary to which a grant applies | tenant:north, project:project-7, document:doc-42 |
| **Condition / ABAC** | Additional conditions required for access | account active, MFA, classification, expiration |
| **Effective permission** | Outcome after combining all permission sources | Can update doc-42, cannot update doc-99 |

A role may be defined identically across many tenants, but different **bindings** carry different scopes. Thus:

~~~text
role = editor
is different from
roleBinding = (usr-minh, editor, tenant:north/project:project-7)
~~~

Do not infer system-wide privileges from role names like **admin**, **owner**, or **editor**. You must know **where** the role is bound, which permissions truly belong to the role, and which combining algorithm the policy uses.

### 2.1. Scope Is Not Context

Scope typically represents a **set of resources**. Context is data used to decide permissions at request time, such as MFA, timestamp, access purpose, account state, or resource attributes.

Example:

~~~text
grant scope = project:project-7
action = document.export

condition = resource.classification != "restricted"
            AND context.mfaVerified == true
~~~

Scope project-7 determines which candidate objects are eligible; ABAC conditions can still prevent exporting a sensitive document **even within project-7**.

Likewise, do not use an **ownerUserId** column as sole proof of scope: ownership may be a separate policy condition, can change, and must be retrieved from the server.

## 3. Common Scope Levels

A SaaS platform might organize resources hierarchically:

~~~mermaid
flowchart TD
    S["System"]
    S --> A["Tenant: north"]
    S --> B["Tenant: south"]
    A --> W1["Workspace: research"]
    A --> W2["Workspace: finance"]
    W1 --> P1["Project: project-7"]
    W1 --> P2["Project: project-8"]
    P1 --> D1["Document: doc-42"]
    P2 --> D2["Document: doc-99"]
    B --> W3["Workspace: support"]
    W3 --> P3["Project: project-20"]
    P3 --> D3["Document: doc-201"]
~~~

| Scope | Example boundary | When used |
| --- | --- | --- |
| **System / global** | A well-defined set of system-wide functions | Specialized infrastructure administration, very restricted |
| **Tenant / organization** | Resources belonging to tenant north | Managing an organization's content and memberships |
| **Workspace** | Projects within workspace research | Team/department-level collaboration |
| **Project** | Resources within project-7 | Project-based permissions |
| **Folder / subtree** | Folder and descendants allowed to inherit by policy | Tree-structured documents |
| **Object / resource instance** | Only document doc-42 | Sharing or granting permissions to an exact object |
| **Field / operation-specific** | Reading only public fields or viewing only aggregate reports | Protecting sensitive data, requiring specific policies/obligations |

**Scope names and boundaries are not universal standards across all frameworks.** Each application must precisely define which resource types belong to each scope, how relationships are resolved, and which actions are supported.

A system/global permission also **does not imply bypassing all tenant or security constraints**. If a super-admin exists, clear rules, least privilege, auditing, and separate controls are required.

## 4. Scope Relationships: Containment Does Not Automatically Mean Inheritance

There are two separate questions:

1. Does the resource **belong** to a scope? For example, doc-42 is inside project-7.
2. Do permissions assigned at a parent scope **apply downward** to child resources?

The answer to (2) is **defined by policy**, not automatically inferred from (1).

For example, a system might have these rules:

- Role **project_editor** at project-7 grants **document.update** on all documents in that project, barring blocking conditions.
- Role **workspace_viewer** at research grants **document.read** on documents across all projects in research.
- Direct grant **document.read** on doc-42 must not automatically propagate upward to read project-7, workspace research, or doc-99.

~~~text
Binding: editor @ project-7
    -> May apply downward to doc-42 if rules allow
    -> Does not apply to doc-99 in project-8
    -> Does not apply to project-7 of another tenant
~~~

### 4.1. Do Not Confuse Containment with Other Relationships

| Relationship | Example | Automatically expands scope? |
| --- | --- | --- |
| **Containment** | Project contains document | Only when policy lets parent rights flow down to children |
| **Ownership** | User is owner of document | Does not automatically apply role permissions; is another source/condition |
| **Reference/link** | Task references document | No; links do not automatically grant permissions |
| **Membership** | User belongs to group | Can carry grants via group per policy, not resource containment |
| **Share/delegation** | Document shared directly with user | Only the explicitly granted action/resource/scope |
| **Dependency** | Document has attachment | Relevant only to business processing; does not automatically grant attachment read |

In graph/DAG models (where a resource has multiple parent relationships), define **which relationship edges permit permission inheritance**. Do not traverse all ancestors and treat every link as granting access.

### 4.2. Inheritance Breaks and Explicit Denies

Some systems allow breaking inheritance on sensitive folders. For instance, folder **HR-private** under workspace research has **inheritPermissions=false**, in which case workspace_viewer permissions do not apply to that folder and its documents if policy specifies so.

If an **explicit DENY** rule exists on the resource or via mandatory tenant policy, the system must define a combining algorithm, such as **deny-overrides**. Under that policy, even with an ALLOW from a parent-scoped role, the relevant DENY still blocks access.

Never assume **ALLOW at the closest scope always wins**, or **parent permissions always override child permissions**. This is a permission model choice that must be explicitly documented and tested.

## 5. Tenant as an Independent Protection Boundary

In many SaaS systems, the tenant is a mandatory data and administrative boundary. A binding:

~~~text
principal = usr-minh
role = tenant_admin
scope = tenant:north
~~~

does not automatically create access to resources belonging to tenant **south**.

The server must determine the **actual tenant of the resource** from an authoritative database/PIP. URLs, headers, or bodies like **X-Tenant-Id: north** are merely request inputs, insufficient to prove the resource belongs to north or that the caller is a valid member.

| Situation | Correct outcome |
| --- | --- |
| User is editor in north, document belongs to north, inside granted project | Can PERMIT if other conditions are satisfied |
| User is editor in north, document belongs to south | DENY unless an explicitly designed cross-tenant sharing policy exists |
| Client puts north in path, but ID points to a south document | Do not apply north role to south document |
| User has admin in north and viewer in south | Do not use north admin to edit south document |
| Service receives tenantId from a client-submitted job | Must verify tenant and scope from trusted sources |

If an application supports **cross-tenant sharing**, it needs an **explicit model for shared objects, actions, recipient principals, and data limits**. Never treat changing the tenant in a URL as a sharing mechanism.

### 5.1. A Tenant Can Contain Multiple Workspaces and Projects

Do not check only whether a principal has membership in a tenant and allow viewing all projects. Someone may be a **member** of north while only holding **project_editor** in project-7. Membership proves belonging to the organization; role/project bindings determine actions within specific scopes.

Some products grant a **tenant_viewer** role that can read every project in the tenant. That must be an approved rule, not a general assumption.

## 6. RBAC Scoped Bindings: Same Role, Different Boundaries

Consider a document app with roles:

| Role | Illustrative permissions |
| --- | --- |
| viewer | document.read |
| editor | document.read, document.update |
| project_admin | document.read, document.update, project.manage |
| compliance_reader | document.read with specific compliance conditions |

Bindings:

| Principal | Role | Scope |
| --- | --- | --- |
| usr-minh | editor | project:project-7 of north |
| usr-minh | viewer | project:project-8 of north |
| usr-lan | project_admin | project:project-8 of north |
| usr-lan | viewer | tenant:south |

Illustrative outcomes:

| Request | Expected decision |
| --- | --- |
| Minh edits doc-42 in project-7 | Can PERMIT |
| Minh edits doc-99 in project-8 | DENY unless another grant exists |
| Minh reads doc-99 in project-8 | Can PERMIT |
| Lan manages project-8 in north | Can PERMIT |
| Lan edits document in south while only viewer | DENY |
| Minh edits doc-201 in south | DENY |

The phrase **can PERMIT** is used because role and scope are only necessary conditions in many systems: the resource may be locked, ACLs may contain a DENY, ABAC may require MFA, or the account may no longer be active.

## 7. ABAC Adds Conditions on Top of Scope

Scope determines **which group of resources is eligible for evaluation**. ABAC determines whether the specific request satisfies the required attributes and conditions.

Example policy for document export:

~~~text
PERMIT document.export when:
  principal has export grant whose scope covers resource
  AND principal.active == true
  AND resource.tenantId == principal.allowedTenantId
  AND resource.classification != "restricted"
  AND context.mfaVerified == true
  AND grant.expiresAt > now (if expiration exists)
~~~

A user with the **exporter** role in workspace research who has not completed MFA can still be DENIED. Restricted documents inside the workspace may also be disallowed from export.

**Attributes must be trusted:** owner, classification, legalHold, tenant, membership state, and policy version are read from the server or a verified PIP. Do not let clients submit **classification=public**, **ownerId=me**, or **mfaVerified=true** to alter access.

## 8. Scope in Policy Decisions: Evaluation Workflow

A PEP/PDP can process requests as follows:

~~~mermaid
flowchart TD
    A["PEP receives request"] --> B["Authenticate principal"]
    B --> C["Normalize action"]
    C --> D["Load real resource + tenant + ancestry"]
    D --> E["Verify membership/authorization in tenant"]
    E --> F["Fetch relevant role bindings, grants, ACLs"]
    F --> G["Filter grants whose scope covers resource"]
    G --> H["Evaluate ABAC, DENY, and policy combining"]
    H --> I{"Valid PERMIT?"}
    I -->|"No / insufficient data"| N["Deny by default, fail closed"]
    I -->|"Yes"| J["PEP executes action conditionally"]
    J --> K["Audit principal/action/resource/scope/outcome"]
    N --> K
~~~

The order of checks may be optimized differently, but the invariants remain unchanged:

1. Principal must be authenticated (except for explicitly allowed public actions).
2. Action must reflect business semantics, not just HTTP method.
3. Actual resource and tenant must be verified from an authoritative source.
4. Grant/role binding must **cover the exact resource** and still be active.
5. All mandatory ABAC/deny/obligation constraints must be enforced.
6. Without a valid PERMIT or when critical data is missing, the action must not execute.

**Do not cache a PERMIT result from another resource and reuse it for a new object.** Every authorization request must bind to the principal, action, resource, tenant, and context.

## 9. TypeScript Example: Evaluating Grants by Scope

Assume the product has a **tenant -> workspace -> project -> document** tree and explicit rules: a tenant-level document.read/update/delete grant covers documents in that tenant; a workspace grant covers documents in that workspace; a project grant covers documents in that project; an object grant covers only the document with matching ID. These are **illustrative application semantics**, not universal defaults across all systems.

The functions below assume principal, membership, document metadata, and grants have already been **verified by the server**. Each grant has already been **materialized into concrete actions** from roles/ACLs; never let clients fabricate the grant array.

~~~typescript
type Action = "document.read" | "document.update" | "document.delete";
type ScopeType = "tenant" | "workspace" | "project" | "document";
type Effect = "ALLOW" | "DENY";

type Principal = {
  id: string;
  active: boolean;
  activeTenantId: string;
};

type Membership = {
  principalId: string;
  tenantId: string;
  active: boolean;
};

type DocumentResource = {
  id: string;
  tenantId: string;
  workspaceId: string;
  projectId: string;
  classification: "internal" | "restricted";
  legalHold: boolean;
  deleted: boolean;
};

type Grant = {
  id: string;
  principalId: string;
  tenantId: string;
  action: Action;
  effect: Effect;
  scopeType: ScopeType;
  scopeId: string;
  active: boolean;
  expiresAtMs: number | null;
};

type TrustedContext = {
  nowMs: number;
  mfaVerified: boolean;
};

type Decision = "PERMIT" | "DENY";

function coversDocumentScope(
  grant: Grant,
  document: DocumentResource
): boolean {
  if (grant.tenantId !== document.tenantId) return false;

  switch (grant.scopeType) {
    case "tenant":
      return grant.scopeId === document.tenantId;
    case "workspace":
      return grant.scopeId === document.workspaceId;
    case "project":
      return grant.scopeId === document.projectId;
    case "document":
      return grant.scopeId === document.id;
  }
}

function isApplicableGrant(
  grant: Grant,
  principal: Principal,
  action: Action,
  document: DocumentResource,
  context: TrustedContext
): boolean {
  return (
    grant.active &&
    (grant.expiresAtMs === null ||
      grant.expiresAtMs > context.nowMs) &&
    grant.principalId === principal.id &&
    grant.action === action &&
    coversDocumentScope(grant, document)
  );
}

function decideDocumentAction(
  principal: Principal,
  membership: Membership | null,
  action: Action,
  document: DocumentResource,
  grants: readonly Grant[],
  context: TrustedContext
): Decision {
  // Reject general invalid states and boundaries first.
  if (!principal.active || document.deleted) return "DENY";
  if (principal.activeTenantId !== document.tenantId) return "DENY";

  if (
    !membership?.active ||
    membership.principalId !== principal.id ||
    membership.tenantId !== document.tenantId
  ) return "DENY";

  // ABAC constraints apply across all grants in this example.
  if (
    document.classification === "restricted" &&
    !context.mfaVerified
  ) return "DENY";

  if (action === "document.delete" && document.legalHold) {
    return "DENY";
  }

  const matches = grants.filter(grant =>
    isApplicableGrant(grant, principal, action, document, context)
  );

  // Chosen combining rule: explicit DENY overrides ALLOW.
  if (matches.some(grant => grant.effect === "DENY")) return "DENY";
  if (matches.some(grant => grant.effect === "ALLOW")) return "PERMIT";

  return "DENY"; // No matching grant: deny by default.
}
~~~

### 9.1. Results with Same Principal and Different Scopes

Suppose usr-minh has an ALLOW grant for document.update in **project-7 of north**, while doc-42 belongs to project-7 and doc-99 belongs to project-8.

~~~text
decide(document.update, doc-42) -> PERMIT if other conditions are valid
decide(document.update, doc-99) -> DENY
decide(document.update, doc-201 of south) -> DENY
~~~

Suppose doc-42 has classification **restricted** and the principal lacks valid MFA; all three requests above are DENIED by the example's ABAC constraint.

**Important code limitations:**

- It only handles the **document** resource type, four scope types, and illustrative inheritance rules. Do not apply it blindly to project.manage, billing, or multi-parent objects.
- The document's workspaceId/projectId relationships must come from a trusted source and be checked for valid tenant and hierarchy. If metadata/ancestry is missing or inconsistent, **fail closed**; do not turn empty strings into a valid scope.
- Runtime data must undergo schema validation. TypeScript only checks types at compile time, not network payloads.
- No explicit allow is inferred from ownership or role names; those rights must be materialized into grants or evaluated by a separate policy.
- The DENY-override and ABAC rules are chosen **by example design**. Other engines may use different policy combining rules; fix and test those semantics.
- Obligations (field filtering), authz epochs, delegated scopes, or database-level TOCTOU handling are not shown yet.
- Never allow clients to send principal, membership, grants, or context.mfaVerified for the PDP to treat as trusted inputs.

## 10. PostgreSQL Example: Query Filtered by Tenant and Scope

Suppose the database stores:

- **documents**: id, tenant_id, workspace_id, project_id, title, deleted_at.
- **tenant_memberships**: user_id, tenant_id, status.
- **role_bindings**: user_id, tenant_id, role_id, scope_type, scope_id, active.
- **role_permissions**: role_id, resource_type, action.

Role bindings are scoped at tenant/workspace/project/document; every scope ID must be validated as belonging to the exact tenant when assigning a binding.

The following example retrieves a document **if** the user has a role allowing **document.read** with a scope covering the document.

~~~sql
-- $1: verified_user_id from valid session/token
-- $2: requested_document_id
-- $3: verified_active_tenant_id verified by server

SELECT d.id, d.tenant_id, d.title
FROM documents AS d
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.deleted_at IS NULL
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.user_id = $1
      AND m.tenant_id = d.tenant_id
      AND m.status = 'active'
  )
  AND EXISTS (
    SELECT 1
    FROM role_bindings AS b
    JOIN role_permissions AS p
      ON p.role_id = b.role_id
    WHERE b.user_id = $1
      AND b.tenant_id = d.tenant_id
      AND b.active = TRUE
      AND p.resource_type = 'document'
      AND p.action = 'document.read'
      AND (
        (b.scope_type = 'tenant'
         AND b.scope_id = d.tenant_id)
        OR
        (b.scope_type = 'workspace'
         AND b.scope_id = d.workspace_id)
        OR
        (b.scope_type = 'project'
         AND b.scope_id = d.project_id)
        OR
        (b.scope_type = 'document'
         AND b.scope_id = d.id)
      )
  );
~~~

**Note:** This query only illustrates the part of **finding an ALLOW grant via RBAC**. It **does not enforce** explicit DENY, ABAC, direct non-role grants, data lock state, grant expiration conditions, special hierarchies, or obligations. Thus, it is only usable if application policy specifies those conditions do not apply, or another PDP/PEP step checks them thoroughly before returning data. Do not copy this query as a complete authorization engine.

**Tenant constraints must appear on every protected relationship.** The `b.tenant_id = d.tenant_id` clause prevents a role binding from another tenant from being used on the current document, but it is **not enough** if the system allows workspace/project data with mismatched tenants. Foreign keys, ownership relationships, and checks during resource creation/movement must be protected.

### 10.1. List Queries Must Filter at the Source

For a **GET /documents** endpoint, do not fetch all documents and let the UI hide unauthorized ones. Depending on the model, you should:

- Query with **tenant and scope predicates** directly in the database, or
- Fetch a safely bounded candidate set and evaluate per-resource policy before returning, or
- Use PDP-generated and PEP-applied filters with accuracy and version controls.

Never infer that because a user can read **one document**, they can list all of them. **document.list** and **document.read** permissions can differ; record counts, metadata, and cursors can also leak resources.

When paginating, always apply authorization predicates **before** publishing data. Totals, statistics, and search indexes must also protect the same scope.

## 11. Roles of PEP, PDP, PAP, and PIP

Each component has responsibilities regarding scope:

| Component | Role |
| --- | --- |
| **PEP** | Intercepts requests, identifies specific action and resource, enforces decisions on server |
| **PDP** | Combines grants, scope, ABAC, DENY, and policies to return a decision |
| **PIP** | Supplies memberships, ACLs, parent relationships, tenant, and resource state from trusted sources |
| **PAP** | Manages role definitions, bindings, scope grants, approvals, versioning, and revocation |

A PEP calling a PDP with a client-sent documentId must ensure the **PDP or PIP looks up the real resource and tenant**. If the PEP passes a tenantId taken verbatim from the URL and the PDP trusts that field unconditionally, ID tampering can cause cross-tenant access.

The PEP must verify that the result is bound to the **exact principal, action, resource, tenant, version, and obligations**. A PERMIT result for doc-42 must never be used for doc-99 or for a delete action.

## 12. Scope During Mutations, Resource Moves, and TOCTOU

Effective permissions can change when a resource is moved.

For example, doc-42 is in project-7 (where Minh is an editor), and is later moved to project-8 (where Minh is only a viewer). Minh's **document.update** permission must be evaluated against the **current** location and policy, not by retaining the PERMIT from project-7.

When moving a resource:

1. Check permission to **move out of source** and **create/place into destination** per defined separate actions.
2. Verify whether source/destination share the same tenant or whether cross-tenant transfer is allowed via a controlled process.
3. Update parent/workspace/project relationships within an appropriate transaction; check for cycles if the hierarchy allows parent-child links.
4. Recompute/invalidate effective permissions and related caches.
5. Audit actor, resource, source/destination, and resulting permission changes.

**TOCTOU:** If the PEP checks update permission while the document is in project-7, but before the UPDATE statement runs the document is moved to project-8, the old decision may be invalid. For sensitive mutations, use transactions, locking, optimistic concurrency, or conditional writes checking scope and resource version matching consistency guarantees.

A document version can help guard against resource races, but does not by itself resolve concurrent changes to **role bindings or grants** happening elsewhere. For immediate revocation requirements, add permission version/epoch synchronization or an equivalent mechanism.

## 13. Scope for Service Principals, Tokens, and Asynchronous Jobs

Service principals also need scoped permissions, not system-wide defaults.

For example, a **report-worker** job only needs:

~~~json
{
  "servicePrincipal": "svc-report-worker",
  "permission": "report.generate",
  "scope": {
    "tenantId": "north",
    "projectId": "project-7"
  },
  "expiresAt": "2026-12-01T00:00:00Z"
}
~~~

Dates and IDs are only examples. A service does not need **tenant.admin** or **document.delete** just because it runs in the backend.

When a service acts on behalf of a user:

- **Actor:** executing service identity.
- **Effective principal:** represented user, if any.
- **Delegated scope:** actions/resources/tenants validly delegated by the user and system.
- **Execution context:** permission and resource state when the job runs, or pre-sealed time-limited delegation proof.

Do not let a worker with broad technical privileges use them to bypass user restrictions (*confused deputy*). If a job is queued while the user still has access and executes after the grant is revoked, policy must specify whether to **recheck at runtime** or rely on approved delegation with clear scope, expiration, and revocation.

### 13.1. Scope in Tokens Does Not Replace All Checks

A JWT with a **scope=project-7** claim may have a valid signature while grant info has gone stale after a revocation or resource move. To achieve required freshness, use short TTLs, online authorization, introspection, authz epochs, or cache invalidation, chosen according to risk.

**Do not take self-declared scope from query/body** as authorization. Even scope inside a signed token only has meaning within its corresponding **issuer, audience, expiration, and authorization policy**.

## 14. Decision Caches Must Include Scope

An authorization cache entry typically depends on principal, action, resource, tenant, context, policy version, and grants/relationships.

~~~text
UNSAFE:
  cache["document.read"] = PERMIT

ALSO INSUFFICIENT:
  cache["doc-42"] = PERMIT

MUST BIND:
  cache[principal, action, resourceId, tenantId,
        resourceVersion, policyVersion, relevantContext,
        authorizationEpoch] = decision
~~~

Even with a complete key, **TTL and invalidation** are still needed when role bindings, groups, ACLs, tenant memberships, or resource relationships change. An old permit in project-7 can become wrong the moment the document moves to project-8.

For delete, sensitive export, or administrative actions, do not continue using a cached PERMIT when required freshness cannot be verified. **Fail closed** without a trustworthy decision.

## 15. Lifecycle of Granting, Reducing, and Revoking Scope

A binding should have an owner, reason, grant timestamp, approver, expiration, and verified resource scope.

| Change | Required action |
| --- | --- |
| **Grant** | Check actor has permission to grant on that scope; avoid granting broader than delegated rights |
| **Expand scope** | Treat as privilege escalation; require approval and impact analysis |
| **Reduce scope** | Narrow from tenant to project or project to object when business allows |
| **Revoke** | Remove grant/binding at exact source; check if other grant paths still ALLOW |
| **Role permission change** | Recompute effective permissions of all bindings sharing that role |
| **Resource move** | Recompute scope based on current ancestry and policy |
| **Tenant offboarding** | Revoke memberships and related delegations/credentials per policy |

Do not equate **revoking one grant** with **losing effective permission**: a user might retain the same permission via a group, another role, a direct ACL, or a parent grant. Effective access must be re-evaluated for the exact principal/action/resource/context.

Auditing each scope change should record actor, target principal, action, old/new scope, tenant, policy version, timestamp, and propagation outcome. The grant management API itself must enforce permissions on the server.

## 16. Vulnerabilities from Incorrect Scope Modeling

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Checking only role name | Editor of project A edits document in project B | Verify role binding scope and actual resource |
| Trusting client `tenantId` | Cross-tenant access | Resolve real tenant, membership, and scope server-side |
| Role from tenant A used in B | Breaks tenant isolation | Bind every grant to tenant and resource tenant |
| Inheriting across all graph links | Permissions leak across invalid references/shares | Only traverse relationships with defined inheritance semantics |
| Read permission inferred as update/delete | Impact escalation | Separate clear actions, never infer from HTTP method |
| Object grant applied to whole project | BOLA/IDOR | Match scope type and ID exactly |
| Skipping ABAC after scope match | Exports restricted or legally held documents | Bind context/attribute policies |
| Unbounded global admin | Compromised account affects whole system | Minimal scope, separate controls, audit |
| Resource moved while old PERMIT cached | Access doesn't match new parent/tenant | Versioning and invalidation on resource moves |
| Filtering only in UI | List/download APIs leak data | Filter/enforce on server |
| Checking only first document of batch | Unauthorized remaining items still processed | Check every resource or full-set policy |
| Old token scope remains valid after revoke | Post-revocation privilege bypass | TTL, versioning, introspection, or online PDP |
| Missing ancestry data still ALLOWs | Wrong scope due to broken parent chain | Fail closed on missing/conflicting attributes |

**BOLA/IDOR** is often the direct consequence of authorization checking only the action without binding to the **real object and scope**.

## 17. Auditing and Test Matrix for Scope-Based Permissions

A useful audit event can store:

~~~json
{
  "requestId": "req-981",
  "principalId": "usr-minh",
  "action": "document.update",
  "resourceId": "doc-99",
  "resourceTenantId": "north",
  "matchedScope": null,
  "policyVersion": "policy-v22",
  "authorizationDecision": "DENY",
  "reason": "no_matching_scope",
  "enforcementOutcome": "blocked"
}
~~~

The **matchedScope** field helps investigate why an ALLOW applied; on a DENY due to missing grants, it can be null. Do not log raw tokens, grant secrets, or document contents.

### 17.1. Test Matrix

Set up tenants **north/south**, workspaces **research/finance**, projects **project-7/project-8**, and documents **doc-42/doc-99/doc-201** as in the section 3 diagram.

| Scenario | Expected outcome |
| --- | --- |
| Editor project-7 updates doc-42 in project-7 | Can PERMIT if policy conditions hold |
| Editor project-7 updates doc-99 in project-8 | DENY |
| Viewer project-8 reads doc-99 | Can PERMIT |
| Viewer project-8 deletes doc-99 | DENY |
| Admin north tries to update doc-201 in south | DENY unless explicit cross-tenant grant exists |
| Client switches URL to tenant north with south document ID | DENY per real tenant |
| Object grant for doc-42 tries to read doc-99 | DENY |
| Workspace viewer reads document in another workspace | DENY |
| Direct DENY on doc-42 and ALLOW from project-7 | DENY if policy chooses deny-overrides |
| Folder with inheritance disabled | Parent grant does not flow down to folder per policy |
| Restricted document, grant in scope, no MFA | DENY per illustrative ABAC |
| Batch with doc-42 and doc-201 | Do not process out-of-scope objects; follow clear atomic/partial policy |
| Resource moves project during UPDATE | Do not use old project permission if conditions changed |
| Role assignment revoked while group grant remains | Check effective permissions, do not assume DENY |
| Service in north uses delegated scope to read south document | DENY unless cross-tenant delegated |
| PDP/PIP missing real tenant or hierarchy | Fail closed, never infer PERMIT |
| API lists tenant south documents with north role | Do not return out-of-scope records/metadata |
| Cached PERMIT of doc-42 used for doc-99 | Detected and blocked |
| User without grant.manage changes scope to tenant | Server permission management API DENYs |
| Editor role gets delete permission added | Review all bindings and impact before applying |

Tests must execute against the real API/server or integrated policy engine with **actual resource data**, not just checking that a UI button is hidden. Include export, download, GraphQL, search, job queue, webhook, and file storage endpoints where used by the system.

## 18. Practical Scenario: Project and Tenant Permissions

**Context:** A SaaS platform has tenants **atlas** and **nova**. Inside atlas, workspace **engineering** contains two projects **core** and **mobile**.

- An is **editor** in project core and **viewer** in project mobile.
- Binh is **tenant_admin** of atlas but has no membership in nova.
- Document **core-spec** belongs to project core; **mobile-plan** belongs to project mobile.
- Document **payroll** belongs to tenant nova, with an ID guessable by clients.
- **core-secret** is in project core but has restricted classification and requires MFA to read.
- Service **sync-worker** has document.read permission only in project core.

Analyze:

1. Can An update **core-spec**? What about **mobile-plan**?
2. If An is explicitly shared **document.read** on mobile-plan, does that share grant delete rights or edit access to the entire project mobile?
3. Can Binh edit payroll by sending an atlas path and swapping the document ID?
4. Can sync-worker use its read permission in project core to read payroll or delete core-spec?
5. Can An read core-secret without MFA, despite being an editor in core?
6. If core-spec moves from core to mobile between PEP check and update execution, what must happen?
7. If an admin wants to grant An the editor role across all of tenant atlas instead of just project core, why is this a privilege expansion requiring review?
8. What fields should be audited to explain why a request was DENIED due to scope?

**Suggested answers:**

1. An can receive PERMIT to update core-spec if other conditions hold; updating mobile-plan is DENIED if only holding viewer in mobile.
2. No. Object- and action-level ACL only allows reading mobile-plan; it does not imply delete, update, or project-wide permissions.
3. No. The real resource belongs to nova; atlas's tenant_admin role does not automatically apply to nova.
4. No. The service's scope is core and action read; it does not cover nova or the delete action.
5. No, if ABAC policy requires MFA for restricted documents.
6. Ensure the decision relies on current location and version using transactions/conditional mutations or synchronized rechecks; do not use a PERMIT from the old scope.
7. Because expanding from one project to the entire tenant increases the number of affected objects; it requires approval, least privilege, and impact analysis.
8. Record principal, action, resource ID, real tenant, evaluated/matched scope, policy version, decision/reason, PEP enforcement, request ID, and timestamp; do not record secrets.

## 19. Scope-Based Permission Design Checklist

- [ ] Does every role binding/grant have trusted **scope type, scope ID, and tenant**?
- [ ] Are permissions standardized by business **action**, never inferred from role names?
- [ ] Are **scope covers resource** rules written and tested for each resource type?
- [ ] Do only defined relationships permit inheritance, without confusing references with containment?
- [ ] Is the resource's true tenant verified server-side, independent of client input?
- [ ] Are RBAC, ABAC, ACL, and DENY combined under clear semantics?
- [ ] Without a matching ALLOW or when data is missing, does it **deny by default / fail closed**?
- [ ] Does the PEP enforce on the server for read, update, delete, export, and list operations?
- [ ] Do bulk/job/delegation paths check every object and tenant per policy?
- [ ] Do caches, tokens, resource moves, and revocations have appropriate versioning/invalidation?
- [ ] Do APIs for granting/revoking grants also enforce scoped administrative permissions?
- [ ] Do audits record principal/action/resource/tenant/scope and enforcement outcomes?
- [ ] Are BOLA/IDOR, cross-tenant, hierarchy, stale cache, and TOCTOU tested?

## Key Takeaways

**Scope-based permissions combine the question "what can be done?" with "on which resources can it be done?"** A role or grant only creates permissions within **defined boundaries and conditions**, never automatically opening an entire tenant or the entire system. To decide accurately, the server must verify **principal, action, resource, context**, the true tenant, parent–child relationships, RBAC/ABAC, object-level ACLs, and restrictive policies. Permissions at a parent scope only apply downward when policy allows; permissions in one tenant never carry over to another tenant. **Deny by default, fail closed, least privilege, server-side PEP enforcement, and object-level testing** are the foundations that keep the scope model from turning into access vulnerabilities.
