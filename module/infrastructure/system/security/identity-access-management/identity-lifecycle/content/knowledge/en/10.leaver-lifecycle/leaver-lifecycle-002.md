# Departure Events in the Leaver Lifecycle

## 1. What Is a Departure Event?

In **Identity and Access Management (IAM)**, a **departure event** (*leaver event*) is an authoritative business signal indicating that the relationship between a subject and the organization will end or has ended. Once verified, this event triggers the workflow to review and **revoke access rights at the right time**, including accounts, login sessions, groups, application permissions, credentials, and access paths that do not depend on SSO login.

For example: Employee A's contract ends at 17:00 on November 30. The HR system emits an event containing the worker ID, change type, and effective timestamp. The IAM orchestrator receives it, verifies the source, identifies linked accounts and permissions, schedules or executes access cutoff, and reconciles the results across target systems.

A departure event **is not synonymous** with a user deletion command. It is a **business event**; IAM uses it to determine technical actions according to policy and relationship type. Not all data should be deleted; records, audit evidence, business data, and handover resources may need to be legitimately retained.

This topic belongs to the **Leaver lifecycle** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module. In the **Joiner–Mover–Leaver (JML)** model, Joiner creates and provisions identities, Mover updates permissions for new roles, and Leaver terminates access that is no longer authorized. This flow is closely tied to **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing, and residual access control**.

### Distinguishing Three Critical Timestamps

- **Event recorded:** HRIS or a valid source records the departure decision.
- **Event effective:** the timestamp at which the organization requires access to be terminated or restricted per policy.
- **Actual revocation completed:** relevant systems confirm they have locked, revoked, or adequately handled all in-scope access paths.

These three timestamps can differ. Latency should be measured from the **time access should have been cut off** to the time **access was actually cut off**, rather than from when a system happened to send a notification.

## 2. Why Must Leaver Start from a Trusted Event?

Without an accurate Leaver signal, accounts can persist long after a user stops working. Conversely, an inaccurate signal can abruptly block an active worker, causing operational disruption.

Key control objectives include:

| Objective | If the event is missing or wrong | Required control |
| --- | --- | --- |
| **Right subject** | Wrongfully disables someone with a matching name, old email, or reused account | Use durable internal identifiers and trusted account links |
| **Right relationship** | Ending one contract cuts off another valid affiliation | Distinguish relationship IDs, contract types, and legal-entity scope |
| **Right timing** | Cuts off too early or leaves access active past deadline | Clear effective timestamps, timezones, and emergency policies |
| **Right depth** | Locks SSO only while local accounts, API tokens, and VPN remain | Inventory and check every access path |
| **Right ordering** | Older event arrives later and reactivates a departed user | Versioning, idempotency, and checking current authoritative state |
| **Provable** | Unknown which systems revoked access or still have errors | Logs, per-connector results, reconciliation, and exception owners |
| **Data security** | Leaks termination reason or sensitive data to apps that do not need it | Payload minimization and access control |

**The event source must be authenticated and authoritative.** An unverified email from a manager, a schedule change, or an unverified ticket should not automatically become an enterprise-wide identity deletion command.

## 3. Event Sources and Scope of Authority

The *authoritative source* depends on the subject type.

| Subject | Potential authoritative source | Example event |
| --- | --- | --- |
| Regular employee | Organization-recognized HRIS/HR system | Termination of employment contract |
| Contractor | Contract or vendor/contractor management system | Contract or work order expiration |
| Partner | Partner management system or authorized sponsor | End of collaboration or sponsorship |
| Seasonal / contingent staff | Assignment and work-relationship management system | End of shift/engagement per policy |
| External user | Customer or access-subject lifecycle governance source | Termination of service membership |
| Service account / workload | Application catalog, resource lifecycle, and technical owner | Service retirement, owner change, environment deletion |

The organization must clearly define **which source is permitted to emit termination signals for each relationship type**. One person may simultaneously be an employee and a user of a separate customer service: a departure event in HR **does not automatically delete all identities outside that scope**. Decisions depend on legal relationships, service usage policies, and verified identity links.

### Pre-Acceptance Checks

