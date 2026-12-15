# Assume Breach — Designing IAM Assuming Compromise

> **Chapter:** Zero Trust IAM  
> **Lesson:** Assume breach  
> **Module Scope:** Identity and access lifecycle management in IAM under **Joiner–Mover–Leaver (JML)**, from verification, account creation, and provisioning to reviews, role transfers, and revocation. This lesson connects IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access.

## 1. Learning Objectives

After studying this lesson, learners can:

1. Explain **Assume breach** as a Zero Trust design and operational principle, rather than a conclusion that a system is definitely under attack.
2. Analyze the impact when an **identity, SSO session, access token, workload credential, or device** is compromised.
3. Design controls that prevent an attacker from using one identity for lateral movement, privilege escalation, and widespread access to other resources.
4. Apply IAM controls across **Joiner–Mover–Leaver**, including residual access, orphaned accounts, and still-valid tokens after revocation.
5. Outline a **detect → verify incident → contain → revoke → recover → improve** workflow with audit evidence and timelines.
6. Propose tests and metrics to prove the ability to limit **blast radius** and shorten how long an attacker can use a compromised identity.

## 2. Understanding the Assume Breach Principle Correctly

Zero Trust is commonly described through three mutually reinforcing orientations:

- **Verify explicitly:** verify appropriate evidence and policy upon access.
- **Use least privilege access:** grant the narrowest permissions sufficient for the job, constrained by action, resource, scope, and time.
- **Assume breach:** design as though one or more components may be bypassed, thereby **reducing impact scope, impeding lateral movement, detecting anomalies, and supporting recovery**.

Assume breach does not claim every user is malicious or every request must be rejected. It is a damage-containment mindset: **if one trusted link has failed, what defensive layers remain?**

For example: employee Phuong has signed in via the IdP, with MFA and a valid access token. If Phuong's browser or device is compromised, an attacker can exploit the already authenticated session. No single signal guarantees all subsequent requests come from Phuong. Sound IAM design must restrict what that session can do, detect anomalous behavior, and allow disabling access when risk evidence appears.

### Assumption Differs from Incident Detection

| Concept | Meaning | Operational Question |
|---|---|---|
| **Assume breach** | Assume loss of one or more protective layers during design | If an employee's token is stolen, what can it access? |
| **Threat modeling** | Model assets, attack paths, and controls | Which path lets a Support account reach Finance data? |
| **Detection** | Find real signals that may reflect anomalous behavior | Why did a service account start calling an API it never called before? |
| **Incident response** | Investigate, contain, handle, and recover from a suspected/confirmed incident | Which sessions/keys must be revoked and how do we prove they are blocked? |
| **Business continuity** | Maintain or restore essential operations under degraded conditions | If IdP/PDP fails during containment, does the workflow stay safe? |

The goal is not achieving "unbreachable" systems, but **avoiding reliance on any single point of trust** and reducing the chance a localized incident becomes widespread.

## 3. Identity Is an Exploitable Asset

In modern environments, many kinds of proof can represent an identity:

| Compromisable Artifact | Illustrative Scenario | Risk to IAM |
|---|---|---|
| **Passwords/auth factors** | Leaked credentials, phishing authentication, abused account recovery | Unauthorized sign-in, session takeover |
| **Browser/SSO session** | Hijacked cookie or application session | Continued access without repeating initial sign-in |
| **OAuth access/refresh tokens** | Token leaked via configs, logs, or device | Calling APIs with subject's rights; refresh tokens can extend access |
| **Privileged internal account** | Admin workstation or credentials compromised | Altering permissions, disabling controls, accessing multiple systems |
| **Service account/workload identity** | Pipeline secret exposed, workload run in untrusted environment | Large-scale automated access, hard to distinguish from legitimate jobs |
| **API keys, PATs, SSH keys, certs** | Long-lived unrotated credentials | Access paths bypassing human SSO sessions or MFA |
| **Third-party/partner identity** | Partner breached while access remains open | Crossing organizational boundaries through an authorized connection |

**Successful authentication does not prove a machine or session stays safe forever.** Conversely, a single anomalous request does not yet prove a breach with certainty. Combine evidence, risk classification, and verification procedures before taking proportionate action.

### An Attacker's Capability Depends on Effective Permissions

Suppose an account holds:

- Permission to read tickets in tenant A;
- Permission to export customer data across all tenants from a six-month-old exception;
- Production cloud admin rights from helping with an earlier incident;
- Permission to mint tokens for a shared service account.

When that account's session is hijacked, the "blast radius" is no longer just tenant A's tickets. **Residual permissions and indirect escalation paths** can open other data and systems.

Hence Assume breach asks: **If an identity loses control, which direct permissions, inherited permissions, sessions, and delegations will let the incident spread?**

## 4. Modeling Attack Paths to Limit Impact Scope

