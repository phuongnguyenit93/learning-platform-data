# Activation Date in the Joiner Lifecycle

> **Chapter: Joiner lifecycle.** In identity lifecycle management (**Identity and Access Management — IAM**), the **activation date** is the point in time when policy permits an identity or account to begin having effective access. This milestone must be bound to trustworthy HR data, identity verification outcomes, account provisioning status, and security requirements. **Pre-creating an identity does not mean allowing immediate login.**

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **work start date**, **identity creation date**, **account provisioning date**, **activation date**, and **the point when access actually exists**.
2. Identify data sources, timezones, and conditions to select valid activation timing in Joiner–Mover–Leaver (JML).
3. Describe the **pre-provisioning → pending activation → activation → verification** flow with IdP, SSO, SCIM, and RBAC/ABAC.
4. Design automated activation with policy checks, safe retries, handling out-of-order events, or Leaver appearing before the activation date.
5. Verify actual permissions and sessions, reconcile partial failures, record evidence, and prevent premature access or residual access.

## 1. What Is an Activation Date?

**Activation date/time** is the timestamp or time condition at which the IAM workflow is permitted to transition an identity/account from a staged state into a policy-usable state. In practice, activation events may include enabling login at the IdP, enabling app accounts, assigning effective groups, allowing authenticator enrollment, or turning on access to approved resources.

A newcomer may sign a contract weeks before their start date. IT wants to pre-create email, collaboration tools, and configure machines so they can work immediately on day one. However, the system must still **prevent that person from accessing systems prior to the permitted milestone**, except for pre-start onboarding flows explicitly permitted by policy.

Example:

| Milestone | Illustrative Timestamp | What Happens |
|---|---|---|
| HR confirms hire | 20/11, 10:00 | Sends trusted Joiner event. |
| Identity created | 20/11, 10:05 | IAM generates identity ID, stores attributes and source link. |
| Accounts staged | 25/11, 14:00 | IdP and target apps create accounts in pending or restricted state. |
| **Activation date/time** | **01/12, 08:00** | Workflow checks conditions and enables access per policy. |
| Completion check | 01/12, 08:03 | Reads back state and permissions at mandatory systems. |

Timestamps above are examples only. Enterprises may choose to activate at start of day, shift start, after verification completes, or at another milestone. Decisions must rely on contracts, business workflows, risk, and organizational access policies.

### Easily Confused Concepts

| Concept | Question Answered | Does It Automatically Permit Access? |
|---|---|---|
| **Hire / contract start date** | When does the HR/contract relationship begin? | Not automatically; input for computing access. |
| **Identity creation time** | When was the IAM identity record created? | No. |
| **Account provisioning time** | When was the User created in IdP/apps? | Not necessarily; account may be disabled or lack entitlements. |
| **Activation effective time** | When does policy permit access to start? | A necessary condition; other conditions remain. |
| **Authentication enrollment time** | When did the user register a passkey/MFA? | Does not automatically grant access to business resources. |
| **First successful login** | When did the first successful login occur? | An observed event, potentially later than activation date. |
| **Entitlement effective time** | When does a specific permission take effect? | May differ from account activation time. |
| **End / deactivation time** | When must access cease? | Upper bound of the valid access window. |

**Account existence** and **account permitted to operate** are two distinct states. **Timely activation** also differs from **actual permissions synced successfully**; the latter must be verified at target applications.

## 2. Sources Determining the Activation Date

Activation dates are typically derived from an authoritative source, such as HRIS/HCM, a contractor contract system, or a dedicated approval workflow. IAM should not guess this date from an onboarding email receipt date, when a manager sends a message, or when an account was created.

Key inputs include:

| Data Field | Meaning | Controls |
|---|---|---|
| `personId` / `sourceId` | Person identifier in the source system. | Use consistent namespace/source; avoid misbinding. |
| `employmentStartAt` | When employment relationship takes effect. | Verify date, contract type, update events. |
| `accessActivationAt` | When policy permits access to start. | Computed per authoritative rules; may differ from first workday. |
| `employmentEndAt` | When relationship ends or expires. | Check upper bound; never activate after Leaver. |
| `employmentStatus` | Pending, active, hire cancelled, departed... | Read latest status at activation. |
| `proofingStatus` | Identity verification status. | Meets level required for intended access. |
| `approvalStatus` | Access/exception approvals. | Sensitive access needs valid approval. |
| `sourceVersion` / `eventId` | Change ordering and idempotency. | Prevent stale events overwriting newer milestones. |
| `timeZone` | Timezone used to interpret business time. | Use timezone defined by source and policy. |

