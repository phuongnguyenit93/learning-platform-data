# Time-Bound Access in Least Privilege and the IAM Identity Lifecycle

## Learning Objectives

After completing this lesson, learners can:

1. Explain **time-bound/temporal access** and why it is a vital part of **least privilege** in identity lifecycle management.
2. Distinguish **standing access**, **time-bound access**, **Just-in-Time (JIT)**, **Just-Enough Access (JEA)**, **privileged elevation**, and **break-glass**.
3. Design a grant record with **start time, end time, scope, purpose, owner, approval, and state** sufficient for auditing.
4. Distinguish **permission validity duration** from **IdP/SSO session age**, **access token lifetime**, **refresh tokens**, **MFA freshness**, and account lifetime.
5. Build a **grant – enforce – auto-expire – revoke – verify** mechanism in Joiner–Mover–Leaver (JML), including when Mover/Leaver arrives before a grant expires.
6. Combine RBAC, ABAC, IdP, PAM, directory groups, SCIM, and target applications to limit residual access.
7. Handle timezone offsets, clock skew, late/duplicate events, race conditions, data drift, and revocation job failures.
8. Design auditing, reconciliation, and tests sufficient to prove permissions **are truly no longer usable** after the permitted window.

## 1. What is time-bound access?

In **Identity and Access Management (IAM)**, a permission is defined not only by **who** can perform **what** action on **which resource**, but also by **when it may start, how long it lasts, and what conditions terminate it early**.

**Time-bound access** is access with a **managed and enforced validity interval or temporal condition**. It may be temporary access granted for a support shift, an administrative session, a project, a contract, or an automated task.

For example: at 14:00, engineer Lan is approved for `database.read_diagnostics` on the production cluster to analyze an incident, effective from 14:15 to 15:15. Outside this window, Lan **must not use that permission**. If HR confirms Lan as a Leaver at 14:30, the permission must end earlier than 15:15.

The core of **least privilege** is granting no more permission than necessary in **function, resource, subject, and time**. A permission matching the job yet remaining permanent can still violate least privilege.

### 1.1. Four dimensions limiting permissions

| Dimension | Question | Example |
|---|---|---|
| **Subject** | Who is granted? | Lan's dedicated administrative account |
| **Action** | What is allowed? | Read diagnostics only, no data edits |
| **Resource/scope** | On which resource? | One specific database in the production tenant |
| **Time** | When does it start/end? | 14:15–15:15 under explicit timestamps |

A complete design normally adds **business purpose, approval, MFA, device status, risk context, and auditability**. Duration must never be used as an excuse to ignore the remaining dimensions.

### 1.2. Example: right scope, wrong duration

A support agent completed a bug-fix rotation last month. They remain in `prod-admins` because the revocation job failed. Even without signs of abuse, this is an unneeded **standing privilege** creating risk if the account is phished or credentials are stolen.

Rather than granting permanent admin rights, the system should allow requesting elevation only for a short, approved, automatically terminated window.

### 1.3. "Expiration" is a security requirement, not a UI label

If the UI shows "access expired at 15:15" while the backend still permits access afterward, the system **is not enforcing time-bound access**. Distinguish:

- **Intent:** policy states access is valid only until 15:15.
- **Configuration update:** role/group/grant is removed or marked expired.
- **Enforcement:** API, PAM gateway, or application actually rejects usage.
- **Evidence:** readback and audit confirm state/decision.

A mechanism relying solely on a revocation schedule without runtime checks can leave a **residual access window** if the scheduler lags, connectors fail, or old tokens remain valid.

## 2. Distinguishing time-bound access models

| Model | Meaning | Example | Note |
|---|---|---|---|
| **Standing access** | Ongoing access while account remains eligible | Employee reading company portal | Still must be reviewed and revoked when conditions fail |
| **Time-bound access** | Access with explicit start/end dates/times | Project report read access for two weeks | Requires reliable deadline and expiry enforcement |
| **Just-in-Time (JIT)** | Granted/activated only when truly needed, typically briefly | Admin elevation for 30 minutes | Can combine approval, MFA, and session control |
| **Just-Enough Access (JEA)** | Limits **only enough capability needed** | Allowed only to restart one service | JEA addresses permission scope; not identical to JIT |
| **Just-in-Time Privileged Access** | JIT applied specifically to high privileges | Server administration per ticket | Requires PAM, auditing, and strict revocation |
| **Break-glass** | Controlled emergency access bypassing normal flows | Recovery access when IdP fails | Requires bounds, monitoring, post-review |
| **Time-limited delegation** | Bounded delegation on someone's behalf | Team lead delegates approval during leave | Must not exceed delegator's authority per policy |
| **Ephemeral workload credential** | Short-lived machine-to-machine credential | CI job OIDC token | Token lifetime differs from workload entitlement lifetime |

**JIT and JEA complement each other**: JIT answers *when access turns on*, while JEA answers *what just-enough capability is*. A system-wide admin role enabled for 15 minutes still has a huge blast radius; a narrow read-only right kept forever still accumulates risk.

### 2.1. Zero Standing Privilege (ZSP)

**Zero Standing Privilege** aims to minimize continuously active special privileges. Administrators may have an **eligible** identity for a role without being **active** in it. When work is required, they request elevation under policy.

Do not interpret ZSP as "nobody can access anything." Many baseline rights, operational capabilities, and service accounts must still exist for operations. The goal is cutting **unnecessary standing privileges**, especially high-risk ones.

### 2.2. Eligible vs. Active

Example:

```text
Identity: Lan
Role: ProductionIncidentResponder
Eligibility: May request elevation while on-call
Activation: Not activated
Effective permission: No permission to modify production

When ticket is approved:
Activation window: 14:15–15:15
Effective permission: Read logs and restart designated service
```

A UI showing a user "can receive a role" does not mean the role is granted at the API. Design must govern **eligibility, activation, and effective permission** separately.

## 3. Data model for a time-bound grant

A **grant** is a specific permission assignment record or event for a subject. For time-bound access, store enough metadata to distinguish **approved**, **activated**, **expired**, and **actually revoked at target**.

### 3.1. Key fields

| Field | Meaning |
|---|---|
| `grantId` | Unique ID of this grant instance |
| `identityId` and `accountId` | Correlated principal and target account |
| `targetSystem`, `tenantId` | Target system and organizational scope |
| `roleId` or `permissionId` | Granted capability |
| `resourceScope` | Specific server, database, project, branch, dataset |
| `validFrom` | Earliest timestamp when access becomes valid |
| `validUntil` | Timestamp when access is no longer valid |
| `requestedDuration` | Duration requested by user |
| `maxPermittedDuration` | Maximum cap allowed by policy |
| `requestReason` / `ticketId` | Business justification and work item link |
| `approvedBy` | Authorized approver |
| `sourceEventId` / `policyVersion` | Decision origin and policy version |
| `grantOwner` | Accountable owner |
| `activationState` | Requested/approved/active/expired/... |
| `revocationState` | Revocation status per system |
| `createdAt` / `updatedAt` | Audit timestamps |
| `readbackEvidence` | Post-execution state evidence |

