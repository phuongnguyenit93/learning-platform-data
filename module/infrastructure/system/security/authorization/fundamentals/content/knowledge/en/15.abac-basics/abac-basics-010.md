# ABAC vs. RBAC: choosing role-based or attribute-based authorization

Suppose An and Bình both hold the `editor` role in a document management system. Under basic RBAC rules, both hold the `document:update` permission. However, An is assigned to project A and Bình to project B; project A documents allow edits only by project A members, while unlocked, and within the active tenant. Checking only the `editor` role could let Bình mistakenly edit project A's document. **Attribute-Based Access Control (ABAC)** lets us express those specific conditions using **attributes of the subject, action, resource, and context**.

Both **Role-Based Access Control (RBAC)** and **ABAC** answer **who may perform which action on which resource**. The primary difference lies in **the basis for the decision**: RBAC relies on roles and permissions attached to roles, whereas ABAC evaluates policies over combinations of attributes. In practice, many products combine both: **roles define baseline permissions, while attributes constrain how those permissions apply to a specific request**.

The **ABAC vs. RBAC** lesson sits in the **ABAC Basics** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. We use the **subject – action – resource – context** model, distinguish authentication from authorization, examine object- and tenant-level RBAC/ABAC, server-side enforcement, policy governance, auditing, and access-control vulnerability testing.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain RBAC and ABAC using the same example, distinguishing **role**, **permission**, and **attribute**.
2. Compare flexibility, manageability, data dependencies, explainability, and operational risks of both models.
3. Identify when pure RBAC suffices, when ABAC is needed, and why **hybrid RBAC + ABAC** is often preferred.
4. Author policies over subject, action, resource, and context attributes with **tenant and object constraints**.
5. Design server-side enforcement, trusted attribute sources, **fail closed** error handling, audits, and privilege-escalation test matrices.

## 2. What is RBAC?

**RBAC** (*Role-Based Access Control*) grants access based on roles. Administrators attach permissions to roles, then assign roles to users within an appropriate scope:

```text
User An   --assigned--> Role editor --contains--> document:read
                                     \----------> document:update

User Bình --assigned--> Role viewer --contains--> document:read
```

In a multi-tenant application, you must specify **where** a role takes effect: An may be an `editor` in `T1` yet only a `viewer` in `T2`. An `editor` role in `T1` does not confer `document:update` on `T2` data.

A simple baseline RBAC check:

```text
hasPermission(subject, "document:update", tenantOf(resource))
= there exists an active role assignment in that tenant
  whose role includes permission "document:update".
```

**Strengths:** fits stable job functions such as `viewer`, `editor`, and `finance_approver`; easy bulk provisioning, relatively easy to explain and audit. **Limitations:** role-derived permissions alone cannot distinguish record ownership, document state, department, sensitivity, or MFA recency.

### 2.1. A role holding a permission does not prove object-level access

Suppose `editor` is granted `document:update`. If a request targets `DOC-42` belonging to another tenant or a locked document, allowing it merely upon seeing `editor` introduces **IDOR/BOLA** and cross-tenant exposure risks. An RBAC-based system **can** add object checks in application code, at which point the actual decision has moved beyond pure role-permission matching.

### 2.2. When is simple RBAC appropriate?

RBAC often works well as a **baseline authorization layer** for operations with clean boundaries, such as who may open an internal admin page or operate in an app without per-record access control. Even with RBAC, the system must still enforce authentication, assignment validity, tenant boundaries, and deny-by-default.

## 3. What is ABAC?

**ABAC** (*Attribute-Based Access Control*) evaluates policies using attributes across multiple components of **a specific request**:

| Attribute group | Examples | Role in the decision |
| --- | --- | --- |
| **Subject** | `id`, `tenantMembership`, `department`, `projectIds`, `clearance`, account status | Who is the caller and what work relationships do they have? |
| **Action** | `document:read`, `document:update`, `invoice:approve`, operation risk level | What operation is being requested? |
| **Resource** | `tenantId`, `ownerId`, `projectId`, `classification`, `status`, `locked` | Which object is targeted and what are its properties? |
| **Environment/context** | Server clock, MFA evidence, session state, trusted access source | Do current conditions satisfy policy? |

