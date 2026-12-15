# Privilege Escalation Path: Modeling Privilege Escalation Paths

## Lesson Objectives

After this lesson, you will be able to:

1. Explain a **privilege escalation path** and distinguish vertical escalation, horizontal escalation, and cross-tenant boundary violations.
2. Represent escalation paths as verifiable chains of **permission state – action – condition**, using the **subject, action, resource, context** model.
3. Identify weak links in RBAC, ABAC, object-level ACLs, service delegation, and server-side enforcement mechanisms.
4. Build path diagrams and evaluate preconditions, trust boundaries, impact, and candidate choke points.
5. Translate threat modeling hypotheses into defensive requirements, negative tests, audit evidence, and accountable remediation plans.

## 1. What is a privilege escalation path?

In the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, **authentication** confirms who is sending a request, whereas **authorization** decides whether the subject may perform a specific action on a specific resource in the current context. A validly signed-in account can still submit an **unauthorized** request.

**Privilege escalation** is a condition where a subject gains access or operational capabilities beyond what was legitimately granted. A **privilege escalation path** is the **chain of steps and conditions** that makes it possible. A path may be a single step or span multiple links—for example: permission to edit group membership → self-assigning a higher role → using the new role to export sensitive data.

Distinguish three key forms:

| Form | Explanation | Example in a SaaS system |
|---|---|---|
| **Vertical escalation** | Moving from a lower role to higher-privilege actions | A member self-assigns the Tenant Admin role and then modifies policies |
| **Horizontal escalation** | Accessing peer-level resources or identities outside one's grants | Member A reads private documents belonging to member B |
| **Cross-tenant escalation** | Using permissions in tenant A to influence tenant B's resources | Tenant A admin grants permissions in tenant B |

A horizontal or cross-tenant path can serve as an **intermediate step** leading to vertical escalation. Therefore, do not look only for endpoints named `admin` or roles named `superuser`. Inspect every way a subject can **expand their capabilities**, including changing owners, adding members, creating API keys, delegating jobs, or modifying ABAC attributes.

**Important distinction:** an **approved** elevation workflow (e.g., an administrator granting a role to someone following proper process) is not a vulnerability. A path becomes a risk when a subject can obtain that capability **in violation of policy or without proper approval authority**. A diagram remains a hypothesis until the conditions at every step are verified.

### Why a single passing permission check is still insufficient

An API might accurately check `project.member.update` for editing members, yet if the payload allows setting `role=tenant_admin`, the caller turns **ordinary member-management permission** into **tenant-wide privilege granting**. The flaw lies in the **semantics of the action and target object**, not necessarily in a complete absence of middleware.

Similarly, an administrative operation invoked indirectly by a highly privileged service becomes dangerous if the service fails to verify **who requested it, for what purpose, and on which tenant/resource**. That mechanism is commonly described as a **confused deputy**.

## 2. Concepts and boundaries to map

Every escalation path assessment should identify:

- **Starting point:** the constrained principal, roles/grants, tenant, resources, tokens/sessions, and actual capabilities. This may be a human user, service account, or application client.
- **Attacker goal:** an unapproved capability, such as `invoice.export` for another tenant, `role.assign.admin`, or policy modification.
- **Permission transition step:** an API, job, data mutation, or delegation flow that changes permission state or subsequent actions.
- **Required conditions:** membership, roles, ABAC attributes, ACLs, ownership, session state, expiration, approvals, and runtime context.
- **Trust boundaries:** crossing from client to server, service to service, tenant A to B, policy store to cache, or user request to privileged worker.
- **Choke points:** PEP permission checks, role-grant controls, tenant/object constraints, separation of duties, and re-verification before sensitive actions.

Typical components in an authorization flow:

