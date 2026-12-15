# Function-Level Checked: Production Checklist for Confirming Function-Level Authorization

## 1. What Does “Function-Level Checked” Mean?

A system may verify tokens accurately, isolate tenants in the database, and hide admin buttons in the UI, yet still suffer from **Broken Function Level Authorization (BFLA)**: a logged-in user directly invokes a function they lack permission to perform. For example, a `viewer` account sends `POST /invoices/{id}/approve`, `DELETE /documents/{id}`, or `PATCH /tenants/{id}/members/{id}/role`, and the server still executes it because the endpoint only uses `requireAuthenticated`.

In the **Production Checklist** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, **“Function-level checked”** is not a gut-feel checkbox. It is an **evidence-backed release criterion**: every sensitive business action has an explicit authorization policy, execution paths genuinely block unauthorized access, allow/deny cases have been tested, and remaining risks have an owner.

The evaluation model remains **subject, action, resource, and context**. RBAC typically defines permissions by role; ABAC adds conditions such as tenant, MFA, transaction state, or time; object-level authorization determines whether the subject has permission on a **specific object**. Function checks are a separate layer and **do not replace** object-level and tenant checks.

Lesson goal: learn how to build a function inventory, standardize permissions, identify PEP/PDP locations, design a test matrix, gather evidence, and make a **GO / NO-GO** decision before putting the system into production.

## 2. Distinguishing Function, Object, Authentication, and Tenant Scope

| Question | Check | Typical Mistake |
|---|---|---|
| **Who is calling?** | Authentication: are token/session and workload identity valid? | Treating `authenticated=true` as permission to call any API. |
| **Allowed to perform the function?** | **Function-level authorization:** is the action/permission granted given subject and context? | Viewer calls approval API even though UI hides the button. |
| **Permitted on this object?** | Object-level authorization: owner, ACL, relationship, classification | Editor modifies someone else's document by swapping IDs. |
| **Within which scope?** | Tenant/project/organization boundary | Tenant A admin manages tenant B users. |
| **Still allowed under current conditions?** | ABAC: resource state, MFA, time, separation of duties | Approver self-approves a transaction they created, or approves a locked invoice. |

**BFLA** primarily involves being wrong about which functions can be called; **BOLA/IDOR** primarily involves being wrong about permissions on the targeted object. They can co-occur: an API missing `report:export` permission **and** missing a report tenant check. Passing a BOLA test does not prove all functions are protected; passing an RBAC route test does not prove no cross-tenant data leak exists.

Principle for release: permissions are checked on the **server** by business action, not relying on menus, frontend routing, HTTP methods, URL names, or endpoint “secrecy”. If no valid allow rule exists, default to **DENY**; if policy cannot be evaluated, **ERROR/INDETERMINATE must fail closed** at the PEP.

## 3. First, Inventory All Functions That Actually Exist

Before asking “is middleware in place?”, list **every path capable of triggering the same operation**. An approval function might exist in REST, GraphQL, gRPC, workers, admin CLIs, and scheduled jobs. Checking only the most common path is insufficient.

| Entry point | Business Action | Permission to Check | PEP Enforcement Point | Minimum Evidence |
|---|---|---|---|---|
| `GET /documents/{id}` | View document | `document:read` + object/tenant | Document service/repository | Cross-owner/cross-tenant negative tests. |
| `PATCH /documents/{id}` | Edit document | `document:update` + state/ACL | Document service | Test viewer cannot edit and causes no side effects. |
| `POST /invoices/{id}/approve` | Approve invoice | `invoice:approve` + SoD | Billing service | Viewer blocked; properly scoped approver succeeds. |
| `POST /reports/{id}/exports` | Export report | `report:export` + data scope | API and export worker | No unauthorized CSV created; download also checked. |
| `PATCH /tenants/{t}/members/{u}/role` | Assign role | `tenant:role:assign` + grant constraints | Membership service | Block self-escalation and cross-tenant admins. |
| `POST /policies/{id}/activate` | Activate policy | `policy:activate` + approval | Policy management API | Ordinary developers cannot activate policies. |
| GraphQL `approveInvoice` | Same approval function | `invoice:approve` | Shared resolver or service | Cannot bypass via mutation. |
| Worker receiving `ExportRequested` | Execute export | Actor/delegation policy + `report:export` | Worker before DB read | Forged messages or revoked permissions are blocked. |
| Admin CLI/gRPC | Privileged operations | Permission matching actual behavior | Shared handler/service | Service accounts do not implicitly have full power. |

