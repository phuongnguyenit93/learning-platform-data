# Work Start Event in the Joiner Lifecycle

## Learning Objectives

After this lesson, learners can:

- Explain what a **work start / employment start event** is and distinguish it from a hiring decision, contract signing, candidate profile creation, or early account creation.
- Identify the **authoritative source**, subject, employment relationship, effective date/time, and minimum data needed for an event to safely initiate the **Joiner lifecycle**.
- Design how to ingest events from HRIS/contract systems, resolve identity, verify pre-activation conditions, and create accounts/enroll authentication methods in the **IdP**.
- Explain how the event leads to granting permissions via **RBAC/ABAC**, syncing via **SCIM/API**, supporting **SSO**, and verifying actual permissions on target systems.
- Analyze scenarios involving future work start, start cancellation, start-date changes, rehires, contractors, duplicate records, and late-arriving events.
- Propose monitoring, auditing, error handling, and provisioning-time metrics to reduce orphan accounts, misassigned permissions, and residual access.

## 1. What Is a Work Start Event?

In the **Joiner–Mover–Leaver (JML)** process, a work start event is **business information from a recognized source confirming that an employment or collaboration relationship takes effect at a specified time**. It is a critical signal for IAM to decide **when** to activate the identity, accounts, and permission set needed for work.

For example, an employee received an offer letter on 10/11, signed the contract on 16/11, and has a work start date of **01/12/2026, 08:00**. These milestones are related but not synonymous:

| Milestone | What It Proves | What Can IAM Do? |
|---|---|---|
| **Selected / offer accepted** | Organization intends to hire | Can create a candidate profile; do not implicitly grant internal app access |
| **Contract signed / record approved** | Business basis exists for joining under specific conditions | Prepare identity, verification appointments, provisioning pipeline if policy permits |
| **Effective work start event** | Employment relationship actually begins per authoritative source | Evaluate conditions and activate approved access at the right time |
| **Account/role provisioned** | One or more systems executed provisioning | Must verify actual results; do not infer from HR event |
| **User first login** | Subject uses an activated account | Not necessarily the work start date; not a condition for determining HR status |

**A work start event does not mean "turn on all accounts immediately."** It is input data for the IAM orchestrator to enforce policies based on HR status, identity verification, manager, role, effective date, and approvals.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, this event is especially important because input decisions during **Joiner** affect the entire lifecycle: misbinding a subject can prevent Mover from removing all old permissions or cause Leaver to miss accounts later.

### 1.1. Difference Between Business Event and Technical Event

- **Business event:** the HR source confirms the employment relationship starts, is modified, or is cancelled. The event expresses **business intent**.
- **IAM lifecycle event:** the identity governance system infers that a **Joiner** step needs to be executed based on policy and current conditions.
- **Provisioning event:** specific operations such as creating an IdP account, adding groups, assigning roles, or sending SCIM requests to applications.
- **Verification event:** the system re-checks actual account and permission state, confirms completion, or routes errors for remediation.

This separation allows HRIS to remain accurate about the employment relationship while IAM still logs provisioning errors. If HRIS emits an event successfully but the CRM application has an API failure, **the business event is not wrong**; the fault lies in resource execution and reconciliation.

## 2. Which Sources Are Authorized to Emit Work Start Events?

An **authoritative source** is the entity designated by the organization as responsible for confirming a given type of business data. Not every system should be allowed to issue "this person has started work" commands with equal trust.

| Subject Type | Typical Authoritative Business Source | What Must Be Confirmed |
|---|---|---|
| Employee | HRIS / approved recruiting–HR workflow | Person ID, employment relationship, start date, unit, worker type |
| Intern or temporary staff | HRIS or workforce management system per policy | Start/end dates, sponsor/manager, duration |
| Contractors and partners | Contract/vendor management system or recognized sponsor source | Valid contract, sponsor, expiration date, access scope |
| Project guests | Guest management system with approval | Invitation reason, accountable owner, duration, and resources |
| Service account / workload | Service catalog, infrastructure platform, or workload registry | Workload, owner, environment, permissions, and separate lifecycle |

**Do not use HR events to automatically activate service accounts.** Non-human identities do not "start work" in the HRIS sense. When a workload's manager starts or ends employment, only ownership changes and related credentials/roles need to be evaluated per policy.

An email, CRM, or IdP system may show that an account exists, but it is generally **not the authoritative source determining whether an employment relationship has begun**. Therefore, IAM should query the HR/contract status source and not infer Joiner just because someone logged in for the first time.