1. Is the source authenticated via API, event signature, trusted internal channel, or equivalent mechanism?
2. Does the source have authority over the subject and the **relationship being terminated**?
3. Does the subject identifier match the canonical IAM record and active relationship?
4. Can duplicate events, stale versions, modified events, or canceled events be detected?
5. Are the effective timestamp and scenario type clear enough to apply the revocation policy?
6. Does the payload minimize sensitive HR data?

Do not use display name or email as the sole correlation key. These attributes can change, collide, or be reused, especially when someone rejoins.

## 4. Event Types in the Departure Lifecycle

A complete Leaver workflow may require multiple related events rather than lumping everything under a single "terminated" label.

| Business event | Meaning | Typical handling |
| --- | --- | --- |
| **Termination scheduled** | Known that the person will leave at a future time | Validate data, schedule revocation and handover |
| **Termination effective** | Policy-defined termination timestamp has arrived | Execute login block, revoke sessions/permissions |
| **Immediate termination** | Urgent access termination request | Prioritize immediate revocation, then handle remaining steps |
| **Contract expired** | Contract/authorization reached expiration | Apply automatic termination policy if no valid extension exists |
| **Termination date changed** | Departure date or time was modified | Cancel old schedule, apply new schedule; check altered permissions |
| **Termination canceled** | Departure decision canceled before taking effect | Cancel unexecuted revocation tasks; verify source state |
| **Suspension** | Temporary access suspension without ending relationship | Temporarily lock per policy, retain data needed for restoration |
| **Rehire / new relationship** | Former member establishes a new relationship with the organization | Re-evaluate Joiner eligibility; provision permissions per new status |

**Suspension** must be distinguished from **Leaver**: extended leave, incident-driven temporary lock, or suspension may require blocking access without permanently terminating the identity. Likewise, *termination canceled* is not a command to automatically restore every lost permission; if revocation already executed, restoration must be controlled per policy.

### Advance Notice and Deferred Cutover

A future departure event may arrive days before the final day. IAM can use that time to inventory permissions, identify resources needing handover, schedule tasks, and check connectors. **Do not disable immediately** if policy allows the worker to continue working until the scheduled cutoff. Conversely, if an emergency termination request arrives, do not wait for the old schedule.

## 5. Minimum Data for a Leaver Event

A well-formed event should answer **who, which relationship, what changed, from which source, effective when, and which version this is**. The following internal example **is not a standard SCIM or HRIS schema**:

~~~json
{
  "eventId": "hr-event-000824",
  "eventType": "TERMINATION_EFFECTIVE",
  "subjectId": "person-1042",
  "relationshipId": "employment-2024-1042",
  "source": "HRIS",
  "sourceRecordVersion": 32,
  "occurredAt": "2026-11-23T08:45:00+07:00",
  "effectiveAt": "2026-11-23T09:00:00+07:00",
  "receivedAt": "2026-11-23T08:45:03+07:00",
  "terminationMode": "STANDARD",
  "scope": {
    "organizationId": "org-vn",
    "relationshipType": "EMPLOYEE"
  },
  "correlationId": "iam-flow-65082"
}
~~~

Field meanings:

- **eventId:** identifies the event to prevent duplicate processing, track replays, and correlate logs.
- **subjectId:** durable key linking the canonical identity in IAM; do not substitute name/email.
- **relationshipId:** identifies the **specific relationship** ending; useful when a subject holds multiple contracts or access capacities.
- **source:** system responsible for publishing the relationship status.
- **sourceRecordVersion:** monotonic version within the source record scope, preventing stale events from overwriting newer ones.
- **occurredAt:** time the source recorded the event; distinct from effective time.
- **effectiveAt:** time policy requires access cutover.
- **receivedAt:** time IAM received it; useful for measuring transit and processing latency.
- **terminationMode:** permitted business handling mode, e.g., scheduled vs. urgent. Should not contain confidential HR reasons.
- **scope:** organization/relationship scope; must align with how permissions were granted.
- **correlationId:** links revocation commands, tickets, IdP events, and target application outcomes.

**Do not broadcast termination reasons, disciplinary details, contract terms, or personal documents** to every connector. Most target systems only need the account identifier, action, and permitted timing.

### Three Non-Interchangeable Timestamps

