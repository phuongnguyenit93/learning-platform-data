# Delegation Scope

## Learning Objectives

After this lesson, you will be able to:

1. Explain **delegation scope** as the bounded set a principal is allowed to **delegate** to another principal, rather than a mechanism that turns the recipient into the grantor.
2. Model scope across **tenant, resource/object, action, field, duration, audience, purpose, and context conditions**; distinguish requested scope, granted scope, and effective scope at execution time.
3. Apply the **no privilege amplification** principle: a grant must not exceed the grantor's delegable authority and policy; never use client-declared roles, tokens, or fields as a source of authority.
4. Design **server-side PEP/PDP** enforcement, RBAC/ABAC/ACL, tenant isolation, chain/re-delegation handling, **on-behalf-of** workers, expiration, revocation, and auditing.
5. Write TypeScript examples, analyze **confused deputy**, scope confusion, cross-tenant, BOLA/IDOR, and stale grant vulnerabilities, and build a test matrix.

## 1. What Is Delegation Scope?

**Delegation** is when one principal (**grantor**) permits another principal (**grantee/delegate**) to perform **specific actions** under conditions allowed by policy. **Delegation scope** describes the **exact boundaries** of the granted authority.

Consider a multi-tenant reporting platform:

- Lan is an editor in tenant **North** and owns report **R17**.
- Lan wants Binh to help review R17's contents for two hours.
- Policy allows Lan to delegate **`report:read` on R17** to Binh, strictly within tenant North, through the reports API, with no file export, editing, sharing, or forwarding of the grant.
- Binh can read R17 **via the active valid grant**, but cannot read R18, export R17, or use the grant in tenant South.

```text
Grantor: user:lan (editor@North, owner R17)
Grantee: user:binh (viewer@North)
Resource: report:R17@North
Actions: [report:read]
Audience: report-api
Valid: [10:00, 12:00) per server clock
CanReDelegate: false

Request: Binh reads R17 in North at 11:00 via report-api
  -> may PERMIT after verifying all facts

Request: Binh exports R17 / reads R18 / accesses in South
  -> DENY; outside scope
```

**A grant only creates the ability to request access within the granted scope; it does not guarantee every request will be permitted.** An account may be locked, the tenant suspended, the object's owner changed, the grantor's role revoked, or the context may no longer satisfy policy.

## 2. Distinguishing Principals and Authority Sources

| Term | Role | Trusted Evidence |
| --- | --- | --- |
| **Grantor** | Party holding authority and allowed to delegate part of it | Identity + membership + ownership/ACL + `delegate` permission from server |
| **Grantee / delegate** | Recipient of bounded authority | Authenticated user/service identity; exact grant binding |
| **Actor** | Principal **invoking the current request** | Verified session, token, or workload identity |
| **Resource owner** | Owner of the targeted resource | Object record in DB with tenant scope |
| **Executor** | Service/worker executing the task | Independently authenticated workload principal |
| **Approver** | Person approving the grant if required by policy | Active approval record from an authoritative system |
| **PAP** | Manages policy and delegation ceilings | Permission catalog, grant ceilings, workflows, and versions |

Do not conflate:

- **Grantor** with **current actor**: Lan creates the grant at T1, while Binh is the actor reading at T2.
- **Grantee** with **executor**: a job may execute under a service account, yet the job was created to serve Binh.
- **Resource owner** with **tenant admin**: a tenant admin does not automatically have permission to delegate every member's private data.
- **Holder of a permission** with **party allowed to forward it**: holding `report:read` does not imply holding `report:delegate`.

**Impersonation is not delegation.** A service "pretending to be Lan" by swapping `actorId` erases the boundary between requester and executor; proper delegation preserves **provenance**: who issued, who used, on which resource, and for what purpose.

## 3. How Do Direct Permissions, ACLs, Roles, and Delegated Grants Differ?

| Mechanism | Typical Use | What Must Be Checked |
| --- | --- | --- |
| **RBAC** | `editor@North` may edit reports within authority | Role has tenant scope, active/expiry |
| **ACL / object-level** | Binh is listed as `read` on R17 | Grant is bound to the right resource and principal |
| **ABAC** | Read only when document is active, account valid, MFA/device if needed | Attributes are trusted and fresh |
| **Delegation** | Lan grants Binh `report:read` on R17 until 12:00 | Grantor is allowed to issue, grantee matches, action/resource/tenant/time/audience match |
| **OAuth scope** | Token carries `reports.read` string | Token is valid and scope is an **API boundary**, not yet proof of reading R17 |
| **Workload permission** | Worker may execute `report-export-worker:execute` | Workload scope, job record, and requester permissions if running on-behalf-of |

A permission may be represented in an ACL or a delegation table depending on design. The key distinction in this lesson is **provenance, boundedness, revocability, and re-evaluation of source authority**. A validly signed/identified grant in a table must still be checked against active policy.

## 4. Multi-Dimensional Scope Model

A delegation should never be just `role=editor` or `canAccess=true`. Treat scope as a set of constraints:

| Dimension | Example | Risk If Omitted |
| --- | --- | --- |
| **Tenant** | `North` | Using North permissions to read South |
| **Resource type** | `report` | Using a report grant for invoices/HR records |
| **Resource ID / object set** | `R17` or server-approved set | Reading R18 simply by changing the ID (BOLA) |
| **Action** | `report:read` | Escalating from read to export/update/delete |
| **Field/column** | Aggregated data only, hiding salary/PII | Sensitive fields leaking via response/export |
| **Row/filter** | Only an approved subset of records | "Read" becoming a full data dump |
| **Not-before / expiry** | `10:00 ≤ now < 12:00` | Grant lives indefinitely |
| **Audience/service** | `report-api` | Token reused against an admin API or different environment |
| **Environment/context** | Production, fresh MFA, compliant device | Using grant in an inappropriate context |
| **Purpose/workflow** | Viewing to support R17 review | Repurposing grant for unauthorized processing |
| **Quota/limit** | Maximum 20 reads, no bulk export | Excessive extraction beyond need |
| **Delegation depth** | `0` (cannot re-delegate) | Uncontrolled grant chains |

Not every application needs all dimensions; however, **every dimension affecting authorization must be explicitly defined and tested**. If policy does not specify delegation for a resource/action, the safe default is **do not issue**.

### Requested, Granted, and Effective Scope

```text
requestedScope    = what the user asks to grant
grantableScope    = authority the grantor is actually allowed to delegate
policyCeiling     = limits enforced by PAP/tenant/resource/context
storedGrantScope  = scope approved and persisted by the server
liveConditions    = authority and conditions still valid at usage time

effectiveScope =
  storedGrantScope
  INTERSECT grantableScope
  INTERSECT policyCeiling
  INTERSECT liveConditions
```

This is a **mental model**, not an automatic formula for an engine to process arbitrary attributes. For boolean permissions, `PERMIT` occurs only when the request satisfies **all** required conditions. When a mandatory data source is unavailable, never fall back to a broader scope set.

## 5. Principle of No Privilege Amplification

**Delegation must not grant what the grantor lacks authority to delegate.** Even when a grantor is permitted to use a feature, they may not be permitted to **re-assign** it.

Examples:

| Lan's Authority | Lan Requests to Grant Binh | Result Under Sample Policy |
| --- | --- | --- |
| Owner of R17, editor North, holds `report:delegate-read` | Read R17 for 2 hours | May `PERMIT` |
| Allowed to read R17 but lacks `delegate-read` | Read R17 | `DENY` |
| Owner of R17 but not allowed to export PII data | `report:export` R17 | `DENY` |
| Owner of R17, does not own R18 and lacks grantable ACL | Read R18 | `DENY` |
| Editor in North | Read R17 with tenant South | `DENY` |
| Granted read on R17, `canReDelegate=false` | Binh delegates read R17 to Cuong | `DENY` |
| Grantor loses permission while grant is unexpired | Binh continues using grant | `DENY` per revalidation policy in lesson |

