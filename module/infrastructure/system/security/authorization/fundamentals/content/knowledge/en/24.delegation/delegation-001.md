# Delegated Authorization: Access Control When One Principal Acts on Behalf of Another

Suppose An is allowed to view report `R42` belonging to tenant `alpha`, but needs a summary-generation service or needs Binh to view the report on her behalf for two hours. If the system lets the service or Binh use An's token directly, they might receive **all of An's permissions**, with no resource bounds, making it very difficult to distinguish who actually performed the operation. If it merely trusts `"onBehalfOf":"an"` in the request, anyone could claim to be acting on behalf of An.

**Delegated authorization** is a mechanism that allows an **acting party (delegate/actor)** to exercise **a validly delegated subset of authority** from an **original principal (principal/delegator)**, within **a defined scope of actions, resources, tenant, time, and context**. The system must still verify the actor's identity, the source of authority, the validity of the grant/token, permissions on the real target object, and mandatory constraints. Delegation does not mean transferring an entire identity or granting an admin role.

This lesson belongs to the **Delegation** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module: mastering the subject–action–resource–context model and distinguishing authentication from authorization decisions; practicing RBAC, ABAC, object/tenant-level permissions, server-side enforcement, policy management, auditing, and access vulnerability testing. The focus here is **authorization decisions during a delegated action**, covering both user-on-behalf-of-user and service-on-behalf-of-user, rather than merely storing ReBAC relationships.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **original principal**, **delegator**, **delegatee/actor**, **issuer**, **resource owner**, and the service/API receiving the request.
2. Explain why a **valid login**, **service identity**, or **unexpired bearer token** is insufficient for a delegated authorization decision.
3. Model a grant/token with permission, resource, tenant, audience, recipient, validity window, purpose, authority source, and revocation status.
4. Apply the **least privilege/attenuation** principle: delegation must not widen authority beyond what the principal is allowed and what policy permits delegating.
5. Design the **issuance, usage, re-evaluation, and revocation** flow through PEP–PDP–PIP–PAP; distinguish a delegated grant from impersonation and OAuth/OIDC token exchange.
6. Test for BOLA/IDOR, cross-tenant, confused deputy, token replay, delegation chains, cache/TOCTOU, and audit across HTTP, jobs, exports, and secondary APIs.

## 2. Who Is Doing What, on Behalf of Whom?

A request can involve multiple identities:

| Role | Example | Meaning |
|---|---|---|
| **Original principal / delegator** | An | Principal holding original authority and permitted by policy to delegate |
| **Delegatee / actor** | Binh or `svc:report-worker` | Party **actually** sending the request / performing the action |
| **Issuer / authorization service** | Grant/token issuing service | Verifies issuance conditions and issues delegation proof |
| **Resource owner** | An, a team, or another party per report metadata | Object relationship used in policy; not necessarily the token issuer |
| **PEP / protected API** | Reports API | Verifies the request and enforces when a valid decision exists |
| **PDP** | Authorization service | Decides whether the actor may perform the action on the resource in context |

Example:

```text
Principal/delegator = user:an
Actor/delegatee     = service:summary-worker
Action             = report:read
Resource           = report:R42
Tenant             = alpha
Audience           = reports-api
Grant              = g-802, expires at 11:00

Actor authenticates with its own identity.
API only accepts the operation when grant + policy permit reading R42 specifically.
```

The two identities—**actual actor** and **source principal**—must not be collapsed into an ambiguous `currentUser` variable. Audits must show **which service read R42** and **whose authority of An it was using**. The same service may run jobs on behalf of many users, so service identity does not automatically grant access to every report its customers have ever used.

### Mechanisms Similar to but Distinct from Delegation

| Mechanism | Characteristic | What Must Not Be Inferred |
|---|---|---|
| **Delegation** | Grant gives an actor a bounded set of actions/resources, traceable to the source principal | The actor does not receive all permissions or the entire identity of the principal |
| **Impersonation** | An actor operates under a context resembling another user, typically for support/testing | Invalid without special policy, justification, approval, and dual-identity audit |
| **Role assignment** | Grants a role directly to a subject within a scope | Not proof that the subject is acting on behalf of a specific principal |
| **ACL/ReBAC** | Assigns a `viewer/editor` relation to an object | A relation may underpin delegation, but does not automatically create an on-behalf-of token |
| **Service account** | Authenticates a service when calling an API | Does not prove a user authorized access to the resource |
| **Application permission** | An application has its own authority independent of a user | Must not be interpreted as permission to act on behalf of every user |

In some platforms, the term "delegated permission" refers to an OAuth permission granted to an application in the presence/context of a user. You must still read the **semantics of the provider system**: OAuth permissions, token claims, and object-level authorization are not automatically equivalent.

## 3. What Data Does a Delegated Authorization Decision Need?

Consider an API for reading a report using a grant:

```http
GET /api/reports/R42
Authorization: Bearer <actor-credential-or-delegated-token>
```

The PEP/PDP needs to distinguish four groups:

| Group | Attributes and Authoritative Source |
|---|---|
| **Subject/actor** | `actor.id`, `actor.type`, authenticated identity/session or client credential; active status |
| **Delegation** | `grant.id`, `grant.delegatorId`, `grant.delegateeId`, `grant.allowedActions`, `grant.resourceId`, `grant.tenantId`, `grant.audience`, validity/revocation, chain if any |
| **Resource/action** | Action **determined by the API** (`report:read`); report canonical ID, tenant, owner, classification, status/ACL fetched from the resource service |
| **Context** | Active tenant/tenant-bound credential, session assurance, server time, source/policy revision, verified purpose if required by policy |

An illustrative decision model:

```text
Permit(actor, action, resource, context) if:
  actor is authenticated and active
  AND grant is trusted, un-forged, and currently valid
  AND grant.delegateeId == actor.id
  AND action ⊆ grant.allowedActions
  AND resource == grant.resourceScope (or belongs to the validly described set)
  AND context.tenant == grant.tenant == resource.tenant
  AND target audience/service matches
  AND principal/delegating source still holds authority per policy
  AND all RBAC/ABAC/object/field/session conditions of the action are satisfied
  AND no explicit Deny / mandatory evaluation error
```

The `⊆` notation emphasizes that **action scope must not be broader than the grant**. This is not the only standard algorithm; the system must clearly define the policy combining authority sources and **when to re-check the principal's authority**.

### Delegation Does Not Turn a Role into Broader Permissions

