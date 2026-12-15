# Continuous Authentication — Continuous Authentication in Zero Trust IAM

> **Chapter:** Zero Trust IAM  
> **Topic:** Continuous authentication (continuous authentication and re-evaluating session trust)  
> **Scope:** Identity lifecycle management in IAM under **Joiner–Mover–Leaver (JML)**, from identity verification, account creation, and provisioning to reviews and revocation when roles change. Content connects IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access.

## 1. Learning Objectives

Upon completing this lesson, learners can:

1. Explain **continuous authentication** under the Zero Trust approach and distinguish it from **single sign-on**, **reauthentication**, **step-up authentication**, and **continuous access evaluation**.
2. Identify signals that affect **session trustworthiness** over time: identity status, JML events, authentication method and time, device, session, risk, and requested action.
3. Sketch the coordination flow across **IdP/SSO**, **PEP/PDP**, lifecycle management systems, risk feeds, SCIM, and applications.
4. Design proportionate responses to events: continue session, require step-up authentication, deny an action, or revoke sessions and credentials.
5. Describe revocation limits for **JWT access tokens**, **refresh tokens**, application sessions, and target accounts during Mover/Leaver events.
6. Apply these principles to employees, contractors, and **service accounts/workload identities**, while designing appropriate tests, audits, and metrics.

## 2. Why One-Time Authentication Is Not Enough

User Mai signs in at 08:00 via the IdP using a method satisfying MFA policy. At sign-in time, Mai has permission to view Sales team documents. At 10:00, Mai transfers to Finance; at 10:15, Mai's device is flagged as non-compliant with security requirements. If the application keeps permitting every operation based on the SSO session initiated at 08:00, **stale trust information** will be used for new actions.

**Continuous authentication** in Zero Trust is the practice of maintaining and **re-evaluating the assurance of identity, session, and context** throughout system usage. When a sensitive action occurs or critical signals shift, the system must decide whether the session can continue, requires stronger authentication, or must have access restricted/revoked.

This does not mean servers demand a password or MFA prompt for **every HTTP request**. An effective model combines:

- **Strong initial authentication**, bound to a clear identity and managed session.
- **Credential validity checks** where requests are handled.
- **Event-driven or risk-driven re-evaluation** for sessions/resources requiring protection.
- **Step-up authentication** for sensitive actions or when current trust is insufficient.
- **Session-age management, token status tracking, revocation, and re-authorization** when identity, role, or risk changes.

Systems must balance signal freshness, security, performance, privacy, and user experience. No single reauthentication interval fits all data or tasks.

### Core Question at Request Time

> "This identity was authenticated earlier. **Is the current evidence still sufficient to allow this specific action on this specific resource?**"

An access token with a valid signature proves its issuer and issued claims. It does not by itself prove the device **is still safe**, the employee **still holds the old role**, or the operation **is still within authorized scope**.

## 3. Distinguishing Easily Confused Mechanisms

| Concept | Question Addressed | When Used? |
|---|---|---|
| **Identity proofing** | Is the claimed subject truly the person/entity registering? | Establishing or recovering an identity at appropriate risk levels |
| **Authentication (AuthN)** | Has the signing-in party proven the right to use this identity? | Login, session creation, authenticating API clients/workloads |
| **Session management** | How is a session maintained, bound, and terminated? | Throughout application usage |
| **Reauthentication** | Must the user re-prove identity after a period/event? | Session too old, credential changes, sensitive actions |
| **Step-up authentication** | Is a **stronger or fresher assurance level** needed for this action? | Data export, payment approval, IAM policy edits |
| **Continuous authentication** | Does user/session trust remain sufficient over time? | When context and risk change, or policy requires re-evaluation |
| **Continuous access evaluation** | Does the decision to **continue permitting access** stay valid as rights/context change? | JML events, session revocation, non-compliant device, permission changes |
| **Authorization (AuthZ)** | Is the subject allowed to perform this action on this resource? | At application/API policy enforcement points |

**Continuous authentication and continuous access evaluation are closely linked yet differ in scope.** A session may still authentically belong to Mai, while Sales read permissions were revoked due to a Mover event; the outcome must be **deny**, without assuming Mai is an impersonator. Conversely, Mai may hold valid Finance rights while her session lacks the authentication strength required to approve payments; **step-up** can then be requested.

For **workloads without interactive human sign-in**, "continuous" typically means evaluating credentials, workload identity, audience, deployment status, and permissions per request or event rather than displaying an MFA prompt.

## 4. Signals That Change Over Time

An access decision can be expressed as:

**Decision(t) = Policy(subject(t), session(t), device(t), resource, action, context(t))**

The **t** notation emphasizes that several signals can change after login time. This formula is a mental model, not a standard API interface.