Always **compute scope on the server**, never accepting a `permissions=["*"]` blob with superficial checks. For sensitive operations like `tenant:delete`, `billing:refund`, `policy:publish`, or `owner:transfer`, policy may forbid delegation altogether.

## 6. Tenant Isolation When Issuing and Using Grants

A tenant ID from a URL or body is only a **selector**. To delegate within tenant North, the server must verify:

1. **Grantor** has active membership and delegable permission in North.
2. **Grantee** exists, is active, and is eligible to receive grants in North per policy.
3. **Resource** R17 actually belongs to North; lookup must be scoped by `id + tenant`.
4. **Grant record** is created with `tenantId=North` from verified context, never accepting a client-substituted value.
5. **Usage request** targets the exact resource R17@North, action, audience, and principal recorded in the grant.

```text
Lan:
  role editor @ North
  role viewer @ South

Grant: Lan -> Binh, read R17 @ North

Binh -> GET /tenants/South/reports/R17
  DENY even if R17 is a valid ID in North.

Binh -> GET /tenants/North/reports/R18
  DENY even though R18 is in the same tenant and Binh knows the ID.
```

In multi-tenant systems, even `tenant_admin@North` **does not automatically confer permission** to issue grants in South or bypass object-level permissions on R17. If **cross-tenant** delegation is supported, it requires a dedicated workflow with mutual consent, data-residency checks, policies of both tenants, and explicit purpose; the example in this lesson **disallows it**.

## 7. Delegation Depth and Authority Chains

Chain:

```text
Lan --[read R17, 2h]--> Binh --[read R17, 1h]--> Cuong
```

When **re-delegation is disallowed by default**, Binh's request must be rejected because `canReDelegate=false` or `remainingDepth=0`.

If a product permits onward delegation, design at minimum:

- Each child grant carries **parentGrantId** and provenance chain, never creating a "fresh root right."
- Child grant scope **is a subset** of parent grant scope and the issuer's currently delegable authority.
- `expiresAt(child) ≤ expiresAt(parent)`, with audience/resource/action no broader.
- `depth(child) < depth(parent)`; bound depth, cycles, fan-out, and grant count.
- Revoking/expiring a parent grant renders child grants **invalid** per policy; the engine must inspect ancestors or use a reliable invalidation mechanism.
- Audits record the original grantor, the actor issuing each hop, and the end user.

**Never infer forwarding permission** from the fact that Binh can read R17. Re-delegation requires a dedicated action, explicit policy, and an enforcement point verifying every edge.

## 8. Tokens, OAuth Scopes, and Capabilities: Do Not Confuse Them

### OAuth / Access Tokens

An access token carrying `scope=reports.read` can restrict which category of endpoints the token may call. **It does not by itself prove** the user may read R17 in North. The server must still verify tenant, object, ACL, delegation grant, and context.

### JWTs Containing Delegation Claims

A JWT with a valid signature does not mean **the grant is still effective**. You must verify issuer, audience, signature/algorithm per configuration, `exp`/`nbf`, token type, grantee, tenant, resource, action, applicable policy, and revocation state if required. Never accept a simply decoded JWT payload as an authority source.

### Capability Tokens

A capability can directly confer a specific right upon **the token bearer**. That differs from an identity-bound grant. You must protect the token as a secret, prevent leakage/replay, bound resource/action/audience/TTL, and define revocation. Never automatically treat **any grantId or Object ID** as a capability.

### On-Behalf-Of (OBO)

One service may call another service **on behalf of** a user. Token exchange / delegation tokens must preserve boundaries: who the original user is, which service is acting, which audience/scope applies, and for how long. The service's workload identity is still needed, and the backend must not treat it as a "superuser" bypassing OBO grant and object checks.

**Rule:** A token may carry **evidence or permission bounds**, but the **actual decision** belongs to the server/PDP based on verified facts and current state.

## 9. Lifecycle of a Delegation Grant

```mermaid
flowchart TD
    A[Grantor requests grant creation] --> B[PEP authenticates actor and validates scope]
    B --> C[PIP loads role, owner, grantee, tenant]
    C --> D[PDP checks delegate action and ceiling]
    D --> E{PERMIT?}
    E -->|No| X[DENY; do not create grant; audit attempt]
    E -->|Yes| F[Transaction: create scoped grant + audit/outbox]
    F --> G[Grantee sends request with grantId]
    G --> H[PEP authenticates grantee, loads grant from DB]
    H --> I[PDP checks action/object/tenant/audience/time]
    I --> J[Revalidate grantor and current state]
    J --> K{Final PERMIT?}
    K -->|No| Y[DENY; do not execute]
    K -->|Yes| L[Execute action strictly within scope]
```

Common states: `pending` (if consent is required), `active`, `revoked`, `expired`. Additional states such as `suspended`, `consumed`, or usage counters may be recorded depending on business logic.

**Critical point:** `PERMIT` at **grant creation** does not guarantee `PERMIT` at **grant usage** minutes later. Under this lesson's policy, if Lan ceases to be editor/owner of R17 or Binh loses membership, the grant must become ineffective even if the record still reads `active`.

## 10. JSON Example: Server-Created Grant Record

```json
{
  "grantId": "dg-017",
  "grantType": "user-to-user",
  "grantorId": "user:lan",
  "granteeId": "user:binh",
  "tenantId": "North",
  "resourceType": "report",
  "resourceIds": ["R17"],
  "allowedActions": ["report:read"],
  "audience": "report-api",
  "purposeCode": "REVIEW_REPORT",
  "notBefore": "2026-11-28T10:00:00Z",
  "expiresAt": "2026-11-28T12:00:00Z",
  "canReDelegate": false,
  "remainingDepth": 0,
  "status": "active",
  "grantVersion": 1,
  "policyVersion": "delegation-read-v1"
}
```

**This is a server-managed record**, not JSON for the client to submit directly to gain permissions. The client may propose `newGranteeId`, `resourceId`, `requestedActions`, and duration within contract limits; the server **binds** `grantorId` from the session, caps duration, checks action/resource, and generates `grantId`/status/audit.

If `purposeCode` is present, it must belong to an allowlist and be used in the proper workflow. A self-declared `purpose=urgent` string does not waive MFA or expand actions. If a usage quota exists, the counter/claim must be **atomic**, not merely decremented in application memory.

## 11. Concrete Policy: Delegating Read Access to One Report

Assume:

- Report R17 belongs to tenant North; `ownerId=user:lan`, `status=active`, `classification=internal`.
- Lan has active role `editor@North` and owns R17; policy permits an owner-editor to **delegate read access on internal reports**.
- Binh has active membership `viewer@North`, account unlocked; Binh lacks an ACL to read R17.
- The grant allows only `report:read` on **R17** in **North**, max duration **2 hours**, audience `report-api`, no re-delegation, no export.
- The delegated read endpoint returns only **projection `id/title/summary`**. If full data or sensitive fields require a different policy, do not reuse this path to return the entire ORM entity.
- The grant **loses validity when Lan is no longer owner/editor**, or Binh loses valid membership; this is the **use-time revalidation** choice.