In a real project, the inventory should also record **route/method/operation ID, owner, sensitivity, resource type, tenant scope, identity source, policy ID/version, test IDs, and exceptions**. Look for legacy API versions, bulk endpoints, file downloads, search, WebSocket messages, scheduled tasks, internal dashboards, and still-enabled feature flags. Never assume all functions are known just from a list of UI screens.

### How to Review Coverage

```mermaid
flowchart LR
  I[Function and entrypoint inventory] --> M[Mapping operation → action]
  M --> P[Policy: RBAC / ABAC / tenant / object]
  P --> E[PEP at each execution path]
  E --> T[Positive + negative + side-effect tests]
  T --> V[Audit, evidence, and owners]
  V --> G{Passes release gate?}
  G -->|Passes| A[Approved GO]
  G -->|Fails| B[NO-GO / fix and retest]
```

An inventory with rows saying **“PEP: unclear”**, **“policy: inherited admin”**, or **“negative test: none”** represents unfinished work and must not be marked as passing the release gate.

## 4. Defining Permissions by Business Behavior

Do not map every `GET` to `read` or every `POST` to `write`: `POST /invoices/{id}/approve`, `POST /users/{id}/reset-mfa`, and `POST /reports/export` carry different risks. You need a **consistent action naming scheme** tied to the function and approved by the policy owner.

**Illustrative** RBAC matrix for a multi-tenant SaaS:

| Role in Active Tenant | `document:read` | `document:update` | `invoice:approve` | `tenant:role:assign` | `policy:activate` |
|---|---|---|---|---|---|
| `viewer` | Yes if object permits | No | No | No | No |
| `editor` | Yes if object permits | Yes if object/context permits | No | No | No |
| `approver` | Per separate permission | Per separate permission | Yes if invoice/context fits | No | No |
| `tenant-admin` | Per policy | Per policy | Not by default | Yes within tenant for grantable roles | Not by default |
| `policy-operator` with approval | Per other roles | Per other roles | Not by default | Not by default | Yes per scope and approval process |

Do not treat this table as a universal default for every company. Business owners must finalize **actual privilege levels**. In particular, role-granting permissions must constrain the **target role**, never implicitly letting `tenant-admin` grant every role, and policy-activation permission must not be inferred from ordinary configuration-editing permissions.

### Decision Matrix for Role Assignment Action

Suppose product rules state: only a verified `tenant-admin` in the **same tenant** may assign roles from an allowlist; no self-escalation; privileged roles require MFA level 2; target membership is active.

| Case | Caller / Request | Expected |
|---|---|---|
| F1 | Tenant admin A assigns `viewer` to member A | `ALLOW` if other conditions are valid. |
| F2 | Viewer A assigns `editor` to member A | `DENY: FUNCTION_PERMISSION_MISSING`. |
| F3 | Admin A assigns role to tenant B member | `DENY: TENANT_MISMATCH`. |
| F4 | Admin A attempts to self-assign a higher-privilege role | `DENY: SELF_ESCALATION`. |
| F5 | Admin A assigns role outside approved allowlist | `DENY: ROLE_NOT_GRANTABLE`. |
| F6 | Admin A lacks required MFA for sensitive role | `DENY: MFA_REQUIRED`. |
| F7 | Admin A changes role for a locked/inactive member | `DENY: TARGET_INACTIVE` per example policy. |
| F8 | Entitlement store times out | `ERROR`, PEP blocks; membership unmodified. |
| F9 | Policy valid, but permission was revoked right before update | Unauthorized change does not complete; check consistency/TOCTOU. |

Derive expectations from an **approved specification**, rather than computing expected results using the exact expression in the code under test. For each `DENY` case, keep other conditions valid to verify that specific guard works.

## 5. Trusted Provenance of Subject, Action, Resource, and Context

An endpoint with a permission check that pulls permission data from the client can still suffer from BFLA.

