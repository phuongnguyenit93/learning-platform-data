# Right Time in IAM: Granting and Revoking Access Only While Valid

In Identity and Access Management (**IAM**), the **"right time"** goal ensures a subject may use accounts and access rights **only while the relationship, assignment, and grant conditions remain valid**. The same person, action, and resource might be permitted at 09:00 yet must be denied at 17:00 because a shift ended, temporary support access expired, or employment terminated.

This goal spans **Identity Lifecycle Management** under the **Joiner–Mover–Leaver (JML)** model: activating at the right start time upon joining, updating permissions upon role change, and suspending or revoking upon expiration. Components such as the HR source system, **IdP**, **SSO**, **SCIM**, **RBAC/ABAC**, service accounts, and auditing must work together to minimize **residual access windows**.

> **Core Idea:** Access validly granted at one point is not automatically valid forever. Every access decision must consider time and sufficiently fresh state across identity, permissions, resources, and active sessions.

## 1. Learning Objectives

After this lesson, learners should be able to:

1. Explain "right time" and distinguish it from "right person", "right access", and "right resource".
2. Recognize **start date**, **effective time**, **expiration**, **suspension**, **revocation**, and **reinstatement** milestones.
3. Design **Joiner–Mover–Leaver** workflows that handle timing, late events, and out-of-order events.
4. Understand the difference between **entitlement expiration**, **account lock**, **access token expiration**, **session revocation**, and **standalone credential revocation**.
5. Apply **Just-in-Time (JIT)** access, time-bounded permissions, and approvals for privileged operations.
6. Identify where permissions must be re-checked in APIs, background jobs, and long-running transactions.
7. Measure revocation latency, detect residual access, and produce audit evidence.

## 2. What Does "Right Time" Mean?

Suppose a contractor is assigned to support a production system from 09:00 on December 5 to 17:00 on December 7. The contractor has verified identity, MFA, and approved operational permissions. Within the allowed window, specified actions are valid; after 17:00 on December 7, continuing to open administrative sessions violates policy even if the account still exists in the IdP.

| Goal | Question | Failure Example |
| --- | --- | --- |
| **Right person** | Is this the verified subject? | Using someone else's account. |
| **Right access** | What action may the subject perform? | Having delete permission instead of read-only logs. |
| **Right resource** | Which resource may the subject use? | Accessing production B instead of production A. |
| **Right time** | Is access valid **at request time** and still permitted to continue? | Continuing access after contract or shift end. |

"Right time" is not merely setting an `expiresAt` field. It encompasses **timing rules**, **authoritative change signals**, **synchronization latency**, **previously issued sessions**, and **evidence that access can no longer be used**.

### 2.1. Distinct Timestamps Not to Conflate

| Milestone | Meaning | Example |
| --- | --- | --- |
| **Event time** | Business event occurs at source. | HR confirms employee departure. |
| **Effective time** | Change takes effect per policy. | Lock access starting at 18:00 today. |
| **Received / processing time** | IAM receives and processes the event. | System receives notification at 18:02. |
| **Provisioned time** | Grant/revoke command sent to target app. | SCIM sends request at 18:03. |
| **Confirmed time** | Target app confirms desired state. | App confirms deactivation at 18:04. |
| **Last successful access** | Latest observed successful access. | Old session executes an API call at 18:05. |

These are **different measurements**. A revocation command may be dispatched on time while an old session remains active. When auditing, explicitly state whether you measure dispatch time, application acknowledgment time, or the time **actual access was blocked**.

## 3. Types of Time Boundaries in IAM

### 3.1. Work-Relationship Duration

Employee or partner access typically relies on contracts and HR status. Reference fields:

```yaml
personId: P-2048
relationshipType: CONTRACTOR
relationshipStatus: ACTIVE
validFrom: "2026-12-05T02:00:00Z"
validUntil: "2026-12-07T10:00:00Z"
sourceSystem: CONTRACTOR_MANAGEMENT
sourceRecordId: CONTRACT-839
```

These timestamps represent **09:00 on Dec 5 and 17:00 on Dec 7 in Vietnam (UTC+7)**. For storage and comparison, prefer timezone-explicit instants or UTC instants. `validUntil` is a policy boundary; inclusive/exclusive interpretation must be consistent.

### 3.2. Role or Entitlement Duration

Someone actively employed may hold a special permission for only two hours:

```text
subject: P-2048
permission: production:read-logs
resourceScope: cluster-ap-southeast-1
grantedAt: 2026-12-05T02:00:00Z
validUntil: 2026-12-05T04:00:00Z
approvalId: CHG-920
```

Here, the employment relationship and account have not expired, yet the **specific entitlement** must lose effect at `validUntil`.

### 3.3. Login Session and Token Lifetimes

An SSO session or access token has its own lifetime. For instance, an access token with `exp` expires after 15 minutes. This bounds token longevity but **does not guarantee immediate revocation** if the user leaves within those 15 minutes.

Beyond access tokens, consider:

- Refresh tokens, which can mint new access tokens unless revoked.
- Login sessions at the IdP and local sessions in applications.
- Session cookies or application-specific API credentials.
- Personal Access Tokens (PATs), SSH keys, API keys, and secrets not necessarily governed by SSO sessions.

Each has its own lifecycle and revocation mechanism; the organization must know **which access remains usable** after an account or entitlement changes state.

### 3.4. Resource Lifetimes and Business Timing Conditions

Resources also expire or close: closed contracts, archived projects, decommissioned servers, ended maintenance windows. Previously valid actions can be denied because **resource state** changed.

For example, an invoice approver may not approve invoices after the accounting period closes. This is a business timing condition enforced alongside IAM policies.

## 4. Expressing Clear Time Policies

An authorization decision can be modeled across four components: **subject, action, resource, context**. Time belongs to context, yet timing data may also reside on identities, entitlements, and resources.

Example policy for accessing sensitive documents:

```text
ALLOW if and only if:
    subject.status == ACTIVE
    AND relationship.validFrom <= trustedNow
    AND trustedNow < relationship.validUntil
    AND entitlement.status == ACTIVE
    AND entitlement.validFrom <= trustedNow
    AND trustedNow < entitlement.validUntil
    AND subject.tenantId == document.tenantId
    AND action == "read"
    AND document.status == ACTIVE
    AND session.assurance meets policy
OTHERWISE DENY
```

This intentionally uses a **half-open interval**:

```text
[validFrom, validUntil)
```

Meaning start is **inclusive** of `validFrom` and end is **exclusive** of `validUntil`. Consequently, at the exact expiration instant, the permission is no longer valid. This is a common design choice, not an automatic rule across all IAM products.

Establish conventions for:

1. **Clock source:** trusted server clock; never use client device clocks to decide access.
2. **Timezones:** store and transmit explicit instants; convert to local time in UIs as needed.
3. **Precision:** seconds, milliseconds, or another resolution; handle expiration boundaries consistently.
4. **Missing values:** if `validUntil` is absent, is it explicitly approved long-lived access or malformed data that must deny?
5. **State precedence:** `TERMINATED` or emergency lock requests must not be overwritten by delayed `ACTIVE` events.
6. **Data freshness:** how long do permission caches live, and which events invalidate them?

## 5. Joiner: Activating on the Right Start Date

### 5.1. Preparing Ahead Does Not Mean Early Access

When a new hire has completed onboarding paperwork before their start date, the organization may **pre-provision** accounts, devices, or app groups to prevent delays. However, pre-creating accounts must be separated from **permitting usage**.

A Joiner workflow may include:

1. HRIS emits an approved worker event with `effectiveStartAt`.
2. Orchestrator verifies source data, subject ID, and effective date.
3. IdP creates the account record in an appropriate state; apps are prepared if policy allows.
4. Baseline permissions are scheduled to activate at or after the start time.
5. Provisioning reads back account/group state in target systems.
6. Record actual activation time, errors, or lag relative to desired time.

**Example:** an employee starts Monday at 08:00. The account may be created the prior Friday, yet production access activates only once valid events and conditions hold. Policy must define whether the account may enroll MFA beforehand or access a limited onboarding portal.

### 5.2. What If the Start Date Is Postponed?

Suppose HRIS pushes `effectiveStartAt` from Dec 5 to Dec 12 after provisioning jobs were already scheduled. If the orchestrator fails to cancel or reschedule the old job, access may open seven days early.

Mitigations:

- New events carry a **version or trustworthy sequence** to identify newer data.
- Update the activation plan and cancel/invalidate previously scheduled jobs.
- At activation time, **re-read current state** from the authoritative store before enabling access.
- If authoritative verification is missing or state conflicts, do not auto-activate sensitive access.

