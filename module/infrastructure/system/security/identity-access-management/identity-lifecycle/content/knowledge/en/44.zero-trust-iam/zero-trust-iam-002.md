# Verify Explicitly — Explicit Verification in Zero Trust IAM

> **Chapter:** Zero Trust IAM  
> **Lesson:** Verify explicitly  
> **Scope:** Identity lifecycle management in IAM under **Joiner–Mover–Leaver (JML)**: identity proofing, account creation, permission granting, re-evaluation, and revocation when roles change. Content connects Identity Provider (IdP), Single Sign-On (SSO), SCIM, RBAC/ABAC, machine identities, auditing, and preventing residual access.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the **Verify explicitly** principle: access decisions must rely on current evidence and policy, not implicit trust from an internal network or a past login session.
2. Distinguish **initial identity proofing**, **authentication**, **authorization**, and **context/risk checks**.
3. Identify the signals that must be verified for a specific request: subject, identity/token, lifecycle state, resource, action, device, session, and risk level.
4. Sketch the decision flow across IdP, PEP, PDP, attribute sources, lifecycle management systems, and applications.
5. Handle Joiner, Mover, and Leaver scenarios when permissions, tokens, or account synchronization do not update simultaneously.
6. Propose how to test, log, and measure the effectiveness of explicit verification while minimizing privacy exposure and business disruption.

## 2. What Does Verify Explicitly Mean?

In Zero Trust, **Verify explicitly** can be understood as:

> When a subject requests to perform an action on a resource, the system must check appropriate evidence and apply policy before allowing it. The depth of verification corresponds to the sensitivity of the action, identity status, and current risk.

For example, employee Mai successfully signs in via SSO at 08:00 from a corporate machine. At 10:00, Mai requests to export customer data. The system must still ask:

- Is the token/session still valid, intended for this API, and issued by a trusted source?
- Is Mai's identity currently active, and is her employment/work relationship still valid?
- Does Mai have **data export permission**, or only permission to view records within her assigned scope?
- Does the data belong to the correct tenant, project, and sensitivity tier that Mai is allowed to access?
- Do the device, session authentication strength, and risk signals satisfy the policy for the **export** operation?
- Have Mai's permissions just changed due to a team transfer, contract termination, or emergency revocation?

A valid login establishes identity, but does not fully answer questions about **permission scope at the time of use**.

### Three Things This Principle Does Not Mean

| Misconception | Accurate Understanding |
|---|---|
| "Verify explicitly = enter password/MFA on every request." | Services **evaluate permit conditions at every necessary policy enforcement point**; users can reuse managed sessions and only need step-up for high-risk actions. |
| "Having a valid JWT means having permission." | A valid JWT confirms certain assertions from the issuer; the service must still check **audience, policy, resource, action, and current permission status**. |
| "Using VPN, internal network, or company device means trusted." | Network/device are **context signals**, not automatic generators of access rights. |

**Verify explicitly is a decision-making process grounded in multiple signals**, not increasing how often users must log in. An architecture may use per-request, per-session, risk-change-event, and step-up re-evaluation depending on policy; what matters is never letting stale evidence prolong unauthorized access.

## 3. What to Verify? The Six-Layer Model

An access decision can be expressed as:

**Decision = Policy(subject, authentication, resource, action, context, current lifecycle state)**

This formula is a mental model, not a standard API. The six layers are examined as follows.

| Layer to Verify | Question | Example Evidence Sources | Consequence if Skipped |
|---|---|---|---|
| **1. Subject identity** | Which person, app, or workload is calling? | Subject ID, IdP, workload identity, service certificate | User confusion, untraceable shared accounts |
| **2. Authentication/session proof** | Is the proof trustworthy, unexpired, and meant for the right system? | OIDC/SAML, access token, MFA, auth time, sender constraint | Accepting forged tokens, wrong-audience tokens, or hijacked sessions |
| **3. Lifecycle state** | Is the identity currently active, in which role, and still in a valid relationship? | HRIS, IAM system, IdP, JML events, current entitlement data | Movers/Leavers continue using stale permissions |
| **4. Resource and action** | What does the caller want to do on which exact resource? | Record owner, tenant, classification, read/write/approve rights | BOLA/IDOR, cross-tenant data export, out-of-duty operations |
| **5. Context and risk** | Are access conditions appropriate for the sensitivity? | Device trust level, sign-in pattern, anomaly indicators, time, connection source | High-risk actions occurring with weak evidence |
| **6. Policy and obligations** | Which rules decide allow/deny/step-up, and what follow-up conditions apply? | RBAC, ABAC, separation-of-duties policy, approvals, logging | Arbitrary per-service behavior, hard to audit |

