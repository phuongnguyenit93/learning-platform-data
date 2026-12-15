# Session Assurance: Session Assurance Levels in Context-Aware Authorization

A user may log in successfully, hold the right role, and access the right resource, yet **the current working session still lacks sufficient assurance to perform a sensitive action**. For example, an employee is allowed to read reports under a normal login session; when exporting full customer data, the system requires recently verified multi-factor authentication. A stolen session, authentication performed too long ago, or an unverified authentication signal must never turn into data-export authority.

**Session assurance** is the substantiated level of trust in an **authenticated session**, covering the authentication methods actually performed, the timing of authentication/additional checks, session continuity and validity, and verified risk signals. In **context-aware authorization**, the PDP consumes these attributes as part of **context** to decide whether a request may proceed, requires **step-up authentication** (supplementary verification), or must be denied.

This lesson belongs to the **Context-aware access** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. It connects subject, action, resource, and context with RBAC/ABAC, object- and tenant-level permissions, server-side enforcement, policy management, auditing, and access-security testing.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **authentication**, **session assurance**, **authorization**, and **re-authentication/step-up**.
2. Identify trustworthy session attributes such as `auth_time`, authentication methods, MFA timestamps, session expiration, revocation status, and verified device/context signals.
3. Design assurance requirements **by action and resource**, rather than solely by role or an `isLoggedIn` flag.
4. Structure a PEP–PDP–PIP flow handling `Permit`, `Deny`, step-up requests, and unevaluable errors without accidentally granting access.
5. Implement “recent MFA” checks using server/IdP-verified timestamps combined with tenant/ownership and resource state.
6. Prevent session fixation, session hijacking, replay, CSRF, and state mutations between permission check and execution; build audits and test matrices.

## 2. Authentication and Session Assurance Are Not Business Permissions

In a request such as:

```http
POST /api/reports/R42/export
Authorization: Bearer <verified-access-token>
```

there are three independent questions:

1. **Authentication:** is this token/session valid, issued for this application/API, and confirming the right subject?
2. **Authorization:** does the subject hold `report:export` on report `R42` in the matching tenant, and does policy allow exporting this data?
3. **Session assurance:** does the session carry **sufficiently strong and fresh authentication evidence** for the export operation?

Session assurance answers the third question; it **does not** replace the first two. Completing MFA does not grant permission to view someone else's document; holding the `auditor` role in tenant A also does not prove the current session is safe enough to export restricted data.

| Term | Meaning | Example |
|---|---|---|
| **Session validity** | Session is currently active, unrevoked, bound to the right subject | `session.revoked = false`, `expiresAt > now` |
| **Authentication strength** | How authentication was performed and confirmed by a trusted provider | Single- or multi-factor; whether a phishing-resistant mechanism was used |
| **Authentication freshness** | How long since the most recent qualifying authentication | MFA verified 3 minutes ago |
| **Session assurance level** | Assurance tier assigned by policy based on authentication evidence and session management | Requiring higher authentication level for sensitive operations |
| **Step-up** | Requiring supplementary authentication when the current session falls short | Verifying MFA before exporting |
| **Authorization permission** | Business permission granted to subject on resource | `report:export` in the right tenant |

Standards/workflows may use terms like **Authenticator Assurance Level (AAL)**, `acr`, or `amr`, yet **the meaning and verification of claims must follow the chosen IdP/protocol/standard**. Never treat a token containing strings like `AAL2`, `mfa`, or `amr` as sufficient if the token's issuer, audience, signature, validity, issuance context, and fit with current requirements have not been verified.

## 3. Where Do Assurance Attributes Come From?

Session assurance is a set of **attributes with provenance and timestamps**, not an arbitrary boolean:

| Attribute / Evidence | Authoritative Source | Usage |
|---|---|---|
| `subjectId`, `sessionId` | Verified Identity Provider (IdP), session store, or authn middleware | Bind decisions to the right subject/session |
| `authenticatedAt` or verified `auth_time` claim | IdP/session authority | Measure freshness of primary authentication |
| `mfaVerifiedAt` | Authentication/step-up system proving completion | Measure freshness of actually completed MFA |
| `authenticationMethods`, `acr/amr` | Trusted IdP, per claims contract | Determine actual method/assurance level |
| `phishingResistant` | Evaluated by authentication service, not client-declared | Enforce stronger requirement for special actions |
| `expiresAt`, `idleExpiresAt`, `revokedAt` | Session store/token validation/revocation | Block expired, idle, or invalidated sessions |
| `activeTenantId` | Session context with verified membership | Prevent using tenant A roles on tenant B resources |
| `riskLevel` or device signals | Trusted risk engine/MDM/gateway per contract | Support conditional checks; never replace permissions |
| `now` | Server-side trusted clock | Compute authentication lifetime; never trust client clocks |

Signals like IP, geography, browser, or “known device” carry varying trust levels; they can be altered by VPNs, cellular networks, or proxies. Never treat IP or user-agent as MFA evidence. If using `X-Forwarded-For`, the gateway must be configured with trusted proxies and strip/overwrite client-submitted headers.

### Why Not Trust Request Body/Headers to Raise Assurance?

```http
POST /api/reports/R42/export
X-MFA-Verified: true
X-Trusted-Device: true

{"mfaVerifiedAt":"2026-11-28T10:00:00Z"}
```

This is solely client-sent data. The server must never raise assurance from those values. Only authentication events with evidence from the IdP/session/step-up service may update the assurance state used in permission decisions.

If the app uses session cookies, verify the cookie belongs to a valid session; `HttpOnly`, `Secure`, `SameSite`, and CSRF protection where applicable are related defense layers, yet do not grant business permissions by themselves.

## 4. Assurance Requirements Must Bind to Action and Resource

A context-aware policy can differentiate operations by risk:

| Action | Authorization Conditions | Illustrative Assurance Requirement |
|---|---|---|
| `report:read` on tenant-public report | Right tenant, read role, resource policy allows | Valid session |
| `report:update` on own `draft` report | `editor`, owner, editable state | Valid session and MFA verified within 15 minutes |
| `report:approve` | `approver`, no self-approval, valid state | Recent MFA; may require stronger method |
| `report:export` on `restricted` docs | `auditor`, sufficient clearance, record/field limits | MFA within 5 minutes, phishing-resistant proof if policy specifies |
| `tenant:change-roles` | Authorized admin in tenant, no SoD violation | Supplementary verification very close to change time |
| `session:revoke-all` | Account owner or authorized admin only | Step-up or appropriate identity-recovery mechanism |

**Durations are strictly policy examples**, not mandatory standard limits. Choose lifetimes based on sensitivity, threat model, and operational commitments. Broad operations like bulk export can require higher assurance than reading a single record.

There is no rule that “stronger roles skip assurance.” Role determines *what may be done*, while session assurance determines *whether verification strength at execution time is sufficient*. A request must satisfy **both** and all relevant tenant/ABAC conditions.

### Distinguish “Lacks Permission” from “Insufficient Assurance”

- **Missing permission, wrong tenant, wrong ownership, suspended account:** `Deny`. Additional MFA cannot fix missing business permissions.
- **Has permission yet valid session lacks fresh/appropriate MFA:** May return **StepUpRequired** per policy; the operation **has not executed**.
- **Invalid session, unable to read mandatory assurance source, IdP/PIP/PDP error:** Fail safely; never synthesize `Permit` or infer MFA completed.

This flow prevents using step-up as a “bypass” to grant privileges to a user who has no rights to the resource.