## 6. Mover: Changing Permissions at the Role-Transition Boundary

**Mover** does not merely mean "add new groups." When changing departments, projects, seniority, or employment type (e.g., employee to contractor), determine **which permissions to remove, which to grant, and from what exact time**.

Example: an operations engineer transfers to the product team effective 00:00 on Jan 1. The system must account for:

- When the new role takes effect.
- When the old role becomes invalid.
- An approved handover window if genuinely needed.
- Inherited permissions, direct grants, local permissions, and existing tokens.
- Drift between IAM's desired state and application observed state.

### 6.1. Risk of Overlapping Access Lasting Too Long

If old access stays active after new access is granted, the user gains a privilege combination exceeding job needs (**privilege creep**).

Illustrative table:

| Phase | Required Permissions | Timing Control |
| --- | --- | --- |
| Before transfer | Customer support for project A | Retain old permissions until effective time. |
| At transition | Product team resources | Grant new role and begin revoking old permissions. |
| Approved handover | Viewing specific legacy tickets if needed | Narrowly scoped exception with automatic expiration. |
| Post-handover | Only new role permissions | Reconcile, remove anything outside target set. |

Not all systems support **atomic** permission transitions across multiple apps. Workflows must define operation order, acceptable lag thresholds, and partial-failure handling. For sensitive privileges, policy may prioritize **revoking old access before opening conflicting new access**.

### 6.2. Rehire and Access Restoration

Rehiring a former employee does not mean restoring **every historical permission**. The identity may re-link to the same subject after verification, but the new permission set must be evaluated for the **current** work relationship. Legacy entitlements, admin rights, keys, and revoked sessions must not resurrect simply because HR status returns to `ACTIVE`.

## 7. Leaver: Revoking on Time, Including Emergencies

When employment or contracts end, permissions must expire at the time dictated by the authoritative source and organizational policy.

Distinguish these scenarios:

| Scenario | Timing Characteristic | Primary Action |
| --- | --- | --- |
| Planned departure | End date known in advance | Schedule and prepare deprovisioning; confirm at cutoff. |
| Contractor expiration | Has `validUntil` | Expire automatically; review approved extensions. |
| Suspension | May require immediate lock with later reinstatement | Suspend access, track reason and reinstatement approver. |
| Termination / security incident | Requires emergency deactivation | Enforce access block, revoke sessions/credentials per capability. |
| Ownerless account | No valid relationship | Quarantine, review, revoke, or transfer ownership per policy. |

### 7.1. Revocation Chain Does Not Stop at the IdP

A Leaver workflow may include:

1. **Receive effective cutoff:** HRIS/contractor system emits termination event.
2. **Update identity state:** disable login in the IdP per policy.
3. **Handle sessions:** revoke sessions/refresh tokens and force re-authentication where supported.
4. **Deprovision:** use SCIM or target APIs to disable accounts and remove groups/entitlements.
5. **Revoke other paths:** personal API keys, PATs, SSH keys, VPN, local accounts, direct shares.
6. **Reconcile:** read back each app's state and flag unconfirmed revocations.
7. **Store evidence:** requester, effective time, processing time, outcomes, and open exceptions.

**Common pitfall:** SCIM may set `active: false` in a target app, yet that does not mean every session, access token, share link, or standalone credential is invalidated instantly. Actual behavior depends on each app.

### 7.2. Late Events Must Not Extend Access

If a user had to be locked at 18:00 but the orchestrator receives the notice at 18:08, that 8-minute **revocation lag** must be recorded and addressed by risk level. Never "adjust" the effective timestamp to 18:08 to make reports look cleaner.

In emergencies, use priority notification paths, webhooks, direct IdP/PAM actions, or proxy/API blocks. The goal is minimizing elapsed time until **the user genuinely cannot continue accessing systems**.

## 8. Identity States and State Transition Rules

An illustrative state model:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> ACTIVE: Start date reached + conditions met
    PENDING --> CANCELLED: Hiring/contract cancelled
    ACTIVE --> SUSPENDED: Suspension / risk
    SUSPENDED --> ACTIVE: Approved reinstatement
    ACTIVE --> TERMINATED: Leaver
    SUSPENDED --> TERMINATED: Leaver
    TERMINATED --> [*]
    CANCELLED --> [*]