**Work start date is not necessarily the direct activation date.** For instance, a company lets newcomers complete an MFA enrollment step before their start date without granting access to internal data. In that case, separate **onboarding-support access** from **official work access**, each with its own time conditions.

### Who Is Accountable?

- **HR or contract owner:** supplies employment relationship, effective dates, and source status.
- **IAM / identity governance:** interprets rules, orchestrates activation schedules, links identities, and tracks state.
- **IdP and provisioning services:** executes changes to Users, groups, login methods, or target accounts upon request.
- **Resource owner / approver:** confirms separately approved permissions, scope, and durations.
- **Business applications:** enforce authorization at usage time, even when SSO succeeded.
- **Audit / monitoring:** reconciles actual timestamps, drift, and evidence.

## 3. Time Must Be Exact: Date, Hour, Timezone, and Validity

A field `2026-12-01` holds only a **calendar date**, leaving the exact activation moment undefined. "Start of day" in Ho Chi Minh City differs from "start of day" in New York. Similarly, a night-shift worker may start at 22:00 local time.

During implementation, agree on:

1. **Time unit:** calendar date or full timestamp; if date-only, what rule converts it to a specific hour?
2. **Authoritative timezone:** timezone of work location, organization, contract, or source system?
3. **Conversion at storage and execution:** store absolute timestamps (e.g., UTC) while retaining business timezone for audit and interpretation.
4. **Shift or location changes:** timezone/shift changes must generate versioned update events, never silent edits.
5. **Daylight Saving Time (DST):** some timezones have non-existent or repeated hours during DST transitions; policies must define ambiguous cases.
6. **Clock synchronization:** schedulers, IdP, and logging systems need reliable clocks; measure lag and never treat event receipt time as effective time.

Example event with explicit timezone:

~~~json
{
  "source": "HRIS",
  "personId": "EMP-2041",
  "accessActivationAt": "2026-12-01T08:00:00+07:00",
  "businessTimeZone": "Asia/Ho_Chi_Minh",
  "sourceVersion": 38
}
~~~

In the example, 08:00 in Vietnam equals **01:00 UTC**. Using timestamps with explicit offsets and timezones prevents premature or delayed activation caused by servers running in different timezones.

**Technical note:** Do not simply convert a date to 00:00 UTC if the contract specifies starting at 08:00 local time. For countries observing DST, use libraries supporting IANA timezones and explicit rules for repeated or skipped times.

### Valid Access Time Window

A common representation is a half-open interval:

~~~text
start = accessActivationAt
end   = accessEndAt
isWithinWindow(now) = start <= now AND (end is null OR now < end)
~~~

This syntax is illustrative only. Time conditions alone are **not enough** to permit access; identity status, proofing, approvals, policies, and resource-level permissions are also required. The rule `now < end` avoids ambiguity at the exact closing second; systems should establish a uniform convention with the HR source.

## 4. Pre-Provisioning and Activation Are Two Distinct Steps

Good Joiner design typically prepares accounts beforehand while **restricting permissions until the valid milestone**.

~~~mermaid
flowchart TD
    HR["HR emits Joiner<br/>source + effective date"] --> V["Check source, proofing<br/>resolve identity"]
    V --> I["Create IAM identity<br/>PENDING_ACTIVATION"]
    I --> P["Pre-provision IdP/User<br/>and app accounts per policy"]
    P --> S["Record activation schedule<br/>with version and conditions"]
    S --> T{"Activation time<br/>arrived?"}
    T -->|Not yet| S
    T -->|Yes| G{"Revalidate HR status,<br/>proofing, approval, Leaver?"}
    G -->|Failed| B["BLOCKED / SUPERSEDED<br/>log reason and alert"]
    G -->|Passed| A["Enable access capability<br/>and required entitlements"]
    A --> R["Readback at IdP/apps<br/>roles + sessions + status"]
    R --> Q{"Matches desired state?"}
    Q -->|Yes| O["ACTIVE / VERIFIED<br/>audit"]
    Q -->|No| F["PARTIAL_FAILURE<br/>retry / reconcile / owner"]
~~~

### Pre-Provisioning: Conditional Preparation

Before the activation date, IAM may create identity records, IdP Users, and target accounts depending on technical capability. However, **actual access-blocking mechanisms** must be established, such as disabled status, unprivileged groups, deny policies, or permitting only a scoped enrollment flow.

