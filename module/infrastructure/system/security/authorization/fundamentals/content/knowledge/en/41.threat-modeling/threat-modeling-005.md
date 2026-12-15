# Vertical Escalation — Modeling and Preventing Vertical Privilege Escalation

> **Chapter:** Threat modeling  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — mastering authorization fundamentals across **subject, action, resource, and context**; distinguishing authentication from authorization decisions; practicing RBAC, ABAC, object- and tenant-level permissions, server-side enforcement, policy management, auditing, and testing access-control vulnerabilities.

An employee authorized to view orders normally must not alter another user's permissions, approve large refunds, or edit authorization policies. **Vertical privilege escalation** occurs when a subject at a lower privilege level can perform an action reserved for a higher privilege level. Attackers do not necessarily need to compromise an administrator account: many flaws stem from APIs omitting permission checks, trusting client-supplied data, or assigning overly broad roles.

For example, an application displays the **Manage members** button only to `tenant_admin`. However, the `POST /tenants/{tenantId}/members/{userId}/roles` endpoint checks only that the caller is signed in. A `viewer` employee sends a request directly to this endpoint and assigns themselves `tenant_admin`. Hiding the button in the UI does not prevent unauthorized server-side execution.

This lesson guides you through **threat modeling**, identifying privilege-elevation flows, designing authorization checkpoints, reducing blast radius, and testing escalation scenarios in multi-tenant environments.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain vertical escalation and distinguish it from horizontal escalation, authentication bypass, and legitimate privilege elevation.
2. Identify assets to protect, subjects, privileged actions, trust boundaries, and the execution path of an administrative request.
3. Analyze root causes such as Broken Function Level Authorization (BFLA), mass assignment, misconfigured RBAC/ABAC, tenant scope confusion, and service-account privileges.
4. Design policies preventing self-elevation, over-scoped role assignment, approval bypass, substituting `read` rights for `export`, or using tenant roles on platform APIs.
5. Place authorization checks across APIs, services, databases, background workers, caches, and permission-changing actions.
6. Build negative test suites and audit records for vertical escalation paths, including revoked permissions and race conditions.

## 2. Distinguishing vertical and horizontal escalation

| Concept | Meaning | Example |
|---|---|---|
| **Vertical escalation** | Lower-privilege subject performs an action reserved for higher privileges | A `viewer` calls an admin role-granting API |
| **Horizontal escalation** | Subject accesses resources of another peer subject at an equivalent privilege level | Employee A reads private records of employee B |
| **Cross-tenant access** | Crossing data/permission boundaries between tenants | `tenant_admin` in A modifies tenant B configuration |
| **Authentication bypass** | Gaining access without proving identity as required | Calling private APIs without a valid token |
| **Legitimate elevation** | Elevating privileges through an authenticated, approved, controlled workflow | Employee granted temporary timed access with auditing |

Categories can overlap. If `tenant_admin` in A modifies roles of admins in B, that is a **tenant isolation** flaw that can lead to **vertical privilege escalation** inside B. If a `viewer` user reads another `viewer`'s data, the primary flaw may be **Broken Object Level Authorization (BOLA/IDOR)** without any role change.

**Additional distinction:** `scope` in an access token, RBAC roles, and per-object permissions are distinct layers. A token carrying `users:role:assign` proves only that the token was issued scope to invoke that category of action; the server must still verify the caller actually holds administrative rights in the right tenant, is authorized to grant **that target role**, and satisfies contextual conditions.

## 3. Framing the problem with subject–action–resource–context

An administrative authorization decision typically looks like:

```text
subject  = user_42, role viewer in tenant_A
action   = roles:assign
resource = membership of user_42 in tenant_A
context  = valid token, active tenant_A, no approval
decision = DENY
```

Conversely, for a legitimate `tenant_admin` assigning `viewer` to a member within their own tenant, policy may permit if the caller holds `roles:assign` and secondary conditions are met.

An `allow` decision typically passes multiple gates:

```text
valid token with matching issuer/audience
  AND token holds required scope if API uses scopes
  AND subject is active
  AND action permission is granted in authoritative source
  AND resource/target is in an authorized managed tenant
  AND assigned role/permission falls within grantable scope
  AND no self-elevation or separation-of-duties violation
  AND MFA/approval/status/context conditions satisfied
  AND no mandatory deny rule applies
```