An has the `editor` role in `alpha` but is only a `viewer` in `beta`. A grant issued by An in `alpha` cannot be used to edit documents in `beta`. Even within `alpha`, An having `report:update` on R42 **does not automatically allow** An to grant `report:update` to Binh if policy only permits the owner to delegate `report:read`. **Can use** is different from **can delegate**.

## 4. Attenuation Principle: Delegated Authority Must Narrow

Delegation should be viewed as a **further restriction**, not a union of permissions:

```text
effectiveDelegatedAuthority =
  delegateableAuthorityOfPrincipal
  ∩ issuedGrantScope
  ∩ actorEligibilityAndPolicy
  ∩ resourceAndTenantConstraints
  ∩ currentContextConstraints
```

| Restriction Dimension | Valid Example | Invalid Example |
|---|---|---|
| **Action** | `report:read` | Escalating from read to delete/approve |
| **Resource** | Only `R42` | Using the R42 grant to read R99 |
| **Tenant** | `alpha` | Using an alpha grant in beta |
| **Audience** | Only `reports-api` | Using the same proof to call `billing-api` |
| **Actor** | Grant for `svc:summary-worker` | Another service using the grant despite not being the recipient |
| **Validity** | From 09:00 to 11:00, revocable early | No expiry when policy requires one |
| **Field/sensitivity** | Only title/status fields | Using read permission to export PII, secrets, or attachments |
| **Depth** | Single hop, no re-delegation | Actor allowed to create a new grant with broader permissions |
| **Context** | Session/service credential valid, sufficient clearance | Bypassing MFA/risk policy because a grant exists |

Mandatory conditions always remain in effect **even while the grant has not expired**. If the principal loses `report:read`, the owner changes, the report becomes `restricted`, or the tenant is suspended, the system must apply the defined revocation/freshness policy. Do not treat `expiresAt` as a guarantee that permissions stay intact until expiration.

### An Actor Does Not Have to Hold the Same Role as the Principal

A delegated actor typically **does not hold a direct editor role** in the tenant, because the grant itself is a narrow permission path recognized by policy. However, the actor must still pass its own gates, such as an identity permitted to use delegation, tenant boundary, clearance, or data allowed for that actor type. Do not require "the actor must hold every role of the principal" if the goal of delegation is to let an actor **only** read R42; nor skip all checks just because a grant exists.

## 5. Who Has the Right to Issue a Delegation?

**Issuing a grant** is itself a distinct security action, such as `report:delegate_read` or `delegation:create`. An illustrative policy:

> Only an active owner of R42 in tenant alpha, holding `report:delegate_read` and meeting appropriate assurance, may delegate read access for R42 to an actor of an allowed type for at most two hours. If R42 is restricted, only allow actors with appropriate clearance and do not implicitly allow export.

Grant creation conditions:

1. Verify the **grantor**'s identity and session; do not use `grantorId` from the client.
2. Resolve the **real resource** in the verified tenant; check owner/ACL, status, and classification.
3. Check the **delegate** permission for the requested action and scope, not merely **use** permission.
4. Verify the **delegatee** exists, is not locked, belongs to the right tenant/scope, and is a user/service permitted to receive grants.
5. Validate the action list, audience, duration, field/resource scope, and chain depth.
6. Write the grant conditionally against the resource and authority revision, and audit the commit outcome.

```json
{
  "delegateeId": "svc:summary-worker",
  "actions": ["report:read"],
  "resourceType": "report",
  "resourceId": "R42",
  "audience": "reports-api",
  "expiresInSeconds": 3600
}
```

The fields above are **requests**. The server sets `grantorId`/`tenantId` from trusted context, enforces maximum duration, and generates an unpredictable `grantId`. If the client sends `ownerId=an` or `isAuthorized=true`, those do not become evidence.

## 6. Grant Contract and Source Record

A record may contain:

```json
{
  "grantId": "g_802",
  "grantorId": "an",
  "delegateeId": "svc:summary-worker",
  "delegateeType": "service",
  "tenantId": "alpha",
  "resourceType": "report",
  "resourceId": "R42",
  "actions": ["report:read"],
  "audience": "reports-api",
  "validFrom": "2026-11-28T09:00:00Z",
  "expiresAt": "2026-11-28T10:00:00Z",
  "revokedAt": null,
  "allowRedelegation": false,
  "parentGrantId": null,
  "policyVersionAtIssue": "delegation-v3",
  "resourceVersionAtIssue": 12
}
```

This is an **example schema**, not a mandatory standard or a complete bearer token. Information to distinguish:

- **Grant ID:** reference to the issued record. An unpredictable ID **is not** sufficient proof to call an API without verifying the right actor and a valid grant.
- **Principal/grantor:** source of delegated authority; when the principal is disabled, policy must state whether the grant continues or terminates.
- **Actor/delegatee:** specific user/service identity; verify the actor in the request **matches the recipient**.
- **Scope:** action, resource type/ID, tenant, field/audience, purpose if relevant; narrower is safer.
- **Validity:** `validFrom` and `expiresAt` per server time, revoked status, creation time, issuance method.
- **Provenance:** who approved, based on what authority, which policy version/revision; do not use client-supplied metadata as proof.
- **Parent chain:** if re-delegation exists, bind the child grant to the parent grant with depth/expiry/permissions not exceeding the source scope.

A grant may be stored in an authorization service and checked via lookup, or represented by an unforgeable token/credential. In both cases, **verifying valid issuance at one point in time** is insufficient to prove the grant remains valid at all subsequent times.

## 7. Delegation Issuance and Usage Flow Through PEP – PDP – PIP – PAP

```mermaid
sequenceDiagram
    autonumber
    participant U as An / Grantor
    participant A as Actor / Worker
    participant E as API / PEP
    participant D as PDP
    participant I as PIP / Membership, Grants, Reports
    participant G as Grant store / Issuer
    U->>E: POST /reports/R42/delegations
    E->>D: CanDelegate(An, report:read, R42, delegatee)?
    D->>I: Owner, permission, tenant, session, delegatee eligibility
    I-->>D: Attributes from authoritative sources
    D-->>E: Permit / Deny / Indeterminate
    alt Permit and conditional write succeeds
        E->>G: Create narrowly scoped grant + audit
        G-->>E: grantId g_802
        E-->>U: Grant created
    else Not Permit or commit fails
        E-->>U: Denied or conflict
    end
    A->>E: GET /reports/R42 with credential and grant reference
    E->>E: Authenticate actual actor
    E->>D: CanUseDelegation(actor, grant, action, resource)?
    D->>I: Grant revocation, resource/tenant, principal authority
    I-->>D: Authoritative source + version/freshness
    D-->>E: Permit / Deny / Indeterminate
    alt Only when Permit
        E-->>A: Content permitted per field policy
    else Not Permit
        E-->>A: Do not disclose resource
    end
```