| Phase | Subject/Action | Mandatory Invariant |
| --- | --- | --- |
| **Issue** | Lan calls `report:delegate-read` on R17 | Lan owns R17, role editor@North, report allows delegation, Binh active@North, TTL ≤ 2 hours |
| **Use** | Binh calls `report:read` R17 with `grantId` | Grant active, bound to Binh/Lan/R17/North, time valid, audience matches, Lan's authority still valid, Binh still eligible |
| **Export** | Binh calls `report:export` | `DENY` because action is outside grant; cannot use read grant to export |
| **Re-delegate** | Binh wants to grant Cuong read | `DENY` because grant has `canReDelegate=false` |
| **Other resource** | Binh uses R17 grant to read R18 | `DENY` due to object mismatch |

This is an **illustrative policy**, intentionally narrow so scope is clear. Another application may allow multiple resources, field/row limits, or approvals; each extension needs its own policy and tests.

## 12. TypeScript: Fact Contract for the PDP

The code snippets below are **TypeScript pseudocode**, not a complete library. Facts inside `Facts` must be fetched by the server via session/IdP, tenant membership store, database, and grant store. **TypeScript types do not validate JSON data at runtime**.

```ts
type Effect = "PERMIT" | "DENY";
type Role = "viewer" | "editor";
type GrantStatus = "active" | "revoked";

type User = {
  id: string;
  active: boolean;
};
type Tenant = {
  id: string;
  status: "active" | "suspended";
};
type Membership = {
  subjectId: string;
  tenantId: string;
  role: Role;
  active: boolean;
  expiresAtMs: number;
};
type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "active" | "archived";
  classification: "internal" | "restricted";
  delegationEnabled: boolean;
  version: number;
};
type DelegationGrant = {
  id: string;
  tenantId: string;
  grantorId: string;
  granteeId: string;
  resourceType: "report";
  resourceId: string;
  allowedActions: string[];
  audience: "report-api";
  createdAtMs: number;
  notBeforeMs: number;
  expiresAtMs: number;
  canReDelegate: boolean;
  remainingDepth: number;
  parentGrantId: string | null;
  status: GrantStatus;
  version: number;
};
type TrustedContext = {
  verifiedActorId: string;
  requestedTenantId: string;
  action: string;
  audience: string; // Determined by service/route, not from body.
  nowMs: number; // Trusted server clock.
};
type IssueFacts = {
  grantor: User | null;
  grantorMembership: Membership | null;
  grantee: User | null;
  granteeMembership: Membership | null;
  tenant: Tenant | null;
  report: Report | null;
  requestedPermission: string;
  requestedDurationMs: number;
  context: TrustedContext | null;
};
type UseFacts = {
  grantee: User | null;
  granteeMembership: Membership | null;
  grantor: User | null;
  grantorMembership: Membership | null;
  tenant: Tenant | null;
  report: Report | null;
  grant: DelegationGrant | null;
  context: TrustedContext | null;
};
type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "delegated-report-read-v1";
const MAX_GRANT_MS = 2 * 60 * 60 * 1000;

function decide(effect: Effect, reason: string): Decision {
  return { effect, reason, policyVersion: POLICY_VERSION };
}

function validUser(u: User | null): boolean {
  return !!u && u.active === true &&
    typeof u.id === "string" && u.id.length > 0;
}

function validMembership(
  m: Membership | null, user: User | null,
  tenantId: string, nowMs: number
): boolean {
  return validUser(user) && !!m &&
    m.active === true &&
    m.subjectId === user!.id &&
    m.tenantId === tenantId &&
    (m.role === "viewer" || m.role === "editor") &&
    Number.isSafeInteger(m.expiresAtMs) &&
    m.expiresAtMs > nowMs;
}

function validContext(c: TrustedContext | null): boolean {
  return !!c && typeof c.verifiedActorId === "string" &&
    c.verifiedActorId.length > 0 &&
    typeof c.requestedTenantId === "string" &&
    c.requestedTenantId.length > 0 &&
    Number.isSafeInteger(c.nowMs) && c.nowMs >= 0 &&
    c.audience === "report-api";
}

function validDelegableReport(
  r: Report | null, tenant: Tenant | null, tenantId: string
): boolean {
  return !!tenant && tenant.id === tenantId &&
    tenant.status === "active" &&
    !!r && typeof r.id === "string" && r.id.length > 0 &&
    r.tenantId === tenantId &&
    typeof r.ownerId === "string" && r.ownerId.length > 0 &&
    r.status === "active" &&
    r.classification === "internal" &&
    r.delegationEnabled === true &&
    Number.isSafeInteger(r.version) && r.version >= 0;
}
```

## 13. Issuance PDP: Grantor Must Actually Hold Delegation Authority

```ts
function authorizeDelegationIssue(f: IssueFacts): Decision {
  const { grantor, grantorMembership: gm,
    grantee, granteeMembership: rm,
    tenant, report, requestedPermission, requestedDurationMs,
    context: c } = f;

  if (!validContext(c) ||
      c!.action !== "report:delegate-read") {
    return decide("DENY", "INVALID_ISSUE_CONTEXT");
  }
  if (!validUser(grantor) ||
      grantor!.id !== c!.verifiedActorId) {
    return decide("DENY", "INVALID_GRANTOR");
  }
  if (!validDelegableReport(report, tenant, c!.requestedTenantId)) {
    return decide("DENY", "REPORT_NOT_DELEGABLE");
  }
  if (report!.ownerId !== grantor!.id ||
      !validMembership(gm, grantor, tenant!.id, c!.nowMs) ||
      gm!.role !== "editor") {
    return decide("DENY", "GRANTOR_CANNOT_DELEGATE");
  }
  if (!validUser(grantee) ||
      grantee!.id === grantor!.id ||
      !validMembership(rm, grantee, tenant!.id, c!.nowMs)) {
    return decide("DENY", "INVALID_GRANTEE_OR_TENANT");
  }
  if (requestedPermission !== "report:read" ||
      !Number.isSafeInteger(requestedDurationMs) ||
      requestedDurationMs <= 0 ||
      requestedDurationMs > MAX_GRANT_MS ||
      !Number.isSafeInteger(c!.nowMs + requestedDurationMs)) {
    return decide("DENY", "SCOPE_EXCEEDS_GRANT_CEILING");
  }
  // Sample policy does not issue a grant outliving the source
  // or recipient membership; clamping TTL instead of DENY is an option.
  const requestedExpiryMs = c!.nowMs + requestedDurationMs;
  if (gm!.expiresAtMs < requestedExpiryMs ||
      rm!.expiresAtMs < requestedExpiryMs) {
    return decide("DENY", "SCOPE_OUTLIVES_MEMBERSHIP");
  }
  return decide("PERMIT", "SCOPED_READ_GRANT_ALLOWED");
}
```

**Notes:**

- `role=editor` and ownership **are not automatically sufficient** if a real program separates the `report:delegate-read` permission from the role: `gm.role==="editor"` in the example is an **illustrative policy mapping** of that right. In a system with a role permission catalog, load effective permissions from PIP/PAP and check them.
- `requestedPermission` and `requestedDurationMs` come from the request, but are **strictly validated**; actor, tenant, report owner, role, and status come from trusted sources.
- Under the illustrative policy, the grant must also expire **no later than both grantor and grantee memberships**. When a membership expires earlier, the server may **reject** as in the code or **clamp the TTL** with clear notification; never silently expand authority.
- Grants do not allow wildcards or submitting an arbitrary array of actions; the server writes exactly `["report:read"]`.
- `PERMIT` here is only for **creating the grant**; it does not yet let the recipient read data. The PEP must persist the grant with accurate duration/tenant/resource and the worker/handler must revalidate at usage time.

## 14. Usage PDP: Checking Both the Recipient and Source Authority