```

This model is **conceptual**: some systems include `DISABLED`, `EXPIRED`, `LOCKED`, `ARCHIVED`, or different rehire rules. What matters is **explicitly defining what access corresponds to each state**.

Useful rules:

- `PENDING` opens no production access prior to effective time.
- `SUSPENDED` denies access until a valid reinstatement decision arrives.
- `TERMINATED` cannot be reverted to `ACTIVE` by stale attribute-update events.
- A **rehire** is a distinct authorized workflow with its own approval; it may reuse the old identity link while re-evaluating permissions from scratch.
- Distinguish **account lockout from failed passwords** from **employment suspension**, as unlocking conditions differ greatly.

Identity state is one input; **entitlement, resource, and session validity** must still be checked independently per policy.

## 9. JIT, Temporary Privileges, and Shift-Based Access

### 9.1. Just-in-Time (JIT)

**JIT access** grants elevated access only when a real business need arises, for a short window, instead of holding standing high privileges.

Sample workflow:

1. An engineer requests `production:restart-service` on service X for 30 minutes.
2. The system verifies identity, active employment, resource scope, and risk conditions.
3. An authorized approver or automated policy approves.
4. PAM/IAM activates the role/entitlement and records `validUntil`.
5. API/infrastructure enforces exact scope during the valid window.
6. Upon expiration or early revocation, the system removes the permission, handles active sessions/credentials, and verifies post-conditions.

```mermaid
flowchart LR
    A[Request] --> B[Evaluate & approve]
    B --> C[Grant scoped privilege]
    C --> D[Access window]
    D --> E{Expired or revoked?}
    E -->|No| D
    E -->|Yes| F[Remove permission]
    F --> G[Verify & audit]
```

**JIT differs from MFA:** MFA raises assurance of the subject's authentication; JIT bounds **when and for how long a privilege exists**. Sensitive systems often require both.

### 9.2. Shift-Based, Incident, and Emergency Access

Some permissions are valid only during on-call shifts or incident windows. Define:

- Which **timezone** governs the shift schedule?
- Are shift swaps updated prior to shift start?
- Is approval or step-up authentication required when entering a shift?
- When a shift ends, how long do existing tokens/sessions retain privileges?
- If the primary on-call is unavailable, how does backup handoff work?

**Break-glass** emergency access requires time bounds, alerting, logging, an accountable custodian, and post-incident review. Urgency does not mean permanent retention.

### 9.3. Leases Instead of Indefinite Grants

Temporary entitlements can be treated like a **lease** with a hard expiration. Renewal must be an **explicitly justified new action**, not an automatic extension upon every login.

Example:

```json
{
  "entitlementId": "ent-792",
  "subjectId": "P-2048",
  "resource": "service-x:production",
  "permission": "restart",
  "validFrom": "2026-12-05T03:00:00Z",
  "validUntil": "2026-12-05T03:30:00Z",
  "approvalId": "INC-1902",
  "state": "ACTIVE"
}
```

Never assume storing `validUntil` suffices on its own. **Both decision and target systems must actually enforce that boundary.**

## 10. SSO Sessions, Access Tokens, and Limits of Instant Revocation

When an IdP authenticates users via SSO, apps may hold local sessions or trust access tokens. State changes at the IdP do not automatically update every active grant.

### 10.1. Token Expiration and Account Revocation Are Distinct Events

Suppose an access token is issued at 17:50, expiring at 18:05; the employee leaves at 18:00.

If an API verifies only token signature and `exp`, it will keep accepting the token until 18:05 despite the IdP lock at 18:00. Short token lifetimes **shrink the risk window**, yet do not guarantee instant revocation.

Risk mitigations depend on architecture:

| Mechanism | Benefit | Limitation to Understand |
| --- | --- | --- |
| Short-lived access tokens | Bounds usage lifetime of issued tokens. | Exposure window remains until expiry. |
| API subject/entitlement status check | Denies early when state changes. | Adds latency/dependency; caches may serve stale state. |
| Token introspection (where suitable) | Checks active status with authorization server. | Does not automatically reflect fine-grained app permission changes. |
| Revoking refresh tokens/sessions | Blocks minting new access tokens/sessions. | Existing access tokens may stay valid depending on app checks. |
| Back-channel logout or custom session kill | Tells apps to close sessions where supported. | Effective only in integrated apps handling signals properly. |
| Target-system permission removal | Blocks actions under current permissions. | Requires per-system deprovisioning and verification. |

**Rule:** do not claim "locking the IdP immediately blocks every API" without verifying tokens, sessions, caches, and credentials in each application.

### 10.2. Clock Skew

Servers can drift out of sync. Some token validators permit a *clock skew tolerance* to avoid rejecting legitimate requests over minor drift. However, policy must **bound this tolerance**, especially for tightly timed expirations. Synchronize system clocks and verify `nbf`, `iat`, `exp` boundaries per platform design.

## 11. Time Synchronization Across HRIS, IdP, SCIM, and Apps

Distributed IAM systems rarely update all targets simultaneously. Example:

```mermaid
sequenceDiagram
    participant HR as HRIS
    participant OR as JML Orchestrator
    participant I as IdP
    participant S as SaaS / SCIM
    participant A as Application API
    HR->>OR: Leaver event (effectiveAt = 18:00)
    OR->>OR: Check version, status, timestamp
    OR->>I: Disable subject / revoke credentials
    I-->>OR: Processing status
    OR->>S: Deprovision / active=false
    S-->>OR: Update response
    OR->>A: Invalidate authz cache / revoke local access
    A-->>OR: Confirm access blocked
    OR->>OR: Reconcile all targets and record evidence