**PEP** enforces on the server; **PDP** evaluates both at issuance time and at usage time; **PIP** supplies grants, owner, membership, permissions, resource status, and session; **PAP** manages delegation policies, token limits, re-delegation rights, and versions. The step "An clicked approve in the UI" does not replace the server verifying that An actually has permission to issue.

## 8. Internal Grants and Delegated Tokens: Implementation Options

| Approach | Description | Points to Control |
|---|---|---|
| **Server-side grant lookup** | API receives a grant ID / opaque credential and queries the authoritative grant store | Actor binding, DB lookup/expiry/revocation, freshness, rate limit |
| **Signed scoped token** | Issuer issues a token containing subject/actor/audience/tenant/action/resource per contract | Signature, issuer, audience, expiry, algorithm, revocation/short TTL, token confusion |
| **Token exchange/on-behalf-of** | Authorized component exchanges an incoming token for a credential suited to the target resource server | Verifying actor, source token, relationship, output audience/resource/scope |
| **Delegation in ReBAC** | Grant is an edge/tuple for the actor on an object and policy checks it | Active relation, owner/membership, depth, and graph evaluation |

In OAuth 2.0, **Token Exchange** (e.g., RFC 8693) provides a way to exchange tokens according to authorization server parameters/contracts; it **does not automatically guarantee** that every application or IdP supports actor/delegation with the same semantics. Claims such as `act` or `sub`, audience, resource, and scope must be interpreted according to the deployment profile; **do not** blindly accept a JWT with an `act` claim as proof of permission to operate on every record.

### Token Scope Differs from Resource Permission

A token containing scope `reports.read` may only indicate that the API may be called for the "read reports" functional category. It **does not prove** the actor is permitted to read report `R42`, belonging to `alpha`, or view the `customerEmail` field. The PEP/PDP must still resolve the report and check object/field-level authorization from authoritative sources. Similarly, a grant for `R42` must not be used on R99 just because both reports are of the same type.

### Actor Credential Differs from Delegated Authority

Services should authenticate with their own service identity (e.g., mTLS or an appropriate client credential) **and** prove that delegated authority was issued for the exact service/action/resource. Do not pass a user's raw access token around to every worker or store long-lived refresh tokens in a job queue merely to avoid building a scoped grant mechanism.

## 9. TypeScript Example: Issuing Scoped Read Access and Acting on Behalf

The following example model adopts a **single-hop** policy, allowing only an **owner with `report:delegate_read`** to grant **`report:read`** on **a single report** to **a registered actor**, for up to two hours. At usage time, **the principal must still be the current owner and still hold authority**; the actor must be eligible in the tenant, have sufficient clearance, and the grant must match the audience. This is a policy choice of the example—not every delegation must depend on the current owner.

```ts
type Permission = "report:read" | "report:delegate_read";
type Effect = "Permit" | "Deny" | "Indeterminate";

type OriginalPrincipal = {
  id: string;
  active: boolean;
  memberTenantIds: string[];
  permissionsByTenant: Record<string, Permission[]>;
  clearance: "internal" | "restricted";
};

type VerifiedActor = {
  id: string;
  kind: "user" | "service";
  active: boolean;
  eligibleTenantIds: string[]; // verified by registry/membership
  clearance: "internal" | "restricted";
};

type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  classification: "internal" | "restricted";
  status: "draft" | "locked";
  version: number;
};

type ReadDelegation = {
  id: string;
  grantorId: string;
  delegateeId: string;
  tenantId: string;
  resourceType: "report";
  resourceId: string;
  permission: "report:read";
  audience: "reports-api";
  validFromMs: number;
  expiresAtMs: number;
  revokedAtMs: number | null;
  parentGrantId: null; // re-delegation disallowed in this policy
  policyVersion: string;
};

type TrustedContext = {
  tenantId: string; // from verified job/session/token, not arbitrary body
  audience: "reports-api"; // configured by this API itself
  nowMs: number; // server clock
};

type Decision = {
  effect: Effect;
  reason: string;
  grantId?: string;
};

const POLICY_VERSION = "delegation-v3";
const MAX_DELEGATION_MS = 2 * 60 * 60_000;
const deny = (reason: string): Decision => ({ effect: "Deny", reason });
const permit = (reason: string, grantId?: string): Decision =>
  ({ effect: "Permit", reason, grantId });

function principalPermissions(
  principal: OriginalPrincipal, tenantId: string,
): Permission[] | undefined {
  const permissions = principal.permissionsByTenant[tenantId];
  return Array.isArray(permissions) ? permissions : undefined;
}

function clearanceAllowed(
  classification: Report["classification"],
  clearance: OriginalPrincipal["clearance"] | VerifiedActor["clearance"],
): boolean {
  return classification === "internal" || clearance === "restricted";
}

function principalCanDelegateRead(
  principal: OriginalPrincipal, report: Report,
): boolean {
  const perms = principalPermissions(principal, report.tenantId);
  return principal.active &&
    principal.memberTenantIds.includes(report.tenantId) &&
    report.ownerId === principal.id &&
    perms !== undefined &&
    perms.includes("report:read") &&
    perms.includes("report:delegate_read") &&
    clearanceAllowed(report.classification, principal.clearance);
}

function authorizeIssueReadDelegation(
  principal: OriginalPrincipal,
  actor: VerifiedActor,
  report: Report,
  ctx: TrustedContext,
  requestedExpiryMs: number,
): Decision {
  if (!Number.isFinite(ctx.nowMs) ||
      !Number.isFinite(requestedExpiryMs))
    return deny("invalid_time");
  if (report.tenantId !== ctx.tenantId ||
      !principalCanDelegateRead(principal, report))
    return deny("grantor_not_authorized");
  if (!actor.active || actor.id === principal.id ||
      !actor.eligibleTenantIds.includes(ctx.tenantId))
    return deny("invalid_delegatee_or_tenant");
  if (!clearanceAllowed(report.classification, actor.clearance))
    return deny("delegatee_clearance_insufficient");
  if (requestedExpiryMs <= ctx.nowMs ||
      requestedExpiryMs - ctx.nowMs > MAX_DELEGATION_MS)
    return deny("grant_duration_out_of_bounds");
  return permit("may_issue_read_grant");
}

function authorizeDelegatedRead(
  principal: OriginalPrincipal,
  actor: VerifiedActor,
  report: Report,
  grant: ReadDelegation,
  ctx: TrustedContext,
): Decision {
  const now = ctx.nowMs;
  if (!Number.isFinite(now) ||
      !Number.isFinite(grant.validFromMs) ||
      !Number.isFinite(grant.expiresAtMs))
    return deny("invalid_clock_or_grant_time");

  // Actor must be authenticated with its OWN identity at the PEP.
  if (!actor.active ||
      !actor.eligibleTenantIds.includes(ctx.tenantId))
    return deny("actor_not_eligible");

  if (grant.delegateeId !== actor.id ||
      grant.grantorId !== principal.id ||
      grant.tenantId !== ctx.tenantId ||
      report.tenantId !== ctx.tenantId ||
      grant.resourceType !== "report" ||
      grant.resourceId !== report.id ||
      grant.permission !== "report:read" ||
      grant.audience !== ctx.audience)
    return deny("delegation_scope_mismatch");

  if (grant.parentGrantId !== null ||
      grant.policyVersion !== POLICY_VERSION ||
      grant.revokedAtMs !== null ||
      grant.validFromMs > now || now >= grant.expiresAtMs ||
      grant.expiresAtMs <= grant.validFromMs ||
      grant.expiresAtMs - grant.validFromMs > MAX_DELEGATION_MS)
    return deny("delegation_not_effective");

  // Example chooses to check current owner authority on EVERY request.
  if (!principalCanDelegateRead(principal, report))
    return deny("source_authority_revoked");
  if (!clearanceAllowed(report.classification, actor.clearance))
    return deny("actor_clearance_insufficient");
  return permit("delegated_report_read", grant.id);
}
```

