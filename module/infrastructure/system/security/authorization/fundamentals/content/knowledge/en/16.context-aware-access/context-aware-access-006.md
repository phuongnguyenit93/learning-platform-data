# MFA State: Multi-Factor Authentication State in Context-Aware Authorization

An employee logs into a reporting application with a password and has an OTP authenticator app enrolled. The employee is allowed to view aggregated data, yet when requesting to **export payroll data**, the system requires multi-factor authentication completed within the last 5 minutes. If the backend only checks a `mfaEnabled=true` flag and allows the file export, the sensitive request can execute even though the user **has not completed MFA in the current session**.

Conversely, someone who completed MFA yesterday may not satisfy the **fresh enough** authentication requirement to change admin permissions today. An OTP code entered successfully also does not prove the person holds permissions on resources in another tenant.

This is why **MFA state** (multi-factor authentication state) is a crucial context attribute when making authorization decisions. This lesson shows how to represent, verify, and use MFA state in the **subject–action–resource–context** model while keeping a clear boundary between **authentication** and **authorization**.

## 1. What Is MFA State and What Is It Not?

**Multi-Factor Authentication (MFA)** requires evidence from at least two independent, appropriate authentication factor categories, typically including:

- **Something you know:** password, PIN.
- **Something you have:** device or authenticator generating one-time codes, security key.
- **Something you are:** biometric factor used within an appropriate authentication mechanism.

Two different passwords **are not** two factor categories. Having an OTP method enrolled without using it in this session **does not mean** the request is multi-factor authenticated.

Some systems use integrated multi-factor authenticators, such as a security key requiring user verification via PIN or biometrics. When designing policies, examine the **actual authentication evidence** and assurance level verified by the authenticator/identity provider, rather than arbitrarily counting input UI screens.

### Four Frequently Confused States

| State or Attribute | Question It Answers | Sufficient for Sensitive Actions? |
| --- | --- | --- |
| **MFA enrolled / configured** | Has the account registered an MFA method? | **No.** Only states a method is available to use |
| **MFA challenged / pending** | Has the system issued an additional authentication challenge? | **No.** No proof of completion yet |
| **MFA verified / satisfied** | Has the user completed a trustworthy MFA check in a defined context? | Can be **one condition**, insufficient by itself to grant access |
| **MFA fresh / assurance sufficient** | Is that check still fresh enough and at the assurance level required for the current action? | Satisfies only the **MFA condition**; still must check action permission, resource, and tenant |

In addition, the system may track whether the factor was **revoked**, expired, the session was logged out, or the evidence is no longer trustworthy. Therefore, MFA state should never be collapsed into a permanent per-user boolean.

Example:

```text
user.mfaEnabled = true           // MFA enrolled, not yet proven used.
session.mfaVerifiedAt = null     // Session has not completed MFA.
stepUpChallenge.status = pending // Waiting; strictly must not Permit.

session.mfaVerifiedAt = 10:00    // Evidence completed at 10:00.
request.now = 10:04             // May be fresh enough for action requiring <= 5 min.
request.now = 10:20             // Fails 5-minute freshness condition.
```

The 5-minute threshold is solely an **illustrative application rule**, not a mandatory universal limit for every system.

## 2. MFA State as an ABAC Context Attribute

In **Attribute-Based Access Control (ABAC)**, an authorization decision can depend on attributes:

```text
authorize(subject, action, resource, context)
    -> PERMIT | DENY | INDETERMINATE
```

| Component | Example Attributes | Role in Decision |
| --- | --- | --- |
| **Subject** | `userId`, membership, role, clearance | Who is calling, and which tenant/group do they belong to? |
| **Action** | `report.read`, `report.export`, `member.role.assign` | Which operation, and what assurance does it require? |
| **Resource** | `reportId`, `tenantId`, `classification`, `state` | Which specific resource, and is it sensitive? |
| **Context** | `mfaVerifiedAt`, assurance level, session, current time | Does the request have sufficiently fresh, context-bound supplementary authentication evidence? |

A policy can be written:

```text
ALLOW report.export if:
  user has an active membership in the report's tenant
  AND role/action permission allows export
  AND user has permission on the specific report
  AND resource classification and state are appropriate
  AND data export purpose has been approved
  AND MFA assurance meets the action's requirement
  AND MFA is fresh enough, bound to the right user and session
  AND all mandatory obligations have been enforced

If a mandatory condition is unproven => do not export report.
```

**MFA is not a permission.** An attacker who compromises a tenant A account and completes MFA still cannot view tenant B reports. Likewise, a viewer who completes MFA does not automatically gain `report.export` reserved for analysts.

### How Do MFA and RBAC/ABAC Work Together?

**RBAC** checks whether the role holds the base action; **ABAC** checks resource and context attributes, where MFA state can be one condition. Object-level permissions or group relationships further restrict **which resource** can be used.