Not every request needs to fetch all six layers from scratch. Much evidence can be pre-issued or cached under control. However, you must define **freshness, trustworthiness, lifetime, and invalidation** for each source—especially rapidly changing signals like user status or roles.

### Comparison of Verification Levels

| Action | Illustrative Minimum Evidence | Possible Additional Requirements |
|---|---|---|
| View general company announcements page | Valid session, active employee | No step-up needed under normal conditions |
| Read customer ticket | Valid session, support role, matching tenant and assigned ticket | Device meeting customer-data handling requirements |
| Export all customer records | Dedicated export role, approved data scope | Recent phishing-resistant MFA, approval, or volume cap |
| Approve payment | Finance approver role, separation of creator/approver | Step-up authentication and compliant device context |
| Deploy to production via CI/CD | Trusted workload identity, allowed repo/branch/environment | Artifact attestation, approvals, or provenance evidence per policy |

These conditions are educational examples. Real policies must be built from the organization's data classification, threat model, technical capabilities, and regulatory requirements.

## 4. Distinguishing Identity Verification Steps

### 4.1. Identity Proofing: Right Person from the Start

When a new employee is onboarded, the organization must confirm their identity, contract validity, and corresponding sponsor or manager. Verification rigor depends on risk and identity type: full-time staff, contractors, partners, and external users may have different flows.

**Evidence must be bound to a durable subject ID** to preserve history when emails, names, or departments change. Avoid using an email address as the sole key for all business operations: emails can change or be recycled. Verifying identity at entry establishes a more trustworthy foundation for future authentications, but does not replace runtime permission checks.

### 4.2. Authentication: Proving Who Is Using the Identity

The IdP can authenticate using passkeys, security keys, MFA, or supported mechanisms. Consider:

- Method and **authentication assurance level**, phishing resistance, and session hijacking risk.
- Time of authentication; sensitive operations may require re-authentication closer to the action.
- Whether the device or client meets conditions attached to the session policy.
- Whether the sign-in outcome is conveyed to the application via the right protocol, configuration, and trust relationship.

**MFA does not replace authorization**: a strongly authenticated user can still be forbidden from reading another tenant's records.

### 4.3. Authorization: Is This Action Permitted?

Authorization must bind to a **specific action and an actual resource**. Baseline roles (RBAC) define capability groups; attributes and relationships (ABAC, ownership/membership checks) restrict those capabilities by tenant, data region, record type, context, and time window.

For example, with the same finance_analyst role:

- Allowed to view invoices belonging to legal entity A that the user manages.
- Denied from reading invoices belonging to legal entity B.
- Denied from approving a payment, because the approve action is not part of analyst permissions.

Therefore, do not implement a single check "does the caller belong to the Finance group?" and reuse that result across every endpoint.

### 4.4. Continuous/Adaptive Evaluation: Detecting Changed Evidence

During an active session, state can change: a user is suspended, a device falls out of compliance, a role is revoked, or risk increases. The architecture needs **re-evaluation points** at appropriate decisions, based on events, token age, status lookups, introspection, or platform session-evaluation capabilities.

"Continuous" does not necessarily mean querying the IdP every millisecond. It is the capability to **not hold old trust indefinitely** and respond to risk at a speed matching business requirements.

## 5. Trust Chain and Decision Flow

In a Zero Trust architecture, the following components typically participate:

- **Lifecycle sources:** HRIS, contract management systems, assignment records, or workload registries; supply Joiner–Mover–Leaver events.
- **IAM/IdP:** maintains user status, authentication methods, groups, sessions, and governed attributes.
- **SCIM/API provisioning:** synchronizes users/groups/status to target applications; may process asynchronously.
- **Policy Enforcement Point (PEP):** intercepts requests or sessions to enforce decisions.
- **Policy Decision Point (PDP):** evaluates policy based on subject, resource, action, context, and attribute sources.
- **Policy Administrator (PA):** in the NIST architectural model, assists in establishing or terminating access connections/paths per policy decisions.
- **Application/Resource:** stores trusted attributes of the resource; enforces object-level checks when needed.
- **Telemetry/Audit:** captures access decisions and changes from lifecycle sources.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as User / Workload
    participant I as IdP / Workload IdP
    participant E as PEP (Gateway/API)
    participant D as PDP / Policy Engine
    participant A as Current Attributes & State
    participant R as Resource Service
    participant L as Audit

    U->>I: Obtain appropriate authentication/session proof
    I-->>U: Token or credential
    U->>E: Request action on resource
    E->>E: Verify credential, issuer, audience, expiry
    E->>D: Subject, action, resource, context
    D->>A: Fetch JML status, role, tenant, risk
    A-->>D: Attributes with freshness/trust source
    D-->>E: Allow / Deny / Step-up + obligations
    E->>L: Log policy decision
    alt Permitted and obligations met
        E->>R: Forward verified request
        R->>R: Check object/tenant for actual operation
        R-->>U: Permitted result
    else Denied or step-up required
        E-->>U: Deny or request step-up
    end
~~~

The diagram shows logical responsibilities; not every organization must run a standalone PDP service. A PDP may be embedded in the application, use a shared engine, or combine multiple layers. **A check at the gateway does not automatically protect record-level permissions**; the final service must verify the trusted resource attributes it uses.

### Questions an Evidence Lifecycle Must Answer

1. **Who issued it?** For example: an IdP with a trust agreement, an authorized HRIS, or a registered device management system.
2. **Who or what is the evidence about?** Subject ID, service principal, device ID, and resource ID must bind accurately.
3. **What does the evidence prove?** MFA proves an authentication event; a role expresses granted permission; an EDR status is a device signal; do not conflate claim scopes.
4. **Is it still fresh?** Did the role change? Is the device still compliant? Is the token unexpired while the account status has been locked?
5. **Can it be forged or tampered with?** Accept attributes only from trusted sources, verify signatures or transport channels; never take authorization decisions from client-populated JSON/HTTP headers.
6. **How to react when evidence is absent?** Sensitive operations must deny or request additional evidence per policy; never implicitly allow because a checking service errored.

## 6. Verify Explicitly in IdP, SSO, OIDC, SAML, and OAuth 2.0

### 6.1. SSO and IdP Authenticate Centrally, But Do Not Decide All Permissions

SSO reduces how often users enter credentials and helps enforce uniform authentication policies. However, an application still must control which users may view or modify **the application's resources**.

With OpenID Connect, an **ID token** describes the authentication event and user-related claims for the corresponding client. With OAuth 2.0, an **access token** is used to access a resource server within scope/audience bounds. Do not use an ID token as a default bearer access token for APIs. SAML assertions have their own semantics, typically used for federated login; applications must validate the corresponding assertion constraints.

### 6.2. How Should a Resource Server Verify an Access Token?

Specific checks depend on token type and protocol; for signed JWT access tokens, checks typically include:

1. **Signature and allowed algorithm:** use keys from the configured issuer; avoid unexpected algorithms or accepting unsigned tokens.
2. **Issuer (iss):** match the trusted issuer; do not arbitrarily read the issuer from a claim and trust it.
3. **Audience (aud):** token is intended for this exact receiving API/resource; reject tokens issued for other services.
4. **Time bounds (exp, nbf, iat where applicable):** token is unexpired and within valid bounds; clock skew tolerance is tightly configured.
5. **Token type and semantics:** verify whether the token is the access token type the API expects; check client, scope, and sender constraint where specified.
6. **Status and authorization:** check whether the user/workload is still active, effective permissions are still valid, and the current action/resource falls within policy.

If the access token is an **opaque token**, the resource server typically uses the corresponding verification/introspection mechanism rather than attempting to parse a JWT. A token with scope "invoice.read" does not mean all invoices may be read: tenant, owner, or authorized relationships must be checked.

