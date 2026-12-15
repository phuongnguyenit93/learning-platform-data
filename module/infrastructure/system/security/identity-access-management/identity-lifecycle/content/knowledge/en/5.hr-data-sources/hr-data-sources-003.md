# Employment status – working status in HR data sources and the IAM lifecycle

## Learning objectives

After this lesson, learners can:

- Explain what **employment status** is, which source is responsible for maintaining it, and why employment status is a critical signal in identity lifecycle management.
- Distinguish employment status from the HRIS from identity status, IdP account status, login capability, and actual permissions in applications.
- Analyze how statuses such as **pre-hire, active, on leave, suspended, and terminated** affect **Joiner–Mover–Leaver (JML)** workflows.
- Design mappings from HR data to IAM actions that account for **effective time, contract type, policy, and risk level**, rather than mechanically converting a status label.
- Explain controls for data discrepancies, late events, rehires, orphan accounts, live sessions, and change auditing.

## 1. What is employment status?

**Employment status** describes **the state of the working relationship between an individual and an organization at a point in time or over a period**, according to the authoritative records of the HR department or workforce management system.

In an HRIS (Human Resources Information System), this field may indicate whether a person is **about to start**, **currently working**, **on leave / absent**, **suspended**, **terminated**, or other statuses defined by the organization. Some organizations use a single field; others use a combination of status, HR action, start/end dates, worker type, and reason for change.

In **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**, employment status is an **upstream business signal** for identity verification, identity creation, access provisioning, access modification, reviews, and access revocation under Joiner–Mover–Leaver. Using status accurately helps reduce residual access for people who have changed roles or left the organization.

However, **employment status does not directly answer whether that person is allowed to sign in**. The answer also depends on policy, approval history, identity type, effective time, and execution outcomes in each system.

For example: HRIS records an employee leaving at 18:00. By 18:05, the IdP has locked the account, but a SaaS application has not yet received the SCIM event and still holds an active session. At that point:

- **Employment status:** ended.
- **Identity status in IAM:** Leaver workflow started or completed, depending on the model.
- **Account status at IdP:** disabled.
- **Actual access status in SaaS:** may still be active.

This difference is why systems must store and reconcile multiple status layers.

## 2. Distinguishing employment status from related fields

| Field / concept | Description | Common data source | Examples |
| --- | --- | --- | --- |
| **Employment status** | State of the working relationship over time | HRIS, contractor management system | ACTIVE, ON_LEAVE, TERMINATED |
| **Worker type** | Type of relationship with the organization | HRIS / contract | EMPLOYEE, CONTRACTOR, INTERN |
| **Employment action/event** | HR event modifying the record | HRIS | HIRE, TRANSFER, LEAVE_START, TERMINATION |
| **Job/position status** | Status of position, title, organizational unit | HRIS, organizational system | Finance Analyst, Operations |
| **Identity lifecycle status** | Digital identity state managed by IAM | Identity registry / IGA | PENDING, ACTIVE, DEACTIVATING |
| **Account status** | Account state in a specific system | IdP, SaaS app, directory | Enabled, disabled, locked |
| **Authorization/entitlement** | Specific permissions currently granted | RBAC/ABAC, application, cloud IAM | CanReadInvoice, VPNAccess |
| **Session/credential status** | Whether a session or authenticator remains valid | IdP, application, secret manager | Valid, expired, revoked |

**Do not collapse the fields above into a single active flag.** For example:

- An **ACTIVE** employee may still have their account locked due to a security incident.
- An **ON_LEAVE** employee may need restricted access, not necessarily complete disabling.
- A **TERMINATED** employee may retain an archived identity record for auditing, without login rights.
- A **SCIM active = false** account indicates the state of the SCIM account in the target application, not an independent definition of the worker's employment status.
- An **ACTIVE** employee does not automatically need admin rights or access to every application.

## 3. Authoritative source: HRIS and scope of responsibility

### 3.1. Why is HRIS usually a reliable source for employment status?

The HRIS typically has workflows for recording hires, personnel changes, leaves, and terminations, along with creator/approver details and effective times. Therefore, organizations commonly designate the HRIS as the **authoritative source** for employee working status.

