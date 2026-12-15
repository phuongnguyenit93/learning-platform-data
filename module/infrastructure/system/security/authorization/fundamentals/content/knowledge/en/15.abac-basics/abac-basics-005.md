# Environment attribute — Environmental attributes in ABAC

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, authorization decisions are based on the **subject, action, resource, and context**, not solely on whether the user has logged in. **ABAC (Attribute-Based Access Control)** extends policy evaluation with verified attributes of the subject, resource, action, and **the environment in which the request executes**.

An **environment attribute** describes *the surrounding conditions of a request at evaluation time*: time, network zone, device posture, authentication session context, appropriately verified location, risk signals, or system operational state. The same user, same action, and same resource can receive **different** authorization outcomes when the environment changes.

For example, an employee with the `approver` role may view invoices at any time, but may only **approve** invoices during an established time window, while step-up authentication is still valid, and from a compliant device. Simply logging in or holding the approver role is **not enough** to allow `invoice:approve`.

> **Principle:** environment attributes are only **supporting evidence** for a decision. They never turn an unauthorized subject into an authorized one; and an unverifiable environmental condition must never be assumed safe.

## 1. Distinguishing environment attributes from the other three attribute groups

An illustrative authorization request:

```text
Subject:
  id = usr_42
  tenantRole = approver
  accountStatus = active

Action:
  invoice:approve

Resource:
  id = inv_204
  tenantId = org_a
  amountMinor = 5000000
  status = submitted

Environment:
  serverTime = 2026-11-28T02:15:00Z
  businessWindowOpen = true
  deviceCompliant = true
  mfaVerifiedAt = 2026-11-28T02:13:00Z
  riskLevel = low
```

| Group | Question | Examples |
| --- | --- | --- |
| **Subject attribute** | What characteristics and assignments does the calling user or service have? | `subject.id`, `role@tenant`, `clearance`, `accountStatus` |
| **Action attribute** | What operation is being requested and how sensitive is it? | `invoice:approve`, `document:read`, `export:sensitivity` |
| **Resource attribute** | What attributes and scope does the target object have? | `tenantId`, `ownerId`, `classification`, `state`, `amountMinor` |
| **Environment attribute** | What conditions apply **at the moment the request occurs**? | `serverTime`, `deviceCompliant`, `networkZone`, `riskLevel` |

Categorization boundaries can depend on **how a product models its domain**. For instance, MFA details might be modeled either as an authentication session attribute of the principal or passed into the **request context** for the PDP to inspect. What matters is not the bucket name, but establishing the **data source, validity window, and policy usage**.

### Do not confuse context with client-asserted data

A client might send headers like `X-Device-Trusted: true` or `X-Office-Network: yes`; these are **not** trustworthy environment attributes. Only when the server verifies evidence through appropriate infrastructure can input signals become trustworthy attributes for authorization.

## 2. Why does ABAC need environment attributes?

RBAC typically answers “which actions can this role invoke?”. For sensitive business operations, **environment** narrows access according to current conditions:

- **Time restrictions:** allow approving orders only during an assigned shift or an approved maintenance window.
- **Step-up authentication requirements:** an admin role is valid, yet changing security configuration requires recent MFA/step-up.
- **Device restrictions:** viewing regular data may be allowed from personal devices, whereas exporting sensitive data requires a managed device.
- **Risk-based network restrictions:** certain operational features are allowed only over a verified connection path, not based on a client-supplied IP.
- **Risk evaluation:** anomalous session signals can trigger step-up verification or temporary denial according to policy.
- **Operational state:** configuration changes can be restricted while the system is in incident-response mode.

**Environment attributes do not replace baseline permissions.** For example, connecting from the corporate VPN during business hours on a compliant device still **does not allow** a `viewer` to approve invoices or a tenant A admin to access tenant B resources.

### Two requests, different decisions

```text
Request A: usr_42 -> invoice:approve -> inv_204
  role = approver@org_a, valid tenant
  businessWindowOpen = true
  deviceCompliant = true
  stepUpMfaAge = 2 minutes
  => May Permit if all other conditions are satisfied

Request B: usr_42 -> invoice:approve -> inv_204
  role = approver@org_a, valid tenant
  businessWindowOpen = false
  deviceCompliant = true
  stepUpMfaAge = 2 minutes
  => Deny under the illustrative business-hours policy
```

You must not take the `Permit` result from request A and reuse it for request B merely because the subject, action, and resource are identical.

## 3. Catalog of environment attributes and trusted sources