### 2.1. Four Categories of Information to Verify from the Source

1. **Who is starting:** source identifier of the subject and how it maps to internal `identityId`.
2. **Which relationship is starting:** employee, contractor, internship, contract type, legal entity, or organization.
3. **When it starts:** effective date/time and applicable timezone/conditions.
4. **Why and who is accountable:** approval decision, manager/sponsor, valid source record.

"User's name" or "expected email" is not sufficient to identify the subject. Email can change or be reassigned; employment relationship IDs and **stable internal identifiers** must be mapped explicitly.

## 3. Time: The Factor That Determines Event Meaning

An HR record may be created many days before the start date, edited later, or delivered to IAM after the effective hour has passed. Thus, at least the following timestamps must be distinguished:

| Time Attribute | Meaning | Example |
|---|---|---|
| **recordCreatedAt** | When the HR record was created | 23/11, 09:00 |
| **eventPublishedAt** | When the source emitted the event | 23/11, 09:10 |
| **receivedAt** | When IAM received the notification | 23/11, 09:11 |
| **startEffectiveAt** | When the employment relationship takes effect | 01/12, 08:00 |
| **provisionedAt** | When accounts/groups are created or modified | May be before or after startEffectiveAt |
| **accessActivatedAt** | When usage permissions are actually enabled | Per policy, typically near startEffectiveAt |
| **verifiedAt** | When IAM confirms actual target state | After target systems respond |

These timestamps are data model examples. Field names depend on each enterprise's HRIS and pipeline.

**Creating in advance differs from activating in advance.** Enterprises may prepare IdP accounts, mailboxes, or devices before the start date to ensure timely onboarding; however, **permissions to use sensitive data and applications** must still follow policy and effective timestamps.

### 3.1. Date-Only, Timezones, and Day Boundaries

HRIS may store only `startDate: 2026-12-01` without a time. Do not default to "starting at 00:00 UTC" if the business understands it as **08:00 at the office**. The organization must define specific conversion rules, such as:

- Which timezone applies to date-only events—that of the **employing unit** or work location.
- Which permissions open at start of day and which must wait for **shift start time**.
- Which timezone applies to multinational or remote workers.
- How daylight saving time changes, if any, are handled at the applicable location.
- If effective time data is incomplete, whether the system allows preparing accounts while blocking privileges.

For example, 08:00 on 01/12 in Vietnam equals 01:00 UTC. Ignoring offsets can cause accounts to open **many hours early or late**.

### 3.2. Future Events, Date Changes, and Hire Cancellations

A Joiner may shift from a planned 01/12 start to 07/12, or be cancelled before the start date. IAM must receive **replacement/cancellation events** and update the activation schedule.

Example:

~~~text
23/11: HR emits START_SCHEDULED (01/12 08:00)
25/11: HR emits START_DATE_CHANGED (07/12 08:00)
28/11: HR emits JOINER_CANCELLED

Desired behavior:
- Do not activate account on 01/12 per old schedule.
- Cancel 07/12 schedule upon receiving cancellation event.
- Lock or remove prepared accounts/permissions if no business basis remains.
- Retain audit logs for all three events and processing outcomes.
~~~

If limited permissions were granted early for pre-onboarding, canceling the event must **revoke those permissions** and check target systems. Otherwise, an account for someone who "was never an official employee" can become an orphan account.

## 4. Work Start Event Contract

An IAM system should not have to guess meaning from event names alone. Events should carry enough data to reconcile against the source and prevent duplicate/out-of-order processing.

### 4.1. Illustrative Event Sample

~~~json
{
  "eventId": "hr-start-20261201-00721",
  "eventType": "WORK_START_EFFECTIVE",
  "sourceSystem": "HRIS",
  "sourcePersonId": "employee-00721",
  "employmentRelationshipId": "employment-31024",
  "identityId": "person-11023",
  "workerType": "EMPLOYEE",
  "employmentStatus": "ACTIVE",
  "organizationUnit": "Finance",
  "positionCode": "FIN-ANALYST",
  "managerIdentityId": "person-00308",
  "startEffectiveAt": "2026-12-01T08:00:00+07:00",
  "endEffectiveAt": null,
  "eventPublishedAt": "2026-11-30T17:00:00+07:00",
  "sourceRecordVersion": 15,
  "correlationId": "joiner-5e81c"
}
~~~