```ts
function authorizeDelegatedRead(f: UseFacts): Decision {
  const { grantee, granteeMembership: rm,
    grantor, grantorMembership: gm, tenant, report,
    grant: g, context: c } = f;

  if (!validContext(c) || c!.action !== "report:read") {
    return decide("DENY", "INVALID_READ_CONTEXT");
  }
  if (!validUser(grantee) ||
      grantee!.id !== c!.verifiedActorId ||
      !validMembership(rm, grantee, c!.requestedTenantId, c!.nowMs)) {
    return decide("DENY", "GRANTEE_NOT_ELIGIBLE");
  }
  if (!validDelegableReport(report, tenant, c!.requestedTenantId)) {
    return decide("DENY", "REPORT_NOT_IN_SCOPE");
  }
  if (!g || g.status !== "active" ||
      typeof g.id !== "string" || !g.id ||
      g.tenantId !== c!.requestedTenantId ||
      g.granteeId !== grantee!.id ||
      g.grantorId === grantee!.id ||
      g.resourceType !== "report" ||
      g.resourceId !== report!.id ||
      g.audience !== c!.audience ||
      !Array.isArray(g.allowedActions) ||
      g.allowedActions.length !== 1 ||
      g.allowedActions[0] !== "report:read" ||
      g.canReDelegate !== false ||
      g.remainingDepth !== 0 ||
      g.parentGrantId !== null ||
      !Number.isSafeInteger(g.version) || g.version < 1) {
    return decide("DENY", "DELEGATION_BINDING_INVALID");
  }
  if (!Number.isSafeInteger(g.createdAtMs) ||
      !Number.isSafeInteger(g.notBeforeMs) ||
      !Number.isSafeInteger(g.expiresAtMs) ||
      g.createdAtMs < 0 ||
      g.createdAtMs > g.notBeforeMs ||
      g.notBeforeMs > c!.nowMs ||
      g.expiresAtMs <= c!.nowMs ||
      g.expiresAtMs <= g.notBeforeMs ||
      g.expiresAtMs - g.createdAtMs > MAX_GRANT_MS) {
    return decide("DENY", "DELEGATION_TIME_INVALID");
  }

  // Still owner/editor at the exact time the grant is used.
  if (!validUser(grantor) ||
      g.grantorId !== grantor!.id ||
      report!.ownerId !== grantor!.id ||
      !validMembership(gm, grantor, tenant!.id, c!.nowMs) ||
      gm!.role !== "editor") {
    return decide("DENY", "GRANTOR_AUTHORITY_REVOKED");
  }
  return decide("PERMIT", "DELEGATED_READ_ALLOWED");
}
```

**Layer-by-layer explanation:**

1. The current actor must be authenticated **Binh**, not Lan.
2. Binh needs valid membership in **North** and report R17 must remain `active/internal`, with delegation enabled.
3. The grant loaded from the grant store must bind **Binh + Lan + R17 + North + report-api**, action `report:read`, and a currently valid window.
4. In this example, the grant cannot re-delegate, has no parent, and contains no extra actions.
5. Lan must **still be active, still be an editor in North, and still own R17**; if source authority is lost, delegated read no longer receives `PERMIT`.

**Why not check only `grant.status=active`?** The grant record might not have been updated in time when a user is disabled, the editor role is revoked, or R17 changes owner. You must check source authority and policy conditions, or use an equivalent trusted invalidation/authorization epoch protocol.

The snippet does not depict scopes for **sensitive fields, row filters, quotas, regions, MFA, or purpose-dependent obligations**. If those attributes are real product conditions, extend `UseFacts`/policy and enforce them at query/serialization time rather than merely adding JSON keys in the UI.

## 15. Issuance PEP: Persisting Only PDP-Approved Authority

```ts
// PSEUDOCODE: session/DB/transaction/HTTP/helpers must be implemented.
async function createReportDelegationHandler(request) {
  const session = await requireVerifiedUserSession(request);
  if (!session) return http(401);

  const path = parseTenantReportPathStrict(request.params);
  const body = parseDelegationRequestStrict(request.body);
  // Body contains only granteeId and durationMs (no role, tenant,
  // grantorId, canReDelegate, allowedActions, or arbitrary expiresAt).
  if (!path.ok || !body.ok) return http(422);

  const { tenantId, reportId } = path.value;
  const { granteeId, durationMs } = body.value;
  const action = "report:delegate-read"; // Do not trust body.action.

  let grantor: User | null;
  let grantee: User | null;
  let grantorMembership: Membership | null;
  let granteeMembership: Membership | null;
  let tenant: Tenant | null;
  let report: Report | null;
  try {
    grantor = await identityStore.loadUser(session.subjectId);
    grantee = await identityStore.loadUser(granteeId);
    tenant = await db.tenants.findById(tenantId);
    grantorMembership = await pip.loadMembership(
      session.subjectId, tenantId
    );
    granteeMembership = await pip.loadMembership(granteeId, tenantId);
    report = await db.reports.findFirst({
      where: { id: reportId, tenantId },
    });
  } catch {
    auditDelegationDependencyFailureSafely({
      actorId: session.subjectId, tenantId, reportId, action,
    });
    return http(503);
  }
  if (!report) return http(404);

  const nowMs = trustedServerNowMs();
  const facts: IssueFacts = {
    grantor, grantorMembership, grantee, granteeMembership,
    tenant, report,
    requestedPermission: "report:read",
    requestedDurationMs: durationMs,
    context: {
      verifiedActorId: session.subjectId,
      requestedTenantId: tenantId,
      action,
      audience: verifiedServiceAudience(), // report-api
      nowMs,
    },
  };
  let authz: Decision;
  try {
    authz = authorizeDelegationIssue(facts);
  } catch {
    return http(503); // PDP error: do not issue grant.
  }
  if (authz.effect !== "PERMIT") {
    auditDelegationDeniedSafely({ actorId: session.subjectId,
      tenantId, reportId, action, reason: authz.reason });
    return http(403);
  }

  try {
    // Helper must recheck source permission / object / target
    // per consistency contract at commit time.
    const grantId = await insertGrantWithTransactionalRecheck({
      expectedReportVersion: report.version,
      tenantId, reportId,
      grantorId: session.subjectId,
      granteeId,
      allowedActions: ["report:read"],
      audience: "report-api",
      createdAtMs: nowMs,
      notBeforeMs: nowMs,
      expiresAtMs: nowMs + durationMs,
      canReDelegate: false,
      remainingDepth: 0,
      parentGrantId: null,
      status: "active",
      policyVersion: authz.policyVersion,
      requestId: trustedRequestId(request),
    });
    return http(201, { grantId });
  } catch (error) {
    auditDelegationCommitFailureSafely(error);
    return safeGrantCreateError(error); // Do not report false success.
  }
}
```

**Security highlights:**

- The route maps to action `report:delegate-read`; the body does not decide `grantorId`, `role`, `allowedActions`, or re-delegation rights.
- The grant record is **constructed by the server from an allowlist**, never spreading input into the DB.
- `insertGrantWithTransactionalRecheck` must re-verify conditions affecting authorization: owner, role, tenant, target, policy/version; on failure, roll back **both the grant and audit/outbox**.
- `expiresAtMs` is computed by the server from trusted time and approved duration; there is no infinite expiry option.
- The grant ID is returned only after commit. Knowing a grant ID still **does not** allow anyone to use it unless they are the authenticated grantee.

**Illustrative limitations:** The code does not show rate limiting, quotas, approvals, idempotency keys, anti-replay, or preventing concurrent duplicate grant issuance. Real systems need those constraints when delegation is sensitive or high-volume.

## 16. Usage PEP: Scope Must Be Enforced at the Data-Return Point

Example endpoint:

```http
GET /tenants/North/reports/R17?delegationGrantId=dg-017
Authorization: Bearer <verified-user-token>
```