## 5. Context-Aware Authorization Evaluation Lifecycle

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as API / PEP
    participant I as IdP / Session & PIP
    participant D as PDP
    participant DB as Resource DB
    C->>E: POST /reports/R42/export
    E->>I: Validate session, get identity + assurance
    I-->>E: Subject, session ID, auth/MFA timestamps
    E->>DB: Resolve report and tenant from trusted source
    DB-->>E: Owner, classification, status, version
    E->>D: Decide(subject, report:export, R42, session context)
    D-->>E: Deny / StepUpRequired / Permit / Indeterminate
    alt Lacks permission or indeterminate
      E-->>C: Deny; do not export data
    else Has permission yet needs step-up
      E-->>C: Return supplementary auth requirement
      C->>I: Complete step-up via secure flow
      I-->>C: Evidence session assurance was elevated
      C->>E: Resend new request
      E->>D: Re-evaluate all attributes and permissions
      D-->>E: Permit if all conditions still hold
    else Permit
      E->>DB: Retrieve exact authorized data
      DB-->>E: Filtered data
      E-->>C: Export output
    end
```

The **PEP** enforces on the server, **PDP** makes decisions from policy, **PIP** provides trusted session/resource/role attributes, and **PAP** manages policies and assurance requirements. Splits can vary: PDP can query PIP directly or PEP can gather attributes for PDP. The invariant is that clients never dictate `assuranceLevel`, `mfaVerifiedAt`, or resource state.

### Evaluation Order to Avoid Information Disclosure

1. Authenticate primary identity and session; stop if invalid.
2. Map endpoint to canonical action on server; resolve resource and tenant from authoritative sources.
3. Check permissions, membership, object-level policy, classification, and ABAC conditions.
4. Only when the request **is otherwise business-permitted**, check the assurance required for the action.
5. If assurance is missing yet validly upgradable, request step-up; if sufficient, `Permit`.
6. PEP executes on the exact checked resource with proper freshness/versioning and audits the outcome.

This order is a design recommendation to avoid leaking resource existence or prompting MFA needlessly to unauthorized users. Some PDPs evaluate conditions in parallel, yet client responses must still respect information-disclosure policies.

## 6. Designing a Safe Step-Up Flow

**Step-up** updates only the **session's authentication evidence**, never adding permissions or bypassing policy. A safe lifecycle:

1. Server determines the caller has matching permissions and resource, yet lacks assurance for the action.
2. Server issues a short-lived **challenge**, bound to `subjectId`, `sessionId`, tenant, action, resource or operation scope, random nonce, and explicit purpose.
3. User completes supplementary verification using a method supported by the IdP/step-up service; server must verify the result.
4. Server checks challenge is unexpired, unused, and matches subject/session/scope; consumes challenge once and updates assurance evidence in the trusted session store.
5. Client sends a **new request**. PEP/PDP re-check permissions, resource, tenant, state, version, and freshness; never auto-replay the operation merely because the step-up callback succeeded.

Illustrative challenge schema:

```json
{
  "challengeId": "ch_7bc9...",
  "subjectId": "user-17",
  "sessionId": "session-92",
  "tenantId": "alpha",
  "action": "report:export",
  "resourceId": "R42",
  "purpose": "step-up-for-sensitive-export",
  "expiresAt": "2026-11-28T10:05:00Z",
  "used": false
}
```

These values must be **server-generated and stored/sealed against tampering**. `challengeId`/nonce must be unpredictable. Callback handlers must never blindly trust client-returned fields; verify evidence from the IdP and atomically update challenge state to block replay.

If the product uses OAuth/OIDC to trigger supplementary authentication, follow the protocol contract and the IdP's representation of `acr`/`amr`/`auth_time` instead of inventing an `MFA=true` header. Never assume every method labeled “MFA” is phishing-resistant.

## 7. TypeScript Example: Session Assurance Combined with RBAC, ABAC, and Tenant

The example below assumes PEP/PIP already loaded **identity, session, roles, and resource metadata from trusted sources**, passing runtime schema validation. The PDP evaluates three layers: **business permissions**, **object attributes**, and **session assurance**. Code uses 15/5-minute windows **strictly to illustrate policy**.

```ts
type Action = "report:read" | "report:update" | "report:export";
type Role = "viewer" | "editor" | "auditor";
type Effect = "Permit" | "Deny" | "StepUpRequired" | "Indeterminate";