| Signal Group | Examples | Suitable Sources | Considerations |
|---|---|---|---|
| **Identity/lifecycle** | Active/disabled, contract type, department, role, effective date | HRIS, identity governance, IdP, JML workflows | Sync latency and freshness; which source is authoritative |
| **Authentication proof** | Sign-in method, assurance level, auth timestamp, reauthentication | IdP/SSO, verified session info | Claims like `auth_time`, `amr`, `acr` depend on IdP and configuration |
| **Session/token** | Unexpired, unrevoked, audience, scope, sender constraint | IdP, app sessions, introspection/revocation, resource server | Self-contained JWTs and caches may retain old permissions |
| **Device/client** | Policy compliance, managed device, loss-of-protection signs | MDM/EDR/device or endpoint management systems | Signals can lag, go missing, or not apply to all client types |
| **Risk** | Anomalous session signs, API traffic spikes, MFA method changes | Risk engines, IdP/API/SIEM monitoring | A single weak signal does not prove compromise |
| **Resource** | Tenant, owner, data classification, business state | Backend and resource-owning systems | Never trust client-asserted tenant/owner values |
| **Action** | Read, export, approve, create-key, assume-role | APIs and business policies | Sensitive actions require different checks than routine actions |

### Freshness Matters More Than Signal Count

Reading many attributes does not help if they are stale. For every signal, design must answer:

1. **Issuer and authenticity:** where does the signal originate, and can it be spoofed?
2. **Scope and binding:** which user, device, session, or workload does it describe?
3. **Validity window:** when was it observed, and how long can it be relied upon?
4. **Changes and invalidation:** how does the source notify consumers when roles, devices, or sessions change?
5. **Handling missing data:** does the app deny, ask for extra verification, or use an unexpired cache per policy?

A "compliant" device status observed days ago should not be treated as equivalent to live updated state, especially for high-assurance operations.

## 5. What Events Trigger Re-Evaluation?

Real systems commonly combine **per-request**, **time-based**, **event-driven**, and **behavior-based** evaluation.

| Trigger Type | Example | Potentially Appropriate Response |
|---|---|---|
| Sign-in or new session | User opens Finance application | Authenticate per policy; create session with bounded lifetime/constraints |
| High-risk action | Bulk data export, API key creation, role edits | Check rights and auth strength; require step-up/approval if needed |
| **Mover** event | User transfers Sales → Finance | Re-evaluate rights, revoke old scopes, update session/token or deny by current rights |
| **Leaver** event | Contractor ends term or emergency access termination | Block sign-ins, terminate sessions/refresh tokens, disable target rights, verify revocation |
| Device signal | Device loses compliance | Block sensitive operations, require eligible device, or restrict session |
| Session signal | Suspected hijack, unusual MFA change | Assess risk level, force reauthentication, revoke or isolate session |
| Stale token/session | TTL expired or auth age exceeded for operation | Reauthenticate/issue fresh session per policy |
| Policy change | Data owner narrows scope or updates SoD | Evaluate active sessions/requests under updated policy |
| Workload change | Job canceled, service decommissioned, secret suspected leaked | Revoke workload identity, narrow scope, rotate credentials |

**Step-up must tie to a specific reason.** If a system repeatedly pushes contextless MFA prompts, users suffer MFA fatigue while the system still fails to stop wrong-tenant access. Escalate authentication only when doing so supplies the missing assurance level.

## 6. Enforcement Architecture: IdP, PEP, PDP, and Signal Sources

In Zero Trust IAM, re-evaluation typically traverses two distinct paths:

- **Control plane:** receives lifecycle events from HRIS/contracts, updates IdP and policies, provisions via SCIM/API, dispatches revocation signals.
- **Data plane:** application/API validates tokens/sessions, requests authorization decisions, and enforces them on real resources.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User / Client
    participant I as IdP / SSO
    participant A as API / PEP
    participant P as PDP / Policy
    participant S as State & Risk Sources
    participant R as Resource
    participant L as Audit

    U->>I: Sign in, establish session with AuthN
    I-->>U: Session / appropriate access token
    U->>A: Request action on resource
    A->>A: Verify token, issuer, audience, expiry
    A->>P: Subject, action, resource, context
    P->>S: Fetch current role, JML, session, device, risk
    S-->>P: Signals with timestamps and trust level
    P-->>A: Allow / Deny / Need stronger AuthN
    alt Allow
        A->>R: Check object-level rights and execute
        R-->>U: Permitted data
    else Need stronger AuthN
        A-->>U: Request step-up per policy
        U->>I: Reauthenticate / raise assurance
        I-->>U: Fresh evidence
    else Deny
        A-->>U: Deny operation
    end
    A->>L: Log decision, policy, timestamp
    Note over S,P: Mover/Leaver or new signals alter subsequent evaluations