**Critical limitation:** checking only signature and expiration does not guarantee immediate revocation. If a self-contained token is still unexpired, an API relying solely on stale claim data can allow revoked permissions. Mechanisms must be designed for fast-changing state sources: short-lived tokens, invalidating refresh tokens/sessions, introspection, sufficiently fresh session claims, event-driven revocation, or looking up current permissions on sensitive endpoints.

### 6.3. Verifying the "Token Holder" When Theft Is a Risk

An exposed bearer token can be used by an attacker until it expires or is revoked. For appropriate flows, consider **sender-constrained tokens** (such as mTLS or DPoP in supported models) so the token is bound to proof of key possession by the caller. This reduces replay risk, though it does not replace authorization policies, private key protection, time/audience checks, or lifecycle management.

## 7. Decision Policies: RBAC + ABAC + Context

A sound access policy has three clear traits: **clear inputs**, **clear outcomes**, and **clear behavior when evidence is missing**.

Suppose a CRM API has an action to export customer data. Descriptive policy:

~~~yaml
# Conceptual example, NOT a direct configuration for an IAM product.
policy_id: crm.customer.export
version: 3
request:
  subject: user-482
  resource: dataset-customer-01
  action: customer.export
requirements:
  identity:
    status: active
    employment_relation: valid
  authorization:
    required_role: crm_exporter
    subject_tenant_matches_resource: true
    approved_data_scope: true
  session:
    phishing_resistant_mfa: required
    max_authentication_age_minutes: 15
  device:
    compliance: required
  risk:
    max_risk_level: medium
  safeguards:
    export_approval: required
fallback:
  missing_required_signal: deny
  policy_evaluation_error: deny
outcomes:
  permit: allow
  additional_authentication_needed: step_up
  otherwise: deny
~~~

**Explanation:** a user with the crm_exporter role can still be denied when exporting data belonging to another tenant, if the account has become inactive, or if the device loses compliant status. "15 minutes", "medium", and the approval requirement are illustrative values only; there is no fixed safe threshold for every system.

### Evaluating Policy with an "Obligations" Mindset

A PDP may output:

- **Allow:** conditions are satisfied; the PEP enforces and still checks resource permissions at the appropriate layer.
- **Deny:** insufficient permissions, wrong tenant, disabled identity, or unmet mandatory conditions.
- **Step-up / challenge:** stronger MFA, re-authentication, or proof of additional conditions is required.
- **Require approval / constrained allow:** depending on architecture, may require approval or constrain the action before permitting.

In real deployments, many policy engines only return Permit/Deny/Indeterminate/NotApplicable, leaving the application to translate into step-up or approval workflows. Do not assume every PDP provides a built-in "step_up" API.

### Pseudocode for Request Handling in an API

~~~text
function readInvoice(request):
    token = validateAccessToken(
        request.authorization,
        trustedIssuer,
        expectedAudience = "invoice-api"
    )
    if token.invalid:
        return UNAUTHORIZED

    invoice = trustedDatabase.getInvoice(request.invoiceId)
    if invoice.notFound:
        return NOT_FOUND

    subject = identityStore.getCurrentState(token.subjectId)
    context = collectTrustedContext(request, token)

    decision = policy.evaluate(
        subject = subject,
        resource = invoice.authorizationAttributes,
        action = "invoice.read",
        context = context
    )

    audit(decision, subject.id, invoice.id, policy.version)

    if decision.requiresStepUp:
        return AUTHENTICATION_CHALLENGE
    if not decision.permit:
        return FORBIDDEN

    return invoice.toPermittedView(subject)
~~~

This is pseudocode illustrating responsibility order, not production code. The API also needs to handle data-source failures, control information leakage in error codes, permission-aware pagination/filtering, race conditions, and protected auditing. Resource and tenant must come from trusted backend sources, not user-asserted parameters.

## 8. How JML Changes Alter "Valid Evidence"

In identity lifecycle management, Verify explicitly is especially critical because **yesterday's valid permissions may no longer be valid today**.

### 8.1. Joiner: Verifying Before Granting Access