type Subject = {
  id: string;
  active: boolean;
  memberTenants: string[];
  rolesByTenant: Record<string, Role[]>;
  clearance: "standard" | "restricted";
};

// Retrieved from session authority after validating ID/signature/token.
type TrustedSession = {
  id: string;
  subjectId: string;
  valid: boolean;
  revoked: boolean;
  activeTenantId: string;
  authenticatedAtMs: number;
  expiresAtMs: number;
  idleExpiresAtMs: number;
  mfa?: {                       // ONE MFA event from trusted verifier
    verifiedAtMs: number;
    phishingResistant: boolean; // Method of THAT EXACT event
  };
};

type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  visibleToTenant: boolean;
  classification: "public" | "restricted";
  status: "draft" | "locked";
  version: number;
};

type Context = { nowMs: number }; // server clock
type Decision = {
  effect: Effect;
  reason: string;
  requiredAssurance?: "recent-mfa" | "phishing-resistant-mfa";
};

const MAX_UPDATE_MFA_AGE_MS = 15 * 60_000;
const MAX_EXPORT_MFA_AGE_MS = 5 * 60_000;

function isRecentEvent(
  timestamp: number | undefined,
  nowMs: number,
  maxAgeMs: number,
): boolean {
  return typeof timestamp === "number" &&
    Number.isFinite(timestamp) &&
    timestamp <= nowMs &&
    nowMs - timestamp <= maxAgeMs;
}

function hasRecentMfa(
  session: TrustedSession,
  nowMs: number,
  maxAgeMs: number,
): boolean {
  return session.mfa !== undefined &&
    session.mfa.verifiedAtMs >= session.authenticatedAtMs &&
    isRecentEvent(session.mfa.verifiedAtMs, nowMs, maxAgeMs);
}