Sample ABAC policy for edits:

```text
ALLOW document:update IF
    subject.authenticated = true
    AND subject.active = true
    AND subject.memberOf(resource.tenantId) = true
    AND resource.projectId IN subject.editableProjectIds
    AND resource.status = "draft"
    AND resource.locked = false

OTHERWISE DENY
```

In this example, the same user may **edit project A documents** yet **not project B documents** without any role change. When a document transitions to `published`, the decision also flips without creating a new role.

**ABAC does not mean blindly checking client-sent attributes.** `subject.editableProjectIds` must be verified from a membership source; `resource.tenantId`, `projectId`, and `status` must come from the server repository; current time and MFA must come from trusted sources. If required attributes are missing or fail schema checks, never default to `true`.

### 3.1. Comparing both models on the same request

```mermaid
flowchart TD
    A[An requests to edit DOC-42] --> B{RBAC: has editor role and update permission?}
    B -->|No| X[DENY]
    B -->|Yes| C{ABAC: valid tenant, project, state, and context?}
    C -->|No| X
    C -->|Yes| D[ALLOW]
```

This is a **hybrid RBAC + ABAC** model. With standalone RBAC, passing the permission check may not satisfy all safety conditions required for `ALLOW`. With standalone ABAC, policies can decide directly from work attributes without role-permission tables, though data provenance and allow semantics must still be tightly controlled.

## 4. Comparison table: RBAC vs. ABAC

| Criterion | RBAC | ABAC |
| --- | --- | --- |
| **Primary basis** | Role assignments and role-bound permissions | Conditional policies over subject, action, resource, and context |
| **Functional access control** | Very convenient: `viewer`, `editor`, `approver` | Expressible via functional attributes, though heavier if only a few roles suffice |
| **Per-record constraints** | Requires ACLs or extra checks outside baseline roles | Expressed directly via `ownerId`, `projectId`, `classification`, tenant |
| **State- and time-based limits** | Not a natural strength of plain role-permission assignments | Expressed via policy over `status`, `locked`, MFA, time |
| **Adding contextual exceptions** | Tends to cause role proliferation or scattered code checks | Flexible without minting a new role per combination |
| **Initial governance** | Easy to grasp for organizations with clear job groups | Requires attribute catalog, data ownership, policies, and testing |
| **Decision explainability** | Typically straightforward trace: `user → role → permission` | Must show which conditions passed/failed and attribute sources/versions |
| **Runtime data dependencies** | Depends on roles/memberships and grant validity | Also depends on subject/resource/environment attributes and freshness |
| **Operational risks** | Over-broad roles, role explosion, privilege creep | Attribute poisoning, missing/stale data, complex or conflicting policies |
| **Multi-tenant scaling** | Tenant-scoped roles; per-tenant variations can grow unwieldy | Cleanly expresses per-tenant/resource policy rules when well-designed |

**Neither model is automatically safer in all cases.** Properly implemented RBAC with resource boundaries can be secure; poorly implemented ABAC using client-asserted attributes can be far riskier. Safety depends on **policy correctness, data sources, and server-side enforcement**.

## 5. Running example: two editors, two projects

Suppose tenant `T1` has projects `A` and `B`. An and Bình both hold the `editor` role in `T1`. An oversees project `A`; Bình oversees project `B`.

| Document | Tenant | Project | Owner | Status |
| --- | --- | --- | --- | --- |
| `DOC-A1` | `T1` | `A` | An | `draft` |
| `DOC-A2` | `T1` | `A` | Bình | `draft` |
| `DOC-B1` | `T1` | `B` | Bình | `draft` |
| `DOC-A3` | `T1` | `A` | An | `published` |
| `DOC-C1` | `T2` | `A` | An | `draft` |

Illustrative business policy: the `editor` role grants `document:update` within its assigned tenant; however, editing is permitted only when the user is a **project member with edit rights**, the document is `draft`, unlocked, and within the tenant. Ownership is not mandatory in this policy, allowing project teammates to collaborate.