This is an **illustrative JSON designed for the system**, not a mandatory standard schema from SCIM, OIDC, or HRIS. Depending on the source, `identityId` might **not exist yet** when the event arrives; the orchestrator must resolve the identity from the source record and create/link the right ID before provisioning.

### 4.2. Key Fields

| Group | Example Fields | Purpose |
|---|---|---|
| Event identification | eventId, correlationId | Identifies message, processing run, entire audit chain |
| Source | sourceSystem, sourcePersonId | Validates emitting system and maps record |
| Relationship | employmentRelationshipId, workerType | Prevents confusing multiple relationships of one person with the org |
| Internal subject | identityId (if any) | Links durable identity |
| Role context | organizationUnit, positionCode, managerIdentityId | Calculates permissions and identifies approvers |
| Status | eventType, employmentStatus | Interprets business action |
| Time | startEffectiveAt, eventPublishedAt | Scheduling, measuring latency |
| Versioning | sourceRecordVersion | Detects late-arriving stale events |
| End | endEffectiveAt (if any) | Manages fixed-term contracts and schedules Leaver |

**An event containing only `email` and `isActive=true` is not safe enough** for automated Joiner processing: it leaves unclear who the person is, which source sent it, when it takes effect, which contract it applies to, and whether it is the latest record.

### 4.3. Authentication and Data Minimization in Events

The event bus or HR webhook must verify the sender source, authentication/signature mechanisms where applicable, subscriber authorization, and integrity. Payloads should contain only data needed for orchestration; do not put passwords, private keys, ID document scans, or unnecessary personal data into every queue.

Event logs and dead-letter queues also require proper access control and retention limits. Sensitive HR data must not be broadcast to applications that lack authorization to view it.

## 5. From HR Event to the Joiner Workflow

~~~mermaid
flowchart TD
  A["HRIS / Contract Source"] --> B["Work start event"]
  B --> C{"Source, identifier, version valid?"}
  C -->|"No"| X["Route to exception / owner handling"]
  C -->|"Yes"| D["Verify or link identity"]
  D --> E{"Has effective date arrived?"}
  E -->|"Not yet"| F["Prepare per policy + schedule"]
  F --> E
  E -->|"Yes"| G{"Proofing, approval, security conditions met?"}
  G -->|"No"| Y["Wait for conditions / alert"]
  G -->|"Yes"| H["Compute least-privilege access via role/attributes"]
  H --> I["IdP, directory, SCIM/API, applications"]
  I --> J["Read back actual permissions and state"]
  J --> K{"In-scope systems accurate?"}
  K -->|"No"| L["Retry, alert, remediation"]
  L --> J
  K -->|"Yes"| M["Close workflow + audit"]
~~~

The diagram illustrates **orchestration logic**, without requiring every system to provision strictly after the effective time. Some accounts may be pre-created per policy; controls must ensure access is **activated at the right time**.

### 5.1. Step 1 – Receive and Validate the Event

Validate the emitting source, schema, eventId, record ID, relationship type, and version. If two systems both publish a "start" event for one person, determine **which source is authoritative for that relationship**.

Cases with missing eventId, unclear status, or newly added source status codes must go to an explicit handling flow. Do not default an unknown event to "valid for account creation."

### 5.2. Step 2 – Resolve and Verify Identity

**Identity resolution** determines whether this record corresponds to an existing internal identity. **Identity proofing** establishes confidence that the right subject is bound to the record. **Authenticator binding** ensures login methods are registered to the right identity.

For example, when an employee named An starts work, the system must avoid linking an old account solely because the current email matches an old login name. Use source identifiers, relationships, history, and policy-defined rehire rules.

Cases requiring attention:

- Newcomer lacks sufficient proofing for resources with required risk levels.
- Two similar HR records belonging to **two different people**.
- A rehired person with an old identity requiring strict reconciliation.
- A contractor using a different contract source than the employee HRIS.
- One person holding multiple employment relationships across different legal entities.

**Do not grant permissions before reliably binding the account to the right subject**, except under an authorized exception workflow with appropriate scoping controls.

### 5.3. Step 3 – Check Business Status and Activation Conditions

The work start event must be checked against the **latest authoritative HR status**. If a cancellation event just arrived before activation time, do not open access simply because a schedule was set last week.

Besides `startEffectiveAt`, IAM can check:

- Whether the record is approved and sufficiently verified.
- Whether the manager/sponsor is still active and authorized.
- Whether the worker has an appropriate contract type and end date.
- Whether a security block or suspension takes precedence.
- Whether approved access scope and required device/MFA conditions are met.

**HRIS ACTIVE does not automatically clear all security blocks at the IdP.** If an account was locked due to suspected compromise, an HR event must go through an authorized unlock workflow rather than auto-reenabling it.

### 5.4. Step 4 – Determine Initial Permissions

Permissions should be calculated from **role, department, position, job needs, and current attributes**, not merely from the "started" event.

For example, a new Finance employee needs:

1. An IdP identity to log in.
2. General employee groups and MFA per policy.
3. Read access to Finance unit reports after approval.
4. No `admin` privileges simply because they belong to the Finance group.
5. No access to old projects of someone with the same name or overly broad template roles.

**RBAC** describes permissions by role; **ABAC** restricts access by attributes such as unit, location, data classification, and time. Exception permissions should have an **approver, reason, and expiration date**.

### 5.5. Step 5 – Create Accounts, Enroll Authentication, and Sync Permissions

This process may include:

- **Identity registry/IGA:** create or link identity and persist workflow state.
- **IdP / directory:** provision account and bind the right identityId.
- **Authentication enrollment:** register MFA/passkey or appropriate mechanism, preventing credentials from falling into the wrong hands.
- **SSO:** establish login relationship with applications per policy.
- **SCIM/API:** create app accounts, add groups, or update supported fields.
- **RBAC/ABAC / application entitlement:** grant permissions according to approved decisions.

**SSO primarily handles authentication**, not guaranteeing every app already has the right roles. **SCIM supports provisioning**, though support scope varies across apps; local permissions, sessions, or tokens may require separate management mechanisms.

### 5.6. Step 6 – Reconcile and Complete

After sending commands, the system must verify **observed state** at target systems against approved **desired state**:

| Component | Desired State | Verification Method |
|---|---|---|
| IdP | Account tied to right identity, valid activation status | Read account, ID, status, and protection conditions |
| SaaS applications | Account exists, right groups/roles | Read back users/groups/entitlements via API or reports |
| VPN / cloud | Only in-scope permissions present | Query effective permissions and related sessions |
| Access review | Sensitive permissions have owner and approval | Check approval records and permission expiration |
| Logs | Contains HR source, policy, actor, request, and outcome | Correlation ID linking all steps |

Only mark Joiner **COMPLETED** when **completion criteria** established by the organization are satisfied for in-scope systems. States like `PARTIAL` or `BLOCKED` can apply when an app fails; an accountable owner and resolution deadline are needed.

## 6. State Model: Prepare, Activate, Complete

A Joiner workflow is often implemented as a **state machine**, clarifying why "having an account" differs from "being permitted to work."

~~~mermaid
stateDiagram-v2
  [*] --> RECEIVED: Valid event received
  RECEIVED --> PREPARING: Start date not yet reached
  RECEIVED --> VALIDATING: Start date reached
  PREPARING --> VALIDATING: effectiveAt arrived
  VALIDATING --> BLOCKED: Missing proofing / approval / bad source
  BLOCKED --> VALIDATING: Conditions fulfilled
  VALIDATING --> PROVISIONING: Conditions met
  PROVISIONING --> VERIFYING: Operations sent
  VERIFYING --> PARTIAL: Target system unconfirmed
  PARTIAL --> VERIFYING: Retry / remediation
  VERIFYING --> COMPLETED: Desired = observed
  PREPARING --> CANCELLED: Onboarding cancelled
  BLOCKED --> CANCELLED: Onboarding cancelled
  CANCELLED --> [*]
  COMPLETED --> [*]
~~~

This is an **illustrative state model**, not a mandatory standard workflow.

**Cancellation after partial provisioning:** do not merely flip a `CANCELLED` flag; also revoke created accounts/permissions, handle credentials, verify outcomes, and log audits. Otherwise, the workflow state may appear "closed" while access still persists.

In multi-system environments, store individual **subtasks** per application, including request, target state, attempts, errors, and owner. This prevents one failing system from making the entire workflow hard to trace.

## 7. Handling Duplicate, Late, and Out-of-Order Events

HRIS–IAM integrations often cannot guarantee exactly-once delivery or business-order delivery. Scenarios include:

- Worker receives the same event multiple times due to retries.
- `START_SCHEDULED` arrives after `JOINER_CANCELLED`.
- HRIS modifies the start date, but a job is already scheduled for the old date.
- After Leaver takes effect, an old Joiner message arrives late.
- HR source retroactively edits a past date.