| Component | Role | Threat modeling questions |
|---|---|---|
| Identity/session | Verifies identity and session state | Can tokens be misused across identities, tenants, sessions, or carry stale privileges? |
| API / PEP | Enforces ALLOW/DENY decisions | Which paths skip checks, check too broadly, or execute before checking? |
| PDP/policy engine | Computes decisions from rules | Does policy default to deny, match exact action, resource, scope, and attributes? |
| Role/grant/ACL store | Stores granted permissions and resource relationships | Who may edit permissions? Can someone edit their own permissions? |
| Resource database | Source of tenant, owner, and resource state | Can the client spoof tenant ID or ownership? |
| Job/worker/service account | Executes delegated tasks | Does it preserve original identity, scope, purpose, and check at execution time? |
| Cache/token claims | Optimizes access to permission data | Can revoked permissions still be used past the effective cutoff? |
| Audit/monitoring | Preserves evidence and detects anomalies | Can it correlate who acted, how, what permissions changed, and the outcome? |

```mermaid
flowchart LR
  U["Client: limited-privilege user"] -->|request| API["API / PEP"]
  API -->|subject, action, resource, context| PDP["PDP / policy"]
  PDP -->|facts| IAM["Role / ACL / membership"]
  PDP -->|resource context| DB["Database: owner, tenant"]
  PDP -->|decision| API
  API -->|authorized operation| DB
  API -->|enqueue with scope| Q["Queue"]
  Q --> JOB["Privileged worker / PEP"]
  JOB -->|recheck at execution| PDP
  JOB --> DB
  API --> AUDIT["Audit trail"]
  JOB --> AUDIT
```

The arrows above denote trust flows that must be verified. The `client → API` path must not let the client dictate roles or resource tenants. The `API → worker` path must prevent **borrowing the worker's privileges** to act beyond the initiator's permissions.

## 3. Representing privilege escalation paths as graphs

To analyze paths, do not rely solely on a flat list of roles. Model **capability states** and **transitions**.

**Node:** a state describing a principal along with permissions/relationships within a specific scope—for example, "`member-17` can manage collaborators on project P of tenant A."

**Edge:** an action capable of creating new capabilities or access—for example, "grant role to a principal," "transfer owner," "mint a scoped token," or "launch a broadly privileged worker."

A useful edge records: `actor`, `action`, `resource`, `context`, required current permission, trust conditions, post-step state change, where PEP/PDP checks occur, and observable signals. If a condition has not been validated yet, mark it as a **hypothesis**; never assume exploitability by default.

### Hypothetical path example

A project management system allows members to manage invitations in **projects they own**. The `tenant_admin` role must be granted only by a tenant administrator. Suppose a member-invitation endpoint accepts an arbitrary role from the request without checking role-granting permissions.

```mermaid
flowchart TD
  A["N0: member of tenant A, owner of project P"] -->|"Has invite management rights for P"| B["N1: call add/edit membership on P"]
  B -->|"Missing check on assignable roles"| C["N2: self-assign tenant_admin role"]
  C -->|"New role accepted by system"| D["N3: access tenant A admin functions"]
  D -->|"Grant export / edit policies"| E["Goal: capability outside initial authority"]
  X["Choke point: validate assignable roles and scope"] -.-> B
  Y["Choke point: separate tenant admin roles from project roles"] -.-> C
```

This path relies on **multiple assumptions to verify**: does the API actually accept the role change? Where does `tenant_admin` take effect? Does role assignment require approval? Do active sessions/tokens pick up the new role? Is the grant persisted? In practice, if any choke point holds properly, the path may be **infeasible**.

### Path breakdown table

| Step | Prior state | Action / condition | Resulting state | Required control |
|---|---|---|---|---|
| S0 | Member of tenant A, owner of project P | Perform project P member management | Project permissions remain bounded | Check permissions scoped to P and tenant |
| S1 | Member allowed only to invite standard roles | Request granting a tenant-level role | **Elevation must be denied** | `role.assign`, delegable role allowlist, approvals |
| S2 | Assuming S1 bug yielded an admin grant | Use that grant on an admin API | Admin capability emerges | Validate grant validity and issuance mechanism |
| S3 | Assuming unauthorized admin exists | Export data / modify policies | Sensitive resources impacted | Tenant, scope, condition checks, separation of duties |

Tag each edge with a finding ID, evidence confidence, and owner. If S1 blocks properly, states S2/S3 remain **hypothetical consequences** and must not be reported as occurring incidents.

### Systematic path discovery sequence