Sensitive permissions also require **MFA assurance, protected session ID or session reference, SoD evaluation, device identity source**, and risk-class controls.

### 3.2. Example JSON grant

```json
{
  "grantId": "GRANT-8842",
  "identityId": "IDN-2048",
  "accountId": "PAM-U-932",
  "targetSystem": "PROD_DATABASE",
  "tenantId": "corp-vn",
  "roleId": "DatabaseIncidentReader",
  "permissions": ["db.logs.read", "db.metrics.read"],
  "resourceScope": {
    "clusterId": "prod-db-cluster-03"
  },
  "validFrom": "2026-12-03T07:15:00Z",
  "validUntil": "2026-12-03T08:15:00Z",
  "ticketId": "INC-4821",
  "reason": "Investigate connection saturation",
  "approvedBy": "ONCALL-LEAD",
  "policyVersion": "temporal-access-v4",
  "lifecycleSourceVersion": 52,
  "activationState": "APPROVED",
  "revocationState": "NOT_YET_REQUIRED"
}
```

This is an **illustrative internal schema**, not a standard SCIM, OAuth, PAM, or RBAC schema. Timestamps use UTC here; UIs may convert to local timezone, while policies must define a consistent evaluation baseline.

### 3.3. Half-open time intervals

A clean way to define boundaries is:

```text
Access is time-eligible when:
    validFrom <= trustedNow < validUntil

At trustedNow == validFrom:
    usage may begin if other conditions pass.

At trustedNow == validUntil:
    permission is no longer allowed.
```

The **[validFrom, validUntil)** interval avoids ambiguity at the endpoint. Never have one server evaluate `<= validUntil` while another evaluates `< validUntil`. Time sources must be trusted; never accept client-sent clocks as authorization proof.

### 3.4. Maximum duration policies

A user might request 8 hours while policy caps that role at 1 hour. Systems must clearly decide:

- Reject requests exceeding the cap or cap them within approved limits.
- Measure duration from **approval time** or **activation time**.
- Whether extensions are allowed, who re-approves, and max count.
- Whether pre-scheduling is allowed and re-verification rules at start time.
- If the account is suspended/Leaver mid-window, **terminate early**.

Never let users alter a grant's `validUntil` post-approval via an unchecked API.

## 4. Lifecycle structure of a temporary grant

A grant can progress through these states:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> REJECTED: Ineligible
    REQUESTED --> APPROVED: Owner/SoD/risk passed
    APPROVED --> SCHEDULED: Before validFrom
    APPROVED --> ACTIVATING: At start time
    SCHEDULED --> ACTIVATING: Reached validFrom and still eligible
    ACTIVATING --> ACTIVE: Target written + readback passed
    ACTIVE --> REVOKE_PENDING: Expired, Mover, Leaver, or incident
    REVOKE_PENDING --> REVOKED_VERIFIED: Revoked + verified
    REVOKE_PENDING --> EXCEPTION_OPEN: Connector/readback error
    EXCEPTION_OPEN --> REVOKED_VERIFIED: Remediated + readback
    APPROVED --> CANCELLED: Request cancelled
    SCHEDULED --> CANCELLED: No longer eligible
    REJECTED --> [*]
    CANCELLED --> [*]
    REVOKED_VERIFIED --> [*]
```

This diagram **illustrates the workflow**; it is not a standardized PAM/SCIM state machine. Real systems may separate `EXPIRED` and `DEACTIVATED`, but must never equate "reached expiry" with "revoked across all targets."

### 4.1. Three timestamps to keep separate

| Timestamp | Meaning |
|---|---|
| **Policy eligibility time** | User qualifies to request/activate the role |
| **Grant effective time** | Access is permitted under the grant |
| **Actual enforcement time** | App/API/PAM actually permits or denies |

For example, if a grant starts at 14:15 yet provisioning finishes at 14:17, access **is not magically usable at 14:15**. Conversely, if a grant ends at 15:15 while group-removal runs at 15:20, residual access can exist unless the backend enforces expiration.

### 4.2. Internal state does not replace target state

```text
Grant state in IAM:
    EXPIRED

Directory group:
    user still a member  -> membership not revoked

App session:
    old privileged claim -> risk may remain

PAM target:
    session terminated    -> risk reduction evidence

Effective API access:
    DENY after validUntil -> enforcement verification
```

Accurate reporting must distinguish **grant expired**, **membership removed**, **session revoked**, and **effective access denied**.

## 5. Just-in-Time provisioning flow

```mermaid
sequenceDiagram
    actor U as Requester
    participant IAM as IAM / IGA
    participant HR as HRIS / Lifecycle Source
    participant PAP as Policy / Approval
    participant IDP as IdP / MFA
    participant PAM as PAM / Provisioning
    participant APP as Application / API
    participant AUD as Audit / Reconciliation

    U->>IAM: Request role, scope, reason, duration
    IAM->>HR: Check active/worker type/effective time
    HR-->>IAM: Current lifecycle state
    IAM->>PAP: SoD, risk, max duration, owner approval
    PAP-->>IAM: Approved window or Denied
    IAM->>IDP: Require MFA/step-up if needed
    IDP-->>IAM: Trusted auth assurance evidence
    IAM->>PAM: Activate privilege in approved scope
    PAM-->>IAM: Provisioning status
    IAM->>APP: Verify role/effective access
    APP-->>IAM: Readback / test result
    IAM->>AUD: Grant active, policy version, expiry
    Note over IAM,PAM: At validUntil or Leaver/Mover
    IAM->>PAM: Revoke related privilege/session
    PAM-->>IAM: Revoke result
    IAM->>APP: Read back effective authorization
    APP-->>IAM: DENY/exception
    IAM->>AUD: Verified or exception with owner