| Attribute | Example value | Appropriate verification source | Pitfalls to watch for |
| --- | --- | --- | --- |
| **Time** | `serverTime=...` | Synchronized server clock | Never trust browser time, wrong timezone/DST |
| **Business window** | `businessWindowOpen=true` | Calendar/schedule service or policy, trusted tenant timezone config | Holidays, night shifts, schedule changes, and cutoffs |
| **Network zone** | `networkZone=corp` | Authenticated gateway/ingress, trusted proxy config, network infrastructure | IP spoofing, forwarded headers, NAT, proxies, VPNs |
| **Device posture** | `deviceCompliant=true` | MDM/EDR/attestation or appropriate verification broker | Stale reports, revoked devices, spoofed device IDs |
| **Session assurance level** | `mfaVerifiedAt`, `assuranceLevel` | IdP/session server with verified claims, issuer, and audience | Stale MFA, self-asserted claims, or wrong-purpose tokens |
| **Location** | Country/region or allowed area | Assessed geolocation source and confidence level | IP geolocation is an estimate; VPNs/mobile networks distort it |
| **Session risk** | `riskLevel=low` | Risk engine with documented event sources and model version | False positives/negatives, delayed telemetry |
| **Operational state** | `changeFreeze=true` | Controlled config/administration service | Caller-asserted flags, stale caches |
| **Access channel** | `accessChannel=admin-console` | Gateway/app confirming flow and credential scope | Self-asserted headers, treating channel as a “permission” instead of context |

You do not need every attribute above for every action. More dynamic conditions increase complexity, latency, and false-deny risk. Choose attributes that **genuinely reduce risk** and define their data sources before adding them to policies.

## 4. Time attributes: server clock, timezone, and boundaries

A rule like “allow only from 09:00 to 18:00” is easy to implement incorrectly unless you specify:

1. **Which timezone?** Tenant, branch, user, or UTC?
2. **Which days?** Weekdays, weekends, holidays, night shifts?
3. **Boundary rules?** Is 09:00 inclusive; is 18:00 inclusive or exclusive? Explicitly define `[09:00, 18:00)`.
4. **DST transitions?** Some regions observe Daylight Saving Time; do not add a fixed UTC offset.
5. **Where is the approved schedule sourced?** Never accept `timezone` and `workingHours` from client input as authoritative.
6. **Long-running requests crossing a boundary?** Check at start, at commit, or per stage depending on sensitivity.

For example, to avoid scattering timezone logic across every endpoint, a controlled calendar service can return:

```json
{
  "businessWindowOpen": true,
  "policyTimezone": "Asia/Ho_Chi_Minh",
  "calendarRevision": "calendar-org-a-v12",
  "evaluatedAt": "2026-11-28T02:15:00Z",
  "nextBoundaryAt": "2026-11-28T11:00:00Z"
}
```

This is **illustrative data**, not an actual calendar response. The `nextBoundaryAt` field is especially useful for caching: a `Permit` relying on business hours **must not** have a TTL extending past the time when the condition can flip, unless policy enforces an equivalent re-verification mechanism.

### Do not mix client time with server time

```ts
// WRONG: the timestamp sent by the user can be altered arbitrarily.
const hour = new Date(request.body.clientTime).getHours();
if (hour >= 9 && hour < 18) allowApprove();

// RIGHT DIRECTION IN DESIGN:
// server clock + verified tenant calendar -> businessWindowOpen
const window = await trustedBusinessCalendar.evaluate({
  tenantId: resource.tenantId,
  evaluatedAtMs: Date.now()
});
// Next steps must still verify role, resource, action, and context.
```

Even with a server clock, monitor clock drift across nodes. When a policy enforces tight boundaries, decide how to handle an untrusted clock rather than defaulting to granting access.

## 5. Network attributes: IP addresses, trusted proxies, and “internal network”

`clientIp` can serve as a policy **signal**, but it is neither an identity credential nor a permission.

**An easy mistake to make:**

```ts
// WRONG if the API is directly reachable or proxies do not sanitize headers.
const clientIp = request.headers["x-forwarded-for"];
if (String(clientIp).startsWith("10.")) {
  return "Permit";
}
```

Callers can forge `X-Forwarded-For` when infrastructure lacks trusted-proxy configuration or an intermediate hop fails to strip/overwrite the header properly. Private IP ranges also do not prove a user is “in the office” in every architecture. NAT, reverse proxies, CDNs, IPv6, VPNs, and service meshes all alter observed addresses.

### Building more trustworthy network attributes

