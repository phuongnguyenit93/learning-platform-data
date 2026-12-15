# Dormant Accounts: Detecting and Handling Inactive Accounts in IAM Identity Monitoring

An employee transferred departments several months ago. Their old application account remains `enabled`, still belongs to a group with customer-data read permissions, yet the system has seen no interactive logins for a long time. It might be an account that is no longer needed; or the user may access via SSO and the application only logs API sessions without directly updating `lastLogin`. Automatically locking accounts based on a single timestamp field lacking context risks disrupting legitimate work. Leaving it untouched turns the account into an unseen vulnerability.

**Dormant account** (an account unused over a period per monitoring criteria) is an assessment of **an account's activity level**, not an account type or a standardized technical state across all systems. An account may be **enabled yet long unused**; an account may also have **no interactive logins while retaining active API tokens, sessions, certificates, or background tasks**. Therefore, dormant account detection must establish **purpose, owner, activity evidence sources, time thresholds, observation coverage, and remaining effective permissions** before choosing remediation actions.

This lesson belongs to the **Identity monitoring** chapter, topic **Dormant account**, in module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**. The module covers **Joiner–Mover–Leaver (JML)** identity lifecycle management: proofing, account creation, permission provisioning, review, and revocation when roles change; integrating **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and residual access control.

After this lesson, learners will be able to:

- Distinguish **dormant**, **never-used**, **inactive**, **disabled**, **orphaned**, **stale account**, and **unused entitlement**.
- Identify evidence of **interactive sign-in, token/API use, session activity, workload authentication, and resource actions** per account type.
- Design detection rules based on **time thresholds, resource sensitivity, privileges, ownership, HRIS/JML, and telemetry reliability**.
- Build workflows for **detection → verification → classification → notification → restriction/disablement → revocation → verification → evidence retention**.
- Connect dormant account handling with **IdP/SSO/SCIM/PAM**, SaaS applications, RBAC/ABAC permissions, machine accounts, and devices.
- Prevent mistakenly locking **scheduled service principals, break-glass accounts, backup accounts, unactivated invited users, and offline devices**.
- Design **policy templates, illustrative queries, pseudocode, runbooks, scenarios, tests, KPIs, and checklists** for operations.

## 1. What Is a Dormant Account?

At a general level, an account is considered dormant if **there is no activity accepted as valid evidence of usage** within a policy-defined period, measured from a trustworthy timestamp, **and the organization has sufficient observation coverage to conclude so**.

An illustrative rule:

~~~text
Account status: ENABLED
Account purpose: human employee access
Last qualified interactive use: 120 days ago
Observation coverage: sufficient
Dormancy threshold: 90 days (policy example)

=> DORMANT_CANDIDATE
=> Validate lifecycle, ownership, SSO/API activity and exceptions
=> Do not automatically infer "safe to delete"
~~~

**90 days or 120 days in this lesson are illustrative numbers**, not mandatory standards across all accounts, products, or industries. A privileged admin account may require earlier review, whereas an account supporting quarterly operations has a different legitimate cadence.

### 1.1. Why Do Dormant Accounts Pose Risks?

- **Residual attack surface:** enabled accounts can still use old passwords, sessions, tokens, or recovery methods.
- **Privilege creep:** permissions granted before Mover or old projects remain even when unused.
- **Ownership gap:** the account lacks an appropriate manager, sponsor, or workload owner.
- **Missed offboarding:** a local/SaaS account was not removed when an employee became a Leaver.
- **Weak MFA/credential hygiene:** old factors, recovery methods, or keys may go unreviewed.
- **Licenses and cost:** unneeded accounts continue consuming licenses, though cost savings must not override business controls.
- **Harder compromise detection:** attackers may target unmonitored, forgotten accounts.
- **Misleading reporting:** enabled-account inventories can give a false impression of active users or valid owners.

### 1.2. Not Every Long-Unused Account Should Be Deleted

Legitimate break-glass accounts should be **rarely used**. A year-end reporting workload may emit no events for months. A Joiner account awaiting Start date should not be evaluated against the same threshold as ACTIVE employees. **Dormancy is a finding requiring triage, not an automatic sentence.**

## 2. Distinguishing Easily Confused Concepts

| Concept | Operational Definition | Example | Can Access Still Remain? |
|---|---|---|---|
| **Dormant account** | No sufficiently recent qualified usage per threshold and policy. | Enabled app user, no qualified activity for 120 days. | Potentially **yes**, if enabled/credentials remain valid. |
| **Never-used account** | No valid usage activity ever observed since creation/activation. | Newly created user that has never logged in. | Potentially yes if account is enabled. |
| **Inactive account** | Ambiguous term: may mean idle or disabled depending on product. | Vendor uses `inactive` for locked accounts. | Must verify target system semantics. |
| **Disabled/suspended account** | Technical state blocking certain login paths per product. | IdP user disabled. | **Sessions/tokens/other paths may remain**. |
| **Orphaned account** | Lacks authoritative owner/Person/Engagement/workload link. | Local admin remaining post-Leaver, owner unknown. | Potentially yes; high investigation priority. |
| **Stale account record** | Unupdated metadata or inaccurate residual record. | Old email, old manager, duplicate record. | Depends on actual account. |
| **Unused entitlement** | Specific permission unused even though account is active. | User logs in daily yet never uses admin role. | Yes; not synonymous with dormant account. |
| **Dormant credential** | Key/token/certificate rarely or never seen used. | Valid API key with no API calls. | Potentially yes; must manage separately. |
| **Service/workload idle** | No activity relative to workload's operating model. | Job running only quarterly. | Depends on schedule and deployment state. |
| **Deleted/deprovisioned** | Record/permission removed within a specific scope. | App account deleted. | Still check local sessions, backups, copies, other credentials. |

**Important:** Do not infer `disabled=true` from "no login for 90 days"; nor infer "all permissions revoked" from setting user status to disabled in a single IdP.

### 2.1. Dormant Account Differs from Unused Entitlement

~~~text
User U logs into the application every day.
Role Reader is used every day.
Role ProductionAdmin has not been used for 180 days.

Account U: ACTIVE, not dormant.
ProductionAdmin entitlement: UNUSED/STALE CANDIDATE.
Action: review/revoke unused admin entitlement, not necessarily disable U.
~~~

Separating the two prevents locking active users and sharpens **least privilege**.

### 2.2. Dormant Does Not Mean Compromised

An account without logins may simply reflect a user not needing the app. Conversely, a sudden successful login after 180 days of silence is a **notable signal**, yet does not by itself prove an attacker. Verify user, device, method, resource actions, and business changes.

## 3. A Dormant Account Is a Contextual Finding

A useful dormancy record should contain:

~~~text
who/what:      accountId + principalType + issuer/tenant/application
owner:         Person/Engagement, sponsor or workload ownerTeam
purpose:       reason account exists; expected usage pattern
status:        current enabled/disabled/account lifecycle state
activity:      last qualified use + source + time + coverage
entitlements:  effective RBAC/ABAC/PAM/local grants
risk:          privilege, resource sensitivity, credential/session state
threshold:     policy/rule version, observation window
conclusion:    candidate / verified dormant / exception / unknown
next action:   review, notify, restrict, disable, revoke or retain
evidence:      sourceRefs + queryTime + readback
~~~

### 3.1. Two Questions That Must Not Be Skipped

1. **Is the account genuinely unused?** Requires valid data and sufficient sources.
2. **Is the account still permitted to exist and hold rights?** Requires HRIS/JML, owner, purpose, roles, and risk.

A non-dormant account may still require immediate revocation due to Leaver; a dormant account approved for backup may need to be **retained, isolated, and periodically tested**, rather than unconditionally disabled.

## 4. Classifying Accounts to Monitor

| Type | Example | Primary Activity Signal | Notes |
|---|---|---|---|
| **Human workforce** | Employee IdP user. | Successful interactive auth and app/resource use. | HRIS Engagement, Start/End dates, Mover. |
| **Contractor/partner/guest** | SaaS guest, federated user. | External sign-in, app actions, sponsor checks. | Contract expiry, trust issuer, owner. |
| **Privileged account** | Dedicated admin, PAM eligible account. | Privileged auth, elevation, resource admin actions. | Separate dormant account from unused privilege. |
| **Emergency/break-glass** | Controlled emergency account. | Emergency use / planned heartbeat tests. | Rare use is **normal**; prioritize readiness checks. |
| **Service account** | Batch account, LDAP bind account. | Non-interactive auth, jobs, API calls, service logs. | Do not rely on last interactive login. |
| **Workload identity** | Cloud service principal, pod/VM identity. | Token issuance/exchange, workload/API activity. | Deployment, rotation, ownerTeam, lifecycle. |
| **API key/PAT principal** | Automation token. | API gateway resource use, token lastUsed. | Tokens can be used without new sign-ins. |
| **Device/machine account** | Domain computer account, client cert. | Machine authentication, heartbeat/management. | Do not confuse silent device with owner Leaver. |
| **Local application user** | SaaS local fallback admin. | App auth/session/authorization logs. | Can bypass IdP and SCIM. |
| **Federated shadow account** | Local record of an IdP user. | RP/SP login and local app activity. | Absent at IdP ≠ inactive. |

### 4.1. Identity Inventory Must Be Broader Than the IdP Directory

Relying solely on IdP user lists misses:
- Local accounts created directly inside SaaS apps.
- Secondary admin accounts, legacy directories, or secondary tenants.
- PATs, service principals, and shared technical accounts.
- SAML SP/RP sessions independent of the IdP.
- Service credentials in CI/CD, cloud, or databases.

**Inventory sources must include every place capable of granting/retaining access**, with owners and timestamps.

## 5. What Activity Counts as "Usage"?

"Last login" is not "last meaningful account use." Define **qualified activity** for each principal type and purpose.

| Signal | Can Prove | Does Not Automatically Prove |
|---|---|---|
| **Successful interactive sign-in** | User authenticated via that path at recorded time. | User utilized critical app features or specific permissions. |
| **Failed sign-in** | Someone/some process attempted login. | Account is used by its legitimate owner. |
| **MFA challenge issued** | A challenge step was initiated. | Factor verified or login succeeded. |
| **IdP SSO login** | User authenticated at IdP. | Every connected app was accessed or local account is active. |
| **SAML/OIDC RP session created** | App created a session post-federation validation. | An admin permission was exercised. |
| **API/resource request allowed** | Credential/session accepted for an action. | A human is interacting; could be automation. |
| **Refresh token usage** | Token family/credential is being used. | A fresh user reauthentication occurred. |
| **Background polling/heartbeat** | Process or device has connectivity. | Human actually used features. |
| **Privileged role activation** | Elevated rights activated via supported mechanism. | Sensitive commands ran at target. |
| **Actual privileged action** | Resource recorded use of specific privilege. | A new login occurred at the same moment. |
| **Service credential authentication** | Workload/script used key/token. | Owner logged in personally. |
| **Job execution record** | Job ran or called service. | Credential passed resource authz if scheduler ACK only. |
| **Device enrollment/check-in** | Endpoint agent still connects. | User's human account is active. |

### 5.1. Distinguish Two Objectives

**Dormant human interactive account** may use interactive login timestamps if measuring how often a person enters an app. **Dormant security principal** must inspect all credential paths capable of exercising effective access (sessions, API keys, service logins).

A system may need **two separate metrics**:

~~~text
lastInteractiveAuthAt
lastEffectiveAccessAt
~~~

If a person has not logged in interactively for 180 days yet their personal PAT calls an API nightly:
- Regarding **interactive use**: no recent interaction.
- Regarding **effective access**: the account cannot be deemed completely inactive.
- Regarding **risk**: investigate the PAT, owner, scope, and lifecycle; potentially raise a finding for automation using human credentials.