~~~

PEP/PDP are **architectural roles**, not necessarily two separate products. A PEP may reside in a gateway, API, service mesh, or application; a PDP may be a centralized policy engine or backend logic. The NIST SP 800-207 model also defines a Policy Administrator (PA) to manage establishing/terminating access paths per decisions.

**Important:** token validation at a gateway still does not guarantee the API checks rights on the **exact resource**. The backend must verify tenant, owner, data type, and action where trusted data lives.

### How Can IdP Signals Reach Applications?

Architectures can employ mechanisms supported by their products:

1. **Request-time lookup / token introspection:** the API or policy component queries a trusted source when needed.
2. **Short-lived sessions/tokens:** reduce how long stale permissions can be used, paired with secure refresh flows.
3. **State-change events:** the IdP or IAM system emits notifications when accounts are locked, permissions revoked, or session risk increases.
4. **Session/claim versions:** the API checks whether the session or entitlement version still matches current state; requires a trusted source for comparison.
5. **Bounded caching:** caches decisions/signals to reduce load, strictly requiring TTLs, scopes, and invalidation mechanisms.

Ecosystems may support **Continuous Access Evaluation (CAE)** or share security signals over protocols like **Shared Signals/CAEP**, though naming and capabilities vary by vendor. Never assume "turning on CAE" instantly forces all apps, self-contained tokens, and local accounts to obey new policies.

## 7. From Re-Evaluation to Concrete Decisions

Session state can be modeled as a simple state machine:

~~~mermaid
stateDiagram-v2
    [*] --> Unauthenticated
    Unauthenticated --> EligibleSession: Authentication succeeds
    EligibleSession --> EligibleSession: Request meets rights and context
    EligibleSession --> StepUpRequired: Sensitive action / insufficient trust
    StepUpRequired --> EligibleSession: Step-up succeeds
    StepUpRequired --> Restricted: Fails policy
    EligibleSession --> Restricted: Risk rises / permissions reduced
    Restricted --> EligibleSession: New conditions verified and allowed
    EligibleSession --> Revoked: Leaver / confirmed hijack / expired
    StepUpRequired --> Revoked: Revoked per policy
    Restricted --> Revoked: Revoked or expired
    Revoked --> [*]
~~~

The diagram is only a logical state model. A system may have multiple sessions across multiple devices and applications; clearly identify **which session, which token, and which principal** is revoked.

### Illustrative Decision Matrix

| Scenario | Identity/Permissions | Session/Context | Response |
|---|---|---|---|
| Employee reads assigned ticket | Active, matching role and tenant | Session meets requirements | **Allow** |
| Employee opens sensitive export | Active, holds export permission | Last suitable auth is too old | **Step-up** or deny per policy |
| Employee opens another tenant's invoice | Active, strong MFA | Wrong resource scope | **Deny**; fresh MFA does not create permissions |
| User just Moved out of Sales | Sales role already revoked | Old JWT still carries Sales claim | **Deny** when current permission source applies |
| Leaver user | Inactive identity | Token may still have valid signature | **Deny** if active blocking path is in effect |
| Device marked non-compliant | Business rights remain | Device condition unmet for sensitive data | **Deny/restrict** operations requiring compliant device |
| Valid workload identity | Read-only scope | Attempts to create IAM admin rights | **Deny** due to lack of authorization |

**A deny result does not always mean prompting the user to reauthenticate.** If permissions are missing, tenant is wrong, or a contract ended, the fix is policy and legitimate provisioning; MFA cannot cure lack of authorization.

## 8. Continuous Authentication Across Joiner–Mover–Leaver

Maintaining session trust depends on the **identity lifecycle**. Facts accurate only at account creation lose trustworthiness after roles, contracts, or ownership change.

### 8.1. Joiner: Laying the Foundation for Later Decisions

A new employee must be linked to a **stable subject ID**, trusted HR/contract source, manager, organizational unit, effective date, and appropriate authentication methods.

Example workflow:

1. HR source confirms the joiner, role, start time, and work scope.
2. IAM creates the user in the IdP and provisions baseline least-privilege RBAC/ABAC rights.
3. Enrollment sets up sign-in methods meeting the assurance level needed for intended resources.
4. SCIM/API syncs accounts and groups to applications with completion confirmation and error handling.
5. When the user starts a session, APIs still check active status, permissions, and actual resource conditions.

For fixed-term contractors, **contract end date** must be a condition capable of invalidating permissions/sessions automatically; do not wait for a manager to remember submitting a revocation ticket.