### 7.1. Idempotency

**Idempotency** means reprocessing the same request does not corrupt state or grant excessive permissions. For example, receiving `hr-start-00721` again must not create a second IdP account or grant extra `admin` permissions.

A design may store **processed eventIds**, record versions, per-system completion status, and a stable business key (`sourceSystem + employmentRelationshipId`). If provisioning partially succeeded, a retry must **continue missing steps** instead of repeating all operations and causing duplicates.

### 7.2. Versioning and Current Source State

The following rule can be applied:

~~~text
onStartEvent(event):
    verifyTrustedSource(event)
    current = loadAuthoritativeEmployment(event.employmentRelationshipId)

    if duplicateEventId(event.eventId):
        return existingProcessingResult

    if event.version isOlderThan current.version:
        recordStaleEvent(event)
        return NO_NEW_ACCESS

    if current.isCancelled or current.isTerminated:
        cancelPendingActivation()
        ensurePreparedAccessIsRevoked()
        return BLOCKED_OR_REVOKING

    if now < current.startEffectiveAt:
        scheduleActivationFor(current.startEffectiveAt)
        return PREPARED

    if not current.identityProofed or not current.approvalsSatisfied:
        return WAITING_FOR_CONDITIONS

    desiredAccess = calculateMinimumRequiredAccess(current)
    provisionAndReconcile(desiredAccess)
    return confirmedStatus()
~~~

This is **pseudocode**, not an off-the-shelf API. The `event.version` line assumes the source provides monotonically increasing versions per employment relationship; otherwise, the integration team must adopt an appropriate strategy to identify the current record rather than relying solely on event arrival time.

**Do not assume a newly received event holds newer data.** Rules must distinguish `publishedAt`, `effectiveAt`, version, and the latest business state.

### 7.3. Scheduled Jobs Must Re-Check Conditions

When the activation schedule triggers, the worker should **re-read current state** before opening permissions. This is an essential control preventing an old schedule from restoring an account that was cancelled or security-blocked.

Additionally, jobs need monitoring for **timezones**, retries, and downtime handling. If orchestration goes down during the activation window, recovery must explicitly decide: grant late, alert and measure delay, or require extra approval if the event is too stale.

## 8. Special Cases of Work Start Events

### 8.1. Preboarding and Pre-Start-Date Access

**Preboarding** may include preparing devices, accounts, welcome letters, or profile intake portals. Risk arises when pre-created accounts receive unnecessary access to internal data.

A safe implementation typically separates:

- **Account created:** exists for preparation while login or data access is restricted.
- **Preboarding access:** granted only to necessary services, time-bound and controlled.
- **Start-date access:** enabled only after checking `effectiveAt`, proofing, approvals, and latest state.
- **Hire cancellation:** revoke prepared accounts/permissions, prevent future logins, check for residual access.

Granting a specific early permission is not inherently wrong; the pre-granted level must be **policy-approved and bounded**.

### 8.2. Short-Term Contractors

A contractor joining for two weeks needs both a **start date** and an **expiration date** so IAM can schedule both Joiner and Leaver. Without `endEffectiveAt` or an accountable owner, the account may persist indefinitely.

Controls should include a **sponsor**, active contract, project-scoped access, renewal mechanism, and revocation upon expiration—even if the contract ends early.

### 8.3. Rehire – Returning Personnel

Someone who left and returns may keep the same internal identifier if policy and evidence allow, but the **new employment relationship** has a new effective date, role, and approvals.

The workflow must:

1. Verify whether the old record belongs to the exact same subject.
2. Re-verify identity or authenticators when required by risk level.
3. Evaluate whether the old account can be reused or a new account must be created per policy.
4. **Recompute all valid permissions from scratch**, without auto-enabling old permissions or revoked credentials.
5. Check target systems and clearly record the linkage between the two employment relationships.

A dangerous mistake is using HRIS `ACTIVE` to re-enable an account locked for security reasons or administrative roles from the previous engagement.

### 8.4. Legal-Entity Transfer or Concurrent Relationships

A person may end a relationship with Company A while starting one with Company B in the same corporate group. A `TERMINATED` event for A and `WORK_START_EFFECTIVE` for B do not necessarily mean the **entire enterprise identity** should be deleted and recreated.