```

Flows vary by platform: some PAMs broker proxied sessions without persistent group membership; some IGAs use dynamic groups; some cloud providers issue JIT tokens. **Do not assume all components support every API shown.**

### 5.1. Pre-activation conditions

The requester must simultaneously satisfy:

1. Identity accurately correlated to account and tenant.
2. HR/contractor source confirms ongoing eligibility.
3. Role/permission matches the task and resource scope.
4. No unresolved SoD conflicts.
5. Authoritative and unexpired approval.
6. Duration within policy cap.
7. MFA/step-up meets risk-based assurance.
8. No security hold, revoke event, or disabled account.
9. No overlapping grants creating excessive privilege per policy.
10. Target system ready to enforce time limits and revocation.

An **approval is not a permanent authorization**: at activation time, **re-evaluate conditions** because the user may have experienced Mover, Leaver, or suspension after approval.

### 5.2. Activating strictly within scope

Instead of granting `GlobalAdmin` across the entire cloud, examine what action the real task needs on which resource. Fixing a host incident may require only `service.restart` and `logs.read` on one service. **JIT + JEA** reduces both exposure window and impact if credentials leak.

### 5.3. Extensions and re-approval

A common risk is a "30-minute privilege" where staff repeatedly click **Extend** without fresh checks, effectively creating standing access.

Extensions require:

- Explicit policy permission.
- Re-checking lifecycle, risk, scope, SoD, and cumulative duration.
- Approval or policy-bounded self-extension caps.
- Generating a new grant version/decision record or audited update.
- Never reviving sessions/tokens revoked due to compromise.
- Never exceeding contract end date or approved shift schedule.

### 5.4. Emergency does not mean skipping controls

Break-glass may be needed if primary IdP/PAM fails. Emergency paths must be protected, keep secrets in a vault, allow independent auditing, be time-bound, and receive post-use review. Never hand out break-glass passwords to anyone calling the help desk merely claiming "it's urgent."

## 6. Permission lifetimes differ from SSO and token timeouts

This is one of the most common points of confusion in temporal access.

| Object | Governs | When it expires |
|---|---|---|
| **Grant `validUntil`** | Until when business permission is allowed | System must stop allowing use of the permission |
| **IdP SSO session** | Authentication session at the IdP | Next sign-in may require re-authentication |
| **App-local session** | In-application session | App may require creating a new session |
| **SAML assertion validity** | Acceptance window of the assertion | Does not automatically end an established app session |
| **OIDC ID token** | Authentication event info for the RP per protocol | Does not govern API roles/permissions |
| **OAuth access token** | Window during which an API may accept the token | Does not guarantee embedded permissions stay valid until exp |
| **Refresh token** | Ability to obtain new access tokens per policy | Not an unlimited business entitlement |
| **MFA freshness** | Recency of strong authentication | May force step-up even while a grant is valid |
| **PAM session lease** | PAM-controlled privileged session | Can end the session without terminating all accounts |
| **Account lifetime** | When the account is allowed to operate | Does not automatically delete app tokens without revocation |

### 6.1. Grant expired while JWT remains valid

Suppose:

```text
14:00  Access token issued, exp = 15:00.
14:05  db.read permission activated, validUntil = 14:35.
14:35  Grant expires.
14:40  API still accepts validly signed JWT with claim role=db.read.
```

If the API only validates signature and `exp`, it may keep permitting calls until 15:00. **This is residual access**, even though IAM marked the grant expired.

Countermeasures include:

- API/PDP querying current grants against `validUntil` before sensitive actions.
- Shorter-lived tokens and ensuring the issuer does not re-mint expired rights.
- Introspection, denylists, token revocation, or event-driven invalidation where supported.
- PAM session proxies closing the access path at deadline.
- Never embedding long-lived privileges inside excessively long-lived tokens.

A short-lived token only **narrows the window**; it does not guarantee instant revocation.

### 6.2. Timeouts do not grant permissions

An IdP session may still have 8 hours left while a JIT grant lasts only 30 minutes. Once the grant expires, the user may remain signed in to the portal as a normal employee, yet must not use the expired admin role.

Conversely, a JIT grant may still be valid while the IdP session expired or MFA is too stale. In that case, **appropriate re-authentication** is required before execution.

### 6.3. "Session-bound" vs. "stored" privileges

Some systems grant temporary privileged sessions without persistent memberships. Others add users to AD or SCIM groups and rely on a job to remove them. These architectures carry distinct risks:

- **Session-bound elevation:** easy to tie expiry to the proxy/session, but all non-proxy bypass paths must be blocked.
- **Group-based time-bound grant:** easy to integrate, but suffers replication delay, role caching, and stale JWT/SSO claims.
- **Token-scoped capability:** can constrain TTL/action/resource, but requires issuer/audience validation and early-revocation mechanisms.

Never claim "PAM closed the session" is sufficient if the principal can still use SSH keys or API tokens outside PAM.

## 7. Timestamps, timezones, and trusted clocks

### 7.1. Store timestamps unambiguously

A user may request a grant in Vietnam time while global infrastructure syncs across regions. Record timestamps with **explicit timezone offsets or UTC**.

Example:

```text
Vietnam time: 2026-12-03 14:15:00 +07:00
Same instant in UTC: 2026-12-03T07:15:00Z

validFrom  = 2026-12-03T07:15:00Z
validUntil = 2026-12-03T08:15:00Z
```

Never store `2026-12-03 14:15` without timezone if interpreted across regions. Some regions observe daylight saving time; adding calendar hours can differ from adding a **duration** to an actual instant.

### 7.2. Instant vs. business calendar

Some privileges follow **fixed elapsed hours**, while others follow **business days or shifts**. Distinguish:

- "Permitted for 60 minutes from activation."
- "Permitted until 17:00 Friday in facility local time."
- "Allowed only during assigned shift."
- "May request JIT while on-call."
- "Project access ends upon deliverable sign-off," even ahead of the scheduled date.

If on-call schedules change or a contract ends early, **effective access must reflect the new condition**, not just compare timestamps.

### 7.3. Clock skew and time sources

Servers can experience clock drift. For a grant expiring at `T`, synchronize time sources appropriately, log system time, and define bounded skew handling in protocols.

Do not widen allowed windows simply because servers drift by several minutes. When clocks are insufficiently reliable for high-risk privileges, **fail closed or pause granting/maintaining privileges** per operational policy.

### 7.4. Never trust client-supplied timestamps

A request might include:

```json
{
  "action": "db.admin",
  "clientSaysTime": "2026-12-03T07:20:00Z"
}
```

`clientSaysTime` is user-controlled input and cannot determine whether a permission is still valid. PEP/PDP must rely on **trusted server time** alongside current grant and account state.

## 8. Enforcing time-bound access with RBAC and ABAC

### 8.1. RBAC: role grants with `validFrom/validUntil`

In RBAC, users/accounts receive roles containing permissions. Assignment records can be extended with time bounds:

```text
Account Lan -> Role DatabaseIncidentReader
Grant validFrom  = 14:15
Grant validUntil = 15:15

Role DatabaseIncidentReader:
    db.logs.read
    db.metrics.read
```

Some apps only have a `user_roles` table with no expiration column. There, **provisioning + a revoke scheduler** or another policy model must enforce time limits; displaying an expiry in the IAM catalog does not make the app enforce it.

### 8.2. ABAC: time as a decision attribute

ABAC can evaluate:

- `subject.lifecycleState`.
- `subject.accountState`.
- `subject.activeGrants`.
- `resource.scope`.
- `action`.
- `environment.trustedNow`.
- `environment.authenticationAssurance`.

Pseudocode:

```text
Permit(subject, action, resource, context) WHEN
    subject.lifecycleState == ACTIVE
    AND subject.accountState == ENABLED
    AND hasApprovedGrant(subject, action, resource)
    AND grant.validFrom <= context.trustedNow
    AND context.trustedNow < grant.validUntil
    AND grant.status == ACTIVE
    AND grant.scope.matches(resource)
    AND context.authnAssuranceMeetsPolicy
    AND NOT context.securityHold