| Input | Safer Source | Must Not Be Trusted Directly |
|---|---|---|
| `subject.id` | Principal from verified token/session or workload identity | `userId` in body, client-sent `X-User-Id`. |
| `subject.roles` | Entitlement/role resolver for exact tenant, version, and validity | `role=admin`, `canApprove=true` from frontend. |
| `action` | Operation determined by service/handler | User-selected `action` field used to game policy. |
| `resource.owner/tenant/status` | Trusted repository / authorization data store | Self-declared owner or tenant in request without verification. |
| `context.mfa/approval` | Authentication/session assurance, workflow control plane | `mfaPassed=true`, `approved=true` from JSON. |
| `active tenant` | Tenant whose membership/delegation is verified for principal | `?tenantId=...` treated as authority. |

In server-to-server calls, a token with valid **issuer, audience, token type, and scope** must still be accompanied by function-level checks. A service account allowed to call the billing API does not automatically have permission to approve every invoice for every user. If a service acts on a requester's behalf, both the **actor** and **delegated permissions** must be verified to avoid *confused deputy* flaws.

## 6. PEP Must Block Before Any Side Effects

Do not merely grep for `authorize(...)` in code; read the **complete execution path** from entry point to side effects. A policy evaluator returning `DENY` has no value if the handler still calls `repository.update`, emits events, or creates files afterward.

```mermaid
flowchart TD
  Q[Request / job / mutation] --> A[Authentication + trusted principal]
  A --> R[Load trusted target resource + tenant]
  R --> P[PEP calls PDP with subject/action/resource/context]
  P --> C{Decision}
  C -->|ALLOW| U[Repository: check current state / transaction]
  C -->|DENY| D[Block - no side effects]
  C -->|ERROR / unknown| F[Fail closed - log error]
  U --> O[Execute function + audit outcome]
```

**Fail closed** means not executing the action unless permission has been proven. A `DENY` due to missing permission differs from an `ERROR` due to PDP/entitlement store failure; the API may map them to `403`/`404` or `503` per contract, but in both cases no data modification occurs.

Do not assume edge middleware checks are sufficient if service methods are also invoked by workers, GraphQL, gRPC, or test-only admin endpoints. Place the PEP at a shared business entrypoint or protect every execution path independently; never use `skipAuthorization=true` as an unruled shortcut.

## 7. Code Pattern: Role Assignment Function with Function-Level Check

The following TypeScript snippet is an **architectural example**, not a standalone library. It illustrates where to evaluate and enforce policies without assuming client data grants permission. Adapters `membershipRepository`, `policyEngine`, `authorizationAudit`, and exceptions must be implemented and tested separately.

```ts
type VerifiedPrincipal = {
  subjectId: string;
  activeTenantId: string;
  mfaLevel: number;
};

type TargetMembership = {
  subjectId: string;
  tenantId: string;
  role: string;
  active: boolean;
  authzVersion: number;
};

type Decision = {
  effect: "ALLOW" | "DENY" | "ERROR";
  reasonCode: string;
  policyVersion: string;
};

async function assignTenantRole(input: {
  principal: VerifiedPrincipal;
  targetUserId: string;      // ID from route, grants no permission
  newRole: string;           // client value, must be evaluated by policy
  requestId: string;
}) {
  const target: TargetMembership | null =
    await membershipRepository.getTrustedSnapshot(input.targetUserId);
  if (!target) throw new NotFoundError();

  let decision: Decision;
  try {
    decision = await policyEngine.evaluate({
      subject: input.principal,
      action: "tenant:role:assign", // server-assigned by operation
      resource: {
        type: "tenant-membership",
        subjectId: target.subjectId,
        tenantId: target.tenantId,
        currentRole: target.role,
        active: target.active
      },
      context: {
        requestedRole: input.newRole,
        mfaLevel: input.principal.mfaLevel,
        isSelfChange: input.principal.subjectId === target.subjectId
      }
    });
  } catch {
    decision = {
      effect: "ERROR",
      reasonCode: "AUTHORIZATION_UNAVAILABLE",
      policyVersion: "unknown"
    };
  }

  await authorizationAudit.recordDecision({
    requestId: input.requestId,
    actorId: input.principal.subjectId,
    action: "tenant:role:assign",
    tenantId: target.tenantId,
    targetId: target.subjectId,
    requestedRole: input.newRole,
    effect: decision.effect,
    reasonCode: decision.reasonCode,
    policyVersion: decision.policyVersion
  });

  // PEP blocks before write operations or emitting events.
  if (decision.effect === "ERROR") throw new ServiceUnavailableError();
  if (decision.effect !== "ALLOW") throw new ForbiddenError();

  // Repository executes inside a transaction with tenant/version predicates
  // and re-verifies actor permission remains valid per policy/contract.
  const changed = await membershipRepository.assignRoleAtomically({
    actorId: input.principal.subjectId,
    verifiedActorTenantId: input.principal.activeTenantId,
    targetUserId: target.subjectId,
    targetTenantId: target.tenantId,
    expectedTargetVersion: target.authzVersion,
    requestedRole: input.newRole,
    requiredPermission: "tenant:role:assign"
  });
  if (!changed) throw new ConflictOrForbiddenError();
  return changed;
}
```