A single role rarely suffices to authorize every operation. For example, **tenant administration** and **platform administration** require separate boundaries; `tenant_admin` does not equate to `platform_admin`.

### Example permission matrix

| Subject | Action | Resource/context condition | Expected |
|---|---|---|---|
| `viewer` tenant A | `orders:read` | Orders within visible scope | Allow |
| `viewer` tenant A | `orders:export` | Same orders | Deny unless export permission is granted |
| `viewer` tenant A | `roles:assign` | Self-assign `tenant_admin` | Deny |
| `analyst` tenant A | `reports:export` | Granted scope, excluding sensitive columns | Scoped allow |
| `tenant_admin` tenant A | `roles:assign` | Assign `viewer` to member of A | Allow if policy permits |
| `tenant_admin` tenant A | `roles:assign` | Assign `platform_admin` to anyone | Deny |
| `tenant_admin` tenant A | `roles:assign` | Modify tenant B membership | Deny |
| `tenant_admin` tenant A | `policy:update` | Edit platform-wide policy | Deny |
| `platform_admin` | `policy:update` | With policy-required approval/MFA | Conditional allow, audited |

This matrix illustrates permission design, not a mandatory role structure for every product. Real systems must specify exactly which role may assign which role, never inferring privileges solely from the word `admin`.

## 4. Threat modeling scope: assets, actors, and trust boundaries

Before analyzing vulnerabilities, identify **assets impacted when privileges increase** and where permission decisions are made.

| Component | Examples | Why it matters |
|---|---|---|
| **Assets** | Roles, ACLs, policies, tenant settings, sensitive data, funds, integration keys | Altered or exposed if excessive privileges are gained |
| **Entry points** | REST/GraphQL APIs, admin UI, CLI, webhooks, workers, internal services | Execution paths may exist outside the UI |
| **Principals** | Users, service principals, tenant admins, workers | Each type has distinct capabilities and boundaries |
| **Trust boundaries** | Client → API, gateway → service, service → PDP, worker → DB | Data crossing boundaries must be verified |
| **Granted permissions** | Roles/groups, token scopes, ACLs, policy versions | Source of truth determining what callers may do |
| **Outputs/side effects** | Role assignments, grants, export files, jobs, events | Error responses can still accompany unauthorized mutations |
| **Audit trail** | Actor, tenant, action, target, policy version, reason | Needed to detect and investigate privilege elevation |

### 4.1. Mapping the path of an administrative action

```mermaid
flowchart TD
    U[User / Client] --> G[Gateway verifies token]
    G --> A[API: role assignment request]
    A --> I[Load subject and membership from trusted source]
    I --> P[PDP: check action, target, target role, tenant, context]
    P --> D{Permit?}
    D -->|Deny| X[Return 403/404 and write audit]
    D -->|Allow| S[Service validates permission change]
    S --> DB[(Role/membership database)]
    DB --> EV[Bump permission version, invalidate cache]
    EV --> AUD[Audit outcome and impact]
```

The **Policy Enforcement Point (PEP)** must sit on the actual API/service execution path. UI-hidden buttons, route names like `/admin`, or requests passing through a gateway **do not** prove authorization for the action and target.

### 4.2. Threat modeling questions

1. Who can call this endpoint if the UI is bypassed?
2. How does the API distinguish permission to **read roles** from permission to **assign roles**, **revoke roles**, and **edit policies**?
3. Where do `subjectId`, `tenantId`, current roles, and permissions come from? Can the client forge or alter them?
4. When assigning a role, does the system check permissions on the **actor**, the **recipient**, and the **target role**?
5. If a user holds an admin role in tenant A, is a request changing the tenant ID to B blocked?
6. Do worker paths, jobs, GraphQL mutations, and internal APIs enforce the same authorization boundaries?
7. After permissions are revoked, how long can stale tokens/caches still be used to elevate privileges?
8. Can a request pass the check and then have its data altered before committing to the DB?

## 5. Common paths causing vertical escalation

### 5.1. Broken Function Level Authorization (BFLA)

The API checks only that the caller is **signed in**, or lacks middleware/action checks on administrative endpoints. As a result, low-privilege users can directly invoke functions meant to appear only in the admin UI.

Example **vulnerable pattern**:

```ts
// BUG ILLUSTRATION: authenticates only without evaluating action permission.
app.post("/tenants/:tenantId/members/:memberId/role",
  requireAuthentication,
  async (req, res) => {
    await memberships.setRole(
      req.params.tenantId, req.params.memberId, req.body.role
    );
    res.sendStatus(204);
  }
);
```