Scenario: Huy is a new contractor onboarded for a 30-day project.

1. An approved contract source records Huy, sponsor, start/end dates, and project scope.
2. IAM creates a dedicated subject ID, binds identity evidence, and requires appropriate authentication methods.
3. Groups are assigned by role/project, and application accounts are provisioned via SCIM or API with time-bound permissions.
4. When Huy accesses a document, policy checks: active account, valid contract, document belongs to the right project, action is permitted.
5. Before the start date, after the end date, or when scope changes, decisions shift to deny for actions outside current rights.

**What to avoid:** granting production access merely because an identity was successfully created in the IdP. Identity proofing and provisioning are initial steps in the trust chain, not a blanket pass.

### 8.2. Mover: Re-Verifying After a Role Transfer

Scenario: Ngoc transfers from Sales to Finance at 09:00, but a CRM access token was issued at 08:50 and expires at 10:50.

If the CRM API relies solely on the `role=sales` claim in the token, Ngoc could continue viewing Sales reports for nearly two hours despite no longer being authorized. To control this:

1. The source system emits a Mover event with effective timestamp and new role.
2. IAM recomputes **desired entitlements**, removes no-longer-needed Sales rights, and grants Finance rights upon approval.
3. Synchronize application groups/accounts; monitor target confirmations, errors, and retries.
4. Access control points apply the new state via session/token revocation or on-demand current-permission lookup. Have a temporary block mechanism for sensitive resources if sync has not completed.
5. Test both directions: Ngoc cannot view revoked Sales data, yet can use approved Finance resources.

The principle here is **not accumulating old and new permissions indefinitely**. Role transitions must be reflected at **request evaluation time**, not merely in an HR change record.

### 8.3. Leaver: Verifying Access Blocks After Departure

Scenario: A contractor's engagement ends at 18:00, yet application sessions, refresh tokens, and personal API keys remain.

Required steps:

- Set the identity status to unusable as of the effective time, blocking new sign-ins.
- Terminate IdP sessions and application sessions where supported by the platform; revoke refresh tokens or corresponding authorizations.
- Revoke permissions/groups and disable accounts in target applications via SCIM/API, especially applications bypassing SSO.
- Inventory and revoke API keys, PATs, SSH keys, secrets, or delegations created for that individual; migrate legitimate automations to organization-managed workload identities.
- Reconcile outcomes and test for residual access; if a target has not confirmed revocation, raise an alert and remediate by priority.
- Retain audit evidence per policy; blocking access does not mean immediately deleting all business data.

**Easily missed scenario:** the IdP disables the user, yet an offline API still accepts a self-contained JWT, or a SaaS account with a separate local password continues logging in. Revocation effectiveness must be evaluated **where data is actually accessed**.

### Evidence Matrix Across JML

| Signals to Update | Joiner | Mover | Leaver |
|---|---|---|---|
| Identity status | Created and active per effective date | Still active, but role/attributes change | Disabled/revoked per policy |
| Roles/scope | Initial least privilege | Remove old permissions, assign new permissions | Remove/disable delegated permissions |
| Sessions/tokens | Issued when requirements met | Invalidate old permissions within SLA | Block sessions/refresh tokens, bound residual access tokens |
| Target applications | Provision with confirmation | Sync and reconcile changes | Deprovision and confirm each target |
| Runtime checkpoints | Check contract and scope | Check current permissions | Deny based on revoked state |
| Audit | Who approved creation/rights | Who requested, which rights changed | When access was blocked on each system |

## 9. Verify Explicitly for Service Accounts and Workload Identities

Identities are not only human. Servers, pods, CI/CD pipelines, background jobs, and API clients also require explicit verification.

A **service-to-service** request must verify:

- **Workload identity:** how the workload was issued its identity, which cluster/namespace/project it belongs to; platform-based federation, short-lived identity, or mTLS may apply.
- **Actual workload binding:** was the credential issued for the right workload and target audience; are environment or caller-source conditions met?
- **Permissions:** which specific endpoint of service B can service A call, with what action and data scope; avoid shared admin rights.
- **Lifecycle:** is the workload still legitimately deployed, does the service account have an owner, do credentials have expiration/rotation, and are they revoked upon decommissioning?
- **Logging:** logs capture service principal ID and correlation ID for accountability, without containing secrets.

