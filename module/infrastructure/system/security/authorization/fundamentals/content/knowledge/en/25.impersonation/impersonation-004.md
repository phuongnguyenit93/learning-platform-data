# User Consent: User Authorization for Impersonation

Suppose customer Lan in tenant A encounters an error displaying order O-17. Hanh, a support agent, wants to open the UI **under Lan's context** to find the root cause. If the system lets Hanh click `Impersonate` simply because Hanh has the `support_agent` role, Lan's data could be accessed without her knowledge, without her agreement, and without any way to stop the support session. Conversely, if an API accepts `{ "consent": true, "targetUserId": "user-lan" }` from Hanh's browser and treats it as proof that Lan agreed, that mechanism can be completely forged.

In this lesson, **user consent** is an intentional, informed, and recorded confirmation from the **actual user to be impersonated** (or an entity authorized by law/policy to decide on their behalf in specific situations) for a **clearly scoped support activity**. It is **a prerequisite when impersonation policy requires consent**, but not a license for support staff to bypass security rules.

> **Core Principle:** *User consent* does not mean *the support agent is granted all of the user's permissions*. An impersonation session is executed only when **verified actor and target identities, valid support authorization, proper consent, scoped resources/actions, tenant controls, and a safe context** are all present together.

This lesson belongs to the **Impersonation** chapter in the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. Learners apply the **subject–action–resource–context** model, distinguish authentication from authorization decisions, combine **RBAC, ABAC, object-level, and tenant isolation**, enforce **server-side**, manage sessions/policies, audit, and test privilege bypass paths.

## 1. What Risks Does User Consent Address?

Operational impersonation is typically the capability for **authorized staff to experience the application under a target user's context** to diagnose, support, or resolve incidents. It **must not** be logging in with the user's password, copying their cookies, or turning support staff into the account owner.

Risks when consent is unmanaged:

- Support agents view personal or sensitive data without the user knowing.
- A compromised support account is used to open numerous customer accounts.
- Consent given for **viewing a page** is reused to **edit orders, export files, change email, or grant permissions**.
- Consent granted to Hanh is used by another agent simply because they share the `support` group.
- The user revokes consent, yet sessions, tokens, or caches continue allowing access.
- UI claims "view-only" while the API silently allows write actions.
- Logs record only `user=Lan`, erasing the identity of the agent who acted.

Consent provides a **signal of intent and an accepted boundary**, while authorization ensures that boundary is technically respected.

### Running Scenario

```text
Tenant A
  Lan: user-lan, owner of order O-17 in project P-10
  Hanh: support agent assigned to handle case CS-501
  Case CS-501: assist Lan with display bug on O-17

Request:
  actor                 = agent-hanh
  target user           = user-lan
  tenant                = A
  case                  = CS-501
  action                = order.read
  resource              = O-17
  duration              = 30 minutes
  purpose               = diagnose display bug

Not implicitly requested:
  order.update, order.export, payment.approve,
  role.grant, account.change_password, viewing O-18,
  accessing tenant B, or indefinite duration.
```

Names, durations, and policies are **training examples**, not mandatory defaults for every system.

## 2. Distinguishing Four Commonly Confused Events

| Event | Nature | What Can It Replace? |
| --- | --- | --- |
| **Authentication** | Proves who Lan/Hanh is via valid session or authentication evidence | Does not automatically prove consent or support permission |
| **User consent** | Lan accepts a specific support activity, within described scope and duration | Does not automatically grant support role or resource permissions |
| **Operator authorization** | Hanh has `support.impersonate`, is assigned the case, and meets ABAC conditions | Does not automatically prove Lan consented |
| **Resource/action authorization** | Request to read O-17 is valid for tenant, object, field, and action | Does not implicitly allow opening other resources |

A secure workflow requires all mandatory conditions to hold simultaneously:

```text
PERMIT support impersonation when:
  authenticatedActor == verified supportAgent
  AND supportAgent is assigned to an open case
  AND targetUser is verified and belongs to the exact tenant
  AND userConsent is a confirmation record from the real targetUser
  AND consent matches agent, case, tenant, resource, action
  AND consent is unexpired and not revoked
  AND supportSession is active, bound to current consent
  AND actor satisfies MFA / contextual conditions per policy
  AND target user has source permissions for resource/action
  AND support access does not exceed permitted functional limits
  AND no DENY or unfulfilled obligations apply.
```

**Consent does not automatically establish a legal basis for data processing.** Notification obligations, privacy rights, evidence retention, and applicable regulations must be determined by responsible teams per each product's laws/contracts. This lesson focuses on technical authorization design.

## 3. Identities That Must Be Kept Separate

In an impersonation session, at minimum distinguish:

| Attribute | Example | Meaning |
| --- | --- | --- |
| `actorPrincipalId` | `agent-hanh` | Who is actually sending requests |
| `targetUserId` | `user-lan` | User whose context is being supported |
| `consentedByUserId` | `user-lan` | Who performed the consent confirmation action |
| `caseId` | `CS-501` | Support incident/need serving as justification |
| `supportSessionId` | `ss-901` | Specific impersonation session |
| `consentId` | `uc-501` | Verified evidence of consent |
| `tenantId` | `A` | Actual data boundary |
| `action` | `order.read` | Actual action determined by the endpoint |
| `resourceId` | `O-17` | Specific resource permitted to be viewed |

If the app sets `request.user = user-lan` and uses that value for all audits, the system may falsely record that **Lan read O-17 herself**. The actor remains **Hanh**; the target remains **Lan**. You can pass `effectiveUserContext` to the rendering layer or data filter, but never erase the actor's provenance.

### Do Not Confuse Impersonation with Delegation and Account Switching

- **Delegation:** Principal A delegates an action to B via a grant; the grant has its own scope and policy. B does not necessarily use a UI or session "like A".
- **Impersonation:** B executes within A's context via a monitored support/representation mechanism; B's identity must remain present.
- **Account switching:** A user switches between accounts they own and have authenticated into; not proof that one person authorized another to impersonate them.
- **Shared account:** Multiple users share a password; provides no separate identity/audit and must not be considered a safe substitute for impersonation.

Consent must be bound to the **exact activity type**. Agreeing to support over a phone call or screen share does not automatically mean consenting to staff signing into their context and reading data.

## 4. What Must "Meaningful" Consent Convey?

The consent screen should clearly state:

1. **Who will access?** Display name or identifier of the permitted agent/team; if consent is only for Hanh, the backend must lock specifically to `agent-hanh`.
2. **Why?** Reason tied to case CS-501 and diagnostic purpose.
3. **What can be done?** For example, "view order O-17 only", cannot edit orders or download files.
4. **Which data?** Resources/field categories that may be viewed, with appropriate masking levels.
5. **How long?** Clear expiration timestamp; may be shorter per policy.
6. **Who knows and can inspect?** In-session banner, access history, notifications, and audit.
7. **How to decline, revoke, or end?** The user must have a corresponding action path matching the described process.
8. **What happens on decline?** Support can switch to another diagnostic method; never act as if declining still grants access.

Example of clear copy for the user:

> "Support agent Hanh is requesting to **view order O-17 only** for up to **30 minutes** to handle request **CS-501**. Hanh will not be able to modify orders, approve payments, or access other orders with this permission. You may decline or revoke consent at any time in the support section."