| Request | Role `editor` in `T1` only | Full RBAC + ABAC | Reason |
| --- | --- | --- | --- |
| An edits `DOC-A1` | Baseline permission present | **ALLOW** | Right tenant, project A permission, draft |
| An edits `DOC-A2` | Baseline permission present | **ALLOW** | Different owner, yet assigned to project A |
| An edits `DOC-B1` | Baseline permission present | **DENY** | Lacks edit permission on project B |
| An edits `DOC-A3` | Baseline permission present | **DENY** | Already `published` |
| An edits `DOC-C1` | No permission in `T2` | **DENY** | `T1` role does not apply in `T2` |
| Bình edits `DOC-B1` | Baseline permission present | **ALLOW** | Right project B, draft |

Here, **owner** and **project membership** are distinct relationships. Not every document owned by someone else is off-limits: ABAC policy defines who may collaborate. Conversely, matching `ownerId` alone never justifies crossing tenants or bypassing `published` state.

### 5.1. When ABAC matters even more than roles

Suppose the system adds a `classification` field (`standard`/`restricted`) and requires verified security clearance to export `restricted` documents. Creating dedicated roles like `editor_A_restricted_night_shift` for every combination causes role explosion. Instead, keep functional roles and express attribute constraints in policy, for example:

```text
ALLOW document:export WHEN
    subject has document:export permission in resource.tenantId
    AND subject may read resource
    AND subject.clearance >= resource.requiredClearance
    AND subject.mfaVerifiedRecently = true
    AND resource.exportAllowed = true
```

`clearance`, `requiredClearance`, and MFA evidence must have **explicit comparison rules, authoritative sources, and validity windows**. Never assume `restricted` always reduces to a simple string comparison or a single recent MFA check.

## 6. Combining RBAC and ABAC without widening access

A common pattern uses conjunction (AND) of conditions:

```text
ALLOW = HasRolePermission
        AND SameTenant
        AND ObjectRelationshipSatisfied
        AND ResourceStateAllowed
        AND EnvironmentRequirementsSatisfied

Any required condition unmet or unverifiable -> DENY / block
```

**Warning about the OR operator:** `hasRolePermission(...) OR abacCondition(...)` can let one branch bypass tenant boundaries or the other branch's restrictions. OR is safe only when each allow branch is **intentionally defined** and independently satisfies all mandatory security invariants—never use OR merely to raise allow rates.

Faulty example:

```ts
// UNSAFE: editor role alone bypasses tenant and object policy.
return subject.roles.includes("editor") ||
  (subject.tenantId === document.tenantId && subject.id === document.ownerId);
```

Better example for project-based editing:

```text
sameTenant AND hasRolePermission("document:update")
AND canEditProject(resource.projectId)
AND resource.status = draft AND NOT resource.locked
```

**Explicit `DENY` rules and policy combining algorithms** need dedicated design when multiple policies exist (deny-overrides, first-applicable, conjunctions, etc.). Role or attribute permissions must never automatically override mandatory prohibitions like tenant isolation.

## 7. TypeScript example: same request, two evaluations

The following places an **RBAC baseline** alongside **hybrid RBAC + ABAC**. This minimal model uses `viewer` and `editor` with tenant-scoped permissions; production systems may involve more roles, ACLs, deny rules, and attribute sources.