Simply setting a `PENDING_ACTIVATION` label inside IAM is **insufficient** if the target account is already enabled, holds a usable password, or possesses local permissions. Read back actual state rather than checking only workflow rows.

### Activation: Re-Check Before Turning On

When due, the workflow must re-verify:

- The Joiner event remains valid and uncancelled; the work/contract relationship has not transitioned to Leaver.
- Identity is resolved to the right person; proofing and enrollment meet requirements.
- Planned permissions still match the **current role**, without using an old snapshot if a Mover occurred.
- Manager/sponsor/resource owners approved permissions requiring approval, and approvals have not expired.
- No active risk alerts or access locks require blocking activation per policy.
- End date has not passed and timezone interpretation aligns with the exact activation milestone.

If any condition fails, halt or constrain the affected activation portion, assign a reasoned status, and route to the owner. **Never run blind retries** to force an account on when the cause is a policy denial.

### Verification: Read State After Activation

Before declaring "complete," read back every mandatory system:

| Object | What to Verify |
|---|---|
| **IAM Identity** | Identity matches source, personId, valid status, and effective date. |
| **IdP User** | Enabled per policy; MFA/authenticators enrolled per requirement. |
| **SSO and sessions** | Login follows expected flow; no out-of-policy early login paths exist. |
| **SCIM / target apps** | Users and groups/roles synced, no excessive local permissions. |
| **RBAC/ABAC** | Permissions match role, tenant, subject, and enforcement conditions. |
| **Workflow/audit** | Timestamps, request/correlation ID, approvers, per-target outcomes present. |

IdP reporting success does not mean SCIM provisioned the CRM account or that the app permits the right business scope. Verification outcomes must be separated by application and permission type.

## 5. Designing Activation States and Tasks

A conceptual state model:

| State | Meaning | Next Action |
|---|---|---|
| `JOINER_RECEIVED` | Request received from authoritative source. | Validate, proof, match. |
| `IDENTITY_CREATED` | `identityId` and source link exist. | Stage accounts and compute permissions. |
| `PREPROVISIONED` | Mandatory accounts safely prepared. | Verify still restricted before effective time. |
| `PENDING_ACTIVATION` | Valid future milestone or waiting condition exists. | Register schedule and watch for update events. |
| `ACTIVATION_DUE` | Activation milestone reached. | Re-check latest source status and policy. |
| `ACTIVATING` | Executing per target. | Record results, readback, handle partial outcomes. |
| `ACTIVE_VERIFIED` | Mandatory conditions satisfied, permissions verified. | Maintain Mover/Leaver lifecycle. |
| `BLOCKED` | A security/business condition unmet. | Route to reviewer/owner, await valid event. |
| `PARTIAL_FAILURE` | Some targets not yet updated accurately. | Controlled retries, reconciliation. |
| `SUPERSEDED` | Old schedule replaced by newer event or Leaver. | Never reactivate access on old schedule. |

State names are **internal design examples**, not mandatory SCIM or IdP standard states. An identity can be `PREPROVISIONED` in IAM while apps sit in varying states; thus track both **overall state** and **per-target-system state**.

### Illustrative Activation Logic

Pseudocode:

~~~text
activateJoiner(job):
    identity = loadIdentity(job.identityId)
    latest = loadAuthoritativeEmployment(identity.sourceKey)

    if job.version != identity.currentActivationVersion:
        return SUPERSEDED

    if latest.status in [CANCELLED, TERMINATED, LEAVER_EFFECTIVE]:
        ensureAccessDisabled(identity)
        return SUPERSEDED

    if now() < identity.activationAt:
        return NOT_DUE

    if identity.endAt != null AND now() >= identity.endAt:
        ensureAccessDisabled(identity)
        return SUPERSEDED

    if not proofingSatisfied(identity):
        return BLOCKED("PROOFING_REQUIRED")

    desired = evaluateCurrentPolicy(
        identity,
        latest,
        validApprovals(identity)
    )
    if not desired.activationAllowed:
        return BLOCKED("POLICY_NOT_SATISFIED")

    results = reconcileTargetsIdempotently(identity, desired)
    verified = readBackRequiredTargets(identity, desired)
    writeAudit(job, latest, desired, results, verified)

    if verified.allMandatoryTargetsPass:
        return ACTIVE_VERIFIED
    return PARTIAL_FAILURE
~~~

This is illustrative logic, not complete production code. Production implementations must guard against race conditions using concurrency locks or version-conditional updates, ensure scheduler reruns stay safe, and prioritize Leaver revocation requests.