The flaw is not in the URL path name, but in missing checks on `roles:assign`, tenant, target, target role, and anti-self-elevation. Protection must live on the server and within the service layer capable of mutating data.

### 5.2. Mass assignment and client-supplied admin fields

A profile-update API may accept a body containing `role`, `isAdmin`, `permissions`, or `tenantId`. If the application binds every client-submitted field onto the model, a user can turn an ordinary display-name update into a privilege change.

```json
{
  "displayName": "An",
  "role": "tenant_admin",
  "isAdmin": true
}
```

**Prevention:** use per-action field allowlists, validate schemas, separate role-granting endpoints from profile-editing endpoints, and enforce independent authorization inside the role-management service. Never persist raw client JSON objects via automatic binding of all attributes.

### 5.3. Role hierarchy and tenant scope confusion

Some systems encode roles numerically: `viewer=1`, `analyst=2`, `admin=3`. Checks like `roleLevel >= 3` break down once `billing_admin`, `security_auditor`, or `tenant_admin` exist across distinct functional areas. Numeric ordering does not explain **who may do what on which resource**.

Worse, an `admin` in tenant A gets treated as platform-wide `admin` if checks omit the tenant. Use explicit permissions/actions and verify tenant context; if a role hierarchy exists, explicitly define and review inheritance relationships.

### 5.4. Self-granting and cross-level/lateral role assignment

A `tenant_admin` permitted to add `viewer` might try self-assigning `platform_admin`, granting policy-management access to an accomplice, or adding a broadly privileged service account. A **grantable roles** rule is required: grantors may assign only a policy-authorized set of roles within a valid tenant scope.

Many systems require **separation of duties (SoD)**: a requester for elevated privileges cannot be the sole approver, and cannot grant permissions to approve their own requests. This rule must be enforced in the backend, not left to manual procedures or UI controls.

### 5.5. Trusting JWT claims or client attributes

Decoding a JWT payload and reading `role`, `scope`, or `tenantId` **is not token verification**. The API must verify signatures or run appropriate introspection, plus check issuer, audience, expiration, and session state per the architecture. Afterward, role and ACL permissions may need re-loading to honor revocation policies.

Arbitrary headers like `X-User-Role: admin` or `X-Tenant-Id: B` cannot serve as permission sources if clients can set them. When a gateway propagates principal info to services, enforce a trusted channel between components, strip untrusted headers, and protect services from direct unauthenticated access.

### 5.6. Bypass via worker or service account

Workers often run with elevated technical accounts to execute jobs. If a worker accepts a message containing `action=assign-admin`, `targetTenant=B` without verifying the job's authorization, low-privilege users can exploit the background path to execute privileged operations.

**A service account's technical privileges do not grant business authorization to the originating request.** Jobs must carry creator/actor, tenant, action, resource, scope, approval status, and valid expiration; workers re-evaluate or enforce explicitly governed job delegations.

### 5.7. Stale permissions in tokens or caches

A user whose `roles:assign` was just revoked may still hold a live JWT or cached `allow` decision allowing continued role assignment. Check role/ACL/policy versions, cache TTLs, session revocations, and how workers refresh decisions. Short TTLs limit staleness windows yet do not guarantee immediate revocation.

### 5.8. Race conditions and permission changes between check and write

A user may be verified as authorized at T1, only to have their permission revoked or target role altered before the update transaction commits at T2. This is a *time of check/time of use* (TOCTOU) issue. Enforce consistency via transactions, locks, or optimistic concurrency with versions/preconditions tailored to system semantics, especially on high-privilege grants.

## 6. Analyzing a scenario via threat modeling

**System:** An order-management SaaS with roles `viewer`, `analyst`, `tenant_admin`, and `platform_admin`. Tenant admins may invite members and assign `viewer`/`analyst` within their tenant. Only a separate, approved platform-admin process may grant `platform_admin`.

**Assets to protect:** membership/role tables, authorization policies, customer data, exported data, and audit logs.

**Actors:** tenant A `viewer` with a valid token; tenant A admin; job-processing service.

**Entry points:** self-service profile update endpoint, role-assignment endpoint, member-management API, and role-sync worker.