### 8.2. Mover: Handling Mid-Session Permission Changes

Suppose employee Linh transfers from Support to Finance at 09:00. Linh logged in via SSO at 08:40 and received a CRM access token expiring at 10:40.

| Time | Event | Potential Impact |
|---|---|---|
| 08:40 | CRM token issued while Linh holds Support role | Token reflects rights at issuance time |
| 09:00 | HRIS records Mover effective | Support rights must be re-evaluated |
| 09:01 | IdP updates new groups and roles | IdP data changes; old tokens may not yet reflect it |
| 09:02 | SCIM pushes update, CRM ingests slowly | Target app rights may drift from desired state |
| 09:05 | Linh calls API to read Support data | If API relies solely on old claims, may still allow |
| 09:06 | API evaluates rights against current state | Denies Support permission, audits revocation reason |

Design should include:

- Workflows recomputing **desired entitlements** and reconciling **actual/effective permissions**.
- Removing roles, groups, direct grants, and inherited rights no longer applicable; checking SoD when granting new roles.
- Controls shrinking the **token/session** window: checking current permissions, versions, or revoking where platforms support it.
- Policy checks at APIs: **role + action + resource + tenant**.
- Tracking provisioning failures, retries, and evidence that target apps applied updated rights.

**SCIM success does not mean stale tokens automatically become invalid.** Verify that access using old tokens/sessions is blocked within SLA.

### 8.3. Leaver: Ending Sessions and All Residual Access Paths

When someone leaves the organization, work does not end at disabling the IdP user. A complete workflow must:

- Block new logins and constrain active sessions.
- Revoke refresh tokens/authorizations and handle sessions in the IdP and applications.
- Disable rights and target accounts via SCIM/API, including local accounts not using SSO.
- Revoke or rotate API keys, PATs, SSH keys, certificates, secrets, and delegations tied to the departing person.
- Review bots/service accounts they managed; transfer ownership to an eligible team or retire them.
- Practically test sensitive endpoints, track any unconfirmed targets, and retain audits per policy.

**Distinguish clearly:** disabling an account, terminating sessions, revoking permissions, and retaining/deleting data are separate operations. Business records and audit evidence may still require preservation while access is blocked.

## 9. JWTs, Refresh Tokens, and Revocation Limits

This governs how well applications react to changing authentication/access events.

### 9.1. What Must an API Verify When Receiving an Access Token?

For a signed JWT access token, required checks typically include:

1. **Signature and accepted algorithm**, using keys from a trusted configured issuer.
2. **Issuer (iss)** and **audience (aud)** matching the trusted issuer and target API.
3. **Validity window** such as `exp`/`nbf` where applicable, token type, and other protocol constraints.
4. **Scope or initial rights**, per resource server interpretation and policy.
5. **Current subject/session state** when needed to meet revocation SLAs and risk requirements.
6. **Resource-level authorization**: action, tenant, owner, classification, and appropriate conditions.

For **opaque tokens**, the API may need verification via introspection or equivalent mechanisms. An OIDC **ID token** serves the client and authentication info; do not use it as a default API access token.

### 9.2. Why "Revoke at the IdP" May Be Insufficient

Self-contained JWTs verified offline by APIs may still be accepted until **`exp`**, even after the IdP disables the user, if resource servers have no way to receive status updates. Revoking a **refresh token** blocks minting new access tokens through that flow, yet does not automatically expire existing access tokens earlier than issued.

Ways to narrow the exposure gap:

| Mechanism | Benefit | Limits and Conditions |
|---|---|---|
| **Short-lived access tokens** | Shrinks window for using stale tokens | Not instantaneous revocation; weigh refresh load and UX |
| **Introspection or current-permission checks** | Sees state changes faster | Depends on source availability; requires cache/fail-closed design |
| **Event-driven revocation / continuous access evaluation** | Pushes right/session changes to enforcement points | Effective only on systems receiving and enforcing events properly |
| **Session/token version or revocation list** | Enables comparison against updated state | Requires version coordination, storage, TTL, and drop protection |
| **Sender-constrained tokens** | Reduces replay of stolen tokens if attacker lacks key | Does not replace authorization; needs key management and protocol support |
| **Step-up authentication** | Raises assurance before sensitive operations | Cannot cure wrong scope or revoked accounts |

No single technique covers every scenario. Systems often need a blend of bounded tokens, events, current permission lookups, and risk-calibrated object-level checks.

### 9.3. Descriptive Session Policy Example

~~~yaml
# Policy pseudocode; not direct config for any IdP or PDP.
policy_id: finance.payment.approve
default: deny
subject:
  required_status: active
  required_role: finance_approver
resource:
  tenant: same_as_subject_approved_tenant
  created_by: different_from_subject