### Preventing Duplicate Activation

Scheduled tasks, message queues, or webhooks may execute multiple times due to timeouts. Implement:

1. **Idempotency key** tied to identity, action type, and activation version.
2. **Compare-and-set / transaction** so multiple workers cannot corrupt state transitions concurrently.
3. **Upsert or check-before-create** at IdP/SCIM to prevent duplicate accounts.
4. **Readback after timeout:** an API may have succeeded even though the client missed the response.
5. **Audit by correlation ID** so a repeated activation is recognized as a retry, not a new event.

For instance, if enabling the IdP User succeeded yet the Git connection timed out, the retry must read back Git status and execute only missing parts. Never auto-regrant a high-privilege role or resend sensitive onboarding info.

## 6. Activation Date and Actual Access Permissions

In IAM, an access decision can be described as:

~~~text
ALLOW access WHEN
    identity.status = ACTIVE
    AND now >= accessActivationAt
    AND (accessEndAt IS NULL OR now < accessEndAt)
    AND proofingRequirementSatisfied = true
    AND authenticationRequirementSatisfied = true
    AND RBAC/ABAC policy allows(subject, action, resource, context)
ELSE DENY
~~~

**Do not assume every application natively understands `activationAt` conditions.** If an app simply reads SCIM-pushed groups without evaluating time bounds itself, the provisioning workflow must manage when groups are added/removed alongside reconciliation. Where apps support runtime time policies, evaluating conditions there reduces sync-lag risk.

### RBAC and ABAC

- **RBAC** determines baseline permissions by role, e.g., DeveloperReader or SupportAgent; roles may be staged early yet take effect only per policy.
- **ABAC** inspects attributes such as `employmentStatus`, `startAt`, tenant, team, and required assurance levels; if attributes are cached too long, apps can mis-evaluate the activation milestone.
- **Least privilege** ensures enabled access serves only current duties, right resources, and timeframe. Never auto-grant admin access simply because an employee activated.
- **SoD/PAM** still govern privileges: identity activation does not replace independent approvals, JIT, or time-bound privileged sessions.

### IdP, SSO, and SCIM

| Component | What Can It Support on Activation Date? | Limitations |
|---|---|---|
| **IdP** | Enable User, apply login conditions, MFA, and update groups. | Does not automatically assure local permissions in every app. |
| **SSO (OIDC/SAML)** | Permits federated login after valid auth. | Does not compute permission schedules, contract expiry, or revoke old tokens. |
| **SCIM** | Create/update User/Group, change status per target API. | SCIM is not a scheduler and does not guarantee terminating sessions/tokens. |
| **RBAC/ABAC** | Enforces functions and resource usage conditions. | Must consume trustworthy, sufficiently fresh attributes. |
| **IGA/IAM workflow** | Schedules, approves, tracks, and reconciles. | Must confirm the target operation actually applied. |

For SCIM, `active=true` usually indicates an active account at the service provider, though actual enforcement depends on product and config. An app may retain local permissions or independent sessions. **Never conclude "access opened accurately" from an `active` value alone.**

## 7. Tricky Edge Cases to Handle

### 7.1. Start Date Pushed Back

HR moves the milestone from 01/12 to 15/12 after IAM pre-provisioned accounts. The system must update the activation schedule to the **new version**, while ensuring no accounts or permissions opened early.

If the old schedule runs concurrently with the update event, activation must inspect the latest record and use conditional updates so it never activates on a superseded version.

### 7.2. Hire Cancelled Before Start Date

A `CANCELLED` or Leaver event taking effect before activation must **disable access paths and cancel old schedules**. Prepared accounts must be closed or handled per policy to avoid orphan accounts. Never let a scheduler reopen an account days after hiring was cancelled.

### 7.3. Employee Changes Position Before Activation Date

Someone is hired into Team A, yet just before start date HR moves them to Team B. Permissions staged for Team A become wrong. At activation, recompute roles and scope against current source data, remove unfit Team A access, and grant only Team B access per fresh approval.

### 7.4. Proofing or MFA Incomplete

The effective date arrives, yet identity proofing lacks the required level or the user has not registered MFA. Keep the account restricted and allow a secure **enrollment flow** if policy supports it, without auto-granting sensitive permissions while security conditions remain unmet.

### 7.5. Target Application Out of Sync

The IdP enabled the User, yet Git or CRM has not created the account or applied roles. IAM must record `PARTIAL_FAILURE` per target, alert the owner, and run controlled retries. If the failed system is mandatory for work, do not announce onboarding complete.