Deployment pipeline example:

~~~text
Git repository -> CI runner -> workload identity federation
                                  |
                                  v
                         short-lived credential
                                  |
                                  v
                    Deployment API / policy check
                    - allowed repo and branch?
                    - production environment?
                    - sufficient artifact evidence?
                    - workflow/job still authorized?
                    - approval required?
                                  |
                           allow or deny
~~~

A single admin-privileged API key shared across all pipelines creates a long-lived "implicit trust point" that is hard to revoke. If long-lived secrets cannot yet be eliminated, narrow their scope, separate environments, store them in a secret manager, rotate them, and alert on anomalous usage.

**Internal networks/mTLS help verify connections and reduce lateral movement**, but do not automatically grant business permissions. An authenticated service can still be denied when requesting data for another tenant.

## 10. Freshness, Caching, and When Re-Verification Must Occur

Explicit verification depends not only on a signal's *value* but also *when that signal remains trustworthy*.

| Evidence Type | Typical Rate of Change | Freshness Management Strategy |
|---|---|---|
| Subject ID, trusted issuing system | Rarely changes | Protect mappings and identifier locks; never arbitrarily reuse IDs |
| Active/inactive status, roles, contract status | Can change immediately on JML | Update events, status checks, version/revocation, or risk-appropriate short cache |
| Access token | Has issued/expiration timestamps | Verify expiration, audience, revoke where supported; cap age by sensitivity |
| Authentication strength/MFA | Tied to auth session | Use timestamp/assurance level from trusted source; step-up when needed |
| Device status and risk signals | Can change rapidly | Time-bounded signals, update mechanisms, and policies for missing data |
| Resource/tenant/ownership attributes | Changes per business operations | Read from authoritative source near decision time; avoid client-supplied data |

### Example of a Revocation Gap

- 09:00 — HRIS emits event that Ngoc changed roles; Sales permissions are revoked.
- 09:01 — IdP updates new groups.
- 09:02 — CRM application has not yet received SCIM update.
- 09:10 — Ngoc calls CRM API with a token issued before 09:00.
- 10:00 — Old token finally expires.

**The outcome depends on design:** if CRM only checks signature and old claims, the 09:10 request may be permitted. If CRM checks current permissions via a sufficiently fresh source or has executed appropriate session/token revocation, the request will be denied.

There is no single TTL suitable for all systems. When choosing cache and token lifetimes, consider:

1. Revocation SLA based on resource sensitivity and user risk.
2. Event propagation latency from JML sources to targets.
3. Reliability/availability of attribute sources and the PDP.
4. Performance, load capacity, and tolerance for disruption.
5. Risk of using cached decisions after permissions change.

### When the PDP or IdP Is Unavailable

Do not turn infrastructure failures into default permissions. Define explicit modes:

- For sensitive transactions: **fail closed** or require heightened verification.
- For low-risk operations: consider using unexpired cached decisions with very narrow scope, if architecture/policy permits.
- For missing mandatory signals: return an appropriate error, log, and alert instead of filling in "trusted."
- For emergency operational needs: use a controlled **break-glass** path with time limits, an owner, strong authentication, and dedicated auditing.

These modes must be tested with real failure scenarios, not just left in design documents.

## 11. Privacy, User Experience, and Evidence Protection

Verify explicitly does not authorize unlimited collection of user data. The goal is **sufficient and relevant** evidence for the access decision.

- **Data minimization:** use only attributes needed for policy; avoid collecting precise location if network/device conditions suffice.
- **Purpose limitation:** protect health, location, and behavioral information under applicable regulations; do not turn access telemetry into purposeless personal surveillance.
- **Secret protection:** never log passwords, bearer tokens, private keys, recovery codes, or raw customer data.
- **Explainable decisions:** store reason codes, policy ID/version, and correlation IDs for incident investigation; avoid leaking sensitive details to clients.
- **Reasonable experience:** step-up according to sensitivity and risk state; avoid causing MFA fatigue with repeated unjustified prompts.
- **Support and recovery channels:** when device signals fail or users change devices, provide a verified, controlled, and audited recovery workflow.

