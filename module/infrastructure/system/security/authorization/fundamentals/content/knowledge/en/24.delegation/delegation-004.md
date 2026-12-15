# Delegator Identity: Verifying the Identity of the Delegating Party

Director Mai holds permission to read budget report R-17 in tenant A. Mai wants to delegate reading this report to Binh for three days to prepare for a meeting. If the backend accepts JSON `{ "delegatorId": "user-mai", "delegateId": "user-binh", "action": "report.read" }` and creates a grant without proving **who actually delegated**, any authenticated user could supply Mai's name to borrow Mai's authority.

Another vulnerability occurs at usage time: Binh logs in with his own account, sends header `X-Acting-For: user-mai`, and requests an export of the entire report. If the server checks only that Mai has export permission and forgets to verify a genuine delegation relationship between Mai and Binh, the backend becomes a *confused deputy*: exercising an authoritative principal's privileges to serve an unauthorized request.

**Delegator identity** is the **verified identity of the delegating principal**, used to establish the origin, scope, and limits of transferred authority. In the **Delegation** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, the goal is to master the **subject–action–resource–context** model, coordinate RBAC, ABAC, object-level and tenant-level permissions, server-side enforcement, grant management, auditing, and testing to prevent privilege escalation.

This lesson answers: *who is the delegator*, *where does that identity come from*, *how to prove that person actually delegated*, and *why even a valid grant does not allow bypassing other authorization checks*.

## 1. Identities Involved in a Delegation

A delegation workflow can involve **several distinct identities**:

| Concept | Question | Example |
| --- | --- | --- |
| **Delegator** | Where does the authority originate? | Mai, who holds permission to read R-17 |
| **Delegate / grantee** | Who is allowed to perform actions within the grant scope? | Binh |
| **Authenticated actor** | Which account/service is actually sending the current request? | `user-binh` |
| **Grant issuer / operator** | Who actually created the delegation binding in the system? | Mai directly, or an admin authorized to issue on behalf |
| **Approver** | Who approved the delegation if required by workflow? | Data governance department |
| **Resource owner** | Who owns the business object? | Finance team or user Mai |
| **Target resource** | On which object is the action performed? | Report R-17 |
| **Effective authorization context** | Which authority is being evaluated for the specific operation? | Binh using a grant from Mai for `report.read` on R-17 |

In the common scenario, Mai issues the grant to Binh herself, so `delegatorId = issuerId = user-mai`. However, if an **admin initiates a grant on Mai's behalf** under an approved workflow, `issuerId` may differ from `delegatorId`. That difference **must be recorded and checked**, never silently rewritten in audit logs as "Mai self-issued."

### Explicitly Identifying Actor and Delegator During Usage

```text
At grant time:
  authenticated actor  = user-mai
  delegator            = user-mai
  delegate             = user-binh
  resource             = tenant-A / report R-17
  granted action       = report.read
  duration             = 3 days

At use time:
  authenticated actor  = user-binh
  delegator            = user-mai (verified via grant)
  actual action        = report.read
  actual resource      = tenant-A / report R-17
  permission           = only when policy returns Permit
```

When Binh uses the grant, **Binh remains the actor**. Never overwrite `request.user` with Mai and skip auditing; never report that "Mai just accessed the report" if Binh performed the operation. If a service acts on behalf of Binh, you must still verify the **service actor**, **delegate**, and **delegator** along the permitted chain.

### Delegator Is Not Synonymous with Creator or Owner

Someone with an analyst role may be granted `report.read` on a resource without being the owner. Conversely, an owner may be restricted from `report.export` because the data is restricted. Therefore:

- `createdBy` records object creation history, not current delegation authority.
- `ownerId` is a relationship that can participate in policy, without making every permission automatically delegable.
- `delegatorId` is a specific principal, not a role like `"manager"`.
- The delegator's authority must be checked for the **exact action and resource**, not merely account existence.

## 2. Identity Proof: What Is the Source of Truth for the Delegator?

A request may contain a name, email, user ID, or tenant ID, yet that is only **untrusted input** until verified against an authenticated identity/authority.

| Signal | How It May Be Used | What Must Not Be Inferred |
| --- | --- | --- |
| `req.body.delegatorId` | Only a selector in a dedicated admin workflow | That the sender is the delegator |
| `X-On-Behalf-Of: user-mai` | Request input for the server to look up a grant | That a valid delegation already exists |
| `email=mai@example.test` | Display or looking up a user from verified data | Stable security identity; emails can change or be reused |
| `sub` in a token | Principal per issuer after proper token validation | Holding permissions in arbitrary tenants/resources |
| `iss`, `aud`, `exp`, `nbf` | Claims to verify per token contract | Proving delegation permission merely because a token is valid |
| `act` / actor claims | May represent the actor in a standardized, properly configured token delegation mechanism | That any token containing this field is valid evidence |
| Server-side delegation grant record | Identifies delegator–delegate pair, action, resource, duration | That the grant remains sufficient if the issuer's authority was revoked |
| Current membership/permissions | Checks scope and source authority per policy | That matching role names across two tenants permit cross-tenant access |

**Principle:** use a **stable principal identifier, namespaced by issuer and tenant when needed**, from an authoritative IAM/identity store. If IDs like `user-42` are used across multiple tenants, pair them with namespace/issuer or tenant so distinct identities are never mixed.

### Verifying Tokens Before Using the Subject

A token with a valid signature must still be checked for **issuer, audience, lifetime, intended purpose, algorithm, and mandatory claims** per the system contract. A token meant for service A is not automatically accepted at API service B. Binh's token must not become Mai's token merely by adding a header or JSON body field.

In OAuth 2.0 token exchange, actor/subject can be represented using tokens and claims via supported mechanisms (such as `act` in an appropriate profile). However, **never assume OBO/delegation** merely because an `act` claim appears: you must verify issuer/audience, token type, issuance flow, permissions, scope, chain, and exact claim semantics **with the specific identity provider**.

### Two Distinct Verification Checkpoints

1. **Grant-time:** who is requesting delegation creation? Did the delegator self-confirm and hold permission to delegate this action? If an admin issues on behalf, does the admin have that action and required approval/consent?
2. **Use-time:** who is actually calling the API? Is the caller the delegate recorded on the grant? Is the delegator still valid per use-time policy? Is the grant still active, matching action/resource/tenant, and unrevoked?

A grant validly created **yesterday** does not automatically produce Permit **today** if the delegator's authority was revoked or the resource moved to another tenant.

## 3. Identity Binding: Binding All Three Principals into One Grant

A delegation record should preserve the relationship:

```json
{
  "grantId": "dg-501",
  "tenantId": "tenant-A",
  "delegatorPrincipalId": "user-mai",
  "delegatePrincipalId": "user-binh",
  "issuedByPrincipalId": "user-mai",
  "resourceType": "report",
  "resourceId": "R-17",
  "actions": ["report.read"],
  "validFrom": "2026-11-28T10:00:00Z",
  "expiresAt": "2026-12-01T10:00:00Z",
  "status": "active",
  "version": 1,
  "maySubdelegate": false
}
```

This is an **illustrative schema**, not a universal standard across all systems. Each field guards against a different flaw:

- `delegatorPrincipalId`: which principal the authority originates from.
- `delegatePrincipalId`: **only this principal** may use the grant, unless policy explicitly supports a clear proxy mechanism.
- `issuedByPrincipalId`: user/service that issued the grant; may differ from delegator in an authorized admin workflow.
- `tenantId`, `resourceType`, and `resourceId`: prevent carrying a grant for R-17/A onto R-18/B.
- `actions`: restricts delegated operations; `read` does not include `export` or `approve`.
- `validFrom`, `expiresAt`, `status`, `version`: manages validity, revocation, and concurrency.
- `maySubdelegate`: whether the authority may be re-delegated; defaults to **false** in the example.

**A grant is authoritative data**, not arbitrary JSON uploaded by the delegate. If the system uses authority tokens instead of DB grants, the token must be signed/protected, audience-bound, and backed by an appropriate revocation/freshness strategy.

### A Granted Permission Can Have Multiple Sources

Binh may simultaneously have `report.read` directly from a viewer role and a read grant from Mai. When Mai's grant is revoked, Binh **may still read** via the viewer role. To conclude Binh has no remaining access, you must evaluate **effective permissions** across all sources: RBAC, ReBAC, ACLs, tenant, other delegations, and ABAC.

Conversely, holding a `report.read` grant must never elevate Binh to owner of R-17 or let Binh issue `report.read` onward to others.

## 4. Attenuation Principle: Cannot Delegate Broader Than Source Authority

Standard delegation must **narrow or preserve scope**, never expand it:

```text
Delegated authority ⊆ Delegator's delegable authority
                     ∩ Grant's action/resource scope
                     ∩ Delegate's allowed usage constraints
                     ∩ Resource/tenant/ABAC constraints
```

Examples:

- Mai holds `report.read` on R-17, not `report.export` → cannot issue an export grant for R-17.
- Mai holds `report.read` on R-17 in tenant A → grant does not apply to R-88 in tenant B.
- Mai holds read permission on R-17 until 30/11 → grant must not implicitly extend Mai's authority after the source right expires.
- Mai owns R-17 yet the resource carries `restricted` classification and policy forbids sharing → ownership cannot override that restriction.
- Mai holds the `approver` role → does not mean approval can be delegated if policy requires an independent checker personally executing it.

### Permission to Use Does Not Imply Permission to Delegate

A policy can define:

```text
canUse(Mai, report.export, R-17)      = true
canDelegate(Mai, report.export, R-17) = false
```

For example, exporting sensitive data may require each person to perform MFA individually and access under their own identity, disallowing delegated grants. Check **delegable permission** separately rather than assuming all usable permissions can be transferred.

### Both Grant-Time and Use-Time Require Controls

At grant time, verify Mai holds authority and the grant covers only delegable actions/resources. At use time, the application decides **whether Mai's current authority must be rechecked**. For sensitive actions or revocations needing timely effect, recheck or use a version/epoch/revocation-fence mechanism.

If a product uses a time-bounded authority snapshot and allows a grant to persist independently after Mai's role changes, that must be an **explicit authorization policy**, reviewed, time-bounded, audited, and compliant with revocation constraints—not an accidental side effect of reading stale grants.

## 5. Sequence Diagram for Creating and Using a Delegation

```mermaid
sequenceDiagram
    actor M as Mai - Delegator
    actor B as Binh - Delegate
    participant API as API / PEP
    participant IAM as Identity + Membership
    participant DB as Delegation Store
    participant PDP as Policy Decision
    M->>API: Create read grant R-17 for Binh
    API->>IAM: Authenticate Mai, tenant, source authority
    IAM-->>API: Trusted principal + scope
    API->>PDP: authorize delegation.create
    alt Not permitted or missing conditions
        PDP-->>API: DENY
        API-->>M: Do not create grant
    else Conditions satisfied
        PDP-->>API: PERMIT
        API->>DB: Save grant with delegatorId=Mai, issuerId=Mai
        DB-->>API: Grant dg-501 committed
        API-->>M: Confirm grant
    end
    B->>API: GET R-17 using grant dg-501
    API->>IAM: Authenticate actor Binh, membership
    API->>DB: Load real grant + report + Mai's source authority
    DB-->>API: Verified data
    API->>PDP: Binh / Mai / report.read / R-17 / context
    alt Grant wrong/expired/revoked or missing authority
        PDP-->>API: DENY
        API-->>B: Do not return R-17
    else PERMIT
        PDP-->>API: PERMIT
        API-->>B: Only R-17 data permitted to read
    end
```

**Separated responsibilities:** grant-time proves **the source of delegation**; use-time proves **who is using it and the scope of impact**. Never skip the use-time check simply because a grant ID looks valid or hard to guess.

## 6. Issuing Grants: Delegator Identity Must Come from the Real Actor

Simple API example:

```http
POST /tenants/A/reports/R-17/delegations
Content-Type: application/json

{
  "delegateUserId": "user-binh",
  "actions": ["report.read"],
  "durationHours": 72
}
```

In a **self-delegation** flow, the server must take `delegatorId` from the **authenticated principal**. The body neither needs nor should be allowed to decide `delegatorId`.

```ts
// PRINCIPALLY CORRECT:
const principal = await authenticate(request);
const delegatorId = principal.id; // Not req.body.delegatorId.
```

A dangerous flaw:

```ts
// WRONG: attacker self-declares the authority source.
await delegationRepository.create({
  delegatorPrincipalId: request.body.delegatorId,
  delegatePrincipalId: request.body.delegateUserId,
  action: request.body.action,
});
```

Checking merely that `delegatorId` *exists* in the DB is insufficient. User A could pass the real ID of admin B. You must bind **the requester** to the verified delegator identity or **a separately authorized admin issue-on-behalf action**.

### Admin Issuing on Behalf of a Delegator

A supported workflow might look like:

```text
Actor: security-admin Hanh
Delegator: Mai
Delegate: Binh
Issue action: delegation.issue_on_behalf
Approval: AR-51
Resource: R-17 / tenant A
```

In this case, `issuedBy=Hanh` and `delegator=Mai`. The server must verify **Hanh has admin permission to issue on behalf in the exact tenant/resource**, required approval/consent, and Mai's source authority; never turn Hanh's admin role into arbitrary power to spoof every delegator.

Audits must preserve **all three identities**. If the system has no issue-on-behalf workflow, **do not allow** clients to send a `delegatorId` differing from the authenticated actor.