function decide(
  subject: Subject,
  session: TrustedSession,
  action: Action,
  report: Report,
  context: Context,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "Deny", reason });
  const permit = (): Decision => ({ effect: "Permit", reason: "allowed" });
  const stepUp = (
    requiredAssurance: "recent-mfa" | "phishing-resistant-mfa",
  ): Decision => ({
    effect: "StepUpRequired",
    reason: "session_assurance_insufficient",
    requiredAssurance,
  });

  const now = context.nowMs;
  if (!Number.isFinite(now)) return deny("invalid_server_clock");
  if (!subject.active || !session.valid || session.revoked ||
      session.subjectId !== subject.id)
    return deny("invalid_identity_or_session");

  const sessionTimesValid =
    Number.isFinite(session.authenticatedAtMs) &&
    Number.isFinite(session.expiresAtMs) &&
    Number.isFinite(session.idleExpiresAtMs) &&
    session.authenticatedAtMs <= now &&
    now < session.expiresAtMs && now < session.idleExpiresAtMs;
  if (!sessionTimesValid) return deny("expired_or_invalid_session");

  const tenant = session.activeTenantId;
  if (!subject.memberTenants.includes(tenant) || report.tenantId !== tenant)
    return deny("tenant_boundary");
  const roles = subject.rolesByTenant[tenant];
  if (!Array.isArray(roles)) return deny("missing_role_attributes");
  if (report.classification === "restricted" &&
      subject.clearance !== "restricted")
    return deny("insufficient_clearance");

  // Check object-level permissions BEFORE requesting step-up.
  if (action === "report:read") {
    const canRead = roles.some(r => r === "viewer" ||
      r === "editor" || r === "auditor");
    if (!canRead || (!report.visibleToTenant &&
        report.ownerId !== subject.id))
      return deny("missing_object_read_grant");
    return permit();
  }

  if (action === "report:update") {
    if (!roles.includes("editor") ||
        report.ownerId !== subject.id || report.status !== "draft")
      return deny("missing_update_grant_or_invalid_state");
    if (!hasRecentMfa(session, now, MAX_UPDATE_MFA_AGE_MS))
      return stepUp("recent-mfa");
    return permit();
  }

  // report:export: separate permission, not inherited from report:read.
  const canExport = roles.includes("auditor") &&
    (report.ownerId === subject.id || report.visibleToTenant);
  if (!canExport) return deny("missing_export_grant");
  if (!hasRecentMfa(session, now, MAX_EXPORT_MFA_AGE_MS) ||
      !session.mfa?.phishingResistant)
    return stepUp("phishing-resistant-mfa");
  return permit();
}
```

Key takeaways from this pattern:

- Decisions rely on **server-verified sessions**, never pulling MFA timestamps or `phishingResistant` flags from JSON bodies, local storage, or arbitrary headers.
- `StepUpRequired` **is not `Permit`**. The PEP must halt processing and only start an appropriate challenge, without reading/writing protected data.
- Even with MFA, wrong tenant, missing role, non-owner, or insufficient clearance still yields `Deny`.
- `isRecentEvent` rejects future or non-finite timestamps; current time comes from the server.
- `session.mfa.phishingResistant` is valid only when the authentication source **genuinely proved** that method. Both timestamp and method belong to **the same MFA event** and must bind to the exact verified session/subject; never combine a fresh MFA timestamp with an old method flag from a separate authentication. The adapter must validate that relationship before building `TrustedSession`.

The code focuses on **session assurance**, so it omits token scopes, all role/ACL variations, and detailed authentication properties. When integrating, verify access tokens (issuer, audience, signature, expiry, token type), enforce granted scopes/permissions, validate PIP data at runtime, and map lookup failures to `Indeterminate`/safe denial rather than treating missing attributes as weak assurance easily bypassed.

### PEP Must Not Auto-Execute When Step-Up Is Requested

```ts
// Pseudocode: helpers depend on framework, session store, and IdP.
async function exportReportHandler(req: HttpRequest) {
  const subject = await loadVerifiedSubject(req);
  const session = await loadTrustedSession(req); // verify session + MFA events
  const report = await loadReportFromDatabase(req.params.reportId);
  if (!report) return notFoundResponse();

  const decision = decide(
    subject, session, "report:export", report, { nowMs: Date.now() },
  );
  await auditAuthorization({
    subjectId: subject.id, tenantId: report.tenantId,
    action: "report:export", resourceId: report.id, decision,
  });

  if (decision.effect === "StepUpRequired") {
    // Challenge must bind subject/session/action/resource and expiry.
    return beginVerifiedStepUp(session, subject, report, decision);
  }
  if (decision.effect !== "Permit") return denyOrUnavailable(decision);

  // Must filter fields and check permissions at actual export time.
  return exportAuthorizedFields(report, subject);
}
```

If export occurs inside a **background job**, pre-job supplementary authentication does not mean the worker holds indefinite data access. The worker must carry a scoped authorization context, check permission validity at execution time per policy, and never run with global database privileges on behalf of every user. For multi-report exports, apply permissions to every record and every field.

## 8. Session Assurance Is More Than “MFA Once Succeeded”

### 8.1. Session Age, Idle Time, and Most Recent Authentication

Systems can enforce independent bounds:

- **Absolute expiry:** session expires after a maximum lifetime, even with ongoing activity.
- **Idle expiry:** session expires after an inactivity period; activity updates must be securely managed server-side.
- **Authentication freshness:** maximum time since the last qualifying authentication (`auth_time`).
- **Step-up freshness:** maximum time since the last verified supplementary authentication, potentially shorter than session lifetime.

Refreshing an access token or extending a session **is not necessarily re-authenticating the user**. Never reset `auth_time`/`mfaVerifiedAt` merely because a token was refreshed. Certain actions require re-authentication even while the session remains unexpired.

### 8.2. Session Hijacking, Fixation, and Replay

MFA does not solve everything: a stolen session cookie or access token can be used by another party within its validity window. Design controls include:

1. Generate unpredictable random session IDs; reject attacker-supplied session IDs (**anti-fixation**); rotate IDs across sensitive authentication state transitions when appropriate.
2. Use HTTPS cookies with proper `Secure`, `HttpOnly`, `SameSite`; restrict `Domain`/`Path` scope and protect against CSRF for cookie authentication.
3. Enforce absolute/idle expiry, revocation, concurrent-session limits, and logout mechanisms.
4. Where policy requires, consider sender-constrained tokens or hijack detection checks; never rely solely on IP/user-agent as definitive proof.
5. For step-up challenges, bind subject/session/purpose/action/resource with short TTLs and single-use tokens to stop replay.

**Freshness is meaningful only when sessions and authentication events are reliably bound.** Never copy MFA evidence from Alice's session to Bob's session or to resources/tenants outside the challenge's scope.

### 8.3. Session Assurance and Changing Risk Mid-Session

An application can monitor signals such as device swaps, anomalous network changes, requests from sensitive regions, or unusual request patterns. Policy may demand supplementary verification or denial, provided:

- Risk uses sufficiently trustworthy signal sources and handles false positives.
- `risk=low` never turns a missing-role caller into an authorized one.
- When the risk engine is down, never default to `risk=low` for sensitive actions.
- Context-dependent access rights are re-evaluated on **each relevant request**, not solely at login.

## 9. Session, Tenant, and Resource Can Change After Step-Up

Suppose a user holds the `auditor` role in tenant A and completes MFA at 10:00 to export `R42`. At 10:02, they switch active tenant to B and request exporting `R55`. The verified MFA may still be fresh in time, yet **authorization for tenant B and `R55` must be evaluated independently**. Authentication evidence never transfers permissions across tenants.

If `R42` changes to `restricted` or an ACL is revoked while the user performs step-up, the subsequent request must re-read resource/membership and decide on the new state. Never treat a successful challenge as pre-approval to perform a previously vetted action blindly.

### TOCTOU: Decision Valid at Evaluation Yet Invalid at Write

```text
T1: PDP checks session/MFA fresh enough, report in draft state.
T2: Editor permission is revoked or report transitions to locked.
T3: API attempts update using T1's decision.
```

For resource state, use a conditional write:

```sql
UPDATE reports
SET title = :validatedTitle, version = version + 1
WHERE id = :verifiedReportId
  AND tenant_id = :verifiedTenantId
  AND owner_id = :verifiedSubjectId
  AND status = 'draft'
  AND version = :expectedVersion;