### 5.2. Never Count Failed Logins as Account Activity

An attacker guessing wrong passwords daily does not make an account "legitimately used." **Failed authentication** is a security investigation signal and must not reset the owner's dormancy clock.

## 6. LastLogin, lastUsed, lastSeen, and lastActivity Differ

Products expose fields like `lastLogin`, `lastSignIn`, `lastUsed`, `lastSeen`, `passwordLastSet`, or `accountCreatedAt`. Meanings vary across vendors.

| Field | Possible Meaning | Verify Before Using |
|---|---|---|
| **lastLogin** | Successful login, possibly interactive only. | Does it include SSO, API, legacy clients? |
| **lastSignIn** | One or more sign-in types. | Are interactive/non-interactive and success/failure separated? |
| **lastUsed** | Last time credential/app/token was used. | Which operation, which source, any lag/caching? |
| **lastSeen** | Last device/agent check-in. | Device activity or user account activity? |
| **lastActivityAt** | Activity timestamp per app definition. | Includes heartbeat/polling/token refresh? |
| **lastPasswordChange** | Last password change. | Not proof of access. |
| **createdAt** | When account record was created. | Pre-provisioned, invited, or not yet active? |
| **disabledAt** | When disabled per one source. | Are sessions/tokens/app-local credentials blocked? |

### 6.1. Require a Data Contract per Source

Questions to ask the app owner, for example:

~~~text
Field: lastLogin
Source: saas-app-a
Definition: successful interactive login at SP
Does it include OAuth API token calls? NO
Does it include SSO auto-login? YES if SP creates a new session
Timestamp lag: up to 24 hours (example)
Time zone: UTC
Retention: per source policy
Missing value: UNKNOWN / NEVER_OBSERVED? must be distinguished
Owner: application-identity-team
~~~

Do not treat `lastLogin = null` as proof the account was never used if the vendor **does not provide history or logs aged out of retention**.

## 7. Dormancy Thresholds and Observation Windows

A policy may specify:

~~~text
Dormancy rule:
    account must be in monitored scope
    AND lastQualifiedActivityAt older than threshold
    AND observationCoverage sufficient
    AND no approved usage exception contradicts this conclusion
    AND not already handled as higher-priority lifecycle/security event
~~~

### 7.1. Thresholds Must Vary by Account Type and Risk

| Principal/Risk Tier | Illustrative Policy | Why It Must Differ |
|---|---|---|
| **Employee app account** | Review after idle period per owner policy. | Account may no longer serve duties. |
| **Privileged account** | Evaluate sooner or via dedicated review cadence. | Residual admin access carries high impact. |
| **Contractor/guest** | Check both contract/sponsor expiry and inactivity. | End date may supersede dormancy. |
| **Service principal** | Check job/deployment schedule, owner, API use. | May run quarterly/annually. |
| **Break-glass** | Never auto-lock on dormancy; verify readiness and misuse. | Rare use is intentional design. |
| **Invited/not-yet-active** | Measure from invitation/Start date and provisioning rules. | Avoid confusing never-used with adoption failure. |
| **Device/machine account** | Use heartbeat/machine auth and asset lifecycle policy. | No interactive user login exists. |

**There is no mandatory "90-day rule" across every environment.** Values like 30/60/90/180 days only have value when codified in policy matching resource risk, business schedules, and log reliability.

### 7.2. Observation Windows Must Be Long Enough

If an organization retains login logs for 30 days yet enforces a 180-day dormancy threshold, concluding "no logins in 180 days" **is unsupported by available data** unless a trustworthy `lastUsed` source covers the full history.

Distinguish:
- **Confirmed no qualifying activity** over the entire window.
- **No observed activity in available data**, proving only a partial window.
- **Unknown** due to coverage/retention/ingestion gaps.

### 7.3. Grace Periods

Workflows may include notification/remediation periods before disabling, yet **grace periods must never override hard revocations for Leavers or security compromises**. Grace applies only while the account remains eligible and risk is acceptable.

## 8. Building a Unified Namespace-Aware Inventory

A trustworthy inventory must not merge accounts solely on email or display name.

~~~text
AccountIdentity:
  issuerId / directoryId / tenantId
  accountId / stable subjectId
  principalType
  applicationId or scope
  accountState
  createdAt
  lastQualifiedUseAt
  sourceCoverageRef
  personId / engagementId or workloadId / ownerTeam
  entitlementRefs
  session/token/credentialRefs
  riskTier
  dormancyState
~~~

### 8.1. Identity Correlation

- **PersonId:** human identified via an authoritative source.
- **EngagementId:** employment/contract relationship with Start/End dates; changes on Rehire.
- **AccountId:** specific account in IdP or SaaS; one Person can have many.
- **Issuer/tenant:** ID namespace preventing cross-system collisions.
- **WorkloadId/ownerTeam:** machine principal independent of its creator.
- **DeviceId:** distinct device identity; devices can be reassigned.

### 8.2. When Correlation Is Uncertain

~~~text
accountId = saas-admin-17
ownerPersonId = UNKNOWN
lastInteractiveUse = 170 days ago
accountEnabled = TRUE
role = ADMIN

=> ORPHANED_OR_UNRESOLVED_OWNER + POSSIBLE_DORMANCY
=> HIGH_PRIORITY_REVIEW, not auto-assign to a matching email
~~~

Do not guess ownership updates. If sources cannot reliably link to a Person/Engagement, triage with the app owner/HR/IAM while evaluating the effective risk of the admin rights.

## 9. Reference Architecture for Dormant Account Monitoring

~~~mermaid
flowchart LR
    HR["HRIS / Contract<br/>Person + Engagement + JML"] --> INV["Identity Inventory & Correlation"]
    IDP["IdP / Directory<br/>Sign-in + user state"] --> INV
    SaaS["SaaS / App local accounts<br/>Sessions + effective use"] --> INV
    PAM["PAM / privileged audit"] --> INV
    M2M["API / STS / workload audit"] --> INV
    ASSET["Device / asset / owner registry"] --> INV
    INV --> QUAL["Activity qualification<br/>coverage + freshness"]
    QUAL --> RULE["Dormancy classifier<br/>risk tier + policy version"]
    RULE --> CASE["Review queue<br/>owner + evidence + deadline"]
    CASE --> IGA["IGA / IdP / SCIM / PAM<br/>Restrict / disable / revoke"]
    IGA --> VERIFY["Target readback & effective access verification"]
    VERIFY --> AUD["Audit / Metrics / Exception review"]
    AUD --> RULE
~~~

### 9.1. Layer Responsibilities

| Layer | Responsibility | Mistakes to Avoid |
|---|---|---|
| **Inventory** | Discover all accounts/credentials capable of access. | Pulling IdP users only while skipping local/SaaS/PATs. |
| **Correlation** | Link accounts to Person/Engagement or workload owner. | Using email/IP as stable identity. |
| **Activity collector** | Collect auth + API/resource usage from right sources. | Using last interactive login for service accounts. |
| **Classifier** | Evaluate thresholds and evidence sufficiency. | Treating `null=old` or missing data=inactive. |
| **Reviewer** | Confirm purpose, risk, and accounts to retain. | Self-approving indefinite exceptions. |
| **Provisioning/Deprovisioning** | Apply actual operations on target systems. | Changing desired state only. |
| **Verifier** | Verify accounts, sessions, tokens, roles/grants are blocked. | Equating connector ACK with successful revocation. |
| **Audit/KPI** | Record outcomes, exceptions, coverage, and stale states. | Reporting 100% when unobserved sources remain. |

## 10. Activity Reliability: eventTime, ingestTime, Sources, and Freshness

An account with "no recent login" might reflect:
- Genuinely unused.
- Disconnected or rate-limited collector.
- App SSO not updating `lastLogin`.
- Active API tokens whose app source is not integrated.
- Delayed event ingestion.
- Logs purged by retention.
- Wrong tenant/issuer mapping.
- Account actually used via legacy local channels.

### 10.1. Timestamps to Store

| Field | Meaning |
|---|---|
| **eventTime** | When action/auth occurred per source. |
| **observedAt** | When sensor/platform observed it. |
| **ingestedAt** | When pipeline received the data. |
| **effectiveAt** | HRIS/JML change effective time if applicable. |
| **evaluatedAt** | When classifier evaluated dormancy. |
| **lastDataCoverageAt** | Latest time the source was verified fully observing. |
| **sourceVersion** | Log/cursor/schema/policy version. |

### 10.2. Late-Arriving Data Example

~~~text
2026-12-01 08:00  Account used legitimately.
2026-12-01 09:00  Dormancy classifier runs on stale snapshot.
2026-12-01 09:05  Activity event from 08:00 arrives.
~~~

If the classifier proposed disabling at 09:00 on stale data, enforce **pre-action rechecks, review/approval, or conditional guards**. Never let a batch detection job disable valid accounts when fresh telemetry just arrived.

### 10.3. Distinguish UNKNOWN from DORMANT

A high-confidence rule emits states such as:

~~~text
ACTIVE_OBSERVED
DORMANT_CANDIDATE
DORMANT_VERIFIED
NEVER_USED_CANDIDATE
UNKNOWN_INSUFFICIENT_COVERAGE
EXEMPT_VALIDATED
REVIEW_PENDING
RESTRICTED
DISABLED_PENDING_VERIFICATION
REVOKED_VERIFIED
~~~

This is an **illustrative taxonomy**, not a standard of SCIM or every IdP. Its purpose is preventing the system from marking `DORMANT_VERIFIED` when **evidence is insufficient**.

## 11. Joiner: Never-Used Accounts and Preboarding

A Joiner may have accounts created weeks before start date to prepare devices, MFA, and orientation training.

### 11.1. Scenarios to Distinguish

| Scenario | Assessment | Illustrative Action |
|---|---|---|
| Account created before Start date, no login yet. | Expected if permissions not yet opened. | Track preboarding; do not treat as abandoned. |
| Start date passed, user has not activated. | `NEVER_USED_CANDIDATE`. | Contact manager/Helpdesk, check provisioning. |
| Invitation undelivered due to wrong email. | Onboarding workflow issue. | Fix source and resend per process. |
| Admin account created early without owner. | Owner/privilege risk. | Restrict grants, review immediately. |
| User used SSO yet app did not update lastLogin. | Telemetry mismatch. | Check SP activity; do not lock on null. |

### 11.2. Adoption Metrics Differ from Security

Counting "never logged in" helps Helpdesk assist Joiners, yet **should not be interpreted as an employee not working**. IAM evaluates only **account necessity and security** based on authoritative data and monitoring goals.

### 11.3. Do Not Unlock Full Rights on First Login

If sensitive roles were pre-provisioned, a first successful login does not authorize every action. Verify **Start date, least privilege, approvals, device trust, and auth assurance**.

## 12. Mover: Old Application Accounts Becoming Dormant

After a Mover, an account once needed for the previous role may fall out of use while the user stays ACTIVE in the IdP and other apps.

### 12.1. Example

~~~text
User: SRE -> Product (Mover effective: 2026-10-01)
Main SSO: active daily
Production console account: no login after 2026-10-01
Old production-admin grant: still ACTIVE
~~~

Required handling goes beyond dormancy:
1. Check Mover effectiveAt and new-role entitlements.
2. Review whether **old production-admin grants** required immediate revocation per policy.
3. Check remaining sessions/tokens/PAM eligibility even without interactive logins.
4. Disable/delete the local account if no longer purposeful, with sufficient evidence and safe process.
5. Verify target roles/credentials/sessions no longer grant access.