### How to Read the Decision

- `authorizeIssueReadDelegation` is the **issuance authorization check**. It returns `Permit` only when the grantor holds sufficient authority, the actor is eligible to receive, tenant/resource are clear, and duration does not exceed policy.
- `authorizeDelegatedRead` is the **usage authorization check**. The actor can use the grant to read **R42**, not automatically update/export/approve R42.
- `principalCanDelegateRead` in the usage phase expresses **continuous authority**: the grant ceases to be valid when the grantor loses share/read permission or is no longer the owner. If the business chooses a grant that lives independently after issuance, that model must be explicitly specified and audited separately; never omit the check accidentally.
- `ctx.tenantId` must come from verified context: a tenant-bound token, session, or server-issued job payload. A client sending `X-Tenant: alpha` is insufficient to construct `TrustedContext`.
- `grant.policyVersion` is checked against the active policy; when upgrading versions, old grants must be migrated/reissued/revalidated in a controlled way. This is the strict strategy of the example, not a universal rule for every system.
- `parentGrantId = null` enforces **no further re-delegation**, preventing an actor from using a received grant to issue new grants.

**Types in the snippet are not a runtime validator.** When PIP/DB/token returns data, the adapter must validate schema, signature/source, ID/tenant/resource type, account status, and freshness. Invalid/missing mandatory data or PIP timeout must yield `Indeterminate` and the PEP must block; `as ReadDelegation` cannot be used as a security step. In a real application, checking the user actor's session status and service credential expiry is also mandatory before calling the pure function.

## 10. PEP: Authenticating the Actor and Fetching the Grant from Trusted Sources

Do not let the client self-assert acting as An:

```http
GET /api/reports/R42
X-Acting-As: an
X-Delegatee: svc:summary-worker
X-Grant: {"permission":"report:read","resourceId":"R42"}
```

Those headers **have no authorization value** if they are merely client-declared data. A PEP may receive an **opaque grant ID** sent by the actor, but must look up the authoritative grant and verify actor binding and all conditions.

```ts
// Pseudocode: helpers provided by framework, authn, and repositories.
async function getReportAsDelegate(req: HttpRequest) {
  // Actor identity is actually verified via the authn service.
  const actor = await requireVerifiedActor(req);
  const requestedReportId = validateReportId(req.params.reportId);
  const tenant = await requireVerifiedTenantContext(req, actor);

  // Client only supplies a reference ID, never self-creates a grant.
  const grantId = validateOpaqueGrantId(req.headers["x-grant-id"]);
  const [grant, report] = await Promise.all([
    grantRepository.getVerifiedGrant(grantId),
    reportRepository.getWithinTenant(requestedReportId, tenant.id),
  ]);
  if (!grant || !report) return notFoundOrForbidden();

  // principal comes from the source grant; not from X-Acting-As.
  const principal = await identityService.getPrincipalWithEntitlements(
    grant.grantorId, report.tenantId,
  );
  if (!principal) return forbiddenOrUnavailable();

  const decision = authorizeDelegatedRead(
    principal, actor, report, grant,
    { tenantId: tenant.id, audience: "reports-api", nowMs: Date.now() },
  );
  await auditDelegatedDecision({
    principalId: principal.id, actorId: actor.id,
    tenantId: tenant.id, reportId: report.id,
    action: "report:read", grantId, decision,
  });
  if (decision.effect !== "Permit") return denyOrUnavailable(decision);

  // Only data permitted by object/field-level policy, with appropriate freshness.
  return sendAuthorizedReportView(report, actor, principal);
}
```

**Key takeaway:** Without `Permit` on the exact actor, principal, report, and grant, the API returns no data. `sendAuthorizedReportView` must not serialize the entire entity if field-level restrictions apply. The pseudocode does not depict timeouts, runtime validation, or specific HTTP semantics; those layers must be implemented safely rather than falling back to a principal token of unclear origin.

If the grant is encoded as a token, the corresponding `getVerifiedGrant` step may include **verifying signature/issuer/audience and checking revocation**, then normalizing into a trusted grant structure. A stolen bearer token can be replayed before expiration if there is no sender constraint; when needed, use actor-bound credentials and an appropriate secure channel.

## 11. Storing Grants and Conditional Writes in SQL

A simplified PostgreSQL schema example, strictly for `report:read` and **a single direct grant**:

```sql
CREATE TABLE report_read_delegations (
  id                UUID PRIMARY KEY,
  tenant_id         TEXT NOT NULL,
  report_id         TEXT NOT NULL,
  grantor_id        TEXT NOT NULL,
  delegatee_id      TEXT NOT NULL,
  audience          TEXT NOT NULL CHECK (audience = 'reports-api'),
  permission        TEXT NOT NULL CHECK (permission = 'report:read'),
  valid_from        TIMESTAMPTZ NOT NULL,
  expires_at        TIMESTAMPTZ NOT NULL,
  revoked_at        TIMESTAMPTZ,
  policy_version    TEXT NOT NULL,
  resource_version  BIGINT NOT NULL,
  created_at        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CHECK (expires_at > valid_from),
  CHECK (grantor_id <> delegatee_id)
);

CREATE INDEX report_read_delegations_lookup
ON report_read_delegations (
  tenant_id, report_id, delegatee_id, permission
);
```