Suppose a contract ends at **17:00**, HRIS creates the event at **15:00**, IAM receives it at **15:01**, and a legacy application confirms lockout at **17:08**. When evaluating revocation SLA, the **required cutoff is 17:00**, meaning an **8-minute delay** at the legacy app; do not use 15:01 as the mandatory completion deadline unless policy specifies otherwise.

Times should be stored with **timezone information or as normalized instants**. A "last working day" is insufficiently precise without knowing whether access ends at start of day, end of day, or a specific hour.

## 6. From Event to Revocation Decision

A Leaver event is an **input**, not the entire workflow. IAM or the *orchestrator* must evaluate source state and policy, then issue **technical commands**.

~~~mermaid
flowchart TD
    H[HRIS / contract: Leaver event] --> V[Verify source, identity, relationship, version]
    V --> D{Valid event?}
    D -->|No| E[Quarantine event, alert, or verify]
    D -->|Yes| T{Effective time reached?}
    T -->|Not yet| S[Schedule, monitor changes, and prepare handover]
    S --> T
    T -->|Yes| O[IAM / IGA: block access and orchestrate]
    O --> I[IdP / Directory: disable login]
    O --> A[SCIM / API / manual: revoke account and permissions]
    O --> C[Sessions, refresh tokens, API keys, SSH keys, VPN, privileges]
    I --> R[Reconcile actual state]
    A --> R
    C --> R
    R --> X{Full scope closed?}
    X -->|No| F[Alert residual access, ticket, retry, and isolate]
    F --> R
    X -->|Met| L[Finalize state, audit evidence]
~~~

The workflow can be asynchronous; a target application that responds slowly or lacks an API requires manual handling. IAM should track **each system's status individually**, rather than marking the entire Leaver successful just because a single IdP lock command returned HTTP 200.

## 7. Scheduled and Emergency Departure Events

### 7.1. Scheduled

For an event with a future effective date, advance preparation is possible:

1. Verify source, subject ID, effective date, and relationship to terminate.
2. Inventory related accounts and permissions: IdP, directory, SSO, SaaS, cloud, VPN, PAM, Git, databases, legacy apps, tokens, and secrets.
3. Contact data/resource owners for proper handover, deciding whether to transfer ownership or decommission services.
4. Schedule revocation and set alerts for date changes or cancellations.
5. At the effective time, block access channels per policy and reconcile results.
6. Execute data retention/deletion, auditing, and closure of leftover secondary accounts per regulations.

Do not use "a termination event exists in HRIS" to justify shutting down the account immediately if the person is still authorized to work until the effective timestamp.

### 7.2. Emergency or High-Risk

For an immediate revocation request triggered by an authorized party, prioritize **closing high-risk access paths**: IdP, new SSO, sessions, tokens, VPN, PAM/admin privileges, cloud access, and remote connectivity. Afterward, handle handover details, data, lower-risk permissions, legacy tickets, and recordkeeping.

Emergency cases require a clear authorized channel, request authentication, auditing, and escalation mechanisms. A spoofed "fire this employee" email must never automatically trigger an org-wide lockout workflow. However, a valid request must execute at a speed commensurate with the risk.

### 7.3. Termination vs. Suspension

**Suspension** can serve as a protective action prior to a termination decision. In the data model, it should have a distinct status so valid restoration capability is not lost. When transitioning from suspension to Leaver, any access paths not previously locked must be revoked and the case finalized per policy; do not treat "already suspended" as sufficient evidence that Leaver is complete.

## 8. Preventing Duplicate, Out-of-Order, and Late-Arriving Events

Events from HRIS, queues, webhooks, or APIs are often delivered with **at-least-once** semantics: the same event can appear multiple times. Events can also arrive late or out of order.

### Scenarios to Handle

| Scenario | How to avoid errors |
| --- | --- |
| Same eventId arrives twice | Idempotency by ID and stored processing state |
| Scheduled event date is modified | Compare versions and cancel/replace the old schedule |
| Mover arrives after Leaver despite earlier creation | Check version and current authoritative state; do not reopen access |
| Leaver canceled before effectiveAt | Cancel scheduled tasks and record the new decision |
| Leaver canceled after lock already ran | Require a verified restoration workflow; do not auto-restore all permissions |
| Event arrives after effectiveAt | Prioritize immediate cutoff per policy, log delay, and investigate if needed |
| Event has ambiguous subject | Quarantine for reconciliation; do not guess by name/email |
| Event has lower version than applied state | Do not overwrite newer state; still log for audit |
| Rehire event after Leaver | Establish a new relationship, apply Joiner policy instead of restoring old permissions |