```ts
type Action = "document:read" | "document:update";
type Role = "viewer" | "editor";

type Membership = Readonly<{
  tenantId: string;
  active: boolean;
  role: Role;
  editableProjectIds: readonly string[];
}>;

type Subject = Readonly<{
  id: string;
  active: boolean;
  memberships: readonly Membership[];
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  projectId: string;
  ownerId: string;
  visibility: "tenant" | "private";
  status: "draft" | "published" | "archived";
  locked: boolean;
}>;

type Decision =
  | { effect: "ALLOW" }
  | { effect: "DENY"; reason: string };

const rolePermissions: Readonly<Record<Role, readonly Action[]>> = {
  viewer: ["document:read"],
  editor: ["document:read", "document:update"],
};

function getMembership(subject: Subject, tenantId: string): Membership | null {
  return subject.memberships.find(m => m.active && m.tenantId === tenantId) ?? null;
}

// Evaluates baseline role-permission only. NEVER use this as the final check
// for document read/update APIs when project/object/tenant policies apply.
function hasRbacPermission(
  subject: Subject,
  action: Action,
  resource: Document,
): boolean {
  if (!subject.active) return false;
  const membership = getMembership(subject, resource.tenantId);
  return membership !== null &&
    (rolePermissions[membership.role]?.includes(action) ?? false);
}

function authorizeWithRbacAndAbac(
  subject: Subject | null,
  action: Action,
  resource: Document,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });

  if (!subject || !subject.active) return deny("INVALID_SUBJECT");
  const membership = getMembership(subject, resource.tenantId);
  if (!membership) return deny("NO_ACTIVE_TENANT_MEMBERSHIP");
  if (!hasRbacPermission(subject, action, resource)) {
    return deny("ACTION_NOT_GRANTED_IN_TENANT");
  }
  if (resource.status === "archived") return deny("DOCUMENT_ARCHIVED");

  // Illustrative read policy: tenant-visible docs are readable with read permission;
  // private docs are viewable only by the owner with read permission.
  if (action === "document:read") {
    if (resource.visibility !== "tenant" && resource.ownerId !== subject.id) {
      return deny("PRIVATE_OBJECT_ACCESS_DENIED");
    }
    return { effect: "ALLOW" };
  }

  // Edit permission uses project attribute rather than editor role alone.
  if (action === "document:update") {
    if (!membership.editableProjectIds.includes(resource.projectId)) {
      return deny("PROJECT_ACCESS_DENIED");
    }
    if (resource.status !== "draft" || resource.locked) {
      return deny("DOCUMENT_NOT_EDITABLE");
    }
    return { effect: "ALLOW" };
  }

  return deny("UNKNOWN_ACTION");
}
```

**Explanation:** `hasRbacPermission()` proves only that the user holds baseline `document:update` **in the document's tenant**. `authorizeWithRbacAndAbac()` further checks project and state for edits. An `editor` outside project B will be denied edits to `DOC-B1` even though the RBAC baseline returns `true`.

### 7.1. Testing scenarios

```ts
const an: Subject = {
  id: "an", active: true,
  memberships: [{
    tenantId: "T1", active: true, role: "editor",
    editableProjectIds: ["A"],
  }],
};

const doc: Document = {
  id: "DOC-A1", tenantId: "T1", projectId: "A", ownerId: "an",
  visibility: "tenant", status: "draft", locked: false,
};

hasRbacPermission(an, "document:update", doc);
// true: editor role in T1 includes document:update permission.

authorizeWithRbacAndAbac(an, "document:update", doc);
// { effect: "ALLOW" }

authorizeWithRbacAndAbac(an, "document:update", { ...doc, projectId: "B" });
// { effect: "DENY", reason: "PROJECT_ACCESS_DENIED" }

authorizeWithRbacAndAbac(an, "document:update", { ...doc, status: "published" });
// { effect: "DENY", reason: "DOCUMENT_NOT_EDITABLE" }

authorizeWithRbacAndAbac(an, "document:update", { ...doc, tenantId: "T2" });
// { effect: "DENY", reason: "NO_ACTIVE_TENANT_MEMBERSHIP" }
```

**Security assumptions:** `Subject` and `Document` must be constructed from **server-verified** sources, never from caller-modifiable input. In production, if a user can hold **multiple roles** in the same tenant, define how valid roles combine rather than arbitrarily picking the first one. This model only illustrates the RBAC/ABAC comparison and does not imply every app should let all project editors edit any document; add owner/ACL/classification constraints when required.

### 7.2. Why validate attributes at runtime?

TypeScript types assist only during development. Data from JSON, databases, caches, or message queues can violate schemas at runtime. If `editableProjectIds` is missing, never treat it as “all projects”; if `resource.tenantId` is empty, never skip the tenant check.

```ts
// UNSAFE: if resource.tenantId is missing, skips tenant check.
if (!resource.tenantId || membership.tenantId === resource.tenantId) {
  return { effect: "ALLOW" };
}

// Safer: do not grant access when required attribute is invalid.
if (typeof resource.tenantId !== "string" || !resource.tenantId) {
  return { effect: "DENY", reason: "INVALID_RESOURCE_TENANT" };
}
```

For policy engines supporting `INDETERMINATE`, failing to read data or validate schemas may return **INDETERMINATE**, yet **the PEP must block** rather than converting it to `PERMIT`.