- Identify **trusted** proxy/ingress hops and configure proxies to accept or rewrite forwarded headers strictly per explicit rules.
- At the gateway, verify peer connections/identities where appropriate (such as mTLS for workloads), then normalize provenance-tagged metadata.
- Derive `networkZone` or `accessPath` from verified data; never let the application accept a raw client string and label it “trusted”.
- Enforce equivalent checks across HTTP, gRPC, background jobs, and internal call paths; never place trust in route names or CORS origins.
- For high-assurance requirements, combine network context with **identity, device posture, permissions, and session context** rather than treating VPN connectivity as a blanket pass.

A `networkZone="corp"` attribute can **restrict** a maintenance operation, yet if the actor lacks `system:deploy` or the right tenant scope, the result must still be `Deny`.

## 6. Device, location, session, and risk: meaning and limitations

### Device posture

`deviceCompliant` may come from MDM/EDR policy: the device is enrolled, encrypted, meets baseline configuration, is not revoked, and has a sufficiently recent report. The PDP needs to know **who issued it**, **which device is bound to the session**, and **how long the evidence remains valid**.

A `deviceCompliant=true` flag in a user-modifiable cookie or JSON body has zero security value. Devices failing to report posture must be treated as **missing/unavailable**, not assumed compliant.

### Location

Geolocation inferred from an IP address is only an **estimate**; VPNs, cellular networks, proxies, and database inaccuracies can produce wrong locations. A request from home is not inherently an attack; estimated location should not be treated as absolute proof of physical presence or identity. For consequential decisions, define minimum confidence thresholds, fallback channels, and privacy impact.

### Assurance and step-up

`mfaVerifiedAt` records when MFA/step-up was **certified by a trusted server or IdP**. For privileged actions, a policy might require MFA within the last 5 minutes—this is strictly an **academic example**, not a universal rule for every application. You must verify the right session/principal, valid authentication method, server timestamp, and whether the token/session has been revoked.

Valid MFA **does not create** the `member:grant-admin` permission for a `viewer`; it merely satisfies an additional condition when the subject already holds the appropriate permission.

### Risk score

A risk engine might combine access velocity, session anomalies, authentication signals, and device indicators to output `low/medium/high`. If policy allows data export only when `riskLevel=low`, neither `high` nor `unknown` may silently degrade into `low`.

Risk is a **probabilistic signal** that can change rapidly; you must test for false positives, user impact, and proper re-verification/recovery flows. Avoid storing excessive sensitive data solely to explain a risk score.

## 7. Building an environment “attribute contract”

An **attribute contract** defines which attributes each action requires, valid values, trusted sources, and freshness limits. Example:

| Action | Required environment in illustrative policy | When missing/untrusted |
| --- | --- | --- |
| `document:read-summary` | Server-authenticated session context may suffice | Do not invent device/risk requirements if policy does not use them |
| `document:export` | Compliant device, fresh MFA, appropriate risk level | Do not `Permit` if required fields cannot be verified |
| `invoice:approve` | Valid business window, fresh MFA, compliant device, low risk | Do not `Permit`; may return `Indeterminate` if PIP fails |
| `member:grant-admin` | Step-up auth, approval window, controlled channel/workflow | Do not `Permit`; never bypass via role alone |
| `system:deploy` | Change window timing, target environment, change-freeze status | Do not `Permit` when mandatory operational conditions are unmet |

At a minimum, the contract should specify:

- **Name/type/value domain**: `businessWindowOpen: boolean`, `riskLevel: low|medium|high`; do not accept the string `"true"` as a boolean.
- **Source/provenance**: trusted server clock, IdP, MDM, risk engine, gateway; handling conflicting sources.
- **Freshness/expiry**: `observedAt`, `validUntil`, or revision; decisions expire when evidence expires.
- **Binding scope**: which subject, session, device, tenant, action, and resource the evidence applies to.
- **Failure semantics**: how missing, invalid type, expired, PIP timeout, and unknown states are modeled.
- **Contract/policy version**: ensures schema changes do not cause checks to be silently skipped.

### Missing differs from false, 0, and source errors

| Data | Correct meaning |
| --- | --- |
| `{kind:"ok", value:false}` for `deviceCompliant` | Evidence exists that device is **not** compliant ⇒ `Deny` |
| `{kind:"missing"}` | Required data absent ⇒ must not assume `true` |
| `{kind:"invalid"}` | Invalid type/value ⇒ cannot be used to grant access |
| `{kind:"unavailable"}` | Data source errored ⇒ do not grant access when field is required |
| `riskScore=0` with valid schema | Score value is 0, **not** “no score” |

