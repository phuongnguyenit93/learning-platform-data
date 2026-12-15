# Group Principal

## Learning Objectives

After this lesson, you will be able to:

- Explain what a **group principal** is and distinguish **the entity making the request (subject/actor)** from **the group granted permissions (group principal)**.
- Describe how permissions flow from **principal → membership → group → grant/role → resource/action**; distinguish groups from roles, ACLs, and ABAC attributes.
- Control memberships, nested groups, dynamic groups, and **tenant** boundaries without trusting client-supplied data.
- Build **server-side** authorization evaluation with default deny, clear conflict resolution, auditing, and permission revocation.
- Design test cases that detect **IDOR/BOLA**, cross-tenant access, and privilege escalation via membership manipulation.

## 1. What Is a Group Principal?

In authorization, a **subject** is the entity sending a request to perform an action, such as a user calling an API or a service running a job. A **principal** is the security identity used by the system to identify and assign permissions: a user, a service account, or a **group** with its own identifier. In many models, a group itself is a **group principal** because it can appear directly as a **grantee** in an ACL or role assignment.

For example, a document system has a group `finance-reviewers`. Instead of granting read permission on `report-2026` individually to 20 employees, an administrator grants **`document:read` to the group principal `finance-reviewers`**. Anyone holding valid membership in the group within the permitted tenant scope can inherit read access according to policy.

**Common point of confusion:** When a group member clicks “View report,” the entity actually sending the request is still **that user**. The group is a source of permissions applied to the user; belonging to a group does not mean the user “logs in as the group identity” or allow hiding the actor in audit logs.

| Concept | Answers the Question | Example |
| --- | --- | --- |
| **User/service principal** | Who actually initiated the request, and how were they authenticated? | `user:lan`, `service:export-job` |
| **Group principal** | Which collection of principals can receive a shared grant? | `group:finance-reviewers` |
| **Group membership** | Does this principal belong to that group, in this scope and at this time? | Lan is an active member of `finance-reviewers` in tenant A |
| **Role** | What functional permission set corresponds to a responsibility? | `viewer`, `editor`, `approver` |
| **Grant/ACL entry** | Which permission is granted to which principal on which resource? | `group:finance-reviewers` has `document:read` on `report-2026` |
| **Policy** | Does the combination of roles, groups, attributes, and context allow this specific operation? | Allowed to read if in the right tenant, group has grant, and document is unrestricted |

A group may contain users, service principals, or child groups depending on design; never assume all member types are supported by default. Each principal type needs a **stable ID, explicit kind, and specific scope** to avoid name collisions or identity confusion.

## 2. Why Grant Permissions to Groups?

Suppose an organization has 500 employees and 30 projects. If permissions are assigned per person, every time an employee switches projects multiple individual ACLs must be updated. With group principals, the system can:

1. Create group `project-blue-readers` for people needing to read Blue project documents.
2. Grant `document:read` on selected resources to that group.
3. Add or remove members from the group via a membership management workflow.
4. Let the PDP compute **effective** permissions from active memberships and applicable grants.

Benefits include centralized administration, fewer repetitive grants, and easier auditing of “who can access this resource?”. However, the broader the group, the greater the **blast radius of a single membership addition**. Adding the wrong person to a group with read access to sensitive data can be equivalent to granting hundreds of indirect permissions.

Relationship example:

```mermaid
flowchart LR
    U[Lan / user principal] -->|membership in tenant A| G[group: finance-reviewers]
    G -->|ACL: document:read| R[Document report-2026]
    G -->|scoped role assignment| V[role: finance-viewer]
    V -->|contains permission| P[document:read]
    S[Server / PEP] -->|checks tenant, resource, context| D{PDP}
    U -. requests .-> S
    D -->|PERMIT or DENY| S
```

The two permission paths in the diagram are **two possible mechanisms**, not a requirement that systems use both simultaneously:

- **Group-based ACL:** the group is directly granted an action on a specific object, such as `report-2026`.
- **RBAC via group:** the group receives role `finance-viewer` within a tenant or project, and the role contains permissions; policy can still constrain access at the object level.

## 3. Groups, Roles, and Tenants Do Not Replace One Another

A **group** typically represents a **set of principals**: “accounting department staff,” “Blue project members.” A **role** represents a **set of permissions or responsibilities**: “viewer,” “approver,” “project admin.” One group may receive one or more roles; one user may belong to multiple groups and also hold direct grants. Group membership **is not** proof that every operation by a member is permitted.