An illustrative incident chain:

1. An attacker obtains a Support employee account's session.
2. Uses the session to call legitimate APIs and view data within current scope.
3. Discovers an old permission allowing broad data export or membership in an administrative group.
4. Uses that permission to obtain additional credentials or access other systems.
5. Creates new permissions, a new service principal, or a long-lived token to maintain persistence.
6. Runs anomalous queries, alters data, or exfiltrates data outside work scope.

The lesson to draw is **breaking the chain at multiple points**, rather than relying solely on login checks at step 1.

| Risk Stage | Appropriate Identity/Access Controls | Observable Evidence |
|---|---|---|
| Session hijacked | Phishing-resistant auth, session protection, managed devices, anomalous session detection | Session/token usage deviating from habits, new auth or device risk |
| Using existing permissions | Narrow scope, action/resource/tenant checks in API, data export limits | Access decisions, request volume, resources accessed |
| Expanding to other apps | Per-app permission segmentation, token audience, connection and tenant limits | Cross-app access, token audience mismatch, denied attempts |
| Privilege escalation | JIT/PAM, SoD, approval workflows, separate admin identities | Role grants, elevations, API key creation, IAM policy edits |
| Persistence | Token/key/service account lifecycle governance, orphaned principal detection | Newly minted tokens, credential rotation, owner changes |
| Evasion/continued abuse | Independent logs, protected log edit/delete rights, anomaly monitoring | Log gaps, monitoring config changes, spikes in denials |

**Lateral movement** in IAM does not happen only between servers. An account with permissions spanning SaaS, cloud, repositories, and APIs can traverse systems via federated rights, delegations, or credentials. Every boundary must enforce its own access conditions and auditability.

## 5. Layered Architecture: Losing One Layer Leaves Others

~~~mermaid
flowchart LR
    A["User / workload"] --> B["IdP auth, MFA, workload identity"]
    B --> C["Session / token bounded by audience and TTL"]
    C --> D["PEP: Gateway / API / Proxy"]
    D --> E{"PDP: subject + action + resource + context"}
    E -->|"Allow"| F["Application layer: tenant, ownership, SoD"]
    E -->|"Deny / step-up"| X["Deny / require additional proof"]
    F --> G["Segmented data and services"]
    F -->|"Insufficient rights"| X
    H["JML / HR / contracts / IdP / SCIM"] --> E
    H --> C
    I["Session, device, workload risk"] --> E
    D --> L["Audit / detection"]
    E --> L
    F --> L
    L --> M["Incident response / revoke / containment"]
    M --> H
    M --> C
    M --> D
~~~

Layers carry distinct roles:

- **IdP/SSO** governs authentication; success at the IdP does not automatically allow every application operation.
- **Access tokens** supply scope or permission assertions issued by the issuer; the API still needs to verify signatures or introspection, issuer, audience, expiration, and resource policies.
- **PEP/PDP** evaluates access decision conditions; the backend still must enforce permissions at the actual data layer when the gateway lacks full attributes.
- **JML and SCIM lifecycles** update accounts/permissions; synchronization latency and failures must be handled.
- **Telemetry and incident response** identify ongoing access, support containment decisions, and verify revocation.

NIST SP 800-207 describes Policy Enforcement Point (PEP), Policy Decision Point (PDP), and Policy Administrator (PA) roles in Zero Trust architectures. Deployment placement can vary: the PDP may be centralized or embedded in services; an application may have multiple complementary enforcement points.

### Four Boundaries to Verify Independently

1. **Identity boundary:** who is the subject, are they still active, who is accountable?
2. **Session and application boundary:** which API is this credential for, and what are the token's scope and age?
3. **Resource boundary:** which action on which tenant, project, record, or dataset?
4. **Privilege and administration boundary:** who can alter IAM policies, mint credentials, or disable logging?

If an employee can read legitimate tickets yet cannot call an export API outside their tenant, an incident can be contained within a smaller scope. If that employee also holds rights to edit IAM policies and turn off logging, those boundaries have been erased.

## 6. IAM Techniques to Limit Blast Radius

### 6.1. Least Privilege Must Be Measured on Effective Permissions

Separate **roles**, **permissions**, **resource scope**, and **duration**. An identity may carry a `support_agent` role yet still inherit admin rights from an old group. Calculating **effective permissions** must examine:

- Direct grants and inherited groups/roles;
- Resource policies or delegations;
- Permissions across IdP, SaaS, cloud, databases, and local apps;
- Active temporary/JIT permissions;
- Tokens/sessions issued before a role change.

Constrain via **need-to-know**, **Separation of Duties (SoD)**, and **time-bound access** to reduce a credential's value if stolen. For privileged operations, prefer Just-in-Time (JIT), Just-Enough-Administration (JEA), and Privileged Access Management (PAM) where supported by systems.