**Never wait for a 90-day dormancy threshold to clean up old privileges that should have been revoked at Mover.**

### 12.2. Parallel Dormant Accounts and Dormant Entitlements

A new Product account may be used regularly; the old SRE SaaS account is dormant; a `ProductionAdmin` role on yet another account also goes unused. Monitor **both account lifecycle and entitlement usage** with separate scopes and metrics.

### 12.3. SoD and Role Changes

If a user retains old accounts and permissions after moving into another transaction creation/approval role, an **SoD conflict** can arise. Low risk or lack of recent logins **does not eliminate** effective permission conflicts.


## 13. Leaver: Never Wait for Dormancy Thresholds to Revoke Rights

**Leaver** is an access eligibility change, not a "long-unused" event. Once HRIS confirms termination effectiveAt, policy must process revocation per effective time. **Never wait 30/90/180 days of inactivity** to terminate a departed user's rights.

### 13.1. Layers to Inspect

| Layer | State to Verify | Residual Risk |
|---|---|---|
| **HRIS/Engagement** | Person/Engagement TERMINATED, accurate effectiveAt. | Alternate emails/accounts may not map to Person. |
| **IdP/directory** | Account disabled or new logins blocked. | Old IdP SSO sessions may persist. |
| **SCIM/SaaS** | User `active=false`, groups removed, local grants handled. | App-local accounts and direct roles unchanged. |
| **PAM/JIT** | Role eligibility, elevation/sessions, vault checkouts. | Admin tokens or SSH sessions remain active. |
| **API/PAT** | Refresh/access tokens, API keys, personal PATs. | Call APIs without interactive logins. |
| **Device/PKI** | Certificates, device owner bindings, VPN/ZTNA. | Unreturned laptops or valid credentials. |
| **Workload ownership** | Jobs using Leaver's credentials. | Automation depends on Leaver account. |
| **Resource/PEP** | Actual permissions denied. | Connector ACK does not equal effective revoke. |

### 13.2. Scenario: "Dormant Yet Already Leaver"

~~~text
Account A: no sign-in for 120 days
HRIS: termination effectiveAt = 3 months ago
App account: ENABLED
Role: EXPORT_CUSTOMER_DATA

Classification:
  PRIMARY = LEAVER_RESIDUAL_ACCESS
  SECONDARY = DORMANT_ACCOUNT_SIGNAL

Priority:
  Immediate lifecycle/security remediation, not routine 90-day review
~~~

### 13.3. Disabled Accounts Still Require Verification

A `disabled` account may still:
- Have tokens issued before disablement.
- Have independent local application sessions.
- Have API keys/PATs bypassing user login.
- Hold direct roles/grants in subsystems.
- Be unaddressed in apps lacking SCIM sync.

Hence **DORMANT → DISABLED** is a handling step, not proof of **REVOKED_VERIFIED**.

## 14. Rehire, Account Reuse, and Identity Collisions

A rehired person might reuse an old email or have an account ID reactivated per policy. However:
- A **new Engagement** does not automatically inherit permissions, approvals, PATs, or privileged roles from the old Engagement.
- Never resurrect old sessions simply because an account was re-enabled.
- Require identity proofing/rehire workflows, current manager, Start date, and least privilege.
- Policy may require creating a new account or explicit rebinding; maintain history and evidence.
- If an email was reassigned to someone else, never merge two Persons solely on matching email.

### 14.1. Evaluation Example

~~~text
Person P had Engagement E1 (ended).
App account A (linked to E1) was dormant and disabled.
Person P starts Engagement E2 (new hiring).

Not allowed:
  Auto-enable A with all old entitlements and old sessions.

Required:
  Establish current identity + employment,
  approve access for E2,
  verify credentials/factors,
  issue current scoped grants and new sessions,
  preserve audit lineage of E1 separately.
~~~

### 14.2. Shared Accounts Are Even Harder to Classify

Shared accounts can be used by many people without attribution. Dormancy via `lastLogin` cannot tell **who** used it. Sensitive systems should migrate to **named accounts or credential checkout with actor, approval, and session monitoring**, or else require clear owners and compensating controls.

## 15. Privileged Dormant Accounts and PAM

High-privilege accounts pose high risk even when recently unused. However, **PAM can intentionally make admin users log in directly very rarely**; classify accurately.

### 15.1. Distinct Entities

| Object | Activity Signals | Potential Decision |
|---|---|---|
| **Standing admin account** | Interactive privileged sign-ins, target admin actions. | Review existence and convert to JIT if appropriate. |
| **PAM-managed vault account** | Checkout/session/credential rotation per vault. | Check owner, scope, vault state, and purpose. |
| **JIT eligibility** | User holds eligibility without activation. | May be **unused entitlement**, not a dormant account. |
| **JIT activation** | Activation time, grant effectiveAt, TTL, target actions. | Verify rights used/revoked. |
| **App-local admin** | Direct login outside IdP. | Onboard separate logs; prioritize orphan review. |
| **Emergency admin** | Rarely used, approved readiness tests. | Keep under emergency process, do not disable on general thresholds. |

### 15.2. Absence of Admin Login Does Not Mean Absence of Rights

A user has not logged into an admin console for 180 days yet still belongs to `production-admin`. Inspect:
- Direct/nested group memberships.
- PAM eligibility and standing roles.
- SSH keys, cloud role assumptions, service credentials.
- App-local admin grants.
- Long-lived sessions/tokens, active credentials.

**Unused permissions do not mean unexploitable permissions.**

### 15.3. Break-Glass Accounts

Break-glass accounts are designed to **stay unused during normal operations**. If a detector disables them after 90 days without logins, the organization risks losing IdP/PAM recovery during outages.

Instead:
1. Inventory separately with `accountPurpose=EMERGENCY_ACCESS`.
2. Verify owners/escrow, credential custody, and usable targets.
3. Conduct **approved readiness tests** periodically without leaving broad out-of-policy rights.
4. Monitor **every real usage**, alert immediately, and mandate post-event review.
5. Enforce time-bound controls and revoke post-activation.
6. Verify operability when the normal IdP is down, with compensating audit/monitoring.

**Exemption from dormancy auto-disable does not mean exemption from monitoring and review.**

## 16. Dormant Service Accounts, Workload Identities, and API Credentials

For non-human identities, "no recent interactive login" is usually **meaningless**. Systems must understand **job schedules, token issuance, API activity, credential lifetimes, and ownerTeams**.

### 16.1. Non-Human Principal Types

- **Directory service account:** apps using LDAP/Kerberos/mTLS or bind credentials.
- **Cloud service principal:** workloads using client credentials/role assumption.
- **Managed/workload identity:** tokens issued based on runtime/context.
- **CI/CD principal:** deployment pipelines, scheduled workflows.
- **Device account:** workstations, servers, IoT/OT, device certificates.
- **API key/PAT:** credentials tied to human accounts or technical principals.
- **Database technical user:** batch/reporting accounts without web logins.

### 16.2. Meaningful-Use Evidence for Workloads

| Source | Evidence | Should Not Infer |
|---|---|---|
| **Authorization server/STS** | Token issued/exchanged for principal, audience, and time. | Token is definitely accepted by API. |
| **API gateway/resource** | Token/certificate accepted for an action. | Human interactive login occurred. |
| **Scheduler** | Job started/completed, expected cadence. | Credentials passed resource authz from scheduler ACK alone. |
| **mTLS/PKI** | Certificate authentication result, expiry/revocation. | Host is clean of malware and role is right. |
| **Deployment/CI** | Workload deployed/removed, run history. | All credentials were rotated/revoked. |
| **Secrets manager** | Credential reads/rotations/lease events. | Credential was used at target. |
| **Host/EDR** | Health, runtime evidence, service process. | Workload creator is still owner. |

### 16.3. Seasonal Workloads

~~~text
Service: annual-audit-export
Expected schedule: once per year (approved calendar)
Last job run: 10 months ago
Last API use: 10 months ago
Credential still valid
OwnerTeam: finance-controls

General 90-day rule => DORMANT_CANDIDATE (false positive risk)
Workload-specific rule =>
    check approved schedule, deployment lifecycle,
    owner attestation, credential hardening and next-run readiness
~~~

Do not grant infinite exceptions just because a job is annual. Reduce exposure with **short-lived credentials issued near execution, default-disabled states, or JIT activation** depending on system capabilities.

### 16.4. Orphaned Service Accounts

If `ownerTeam` no longer exists, the repo/deployment was deleted, yet API credentials remain enabled, this is an **orphan/credential risk**. Investigation cannot rest on idle days alone: check inventory, cloud IAM grants, secret vaults, networking, API logs, business dependencies, and actual revocation capability.

### 16.5. Never Retain Personal PATs After Leaver

When an employee leaves, a script still using their PAT cannot be "legitimized" by keeping the user account ACTIVE. Migrate the workload to an **independent principal, clear ownerTeam, least privilege, rotation, and audit**, then revoke the old PAT with API verification.

## 17. Dormant Guest, Contractor, and Partner Accounts

Guest/partner accounts typically have a sponsor, endDate, or external IdP.

### 17.1. Two Tracks to Monitor

**Contract lifecycle:**
- Are contract/sponsor still valid?
- Are access reviews/approvals still current?
- Are permissions and resource scopes still needed?

**Usage:**
- Does the user have SSO/federated sign-ins, app sessions, or resource activity?
- Are logs complete for partner tenants?
- Has the external issuer changed or the account been revoked?

### 17.2. Never Substitute Inactivity for Contract Expiry

If a contractor's endDate has passed, run **Leaver/contractor termination** first, even if their last login was yesterday. Conversely, an external consultant with an active contract who has not needed the app for two months may warrant sponsor confirmation rather than automatic lock if thresholds and circumstances are unmet.

### 17.3. Identity Correlation Challenges

External accounts may change NameID/email in federation. Do not merge solely by display name, IP, or similar email. Use issuer/tenant + stable subject where available, linking sponsor/guest records via trusted sources.

## 18. Dormant Device/Machine Identities and Device Access

A device account may lack human logins yet still:
- Perform mTLS client authentication.
- Use certificates for VPN/ZTNA.
- Send heartbeats or MDM/EDR telemetry.
- Run services under machine identity.
- Retain cached user sessions or local credentials.

### 18.1. Separate Asset State from Account State

| Device State | Account/Credential Observation | What to Check |
|---|---|---|
| **ASSIGNED** | No recent machine auth. | Offline agent or unused device? |
| **LOST/STOLEN** | Certificate still valid. | Immediate server-side revoke/deny per policy. |
| **TRANSFERRED** | Credential tied to old owner. | Re-enroll/rebind and clean local sessions. |
| **RETIRED** | Device account still enabled. | PKI/IdP/MDM cleanup, target deny. |
| **EPHEMERAL VM** | Instance gone, credential remains. | Lease expiry, cloud/workload identity deprovision. |

**Device heartbeats do not prove the user is using business accounts**, and absence of heartbeats does not prove all machine credentials are invalidated.

### 18.2. Linking Device Trust with Dormancy

Dormant devices or devices stopping check-ins can turn **posture UNKNOWN/STALE**, affecting Conditional Access; that is a **device condition**, not proof the user resigned. If a device is LOST, **hard security revocation** must precede normal dormancy schedules.


## 19. IdP, SSO, and "Last Login" Discrepancies

### 19.1. Multiple Session Layers

~~~text
IdP / Directory login
      ↓
SAML/OIDC federation response
      ↓
Relying Party (SP) local session
      ↓
API access token / app cookie
      ↓