```mermaid
flowchart TD
    A["Request: report.export R-17"] --> B["Authenticate subject and membership"]
    B --> C{"Role has export? Right tenant/object?"}
    C -- "No" --> D["DENY; do not disclose data"]
    C -- "Yes" --> E{"Resource and purpose valid?"}
    E -- "No" --> D
    E -- "Yes" --> F{"MFA state fresh enough, right session, sufficient assurance?"}
    F -- "No, can be supplemented" --> G["STEP_UP_REQUIRED; do not export yet"]
    F -- "Unverifiable due to error" --> H["INDETERMINATE; fail closed"]
    F -- "Yes" --> I["PERMIT if all other policies hold"]
    I --> J["PEP completes audit/masking/obligations"]
    J --> K["Only then release data"]
```

Evaluating **base permissions** before requesting step-up prevents leaking signals to completely unauthorized users. For instance, someone in tenant B requesting A's report R-17 should receive a denial without disclosing the resource, rather than an MFA prompt that could confirm report A exists.

## 3. State Model: Enrolled, Challenge, Verified, Stale, Revoked

A simple model of the MFA lifecycle:

```mermaid
stateDiagram-v2
    [*] --> no_evidence
    no_evidence --> challenge_pending: action needs step-up
    challenge_pending --> verified: verification succeeds
    challenge_pending --> no_evidence: failed/expired/canceled
    verified --> stale: exceeds freshness limit
    verified --> invalid: session/grant/evidence revoked
    stale --> challenge_pending: new step-up requested
    invalid --> challenge_pending: restart per policy
    verified --> verified: subsequent request while still valid
```

The diagram shows **session/request MFA evidence**, not mandatory account states. **Enrolled** state is typically managed independently: a user can be enrolled yet have no qualifying `verified` evidence; or they may have multiple authenticators with differing assurance levels.

Milestones that must be defined clearly:

- **`verifiedAt`:** timestamp when the MFA method was successfully verified per a trusted source.
- **`expiresAt`:** lifetime of the evidence/session allowed by the system, which can be earlier than freshness.
- **`now`:** trusted server-side timestamp at evaluation time.
- **`assurance`:** assurance level or method category proven by the verifier per policy.
- **Session binding:** evidence belongs to the exact user and authorized session/device/context.
- **Revocation:** when a session, authenticator, or grant is invalidated, associated evidence must be handled per policy.

“Fresh” can be computed as:

```text
fresh =
  evidence exists and is reliably verified
  AND evidence.userId == authenticatedUser.id
  AND evidence.sessionId == currentSession.id
  AND now >= verifiedAt
  AND now < expiresAt
  AND (now - verifiedAt) <= maxAgeForAction
```

Control clock skew and anomalous time inputs; never use browser `Date.now()` or client-declared timestamps as MFA evidence.

## 4. Assurance Levels and Phishing Resistance

Not all MFA methods offer the same assurance level, even though all can satisfy ordinary MFA policies when properly implemented.

| Method / Signal | Evidence It Can Provide | Policy Usage Notes |
| --- | --- | --- |
| **Authenticator TOTP** | One-time code from possession factor combined with other factor | Susceptible to phishing; must verify, rate-limit attempts, and prevent replay |
| **SMS OTP** | Code sent to registered phone number | Carries SIM-swap/porting and phishing risks; do not default to high assurance |
| **WebAuthn/FIDO2** | Public-key cryptographic auth with proper origin/RP/challenge checks | Can achieve phishing resistance per protocol properties when **verifier implements and evaluates properly** |
| **Push approval** | User responds to challenge on registered device | Must guard against push fatigue, accidental approvals, and phishing |
| **Recovery code** | Access recovery mechanism | Do not treat automatically as equivalent to strong MFA unless policy allows |
| **Remembered device** | Signal that device was previously trusted | Not inherently equivalent to freshly performed MFA or sufficient assurance for sensitive actions |

**Phishing-resistant** is not a boolean flag clients can declare at will. If a policy requires phishing-resistant assurance, the server or trusted identity provider must inspect the method, protocol parameters, and conditions to determine the assurance level.

For example, with WebAuthn, the verifier must validate cryptographic proof, challenge, credential, RP ID, origin, and user verification flags per design. Never treat the mere presence of the string `webauthn` in a payload as solid proof.

### Do Not Conflate “Logged In with MFA” and “Fresh MFA”

A token may carry claims about authentication methods, yet have been issued or refreshed long after the original MFA event. A policy requiring MFA within 5 minutes needs a **trusted timestamp of the MFA event**, not simply:

- Access token `iat` timestamp.
- Timestamp when a new refresh token was minted.
- Timestamp when the HTTP request reached the server.
- An `mfaEnabled` flag on the user profile.

In OpenID Connect, signals like `acr`, `amr`, and `auth_time` can help determine authentication context **if** the issuer and claims contract are trusted. However, semantics and availability vary by IdP. Never assume `auth_time` is always the latest MFA timestamp or that every `amr` value means MFA completed within the required freshness window.