## 8. PEP, PDP, PAP, and PIP in RBAC and ABAC

In both models, the server needs a **Policy Enforcement Point (PEP)** to intercept and enforce decisions. The **Policy Decision Point (PDP)** evaluates policies; the **Policy Administration Point (PAP)** manages policies/versions; the **Policy Information Point (PIP)** provides trustworthy attributes.

| Component | In RBAC | In ABAC / hybrid |
| --- | --- | --- |
| **PEP** | Blocks API calls lacking required permission | Blocks API calls unless all mandatory RBAC+ABAC conditions pass |
| **PDP** | Resolves role assignments and permissions | Evaluates rules over subject/action/resource/environment |
| **PAP** | Manages role–permission mappings and role-assignment rules | Manages condition expressions, scopes, versions, and combining algorithms |
| **PIP** | Supplies active roles/memberships | Also supplies owner, project, classification, state, MFA, and time |

```mermaid
flowchart TD
    A[API request] --> B[Authentication: verify principal]
    B --> C[PEP: identify action and resource]
    C --> D[PIP: membership, resource attributes, context]
    D --> E[PDP: RBAC + ABAC policy]
    F[PAP: published policies and versions] --> E
    E --> G{Valid PERMIT?}
    G -->|No or error| H[PEP blocks, audits]
    G -->|Yes| I[PEP executes within scope and obligations]
```

A PIP or PDP failure can leave ABAC unable to evaluate; **never grant access simply because `ownerId` or `projectId` failed to load**. The same holds for RBAC: if active roles/memberships cannot be queried, never assume `viewer` or `admin`.

### 8.1. API server must check on the backend, not merely hide UI buttons

```ts
// Pseudocode: middleware, repository, and audit defined by application.
app.patch("/tenants/:tenantId/documents/:id", requireAuthentication,
  async (req, res) => {
    const principal = await identity.loadVerifiedSubject(req.auth.userId);
    const resource = await documents.findWithinTenant(
      req.params.tenantId, req.params.id,
    );
    if (!resource) return res.sendStatus(404);

    const decision = authorizeWithRbacAndAbac(
      principal, "document:update", resource,
    );
    await auditDecision(req.auth.userId, resource.id, decision);
    if (decision.effect !== "ALLOW") return res.sendStatus(403);

    // Edit allowed fields only; verify state at commit time.
    return documents.updateDraftConditionally(resource, req.body, res);
  });
```

This is **integration pseudocode**, not a standalone service. Even on a `PATCH` endpoint, users must not be allowed to modify `tenantId`, `projectId`, `ownerId`, or approval state when those require separate workflows. `updateDraftConditionally()` needs a field allowlist and concurrency checks to prevent **mass assignment** and **time-of-check to time-of-use (TOCTOU)**. List/search/bulk APIs, file downloads, GraphQL, and background workers all require equivalent enforcement boundaries.

## 9. Strengths, limitations, and risks of ABAC

### 9.1. Why does ABAC prevent role explosion?

If an organization has 12 departments, 5 data sensitivity levels, and 3 environments, creating a dedicated role for every combination produces confusing role sprawl. Instead of `editor_sales_restricted`, `editor_hr_standard`, and `editor_finance_internal`, you can keep the `editor` role and write policies over `subject.department`, `resource.department`, `subject.clearance`, and `resource.classification`.

**Yet do not overuse ABAC:** every added condition increases attribute collection/maintenance overhead and potential bug surface. For small apps with a few fixed capabilities, simple RBAC plus a few object-level checks may be easier to operate.

### 9.2. Attribute poisoning: when attribute sources are untrusted

A classic vulnerability is using `req.body.department`, `X-Tenant-Id`, or `role` from client headers as grounds to **allow** access. Attackers can forge those attributes to satisfy the policy.

| Attribute | Source to trust | Do not trust as permission evidence |
| --- | --- | --- |
| `subject.id` | Authentication-verified principal | Self-declared `userId` in body |
| `membership`, `role`, `projectIds` | IAM/directory, controlled membership/grant tables | Client headers `X-Role`, `X-Project-Ids` |
| `resource.tenantId`, `ownerId`, `classification` | Server database/repository | `tenantId`, `ownerId` inside edit payload |
| Time, MFA | Server clock, verified session/IdP evidence | `mfaFresh=true` from client |
| Active policy | Governed, versioned PAP/policy registry | Configuration sent along with user request |