Resource action
~~~

Each layer may record its own timestamp:
- IdP `lastSuccessfulSignIn`.
- SP `lastFederatedLogin`.
- App `lastSessionCreated`/`lastAction`.
- OAuth server `lastTokenIssued`/`lastRefresh`.
- Resource `lastAuthorizedAPIUse`.

### 19.2. Mismatch Example

~~~text
IdP last successful login: today 08:00
SaaS A lastLogin: 200 days ago
SaaS A API lastAccess: today 09:00 via PAT
SCIM user active: true
~~~

Sound conclusion:
- **SaaS A interactive use may be dormant** if logs are complete.
- **Account/credential has effective API use**, so the principal cannot be declared wholly inactive.
- Review why the PAT exists, who owns it, its scope, and JML state.

### 19.3. Refresh Tokens and Access Tokens

Access tokens may last minutes while refresh tokens live longer; **token issuance does not equal fresh user reauthentication**. An account without interactive logins can still mint new tokens via refresh. Revocation must consider **token family/session/issuer/resource**, not relying on web cookies expiring on their own.

### 19.4. SSO Logout Does Not Guarantee Logging Out Every SaaS

When an IdP session expires or an account is disabled, SP local sessions may remain. When handling dormant accounts, inspect **application session lifecycles, API calls, and resource authorization**, not just IdP audits.

## 20. SCIM Provisioning and Dormant Status

SCIM supports User/Group provisioning across systems, commonly with attributes like `active`. **There is no single standard SCIM field meaning "dormant account per enterprise policy."**

### 20.1. Distinguish Detection from Handling

~~~text
Detection:
  App account exists, enabled, no qualified use 120 days.

Decision:
  Owner confirms no longer required, review approved.

Provisioning:
  IGA/IdP sends SCIM update active=false
  or app-specific disable workflow.

Verification:
  Readback app user state + effective permissions,
  sessions and API credentials according to app capabilities.
~~~

### 20.2. Connector ACK Does Not Prove Effective Access Is Blocked

| Evidence | Can Prove | Does Not Prove |
|---|---|---|
| SCIM HTTP 204/200 | Provider accepted the API request. | Account/sessions/tokens are definitely unusable. |
| SCIM `active=false` readback | User state at provider per that mechanism. | App-local fallback admin/PAT/SSO sessions revoked. |
| Group removed | Membership changed per provider. | No direct roles, nested groups, or stale tokens remain. |
| IdP account disabled | New IdP sign-ins restricted. | Local SaaS accounts or independent API keys cut off. |
| API PEP DENY | One resource path no longer accepts requests. | All other app paths and tenants are blocked. |

### 20.3. Multi-Tenant Dormant Accounts

An account may be enabled in tenant A yet disabled in tenant B. Never mark globally revoked after handling one tenant. Inventory/provisioning must identify **target system + tenant + accountId + entitlement refs**.

## 21. Risk Assessment and Prioritizing Dormant Account Handling

Dormancy is only one input; prioritization should also weigh:
- **Still enabled?** Can credentials/roles still log in?
- **Privilege:** admin, finance approval, export, privileged service account?
- **Resource sensitivity:** production, PII, billing, secrets, customer data.
- **Ownership:** verified human/system owner or orphaned?
- **JML:** Leaver/Mover/contract expired?
- **Credentials:** passwords, sessions, PATs, certificates, SSH keys, refresh tokens.
- **Security telemetry:** suspicious use, failed attempts, leaked credentials.
- **Observation confidence:** completeness of activity logs/retention.
- **Business criticality:** service outage risk if disabled.
- **Exceptions:** approved emergency/seasonal usage?

### 21.1. Priority Matrix

| Combination | Illustrative Priority | Action |
|---|---|---|
| Leaver + enabled admin/app credential. | Critical, per lifecycle/security policy. | Block/investigate immediately; do not wait for dormancy review. |
| Orphan + privileged + valid credentials. | High. | Identify owner, limit risk, controlled review/revocation. |
| Dormant human app account, non-privileged, valid owner. | Routine/Medium. | Notify owner, confirm need, handle per policy. |
| Approved break-glass rarely used. | Special class. | Readiness tests, usage monitoring, no auto-disable. |
| Seasonal workload with owner, valid schedule. | Exception/Review. | Validate purpose, next use, reduce credential exposure. |
| Logs missing across full 90 days. | Unknown/data-quality risk. | Restore coverage; do not auto-disable from absence of evidence. |

### 21.2. Risk Score Does Not Grant Authority

A high score prioritizes investigation, yet **disabling production services** still requires understanding dependencies and authority (except security incidents with pre-authorized emergency response). A low score likewise never permits keeping sensitive Leaver accounts.

## 22. End-to-End Handling Flow with Approval and Verification

~~~mermaid
flowchart TD
    A["Inventory accounts + credentials + owners"] --> B["Collect qualified usage & coverage"]
    B --> C{"Coverage sufficient?"}
    C -->|"No"| U["UNKNOWN / source gap<br/>owner + remediation"]
    C -->|"Yes"| D["Classify dormancy + lifecycle + risk"]
    D --> E{"Hard revoke? Leaver / confirmed compromise"}
    E -->|"Yes"| F["Security/JML immediate revoke workflow"]
    E -->|"No"| G{"Exception / special account?"}
    G -->|"Yes"| H["Verify purpose, approval, expiry, readiness"]
    G -->|"No"| I["Notify owner + confirm business need"]
    I --> J{"Still needed?"}
    J -->|"Yes"| K["Reconfirm access / narrower scope / review date"]
    J -->|"No"| L["Controlled restriction / disable / deprovision"]
    F --> M["Revoke credentials + session/grants as applicable"]
    L --> M
    M --> N["Target readback + effective access verification"]
    N --> O{"All required paths verified?"}
    O -->|"Yes"| P["Close with audit and evidence"]
    O -->|"No"| Q["Exception / incident with owner and deadline"]
    Q --> N
    H --> P
    K --> P
~~~

### 22.1. Step 1 — Discover and Snapshot

Collect account inventory by system/tenant, principalType, account status, entitlements, owner, and associated credentials. **Read only authorized information**, complying with data security policies.

### 22.2. Step 2 — Qualify Activity

Collect and normalize sign-in/session/API/privileged/workload evidence per account. Use **source provenance, eventTime, retention, and completeness** to decide whether basis exists to identify dormancy.

### 22.3. Step 3 — Correlate JML

Link accounts to Person/Engagement or workload owners. **Leaver/compromise must follow urgent handling paths**; routine dormancy must never delay hard revocations.

### 22.4. Step 4 — Risk and Business Validation

Route findings to verified owners/managers/sponsors; check dependencies, project history, justification to retain, licenses, and opportunities for least-privilege narrowing.

### 22.5. Step 5 — Controlled Action

Per policy: remove unused roles, restrict logins, suspend, disable, revoke credentials/tokens, or deprovision. **No single action suits every account.**

### 22.6. Step 6 — Verify

Read back target accounts/grants and test session/token/API/PAM paths per capabilities. Record `VERIFIED` for checked paths; `UNVERIFIABLE` or `PENDING` for remaining gaps.

## 23. Owner Notifications, Approvals, and Time-Bound Exceptions

Dormant monitoring often touches legitimate users, requiring an **accountable workflow**.

### 23.1. Sample Information in a Review Request

~~~text
Finding ID: DORM-2026-0018
Source: saas-finance-app / tenant-a / account-194
PrincipalType: HUMAN
Person/Engagement: verified current employee (reference only)
Last qualified interactive use: 2026-07-01
Last effective API use: none observed in complete window
Observation coverage: 2026-07-01 through 2026-12-01
Entitlements: Reader + Export (Export unused)
Risk tier: Medium/High because data export permission
Suggested action: remove unused Export role; verify need for account
Owner: application manager
Review dueAt: according to organization policy
Evidence: source snapshot refs and detector version
~~~

### 23.2. Reviewer Outcomes Need Clear Enums

| Decision | Meaning | Conditions |
|---|---|---|
| **CONFIRM_NO_LONGER_REQUIRED** | Account/permission no longer needed. | Route to remediation per workflow. |
| **KEEP_WITH_BUSINESS_JUSTIFICATION** | Still needed for valid duties. | Scope, next review deadline, least privilege. |
| **APPROVED_EXCEPTION** | Special account like seasonal/break-glass. | Reason, owner, compensating controls, expiry. |
| **TRANSFER_OWNER** | Responsible party changed. | Verify source and transfer; never switch via email alone. |
| **NEEDS_INVESTIGATION** | Missing info or suspected risk. | Assign ticket and SLA; never auto-ALLOW. |
| **REJECT_FINDING_DATA_ERROR** | Observation data wrong. | Save evidence, fix pipeline, rerun. |

### 23.3. Never Let Overdue Automatically Become Approved

If a reviewer fails to respond, the state should become `OVERDUE/ESCALATED`, with measures following policy/risk tier. **Silence is neither confirmation to keep rights**, nor authorization to arbitrarily disable critical services.

### 23.4. SoD and Self-Approval

Admin account owners or requesters must not **self-approve keeping special privileges**. Check canonical Person/Engagement rather than treating two distinct account IDs as two independent individuals.

## 24. Disable, Revoke, Delete, and Archive Have Different Effects

| Action | When to Use | Insufficient For |
|---|---|---|
| **Remove entitlements** | Account still needed, specific role unused. | Account/session credentials can still log in. |
| **Suspend/Disable** | Temporarily block logins/provisioned accounts. | Tokens/sessions/app-local credentials remain active. |
| **Revoke sessions** | Stop active sessions from continuing. | PATs/API keys and other direct role grants. |
| **Revoke/rotate credentials** | Invalidate old passwords/keys/tokens/certificates. | Does not automatically delete all entitlements. |
| **Deprovision/Delete user** | No further need for account, per retention/regulations. | Can affect audit identity references and downstream data. |
| **Archive record** | Retain governance evidence for required period. | Does not mean credentials were revoked. |
| **Transfer workload ownership** | Service still needed yet owner/credential unsuitable. | Insufficient if old keys remain valid. |
| **Quarantine/Restrict** | Risky, needs investigation or scope reduction. | Not a final state while residual rights remain open. |

### 24.1. Do Not Delete Hastily While Dependencies Exist

Before disabling/deleting a service principal or system account:
- Check scheduled jobs, integrations, certificates, and downstream dependencies.
- Obtain technical owner confirmation and migration paths.
- Check retention/audit rules and recovery policies.
- Schedule the change window, proper rollback, and monitoring.
- Address residual credentials/roles rather than merely renaming the principal.

### 24.2. Deletion Does Not Always Improve Auditing

If deleting an account strips old logs of identity references or breaks incident lookups, store **protected tombstones/audit references** per retention without keeping credentials or rights. Data deletion policies must follow applicable obligations and privacy rather than infinite retention.


## 25. Restoring or Reactivating Dormant Accounts

An account disabled for dormancy may later be needed again. **Re-enabling an account must not be a simple flip of `disabled=false`**.

### 25.1. Preconditions Before Re-Enabling

1. **Verify subject:** Current Person/Engagement or workload/ownerTeam has authority.
2. **Confirm business need:** Which actions/resources are needed, and for how long.
3. **Check lifecycle:** Not a Leaver, Mover missing roles, expired contract, or incident hold.
4. **Review entitlements:** Re-grant minimal roles only; never restore blanket grants.
5. **Secure credential recovery:** Reset/rotate passwords, API keys, certificates, or factors per policy; never reuse secrets suspected exposed.
6. **MFA, device trust, and sessions:** Enforce current auth requirements; never reopen old sessions/tokens.
7. **Approval/SoD:** Especially for privileged or financial-access accounts.
8. **Audit logging:** Who requested/approved, target, reason, policy, and verified outcome.