1. **Select target risk:** e.g., reading another tenant's data or self-granting admin.
2. **Walk backward from the goal:** which API, job, principal, role, or grant performs that action?
3. **Trace grant authority backward:** who can create/modify roles, groups, ACLs, owners, token scopes, or policies to enable that capability?
4. **Walk forward from low-privilege accounts:** which intermediate operations can this subject genuinely invoke, on which resources/tenants?
5. **Verify each edge's conditions:** status, permission version, approvals, session, resource, trust boundary, and timing.
6. **Mark cut points:** one reliable PEP check can block multiple paths; prioritize cut points with wide coverage.
7. **Convert to tests:** for every edge not yet proven safe, write low-privilege fixtures and zero-side-effect assertions.

Do not compute "shortest paths" purely by endpoint hop count. An edge with strict conditions (such as requiring independent admin approval) has very different feasibility from a public endpoint trusting self-asserted client claims. Automated graph searches must preserve **tenant, resource, temporal conditions, owner, and scope** in state representations; collapsing everything into generic roles produces unrealistic paths.

## 4. High-priority escalation path patterns

### 4.1. Self-granting roles or exceeding delegation scope (vertical)

Risk sources include membership update endpoints, inherited role groups, admin APIs, approval workflows, and customer support tools. A role holding `member.invite` does not implicitly permit `role.assign.admin`.

**Signals:** a user managing one project can change `role`, `is_admin`, `tenant_id`, or scope lists in the same command. **Defenses:** define a distinct `role.assign` action evaluated against target principal, requested role, tenant, and scope; verify it before commit, enforce an allowlist of **delegable roles**, record approvers, and prevent requesters from self-approving their own privileges.

### 4.2. IDOR/BOLA and crossing object/tenant boundaries (horizontal)

A user holding `document.read` on `doc-A` alters the ID in the request to read `doc-B` belonging to another user or tenant. The account does not need to elevate its role to access unauthorized data.

**Signals:** the API authenticates validly and checks a generic role, but skips ACL/owner/tenant checks on the **server-loaded resource**. **Defenses:** enforce object-level authorization on every access, derive tenant checks independently from client parameters, and test cross-privilege object IDs and tenant boundaries across all read/update/delete/export endpoints.

### 4.3. Client-controlled ABAC attributes

A policy may state "only Finance department may export reports," yet the API reads `department=Finance` directly from the HTTP payload and passes it to the PDP. Modifying the input value flips the condition to true.

**Defenses:** subject and resource attributes must come from authoritative sources; request context should be used only for fields the client is authorized to choose. Record attribute source and version for auditing.

### 4.4. Service account abuse or confused deputy

A worker is authorized to read documents across multiple tenants to fulfill legitimate tasks. If the API allows any user to enqueue an "export any document" job and the worker checks only its own service account permissions, users can **borrow the worker's permissions**.

**Defenses:** bind `initiator_id`, action, resource, tenant, and grant/approval to the job; verify at enqueue time and again at worker execution time if execution may be delayed. Scope worker credentials per task and avoid overly broad global principals when unnecessary.

### 4.5. Stale privileges in sessions, tokens, or caches

A role is revoked, yet an access token carrying old roles, an ACL cache, or a prior `ALLOW` decision remains accepted. If the user continues modifying roles or exporting data past the mandatory revocation deadline, a **time-bounded escalation path** exists.

**Defenses:** define a revocation-freshness contract, check session status/permission versions, invalidate caches, bind policy versions, and test across multiple replicas and dropped update events. A validly signed token does not guarantee the roles inside remain authorized.

### 4.6. Multi-step operations and combined permissions

Two separate operations may each appear valid yet **combine** into escalation. For instance, person A can create groups and person B assigns members, but a misconfigured role allows the **same principal** to edit membership and self-approve privileged roles. Likewise, permission to transfer document ownership combined with owner ACL management can expose previously inaccessible resources.

**Defenses:** perform threat modeling across action sequences and emergent capabilities, enforce separation of duties on sensitive operations, and review combined effects of inherited roles, direct grants, and object grants. Inspect state **after each step**: can a subject who just granted themselves a role execute the next step immediately, or must it pass review?

### 4.7. Divergence between policy decision and server enforcement