Systems must distinguish **client-requested parameters** (e.g., target project ID) from **server-verified facts** (whether the user actually belongs to that project).

### 9.3. Stale data and evaluation cost

ABAC can require more attributes than pure RBAC, demanding attention to performance and freshness: revoked project memberships, changed classifications, locked documents, expired MFA. When caching a `PERMIT`, keys/TTLs/invalidation must account for subject, action, resource, tenant, policy version, and relevant attributes. A `PERMIT` computed on an old version must not automatically stay valid after security-relevant changes.

For writes, an evaluation valid at `t1` may no longer hold at DB update time `t2`. Transactions, optimistic concurrency, conditional updates, or commit-time re-checks prevent race conditions. Never optimize by skipping checks in batch or background jobs.

### 9.4. Conflicting rules and explainability

ABAC often involves multiple rules: project-team policies, policies forbidding export of `restricted` data, tenant policies, MFA policies. Define a clear **combining algorithm**; never let a project-rule `PERMIT` override a mandatory data-protection `DENY`.

Audits should record reasons like `PROJECT_ACCESS_DENIED`, `TENANT_MISMATCH`, `MFA_REQUIRED`, `RESOURCE_LOCKED`, and policy version rather than merely `denied=true`. However, avoid returning full internal reasons to clients if doing so leaks private resource existence or policy structure.

## 10. Choosing RBAC, ABAC, or hybrid?

| Context | Usually suitable design | Reason |
| --- | --- | --- |
| System with few job roles and fixed actions | **Baseline RBAC** with necessary object checks | Easy role assignment, minimal dynamic policy |
| Multiple projects where users share a role but differ in data scope | **Hybrid RBAC + ABAC/ACL** | Roles grant action capability; attributes scope projects/objects |
| Sensitive classifications, MFA, time windows, workflow states | **Hybrid or strong ABAC** | Decisions depend on context, not role alone |
| Rules driven entirely by attribute relationships | **ABAC** | Avoids minting roles for every resource/context combination |
| Multi-tenant with per-customer roles | **Tenant-scoped RBAC + tenant/resource checks** | Prevents roles in one tenant from leaking to another |
| Per-user document sharing ACLs | **RBAC/ABAC + ACL or suitable ReBAC** | Specific sharing links need not become new roles |

**ReBAC** (*Relationship-Based Access Control*) models permissions via relationships between subjects and resources (e.g., member–project–document). It can complement both RBAC and ABAC. You do not need to force every object-relationship problem into roles; what matters is a model with crisp semantics that can be checked consistently on the server.

### 10.1. Migration path from simple RBAC to hybrid

1. **Inventory existing actions and granted roles:** `document:read`, `document:update`, `document:export`, `role:assign`, ...; identify overly broad roles.
2. **Identify conditions beyond roles:** tenant, owner, project membership, classification, state, MFA, expiration.
3. **Select authoritative data sources:** which PIPs/repositories serve attributes, who may modify them, and required freshness.
4. **Author policies and deny-by-default:** role permissions act as baseline conditions; object/tenant constraints act as mandatory security barriers.
5. **Compare old vs. new decisions:** in test or controlled shadow evaluation; review every `ALLOW → DENY` flip and especially `DENY → ALLOW`.
6. **Release with versioning and update PEP/PDP:** govern policy rollout, caching, and live permission transitions.
7. **Test, audit, and review periodically:** positive/negative cases, attribute failures, cross-tenant attempts, revocations, TOCTOU, bulk, and background jobs.

**Avoid “upgrading” merely by slapping `if (resource.projectId)` in front of old role checks.** Faulty conditions or missing data can worsen vulnerabilities. Every branch needs clear semantics, runtime validation, and defined behavior when data is insufficient.

## 11. Test matrix: RBAC vs. ABAC