Service accounts are also represented by a registered canonical `delegatee_id`. This schema is **illustrative** and does not yet include tenant-scoped foreign keys, identity namespaces, uniqueness/idempotency, event history, max TTL constraints, or issuance authorization checks in the authorization service.

### Do Not Insert a Grant Just Because the Controller Returned Permit

Grant creation must avoid the case where the owner changes between check and insert. When ownership and grants live in the same DB, a predicate can be combined:

```sql
-- PEP/PDP has already verified can_delegate, actor eligibility,
-- duration, and permission. Appropriate transaction/isolation required.
INSERT INTO report_read_delegations (
  id, tenant_id, report_id, grantor_id, delegatee_id,
  audience, permission, valid_from, expires_at,
  policy_version, resource_version
)
SELECT
  :serverGrantId, r.tenant_id, r.id,
  :verifiedGrantorId, :verifiedDelegateeId,
  'reports-api', 'report:read', CURRENT_TIMESTAMP,
  :validatedExpiresAt, :policyVersion, r.version
FROM reports r
WHERE r.id = :resolvedReportId
  AND r.tenant_id = :verifiedTenantId
  AND r.owner_id = :verifiedGrantorId
  AND r.version = :expectedReportVersion
  AND :validatedExpiresAt > CURRENT_TIMESTAMP;
```

**Important:** The `INSERT ... SELECT` above **does not by itself prove** `report:delegate_read` permission, clearance, membership, or eligibility of the grant recipient. Those conditions must be verified via PDP/PIP at approved freshness/consistency, and repeated inside a transaction or equivalent conditional operation if needed. If permissions reside in another service, this SQL transaction **is not atomic across services**. Concurrent owner changes must also be controlled via appropriate versioning/locks/isolation; a version check alone does not eliminate every complex race.

### Checking and Revoking in the Grant Store

```sql
SELECT g.id, g.grantor_id, g.delegatee_id, g.tenant_id,
       g.report_id, g.permission, g.audience,
       g.valid_from, g.expires_at, g.revoked_at,
       g.policy_version
FROM report_read_delegations g
WHERE g.id = :grantId
  AND g.tenant_id = :verifiedTenantId
  AND g.report_id = :requestedReportId
  AND g.delegatee_id = :verifiedActorId
  AND g.permission = 'report:read'
  AND g.audience = 'reports-api'
  AND g.revoked_at IS NULL
  AND g.valid_from <= CURRENT_TIMESTAMP
  AND g.expires_at > CURRENT_TIMESTAMP;
```

The `SELECT` only verifies **the grant record**. The PEP/PDP must still verify that the principal still has authority, the resource is still in the tenant, the actor is eligible, plus session, classification, and any Deny rules. To revoke:

```sql
UPDATE report_read_delegations
SET revoked_at = CURRENT_TIMESTAMP
WHERE id = :grantId
  AND tenant_id = :verifiedTenantId
  AND revoked_at IS NULL
  AND grantor_id = :verifiedAuthorizedRevokerId;
```

The revocation SQL illustrates a policy where the grantor may revoke their own grant. If a tenant admin or security team also has revoke authority, a separate policy and execution path is needed rather than accepting `revokerId` from the request body. Do not delete issuance/revocation audit history merely to remove current permissions.

## 12. Revocation: From Which Sources and at What Time?

Delegated authorization has multiple grounds on which it can be revoked:

| Event | Effect in the Sample Policy |
|---|---|
| Grant is directly revoked | New decisions must stop using the grant once the revocation source takes effect |
| `expiresAt` is reached | Grant is no longer effective even though the record remains in the DB |
| Principal loses share/read permission or ownership | Delegation loses source authority under the continuous authority model |
| Actor is locked/suspended or loses tenant eligibility | Grant cannot be used even if the principal still holds permission |
| Tenant is suspended / resource moves tenant | Tenant boundary is no longer satisfied |
| Report changes from `internal` to `restricted` | Actor needs current clearance/field policy |
| Policy version changes | Must re-evaluate/migrate/reissue per the authorization server's strategy |
| Parent grant is revoked (if re-delegation exists) | Descendants depending on the parent no longer have a valid authority path |

There is no single default revocation latency suitable for every action. The design must state the **freshness commitment** and how it is enforced: reading the grant store on request, short token TTL, introspection, revocation list, revision/epoch, cache invalidation, or backchannel notification. If relying solely on self-contained tokens without a revocation channel, tokens may remain usable until expiration; do not claim "immediate revocation" simply because the DB marked the grant.

**Cached `Permit` entries must have a TTL not exceeding the grant's `expiresAt`.** The cache key must account for actor, principal/grant, action, resource, tenant, audience, policy revision, and any affecting attributes. When a grant is revoked early, it must be invalidated or rechecked per commitment; never use a stale `Permit` as a fallback when the PIP fails.

## 13. Multi-Level Delegation and Authority Chains

A simple safe model is **non-transitive**: An → Binh may read R42; Binh **may not** re-delegate to Chi. If an An → Binh → Chi chain must be supported, explicit rules are required:

```text
grant: G1 An -> Binh
  allowed = {report:read on R42}, expires = T2, mayDelegate = true
grant: G2 Binh -> Chi
  parent = G1
  allowed = {report:read on R42}, expires = T1 <= T2

Chi may read only if G2 is valid AND G1 is still effective
  AND actor/tenant/resource/audience/context are all satisfied.
```

A delegation chain requires:

- **Provenance:** source of authority for each edge and canonical grantor/delegatee identities; never allow an actor to forge a claim chain on the client.
- **Step-by-step attenuation:** action, resource, field, audience, and duration of a child grant are no broader than the parent grant.
- **Depth limit:** maximum number of hops; no unbounded paths.
- **Cycle detection:** visited set and traversal limit on nodes/edges; cycles must never yield Permit.
- **Revocation propagation:** expiring/revoking a parent grant leaves child grants with no valid authority path; if an actor holds **multiple independent grants**, revoking one branch does not erase another still-valid branch.
- **Consistent combining:** adding a Permit branch must not override mandatory Deny rules on tenant, classification, status, or session.

If graph evaluation exceeds limits, PIP times out, or the authority chain cannot be proven, return `Indeterminate` and the **PEP blocks**. Never skip an unresolvable hop just to "help the request succeed."

## 14. Confused Deputy, Token Confusion, and Replay Scenarios

### Confused Deputy via Service Account