When freshness evidence is insufficient, the application must require **verified step-up** or deny the action, never infer Permit.

## 5. When to Require MFA Step-Up?

**Step-up authentication** is requesting additional authentication proof when a user already has a session, yet a new action carries higher risk than the current session's assurance threshold.

An illustrative matrix:

| Action | Risk / Context | Example MFA Policy |
| --- | --- | --- |
| `report.read` of `internal` data | Normal scoped read | Valid authenticated session suffices; fresh MFA not required |
| `report.export` of `internal` data | Creating a data copy | MFA verified within 10 minutes |
| `report.export` of `restricted` data | Exporting sensitive data | Phishing-resistant method, evidence within 5 minutes; may still be forbidden by policy |
| `invoice.approve` high limit | Financial state transition | Recent MFA and approval authority, SoD |
| `member.role.assign` granting admin role | Can expand other users' privileges | High MFA assurance, approval, and scope |
| `account.recovery.change` | Changing recovery methods | Trusted MFA/reauth, preventing self-lockout |

These are strictly **risk policy examples**, not mandatory universal timeout recommendations. A system may require fresh MFA for all sensitive operations, or mandate different methods by industry and regulation.

### Step-Up Cannot Grant Extra Permissions

If a user lacks `report.export`, the system should not issue a challenge and then grant access after MFA succeeds. Order:

1. **Check base permissions** on the exact resource, tenant, and action.
2. If permitted yet MFA evidence is insufficient, return **step-up required** without **executing the action**.
3. User completes the challenge via an acceptable method.
4. Server verifies the evidence, binds it to the **exact principal/session**, and records a trusted timestamp.
5. **Re-evaluate full authorization** before executing the action, because membership, resource state, or policy may have changed.

If the user returns 10 minutes later, never reuse a pre-step-up Permission decision without re-evaluating.

### Protecting Challenges and Post-Step-Up Actions

Prevent attackers from abusing a valid MFA challenge to execute a different operation:

- Issue challenges only after identifying a valid session/subject with sufficient base permissions.
- Use unpredictable nonces/challenges, short lifetimes, attempt limits, and replay controls.
- Bind evidence to the session/user; for especially critical operations, consider binding to the action/resource or transaction ID.
- Never put authentication tokens, challenge secrets, or OTP codes in logs or query strings.
- Never treat the client closing a modal or leaving a challenge pending as MFA success.
- Control concurrency and idempotency: after MFA succeeds, money transfers/approvals must not run twice on retries.
- Restrict “remember device” or fallbacks to weaker methods when action policy mandates higher assurance.

Step-up increases **confidence in the caller**, rather than replacing business approvals or separation of duties.

## 6. Server-Side Flow: From Request to Step-Up to Execution

Example API `POST /reports/R-17/export`:

```mermaid
sequenceDiagram
    actor U as User
    participant API as API / PEP
    participant ATTR as Identity + resource store
    participant PDP as Policy
    participant IDP as MFA verifier / IdP
    participant EXP as Export service
    U->>API: Export R-17
    API->>ATTR: Verify user, tenant, role, report, session
    ATTR-->>API: Trusted attributes
    API->>PDP: Subject + report.export + resource + MFA state
    alt No permission or wrong tenant
        PDP-->>API: DENY
        API-->>U: Do not execute / do not disclose resource
    else Has permission yet MFA not fresh enough
        PDP-->>API: STEP_UP_REQUIRED
        API-->>U: Request MFA (do not export yet)
        U->>IDP: Complete challenge
        IDP-->>API: Verified evidence
        API->>ATTR: Confirm current session, evidence, and resource
        API->>PDP: Re-evaluate policy with new MFA state
        PDP-->>API: PERMIT or DENY
        opt Only on valid PERMIT
            API->>EXP: Create private file and enforce obligations
            EXP-->>API: Valid export
            API-->>U: Grant file download permission
        end
    else Cannot evaluate or verifier error
        PDP-->>API: INDETERMINATE
        API-->>U: Safe error, no export
    end
```

In real architectures, the IdP typically verifies the challenge first, and then the API inspects the **new token/session or server-side session state**. The diagram only illustrates responsibilities; it does not mean the IdP can send an unauthenticated callback to flip `mfaVerified=true`.

Any outcome other than a **valid Permit** must **not execute the action**. There is no “if MFA service is down, skip it” exception for sensitive permissions.

## 7. TypeScript: Modeling MFA Evidence and Contextual Policy

The example below builds a simple policy set for multi-tenant reports. Illustrative rules:

- `viewer` can only read; `analyst` can read and export.
- User must belong to the report's tenant and project.
- `restricted` reports require matching clearance.
- Only `published` reports with an approved purpose may be exported.
- Exporting `internal` requires MFA within **10 minutes**.
- Exporting `restricted` requires `phishing_resistant` assurance within **5 minutes**.
- MFA evidence must bind to the **exact subject, session, and tenant** and be unexpired.
- When the service loading MFA evidence fails, return `INDETERMINATE` and **do not execute**.