Avoid vague language like "You agree to let us access your account to improve our service" and treating it as consent for all actions. Never pre-check consent boxes, hide terms inside a "Continue" button, or coerce consent to unlock an unrelated feature.

### What If the Agent or Purpose Changes?

Initial consent for `agent-hanh` does not automatically transfer to `agent-minh` if the case is reassigned. Require **re-consent** or an explicitly described, recorded, and enforced team-scope policy. Expanding scope from `order.read` to `order.export`, switching resources to O-18, or extending duration must be evaluated as a **new request**, never silently editing old consent.

## 5. Lifecycle of Consent and Support Sessions

Do not use a permanent boolean `userConsented=true`. A workflow can look like:

```mermaid
stateDiagram-v2
    [*] --> requested: support opens case and sends request
    requested --> declined: user declines
    requested --> approved: user confirms in real session
    requested --> expired: request expires
    approved --> active_session: authorized agent activates
    approved --> revoked: user withdraws consent
    approved --> expired: validity expires
    active_session --> ended: agent/user ends session
    active_session --> revoked: user withdraws consent
    active_session --> expired: consent/session expires
    declined --> [*]
    revoked --> [*]
    expired --> [*]
    ended --> [*]
```

In a real implementation, `approved` can be the status of the **consent record**, while `active_session` is the status of a **separate session**. Confirmed consent does not mean the agent has already started a session.

| State | Meaning | Allowed to Impersonate? |
| --- | --- | --- |
| `requested` | Request sent, not yet confirmed by user | **No** |
| `declined` | User declined | **No** |
| `approved` | User confirmed, conditions still met | Not automatically; must check agent/session/policy |
| `active_session` | Session activated and still valid | Only permitted actions/resources |
| `revoked` | User withdrew consent or system revoked | **No** |
| `expired` | Consent/session expired | **No** |
| `ended` | Session ended | **No** |

An `End session` command must terminate the current session. A `Revoke consent` command invalidates sessions relying on that consent per the revocation contract, even if the agent has not closed their UI.

### Multi-Layered Time Limits

```text
requestExpiresAt     = deadline for user to respond to request
consentExpiresAt     = agreed validity limit
supportSessionExpiry = limit per access session
caseClosedAt         = point when case is no longer open
operatorSessionMfa   = freshness of agent's MFA evidence
```

**Final effective duration is the intersection of all limits**, not the furthest timestamp. For example, if consent is 30 minutes but a support session lasts at most 15 minutes, a valid session must be re-activated to continue within the consent window; once consent expires, a new request is required.

## 6. Generating Trustworthy Consent Evidence

### Do Not Trust Confirmation Coming from the Support Agent

The following code is dangerous:

```ts
// WRONG: Hanh can self-declare that Lan consented.
await db.supportSessions.create({
  agentId: authenticatedAgent.id,
  targetUserId: req.body.targetUserId,
  consented: req.body.userConsented === true,
});
```

A "Supporting Lan" banner rendered on the frontend also does not prove Lan consented.

### User Must Confirm from Their Own Authenticated Context

Suggested flow:

1. Hanh is logged in, has a support role, is assigned case CS-501, and may request only permitted actions.
2. Server creates a **consent request** with a random ID/nonce, bound to case, agent, target, tenant, action/resource, purpose, and expiry.
3. Lan receives an **in-app** notification and logs into the official interface to inspect the full request.
4. Server authenticates **Lan's** session, verifies `principal.id == request.targetUserId`, tenant, and user status.
5. UI gives Lan explicit choices to **Accept** or **Decline**, showing scope and duration.
6. Server handles POST with proper CSRF/origin protection, checking nonce/request version, status, expiry, and real confirmation action.
7. Store consent, confirming actor, timestamp, and scope **in a trusted store**, with consistent audit/outbox.
8. Hanh can activate the session only after the authorization endpoint rechecks all conditions.

Emails or notification links should only take Lan to a **secure confirmation page**—clicking an email must never automatically grant consent. Avoid email links containing tokens that could be forwarded so someone else can consent on their behalf.

### Defending Against CSRF, XSS, Clickjacking, and Consent Phishing

- If cookie-authenticated, the confirmation endpoint must enforce proper **CSRF** defenses (tokens, SameSite, Origin/Referer per design); never accept a GET as approval.
- Use a **deliberate POST** after reviewing the proposal details; never auto-accept upon opening a page or email.
- Protect the consent UI against **XSS** and clickjacking; malicious pages or embeds must not trick users into clicking an invisible grant button.
- For sensitive data, require **reauthentication or step-up MFA of the target user**, per policy.
- Enforce rate limiting and anti-spam when agents send multiple requests or switch sessions.
- Never log OTPs, cookies, or consent setup tokens.

**MFA is not consent:** Lan passing MFA proves control over her session, yet she must still deliberately consent to the **exact proposal**. Conversely, clicking "Accept" from a hijacked session is also insufficient security evidence.

## 7. Designing a Clearly Scoped Consent Record

Illustrative record:

```json
{
  "consentId": "uc-501",
  "tenantId": "tenant-A",
  "caseId": "CS-501",
  "targetUserId": "user-lan",
  "consentedByUserId": "user-lan",
  "grantedAgentId": "agent-hanh",
  "purposeCode": "UI_DIAGNOSTIC",
  "allowedActions": ["order.read"],
  "allowedResourceIds": ["O-17"],
  "status": "approved",
  "validFrom": "2026-11-28T10:00:00Z",
  "expiresAt": "2026-11-28T10:30:00Z",
  "verifiedConsentAt": "2026-11-28T10:00:00Z",
  "proofKind": "authenticated_in_product_confirmation",
  "version": 4,
  "revokedAt": null
}
```

This is **sample data**; store UTC timestamps, time limits, and purpose per real contracts. Never include fields like `allowAllActions`, `ignoreTenant`, or `becomeAdmin`.

Treat the following fields as **server-owned**: `consentedByUserId`, `grantedAgentId` verified from the case, source `tenantId`, status, timestamps, version, proof evidence, and action limits after user confirmation. A request may carry a `consentRequestId` selector, but must not alter scope contents via a new body during approval.

### Scope Should Be Narrow Enough to Test

| Scope | Example | Risk if Missing |
| --- | --- | --- |
| Permitted actor | `agent-hanh` | Another agent reuses the consent |
| Target | `user-lan` | Target switched to another user |
| Tenant | `tenant-A` | Tenant B data exposed |
| Case/purpose | `CS-501 / UI_DIAGNOSTIC` | Consent reused for another purpose |
| Resource set | `O-17` | Opens O-18 or all orders |
| Action set | `order.read` | Bypasses to update/export/approve |
| Expiry/version | 30 minutes, version 4 | Uses stale or unbounded grant |
| Session | `ss-901` bound to `uc-501` | Token copied to another session |
| Revocation state | `revokedAt`, status/epoch | Continues after user revokes |

A consent for "all tenant orders" is appropriate only if that scope is explicitly described, permitted by policy, and accompanied by extra controls. For specific diagnostic support, prefer per-object scoping.

## 8. Three Mandatory Authorization Checkpoints

A simple model:

```mermaid
flowchart TD
    A["Support agent requests to read O-17"] --> B{"Valid support actor?"}
    B -- "No" --> X["DENY / return no data"]
    B -- "Yes" --> C{"Case + target + consent match scope?"}
    C -- "No" --> X
    C -- "Yes" --> D{"Session active, MFA, expiry, and revoke?"}
    D -- "No" --> X
    D -- "Yes" --> E{"Target can read O-17 and policy allows impersonating action?"}
    E -- "No" --> X
    E -- "Yes" --> F["Select allowed fields + mandatory audit"]
    F --> G{"Obligations fulfilled?"}
    G -- "No" --> X
    G -- "Yes" --> H["Return read-only response"]
```

Layer one protects the **actor**: support role, tenant scope, case assignment, status, and assurance. Layer two protects **consent and session**: exact target/agent/case, action, resource, and expiry. Layer three protects **data**: whether the target has permission on O-17 and whether support policy allows the actor to read that object/field.

Do not allow `order.update` just because Lan can update orders herself, if impersonation policy specifies **support read-only**.

### Consent and Resource Permissions Are an Intersection

```text
Effective impersonation authority
  = Operator allowed actions
    ∩ User-consented actions
    ∩ Target user's current permissions
    ∩ Case/tenant/resource constraints
    ∩ Context/ABAC obligations
```

If any set is empty, the result is Deny. Consent can **restrict** the use of support permissions; it does not **elevate** the permissions of the target user or the support operator.

## 9. PostgreSQL: Modeling Consent and Support Sessions

Assume the database has tenant-protected tables `support_cases`, `app_users`, and `orders`. Below is an illustrative schema for consent and sessions.

```sql
CREATE TABLE support_consents (
  id UUID PRIMARY KEY,
  tenant_id UUID NOT NULL,
  case_id UUID NOT NULL,
  target_user_id UUID NOT NULL,
  consented_by_user_id UUID NOT NULL,
  agent_id UUID NOT NULL,
  status TEXT NOT NULL CHECK (status IN (
    'approved', 'revoked'
  )),
  purpose_code TEXT NOT NULL,
  valid_from TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  verified_consent_at TIMESTAMPTZ NOT NULL,
  proof_kind TEXT NOT NULL,
  version BIGINT NOT NULL DEFAULT 1,
  revoked_at TIMESTAMPTZ,
  CHECK (consented_by_user_id = target_user_id),
  CHECK (expires_at > valid_from)
);

CREATE TABLE support_consent_actions (
  consent_id UUID NOT NULL REFERENCES support_consents(id),
  action TEXT NOT NULL,
  PRIMARY KEY (consent_id, action)
);

CREATE TABLE support_consent_resources (
  consent_id UUID NOT NULL REFERENCES support_consents(id),
  resource_type TEXT NOT NULL,
  resource_id UUID NOT NULL,
  PRIMARY KEY (consent_id, resource_type, resource_id)
);

CREATE TABLE support_sessions (
  id UUID PRIMARY KEY,
  consent_id UUID NOT NULL REFERENCES support_consents(id),
  tenant_id UUID NOT NULL,
  case_id UUID NOT NULL,
  agent_id UUID NOT NULL,
  target_user_id UUID NOT NULL,
  consent_version BIGINT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('active', 'ended')),
  valid_from TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  CHECK (expires_at > valid_from)
);
```

This DDL is **incomplete for production**: it needs tenant- and case-scoped foreign/composite keys, constraints against cross-granting resources, indexes, appropriate RLS policies, expiry/retention, and a separate **consent requests** store to track requested/declined states. Use `status=approved` plus timestamps to determine expiration; a cron job changing status to `expired` is not strictly necessary.

**Warning:** the constraint `consented_by_user_id = target_user_id` only checks **that two columns are equal**; it does not prove the request writing that column came from the target themselves. Proof must be guarded at the **PEP**, which authenticates the target from a trusted session and verifies the consent act.

### Querying Exact Agent/Target/Case/Resource/Action

```sql
-- :actorId taken from authenticated principal.
-- :trustedTenantId verified against case and support permissions.
SELECT sc.id AS consent_id, sc.version AS consent_version
FROM support_consents AS sc
JOIN support_sessions AS ss
  ON ss.consent_id = sc.id
 AND ss.tenant_id = sc.tenant_id
 AND ss.case_id = sc.case_id
 AND ss.agent_id = sc.agent_id
 AND ss.target_user_id = sc.target_user_id
JOIN support_consent_actions AS a
  ON a.consent_id = sc.id
JOIN support_consent_resources AS r
  ON r.consent_id = sc.id
WHERE sc.id = :consentId
  AND ss.id = :supportSessionId
  AND sc.tenant_id = :trustedTenantId
  AND sc.case_id = :verifiedCaseId
  AND sc.agent_id = :actorId
  AND sc.target_user_id = :verifiedTargetId
  AND sc.consented_by_user_id = sc.target_user_id
  AND sc.status = 'approved'
  AND sc.revoked_at IS NULL
  AND sc.valid_from <= CURRENT_TIMESTAMP
  AND sc.expires_at > CURRENT_TIMESTAMP
  AND ss.status = 'active'
  AND ss.consent_version = sc.version
  AND ss.valid_from <= CURRENT_TIMESTAMP
  AND ss.expires_at > CURRENT_TIMESTAMP
  AND a.action = :serverAction
  AND r.resource_type = 'order'
  AND r.resource_id = :orderId;
```

This query checks **grant and session bindings**. It **does not yet prove** Hanh is still assigned to the case, passed MFA, Lan still has access to O-17, the resource belongs to the right project, or which fields may be exported. Those checks belong to PDP/PEP and object-scoped queries. Never use this query alone to grant access.

### Revoke Must Bump Version and Invalidate Sessions

```sql
-- Execute only after authenticating the user who consented
-- or an actor with explicit administrative revoke permission.
UPDATE support_consents
SET status = 'revoked',
    revoked_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE id = :consentId
  AND tenant_id = :verifiedTargetTenant
  AND target_user_id = :authenticatedUserId
  AND consented_by_user_id = :authenticatedUserId
  AND status = 'approved'
  AND version = :expectedVersion;
```

Check affected rows, write audit/outbox, and handle all linked sessions. Because sessions carry the old `consent_version`, `ss.consent_version = sc.version` fails immediately after revoke, even before cleaning up session rows. This is a useful defense layer; still maintain consistency with caches and multi-service enforcement mechanisms.

## 10. TypeScript PDP: User Consent Is a Condition, Not Absolute Authority

The example policy **only allows support to read a single order**; no support write, export, or payment approval is allowed. Hanh must be assigned to the case and have recent MFA; Lan must be active and authorized to read that order.

### 10.1. Data from Trusted Sources