### 6.2. Segmenting by Resource and Action

The same `finance_analyst` account should not read invoices across all legal entities. Policies must constrain tenant, business unit, sensitive data, and specific actions.

~~~text
ALLOW invoice.read IF
    subject.status == active
    AND subject.hasRole("finance_analyst")
    AND subject.tenantId == resource.tenantId
    AND resource.businessUnit IN subject.approvedBusinessUnits
    AND context.meetsRequiredAssurance
ELSE DENY

ALLOW payment.approve IF
    subject.status == active
    AND subject.hasRole("finance_approver")
    AND subject.id != resource.createdBy
    AND subject.tenantId == resource.tenantId
    AND context.stepUpSatisfied
ELSE DENY
~~~

This is pseudocode describing policy decisions, not deployment configuration. Attributes like `resource.tenantId` and `createdBy` must come from **trusted backend sources**, not client-asserted headers. If an analyst account is compromised, these constraints still block many out-of-scope actions even when initial sign-in was valid.

### 6.3. Separating Administrative and Daily Work Identities

An engineer may need a daily work account to read documentation and a separate administrative account/session for production operations. Reduce permissions in the everyday environment so a browser or email compromise does not immediately become admin privilege.

For elevated rights:

- Elevate only with an approved ticket/justification and duration.
- Restrict specific actions and resources instead of granting "all cloud admin."
- Require appropriate step-up authentication, device compliance checks, and SoD.
- Log elevations, sensitive operations, and termination timestamps.
- Provide emergency revocation and test with already-elevated sessions/tokens.

**Break-glass** is reserved for emergencies where normal paths are unavailable, requiring protected credentials, designated owners, dedicated auditing, and review. Never turn break-glass into a daily-use account.

### 6.4. Network and Device Boundaries Are Complementary Layers

Segmentation, mTLS, service meshes, and endpoint protection reduce incident pathways. However, an authenticated service inside the same cluster can still call an API for the wrong tenant if authorization is missing. **An internal network is not a data license**; a compliant device does not automatically carry admin rights.

## 7. Assume Breach Across the Joiner–Mover–Leaver Lifecycle

With weak lifecycle management, an incident can exploit **unverified identities, accumulated permissions, or residual post-departure access**.

| Stage | Risk Assumption | Proactive Measures | Verification Signals |
|---|---|---|---|
| **Joiner** | New account created for wrong person/unclear owner; overly broad initial rights | Verify identity and contract; grant baseline least privilege; MFA; contractor expiry; exception approval | Joiner source, subject ID, owner, effective time, initial permissions |
| **Mover** | Old rights retained after transfer, old tokens still allowed to call APIs | Reconcile desired–actual, revoke old roles/grants, check tokens/sessions, enforce SoD | Before/after permission diff, app enforcement outcomes, revocation timestamps |
| **Leaver** | User disabled in IdP, yet local accounts, API keys, refresh tokens, or app rights remain | Revoke sessions/tokens, deprovision, rotate keys, transfer automation owners, reconcile target accounts | Elapsed time from Leaver until zero open access paths, unresolved errors |
| **Periodic review** | Orphaned rights, ownerless principals, non-expiring exceptions | Risk-based access reviews, review effective and unused permissions | Keep/revoke decisions, approver, completion evidence |

### 7.1. Joiner: Reducing Damage from Day One

A contractor on a 30-day contract needs a dedicated account, sponsor, end date, project scope, and access only to required tools. Avoid reusing a predecessor's account or granting "temporary" admin rights without an expiration date.

For new high-privilege accounts, strong identity verification, device checks, and multi-tier approvals may be needed depending on risk. Maintain a **stable subject ID** for traceability if emails or display names change.

### 7.2. Mover: When Overlapping Rights Commonly Occur

Suppose Hoa transfers from Support to Finance at 09:00. The IdP removed the Support group at 09:01, yet the CRM app has not received the SCIM update, and an access token issued at 08:50 expires at 10:50.

If CRM relies entirely on role claims in the old token, Hoa can keep calling Support APIs during that interval. Under Assume breach, ask not only "was a SCIM request sent?", but also:

- **Until when can old permissions still be used?**
- Can they be blocked immediately via session updates, policy versions, current-permission checks, or other controls?
- Are there secondary paths via direct grants or personal API keys?
- If CRM SCIM fails, who receives alerts and resolves them?
- Which actions must be blocked immediately because they involve sensitive data?

An approved transition window may be valid, but must have **explicit scope, justification, and expiry**, with SoD controls.

### 7.3. Leaver: Revocation Must Be Confirmed at the Resource

A departing person may still hold:

- Unterminated SaaS or IdP sessions;
- Unexpired refresh tokens or access tokens;
- Separate local accounts not synced with the IdP;
- Personally created API keys/PATs/SSH keys or certificates;
- File shares, delegations, cloud roles, or approval permissions;
- Automated scripts running under shared service accounts.