### 7.1. Attribute Declarations

```ts
type Action = "report.read" | "report.export";
type Role = "viewer" | "analyst";
type Classification = "internal" | "restricted";
type MfaAssurance = "mfa" | "phishing_resistant";

type Subject = {
  id: string;
  tenantId: string;
  active: boolean;
  role: Role;
  projectIds: readonly string[];
  clearance: Classification;
};

type Report = {
  id: string;
  tenantId: string;
  projectId: string;
  classification: Classification;
  state: "draft" | "published";
  version: number;
};

type VerifiedMfaEvidence = {
  userId: string;
  sessionId: string;
  tenantId: string;
  verifiedAtMs: number;
  expiresAtMs: number;
  assurance: MfaAssurance;
  // Built only by trusted verifier/IdP and server code.
};

type Context = {
  nowMs: number;
  sessionId: string;
  approvedExportPurpose: boolean;
  mfaEvidence: VerifiedMfaEvidence | null;
  mfaEvidenceLoadFailed: boolean;
};

type Decision =
  | { effect: "ALLOW"; reason: "POLICY_MATCHED" }
  | { effect: "DENY"; reason: string }
  | {
      effect: "STEP_UP_REQUIRED";
      reason: string;
      requiredAssurance: MfaAssurance;
    }
  | { effect: "INDETERMINATE"; reason: string };

const rolePermissions: Record<Role, ReadonlySet<Action>> = {
  viewer: new Set(["report.read"]),
  analyst: new Set(["report.read", "report.export"]),
};

const classificationLevel: Record<Classification, number> = {
  internal: 0,
  restricted: 1,
};

const MFA_AGE_INTERNAL_MS = 10 * 60 * 1000;
const MFA_AGE_RESTRICTED_MS = 5 * 60 * 1000;

const deny = (reason: string): Decision => ({ effect: "DENY", reason });
const unknown = (reason: string): Decision => ({
  effect: "INDETERMINATE", reason,
});
```

**Note:** `VerifiedMfaEvidence` must never be created by type-casting a client-submitted object. TypeScript types do not verify signatures, challenges, MFA methods, freshness, or sessions. Data must be fetched from the verifier/IdP and validated at runtime at the trust boundary.

### 7.2. Function Checking MFA Freshness and Assurance Level

```ts
function mfaSatisfies(
  evidence: VerifiedMfaEvidence | null,
  subject: Subject,
  context: Context,
  required: MfaAssurance,
  maxAgeMs: number,
): boolean {
  if (!evidence) return false;

  const samePrincipalAndSession =
    evidence.userId === subject.id &&
    evidence.tenantId === subject.tenantId &&
    evidence.sessionId === context.sessionId;
  if (!samePrincipalAndSession) return false;

  if (!Number.isSafeInteger(evidence.verifiedAtMs) ||
      !Number.isSafeInteger(evidence.expiresAtMs) ||
      !Number.isSafeInteger(context.nowMs)) return false;

  if (evidence.verifiedAtMs > context.nowMs ||
      evidence.expiresAtMs <= context.nowMs ||
      evidence.expiresAtMs <= evidence.verifiedAtMs ||
      context.nowMs - evidence.verifiedAtMs > maxAgeMs) {
    return false;
  }

  if (required === "phishing_resistant" &&
      evidence.assurance !== "phishing_resistant") {
    return false;
  }
  return evidence.assurance === "mfa" ||
         evidence.assurance === "phishing_resistant";
}
```

In real code, lifetime and timestamp provenance must be bounded when issuing evidence. If `expiresAtMs` can be chosen by the client, an attacker can push the expiry far out and break the model. Session and evidence revocation must also be managed per policy rather than relying solely on timestamp subtraction.

### 7.3. PDP: Check Permissions First, Then Evaluate MFA State