### Receiving a Grant: Is Delegate Consent Required?

Some systems allow assigning a grant to a delegate without confirmation; others require the delegate to **accept**, acknowledging obligations and duration. If acceptance exists, verify the exact `delegatePrincipalId`; **acceptance cannot expand the actions/resources** authorized by the delegator.

Do not assume the recipient agreed to legal accountability merely because the system stored their name. That is a separate business policy.

## 7. Handling Multi-Tenancy and Resource Scope

Binh is a member of tenant A/P-10 and receives read permission for R-17. If Binh also belongs to tenant B, Mai's authority in A **does not carry over** into B.

| Request | Required Check |
| --- | --- |
| Use grant A to read R-17/A | Actor Binh active in A, valid grant, Mai holds source authority |
| Use grant A to read R-22/A | **DENY** if grant is bound only to R-17 |
| Use grant A to read R-17/B with colliding ID | **DENY** due to tenant mismatch |
| Use grant A to export R-17/A | **DENY** if grant has only `report.read` |
| Use grant A after Binh leaves tenant A | **DENY** if policy requires active membership |
| Use grant A after Mai's R-17 permission is revoked | **DENY** per source-authority recheck policy |
| Use grant A when R-17 moves to P-20 | Re-evaluate scope / new resource relationship |
| Use grant A after R-17 is marked restricted | Classification/ABAC rules may **DENY** |

Some products support **cross-tenant delegation** with dedicated sharing agreements. Authority must be granted on both source and recipient sides, managing consent, resource classification, duration, and dual-sided audits. This is an **explicitly designed exception**, not adding `OR isDelegated` to bypass tenant guards.

### Delegator Belonging to Multiple Tenants

Mai holds the finance role in A and the viewer role in B. When creating a grant, authority must be evaluated in the **resource's tenant**. Never take "Mai's highest role across all tenants" to construct an unscoped delegator entitlement.

## 8. Grant Data and Schema to Preserve Trusted Identity

Assume the application stores reports and grants in a database:

```text
reports(tenant_id, id, project_id, state, classification)
memberships(user_id, tenant_id, project_id, role, active)
delegation_grants(
  id, tenant_id, delegator_principal_id, delegate_principal_id,
  issued_by_principal_id, resource_type, resource_id,
  status, valid_from, expires_at, version, may_subdelegate
)
delegation_actions(grant_id, action)
```

Illustrative PostgreSQL DDL:

```sql
CREATE TABLE delegation_grants (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  delegator_principal_id UUID NOT NULL,
  delegate_principal_id UUID NOT NULL,
  issued_by_principal_id UUID NOT NULL,
  resource_type TEXT NOT NULL,
  resource_id UUID NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('active', 'revoked')),
  valid_from TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  may_subdelegate BOOLEAN NOT NULL DEFAULT FALSE,
  version BIGINT NOT NULL DEFAULT 1,
  CHECK (expires_at > valid_from),
  CHECK (delegator_principal_id <> delegate_principal_id)
);

CREATE TABLE delegation_actions (
  grant_id UUID NOT NULL REFERENCES delegation_grants(id),
  action TEXT NOT NULL,
  PRIMARY KEY (grant_id, action)
);
```

The schema may add `approvalId`, `createdAt`, `revokedAt`, `revokedBy`, `sourcePolicyVersion`, `sessionBinding`, and `chainParentGrantId` as needed. Tenant-scoped foreign keys, resource-type constraints, or ownership checks may require specialized tables or composite keys, since polymorphic `resource_type/resource_id` cannot directly form a single FK to the right table.

**Constraints do not replace authorization**: a grant whose delegator and delegate differ does not prove the issuer was authenticated, authorized to grant, or that all IDs belong to the right tenant.

### Querying Grants by Exact Actor, Action, Resource, and Tenant

```sql
SELECT g.id, g.delegator_principal_id,
       g.delegate_principal_id, g.issued_by_principal_id,
       g.valid_from, g.expires_at, g.version
FROM delegation_grants AS g
JOIN delegation_actions AS a ON a.grant_id = g.id
JOIN reports AS r
  ON r.tenant_id = g.tenant_id
 AND r.id = g.resource_id
WHERE g.id = :grantId
  AND g.status = 'active'
  AND g.tenant_id = :verifiedTenantId
  AND g.delegate_principal_id = :authenticatedActorId
  AND g.resource_type = 'report'
  AND g.resource_id = :reportId
  AND a.action = :actualAction
  AND g.valid_from <= CURRENT_TIMESTAMP
  AND g.expires_at > CURRENT_TIMESTAMP;
```

This query binds the grant to the **real actor and actual action**, yet **is insufficient** to return Permit. The PDP must still check Binh's and Mai's memberships, Mai's current source authority, resource/project/classification, MFA if applicable, and whether policy permits delegating that action.

Note: `:actualAction` must be **determined by the server handler**, not an `action=report.read` parameter self-declared by the client when calling export.

### Never Use OR to Accidentally Broaden Grants

```sql
-- WRONG: the OR branch can bypass actor/tenant constraints.
WHERE g.tenant_id = :tenantId
  AND g.delegate_principal_id = :actorId
   OR g.delegator_principal_id = :actorId;
```

An actor being the delegator on some grant does not mean they may **use the grant as a delegate**. Never mix both roles inside an ambiguous query condition.

## 9. TypeScript: Modeling Actor, Delegator, and Delegation Scope

Example policy for **reading and exporting reports** within a tenant, disallowing delegation of approve, share, or role assignment.

Assumptions:

- `viewer` has `report.read`; `analyst` has `report.read` and `report.export`.
- Actor Binh and delegator Mai must both be active members in the report's tenant/project.
- The grant may only be used by the **exact delegate**, on the **exact tenant and report**, within its validity window.
- The grant must be created by a valid issuer through the issuance flow. In this self-issue example, `issuedByPrincipalId` is the delegator.
- The delegator must still hold current source authority for the action; a user cannot transfer authority they have already lost.
- Export may execute only when the report is `published`, not `restricted`, the purpose is approved, and the delegate completed sufficiently fresh MFA.
- By default, **disallow** subdelegation; grants are invalid for unrecognized actions or missing attributes.

### 9.1. Types