session:
  access_token_audience: finance-api
  authentication_strength: phishing_resistant_mfa
  authentication_age_max_minutes: 10
  must_not_be_revoked: true
context:
  device_compliance: required
  risk_level_at_most: medium
on_missing_required_signal: deny
on_policy_unavailable: deny
outcomes:
  success: allow
  insufficient_authentication: step_up
  missing_authorization: deny
~~~

**"10 minutes" and "medium" are illustrative values only**, to be chosen according to organizational resource classification and risk tolerance. A specific policy engine may return only Permit/Deny/Indeterminate; the application handles running step-up workflows when results indicate insufficient authentication strength.

## 10. Properly Designing SSO and Step-Up Integration

Suppose the Finance app lets analysts view invoices without frequent reauthentication, yet requires **phishing-resistant MFA and a fresh session** before approving payments.

Sound flow:

1. User signs in through the IdP; the app establishes a session retaining information needed to evaluate auth method/timestamp.
2. When requesting **invoice.read**, the backend verifies token and resource permissions. If policy passes, allow.
3. When requesting **payment.approve**, the backend detects current assurance is insufficient. The app initiates **step-up via the IdP** using protocol- and platform-supported mechanisms.
4. The IdP authenticates with the required method and returns fresh proof; the app validates the response matches the session, client, and protocol security constraints.
5. The backend **re-evaluates authorization** for the specific payment, notably SoD, tenant, order status, and validity window.
6. Allow approval only when all conditions pass; audit both step-up and decision without logging tokens.

**Step-up raises authentication assurance, never roles.** Someone permitted only to view invoices still cannot approve payments after completing MFA.

### Notes on `auth_time`, `acr`, and `amr` Claims

OIDC systems can supply authentication timing or level via claims such as **`auth_time`**, **`acr`**, and **`amr`**, when supported by configuration and flow. However:

- Never guess from claim names that assurance meets every policy; know the exact semantics published by your IdP.
- Never trust values inserted by the frontend into headers or request bodies.
- Bind step-up results to the right session/request and validate OIDC flow security constraints.
- When the IdP provides insufficient reliability in evidence, do not assume the operation completed step-up.

## 11. Adaptive Authentication and Changing Behavior

A risk-monitoring system may observe:

- Authentication from a new device or one that just lost compliance.
- A session calling APIs much faster or more broadly than normal activity.
- Changes to MFA methods, recovery factors, or creation of new credentials.
- Bulk data export requests in an infrequently accessed tenant.
- Multiple denials due to wrong scope or attempts to hit high-privilege features.
- An access token or service principal used in a context inconsistent with issuance.

Signals must be correlated, assessed for confidence, and tuned to reduce **false positives**. For example, a network location change could come from a VPN or business travel; a single alert does not prove takeover.

| Internal Policy Risk Level | Illustrative Action | Notes |
|---|---|---|
| Low, sufficient proof | Continue request within permission scope | Still enforce authorization |
| Medium, missing auth strength | Step-up or restrict sensitive actions | Legitimate user has a path to finish work |
| High, suspected takeover signs | Block action, narrow scope, revoke appropriate sessions, investigate | Record reason and timestamps; consider operational impact |
| Unknown due to lost critical signal | Fail closed for sensitive resources or use cached decisions only if explicitly allowed | Avoid inferring "no risk seen = safe" |

**Do not use a "risk score" as the sole source of truth.** Business permissions, tenant, and contract status must be verified independently. A low risk score still does not permit viewing out-of-scope resources.

## 12. Continuous Authentication for Workloads/Service Accounts

Machine identities cannot enter interactive MFA on every request. Apply equivalent reasoning: **which workload, in which environment, how was its credential issued, what rights does it hold, and is it still valid?**

### Control Layers

- **Dedicated workload identity:** define service principals per application/environment; maintain owner, purpose, source system, and lifecycle.
- **Appropriate credentials:** prefer federation or short-lived tokens/mTLS where supported; restrict long-lived and shared secrets.
- **Per-request verification:** audience, issuer, signature/certificate, sender constraints, and credential scope; enforce resource authorization.
- **Event-driven evaluation:** job termination, namespace deletion, owner change, policy updates, leaked secrets, or service decommissioning must invalidate old credentials/rights per process.
- **Scope limits:** service A calling service B does not gain access to all tenants' data just from sharing a cluster.
- **Audit:** use workload ID and correlation ID to detect out-of-baseline behavior.

For example, a nightly reconciliation job needs only to read tenant A invoices and write results to a reporting zone. If compromised, a narrowly scoped token limits damage compared to a non-expiring admin API key.

### Leaked Credential Scenario