| Test case | Role/permission | Attributes/context | Hybrid outcome |
| --- | --- | --- | --- |
| Project A editor edits A draft | Has `document:update` | Right tenant, project member, draft | **ALLOW** |
| Project A editor edits B draft | Has `document:update` | Lacks project B permission | **DENY** |
| Project A editor edits published doc | Has `document:update` | `status=published` | **DENY** |
| Tenant viewer edits own document | Lacks `document:update` | Owner matches user | **DENY** |
| T1 editor edits T2 document | Role scoped to T1 only | `resource.tenantId=T2` | **DENY** |
| Inactive editor | Role previously assigned | `subject.active=false` | **DENY** |
| User removed from project | Editor role still present | Project membership gone | **DENY** |
| User lacks editor role but is in project A | Lacks update permission | Right project | **DENY** under defined hybrid |
| Another user's private document | Has read permission | Different owner, private visibility | **DENY** |
| Editor edits locked project A doc | Has update permission | `locked=true` | **DENY** |
| PIP fails to load `projectIds` | Has update permission | Project access unknown | **Do not execute** (fail closed) |
| Missing `resource.tenantId` | Has editor role | Required attribute fails schema | **Do not execute** |
| Spoofed editor role header | Real viewer | Client header asserts `editor` | **DENY** |
| Spoofed `ownerId` in body | Has role, lacks object permission | Client alters `ownerId` | **DENY** |
| Role/attribute updated | Token/cache holds stale data | Permission revoked | Never honor stale permit against policy |
| Export restricted document | Has export permission | Classification policy forbids | **DENY** |
| Stale MFA | Has export permission | MFA evidence fails threshold | **DENY** |
| New ungranted action | Old role lacks action | Valid resource | **DENY** by default |
| API bypasses PEP | Both role and attribute policies valid | Endpoint calls repository directly | Integration test must catch bypass |
| Bulk operation mixes tenants | Has role in T1 | List contains T2 document | Never return/mutate unauthorized data |
| TOCTOU | Permit issued while draft unlocked | DB locks doc before commit | Conditional update/transaction blocks write |

**Unit tests** check role-permission mappings, attribute rules, and policy combining. **Integration tests** must test real endpoints, authentication, PIP/database, caches, GraphQL, background workers, and read/write side effects. Do not merely assert the API returns `403`; prove unauthorized data **is neither returned nor modified**.

### Scenario exercise

Lan and Bình are both `editor` in tenant `T1`. Lan has edit rights in project `A`; Bình has edit rights in project `B`. `DOC-1` belongs to `A` and is `draft`; `DOC-2` belongs to `B` and is also `draft`; `DOC-3` belongs to `A` yet is `published`. Lan also holds the `viewer` role in `T2`.

**Question:** If only the `editor` role in `T1` is checked, where could Lan receive excessive access? With hybrid RBAC + ABAC, may Lan edit `DOC-1`, `DOC-2`, `DOC-3`, and documents in `T2`? If the PIP fails to load Lan's project list, how must the system respond?

**Answer:** Checking the role alone risks letting Lan edit both `DOC-2` and `DOC-3`, even though she lacks project B access and `DOC-3` is published. With hybrid: `DOC-1` is **ALLOW** if other conditions hold; `DOC-2` is **DENY** due to lacking project B access; `DOC-3` is **DENY** due to state; documents in `T2` are **DENY** for updates since Lan's role there is only `viewer`. If the PIP fails, the server **must not assume Lan has access to all projects**; the PDP may return `INDETERMINATE` and the PEP must block.

## 12. Key takeaways

- **RBAC** relies on roles and role-bound permissions; **ABAC** evaluates policies over **subject, action, resource, and environment/context** attributes.
- **RBAC fits baseline job-function permissions**; **ABAC fits constraints by tenant, project, owner, classification, state, and MFA**. Both models are commonly combined.
- **Holding a role permission is necessary but not always sufficient**: all object-level, tenant, and mandatory deny boundaries must still be enforced on the server.
- **ABAC is not inherently safer than RBAC** if attributes are missing, stale, or client-spoofed. Attribute sources, policy versions, caches, and error handling govern trustworthiness.
- **Hybrid designs should express mandatory conditions explicitly**, avoiding OR clauses that let roles bypass object or tenant policies; without a valid decision, **deny by default / fail closed**.
- **Govern and test both policies and actual API behavior** to catch privilege escalation, IDOR/BOLA, cross-tenant access, mass assignment, TOCTOU, and unguarded bulk operations.