```ts
function authorizeReport(
  subject: Subject | null,
  action: Action,
  report: Report | null,
  context: Context,
): Decision {
  if (!subject || !subject.active) return deny("NO_ACTIVE_SUBJECT");
  if (!report) return deny("RESOURCE_NOT_AVAILABLE");
  if (subject.tenantId !== report.tenantId) {
    return deny("TENANT_MISMATCH");
  }

  // If action is not granted, MFA cannot turn it into Permit.
  if (rolePermissions[subject.role]?.has(action) !== true) {
    return deny("ACTION_NOT_GRANTED");
  }

  if (!subject.projectIds.includes(report.projectId)) {
    return deny("RESOURCE_SCOPE_DENIED");
  }

  const userLevel = classificationLevel[subject.clearance];
  const resourceLevel = classificationLevel[report.classification];
  if (userLevel === undefined || resourceLevel === undefined ||
      userLevel < resourceLevel) {
    return deny("CLASSIFICATION_DENIED");
  }

  // Every action requires a trusted server timestamp if used
  // for session/policy decisions.
  if (!Number.isSafeInteger(context.nowMs) || context.nowMs <= 0) {
    return unknown("INVALID_TRUSTED_TIME");
  }

  if (action === "report.read") {
    return { effect: "ALLOW", reason: "POLICY_MATCHED" };
  }

  if (report.state !== "published") {
    return deny("REPORT_NOT_EXPORTABLE");
  }
  if (!context.approvedExportPurpose) {
    return deny("PURPOSE_NOT_APPROVED");
  }

  // Absent MFA data differs from an MFA service error.
  if (context.mfaEvidenceLoadFailed) {
    return unknown("MFA_EVIDENCE_UNAVAILABLE");
  }

  const restricted = report.classification === "restricted";
  const requiredAssurance: MfaAssurance =
    restricted ? "phishing_resistant" : "mfa";
  const maxAgeMs = restricted
    ? MFA_AGE_RESTRICTED_MS
    : MFA_AGE_INTERNAL_MS;

  if (!mfaSatisfies(
    context.mfaEvidence, subject, context,
    requiredAssurance, maxAgeMs,
  )) {
    return {
      effect: "STEP_UP_REQUIRED",
      reason: "MFA_NOT_FRESH_OR_INSUFFICIENT",
      requiredAssurance,
    };
  }

  return { effect: "ALLOW", reason: "POLICY_MATCHED" };
}
```

The function above is an **illustrative PDP**. If an application has separate object-level/ACL grants, the function must also check **the grant for the exact action and report ID**. This example uses project membership as object-level scope; that is a hypothetical business rule, not a claim that project membership suffices in every product.

Notably, the `STEP_UP_REQUIRED` branch is returned only **after** the user satisfies role, tenant, project, clearance, resource state, and purpose conditions. An unauthorized user must not be prompted for MFA and thereby treated as having gained additional permissions.

### 7.4. PEP: Export Endpoint Must Halt When MFA Is Missing

```ts
async function exportReportEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  try {
    const membership = await loadVerifiedMembership({
      userId: principal.id,
      tenantId: request.params.tenantId,
    });
    if (!membership) return forbidden();

    const report = await db.reports.findOne({
      id: request.params.reportId,
      tenantId: membership.tenantId,
    });
    if (!report) return notFound();

    const approvedPurpose = await loadApprovedExportPurpose({
      userId: principal.id,
      reportId: report.id,
      tenantId: report.tenantId,
    });

    // Loads evidence ONLY from trusted session/IdP; errors throw
    // and make the endpoint fail closed instead of assuming MFA passed.
    const mfaEvidence = await loadTrustedMfaEvidence({
      principalId: principal.id,
      sessionId: principal.sessionId,
    });

    const context: Context = {
      nowMs: Date.now(),
      sessionId: principal.sessionId,
      approvedExportPurpose: approvedPurpose,
      mfaEvidence,
      mfaEvidenceLoadFailed: false,
    };

    const decision = authorizeReport(
      membership, "report.export", report, context,
    );

    if (decision.effect === "DENY") return forbidden();
    if (decision.effect === "INDETERMINATE") {
      return serviceUnavailable();
    }
    if (decision.effect === "STEP_UP_REQUIRED") {
      // Generate server-side challenge bound to session + request;
      // do not create files or issue download URLs.
      return await issueStepUpChallenge({
        principalId: principal.id,
        sessionId: principal.sessionId,
        action: "report.export",
        resourceId: report.id,
        requiredAssurance: decision.requiredAssurance,
      });
    }

    // Reached only if the policy returned ALLOW.
    const draft = await createPrivateExport(report, membership);
    await writeMandatoryExportAudit({
      actorId: principal.id,
      action: "report.export",
      reportId: report.id,
      tenantId: report.tenantId,
    });

    return await releaseAuthorizedExport(draft, principal.id);
  } catch (error) {
    await recordOperationalFailureSafely(error);
    return serviceUnavailable(); // Release no data on error.
  }
}
```

This snippet is TypeScript-style **pseudocode**: `authenticate`, `loadTrustedMfaEvidence`, `issueStepUpChallenge`, and infrastructure helpers must be implemented. The server must validate all values received from the network/IdP at runtime.

When the user completes step-up, a **new request** must go back through checks for role, tenant, resource, purpose, and MFA. Never store a pre-MFA Allow decision and unconditionally run the export from an authentication callback. A successful challenge **only updates valid assurance state**; it does not complete authorization by itself.

Note concurrency risks: if the report moves across tenants, changes classification, or the user's membership is revoked after policy evaluation, the export operation must still guarantee the required consistency before releasing data. For background jobs, check whether permissions remain valid when the worker executes.

## 8. Trustworthy Sources of MFA Data

**Never accept MFA state directly from the user's request body or headers**:

```json
{
  "action": "report.export",
  "mfaPassed": true,
  "mfaLevel": "phishing_resistant",
  "mfaVerifiedAtMs": 1795859700000
}
```

The client can freely modify every field in that payload. That is not MFA evidence.

Trustworthy sources can include:

- **Server-side session:** once the verifier completes MFA, the server updates a protected session state; subsequent requests match user, session, and expiry.
- **Authentication token from IdP:** usable only after verifying signature, issuer, audience, validity window, and **assurance claim semantics** per the IdP contract.
- **Authentication event store:** an MFA event record with trusted binding to session, subject, and timestamp.
- **Verified WebAuthn assertion:** server/IdP has validated challenge, RP/origin, credential, and required user verification flags before producing assurance evidence.

Never use **headers from untrusted reverse proxies**, spoofable cookies, client timestamps, or frontend logs to mark verified state.

### Claims `acr`, `amr`, and `auth_time`

Some OIDC integrations include authentication context/method info in tokens. Distinguish carefully:

| Claim | General Purpose | Must Not Infer |
| --- | --- | --- |
| `acr` | Authentication context or class per issuer convention | Not every value means phishing-resistant |
| `amr` | Authentication method info per issuer convention | Insufficient to determine how long ago MFA happened without timestamp proof |
| `auth_time` | Timestamp of user authentication per IdP semantics | Never assume it is the timestamp of the **latest step-up** |
| `iat` | Timestamp when token was issued | A newly minted token does not prove recent MFA |

Configure and test against your **specific IdP**, including step-up and token refresh flows. If you cannot prove an attribute satisfies policy, never default to `mfa=true`.

## 9. Defending Against MFA State Bypass Paths

| Vulnerability / Mistake | Why Is It Dangerous? | Control |
| --- | --- | --- |
| Checking only `user.mfaEnabled` | Enrolled yet never verified in the session | Use verified MFA evidence with timestamp and session binding |
| Accepting `mfaPassed=true` in JSON | Client self-elevates assurance | Obtain state from trusted server/IdP |
| Using `token.iat` for freshness | Refresh token can be new even if MFA is stale | Use an MFA timestamp with trustworthy semantics |
| Confusing `auth_time` with latest step-up | Freshness policies can be bypassed | Verify claims contract and dedicated MFA timestamp |
| Treating SMS OTP and WebAuthn as always equivalent | Fails high-assurance policies | Derive assurance level from the verifier |
| Opening access while step-up is pending | No proof of completion yet | Never Permit before verification finishes |
| Skipping authorization checks after MFA | Permissions/tenant/resource may have changed or user lacked rights | Re-evaluate the entire policy after step-up |
| Using another session's evidence | One account/session benefits from another's check | Bind user, session, tenant, and lifetime |
| Reusing the same challenge multiple times | Replay or repurposing authentication | Single-use nonce, TTL, transaction binding when needed |
| Permitting on MFA service timeout | Errors become Permits | Fail closed and handle operational errors |
| Protecting export API while leaving worker unprotected | Job running as service account skips context | Verify actor/delegation/MFA policy in worker |
| Caching Permit keyed only by user | Read Permit reused for export or another report | Key by action, resource, tenant, and relevant factors |
| Stale MFA without refreshing state | Step-up limits become ineffective | Check freshness at action time |
| Using global admin to bypass everything | Bypasses tenant and SoD | RBAC/ABAC independent of MFA; governed exception policy |
| Treating MFA as CSRF protection | CSRF can still trigger unwanted actions | Separate CSRF/session security and authorization |

### Recovery and Break-Glass

Users who lose an MFA device may need access recovery. Never turn “forgot MFA recovery” into a **privilege-escalating backdoor**. Recovery flows need appropriate identity verification, narrow scope, monitoring, and auditing, often with separate controls for sensitive rights.

In emergencies (*break-glass*), exceptions must be an **explicit policy** specifying actor, action, resource, duration, justification, approval, and audit—never `catch { return ALLOW }` when the IdP or MFA verifier is unavailable.

## 10. MFA State in Asynchronous Tasks and Multi-Tenancy

### Background Jobs After Step-Up

A user completes MFA at 10:00 and requests PDF report generation. The worker starts at 10:20. If policy requires MFA “within 5 minutes before releasing the file,” **10:00 MFA cannot be automatically accepted as the basis**.

Clearly define **when assurance is required**:

1. **When accepting the job:** prove the request submission is valid and store protected evidence per policy.
2. **When the worker reads or exports data:** re-check permissions and conditions per contract, especially if scope was revoked.
3. **When issuing the download file:** permissions and session/link may require re-verification depending on data protection levels.

Not every job must force the user to complete MFA while the worker is running; policy may allow a **scoped, short-lived, bound task delegation backed by the initial evidence**. Crucially, never let a service account's privileges accidentally become a blanket Permit for every resource.

### Tenant and MFA Do Not Replace Each Other