Suppose a bot's API key is found in a public code repository. Disabling only the developer's account who created the bot fails to solve the problem: the bot is an **independent identity**. The organization must identify the owner, revoke or rotate the bot's key, review permissions, monitor post-incident usage, and upgrade credential issuance. Where feasible, move to workload identity with short-lived tokens and narrow scopes.

## 13. Handling Signal Loss, Caching, and Availability

Continuous authentication depends on multiple sources; API calls cannot wait synchronously on HRIS, IdP, EDR, and risk engines every time. Design:

1. **Sensitivity classification:** routine operations, sensitive-data operations, and privileged actions.
2. **Per-signal freshness:** Mover/Leaver state typically needs faster reflection than slowly changing metadata.
3. **TTL/cache/invalidation:** each cached decision carries resource scope and lifetime; support revocation event handling.
4. **Failure isolation:** timeouts, circuit breakers, and appropriate fallbacks; never default allow on policy source error.
5. **Missing-signal behavior:** fail closed for sensitive actions; use cache only under explicitly approved conditions.
6. **Protect event streams:** verify sources, prevent spoofing and replay, handle idempotency, ordering/late events, and reconcile missed events.
7. **Failure observability:** track targets failing to apply events, stale signal states, unrevoked sessions, and fail-closed request counts.

For example, a Mover event delivered twice must not mint two grants. If an "old role" event arrives after a "new role" event, versioning or effective timestamps must prevent **re-granting revoked permissions**. When event streams go down, periodic reconciliation must still catch desired–actual mismatches.

### Illustrative Timeline

~~~text
08:50  CRM access token is issued, expiring at 10:50.
09:00  HRIS emits Mover: employee no longer holds Support role.
09:01  IdP updates groups and emits change event.
09:02  App A receives event, invalidates cache, denies Support permissions.
09:03  App B loses connection to the event stream.
09:05  User calls Support APIs on both apps using the old token.
09:05  A denies using current state; B risks allowing if relying solely on claims.
09:07  Reconciliation discovers B has not updated, flags incident, applies appropriate block.
~~~

To measure accurately, track **the last time a request was still allowed against current permissions** and **when permissions became unusable**, rather than measuring only from when the IdP updated a group.

## 14. Safety and Privacy of Continuous Signals

Risk evaluation is not a license to collect all personal data. Appropriate principles:

- **Data minimization:** collect only signals needed for specific decisions; avoid precise geolocation unless genuinely necessary.
- **Purpose limitation:** use signals for communicated and governed security purposes; restrict repurposing for unrelated ends.
- **No secrets in logs:** access/refresh tokens, passwords, private keys, and raw business data do not belong in decision logs.
- **Retention and viewing limits:** access-history logs require defined retention and access controls.
- **Explainable decisions:** store reason codes, policy ID/version, and signal sources as needed to investigate false denies.
- **Prevent MFA fatigue:** step-up by risk, pair with phishing-resistant methods, maintain recovery processes when devices/factors become unavailable.
- **Avoid bias and weak signals:** evaluate risk signal quality, accounting for remote work, mobile networks, and legitimate device replacements.

A session restricted due to missing device signals should offer a clear remediation path for legitimate users, while the system continues enforcing business permissions and data protection.

## 15. Audit: Proving Which Evidence Drove Decisions

To audit continuous authentication, audit events should show:

| Field | Meaning |
|---|---|
| Timestamp, correlation ID | Links request to session, JML event, and investigation |
| Subject/workload ID | Which user or process requested access |
| Application, resource, action, tenant scope | Resource and action under evaluation |
| Authentication context | Auth strength/age or context reference sufficient to prove policy compliance |
| Identity/lifecycle state/version | Which permission state was used in the decision |
| Risk/device signals | Which signals influenced the outcome; avoid logging raw sensitive details |
| Policy ID/version | Which rule applied |
| Decision, reason code | Allow, deny, step-up request, or revocation, with reason |
| Event/target confirmation | Which systems received and completed revocation events |

Example:

~~~json
{
  "timestamp": "2026-11-23T09:05:11Z",
  "event_type": "access_decision",
  "correlation_id": "req-c519",
  "subject_id": "usr-592",
  "session_ref": "session-hash-example",
  "application": "crm-api",
  "action": "customer.export",
  "resource_scope": "tenant-A",
  "lifecycle_version": 18,
  "authentication_age_seconds": 7500,
  "device_compliance": "unknown",
  "policy_id": "crm.customer.export",
  "policy_version": 8,
  "decision": "deny",
  "reason_code": "ROLE_REVOKED"
}
~~~

This is merely an illustrative structure, not a mandatory schema. **Do not log tokens or raw session identifiers if they can be abused.** Audits need integrity protection, synchronized clocks, read/modify controls, and suitable retention. A `lifecycle_version` field is only valuable if the app actually obtains it from a trusted source.