```

This is illustrative logic, not XACML/Cedar/Rego syntax for a specific engine. **Missing grant attributes or timestamps must never default to Permit.**

### 8.3. Combining time with scope and SoD

| Condition | Risk if omitted |
|---|---|
| Grant still within window | Allows usage after expiration |
| Account not Leaver/suspended | Ineligible person keeps access |
| Approved role/permission | Access outside duties |
| Resource matches tenant, project, branch | Out-of-scope access |
| No SoD conflict | Self-creation and self-approval |
| Fresh MFA/step-up | Abuse of stale sessions or phishing |
| Within privilege ceiling | Small grants combine into overprivilege |
| No risk hold | Operations continue during active incidents |

**A time-bound grant does not legitimize an SoD conflict or cross-tenant access.** Conditions must be evaluated together.

### 8.4. Effective access and grant provenance

An account can receive the same permission from multiple sources:

```text
Permission: report.read

Grant A: Birthright, no fixed end date, depends on ACTIVE.
Grant B: Project A, until Dec 31.
Grant C: On-call JIT, 14:00–15:00.
```

If Grant C expires, **the permission may still remain valid via Grant A or B** for matching scope/action if policy allows. Store provenance and compute effective access from **all currently valid grants**, rather than blindly deleting a permission still supported by another source.

Conversely, for `prod.admin` coming solely from Grant C, expiration must block immediately without keeping it via a cached app role snapshot.

## 9. Integrating IdP, SSO, directory, SCIM, and PAM

### 9.1. IdP and SSO authenticate; they do not track business grant expiry

An IdP can use SAML/OIDC for login and send role/group claims. However, many applications assign roles at login and keep app-local sessions. IAM must know **whether the target checks grant expiry at runtime**.

If the app does not directly support expiration, you may need to:

- Provision group/role on activation.
- Remove group/role on expiry.
- Revoke/refresh app sessions when risk requires.
- Reconcile target memberships and effective permissions.

### 9.2. Directory groups can distribute temporary roles

Example:

```text
IAM JIT approved:
    Identity Lan eligible for 60-minute database diagnostics

Directory:
    Add Lan to grp-db-diagnostics-jit

PAM / Database gateway:
    Maps group to restricted read-only role

At expiration:
    Remove Lan from group
    Terminate managed session when required
    Verify no effective diagnostics access remains
```

If the directory has replication delay or Kerberos/SSO tokens already cached the group, removing the group **does not necessarily revoke access immediately**. High privileges need mitigations covering sessions and caching.

### 9.3. SCIM can add/remove memberships but does not standardize all grant expiries

**SCIM 2.0** manages `User` and `Group`, allowing membership additions or removals when supported by the service provider. It **does not define a universal way for all apps to understand and enforce `grant.validUntil` at the business-role level**.

Example removing a member via SCIM PATCH when groups are connector-managed:

```http
PATCH /scim/v2/Groups/scim-group-401 HTTP/1.1
Authorization: Bearer <redacted>
Content-Type: application/scim+json

{
  "schemas": [
    "urn:ietf:params:scim:api:messages:2.0:PatchOp"
  ],
  "Operations": [
    {
      "op": "remove",
      "path": "members[value eq \"scim-user-2401\"]"
    }
  ]
}
```

This illustrates SCIM PATCH filter path syntax; each target's actual behavior and semantics must be tested. Read back `Group.members`/effective roles afterward. Never include real tokens in documentation or logs.

If a SCIM provider lacks nested-group or role-expiry support, do not assume the app handles it. Use a custom connector or app API plus reconciliation.

### 9.4. SCIM `User.active=false` is account-level

Disabling an entire account via `User.active=false` can fit Leaver, but **must not be used to end a single JIT grant** if the user still needs other features in the application.

For example, Lan's database admin grant ended, yet Lan still needs internal documentation read access. Deactivating the whole User causes unnecessary disruption. Revoke at the **role/group/permission** level and keep the account active while lifecycle remains ACTIVE.

### 9.5. What does PAM assist with?

PAM can orchestrate:

- Privileged session requests and approvals.
- Policy-driven credential checkout/rotation.
- Time-bound elevation.
- Session routing through a gateway/proxy.
- Auditing and alerting on admin actions.
- Terminating sessions or revoking privileges.

However, **exact capabilities depend on the product and resource type**. Never assume PAM can kill every SSH session, cloud token, database connection, or credential copied outside the system.

## 10. Time-bound access across Joiner–Mover–Leaver

### 10.1. Joiner: pre-provisionable, not yet active

New hires often have future start dates. IAM may prepare accounts, profile records, or group mappings ahead of time, yet **should not activate permissions before the effective date and proofing/approval conditions**.

```text
Joiner record:
    employmentStart = 2026-12-10T09:00:00+07:00

Account:
    pre-provisioned

Desired access:
    Deny login until Joiner conditions are met
    Activate baseline permissions only after employmentStart
```

Watch for start-date changes, cancelled offers, or failed identity proofing. **A scheduled activation created from old data must not turn on access contrary to the latest authoritative state.**

### 10.2. Mover: can terminate permissions before `validUntil`

When Lan transfers out of the production team at 14:30, a JIT admin grant with `validUntil=15:15` may no longer be appropriate. Policy must check **continued eligibility**.

One way to compute:

```text
EffectiveAccessAllowed =
    grant within validity window
    AND identity/account still ACTIVE
    AND user still eligible for role/job
    AND approval still valid
    AND no revoke/security hold
```

`validUntil` is an **upper ceiling**, not a promise that access is guaranteed to last until the final minute.

### 10.3. Leaver: always prioritize blocking access

Leaver usually affects all of an identity's access. When the Leaver cutoff takes effect:

1. Disable login/accounts in IdP and required applications.
2. Block all active standing/JIT grants, including unexpired ones.
3. Revoke PAM sessions, tokens, API keys, and credentials the leaver could use.
4. Revoke groups/roles/entitlements per policy.
5. Cancel scheduled activations and pending approvals post-Leaver.
6. Reconcile target states and all independent login paths.
7. Log exceptions when revocation cannot be verified within SLA.

**Waiting for `validUntil` to expire is wrong if Leaver requires blocking sooner.** Likewise, disabled accounts whose app tokens still work leave residual access.

### 10.4. Rehire: do not resurrect old grants

When a former employee returns, IAM must verify identity correlation, proofing, new contract, new role/job, and current policy. Never re-enable old expired, revoked, or prior-employment JIT grants.

A record showing a future `validUntil` **does not prove an old grant remains valid** across a Leaver and rehire. Bind grants to the **employment/engagement epoch or lifecycle version**.

### 10.5. Contractors and sponsors

For contractors, time bounds may include:

- Contract end date from an authoritative source.
- Assignment/project end milestone.
- JIT access request window.
- Valid sponsor approval.
- Guest account expiration.

**The earliest condition that terminates eligibility** must apply. If a contract ends before a JIT grant expires, the system must not keep granting access merely because the user holds a credential.

## 11. Effective duration under multiple constraints

One useful model is that **access exists only in the intersection of valid windows**:

```text
Grant window:             [14:00, 16:00)
Employment eligibility:   [08:00, 15:00)
Project assignment:       [09:00, 14:45)
MFA freshness condition:  requires sufficiently recent auth at action time