```ts
type DelegableAction = "report.read" | "report.export";
type Role = "viewer" | "analyst";
type Classification = "internal" | "restricted";

type AuthenticatedPrincipal = {
  id: string;
  // Built from verified access token/session, not from body.
  sessionId: string;
};

type VerifiedMembership = {
  principalId: string;
  tenantId: string;
  active: boolean;
  role: Role;
  projectIds: readonly string[];
};

type Report = {
  id: string;
  tenantId: string;
  projectId: string;
  classification: Classification;
  state: "draft" | "published";
};

type DelegationGrant = {
  id: string;
  tenantId: string;
  delegatorPrincipalId: string;
  delegatePrincipalId: string;
  issuedByPrincipalId: string;
  resourceType: "report";
  resourceId: string;
  actions: readonly DelegableAction[];
  status: "active" | "revoked";
  validFromMs: number;
  expiresAtMs: number;
  version: number;
  maySubdelegate: boolean;
};

type TrustedUseContext = {
  nowMs: number;
  // Not req.body.mfaVerifiedAtMs.
  delegateMfaVerifiedAtMs: number | null;
  approvedExportPurpose: boolean;
};

type Decision =
  | { effect: "PERMIT"; reason: "DELEGATION_VALID" }
  | { effect: "DENY"; reason: string };

const ROLE_ACTIONS: Record<Role, ReadonlySet<DelegableAction>> = {
  viewer: new Set(["report.read"]),
  analyst: new Set(["report.read", "report.export"]),
};

const EXPORT_MFA_MAX_AGE_MS = 5 * 60 * 1000;
const deny = (reason: string): Decision => ({ effect: "DENY", reason });
```

TypeScript only describes shape. An object cast `as DelegationGrant` from the client **has zero trustworthiness**; grants must be loaded from an authoritative store, runtime-verified, and protected against tampering/substitution.

### 9.2. Computing the Delegator's Source Authority

```ts
function hasCurrentSourceRight(
  delegator: VerifiedMembership,
  action: DelegableAction,
  report: Report,
): boolean {
  if (!delegator.active ||
      delegator.tenantId !== report.tenantId ||
      !delegator.projectIds.includes(report.projectId)) {
    return false;
  }
  if (ROLE_ACTIONS[delegator.role]?.has(action) !== true) {
    return false;
  }
  if (action === "report.export") {
    return report.state === "published" &&
      report.classification !== "restricted";
  }
  return true;
}
```

This is an **illustrative entitlement condition**, not a substitute for a real application's full object-level/ACL/ABAC logic. If read access also depends on ownership, object grants, or classification, the function must enforce those checks. Never bypass the real resource merely because `delegator.role=analyst`.

### 9.3. PDP When the Delegate Uses a Grant

```ts
function authorizeDelegatedReportUse(input: {
  actor: AuthenticatedPrincipal | null;
  actorMembership: VerifiedMembership | null;
  delegatorMembership: VerifiedMembership | null;
  report: Report | null;
  grant: DelegationGrant | null;
  actionId: string;
  context: TrustedUseContext;
}): Decision {
  const {
    actor, actorMembership, delegatorMembership, report,
    grant, actionId, context,
  } = input;

  if (!actor || !actorMembership || !delegatorMembership ||
      !report || !grant) {
    return deny("TRUSTED_ATTRIBUTES_UNAVAILABLE");
  }

  // Deny by default: real action must belong to the delegable registry.
  if (actionId !== "report.read" && actionId !== "report.export") {
    return deny("ACTION_NOT_DELEGABLE");
  }
  const action: DelegableAction = actionId;

  if (!actorMembership.active || !delegatorMembership.active ||
      actorMembership.principalId !== actor.id ||
      delegatorMembership.principalId !== grant.delegatorPrincipalId) {
    return deny("IDENTITY_OR_MEMBERSHIP_INVALID");
  }
  if (grant.delegatePrincipalId !== actor.id ||
      grant.delegatorPrincipalId === actor.id) {
    return deny("DELEGATOR_DELEGATE_BINDING_INVALID");
  }

  if (grant.status !== "active" ||
      grant.resourceType !== "report" ||
      grant.resourceId !== report.id ||
      grant.tenantId !== report.tenantId ||
      actorMembership.tenantId !== report.tenantId ||
      delegatorMembership.tenantId !== report.tenantId) {
    return deny("TENANT_RESOURCE_OR_GRANT_MISMATCH");
  }

  if (!actorMembership.projectIds.includes(report.projectId) ||
      !delegatorMembership.projectIds.includes(report.projectId)) {
    return deny("PROJECT_SCOPE_DENIED");
  }

  if (!Number.isSafeInteger(context.nowMs) || context.nowMs <= 0 ||
      !Number.isSafeInteger(grant.validFromMs) ||
      !Number.isSafeInteger(grant.expiresAtMs) ||
      !Number.isSafeInteger(grant.version) || grant.version < 1 ||
      grant.validFromMs > context.nowMs ||
      context.nowMs >= grant.expiresAtMs ||
      grant.expiresAtMs <= grant.validFromMs) {
    return deny("GRANT_NOT_CURRENT");
  }
  if (grant.maySubdelegate || !grant.actions.includes(action)) {
    return deny("GRANT_ACTION_OR_CHAIN_DENIED");
  }

  if (!hasCurrentSourceRight(delegatorMembership, action, report)) {
    return deny("DELEGATOR_SOURCE_RIGHT_DENIED");
  }

  // Sample policy accepts only grants issued by the delegator themselves.
  // Admin-issuer flows require separate evidence and policy.
  if (grant.issuedByPrincipalId !== grant.delegatorPrincipalId) {
    return deny("ISSUER_NOT_SELF_DELEGATOR");
  }

  if (action === "report.export") {
    if (!context.approvedExportPurpose) {
      return deny("EXPORT_PURPOSE_NOT_APPROVED");
    }
    const at = context.delegateMfaVerifiedAtMs;
    if (at === null || !Number.isSafeInteger(at) ||
        at > context.nowMs ||
        context.nowMs - at > EXPORT_MFA_MAX_AGE_MS) {
      return deny("DELEGATE_RECENT_MFA_REQUIRED");
    }
  }

  return { effect: "PERMIT", reason: "DELEGATION_VALID" };
}
```

**Meaning of the code:**

1. The authenticated actor **is Binh**, never swapping `actor.id` to Mai.
2. `grant.delegatePrincipalId` must equal the **real `actor.id`** from the session.
3. `grant.delegatorPrincipalId` identifies who delegated; their membership and source authority are rechecked.
4. Tenant/project/resource/action/expiry all match; revoked grants are no longer valid.
5. `report.export` requires **Binh** himself to have completed MFA in a server-verified context.
6. The sample policy rejects grants whose issuer differs from the delegator, since an admin issue-on-behalf workflow is not implemented here.
7. Disallows subdelegation or undefined sensitive actions.

**Intentional limitations:** `hasCurrentSourceRight` does not yet check fine-grained ACLs or document state on read; real implementations must add those. `delegateMfaVerifiedAtMs` must be bound to the exact user/session by the verifier; never use a client-declared timestamp. If authority evidence from the IdP/relationship store fails, the PEP must never synthesize an empty membership and attempt to Permit.

### 9.4. PEP Reading a Report Using a Grant