To be safe, `policyEngine.evaluate` must genuinely check **tenant permission, target role, self-escalation, MFA, target state, and explicit deny** per specification. `assignRoleAtomically` must re-verify dynamic actor/target conditions per the chosen consistency mechanism; merely naming a method `Atomically` or passing `requiredPermission` **has no security value** if the database still executes an unconditional `UPDATE`. If the update emits an event, use a transaction/outbox or equivalent mechanism so success signals are never emitted before commit.

A DB-layer control protecting against races on the target:

```sql
UPDATE tenant_memberships
SET role = :new_role, authz_version = authz_version + 1
WHERE tenant_id = :verified_tenant_id
  AND subject_id = :target_user_id
  AND active = TRUE
  AND authz_version = :expected_authz_version;
```

The SQL above **does not by itself check** the actor's role-granting permission; it is only a state/resource guard. The actor's permission must be bound within the transaction, or a verified consistency/authorization pattern used. This is a key lesson of the production checklist: **action permissions and object/tenant predicates must both hold**, and neither substitutes for the other.

## 8. Mandatory Test Suite: Allowed, Denied, and System Errors

A trustworthy gate needs both **policy unit tests** and **integration tests on real endpoints**. Unit tests verify decision logic; integration tests verify the entrypoint invokes the PEP and produces no side effects after denial.

| Group | Example Case | Mandatory Evidence |
|---|---|---|
| Positive | Admin in right tenant assigns allowed role | `ALLOW`, DB updates accurately, audit exists. |
| Function negative | Viewer calls `tenant:role:assign` | `DENY`; membership unchanged. |
| Action escalation | Editor calls `document:delete` when only `update` allowed | `DENY`; data not deleted. |
| Privilege escalation | Admin self-assigns privileged role or grants role outside allowlist | `DENY`; no new role/entitlement created. |
| Tenant negative | Admin A assigns role for user B | `DENY`; tenant B data untouched. |
| Object negative | User has action but picks resource outside ACL/owner | `DENY`; resource neither exposed nor modified. |
| ABAC negative | Low MFA, locked resource, unapproved workflow | `DENY`; no side effects. |
| Missing context | Role resolver timeout, missing resource metadata | `ERROR`/fail closed; no events emitted. |
| Alternate entrypoint | GraphQL/gRPC/worker invokes same business method | Same function-level and object/tenant controls. |
| Legacy/feature flag | Older API version, alternate HTTP method, bulk endpoint | No bypass when UI hides or feature is off. |
| Revoke/race | Role revoked before commit; target status changes | Unauthorized transaction fails to complete per contract. |
| Cache | Cached `ALLOW` before role/policy change | Cache invalidation/versioning meets revocation requirements. |

### Test Policy Against Matrix, Not Implementation

Hypothetical Vitest example assuming `evaluateRoleAssignment` is implemented per agreed policy:

```ts
import { describe, expect, it } from "vitest";
import { evaluateRoleAssignment } from "./role-assignment-policy";

function validRequest() {
  return {
    subject: {
      id: "admin-A", tenantId: "tenant-A",
      role: "tenant-admin", mfaLevel: 2
    },
    action: "tenant:role:assign",
    resource: {
      targetId: "member-A", tenantId: "tenant-A", active: true
    },
    context: { requestedRole: "viewer" }
  };
}

describe("tenant:role:assign", () => {
  it("ALLOWs admin in right tenant with grantable role", () => {
    expect(evaluateRoleAssignment(validRequest()).effect).toBe("ALLOW");
  });

  it("DENYs when lacking function permission", () => {
    const req = validRequest();
    req.subject.role = "viewer";
    expect(evaluateRoleAssignment(req).effect).toBe("DENY");
  });

  it("DENYs when resource belongs to another tenant", () => {
    const req = validRequest();
    req.resource.tenantId = "tenant-B";
    expect(evaluateRoleAssignment(req).effect).toBe("DENY");
  });

  it("DENYs when caller self-escalates", () => {
    const req = validRequest();
    req.resource.targetId = "admin-A";
    req.context.requestedRole = "tenant-owner";
    expect(evaluateRoleAssignment(req).effect).toBe("DENY");
  });

  it("DENYs when a different action is sent to this policy", () => {
    const req = validRequest();
    req.action = "policy:activate";
    expect(evaluateRoleAssignment(req).effect).toBe("DENY");
  });
});
```