### 25.2. Special Case: Rehire

When a former employee returns, the **Joiner/Rehire** workflow establishes a new status; do not by default re-enable the old app account with all E1 permissions. If technical constraints prevent replacing the account, enforce **explicit rebinding and full entitlement review**.

### 25.3. Workload Reactivation

A dormant service principal should only reopen after:
- Valid ownerTeam/deployment confirms.
- New credentials are issued or rotated.
- Scope/issuer/tenant/resources are verified.
- Dependency tests pass in staging where feasible.
- Old tokens cannot reopen uncontrolled access paths.

## 26. Sample YAML Policy for Dormant Account Monitoring

~~~yaml
# Internal illustration; not a standard schema of SCIM, IGA, or any SIEM.
policyId: IDENTITY-DORMANCY-MONITORING
policyVersion: 4
scope:
  accountTypes:
    - HUMAN_EMPLOYEE
    - CONTRACTOR
    - PRIVILEGED
    - WORKLOAD
  excludesFromAutomaticDisable:
    - EMERGENCY_ACCESS
    - APPROVED_SEASONAL_WORKLOAD

activityEvidence:
  requireTrustedSource: true
  requireCompleteObservationWindow: true
  acceptedHumanSignals:
    - SUCCESSFUL_INTERACTIVE_AUTH
    - QUALIFIED_APP_ACTIVITY
  acceptedWorkloadSignals:
    - AUTHORIZED_API_USE
    - VERIFIED_WORKLOAD_RUN
  ignoredForHumanUse:
    - FAILED_LOGIN
    - MFA_CHALLENGE_SENT
    - PASSIVE_DEVICE_HEARTBEAT

classification:
  exampleHumanThresholdDays: 90
  examplePrivilegedReviewDays: 30
  whenNoActivityButCoverageMissing: UNKNOWN_INSUFFICIENT_COVERAGE
  whenNeverUsedAndBeforeStartDate: PREBOARDING
  whenLeaver: ROUTE_TO_JML_REVOKE
  whenConfirmedCredentialCompromise: ROUTE_TO_SECURITY_RESPONSE

review:
  requireOwnerConfirmation: true
  requireIndependentApprovalForPrivilegedRetention: true
  reviewDueBy: POLICY_DEFINED_SLA
  onOverdue: ESCALATE_PER_RISK
  exceptionRequires:
    - purpose
    - owner
    - scope
    - expiresAt
    - compensatingControls

remediation:
  actions:
    - REMOVE_UNUSED_ENTITLEMENTS
    - RESTRICT
    - DISABLE
    - REVOKE_CREDENTIALS_AND_SESSIONS
    - DEPROVISION_WHEN_APPROVED
  requireTargetReadback: true
  unresolvedTargets: OPEN_EXCEPTION_WITH_OWNER
audit:
  recordPolicyVersion: true
  redactSecrets: true
  distinguishRequestedAcknowledgedVerified: true
~~~

### 26.1. Reading the Sample Within Scope

- Day counts like `exampleHumanThresholdDays` are illustrative and must be approved per risk and industry.
- `APPROVED_SEASONAL_WORKLOAD` must not be auto-exempted without current owner/approval.
- `PREBOARDING` does not authorize opening production rights.
- `ROUTE_TO_JML_REVOKE` must take precedence over dormancy review.
- Remediation actions **must not auto-execute from examples** lacking workflow/authorization.

## 27. Pseudocode for Coverage-Aware Dormant Account Classification

~~~text
classifyDormancy(account, now):
    inventory = loadAccountWithTenantIssuerAndOwner(account)
    lifecycle = loadAuthoritativeLifecycle(inventory)
    permissions = loadEffectiveEntitlements(inventory)

    if lifecycle.isLeaverOrExpiredContract(now):
        return LEAVER_REVOKE_PRIORITY
    if confirmedCredentialCompromise(inventory):
        return SECURITY_RESPONSE_PRIORITY

    if account.purpose == EMERGENCY_ACCESS:
        return EMERGENCY_READINESS_REVIEW

    rule = loadVersionedDormancyRule(
        account.principalType,
        permissions.riskTier,
        account.purpose
    )

    if lifecycle.isPreboardingBeforeStartDate(now):
        return PREBOARDING_TRACKING

    signals = collectQualifiedActivityEvidence(
        account,
        rule.observationWindow,
        rule.acceptedSignalTypes,
        trustedSourcesOnly=true
    )

    if not signals.coverageComplete:
        return UNKNOWN_INSUFFICIENT_COVERAGE

    if account.principalType in [SERVICE, WORKLOAD, DEVICE]:
        if not validatePurposeAndExpectedCadence(account):
            return OWNER_DEPENDENCY_REVIEW

    lastUse = signals.latestQualifiedEventTime
    if lastUse is null:
        baseline = authorizedActivationOrCreationDate(account)
        if baseline is unknown:
            return UNKNOWN_INSUFFICIENT_CONTEXT
        if now - baseline < rule.neverUsedGrace:
            return NOT_YET_DUE
        return NEVER_USED_CANDIDATE

    if now - lastUse >= rule.dormancyThreshold:
        return DORMANT_CANDIDATE

    return ACTIVE_OBSERVED
~~~

**This is pseudocode**, not runnable production code. Production policies must handle eventTime/effectiveAt, timezones, concurrency, retries, evidence deduplication, account scopes, and cross-source state discrepancies. `DORMANT_CANDIDATE` is a **review input**, not automatic authorization to disable.

### 27.1. Pre-Action Recheck

A scan job may emit a finding at 08:00 yet execute disablement at 16:00. Recheck:
- Account ID/tenant still refers to the same principal.
- Owner/Engagement and purpose have not changed.
- No new qualified activity occurred.
- Approval remains valid and matches request version.
- No critical new lease/job arose.
- No security event requires routing to a higher-priority workflow.

### 27.2. Never Reset Dormancy on Failed Logins

If an attacker guesses wrong passwords after 90 days, `lastFailedAttemptAt` updates while `lastQualifiedUseAt` remains old. Generate a **separate security finding**; failed attempts do not make the account "actively used by its legitimate owner."

## 28. Illustrative SQL to Find Dormant Candidates

Assume a **normalized snapshot/warehouse** with:
- `accounts`: `tenant_id, account_id, principal_type, created_at, enabled, owner_id, account_purpose`.
- `qualified_activity`: `tenant_id, account_id, event_time, event_type`, containing only **verified valid activity** events.
- `coverage_windows`: proves mandatory sources have complete data across the policy window.

~~~sql
-- Illustrative PostgreSQL SQL; do not run directly without actual
-- schema, access controls, and approved policy thresholds.
WITH last_qualified_use AS (
    SELECT
        tenant_id,
        account_id,
        MAX(event_time) AS last_use_at
    FROM qualified_activity
    WHERE event_type IN (
        'SUCCESSFUL_INTERACTIVE_AUTH',
        'QUALIFIED_APP_ACTIVITY'
    )
    GROUP BY tenant_id, account_id
)
SELECT
    a.tenant_id,
    a.account_id,
    a.principal_type,
    a.owner_id,
    a.created_at,
    l.last_use_at,
    c.coverage_start,
    c.coverage_end
FROM accounts AS a
LEFT JOIN last_qualified_use AS l
    ON l.tenant_id = a.tenant_id
   AND l.account_id = a.account_id
JOIN coverage_windows AS c
    ON c.tenant_id = a.tenant_id
   AND c.account_id = a.account_id
WHERE a.enabled = TRUE
  AND a.principal_type = 'HUMAN_EMPLOYEE'
  AND a.account_purpose <> 'EMERGENCY_ACCESS'
  AND c.coverage_start <= (CURRENT_TIMESTAMP - INTERVAL '90 days')
  AND c.coverage_end >= CURRENT_TIMESTAMP
  AND (
        (l.last_use_at IS NOT NULL
         AND l.last_use_at < (CURRENT_TIMESTAMP - INTERVAL '90 days'))
        OR
        (l.last_use_at IS NULL
         AND a.created_at < (CURRENT_TIMESTAMP - INTERVAL '90 days'))
      );
~~~

### 28.1. Crucial Caveats About This Query

1. It generates only a **candidate list**, without checking HRIS/Leaver, Mover, Start date, business exceptions, approvers, indirect API use, or actual resource grants.
2. `coverage_windows` here is a **conceptual table**; real systems must prove zero gaps and source sufficiency per app, not just two timestamps.
3. The query selects only `HUMAN_EMPLOYEE`: **never apply to workloads or break-glass**.
4. `last_use_at IS NULL` does not automatically mean never-used if activity bypassed the pipeline or retention expired.
5. `CURRENT_TIMESTAMP` and timestamp comparisons require consistent timezone/clock handling.
6. Handle account ID changes, recreated accounts, tenant migrations, and late events.
7. If an account was created prior to Start date, elapsed time since `created_at` is unsuitable for concluding dormancy.
8. Accounts disabled in one target yet enabled in another require per-target inventory.

### 28.2. Why Not Write DELETE Directly in SQL?

A detection report must never execute `DELETE FROM accounts WHERE last_use_at < ...`. Account deletion requires **authorization, dependency analysis, retention, audit, and target verification**. Queries are for **classification and inspection**, not deletion authority.

## 29. Finding and Remediation Data Model

### 29.1. Entities to Separate

| Entity | Typical Fields | Role |
|---|---|---|
| **AccountRecord** | accountId, issuer/tenant, type, enabled, createdAt. | Object under inspection. |
| **OwnerBinding** | personId/engagementId or ownerTeam, validFrom/To. | Accountability and eligibility. |
| **ActivityEvidence** | source, eventType, eventTime, evidenceRef. | Usage evidence. |
| **CoverageCertificate** | source, window, freshness, gaps, validatedAt. | Proves data sufficiency/insufficiency. |
| **EntitlementSnapshot** | resource, role, source, effectiveAt/version. | Risk of current rights. |
| **DormancyFinding** | findingId, threshold, lastUse, state, riskTier, policyVersion. | Classification decision. |
| **ReviewDecision** | reviewer, outcome, scope, expiry, reason, SoD check. | Approval/exception. |
| **RemediationTask** | target, requestedAt, acknowledgedAt, verifiedAt, result. | Action on target system. |
| **Exception** | owner, residualRisk, mitigation, dueAt, status. | Paths that cannot yet be closed. |
| **AuditEvent** | actor, action, source/target refs, timestamp. | Traceability and auditing. |

### 29.2. Hypothetical JSON

~~~json
{
  "eventType": "DORMANT_ACCOUNT_FINDING",
  "schemaVersion": "dormancy-finding-v1",
  "findingId": "dorm-20261201-0018",
  "evaluatedAt": "2026-12-01T10:00:00+07:00",
  "tenantId": "tenant-a",
  "applicationId": "finance-saas",
  "accountId": "acct-194",
  "principalType": "HUMAN",
  "personId": "person-1042",
  "engagementId": "EMP-5812",
  "accountEnabled": true,
  "createdAt": "2025-11-01T09:00:00+07:00",
  "lastQualifiedUseAt": "2026-07-01T13:00:00+07:00",
  "activityEvidenceRefs": ["activity-ref-881"],
  "observationCoverage": {
    "start": "2026-07-01T00:00:00+07:00",
    "end": "2026-12-01T10:00:00+07:00",
    "complete": true,
    "sources": ["saas-auth", "saas-api"]
  },
  "policyId": "IDENTITY-DORMANCY-MONITORING",
  "policyVersion": 4,
  "thresholdDays": 90,
  "dormancyState": "DORMANT_CANDIDATE",
  "riskTier": "HIGH",
  "entitlementRefs": ["finance-export-grant"],
  "reviewOwner": "finance-application-owner",
  "nextAction": "OWNER_REVIEW",
  "evidenceIntegrityRef": "evidence-bundle-772"
}
~~~