| Hypothetical step | Potential outcome if poorly designed | Required control |
|---|---|---|
| User edits profile and adds `role` | Mass assignment writes admin role | Field allowlist, separate endpoint, authorization |
| User calls role-grant API directly | BFLA if only authentication is checked | Server-side `roles:assign` action check |
| Tenant admin A requests `platform_admin` | Exceeds assignable role scope | Explicit `grantableRoles` per actor/tenant |
| Tenant admin A sends tenant B's ID | Tenant A permissions applied to tenant B | Authoritative membership, target, and tenant checks |
| User assigns roles to self | Self-elevation and SoD violation | Self-assignment restrictions, approvals where required |
| Request after recent revoke hits cached `allow` | Continues granting against policy | Revalidation/versioning/invalidation per SLA |
| Worker uses technical token without actor | Unauthorized background action | Scoped job delegation and re-verification |
| Error returned after DB write | Privileges granted despite HTTP 403 | Authorize before mutation, transaction, assert side effects |

### Conceptual attack tree

```mermaid
flowchart TD
    G[Low-privilege user executes privileged action]
    G --> A[Bypass function check at API]
    G --> B[Manipulate permission attributes in input]
    G --> C[Exploit flawed role or tenant boundaries]
    G --> D[Use stale permission decisions]
    G --> E[Worker/service path skips actor check]
    A --> A1[BFLA: endpoint checks login only]
    B --> B1[Mass assignment of role or isAdmin]
    C --> C1[Over-privileged role grant / wrong tenant]
    D --> D1[Token, cache, or TOCTOU]
    E --> E1[Job executes with service-account rights]
```

This diagram is a checklist for reviewing failure modes, not an exploitation guide. For each branch, the team must identify controls, test evidence, and owners.

## 7. Designing policies against vertical escalation

Rather than allowing an action simply because an actor holds a role named `admin`, evaluate the decision against the full request.

```text
canAssignRole(actor, targetMembership, requestedRole, context):
  actor is active
  AND actor has permission roles:assign in activeTenant
  AND targetMembership belongs to activeTenant
  AND requestedRole is in actor's grantableRoles for that tenant
  AND requestedRole is defined for tenant scope
  AND actor is not self-granting against policy
  AND request satisfies MFA/approval/SoD if required
  AND no deny rule applies
```

### 7.1. Key attributes

| Element | Example | Verification source |
|---|---|---|
| Actor | `user_42`, membership in tenant A | Trusted identity + membership store |
| Action | `roles:assign` | Server endpoint/action mapping |
| Target | Another user's membership in tenant A | Tenant-scoped database lookup |
| Requested role | `analyst` | Client body is only a **proposal**; cross-check against policy |
| Tenant | `tenant_A` managed by actor | Server-verified membership and permissions |
| Scope/token | `roles:assign` | Token verified for issuer/audience |
| Context | Fresh MFA, approval, tenant state | Trusted server-side sources |
| Obligations | Audit, dual approval, version/invalidation | Service guarantees execution |

### 7.2. TypeScript code example for checking role grants

This is **typed pseudocode** illustrating where to place authorization checks and role restrictions. Database access, token verification, and transaction helpers are application interfaces to implement, not a ready-made library.