Never use `if (!riskScore)` to conclude a score is missing: `0` can be a valid value. Never use `deviceCompliant ?? true` or `riskLevel ?? "low"` to “keep the system running”—that is a **fail-open** vulnerability.

## 8. Designing the PEP – PDP – PIP flow for environment attributes

```mermaid
sequenceDiagram
    participant C as Client
    participant E as PEP / API
    participant I as Environment PIP
    participant D as PDP
    participant R as Repository / DB
    C->>E: POST /invoices/{id}/approve
    E->>E: Authenticate actor, parse action
    E->>R: Load invoice and real tenant
    R-->>E: Invoice + version
    E->>I: Fetch business window, MFA, device, risk
    I-->>E: Verified facts + provenance + freshness
    E->>D: Subject + action + resource + context
    D-->>E: Permit/Deny/Indeterminate + policy version
    alt Permit and guards valid
      E->>R: Write with transaction/guard
      R-->>E: COMMITTED or CONFLICT
      E-->>C: Response per execution outcome
    else Not Permit
      E-->>C: Do not execute, safe error
    end
```

In a real system, these components may live inside a single service. The core principle is that the PEP allows the action to proceed only after a trustworthy `Permit`; the PIP supplies **verified** data, and the PDP has explicit logic for absent or stale attributes.

**Do not offload verification to the frontend.** The UI may warn “please re-verify MFA” or “device does not meet requirements,” yet direct API calls must still pass through the server-side PEP.

## 9. TypeScript example: invoice approval policy with environment attributes

Let us design an **illustrative policy**, not a prescription for every product:

1. Principal is authenticated, account is `active`, and `approver` role is active in the invoice's **real tenant**.
2. Invoice is in `submitted` status, not created by the actor, and `amountMinor` does not exceed the actor's `approvalLimitMinor`.
3. `businessWindowOpen=true` from a trusted business calendar.
4. `deviceCompliant=true` from a trusted posture source.
5. `riskLevel="low"` from a sufficiently fresh risk engine.
6. `mfaVerifiedAtMs` is verified, not in the future, and **under 5 minutes** from server time.
7. When a required environment attribute is missing/invalid/unavailable/stale, the result is `Indeterminate`; PEP **does not execute**. When attributes are complete but conditions fail, return `Deny`.

Note: the evaluated action is `invoice:approve`; permission to read invoices or a role in another tenant cannot substitute for it.

### Data types: modeling evidence state

```ts
type Fact<T> =
  | { kind: "ok"; value: T; observedAtMs: number; source: string }
  | { kind: "missing" }
  | { kind: "invalid" }
  | { kind: "unavailable" };

type Principal = {
  id: string;
  accountStatus: "active" | "disabled";
  tenantId: string;
  role: "viewer" | "approver";
  approvalLimitMinor: number;
};

type Invoice = {
  id: string;
  tenantId: string;
  status: "submitted" | "approved" | "cancelled";
  createdBy: string;
  amountMinor: number;
  authzVersion: number;
};

type Environment = {
  businessWindowOpen: Fact<boolean>;
  deviceCompliant: Fact<boolean>;
  riskLevel: Fact<"low" | "medium" | "high">;
  mfaVerifiedAtMs: Fact<number>;
};

type Decision =
  | { effect: "Permit"; reason: "CONDITIONS_MET" }
  | { effect: "Deny"; reason: "BUSINESS_RULE_OR_CONTEXT_DENIED" }
  | { effect: "Indeterminate"; reason: "ENV_ATTRIBUTE_UNAVAILABLE" };

const MAX_SIGNAL_AGE_MS = 30 * 1000; // example: 30 seconds
const MAX_MFA_AGE_MS = 5 * 60 * 1000; // example: 5 minutes

function knownFresh<T>(
  fact: Fact<T>,
  nowMs: number,
  maxAgeMs: number
): fact is { kind: "ok"; value: T; observedAtMs: number; source: string } {
  return (
    fact.kind === "ok" &&
    Number.isFinite(fact.observedAtMs) &&
    fact.observedAtMs <= nowMs &&
    nowMs - fact.observedAtMs < maxAgeMs &&
    fact.source.length > 0
  );
}
```

The `Fact<T>` type distinguishes a **verified value** from **missing/invalid/unavailable**. Data with `kind:"ok"` must be verified by **server-side parsers and trusted sources** before invoking the policy function; TypeScript alone cannot protect against forged payloads or mistyped JS values at runtime.

### Decision function