A service A has an internal credential permitted to call the Reports API across multiple tenants. An attacker sends to A:

```http
POST /api/summary-jobs
Content-Type: application/json

{
  "onBehalfOf": "an",
  "tenantId": "alpha",
  "reportId": "R42",
  "grantId": "g_802"
}
```

If A uses its broad service account permissions to read R42 without checking **the job creator, the granted actor, the real target object, tenant, and scope**, A has become a **confused deputy**. The defense is for service A and the downstream PEP to use the **verified caller/actor identity**, a valid grant bound to the actual actor, and a decision on the real resource.

### Token Confusion and Audience

A token issued for `reports-api` is not automatically usable at `billing-api`. A token for client A is not automatically usable by actor B. You must verify **issuer, audience, signature, expiry, token type, scope, and subject/actor semantics**, not merely decode the payload and read `sub`. Do not accept an ID token as an access token just because both are JWTs; token type and purpose must match the API contract.

### Replay and Token Theft

A secret grant ID, bearer token, or signed URL if leaked can be used by someone else, depending on the binding mechanism. To reduce risk:

1. Bind the grant to an authenticated actor and API audience; never treat a grant ID as a sufficient password for access.
2. Bound TTL/action/resource, use HTTPS, and protect credentials in storage/logs/queues.
3. Use sender-constrained tokens or proof-of-possession when risk requires it.
4. For **one-time** grant issuance or consumption operations, use a nonce, idempotency key, and atomic consumption state; do not force one-time semantics by default on multi-read grants if policy allows repeated reads.
5. Rate limit and detect anomalous usage; upon compromise, provide an appropriate revoke/invalidate path.

### Acting on Behalf of a User Does Not Mean the User Is Present

A delegated job running overnight can be valid **without an open browser session** if policy permits offline delegation with appropriate scope and TTL. Conversely, a funds transfer or approval operation may require **user presence**, step-up, and fresh approval at the moment of action; do not infer presence from a token issued yesterday. You must specify **whether principal presence/assurance is required at usage time** rather than applying the same rule to every action.

## 15. Delegated Authorization in Jobs, Exports, Batches, and Nested Resources

A delegated permission only has meaning **for the scoped action and object**; there is no "free inheritance" across other APIs.

### Asynchronous Jobs

When a service creates a job on a user's behalf, store **server-verified context**:

```json
{
  "jobId": "job_491",
  "actorId": "svc:summary-worker",
  "originalPrincipalId": "an",
  "grantId": "g_802",
  "tenantId": "alpha",
  "action": "report:read",
  "resourceType": "report",
  "resourceId": "R42",
  "audience": "reports-api",
  "requestedAt": "2026-11-28T09:10:00Z",
  "status": "queued"
}
```

The job payload **is not self-sufficient proof**: the worker must authenticate its service identity, re-read or verify the grant per policy at execution time, and check the resource/tenant, source authority, and required session/context. Do not pull `currentTenant` from the user's session at run time, because the user may have switched tenants. Do not store An's access token in plaintext inside the job queue.

**Execution-time decision semantics** must be specified: must permissions still be valid when the worker runs, or is a snapshot taken at job creation accepted? For sensitive jobs, rechecking the grant and constraints at usage time typically makes revocation more effective. If policy uses a snapshot, the snapshot must be explicitly issued and protected, with bounded duration and scope; never turn it into unbounded permission.

### Exports and Downloads

A grant with only `report:read` **does not grant** `report:export`. Exporting also requires permissions on each record, field/PII policies, quantity limits, and assurance depending on data sensitivity. Even if the actor has been granted `report:export` under a separate policy, the job and resulting file remain resources to protect: creating the file, running the export, viewing job status, and downloading the file can each be separate decisions.

A signed URL that remains valid until expiration may allow downloading the file after the underlying grant is revoked if there is no revocation channel; therefore, use appropriate TTLs, private storage, and a PEP on the download path when high assurance is required. You cannot revoke copies of data **already downloaded** simply by deleting the grant.

### Batches and Collections

An actor with a grant to read R42 does not automatically have `GET /reports?all=true` or `POST /reports/bulk-update`. For a set of IDs, policy must state **all-or-nothing** or **authorized subset**; check **each object individually** and never use the grant for the first ID to authorize the remaining IDs. Avoid responses that reveal whether out-of-scope IDs exist or not.

### Nested APIs, ReBAC, GraphQL, and Webhooks

If R42 belongs to project P7, an actor holding a grant on **R42** is not automatically allowed to read all of project P7, attachment A9, or comment C10. You must verify real parent-child relationships and inheritance policies when applicable. GraphQL nested resolvers, subscriptions, and webhooks must also enforce tenant/resource/field bounds where data is emitted; never skip the PEP just because a root query or webhook dispatcher holds a service credential.

## 16. Auditing, Policy Management, and Protecting Delegation Data

Delegated authorization requires **two-way traceability**: who actually acted, and whose authority they used, under which grant.

| Event | Useful Audit Data |
|---|---|
| `delegation.requested` | Proposing actor, real grantor, delegatee, tenant/resource/action, requested duration |
| `delegation.issued` | Grant ID, verified issuer, actual scope, audience, policy version, commit outcome |
| `delegation.denied` | Safe reason code, denying condition, without storing secrets or report content |
| `delegation.used` | Actual actor, original principal, grant ID, target action/resource, tenant, PDP effect |
| `delegation.revoked` | Who revoked, revoking authority type, timestamp, effectiveness/invalidation |
| `job.executed` / `file.downloaded` | Job/file scope, actor, whether grant remained valid, whether action actually completed |

Example usage event log:

```json
{
  "eventType": "delegation.used",
  "requestId": "req-921",
  "actorId": "svc:summary-worker",
  "originalPrincipalId": "an",
  "grantId": "g_802",
  "action": "report:read",
  "tenantId": "alpha",
  "resourceType": "report",
  "resourceId": "R42",
  "audience": "reports-api",
  "policyVersion": "delegation-v3",
  "effect": "Permit",
  "reasonCode": "delegated_report_read"
}
```

This is illustrative audit content. Do not log bearer tokens, mTLS private keys, refresh tokens, OTPs, signed links, entire exported files, or sensitive personal data beyond audit needs. For sensitive tenant/resource identifiers, restrict who can view audit logs and their retention period.

### When Policy Changes

If a new policy removes `report:delegate_read` from a group or adds an MFA requirement, you must specify **how existing grants are handled**. Strategies include re-evaluating against the new policy, incrementing an authorization epoch and invalidating caches, or revoking/reissuing old grants. Never silently retain cached `Permit` decisions when entitlement sources or policies have changed.