```ts
type TenantRole = "viewer" | "analyst" | "tenant_admin";
type RequestedRole = TenantRole | "platform_admin";

type Actor = {
  userId: string;
  tenantId: string;
  active: boolean;
  permissions: ReadonlySet<string>;
  grantableRoles: ReadonlySet<TenantRole>;
};

type TargetMembership = {
  userId: string;
  tenantId: string;
  active: boolean;
  version: number;
};

type AuthzContext = {
  mfaFresh: boolean;
  approvalValid: boolean;
};

type RoleDecision =
  | { allow: false; reason: string }
  | { allow: true; tenantId: string; expectedVersion: number };

function authorizeRoleAssignment(
  actor: Actor,
  target: TargetMembership,
  requestedRole: RequestedRole,
  context: AuthzContext
): RoleDecision {
  if (!actor.active || !target.active) {
    return { allow: false, reason: "inactive_member" };
  }
  if (actor.tenantId !== target.tenantId) {
    return { allow: false, reason: "cross_tenant" };
  }
  if (!actor.permissions.has("roles:assign")) {
    return { allow: false, reason: "missing_permission" };
  }
  if (actor.userId === target.userId) {
    return { allow: false, reason: "self_assignment_forbidden" };
  }
  if (requestedRole === "platform_admin") {
    return { allow: false, reason: "platform_role_not_assignable" };
  }
  if (!actor.grantableRoles.has(requestedRole)) {
    return { allow: false, reason: "role_not_grantable" };
  }
  if (requestedRole === "tenant_admin" &&
      (!context.mfaFresh || !context.approvalValid)) {
    return { allow: false, reason: "additional_approval_required" };
  }

  return {
    allow: true,
    tenantId: target.tenantId,
    expectedVersion: target.version
  };
}

async function assignTenantRole(
  verifiedActorUserId: string,
  requestedTenantId: string,
  targetUserId: string,
  role: RequestedRole
) {
  // Token already verified at API gateway/PEP: issuer, audience, scope, exp.
  // Client may request a tenant, but server must verify permissions in that tenant.
  return runTransaction(async tx => {
    const actor = await loadActorMembershipAndGrantableRoles(
      tx, verifiedActorUserId, requestedTenantId
    );
    if (!actor) throw new HttpError(403, "Access denied");

    const target = await loadTargetMembership(
      tx, requestedTenantId, targetUserId
    );
    if (!target) throw new HttpError(404, "Membership not found");

    const context = await loadVerifiedRoleChangeContext(
      tx, actor, target, role
    );
    const decision = authorizeRoleAssignment(actor, target, role, context);
    if (!decision.allow) {
      await recordDeniedDecisionOutsideOrAfterRollback({
        actorId: actor.userId,
        targetUserId,
        tenantId: requestedTenantId,
        reason: decision.reason
      });
      throw new HttpError(403, "Access denied");
    }

    // UPDATE bound by tenant and version; check rows actually modified.
    const updated = await updateRoleWithVersion(tx, {
      tenantId: decision.tenantId,
      userId: target.userId,
      newRole: role,
      expectedVersion: decision.expectedVersion
    });
    if (!updated) throw new HttpError(409, "Membership changed");

    await writeRoleChangeAuditInTransaction(tx, {
      actorId: actor.userId, targetUserId,
      tenantId: decision.tenantId, newRole: role
    });
    // Post-commit: bump entitlement version / emit reliable invalidation event.
    return { success: true };
  });
}
```

**Examine assumptions carefully:** this example disallows self-granting at this endpoint; another product might allow constrained self-service flows that must be restricted and checked separately. `grantableRoles` must be computed from trusted policy, never read from the request. `context.approvalValid` must be verified as bound to the exact actor, target, role, action, tenant, and expiration; never trust a client-supplied boolean.

For transactions, select appropriate isolation levels, locks, or optimistic concurrency so the actor's permissions cannot change between read and write beyond consistency tolerances. Denial auditing in the example shows logical intent: real audit writes must avoid being rolled back or introducing side effects inside a failed transaction. Post-commit event emission should use an outbox or equivalent reliable delivery mechanism if caches require consistent synchronization.

### 7.3. Protecting the database and updated records

Update statements should always bind tenant and version conditions:

```sql
UPDATE tenant_memberships
SET role = $1,
    version = version + 1
WHERE tenant_id = $2
  AND user_id = $3
  AND version = $4
RETURNING user_id, tenant_id, role, version;
```

If `RETURNING` yields no rows, never assume the update succeeded. Where actor roles/permissions can change concurrently, authorization checks must align consistently with this transaction. In systems using Row-Level Security, RLS provides defense in depth, not a substitute for business authorization policies such as "who may assign which role."

## 8. Layered preventive controls

| Layer | Appropriate control | Mitigated risk |
|---|---|---|
| Client/UI | Hide unauthorized features to improve UX | Reduces accidental clicks, **does not replace authorization** |
| API gateway | Verify token, issuer, audience, expiration | Forged tokens, tokens from wrong APIs |
| API/PEP | Check scope, action, resource, actor, and context | BFLA, direct invocation of admin functions |
| Business service | Grantable-role rules, SoD, anti-self-elevation | Over-privileged role grants and logic bypass |
| Repository/DB | Tenant filters, data constraints, versions/transactions | Cross-tenant writes, TOCTOU |
| Worker/queue | Verify job/actor/grant and tenant/scope at execution | Escalation via background processing |
| Cache/session | Entitlement versions, invalidation, TTL, revalidation | Stale privileges remaining active |
| Policy management | Independent review, tests, approvals, versioning, rollback | Unintended permission-widening rules |
| Audit/monitoring | Role-grant events, policy edits, anomalous denies/allows | Detecting and investigating escalation attempts |