```ts
function decideApproval(
  principal: Principal,
  invoice: Invoice,
  env: Environment,
  nowMs: number
): Decision {
  // Subject/resource attributes have already been verified by server parsers.
  if (
    principal.accountStatus !== "active" ||
    principal.role !== "approver" ||
    principal.tenantId !== invoice.tenantId ||
    invoice.status !== "submitted" ||
    invoice.createdBy === principal.id ||
    invoice.amountMinor < 0 ||
    invoice.amountMinor > principal.approvalLimitMinor
  ) {
    return {
      effect: "Deny",
      reason: "BUSINESS_RULE_OR_CONTEXT_DENIED"
    };
  }

  // Dynamic signals must be sufficiently fresh and from verified sources.
  if (
    !knownFresh(env.businessWindowOpen, nowMs, MAX_SIGNAL_AGE_MS) ||
    !knownFresh(env.deviceCompliant, nowMs, MAX_SIGNAL_AGE_MS) ||
    !knownFresh(env.riskLevel, nowMs, MAX_SIGNAL_AGE_MS) ||
    !knownFresh(env.mfaVerifiedAtMs, nowMs, MAX_SIGNAL_AGE_MS)
  ) {
    return {
      effect: "Indeterminate",
      reason: "ENV_ATTRIBUTE_UNAVAILABLE"
    };
  }

  if (
    !env.businessWindowOpen.value ||
    !env.deviceCompliant.value ||
    env.riskLevel.value !== "low"
  ) {
    return {
      effect: "Deny",
      reason: "BUSINESS_RULE_OR_CONTEXT_DENIED"
    };
  }

  const mfaAt = env.mfaVerifiedAtMs.value;
  if (!Number.isFinite(mfaAt) || mfaAt > nowMs) {
    return {
      effect: "Indeterminate",
      reason: "ENV_ATTRIBUTE_UNAVAILABLE"
    };
  }
  if (nowMs - mfaAt >= MAX_MFA_AGE_MS) {
    return {
      effect: "Deny",
      reason: "BUSINESS_RULE_OR_CONTEXT_DENIED"
    };
  }

  return { effect: "Permit", reason: "CONDITIONS_MET" };
}
```

**Important detail:** There are two distinct clocks to keep separate. `observedAtMs` is when the PIP fetched/verified the **fact**; `mfaVerifiedAtMs.value` is when **MFA** actually took place. An MFA record might have just been loaded by the PIP while the authentication event itself is over 5 minutes old. The code checks **both fact freshness and MFA evidence age**.

Security assumptions for this example to be meaningful:

- `Principal`, `Invoice`, and every `Fact.kind="ok"` represent **server-verified data**, including validation of enums, amounts, limits, and timestamps. Never pass a request body directly into the function.
- `source` is not an arbitrary string filled by the client; the collection layer must verify allowed sources per **attribute type**, along with signatures/session/binding as needed.
- `businessWindowOpen` must be computed using an approved timezone/calendar and must not stay `true` past the window boundary, even if the fact-fetch timestamp is still recent.
- Risk/security signals can change faster than 30 seconds. The illustrative TTL must be tuned to real policy and revocation guarantees.
- Cases with an independent `Deny` rule (such as a non-approver role) may return `Deny` even if environment loading fails. However, **never return Permit** when any required attribute on the allow branch is missing.

### Server PEP integration

```ts
// Pseudocode: service, repository, and transaction implemented by the app.
const actor = await authenticateRequest(request);
if (!actor) return reply.status(401).send({ error: "UNAUTHENTICATED" });

const invoice = await invoices.loadById(request.params.invoiceId);
if (!invoice) return reply.status(404).send({ error: "NOT_FOUND" });

const principal = await principals.loadTenantScope(actor.id, invoice.tenantId);
if (!principal) {
  return reply.status(403).send({ error: "ACCESS_DENIED" });
}

// PIP returns validated/provenance-tagged facts; rejects client-asserted flags.
let env: Environment;
try {
  env = await environmentPip.loadTrustedFacts({
    actorId: principal.id,
    tenantId: invoice.tenantId,
    sessionId: actor.sessionId,
    action: "invoice:approve"
  });
} catch {
  await auditEnvironmentPipFailure(principal.id, invoice.id);
  // Do not default to true or reuse stale Permit when environment source fails.
  return reply.status(503).send({ error: "ACCESS_NOT_GRANTED" });
}

const decision = decideApproval(principal, invoice, env, Date.now());
await auditAuthorizationDecision({
  actorId: principal.id,
  action: "invoice:approve",
  resourceId: invoice.id,
  tenantId: invoice.tenantId,
  effect: decision.effect,
  reason: decision.reason
});

if (decision.effect !== "Permit") {
  // Indeterminate never becomes Permit. Public response hides rules/PII.
  return reply.status(
    decision.effect === "Indeterminate" ? 503 : 403
  ).send({ error: "ACCESS_NOT_GRANTED" });
}

const result = await invoices.approveWithGuards({
  actorId: principal.id,
  invoiceId: invoice.id,
  tenantId: invoice.tenantId,
  expectedAuthzVersion: invoice.authzVersion
});
if (!result.committed) {
  return reply.status(409).send({ error: "STATE_CHANGED" });
}
return reply.status(200).send({ data: { id: invoice.id, status: "approved" } });
```