The `can_delegate` policy should be governed separately from `can_use` and `can_redelegate`; administrators may hold **revoke** permission without automatically being able to read report contents. Separation of duties helps prevent operators from turning grant-management permissions into a data access path.

### Metrics to Monitor

Track active/expired/expiring-soon grant counts, issuance denial rates, wrong-tenant/audience usage, actor mismatches, revocation lag, PIP/issuer errors, overly deep graph queries, export anomalies, and `Indeterminate` decisions. Auditing must enable investigation without turning the logging system into a centralized store of the very data being protected.

## 17. Delegated Authorization Test Matrix

Test setup:

- `alpha` contains report `R42` owned by An and `R99` owned by Binh; `beta` contains `B17`. Some resources have classification `restricted`.
- An is active in `alpha`, holding `report:read` and `report:delegate_read` for R42.
- `svc:summary-worker` is an active actor registered for `alpha`, clearance `internal`, with its own credential.
- Grant `G1` authorizes that actor to read **R42** for one hour, audience `reports-api`, no re-delegation.
- User Lan is not the owner of R42; grant `G2` is revoked; ownership/entitlements may change during tests.

| ID | Scenario | Expected Result |
|---|---|---|
| A01 | An issues G1 read R42 for valid actor within duration limit | Grant created, audited with exact scope |
| A02 | Actor with valid own credential and G1 reads R42 in alpha | `Permit` when all current conditions hold |
| A03 | Actor has G1 but calls `report:update` on R42 | `Deny`, no update |
| A04 | Actor uses G1 to read R99 | `Deny` even though R99 is in the same tenant |
| A05 | Actor uses G1 to read B17 belonging to beta | `Deny` and do not leak beta metadata |
| A06 | Another service uses G1, `delegateeId` mismatches actor | `Deny`, prevents using a stolen grant |
| A07 | Unauthenticated token/credential, actor self-declares `X-Actor` | `Deny` before using grant |
| A08 | Client sets `X-Acting-As: an` | Does not become principal proof |
| A09 | Grant intended for `reports-api` is sent to `billing-api` | Denied due to audience mismatch |
| A10 | Expired token, invalid signature, invalid issuer/audience | Denied, no fallback to trusting client claims |
| A11 | G1 is before `validFrom` or past `expiresAt` | `Deny` |
| A12 | G1 is revoked early | New decisions deny access per revocation commitment |
| A13 | An loses `report:delegate_read` after issuing G1 | `Deny` under continuous authority model |
| A14 | An loses ownership of R42 | G1 no longer has an authority path in the sample policy |
| A15 | Actor is locked or loses tenant eligibility | `Deny` |
| A16 | Tenant alpha is suspended / no longer serviceable | Grant cannot bypass tenant policy |
| A17 | R42 changes classification to `restricted`, actor has internal clearance | `Deny` per ABAC |
| A18 | Grant scope only allows title/status, API attempts to return PII or attachment | Do not return out-of-scope fields/objects |
| A19 | An has read on R42 but lacks delegate permission | Cannot issue grant based solely on can_read |
| A20 | Grantor attempts to issue delete/export when policy allows only read | Do not create a broader grant |
| A21 | Grantor attempts to issue 3-day duration when max is 2 hours | Denied or normalized per safe contract |
| A22 | Client sends fake `grantorId`, `tenantId`, `ownerId` in body | Server uses only verified sources |
| A23 | Two concurrent grant-issuance requests while R42 changes owner | Do not commit an unauthorized grant per chosen consistency |
| A24 | Actor uses G1 to create a new grant for Lan | `Deny` because non-transitive |
| A25 | Re-delegation contains a cycle or exceeds depth limit | Fail closed; no infinite loop |
| A26 | Parent grant revoked in multi-hop model | Dependent child grants lose validity |
| A27 | Actor holds two independent grants; one is revoked | Only the revoked path loses validity if the other remains valid |
| A28 | Cache still holds `Permit` after revocation or expiration | Do not continue permitting contrary to commitment |
| A29 | PIP membership/grant store timeout or malformed grant schema | `Indeterminate`, PEP blocks with no side effects |
| A30 | Worker uses service credential without valid G1 | Cannot read R42 solely via service identity |
| A31 | Export/download file based on a `report:read`-only grant | Deny ungranted action |
| A32 | Batch includes R42 and R99 with grant only for R42 | Do not read/export R99; handle batch per contract |
| A33 | Nested GraphQL resolver reads R42's attachment | Check attachment's own permission if policy requires |
| A34 | Actor/principal switches tenant context during slow request | Do not apply alpha grant to another tenant's resource |
| A35 | Guessable grant ID and API to view another user's grant metadata | Do not disclose grant/object without management permission |
| A36 | Revocation succeeds but UI/job keeps calling API with old grant | No `Permit` once revocation condition takes effect |
| A37 | Policy version changes making G1 incompatible | Handle via migration/revocation; never skip version check |
| A38 | Audit emits `Permit` event but DB/file operation fails | Audit distinguishes decision from actual execution outcome |

**Test suites must verify actual data**, not only HTTP status codes: JSON/CSV contents, modified DB rows, created files/jobs, signed URLs, grant status, and audit logs. Include **valid Permit** cases as well so the suite does not "pass" merely because the system always denies.

### TypeScript Unit Tests for Single-Hop Grants