**Hypothetical JSON**, not a SCIM/IdP standard. Account IDs and timestamps are illustrative only. Never store raw credentials/tokens in findings; store references sufficient for controlled investigation.

### 29.3. Remediation States to Separate

~~~text
FINDING_CREATED
OWNER_REVIEW_PENDING
OWNER_CONFIRMED_NO_NEED
DISABLE_REQUESTED
DISABLE_ACKNOWLEDGED
ACCOUNT_DISABLED_READBACK
CREDENTIALS_REVOKED_READBACK
SESSION_ACCESS_VERIFIED_DENIED
REVOKED_VERIFIED
CLOSED
~~~

Never jump straight from `DISABLE_REQUESTED` to `CLOSED`. For apps lacking readback APIs, use `UNVERIFIABLE` with a risk owner and compensating mitigations.

## 30. Case Study 1 — SSO Works Yet App lastLogin Does Not Update

**Hypothetical context:** User Ha is ACTIVE with daily IdP logins. SaaS A reports `lastLogin` 150 days ago, so the detector proposes disablement. The app owner explains recent accesses use SSO auto-sessions, while `lastLogin` updates only on local password logins.

### 30.1. Indicators

| Source | Observation |
|---|---|
| **HRIS** | Ha is ACTIVE. |
| **IdP** | Logs in daily. |
| **SaaS `lastLogin`** | 150 days ago. |
| **SaaS API/action audit** | Report read activity within the week. |
| **Observation coverage** | App local password log is complete yet does not cover all access. |

### 30.2. Right Conclusion

- Do not conclude the **SaaS A account is wholly dormant** from one field.
- Can state **no recent local-password login**, while SSO/API activity proves actual usage.
- Fix the data contract or combine app action logs to identify qualified use.
- Never disable users based on a semantically misunderstood snapshot.

### 30.3. Lesson

**LastLogin depends on source and protocol.** Each vendor defines activity differently; verify evidence coverage and field semantics before automating disablement.

## 31. Case Study 2 — Leaver Leaves Forgotten Local Admin Account

**Hypothetical context:** Employee Binh left three months ago. Their IdP account was disabled, yet the SaaS admin portal still keeps local admin `admin-binh` enabled. No logins for 120 days.

### 31.1. Classification

~~~text
Account: admin-binh (local SaaS)
HRIS: Engagement TERMINATED three months ago
Last login: 120 days ago
Role: SUPER_ADMIN
Current state: ENABLED

Priority: LEAVER_RESIDUAL_PRIVILEGED_ACCESS
Secondary signal: dormant
~~~

### 31.2. Handling

1. Confirm identity mapping to Person/Engagement Binh.
2. Prioritize incident/JML revocation per policy rather than waiting for 90-day dormancy review.
3. Inspect sessions/PATs/local passwords/recovery methods and direct grants.
4. Disable/revoke under effective authority.
5. Read back and verify admin API/login no longer accepts credentials in scope.
6. Assess access/actions from termination effectiveAt until block.
7. Document residual-access window, root cause, and fix inventory/connectors.

### 31.3. Lesson

A dormant account can be a **symptom of incomplete offboarding**; do not title the ticket "unused account cleanup" when a Leaver account holds high privileges.

## 32. Case Study 3 — Quarterly Reporting Workload Misclassified as Dormant

**Hypothetical context:** Service principal `quarterly-report-runner` runs at each quarter-end. After two months without activity, a generic detector proposes locking it due to a 60-day threshold.

### 32.1. Checking Evidence

- Scheduler shows an owner-approved quarterly calendar and valid deployment.
- Last API use matches last quarter; logs match cadence.
- OwnerTeam and dependency graph are complete.
- Credentials/certificates are bounded and safely stored, with no suspected compromise.
- Privileges cover one specific report only; no admin scope.
- Could use JIT/short-lived credentials instead of holding long-lived secrets.

### 32.2. Right Decision

**Do not auto-disable using human account rules.** Retain under `APPROVED_PERIODIC_WORKLOAD` with expiry/review date, monitor next scheduled run, and lower exposure via short-lived tokens/credentials. If the job is decommissioned, revoke immediately regardless of threshold.

### 32.3. Lesson

**Expected cadence and business purpose are essential** to classify dormancy for machine identities.


## 33. Case Study 4 — Break-Glass Locked by Dormancy Job

**Hypothetical context:** An organization maintains emergency account `break-glass-1` for when the primary IdP fails. The account rarely logs in; an automation applies the standard 90-day employee threshold and disables it for "non-use."

### 33.1. Consequences

During an outage, the IAM team cannot access the recovery path because break-glass is disabled; re-enabling it requires accessing the broken IdP itself. This is a **circular dependency creating continuity risk**, not an account-hygiene win.

### 33.2. Proper Design

1. Separate purpose `EMERGENCY_ACCESS` in the account catalog.
2. Exempt from regular user dormancy auto-disable.
3. Require owner, escrow, credential custody, and MFA/controls compatible with emergency capability.
4. Conduct approved, audited readiness tests without leaving permanent privileged sessions open.
5. Every real usage triggers alerts, actor attribution, incidentRef, and independent post-review.
6. Monitor certificate/key expiry, rotation, and whether real targets still accept the credential.
7. Close sessions/rotate/revoke after events per policy, ensuring no residual access remains.

### 33.3. Lesson

**"Rarely used" can be the desired state** of an emergency account. The right control is **readiness + usage detection + governance**, not deleting on silence.

## 34. Case Study 5 — Rehire and Never-Activated Account

**Hypothetical context:** Lan resigned in June and was rehired in December. An old app still has an account with the same email, `lastLogin` null because the vendor recently changed logging. IGA sees Lan newly ACTIVE and plans to re-enable the old app account with previous permission groups.

### 34.1. Hidden Risks

| Data | Point to Note |
|---|---|
| **Same email** | Does not prove the same Engagement or current owner. |
| **New HRIS Engagement** | Entitlements must reflect new duties. |
| **Old app account** | May hold direct roles, PATs, old factors, and recovery settings. |
| **`lastLogin=null`** | May reflect data migration/retention rather than never-used. |
| **Old SSO sessions** | Must not be resurrected when app account is re-enabled. |
| **New manager/department** | May require fresh SoD/approvals. |

### 34.2. Decision

- Verify canonical Person and new Engagement, not email alone.
- Treat the old account as an **identity/linking review** and credential risk if secrets remain.
- Apply E2 roles per least privilege, stripping unapproved direct grants.
- Issue current factors/credentials, establish new sessions, never reactivate old token families.
- Verify target readback and effective access while keeping E1 audit history separate.

### 34.3. Lesson

**Dormancy findings, never-used state, and rehire authorization are separate issues.** A null value must never bypass the full identity lifecycle.

## 35. Threat Model, Privacy Protection, and Automation Risks

### 35.1. Threat Model

| Risk | Manifestation | Control |
|---|---|---|
| **Account forgotten** | Long-unused enabled account with sensitive roles. | Inventory + least privilege review. |
| **Offboarding gap** | Leaver keeps app-local account or PAT. | Person/Engagement correlation + verified revoke. |
| **Activity log blind spot** | SSO/API unseen despite active access. | Multi-source coverage and data contracts. |
| **False activity inflation** | Heartbeats or failed logins reset clock. | Qualified activity taxonomy. |
| **Malicious activity after dormancy** | Unusual login after months of silence. | Risk correlation with device/session/resource. |
| **Credential misuse** | Former employee's API key still used. | Credential inventory, rotation, workload owner. |
| **Denial of service from auto-disable** | Seasonal service job locked. | Principal-specific policies, dependency verification. |
| **Emergency access unavailability** | Break-glass disabled by dormancy job. | Dedicated governance and readiness testing. |
| **Source tampering** | Admin edits `lastUsed` or deletes logs. | Provenance, audit integrity, and SoD. |
| **Event ordering race** | Fresh usage event arrives after disablement. | Pre-action recheck, versioning, remediation correction. |
| **Cross-tenant identity collision** | Accounts with same name/ID wrongly merged. | Issuer/tenant namespaces, stable IDs. |
| **Privacy overcollection** | Collecting excessive behavioral detail to measure "use." | Data minimization, scoped queries, retention. |
| **Unreviewed exception** | Indefinite exemption retains excess rights. | Owner, expiry, review, compensating controls. |
| **Recovery bypass** | Account re-enabled with old roles/sessions. | Full identity/credential/entitlement revalidation. |

### 35.2. Activity Data Can Be Sensitive

Login and application action data reflect work habits, network locations, and activity details. Collect only **data needed to evaluate account access** for authorized purposes:
- Prefer event type, timestamp, source, account/owner reference, and resource class.
- Never put raw passwords, OTPs, session cookies, access/refresh tokens, PATs, or private keys into logs.
- Minimize IP/location or use network classes when sufficient.
- Scope access to IAM/SOC/app owners, auditing queries/exports.
- Enforce retention/deletion per policy and regulations without claiming a universal duration.
- Protect backups, reporting pipelines, and log extracts against unauthorized access.

### 35.3. Never Use Dormancy to Judge Human Productivity

An app without logins does not prove someone "is not working." IAM addresses **whether an account/permission needs to exist and is secure**, not personal performance or behavior. Use data strictly for approved purposes with proper limits.

### 35.4. Prevent Approval Fraud

Admin account owners must not self-approve indefinite exemptions for themselves. Combine independent reviews, scoped approvals, SoD, expiries, and history. Even if a detector/source is manipulated, never use `dormancy=false` to bypass hard JML revocations.

## 36. Dormant Account Monitoring Test Matrix

Testing must cover **detection, evidence completeness, principal classification, approvals, remediation, and effective-access readback**. Expected outcomes below are illustrative targets; adjust thresholds and actions to approved policy.