Effective access window <= [14:00, 14:45)
and still depends on MFA/risk/account status per request.
```

Illustrative formula for quantifiable end conditions:

```text
T_effective_end = min(
    T_grant_end, T_employment_end, T_assignment_end, T_revocation
)
```

`T_revocation` is not always known in advance; it may be an early termination event. Dynamic checks like MFA, SoD, risk holds, or resource status must be evaluated appropriately rather than flattening everything into `min`.

### 11.1. Do not auto-round times to end-of-day

A grant with `validUntil=2026-12-03T15:15:00+07:00` must not be treated as "end of Dec 03" when the rule is **to the minute**. Rounding expands duration beyond policy.

Especially for JIT/PAM, use exact instants/timezones and clear boundaries; business-day rules must state the exact calendar and timezone.

## 12. Schedulers, queues, and auto-revocation

Temporal access architectures typically use schedulers or event-driven workers to activate and revoke grants.

### 12.1. Do not rely solely on a per-minute job

A job can be delayed by:

- Queue backlog.
- Network/connector failures.
- Unresponsive IdP/PAM or target app.
- Platform maintenance.
- Job replay after restart.
- Modified grant deadlines.
- Dropped worker events.
- API rate limits or HTTP 429.

If the app does not check `validUntil` at runtime, job delay becomes security delay. Therefore, sensitive privileges should have a **direct time or session-lease enforcement point**, paired with schedulers for configuration cleanup.

### 12.2. Safe scheduler pseudocode

```text
function processDueGrant(grantId, now):
    grant = loadCurrentGrant(grantId)
    lifecycle = loadLatestAuthoritativeLifecycle(grant.identityId)

    if grant is absent or terminal:
        return NO_OP

    if lifecycle.status not in ALLOWED_LIFECYCLE_STATES:
        ensureRevocation(grant)
        return

    if grant.status == APPROVED and now >= grant.validFrom:
        if now >= grant.validUntil:
            cancelWithoutActivation(grant)
            return

        if not revalidateApprovalScopeAndRisk(grant, lifecycle):
            cancelWithoutActivation(grant)
            return

        activateWithVersionGuard(grant)
        verifyTargetState(grant)

    if grant.status == ACTIVE and now >= grant.validUntil:
        revokeWithRetryAndReadback(grant)
```

This is pseudocode. Production implementations require trusted clocks, concurrency locks, event versioning, connector scoping, idempotency, and handling for **uncertain** request outcomes.

### 12.3. Retries and idempotency

A role-removal call may time out after the application already processed it. You cannot tell whether revocation succeeded or failed from the connection outcome alone.

Best practices:

1. Use stable grant IDs and target account/role IDs.
2. Read back actual state after any timeout.
3. If already revoked, record evidence.
4. If not revoked, retry with bounded backoff.
5. If the API is unreadable, open an exception/incident per sensitivity.
6. Never re-grant access via retry logic of an old activation.
7. Treat latest lifecycle source as the final guard before every write.

**Never use an old request ID to legitimize access after a user has become a Leaver.**

### 12.4. Race conditions between activate and revoke

```text
14:59:59.900  Worker A prepares to activate Grant G.
15:00:00.000  Grant G reaches validUntil.
15:00:00.100  Worker B sends revoke.
15:00:00.200  Worker A finishes adding group using stale data.
```

The outcome can be a privilege **re-added after revocation**. Required guards:

- Version guards or compare-and-set.
- Logical locking on `grantId + target` where suitable.
- Re-evaluate `now < validUntil` immediately before commit.
- Give revoke/terminated states precedence over stale activations.
- Use reconciliation to fix drift if target APIs lack atomic transactions.
- Never assume running one revoke job blocks all subsequent writes.

## 13. Reconciling time-bound permissions

**Desired state** is the set of permissions a user **is allowed at evaluation time**, computed from authoritative sources and approved grants. **Actual state** is the observable roles/groups/permissions/sessions on target systems.

### 13.1. Desired state rule

```text
desiredGrantActive(grant, identity, now) =
    identity.lifecycleState == ACTIVE
    AND grant.status not in [REVOKED, CANCELLED, EXPIRED]
    AND grant.isApproved
    AND grant.validFrom <= now
    AND now < grant.validUntil
    AND grant.roleIsStillEligible
    AND grant.scopeAndRiskStillValid