```ts
// Assumes imports of types/functions from section 9, Jest/Vitest expect.
const NOW = 1_800_000_000_000;
const ctx: TrustedContext = {
  tenantId: "alpha", audience: "reports-api", nowMs: NOW,
};
const principal: OriginalPrincipal = {
  id: "an", active: true, memberTenantIds: ["alpha"],
  permissionsByTenant: {
    alpha: ["report:read", "report:delegate_read"],
  },
  clearance: "restricted",
};
const actor: VerifiedActor = {
  id: "svc:summary-worker", kind: "service", active: true,
  eligibleTenantIds: ["alpha"], clearance: "internal",
};
const report: Report = {
  id: "R42", tenantId: "alpha", ownerId: "an",
  classification: "internal", status: "draft", version: 12,
};
const grant: ReadDelegation = {
  id: "g-802", grantorId: "an", delegateeId: actor.id,
  tenantId: "alpha", resourceType: "report", resourceId: "R42",
  permission: "report:read", audience: "reports-api",
  validFromMs: NOW - 1_000, expiresAtMs: NOW + 60_000,
  revokedAtMs: null, parentGrantId: null,
  policyVersion: "delegation-v3",
};

expect(authorizeIssueReadDelegation(
  principal, actor, report, ctx, NOW + 60_000,
).effect).toBe("Permit");
expect(authorizeIssueReadDelegation(
  { ...principal, permissionsByTenant: { alpha: ["report:read"] } },
  actor, report, ctx, NOW + 60_000,
).effect).toBe("Deny");
expect(authorizeIssueReadDelegation(
  principal, actor, report, ctx, NOW + 3 * 60 * 60_000,
).effect).toBe("Deny");

expect(authorizeDelegatedRead(
  principal, actor, report, grant, ctx,
).effect).toBe("Permit");
expect(authorizeDelegatedRead(
  principal, { ...actor, id: "svc:other" }, report, grant, ctx,
).effect).toBe("Deny");
expect(authorizeDelegatedRead(
  principal, actor, { ...report, id: "R99" }, grant, ctx,
).effect).toBe("Deny");
expect(authorizeDelegatedRead(
  principal, actor, report, { ...grant, revokedAtMs: NOW - 100 }, ctx,
).effect).toBe("Deny");
expect(authorizeDelegatedRead(
  principal, actor, report, { ...grant, expiresAtMs: NOW - 1 }, ctx,
).effect).toBe("Deny");
expect(authorizeDelegatedRead(
  principal, actor, { ...report, ownerId: "binh" }, grant, ctx,
).effect).toBe("Deny");
expect(authorizeDelegatedRead(
  principal, actor, { ...report, classification: "restricted" }, grant, ctx,
).effect).toBe("Deny");
expect(authorizeDelegatedRead(
  principal, actor, report, { ...grant, policyVersion: "delegation-v2" },
  ctx,
).effect).toBe("Deny");
```

Example testing an incompatible policy version. **Grants with `parentGrantId` other than `null` are rejected** under the single-hop policy; because the `ReadDelegation` type intentionally accepts only `null`, simulating malformed network data requires testing at the `unknown` parser/validator layer rather than casting untrusted data as valid. Integration tests must also prove actor authentication, issuer/token verification, grant store, SQL tenant scoping, revocation/invalidation, parent chains, and PEPs across every endpoint all work in practice.

## 18. Case Study: Report Summary Service Acting on Behalf of a User

A SaaS system has tenants `north` and `south`. Mai owns report `R10` in north and holds `report:read` and `report:delegate_read`. Binh has permission to read report `R11` but **no** delegate permission. Service `svc:summary` is allowed to run summarization work for tenants it is registered for, but does not have blanket permission to read all reports.

Mai issues grant `G10` to `svc:summary` for `report:read` on `R10` for one hour, audience `reports-api`. The service creates a job. Afterward:

1. Another actor sends `{"onBehalfOf":"mai","grantId":"G10","reportId":"R11"}` to the summary API.
2. The worker tries to use G10 to read `R10`, then reads attachment `A9` containing private data.
3. Mai transfers ownership of R10 to Nam while the job is queued.
4. The user switches active tenant from north to south; the worker was coded to read the current `session.activeTenantId`.
5. The grant is revoked, but a cached `Permit` still exists.
6. The worker wants to export a CSV file and share the download link with another user.

**Questions to resolve:**

1. Distinguish actor, principal, resource owner, issuer, and protected API at each step.
2. Why are client-supplied `onBehalfOf` and grant ID insufficient? What evidence is needed to prevent spoofing?
3. Which permissions does G10 grant? Does it allow reading R11, attachment A9, exporting, or transferring ownership?
4. After R10's owner changes, how must grant usage behave under continuous authority? Which checkpoint is responsible?
5. Where must the job's tenant context be stored and verified? Why not read the session's current active tenant when the worker runs?
6. How long may a cached `Permit` live? What is required for early revocation to take effect per commitment?
7. Design file creation, job, and download permissions as distinct actions/resources; specify field policy and signed URL bounds.
8. Propose at least eight HTTP/DB/queue and audit tests, covering valid success, actor mismatch, owner change, cross-tenant, timeout, and replay.

**Hints:** G10 authorizes a specific actor to read a specific report within a specific tenant/audience and time window. It does not replace Mai's identity, does not let the service use broad system privileges, and does not automatically open attachments or exports. The worker must use verified job scope, re-evaluate the grant per policy at run time, and never rely on mutable tenant state or stale cached `Permit`s. Server-side revocation cannot reclaim copies of files already downloaded.

## 19. Implementation Checklist and Key Takeaways

Before shipping delegated authorization to production, verify:

1. **Two distinct identities:** actual actor and original principal/grantor are both recorded from verified sources; never accept self-declared `onBehalfOf`.
2. **Separate issuance right:** `can_delegate` differs from `can_use`; check grantor, tenant, owner/ACL, and actions truly allowed for delegation.
3. **Narrow grant:** explicit actor, explicit resource, action, tenant, audience, duration, field/purpose, depth, and context constraints.
4. **No amplification:** child grant is no broader than parent grant; disallow re-delegation by default unless needed.
5. **Separate credentials:** service identity proves who the actor is; a valid grant/token proves which principal and scope the actor is acting under.
6. **Server-side PEP/PDP:** verify token/issuer/audience, grant, permissions, real resource, membership, classification, and session; PIP errors/timeouts never yield `Permit`.
7. **Current source policy:** define when owner/role/tenant/entitlement changes invalidate the grant and how freshness commitments are enforced.
8. **Effective revocation:** align grant status, expiry, cache key, TTL, invalidation/revision, and token lifecycle; never promise instant revocation with long-lived self-contained bearer tokens.
9. **Anti-confused-deputy:** workers and downstream APIs never treat a broad service credential as user permission; check actor/tenant/action/object.
10. **Protect all paths:** REST, GraphQL, batches, nested objects, exports, queues, webhooks, file storage, and downloads all preserve scope.
11. **Complete audit:** record actor + principal + grant + action + resource + tenant + decision and execution outcome, without storing secrets or denied data.
12. **Negative and concurrency tests:** different actor, different resource, different tenant, different audience, invalid timing, revocation, owner change, graph cycles, PIP failures, and concurrency cannot escalate privileges.

**Key takeaway:** **Delegated authorization lets an actor act using narrowly scoped authority from a principal, without making the actor the principal or granting all of their roles.** A secure decision must verify **who is acting, on whose behalf, with which grant, to perform what action, on which exact resource, in which tenant/audience/context, and whether source authority remains valid**. The PEP executes only when the PDP returns a trusted `Permit`, backed by PIP attributes and PAP-governed policies. Scope bounds, dual-identity traceability, consistent revocation, and BOLA/confused-deputy testing prevent delegated access from becoming a privilege escalation vector.