The process must **block new logins, handle sessions and credentials, disable permissions in every app, revoke or transfer legitimate automations**, reconcile targets, and test for residual rights. If records must be retained for legal/business reasons, follow data retention policies instead of wiping all traces.

**A permission revoked in the admin console does not mean every request is immediately blocked.** Under Assume breach, that exact gap is a risk window to measure and mitigate.

## 8. Sessions and Tokens: When Previously Valid Evidence Can Be Abused

### 8.1. Distinguishing Three Common Artifacts

| Artifact | Typical Purpose | Key Concerns When Exposed |
|---|---|---|
| **ID token (OIDC)** | Provides authentication claims to the client | Do not use by default instead of an access token to call APIs |
| **OAuth 2.0 access token** | Lets resource server evaluate API access per audience/scope | Exposed bearer tokens can be misused; API must validate and enforce AuthZ |
| **Refresh token** | Requests new access tokens within corresponding session/grant | If hijacked and unrevoked, extends ability to mint fresh access tokens |

Self-contained JWT access tokens may be accepted until expiration if the API checks only signature and time. **Disabling a user in the IdP does not automatically invalidate all issued access tokens.** Revocation capability depends on design: introspection, revoked-session lists, token versions/claim ages, permission-change events, or looking up current status at critical resources.

### 8.2. Limiting Risk When Tokens Are Stolen

Apply combinations suited to the trust model:

1. **Bound age and scope:** keep access token lifetimes appropriate, audience and scope narrow, avoiding tokens accepted across every API.
2. **Protect tokens:** avoid storing in logs, URLs, source code, or unprotected local storage; use storage mechanisms suited to the client type.
3. **Sender constraints where appropriate:** techniques like mTLS or DPoP can bind tokens to key holders, reducing replay risk for stolen bearer tokens; keys must be protected.
4. **Session management:** detect anomalous sessions, revoke refresh tokens, terminate app/IdP sessions, and re-authenticate for sensitive operations.
5. **Evaluate permissions at the API:** verify active subject, action, resource, tenant, and context; never treat an access token as a system-wide license.
6. **Event response:** when roles change or risks emerge, propagate revocation rapidly enough to critical PEPs.

**Phishing-resistant MFA reduces account takeover risk**, yet cannot cure every scenario of an already hijacked session or leaked API key. Additional layers remain necessary.

### 8.3. An API Request With a Valid Token Must Still Be Denied

~~~http
GET /api/customers/customer-901
Authorization: Bearer <access-token>
~~~

The service may confirm the token was issued by a trusted issuer, is unexpired, and matches the audience. However, record `customer-901` belongs to tenant B while the subject only holds rights for tenant A. The right outcome is **deny** even though all token validation checks succeeded.

This limits risk even if a tenant A user's token leaks. If the API trusts a tenant from a query parameter without checking effective permissions, an attacker can cross data boundaries.

## 9. Service Accounts and Machine Permissions: Another Entry Path

Machines and workloads are also identities: CI runners, service-to-service APIs, Kubernetes workloads, scheduled jobs, bots, partner apps. Because they lack interactive human logins, detection and revocation must rely on owners, scope, and telemetry.

### Design Principles

- **One workload, one clear identity:** avoid sharing admin API keys across services, teams, and environments.
- **Purpose-bound permissions:** a reporting job only reads designated datasets and cannot create/delete principals or alter IAM policies.
- **Short-lived credentials:** prefer workload identity/federation or short-lived credentials where platforms support them; store and rotate secrets properly if unavoidable.
- **Separate deployment from runtime rights:** deployment pipeline credentials should not be available inside production running apps.
- **Boundary constraints:** audience, namespace/project, environment, approved repository/branch, or appropriate workload attestation.
- **Lifecycle:** assign owner, justification, review date; revoke when the app is decommissioned, the owner changes, or a key is suspected exposed.
- **Audit and alerting:** monitor new principals, never-before-used actions, privilege escalations, or calls to unexpected resources.

### Scenario: A Shared API Key

Three ETL jobs share the `svc-admin` key with read/write permissions across every bucket. If one job is compromised, an attacker can access data belonging to the other jobs, and logs make it hard to trace which job originated requests because they share a principal.

Improved design:

~~~text
etl-customer-A:
  identity = workload-etl-customer-A
  allowed = object.read[tenant-A/import/]
  allowed = object.write[tenant-A/processed/]
  denied  = iam.modify, object.delete[all]