```ts
async function readDelegatedReportEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  try {
    const grant = await delegationStore.findActiveById(
      request.params.grantId,
    );
    if (!grant) return forbidden();

    // Request URL selects tenant/report; DB verifies reality.
    const report = await reports.findOneScoped({
      tenantId: request.params.tenantId,
      reportId: request.params.reportId,
    });
    if (!report) return notFound();

    const actorMembership = await memberships.findActive({
      userId: principal.id, tenantId: report.tenantId,
    });
    const delegatorMembership = await memberships.findActive({
      userId: grant.delegatorPrincipalId, tenantId: report.tenantId,
    });
    // When authority data is insufficient: deny, do not fall back to actor role.
    const decision = authorizeDelegatedReportUse({
      actor: principal,
      actorMembership,
      delegatorMembership,
      report,
      grant,
      actionId: "report.read", // Fixed by handler.
      context: {
        nowMs: Date.now(),
        delegateMfaVerifiedAtMs: null,
        approvedExportPurpose: false,
      },
    });
    if (decision.effect !== "PERMIT") return forbidden();

    // Return only authorized projection; never return raw report from DB.
    const dto = await buildAuthorizedReportView({
      actorId: principal.id,
      delegatorId: grant.delegatorPrincipalId,
      report,
      action: "report.read",
    });
    await writeMandatoryDelegatedAccessAudit({
      actorId: principal.id,
      delegatorId: grant.delegatorPrincipalId,
      grantId: grant.id,
      issuerId: grant.issuedByPrincipalId,
      tenantId: report.tenantId,
      reportId: report.id,
      action: "report.read",
    });
    return ok(dto);
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable(); // Do not leak data on error.
  }
}
```

This is **pseudocode**; helpers must be implemented on the server. A production implementation also needs to load resources/grants from a **consistent source** commensurate with risk, check sensitive fields, guard against stale Permit caches, and guarantee mandatory auditing before emitting data. `request.params.grantId` is only a selector; knowing a grant ID does not mean being permitted to use it.

## 10. TypeScript: Creating a Delegation with Verified Source Identity