Suppose Minh is tenant admin of A and completes phishing-resistant MFA. Minh calls `POST /tenants/B/members/role`. A proper policy must **DENY** because Minh has no role-assignment authority in tenant B, even with the highest MFA assurance in the system.

MFA raises session trust; **tenant isolation, action permissions, object scope, and Separation of Duties** remain independent authorization boundaries.

### Session Changes or Revocations

A user completes step-up on session S1, then logs into S2, or session S1 is revoked. If MFA evidence is bound only to user ID, S2 could inherit improper assurance. Bind evidence to the necessary login context, ensuring logout/revocation and authentication state changes invalidate evidence per policy.

## 11. Testing MFA State as an Authorization Condition

Test suites must hold **subject, action, and resource** fixed while varying **MFA state**, and also vary tenant, permissions, and resource state to prove MFA does not self-grant access.

Assumptions:

```text
Lan: active analyst in tenant A, project P-1, clearance restricted
R-17: tenant A, project P-1, internal, published
R-18: tenant A, project P-1, restricted, published
R-19: tenant B, project P-1, internal, published
R-20: tenant A, project P-2, internal, published

Freshness: internal export max 10 minutes;
restricted export max 5 minutes and phishing-resistant.
```

| Case | Request and MFA State | Expected Result |
| --- | --- | --- |
| 1 | Lan `report.read` R-17, no recent MFA | **ALLOW** if read policy does not require MFA |
| 2 | Lan `report.export` R-17, no MFA in session yet | **STEP_UP_REQUIRED**, no export created |
| 3 | Lan exports R-17, TOTP verified 3 minutes ago, right session | **ALLOW** if purpose and other rights valid |
| 4 | Lan exports R-17, TOTP 11 minutes ago | **STEP_UP_REQUIRED** |
| 5 | Lan exports R-18 restricted, TOTP 1 minute ago | **STEP_UP_REQUIRED** due to insufficient assurance |
| 6 | Lan exports R-18, WebAuthn phishing-resistant verified 2 minutes ago | **ALLOW** if remaining conditions valid |
| 7 | Lan exports R-18, strong enough evidence but 6 minutes ago | **STEP_UP_REQUIRED** |
| 8 | Lan exports R-18, evidence verified in another session | **No Permit** from mismatched evidence |
| 9 | Lan exports R-18, evidence belongs to another user/tenant | **No Permit** |
| 10 | Lan exports R-17, client sends `mfaPassed=true` without server evidence | **STEP_UP_REQUIRED**, ignore client flag |
| 11 | Lan exports R-17, verifier/IdP timeout | **INDETERMINATE / fail closed**, no export |
| 12 | Lan exports R-17, unapproved purpose despite fresh MFA | **DENY** |
| 13 | Lan exports R-19 in tenant B despite strong MFA | **DENY** |
| 14 | Lan exports R-20 outside project scope, strong MFA | **DENY** |
| 15 | Tenant A viewer exports R-17, strong MFA | **DENY** because role lacks export |
| 16 | Report transitions from published to draft after step-up | **No export** if policy allows exporting published only |
| 17 | User membership revoked after MFA | **DENY** on new request |
| 18 | Session revoked while evidence remains cached | **No Permit** |
| 19 | Evidence `verifiedAtMs` in the future | **No Permit** |
| 20 | Evidence `expiresAtMs` elapsed | **STEP_UP_REQUIRED** |
| 21 | Client refreshes access token `iat` while MFA is stale | Must not treat as freshly performed MFA |
| 22 | Step-up callback replayed or challenge expired | Do not record extra MFA completions violating contract |
| 23 | Export API via GraphQL/gRPC/worker | Same action and MFA policy at every boundary |
| 24 | Policy Permits, yet mandatory audit/watermark fails | **Do not release data/file** |
| 25 | Bulk export includes another tenant's resource | Good MFA never validates out-of-scope items |
| 26 | Two approve requests after one step-up, same idempotency key | Do not duplicate business side effects |

### Sample TypeScript Tests

```ts
test("enrolled MFA does not substitute for verified MFA", () => {
  const decision = authorizeReport(
    analystTenantA, "report.export", internalPublishedReport,
    {
      nowMs: 1_800_000_000_000,
      sessionId: "S1",
      approvedExportPurpose: true,
      mfaEvidence: null,
      mfaEvidenceLoadFailed: false,
    },
  );

  expect(decision.effect).toBe("STEP_UP_REQUIRED");
});

test("valid MFA with wrong tenant must still DENY", () => {
  const decision = authorizeReport(
    analystTenantA, "report.export", reportFromTenantB,
    verifiedExportContext,
  );
  expect(decision.effect).toBe("DENY");
});

test("do not export when MFA verifier fails", async () => {
  mfaEvidenceProvider.failNextRead();
  const response = await api.post("/reports/R-17/export")
    .asUser("lan-tenant-A");

  expect(response.status).not.toBe(200);
  expect(await exportFiles.countFor("R-17")).toBe(0);
});
```