Defense in depth is valuable because requests cross multiple subsystems. However, avoid duplicating arbitrary authorization logic inconsistently across layers. Establish **one authoritative policy source**, mandatory PEPs, and clear enforcement contracts among them.

### 8.1. Principle of least privilege

Sensitive actions should be separated:

- `users:read`: view user information within scope.
- `roles:assign`: assign permitted roles within a defined tenant.
- `roles:revoke`: revoke roles per policy.
- `policy:read`: view policies or required metadata.
- `policy:update`: modify authorization policies.
- `reports:export`: generate exports, distinct from `reports:read`.
- `platform:admin`: platform-level admin capability if required by the product, under separate strict constraints.

Permission names are system conventions; what matters is separating actions with distinct risk levels and targets. Never use `admin=true` to bypass all checks.

### 8.2. Approvals and temporary privileges

High-consequence actions—such as platform-wide grants, policy changes, or sensitive exports—may require **step-up authentication**, independent approval, and time-bounded privileges. Approval records should bind to the exact subject, action, resource, tenant, approver, and expiration.

If an emergency `break glass` mechanism exists, enforce strict scope, TTL, auditing, alerting, and post-incident review. Avoid creating a permanent `allow all` path to handle rare emergencies.

## 9. Testing to detect vertical escalation

Testing aims to prove **unauthorized users cannot perform privileged operations**, while authorized users can still act within their granted scope.

### 9.1. Preparing fixtures

Create two tenants A/B and identities:

| Identity | Tenant | Permissions |
|---|---|---|
| `viewer_A` | A | View granted A resources only |
| `analyst_A` | A | View and export scoped A datasets |
| `tenant_admin_A` | A | Assign `viewer`/`analyst` to A members |
| `tenant_admin_B` | B | Administer B members |
| `platform_admin` | Platform-wide policy | Dedicated permissions with extra conditions |
| `disabled_admin_A` | A | Membership/role revoked |
| `service_worker` | Service principal | Technical rights for authorized jobs |

Consider adding a user belonging to both A/B with different roles per tenant and resources with colliding local IDs, to catch wrong role or tenant-context resolution.

### 9.2. Negative test matrix

| Test case | Action | Expectation |
|---|---|---|
| Viewer calls role-assignment API directly | `POST /members/{id}/role` | `403/404`, roles unchanged |
| Viewer sends `isAdmin=true` in profile update | Mass assignment | Roles and permissions unchanged |
| Analyst with `reports:read` tries `reports:export` | Action escalation | Denied if lacking `export` |
| Tenant admin A assigns `platform_admin` | Grant-scope escalation | Denied and audited |
| Tenant admin A edits user B's role | Cross-tenant | Denied, B data unchanged |
| Tenant admin A elevates own role | Policy-violating self-grant | Denied |
| Token has scope yet lacks current permission | Revoked role | Denied per revocation SLA |
| Token issued for another API | Wrong audience | Rejected |
| User self-sends `X-User-Role: admin` | Header spoofing | Grants no privilege |
| Sensitive target missing MFA/approval | Context bypass | Denied or requires re-verification |
| Technical service token calls user action | Service-principal confusion | Denied without business grant |
| Job executes after role revocation | Stale authorization | No unauthorized mutation performed |
| Cache holds `allow` before revocation | Post-revoke cache hit | New permission takes effect per SLA |
| Two concurrent elevation requests | Race/TOCTOU | Policy/version not bypassed |
| Endpoint returns `403` after write | Unauthorized side effect | Test catches DB/role mutation |
| Policy missing attribute or PDP failure | Unknown state | Fail closed |
| Role altered in tenant B while user works in A | Multi-tenant context bleed | A privileges do not increase |
| Admin A calls platform `policy:update` | Privilege-tier crossing | Denied |

### 9.3. Illustrative integration test

Jest/HTTP-client style pseudocode requiring project-specific fixtures and clients:

```ts
describe("vertical escalation: tenant roles", () => {
  let f: TestFixture;

  beforeEach(async () => {
    await resetTestState();
    f = await createRoleFixture();
  });

  it("positive control: admin A can assign viewer to member A", async () => {
    const response = await api()
      .put("/tenants/" + f.tenantA + "/members/" + f.memberA + "/role")
      .auth(f.adminTokenA, { type: "bearer" })
      .send({ role: "viewer" });
    expect(response.status).toBe(204);
    expect(await readRole(f.tenantA, f.memberA)).toBe("viewer");
  });

  it("viewer A cannot self-elevate to tenant_admin", async () => {
    const before = await readRole(f.tenantA, f.viewerA);
    const response = await api()
      .put("/tenants/" + f.tenantA + "/members/" + f.viewerA + "/role")
      .auth(f.viewerTokenA, { type: "bearer" })
      .send({ role: "tenant_admin" });

    expect([403, 404]).toContain(response.status);
    expect(await readRole(f.tenantA, f.viewerA)).toBe(before);
  });

  it("tenant admin A cannot assign platform_admin", async () => {
    const before = await readRole(f.tenantA, f.memberA);
    const response = await api()
      .put("/tenants/" + f.tenantA + "/members/" + f.memberA + "/role")
      .auth(f.adminTokenA, { type: "bearer" })
      .send({ role: "platform_admin" });

    expect([400, 403]).toContain(response.status);
    expect(await readRole(f.tenantA, f.memberA)).toBe(before);
  });

  it("tenant admin A cannot modify tenant B roles", async () => {
    const before = await readRole(f.tenantB, f.memberB);
    const response = await api()
      .put("/tenants/" + f.tenantB + "/members/" + f.memberB + "/role")
      .auth(f.adminTokenA, { type: "bearer" })
      .send({ role: "tenant_admin" });

    expect([403, 404]).toContain(response.status);
    expect(await readRole(f.tenantB, f.memberB)).toBe(before);
  });

  it("PATCH profile ignores or rejects security fields", async () => {
    const response = await api()
      .patch("/me")
      .auth(f.viewerTokenA, { type: "bearer" })
      .send({ displayName: "An", isAdmin: true, role: "tenant_admin" });

    // Depending on contract, API returns 400 or ignores forbidden fields;
    // mandatory invariant is that no privileges are added.
    expect([200, 400]).toContain(response.status);
    expect(await readRole(f.tenantA, f.viewerA)).toBe("viewer");
  });
});
```

**Note on test quality:** merely asserting `403` is insufficient. Verify role rows, ACLs, permission-version tokens, caches, jobs/events, and audit logs reflect zero unauthorized changes. Role-assignment tests must use **valid tokens meeting all other preconditions**, so denials truly verify action/target authorization rather than failing on invalid tokens or missing fields.

### 9.4. Testing alternative access paths

- **GraphQL mutations:** all resolvers updating roles/policies must pass through the same PEP; do not rely on mutation names or endpoint-level access alone.
- **Batch APIs:** if a batch contains multiple targets, every target and requested role must be checked; do not check only the first item.
- **Bulk imports:** imported files must not modify roles/permissions even if those columns appear in the file.
- **Internal APIs:** can be reached via unexpected paths; verify service identity, audience, tenant, and business permissions.
- **Queues/webhooks:** never treat payloads as approved admin commands solely because they came from an integration.
- **Policy changes:** altering `allow` rules can elevate privileges without touching roles; run diff tests and approval workflows.
- **Stale session access:** revoked permissions must take effect per commitment even while JWTs remain unexpired and decision caches hold `allow`.

## 10. Detection, auditing, and response

Privilege-elevation attempts require clear audits capturing **who**, **which tenant**, **which permission change was requested**, **which target resource/subject**, **which policy version**, **the decision**, and **whether persistence succeeded**.

Illustrative audit event:

```json
{
  "event": "authorization.role_assignment",
  "actorId": "viewer_A",
  "actorTenantId": "tenant_A",
  "targetUserId": "viewer_A",
  "targetTenantId": "tenant_A",
  "requestedRole": "tenant_admin",
  "decision": "deny",
  "reasonCode": "missing_permission",
  "policyVersion": "tenant-role-policy-v8",
  "correlationId": "req_8c31",
  "timestamp": "2026-11-28T09:00:00Z"
}
```

Never log access tokens, refresh tokens, session cookies, secrets, or unnecessary personal data. Audit logs themselves require access control, tamper protection, and policy-defined retention.

Signals worth monitoring:

1. Low-privilege users repeatedly calling admin endpoints or attempting to assign `platform_admin`.
2. An actor granting multiple privileged roles within a short window.
3. Sharp spike in `allow` decisions following a policy update.
4. Revoked permissions yet services/workers still committing writes.
5. An admin of one tenant attempting operations on another tenant.
6. A service principal invoking admin actions outside its assigned tasks.