However, authority applies only **within the scope of information designated by the organization**:

- HRIS can be the source of truth for **employment status**, start date, end date, work unit, and manager for **employees**.
- Contract or vendor management systems may be more authoritative for **contractors, collaborators, and partners**.
- A service registry or infrastructure platform is the source for **workload/service accounts**, since service accounts do not have human employment relationships.
- The IdP holds **account, authentication, and login policy** data, but does not necessarily have authority to decide whether a person is still employed.

Organizations must specify who **may update status**, who **approves**, situations where another system may **temporarily apply emergency blocks**, and how to sync back when HR sources change.

### 3.2. Status quality cannot be evaluated in isolation

An employment status value is only useful with context. For example:

~~~yaml
identityId: "person-48210"
sourceSystem: "HRIS"
sourcePersonId: "hr-91422"
workerType: "EMPLOYEE"
employmentStatus: "ACTIVE"
statusEffectiveAt: "2026-11-23T08:00:00+07:00"
employmentStartAt: "2026-11-23T08:00:00+07:00"
employmentEndAt: null
organizationUnit: "Finance"
managerIdentityId: "person-00712"
sourceRecordVersion: 18
sourceUpdatedAt: "2026-11-22T17:45:00+07:00"
~~~

This is an **illustrative data sample**, not a standard HRIS/SCIM schema. Depending on the organization, you may also need contract type, effective time history, position code, sponsor, identity assurance level, or verification source.

Commonly important fields include:

| Field | Role | Risk if missing or wrong |
| --- | --- | --- |
| **sourcePersonId** | Match subject against HRIS record | Duplicate identities or mistaken revocations |
| **identityId** | Link internal identity to multiple accounts | Hard to find all related accounts on Leaver |
| **employmentStatus** | Know current working relationship | Incorrectly activating or revoking access |
| **statusEffectiveAt** | Time when status takes effect in business terms | Locking too early or too late |
| **employmentStartAt / EndAt** | Define employment window | Missing upcoming departures or expired contracts |
| **workerType** | Apply policy per relationship type | Granting employee rights to contractors |
| **manager/sponsor** | Identify person accountable for approvals | Exceptions lacking an owner |
| **sourceRecordVersion** | Distinguish newer vs. older events | Late event restores revoked access |
| **sourceUpdatedAt** | Support sync and latency diagnostics | Failure to detect stale data |

Do not assume email is an identity key: emails and names can change and are sometimes reassigned. Use a **stable internal identifier not reused for another person** along with a link map to HRIS, IdP, and target application IDs.

## 4. Common employment statuses

**There is no unified set of status names applicable to every HRIS.** Systems may use numeric codes, local languages, or multiple combined fields. The table below presents an **illustrative internal normalized vocabulary** that must be mapped according to organizational policy.

| Illustrative status | Business meaning | IAM handling typically required |
| --- | --- | --- |
| **PRE_HIRE / PENDING** | Hiring record exists, start date not yet reached or verification incomplete | Prepare identity/account per approved permissions; do not open all access by default |
| **ACTIVE** | Working relationship is in effect | Allow provisioning evaluation matching role, assurance level, and policy |
| **ON_LEAVE** | Temporary leave or absence; working relationship may remain | Apply policy based on leave type, duration, and sensitivity; may keep, restrict, or block certain access |
| **SUSPENDED** | Temporarily suspended per business process | Evaluate timely restriction/locking per authoritative decision; retain evidence |
| **TERMINATED / SEPARATED** | Working relationship has ended | Trigger Leaver, revoke permissions, handle accounts/credentials/sessions, and verify results |
| **INACTIVE / ARCHIVED** | May simply be an archived record status | Do not infer working relationship if the source system has not defined it clearly |

**Rehire** is usually an **event**, not necessarily a long-lived status. A person may move from TERMINATED to ACTIVE via a new record or employment history, but restoring access must follow current approvals. Similarly, **TRANSFER** is a job change event and usually does not move employment status out of ACTIVE.

### 4.1. Scenarios that alter interpretation