```

In practice, any step may fail or time out. The orchestrator must distinguish:

- **Desired state:** target state defined by authoritative source and policy.
- **Observed state:** actual state confirmed at the IdP or application.
- **Pending/failed state:** target has not yet proven it reached desired state.

A successful write call does not replace **readback or post-verification** when actual revocation confirmation is required.

### 11.1. Duplicate and Out-of-Order Events

Webhooks, queues, and network retries can cause:

- The same event delivered multiple times.
- A `MOVER` event arriving after `LEAVER` despite occurring earlier.
- A contract extension and a cancellation arriving out of order.
- A scheduled activation running after a start date was postponed.

Handling strategies should include:

1. **Idempotency:** duplicate `eventId` deliveries must not repeat provisioning mutations.
2. **Source ordering/versioning:** use `sourceVersion` or reliable source sequencing rather than server receipt time alone.
3. **Current-state reconciliation:** before sensitive operations, re-read the latest authoritative state.
4. **Conditional jobs:** a previously scheduled activation must not run if effective date or status changed.
5. **Emergency precedence:** suspensions/revocations follow priority policy and cannot be overwritten by stale updates.
6. **Dead-letter queues and alerting:** repeated failures must be visible, assigned, and post-verified.

Event ordering only makes sense when the source supplies **identifiers and versions within a consistent scope**; never compare version numbers across unrelated records.

## 12. Design Example: Time-Aware Lifecycle Orchestrator

Suppose the system receives a termination event:

```json
{
  "eventId": "hr-termination-9204",
  "personId": "P-2048",
  "source": "HRIS",
  "sourceVersion": 42,
  "eventType": "RELATIONSHIP_TERMINATED",
  "occurredAt": "2026-12-07T09:30:00Z",
  "effectiveAt": "2026-12-07T10:00:00Z"
}
```

Two distinct timestamps: the source recorded termination at **16:30 Vietnam time**, yet **effective at 17:00**. If policy requires immediate emergency lock, never assume it can wait until `effectiveAt`—follow the **event's directive and priority**.

### 12.1. Illustrative Logic

```text
onLifecycleEvent(event):
    assert isTrustedSource(event.source)
    assert event.personId is valid

    if alreadyProcessed(event.eventId):
        return ALREADY_HANDLED

    current = loadAuthoritativeLifecycleState(event.personId)

    if event.isStaleComparedTo(current):
        recordStaleEvent(event)
        return UNCHANGED

    nextState = applyAuthorizedTransition(current, event)
    persistDesiredStateWithVersion(nextState)

    if nextState.effectiveAt <= trustedNow():
        executeTransition(nextState)
    else:
        scheduleConditionalTransition(
            personId = nextState.personId,
            expectedVersion = nextState.sourceVersion,
            effectiveAt = nextState.effectiveAt
        )

executeTransition(expected):
    latest = loadAuthoritativeLifecycleState(expected.personId)

    if latest.version != expected.version:
        return CANCELLED_STALE_SCHEDULE

    if latest.state requires blocking access:
        blockAtIdentityProvider(latest.personId)
        revokeSupportedSessionsAndTokens(latest.personId)
        deprovisionDownstreamApplications(latest.personId)
        recordObservedStatesAndFailures(latest.personId)
        reconcileUntilPolicyRequirementSatisfied(latest.personId)