A grant-creation endpoint using **self-delegation only** (Mai may issue grants solely from Mai's own authority).

```ts
async function createReportDelegationEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  const delegateId = parseUserId(request.body.delegateUserId);
  const action = parseDelegableAction(request.body.action);
  const durationHours = parseBoundedHours(request.body.durationHours);
  if (!delegateId || !action || durationHours === null) {
    return badRequest();
  }
  // Reject extra fields like delegatorId, issuerId, isAdmin, tenantId.
  if (!hasExactlyAllowedKeys(
    request.body, ["delegateUserId", "action", "durationHours"],
  )) return badRequest();

  if (delegateId === principal.id) return badRequest();

  try {
    return await db.transaction(async (tx) => {
      const report = await tx.reports.findScopedForUpdate({
        tenantId: request.params.tenantId,
        reportId: request.params.reportId,
      });
      if (!report) return notFound();

      const delegator = await tx.memberships.findVerified({
        userId: principal.id,
        tenantId: report.tenantId,
      });
      const delegate = await tx.memberships.findVerified({
        userId: delegateId,
        tenantId: report.tenantId,
      });
      if (!delegator || !delegator.active ||
          delegator.principalId !== principal.id ||
          !delegate || !delegate.active ||
          delegate.principalId !== delegateId ||
          delegate.tenantId !== report.tenantId ||
          !delegate.projectIds.includes(report.projectId)) {
        return forbidden();
      }

      // Mandatory source condition, independent of whether policy
      // below handles the sourceEntitled flag properly.
      const sourceEntitled = hasCurrentSourceRight(
        delegator, action, report,
      );
      if (!sourceEntitled) return forbidden();

      // Must distinguish canUse from canDelegate.
      const mayIssue = await tx.policies.canDelegate({
        principalId: principal.id,
        tenantId: report.tenantId,
        reportId: report.id,
        action,
        delegatorMembership: delegator,
        sourceEntitled,
      });
      if (!mayIssue) return forbidden();

      // For sensitive actions, check issuer step-up/approval/consent
      // if required by policy; never skip.
      const issueRequirementsSatisfied =
        await tx.policies.verifyIssueRequirements({
          actor: principal,
          action,
          report,
          delegateId,
        });
      if (!issueRequirementsSatisfied) return forbidden();

      const nowMs = Date.now();
      const expiresAtMs = nowMs + durationHours * 60 * 60 * 1000;
      const grantId = createSecureGrantId();

      await tx.delegations.insert({
        id: grantId,
        tenantId: report.tenantId,
        resourceType: "report",
        resourceId: report.id,
        delegatorPrincipalId: principal.id,
        delegatePrincipalId: delegateId,
        issuedByPrincipalId: principal.id,
        actions: [action],
        validFromMs: nowMs,
        expiresAtMs,
        maySubdelegate: false,
        status: "active",
        version: 1,
      });
      await tx.audit.insert({
        actorId: principal.id,
        delegatorId: principal.id,
        delegateId,
        grantId,
        action: "delegation.create",
        tenantId: report.tenantId,
        resourceId: report.id,
        delegatedAction: action,
        result: "SUCCESS",
      });
      return created({ grantId });
    });
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable();
  }
}
```

This is **pseudocode**. `parseBoundedHours` must validate positive integers and tenant duration limits; `hasExactlyAllowedKeys` must handle objects/prototypes safely. `verifyIssueRequirements` must enforce MFA/approval/consent **from authoritative sources**, never trusting an `approved=true` flag. Every permission-related mutation needs transactions/idempotency and versioned policy governance.

**Important note:** do not accept `delegatorPrincipalId` or `issuedByPrincipalId` from the body in this endpoint. If issuing grants on behalf of others is needed, create a **separate endpoint and action**, rather than relaxing this function with `if (actor.isAdmin) use body.delegatorId` lacking review, approval, and scope.

## 11. On-Behalf-Of and Delegated Identity in Service-to-Service Calls

A real system may consist of:

```text
Browser (Binh)
    -> API Gateway
      -> Report API
        -> Export Worker
          -> Object Storage
```

The Report API may receive a valid token from Binh, then invoke the worker using a service credential. Logs must distinguish:

```text
current machine actor: service:report-worker
end-user delegate:    user-binh
delegator:            user-mai
grant:                dg-501
resource/action:      report:R-17 / report.export
tenant:               tenant-A
```

**Do not substitute names:** the service account is the actor of the current hop, yet does not become an independent human principal delegated by Mai. The worker must verify that the request originated from a trusted service and holds a valid **delegated task authorization**.

### Avoiding Confused Deputy

An attacker might call an internal API with broad DB privileges, passing `tenantId=B` and `delegatorId=admin-B` so the backend uses its service credential to read B's data.

Controls:

1. Gateway and services authenticate the **real caller** (end user + service hop).
2. Delegation evidence is verified, rather than accepting `X-User` or `On-Behalf-Of` headers from external networks.
3. Resource, tenant, action, audience, and duration are bound on every hop.
4. Workers accept jobs only from trusted sources with proper signatures/authorization; queue payloads are not permissions by themselves.
5. Broad-privilege service accounts never bypass the PEP of the resource and represented user.
6. Logs/audits record service actor, delegate, and delegator, avoiding attributing every action to a single ID.

### Multi-Level Delegation Chains

If Mai delegates to Binh and Binh wants to delegate onward to An:

```text
Mai ->[report.read R-17] Binh
Binh ->[report.read R-17] An
```

**Deny by default** if the initial grant disallows subdelegation. If supported by the product, each hop requires:

- Proof of a valid edge/hop and that the creator of that edge was authorized to delegate onward.
- Action/resource/tenant scope on the later hop **no broader** than the preceding hop.
- Total duration not exceeding the source grant's duration.
- Depth limits, cycle detection, and preventing grants from looping back to the same principal.
- Revocation of the source grant invalidating derived authority per policy.
- Sufficient information to audit the **original delegator**, each issuer/delegate, and the current actor.

Never infer that Binh **becomes a root delegator with full authority** merely because of Mai's read grant. In multi-level chains, clearly define **the current edge issuer** and **the root authority source**; otherwise, an intermediate hop could accidentally widen scope.

## 12. SoD: Delegator Identity Must Not Be Used to Self-Approve

Maker-checker requires the approver to be independent of the creator/material editor. Delegation must never become a way to **launder identity** and bypass Separation of Duties.

Example:

```text
Mai creates invoice I-17.
Mai delegates operations on I-17 to Binh.
Binh submits approve, "on behalf of Mai".
```

If policy forbids Mai from self-approving, Binh acting on behalf of Mai **may still fail independence** under the delegation model. For operations with personal approval accountability, organizations may **forbid delegation altogether**.

A safe SoD policy must inspect:

- The **maker/submitter/material editor** of the revision being approved.
- The **actual actor** of the request.
- The **delegator / represented principal(s)** in the chain.
- **Verified human identity** if one person holds multiple accounts.
- Proxy/delegation relationships and business independence rules.

If an action is delegable, simply checking `actor != maker` is insufficient. Check the identities of the delegator, executor, and represented parties per authoritative policy. Never let a new token with `sub=Binh` erase the history that Mai was the maker.

## 13. Delegator Lifecycle: Role Changes, Leaving Tenant, Deactivation

Delegation is safe only if the system handles identity and source-authority changes:

| Event | Required Action |
| --- | --- |
| Mai loses `report.read` on R-17 | Grants based on Mai's authority must lose validity per use-time/revocation policy |
| Mai leaves tenant A | Disallow continued use of invalid source authority |
| Mai changes name/email | Stable ID remains unchanged; audit display name may differ from historical name |
| Mai's account is deactivated | Check rules for halting delegations, handling queued jobs and existing grants |
| Binh leaves tenant A | Deny grant usage if active delegate membership is required |
| Grant expires | Never Permit; do not auto-extend via delegate's request |
| Mai manually revokes grant | Block grant usage after committed effective cutoff |
| Document moves project/tenant | Re-evaluate scope/grant and invalidate if appropriate |
| Policy changes delegable actions | Re-check per version/effectiveness rules |
| Service/IdP unavailable | Never assume `delegatorIdentityValid=true` |

If another person takes over an account or a user ID is reused after deletion, an old grant could accidentally apply to a new principal. **Security IDs must never be reused**; if identity migration is unavoidable, enforce safe linking, revocation, and auditing procedures.

### Grant Revocation and Caching

A cached `canActFor(Binh, Mai, R-17)=true` may linger after Mai revokes. For sensitive permissions, use appropriate TTLs, invalidation, versions/epochs, or a **revocation fence** at the PEP. Long-lived JWTs/capabilities are not automatically erased simply because a database row changed.

Never claim "instant revocation across every system" if workers, caches, policy graphs, or signed URLs can still authorize from stale state. Define and test **revocation effective latency**.

## 14. List, Search, Export, Cache, and File Downloads

A grant to read one report does not confer permission to view **every report in the same project**. Indirect data paths must preserve identity binding:

| Path | Risk | Control |
| --- | --- | --- |
| `GET /reports/R-17` | Swapping report ID to read R-18 | Grant matches resource and actor |
| `GET /reports` | Listing undelegated resources | Filter resource set by grants and other permissions |
| Search/index | Snippets from unauthorized reports | Tenant, object, field, delegated action scope |
| `COUNT(*)`/aggregates | Leaking counts/values outside scope | Policy for aggregates and scope |
| `POST /export` | Using read grant to export files | Separate export permission, MFA/purpose/audit |
| Bulk export | Grant for R-17 used on R-17..R-100 | Check every resource/action, batch contract |
| GraphQL | Nested resolver skips relation | PEP at every resource/field |
| Cache | Serving delegator's DTO to delegate | Cache key/scope/policy/field, re-project |
| Background worker | Permission at enqueue expired before run | Re-evaluate or separate task grant per policy |
| Signed URL | Link remains usable after revoke | TTL, audience/scope, and proper revocation mechanism |
| Audit | Recording only `delegatorId`, omitting actor | Record actor, delegator, issuer, and grant |

**Delegation does not exempt field-level authorization.** If Mai is allowed to read a version with masked account numbers, Binh must not see raw account numbers just because of a read grant. The PEP must apply masking/projection matching delegated authority and data policy.

## 15. Auditing: Who Acted Under Whose Authority?

Delegated access logs must distinguish **direct actor**, **authority source**, **issuer**, **delegate**, and **target**:

```json
{
  "eventType": "DELEGATED_ACCESS_DECIDED",
  "actorPrincipalId": "user-binh",
  "delegatorPrincipalId": "user-mai",
  "delegatePrincipalId": "user-binh",
  "issuedByPrincipalId": "user-mai",
  "grantId": "dg-501",
  "tenantId": "tenant-A",
  "resourceType": "report",
  "resourceId": "R-17",
  "action": "report.read",
  "decision": "PERMIT",
  "reasonCode": "DELEGATION_VALID",
  "grantVersion": 1,
  "policyVersion": "delegation-v4",
  "correlationId": "req-1901"
}
```

In multi-hop systems, add `serviceActorId`, `originalInitiatorId`, and a controlled chain ID. Never log raw access tokens, session cookies, signatures, recovery codes, or full report contents.

### Events to Distinguish

```text
DELEGATION_REQUESTED
DELEGATION_ISSUED
DELEGATION_ACCEPTED       // If policy requires acceptance.
DELEGATED_ACCESS_DENIED
DELEGATED_ACCESS_PERMITTED
DELEGATED_ACTION_COMMITTED
DELEGATION_REVOKED
DELEGATION_EXPIRED
DELEGATION_SYNC_FAILED
```

**PERMIT does not mean the business operation succeeded**: for instance, export permission was granted yet file generation failed. Audits must separate decision from business outcome, avoiding logging "file exported" when only policy evaluation passed.

If an admin issued a grant on Mai's behalf, never write `issuedBy=Mai` to make the history look tidy. Transparency about the issuer is essential for investigating unauthorized issuance.

## 16. Common Vulnerabilities Around Delegator Identity

| Flaw | Consequence | Prevention |
| --- | --- | --- |
| Trusting `delegatorId` in body | User claims an admin's authority | Self-delegation derives ID from authenticated principal |
| Trusting `X-On-Behalf-Of` | Bypassing grants via header | Use as selector only, then verify grant |
| Using email as identity key | Collisions/changes/reuse of address | Namespaced stable principal ID |
| Checking only token signature, skipping audience | Token for another service abused | Verify issuer/audience/purpose/expiry |
| Replacing `request.user` with delegator | Loses real actor, bypasses SoD/audit | Keep actor and delegator separate |
| Not storing `issuedBy` | Admin issues on behalf yet appears self-issued | Audit issuer separately from delegator |
| Having grant ID implies having access | Attacker uses leaked grant | Bind authenticated delegate, action, tenant, resource |
| Read grant accepted for export/approve | Action escalation | Exact action allowlist |
| Skipping source authority at use-time | Grant survives after delegator role revoked | Recheck or authority epoch per policy |
| Grant crosses resource tenant | Cross-tenant data leak | Two-sided tenant isolation |
| Checking role only, skipping report ID | BOLA/IDOR | Object-level and exact relation checks |
| Allowing subdelegation by default | Unbounded chain expansion | Default deny, scope attenuation, and depth |
| Worker trusts queue payload | Confused deputy via service account | Auth job + delegated task authorization |
| Using grant under delegator's MFA | Delegate bypasses personal step-up | Check real actor's context/assurance |
| Using delegator to bypass maker-checker | Self-approval via proxy | SoD over actor + represented identities |
| Using owner right to delegate any action | Bypasses classification/export restrictions | Independent delegable permission |
| Uninvalidated cache | Stale permission persists after revoke | Invalidation/version/revocation fence |
| Updating grant without audit | Lost traceability | Transaction/outbox and distinct events |
| Falling back to delegator ID on IdP/PDP error | Fail-open | Do not execute when grant cannot be proven |
| Body modifies status/revokedAt/version | Client tampers with grant lifecycle | Server-owned fields and conditional updates |

## 17. Testing Delegator Identity

Design fixtures with **two tenants, multiple roles, two reports, and colliding resource IDs** to uncover boundary flaws.

```text
Tenant A / Project P-10:
  Mai: active analyst; allowed to read and export R-17
  Binh: active viewer; is delegate in grant dg-501
  Lan: active viewer; not a delegate
  Hanh: active security-admin; no issue-on-behalf flow yet
  R-17: published, internal
  R-18: published, internal

Tenant B / Project P-10:
  Mai-B: analyst, different principal from Mai in tenant A
  R-17: published, internal (colliding ID in tenant B)

Grant dg-501:
  delegator=Mai/A, delegate=Binh/A, issuer=Mai/A
  tenant=A, resource=R-17, actions={report.read}
  active, valid for 3 days, maySubdelegate=false
```

| Case | Scenario | Expected |
| --- | --- | --- |
| 1 | Binh uses dg-501 to read R-17/A | **PERMIT** if other conditions hold |
| 2 | Lan uses Binh's grant ID dg-501 | **DENY** because actor differs from delegate |
| 3 | Binh sets `delegatorId=Hanh` in JSON | Does not alter the real grant |
| 4 | Lan calls create grant with `delegatorId=Mai` | Reject field or issue only from Lan per contract |
| 5 | Binh uses dg-501 to read R-18/A | **DENY** because resource differs |
| 6 | Binh uses dg-501 to read R-17/B with colliding ID | **DENY** because tenant differs |
| 7 | Binh uses dg-501 for `report.export` | **DENY** because action not in grant |
| 8 | Binh uses dg-501 for `report.approve` | **DENY**; action not delegable |
| 9 | Mai's read permission on R-17 revoked before Binh uses | **DENY** per source-recheck policy |
| 10 | Binh removed from tenant A membership | **DENY** |
| 11 | Mai deactivated / leaves A | **DENY** |
| 12 | Grant expired | **DENY** |
| 13 | Grant before validFrom | **DENY** |
| 14 | Grant revoked | **DENY** |
| 15 | Grant still active yet anomalous version/config | Never auto-Permit |
| 16 | Grant issuer differs from Mai in self-issue policy | **DENY** or separate admin workflow |
| 17 | Hanh attempts issue-on-behalf via self-issue endpoint | **DENY** |
| 18 | Approved admin issue-on-behalf, actor differs from delegator | Permit only in dedicated workflow with audited issuer |
| 19 | Mai grants `report.export` after losing export right | Do not create grant |
| 20 | Mai grants read exceeding policy max duration | Clear rejection / duration limit |
| 21 | Create request has `isAdmin=true` | Does not elevate authority |
| 22 | Binh sends `X-On-Behalf-Of=Mai` without a grant | **DENY** |
| 23 | Token meant for another audience | Not authenticated to use grant |
| 24 | Expired token yet body has valid delegator | **DENY** |
| 25 | User ID/email reused | Prevent old grant from applying to new principal |
| 26 | R-17 moves to P-20, Binh only in P-10 | **DENY** |
| 27 | R-17 changes to classification restricted | Read/export per new policy; grant cannot bypass restriction |
| 28 | Mai gives Binh read grant; Binh delegates onward to An | **DENY** because maySubdelegate=false |
| 29 | Permitted chain yet later hop grants broader scope | **DENY** |
| 30 | Permission cache remembers grant after revoke | Never Permit contrary to revocation contract |
| 31 | Worker reads job with client-supplied `delegator=Mai` | Never treat payload as grant |
| 32 | Worker runs after dg-501 expires | Do not execute per run-time policy |
| 33 | GraphQL resolver returns restricted field outside grant | Do not leak data |
| 34 | Bulk export includes R-17 and R-18 | Do not use R-17 grant to export R-18 |
| 35 | Mai is maker, Binh approves "on behalf of Mai" | **DENY** if forbidden by SoD/policy |
| 36 | One person uses two accounts to create + use grant to self-approve | Check verified human identity if required by policy |
| 37 | Grant store/IdP timeout | **Fail closed**; never fall back to headers |
| 38 | PDP returns NOT_APPLICABLE/INDETERMINATE | Do not execute |
| 39 | Mandatory audit insert fails during grant-issuance transaction | Rollback, grant not issued |
| 40 | Grant revoked concurrently with usage request | Respect committed consistency/revocation boundary |
| 41 | Search/list using grant R-17 | Do not list R-18 |
| 42 | Mai's response cache served to Binh | Do not leak fields outside delegate's permissions |
| 43 | Signed URL for R-17 requested by Binh after revoke | Do not issue URL from expired/revoked grant |
| 44 | Binh holds direct viewer role after grant revoke | May still read via **independent authority**, not the grant |
| 45 | Audit records only Mai and omits Binh | Test must catch missing actor |
| 46 | Admin A attempts to use issuer role to issue grant in B | **DENY** cross-tenant |

### Integration Test Pseudocode

```ts
test("cannot self-declare another user's delegatorId", async () => {
  const response = await api.post(
    "/tenants/A/reports/R-17/delegations",
  ).asUser("user-lan")
   .withBody({
     delegateUserId: "user-lan",
     delegatorId: "user-mai",
     action: "report.read",
     durationHours: 24,
   });

  expect(response.status).not.toBe(201);
  expect(await grants.countIssuedFor("user-mai", "R-17")).toBe(0);
});

test("leaked grant ID cannot be used by another user", async () => {
  const response = await api.get(
    "/tenants/A/reports/R-17/delegated/dg-501",
  ).asUser("user-lan");

  expect(response.status).not.toBe(200);
  expect(response.body).not.toContain("R-17-secret");
});

test("when delegator loses permission, delegate cannot borrow stale right",
  async () => {
    await roles.revokeAction("user-mai", "report.read", "R-17");
    const response = await api.get(
      "/tenants/A/reports/R-17/delegated/dg-501",
    ).asUser("user-binh");

    expect(response.status).not.toBe(200);
    expect(response.body).not.toContain("R-17-secret");
  }
);

test("read grant does not authorize export", async () => {
  const response = await api.post(
    "/tenants/A/reports/R-17/export",
  ).asUser("user-binh")
   .withHeader("X-Delegation-Grant", "dg-501");

  expect(response.status).not.toBe(200);
  expect(await exports.countFor("R-17")).toBe(0);
});
```

This is **pseudocode**; helpers/routes may differ in real systems. If Binh holds a direct viewer role, the test "when delegator loses permission, Binh cannot read" must **force the request through the delegation path**, or the fixture must give Binh no independent read permission. Never confuse **delegation denied** with every other permission source also being denied.

## 18. Case Study: Manager Delegating Within a Tenant

An order management platform has the following data:

- Tenant A has projects P-1 and P-2; tenant B has a different P-1.
- Mai is manager of tenant A/P-1, with `order.read` and `order.update` on O-10; no `order.approve`.
- Binh is an analyst in tenant A/P-1.
- Lan is an auditor in tenant A/P-2.
- An is manager of tenant B/P-1.
- Grant G-10 was self-issued by Mai to Binh, solely for `order.read` on O-10/A for two days, no onward delegation.
- Mai had `order.read` revoked after the first day, before Binh's next use of the grant.

| Request | Suggested Outcome |
| --- | --- |
| Binh uses G-10 to read O-10/A before Mai loses permission | **ALLOW** if other conditions hold |
| Binh uses G-10 to edit O-10/A | **DENY** because grant lacks `order.update` |
| Binh uses G-10 to read O-20/A | **DENY** because resource differs |
| Binh uses G-10 to read O-10/B with colliding ID | **DENY** because tenant differs |
| Binh uses G-10 after Mai loses permission to read O-10 | **DENY** per source-authority check policy |
| Lan/P-2 uses Binh's grant ID G-10 | **DENY** because actor differs from delegate and scope |
| Binh sends `delegatorId=An` to read O-10/B | Cannot arbitrarily switch delegation source |
| Mai delegates `order.approve` even though Mai lacks it | **DENY** at grant-time |
| Binh tries to delegate onward to Lan | **DENY** because subdelegation is disallowed |
| Support admin A issues a grant in Mai's name without approval | **DENY** if workflow requires approval |
| Backend loses connection to delegation store | **Do not read/edit via delegation**, fail closed |
| Mai revokes G-10, Binh still has another role allowing reading O-10 | May read via independent permission, **not via G-10** |

**Question 1:** If operator Hanh is allowed to create a grant on Mai's behalf under an approved workflow, who should the audit record as `issuedBy`?

**Answer:** `issuedBy=Hanh`, `delegator=Mai`, and `delegate=Binh`, along with approval, tenant/resource/action, grant ID, timestamp, and policy version. Never record Mai as the requester if Mai did not submit it directly.

**Question 2:** Why is `request.user = delegator` a dangerous design pattern when handling delegated requests?

**Answer:** It can obscure the **actual actor**'s identity, corrupt audit logs, bypass delegate restrictions, open confused-deputy paths, and violate maker-checker. Keep **actor, delegator, issuer, and delegated authority** as separately verified components, then feed all of them into the decision.

### Design Practice Exercise

Design a minimal `DelegationGrant` for `order.read` in tenant A with fields:

```text
grantId, tenantId, delegatorPrincipalId, delegatePrincipalId,
issuedByPrincipalId, resourceType, resourceId, action,
validFrom, expiresAt, status, version, maySubdelegate
```

Describe:

1. Which fields must be **server-owned**?
2. At grant creation, how do you prove `delegatorPrincipalId` is **who actually delegated**?
3. In an admin issue-on-behalf workflow, which identity differs from the delegator?
4. At use-time, which identity from the request must `delegatePrincipalId` be compared against?
5. When the delegator loses source authority, what happens under your chosen policy?
6. How do you prevent a grant in A from being used in tenant B with a colliding resource ID?
7. If subdelegation is enabled, how do you bound each hop's scope?
8. Which audits and tests detect a service claiming authority under the delegator's name?

An appropriate solution will feature **strong identity binding, narrow scope, clear re-evaluation/revocation, server-side PEP, and full provenance auditing**.

## Key Takeaways

**Delegator identity** is the **verified identity of the principal serving as the source of delegated authority**, not a client-declared ID string. Keep **delegator, delegate, authenticated actor, grant issuer, approver, and represented principal** separate. At grant time, prove the right party/scope/delegable permission; at use time, bind the grant to the **exact actor, tenant, resource, action, duration, and currently valid source authority**. Delegation does not automatically override RBAC, ABAC, object-level authorization, tenant isolation, MFA, or Separation of Duties. Never use `on-behalf-of` headers or service accounts to impersonate; disallow subdelegation by default; handle revocation/caches/workers properly and audit all identities accurately. Whenever source authority or a valid grant cannot be proven, **deny by default and fail closed**.