**Paid leave or statutory leave:** an employee may still belong to the company and retain access to HR self-service, while access to production systems or sensitive data may need restriction. Scope depends on policy and applicable rules; do not default every ON_LEAVE to Leaver.

**Suspension:** if SUSPENDED is used for HR decisions impacting access, IAM must receive the event with priority and be able to block quickly. However, some systems use "suspended" to describe a **technical account lock** rather than employment status; verify the source's meaning.

**Contractor contract expiration:** records might not reside in the employee HRIS. Scanning only the employee table can miss this group entirely. Define separate sources and effective expiration dates.

**Employee role transfer:** employment status stays ACTIVE while department, location, manager, project, or job title changes; this is still a **Mover** event requiring permission recalculation.

**Advance notice of departure:** HRIS may know a future termination date days ahead. The system must schedule revocation at the policy-required time while still allowing emergency execution upon authoritative instruction.

## 5. From employment status to Joiner–Mover–Leaver

~~~mermaid
flowchart LR
  A["HRIS / Contract source"] -->|"Status + effective time"| B["HR event normalizer"]
  B -->|"HIRE / UPDATE / LEAVE / TERMINATE"| C["JML / IGA orchestrator"]
  C -->|"Rules, approval, least privilege"| D["Identity registry / IdP"]
  D -->|"SSO / authentication"| E["Applications"]
  C -->|"SCIM / provisioning API"| E
  C -->|"Roles / entitlements"| F["Cloud / VPN / other systems"]
  E -->|"Observed account & session state"| G["Reconciliation"]
  F -->|"Observed access state"| G
  G -->|"Discrepancies / exceptions"| C
  C --> H["Audit trail / SIEM"]
  D --> H
  E --> H
~~~

The workflow can be broken into three event types:

### 5.1. Joiner: status transitions to active employment

For newcomers, employment status and start fields determine **when to activate the identity** and **whether eligibility for provisioning is met**.

Mandatory questions:

1. Is the source record trustworthy, with identity verified and duplicate checks completed?
2. What is the effective date? Is pre-provisioning accounts before the start date permitted?
3. Is the person an employee, contractor, or partner? Who approves permissions?
4. Which roles/attributes are used as defaults? Does sensitive access require separate approval?
5. Has the target application actually created the account and granted permissions, or only acknowledged receiving the command?

For example, HRIS transitions an employee from PRE_HIRE to ACTIVE at 08:00 on the start date. IAM can enable the IdP account, enforce MFA, grant baseline RBAC permissions, and sync SCIM to applications. If an account was pre-created earlier, perform **controlled activation** rather than creating a duplicate account.

### 5.2. Mover: unchanged status can still require access revocation

A common mistake is listening only for changes to the employmentStatus field. When an employee moves from Support to Finance, **employmentStatus remains ACTIVE**, yet **department/job/manager** have changed. If the orchestrator only listens for active → inactive events, it will miss Movers.

How to handle:

- Read attribute-change events that affect authorization.
- Recompute **desired entitlements** from current role, ABAC attributes, risk conditions, and approvals.
- Compare with **observed entitlements** in the IdP, applications, and infrastructure.
- Remove unneeded old permissions, grant new ones per policy, and check Segregation of Duties (SoD).
- Verify directly assigned application permissions and sessions/tokens that might retain old claims.

**An ACTIVE employment status does not mean the prior permission set remains valid.** Removing old permissions is a mandatory part of Mover.

### 5.3. Leaver: status indicating end of working relationship

When an employment relationship ends or a contract expires, the event must trigger offboarding workflows according to risk level. Typical actions include:

1. Determine effective termination time and priority level.
2. Block new login paths at the IdP when policy requires.
3. Send deprovision requests to target systems via SCIM/API or manual procedures.
4. Revoke groups, roles, local permissions, cloud access, VPN, admin accounts, and temporary exceptions.
5. Handle active sessions, refresh tokens, SSH keys, certificates, or API keys within the person's scope.
6. Reconcile actual state; alert and remediate systems that have not confirmed completion.
7. Retain approval evidence, timestamps, and revocation outcomes for audit.