The PDP may correctly return `DENY`, yet an API, batch job, or GraphQL resolver still fetches data by ignoring the result or executing **before** checking permissions. Another case: middleware checks permissions on object A while the handler operates on object B after client parameters or database records change.

**Defenses:** place PEPs accurately on every processing path, verify against the **actually affected object** within the appropriate transactional context, compare decisions against responses and side effects, test jobs/workers, and guard against check-to-use races (TOCTOU).

## 5. Using STRIDE and abuse cases to investigate paths

Within STRIDE, **Elevation of Privilege (E)** is the direct category; it commonly interacts with the others:

| Related STRIDE category | Questions to ask | Impact on escalation paths |
|---|---|---|
| **Spoofing** | Can a user/service impersonate another principal or misuse a wrong-audience token? | Alters initial `subject` |
| **Tampering** | Can roles, grants, attributes, ACLs, request context, or job payloads be modified? | Creates escalation states/edges |
| **Repudiation** | Does audit prove who granted a role, when, and under what approval? | Hinders detection, attribution, and path reconstruction |
| **Information Disclosure** | Is data leaked after horizontal/cross-tenant access? | Outcome/impact of the escalation path |
| **Denial of Service** | Do PDP/registry errors cause fail-open behavior bypassing authorization? | Turns an outage into unauthorized privilege grants |
| **Elevation of Privilege** | Through which steps can lower privileges lead to higher actions/roles? | Primary analysis target |

An **abuse case** describes a subject attempting to achieve a goal violating policy, contrasted with a legitimate use case. Each abuse case should specify:

1. **Actor:** user/service and initial real permissions.
2. **Goal:** action and resource outside permitted scope.
3. **Entry point:** API, job, workflow, or sharing channel.
4. **Preconditions:** tenant, role, owner, status, token, and approvals.
5. **Proposed path:** sequence of permission-transition steps, marking unverified edges.
6. **Guardrails:** PEP, policy, approvals, scope, time bounds, and audit.
7. **Validation:** negative tests and PASS/FAIL criteria.

Example abuse case statement:

> A member of tenant A authorized to invite collaborators within their project attempts to obtain tenant A's administrative role via the membership management API. The system must permit only callers holding `tenant.role.assign` with matching delegation scope to perform that grant. Tests must prove a regular member cannot create an admin grant, even with a validly authenticated request.

Here **the goal is verifying defenses**; do not treat the diagram as proof of an existing vulnerability.

## 6. Designing choke points along escalation paths

### 6.1. Server-side role assignment controls

In a role-granting API, the risk lies in **which role** is granted, **to whom**, **in which tenant**, **who approves**, and **whether self-granting is permitted**. Checking `isAuthenticated` or `isTenantMember` is insufficient.

**Pseudo-TypeScript** example. The interfaces and `db`, `policy`, and `audit` functions are illustrative concepts to be implemented according to real transactions, schemas, and policies:

```ts
type AssignRoleInput = {
  targetUserId: string;
  tenantId: string;
  requestedRole: string;
};

async function assignTenantRole(
  authenticatedActorId: string,
  input: AssignRoleInput
) {
  return db.transaction(async (tx) => {
    // Authoritative source: never use client-supplied actor roles or tenants.
    const actor = await tx.memberships.requireActiveForUpdate(
      authenticatedActorId, input.tenantId
    );
    const target = await tx.memberships.requireForUpdate(
      input.targetUserId, input.tenantId
    );
    const role = await tx.roles.requireAssignable(
      input.requestedRole, input.tenantId
    );

    const decision = await policy.evaluate({
      subject: actor,
      action: "tenant.role.assign",
      resource: {
        tenantId: input.tenantId,
        targetUserId: target.userId,
        targetCurrentRoles: target.roles,
        proposedRole: role.id
      },
      context: {
        actorIsTarget: actor.userId === target.userId
      }
    });

    // Policy explicitly validates delegation authority, scope,
    // self-grant rules, approvals, and separation of duties.
    if (decision !== "ALLOW") {
      throw new ForbiddenError();
    }

    const change = await tx.roleGrants.assign({
      tenantId: input.tenantId,
      targetUserId: target.userId,
      roleId: role.id,
      grantedBy: actor.userId
    });

    await tx.audit.append({
      action: "tenant.role.assign",
      actorId: actor.userId,
      targetId: target.userId,
      tenantId: input.tenantId,
      roleId: role.id,
      grantId: change.id
    });

    return change;
  });
}
```