```

This is **conceptual pseudocode**, not a complete production algorithm. Real implementations must handle transactions, crash recovery, concurrency, retries, timeouts, versioning, and safe scheduling—defining which outcomes must succeed before allowing new access.

### 12.2. Separating Actions from Evidence

In the orchestrator's tracking table, record separately:

| System | Action | Status | Evidence |
| --- | --- | --- | --- |
| IdP | Lock account | `SUCCEEDED` | Readback state and timestamp. |
| SaaS A | SCIM deprovision | `SUCCEEDED` | Target account no longer active. |
| SaaS B | Revoke local role | `PENDING_MANUAL` | Ticket open, owner assigned. |
| Git | Revoke personal PAT | `FAILED` | API error, retry/investigation needed. |
| VPN | Terminate session | `SUCCEEDED` | Session no longer active per system. |

Do not report "Leaver fully complete" while Git retains an active token or SaaS B has not confirmed removal. Operationally, tier outcomes and alerts by target system criticality.

## 13. When to Check Permissions in APIs and Long-Running Work

### 13.1. Check-at-Operation-Time

Suppose a user logs in at 08:00, then is suspended at 10:00. When they call an API at 10:01, the API must evaluate **effective state at call time**, within system consistency bounds.

Sensitive actions may require checking simultaneously:

```text
permit(subject, action, resource, trustedNow) =
    subject.status == ACTIVE
    AND relationship.isEffectiveAt(trustedNow)
    AND entitlement.isEffectiveAt(trustedNow)
    AND resource.isEligibleFor(action, trustedNow)
    AND policy.allows(subject, action, resource)