**Locking the IdP does not guarantee every application terminates existing sessions.** Likewise, SCIM does not inherently manage every custom entitlement and token. Therefore, employmentStatus = TERMINATED is only a **trigger event**, not proof that access has been revoked everywhere.

## 6. Normalizing status and mapping policies

### 6.1. Standardize meanings before writing rules

Two HRIS platforms may both use "INACTIVE" with different meanings; one indicates termination, the other a temporarily hidden record. The IAM system needs an **explicit mapping layer per source and schema version**.

Example internal mapping table:

| Raw HR value (illustrative) | Normalized employment status | Expected IAM event | Additional conditions |
| --- | --- | --- | --- |
| Hired – future | PRE_HIRE | PREPARE_JOINER | Confirm source, start date, pre-provisioning rules |
| Employed | ACTIVE | ACTIVATE / REVIEW | Effective date reached, record verified |
| Leave of absence | ON_LEAVE | ACCESS_REVIEW / RESTRICT | Leave type, duration, policy |
| Suspension | SUSPENDED | RESTRICT / SUSPEND | Approval, risk level, urgency |
| Separation effective | TERMINATED | START_LEAVER | Effective time, system inventory |
| Internal transfer | ACTIVE (unchanged) | PROCESS_MOVER | Department, role, manager, or location changed |

This is **not a standard definition** of keywords across every HRIS. HR data governance and IAM teams must agree on meanings before deployment, including handling **unknown/missing values**.

### 6.2. Do not map status directly to enable/disable account

A rigid rule like "if ACTIVE then enable, else disable" can:

- Mistakenly disable someone on legitimate leave.
- Re-enable an account locked for security reasons merely because HRIS still shows ACTIVE.
- Skip Movers because ACTIVE status did not change.
- Reopen old permissions upon rehire without fresh evaluation.
- Leave contractors with access when contract sources have no HRIS record.

Separate at least **three decision layers**:

1. **Business definition:** what do employment status, worker type, and effective dates say?
2. **IAM decision:** given identity type and current policy, which accounts should be created/locked, reviewed, or which permissions adjusted?
3. **Execution and verification:** did the IdP, applications, and infrastructure actually enforce the decision?

Illustrative pseudocode example:

~~~text
function evaluateEmploymentChange(oldRecord, newRecord, policy, now):
    assert sourceIsAuthorized(newRecord.source)
    assert identityLinkIsVerified(newRecord.personId)

    if eventIsStale(newRecord.version):
        return IGNORE_WITH_AUDIT

    if requiresImmediateSecurityBlock(newRecord, policy):
        return APPLY_EMERGENCY_RESTRICTION

    if newRecord.status == TERMINATED
       and newRecord.effectiveAt <= now:
        return START_LEAVER_AND_VERIFY_ALL_TARGETS

    if newRecord.status == PRE_HIRE:
        return PREPARE_JOINER_WITHOUT_UNAPPROVED_ACCESS

    if newRecord.status == ACTIVE
       and employmentJustBecameEffective(oldRecord, newRecord, now):
        return ACTIVATE_JOINER_WITH_APPROVALS

    if authorizationAttributesChanged(oldRecord, newRecord):
        return PROCESS_MOVER_RECALCULATE_AND_REVOKE

    if newRecord.status in {ON_LEAVE, SUSPENDED}:
        return EVALUATE_RESTRICTIONS_BY_POLICY

    return RECORD_AND_MONITOR
~~~

Function names and statuses in this snippet are **pseudocode**, not corresponding to specific HRIS, SCIM, or library APIs. Actual rules must account for future effective dates, emergency decisions, leave periods, project-specific permissions, and execution states already reached.

### 6.3. Handling unknown statuses

If an unrecognized raw status arrives, do not silently default it to ACTIVE. Instead:

- Record the raw value, source, event ID, and schema version.
- Flag a **mapping exception** for the accountable owner to clarify.
- Avoid automatically granting additional access without basis.
- Apply safety measures per policy and risk level, especially for sensitive access.
- Ensure transient missing data values do not cause wrongful lockouts or service outages; maintain clear exception workflows.

## 7. Effective time matters more than when the system receives data

A record may describe an upcoming or past event. Milestones to separate:

| Timestamp | Meaning |
| --- | --- |
| **eventOccurredAt** | When the HR event was recorded or originated |
| **statusEffectiveAt** | When the new status takes effect in business terms |
| **publishedAt** | When the source emitted the event to other systems |
| **receivedAt** | When the IAM orchestrator received the event |
| **appliedAt** | When the account/permissions in the target system actually changed |
| **verifiedAt** | When the system checked and confirmed the final state |

For example, HR enters a termination date of **30/11/2026, 18:00** on **23/11/2026**. The IAM system receives early notice so it can schedule the Leaver workflow. Locking all accounts immediately on 23/11 just because a "separation" record exists would wrongly block someone still working. Conversely, if 30/11 passes and target apps have not disabled access, alert and remediate the residue.

**Time zone note:** use timestamps with offsets or explicit time zones, and clearly agree whether an end date means **start of day**, **end of day**, or a **specific instant**. A date field without time, if misinterpreted, can delay revocation by many hours.

### 7.1. Late, duplicate, and out-of-order events

Example sequence:

~~~text
Event 101: ACTIVE, department=Support, effectiveAt=2026-11-10
Event 102: ACTIVE, department=Finance, effectiveAt=2026-11-20
Event 103: TERMINATED, effectiveAt=2026-11-23 18:00

Delivery order:
  102 -> 103 -> 101 (late)

Expected:
  101 must not restore old department or Support permissions
  103 must be processed at effective time per policy
~~~

To avoid wrongly restoring access:

- Use **event ID** and **version/sequence** to detect duplicate or stale events.
- Apply **idempotency**: reprocessing the same event does not create duplicate accounts or elevate access.
- Manage state by effective time and change history, rather than simply treating the last-arriving event as newest.
- Retry transient failures, with dead-letter queues and accountable owners.
- Perform periodic **reconciliation** between HRIS/HR sources, IAM, and target applications.

Not all data sources provide monotonically increasing version numbers. In such cases, establish consistency rules using source records, transaction IDs, and verifiable version history; event receipt timestamps alone are generally insufficient.

## 8. Employment status in IdP, SSO, SCIM, RBAC, and ABAC

### 8.1. IdP and SSO

The IdP can store employment status attributes or groups derived from HRIS and issue relevant details during authentication/federation. However:

- **SSO** helps applications trust login assertions from the IdP; it does not automatically know all HRIS changes.
- Groups/claims in tokens reflect the time of issuance; when HRIS changes status, **already-issued tokens may not have updated yet**.
- Account disabling at the IdP typically affects new logins; active sessions in target applications must be evaluated using their own mechanisms.
- Do not trust a single claim like employmentStatus without governing the issuer, validity period, and trust context.

### 8.2. SCIM

SCIM is a standard mechanism for **managing user/group resources** across compatible systems. Common SCIM attributes such as **active** represent the state of the account/user resource in the target system and must not be conflated with the HRIS business employment status field.

An example mapping:

~~~text
HRIS: employmentStatus=TERMINATED
       statusEffectiveAt reached
          |
          v
IAM:  LEAVER decision approved/applied
          |
          v
SCIM: update User.active=false in supported app
          |
          v
Target: verify account disabled
          |
          v
IAM:  reconcile remaining sessions/tokens/roles
~~~

Handle SCIM/API failures, partial application support, differences between disable and delete, locally granted roles, and unrevoked sessions. **SCIM returning success does not mean all access paths have ended.**

### 8.3. RBAC/ABAC

**RBAC** uses roles to grant access; for example, someone in Finance with the right job role is assigned the invoice-viewing group. Employment status helps confirm the identity still has a business basis to hold the role.

**ABAC** uses subject, resource, action, and context attributes, for example:

~~~text
PERMIT invoice.read WHEN
    subject.employmentStatus == ACTIVE
    AND subject.department == resource.ownerDepartment
    AND subject.workerType IN {EMPLOYEE, APPROVED_CONTRACTOR}
    AND subject.authenticationAssurance >= requiredAssurance
    AND subject.entitlement == "INVOICE_READ"
ELSE DENY
~~~

This is only **policy pseudocode**. In real systems, policies must also define attribute sources, freshness, approved exceptions, data scopes, and how to handle unavailable statuses.