```

Pseudocode is only a conceptual model. Real systems must consider accounts/tenants, SoD, security holds, role provenance, policy versions, and dynamic conditions.

### 13.2. Drift matrix

| Desired | Actual | Meaning | Handling |
|---|---|---|---|
| Grant active | App lacks role | **Missing access** | Check provisioning/approval; grant if still valid |
| Grant expired | App retains role | **Expired grant still active** | Priority revoke, verify runtime permissions |
| Identity Leaver | PAM session open | **Residual privileged session** | Terminate/revoke; incident if past SLA |
| Grant not yet started | App already has role | **Early activation** | Remove access, investigate scheduler/policy |
| Grant cancelled | Connector retries add-group | **Stale activation replay** | Block old event, readback |
| Role removed | Old token keeps claim | **Stale authorization** | Token/session handling and PDP reevaluation |
| Grant expired | API unreadable | **Unknown** | Connector exception, do not mark verified |
| Grant has other valid source | Permission still present | **Not necessarily wrong** | Verify grant provenance and scope |
| Grant exceeds max duration | Not yet active | **Policy violation pending** | Deny/bound duration per policy |
| Mover account lost eligibility | Role still active | **Eligibility drift** | Revoke, inspect related permissions |

### 13.3. Readback must check the right layer

Example revocation via directory:

```text
1. IAM records GRANT_EXPIRED.
2. LDAP/AD group removes member.
3. Cloud IdP syncs membership.
4. SaaS app updates role.
5. PAM session is terminated if relevant.
6. API denies action after validUntil.
7. Audit/exception logged with each outcome.
```

**A 2xx response at step 2 does not prove step 6.** For apps without APIs to inspect sessions or test authorization, explicitly document observation gaps and risk mitigations.

### 13.4. Permissions with multiple sources

If the same role is granted by two distinct grants, expiration of one grant does not necessarily invalidate the role. Maintain a mapping from **grant provenance → effective assignment** and remove the actual role only when no valid source remains for the **same scope and action**.

Conversely, an active role caused by an unmanaged direct grant must be flagged as an **excess/unknown entitlement** and sent for review.

## 14. Privileged accounts, service accounts, and workload identities

### 14.1. Privileged access

For cloud, database, Kubernetes, domain controller, or payment admins, duration is only one layer of defense. Combine:

- **MFA/phishing-resistant authentication** wherever feasible.
- **PAM/JIT** replacing standing admin privileges.
- **JEA** limiting operations/resources.
- **Session recording** or appropriate auditing with data protection.
- **SoD/dual approval** for sensitive changes.
- **No shared admin accounts** whenever individual accountability is possible.
- **Event-driven revocation on risk** even before expiry.
- **Privilege elevation reviews** by owner and justification.

Full `root` JIT for one hour is still high risk if data can be wiped in one second. Reduce **both permissions and duration**.

### 14.2. Machine-to-machine access

Workloads can use short-lived tokens, certificates, managed identities, or federation. Here there are two lifetimes:

1. **Credential lifetime:** when the token/certificate expires.
2. **Workload authorization/entitlement lifetime:** until when the workload is allowed to act.

For example, a migration job needs `schema.migrate` only during deployment. Its token has a 10-minute TTL, yet the workflow can keep minting new tokens if the role still exists. To stop access post-deploy, **revoke the entitlement or block the policy** rather than relying solely on token expiry.

### 14.3. Do not apply human JML directly to workloads

A microservice has no `employmentStatus`. It needs an owner team, purpose, environment, deployment schedule, and its own lifecycle.

When an employee who owned secrets leaves:

- Revoke the departing person's individual permissions.
- Transfer ownership/service sponsorship.
- Rotate secrets or credentials exposed to potential knowledge.
- Review and tighten the service's roles and scope.
- Do not disable an essential workload just because its creator became a Leaver if an owner/team remains accountable.

### 14.4. Guest and partner accounts

Guest/partner identities may be invited for a bounded period, yet app permissions may persist past the invitation window. Check contracts, sponsors, tenant access deadlines, and app-local groups.

If a partner authenticates through their own IdP, successful SSO **does not prove** they are still permitted inside your resources once the sponsor has revoked access.

## 15. Change governance, approvals, and SoD

### 15.1. Risk-based approval matrix

Illustrative example, not a universal rule:

| Permission | Illustrative max duration | Approval | Additional controls |
|---|---|---|---|
| Read internal dashboard | Per employment relationship | Birthright if eligible | Periodic access review |
| Temporary project data read | Until project milestone | Project owner | Project scope, auto-expiry |
| Export customer data | 30 minutes | Data owner | MFA/export monitoring |
| Restart one service | 60 minutes | On-call lead | JIT + JEA + session audit |
| Production cloud admin | 15–60 minutes | Independent approver per risk | PAM, strong MFA, narrow scope |
| Break-glass | Short policy-defined window | Dedicated emergency process | Vault, alert, dual control/post-review |
| CI/CD deploy job | During pipeline run | Pipeline/workload policy | Federation, action/resource scope |

These numbers merely show the **risk-tiering** method. Organizations must set specific thresholds based on systems, standards, business needs, and revocation capabilities.

### 15.2. Approval does not replace enforcement

A manager may approve access until 15:00; if the app does not know that deadline, the role can live forever. Governance workflows must connect approvals to **effective enforcement mechanisms at targets**, not just emails or tickets.

### 15.3. SoD in time-bound permissions

A system may forbid a payment creator from approving payments. Granting two conflicting roles in separate time windows on the same transaction can still violate SoD unless **resource creator and approver** are checked.

- **Static SoD:** prevents assigning conflicting roles simultaneously.
- **Dynamic/transactional SoD:** prevents using conflicting permissions on the same transaction.
- **Time-bound separation:** reduces overlap windows, yet does not replace per-resource checks.

A JIT approval must never override mandatory SoD rules without an authorized exception and compensating controls.

## 16. Illustrative time-bound access policy

The YAML below is an **internal educational policy model**, not runnable configuration for a specific PAM, IdP, SCIM, Cedar, XACML, or Spring Security tool.

```yaml
policyId: temporal-least-privilege-v4
scope:
  identityTypes: [HUMAN, WORKLOAD]
  highRiskRoles:
    - ProductionIncidentResponder
    - DatabaseIncidentReader

grant:
  requireStableIdentityAndTargetCorrelation: true
  requireApprovedScopeAndPurpose: true
  useHalfOpenTimeWindow: true
  rejectMissingOrInvalidTimestamps: true
  maxDurationByRisk:
    LOW: policy-defined
    HIGH: short-and-approved
  allowExtensionOnlyWithReevaluation: true

humanEligibility:
  requireCurrentLifecycleState: ACTIVE
  requireAccountEnabled: true
  rejectAfterEffectiveLeaver: true
  requireApprovedMfaForPrivilegedElevation: true

authorization:
  enforceTrustedServerTime: true
  validateGrantWindowAtUse: true
  validateResourceAndTenantScope: true
  enforceSeparationOfDuties: true
  doNotPermitOnMissingCriticalAttributes: true

revocation:
  triggerOnExpiration: true
  triggerOnMoverLossOfEligibility: true
  triggerOnLeaver: true
  triggerOnConfirmedCompromise: true
  reconcileTargetRoleAndSession: true
  requireReadbackEvidence: true

governance:
  policyOwner: IDENTITY-SECURITY
  privilegedGrantAudit: true
  exceptionMustHaveOwnerAndExpiry: true
```

**Do not copy YAML verbatim into production.** In particular, `maxDurationByRisk` only states the principle; translate it into concrete thresholds and semantics per product/app.

### 16.1. Pre-use decision model

```text
function canUseTimeBoundPermission(subject, resource, action, now):
    identity = resolveTrustedIdentity(subject)
    account = resolveTargetAccount(subject, resource.tenantId)
    grant = resolveCurrentApprovedGrant(identity, account, action, resource)

    if identity.lifecycleState != ACTIVE:
        return DENY("IDENTITY_NOT_ACTIVE")

    if account.status != ENABLED:
        return DENY("ACCOUNT_DISABLED")

    if grant is missing or grant.status != ACTIVE:
        return DENY("NO_ACTIVE_GRANT")

    if now < grant.validFrom or now >= grant.validUntil:
        return DENY("OUTSIDE_GRANT_WINDOW")

    if not grant.scope.includes(resource):
        return DENY("RESOURCE_OUTSIDE_SCOPE")

    if not grant.roleEligible or not grant.approvalStillValid:
        return DENY("NO_LONGER_ELIGIBLE")

    if violatesSodOrRiskPolicy(identity, action, resource):
        return DENY("SOD_OR_RISK")

    if not authenticationMeetsPolicy(subject, action):
        return DENY("REAUTHENTICATION_REQUIRED")

    return PERMIT_WITH_REQUIRED_AUDIT