```ts
type SupportAction = "order.read";
type SupportAccount = {
  id: string;
  active: boolean;
  isSupportAgent: boolean;
  allowedTenantIds: readonly string[];
  assignedCaseIds: readonly string[];
  mfaVerifiedAtMs: number | null;
};
type TargetAccount = {
  id: string;
  tenantId: string;
  active: boolean;
  readableProjectIds: readonly string[];
};
type SupportCase = {
  id: string;
  tenantId: string;
  targetUserId: string;
  assignedAgentId: string;
  status: "open" | "closed";
  purposeCode: "UI_DIAGNOSTIC";
  allowedOrderIds: readonly string[];
};
type Order = {
  id: string;
  tenantId: string;
  projectId: string;
  ownerUserId: string;
  state: "active" | "deleted";
};
type UserConsent = {
  id: string;
  tenantId: string;
  caseId: string;
  targetUserId: string;
  consentedByUserId: string;
  grantedAgentId: string;
  purposeCode: "UI_DIAGNOSTIC";
  allowedActions: readonly string[];
  allowedOrderIds: readonly string[];
  status: "approved" | "revoked";
  proofKind: "authenticated_in_product_confirmation";
  verifiedConsentAtMs: number;
  validFromMs: number;
  expiresAtMs: number;
  revokedAtMs: number | null;
  version: number;
};
type SupportSession = {
  id: string;
  consentId: string;
  consentVersion: number;
  tenantId: string;
  caseId: string;
  agentId: string;
  targetUserId: string;
  status: "active" | "ended";
  validFromMs: number;
  expiresAtMs: number;
};
type Decision =
  | { effect: "PERMIT"; reason: "USER_CONSENT_VALID" }
  | { effect: "DENY"; reason: string };

const MAX_CONSENT_MS = 30 * 60 * 1000;
const MAX_SUPPORT_SESSION_MS = 15 * 60 * 1000;
const MAX_AGENT_MFA_AGE_MS = 10 * 60 * 1000;
const deny = (reason: string): Decision => ({ effect: "DENY", reason });
```

These types **do not self-verify data**. `SupportAccount` must be constructed by IAM/assignment services from authenticated data; `UserConsent` must be read only from a protected consent store, never constructed from `req.body`. `readableProjectIds` illustrates Lan's server-side permissions; production may require per-order ACLs or a dedicated PDP.

### 10.2. Pure Policy Function

```ts
function authorizeSupportRead(input: {
  actor: SupportAccount | null;
  target: TargetAccount | null;
  supportCase: SupportCase | null;
  consent: UserConsent | null;
  session: SupportSession | null;
  order: Order | null;
  actionId: string;
  nowMs: number;
}): Decision {
  const {
    actor, target, supportCase, consent, session,
    order, actionId, nowMs,
  } = input;

  if (!actor || !target || !supportCase || !consent ||
      !session || !order) {
    return deny("TRUSTED_CONTEXT_UNAVAILABLE");
  }
  // Action is server-fixed; "order.update" is unsupported.
  if (actionId !== "order.read") {
    return deny("IMPERSONATION_ACTION_NOT_ALLOWED");
  }
  const action: SupportAction = actionId;

  if (!actor.active || !actor.isSupportAgent ||
      !target.active ||
      !actor.allowedTenantIds.includes(supportCase.tenantId) ||
      !actor.assignedCaseIds.includes(supportCase.id)) {
    return deny("OPERATOR_OR_TARGET_NOT_ELIGIBLE");
  }
  if (supportCase.status !== "open" ||
      supportCase.assignedAgentId !== actor.id ||
      supportCase.targetUserId !== target.id ||
      supportCase.tenantId !== target.tenantId) {
    return deny("CASE_ACTOR_TARGET_MISMATCH");
  }

  if (order.tenantId !== target.tenantId ||
      !target.readableProjectIds.includes(order.projectId) ||
      order.ownerUserId !== target.id ||
      order.state !== "active" ||
      !supportCase.allowedOrderIds.includes(order.id)) {
    return deny("TARGET_OBJECT_ACCESS_DENIED");
  }

  // Exact verified target, agent, case, resource, and scope.
  if (consent.status !== "approved" ||
      consent.revokedAtMs !== null ||
      consent.tenantId !== supportCase.tenantId ||
      consent.caseId !== supportCase.id ||
      consent.targetUserId !== target.id ||
      consent.consentedByUserId !== target.id ||
      consent.grantedAgentId !== actor.id ||
      consent.purposeCode !== supportCase.purposeCode ||
      consent.proofKind !== "authenticated_in_product_confirmation" ||
      !consent.allowedActions.includes(action) ||
      !consent.allowedOrderIds.includes(order.id)) {
    return deny("USER_CONSENT_SCOPE_INVALID");
  }

  // Session must bind exact consent version and identities.
  if (session.status !== "active" ||
      session.consentId !== consent.id ||
      session.consentVersion !== consent.version ||
      session.tenantId !== target.tenantId ||
      session.caseId !== supportCase.id ||
      session.agentId !== actor.id ||
      session.targetUserId !== target.id) {
    return deny("SUPPORT_SESSION_BINDING_INVALID");
  }

  const ints = [
    nowMs, consent.verifiedConsentAtMs,
    consent.validFromMs, consent.expiresAtMs,
    session.validFromMs, session.expiresAtMs,
    consent.version,
  ];
  if (ints.some((n) => !Number.isSafeInteger(n)) ||
      nowMs <= 0 || consent.version < 1 ||
      consent.verifiedConsentAtMs <= 0 ||
      consent.verifiedConsentAtMs > consent.validFromMs ||
      consent.validFromMs <= 0 ||
      consent.expiresAtMs <= consent.validFromMs ||
      consent.expiresAtMs - consent.validFromMs > MAX_CONSENT_MS ||
      session.validFromMs < consent.validFromMs ||
      session.expiresAtMs > consent.expiresAtMs ||
      session.expiresAtMs <= session.validFromMs ||
      session.expiresAtMs - session.validFromMs >
        MAX_SUPPORT_SESSION_MS ||
      nowMs < consent.validFromMs ||
      nowMs >= consent.expiresAtMs ||
      nowMs < session.validFromMs ||
      nowMs >= session.expiresAtMs) {
    return deny("CONSENT_OR_SESSION_TIME_INVALID");
  }

  const agentMfaAt = actor.mfaVerifiedAtMs;
  if (agentMfaAt === null ||
      !Number.isSafeInteger(agentMfaAt) ||
      agentMfaAt <= 0 || agentMfaAt > nowMs ||
      nowMs - agentMfaAt > MAX_AGENT_MFA_AGE_MS) {
    return deny("SUPPORT_AGENT_RECENT_MFA_REQUIRED");
  }

  return { effect: "PERMIT", reason: "USER_CONSENT_VALID" };
}
```

**What is checked?**

1. **Hanh is the real actor** with support permissions on the tenant/case; Lan is the real target.
2. Case CS-501 must be open and assigned specifically to Hanh.
3. Lan must have source permission to read O-17; different tenant, different project, or another user's order is blocked in the example policy.
4. Consent must be **confirmed by Lan**, granted to Hanh, matching case, purpose, action, and O-17.
5. Session `ss-901` must use the **exact valid consent version**.
6. Hanh's MFA must meet policy freshness.
7. No branches exist for update, export, approve, or granting roles: **deny by default**.

**Limitation:** checking `proofKind` and `consentedByUserId` is useful only because the consent-writing layer proved them via authenticated session and deliberate interaction. If an attacker can directly insert/patch consent records, even a syntactically sound PDP will be bypassed. On the other hand, the actor may not need to be a customer tenant member like a regular user; support permissions must be granted via an authoritative **dedicated support scope**, not by skipping tenant checks.

### Object-Level Checks Still Need Real Enforcement

`target.readableProjectIds.includes(...)` and `order.ownerUserId === target.id` are a **simplified** policy for illustration. If Lan reads orders via ACLs, a real implementation should invoke the corresponding object policy and apply field-level projection so Hanh cannot view fields Lan lacks access to or support policy forbids.