## 16. Testing and Operational Metrics

### Testing Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| C1 | Session unexpired, active user, right permissions, compliant device | Permit legitimate action |
| C2 | Analyst reads invoice in right tenant, no fresh auth level required | Allow, avoiding unnecessary MFA |
| C3 | Same analyst requests payment approval without approve role | Deny; step-up does not create new roles |
| C4 | Approver has rights yet session lacks MFA level or exceeds max auth age | Step-up or deny per policy |
| C5 | User just Moved, old token still holds previous role | Deny old permission within revocation SLA |
| C6 | Leaver user, IdP disabled yet app holds local session | Session/access path blocked within SLA |
| C7 | Token with API A audience sent to API B | Deny |
| C8 | Right role, wrong resource tenant/owner | Deny in backend |
| C9 | Device loses compliance mid-session | Re-evaluate and restrict sensitive actions |
| C10 | Risk engine lacks mandatory data | Do not silently allow; respond per policy |
| C11 | Mover event delayed, duplicated, or out of order | Do not re-grant old permissions; observable reconciliation/error |
| C12 | Workload retired yet token unexpired | Block access once status/revocation takes effect |
| C13 | Bot credential suspected leaked | Can revoke/rotate, audit, confirm API no longer allows |
| C14 | PDP/IdP temporarily loses connectivity | Fail closed on sensitive actions, avoid unintended access |

**Testing C5/C6 must invoke real endpoints in an authorized environment**, using prepared test tokens/sessions; checking IdP groups or SCIM "sent" status alone does not prove permissions ceased working at the API.

### Metrics to Measure

| Metric | How to Measure | Purpose |
|---|---|---|
| **Revocation latency** | From Mover/Leaver/revoke effective time until rights are unusable at target APIs/apps | Measures gaps from tokens, events, and provisioning; track p95/p99 |
| **Session-risk response time** | From confirmed risk alert until session/action is constrained | Measures response speed when conditions shift |
| **Step-up success/failure/abandonment** | Rate at which users complete or abandon step-up by action type | Surfaces UX friction, integration bugs, or MFA fatigue |
| **False deny/false challenge** | Denials or extra prompts confirmed erroneous after investigation | Evaluates signal and policy quality |
| **Stale-signal exposure** | Count of requests or duration where policy used state past defined TTL | Detects caches, event lag, and out-of-sync sources |
| **JML propagation lag** | Time from source event until targets confirm receipt/application | Pinpoints bottlenecks in the pipeline |
| **Policy coverage** | Share of sensitive actions/resources enforcing AuthZ + appropriate context | Prevents enforcing only at login |
| **Orphaned sessions/credentials** | Count of active sessions, keys, and service accounts after subject/owner invalidation | Evaluates residual access |

Define clear measurement milestones, owners, and corrective actions when SLAs are breached. **MFA trigger counts** are not a direct measure of continuous authentication quality.

## 17. Scenario Exercise: Is a Session Still Trustworthy?

### Context

A company operates CRM and Finance systems with a shared IdP/SSO and SCIM for account sync. Employee An signs in at 08:00 with an MFA method meeting routine policy. Timeline:

1. **09:00:** An transfers from Support to Finance per HRIS; IdP updates new groups at 09:01.
2. **09:05:** CRM has not processed the SCIM Mover, while the CRM access token issued at 08:00 remains valid until 10:00.
3. **09:10:** An's device is marked **compliance = unknown** due to MDM disconnect.
4. **09:15:** An attempts to export 20,000 customer records in CRM with the old token.
5. **09:20:** An opens Finance and requests to read an invoice in the matching tenant.
6. **09:25:** An requests to approve a payment that An previously created.
7. **09:30:** The risk engine records anomalous requests from the CRM session; no conclusive proof of hijack yet.

### Questions

- A. For the three actions at 09:15, 09:20, and 09:25, choose allow/deny/step-up and explain based on permissions, session, and context.
- B. List at least three places that must sync or re-evaluate so old Support rights cannot continue working.
- C. If SCIM/MDM lags, how should the system handle missing signals to avoid opening sensitive access?
- D. What audit data helps distinguish a legitimate Mover, technical lag, and possible session hijacking?
- E. Propose two metrics and a test suite to prove improvements took effect.

### Suggested Answers

**A. Decisions by action:**