### Pseudocode for Processing an Event

~~~text
function handleLeaverEvent(event):
    verifySourceSignatureAndAuthority(event)
    validateSchemaAndRequiredFields(event)

    if alreadyHandled(event.eventId):
        return ALREADY_PROCESSED

    identity = findByImmutableSubjectId(event.subjectId)
    relationship = findExactRelationship(identity, event.relationshipId)

    if identity is missing or relationship is missing:
        quarantine(event)
        return NEEDS_RECONCILIATION

    sourceState = readCurrentAuthoritativeRelationship(relationship)

    if event.sourceRecordVersion < sourceState.version:
        recordAsStale(event)
        return STALE_EVENT

    if sourceState.isActive and event.eventType == TERMINATION_EFFECTIVE:
        investigateSourceConflict(event, sourceState)
        return CONFLICT

    if event.eventType == TERMINATION_SCHEDULED:
        upsertTerminationSchedule(relationship, sourceState)
    else if event.eventType == TERMINATION_CANCELED:
        cancelPendingTerminationSchedule(relationship, sourceState)
    else if isTerminationDue(sourceState, currentTime()):
        startOrResumeDeprovisioning(relationship, sourceState)

    recordEventHandled(event.eventId)
    return ACCEPTED
~~~

This is **conceptual pseudocode**; it is not sufficient for implementation as production security code. A real system requires concurrency locks/transactions, authorization checks, retries, immutable logs per policy, and explicit handling when the source is unavailable. For trusted emergency events, policy may require **blocking first and verifying deeper state afterward**, ensuring HRIS query failures do not delay blocking high risk.

**Idempotency** is not merely deduplicating at the start of the workflow. Every connector action must also be safe to rerun, avoiding re-granting permissions or acting on the wrong target if a job retries after a connection drop.

## 9. Event Time, Processing Time, and SLA Milestones

In distributed systems, separate:

- **Effective time:** business timestamp when access must change.
- **Event creation time:** timestamp when the source declared the change.
- **Ingestion time:** timestamp when the orchestrator received it.
- **Dispatch time:** timestamp when revocation commands were sent to the IdP/connectors.
- **Acknowledgment time:** timestamp when the target system acknowledged the command.
- **Verification time:** timestamp when reconciliation confirmed actual access was revoked.

Illustrative table:

| Milestone | Assumed time | Meaning |
| --- | --- | --- |
| HR confirmed | 15:30 | Decision entered at source |
| IAM received | 15:30:05 | System received event |
| EffectiveAt | 17:00 | Cutoff time when access must end |
| IdP disabled | 17:00:04 | Central login locked |
| SaaS SCIM acknowledged | 17:00:06 | Command accepted by application |
| SaaS actual status confirmed | 17:01:20 | Verified SaaS account is disabled |
| Legacy app confirmed | 17:12 | Legacy app verified manually |

Scoped completion time depends on the **verified** timestamp of the last system; do not measure solely from when the dispatcher sent commands. Specific SLA/SLO thresholds must be established by the organization based on risk and operational requirements.

### When HR Updates Too Late

Suppose HR reports a Leaver at 10:00 with an effectiveAt of 09:00. You cannot turn back time to "revoke at 09:00"; active access paths must be locked immediately per policy, the **60-minute or greater delay** recorded, and the cause of late notice investigated. Audit data must preserve actual timestamps rather than backdating cutover times to make metrics look better.

## 10. How a Leaver Event Flows Through IdP, SSO, and SCIM

### IdP and SSO

The **Identity Provider (IdP)** typically manages central login status and authentication methods. When a Leaver takes effect, IAM can disable the login principal in the IdP, restrict new sessions, and trigger session/token revocation operations supported by the platform.

However, **Single Sign-On (SSO)** does not mean all applications are blocked. An application may still hold:

- A previously created local login session.
- Its own refresh token or API token.
- An independent account that does not use SSO.
- Device credentials, SSH keys, cloud keys, or certificates.
- Privileged permissions via groups, roles, or shared accounts.

Therefore, **IdP disabled = true** is only **one piece of evidence**, not a conclusion that the Leaver is complete.

### SCIM and Connectors

**SCIM** helps synchronize users/groups to target services depending on integration support. A common action is updating user status, such as marking inactive if the service supports the attribute. Other connectors use proprietary APIs, directory sync, tickets, or manual procedures.

Before recording completion, confirm the **target system's semantics**: does the disable command immediately terminate sessions, do API keys remain, are direct permissions revoked, and does account deletion affect data that must be retained?

Do not automatically delete accounts/groups across every service simply because a Leaver event occurred. An appropriate flow may be **disable first, transfer data, retain per policy, and delete when due**.

### RBAC/ABAC and Residual Access

- **RBAC:** remove group/role memberships tied to the terminated relationship; review direct grants and exception permissions.
- **ABAC:** lifecycle attributes such as employment/contract status must be updated from the authoritative source and evaluated in time by the policy engine.
- **PAM:** revoke privileged sessions, time-bound elevated permissions, administrative credentials, and related emergency access paths.
- **Service accounts:** separate machine principals from human owners; transfer ownership, review permissions, and rotate secrets the departing person may have known.

## 11. What Must Be Revoked When the Event Takes Effect?

Control checklists should track actual scope, not merely account counts:

| Access layer | Appropriate action | Evidence to verify |
| --- | --- | --- |
| IdP/directory | Disable login, groups/roles, and invalid recovery mechanisms | Account status and policies at IdP |
| SSO applications | Prevent new logins; handle local sessions where supported | Session/account status at application |
| SaaS via SCIM/API | Deactivate account, revoke groups/permissions/local credentials | Readback of object and actual permissions |
| VPN, Wi-Fi, NAC | Revoke accounts, devices, certificates, or related connection policies | Active connections and re-authentication ability |
| Cloud and admin access | Revoke IAM roles, access keys, privileged sessions | Permissions and credentials in cloud/PAM |
| Git/DevOps | Revoke PATs, SSH keys, personal deploy credentials | Token/key lists and project permissions |
| Databases / legacy apps | Lock local users, direct grants, invalid service access | Accounts and grants at target |
| Shared secrets | Rotate secrets the departing person may know | New version and updated consuming systems |
| Endpoints | Reclaim devices, clear local tokens/sessions, hand over per policy | Asset receipts, MDM/EDR status |
| Owned data and resources | Transfer ownership of repos, mailboxes, jobs, schedules, integrations | Valid successor owner after handover |

If a credential cannot be revoked immediately, evaluate **compensating controls**: network isolation, gateway blocking, secret rotation, disabling API endpoints, or heightened monitoring. These measures must be recorded as authorized interim controls, not treated as verified complete revocation.

## 12. Handling Special Relationships and Edge Cases

### 12.1. Contractor Expiration Without HR Termination

Contractors may sit outside the regular employee workflow. Contract management must emit an **expiration** event, or IAM must enforce an approved end date. If an extension is needed, a valid updated state/version must arrive before expiration; never extend access indefinitely just because no new event arrived.

### 12.2. One Person Holding Two Valid Relationships

A specialist may simultaneously be a contractor on Project A and an advisor on Project B. When Contract A ends, IAM must revoke permissions tied to Relationship A, evaluate whether the shared login identity remains permitted for B, and avoid disrupting valid work. **relationshipId** and grant provenance are the basis for scoping.

### 12.3. Temporary Leave

Extended leave, suspension, or temporary pause on a project does not automatically equal Leaver. A **suspended** status and restricted login policy may be needed. If a true termination decision follows later, the Leaver workflow must terminate any unaddressed access and credentials per policy.

### 12.4. Modified or Canceled Departure Decision

If HR modifies the timestamp **before the event takes effect**, the orchestrator updates schedules and resolves any notices already sent. If the decision is canceled **after the account was locked**, do not automatically re-grant all groups/roles. Verify the source, restoration decision, compare current permissions, and obtain approvals as needed.

### 12.5. Rehire After Leaver