## 11. Server PEP: Handling Read Requests in an Impersonation Session

Example endpoint:

```http
GET /support/tenants/A/cases/CS-501/sessions/ss-901/orders/O-17
Authorization: Bearer <agent-session-token>
```

`ss-901` and `O-17` in the URL **are only selectors**. Never use `X-Impersonate-User: user-lan` or `?consent=true` as proof.

```ts
// Framework-independent pseudocode.
async function readOrderAsSupport(request: Request) {
  const principal = await authenticateSupportActor(request);
  if (!principal) return unauthorized();

  try {
    const actor = await supportIam.loadVerifiedActor(principal.id);
    if (!actor || actor.id !== principal.id) return forbidden();

    // Scope by tenant in URL, then verify against real data.
    const supportCase = await supportCases.findScoped({
      tenantId: request.params.tenantId,
      id: request.params.caseId,
    });
    if (!supportCase) return notFound();

    const target = await users.findInTenant({
      tenantId: supportCase.tenantId,
      id: supportCase.targetUserId,
    });
    const session = await supportSessions.findScoped({
      tenantId: supportCase.tenantId,
      id: request.params.sessionId,
      caseId: supportCase.id,
    });
    if (!session) return forbidden();

    const consent = await supportConsents.findScoped({
      id: session.consentId,
      tenantId: supportCase.tenantId,
      caseId: supportCase.id,
    });
    if (!target || !consent) return forbidden();
    const order = await orders.findScoped({
      tenantId: supportCase.tenantId,
      id: request.params.orderId,
    });
    if (!order) return notFound();

    // Production needs consistent version/revocation sources;
    // a stale cache read must never be used to Permit after revoke.
    const decision = authorizeSupportRead({
      actor, target, supportCase, session, consent, order,
      actionId: "order.read", // Real action, never from body.
      nowMs: Date.now(),
    });
    if (decision.effect !== "PERMIT") return forbidden();

    // Enforce appropriate "revocation fence" or read consistency
    // at data release point if concurrent revocation can occur.
    const current = await supportAccess.checkCurrentVersion({
      consentId: consent.id,
      expectedVersion: consent.version,
      sessionId: session.id,
      actorId: actor.id,
      targetUserId: target.id,
    });
    if (!current) return forbidden();

    // Serialize only fields permitted by BOTH target AND support policy.
    const view = await authorizedOrderProjection({
      actorId: actor.id,
      targetUserId: target.id,
      order,
      action: "order.read",
      supportSessionId: session.id,
    });
    await writeMandatorySupportReadAudit({
      actorId: actor.id,
      targetUserId: target.id,
      consentId: consent.id,
      supportSessionId: session.id,
      caseId: supportCase.id,
      tenantId: order.tenantId,
      orderId: order.id,
      action: "order.read",
      outcome: "PERMIT",
    });
    return ok(view);
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable(); // Never leak raw order on error.
  }
}
```

This is **pseudocode**; repositories and helpers must be implemented according to contract. `checkCurrentVersion` is not magic solving every race condition: if the system demands **linearizable revocation effective at the moment data is released**, it needs transactions/locking or a revocation fence protocol spanning authorization and data emission, or a final-point enforcing gateway. Checking once and then reading data or waiting indefinitely on network I/O still leaves a TOCTOU window.

### Do Not Switch `request.user` to Lan

The backend may need to construct a `targetViewContext` for renderers and querying Lan's data, but must not delete `actorId=agent-hanh` from business context. Every action needs distinct auditing:

```json
{
  "actor": "agent-hanh",
  "targetUser": "user-lan",
  "mode": "support_impersonation",
  "case": "CS-501",
  "action": "order.read",
  "resource": "O-17"
}
```

Other paths such as GraphQL resolvers, download APIs, search, message queues, WebSockets, and bulk endpoints must use the same PEP boundary; never protect only the support UI page.

## 12. Endpoint for User Self-Confirmation of Consent

A safe workflow does not let an agent write `approved` directly. The agent creates a **pending consent request** first; the user confirms a request whose scope is already frozen.

```http
POST /me/support-consent-requests/CR-501/accept
Content-Type: application/json

{ "confirmationNonce": "one-time-bound-nonce" }
```

Minimal handler:

```ts
// Pseudocode: CSRF/origin, anti-replay, reauth/step-up
// belong in trusted middleware/verifiers, not client flags.
async function acceptSupportConsent(request: Request) {
  const principal = await authenticateEndUser(request);
  if (!principal) return unauthorized();

  await requireCsrfAndOriginProtection(request);
  const nonce = parseConfirmationNonce(request.body.confirmationNonce);
  if (!nonce) return badRequest();

  try {
    return await db.transaction(async (tx) => {
      const pending = await tx.consentRequests.findForUpdate({
        id: request.params.requestId,
        targetUserId: principal.id,
      });
      if (!pending || pending.status !== "requested") {
        return notFound();
      }
      if (pending.expiresAtMs <= Date.now()) return conflict();

      const verified = await tx.consentRequests.verifyNonceAndScope({
        requestId: pending.id,
        targetUserId: principal.id,
        nonce,
        expectedVersion: pending.version,
      });
      if (!verified) return forbidden();

      const user = await tx.users.findInTenant({
        id: principal.id,
        tenantId: pending.tenantId,
      });
      const supportCase = await tx.supportCases.findScoped({
        id: pending.caseId,
        tenantId: pending.tenantId,
      });
      if (!user || !user.active ||
          !supportCase || supportCase.status !== "open" ||
          supportCase.targetUserId !== user.id ||
          supportCase.assignedAgentId !== pending.agentId) {
        return forbidden();
      }

      // Must verify the user saw the exact scope/version
      // and performed explicit confirmation in UI.
      const confirmation = await verifyUserConfirmation({
        principal,
        request,
        frozenRequest: pending,
      });
      if (!confirmation.valid) return forbidden();

      const nowMs = Date.now();
      const expiresAtMs = Math.min(
        pending.maxConsentExpiresAtMs,
        nowMs + MAX_CONSENT_MS,
      );
      if (!Number.isSafeInteger(expiresAtMs) ||
          expiresAtMs <= nowMs) return conflict();

      const changed = await tx.consentRequests.acceptConditionally({
        id: pending.id,
        expectedVersion: pending.version,
        targetUserId: principal.id,
        nonce,
      });
      if (changed !== 1) throw new Error("CONSENT_REQUEST_CHANGED");

      const consentId = createSecureConsentId();
      await tx.supportConsents.insert({
        id: consentId,
        tenantId: pending.tenantId,
        caseId: pending.caseId,
        targetUserId: principal.id,
        consentedByUserId: principal.id,
        grantedAgentId: pending.agentId,
        purposeCode: pending.purposeCode,
        allowedActions: pending.allowedActions,
        allowedOrderIds: pending.allowedOrderIds,
        proofKind: "authenticated_in_product_confirmation",
        verifiedConsentAtMs: nowMs,
        validFromMs: nowMs,
        expiresAtMs,
        status: "approved",
        version: 1,
        revokedAtMs: null,
      });
      await tx.audit.insert({
        actorId: principal.id,
        action: "support.consent.accept",
        consentId,
        consentRequestId: pending.id,
        caseId: pending.caseId,
        tenantId: pending.tenantId,
        agentId: pending.agentId,
        outcome: "CONSENT_COMMITTED",
      });
      await tx.outbox.insert({
        type: "support.consent_accepted",
        consentId,
        tenantId: pending.tenantId,
      });

      return ok({ consentId, expiresAtMs });
    });
  } catch (error) {
    await reportOperationalFailureSafely(error);
    return serviceUnavailable();
  }
}
```