| Scenario | Correct Conclusion |
| --- | --- |
| Lan belongs to group `project-blue` | Establishes Lan belongs to a principal set; still must check whether the group has a matching grant/role |
| Group `project-blue` receives role `editor` in tenant A | Lan may inherit the role's permissions within **scope A**, still subject to resource policies |
| Lan is `admin` in tenant A, `viewer` in tenant B | Must not use tenant A admin permissions when accessing tenant B resources |
| Groups share the same name `finance` in two tenants | The two groups must be distinguished by ID and tenant; never merge permissions by display name |
| Document shared only with A's `auditors` group | Members of B's group do not gain access even if the group names match |

In **multi-tenant** systems, the safe default is that a group belongs to a specific tenant, e.g., `(tenantId, groupId)`. Authorization evaluation must simultaneously ensure:

1. The subject holds active membership in the tenant.
2. Group membership is verified and valid **within that tenant**.
3. The group holds a grant/role scoped to the matching tenant.
4. The resource belongs to the tenant targeted by the request, or an approved cross-tenant sharing rule exists.

If an organization-wide group or cross-tenant sharing is desired, an **explicitly designed** **global/organization group** model and delegation relationship are required. Never broaden permissions by omitting the `tenantId` filter.

### Effective Permission Examples

| Subject | Group in Tenant A | Grant on `doc-A1` | Request | Result |
| --- | --- | --- | --- | --- |
| Lan | `g-auditors` | Group has `read` | Read `doc-A1` | `PERMIT` if no deny rule applies |
| Minh | `g-engineers` | No read grant for this group | Read `doc-A1` | `DENY` |
| Lan | `g-auditors` | Only `read` | Update `doc-A1` | `DENY` |
| Hương | `g-auditors` in tenant B | `doc-A1` ACL grants only to group in A | Read `doc-A1` | `DENY` |
| Lan | `g-auditors` in A but membership revoked | Group grant still exists | Read `doc-A1` | `DENY` once revocation takes effect |

## 4. Data Model for Group Principals

To avoid ambiguity, each relationship should store IDs, principal kinds, tenants, statuses, and appropriate expiration attributes.

| Data Entity | Typical Fields | Role |
| --- | --- | --- |
| `principals` | `id`, `kind=user/service`, `active` | Identity and status of the subject |
| `tenant_memberships` | `tenant_id`, `principal_id`, `active` | Proves the subject belongs to the tenant |
| `groups` | `id`, `tenant_id`, `name`, `active` | Group principal with a unique identifier |
| `group_memberships` | `group_id`, `member_kind`, `member_id`, `active`, `expires_at` | Links a principal to a group |
| `resource_grants` | `tenant_id`, `resource_id`, `grantee_kind`, `grantee_id`, `action`, `effect` | Grants/denies permissions on an object |
| `role_bindings` (if using RBAC) | `tenant_id`, `role_id`, `grantee_kind`, `grantee_id` | Assigns roles to users/services/groups |

Logical data example:

```text
Tenant: A
  user:lan              -> active member of A
  group:g-auditors      -> tenant A, active
  group_membership      -> (user:lan, group:g-auditors, active)
  document:doc-A1       -> tenant A, status active
  resource_grant        -> (group:g-auditors, doc-A1, document:read, PERMIT)

Tenant: B
  group:g-auditors-B    -> tenant B, distinct group even if display name is similar
```

Constraints to enforce at the storage or service layer:

- Validate foreign keys and tenants across groups, memberships, grants, and resources. Do not create a membership linking group A to a user who has no right to join A unless policy permits it.
- Use stable IDs for grants; **never use display names, email addresses, or client-entered group strings** as permission keys.
- If an expiration date exists, membership is valid only within the allowed window; temporary privileges must be revoked on time.
- Security-sensitive fields like `active`, `tenantId`, `granteeKind`, and group admin permissions may only be modified via dedicated permission-checked APIs.
- Define clearly whether deleting/disabling a group leaves dangling ACLs/role bindings; an inactive group status must invalidate indirect permissions.

Membership management should have **independent operational permissions** from resource usage. Having permission to “read reports” does not automatically grant permission to add members to the group allowed to read reports.

## 5. How Does the Server Compute Effective Principals and Decide Access?

For a document read request, the server might compute:

```text
authenticatedActor = user:lan
tenant             = A
effectivePrincipals = {
  user:lan,
  group:g-auditors,
  group:g-project-blue
}
action             = document:read
resource           = document:doc-A1 (tenant A)
context            = active memberships, active document
```