This is **architectural pseudocode**, not standalone runnable TypeScript. `environmentPip.loadTrustedFacts` must map source failures to insufficient-evidence states and never fabricate `kind:"ok"` objects. `approveWithGuards` must guarantee security conditions remain valid **at write time**; checking only the invoice version is insufficient if the role, device, or session is revoked concurrently.

If a high-risk action needs strong guarantees, design **transactions/locking/versioning** across both resources and permissions, or re-verify immediately before commit. When the environment cannot be held consistent across the whole transaction, the product must define acceptable latency bounds and consequences.

## 10. Policy rules: combining role, resource, and environment

In practice, a policy can be expressed as:

```text
PERMIT invoice:approve IF
    subject.accountStatus == active
    AND subject.role@invoice.tenantId == approver
    AND invoice.status == submitted
    AND subject.id != invoice.createdBy
    AND invoice.amountMinor <= subject.approvalLimitMinor
    AND env.businessWindowOpen == true
    AND env.deviceCompliant == true
    AND env.riskLevel == low
    AND (env.now - env.mfaVerifiedAt) < 5 minutes
ELSE do not Permit
```

This is **pseudo-policy**, not the syntax of a specific PDP. When using a real policy engine, understand how it handles `undefined`, null, function errors, `NotApplicable`, `Indeterminate`, and rule combining algorithms.

### Environment is an additional condition, not a shortcut

Wrong:

```ts
if (environment.networkZone === "corp") {
  return "Permit"; // Ignores actor, action, tenant, and resource
}
```

Right in principle:

```text
Permit = authorized for the exact action
         AND authorized on the real resource
         AND valid tenant/relationship
         AND environment satisfies policy
         AND no higher-priority Deny rule applies
```

Do not assume every rule in a system uses simple `AND`; there may be explicit emergency-approval policies or special roles. Yet every exception must have an explicit **scope, approver, expiration, and audit trail**, never emerging accidentally from a missing attribute.

## 11. Volatile environments, caching, and permission revocation

An ABAC decision can be valid at `t0` and invalid at `t1`:

- The business window closes.
- MFA exceeds 5 minutes.
- Device loses compliant status.
- Risk engine raises session risk level.
- User leaves the tenant, role is revoked, or resource changes owner/tenant.
- Policy or operational calendar switches to `changeFreeze`.

Therefore, a **decision cache key** cannot consist only of `subjectId:action:resourceId` if the decision depends on environment. You need a strategy reflecting context/policy and freshness—for instance, keys incorporating tenant, subject, action, resource, policy version, permission revision, and a meaningful environment version. Not every dynamic attribute belongs verbatim in the key (avoid PII and cardinality explosions).

### TTL must be bounded by the shortest-lived factor

For a `Permit` decision relying on MFA, business hours, device posture, and role, its safe validity period cannot exceed:

```text
validUntil = min(
  policyCacheDeadline,
  membershipOrGrantExpiry,
  mfaVerifiedAt + allowedMfaAge,
  businessWindowNextBoundary,
  devicePostureExpiry,
  riskEvidenceExpiry
)
```

This is a **conceptual formula**; if a source does not provide trustworthy expirations or immediate revocation is required, the system may need direct re-evaluation, version/invalidation checks, or no caching of `Permit` for that action.

**Do not reuse a stale `Permit` when a PIP fails** merely because an application cache TTL has not expired, unless you can prove it still respects revocation and context bounds. `Deny` decisions also need controlled caching so users are not kept locked out long after receiving valid permissions.

### TOCTOU and background jobs

Suppose an export is enqueued during business hours, but the worker executes after hours. `202 Accepted` does not prove **the job is authorized to export at execution time**. Policy must specify permission checks at enqueue, execute, status, and download stages—or use explicitly scoped, time-limited capabilities. Never use an old request's context to keep sensitive actions running indefinitely.