Important:

- `principal.id` is the **actual** consenting person; never take `targetUserId` from the request body.
- `pending` is created from the frozen scope request; the UI must show that exact content. If scope changes, the old request/version is no longer usable.
- `verifyUserConfirmation` is a contract that must be implemented: anti-clickjacking/phishing, verifying authenticated user, explicit gesture, and step-up when needed. Never implement a helper that always returns `true`.
- Audit and consent records must stay consistent; if the mandatory audit obligation fails, roll back the transaction.
- **Accepted consent does not yet create a support session.** When Hanh activates it, the PEP must still verify Hanh, case assignment, action/resource permissions, expiry, and consent version.

If the user declines, the endpoint must record `declined` status and issue no grant; a subsequent request must not silently bypass the user's decline.

## 13. Revocation, Session Termination, and Effective Time

A user who consented may want to stop access immediately once support finishes. The UI must provide a visible revocation path; the backend must enforce it server-side.

```http
POST /me/support-consents/uc-501/revoke
```

Flow:

1. Authenticate the user as `consentedByUserId/targetUserId`, or an admin actor with a dedicated permitted revoke action.
2. Verify actual tenant/consent and current state; never blindly trust URL IDs.
3. Revoke inside a transaction with an `expectedVersion/status` guard.
4. Increment version/epoch; end linked support sessions or prevent them from getting Permit at the PEP.
5. Emit consistent audit/outbox, invalidate caches, and monitor synchronization.
6. Never report "all access terminated" if a backend has not yet applied the revocation fence per contract.

### Race Condition: Concurrent Access with Revocation

```text
T1: Hanh reads consent uc-501, status=approved.
T2: Lan revokes uc-501, bumping version from 4 to 5.
T3: Hanh uses Permit/cached version 4 to read O-17.
```

If policy requires blocking access **from the point of revoke commit**, the system needs true consistency: checking version/epoch at the read point, proper resource authorization locks, or a policy gateway refusing stale Permits. Setting a 10-minute cache TTL without invalidation can create an unexpected unauthorized access window.

For long-lived sessions over WebSockets or streaming downloads, implement a contract-based session/stream termination strategy; DB revocation does not automatically sever an open stream.

### Consent Cannot Revoke Previously Disclosed Data

Lan can block future views, but cannot remotely delete a screenshot or file already downloaded prior to revocation. Hence **minimize data from the start** via read-only mode, field masking, blocking unnecessary exports/downloads, and monitoring risky operations.

## 14. Actions That Must Not Borrow Authority Just Because the User Consented

Technical support consent should normally be **read-only by default**. The following actions require prohibitions or completely separate workflows:

| Action | Why Not Grant Merely Because User Consented? |
| --- | --- |
| `account.change_password` | Enables account takeover; must use dedicated auth/recovery flows |
| `mfa.disable`, `recovery_code.read` | Disables identity protections |
| `role.grant_admin` | Privilege escalation beyond routine support incidents |
| `payment.approve` | Breaks Separation of Duties / maker-checker |
| `bank_account.update` | Alters sensitive payout details |
| `order.delete` or `bulk-update` | Hard-to-reverse impact |
| `data.export_all` | Bulk exfiltration of data |
| `api_key.read`, `secret.reveal` | Exposes secrets and long-lived access |
| `tenant.switch` to another tenant | Exceeds consent and tenant scope |
| `consent.grant_self` | Actor fabricates consent evidence |

If the product genuinely requires support write operations, build **specific actions**, explicit auth/approval/consent, data limits, CSRF defenses, and matching audits. Never enable writes by adding an `allowWrite=true` flag to a general impersonation session.

**Maker-checker must not be broken by impersonation:** even if Lan is an approver and consents to Hanh supporting her, Hanh does not become an independent checker for requests created by Hanh or Lan. Approval decisions must inspect actor identity, target, delegated principals, and maker history per SoD policy.

## 15. Break-Glass and Access Without User Consent

Situations may arise where the user cannot respond: locked out of login, emergency incidents, or system-protection duties. **Never fabricate fake consent** such as `consentedByUserId=system` and claim the user agreed.

If an organization designs **break-glass**, it is a **distinct exceptional access workflow**:

- Separate `support.emergency_access` action, never disguised as `support.impersonate_with_consent`.
- Strict personnel/role eligibility and data scope; not granted by default to every support agent.
- Justification, ticket, approval or compensating controls, short expiration, strong MFA.
- Notifications/post-review/audit and post-incident procedures per policy.
- Cannot pass `breakGlass=true` in the body to bypass PDP.
- Transparent legal/policy basis, never labeled "user consent".

If policy **does not permit** an exception, when valid consent is missing you must **Deny**, even if incident resolution slows down.

## 16. UI, Notifications, and Impersonation Session Transparency

Strong technical consent should be paired with a clear user experience:

- Users see **pending requests**, agent name, case, action, resource, and duration.
- Users are notified **when a session starts/ends**, especially for sensitive data access.
- Support agents see an **unmistakable banner** indicating impersonation mode: "Viewing in Lan's context / tenant A / read-only".
- UI prevents confusing the actor with the user when posting comments, emails, orders, or approvals.
- Explicit end-session button, timeout limits, and clear switch-back action.
- History lets users inspect who accessed, when, which case, and which scope; without necessarily exposing raw technical logs.
- Limit capturing/copying sensitive data per policy; never treat hiding a download button in UI as sufficient control.

**The UI is where users understand and control access, while the security boundary sits at the server PEP.** Users or staff can still invoke REST/GraphQL via tools outside the UI.

## 17. Auditing and User Consent Evidence

A consent acceptance event should record **who confirmed** alongside the confirmed scope:

```json
{
  "eventType": "SUPPORT_USER_CONSENT_ACCEPTED",
  "eventId": "evt-771",
  "consentId": "uc-501",
  "requestId": "CR-501",
  "consentedByUserId": "user-lan",
  "targetUserId": "user-lan",
  "agentId": "agent-hanh",
  "tenantId": "tenant-A",
  "caseId": "CS-501",
  "allowedActions": ["order.read"],
  "resourceIds": ["O-17"],
  "purposeCode": "UI_DIAGNOSTIC",
  "consentVersion": 4,
  "proofKind": "authenticated_in_product_confirmation",
  "outcome": "CONSENT_COMMITTED",
  "correlationId": "req-221"
}
```

When an access occurs:

```json
{
  "eventType": "SUPPORT_IMPERSONATION_ACCESS",
  "actorId": "agent-hanh",
  "targetUserId": "user-lan",
  "tenantId": "tenant-A",
  "caseId": "CS-501",
  "consentId": "uc-501",
  "supportSessionId": "ss-901",
  "action": "order.read",
  "resourceId": "O-17",
  "decision": "PERMIT",
  "policyVersion": "support-impersonation-v3",
  "correlationId": "req-222"
}
```

Denied events must record `decision=DENY` and an appropriate reason code, never logged as successful access. If mandatory auditing fails, the PEP must not release data and fail silently afterward.