Errors that can occur:

- Accounts still carry old roles even after HRIS changed department.
- ABAC uses stale attributes cached from an old token after status changes.
- Policy treats **ACTIVE** as sufficient for access, bypassing approvals or resource conditions.
- Rehire workflows turn back on all old roles from a previous employment stint.

**Least privilege** and **entitlement reconciliation** must be enforced even when employment status is valid.

## 9. Challenging business scenarios requiring explicit design

### 9.1. Employees on long-term leave

Suppose HRIS has employmentStatus = ON_LEAVE for 4 months. The organization must answer: may they still access HR self-service? Do project and VPN access need temporary suspension? Who approves keeping access? Upon return, which permissions are restored?

A sound design usually separates:

- **Permissions to maintain** per policy and legitimate need.
- **Permissions to suspend** due to risk or lack of active duties.
- **Expected return date** and verification process before reactivation.
- **Privileged access** evaluated separately, not automatically restored when leave ends.

### 9.2. Status changes across legal entities or units

A person transferring to a subsidiary may be marked TERMINATED in the old HRIS and ACTIVE in the new HRIS. If identity matching lacks rules, IAM might mistakenly delete all access or create two unlinked identities.

Distinguish **ending one employment relationship** from **ending all relationships with the entire organization**. The model can allow a subject to hold multiple employment relationships, each with its own status and effective period. Access decisions should rely on the current relationship appropriate to the resource.

### 9.3. Rehire – returning to work

An employee leaves and returns six months later. Even with the same file number or matching subject, IAM must:

1. Re-verify identity matching and mandatory information.
2. Confirm the new working relationship and start date.
3. Decide whether to reuse or create a new account per lifecycle policy.
4. Provision **permissions for the current role**, without automatically enabling old roles/credentials.
5. Inspect deactivation history, old keys/tokens, expired sessions, and audits.

**Reusing an identity record** does not mean **reusing all permissions**.

### 9.4. Expired contractors or missing end dates

Contractors may be managed via sponsors instead of the HRIS. If `endDate` is empty, do not assume the contract runs forever. Systems need renewal policies, review dates, approving owners, and pre-expiration alerts. When the actual end date arrives, run Leaver and reconcile just like employees, with appropriate scope.

### 9.5. Emergency termination events

Some cases require immediate blocking per an authorized unit's decision, regardless of whether the HRIS has updated yet. An authorized **emergency restriction** flow is needed that records reason and timestamp, triggers alerts, and then reconciles with official records. Do not let routine HRIS sync accidentally reopen an account locked by a security decision.

### 9.6. Service accounts do not have employment status

Service/workload accounts are not employees and **should not be assigned employmentStatus=ACTIVE just to reuse HR workflows**. Instead, manage a dedicated lifecycle including provisioning, activation, owner transfer, credential rotation, and retirement. When the accountable owner leaves, transfer ownership and review related permissions and secrets while handling dependencies to avoid production outages.

## 10. Designing auditable data and processing flows

### 10.1. Minimum event contract

An input event to IAM should carry information on **subject, relationship type, change type, status, and time**, in addition to traceability metadata:

~~~json
{
  "eventId": "hr-event-10329",
  "sourceSystem": "HRIS",
  "sourceRecordId": "worker-91422",
  "identityId": "person-48210",
  "workerType": "EMPLOYEE",
  "eventType": "EMPLOYMENT_STATUS_CHANGED",
  "previousStatus": "ACTIVE",
  "newStatus": "TERMINATED",
  "statusEffectiveAt": "2026-11-30T18:00:00+07:00",
  "publishedAt": "2026-11-23T09:15:00+07:00",
  "sourceRecordVersion": 19,
  "correlationId": "jml-7a42f"
}
~~~

This is **illustrative JSON, not a standard event contract**. Mover attribute changes and contractor owner sources may also be needed.

Do not embed identity documents, passwords, tokens, or unnecessary personal data in event streams. Systems must authenticate sources, protect integrity, and control who can consume events.

### 10.2. Recommended processing flow