Rejoining is **a new relationship requiring evaluation under the Joiner workflow**, even if the original identity key is reused to preserve history. Permissions from the previous job, old access tokens, and old invitations must never be automatically resurrected.

### 12.6. Service Accounts Owned by Departing Personnel

A departing worker may be the technical owner of bots or service accounts used by multiple systems. Directly deleting all service accounts owned by the departing user can cause outages. You must **transfer ownership, review scope, rotate secrets, handle personal tokens**, and decommission the workload only if it is no longer needed.

### 12.7. Unresponsive Users or Incomplete HR Data

When the organization lacks Leaver confirmation, IAM can use expiration mechanisms, access reviews, prolonged inactivity checks, or alerts to detect risk; **do not automatically turn every inactivity signal into a termination**. Escalate to the authoritative source for clarification.

## 13. Leaver Workflow States and Completion Criteria

Separate the *event accepted* state from the *revocation workflow* state.

~~~mermaid
stateDiagram-v2
    [*] --> Scheduled: Valid future departure event
    Scheduled --> Scheduled: Date modified / source updated
    Scheduled --> Canceled: Decision canceled before effective time
    Scheduled --> Terminating: effectiveAt reached
    [*] --> Terminating: Authorized emergency Leaver
    Terminating --> PartiallyClosed: Some targets not yet verified
    PartiallyClosed --> Terminating: Retry / exception handling
    Terminating --> VerifiedClosed: All in-scope access paths verified
    PartiallyClosed --> VerifiedClosed: Remaining discrepancies closed
    Canceled --> [*]
    VerifiedClosed --> [*]
~~~

**An "executed" Leaver and a "verified complete" Leaver are two different states.** For example, if IdP lock succeeded but a legacy CRM application lacks revocation evidence, the workflow remains **PartiallyClosed** and must have an owner, deadline, and escalation.

### Completion Confirmation Rules

Workflow closure may be considered when:

1. The right subject and relationship are confirmed against the authoritative source.
2. Revocation timestamps and target system scope are clearly recorded.
3. In-scope access paths are disabled/revoked per policy, or approved exceptions carry a distinct status without falsifying PASS.
4. Accounts, groups, sessions/tokens, direct grants, machine credentials, and related assets are reconciled according to risk.
5. Tickets and audit evidence have clear statuses; incomplete items remain visible and tracked.

An organization may distinguish **"critical access paths locked"** from **"full offboarding completed"**. Both milestones are useful, but they should not be collapsed into one vague label.

## 14. Auditing Departure Events

Logs must allow answering: **Who issued the decision? Why did IAM receive and trust it? When was access required to stop? Which system cut off when? Which access paths remain open?**

| Evidence category | Information to include |
| --- | --- |
| **Event source** | source, eventId, subjectId, relationshipId, version, type, and effective timestamp |
| **Authority check** | Source verification rules, check results, policy version |
| **Orchestration** | Workflow ID, status, and scheduled/emergency/cancel decisions |
| **Execution commands** | Connector, target account, action, timestamp, API/ticket result |
| **Reconciliation** | Before/after permissions, actual state, verification timestamp, discrepancies |
| **Exceptions** | Technical reason, risk, owner, compensating controls, resolution deadline |
| **Handover** | Ownership of resources, service accounts, related data and devices |

Avoid sending sensitive termination reasons or unnecessary HR data into logs/SIEM. Business data must be protected according to access controls and valid retention periods. If retention is required for audits or litigation, handle separately per policy; **disabling access does not mean deleting all data**.

## 15. Operational Metrics to Track

| Metric | Definition | Meaning |
| --- | --- | --- |
| **Event-to-ingestion latency** | Time from source emission to IAM receipt | Evaluates event delivery pipeline |
| **Effective-to-block latency** | Time from cutoff deadline to blocking critical access paths | Measures delayed-revocation risk |
| **End-to-end closure time** | Time from effectiveAt to completed reconciliation across in-scope systems | Evaluates revocation completion |
| **Stale event rate** | Number of outdated-version, late, or out-of-order events | Detects synchronization bugs |
| **Duplicate event count** | Number of duplicate events safely handled | Verifies idempotency |
| **Orphan account count** | Number of accounts lacking a valid relationship/owner | Detects orphaned accounts |
| **Residual entitlements** | Number of actual permissions still allowed after Leaver | Measures residual-access risk |
| **Unresolved deprovision failures** | Number of connectors/tickets not yet successfully revoked | Prioritizes error handling and escalation |