### Attention to Sensitive Data in Audits

Never log raw access tokens, OTPs, session cookies, full order details, or secret proofs. Consent audits may preserve interaction traces, screen versions, and evidence IDs per policy, while controlling **who can read logs**, retention, and immutability against modification/deletion.

Distinguish clearly:

```text
CONSENT_REQUESTED ≠ CONSENT_ACCEPTED
CONSENT_ACCEPTED ≠ SESSION_STARTED
POLICY_PERMITTED ≠ DATA_RETURNED
CONSENT_REVOKED ≠ ALL_REMOTE_COPIES_DELETED
```

## 18. Common Security Mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Support agent self-sends `consent=true` | Forged consent | User confirms in their own authenticated session |
| Clicking email link auto-accepts | Link forwarded/phishing | Route to authenticated UI, deliberate POST |
| Missing CSRF defense | External site triggers accept | CSRF/Origin and nonce per design |
| UI vulnerable to clickjacking/XSS | User tricked into confirming | Protect UI and confirmation gesture |
| "All actions anytime" consent | Unlimited borrowed privileges | Narrow scope, explicit TTL, and purpose |
| Consent for Hanh usable by Minh | Wrong agent access | Bind `grantedAgentId` and session actor |
| Swap `targetUserId` in URL | Reads another user | Bind target to case/consent/session |
| Alter `allowedActions` post-consent | Escalates read → write | Immutable scope snapshot, new request to expand |
| Check consent only, skip support role | Unassigned staff gain access | Operator RBAC/ABAC + case assignment |
| Check support role only, skip consent | User accessed without awareness | Consent is mandatory when policy requires |
| Check target permissions only | Support performs all user actions | Intersection of target + operator + consent |
| Tenant A support role views tenant B | Cross-tenant leak | Tenant isolation on every layer |
| Trust target as actor in audit | Loses track of who acted | Separate actor and target |
| Use read consent to approve/pay | SoD bypass | Action allowlist and block sensitive operations |
| Use expired or revoked consent | Access continues unlawfully | Version/epoch/time and PEP recheck |
| Session copied to another agent | Session hijacking | Agent/session binding, protect tokens |
| Case closed yet session remains active | Access lacks purpose | Case state as a use-time condition |
| Cache shares DTO between user/support | Leaks out-of-scope fields | Projection and scoped cache keys/invalidations |
| Fail to monitor concurrent revocation | Window of Permit from stale grant | Consistency / revocation fence |
| Worker relies solely on queue payload | Confused deputy | Verify current job/actor/target/consent |
| Break-glass disguised as consent | Wrong audit and uncontrolled access | Separate exception workflow |
| Omit auditing consent/access outcomes | Hard to detect abuse | Audit/provenance, notifications |
| Disallow user withdrawal | Session persists unexpectedly | Revoke endpoint + session termination |
| Bind `req.body` directly into grant | Mass assignment of support rights | Allowlist, server-owned scope/identity |

## 19. User Consent Test Matrix

Fixture with at least **two tenants, two users, two support agents, and multiple resources**:

```text
Tenant A:
  user-lan: owner of order O-17/P-10, active
  user-binh: owner of order O-18/P-10, active
  agent-hanh: support assigned to CS-501, fresh MFA
  agent-minh: support not assigned to CS-501
  CS-501: open, target user-lan, agent agent-hanh
  CR-501: consent request for order.read O-17, 30 minutes
  uc-501: Lan approved CR-501, grant for Hanh
  ss-901: active session, bound to uc-501 and agent-hanh

Tenant B:
  user-chi: owner of order O-17 (ID may collide with A)
  CS-601: belongs to tenant B

Assumptions:
  support impersonation allows only order.read on O-17
  active consent, session max 15 minutes
  target must hold real order read permission
  agent needs fresh MFA, case remains open.
```

| Case | Scenario | Expectation |
| --- | --- | --- |
| 1 | Hanh reads O-17/A with valid uc-501, ss-901 | **PERMIT** |
| 2 | Hanh accesses while CR-501 is still `requested` | **DENY**, no consent yet |
| 3 | Lan chooses to decline CR-501 | No usable consent created |
| 4 | Hanh self-POSTs `approved=true` | No consent created |
| 5 | Hanh sends `consentedByUserId=Lan` in body | Does not alter user proof |
| 6 | Minh uses Hanh's consent | **DENY**, wrong agent |
| 7 | Hanh switches target user to Binh | **DENY**, wrong target |
| 8 | Hanh uses uc-501 to read O-18/A | **DENY**, wrong resource |
| 9 | Hanh uses uc-501 to read O-17/B | **DENY**, wrong tenant |
| 10 | Hanh calls `order.update` under read consent | **DENY** |
| 11 | Hanh calls `order.export` or `payment.approve` | **DENY** |
| 12 | Hanh has support role but lost case assignment | **DENY** |
| 13 | Hanh is deactivated | **DENY** |
| 14 | User Lan is deactivated or loses source permission on O-17 | **DENY** |
| 15 | CS-501 is closed | **DENY** |
| 16 | Consent expired | **DENY** |
| 17 | Support session expires before consent | **DENY** |
| 18 | Session `ended` while consent still approved | **DENY** |
| 19 | Lan revokes consent version 4 → 5 | Session version 4 no longer gets Permit |
| 20 | Agent hits cached Permit response after revoke | Does not exceed committed revocation boundary |
| 21 | Scope changed in request after user saw UI | Require new consent, do not silently alter |
| 22 | Case reassigned from Hanh to Minh | Consent bound to Hanh does not grant Minh |
| 23 | Agent requests extending TTL from 30 min to 2 hours | Cannot self-extend; bound by policy max / re-consent |
| 24 | User belongs to two tenants; confirms consent in other tenant | Cannot use cross-context |
| 25 | Confirmation link forwarded to someone else | Other person cannot accept for Lan |
| 26 | CSRF triggers POST accept from external site | Blocked by CSRF/Origin |
| 27 | GET link in email auto-accepts | No permission change |
| 28 | Nonce reused to accept twice | Does not create two active consents violating policy |
| 29 | Request expired yet user clicks accept | No grant created |
| 30 | Support role carried in old JWT after revocation | No Permit exceeding freshness policy |
| 31 | Agent MFA expired | **DENY/STEP-UP**, no data released |
| 32 | Agent MFA valid yet missing consent | **DENY** |
| 33 | Consent exists yet support agent lacks permission | **DENY** |
| 34 | Target has O-17 permission yet consent omits O-17 | **DENY** |
| 35 | Consent covers O-17 yet target lacks O-17 permission | **DENY** |
| 36 | User opens multiple tabs and clicks revoke in another tab | Post-revoke requests do not get Permit |
| 37 | Consent store unavailable | **Fail closed** |
| 38 | PDP returns `INDETERMINATE`/`NOT_APPLICABLE` | Do not execute |
| 39 | Mandatory audit fails to write before data release | Do not release data |
| 40 | Support queries GraphQL instead of REST | Enforces same scope/policy |
| 41 | Search/list returns order counts beyond O-17 | Do not leak data outside consent |
| 42 | Bulk endpoint uses one consent for 10 orders | Check each resource, do not exceed scope |
| 43 | Lan's high-privilege cached DTO used for Hanh | Do not leak unsupported fields |
| 44 | Signed URL from old session after revoke | Do not issue new URLs from revoked grant |
| 45 | Worker relies on queue payload `target=Lan` without checking case | Do not execute |
| 46 | Support agent uses impersonation to self-approve maker request | **DENY** per SoD/action policy |
| 47 | User declines, admin writes `consent=true` in DB | System rejects forged path |
| 48 | Emergency break-glass without consent | Only via exception workflow if policy permits |
| 49 | Audit logs only target Lan, omitting actor Hanh | Test detects missing provenance |
| 50 | User views history and revokes consent via another account | Must authenticate exact target or special admin role |
| 51 | Concurrent revoke and read requests | Satisfies committed consistency level |
| 52 | Different case reuses same consent ID | **DENY**, wrong case/target |
| 53 | Session bound to old consent version | **DENY** |
| 54 | Lan's consent recorded missing proof/verifiedAt | Not treated as valid consent |
| 55 | Tenant A admin uses support to view tenant B user | **DENY** absent explicit exception |
| 56 | Agent session expired while keeping impersonation UI open | UI cannot call APIs with stale privileges |