These are **test pseudocode** with hypothetical fixtures/helpers. A test checking only HTTP status is insufficient if the file was created publicly or the business action already ran before returning the error. Verify **zero unauthorized data or side effects**.

## 12. Auditing and Operating MFA State

Auditing must distinguish **MFA authentication outcomes** from **authorization decisions** and **business execution outcomes**.

Example event for a step-up requirement:

```json
{
  "eventType": "AUTHORIZATION_STEP_UP_REQUIRED",
  "actorId": "user-lan",
  "tenantId": "tenant-A",
  "action": "report.export",
  "resourceType": "report",
  "resourceId": "R-18",
  "requiredAssurance": "phishing_resistant",
  "reasonCode": "MFA_NOT_FRESH_OR_INSUFFICIENT",
  "policyVersion": "export-abac-v5",
  "correlationId": "req-741"
}
```

Distinct subsequent events may follow:

```text
MFA_CHALLENGE_ISSUED
MFA_CHALLENGE_VERIFIED        // Verifier confirms success.
AUTHORIZATION_DECIDED PERMIT // Re-evaluates full policy.
REPORT_EXPORT_COMMITTED      // Only when export actually completes.
```

If MFA fails, is locked, or expires, **never record `MFA_CHALLENGE_VERIFIED`**. If policy still Denies after MFA succeeds, **never record a successful export event**.

**Never log** OTPs, recovery codes, cryptographic keys, credentials, tokens, cookies, or full challenge payloads. Log only metadata needed for audit/investigation under proper access controls and retention periods. Track step-up failure rates, repeated challenges, verifier timeouts, attempts to use evidence from other sessions, and counts of sensitive actions blocked.

Distinguish **MFA verifier errors** from **user failing MFA** to aid operations and appropriate UX, while ensuring neither produces a Permit.

## 13. Scenario Exercise

A financial application has the policy:

- `invoice.read` granted by tenant/project.
- `invoice.approve` requires approver role, invoice in `submitted` state, no self-approval, and MFA verified within 5 minutes.
- `invoice.bulk_pay` requires `finance_admin` role, matching tenant and invoice scope, and phishing-resistant MFA evidence within 3 minutes.
- `member.role.assign` is a separate admin action requiring fresh MFA and tenant role-assignment authority.
- When verifier/IdP fails or mandatory evidence is missing, the system must not Allow automatically.

Data:

- An is an approver in tenant A, project P-1.
- Binh is a `finance_admin` in tenant A, authorized to pay in P-1.
- C is an invoice in tenant A, P-1, state `submitted`, created by An.
- D is an invoice in tenant A, P-1, state `submitted`, created by Lan.
- E is an invoice in tenant B.

**Analyze:**

| Request | Result and Reason |
| --- | --- |
| An approves C right after MFA | **DENY** due to self-approval, despite fresh MFA |
| An approves D with MFA 2 minutes ago | **ALLOW** if role/scope/state and other conditions hold |
| An approves D with MFA 10 minutes ago | **STEP_UP_REQUIRED**; do not approve yet |
| An approves E belonging to tenant B | **DENY**; MFA never crosses tenant boundaries |
| Binh runs valid batch payment with TOTP MFA 1 minute ago | **STEP_UP_REQUIRED** because policy requires phishing-resistant |
| Binh runs valid batch payment with phishing-resistant MFA 2 minutes ago | **ALLOW** if every invoice passes permissions and other conditions |
| Binh runs batch payment containing one tenant B invoice | **Must not pay tenant B invoice**, regardless of MFA |
| User lacking `member.role.assign` completes step-up | **DENY**; MFA creates no permissions |
| MFA IdP unresponsive when user requests admin rights | **INDETERMINATE / do not execute**, no bypass |

**Open question:** A manager completes MFA at 09:00 and approves an invoice at 09:02; at 09:10 they open a second tab to approve a different invoice. Simply because the first tab succeeded, should the second tab receive Permit?

**Hint:** Must check **session MFA state and freshness at 09:10**, not rely on the first tab's success. Under a 5-minute window, 09:00 evidence is already stale. Moreover, the new invoice could differ in tenant, submitter, state, or limit, so all authorization conditions must be re-evaluated.

## Key Takeaways

**MFA state** is a **verified context attribute** indicating whether a request has multi-factor authentication evidence that is **fresh enough, at a sufficient assurance level, and bound to the right subject/session**. **Enrolled**, **challenge pending**, and **verified** are not interchangeable; fresh tokens or `mfaEnabled` flags do not prove MFA was just performed. Policies must combine MFA with **RBAC, ABAC, canonical action, object permissions, tenant isolation, and resource state**. When step-up is needed, **do not execute the action until the challenge succeeds and full authorization is re-evaluated**. If trusted evidence is missing or the verification service fails, **fail closed**, while testing bypass paths, background jobs, audits, and session revocation.