etl-finance-B:
  identity = workload-etl-finance-B
  allowed = object.read[tenant-B/finance-input/]
  denied  = tenant-A/*, iam.modify
~~~

These examples are conceptual permission descriptions. Verification must compute **effective permissions** on the real platform, including inherited rights and resource policies. During incident response, only the affected job's principal can be disabled without disrupting unrelated systems sharing a key.

## 10. Detecting Compromises from IAM Signals

Detection must combine logs and events from **multiple places**, because an attacker may use valid credentials for unauthorized purposes.

| Telemetry Source | Notable Events | Must Distinguish |
|---|---|---|
| **IdP/SSO** | Anomalous sign-ins, MFA method enrollment/changes, account recovery, risky new sessions | Legitimate travel/device swap vs. account takeover |
| **IAM/PAM** | Admin role assignments, out-of-process privilege elevation, creating service principals or keys | Ticketed/approved changes vs. unattributed changes |
| **Apps/APIs** | Unusual exports, request spikes, tenant mismatches, frequent deny decisions | Scheduled report runs vs. out-of-baseline behavior |
| **SCIM/JML** | Leaver/Mover failing to update targets, permissions reappearing after revocation | Integration errors vs. unauthorized re-provisioning |
| **Cloud/CI/CD** | Workload calling new APIs, credential used outside its environment, role policy modified | Valid releases vs. unticketed activity |
| **Audit/security logging** | Disabling logs, altering log read/delete rights, telemetry gaps | Approved maintenance vs. activity concealment |

**Do not take extreme action based on a single weak signal.** For example, logging in from a new location might be due to a corporate VPN. For systems holding sensitive data, combined signals—such as a new session + MFA change + large export + API key creation—deserve higher priority.

### An Illustrative Audit Event

~~~json
{
  "timestamp": "2026-11-23T08:46:11Z",
  "event_type": "authorization_decision",
  "subject_id": "usr-248",
  "session_id_hash": "hash-only-example",
  "application": "crm-api",
  "resource_type": "customer_dataset",
  "resource_scope": "tenant-B",
  "action": "customer.export",
  "decision": "deny",
  "reason_code": "TENANT_SCOPE_MISMATCH",
  "policy_id": "crm.customer.export",
  "policy_version": 12,
  "risk_signals": ["new_device", "export_anomaly"],
  "correlation_id": "req-91e4"
}
~~~

This is an illustrative pattern, not a mandatory schema. **Never log bearer tokens, refresh tokens, passwords, private keys, or full customer data.** Session IDs should be handled appropriately for privacy and investigation needs, such as controlled hashing rather than storing plaintext. Protect audit integrity and restrict log edit/delete rights.

### From Alert to Decision

A concise handling flow:

1. The system receives an anomaly event and links it via correlation ID/subject ID.
2. Enrich signals: is the identity active, recent JML events, current permissions, which device/session/request source, valid ticket present?
3. Classify risk level and confidence; identify threatened resources and access paths.
4. Select playbook actions: require step-up, lock specific sessions/tokens, block actions, isolate workloads, or disable principal when warranted.
5. Monitor ongoing access; do not close an incident merely because a revoke command was dispatched successfully.

## 11. Identity Incident Response Under Assume Breach

The reference workflow below applies to a suspected identity compromise. Organizations must adapt it to regulations, severity, and available tooling.

### Phase 1 — Confirm and Scope

- Record alert, timestamp, subject, application, device/workload, resources, and behavioral indicators.
- Identify all **direct, inherited, delegated, and JIT** permissions and linked accounts of the identity.
- Locate active sessions, refresh tokens, API keys, PATs, SSH keys, and service principals the subject can control.
- Cross-check indicators against ticket history, JML changes, releases, or legitimate business activity.
- Preserve required evidence per procedure, restricting unauthorized access to investigation data.

### Phase 2 — Contain Access

Depending on risk and evidence, the responsible team can:

- Suspend/restrict the identity or suspected compromised session; require re-authentication via trusted channels.
- Revoke refresh tokens/sessions and apply blocking methods for still-valid access tokens where architecture supports it.
- Disable JIT elevations, admin rights, delegations, or anomalously added permissions.
- Revoke/rotate potentially exposed API keys and credentials; isolate workloads or integrations if needed.
- At APIs, tighten current-permission checks and block sensitive actions or specific resource scopes.
- Enforce network/device isolation via endpoint or infrastructure teams when incident severity requires it.

**A `disable user` command does not prove containment is complete.** Applications with local sessions or self-contained tokens may keep accepting requests. Confirm via tests at critical access points and real telemetry.

### Phase 3 — Eradicate Cause and Recover Under Control

- Remediate root cause per investigation: device, session, secret, account recovery mechanism, or IAM misconfiguration.
- Review role/grant/policy changes made during the incident window; remove backdoors like unfamiliar service principals or newly created keys.
- Reissue credentials when needed through trusted identity proofing; avoid restoring a session of uncertain safety.
- Restore only least-privilege rights needed for duties, with approvals and audit logs.
- Monitor post-recovery behavior for a duration matching incident severity.

### Phase 4 — Post-Incident Review

- Measure time to detect, time to contain, and how long unauthorized paths remained open.
- Identify which step in Joiner–Mover–Leaver, provisioning, API checks, or token management failed expectations.
- Update policies, session settings, alerts, playbooks, owners, permission scopes, and regression tests.
- Ensure evidence is preserved per policy; distinguish data that must be retained from sensitive data that need not be collected.

## 12. Illustrative Scenario: Stale Tokens and Residual Permissions After Mover

**Context:** Employee Minh transfers from Support to Finance at 09:00. Minh held permissions to read tenant A tickets and an unexpired old **customer.export** permission. Meanwhile, a CRM access token issued at 08:55 expires at 10:55.

### Simulated Timeline

| Time | Event | Risk or Control |
|---|---|---|
| 08:55 | CRM issues token for Minh's session | Token valid until 10:55 |
| 09:00 | HRIS emits Mover event | Support rights no longer justified after effective time |
| 09:02 | IdP removes Support group, adds Finance | IdP group changed, yet does not auto-invalidate all old tokens |
| 09:03 | SCIM updates Finance successfully; CRM errors out | Risk that old roles remain in CRM |
| 09:30 | System detects bulk export request using old token | Context and current permissions must be checked |
| 09:31 | PDP/API checks new roles and blocks CRM export | Limits blast radius, logs deny decision |
| 09:32 | Incident workflow revokes sessions/refresh tokens and investigates | Does not merely wait for token expiry |
| 09:40 | Reconciliation confirms no remaining `customer.export` grant | Checks both direct and inherited rights |

### Different Designs Lead to Different Outcomes

- **Weak design:** CRM checks only signature and the Support claim in the token, permitting exports until 10:55. If stolen, an attacker can exploit stale permissions.
- **Defense-in-depth design:** CRM enforces authorization by current rights, action, and tenant; the Mover event causes export denial even before token expiry. SCIM/PDP alerts are correlated for investigation.
- **Full revocation/monitoring design:** beyond blocking permissions, the system terminates appropriate sessions, addresses unexpired tokens, uncovers residual personal credentials, and verifies other access paths.

Note: exact token revocation capability and speed depend on protocol, IdP, app configuration, and resource-server verification. No single "revoke all tokens" operation guarantees instant effect across every architecture.

### Operational Lesson

JML latency is a measurable risk. You must know **when a role event takes effect**, **which targets have not updated**, **which requests are still allowed past that mark**, and **when every critical access path is blocked**.

## 13. Illustrative Policy Controls for Compromise Scenarios

The following is **policy pseudocode**, not syntax of a specific IAM vendor.

~~~yaml
policy_id: crm.customer.export
version: 12
action: customer.export
default: deny
require:
  subject:
    status: active
    role: crm_exporter
    lifecycle_version: current
  resource:
    tenant_scope: within_subject_approved_scope
    classification: allowed_for_export
  session:
    valid_for_audience: crm-api
    authentication_strength: phishing_resistant_mfa
    authentication_age_max_minutes: 15
    not_revoked: true
  context:
    device_compliant: true
    risk_level: low_or_medium
  governance:
    active_export_approval: true
on_missing_required_signal: deny
on_policy_evaluation_error: deny
audit:
  include: [subject_id, resource_scope, action, decision, policy_version, correlation_id]
  exclude: [access_token, refresh_token, passwords, secrets, raw_customer_data]
~~~

This illustrative policy blocks export when:

- The identity changed roles and no longer holds `crm_exporter`;
- The resource falls outside the approved data scope;
- The session lacks fresh authentication requirements or the device is non-compliant;
- A mandatory signal is missing or the policy engine cannot evaluate safely.

In real environments, `lifecycle_version: current` must be backed by a trusted mechanism, such as a current-entitlement store, session version/epoch, or proper revocation. Writing this field in YAML alone does not make old JWTs expire. MFA strength, 15-minute limits, and risk thresholds are illustrative only.

### Behavioral Principles When Checks Are Unavailable

If policy/risk/identity sources fail, respond based on data sensitivity and operational requirements:

- For exports, payment approvals, IAM policy changes, or secret access: prefer **fail closed** when mandatory conditions cannot be verified.
- For low-risk operations: consider cached decisions with **narrow duration and scope**, only where explicitly allowed by policy.
- For emergency response: use protected, audited break-glass paths; avoid blanket "temporarily open everything" permissions.
- Measure and test failure modes so policies do not cause unintended downtime.

## 14. Assume-Breach Style Testing

Instead of only confirming "valid users can log in," test **what still stops an incident if one layer is bypassed**.

| ID | Test Assumption | Test Action | Expected Outcome |
|---|---|---|---|
| B1 | Unexpired access token, yet user is a Leaver | Call critical business API | Blocked within designed revocation SLA |
| B2 | User just Moved, JWT still carries old role claim | Access resource from former role | Deny via current permissions/revocation controls |
| B3 | Valid token for API A | Call API B | Deny due to mismatched audience |
| B4 | Support account compromised | Read tenant B ticket from tenant A account | Deny at object/tenant level |
| B5 | User with analyst role | Call approve or sensitive export | Deny or step-up per policy, no automatic inherited privilege |
| B6 | JIT permission TTL expired | Reuse old elevated session | Deny within defined SLA |
| B7 | Tenant A ETL secret leaked | Try calling tenant B API or modifying IAM | Deny via dedicated scope |
| B8 | SCIM fails on Leaver | Observe target application status | Alert and reconcile; do not mark complete until verified |
| B9 | PDP unavailable | Request sensitive export or policy edit | Fail closed per design |
| B10 | New high-privilege principal created out of process | Inspect alerts and audits | Detected, linked to owner/risk, response workflow triggered |
| B11 | Refresh token already revoked | Attempt to obtain new access token | Rejected |
| B12 | Valid login from risky device | Attempt action classified as sensitive | Step-up or deny per policy |
| B13 | Audit store modification attempted | Check write/delete rights and alerts | Only authorized principals have required rights; anomalies generate telemetry |
| B14 | Service account loses owner/contract ends | Run no-longer-permitted workload | Revoked or routed for investigation per policy |

**Testing safety:** use authorized test principals, tenants, and sample data; never use real customer data to stage incidents. Tests involving privileged accounts and incident response should follow an organizationally approved test plan.

### Testing Must Observe the Final Outcome

For B2, seeing the IdP report that a group was removed is not enough. Call the actual endpoint with an unexpired token/session and confirm:

1. The system returns deny or refuses to disclose unentitled data;
2. Audit logs capture the right subject, action, resource, policy, and reason;
3. No secondary paths remain via local accounts, API keys, or delegations;
4. Elapsed time from the JML event to blocking falls within SLA.

Distinguish **blocking tests in the control plane** (permissions updated) from **blocking tests in the data plane** (actual requests can no longer access resources).

## 15. Operational Metrics to Confirm Resilience Improves

| Metric | How to Measure | Meaning |
|---|---|---|
| **Mean Time to Detect (MTTD)** | From identifiable incident onset to alert/recognition | Assesses detection speed; record baseline source when exact start is uncertain |
| **Mean Time to Contain (MTTC)** | From detection/confirmation until primary access paths are blocked, per internal definition | Assesses containment capability |
| **Revocation latency** | From Mover/Leaver/revoke until rights are truly unusable | Surfaces gaps from tokens, SCIM, and caches |
| **Blast-radius exposure** | Count of sensitive resources/tenants/apps and actions reachable by a principal | Assesses effective privilege scope open to abuse |
| **Standing privileged access** | Count of principals with continuous elevated rights, by owner and system | Evaluates standing privilege risk |
| **JIT coverage** | Share of admin tasks using time-bound temporary rights with audit | Tracks reduction in standing admin privileges |
| **Orphaned identity rate** | Count of accounts/credentials lacking owners or valid relationships | Finds easily forgotten residual paths |
| **Deprovisioning failure age** | How long disable errors in target apps remain unresolved | Prioritizes lingering exceptions |
| **Policy enforcement coverage** | Share of sensitive endpoints/actions checking resource/action/tenant | Measures API-layer prevention coverage |
| **Telemetry completeness** | Share of decisions and right changes with full audit fields | Proves investigative and traceability capability |

Do not merely count alerts: excessive low-quality alerts can cause operations teams to miss real incidents. Balance **useful signal, false positives, privacy, and response capacity**, prioritizing real-impact metrics.

## 16. Scenario Exercise: Designing Containment for a Compromised Identity

**Context**

A company uses IdP + SSO across CRM, Finance, Cloud Console, and a CI/CD system. Employee An is a member of the tenant A Support team. An just transferred departments, yet CRM has not applied the change because SCIM errored. Monitoring detects in An's old session:

- Sudden spike in ticket-read requests;
- Bulk export request for tenant A data;
- Action creating a new API key;
- Attempted calls to Finance APIs and cloud permission edits unneeded by current duties.

An also previously owned an integration bot that was discontinued, yet the bot's service account remains active.

### Questions

1. Which paths could let the incident spread beyond tenant A tickets?
2. Which permissions and sessions should be contained first; how to avoid jumping to conclusions without evidence?
3. What risks do residual Mover permissions and the old bot create?
4. After dispatching disable and revoke commands, what must be verified?
5. Choose three metrics to track post-incident improvement.

### Suggested Solution

**1. Spread paths:** bulk export rights, ability to create API keys, Cloud/Finance rights if directly granted or inherited, and the bot service account lacking an active owner. Determine **effective permissions** and check whether APIs enforce tenant/action/resource rules.

**2. Containment:** inspect alerts, accessed resources, and legitimate ticket/context; under high risk, lock the suspected compromised session or identity, revoke refresh tokens/sessions, block export actions, disable new credentials, and address active privileged rights. Preserve logs, correlation IDs, and clear impact-scope decisions.

**3. Residual access:** old CRM tokens or local accounts may remain valid after changes; the bot may hold secrets independent of An. Reconcile JML, revoke direct grants, and review ownership—migrating any still-legitimate automation to a dedicated workload identity before revoking old credentials.

**4. Post-revoke verification:** test critical endpoints with planned, authorized test sessions/tokens; confirm target apps disabled the account, API keys are revoked, no unfamiliar service principals remain, and telemetry shows zero policy-violating permits. Measure time to block and log unresolved SCIM exceptions.

**5. Metrics:** permission revocation latency (p95/p99), count of ownerless residual principals/permissions, and time from alert to containment (MTTC). Optionally add resource-level check coverage and SCIM error rate exceeding SLA.

**Extension exercise:** If locking down the entire IdP cuts access for thousands of employees, what containment options scoped by **principal/session/action/resource** let essential work continue? Specify scope-limiting conditions, approvers, and how to verify effectiveness.

## 17. Checklist and Further Reading

### Implementation Checklist

- [ ] Human, partner, service account, workload, and privileged access paths are inventoried.
- [ ] Assumed attack paths from a compromised session/credential to sensitive resources are modeled.
- [ ] Roles, scopes, inherited permissions, and time-bound exceptions are reviewed by effective permissions.
- [ ] APIs verify subject, action, resource, tenant, and context, with default deny.
- [ ] Tokens have appropriate issuer/audience/TTL; plans exist to handle refresh tokens, sessions, and stale permissions on compromise.
- [ ] JML designs block residual access and verify results in target apps, including when SCIM fails.
- [ ] Admin permissions are constrained by JIT/JEA/PAM, SoD, and audits; break-glass has dedicated protection.
- [ ] Workloads/service accounts have owners and narrow scopes, managed credentials, and decommission revocation.
- [ ] Telemetry links sign-ins, role changes, tokens/secrets, policy decisions, and access behavior.
- [ ] Risk-based runbooks exist for containing identities, sessions, tokens, credentials, and service accounts.
- [ ] Tests cover access denials, tenant isolation, stale tokens, PDP/SCIM failures, and detecting privilege escalation.
- [ ] Revocation latency, detection/containment times, and potential blast radius are measured.

### Key Glossary

| Term | Meaning |
|---|---|
| **Assume breach** | Assuming a layer may be bypassed and designing to limit/remediate impact |
| **Blast radius** | Scope of resources, systems, and data potentially affected |
| **Lateral movement** | Moving from one compromised access point/permission to another system or resource |
| **Credential / session compromise** | Loss of control over authentication secrets or an authenticated session |
| **Containment** | Constraining permissions/access to stop an ongoing or spreading incident |
| **JML** | Joiner–Mover–Leaver: onboarding, role change, departure |
| **Residual access** | Rights/sessions/credentials remaining usable despite no valid business need |
| **RBAC/ABAC** | Role-based and attribute/context-policy-based access control |
| **IdP/SSO/SCIM** | Centralized auth, federated login, account and group lifecycle synchronization |
| **PEP/PDP** | Access enforcement point and policy decision component |
| **JIT/PAM** | Temporary privileged access and privileged access/session management |
| **MTTD/MTTC** | Mean Time to Detect and Mean Time to Contain per operational definitions |

### Conceptual References

- **NIST SP 800-207 — Zero Trust Architecture:** foundations of Zero Trust architecture, access verification, and limiting implicit trust.
- **NIST SP 800-61 — Computer Security Incident Handling / Incident Response:** principles for incident preparation, detection, handling, and improvement.
- **NIST SP 800-53 — Security and Privacy Controls:** AC (Access Control), IA (Identification and Authentication), AU (Audit), and IR (Incident Response) control families.
- **NIST SP 800-63 — Digital Identity Guidelines:** identity proofing, authentication, and session/credential management.
- **RFC 7643 / RFC 7644 — SCIM:** user/group synchronization directly tied to permission change/revocation workflows.
- **OWASP API Security Top 10:** object-level/function-level authorization flaws and API protection.
- **MITRE ATT&CK:** taxonomy of tactics/techniques useful for modeling valid-account abuse, privilege changes, and lateral movement.

**Key point:** Assume breach turns the question "how do we stop every attack?" into a verifiable design: **"If an identity, session, or workload is compromised, what still stops the incident from spreading, who detects it, who revokes it, and how fast can we prove access is blocked?"** In IAM, the answer lies in narrow permissions, resource-level checks, timely JML lifecycles, dedicated machine identities, telemetry, and enforceable containment workflows.