The grant ID is only a **selector** to load the server-side record, not a free pass. The caller must be the **grantee** and all scope constraints must hold.

```ts
// PSEUDOCODE: excludes DB/identity implementations and error mapping.
async function getReportViaDelegation(request) {
  const session = await requireVerifiedUserSession(request);
  if (!session) return http(401);

  const path = parseTenantReportPathStrict(request.params);
  const grantId = parseGrantIdStrict(request.query.delegationGrantId);
  if (!path.ok || !grantId) return http(422);
  const { tenantId, reportId } = path.value;

  let grant: DelegationGrant | null;
  let grantee: User | null;
  let grantor: User | null;
  let granteeMembership: Membership | null;
  let grantorMembership: Membership | null;
  let report: Report | null;
  let tenant: Tenant | null;

  try {
    // Every lookup is tenant-scoped. grantId does not grant authority.
    grant = await grantStore.findOne({
      id: grantId, tenantId,
    });
    if (!grant) return http(404);

    grantee = await identityStore.loadUser(session.subjectId);
    grantor = await identityStore.loadUser(grant.grantorId);
    granteeMembership = await pip.loadMembership(
      session.subjectId, tenantId
    );
    grantorMembership = await pip.loadMembership(
      grant.grantorId, tenantId
    );
    tenant = await db.tenants.findById(tenantId);
    report = await db.reports.findFirst({
      where: { id: reportId, tenantId },
    });
  } catch {
    return http(503); // Missing facts: fail closed.
  }
  if (!report) return http(404);

  const facts: UseFacts = {
    grantee, granteeMembership,
    grantor, grantorMembership,
    tenant, report, grant,
    context: {
      verifiedActorId: session.subjectId,
      requestedTenantId: tenantId,
      action: "report:read", // This endpoint does not export.
      audience: verifiedServiceAudience(),
      nowMs: trustedServerNowMs(),
    },
  };

  let authz: Decision;
  try {
    authz = authorizeDelegatedRead(facts);
  } catch {
    return http(503);
  }
  auditDelegatedReadDecisionSafely({
    grantId, actorId: session.subjectId,
    tenantId, reportId, decision: authz,
  });
  if (authz.effect !== "PERMIT") return http(403);

  try {
    // Only the permitted projection. Helper must recheck
    // grant/revoke/owner/version/tenant at read time per contract.
    return await readReportSummaryWithDelegationGuard({
      tenantId, reportId, grantId,
      granteeId: session.subjectId,
      expectedGrantVersion: grant.version,
      expectedReportVersion: report.version,
      fields: ["id", "title", "summary"],
    });
  } catch (error) {
    return safeDelegatedReadError(error); // 403/404/409/503.
  }
}
```

**Never return the raw entity** merely because the PDP returned `PERMIT` for `report:read`. If policy only permits `id/title/summary`, then `readReportSummaryWithDelegationGuard` must restrict the **exact fields, rows, and objects** at read/serialization time; never let `?fields=salary` or export formats take another route.

To protect **immediate revocation**, the grant and permission sources need an appropriate consistency protocol, invalidation, or epoch rather than checking `status=active` once and streaming data for minutes. Under eventual consistency, clearly document **the window during which stale permissions may still take effect**, rather than promising instant revocation that the design cannot deliver.

### Direct Read PEP vs. Delegated Read PEP

An application may have both `direct` and `delegated` paths. If the same endpoint supports both, specify the combining mechanism explicitly:

```text
1. verify actor + tenant + report
2. if direct authorization PERMIT -> allow read using direct projection
3. if direct DENY and grantId is provided:
     evaluate delegated authorization with that grantId
4. execute only if at least one path yields a valid PERMIT
5. final projection must be based on the EXACT path that yielded PERMIT
```

**Do not "merge" two scopes by taking the strongest privilege of each part:** if the direct path allows viewing metadata without financial figures, while the delegated path allows only summary, do not construct a combined projection broader than either valid permission. If policy combining exists, clearly define deny/permit rules and obligations per authority source.

## 17. Grant Revocation and Authorization Lifecycle

Revocation triggers:

- **Grantor revoke:** Lan actively revokes `dg-017`.
- **Grantee opt-out:** Binh no longer wishes to use the grant; depending on policy, the grant can be disabled or declined.
- **Admin revoke:** Someone with dedicated permission revokes due to an incident/policy violation.
- **Auto-expire:** `nowMs >= expiresAtMs`.
- **Source authority revoke:** Lan loses editor role or is no longer owner of R17.
- **Recipient revoke:** Binh is disabled or loses North membership.
- **Resource/policy change:** R17 is archived/restricted, delegation is disabled, or policy changes.
- **Parent revoke:** If a chain exists, child grants become invalid per the parent.

Do not simply delete the grant row if auditing is still needed. Transition `active → revoked` with timestamp, trusted `revokedBy`, and `reasonCode`; record an **append-only audit event** and emit invalidation/outbox. The `revoked` status must be checked by the PEP/PDP on all execution paths.

```ts
// PSEUDOCODE: executes within a transaction/authorization protocol.
async function revokeDelegationGrant(request) {
  const session = await requireVerifiedUserSession(request);
  if (!session) return http(401);
  const path = parseGrantRevokePathStrict(request.params);
  if (!path.ok) return http(422);

  const { tenantId, grantId } = path.value;
  const action = "delegation:revoke";
  try {
    return await revokeGrantTransactionally({
      tenantId, grantId,
      verifiedActorId: session.subjectId,
      action,
      // Helper loads grant + tenant, verifies actor is grantor
      // or holds dedicated revoke permission, CAS status/version,
      // writes audit + outbox in the same commit.
      requestId: trustedRequestId(request),
    });
  } catch (error) {
    return safeGrantRevokeError(error);
  }
}
```

**Never** allow a user who merely knows `grantId` to revoke anyone else's grant, or view grant details across tenants. `GET /delegations`, `GET /delegations/:id`, and `DELETE /delegations/:id` must each have their own **object-level and function-level authorization**.

### Already-Issued Tokens After a Grant Is Revoked

If the system uses self-contained access tokens carrying `grantId`/scopes, changing `grant.status=revoked` in the DB **does not automatically invalidate** a resource server that only verifies signature and `exp`. For rapid revocation, the server needs introspection, online grant lookup, a revocation list/epoch, or short-lived tokens **matching published requirements**. Grant policy caches need keys covering principal/tenant/resource/action/version plus an invalidation mechanism.

## 18. On-Behalf-Of Services, Workers, and Confused Deputy Risks

A worker receives a job:

```json
{
  "jobId": "J17",
  "granteeId": "user:binh",
  "delegationGrantId": "dg-017",
  "reportId": "R17",
  "action": "report:read"
}
```

**Do not trust the message itself as proof of authority.** In queue-based systems, store an authoritative **job record** on the server and pass only `jobId` in the message; the worker loads the record from the DB, authenticates the producer/workload, and reconciles grant/tenant/resource/action against that record.

Conditions to verify:

1. The workload principal holds permission to **execute the specific background function**, not "every job because it runs internally."
2. The job was created from an authenticated request, matching the actor/delegation, with TTL/idempotency, not canceled or already processed.
3. The delegated grant is still active, bound to the exact **grantee, grantor, action, resource, tenant, audience**, and not expired.
4. Source authority/grantee membership/context are revalidated at the moment **the worker actually reads or writes data**, per policy.
5. The worker does not escalate `report:read` into `report:export` just because its service account has DB privileges to export files.
6. Outputs are protected: download URLs, job status, caches, and artifact projections must be bound to tenant, grantee, and scope.