For long-running requests or streaming, define policy behavior when posture/session changes mid-flight. Bytes already sent cannot be recalled; sensitive requests may require periodic re-checks or splitting into lower-risk resources.

## 12. Data security, privacy, and observability

Environment attributes easily contain sensitive data: IP addresses, locations, device details, and behavioral history. Collect only signals required by policy; do not retain data more granular than needed for authorization.

### What should audit evidence contain?

An audit event might record:

```json
{
  "requestId": "req_204",
  "actorId": "usr_42",
  "action": "invoice:approve",
  "resourceId": "inv_204",
  "tenantId": "org_a",
  "decisionEffect": "Deny",
  "reasonCode": "BUSINESS_WINDOW_CLOSED",
  "policyVersion": "invoice-approve-v6",
  "environmentEvidence": {
    "businessCalendarRevision": "calendar-org-a-v12",
    "devicePostureVerified": true,
    "mfaAgeBucket": "under-5-min"
  }
}
```

This is an **illustrative** event. Server logs need role/tenant-scoped access control, policy-defined retention, and policy-change traceability. Never log access tokens, OTPs, secrets, full location histories, or private payloads solely to explain a `Deny`.

**Public responses should not return all environment details.** A `403` error may return `ACCESS_DENIED` with a request ID; a “re-authentication required” prompt may be returned when policy permits without exposing resource existence. Do not expose `riskScore`, evaluated IP addresses, ACL groups, or internal reasons by default to callers not entitled to know them.

### Transparency and user experience

Location- or device-based policies can cause false denials, especially for remote workers or assistive tools. Provide clear support paths: re-authenticating, enrolling a device, alternative verification, or requesting access through an approved workflow. **Never resolve incidents by disabling environment checks** or granting broad admin privileges.

## 13. Common mistakes

| Mistake | Manifestation | Prevention |
| --- | --- | --- |
| **Trusting client time** | User alters `clientTime` to fall within allowed hours | Use server clock and trusted calendar |
| **Trusting arbitrary X-Forwarded-For** | Caller spoofs an internal IP | Configure trusted proxies/gateways; normalize IP |
| **Trusting device headers/cookies** | `X-Device-Compliant:true` grants access | Verify MDM/attestation bound to session/device |
| **Confusing authentication with authorization** | Valid MFA ⇒ allows admin action | Role/action/resource/tenant must still be checked |
| **Missing attribute treated as true** | `deviceCompliant ?? true` | Missing/invalid/unavailable ⇒ no `Permit` |
| **Confusing 0 with missing** | `if (!riskScore)` | Check type and presence separately |
| **Wrong timezone** | Fixed UTC offset applied across all tenants | Configured timezone and calendar policy, handle DST |
| **Incomplete cache context** | Morning `Permit` reused during night shift | Bound TTL, context version, revalidation |
| **Missing tenant scope** | Tenant A's business window applied to B | Tenant from real resource, per-tenant policy |
| **Treating location as absolute proof** | IP geo assumed 100% accurate | Assess confidence, privacy, and supplementary controls |
| **Stale risk signal** | User flagged high risk while cache still shows low | Define freshness, revocation, and expiry |
| **PDP error turned into success** | `catch(() => true)` | Fail closed, never turn errors into `Permit` |
| **UI-only enforcement** | Button hidden after hours while API still runs | Server-side PEP on all call paths |
| **Excessive raw telemetry storage** | Logging full IPs, device IDs, locations, tokens | Minimize/aggregate/redact and control audit access |

## 14. Environment attribute test matrix

Tests should vary **one attribute at a time**, keeping subject, action, and resource constant whenever possible:

| Scenario | Expected |
| --- | --- |
| Approver in right tenant, invoice submitted, all environment valid | `Permit` under illustrative policy |
| Same actor outside business window | `Deny` |
| `businessWindowOpen=false` from trusted source | `Deny`, not treated as missing |
| `businessWindowOpen` absent/`null` | No `Permit`; report missing required attribute |
| Calendar service timeout or tenant schedule unloadable | `Indeterminate` / deny execution |
| In-window per client clock, out-of-window per server | Client value not used to grant access |
| Request near window closing boundary | Boundary rules and commit revalidation follow policy |
| Tenant changes timezone or adds a holiday | Cache/policy reflects new revision and schedule |
| User sends `X-Forwarded-For` spoofing office IP | Unverified header not treated as trusted network attribute |
| User on VPN without approver role | `Deny` |
| `deviceCompliant=false` | `Deny` |
| Device posture missing, stale, or MDM unreachable | No `Permit` |
| Device claim not bound to current session/principal | Not used to grant access |
| MFA recently verified for the right session | Passes MFA condition |
| MFA older than 5 minutes | `Deny` for actions requiring fresh MFA |
| MFA timestamp in the future or wrong type | No `Permit` |
| Risk level `high`, valid role | `Deny` under illustrative policy |
| Risk level missing/PIP error | No `Permit` |
| `riskScore=0` with valid schema | Not conflated with missing |
| Tenant A approver requests tenant B invoice | `Deny` despite valid environment |
| Invoice not `submitted` or created by actor | `Deny` despite valid environment |
| Role revoked after `Permit` cached | Access stops within allowed revocation latency |
| Permission or posture changes between decision and commit | Guard/re-check prevents unauthorized mutation |
| Job enqueued in-window but executes after hours | Execution-time policy enforced properly |
| REST, GraphQL, RPC, or worker sharing same action | All execution paths have equivalent checks |
| Audit and response on invalid environment | Audit captures internal reason; response leaks no sensitive telemetry |

### Scenario exercises

**Scenario A.** A user has the `viewer` role, connecting from an office IP on a compliant device. The `invoice:approve` API only checks `networkZone="corp"`. Is this safe?

**Answer:** No. Network conditions do not replace permissions; the user still needs the appropriate role/action, permission on the real invoice and tenant, and all other policy conditions.

**Scenario B.** Client sends `clientTime` within business hours; server is after hours. Which value should be trusted?

**Answer:** Trust the reliable server timestamp and approved calendar. Client time can only serve as display info or a hint, never as authorization grounds.

**Scenario C.** MFA was verified 10 minutes ago, but the PIP just returned the MFA record 1 second ago. Does this count as “MFA under 5 minutes”?

**Answer:** No. A fresh `observedAt` on the fetched record does not alter the `mfaVerifiedAt` of the authentication event. You must evaluate when MFA actually occurred.

**Scenario D.** The risk engine times out; a developer uses `riskLevel ?? "low"` to allow approval. What is wrong?

**Answer:** This is fail-open. When `riskLevel` is a required attribute and cannot be verified, the PEP must not execute. Return a dependency error and record an appropriate audit event.

**Scenario E.** A `Permit` decision is cached for 30 minutes even though the allowed window closes in 2 minutes. What happens?

**Answer:** The cache could allow the action to continue after hours. TTL must be bounded before condition boundaries, using revisions/invalidation or re-evaluation based on sensitivity.

**Scenario F.** The client sends `X-Device-Compliant: true`, while the MDM source reports the device as non-compliant. Which source should be evaluated?

**Answer:** Use only posture evidence verified through a trusted source and bound to the right session/device; client headers carry no authority.

## 15. Implementation checklist

- [ ] Does each environment attribute have a **specific purpose**, with dependent actions clearly documented?
- [ ] Are timezone, calendar, server clock, and boundary rules defined without trusting client time?
- [ ] Are network/IPs normalized through trusted proxies/gateways without trusting arbitrary forwarded headers?
- [ ] Are device posture and MFA verified from trusted sources, bound to the right session, and given expirations?
- [ ] Do risk signals have versioning, freshness checks, and error handling?
- [ ] Is there schema validation distinguishing `false`/`0` from missing/invalid/unavailable?
- [ ] Does the PEP execute only upon a valid `Permit` over **subject–action–resource–context**?
- [ ] Are role, ACL, tenant, and resource checks enforced independently of environment conditions?
- [ ] Does decision caching account for dynamic attributes, policy versions, and shortest validity periods?
- [ ] Do transactions, streaming, and background jobs have policies for changing context?
- [ ] Do audits capture minimal source/version/reason without logging tokens or excessive telemetry?
- [ ] Do negative tests cover boundary hours, wrong timezones, spoofed headers, stale MFA, missing device/risk, and cross-tenant requests?

## 16. Conclusion

**Environment attributes allow ABAC to reflect real-world context at request time**: time windows, connection paths, device posture, authentication assurance, and risk signals. They are tools to **narrow and condition access**, not replacements for principal authentication, roles, ACLs, or server-side resource/tenant checks.

Using environment attributes safely requires defining **trusted sources, valid values, freshness, scope bounds, and missing-data semantics**; keeping policies transparent at the PDP, enforcing at the PEP, never letting cached `Permit` decisions outlive environmental limits, and testing transitions across conditions. Combined with RBAC, object- and tenant-level permissions, auditing, and fail-closed defaults, these attributes reduce unauthorized access risks without turning untrusted headers or signals into new “permissions.”