The **effective principal set** consists of identifiers verified by the system as able to carry permissions for the actor, including the direct actor and groups with valid memberships. This set may include role bindings in other designs, though groups and roles should be modeled separately.

Typical evaluation flow:

```mermaid
sequenceDiagram
    actor C as Client
    participant PEP as API / PEP
    participant PIP as Identity + DB / PIP
    participant PDP as Policy / PDP
    C->>PEP: GET /tenants/A/documents/doc-A1
    PEP->>PEP: Authenticate actor user:lan
    PEP->>PIP: Verify tenant and load doc-A1
    PIP-->>PEP: Trusted tenant, resource, status
    PEP->>PIP: Compute active groups and grants in tenant A
    PIP-->>PEP: Effective principals, grants, attributes
    PEP->>PDP: subject, action, resource, context
    PDP-->>PEP: PERMIT/DENY + reason
    alt PERMIT
        PEP-->>C: Permitted resource data
    else DENY
        PEP-->>C: 403 or 404 per policy
    end
```

Mandatory principles:

1. **Authenticate the actor first:** A valid token only establishes the principal; it does not prove permission on `doc-A1`.
2. **Verify tenant before applying grants:** Sending `tenantId=A` is a client context selection that must be checked against memberships and resources.
3. **Load memberships from trusted sources:** Never trust `groups: ["admin"]` in a request body; group claims in tokens must come from a trusted issuer with appropriate validity lifetimes.
4. **Evaluate permissions by action and object:** A group with `read` does not have `update`; a grant on `doc-A1` does not automatically apply to `doc-A2`.
5. **Resolve conflicts explicitly:** In the example below, **explicit deny overrides permit**; if no rule permits, the outcome is `DENY`.
6. **Enforce on the server:** Hiding UI buttons only helps UX; APIs, services, batch jobs, exports, and data access paths must all enforce permissions.

APIs should return `401` when valid authentication is missing, and `403` when permissions are insufficient. For objects whose existence must remain hidden, `404` can be returned consistently to limit information disclosure.

## 6. TypeScript Example: ACL for Users and Groups

The following snippet implements an **illustrative policy** for documents in a tenant. It supports **direct** memberships between user/service principals and groups; nested groups are not yet supported. The combining rule is **deny-overrides**: an applicable `DENY` grant takes precedence over any `PERMIT` grant. Locked documents cannot be updated, though they can be read if permitted.

The `groups`, `groupMembers`, `grants`, `actor`, and `document` inputs in this example must be **retrieved by the server from trusted data filtered by tenant and resource**, never from arbitrary client-sent JSON.

```ts
type ActorKind = "user" | "service";
type GrantPrincipalKind = ActorKind | "group";
type Action = "document:read" | "document:update";
type Effect = "PERMIT" | "DENY";

type Actor = {
  id: string;
  kind: ActorKind;
  active: boolean;
  tenantMemberships: Record<string, boolean | undefined>;
};

type Group = {
  id: string;
  tenantId: string;
  active: boolean;
};

type GroupMember = {
  tenantId: string;
  groupId: string;
  memberKind: ActorKind;
  memberId: string;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  status: "active" | "locked";
};

type Grant = {
  tenantId: string;
  resourceId: string;
  granteeKind: GrantPrincipalKind;
  granteeId: string;
  action: Action;
  effect: Effect;
  active: boolean;
};

type AuthzRequest = {
  actor: Actor | null;
  activeTenantId: string;
  action: Action;
  document: Document;
  groups: Group[];
  groupMembers: GroupMember[];
  grants: Grant[];
};

type Decision = {
  allowed: boolean;
  reason: string;
  matchedGrant?: string;
};

const permit = (grant: Grant): Decision => ({
  allowed: true,
  reason: "ACL_PERMIT",
  matchedGrant: grant.granteeKind + ":" + grant.granteeId,
});

const deny = (reason: string, grant?: Grant): Decision => ({
  allowed: false,
  reason,
  matchedGrant: grant
    ? grant.granteeKind + ":" + grant.granteeId
    : undefined,
});

function authorizeDocument(req: AuthzRequest): Decision {
  const { actor, activeTenantId, document, action } = req;
  if (!actor || !actor.active) return deny("NO_ACTIVE_ACTOR");
  if (actor.tenantMemberships[activeTenantId] !== true) {
    return deny("NO_TENANT_MEMBERSHIP");
  }
  if (document.tenantId !== activeTenantId) {
    return deny("TENANT_MISMATCH");
  }
  if (action === "document:update" && document.status === "locked") {
    return deny("DOCUMENT_LOCKED");
  }

  const activeGroupIds = new Set(
    req.groups
      .filter(g => g.active && g.tenantId === activeTenantId)
      .map(g => g.id)
  );

  const effectiveGroupIds = new Set(
    req.groupMembers
      .filter(m =>
        m.active &&
        m.tenantId === activeTenantId &&
        m.memberKind === actor.kind &&
        m.memberId === actor.id &&
        activeGroupIds.has(m.groupId)
      )
      .map(m => m.groupId)
  );

  const applicableGrants = req.grants.filter(g => {
    if (!g.active || g.tenantId !== activeTenantId ||
        g.resourceId !== document.id || g.action !== action) {
      return false;
    }
    const direct =
      g.granteeKind === actor.kind && g.granteeId === actor.id;
    const viaGroup =
      g.granteeKind === "group" && effectiveGroupIds.has(g.granteeId);
    return direct || viaGroup;
  });

  // Illustrative policy: explicit deny overrides every permit.
  const denied = applicableGrants.find(g => g.effect === "DENY");
  if (denied) return deny("ACL_EXPLICIT_DENY", denied);

  const allowed = applicableGrants.find(g => g.effect === "PERMIT");
  if (allowed) return permit(allowed);

  return deny("NO_APPLICABLE_PERMIT"); // Deny by default.
}
```