```mermaid
sequenceDiagram
    actor Lan as Lan / Grantor
    actor Binh as Binh / Grantee
    participant API as API / PEP
    participant PIP as Role + Grant PIP
    participant DB as Report + Job DB
    participant PDP as PDP
    participant W as Worker / Workload
    Lan->>API: Issue read R17 for Binh, 2h
    API->>PIP: Load Lan/Binh membership
    API->>DB: Load R17 owner/tenant
    API->>PDP: authorize grant creation
    PDP-->>API: PERMIT
    API->>DB: Commit scoped grant + audit/outbox
    Binh->>API: Request delegated read R17
    API->>PIP: Verify actor/grant/source authority
    API->>PDP: authorize delegated read
    PDP-->>API: PERMIT if scope matches
    API->>DB: Create trusted job if async needed
    DB-->>W: Queue jobId (may be redelivered)
    W->>DB: Load trusted job, lock/claim
    W->>PIP: Revalidate grant + actor + grantor
    W->>PDP: check workload and scoped action
    PDP-->>W: PERMIT/DENY
    W->>DB: Read only R17 summary if PERMIT
```

**The confused deputy problem:** If Binh only has delegated read permission yet asks a worker with broad system privileges to run `export R17`, the worker becomes a privilege amplification tool. You must check both **workload permission** and **delegated requester permission**; the service's technical privilege is a necessary condition, not a sufficient one.

## 19. Auditing: Who Issued, Who Used, and Under What Scope?

Delegation auditing needs separate events:

| Event | Minimum Fields | Why Needed |
| --- | --- | --- |
| `delegation.grant.created` | grantId, grantor, grantee, tenant, resource, actions, audience, TTL, actor, policyVersion | Proves granted scope |
| `delegation.grant.denied` | actor, normalized requested scope, reason, policyVersion, outcome blocked | Detects attempts to issue beyond authority |
| `delegation.grant.used` | grantee, grantor, grantId, action, resource, tenant, decision, requestId | Traces who exercised the authority |
| `delegation.grant.revoked` | revokedBy, grantId, tenant, time, version, reason | Analyzes revocation |
| `delegation.grant.expired` | grantId, expiry, detected per server clock | Avoids confusing with manual revoke |
| `delegation.job.executed` | requester, workload, grantId, jobId, result/field projection | Audits OBO/worker execution |
| `delegation.policy.changed` | PAP actor, policyVersion before/after, approval | Explains why authority ceilings changed |

Example:

```json
{
  "eventType": "delegation.grant.used",
  "grantId": "dg-017",
  "grantorId": "user:lan",
  "granteeId": "user:binh",
  "actorId": "user:binh",
  "tenantId": "North",
  "resourceType": "report",
  "resourceId": "R17",
  "action": "report:read",
  "audience": "report-api",
  "policyVersion": "delegated-report-read-v1",
  "decision": "PERMIT",
  "requestId": "req-17",
  "executionOutcome": "summary-returned"
}
```

**Do not log** raw access tokens/capability tokens, refresh tokens, secrets, report contents, or unnecessary personal data. Store only enough scope and metadata for traceability; audit and privacy policies must restrict who can search or export these events.

**A `PERMIT` event differs from `executionOutcome`**: the PDP permitting an action does not mean data was returned or the job succeeded. If the grant-creation transaction fails, do not emit a committed `grant.created` event. When the grant store and audit/outbox share a DB, write them **atomically**; consumers must handle redelivered events safely.

## 20. SQL, Consistency, and Grant Control in the DB

The SQL below illustrates reading a tenant-scoped grant; **identity/grantor/owner, action, live authority, audience, MFA, and status** checks must still go through the PDP/PEP per policy:

```sql
-- Look up grant solely by id within the tenant targeted by the request.
SELECT grant_id, tenant_id, grantor_id, grantee_id,
       resource_type, resource_id, allowed_actions,
       audience, not_before_at, expires_at,
       status, version
FROM delegation_grants
WHERE grant_id = :requested_grant_id
  AND tenant_id = :requested_tenant_id;

-- Revocation must scope id + tenant + status + version.
-- Execute only after verifying the actor is allowed to revoke this grant.
UPDATE delegation_grants
SET status = 'revoked',
    revoked_at = :server_now,
    version = version + 1
WHERE grant_id = :grant_id
  AND tenant_id = :tenant_id
  AND status = 'active'
  AND version = :expected_version
RETURNING grant_id, status, version;
```

**Note:** `:requested_tenant_id` is chosen by the client and must be checked against membership/permissions; filtering by tenant in SQL is one layer of defense, **not** complete authorization. `:server_now` is a timestamp provided by an authoritative server/DB. `RETURNING` is PostgreSQL syntax; in other DBs, use an equivalent updated row count. Updating 0 rows is not a success.

A grant record should have:

- A unique ID and an index on `tenantId + granteeId + resourceType + resourceId` for scoped queries.
- Constraints on status, validity window, and resource/action allowlists; **do not** use DB constraints to replace the entire PDP.
- Version/CAS to prevent concurrent updates across revoke, extend, and use-counters.
- Foreign keys or composite tenant constraints where possible; verify recipient and resource belong to the real tenant.
- `grant.created`/`grant.revoked` audits and outbox in the same transaction as the mutation.
- Invalidation mechanisms for caches/tokens/sessions depending on the grant upon revocation.

### Race When Using and Revoking Simultaneously

```text
T1: PEP reads grant=active, PDP -> PERMIT
T2: Admin revokes grant, commits version=2
T3: PEP returns summary using grant snapshot version=1
```

If policy requires **"revocation takes effect before data is returned,"** the read step at T3 must **recheck grant/version and source authority** under a consistent protocol, or bind usage to a properly designed transaction/lease/epoch. Reading the grant once at T1 does not guarantee that condition.

For long-running streams or jobs, specify **effectiveness checkpoints**: at start, per batch, before publishing an artifact, or at commit. You cannot hold a row lock indefinitely to solve every problem; design based on data sensitivity and revocation requirements.

## 21. Fail Closed and Common Anti-Patterns

| Anti-Pattern | Vulnerability | Proper Practice |
| --- | --- | --- |
| `if (token.scope.includes("reports.read")) permit` | Token scope does not prove permission on R17 | Check tenant, object, delegated grant, and principal |
| Client sends `grantorId=admin` | Forged source authority | Derive grantor from verified session/identity |
| Client sends `role=editor` | Self-elevated role | Load role/membership from PIP, bound to tenant |
| Grant only stores `isAllowed=true` | Missing action/object/tenant/TTL | Multi-dimensional scope and policy version |
| Grantor has `read`, so automatically allowed to delegate | Sharing privilege amplification | Check separate `delegate` permission and ceiling |
| Grant sets `resourceId=*` from a single object | Permission spreads across entire tenant | Object allowlist and reject wildcards |
| Reusing a North grant in South | Cross-tenant | Bind tenant on grant, user, report, and query |
| Read grant also accepted by export endpoint | BFLA / field / data exfiltration | Check the endpoint's real action |
| `grantId` treated as a bearer token | Anyone guessing the ID can use the grant | Bind authenticated grantee; separate capability model |
| Signed JWT skips revocation check | Stale/disabled/expired grant keeps running | Online validation/epoch/short TTL per policy |
| Actor is Binh, but service runs `runAs=Lan` | Confused deputy, lost provenance | OBO with dual identities and bounded scope |
| Binh has read, so forwards grant to Cuong | Scope/chain escalation | `canReDelegate=false`/depth=0 and check ancestors |
| PIP error falls back to cached admin | Fail-open | Never `PERMIT` when mandatory facts are missing |
| Caching `PERMIT` solely by `grantId` | Mixes actor, tenant, action, version | Context-accurate cache key and invalidation |
| Grantor changes R17 owner, old grant still works | Source authority gone | Revalidate grantor/source authority |
| Read permission is for summary, serializer returns full report | Field-level leak | Projection allowlist and guard in DB/serializer |
| Worker trusts message containing grantId/action/tenant | Job forgery, confused deputy | Trusted job record, workload identity, PDP at execution |
| Mutating grant record without audit/outbox | Untraceable grant/revoke | Transactional mutation + audit + outbox |
| Only hiding the delegate button in UI | Endpoint can still be called directly | Server-side PEP across REST/GraphQL/gRPC |