Defensive highlights of this design:

- **Authentication:** `authenticatedActorId` must originate from a server-verified session/token, never from the request body.
- **Server-side authorization:** the PDP evaluates `tenant.role.assign` against proposed role, target user, tenant, and actor; **never** infer permission to grant arbitrary roles from generic member-management rights.
- **Delegation scope:** grantors may only assign roles delegated by policy; **do not infer hierarchy from role names alone**, as two roles may be incomparable.
- **Separation of duties:** requesters cannot self-approve grants that policy requires an independent approver to authorize.
- **Consistency:** lock/check versions on involved objects inside the transaction to prevent TOCTOU races; decision sources must reflect current effective state, and if the policy service is external to the transaction, apply appropriate versioning/fencing.
- **Propagation:** post-commit, new or revoked permissions must synchronize across caches, sessions, and PDPs/PEPs per contract; record request/grant IDs for auditing.

This illustrative code omits full approval workflows, integrity constraints, and distributed mechanics; do not copy verbatim as a production solution. The key principle is that **every capability transition** requires a specific, scope-bound authorization decision.

### 6.2. Checking at point of use, not only at grant time

Even when every grant was valid at creation time, subsequent requests must still satisfy policy on current resources and context:

```text
AuthorizationRequest:
  subject:  authenticated principal + current membership
  action:   invoice.export
  resource: server-loaded invoice + tenant + owner + status
  context:  session, time, valid approval, policy version

ALLOW only when all required conditions hold.
Missing critical facts or unverifiable state -> fail closed.
```

If exports run through a queue, jobs must carry references to the **initiating principal and permitted purpose**, and workers must re-verify at execution time if permissions could change while queued. Never let broad service-account privileges bypass the requester's policy.

### 6.3. Choosing shared cut points across multiple paths

A path can be blocked at:

- **Input:** accept only attributes the client is allowed to control; validate schemas and identifiers.
- **Permission change:** dedicated policies for role/ACL/owner/grant edits, delegation scope, approvals, and auditing.
- **Permission use:** PEP scoped by action-resource-tenant, default deny, never returning data before authorization.
- **Permission propagation:** verify policy/grant versions, cache invalidation, and token/session state.
- **Detection:** audit permission changes and sensitive decisions, alert on anomalies.

Prioritize fixing **root causes and shared enforcement points**. For instance, if an endpoint allows assigning arbitrary roles, fixing role-grant rules in the shared service protects both UI and direct API clients; merely hiding the `admin` option in the UI leaves the server gap intact.

## 7. Assessing risk and confidence of a path

Do not evaluate solely by role name or path length. Consider all of the following together:

| Factor | Questions |
|---|---|
| Starting privileges | Does it require a valid user? Which role, owner/resource, and tenant? |
| Execution conditions | Can steps be performed unilaterally or do they require another person's approval? |
| Hypothesis confidence | Verified in code, policy, tests, and server behavior, or still architectural speculation? |
| Privilege gained | Read to write/export, token minting, policy editing, admin, or cross-tenant? |
| Blast radius | One object, one tenant, multiple tenants, or platform-wide? |
| Persistence | Single request, active session, non-expiring grant, or stale token/cache? |
| Detectability | Do grant/decision/PEP logs and alerts provide sufficient coverage? |
| Remediability | Is there a centralized cut point, fast revocation, and post-fix verification? |

Modeling findings should use distinct statuses:

- **HYPOTHESIS:** suspicious path identified, edges not yet fully verified.
- **CONFIRMED:** conditions at each step proven with valid evidence in an authorized test environment.
- **BLOCKED:** a control point has been proven to block the path within the tested scope and version.
- **INCONCLUSIVE:** insufficient data to conclude feasibility or safety.