**Intentional limitations of this example:** The code only evaluates direct grants for users/services and direct group memberships. It does not implement RBAC, nested groups, membership expiration dates, dynamic context flags, or a general-purpose policy engine. In a production system, validate schemas at the server boundary, protect tenant queries, clearly define service principal permissions, and manage role/ACL data sources.

API flow example (pseudocode):

```ts
async function readDocumentHandler(request) {
  const actor = await verifiedActorFromSession(request);
  if (!actor) return http(401);

  // Tenant value from route must be verified via actor's membership.
  const tenantId = request.params.tenantId;
  const doc = await db.documents.findFirst({
    where: { id: request.params.documentId, tenantId },
  });
  if (!doc) return http(404);

  // These functions must fetch trusted data scoped by tenant and resource.
  const groups = await loadGroupsForTenant(tenantId);
  const groupMembers = await loadMembershipsForActor(actor, tenantId);
  const grants = await loadGrantsForDocument(doc.id, tenantId);

  const decision = authorizeDocument({
    actor,
    activeTenantId: tenantId,
    action: "document:read",
    document: doc,
    groups,
    groupMembers,
    grants,
  });
  auditDecision({ actorId: actor.id, tenantId, docId: doc.id, decision });
  if (!decision.allowed) return http(403);

  return permittedDocumentResponse(doc);
}
```

This is pseudocode illustrating the architecture; authentication, querying, auditing, and response formatting functions must be implemented in the application. **Never call `authorizeDocument` with group/ACL lists supplied by the client.** For write operations, ensure permission and state conditions remain valid at commit time, using transactions/conditional updates or re-checks as needed to avoid **TOCTOU** (permissions changing after the check).

## 7. Nested Groups, Dynamic Groups, and Indirect Permissions

### Nested Groups

A system might allow `g-team-blue` to be a **child group** of `g-project-readers`. If policy states child group members inherit parent group permissions, a user in `g-team-blue` can inherit `g-project-readers`'s grants without direct assignment.

```text
user:lan
  -> member of g-team-blue
  -> g-team-blue is member of g-project-readers
  -> g-project-readers has document:read on doc-A1
```

When supporting nested groups, define the **inheritance direction** and use graph traversal with a `visited` set so cycles like `A → B → A` cannot loop infinitely. Bound traversal depth/node counts, exclude inactive groups, prevent unauthorized cross-tenant nesting, and test transitive memberships. If the product **does not support nested groups**, requests relying solely on indirect relationships must be denied; do not infer inheritance.

Conceptual example (pseudocode):

```text
effectiveGroups(actor, tenant):
    queue = valid direct groups of actor in tenant
    visited = {}
    while queue is not empty:
        group = queue.pop()
        if group is invalid or already in visited: continue
        visited.add(group)
        for parent in valid parent groups in same tenant:
            queue.push(parent)
    return visited
```

### Dynamic Groups

Dynamic groups have memberships computed from attributes, e.g., “active audit department employees in tenant A.” This combines groups with **ABAC**: the group is an object that can receive grants, while membership is computed from trusted attribute data. Department or employment status changes must update effective permissions per policy; never rely on an indefinite stale claim.