| ID | Preconditions & Test Actions in Authorized Environment | Expected |
|---|---|---|
| **DA-01** | Enabled human account, 120 days no qualified use, complete coverage, 90-day threshold. | DORMANT_CANDIDATE + review, not auto-deleted. |
| **DA-02** | Human account with valid login yesterday. | ACTIVE_OBSERVED, not misclassified dormant. |
| **DA-03** | Account has no login yet verified API activity yesterday. | Do not declare entire principal inactive; classify interactive use separately. |
| **DA-04** | Account has 100 recent failed logins, no successful use. | Does not reset dormancy clock; raises separate security finding. |
| **DA-05** | MFA challenge sent, unverified. | Does not count as qualified successful login. |
| **DA-06** | SaaS `lastLogin=null` yet source lacks historical coverage. | UNKNOWN_INSUFFICIENT_COVERAGE. |
| **DA-07** | IdP SSO success and SP actions this week, old SP lastLogin. | Correlation uses actual app activity, no auto-disable. |
| **DA-08** | Qualified use event arrives late before disable step. | Pre-action recheck cancels/adjusts remediation per policy. |
| **DA-09** | Joiner before Start date, no login yet. | PREBOARDING, not routine dormant. |
| **DA-10** | Joiner past Start date without login, complete coverage. | NEVER_USED_CANDIDATE, check onboarding/helpdesk. |
| **DA-11** | Mover keeps old admin group, recently unused. | Review/revoke per Mover entitlements without waiting for threshold. |
| **DA-12** | Enabled Leaver account retains PAT. | Leaver security/JML priority, handle credentials/sessions. |
| **DA-13** | ACTIVE user logs in daily, unused admin entitlement. | UNUSED_ENTITLEMENT finding, not dormant account. |
| **DA-14** | One Person has two local/SSO accounts. | Separate account IDs, link to authoritative Person. |
| **DA-15** | Email reassigned to another Person. | Do not merge accounts/persons by email alone. |
| **DA-16** | Rehire Engagement E2, old E1 session/token. | Old credentials/sessions must not reactivate. |
| **DA-17** | Contractor past contract expiry still logging in. | Contractor termination workflow, not just dormancy. |
| **DA-18** | Federated partner account without internal IdP logs. | UNKNOWN/check SP/partner evidence, do not rush dormancy. |
| **DA-19** | Quarterly workload, 60 days without use. | Use expected cadence and owner exception, avoid auto-disable. |
| **DA-20** | Workload ownerTeam deleted, credential still enabled. | Orphan/high-priority review and dependency check. |
| **DA-21** | Personal PAT still calls API after owner Leaver. | Residual access finding, credential migration/revocation. |
| **DA-22** | Break-glass rarely used, valid readiness. | No auto-disable; continue monitoring usage/expiry. |
| **DA-23** | Break-glass used without approved incident. | Security alert/independent review. |
| **DA-24** | Device retired yet certificate still valid. | Device/PKI revocation workflow, not just user dormancy. |
| **DA-25** | App-local admin missing from IdP inventory. | Discovery adds local account/path. |
| **DA-26** | SCIM `active=false` ACKed yet local session remains. | Do not mark verified until target access is blocked or scope disclosed. |
| **DA-27** | SaaS group removed, direct local role remains. | Reconciliation detects residual effective grant. |
| **DA-28** | Overdue reviewer, no response. | Escalate per policy; never auto-approve. |
| **DA-29** | Person with two accounts self-approves keeping privileged role. | SoD conflict caught via canonical Person. |
| **DA-30** | Approved exception expires. | Require review/revoke; never auto-renew indefinitely. |
| **DA-31** | Re-enable dormant human account. | Identity proofing, current approval/roles, new credentials/sessions. |
| **DA-32** | Disabling service principal with critical dependencies. | Pre-action dependency gate/owner validation, avoid breaking valid jobs. |
| **DA-33** | Source logs missing for one tenant over 90 days. | UNKNOWN/coverage alert, do not treat as zero activity. |
| **DA-34** | Duplicate events from retries. | Deduplicate without counting twice while keeping provenance. |
| **DA-35** | Account enabled in tenant A, disabled in tenant B. | Separate status per target/tenant, do not report globally disabled. |
| **DA-36** | Revoke requested yet target API still accepts token. | FAILED/OPEN residual access, not VERIFIED. |
| **DA-37** | Disabled account still present in audit retention. | Do not confuse archive record with active permissioned account. |
| **DA-38** | Testing 90-day detection with only 30 days of log history. | Insufficient coverage/threshold, not fabricated outcome. |
| **DA-39** | Unused role yet account has valid duties. | Least-privilege role cleanup, not account disablement. |
| **DA-40** | Null lastUsed, createdAt well before future Start date. | Preboarding logic, do not treat createdAt as active baseline. |

### 36.1. Key Invariants

~~~text
Leaver effective revoke must not wait for dormant threshold.
A dormant candidate is not automatically authorized for deletion.
Missing activity telemetry must not be interpreted as verified zero use.
Failed login and MFA challenge sent are not qualified successful use.
Break-glass accounts require separate readiness policy.
Machine/workload dormancy must use expected cadence and resource use.
A role unused does not imply the whole account is dormant.
Disabled at one IdP does not prove all active tokens are invalid.
Target ACK is not effective-access verification.
Rehire does not inherit old Engagement permissions automatically.
Review overdue does not equal approved exception.
Verified revoke requires scope-specific target evidence.
~~~

### 36.2. Test Legitimate Paths Too

Testing only negative cases allows a rule that disables everything to claim a fake "zero dormant accounts" score. Verify **legitimate users, quarterly jobs, and break-glass** retain policy-compliant paths while **Leavers and unneeded accounts** are handled properly.

### 36.3. Controlled Testing

Use staging tenants, dummy accounts, test tokens/credentials, calendar fixtures, and mock audits. Never test with other people's credentials or disable production services to prove a detector. After testing, clean up and read back all test grants, tokens, accounts, and exceptions.


## 37. Dormant Account Monitoring KPIs and Reporting

Metrics must measure **coverage, classification quality, actual permission handling, and risk**, not just disabled account counts.

### 37.1. Suggested KPIs

| KPI | Definition/Interpretation | Note |
|---|---|---|
| **Account inventory coverage** | Inventoried in-scope accounts/principals ÷ authoritative source population. | Requires independent inventory, not ingested sample as denominator. |
| **Activity evidence coverage** | Accounts with sufficient qualified activity sources for policy window ÷ monitored accounts. | Do not count `lastLogin=null` as sufficient coverage. |
| **Dormant candidate rate** | Detected candidates ÷ in-scope accounts with sufficient evidence. | Never mix UNKNOWN into dormant. |
| **Verified dormant rate** | Findings confirmed dormant by reviewers ÷ findings with conclusive outcomes. | Depends on sampling/risk tier. |
| **Never-used rate** | Accounts past grace without qualified use ÷ accounts in relevant cohort. | Exclude preboarding from improper denominators. |
| **Orphaned account rate** | Accounts lacking authoritative owner ÷ in-scope accounts. | Especially crucial for local admins and workloads. |
| **Dormant privileged exposure** | Enabled privileged dormant accounts or grants with sensitive rights. | Should also report count of effective permission paths. |
| **Post-Leaver residual access** | Accounts/credentials/resources still permitted post-termination against policy. | Measure by effectiveAt and PEP evidence. |
| **Review completion SLA** | Findings resolved on time ÷ findings due. | Exclude auto-approved overdues. |
| **Owner response latency** | From notification to valid decision. | Separate app owners, managers, sponsors. |
| **Disable/deprovision success** | Targets reaching expected state and readback ÷ targets requiring action. | Provider ACK does not count as VERIFIED. |
| **Effective revoke verification** | Access paths verified unusable ÷ required paths. | Separate PATH_UNVERIFIABLE. |
| **Session/token residual** | Tokens/APIs/sessions still accepted after revocation actions. | Frequently missed risk. |
| **False dormant findings** | Findings proven wrong by telemetry or account purpose ÷ conclusive findings. | Trace error source and fix detector. |
| **Special account exception hygiene** | Break-glass/seasonal exceptions with owner, expiry, controls ÷ total needing exception. | Special accounts still require review. |
| **Telemetry freshness / gaps** | Lag and missing windows per IdP/app/PAM/API. | Never infer 0 activity during collector outages. |
| **Service dependency incidents** | Job/app outages from mistakenly disabling accounts. | Track automation risk. |
| **Recovery/re-enable compliance** | Reactivations with complete identity/approval/credential/role review ÷ total reactivations. | Prevent resurrecting E1 privileges. |
| **License reclamation** | Licenses reclaimed after verified deprovisioning. | Secondary benefit only, never replaces security goals. |

### 37.2. Hypothetical Report

~~~text
DORMANT ACCOUNT MONITORING — EXAMPLE ONLY
As-of: 2026-12-01 10:00 +07:00
Scope: Workforce + 8 SaaS apps + 2 privileged directories

Accounts inventoried in scope: 5,000
Accounts with sufficient activity evidence: 4,600
Accounts with insufficient coverage: 400

Among 4,600 fully observed:
  Active/meaningful use within policy window: 4,100
  Dormant candidates: 400
  Never-used candidates: 100

Candidate review outcomes:
  Verified no longer required: 260
  Confirmed still needed with justification: 80
  Incorrect due to source semantics: 60
  Awaiting review: 100

Remediation:
  Targets disabled/roles revoked and verified: 180
  Targets pending owner/connector/dependency: 80
  Confirmed post-Leaver residual privileged paths: 2
  Emergency accounts excluded from auto-disable: 6
  Open exception items beyond due date: 12

Priorities:
  1. Contain two confirmed Leaver privileged residual paths.
  2. Fix 400 accounts with incomplete activity coverage.
  3. Resolve 12 overdue exceptions.
  4. Verify outstanding deprovision paths before reporting closure.
~~~

**All figures are hypothetical.** `Candidate review outcomes` total 500 (260 + 80 + 60 + 100), matching 400 dormant candidates + 100 never-used candidates; `remediation` 180 + 80 = 260 confirmed no-longer-required. One cannot claim "100% of accounts safe" because 400 accounts lack evidence and two Leaver privileged paths are confirmed residual.

### 37.3. Denominators That Must Be Disclosed

- Which apps, tenants, IdPs, and principal types are in scope?
- Which coverage period and which sources have complete data?
- Which thresholds apply to humans, privileged accounts, and workloads?
- Are disabled accounts included in the denominator?
- How many local admins/PATs remain outside inventory?
- How many findings are candidates vs verified?
- Are there credential/session paths that could not be read back?

### 37.4. Risk-Tiered KPIs

A 5% overall dormancy rate may matter far less than **one orphaned production admin account**. Reports should break down by **privileged status, resource sensitivity, JML state, credential exposure, and evidence certainty**, avoiding raw overall averages alone.

## 38. Runbook for Investigating and Handling Dormant Accounts

### Step 1 — Identify Finding, Scope, and Source State

Gather:
- `findingId`, `policyVersion`, `evaluatedAt`.
- `issuerId/tenantId/accountId` and target application.
- `principalType`, owner/Person/Engagement/workload.
- `lastQualifiedUseAt`, source type, and coverage window.
- Account state, entitlements, credential/session refs, risk tier.

**Never put passwords, PATs, access/refresh tokens, or session cookies into tickets.**

### Step 2 — Verify Reliability of Dormancy Conclusion

Gather evidence:
- SSO/app local logins, resource actions, and token use.
- Job logs, API gateway, STS/PKI for workloads.
- MDM/device logs if relevant (never treating heartbeats as human activity).
- Pipeline lag, missed pages, rate limits, retention, and source schemas.
- Account migrations/renames/tenant scopes mismatching IDs.

If coverage is insufficient, transition to `UNKNOWN_INSUFFICIENT_COVERAGE`; do not assert dormant.

### Step 3 — Verify Authoritative Lifecycle

- **Leaver/contract expired:** route to revocation workflow per effectiveAt.
- **Mover:** revoke unneeded permissions even if the account is active.
- **Joiner/preboarding:** distinguish not-yet-started from never-used post-activation.
- **Rehire:** verify new Engagement and new roles.
- **Service/workload:** ownerTeam, purpose, schedule, and dependencies.
- **Break-glass:** classify separately, verify readiness and any unusual usage.

### Step 4 — Assess Privileges and Impact

Review:
- Direct/nested RBAC/ABAC roles.
- PAM/JIT standing eligibility, active elevations, vault/SSH keys.
- API/PATs, refresh/access token families, device certificates.
- Local admins, alternate sign-ins, shared technical credentials.
- Sensitive data, production/OT availability, and impacted people.

### Step 5 — Accountable Notification and Review

Send findings with evidence refs to verified owners. Set deadlines, escalation, and SoD per risk tier. When owners confirm still needed, record **reason, scope, next review**; when unneeded, open remediation. Never let silence become unconditional keep/disable outside policy.

### Step 6 — Execute Controlled Actions