Do not equate **request sent** with **executed** or **verified**. If an application only returns an acknowledgment without readback, reports must state the evidence level and supplementary verification methods clearly.

## 16. End-to-End Illustrative Scenario

Suppose **Minh**, identity ID **person-1042**, is an employee in the organization; Minh uses the central IdP, CRM, Git, cloud, and VPN. HRIS records a scheduled departure.

**Step 1 — November 25:** HRIS emits a **Termination scheduled** event with effectiveAt **November 30 at 17:00 (GMT+7)**. IAM verifies the source and relationshipId, finds no other relationship requiring active work login, creates a schedule, and lists target systems. Project owners are notified to hand over repositories; integration account managers are asked to transfer ownership before the end date.

**Step 2 — November 29:** HRIS changes the departure date to **December 1 at 17:00** with a new version. IAM checks the source record, cancels the old schedule, and creates a new schedule. A queue holding the old event is not allowed to disable the account on November 30 because the system checks current version/state during processing.

**Step 3 — December 1 at 17:00:** IAM starts Leaver: IdP is disabled, VPN and PAM access are blocked, the SCIM connector sends a deactivation command to CRM, and the Git application revokes personal tokens. IAM simultaneously handles existing sessions per platform capabilities and revokes secrets Minh may have known.

**Step 4 — December 1 at 17:03:** IdP, VPN, and Git confirm actual state, but the legacy CRM app returns an error. The workflow stays in **PartiallyClosed**; a ticket is assigned an owner, access-limiting measures are applied, and progress is tracked. No "Full Leaver complete" report is sent merely because IdP login was blocked.

**Step 5 — December 1 at 17:14:** The CRM administrator verifies the account is locked and direct permissions are revoked. IAM performs final reconciliation across the entire scope, records actual timestamps per system, and closes the workflow per policy. Minh's data is handled under retention rules rather than deleting everything during access cutoff.

**Step 6 — Three months later:** Minh is rehired. HRIS emits a new Joiner relationship. IAM reuses the canonical identity to preserve history but **does not restore old CRM/Git permissions**; new access is computed from current roles and new approvals.

This scenario shows that a **trusted departure event** is only the starting point. Leaver quality is measured by **cutover timing, actual state, and the ability to detect residual access**.

## 17. Departure Event Flow Design Checklist

1. **Sources:** Have authoritative sources been defined for employees, contractors, partners, and non-human principals?
2. **Identity:** Are durable subjectId and relationshipId used to avoid locking the wrong person or relationship?
3. **Semantics:** Are scheduled, urgent, expiration, date-change, cancellation, and suspension distinguished?
4. **Timing:** Does effectiveAt include time/timezone and matching blocking policy? Is actual latency measured?
5. **Reliability:** Does the system safely handle duplicates, stale events, late events, reordering, retries, and asynchronous execution?
6. **Scope:** Are IdP/SSO, SCIM, local apps, cloud, VPN, PAM, Git, credentials, and tokens inventoried?
7. **Authorization decisions:** Are RBAC/ABAC and relationship attributes updated at the right time?
8. **Non-human:** Do related bots/service accounts have new owners, proper scope, and rotated secrets where needed?
9. **Evidence:** Does each connector report verified/actual state rather than merely request-sent success?
10. **Exceptions:** Do revocation failures have an owner, deadline, compensating controls, and escalation?
11. **Data security:** Do payloads and logs minimize HR data and enforce retention and access controls?
12. **Lifecycle closure:** Are there clear criteria distinguishing critical access blocking from full offboarding completion?

### Key Takeaways

**A departure event is an authoritative business signal triggering access changes in the Leaver lifecycle.** A sound design must accurately identify the subject, relationship, effective timestamp, event type, and source version; safely handle duplicate/late/out-of-order events; orchestrate revocation across IdP, SSO, SCIM, and all related systems; and finally **reconcile actual access state**. That is the foundation for reducing residual access, safely handling changes in JML, and proving access termination under policy.