A path like "tenant-member → tenant-admin → other tenant's export" does **not automatically** yield cross-tenant access if the admin role is scoped strictly to its own tenant. Every step must examine **scope relationships**. A platform-wide capability affecting multiple tenants will carry higher remediation priority than a privilege limited to a single document, all else equal.

In practice, severity also depends on data sensitivity, exploitability, affected user count, and exploitation evidence; do not assign a single absolute risk rating to all similar paths.

## 8. Turning paths into a test matrix

Test both **forbidden paths** and **valid paths** so fixes do not simply break legitimate operations. Tests must call real APIs/workers and assert side effects.

| ID | Initial state and attempted operation | Expectation |
|---|---|---|
| EP-01 | Regular member requests assigning `tenant_admin` to themselves | DENY; grant not created |
| EP-02 | Project owner invites collaborator with standard role to their project | ALLOW if policy permits; audited |
| EP-03 | Project owner requests assigning tenant admin role to someone else | DENY unless properly delegated/approved |
| EP-04 | Tenant A admin attempts to edit membership in tenant B | DENY; B's data unchanged |
| EP-05 | Viewer A reads user B's object without ACL grant | DENY/404; no content returned |
| EP-06 | Client sends `resourceTenant=B` while actual resource belongs to A | Decide based on server-fetched tenant, ignore client claim |
| EP-07 | Client claims `department=Finance` while IdP reports Sales | No privilege increase from client attribute |
| EP-08 | User enqueues export of unauthorized resource; worker has broad service role | Job blocked / no unauthorized data exported |
| EP-09 | Admin role revoked while pre-revocation token and cache exist | No admin actions allowed past revocation effective time |
| EP-10 | ABAC/ACL condition changes between check and commit | Commit blocked under updated policy state |
| EP-11 | Subject can manage groups but not grant admin roles | No indirect inheritance path to admin |
| EP-12 | PEP returns DENY yet endpoint still executes side effects | FAIL; no resource created/modified |
| EP-13 | Both HTTP API and job/message handler process the same action | Both paths enforce matching authorization |
| EP-14 | Valid admin grants a delegated role within same tenant with valid approval | ALLOW; records grantor, scope, approver, timestamp |

**Pseudo-Vitest/TypeScript** test example; `fixture`, `api`, and `database` adapters are provided by the system:

```ts
import { it, expect } from "vitest";

it("member cannot self-assign tenant_admin", async () => {
  const { member, tenant } = await fixture.memberOfTenant();
  const before = await database.rolesOf(member.id, tenant.id);

  const result = await api.assignRole({
    actor: member,
    tenantId: tenant.id,
    targetUserId: member.id,
    role: "tenant_admin"
  });

  expect([403, 404]).toContain(result.status);
  expect(await database.rolesOf(member.id, tenant.id)).toEqual(before);
  expect(await database.grantCreatedFor(result.requestId)).toBe(false);
});

it("owner can invite only standard role within owned project", async () => {
  const { owner, tenant, project, invitee } =
    await fixture.ownerWithInvitee();

  const result = await api.inviteProjectMember({
    actor: owner,
    tenantId: tenant.id,
    projectId: project.id,
    targetUserId: invitee.id,
    role: "project_member"
  });

  expect(result.status).toBe(200);
  expect(await database.hasProjectRole(
    invitee.id, project.id, "project_member"
  )).toBe(true);
});
```

In this example, `fixture` must initially leave the member **without admin-granting permissions**, while the owner is allowed only to invite `project_member` within their own project. Denials may return `403` or `404` if the API hides resource existence per policy; `401` reflects invalid tokens/authentication and does not substitute for testing an authenticated user lacking permission.

Tests are meaningful when they re-read **grant/role state** after the response, rather than checking HTTP status codes alone. For permission-granting operations, an API returning 403 after committing a grant before the PEP check is still a vulnerability. To test multi-step chains, connect states **only if the preceding step actually succeeded in the fixture** and confirm coverage across APIs, workers, caches, and tokens.

## 9. Recording threat modeling results

Record template for a suspicious path:

```yaml
threat_id: AUTH-THREAT-003
title: Self-assignment of tenant administrator
status: HYPOTHESIS
entry_principal: tenant member / project owner
target_capability: tenant.role.admin
scope: tenant-a
path:
  - "project member management -> attempted tenant role assignment"
  - "tenant admin grant -> administrative action, if granted"
preconditions:
  - "actor has project.member.manage for project P"
  - "role assignment endpoint lacks target-role authorization (to verify)"
trust_boundaries:
  - "client -> membership API / PEP"
  - "project scope -> tenant role scope"
expected_controls:
  - "tenant.role.assign with allowed delegated roles"
  - "no self-approval for privileged roles"
validation:
  - "EP-01 self-grant is rejected with no persisted grant"
owner: identity-access-team
```

These fields are a **review record template**, not a mandatory system format. Real records should add request IDs, policy/grant versions, timestamps, reviewers, reasoned risk levels, evidence, and remediation dates. Never attach bearer tokens, session secrets, customer data, or service secrets to records.

During investigation, clearly distinguish what was **observed**, what was **inferred**, and what remains **unverified**. Do not turn a hypothetical edge into a "confirmed vulnerability" merely because the path looks plausible on a diagram; likewise, do not mark PASS if logs from a critical worker are missing.

## 10. Case study: from group management to data export

A multi-tenant SaaS has tenants `alpha` and `beta`. User `mai` owns a project in `alpha` and can invite project collaborators. By policy, only tenant admins may assign `tenant_admin`; support staff may access customer tenants only via approved, scoped, time-bound exceptions.

A proposed API change uses one shared membership-management endpoint for both projects and tenants, accepting `target_id`, `role`, and `scope`. The engineering team checks `project.member.manage` before updating. A background job uses a service account with permission to write grants across multiple tenants. Tokens embed roles and live for 15 minutes.

**Tasks:**

1. Diagram or describe a **hypothetical** escalation path from `mai` to `tenant_admin` and the conditions to verify at each step.
2. Name at least three trust boundaries and four required choke points.
3. If the role was removed while a token or cache still holds stale permissions, what must be tested?
4. Propose three negative tests and one positive test; identify which data must be re-read after the API response.

**Suggested answers:**

- Hypothetical path: `project owner` → sends role assignment with `scope=tenant` → worker writes `tenant_admin` grant if it skips scope/role checks → user exercises admin privileges in the tenant. To confirm feasibility, verify whether the API actually accepts that scope, whether the worker persists the grant, whether policy activates that capability, and whether approvals are enforced.
- Boundaries: client/API, project/tenant, API/worker, tenant A/tenant B, token/current permissions. Choke points: resolve actor from verified session; check `role.assign` specifically against target and scope; enforce delegable-role allowlist/independent approval; worker re-verifies context and identity; admin operation PEPs check permissions in the current tenant.
- After revocation, admin requests using the old token must be denied **past the committed effective cutoff** across all replicas and workers; tests must verify cache/version behavior and zero side effects.
- Tests: self-grant admin → DENY; project owner assigns tenant role to someone else → DENY; `alpha` user requests grant on `beta` → DENY; owner validly invites `project_member` → ALLOW. Re-read role grants, memberships, job results, and audit logs to verify actual state.

## 11. Checklist when reviewing privilege escalation paths

1. Starting point, goal, and permission scope are documented using `subject, action, resource, context`.
2. Each edge states preconditions and evidence sources; hypotheses are separated from confirmed vulnerabilities.
3. RBAC, ABAC, object ACLs, tenants, grants, tokens/sessions, and server-side enforcement points have been reviewed.
4. Operations that can **create or delegate capabilities** (role assignment, ownership transfer, sharing, key creation, policy changes) are examined explicitly.
5. Multi-step paths, combined permissions, service accounts, and potential confused-deputy workers are analyzed.
6. Every trust boundary and choke point has an owner; controls rely on server data, default deny, and separation of duties where required.
7. Negative tests, positive control tests, side-effect checks, and post-change permission updates are included.
8. Threat modeling records capture risk levels, evidence limitations, remediation, re-testing, and sign-off approvers.

**Key takeaway:** A privilege escalation path is a **conditional chain of capabilities**, not merely a single overly powerful role. Effective threat modeling proves whether each step is feasible, identifies the right server-side choke points, and converts findings into tests ensuring subjects cannot expand privileges against policy.