Model **employment relationships** per legal entity/unit, identify which permissions belong to each relationship, and avoid deleting shared accounts B still needs. Conversely, never let A's permissions persist just because the person has a new relationship with B.

### 8.5. Employee Has Not Completed Identity Verification

HRIS may report that the start date has arrived while the worker has not yet finished proofing or received the right authenticator device. IAM must clearly record **missing conditions**, support flows, approvers, and minimal/emergency access procedures if policy allows.

Do not bypass binding MFA/passkey to the right subject by sending secrets to an unverified personal address.

### 8.6. Work Started but Role Information Is Incomplete

If HRIS reports ACTIVE while `department`, `manager`, or `positionCode` is missing, IAM may create the identity or basic account per policy while **withholding sensitive business permissions** until data is complete and approvals are clear.

This reduces the risk of granting broad permissions just to "help the newcomer work." Alerts and SLAs are needed so onboarding does not get stuck without an owner.

### 8.7. Employee No-Show on Start Date

The start event has taken effect, yet the worker does not show up or confirm. The organization must define which source records a **no-show**, who is authorized to cancel/change effective dates, and how to revoke granted permissions. Do not infer "did not log in on day one" equals resigned; the person may be using another device, experiencing network issues, or starting with tasks not requiring the system.

## 9. Linking IdP, SSO, SCIM, and RBAC/ABAC

### 9.1. IdP and Account Lifecycle

The IdP manages accounts and authentication methods. A work start event may prompt IAM to activate a staged account, open passkey/MFA enrollment, add groups, or sync attributes. However, IdP changes are **technical actions** whose outcomes must be logged separately from the HRIS event.

### 9.2. SSO Does Not Replace Provisioning

SSO via OIDC/SAML lets applications rely on the IdP to authenticate subjects. Some applications support **Just-in-Time provisioning** on first login; others require prior SCIM/API calls. In both cases, properly control **account linking** and default permissions to avoid creating out-of-policy accounts or misgranting access if emails are reused.

### 9.3. SCIM and Application Accounts

SCIM typically supports creating, modifying, and enabling/disabling users and groups within the application's supported scope. Example:

~~~text
HRIS START EFFECTIVE
       |
       v
IAM: verify identity + approvals + start time
       |
       +--> IdP account: enabled, MFA required
       +--> SCIM app A: User created, group "Finance-Readers"
       +--> API app B: project-specific membership
       +--> Cloud IAM: no admin role by default
       |
       v
Reconcile: observed user/group/entitlements
~~~

**SCIM returning success does not prove the application has configured all business permissions**, because there may be internal roles or local accounts managed outside SCIM. IAM must identify the accountable source for each entitlement.

### 9.4. RBAC and ABAC Based on Current State

RBAC assigns roles with clear responsibilities, while ABAC adds attribute- and context-based conditions. Example authorization logic:

~~~text
ALLOW finance_report.read IF
    subject.employmentRelationship.status == ACTIVE
    AND subject.proofingStatus == VERIFIED
    AND subject.department == FINANCE
    AND subject.hasApprovedRole("FinanceReader")
    AND resource.organizationUnit == subject.organizationUnit
ELSE DENY
~~~

This pseudocode illustrates conditions; real systems must establish **attribute sources and freshness**, authentication assurance levels, employment relationship meaning, and per-resource requirements. Do not treat `status == ACTIVE` as the sole condition for granting every permission.

## 10. Risks and Controls

| Risk | Common Cause | Mitigation |
|---|---|---|
| Access granted before effective date | Unclear distinction between record creation date and startEffectiveAt | Separate preparation from activation; check schedule and source before opening |
| Hire cancelled yet account remains | Missing cancel event or revocation task | Cancellation workflow, reconcile prepared accounts and credentials |
| Account created for wrong person | Matching by email/name, no proofing | Stable identityId, verification, duplicate and rehire handling |
| Duplicate event delivery creates duplicate accounts | Lack of idempotency | eventId, business key, upsert, and check if already provisioned |
| Stale event re-enables access after Leaver | Out-of-order events, uncancelled schedule | Versioning, read current source state, block stale activation |
| Overly broad template permissions | Ungoverned RBAC, missing approvals | Least privilege, role reviews, ABAC conditions |
| SCIM or target app failure | Timeouts, rate limits, bad mapping | Controlled retries, dead-letter queue, reconciliation |
| Missing owner or contractor expiration | Disconnected from contract source | Sponsor, endDate, periodic review, and scheduled Leaver |
| SSO succeeds but wrong roles | Wrong claim/group mapping or separate entitlements | Check app authorization and effective permissions |
| Account created with nobody claiming it | No-show newcomer, cancelled onboarding | Orphan detection, no-show handling, revocation, and audit |
| Wrong permissions restored on rehire | Re-enabling old accounts/roles | Proofing/reapproval, recompute desired access |
| HR data leaked via event bus | Payload contains unnecessary fields | Data minimization, subscriber authorization, retention |