```

If zero rows are updated, never report success. When roles/assurance live in separate services, control freshness/revocation per risk—for instance, authoritative re-checks close to write time or version/invalidation mechanisms. A single SQL statement on the `reports` table does not create an atomic transaction across distributed services.

## 10. Caching and Assurance Data Sources

The **PIP** can supply session, role, resource, and risk-signal attributes. PDP/PEP may cache to reduce latency, yet caching must never extend validity past policy bounds.

| Cached Data | Critical Constraint |
|---|---|
| Session validity/revocation | By session ID and subject; freshness aligned with revocation SLA |
| MFA event | Exact session/subject, method, timestamp, freshness; never shared across sessions |
| Role/membership | Subject and tenant; invalidation when roles change |
| Policy | Policy version and action assurance requirements |
| Resource | Canonical ID, tenant, classification, status, version |
| Authorization decision | Subject, session assurance state, action, resource, tenant, policy version, and dependent attributes |

**Never cache `Permit` keyed only by `userId`**: the same user may view public reports under an ordinary session yet be barred from exporting restricted reports without MFA; outcomes can shift minute-by-minute as freshness expires.

If PDP/PIP times out or the session store cannot confirm mandatory details, never fall back to an expired cached `Permit`. Operational design should specify deadlines, bounded retries, data versioning, and `Indeterminate` handling suited to action risk.

## 11. HTTP, UI, and Auditing When Supplementary Verification Is Needed

`StepUpRequired` is an **internal business decision state**, not a mandatory standard HTTP code. The API may return a `403` response with a reason code and minimal challenge payload, or a `401`/OAuth challenge suited to the chosen protocol. Avoid emitting arbitrary codes that clients handle inconsistently.

An illustrative contract:

```json
{
  "error": "step_up_required",
  "challengeId": "ch_7bc9...",
  "requiredMethod": "verified_mfa",
  "expiresInSeconds": 180
}
```

Challenge ID is merely an opaque reference, disclosing no resource metadata or internal policy details. The UI can display an extra verification prompt, yet **the server decides and the server verifies completion**; clients must never set `stepUpCompleted=true`. Upon return, send a new request re-checking permissions and the real resource.

For auditing, record at minimum:

- `requestId`, subject/session ID in log-policy-compliant form, active tenant, action, and canonical resource ID.
- Decision `Permit`/`Deny`/`StepUpRequired`/`Indeterminate` with reason code and policy version.
- **Evaluated** assurance level, verified method as non-sensitive metadata, and bucketed MFA age if needed.
- Challenge issued/completed/failed/expired; anti-replay and session revocation events.
- Actual business outcome separate from the permission decision.

Never log cookies, bearer tokens, OTPs, key secrets, sensitive assertion contents, or full personal data. You can mask session IDs or store controlled reference hashes/identifiers to minimize log risk.

## 12. Session Assurance Testing Matrix

Setup: Alice is an `editor` in tenant A and owns report `R42`; Bob is an `auditor` in A with `restricted` clearance. Sample policy: reading requires a valid session, updating requires MFA within 15 minutes, and exporting restricted requires MFA within 5 minutes plus phishing-resistant proof. Test across both PDP and HTTP endpoints:

| Test | Scenario | Expected Result |
|---|---|---|
| S01 | Alice reads authorized report, valid session, no recent MFA | `Permit` if other read conditions valid |
| S02 | Alice updates her report, MFA 2 minutes old | `Permit` |
| S03 | Alice updates her report, MFA 20 minutes old | `StepUpRequired`, **no write** |
| S04 | Viewer lacks update permission yet just did MFA | `Deny`; MFA creates no permission |
| S05 | Tenant A editor updates tenant B report, fresh MFA | `Deny` due to tenant |
| S06 | Revoked session with still-fresh MFA event | `Deny` |
| S07 | Session past `expiresAt` or `idleExpiresAt` | `Deny` |
| S08 | Client sends `mfaVerifiedAtMs=now` in body | Does not elevate assurance |
| S09 | IdP/session store cannot supply mandatory MFA event | No permission granted; step-up or safe error per cause |
| S10 | MFA timestamp in the future | Do not treat as valid recent MFA |
| S11 | Bob exports restricted with 2-minute MFA that is not phishing-resistant | `StepUpRequired` if policy mandates strong method |
| S12 | Bob exports restricted with MFA confirmed for right method and freshness | `Permit` if resource permissions valid |
| S13 | Fresh MFA, yet `report:export` permission revoked | `Deny` |
| S14 | Step-up challenge mismatches session/subject/action/resource | Reject callback/challenge; do not update assurance |
| S15 | Used or expired challenge re-submitted | Reject replay |
| S16 | Resource changes `draft` to `locked` after step-up | New request `Deny` or conditional write fails |
| S17 | Active tenant switched A → B after step-up | Re-evaluate role, membership, and resource in B |
| S18 | PDP/PIP timeout fetching mandatory assurance | Fail closed; disallow access based on guessed data |

Do not check status codes alone: confirm **no database updates, export files, created jobs, or outbound webhooks** occur prior to a qualifying `Permit`.

### Illustrative TypeScript Unit Tests

```ts
const NOW = 1_700_000_000_000;
const alice: Subject = {
  id: "alice", active: true, memberTenants: ["A"],
  rolesByTenant: { A: ["editor"] }, clearance: "standard",
};
const session: TrustedSession = {
  id: "s1", subjectId: "alice", valid: true, revoked: false,
  activeTenantId: "A", authenticatedAtMs: NOW - 60 * 60_000,
  expiresAtMs: NOW + 60 * 60_000,
  idleExpiresAtMs: NOW + 10 * 60_000,
  mfa: {
    verifiedAtMs: NOW - 2 * 60_000,
    phishingResistant: false,
  },
};
const report: Report = {
  id: "R42", tenantId: "A", ownerId: "alice",
  visibleToTenant: false, classification: "public",
  status: "draft", version: 4,
};
const context: Context = { nowMs: NOW };