This is a **directional test template**, not standalone runnable code without a real evaluator. In real testing, add cases for `ERROR`, `unknown`, explicit deny, role/tenant scope, and all MFA/approval boundaries per policy. Expectations must not be generated by repeating the `evaluateRoleAssignment` algorithm, as test and code could share the same bug.

### Integration Tests Must Verify Side Effects

```ts
// app, testTokens, seedMembership, testDb, testOutbox are hypothetical fixtures.
it("viewer cannot assign role even via direct API call", async () => {
  const member = await seedMembership({
    tenantId: "tenant-A", subjectId: "member-A", role: "viewer"
  });

  const response = await request(app)
    .patch(`/api/tenants/tenant-A/members/${member.subjectId}/role`)
    .set("Authorization", `Bearer ${testTokens.viewerTenantA}`)
    .send({ role: "tenant-admin" });

  expect(response.status).toBe(403);
  expect((await testDb.getMembership(member.subjectId, "tenant-A")).role)
    .toBe("viewer");
  expect(await testOutbox.countRoleChanged(member.subjectId)).toBe(0);
});
```

Illustrative test code uses the Supertest framework and omits full imports/setup. In a real system, check **DB, outbox, events, files, audits, and downstream service impacts** where relevant. An API returning `403` after already updating the role or emitting `RoleChanged` is still a production vulnerability.

## 9. Special Bypass Paths to Review Before GO

### 9.1. Bulk, Search, Export, and Download

`POST /documents/bulk-delete` must not check permission on one document and delete the entire list; check each object or the whole set via an equivalent policy, defining partial-success contracts. `report:export` and `audit:export` are **separate actions**, not inferred from `read`; results must be filtered by tenant and object permissions. Permission to download the export file must be rechecked at the download endpoint or via a capability with clear scope, expiration, and revocation conditions.

### 9.2. Async Jobs and Service-to-Service

A worker holding strong technical credentials does not mean the user creating the job can invoke any function. Jobs must bind requester, actor/workload, action, tenant, resource, effective timestamp, and trusted origin. For sensitive functions, re-verify permissions when the worker runs; never trust an `authorized=true` boolean in an unprotected message. A token from API A calling API B needs appropriate issuer/audience/scope—never trust “internal” as blanket permission.

### 9.3. Admin and IAM/Policy Management

Operations like `role:grant`, `policy:activate`, `secret:read`, `audit:delete` require distinct actions, separation of duties, and approvals where needed. An admin in tenant A must not automatically have privileges in tenant B. Disallow callers from altering their own role/ACL if doing so bypasses escalation processes; test **target role permissions** and indirect privilege-granting paths.

### 9.4. GraphQL, gRPC, WebSocket, and Legacy Endpoints

For GraphQL, protect the **mutation/resolver/field** performing the action, not only HTTP `/graphql`. For WebSocket, handshake authentication does not replace authorization on each command/resource. For gRPC or CLI, check the method/action and caller workload. Disabling a frontend button or toggling a feature flag does not prove a legacy endpoint is blocked.

## 10. Static Review Checks and CI/CD Release Gates

No static tool proves 100% of endpoints have correct permissions. However, omissions can be reduced with a **route-to-action registry**, linters or tests generated from the inventory, and an approval process for behavioral changes.

An **illustrative** YAML manifest for reviewers to cross-check (not a mandatory format):

```yaml
functions:
  - id: membership.assign_role
    entrypoints:
      - "PATCH /api/tenants/{tenant}/members/{user}/role"
      - "GraphQL mutation assignTenantRole"
    action: tenant:role:assign
    owner: identity-team
    policy_id: membership.assign_role
    resource_type: tenant-membership
    enforcement: MembershipService.assignTenantRole
    risk: high
    tests:
      - ROLE-ALLOW-01
      - ROLE-DENY-02
      - ROLE-TENANT-03
      - ROLE-ESCALATION-04
      - ROLE-FAILCLOSED-05
    last_reviewed_policy_version: v4
```