```

If identity/permission state cannot be retrieved within acceptable bounds, the system must enforce **fail-closed or safe-degraded behavior**. For sensitive admin operations, never default failed permission lookups to ALLOW.

### 13.2. TOCTOU: Permissions Changing Between Check and Execution

**Time-of-check/time-of-use (TOCTOU)** arises when access is valid at check time yet revoked before execution completes.

Example: transfer approval permission is checked on submission, yet the processing job sits queued for 30 minutes while the user's approval rights are revoked.

Options to consider:

- **Re-check permissions at job execution** if policy requires access to remain valid at execution time.
- **Store an approved snapshot** if business rules treat a transaction authorization as valid independently of user session; snapshots must be protected and time-bounded.
- **Bind jobs to subject and resource scope** so workers do not execute with broad admin rights.
- **Use transactions/versioning** so target data cannot change state between check and update.
- **Define mid-flight revocation behavior:** cancel, safely roll back, block next step, or complete committed tasks per policy.

There is no universal rule that every long job must cancel immediately. What is essential is **explicitly defining and enforcing approval validity timing**, especially for irreversible actions.

### 13.3. Cached Permissions

Caching speeds up systems yet can retain stale `ALLOW` results. For sensitive data, define:

- Maximum TTL for authorization results.
- Cache invalidation triggers (Leaver, Mover, revoke, resource ownership change).
- Whether policy, group, or relationship version numbers guard against stale entries.
- Maximum allowed time from revocation request until all enforcement points reject calls.

## 14. Service Accounts and Workload Permissions Also Have Lifecycles

Humans are not the only identities with effective windows. **Service accounts**, workload identities, API keys, and secrets must tie to a **purpose and usage period**.

Examples:

| Non-Human Identity | Valid Access | Timing Condition |
| --- | --- | --- |
| Nightly backup job | Read sources, write to designated backup bucket | Credentials usable only during required window if supported. |
| Deployment pipeline | Deploy to staging | Access scoped to pipeline session or approved deployment run. |
| Migration task | Write schema during maintenance window | Temporary rights expire when migration finishes. |
| Contractor integration | Call API under service agreement | Expires with contract and revoked upon termination. |
| Privileged maintenance job | Alter production config | JIT, resource-scoped, and time-bounded. |

Useful practices:

- Prefer **short-lived, auto-issued credentials via workload identity/federation** where infrastructure supports it.
- Track owner and review dates for every service account.
- Revoke secrets/API keys when workloads retire or owners change.
- Do not share high-privilege service accounts across jobs with differing lifecycles.
- Separate **credential** expiration from **permission** validity: a non-expired secret does not mean policy should permit every resource.

For exposed tokens or secrets, waiting for scheduled expiration is insufficient. Workflows must support emergency revocation/rotation and checks on dependent services.

## 15. Time Boundaries to Test

### 15.1. Exact Expiration Boundary

Under the half-open `[from, until)` convention, requests at:

- `from - 1 ms` → **DENY**.
- `from` → **ALLOW** if all other conditions hold.
- `until - 1 ms` → **ALLOW** if all other conditions hold.
- `until` → **DENY**.

Systems must standardize time resolution; never mix date-only comparisons with UTC instants and accidentally extend access by a day.

### 15.2. Timezones and Local Schedules

For example, access "expiring end-of-day Dec 31 in Vietnam" must be accurately converted to UTC per organizational convention. Avoid storing naive `2026-12-31 23:59:59` strings without timezone metadata and letting each service guess.

In regions observing **Daylight Saving Time (DST)**, local wall-clock times can repeat or be skipped on transition days. When scheduling internationally, use proper IANA timezones, resolve to exact instants consistently, and test DST transitions.

### 15.3. Clock Skew and Downtime

Additional test cases:

1. IdP and app clocks skewed near tolerance limits.
2. Revocation event arriving late after effective cutoff.
3. Webhook delivered three times.
4. Old Mover event arriving after newer Leaver event.
5. Scheduled activation job firing after start date was postponed.
6. Target system temporarily unavailable, then recovering.
7. Pre-revocation sessions/tokens not yet expired.
8. Background job running when permission is revoked.
9. Renewal and revocation requests arriving nearly simultaneously.
10. Account rehired after full deprovisioning.

In automated tests, use a **controllable clock (injected/fake clock)** to test time boundaries deterministically without sleeping for real wall-clock time.

## 16. Measuring Timely Revocation

### 16.1. Operational Metrics

| Metric | Practical Definition | Meaning |
| --- | --- | --- |
| **Leaver effective-to-block latency** | `confirmedBlockAt - effectiveAt` per in-scope system. | Measures actual residual access window. |
| **On-time revocation rate** | Events confirmed revoked within policy SLA / total revocation events. | Evaluates timeliness capability. |
| **Expired temporary grants still active** | Entitlements with `validUntil < now` still usable. | Surfaces JIT and cleanup failures. |
| **Target deprovision confirmation rate** | Systems with verified new state / total systems to process. | Evaluates Leaver coverage. |
| **Post-revocation active sessions/tokens** | Access paths observed after termination cutoff. | Exposes logout/revocation gaps. |
| **JML event sync latency** | Gap between event time and processing/confirmation time. | Pinpoints HRIS, queue, SCIM, or app bottlenecks. |
| **Properly renewed exception rate** | Exceptions extended with fresh approval / total extended past initial end. | Prevents silent extensions. |

Calculations must specify how **negative durations** (revocation ahead of formal cutoff), **unconfirmed data**, and the gap between "API returned success" and "actual access blocked" are handled. Sensitive privileges may require stricter SLAs than standard access per internal policy.

### 16.2. Logs and Audit Evidence

A lifecycle event should store at minimum:

- Subject ID, authoritative source, event ID, event type, and source version.
- `occurredAt`, `effectiveAt`, `receivedAt`, `processedAt`, and `confirmedAt` when available.
- Before/after states, entitlement/resource scope, target system.
- Requesting actor or service, approver, reason, and related ticket.
- Per-step outcome, error codes, retry status, and post-verification.
- Correlation ID spanning HRIS, IdP, provisioning, and applications.

Never log passwords, access tokens, secret keys, or sensitive personal records. Retain and protect logs per applicable legal and audit requirements.

## 17. Anti-Patterns and Improvements

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Pre-creating accounts and enabling immediate use | Workers access data before starting. | Separate pre-provisioning from activation time. |
| Storing dates without timezones | Access expires at wrong hours, especially globally. | Standardize on instants and clear timezone rules. |
| Keeping old roles indefinitely after Mover | Privilege creep. | Recompute desired access, remove old roles, use time-bounded exceptions. |
| Auto-extending JIT on every user login | Temporary rights become permanent. | Require fresh renewal requests and approvals. |
| Treating IdP lock as full revocation | Tokens, sessions, and local accounts stay active. | Multi-channel revocation, readback from target apps. |
| Treating SCIM success as blocking all operations | Ignores existing sessions, tokens, and sync lag. | Define post-conditions and verify per application. |
| Not controlling event order | Stale events inadvertently re-enable locked accounts. | Versioning, idempotency, state checks prior to action. |
| Checking permissions only at job creation | Jobs execute after access expired. | Define re-verification policy at execution time. |
| Long ALLOW caches without invalidation | Revoked access remains accepted. | Risk-based TTLs, invalidation, freshness checks. |
| Service accounts lacking review dates | Credentials and access outlive retired workloads. | Owners, lifecycles, short-lived credentials, cleanup. |

## 18. Practical Scenarios

### Scenario A – Employee Starts Later Than Planned

HRIS initially sets start date to Dec 1, then changes it to Dec 8. A provisioning job scheduled from the old event still runs at 08:00 on Dec 1.

**Question:** What controls are missing?

**Hint:** Activation schedules must bind to authoritative state versions and re-verify `effectiveStartAt` right before enabling access. When the start date shifts, update or cancel the old schedule.

### Scenario B – Leaver Yet JWT Remains Valid

An employee leaves at 18:00. The IdP locks at 18:00:03, yet an API still accepts requests carrying an access token issued at 17:55 expiring at 18:10.

**Question:** Where is the gap, and how can the exposure window be reduced?

**Hint:** The token remains valid in signature and expiry, while identity/permission state at the API is stale. Consider shorter token lifetimes, status checks or appropriate introspection, session/token revocation, target-system blocks, and cache handling. Test actual per-application behavior.

### Scenario C – 30-Minute Privileged Access

An engineer is approved for a production admin role from 10:00 to 10:30. At 10:29 the engineer opens a shell session that stays active until 11:15. From 10:30 onward, the IAM UI shows the role as expired.

**Question:** Has the right-time goal been met?

**Hint:** Cannot conclude yet. Verify effective privileges inside the shell session, actions taken after 10:30, how PAM/the OS handles active sessions/credentials, and enforcement evidence at expiration.

### Scenario D – Out-of-Order Events

`TERMINATED(version=51)` was processed, then the queue redelivers `MOVED(version=50)` carrying status `ACTIVE`.

**Question:** How do we prevent re-opening access?

**Hint:** Check source version per subject, ignore or log stale events, and prevent old scheduled jobs from restoring state. Rehires require their own valid event and approval flow.

### Scenario E – Background Job After Revocation

A user requests a report export at 14:00 while holding valid access. The job runs at 14:25; export rights were revoked at 14:10.

**Question:** Should it deny or execute?

**Hint:** Depends on business policy: if access must remain valid at execution time, the job must re-check and deny; if the business treats an approved task as an independent authorization, capture a bounded, time-limited, scoped snapshot with evidence. Never run jobs under broad admin privileges.

## 19. Practical Design Checklist

Before deploying a time-bounded access flow, the design team should confirm:

- [ ] **Authoritative data sources** and effective timestamps for Joiner/Mover/Leaver are clearly known.
- [ ] Account creation time is separated from access activation time.
- [ ] Time rules exist for entitlements, roles, resources, and sessions, including temporary/JIT grants.
- [ ] `validFrom` and `validUntil` have explicit timezones and consistent boundary semantics.
- [ ] Mechanisms handle late, duplicate, out-of-order events, and stale scheduled jobs.
- [ ] Non-IdP access paths are cataloged: local sessions, PATs, keys, SSH, VPN, share links.
- [ ] Post-verification of target application state runs after every critical revocation.
- [ ] Behavior is defined when access changes mid-execution for APIs/jobs.
- [ ] Revocation SLAs, incident alerts, and accountable owners exist.
- [ ] Sufficient timestamps and evidence are stored to measure **actual revocation latency**.

## 20. Key Takeaways

"**Right time**" is the temporal validity of **identity, work relationship, access rights, resources, and active sessions**. Across the JML lifecycle, Joiner must not activate too early, Mover must not retain old permissions too long, and Leaver must revoke at the effective cutoff with confirmation evidence from target systems.

IdP and SSO manage identities and sessions, SCIM syncs accounts, RBAC/ABAC define access rules, JIT constrains privileges, and auditing measures latency and residual access. A sound design must answer: **When does access take effect, when does it expire, who decides, which system enforces it, and at what exact time did we verify it can no longer be used?**