### System Groups or Overly Broad Groups

Groups like `all-users`, `all-authenticated-users`, or “all employees” can contain more principals than expected. When granting access to sensitive resources, check the actual membership scope, how the group is evaluated, and whether service principals can also belong to it. Wildcard/all-member rules must be designed separately, avoiding treating “logged in” as sufficient to read data.

## 8. Managing Membership Is Also an Action Requiring Authorization

Group principals simplify permission administration, yet also create an **indirect privilege escalation path**:

```mermaid
flowchart LR
    A[Attacker with permission to edit membership] --> B[Adds themselves to high-privilege group]
    B --> C[Inherits sensitive role or ACL]
    C --> D[Reads/modifies resources outside initial scope]
```

Consequently, APIs like `POST /groups/{id}/members`, `DELETE /groups/{id}/members/{userId}`, assigning roles to groups, editing parent groups, and modifying dynamic group attributes must have **dedicated policies**. For example:

- **group:member:add**: only a group administrator or authorized party in the matching tenant may add members; sensitive groups may require approval.
- **group:member:remove**: must also verify permissions to avoid removing members in another tenant.
- **group:grant:update**: only resource/tenant permission administrators may grant or revoke ACLs/role bindings.
- **group:nesting:update**: must guard attaching a child group to a privileged parent group, checking for cycles and tenant boundaries.

Do not assume a **group creator** automatically has authority to grant arbitrary permissions to the group. Membership management and grant management permissions should be separated; someone permitted to invite members to an ordinary project group might **not** be allowed to grant that group access to payroll sheets.

For sensitive groups, two-person approval, membership expiration, actor/target audit logs, periodic reviews, and alerts on unusual changes are useful. These are risk-based governance measures; core policies must still be enforced by the server.

## 9. Revocation, Caching, and Auditing

A group-level grant is effective only when **every link in the chain remains valid**: active actor, active tenant membership, valid group membership, active group, active grant, and resource within granted scope. When removing a member from a group, inherited permissions **must cease** per the system's revocation contract, even if the resource ACL itself has not changed.

Scenarios requiring design attention:

- **Stale tokens/claims:** A validly signed token still lists a group from which the user was just removed. Define lifetimes, refresh behavior, and sufficiently fresh permission lookups for sensitive operations.
- **Group membership caches:** Caching reduces load but can serve stale permissions. Use TTL/invalidation and cache only within acceptable risk limits; cache keys should include principal and tenant.
- **Permission/ACL caches:** Revoked grants or resources changing tenant/status must cause new decisions to reflect the change.
- **Mutations during writes:** If membership is revoked between PDP approval and DB commit, define required revocation latency and use appropriate locks/transactions/re-checks.
- **PIP/PDP errors:** If groups cannot be fetched or permissions cannot be evaluated, deny protected operations by default and log errors for operations.

An audit event can record:

| Attribute | Example | Purpose |
| --- | --- | --- |
| `requestId`, `timestamp` | Correlation ID and timestamp | Reconstruct the request |
| `actorId`, `actorKind`, `tenantId` | `user:lan`, `user`, `A` | Know **who** called the API in which tenant |
| `action`, `resourceType`, `resourceId` | `document:read`, `document`, `doc-A1` | Identify operation and target object |
| `effect`, `reason` | `PERMIT`, `ACL_PERMIT` | Distinguish allow from deny |
| `matchedPrincipal`, `matchedGrant` | `group:g-auditors` and matching grant | Explain **where the permission was inherited from** |
| `policyVersion`, `executionOutcome` | `v3`, `returned`/`blocked`/`failed` | Link decision to policy and execution outcome |

Beyond decision logs, log **group administration operations**: who added/removed members, granted/revoked group permissions, timestamps, and approval reasons. Store only necessary information, avoiding access tokens, passwords, or sensitive data in logs; restrict who can view and modify logs. Clients need not receive internal reason codes if doing so reveals group lists or the existence of forbidden resources.

## 10. Testing Group Principals Systematically

Create an illustrative fixture: independent tenants A and B; `doc-A1` in A, `active`; `g-readers` is an active group in A with `PERMIT document:read` on `doc-A1`. Lan is an active member of A and `g-readers`. The scenarios below assume a **deny-overrides policy** with no other permitting rules unless noted.