A CI pipeline can verify: whether new sensitive functions have an action mapping; whether handlers use the proper enforcement facade; whether policy versions have regression tests; whether negative tests run against the real endpoint; and whether reviewers inspected `DENY → ALLOW` changes. For functions reachable via multiple paths, **omitting any entrypoint from the inventory** must be treated as a gap to resolve, not self-marked as pass.

During policy rollout, shadow evaluation/canary can compare `ALLOW/DENY`, but shadow results **must not be used to grant permissions** prior to approval. Rolling back to an older policy can reopen previously revoked permissions; assess risks first instead of treating rollback as a default availability rescue.

## 11. Audit and Observability: Proving PEP Actually Blocks

Auditing does not replace enforcement, but provides traceable evidence. Log **caller/actor, action, resource, tenant, decision, reason code, policy version, PEP point, request/trace ID, and enforcement result**. Never log raw JWTs, API keys, session cookies, or payloads containing secrets.

```json
{
  "event_type": "AUTHORIZATION_DECISION",
  "request_id": "req-481",
  "subject_id": "viewer-A",
  "action": "tenant:role:assign",
  "resource": {
    "type": "tenant-membership",
    "tenant_id": "tenant-A",
    "subject_id": "member-A"
  },
  "policy": { "id": "membership.assign_role", "version": "v4" },
  "decision": "DENY",
  "reason_code": "FUNCTION_PERMISSION_MISSING",
  "pep": "MembershipService.assignTenantRole",
  "enforcement_result": "BLOCKED"
}
```

Distinguish `DENY` due to unmet permissions from `ERROR` due to policy/entitlement lookup failure. If a release causes a sudden spike in `DENY` or `ERROR`, the policy might be faulty, user behavior shifted, or an older client is calling a revoked function. Investigate using audit + request logs + DB/event evidence; do not assume every `DENY` is an attack.

For cached permissions, store `policy_version`, `entitlement_version`, and `resource_authz_version` where needed to detect stale `ALLOW`s. Monitor lag when revoking roles/ACLs and PEPs still running older policies. Functions requiring immediate revocation cannot rely on unbounded cached allows or indefinite LKG.

## 12. Evidence Package to Confirm “Checked”

Before sign-off, the development team should attach traceable evidence:

| Evidence | What It Proves | Suggested Owner |
|---|---|---|
| Function/entrypoint inventory and action mapping | No missed routes, mutations, workers, admin APIs | Tech lead / API owner |
| Confirmed permission/decision matrix | Role, tenant, object, and ABAC permissions match business intent | Business/policy owner |
| PR diffs and PEP/PDP placement | Permission checks execute before any side effects | Developer / reviewer |
| Policy unit test results | Allow/deny/error rules, default deny, boundaries | Developer |
| Integration/security test results | Endpoints genuinely block and data remains unchanged after denial | QA/security engineer |
| Cross-tenant and privilege escalation tests | Roles stay within scope, no self-elevation | Security champion |
| Secondary path and background job tests | GraphQL/gRPC/workers/search/exports cannot bypass | Service/platform owner |
| Audit/caching/rollback plan | Detects risks when permissions change post-deploy | SRE/platform/policy owner |
| Approved exceptions with deadlines | Residual risks are transparent and accountable | Risk owner/security |

Do not submit documents containing tokens, secrets, or production data as evidence. Logs/test reports must also be access-controlled and retained appropriately. A checked box **without evidence** must be treated as unverified, especially for privileged actions.

## 13. GO / NO-GO Criteria for Function-Level Authorization

**GO** only when at least the following conditions are confirmed for the release scope:

1. Inventory of all sensitive actions/entry points in change scope has been reviewed by owners.
2. Every operation has an explicit action permission, approved by the policy owner, with a PEP at the server or appropriate service layer.
3. RBAC is tenant-scoped, ABAC uses valid context, object/target-role permissions are not skipped, and default deny works.
4. Unit + integration tests include **ALLOW, DENY, ERROR**, cross-tenant, self-escalation, alternate paths, and side-effect assertions.
5. Policy/entitlement/ACL caches do not issue stale `ALLOW`s outside contract; policy version changes have regression tests.
6. Decision and enforcement audits are traceable without leaking secrets; monitoring and rollback/mitigation have owners.
7. No unresolved severe function-level vulnerabilities remain marked complete. Exceptions if permitted by governance must have **explicit** risk acceptance, scope, deadline, and mitigations—never used to legitimize uncontrolled dangerous access.