Per risk level and target capability:
- Remove unused roles/entitlements.
- Restrict or disable logins for unneeded accounts.
- Revoke API keys/PATs/refresh tokens/sessions and matching PAM eligibility.
- Rotate service credentials on migration.
- Deprovision/delete per retention and approved workflows.
- Preserve auditability and valid recovery mechanisms.

### Step 7 — Readback and Effective Access Checks

Conclude `REVOKED_VERIFIED` within scope only with evidence that:
- Account/role state is accurate at target.
- Related credentials/sessions were revoked per system capabilities.
- API/PEP no longer permits out-of-policy actions in authorized tests.
- Unverifiable paths carry exceptions, owners, and mitigations.
- No jobs/credentials were overlooked outside detection scope.

### Step 8 — Close and Improve

Store evidence, root cause, verified subjects, user/owner outcomes, timestamps, policies, targets, and audits. If sources erred, update data contracts and rerun detectors; if Leavers retained rights, fix JML reconciliation/connectors/session handling.

## 39. Operating Model and Responsibilities

| Role | Responsibility |
|---|---|
| **HRIS/People Ops** | Person, Engagement, Start/End/Move dates, employee and contractor status. |
| **IAM/IGA** | Inventory/linking, access reviews, entitlements, JML deprovision workflows. |
| **IdP/Directory owner** | Account sign-in state, auth evidence, session/token behavior. |
| **Application/SaaS owner** | Local accounts/auth, app activity semantics, business need, target readback. |
| **PAM/Privileged owner** | Admin/break-glass classification, privilege grants, JIT evidence. |
| **Workload/Platform owner** | Service principals, job calendars, deployments, credential lifecycles. |
| **UEM/EDR/PKI owner** | Device identities, machine certificates, posture, revocation evidence. |
| **SOC/Detection** | Dormant account misuse, suspicious reactivations, compromised credentials. |
| **Data/SIEM engineering** | Activity collection, normalization, timestamps, source health, dedup. |
| **Security/Risk governance** | Thresholds, exceptions, risk tiers, SoD, policy approvals, residual risk. |
| **Compliance/Privacy** | Purpose/retention, data minimization, access controls, audits. |
| **Internal Audit** | Independent evaluation of evidence and control effectiveness. |

### 39.1. Authoritative Sources Must Be Per-Attribute

HRIS may be authoritative for Engagements; app owners for business purpose; IdP for authentication events; API gateway for resource use; PKI for certificates; PAM for privileges; asset inventory for device ownership. **No single table is inherently trustworthy for every attribute.**

### 39.2. Change Management

When changing IdP/SSO connectors, onboarding SaaS apps, altering token TTLs, migrating tenants, updating SCIM mappings, or introducing scheduled job runners, update:
- Activity semantics and source inventory.
- Account identity correlation.
- Policy thresholds and exceptions.
- Regression tests for detection/revocation.
- Report scope/denominators and data retention.
- Owners and escalation routes.

### 39.3. Controlled Rollout Rules

Do not deploy broad auto-disablement unless:
- Activity source coverage is proven.
- Workload/break-glass inventories exist.
- Recovery procedures for accidentally locked critical services are tested.
- JML effectiveAt and identity mappings are reliable.
- Dry runs/shadow findings and manual reviews for high-risk accounts are in place.
- Target outcomes can be verified.

## 40. Common Mistakes in Dormant Account Monitoring

| Mistake | Consequence | Remedy |
|---|---|---|
| **Null lastLogin = account never used.** | Erroneous locks due to missing telemetry. | Check history, data semantics, coverage. |
| **One threshold for all principal types.** | Break-glass/quarterly services get locked. | Policies by principalType, purpose, and risk. |
| **Counting failed logins as activity.** | Attacks reset dormancy clocks. | Qualified successful use only; failures are security signals. |
| **Checking IdP only.** | Misses SaaS local, PATs, SSH/DB, API access. | Inventory all auth/credential paths. |
| **SSO login = every app used.** | Falsely marks unused SaaS accounts active. | App/RP/resource usage evidence. |
| **No login = no credential activity.** | PATs/refresh tokens still run. | Token/API/workload audits. |
| **Email as sole join key.** | Misidentifies Persons on rename/rehire. | Issuer/tenant/stable IDs and Engagements. |
| **Waiting 90 days for Leavers.** | Residual access post-termination. | Prioritize JML hard revocations. |
| **Waiting for dormancy to review admin grants.** | Privilege creep persists. | Continuous/role/SoD access reviews. |
| **Disabling break-glass for rare use.** | Loses incident recovery channel. | Dedicated readiness/exemption policies. |
| **Disabling service principals lacking interactive login.** | Production job outages. | Expected cadence, job/API use, dependency analysis. |
| **Ignoring Start date.** | Preboarding flagged dormant. | Lifecycle-aware baselines. |
| **Auto-approving when owners fail to reply.** | Indefinite permission retention. | Escalation, risk-based policies. |
| **Letting owners self-retain indefinite admin rights.** | SoD/self-approval risk. | Independent approvals, expiries. |
| **SCIM ACK = all permissions revoked.** | Sessions/API keys stay active. | Target readback, PEP verification. |
| **Deleting accounts without revoking tokens.** | Access paths keep working. | Credential/session/grant inventory. |
| **Re-enabling with old roles.** | Rehires/transfers inherit excess rights. | Identity proofing + current role approvals. |
| **Collector outage ⇒ zero activity.** | Widespread false dormancy findings. | Source heartbeats/coverage validation. |
| **Reporting system-wide dormancy rate only.** | Masks critical admin/Leaver findings. | Risk-tiered KPIs and paths. |
| **Deleting audit records on deprovision.** | Breaks incident traceability. | Tombstones/evidence retention per policy. |
| **Over-collecting user behavior.** | Privacy/exposure risk. | Purpose limitation, minimization, access audits. |
| **Treating reviewer ACK as access gone.** | False closure verdicts. | Verify effective access at targets. |

## 41. Dormant Account Monitoring Implementation Checklist

### 41.1. Inventory and Identity

1. Have accounts been inventoried across **IdP, directory, SaaS, PAM, APIs, cloud/workloads, and local auth paths**?
2. Are **HUMAN, CONTRACTOR/GUEST, PRIVILEGED, EMERGENCY, SERVICE/WORKLOAD, and DEVICE** distinguished?
3. Does every account have stable **issuer/tenant/accountId** without merging by email alone?
4. Do human accounts link to verified current/past **Person/Engagement**?
5. Do workload accounts record **ownerTeam, purpose, expected cadence, and dependencies**?
6. Are **orphan accounts** and **unused entitlements** detected separately from dormant accounts?

### 41.2. Activity and Evidence

7. Does every source clearly define `lastLogin`/`lastUsed`/`lastActivity` and interactive vs non-interactive?
8. Is **app/API/session/token/privileged/workload usage** data available where needed?
9. Are **failed logins, sent MFA challenges, and device heartbeats** excluded from qualified human use per policy?
10. Are **full observation windows, retention, ingestion lag, and source outages** tracked?
11. Are `NULL` or missing logs separated between **NEVER_USED** and **UNKNOWN**?
12. Are **eventTime, effectiveAt, ingestedAt, evaluatedAt, and timezones** separated?
13. Are deduplication/retry handling and finding updates on late events implemented?
14. Are provenance verified and logs protected against spoofing/tampering?

### 41.3. JML and Special Accounts

15. Are Joiners before Start date distinguished from never-used post-activation?
16. Do Movers review **unused old roles/privileges** without waiting for dormancy thresholds?
17. Are Leavers and expired contractors **hard-revoked** per effectiveAt?
18. Do Rehires undergo **new Engagement**, credential/role/current approval re-verification?
19. Do break-glass accounts have **readiness, independent reviews, and alerts**, never auto-disabled?
20. Do services/workloads have appropriate **expected schedules, API/token use, and ownerTeams**?
21. Do device/machine accounts separately account for **asset lifecycle, credentials/PKI, and UEM telemetry**?
22. Are **PAM JIT/standing admins, SoD, and direct grants** reviewed?
23. Are PATs/API keys belonging to Leaver Persons detected if still active?

### 41.4. Workflow and Revocation

24. Do candidates carry **review owner, dueAt, policyVersion, riskTier, and evidence refs**?
25. Are non-responding reviewers **escalated** rather than auto-approved per policy?
26. Do exceptions record **purpose, owner, scope, expiry, and compensating controls**?
27. Is there a pre-action recheck to avoid locking accounts with fresh qualified activity?
28. Before disabling service principals, are **dependency validation and safety plans** required?
29. Are **role removal, restriction, disablement, session/key revocation, deletion, and archiving** distinct?
30. Do SCIM/IdP/PAM actions perform **target state readback**?
31. Is **API/session/token/credential effective denial** verified within appropriate scope?
32. Do `UNVERIFIABLE` paths receive tickets, owners, mitigations, and dueAt?
33. Does re-enabling require **identity proofing, approvals, least privilege, credential rotation, and new sessions**?

### 41.5. Testing, Measurement, and Data

34. Are there positive/negative tests for **active humans, Leavers, preboarding, privileged, break-glass, and seasonal workloads**?
35. Are there tests for **null lastLogin, outages, delayed events, duplicates, and cross-tenant mappings**?
36. Are there tests for **SCIM ACK with usable tokens**, direct grants, and API sessions?
37. Do KPIs state **denominators, coverage, UNKNOWN, risk tiers, and effective revocations**?
38. Are **PII, raw secrets, audit trails, retention, and exports** protected per policy?
39. Are source schemas/policies reviewed after **IdP/SSO/SCIM/app migrations**?
40. Is cleanup of test accounts/credentials verified without disrupting live services?

## 42. Conclusion: Dormancy Is a Signal to Verify, Not an Automatic Lock Trigger

~~~text
ACCOUNT INVENTORY
    Account / Issuer / Tenant / PrincipalType
                    ↓
AUTHORITATIVE LIFECYCLE & OWNER
    Person–Engagement / Workload / Asset
    Joiner–Mover–Leaver + Business purpose
                    ↓
QUALIFIED ACTIVITY EVIDENCE
    Interactive login + SSO / App actions
    API / PAT / Token / PAM / Machine use
                    ↓
COVERAGE, FRESHNESS & DORMANCY POLICY
    Threshold by type/risk, UNKNOWN != DORMANT
                    ↓
OWNER REVIEW & RISK-BASED DECISION
    Keep / Narrow role / Exception / Revoke
                    ↓
CONTROLLED TARGET REMEDIATION
    IdP / SCIM / SaaS / PAM / PKI / Session
                    ↓
EFFECTIVE-ACCESS READBACK & AUDIT
    Verified deny, open gaps, evidence and KPI
~~~

**Takeaway:** **A dormant account is one observed with little or no valid activity within a policy-defined window backed by sufficiently reliable observation evidence.** It **differs** from disabled, orphaned, never-used accounts, rarely used permissions, or scheduled machine credentials. Separate **interactive logins** from **SSO, API/token, PAM, and workload usage**, and never equate `lastLogin=null` with "never used." In **Joiner–Mover–Leaver** IAM, **Leaver/Mover events and residual permission revocations** often demand immediate action without waiting for dormancy thresholds. **Break-glass, service accounts, Rehires, and guests** require dedicated policies, ownership, dependency checks, and time-bound exceptions. Remediation is complete only when **IdP/SSO/SCIM/RBAC/ABAC/PAM, sessions/credentials, and target resources/APIs have actually enforced the outcome**, verified via readback, logs, reviews, and KPIs with transparent denominators and coverage.