### 7.6. Late Scheduler Run or System Outage

If the scheduler missed 08:00 and runs at 08:12, check whether **current** source status and policy still permit activation. Never blindly catch up using stale data. Logs must separate `scheduledAt`, `startedAt`, `completedAt`, and `verifiedAt` to measure delay.

### 7.7. Existing Account or Rehired Employee

An account sharing an email might belong to someone else or to this person from a prior engagement. Resolve via source IDs and reliable evidence; never auto-reopen accounts and restore old access. A new Joiner's activation date does not make entitlements from an old contract valid.

### 7.8. Employees Working Across Timezones

HR records the start date in Vietnam time, orchestration runs in UTC, and a SaaS app uses another timezone. Pipelines must convert business milestones to absolute timestamps while logging original timezones for audits. Never compare date/time strings lacking timezones.

### 7.9. Service Accounts and Workloads

Machine identities may use deployment dates or service contract effective dates instead of employee hire dates. Before activation, verify owner, actual workload, trust relationships, and permission scope; when the service retires, revoke along the workload lifecycle. Never apply human document proofing directly to service accounts.

### 7.10. Onboarding Permissions Granted Before Official Date

Sometimes newcomers need access to a document-signing portal or MFA enrollment before their start date. Grant a **separate, narrow, time-bound onboarding permission set**, without defaulting on business permissions or internal data. Pre-start access flows must never self-escalate to production rights just because an account exists.

## 8. Audit Design and Completion Criteria

A trustworthy activation event should retain:

| Audit Data | Example | Purpose |
|---|---|---|
| Identity and source key | `ID-8F31`, `HRIS-A:EMP-2041` | Identifies right person and namespace. |
| Event and version | `JOINER-9201`, version 38 | Prevents duplicate processing and stale events. |
| Source milestone | `2026-12-01T08:00:00+07:00` | Proves permitted time. |
| Execution timestamps | `startedAt`, `completedAt`, `verifiedAt` | Measures latency and traceability. |
| Check outcomes | HR active, proofing pass, approval valid | Explains why activation was allowed. |
| Desired access | Roles, scopes, expiration, policy version | Compares against actual access. |
| Per-system results | IdP PASS, Git PASS, CRM PENDING | Identifies partial failures. |
| Accountable people/systems | Workflow actor, owner, approver | Supports investigations and exception handling. |
| Correlation ID | `act-2041-v38` | Correlates logs across components. |

Illustrative internal event example:

~~~json
{
  "eventType": "IDENTITY_ACTIVATION",
  "identityId": "ID-8F31",
  "sourceKey": "HRIS-A:EMP-2041",
  "sourceVersion": 38,
  "activationAt": "2026-12-01T08:00:00+07:00",
  "executedAt": "2026-12-01T08:00:04+07:00",
  "state": "PARTIAL_FAILURE",
  "policyVersion": "iam-access-v5",
  "targetResults": [
    {"target": "CORPORATE_IDP", "status": "VERIFIED"},
    {"target": "GIT", "status": "VERIFIED"},
    {"target": "CRM", "status": "PENDING_RETRY"}
  ],
  "correlationId": "act-2041-v38"
}
~~~

This is a conceptual JSON model, **not a standard schema from SCIM/OIDC or a specific product**. Production logs must omit passwords, intact tokens, private keys, or unnecessary sensitive identity evidence.

### Completion Criteria

An activation succeeds only when:

1. **Right subject:** identity binds to source and verified record, with no ambiguous mappings.
2. **Right time:** current time and policies permit activation; no effective Leaver/cancellation exists.
3. **Right permissions:** roles, tenant, resources, and conditions reflect current position and valid approvals.
4. **Right actual state:** mandatory targets have been read back and match desired state.
5. **No excess access:** prepared accounts and groups did not accidentally open access before the milestone; unfit old permissions are gone.
6. **Evidenced:** audit, correlation ID, per-target outcomes, owner, and discrepancy handling exist.

In multi-app environments, identify **mandatory targets** for day one versus non-mandatory targets that can continue asynchronously. Never equate "safe access provisioning" with raw task-success counts.

### Metrics to Monitor

- **Activation lateness:** lag between permitted milestone and verified readiness of mandatory targets.
- **Early access incidents:** occurrences of access detected before policy milestone.
- **Partial provisioning rate:** fraction of activations with at least one failed or mismatched target.
- **Stale schedule attempts:** count of outdated scheduled jobs blocked due to Mover/Leaver/effective-date updates.
- **Orphan pre-provisioned accounts:** prepared accounts lacking a valid Joiner or owner.
- **Time to reconcile:** duration to resolve drift between desired state and observed state.