### Safe Error Responses

| Case | Behavior |
| --- | --- |
| User unauthenticated | `401`, do not use grant |
| Malformed grant ID or invalid scope request | `400`/`422`, grant no extra permissions |
| Grant/object does not exist in authorized tenant | `404` per API contract, avoid leaking other tenants |
| Actor is not grantee, grantor lacks authority, action out of scope | `403`/`404`, return no data |
| Grant expired/revoked | Deny; may prompt creating a new grant if appropriate |
| PIP/PDP/DB error, unable to evaluate | `503` or safe service error, **never fail-open** |
| Version changed/revoked between check and read/commit | Conflict/re-evaluate per contract, return no unauthorized data |

An HTTP status is not the final security outcome. An API that returns `403` yet still creates a grant, exports a file, or caches unauthorized content remains a vulnerability.

## 22. Delegation Scope Test Matrix

**Fixture:** Lan is active, editor@North, and owner of R17; R17 is active/internal/delegationEnabled=true. Binh is active, viewer@North, and both memberships expire after 12:00. Cuong is an active viewer@North. Hoa is editor@South with no permissions in North. Server-created grant `dg-017`: Lan → Binh, `report:read` R17@North, `audience=report-api`, `canReDelegate=false`, `remainingDepth=0`, no parent, valid 10:00–12:00 server time, version 1. Request at 11:00; tenant and principal are verified from authoritative sources.

| Case | Scenario | Expected |
| --- | --- | --- |
| 1 | Lan creates a 2-hour read grant for R17 to Binh | `PERMIT` if all issue conditions hold; server record has narrow scope |
| 2 | Binh uses grant to read R17 summary at 11:00 | `PERMIT` if source authority/grantee remain valid |
| 3 | Binh uses grant to read R18 in same tenant | `DENY` due to resource ID mismatch |
| 4 | Binh uses grant on R17 in tenant South | `DENY` due to tenant mismatch |
| 5 | Binh uses grant for `report:export` R17 | `DENY` due to out-of-scope action |
| 6 | Binh uses grant for `report:update` or `report:delete` | `DENY` |
| 7 | Binh attempts to call admin API with `audience=admin-api` | `DENY`, never accept self-declared audience |
| 8 | Cuong learns `grantId=dg-017` and uses it on R17 | `DENY` because Cuong is not the grantee |
| 9 | Hoa (editor South) knows `dg-017` | `DENY`, wrong actor and tenant |
| 10 | Binh uses grant before `notBeforeMs` | `DENY` |
| 11 | Binh uses grant at exact `expiresAtMs` | `DENY`; interval is half-open [start, end) |
| 12 | Binh uses grant after expiration | `DENY`, no automatic renewal |
| 13 | Lan issues 3-hour duration when ceiling is 2 hours | `DENY`, do not raise TTL |
| 14 | Lan issues duration of 0/negative/NaN | `DENY` or schema rejection |
| 15 | Lan is only viewer North, tries to issue read | `DENY` per issue policy |
| 16 | Lan is editor North but does not own R18 | `DENY` when requesting grant for R18 |
| 17 | R17 changes to `restricted` | `DENY` both issue and use per sample policy |
| 18 | R17 changes to `archived` | `DENY`, cannot read with old grant |
| 19 | R17 sets `delegationEnabled=false` | `DENY`, grant does not bypass resource policy |
| 20 | Lan's account is disabled after issuance | `DENY` use, do not borrow stale source authority |
| 21 | Lan loses editor North role after issuance | `DENY` use per revalidation policy |
| 22 | R17 changes owner from Lan to Minh | `DENY` use because Lan is no longer owner |
| 23 | Binh's account is disabled | `DENY`, recipient no longer eligible |
| 24 | Binh is removed from North membership | `DENY` |
| 25 | Binh switches active tenant in UI to South | Grant does not move to South, `DENY` on South request |
| 26 | Lan tries to grant Cuong outside tenant North | `DENY`, do not create cross-tenant grant |
| 27 | Issue body declares `grantorId=platform_admin` | Reject extra field, derive grantor from session |
| 28 | Issue body declares `canReDelegate=true` | Reject; record remains restricted |
| 29 | Issue body declares `allowedActions=["*"]` | Reject; never open wildcards |
| 30 | Issue body contains `tenantId=South` differing from North path | Reject; never switch tenant |
| 31 | Binh attempts to re-delegate grant to Cuong | `DENY` because depth=0 and no re-delegation |
| 32 | Child grant spoofs `parentGrantId`/expiry broader than parent | `DENY` if chain supported, or deny all parents in sample policy |
| 33 | Grant status transitions to `revoked` | `DENY` use immediately per effectiveness contract |
| 34 | Grant revoked between PDP and read | Guard/version/epoch blocks per consistency contract |
| 35 | JWT carrying grant ID still has valid `exp` after revoke | Backend must not PERMIT solely from JWT; revocation contract required |
| 36 | Grant `allowedActions` has `report:export` injected in DB | Demo PDP `DENY` due to scope exceeding ceiling |
| 37 | Grant `resourceType=invoice` with ID matching R17 | `DENY` |
| 38 | Grant `parentGrantId` non-null | `DENY` because demo policy forbids chains |
| 39 | Grant has future `createdAtMs` or invalid expiry | `DENY` per time validation |
| 40 | Delegated read request asks for extra payroll/private fields | Projection omits unauthorized fields |
| 41 | PIP/membership/grant store timeout | No `PERMIT`, neither read nor create grant |
| 42 | API returns `403` on issue yet DB contains a grant | Fail; verify side effects equal 0 |
| 43 | `grant.created` audit written while DB transaction rolled back | Fail; committed audits must stay consistent |
| 44 | Retry issue after dropped HTTP response | Do not create duplicate grants exceeding scope/quota; use bound idempotency |
| 45 | Worker has strong DB privileges, gets `report:export` job with read grant | Must not export, despite worker's technical privilege |
| 46 | Queue message declares `granteeId=admin` | Worker trusts only job record and authenticates requester |
| 47 | North user uses grantId to view South audit/grant | Do not leak cross-tenant grant metadata |
| 48 | Binh's cached PERMIT used for Cuong | Fail; cache must be scoped by principal/action/tenant/resource |
| 49 | Lan's role activation is in another tenant | Do not treat North role as active if policy requires tenant-specific activation |
| 50 | Grant revoked but outbox/consumer lags | Access control must not depend solely on event delivery |
| 51 | Lan requests 2-hour grant while Binh's membership expires in 30 min | `DENY` per sample issue PDP (or clamp TTL if policy allows) |

### Testing Layers

1. **Issue PDP unit tests:** actor, owner, editor role, target membership, TTL, action, resource status/classification, tenant, and missing facts.
2. **Use PDP unit tests:** grantor/grantee binding, resource ID/type, audience, action, timing, revocation, expired role, parent/depth, and unknown fields.
3. **API integration:** path/query/body spoofing actor/tenant/grant, cross-tenant, BOLA/IDOR, TTL injection; assert **DB grants, audits, and outbox** alike.
4. **Data projection:** strictly `id/title/summary`; never expose sensitive fields via REST, GraphQL, export, download, search, or API errors.
5. **Revocation/concurrency:** revoke between authorize and use, owner/role changes, grant version and cache invalidation, DB concurrency tests.
6. **Worker/queue:** service identity, trusted job record, OBO binding, retry/idempotency, worker failures, and non-leaking staging files.
7. **Audit/integrity:** verify who issued, who used, who revoked; accurate metadata, no logged secrets; history obeys tenant/field permissions.