## 12. Testing Verify Explicitly with Observable Scenarios

A satisfactory test does not merely see an API return 200; it proves **evidence, policy, and outcome** match the scenario.

| ID | Test Scenario | Expected Outcome |
|---|---|---|
| T1 | Access token issued for API A used to call API B | **Deny** due to wrong audience |
| T2 | Valid token, but user lacks invoice.read permission | **Deny** |
| T3 | Correct role, wrong invoice tenant | **Deny** and do not leak other tenant's data |
| T4 | User transfers role, yet token still contains old role | **Deny** old permission within design SLA |
| T5 | Leaver user still holds refresh token or local account | Cannot sign in/exchange tokens or continue accessing resources past required revocation time |
| T6 | Active user accesses sensitive action with insufficient MFA strength | **Step-up** or **Deny** per policy |
| T7 | Workload has valid identity, yet calls out-of-scope resource | **Deny** |
| T8 | PDP loses connectivity on customer data export request | **Deny**/fail closed per design |
| T9 | SCIM fails while removing permissions on target application | Alert, retry, and reconciliation; do not mark revocation complete until confirmed |
| T10 | Valid request, trusted source, matching role and tenant, compliant context | **Allow**, log audit per policy |

When testing T4/T5, verify **at the target application** and measure the time from the change event until the permission is truly unusable. Checking only the "disabled" status in a user table does not prove successful revocation.

### Illustrative Audit Record

~~~json
{
  "timestamp": "2026-11-23T09:10:15Z",
  "event_type": "authorization_decision",
  "subject_id": "usr-482",
  "subject_lifecycle_version": 28,
  "resource_type": "invoice",
  "resource_id": "inv-2048",
  "action": "invoice.read",
  "decision": "deny",
  "reason_code": "ROLE_REVOKED",
  "policy_id": "finance.invoice.read",
  "policy_version": 7,
  "correlation_id": "req-a174"
}
~~~

This is an audit design pattern, not a mandatory schema. Lifecycle version and policy version help trace **which state a decision relied upon**. If storing detailed attributes, enforce read access controls, integrity, retention, and personal data protection requirements.

### Operational Metrics to Track

- **Revocation latency:** from Mover/Leaver event until sensitive APIs and applications deny old permissions; track p95/p99 and SLA breaches.
- **Policy coverage:** percentage of sensitive endpoints/actions performing proper action + resource + subject + context checks.
- **Authentication assurance coverage:** percentage of high-risk operations verifying required authentication strength/step-up.
- **Provisioning correctness:** drift between desired and actual entitlements, count of SCIM failures or unconfirmed targets.
- **Orphaned identities:** users, service accounts, local accounts, and keys lacking an owner or valid relationship.
- **Quality of decisions:** false deny errors, policy failure counts, sessions still using old rights after changes; balance security and experience.
- **Auditability:** percentage of decisions recording sufficient subject/resource/action, policy version, reason code, and correlation ID for investigation.

These metrics should have owners, alert thresholds, remediation actions, and review cycles. High SSO adoption alone says nothing about runtime authorization correctness.

## 13. Practical Exercise: Does an Access Decision Have Sufficient Evidence?

**Context**

A company operates three applications: CRM, Finance, and Data Lake. All users sign in through an IdP; SCIM syncs users/groups. Employee Linh transfers from Support to Finance at 14:00. At 14:15, Linh uses a personal device to perform two actions:

- **A:** view an invoice belonging to the Finance team's tenant, requiring read permission only.
- **B:** export 50,000 customer records from the former Support team's CRM.

System observations: CRM access token issued at 13:55 is still valid; IdP groups updated at 14:01; CRM SCIM is failing; device compliance is **unknown**; the SSO session was authenticated with password and a second factor, but lacks proof of meeting the policy for export.

**Tasks**

1. Identify which signals are trustworthy and which are stale or insufficient for A and B.
2. Propose decisions for A and B; list additional data that must be checked.
3. Design at least three tests to confirm old Support permissions can no longer be used.
4. Explain how to handle continued SCIM failures without losing auditability.
5. Propose two metrics to evaluate the effectiveness of the remediation.