**NO-GO** when a privileged endpoint uses only `requireLogin`, fails to check role by tenant, lets normal users assign higher roles, still writes DB/emits events on `DENY`, has a worker bypass path, or has a PEP that fails open on PDP timeout. An untested case does not necessarily prove a vulnerability, yet lacks sufficient evidence to claim the checklist passed; additional testing/assessment is required before confirming.

### Governance Contract and Sign-Off Responsibilities

The tech lead confirms inventory and code paths, policy/business owner confirms the permission model, QA/security reviewer confirms negative tests and risk scope, and SRE/platform confirms cache/freshness/monitoring where applicable. The release owner decides based on **real evidence**, not merely a single group claiming “authorization is enough”.

## 14. Practice Exercise: Detecting an Improperly Checked Checklist

A project about to deploy has three features:

```text
1. POST /reports/{id}/export
   - Frontend only shows the button for the reporter role.
   - Backend checks only session; worker receives reportId and tenantId from job.

2. PATCH /tenants/{tenant}/members/{user}/role
   - API checks caller has tenant-admin role without cross-checking tenant.
   - User can specify any target role, including tenant-owner.

3. POST /invoices/{id}/approve
   - API has invoice:approve policy by tenant, object, workflow.
   - GraphQL mutation approveInvoice calls repository directly.
```

The team reports: “Function-level checked: YES, because the API has `requireLogin`, several routes have `requireRole`, and the frontend hid inappropriate features.”

**Task:** identify each vulnerability, design the three most critical negative tests, and make a release decision. What evidence is required to change `NO-GO` to `GO`?

**Reference Answer:**

- `report:export` has **BFLA** and potentially **BOLA/cross-tenant** or confused deputy: ordinary users call the API directly, and the worker uses broad privileges to export data by unverified ID. Test viewer cannot export; user A cannot export B's report; worker creates neither CSV nor download link when denied.
- `tenant:role:assign` lacks tenant/role-grant constraints: admin A can modify tenant B memberships and self-elevate to tenant-owner. Test cross-tenant, self-escalation, unallowlisted target roles, and unchanged database.
- `invoice:approve` has a **GraphQL PEP bypass**. Test calling the mutation as a viewer, check DB/outbox, and restore enforcement in the shared service or proper resolver.
- **Decision: NO-GO** until all entry points have policy/function guards, unit/integration test evidence, and verified absence of unauthorized side effects. `requireLogin`, hiding UI buttons, and tenant-unaware role checks **are insufficient evidence**.

## 15. Practical Checklist for PR/Release Reviews

```markdown
### Production authorization — function-level
- [ ] Inventoried all operations and entry points (REST, GraphQL, RPC, job, CLI).
- [ ] Every sensitive operation is mapped to a business action/permission.
- [ ] Policy owner approved the role/action/tenant matrix and ABAC conditions.
- [ ] Principal/tenant/roles come from trusted sources; client cannot self-grant permissions.
- [ ] Server-side PEP blocks DENY/ERROR before DB, events, jobs, and exports.
- [ ] Checked both function permissions and object/target and tenant permissions.
- [ ] Checked self-escalation, high-role grants, SoD, and MFA where needed.
- [ ] Tested secondary paths: bulk/search/export/download/worker/legacy API.
- [ ] Unit tests and negative/positive integration tests ran and passed.
- [ ] On DENY/ERROR, DB, outbox, files, and other side effects remain unchanged.
- [ ] Tested policy/role revocation, cache freshness, and TOCTOU appropriately.
- [ ] Audit has reason/version/PEP, log access controls, and monitoring plan.
- [ ] Evidence links, reviewer, owner, and clear GO/NO-GO decision exist.
```

**“Function-level checked”** should only be marked when it can be proven that **no under-privileged caller can execute a sensitive action through any related entrypoint**, within the defined role, tenant, object, and context scope. This is both a technical and governance criterion before production: verifying policy accuracy, proving PEP genuinely blocks, testing for zero side effects, and assigning accountability for any residual risks.