**Never assert HTTP status codes alone.** For negative cases, verify no data is read/exported, no grant is created, no false event is emitted, and no cache is poisoned. For positive cases, verify exact actor, resource, action, tenant, projection, and audit outcome.

## 23. Automating Scope Tests

### 23.1. Oracle Tests Decoupled from Implementation

```ts
// PSEUDOCODE: framework provides loadFixture and assertEqual.
const useCases = [
  { actor: "binh", report: "R17", action: "report:read",
    tenant: "North", expected: "PERMIT" },
  { actor: "binh", report: "R18", action: "report:read",
    tenant: "North", expected: "DENY" },
  { actor: "cuong", report: "R17", action: "report:read",
    tenant: "North", expected: "DENY" },
  { actor: "binh", report: "R17", action: "report:export",
    tenant: "North", expected: "DENY" },
  { actor: "binh", report: "R17", action: "report:read",
    tenant: "South", expected: "DENY" },
] as const;

for (const tc of useCases) {
  const facts = loadVerifiedDelegationFixture({
    grantId: "dg-017",
    actorId: tc.actor,
    reportId: tc.report,
    tenantId: tc.tenant,
    action: tc.action,
  });
  const result = authorizeDelegatedRead(facts);
  assertEqual(result.effect, tc.expected);
}
```

Expectations must be defined from business requirements **independently** of PDP code. Unit tests verify only policy logic; integration tests must go through the API with real test sessions/tokens and observe reads/writes, caches, audits, and DB state.

### 23.2. Property-Based / Fuzz Testing

Valuable invariants:

- **No scope expansion:** Keeping other facts fixed, changing action/resource/tenant/audience to any value outside the grant always yields **non-PERMIT**.
- **Identity binding:** Whenever the authenticated grantee differs from `grant.granteeId`, never PERMIT.
- **Source authority:** If the grantor loses delegation capability or owner conditions, never PERMIT per revalidation policy.
- **Temporal bounds:** Never PERMIT before `notBefore` or from `expiresAt` onward; TTLs exceeding the ceiling cannot be created.
- **No transitive power:** When depth=0, every re-delegation request is denied.
- **Revocation monotonicity:** Once revoked status takes effect per contract, no new request using the grant is PERMITted.
- **Fail closed:** Any invalid/unverified mandatory fact or PIP/PDP failure yields no authority.
- **Scope-preserving serialization:** Even if the API changes DTO/schema, output contains no fields outside the allowed projection.

Fuzz action enums, UUID/opaque grant IDs, null/empty values, overflowing/future timestamps, duplicate JSON keys, encoded tenant IDs, chain cycles, GraphQL aliases, and scope arrays containing wildcards. Cap input sizes to separate authorization testing from DoS testing.

## 24. Case Study

In tenant North, Lan is an editor and owner of R17, and Binh is a viewer. Lan issues Binh a grant to **read R17 for 2 hours**, audience `report-api`, no onward delegation. Lan is also a viewer in tenant South. Later, the following situations occur:

1. Binh tries to use R17's grant to read R18 in the same tenant.
2. Binh tries to export a CSV of R17.
3. Cuong receives the `grantId` string from Binh in a chat message and tries to read R17.
4. Lan has permission to view report R19 owned by Minh via a `read` ACL, without delegate permission. Lan wants to grant Binh read access to R19.
5. Binh creates a child grant for Cuong with a one-hour duration.
6. Lan has her North editor role revoked after the grant was created; the grant has not expired.
7. R17 changes owner to someone else while the grant is active.
8. A service worker with technical privileges to export files from all tenants receives a job with `delegationGrantId=dg-017` and `action=report:export`.
9. A JWT containing `grantId=dg-017` still has a valid signature/`exp`, yet the grant has been revoked in the database.
10. An admin checks the audit log and sees `grant.used PERMIT`, while the user received no data because the DB read failed. Can `executionOutcome=success` be recorded?

**Reference Answers:**

| Question | Conclusion | Why |
| --- | --- | --- |
| 1 | `DENY` | Grant binds only R17, does not generalize across the tenant |
| 2 | `DENY` | `report:read` does not grant `report:export` |
| 3 | `DENY` | Grant ID is not a bearer permission; actor must be Binh |
| 4 | `DENY` | Read permission does not confer delegate permission or owner authority |
| 5 | `DENY` | `canReDelegate=false`, depth=0 |
| 6 | `DENY` at usage time per lesson policy | Grantor lost source authority |
| 7 | `DENY` per owner-bound policy | Lan no longer owns R17 |
| 8 | Do not export | Worker's technical privileges do not replace action/delegation scope |
| 9 | Disallow usage solely via JWT | Requires appropriate revocation/epoch/introspection status |
| 10 | **No** | PDP `PERMIT` differs from successful execution |

**Extended Exercise:** Design additional fields `maxReads=3` and `allowedFields=["title","summary"]`. Determine where to check usage count atomically, how to stop two concurrent requests from exceeding the quota, how to audit each read, and how to prevent a GraphQL resolver from returning `fullText` when the grant only allows summary.

## 25. Pre-Deployment Checklist for Delegation

- [ ] Grantor/grantee/actor/executor are **distinct** identities, verified on the server.
- [ ] The `delegate` action has its own permission; never inferred from `read` or `update`.
- [ ] Grants have explicit **tenant + resource type + resource ID + action**.
- [ ] Scope includes TTL, audience, context, field/row limits, and quota/depth when needed.
- [ ] No wildcards/roles exceeding ceiling; never accept `permissions=*` from client input.
- [ ] Grantee has valid membership/eligibility within the exact tenant.
- [ ] Grant status, source authority, and recipient eligibility are rechecked at usage time.
- [ ] OAuth scope/JWT does not automatically replace object-level authorization.
- [ ] Re-delegation is blocked by default; if enabled, attenuate and verify the full chain.
- [ ] PEPs across REST/GraphQL/gRPC/workers and export/download endpoints have no bypass paths.
- [ ] APIs return only data/fields/rows in the projection matching the granted scope.
- [ ] Grant creation/revocation uses transactions, version/CAS, and audit/outbox in the same commit.
- [ ] Revocation, expiry, stale tokens/caches, and races have clear effectiveness contracts.
- [ ] Workers/OBO separate workload identity from requester/grantee and grant source.
- [ ] Never log bearer tokens/secrets; audits show who issued, who used, who revoked, and outcome.
- [ ] Negative tests assert zero data leaks, side effects, unauthorized grants, or false events.

## 26. Key Takeaways

**Delegation scope is the boundary of granted authority, not a way to switch identities or multiply privileges.** Every grant must bind **grantor – grantee – action – resource – tenant – time – audience – context**, and may add field, row, purpose, quota, or depth bounds. Effective authority is the **intersection** between the grant, the grantor's delegable authority, policy limits, and live conditions. The **PDP** evaluates both at issuance and usage; the **PEP** enforces on the server using trusted facts, preventing BOLA/IDOR, cross-tenant access, confused deputy, and action escalation. Grant IDs, JWTs, and OAuth scopes do not automatically confer object-level permissions; re-delegation, revocation, caches, workers, audits, and retries require explicit contracts, fail-closed testing, and zero privilege amplification.