**The gravest risk usually does not lie in a single create-account command**, but in account creation/activation becoming out of sync with the **latest employment relationship state** or granting excess permissions beyond need.

### 10.1. Prevention and Detection Must Work Together

- **Prevention:** validate sources, proofing, approvals, least privilege, effective-date design, and block stale events.
- **Detection:** reconcile accounts against HRIS/contracts, inspect effective permissions, alert on missing owners, measure event latency.
- **Response:** revoke accounts/permissions, terminate tokens/sessions when needed, assign remediation, re-verify target state.
- **Improvement:** analyze onboarding failure root causes and adjust mappings, policies, and protocol tests.

## 11. Auditing and Tracing Work Start Events

A good **audit trail** must answer: *Which source stated this person started? When did it take effect? Who verified/approved? What permissions did IAM decide? When was the account opened? Why is app X still wrong?*

Recommended fields to log:

1. **eventId, correlationId, sourceSystem, sourceRecordId**, employmentRelationshipId.
2. **startEffectiveAt**, published/received timestamps, source version, and workflow state.
3. Identity resolution/proofing results, subjects or policies used for verification.
4. **Approvals** for roles, special permissions, and permission durations.
5. List of in-scope target systems and specific provisioning requests.
6. Execution outcomes: appliedAt, userId/accountId, entitlements granted/revoked, error codes.
7. **verifiedAt** and evidence that desired/observed matched.
8. Exceptions, retry counts, handler, close timestamp, and adjustment rationale.

Do not log passwords, recovery codes, tokens, or full ID documents. Protect log access and integrity; retention policies must balance audit needs and data protection.

### 11.1. Example Query to Detect Early Activation

~~~sql
SELECT
    a.identity_id,
    a.system_name,
    a.account_id,
    a.access_activated_at,
    e.start_effective_at
FROM application_accounts AS a
JOIN employment_relationships AS e
  ON a.employment_relationship_id = e.relationship_id
WHERE a.access_activated_at < e.start_effective_at
  AND a.account_type = 'HUMAN'
  AND a.access_scope = 'BUSINESS_APPLICATION';
~~~

This is an **illustrative query on a hypothetical schema**. Not every account activated before the start date is a violation: an enterprise may allow preboarding, self-service access, or specific time-bound permissions. Results should be evaluated against **approved exception policies**, application type, and actual permissions.

## 12. Operational Metrics to Measure

| Metric | Meaning | What It Helps Detect |
|---|---|---|
| **Joiner completion rate before start hour** | Ratio of eligible workflows with all in-scope targets accurate at start time | Work readiness capability |
| **Time from effective to verified** | verifiedAt minus startEffectiveAt, broken down by app | Slow provisioning |
| **Early activation rate** | Number of business permissions opened before effectiveAt without approval | Misconfigured activation policy |
| **Cancelled Joiners with enabled accounts** | Comparing cancel/no-show against observed accounts | Orphan accounts and residual access |
| **Unlinked account rate** | Accounts not mapped to a valid identity/relationship | Identity resolution failures |
| **Failed/partial provisioning rate** | Workflows with unverified steps / total workflows | SCIM/API or application errors |
| **Permissions exceeding initial role** | Observed entitlements outside approved desired access | Overbroad role templates or direct grants |
| **Duplicate/late/stale event rate** | Categorized from event pipeline and source records | Synchronization operational quality |
| **Joiners missing sponsor/manager** | Records lacking valid owner when approval needed | Neglected exceptions |

Clearly define the **denominator** when calculating rates: a Joiner needing 5 apps differs from one needing only the IdP; pre-staged accounts also differ from early-opened business access. Measure **target system state**, not just request submission outcomes.

## 13. Comprehensive Scenario: Newcomer, Date Change, Cancellation, and Rehire

Suppose **Mai** is scheduled to join Finance on 01/12/2026. HRIS already holds `employment-31024`, manager, and `PRE_HIRE` status. The IAM team may prepare the IdP account in a state that denies access to business data.