expect(decide(alice, session, "report:update", report, context).effect)
  .toBe("Permit");
expect(decide(alice, {
  ...session, mfa: { verifiedAtMs: NOW - 20 * 60_000, phishingResistant: false },
},
  "report:update", report, context).effect).toBe("StepUpRequired");
expect(decide(alice, { ...session, revoked: true },
  "report:update", report, context).effect).toBe("Deny");
expect(decide(alice, {
  ...session, mfa: { verifiedAtMs: NOW + 60_000, phishingResistant: false },
},
  "report:update", report, context).effect).toBe("StepUpRequired");
expect(decide(alice, session, "report:update",
  { ...report, tenantId: "B" }, context).effect).toBe("Deny");
expect(decide({ ...alice, rolesByTenant: { A: ["viewer"] } },
  session, "report:update", report, context).effect).toBe("Deny");
```

These `expect` calls assume Jest/Vitest. This unit test only verifies the decision function given **already-verified inputs**. Integration tests must ensure:

1. Middleware distrusts `MFA=true` headers/bodies and ignores forged timestamps.
2. Session/IdP provides method, timestamp, and revocation state for the exact subject and session.
3. Step-up challenges enforce TTL, nonce, scope binding, and single-use; callbacks do not directly execute actions.
4. On `StepUpRequired`, DB/exports/jobs remain untouched; once step-up completes, requests re-evaluate.
5. APIs never bypass the PEP via batches, GraphQL, background workers, or admin endpoints.

## 13. Practice Scenario: Exporting Data After MFA

A company has tenants `north` and `south`. Minh holds the `auditor` role in `north`, and no role in `south`. Data `D9` belongs to `north`, classified `restricted`. The system requires phishing-resistant MFA within 5 minutes when exporting.

At 10:00 Minh logs in with a password, at 10:03 completes ordinary MFA (not verified as phishing-resistant), and at 10:05 requests to export `D9`. At 10:06 Minh completes an IdP-verified phishing-resistant method, yet an admin just revoked the `auditor` role. Minh then attempts to export `D9` and a document `D10` belonging to `south`. The client also sends `{"mfaVerifiedAt":"now","role":"auditor"}`.

**Answer:**

1. At 10:05, which condition is missing even though Minh still holds business permissions in `north`? What does the PDP return and what must the PEP do?
2. After supplementary verification at 10:06, may Minh export `D9` if the role was revoked? Why?
3. For `D10` in `south`, can valid MFA substitute for tenant membership?
4. Why are role and MFA time fields in the request body insufficient as evidence?
5. If export runs via a worker several minutes after job creation, what must be re-checked before the worker reads data?

**Hints:** At 10:05, the MFA method fails the phishing-resistant requirement, so if permissions still hold, step-up is required and export must not proceed. After 10:06, role revocation causes **Deny**, regardless of high session assurance. `D10` outside the tenant remains unexportable. Role/MFA in the body are untrusted inputs. The worker needs verified scoped authority checking lifetime and resource/entitlement changes per policy, never relying indefinitely on job-creation permissions.

## 14. Key Takeaways

**Session assurance** is the reliability and freshness of **session authentication evidence**, not a permission. When implementing context-aware access, PEP/PDP must combine valid sessions, proven authentication methods, `auth_time`/MFA freshness, revocation status, and contextual signals with RBAC/ABAC, tenant, and object-level permissions. **Step-up elevates only assurance**, never granting business privileges, and completes only after server-side evidence verification; the action must be re-evaluated on the subsequent request. Without a trustworthy `Permit`, there is no access: protecting sessions, challenges, freshness, caches, audits, and failure-path testing preserves this boundary across the entire request lifecycle.