Operational thresholds should be set by the organization based on risk, resource sensitivity, and service agreements; no single number fits all environments.

## 9. Practical Scenarios

### Scenario A — Pre-Created, Enabled Early

**Context:** New employee Lan starts on 01/12 at 08:00. On 25/11, IT creates the IdP User and attaches group `SupportAgent`. SaaS CRM permits login immediately once a User holds that group.

**Question:** What risk arises?

**Hint:** Pre-provisioning is activating permissions prematurely. Require disabled/deny mechanisms or withhold effective groups, limit pre-start enrollment permissions, and read back actual CRM permissions.

### Scenario B — HR Pushes Back Start Date

**Context:** HR shifts Lan's start date from 01/12 to 15/12. The scheduler still holds an activation job for the old version.

**Question:** How do you prevent activating on the outdated schedule?

**Hint:** Store source version and schedule records, mark old jobs `SUPERSEDED`, inspect latest HR state, and compare versions immediately before turning permissions on. Retries of old jobs must safely become no-ops.

### Scenario C — Timezone Mismatch

**Context:** HR records "01/12 08:00" in Vietnam time, yet the scheduler interprets it as 08:00 UTC.

**Question:** What discrepancy occurs and how do you fix it?

**Hint:** Activation occurs seven hours later than intended. Require explicit timezone `Asia/Ho_Chi_Minh` from source, store offset timestamps or converted UTC timestamps, and verify on target systems.

### Scenario D — Leaver Arrives Mid-Retry

**Context:** An activation job failed on Git and retries. Meanwhile HR reports the hire was cancelled and permissions were revoked at the IdP.

**Question:** Should the retry job proceed to open the Git User?

**Hint:** No. Check the latest state/version and prioritize cancellation/revocation; reconcile pre-created accounts so no residual access paths remain.

### Scenario E — Right Activation Date, Wrong Permissions

**Context:** An employee transfers from support to accounting one day before activation. The IdP enables on time at 08:00, yet the `SupportAgent` group from an old snapshot still gets applied.

**Question:** Did activation complete validly?

**Hint:** No. Timely execution is not enough; recompute desired entitlements from Mover and current source data, remove old groups, obtain new approvals, and read back in apps.

## 10. Self-Check Questions

**1. An identity is created and has an email—does that mean the user can log in before the start date?**

No. Creating identities/accounts and granting access are distinct steps; actual enforcement controls must hold until policy permits.

**2. Why does the activation date need a timezone-aware timestamp instead of just a date string?**

Because systems span different timezones, shifts, and DST rules. Timestamps with offsets and business timezones ensure accurate execution and auditing.

**3. Does SCIM User `active=true` prove all permissions match policy?**

No. You must read back groups, roles, local permissions, data scopes, sessions, and statuses of related targets.

**4. The scheduler receives the same activation job twice due to timeout. What prevents duplicate accounts?**

Idempotency keys, source mapping locks, conditional updates, checking observed state, and readback prior to retrying.

**5. If HR emits Leaver before the activation milestone yet the old job still triggers on schedule, what must happen?**

Do not activate. Mark the old schedule invalid, revoke prepared accounts, verify access paths, and log an audit.

**6. If the CRM account fails after the IdP enables successfully, what status should be reported?**

Track `PARTIAL_FAILURE` or equivalent, retry safely, reconcile, and declare mandatory parts complete only once verified.

**7. A newcomer needs to fill out onboarding forms before their start date; what is the safe solution?**

Grant only an approved, narrow, time-bound onboarding flow; never open business permissions or sensitive data before official activation.

## Key Takeaways

- **Activation date** is the milestone permitting access per policy, distinct from identity creation date, User provisioning date, and first login date.
- **HR/contract source**, effective dates, timezones, proofing, approvals, and latest JML state must be verified prior to activation.
- **Pre-provisioning** prepares accounts, but access restrictions must actually take effect at the IdP and applications—never rely solely on a status label.
- **IdP/SSO/SCIM** support authentication and provisioning; **RBAC/ABAC** ensure right roles and scopes. Success on one system does not prove all targets succeeded.
- **Idempotency, event version checks, readback, reconciliation, and audits** prevent premature, duplicate, or stale-schedule activations and curb residual access.
- Activation finishes safely when **right person, right time, right permissions, and verified actual state** are achieved, ready for future Mover changes and Leaver revocations.