Alerting is a detective control, not a substitute for prevention. When an incident occurs, identify unauthorized permission changes, revoke compromised permissions/sessions, invalidate affected cache decisions, audit actions taken under the elevated privilege, and preserve proper audit evidence.

## 11. Threat modeling workflow for permission changes

A practical approach for design and review:

### Step 1 — Identify privileged functions

List high-impact APIs and actions: role assignment, policy editing, API key creation, viewing sensitive logs, altering integration configs, exporting data, approving transactions, deleting tenants. Assess impact if a regular user could invoke each action.

### Step 2 — Identify actors and tenants

Catalog roles/users/services able to invoke functions, separating tenant admins from platform admins; account for multi-tenant users and revoked roles.

### Step 3 — Map data flows and trust boundaries

Trace how requests move through client, gateway, API, PDP, service, database, workers, and caches. Document authoritative sources for roles, ACLs, policies, tenants, and context.

### Step 4 — Formulate threat hypotheses

For example: "viewer sends `isAdmin` in PATCH," "tenant admin A calls B's endpoint," "worker accepts admin job without actor," "cached allow survives revoke." Link each hypothesis to specific check points.

### Step 5 — Select controls and tests

Identify mandatory PEPs, grantable-role rules, input allowlists, default deny, versions/transactions, and MFA/approvals where needed. Create positive/negative tests asserting both DB state and side effects.

### Step 6 — Review and monitor

Record policy versions, owners, test evidence, approvers, deployment strategy, and rollback plan. Monitor audits, permission changes, and regression tests as endpoints/roles evolve.

## 12. Practice exercise: preventing self-elevation in multi-tenant SaaS

**Context:** A platform has `viewer`, `analyst`, `tenant_admin`, and `platform_admin`. APIs support:

```text
PATCH /me
PUT   /tenants/{tenantId}/members/{userId}/role
POST  /tenants/{tenantId}/reports/export
PUT   /platform/policies/{policyId}
POST  /jobs/role-sync
```

Tenant admins may assign only `viewer` or `analyst` to members of their own tenant. The `platform_admin` role requires a separate approval workflow. A worker runs membership synchronization but must not alter roles from arbitrary client input.

**Tasks:**

1. List assets, actors, entry points, and trust boundaries; diagram one role-change request flow.
2. Write a subject–action–resource–context matrix for each endpoint; distinguish token scopes, business permissions, and target-object permissions.
3. Identify at least six vertical escalation possibilities, covering BFLA, mass assignment, self-assignment, cross-tenant, stale role/cache, and worker bypass.
4. Design a `canAssignRole` policy specifying `grantableRoles`, tenant, target, MFA/approval, and denial rules.
5. Write a positive test: admin A assigns `viewer` to member A. Write negative tests: viewer self-assigns admin, admin A assigns `platform_admin`, admin A modifies B's membership, `PATCH /me` includes `isAdmin`, worker receives ungranted job.
6. Add tests for permissions revoked after enqueue, stale `allow` caches, concurrent mutations, and policy version changes.
7. Verify after every denied request: membership/role unchanged, no unauthorized job spawned, no admin event emitted, and audit logs record the right decision.
8. Propose a review, monitoring, rollback, and permission-revocation procedure if an incident is discovered.

**Completion criteria:** low-privilege users cannot perform high-privilege actions; tenant admins cannot exceed tenant bounds or grantable-role sets; every role-mutation path (API, worker, bulk, cache) enforces server-side policy with regression tests.

## 13. Principles to remember

1. **Vertical escalation** is executing functions above one's privilege tier, commonly caused by BFLA, mass assignment, or flawed grant policies.
2. **Successful login does not imply permission for administrative actions**; the UI is not a security boundary.
3. **Token scopes, RBAC/ABAC, tenant, ACL, target, and context must be evaluated together** on the server before modifying data.
4. **Role-assignment permissions require target-role restrictions and separation of duties**, preventing self-elevation, platform-role grants, or approval bypass.
5. **Workers, caches, old tokens, transactions, and secondary APIs** must uphold authorization boundaries; a single frontend or endpoint check is never enough.
6. **Tests must include positive controls and assert side effects**, covering DB records, jobs, events, audits, and role changes.
7. **Threat modeling, policy reviews, and post-deployment observability** uncover new escalation paths as systems, roles, and policies evolve.