| Case | Changed Fact | Action | Expected |
| --- | --- | --- | --- |
| 1 | Lan holds valid membership in `g-readers` | `read doc-A1` | `PERMIT` |
| 2 | Minh belongs to A but not `g-readers`, no direct grant | `read doc-A1` | `DENY` |
| 3 | Lan belongs to a group with only `read` | `update doc-A1` | `DENY` |
| 4 | Revoke Lan's `g-readers` membership | `read doc-A1` | `DENY` after revocation takes effect |
| 5 | Disable `g-readers`, old grant still exists | `read doc-A1` | `DENY` |
| 6 | Lan has direct `DENY read`, group `PERMIT read` | `read doc-A1` | `DENY` per deny-overrides |
| 7 | Lan has direct `PERMIT read`, group has `DENY read` | `read doc-A1` | `DENY` per deny-overrides |
| 8 | Request selects tenant A but passes B's document ID | `read doc-B1` | `DENY`/API may return `404` |
| 9 | Same-named group in tenant B; Lan is only a member in A | `read doc-B1` | `DENY` if no valid grant in B |
| 10 | `doc-A1` is locked, group has `PERMIT update` | `update doc-A1` | `DENY` due to locked status |
| 11 | Child group inherits parent group, but current engine **supports only direct membership** | `read` via indirect membership | `DENY` until policy/evaluation explicitly supports it |
| 12 | Client-forged `groups=["g-readers"]` claim, no DB membership | `read doc-A1` | `DENY` |
| 13 | User without `group:member:add` calls API to add self to `g-readers` | `add member` | `DENY`, membership unchanged |
| 14 | Policy service fails to fetch memberships | `read doc-A1` | No data returned (`DENY`/fail closed) |

Test across multiple layers:

1. **Unit tests:** test individual relationships and grant combining algorithms, especially when `PERMIT` and `DENY` both match, and direct vs. group permissions.
2. **Integration tests:** call APIs with two principals sharing the same role but differing in group membership, inspecting actual DB/queries and HTTP responses; tamper with `resourceId`, `tenantId`, and `groupId` in routes/bodies.
3. **Administrative tests:** ordinary group manager attempts to assign the group an admin role, add themselves to a privileged group, add users from another tenant, or attach a child group to a forbidden parent group.
4. **Revocation and timing:** change memberships/group statuses/grants; test cache effects, stale tokens, and permissions changing between check and commit.
5. **Invariants (property-based):** a user with membership only in A never inherits group grants belonging to B; an inactive group never yields `PERMIT`; missing a grant for the action must yield `DENY`.

UI tests checking only button visibility are insufficient: clients can call endpoints directly. Also test list queries, search, downloads, exports, and background workers. Tests should start from **business rules** and verify post-request data state rather than merely mirroring the structure of `authorizeDocument`.

## 11. Practice Exercise

In tenant `North`:

- Group `north-auditors` receives `PERMIT document:read` on `financial-01`.
- Group `north-editors` receives `PERMIT document:update` on `financial-01`.
- An is an active member of `North` and both groups.
- Bình is a member of `North` but belongs to no groups.
- `financial-01` has status `active`.

Determine the decision and explain the reason in each case:

1. An reads `financial-01`.
2. Bình updates `financial-01`.
3. An updates `financial-01` after `north-editors` membership is revoked and An has no direct grant.
4. An reads `financial-01` when an additional direct `DENY document:read` exists for An.
5. An tries to read a document belonging to tenant `South` in a request specifying tenant `North`.
6. Bình calls the API to add himself to `north-auditors` without holding membership management permission.

**Reference Answers:**

| Question | Outcome | Explanation |
| --- | --- | --- |
| 1 | `PERMIT` | Valid membership, group ACL allows `read`, no deny rules |
| 2 | `DENY` | Bình has neither a direct nor a group `update` grant |
| 3 | `DENY` | Permissions from `north-editors` are lost when membership is revoked |
| 4 | `DENY` | Direct `DENY` overrides group `PERMIT` under the chosen policy |
| 5 | `DENY` | Record belongs to another tenant; knowing the ID does not grant access |
| 6 | `DENY` | Adding members is a separate administrative operation; must be blocked before mutating membership |

## 12. Key Takeaways

**A group principal is a collective identity that can receive permissions**, making ACL and RBAC administration more effective. For every request, the **real actor** must still be authenticated and audited; the server must verify **membership and tenant**, compute the **effective principal set**, evaluate the right **action/resource/context**, and enforce the outcome per policy (typically **default deny**). The security of group-based authorization depends simultaneously on resource usage permissions, **membership and grant administration**, nested group handling, revocation timing, and object-level/cross-tenant access tests.