~~~mermaid
flowchart TD
  A["Receive HRIS / contract event"] --> B{"Valid source and clear mapping?"}
  B -->|"No"| X["Log exception, alert, handle per policy"]
  B -->|"Yes"| C["Resolve identity, version, effectiveAt"]
  C --> D{"Event still newly effective?"}
  D -->|"No"| Y["Ignore duplicate/stale event, audit"]
  D -->|"Yes"| E["Compute desired access per JML + policy"]
  E --> F["Approve / execute in IdP, SCIM, apps"]
  F --> G["Read observed access and session state"]
  G --> H{"Matches desired state?"}
  H -->|"No"| I["Retry, alert, remediation, exception owner"]
  I --> G
  H -->|"Yes"| J["Store evidence and complete event"]
~~~

Points to note:

- An event should only be considered complete when **in-scope required systems** confirm the change was applied, or exceptions are resolved per policy.
- **Desired state** and **observed state** must be stored separately.
- Unfinished work needs a clear owner and remediation deadline; do not lose track merely because one request returned success.
- Data can change mid-workflow; policy is needed to handle newer events arriving while an older event is executing.
- Emergency lock/revoke operations need appropriate priority so they are not blocked behind routine provisioning queues.

### 10.3. Example of detecting orphan accounts

An illustrative data query to find **human accounts still enabled** while source records have terminated:

~~~sql
SELECT
    a.system_name,
    a.account_id,
    a.identity_id,
    e.employment_status,
    e.status_effective_at
FROM iam_application_accounts AS a
JOIN employment_relationships AS e
  ON e.identity_id = a.identity_id
WHERE a.account_type = 'HUMAN'
  AND a.enabled = TRUE
  AND e.employment_status = 'TERMINATED'
  AND e.status_effective_at <= CURRENT_TIMESTAMP;
~~~

This is **SQL assuming a simplified single-employment-relationship model**, not directly applicable to every system. In practice, you must handle multiple employment relationships, contractor access, special accounts, differing legal entity relationships, unlinked records, and approved exceptions. Orphan accounts also include cases **lacking any valid identity/source owner**, which might not appear in the JOIN in this example.

## 11. Risk assessment and operational metrics

| Risk | Failure mechanism | Control |
| --- | --- | --- |
| Late employment status updates | Departed person still seen as ACTIVE | Event-driven sync, latency tracking, periodic reconciliation |
| Using status without effective time | Locking current workers or revoking too late | effectiveAt, scheduled runs, time zone checks |
| Wrong mapping between HRIS and IAM | Leave status interpreted as termination | Data contract, approved mappings, change testing |
| Listening only to status changes | Missing Movers because transferring employee stays ACTIVE | Track attributes affecting access and recalculate entitlements |
| Using email to match subjects | Wrong person or duplicate accounts | Stable identityId, match/merge controls |
| Not managing non-HRIS contractors | Contract expires while access remains | Authoritative source per workerType, owner, and endDate |
| Locking IdP without revoking apps | Residual sessions/tokens or local accounts | SCIM/API and actual state verification |
| Old event arrives after Leaver | Re-grants revoked permissions | Versioning/ordering, idempotency, security-priority state |
| Rehire restores overly broad access | Old permissions remain despite different new job | Re-verify and provision per current role |
| No audit trail | Cannot determine who changed or how long residue lasted | Correlation IDs, action logs, target system results |

Useful metrics:

1. **HRIS → IAM data latency:** from business change to IAM receiving a valid event.
2. **Actual revocation time after Leaver:** from effective time until target systems confirm access is gone.
3. **JML event completion rate:** workflows verified to meet all targets divided by total effective workflows.
4. **Mapping exception rate:** records with unknown or conflicting status values.
5. **Enabled accounts for departed workers:** measured against effective time and managed account inventory.
6. **Post-Mover residual permissions:** observed entitlements exceeding desired entitlements.
7. **Expired contractors still holding accounts:** reconciled against contract sources and exceptions.
8. **Duplicate/stale event rate and sync errors:** helps track pipeline reliability.

Metrics should be segmented by **target system, risk level, and subject type**. For example, a SaaS app lacking instant session revocation must be evaluated against its real limitations and compensating controls; "command sent" must never be interpreted as "completed."