### Integration Test Pseudocode

```ts
test("support cannot fabricate user consent", async () => {
  const response = await api.post(
    "/me/support-consent-requests/CR-501/accept",
  ).asUser("agent-hanh")
   .withBody({ confirmationNonce: "guessed" });

  expect(response.status).not.toBe(200);
  expect(await consents.activeFor("user-lan", "CS-501"))
    .toBe(false);
});

test("revoked consent prevents old session from reading", async () => {
  await consents.revokeAsTarget("user-lan", "uc-501");
  const response = await api.get(
    "/support/tenants/A/cases/CS-501/sessions/ss-901/orders/O-17",
  ).asUser("agent-hanh");

  expect(response.status).not.toBe(200);
  expect(response.body).not.toContain("O-17-secret");
});

test("consent applies only to exact agent and exact order", async () => {
  const wrongAgent = await supportReadAs(
    "agent-minh", "CS-501", "ss-901", "O-17",
  );
  const wrongResource = await supportReadAs(
    "agent-hanh", "CS-501", "ss-901", "O-18",
  );

  expect(wrongAgent.status).not.toBe(200);
  expect(wrongResource.status).not.toBe(200);
});

test("read-only consent cannot be used to approve payments", async () => {
  const response = await api.post(
    "/support/tenants/A/cases/CS-501/payments/P-17/approve",
  ).asUser("agent-hanh")
   .withSupportSession("ss-901");

  expect(response.status).not.toBe(200);
  expect(await payments.stateOf("A", "P-17")).not.toBe("approved");
});

test("mandatory audit failure blocks releasing data", async () => {
  auditRepository.failNextInsert();
  const response = await supportReadAs(
    "agent-hanh", "CS-501", "ss-901", "O-17",
  );

  expect(response.status).not.toBe(200);
  expect(response.body).not.toContain("O-17-secret");
});
```

This is **pseudocode**: helpers/fixtures must be implemented per the real framework. Test **real API routes, response bodies, databases, caches, queues, audits, file exports, and revocation timing**, not just HTTP status codes. When a request is Denied, auditing the **denied attempt** is valid; a fake successful-access audit must never appear.

## 20. Case Study Exercise

A records-management SaaS has the policy:

- Tenant A and tenant B are isolated.
- User An in A can read records F-10 and F-11 belonging to him; F-12 is a restricted record.
- Support agent Binh is assigned to handle case CS-10 for An.
- An consents to let Binh **view F-10 only for 20 minutes** for a display bug, disallowing export/update.
- Support admin Mai can assign cases but **cannot substitute for An's consent**.
- Every impersonation request requires active consent, exact case actor, MFA, tenant/object/field checks, and audit.
- If consent/identity cannot be verified, deny access.

| Request | Outcome |
| --- | --- |
| Binh reads F-10/A in valid session | **PERMIT** if remaining conditions pass |
| Binh reads F-11/A even though An owns it | **DENY**, outside consent scope |
| Binh reads restricted F-12/A | **DENY**, lacking consent and data limits |
| Binh exports F-10 PDF | **DENY**, export action not granted |
| Binh PATCHes F-10 | **DENY**, support is read-only |
| Mai uses An's consent for Binh to view F-10 | **DENY**, wrong agent |
| Mai creates consent on An's behalf via console | **DENY**, missing target confirmation |
| An chooses to decline a new request | No impersonation access from that request |
| An revokes while Binh is reading F-10 | Subsequent accesses must obey revocation cutoff |
| Case CS-10 closes before consent expires | **DENY** because purpose/case no longer active |
| Binh transfers to tenant B | Re-evaluate permissions, do not reuse old session |
| Binh no longer has fresh MFA | **DENY/STEP-UP** per policy |
| User offline, unable to respond to consent | Never forge consent; use another workflow if allowed |
| Urgent need without user consent | Only via **dedicated break-glass**, if accepted by policy |

**Question 1:** Why is An clicking "Accept" not enough to prove Binh can view F-10?

**Answer:** Consent is only one condition. The backend must still verify exact agent Binh and case CS-10, Binh's support permissions, tenant A, active support session, An's permissions on F-10, read action, field scope, and audit obligations.

**Question 2:** What must happen if Binh wants to expand from F-10 to F-11?

**Answer:** A **new consent request or scope change via a re-confirmed workflow**; never silently edit the approved record. An's permissions on F-11 and Binh's support permissions must be evaluated at use-time.

**Question 3:** If an agent had Lan's support consent yet acted unauthorizedly before the revocation event synced, can one conclude "the system is safe because the DB is revoked"?

**Answer:** No. One must inspect the **committed effective boundary** and all PEPs/caches/sessions/workers. A revoked record only proves the data source changed, not that every execution path blocked the old grant.

### Design Practice Exercise

Design two endpoints:

```text
POST /me/support-consent-requests/:requestId/accept
POST /me/support-consents/:consentId/revoke
```

Specify concretely:

1. How to authenticate the target user and defend against CSRF/clickjacking.
2. How to freeze the actor, case, action, resource, and duration the user viewed.
3. How to store user confirmation proof, avoiding confusing consent requests with approved consents.
4. How to bind consent to a subsequently issued support session.
5. How to increment version, terminate sessions, and invalidate caches on revoke.
6. How to audit **support actor** and **target user** separately.
7. A test plan covering two tenants, two agents, multiple resources, expiry, and concurrent revoke.
8. Fail-closed behavior when the consent store or IAM stops responding.

A strong design must prove **consent genuinely came from the user**, operator and target permissions are still evaluated separately, and revocation **truly blocks access per contract**.

## Takeaways

**User consent** in impersonation is **specific, informed, intentional, declinable, and revocable** agreement verified from the target user themselves or a policy-authorized representative. Never trust `consent=true`, `targetUserId`, impersonation headers, or an email click as proof. Keep **support actor, target user, confirmer, case, consent, and session** separate; bind grants by **tenant–resource–action–purpose–duration–version**. The server must take the intersection of **operator permissions, target user permissions, consent scope, and ABAC**, enforcing read-only/field masking, MFA, auditing, and proper revocation fences. Never use user consent to bypass maker-checker, grant admin rights, or disguise break-glass access. When identity, consent, or policy cannot be verified, **deny by default and fail closed**.
