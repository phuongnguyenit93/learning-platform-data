# Defining Lifecycle Events in IAM Program Design

In **Identity and Access Management (IAM)**, an employee being hired, transferring departments, or leaving does not automatically update permissions across every system. The IAM program needs to know **what happened, which source confirmed it, when the change takes effect, and what actions must be executed**. That information is represented by a *lifecycle event* — an identity lifecycle event.

For example, HRIS records on 01/06 that an employee will join the company on 15/06. If the IAM system treats record creation time as the start date, accounts and permissions could be activated too early. Conversely, if HRIS confirms an immediate employee termination while the provisioner syncs only via an overnight batch job, access could linger for hours.

This lesson belongs to the **IAM Program Design** chapter in module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`. Its focus is defining the events driving the **Joiner–Mover–Leaver (JML)** model, connecting identity sources with IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and actual permission revocation workflows.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **business events**, **identity states**, **orchestration commands**, and **execution results**.
2. Design a lifecycle event catalog for employees, contractors, partners, service accounts, and workloads.
3. Define event contracts with source keys, IDs, versions, occurrence/effective timestamps, and audit trails.
4. Handle duplicate, late, out-of-order, future-scheduled, or cancelled/superseded events.
5. Map JML events to grant/modify/revoke actions with target-system confirmation.
6. Measure latency, failure rates, and residual access remaining after lifecycle events.

## 2. What Is a Lifecycle Event?

A **lifecycle event** is a structured notification that an event meaningful to an identity's lifecycle or its relationship with the organization **has occurred or has been confirmed to take effect**. Events are typically emitted by an authoritative system, such as HRIS for employees, a contract management system for contractors, or a service catalog for workloads.

Examples:

- `EMPLOYMENT_START_SCHEDULED`: employment relationship is confirmed, with a future start date.
- `EMPLOYMENT_STARTED`: employment relationship officially takes effect.
- `ORGANIZATIONAL_ASSIGNMENT_CHANGED`: department, function, manager, or work unit has changed.
- `EMPLOYMENT_TERMINATED`: employment relationship ends at a specific effective time.
- `CONTRACT_END_CHANGED`: a contractor's contract end date is adjusted.
- `SECURITY_HOLD_PLACED`: an access restriction is placed on the identity by an authorized security process.
- `WORKLOAD_RETIRED`: a workload or service has reached the end of its operational lifecycle.

**An event is not synonymous with a command.** "The contractor's contract has ended" is a business fact; "disable the SaaS account" is a command IAM issues based on facts and policy. "SaaS confirmed the account is disabled" is an execution result. Separating these three steps shows precisely whether a process is complete or where it is stuck.

| Concept | Question Answered | Example |
|---|---|---|
| **Business event** | What happened or was confirmed? | HRIS emits a contract-termination event. |
| **Identity lifecycle state** | What state is the relationship/identity currently in? | `ACTIVE`, `SUSPENDED`, `TERMINATED`. |
| **Lifecycle policy decision** | What must IAM do per rules? | Revoke roles and block sign-in when Leaver takes effect. |
| **Provisioning command** | What action request is sent to the target? | `DisableAccount` or `RemoveEntitlement`. |
| **Execution result** | How far did the target system execute it? | `CONFIRMED`, `FAILED`, or `PENDING`. |
| **Reconciliation finding** | Does actual state match desired state? | Account is still active even though Leaver is effective. |

A program may use attribute-change events or full snapshots of source records. Whichever implementation is chosen, it must explain the **business meaning** of the change and verify current state to avoid deciding based on a notification lacking context.

## 3. Building a Lifecycle Event Catalog by Identity Group

A good catalog does not start from IdP API names or SCIM operations. It starts from **events that change eligibility, job scope, or access rights**.

### 3.1. Employees

| Business Event | Common Authoritative Source | Meaning | IAM Response |
|---|---|---|---|
| `EMPLOYMENT_START_SCHEDULED` | HRIS | Hiring decision and start date exist. | Create internal profile; prepare accounts per policy without enabling access by default. |
| `EMPLOYMENT_STARTED` | HRIS | Relationship effective time has arrived. | Check eligibility; grant baseline and approved roles. |
| `ORGANIZATIONAL_ASSIGNMENT_CHANGED` | HRIS | Department, manager, title, or location changed. | Recalculate RBAC/ABAC; revoke old permissions, evaluate granting new ones. |
| `EMPLOYMENT_SUSPENDED` | HRIS or authorized process | Relationship temporarily suspended per policy. | Determine access restrictions, duration, and recovery path. |
| `EMPLOYMENT_TERMINATION_SCHEDULED` | HRIS | Relationship planned to end at a future time. | Schedule revocation; verify effective milestone and approved exceptions. |
| `EMPLOYMENT_TERMINATED` | HRIS | Relationship termination takes effect. | Block access, remove entitlements, disable accounts, and reconcile. |
| `EMPLOYMENT_REINSTATED` | HRIS | Relationship restored or rehire decided. | Re-verify identity, policies, and approvals; do not auto-restore all old permissions. |

Event names here are a **suggested standardized catalog**, not mandatory names every HRIS must emit. A source system may only send `employeeStatusChanged` or snapshots; the IAM ingestion layer must map them accurately to internal semantics.

**Do not infer from every HR change that permissions must change.** For instance, updating a contact phone number may only update profile info, whereas changing departments may change all entitlements. The event contract must list **which fields affect access policies**.

### 3.2. Contractors and Partners

| Event | Common Source | Design Notes |
|---|---|---|
| `CONTRACT_APPROVED` | VMS / contract system | An approved contract does not mean the access start date has arrived. |
| `CONTRACT_STARTED` | VMS | Activate exact approved scope and timeframe. |
| `CONTRACT_SCOPE_CHANGED` | VMS / contract owner | Recalculate permissions by project, sponsoring unit, or service scope. |
| `CONTRACT_END_CHANGED` | VMS | Cancel/reschedule revocation if end date changes; must be versioned. |
| `CONTRACT_EXPIRED` or `CONTRACT_TERMINATED` | VMS | Revoke per effective milestone; early termination requires priority handling. |
| `SPONSOR_CHANGED` | Sponsor management system | Review approval owner; do not auto-extend the contract. |
| `PARTNER_RELATIONSHIP_ENDED` | Partner registry | Terminate permissions of accounts/groups belonging to the partner relationship within defined scope. |

Contract end dates should follow an agreed business definition. For example, defining `endAt` as the **first instant when access is no longer valid** avoids ambiguity over "still allowed through the end of 30/09 or not." If the source provides date-only values without time, explicitly define timezone, cutoff hour, and conversion rules.

### 3.3. Service Accounts and Workload Identities

Non-human identities have a lifecycle separate from an engineer's hire or termination dates:

| Event | Source | Expected Impact |
|---|---|---|
| `SERVICE_REGISTERED` | Service catalog | Record service ID, owner, environment, and purpose. |
| `WORKLOAD_DEPLOYED` | Deployment / cloud orchestration | Issue workload identity and minimal permissions for verified workload. |
| `SERVICE_OWNER_CHANGED` | Service catalog | Review permissions, approval workflows, and credential accountability. |
| `WORKLOAD_SCOPE_CHANGED` | Deployment / infrastructure catalog | Recalculate permissions per new environment, resources, and tasks. |
| `CREDENTIAL_COMPROMISED` | Security system | Quarantine/revoke affected credentials per emergency procedure. |
| `WORKLOAD_RETIRED` | Deployment / service catalog | Revoke roles, tokens/credentials, and accounts no longer needed. |

When an employee owning a service account leaves, the Leaver event may trigger **ownership transfer and credential evaluation**, but is not sufficient to conclude the workload has also ended. Only the workload's authoritative source governs the service lifecycle.

### 3.4. Security and Access Review Events

Some IAM-relevant events do not come directly from HR workflows:

- `SECURITY_HOLD_PLACED` and `SECURITY_HOLD_RELEASED`: place/lift access restrictions under security authority.
- `ACCESS_REVIEW_REVOKE_APPROVED`: owner concludes an entitlement is no longer needed; IAM issues revocation commands.
- `PRIVILEGED_GRANT_EXPIRED`: special privilege reaches expiration and must be revoked.
- `ACCOUNT_COMPROMISE_DETECTED`: incident signal driving response actions.

These events **must not automatically overwrite** HR status. For example, HRIS still reporting `ACTIVE` does not clear `securityHold=true`; each data type has its own source and owner.

## 4. Defining Event Boundaries and Exact Semantics

A clear event must describe **a confirmed fact**. Four questions must be agreed upon with the source owner:

1. **When did the event happen?** Data entry date, approval date, and business effective date may differ.
2. **What fact does the event represent?** Record created, decision approved, or relationship started?
3. **What can change afterward?** Scheduled start/termination dates may be postponed, cancelled, or edited; events need replacement and linking mechanisms.
4. **Whom does the event apply to?** One human can simultaneously hold employee and contractor relationships, or multiple independent contracts.

For example, `EMPLOYMENT_TERMINATION_SCHEDULED` differs from `EMPLOYMENT_TERMINATED`. The first can trigger preparing the account list, building a revocation plan, and scheduling; the second confirms termination at the effective milestone. If HRIS does not emit the second type, IAM needs a **state-transition contract based on authoritative milestones** and a re-verification mechanism before execution.

### Business Events or Attribute-Change Events?

Two common patterns:

**Business event:**

~~~json
{
  "type": "ORGANIZATIONAL_ASSIGNMENT_CHANGED",
  "identitySourceId": "EMP-1042",
  "newDepartmentId": "ENG",
  "effectiveAt": "2026-06-15T00:00:00+07:00"
}
~~~

**Attribute change notification:**

~~~json
{
  "type": "EMPLOYEE_RECORD_UPDATED",
  "identitySourceId": "EMP-1042",
  "changedFields": ["departmentId", "managerId"],
  "sourceVersion": 18
}
~~~

Business events express semantics more clearly; attribute events are often simpler for producers yet require IAM to read back source state, evaluate diffs, and determine JML meaning. Do not reject a model solely over event naming differences, as long as **data contracts and decision rules are tested**.

## 5. Lifecycle Event Data Contract

Each event should have a common **envelope** plus a type-specific payload. A minimal contract includes:

| Field | Purpose | Notes |
|---|---|---|
| `eventId` | Unique identifier for this event emission. | Used to detect duplicates within source scope. |
| `eventType` | Stable business event name. | Backed by a catalog and schema versions. |
| `schemaVersion` | Format version. | Breaking changes require an upgrade procedure. |
| `source.system` | Authenticated issuing system. | Do not blindly trust source names inside payloads. |
| `source.recordId` | Object key at the source. | Combined with source system to correlate identity. |
| `source.version` / `sequence` | Order of changes for the same object. | Prevents stale updates from overwriting newer state. |
| `subjectType` | Employee, contractor, partner, service, workload, etc. | Routes to the right policy set. |
| `occurredAt` | When the event/incident was recorded. | Distinguished from effective time. |
| `effectiveAt` | When the business condition takes effect. | Used for scheduling and revocation timing. |
| `publishedAt` | When the source system emitted the event to the stream. | Helps measure transport latency. |
| `correlationId` | Links processing chain across systems. | Connects event → command → confirmation. |
| `causationId` / `supersedesEventId` | Which event caused or was replaced by this one. | Useful for rescheduling and replay. |
| `payload` | Necessary business attributes. | Minimize PII; document schema and required fields. |

The three timestamps **`occurredAt`, `effectiveAt`, and `publishedAt`** must not be used interchangeably. In addition, IAM can record `receivedAt` on receipt, `processedAt` when decision completes, and `verifiedAt` when target confirms to measure each stage's latency accurately.

### Example Contract for a Mover Event

~~~json
{
  "eventId": "evt-f79a",
  "eventType": "ORGANIZATIONAL_ASSIGNMENT_CHANGED",
  "schemaVersion": 1,
  "subjectType": "EMPLOYEE",
  "source": {
    "system": "HRIS",
    "recordId": "EMP-1042",
    "version": 18
  },
  "occurredAt": "2026-06-01T08:30:00+07:00",
  "effectiveAt": "2026-06-15T00:00:00+07:00",
  "publishedAt": "2026-06-01T08:30:05+07:00",
  "correlationId": "corr-d2b4",
  "payload": {
    "previousDepartmentId": "FIN",
    "newDepartmentId": "ENG",
    "newManagerSourceId": "EMP-1020"
  }
}
~~~

This example describes a department transfer recorded on 01/06 but effective on 15/06. IAM may plan ahead early, yet **must not apply the new role immediately** merely because the event arrived. When due, verify that the scheduled change is still valid, then apply the permission diff and reconcile.

### How to Govern Contracts with Source Systems

Before integrating, IAM and source owners must agree on:

- Valid `eventType` values and required fields; clear event-emission triggers.
- Producer authentication and authorization mechanisms; transport protection and anti-spoofing.
- Stability of source record IDs and non-reuse rules.
- How the source provides versions/sequences and emits corrections or schedule cancellations.
- Time notation (ISO 8601 with offset or UTC), timezone rules, and timestamp accuracy.
- Latency tolerances, priority for emergency events, SLAs, retries, replays, and reconciliation schedules.
- Personal data minimization, retention limits, and log access controls.

**Do not include full HR records in every event unnecessarily.** IAM needs only the minimal data required to identify the subject, impact, and policies, or a reference to an authenticated source record.

## 6. Identity State Model and State Transitions

An event is not the state itself; it can **trigger a state transition** after checking conditions.

Simplified example for an **employment relationship**:

~~~mermaid
stateDiagram-v2
    [*] --> Pending: EmploymentStartScheduled
    Pending --> Active: EmploymentStarted / effectiveAt reached
    Pending --> Cancelled: PlannedStartCancelled
    Active --> OnHold: EmploymentSuspended
    OnHold --> Active: EmploymentResumed
    Active --> Ended: EmploymentTerminated
    OnHold --> Ended: EmploymentTerminated
    Ended --> [*]
    Cancelled --> [*]
~~~

This diagram does not fit every organization verbatim. Specifically:

- One person can hold **multiple relationships** (employee, contractor, partner) across different periods. Each relationship's state must be tracked independently.
- A rehire may be a **new relationship** with a new source ID or contract. Do not automatically restore all entitlements from previous employment.
- `securityHold` can be an **access restriction state independent** of employment status, preventing loss of meaning when HRIS updates.
- `OnHold` can have many causes. Policies for leave of absence, suspension, or temporary access pause vary by organization.

### Business State vs. Execution State

After a Leaver event, the relationship may be `ENDED`, while permission revocation in a SaaS system is still `PENDING` due to an API error. Those are two coexisting truths:

~~~text
Relationship state  = ENDED
Desired access      = DISABLED
Provisioning status = RETRYING
Target account      = ACTIVE   <- drift requiring remediation
~~~

Do not wait for the API to finish before updating the business relationship state. Likewise, do not mark the revocation request complete while permissions still exist at the target.

## 7. Translating Lifecycle Events into JML Actions

### 7.1. Joiner — Preparing and Activating on Time

A relationship-start event may pass through these steps:

1. Verify source and identifier key; check that the record is not already processed/duplicated.
2. Determine the start time and mandatory prerequisites (identity verification, approvals, security checks).
3. Create internal identity and plan accounts in scope.
4. Calculate baseline entitlements from RBAC/ABAC and generate approval requests for sensitive roles.
5. Create or prepare accounts per policy; activate access only when eligible.
6. Read back account status, roles, and login sessions at targets; record audit.

An offer letter or an early HRIS record **does not automatically grant access**. Accounts may be pre-staged, but policy must distinguish `PREPARED` from `ACTIVE`.

### 7.2. Mover — Re-evaluating Permissions, Not Just Adding Groups

When an event changing department, project, manager, job role, or tenant takes effect, IAM must recalculate **desired permission state** per approved policies:

~~~text
desired = evaluateCurrentPolicies(identity, newAuthoritativeFacts)
actual  = observeAccountsAndEntitlements(identity)

toGrant  = desired - actual
toRevoke = actual - desired

validateApprovalsAndSeparationOfDuties()
executeRiskAwareChangePlan(toRevoke, toGrant)
readBackTargetStatesAndRecordEvidence()
~~~

This is directional pseudocode. In practice, retain the **provenance of each entitlement**: if a permission is granted simultaneously by two valid roles, do not remove it just because one role ends. Direct permissions outside the role catalog must be detected and reviewed separately.

For example, moving from expense approver to payment executor: if **Separation of Duties (SoD)** forbids holding both permissions, the conflict must be blocked during transition. Revoking and verifying removal of the old approval right may be required before activating the new payment right.

### 7.3. Leaver — Verified Revocation

An authoritative Leaver event must produce a revocation plan across **every account in scope**:

- Block sign-in at the IdP and terminate sessions/tokens where supported by platforms.
- Revoke assignments, groups, and entitlements via SCIM/API, PAM, or evidenced workflows.
- Inspect local accounts, directly granted permissions, and personally bound credentials.
- Reconcile using readback data from each target system.
- Record and escalate errors or items that cannot yet be revoked.

**SSO** controls federated login paths, **SCIM** assists with account operations, and **RBAC/ABAC** defines expected permissions; no single mechanism alone proves all permissions are revoked. A disabled SaaS account with an unexpired personal token or API key can still remain an exposure to resolve.

### 7.4. Emergency Security Restrictions

`SECURITY_HOLD_PLACED` may require blocking access **immediately upon confirmation** and taking precedence over standard department-change events. Only an authorized security source may emit `SECURITY_HOLD_RELEASED`. A subsequent HRIS `ACTIVE` event must not automatically lift the lock.

At the same time, avoid treating a security hold as termination: HR relationships and accounts may need to be preserved for investigation/recovery, merely restricting access until authorized.

## 8. Event-Driven Architecture and Reconciliation Path

~~~mermaid
flowchart TD
    SRC["HRIS / VMS / Service Catalog / Security"] --> VAL["Event ingestion<br/>auth + schema + version"]
    VAL --> LOG["Inbox / event ledger<br/>dedupe + provenance"]
    LOG --> STATE["Check current state<br/>and effective time"]
    STATE --> POLICY["JML policy<br/>RBAC / ABAC / SoD"]
    POLICY --> PLAN["Action plan + transactional outbox"]
    PLAN --> IDP["IdP / SSO<br/>account, session"]
    PLAN --> APP["SCIM / API / PAM / ticket<br/>entitlement, credential"]
    IDP --> VERIFY["Read back state at targets"]
    APP --> VERIFY
    VERIFY --> AUDIT["Audit / evidence / alert"]
    VERIFY --> RECON{"Drift still exists?"}
    RECON -- "Yes" --> PLAN
    RECON -- "No" --> DONE["Mark action confirmed"]
    LOG --> RECON
~~~

The illustrative flow separates:

1. **Input event:** business facts from authoritative sources.
2. **Decision:** re-evaluate identity state and policies.
3. **Command:** emit account/permission change requests.
4. **Confirmation:** check target systems and complete or flag errors.
5. **Reconciliation:** re-check periodically in case events or responses were lost.

Event-driven processing reduces JML latency; **periodic full reconciliation** remains necessary to detect missed events, out-of-band accounts, or entitlement drift. Never assume messaging infrastructure guarantees **exactly-once** end-to-end processing when multiple target systems and APIs are involved.

## 9. Handling Duplicate, Lost, Late, or Out-of-Order Events

A sound lifecycle event design treats these cases as normal in distributed systems.

| Incident | Risk | Mitigation |
|---|---|---|
| **Duplicate event** | Duplicate accounts created, multiple requests sent, or corrupted logs. | Dedupe by `(sourceSystem, eventId)`; idempotent commands by action ID. |
| **Older event arrives after newer event** | Restores old department or old status. | Compare version/sequence per source record; reject stale updates. |
| **Lost event** | IAM retains access even though HRIS/VMS terminated the relationship. | Periodic snapshots/reconciliation, version-gap detection, replay mechanisms. |
| **Event from invalid source** | Spoofed data or wrongful permission grants/revocations. | Source authentication, event-type authorization, and schema validation. |
| **Event missing required fields** | Cannot correlate identity or makes wrong decisions. | Route to error queue with alerts and owners; never silently accept. |
| **Source lacks versioning** | Cannot accurately determine update ordering. | Agree on alternatives such as snapshot sequences or verified live state lookups. |
| **Target API succeeds but response lost** | Retries cause unintended repeated operations. | Idempotency keys; inspect target state before/after retries. |
| **Future-effective event modified** | Executes an outdated plan on the wrong date. | Versioned schedules; cancel/replace plans and re-verify when due. |
| **Two sources send conflicting values** | Secondary source overwrites authoritative data. | Attribute-level authority matrix, alerts, and reconciliation; no arbitrary "last write wins." |

### Processing Pattern with Inbox and Outbox

~~~text
onEvent(event):
    verifyProducerSignatureOrAuthenticatedChannel(event)
    validateSchemaAndAuthority(event)

    beginTransaction()
        if inbox.contains(event.sourceSystem, event.eventId):
            commit()
            return ACK_DUPLICATE

        record = findSourceRecord(event.sourceSystem, event.sourceRecordId)
        if event.version < record.acceptedVersion:
            inbox.markStale(event)
            commit()
            return ACK_STALE

        if event.version == record.acceptedVersion:
            resolveReplayOrVersionConflict(event, record)
            # Do not overwrite blindly if same version has different payload

        proposed = validateLifecycleTransition(record, event)
        saveEventAndUpdateDesiredState(proposed)
        outbox.append(buildIdempotentActions(proposed))
        inbox.markAccepted(event)
    commit()

    # Worker outside transaction dispatches actions, retries, and reads back separately.
    dispatchOutboxAndReconcile()
~~~

This snippet is **pseudocode illustrating responsibilities**, not a runnable library. For future-effective events, `saveEventAndUpdateDesiredState` must store the schedule along with its version rather than activating access immediately. Outbox commands should carry stable action IDs so retries do not cause unintended side effects.

**Transactional outbox** avoids recording new state in the database while losing connector commands. Conversely, if a command succeeds and the worker crashes, there must be a way to read back state and avoid repeatedly applying destructive operations.

### Dedupe and Ordering Not Based Solely on Event Timestamps

Timestamps can suffer clock skew or delayed arrivals. If a source provides a monotonically increasing version per record, version is generally preferable to receipt time for determining change order. Do not assume HRIS and VMS versions are directly comparable; they belong to separate namespaces. When two sources co-manage different attributes, an authority matrix is required instead of comparing a single global version number.

## 10. Scheduling and Modifying Future-Effective Events

JML events are especially prone to bugs because they can be **published early while taking effect later**.

Suppose:

| Timestamp | Notification | What IAM Should Do |
|---|---|---|
| 01/06 09:00 | Receives schedule for employee moving Finance → Engineering on 15/06 | Save plan, check SoD and required approvals. |
| 10/06 16:00 | HRIS postpones transfer to 01/07 with new version | Cancel/replace old schedule; keep current permissions per policy. |
| 15/06 00:00 | Old scheduler triggers by mistake | Must be blocked because the plan was superseded. |
| 01/07 00:00 | New effective time arrives | Verify version and latest status, then apply permission diff. |

To execute safely:

1. Store **source record + version + effectiveAt + schedule status**.
2. Date-revision events must provide a mechanism to identify superseded plans.
3. Before running a scheduled job, query current state/version or sufficiently fresh source evidence.
4. Revocation/grant actions must follow an order safe for risk and SoD.
5. Every result must be logged in audit alongside the event version that triggered the action.

### Timezones and Time Boundaries

If HRIS provides only a date `2026-09-30`, the system must know whether that date means **access permitted until the end of 30/09** or **no access starting at the beginning of 30/09**. Convert dates into an unambiguous instant (including the relationship/workplace timezone and DST rules where applicable) before scheduling.

A strong contract pattern for expirations is an `endExclusiveAt` field: when `now >= endExclusiveAt`, the relationship is no longer valid. Explicit UTC-offset values prevent misfires when systems span multiple timezones.

## 11. JML Events and IdP, SSO, SCIM, RBAC/ABAC

Lifecycle events are **decision triggers**, not the access mechanism itself:

| Component | How It Receives Information from Events | Required Controls |
|---|---|---|
| **Identity registry / IGA** | Normalizes source keys, stores state, evaluates policies and desired access. | Correlation, ownership, lifecycle state, audit. |
| **IdP** | Receives commands to create/lock accounts, update groups, terminate sessions, or require MFA. | Do not treat HRIS `ACTIVE` events as grounds to auto-clear security holds. |
| **SSO** | Changed accounts and claims affect sessions/federated sign-ins. | Old tokens or local logins may persist; session lifecycles must be checked. |
| **SCIM / provisioning API** | Receives commands to create/modify/disable users or groups in SaaS. | Retries, readback, actual state, idempotency. |
| **RBAC** | Recalculates roles by duty group and confirmed attributes. | Role assignment rules, approvals, revoking old roles, and SoD. |
| **ABAC** | Attribute changes can immediately alter access decisions at APIs. | Source freshness, caches/claims; PEP must enforce resource limits. |
| **PAM / cloud IAM** | Revokes or adjusts expiration of special elevations when events take effect. | Check direct permissions, sessions, JIT, and audit. |
| **Audit / SIEM** | Receives events, commands, outcomes, and drift. | Correlation IDs, evidence, and sensitive-data protection. |

For example, an `ORGANIZATIONAL_ASSIGNMENT_CHANGED` event switches `departmentId` from Finance to Engineering. RBAC may remove `FINANCE_ANALYST`, ABAC may block financial data reads per new attributes, the IdP updates claims/groups, and SaaS apps receive SCIM commands. If an API still retains the old role due to an error, **runtime ABAC and the reconciliation layer** help mitigate residual access risk.

## 12. Sensitive Events, Emergency Revocations, and Conflict Scenarios

### Scenario A — HR Source Is Still ACTIVE, SOC Locked Access

SOC emits `SECURITY_HOLD_PLACED` due to suspected account compromise. Later, HRIS sends a department update event with employee status `ACTIVE`.

**Handling:** IAM accepts the department change under HRIS authority while preserving the access lock under security authority. Only a valid `SECURITY_HOLD_RELEASED` from the SOC workflow may lift the lock. HR update events do not independently determine that the device/account is safe.

### Scenario B — Contractor Extended After Expiration Schedule Was Created

VMS emits `CONTRACT_END_CHANGED` with `endExclusiveAt` on 01/10. Later, the contract is extended to 01/11, but the new event arrives at IAM late.

**Handling:** scheduled revocation commands must record the contract version. When due, IAM checks current version/state and decides based on the authoritative source. If the change remains unverified, do not auto-extend by default; a risk-based uncertainty policy with alerts and approved emergency paths is needed.

### Scenario C — Departing Employee Who Owns a Service Account

HRIS emits `EMPLOYMENT_TERMINATED`. The user's personal account and rights must be revoked; the service catalog still shows the data-sync robot in use.

**Handling:** create an **owner transfer / credential review** action for the service and handle employee-bound credentials per policy. Do not infer `WORKLOAD_RETIRED` from an individual's Leaver event. Deleting the robot depends on the service lifecycle source and operational assessment.

### Scenario D — Leaver Event Recorded, SaaS Connector Fails

IAM blocks login at the IdP, but SaaS fails to return disable confirmation while the local user still shows `ACTIVE`.

**Handling:** the business state has ended; the SaaS revocation command must stay in `FAILED` or `RETRYING`, undergo controlled retries, and enter risk remediation. Do not report Leaver complete merely because the queue dispatched the command. Target readback evidence or an approved compensating isolation measure is required.

## 13. Execution Results: Action Tracking and Reconciliation Model

One lifecycle event can spawn many parallel or sequential actions. Each **action needs its own ID** and verification state:

~~~text
Lifecycle event:
  evt-terminate-1042

Action plan:
  act-001 -> Disable IdP account             CONFIRMED
  act-002 -> Revoke SaaS A group membership  CONFIRMED
  act-003 -> Disable legacy local user       RETRYING
  act-004 -> Revoke cloud admin role         CONFIRMED
  act-005 -> Rotate personally owned API key PENDING

Overall:
  BUSINESS_STATE = TERMINATED
  ACCESS_REVOCATION = INCOMPLETE
~~~

Actions can follow a lifecycle: `PLANNED` → `DISPATCHED` → `IN_PROGRESS` → `CONFIRMED`, or route through `FAILED` / `RETRYING` / `EXCEPTION`. The `CONFIRMED` state should carry **target evidence**: native account ID, readback permission status, timestamp, confirmation source, or accountable manual action proof.

### Recording Desired State vs. Actual State

| Aspect | Example After Leaver |
|---|---|
| **Business source** | HRIS confirms relationship end at 18:00 on 30/09. |
| **Desired state** | IdP and SaaS accounts hold no access; cloud roles revoked. |
| **Observed state** | IdP disabled; SaaS B still active; cloud roles removed. |
| **Drift** | SaaS B active contradicts desired state. |
| **Remediation** | Retry, ticket with owner/SLA, block auxiliary channels if available, track until confirmed. |

**Command dispatch completion** and **target action completion** are two distinct milestones. Recording both allows accurate reporting of residual access duration.

## 14. Testing Event Contracts and Flows

Every event type must be tested for both **business semantics** and **technical handling**:

| Test Case | Facts | Expected Outcome |
|---|---|---|
| Future-effective Joiner | HRIS reports start on 15/06; today is 01/06 | Scheduled accurately; access not enabled early outside policy. |
| Standard Mover | Department Finance → Engineering | Old roles removed, new roles granted with approval and reconciled. |
| Mover with SoD | New payment right conflicts with old approval right | No overlap window holding both conflicting rights contrary to policy. |
| Duplicate event | Two copies with same `eventId` | Only one takes effect; no duplicate account created. |
| Out-of-order event | Version 18 arrives before version 17 | Older version does not overwrite newer state. |
| Same version, different payload | Two inconsistent source events | Log error and escalate to owner; never pick randomly. |
| Future schedule cancelled | Scheduled Joiner/Mover/Leaver is superseded | Old scheduled task invalidated; new plan recorded. |
| Missing source key | Event lacks `source.recordId` | Reject or route to error queue; never guess identity. |
| Contractor expired | `now >= endExclusiveAt` | Account and permissions revoked on time. |
| Security hold | SOC locks while HRIS remains ACTIVE | Access remains blocked until SOC validly lifts lock. |
| Workload owner leaves | HRIS emits Leaver | Review/transfer service owner; do not auto-delete active workload. |
| Connector error | SCIM disable fails | Action unconfirmed; alert, retry, and reconcile. |
| Command succeeded, response lost | API mutated but worker crashed | Safe retry and target readback; no infinite destructive loops. |
| Unexpired token | Role revoked, yet old token still has claims | Sensitive systems do not permit based on expired authority. |
| Source disconnected | HRIS feed missing | Freshness alert; do not treat feed loss as everyone terminating. |

**Do not test only the event-receiving handler.** End-to-end tests must prove the application account changed, APIs reject invalidated rights, and revocation commands have confirmation evidence. For unautomated cases, also test SLAs, owners, and completeness of manual evidence.

## 15. Operating, Measuring, and Auditing Lifecycle Events

Metrics should separate **event pipeline health** from **access outcomes**:

| Metric | Interpretation |
|---|---|
| **Event delivery latency** | Interval from `publishedAt` to `receivedAt`. |
| **Event processing latency** | Interval from event receipt to decision and saving action plan. |
| **Event backlog / dead-letter rate** | Events waiting, invalid, or unprocessable. |
| **Duplicate/stale event rate** | Ratio of duplicates or stale versions, indicating source/stream quality. |
| **Scheduled event accuracy** | Percentage of actions executing at the approved effective time. |
| **Joiner provisioning completion** | Required accounts and roles verified, not merely dispatched. |
| **Mover entitlement drift** | Old permissions remaining or wrong new permissions granted after role change. |
| **Leaver deprovision latency** | Time from effective Leaver timestamp until required target permissions are verified revoked; track SLA breaches too. |
| **Orphan account count** | Accounts uncorrelatable to a valid identity/service owner. |
| **Action confirmation rate** | Percentage of provisioning/revocation actions with target evidence and zero drift. |

For example, a Leaver has `effectiveAt=18:00`, IAM receives at `18:01`, sends command at `18:02`, but SaaS confirms revocation only at `18:20`. **Event receipt lag** is 1 minute, whereas **actual revocation lag** is 20 minutes. When assessing security posture, never substitute command-dispatch lag for how long actual permissions persisted.

### Required Evidence to Retain

To audit a lifecycle event, it must be possible to trace:

1. Source issuer, identifier key, event ID, type, version, and associated timestamps.
2. Which JML/role/policy rules were applied and their versions.
3. Which accounts, target systems, and entitlements were in impact scope.
4. Which commands were sent, whether retries/exceptions occurred, and who approved exceptions.
5. State read back from targets, confirmation time, and reconciliation outcomes.
6. Which person or team owns any tickets, alerts, or incomplete revocations.

Logs must minimize PII and avoid containing passwords, session tokens, or secrets. When transmitting or storing events, use source authentication/authorization, access controls, integrity protection, and appropriate retention policies.

## 16. Process for Defining Lifecycle Events in an IAM Program

An implementation team can apply the following steps:

1. **List identities and account scope.** Document employees, contractors, partners, privileged accounts, service accounts, workloads, and related systems/tenants.
2. **Determine authoritative sources.** For each relationship type, agree on the system and owner authorized to emit start, change, termination, and lock/restore states.
3. **Build the event catalog.** Define event names, meanings, emission conditions, payloads, versions, effective timestamps, and cancellation/correction cases.
4. **Draw state transitions.** Specify valid states, transitions, invalid cases, duplicate events, rehires, and overlapping relationships.
5. **Map policies and action plans.** For each event, specify RBAC/ABAC, permissions to grant/revoke, approvals/SoD, and reconciliation requirements.
6. **Design integration contracts.** Source authentication, schemas, ordering, idempotency, retries, outbox/inbox, scheduler, and reconciliation.
7. **Rehearse realistic scenarios.** Future Joiner, conflicting Mover, emergency Leaver, extended contractor, departing service owner, connector failure.
8. **Operate and improve.** Monitor SLAs, backlogs, version errors, drift, residual access, owner reviews, and periodic audits.

### Sample Event Catalog Specification Table

| Attribute | Example for `CONTRACT_TERMINATED` |
|---|---|
| **Business meaning** | Contractor contract ends and contract-based access is no longer valid. |
| **Authorized source** | VMS, under contract management owner. |
| **Identity key** | `(VMS, contractId)` linked to internal identity. |
| **Required payload** | `contractId`, `effectiveAt`, `sourceVersion`, `eventId`, `sponsorId`. |
| **State transition** | `ACTIVE → TERMINATED` for the contract relationship. |
| **Policy impact** | Stop contract-based permissions; keep other access only if a valid independent relationship exists. |
| **Target scope** | Accounts, roles, sessions, and credentials linked to the contract. |
| **Completion proof** | Permissions across all targets requiring revocation are verified; failures are tracked. |
| **Exception handling** | Retries, alerts, tickets, and additional compensating controls per risk level. |

## 17. Common Pitfalls

- **Treating record creation time as effective time:** activating accounts before start date or revoking on the wrong termination date.
- **Failing to distinguish events from commands:** treating sending `DisableAccount` as proof that HRIS ended the relationship or target rights are disabled.
- **Lacking IDs and versions:** duplicate/out-of-order events create duplicate accounts or restore old permissions.
- **Using "last write wins" across multiple sources:** secondary states overwrite data from authoritative sources.
- **Not supporting future schedule edits:** old Leaver or Mover jobs still run even though effective dates changed.
- **Defining every HRIS change as a Mover:** triggers unnecessary permission re-provisioning/revocation and complicates audits.
- **Updating only the IdP:** skips local accounts, direct cloud permissions, tokens, and non-SCIM apps.
- **Skipping SoD checks during Mover:** creates windows holding conflicting old and new permissions simultaneously.
- **Deleting service accounts because the HR owner left:** can halt valid workloads without properly resolving ownership transfer.
- **Marking Leaver complete when actions are sent:** fails to verify target rights and cannot measure residual access.
- **Lacking reconciliation:** missed events or out-of-band grants go undetected.
- **Neglecting schema/version and PII governance:** source changes break handlers or logs expose sensitive data.

## 18. Practical Exercise: Designing an Event Catalog for IAM

An enterprise manages 500 employees, 60 contractors, three SaaS apps, an IdP using SSO, an ERP system with local accounts, production cloud, and CI/CD robots. HRIS supports per-change events, VMS emits contract events with end dates, and the service catalog stores robot owners.

Within the same month, these cases occur:

1. Employee A's record is created on 01/06 and starts work on 15/06.
2. Employee B is announced to move Finance → Engineering on 20/06, then HRIS changes it to 25/06.
3. Contractor C's contract ends on 30/06 and is renewed beforehand, but the new event arrives at IAM late.
4. Administrator D receives a security hold at 10:00 while HRIS still reports `ACTIVE`.
5. Employee E terminates and is the owner of a CI/CD robot still running in production.
6. The IdP disables E's account, yet local ERP remains `ACTIVE` due to a connection error.

**Requirements:**

- Build an event catalog of at least six event types with authoritative source, source key, `effectiveAt`, required payload, expected actions, and completion evidence.
- Draw a state machine for employee relationships; show `securityHold` independent of employment status.
- Write JSON illustrating a future-effective Mover event and a rescheduling event with a higher source version.
- Design dedupe and ordering: duplicate ID, lower version, equal version with different payload, and out-of-order arrival.
- Indicate which events lead to removing RBAC/ABAC roles, blocking SSO sessions, sending SCIM commands, handling local ERP accounts, and transferring robot ownership.
- State the criteria for concluding Leaver complete when one target application is failing.
- Propose at least five test cases and three metrics measuring processing time, revocation lag, and drift.

### Acceptance Criteria

A lifecycle event design ready for implementation must demonstrate:

- Every event has clear **business meaning**, source, owner, and emission conditions.
- Identities/relationships are linked via stable keys, with event IDs and versioning mechanisms.
- Receipt, occurrence, and effective timestamps are distinguished; future schedules can be replaced/cancelled.
- Handlers safely process duplicate, late, out-of-order, missing-data, or connector-error events.
- JML policies clearly specify grant, modify, lock, and revoke actions; privileged and workload accounts have appropriate rules.
- Business state, in-flight actions, and actual target permission state are tracked separately.
- Reconciliation evidence, alerts, and owners exist for any residual access or incomplete requests.
- Auditing can trace backward from target confirmation to commands, policies, and source events.

**Lifecycle events are the verifiable bridge between business changes and access changes.** When sources, semantics, effective times, versions, JML actions, and target confirmations are clearly designed, the IAM program can respond accurately to Joiner–Mover–Leaver, reduce residual access, and explain the full history of every grant or revocation.