### 23/11: Preparation

- Receive `START_SCHEDULED` event with effectiveAt 01/12.
- Reconcile record, check duplicates, and schedule appropriate proofing.
- Create identity, confirm approval for the FinanceReader role, while keeping business applications closed per policy.
- Record eventId and preparation results.

### 25/11: Start Date Changed

- HRIS updates effectiveAt to **07/12**.
- IAM marks the old version superseded and cancels the 01/12 activation schedule.
- A new schedule is set per current source state; prepared account stays in the appropriate state.

### 28/11: Hire Cancelled

- HRIS emits a cancel event for `employment-31024`.
- IAM cancels the 07/12 schedule and revokes accounts, preboarding permissions, or authenticators prepared within scope.
- Run reconciliation to prove no out-of-policy access remains and log results.

### Six Months Later: Mai Is Rehired

- HR creates a new relationship and provides appropriate evidence to identify the right subject.
- IAM evaluates reusing the identity/account per policy, conducting proofing or re-enrolling authenticators if needed.
- Roles are recomputed for the **current job**, without reopening permissions from the cancelled onboarding.
- Target systems verify final access and log the trace of the new Joiner run.

**Lesson:** work start events must be managed by **current employment relationship and version**, rather than a permanent create-account request. Rescheduling, cancellation, and re-entry can all alter access activation decisions.

## 14. Checklist for HRIS–IAM Integration Teams

| Check Question | Expected Evidence |
|---|---|
| Which source emits start events, and is it authoritative? | Source contract, system identifier, data owner |
| Are offers, contract signing, and effective start dates distinguished? | Event type, startEffectiveAt, and business rules |
| Are person IDs and relationship IDs stable? | Identity linking not using email as primary key |
| Are timezones, future schedules, and date changes handled? | Effective date rules, cancelling old schedules, and state readback |
| Are hire cancellations or no-shows handled? | Cancel events, accounts/permissions revoked, audit |
| Are proofing and authenticator binding tied to the right person? | Verification outcomes and identityId–accountId links |
| Are initial roles checked for least privilege? | Approved desired entitlements, RBAC/ABAC, SoD |
| Are staged accounts separated from business app permissions? | Account status, activation conditions, and policy |
| Are SCIM/API errors retried, monitored, and reconciled? | Error queues, per-system status, remediation owners |
| Are duplicate/stale events blocked from restoring accounts? | Idempotency, versioning, current-state check |
| Are contractors, interns, rehires, and multiple relationships handled? | Contract source, sponsor, policies by worker type |
| Is it clear when Joiner is genuinely complete? | Observed state, verifiedAt, audit by correlation ID |
| Are service accounts separated from HR start events? | Workload lifecycle and separate owner governance |

## 15. Self-Assessment Questions

1. Why does HRIS creating a hiring record on 23/11 not mean all application permissions should open on that date?
2. How can `eventPublishedAt` and `startEffectiveAt` differ? What happens if these two timestamps are confused?
3. One person holds two contracts at two different units. Why is `employmentRelationshipId` needed alongside `identityId`?
4. If `START_SCHEDULED` arrives after `JOINER_CANCELLED`, what mechanism must IAM apply to prevent opening permissions?
5. The IdP account is created, but SCIM for the CRM application failed. Is the Joiner workflow complete?
6. An employee is rehired. Can all roles from the previous engagement be re-enabled? Why or why not?
7. How does the role of proofing differ from approvals and RBAC/ABAC permissions?
8. Why does SSO success not prove all application permissions have been properly granted?
9. When an HR record reads ACTIVE while the account is locked due to a security incident, what should happen?
10. Which metrics demonstrate that the system both activates permissions on time and retains no accounts for cancelled hires?

## 16. Key Takeaways

**A work start event** is a business signal with an **authoritative source, identified subject/employment relationship, and clear effective timestamp**. It initiates decisions in the Joiner lifecycle, but **does not replace identity proofing, approvals, authorization, or application-side result verification**.

To operate safely, IAM must ingest and normalize events, resolve identities, handle future schedules and modifications/cancellations, apply **IdP/SSO, SCIM, RBAC/ABAC** under least privilege, reconcile **desired access** against **observed access**, and preserve end-to-end audits. Service accounts must follow a separate lifecycle. A Joiner can only be considered complete once **valid permissions have been granted to the right person, in the right role, at the right time, and verified**; any prepared accounts or permissions that lose their basis must be revoked to prevent residual access.