## 12. Comprehensive scenario: future-effective termination

A Finance employee gives notice; their HRIS record is updated on **23/11/2026** with an effective termination date of **30/11/2026 at 18:00**. The employee has an IdP account, ERP account, reporting system, VPN, and code repository access.

**23/11 – receiving notice**

- IAM receives the event from HRIS and authenticates source, identityId, and version.
- The system records the planned Leaver time; it does not infer all access must be locked immediately upon notice.
- Sensitive access may be reviewed early per policy; exceptions and handover needs are handled with approvals.

**By 18:00 on 30/11 – effective time**

- Workflow executes revocation/locking across the system inventory.
- ERP, VPN, and reporting return results, while the code repository returns an API rate-limit error.
- The IdP is locked, yet sessions/tokens and independently managed accounts must still be addressed.
- IAM keeps the processing state incomplete, alerts the code repository owner, and retries or uses an authorized procedure to revoke.

**After verification**

- Check actual accounts and permissions, and how long access persisted past effectiveAt.
- Record completion time and handled exceptions.
- Maintain minimal audit records per policy while preventing access by the departed individual.

**Lesson:** employment status, especially for **future-effective events**, is an input for time-based access orchestration. Process success must be confirmed in **target systems**, not solely from HRIS or IdP status.

## 13. Checklist for integrating employment status

| Check question | Indicator of readiness |
| --- | --- |
| Which source has authority to update employee status? | Data owner, approval workflow, and traceability |
| Where are contractors/partners managed? | Contract/sponsor source and dedicated expiration process |
| Are status values clearly defined? | Per-system mapping table and versioned documentation |
| Are status, event, and effective date distinguished? | Data and workflows support future-effective changes |
| Are Movers handled when status stays ACTIVE? | Tracking department/role/manager/project and recalculating access |
| Is account status separated from employment status? | Desired/observed records per system |
| Are unknown statuses, duplicates, delays, out-of-order handled? | Exception owner, versioning, idempotency, reconciliation |
| Is reopening security-locked accounts prevented? | Restriction precedence rules and reopening approvals |
| Are SCIM, tokens, sessions, local permissions checked? | Target checks, retries, and residual access reports |
| Can Leaver completion be proven? | Audit with effectiveAt, appliedAt, verifiedAt |
| Are rehire and multiple-employment policies in place? | Identity matching rules and fresh access provisioning |
| Are service accounts evaluated when owners leave? | Owner transfer, access review, and credential rotation |

## 14. Self-assessment questions

1. Why does employment status = ACTIVE not guarantee an account is allowed to sign in or still needs all granted permissions?
2. An employee moves from Support to Finance while employment status stays ACTIVE. Which fields and events must IAM monitor to detect the Mover?
3. What is the difference between HRIS employment status = TERMINATED and SCIM User.active = false?
4. If HRIS sends a termination notice one week early, which timestamps should IAM distinguish to avoid locking too early?
5. An ON_LEAVE value syncs from a new HRIS before mapping meaning is clear. What could happen if ON_LEAVE defaults to TERMINATED?
6. The IdP account is locked, yet a SaaS refresh token still works. Can offboarding be declared complete?
7. Someone is rehired into a new position. Why must all old roles and credentials not be automatically restored?
8. Why shouldn't HR-style employment status be set on a service account? What needs to happen when the service owner leaves?

## 15. Takeaways

**Employment status is a business attribute with a source, meaning, and effective time**, helping IAM recognize an individual's working relationship. To manage the identity lifecycle safely, organizations must combine this status with worker type, JML events, job attributes, verification sources, approvals, and access policies.

In the **Joiner–Mover–Leaver** model, HRIS and contract sources provide signals; IAM/IGA orchestrates granting or revoking permissions; **IdP/SSO** manages authentication and trust relationships; **SCIM/API** handles account updates; **RBAC/ABAC** decides permissions; and reconciliation and auditing verify actual state. Distinguishing **employment status**, **identity status**, **account status**, and **entitlements/sessions** helps reduce orphan accounts and residual access, especially when personnel change roles or leave the organization.