```

This pseudocode illustrates the guards. Real implementations must address consistent reads of grants/identities, latency management, transaction locking, policy combining, and Indeterminate handling.

### 16.2. Backend API protection

Java-oriented pseudocode example:

```java
// Architectural illustration; not a Spring class ready to compile as-is.
@Transactional
public DiagnosticResult readProductionDiagnostics(
        AuthenticatedPrincipal actor, String clusterId) {

    Cluster cluster = clusterRepository.findAuthorizedCandidate(clusterId);

    TemporalDecision decision = authorizationService.evaluate(
        actor,
        "db.logs.read",
        cluster,
        clock.instant()
    );

    if (!decision.isPermit()) {
        throw new AccessDeniedException("Time-bound access denied");
    }

    auditService.recordDecision(actor.identityId(), clusterId, decision);
    return diagnosticService.readWithinApprovedScope(cluster);
}
```

Ensure controllers, services, RPCs, and background jobs have no bypass path skipping enforcement. If auditing is a mandatory obligation before execution, handle failures/transactions accordingly rather than logging casually after returning sensitive data.

## 17. Auditing and revocation evidence

### 17.1. What must the audit answer?

A time-bound grant record must trace:

1. Who requested, when, and from which identity/account?
2. HR/contractor source and lifecycle version at approval/activation?
3. What role/permission, target, tenant, and resource scope?
4. Why was access needed, which ticket/case, and who is accountable?
5. How were `validFrom`, `validUntil`, and duration caps calculated?
6. Who approved, with SoD checks and MFA/step-up?
7. When did the connector actually provision and read back?
8. Did access expire naturally or terminate early due to Mover/Leaver/risk?
9. Who/what sent the revocation, and how did the target respond?
10. Were tokens/sessions and effective permissions verified blocked?
11. Which exceptions remain open, with owner and SLA?
12. Was any grant reactivated against policy after expiry?

### 17.2. Example audit event

```json
{
  "eventType": "TEMPORAL_ACCESS_REVOKED",
  "grantId": "GRANT-8842",
  "identityId": "IDN-2048",
  "accountId": "PAM-U-932",
  "targetSystem": "PROD_DATABASE",
  "roleId": "DatabaseIncidentReader",
  "validFrom": "2026-12-03T07:15:00Z",
  "validUntil": "2026-12-03T08:15:00Z",
  "revokeReason": "GRANT_EXPIRED",
  "policyVersion": "temporal-access-v4",
  "sourceLifecycleVersion": 52,
  "requestState": "REVOKE_APPLIED",
  "targetRoleReadback": "VERIFIED",
  "managedSessionState": "TERMINATED",
  "effectiveAccessCheck": "DENIED",
  "correlationId": "IAM-TEMP-9021"
}
```

This is an **illustrative schema and values**. Never log passwords, access/refresh tokens, session cookies, private keys, recovery codes, or PAM secrets. Restrict access and retention for session references and sensitive HR attributes.

### 17.3. Distinguishing evidence-backed states

| State | Verified fact |
|---|---|
| `APPROVED` | Approved per policy |
| `ACTIVATION_REQUESTED` | Activation command sent |
| `ACTIVE_VERIFIED` | Target has effective permission within scope |
| `EXPIRED_BY_POLICY` | Clock passed the deadline |
| `REVOKE_REQUESTED` | Revocation command sent |
| `TARGET_ROLE_REMOVED` | App/directory no longer holds grant's role |
| `SESSION_REVOKED` | In-scope sessions handled |
| `EFFECTIVE_ACCESS_DENIED` | Action no longer Permitted in tested scope |
| `EXCEPTION_OPEN` | Unverified, with owner/SLA |
| `CLOSED_WITH_EVIDENCE` | Meets all relevant deprovisioning criteria |

An `EXPIRED_BY_POLICY` record alone **does not prove** `TARGET_ROLE_REMOVED` or `EFFECTIVE_ACCESS_DENIED`.

## 18. Metrics and monitoring for time-bound access

| Metric | Meaning |
|---|---|
| **Temporary grant count** | Count of temporary grants by risk class and system |
| **Standing privileged access coverage** | Number/share of high privileges still standing |
| **JIT adoption** | Extent to which apps use on-demand activation |
| **Median/P95 grant duration** | Requested vs. actually used permission duration |
| **Grant extension rate** | Frequency of extensions indicating prolonged standing access |
| **Expired-but-active count** | Expired grants still active at targets |
| **Revocation latency P50/P95** | From expiry/revoke to actual access blocked |
| **Early activation count** | Permissions enabled before `validFrom` |
| **JML early termination count** | Grants ended early due to Mover/Leaver |
| **Stale role/session residual count** | Tokens/sessions still able to use old privileges |
| **Scheduler/connector failure rate** | Provisioning/deprovisioning infrastructure errors |
| **Reconciliation exception age** | Duration of unresolved drift |
| **SoD or scope violation rate** | Actions blocked due to conflicts/scope |
| **Break-glass use and review** | Emergency access count and post-use reviews |
| **Time source health** | Clock skew affecting temporal policies |
| **Readback evidence completeness** | Grants with full active/revoked scope evidence |

Metrics must specify **denominator, grant type, target, reference timestamps, and definition of verified**. A system showing "100% grants expired" while many active sessions/tokens persist must not report security as complete.

### 18.1. High-priority alerts

- An admin grant remains active in an app after `validUntil`.
- IAM reports expired while a PAM session stays open.
- A Leaver account receives a JIT grant activation via a stale scheduled job.
- Grant duration extended past max duration without approval.
- API accepts a token with an admin role after the role was revoked.
- A grant issued cross-tenant, out-of-scope, or violating SoD.
- Sudden spike in simultaneous privilege activations.
- Same user repeatedly extending grants to bypass limits.
- Connector loses connectivity while grants are nearing expiration.
- Node clocks drift beyond policy tolerance.
- Active permission lacking an owner or ticket/justification.

Alerts require severity, owner, SLA, and runbook; investigate actual data before concluding abuse.

## 19. Testing time-bound access policies

### 19.1. Functional and security test matrix

| Scenario | Expected result |
|---|---|
| Before `validFrom` | Permission usage denied |
| Exactly at `validFrom` | Permit possible if all guards pass |
| Just before `validUntil` | Permit possible if eligible |
| Exactly at `validUntil` | No longer Permitted |
| Grant expired but app group unremoved | Runtime denies; open exception to clean up group |
| IdP session active but JIT expired | JIT role cannot be used |
| Access token `exp` valid but grant revoked | Permission cannot continue per designed mechanism |
| Mover loses eligibility early | Early revoke; action blocked |
| Leaver occurs before scheduled activation runs | Do not activate; audit stale task |
| Stale Joiner event arrives after Leaver | Do not resurrect grant |
| Two workers race on activate vs. revoke | Privilege does not remain active after final revoke |
| Connector PATCH times out | Readback, bounded retry, never auto-report success |
| Grant expired but another source grants equivalent right | Remaining access limited to still-valid source scope |
| Trusted time unavailable | Do not Permit high-risk privileges per policy |
| App and PAM clocks skewed | Detect, never widen access beyond policy |
| Post-expiry extension without new approval | Deny per policy |
| JIT permission introduces SoD conflict | Deny conflicting transaction |
| Grant scoped to DB A, request hits DB B | Deny |
| App-local token lacks revocation | Compensating controls, caps, and exception |
| New workload token minted after task ended | Token/permission rejects expired action |

### 19.2. Positive and negative testing

**Positive tests** ensure authorized users can complete work within the valid window. **Negative tests** confirm access fails before, after, outside scope, or once revoked.

Explicitly test instant boundaries, multiple timezones, clock skew, race conditions, and out-of-order JML events.

### 19.3. Extension tests

Do not test only grant expiration; also test:

1. Requesting an extension with 5 minutes remaining.
2. Request approved per policy creating a new version.
3. Mover/Leaver event arriving between approval and activation.
4. Stale worker handling a callback after grant revocation.
5. API deciding based on **latest source and version**.
6. Reconciliation preventing two unintended parallel grants.

## 20. Practical scenario: 60-minute admin access still usable after expiry

**Context:** A company uses IdP SSO, IGA provisioning temporary groups via LDAP/AD, PAM for server access, and an app reading roles from access tokens. Engineer Binh is approved for `ProductionIncidentResponder` from 14:00 to 15:00 to resolve an outage.

At 14:00, Binh is added to the admin group; the app issues a JWT expiring at 16:00. At 14:45, Binh transfers to a department without production eligibility, but the Mover event is delayed. At 15:00, the group-removal job fails due to connector rate limiting. PAM closes one admin session, yet Binh still holds a personal SSH key created during elevation. At 15:10, Binh uses the old JWT to execute an action requiring the temporary role.

### 20.1. Analysis questions

1. When must `ProductionIncidentResponder` end?
2. Why didn't `validUntil=15:00` guarantee revocation?
3. How do JWT `exp=16:00` and grant `validUntil=15:00` differ?
4. How does the 14:45 Mover affect access despite the delayed Mover job?
5. Is PAM closing one session enough to treat Mover/Leaver revocation as complete?
6. How must SSH keys created during the JIT session be governed?
7. How should the connector HTTP 429 error be handled?
8. What evidence is required before closing the case?
9. Should we re-open privileges for 60 more minutes to fix the revocation failure?
10. What architectural improvements eliminate reliance solely on a scheduled job?

### 20.2. Solution approach

**Step 1 — Access must end at the earliest terminating condition.** The grant had a 15:00 cap; if Mover took effect at 14:45 making production rights ineligible, effective authorization must block upon loss of eligibility per policy. Never assume access stays valid until 15:00 merely from an old approval.

**Step 2 — Never equate grant expiry with token expiry.** The JWT signature and `exp` remain valid until 16:00. If the API trusts token roles without checking current grant status, it can wrongly Permit after 15:00.

**Step 3 — Handle group and PAM.** Retry membership removal honoring `Retry-After`/backoff and read back; simultaneously block access at PEP/PDP or PAM. A closed PAM session does not delete personal SSH keys or other app sessions.

**Step 4 — Revoke derived credentials.** Find credentials/keys/tokens created during the JIT session and apply ownership, scope, expiry, or revocation. If automation cannot revoke them, manage as an exception/incident and restrict usability.

**Step 5 — Guard against late events.** Check latest lifecycle source before any activation, refresh, or regrant. Mover can terminate a grant early depending on approved effective-time semantics.

**Step 6 — Readback and audit.** Verify target membership, PAM sessions, token runtime behavior, SSH keys, and effective API permissions; clearly mark which items are `VERIFIED` and which are `EXCEPTION_OPEN`.

**Step 7 — Improvements.** Make the PEP check `validUntil` and runtime eligibility for high privileges, use appropriately short token lifetimes, PAM session leases, event invalidation, and reconciliation instead of relying only on a group-removal job.

### 20.3. True/False exercise

1. "Least privilege includes time bounds, not just action scope."
2. "JIT and JEA are completely identical concepts."
3. "A grant having `validUntil` without app enforcement is not enough to guarantee expiration."
4. "At the exact `validUntil` instant in [from, until), access has expired."
5. "An unexpired access token guarantees all roles inside it are still allowed."
6. "Leaver may require revoking JIT access earlier than its approved expiry."
7. "A temporary grant can coexist with standing rights, requiring provenance tracking."
8. "Removing a group at the IdP is sufficient to revoke all app-local sessions."
9. "SCIM standardizes expiration semantics for all business roles across every SaaS."
10. "A delayed scheduler can widen the residual access window."
11. "JIT needs neither MFA nor SoD because the duration is already short."
12. "When Mover removes eligibility, grants must be re-evaluated even before expiry."
13. "Rehire can automatically restore all grants from a previous employment."
14. "Service account permissions and workload token lifetimes are two distinct layers."
15. "Systems should evaluate permissions using trusted server time, not client-supplied time."
16. "Connector failures during revocation must be tracked and read back, never assumed successful."
17. "A JIT privilege can be abused if continuously extended without review."
18. "Effective access may require intersecting multiple valid intervals and dynamic conditions."
19. "PAM closing a session always means all related SSH keys and API tokens are revoked."
20. "Close a case only when appropriate enforcement/revocation evidence exists."

**Answers:** 1 True; 2 False; 3 True; 4 True; 5 False; 6 True; 7 True; 8 False; 9 False; 10 True; 11 False; 12 True; 13 False; 14 True; 15 True; 16 True; 17 True; 18 True; 19 False; 20 True.

## 21. Key principles to remember

1. **Time-bound access constrains access by start/end times and early loss of eligibility**, alongside action and resource scope.
2. **JIT grants/activates at the right time; JEA grants only enough capability.** Combining both reduces standing privileges.
3. **Eligibility, approval, activation, effective access, and revocation are distinct states**; never equate an approval record with runtime permissions.
4. **Grant lifetimes differ from IdP session, SSO, JWT, refresh token, or MFA freshness lifetimes.** Unexpired tokens can carry expired roles.
5. **Time conditions must use unambiguous timestamps, trusted server time, and consistent boundaries**, such as `validFrom <= now < validUntil`.
6. **RBAC manages roles/permissions; ABAC can enforce time, scope, and lifecycle at request time.** Missing critical attributes must not grant access.
7. **Joiner activates only once eligible; Mover can end grants early; Leaver must block all remaining access**, including unexpired grants.
8. **SCIM/directories can add/remove groups**, yet do not guarantee apps understand grant deadlines or auto-revoke tokens/sessions.
9. **Schedulers, retries, and event-driven workflows must resist stale events, race conditions, and duplicates**, backed by readback and owned exceptions.
10. **Privileged and workload access require dedicated policies**, protecting credentials, tokens, sessions, and SoD commensurate with risk.
11. **Grant provenance and effective permissions** prevent deleting rights still justified by another source while avoiding ownerless rights.
12. **Audits and reconciliation must prove actual access is blocked at targets**, not merely expired in IAM.

Designing **time-bound access** makes **least privilege** an enforceable control rather than a static role list. Properly connected with IdP, SSO, SCIM, RBAC/ABAC, PAM, service account governance, and the **Joiner–Mover–Leaver** lifecycle, organizations shrink privilege exposure windows, curb residual access, and preserve audit evidence for every grant and revocation.