- **09:15 CRM export:** **deny** because old Support/export rights must be revoked on Mover, even though the token has not expired. Unknown device state and bulk export also require policy evaluation, though they are not the sole reason.
- **09:20 read invoice:** may **allow** if the Finance role is approved, invoice matches the tenant, and read policy allows the current session/device. If Finance requires a compliant device for this data, **deny or require remediation**—never assume unknown means compliant.
- **09:25 approve self-created payment:** **deny** per SoD, regardless of MFA strength. Step-up cannot resolve creator/approver conflicts.

**B. Sync/re-evaluation paths:** current group/permission status in IdP and IAM; actual permissions in CRM via SCIM/API; CRM sessions/tokens and API checkpoints; backend tenant/ownership data; check direct grants, local accounts, or secondary keys if any exist.

**C. Delayed signals:** record source and freshness; use current entitlement sources or appropriate blocking mechanisms for export, monitor SCIM errors/lag; fail closed on sensitive actions if mandatory conditions cannot be verified. Never implicitly allow from stale tokens or unknown device status.

**D. Audit:** Mover event and effective date, user/role/version state used, SCIM command/ack/error, token/session timestamps, subject, resource/action, device status and timestamp, risk signals, policy decision/reason code, correlation ID. Do not capture credentials or raw customer data in logs.

**E. Measurement/tests:** p95 revocation latency and rate of requests using old rights blocked after Mover; test old token at CRM, cross-tenant checks, missing MDM tests, SCIM error tests, and SoD-violating payment requests. Verify results **at real APIs**, not just IAM screens.

## 18. Implementation Checklist and Further Learning

### Checklist

- [ ] Can distinguish AuthN, AuthZ, continuous authentication, access evaluation, and step-up.
- [ ] IdP/SSO issues credentials with appropriate lifetimes, assurance levels, and constraints.
- [ ] APIs verify issuer, audience, expiration, and token type; enforce permissions by action/resource/tenant.
- [ ] Trusted signals exist for JML state, device, session, and risk; freshness and limits of each signal are known.
- [ ] Clear triggers exist to re-evaluate, step up, restrict actions, and revoke sessions.
- [ ] Post-Mover/Leaver permission changes reflect at critical access points within SLA.
- [ ] Understand limits of self-contained JWTs, refresh tokens, caches, local sessions, and async SCIM.
- [ ] When signals/policies are unavailable, sensitive access is not permitted by default.
- [ ] Workloads/service accounts have dedicated, managed identities, owners, scopes, lifecycles, and credentials.
- [ ] Change events verify sources, use versioning/idempotency, and reconcile dropped or out-of-order events.
- [ ] Audits capture evidence state, policy decisions, step-up, and revocations without exposing credentials.
- [ ] Revocation lag, step-up errors, false denies, and current-entitlement drift are measured.

### Terms to Remember

| Term | Explanation |
|---|---|
| **Continuous authentication** | Maintaining/re-evaluating identity and session trust over time, risk, and actions |
| **Adaptive/risk-based authentication** | Adjusting authentication requirements based on appropriate risk signals |
| **Step-up** | Requiring stronger or fresher authentication for a specific operation |
| **Continuous Access Evaluation (CAE)** | Re-evaluating access as state and signals change; capability varies by platform |
| **AuthN / AuthZ** | Subject authentication / authorizing actions on resources |
| **IdP / SSO / SCIM** | Centralized auth source / federated sign-in / user-group lifecycle synchronization |
| **RBAC / ABAC** | Role-based permissions / attribute- and context-based permissions |
| **PEP / PDP** | Policy enforcement / policy decision component |
| **Reauthentication** | Repeating identity proof during a session or after an event |
| **Revocation latency** | Delay until revoked permissions/sessions become unusable at access points |
| **Session/token freshness** | Freshness of session/token proof relative to an action's assurance requirements |

### References for Deeper Study

- **NIST SP 800-207 — Zero Trust Architecture:** making access decisions based on policies, contextual signals, and shifting trust levels.
- **NIST SP 800-63 — Digital Identity Guidelines:** concepts of identity proofing, authentication, session management, and reauthentication timing.
- **OpenID Connect Core:** federated authentication components, ID tokens, and claims regarding authentication method/time.
- **OAuth 2.0 and related security guidance:** access tokens, resource servers, sender constraints, and sound session management practices.
- **RFC 7643/RFC 7644 — SCIM:** data model and protocol for user/group sync across the lifecycle.
- **NIST SP 800-207A (for cloud-native applications) and OWASP API Security Top 10:** guidance on policy enforcement and reducing API authorization flaws.

**Key takeaway:** Continuous authentication prevents a system from assuming **one valid authentication remains valid forever for every action**. When roles, session status, devices, or risks change, policy must be able to re-evaluate and respond proportionately. Within the IAM lifecycle, its practical value shows up as **accurate access after Joiner, timely privilege reduction after Mover, and complete blocking of revoked paths after Leaver**.