**Suggested Solution**

- **A:** Cannot automatically allow solely because Linh is in the Finance group. Must verify action, invoice belonging to the correct tenant, effective permissions already active, and device requirements for Finance data. If the invoice-read policy requires a compliant device and status is unknown, deny or require remediation/additional verification. If policy does not require that signal and other conditions pass, allow.
- **B:** An unexpired old token does not prove current Support permissions. Export is sensitive and CRM permissions were revoked under Mover; the proper outcome is **deny**. Missing device compliance and export authentication assurance are also reasons not to allow.
- **Tests:** use the old CRM token to call export, call read on an old Support ticket, test the old refresh token, check a target local account if one exists and measure each request outcome; test IdP/SCIM/PDP unavailable scenarios.
- **Remediation:** block old permissions at PEP/PDP using current state or revocation mechanisms, alert on SCIM errors, apply controlled retries, reconcile, and record when targets confirm.
- **Measurement:** p95 revocation latency and count of requests permitted against policy after Mover; optionally add count of apps lagging in permission updates and overdue exceptions.

## 14. Design Checklist and Further Reading

### Checklist

- [ ] Trusted authoritative sources exist for **subject ID**, identity status, and JML effective times.
- [ ] Verify token/credential type, issuer, audience, signature or introspection mechanism, and expiration.
- [ ] Do not treat SSO/MFA, internal network, or an unexpired JWT as a complete authorization decision.
- [ ] Every sensitive operation is evaluated by **subject + action + resource + context**.
- [ ] Tenant/owner/classification attributes are fetched from trusted backend sources, avoiding client-supplied values.
- [ ] RBAC is combined with attribute and relationship checks where needed, with default deny.
- [ ] Re-evaluation mechanisms exist when Mover/Leaver, device status, session, or permissions change.
- [ ] SCIM latency, caches, access token lifetimes, and emergency revocation paths are understood and monitored.
- [ ] Workloads/service accounts have dedicated identities, narrow scopes, owners, credentials, and clear lifecycles.
- [ ] Decisions are auditable and tests cover residual access, cross-tenant access, and missing signals.
- [ ] Risk-based step-up is designed and data/credentials are protected in logs.

### Key Terms

| Term | Meaning Used in This Lesson |
|---|---|
| **Verify explicitly** | Evaluating appropriate evidence and policy before permitting access |
| **Identity proofing** | Verifying the claimed subject during identity establishment |
| **AuthN / AuthZ** | Authenticating the subject / authorizing actions on resources |
| **IdP / SSO** | Identity authentication system / federated sign-in capability |
| **SCIM** | Standard for synchronizing accounts, attributes, and groups across systems |
| **RBAC / ABAC** | Role-based permissions / request-attribute-based permissions |
| **PEP / PDP / PA** | Enforcement / evaluation / access-path administration points in policy architecture |
| **Step-up authentication** | Requiring stronger or fresher authentication proof before an action |
| **JML** | Joiner–Mover–Leaver: onboarding, role change, offboarding |
| **Residual access** | Permissions, sessions, or credentials remaining usable after authorization ends |
| **Workload identity** | Identity of an automated service, process, or execution environment |

### Conceptual References

- **NIST SP 800-207 — Zero Trust Architecture:** principles for eliminating implicit trust, enforcement/control points, and policy-driven decisions.
- **NIST SP 800-63 — Digital Identity Guidelines:** concepts of identity proofing, authentication, and lifecycle management of identity/authentication credentials.
- **RFC 7643 and RFC 7644 — SCIM:** resource model and protocol for user/group management.
- **OpenID Connect Core and OAuth 2.0:** distinguishing login proofs, tokens, and audiences; read additional token security guidance for specific deployment models.
- **OWASP API Security Top 10:** reference for authorization flaws, especially object-level and function-level checks.

**Key takeaway:** "Verify explicitly" does not simply ask "have they logged in?"—it asks **"at this moment, with this identity and current evidence, is this action on this resource permitted?"** The answer must change promptly when a subject joins, changes roles, leaves, or when access risk shifts.
