# Start date in HR data sources: start date and IAM identity activation timing

In Identity and Access Management (**IAM**), **Start date** is HR data representing **the effective start date of an employment relationship, contract, or assignment** as defined by the authoritative data source. For new hires, this field is commonly used to prepare and activate access at the right time. However, **having a Start date does not mean a person has been verified, is eligible to begin work, or is permitted to access all systems**.

This lesson belongs to the **HR Data Sources** chapter of module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE**, examining how to use the Start date attribute across the **Joiner–Mover–Leaver (JML)** identity lifecycle: from record verification, pre-start account creation, controlled provisioning, updates upon role changes, to revocation when relationships cease to be valid. The material connects **HRIS**, **IdP**, **SSO**, **SCIM**, **RBAC/ABAC**, service accounts, audit trails, and controls against residual access.

After this lesson, learners can:

- Explain the business meaning of Start date, authoritative data sources, and easily confused date concepts.
- Distinguish **relationship start date**, **identity creation date**, **account provisioning date**, **activation time**, and **access grant time**.
- Choose consistent date/time and time zone representations to avoid activating prematurely or late.
- Design Start date handling for Joiners, Movers, schedule changes, rehires, and relationship-type transitions.
- Propose event-handling rules, reconciliation, auditing, and Start date data quality metrics.

## 1. What is Start date?

In an HRIS context, Start date generally answers: **"From which date does this employment relationship or work period take effect?"** This is a **business-originated attribute**, confirmed by HR or an authorized contract management source. It is not necessarily the date recruitment records were received, the contract signing date, the employee's first login day, or the account creation date.

For example:

- On **20/11**, HRIS records the hiring of An.
- **Start date = 01/12** is the date the contract and employment begin per the record.
- On **25/11**, the IAM system may prepare the IdP account, email, and equipment per policy.
- At **08:00 on 01/12** in the organization-defined time zone, IAM activates business permissions.

In this example, four timestamps carry different meanings. If IAM equates "record exists" with "started work," users may receive access too early.

### 1.1. Distinguishing date fields

| Field or milestone | Primary meaning | IAM impact |
| --- | --- | --- |
| **Start date** | Date the working relationship/stint takes effect per authoritative source. | Basis for identity and access activation rules. |
| **Hire date** | Hiring date defined by HR; sometimes matches Start date, sometimes holds separate historical meaning. | Never substitute for Start date without an agreed definition. |
| **Contract signed date** | Date contract was signed. | Does not automatically prove user gets access on signing day. |
| **Record created date** | When the record was created in HRIS. | May kick off account preparation, never activates by default. |
| **Onboarding date / orientation date** | Intake or training schedule; may precede Start date. | May require limited, separately approved preboarding access. |
| **Account provisioned at** | When the IdP/application account was created. | Account may exist in a pending or locked state. |
| **Account enabled at** | When an account is permitted to authenticate. | Must obey start-date and activation-condition policies. |
| **Entitlement effective at** | When a specific permission takes effect. | May differ from account enable time; sensitive access needs approval. |
| **End date / termination effective at** | Milestone ending the working relationship. | Drives access revocation in Leaver. |

**Design rule:** every system must agree on **which relationship**, **which date type**, **which time zone**, and **which conditions** make Start date reliable enough for automated activation.

## 2. Authoritative data sources for Start date

For an **Employee**, the HRIS is typically the **authoritative source** for Start date. For a **Contractor**, the source may be a vendor management system, contract system, or sponsor-confirmed data. For guests, partners, or non-human entities, determining validity can differ and employee Start date fields should not be applied mechanically.

A reliable Start date record must be accompanied by minimum identifying and contextual data:

| Related data | Why it is needed |
| --- | --- |
| **Stable person/subject ID** | Identifies the exact person/subject; avoids confusing people with matching names. |
| **Employee/engagement ID** | Identifies the exact work stint, especially during rehires or contract switches. |
| **Worker type** | Distinguishes Employee, Contractor, and groups needing different policies. |
| **Start date** | Start date of the corresponding relationship. |
| **Employment/engagement status** | Shows whether the record is confirmed, pending, canceled, or active. |
| **Source system and record version** | Verifies source and handles late/out-of-order events. |
| **Effective date/time, timezone policy** | Converts business date into technical activation timestamp. |
| **Department/job code/manager** | Computes initial access and identifies approvers. |
| **Event ID, event time, recorded time** | Traces changes and reasons for updates. |

Never use **email or full name** as the sole key to apply Start date. Emails can change or be reused, and two employees can share a name. Start date must bind to the exact **working relationship** of the exact **subject**.

### 2.1. Source of truth does not mean ready status

HRIS may send a record in **DRAFT**, **OFFER_ACCEPTED**, **PENDING_VERIFICATION**, or **CANCELLED** status. Status names vary by system, yet IAM workflows need a clear mapping table:

- **Approved and eligible record:** may prepare accounts and schedule activation.
- **Unverified or unapproved record:** do not auto-grant business access.
- **Record canceled before start date:** cancel activation schedules, disable prepared accounts, and reconcile leftover permissions.
- **Start date changed:** recalculate schedules and inspect already-activated accounts/permissions.

Start date is **an important condition**, yet must be evaluated alongside **record status, verification outcomes, authorization policy, and other controls**.

## 3. Representing Start date and time zones

A common bug is equating a **calendar date** with a **UTC instant**.

### 3.1. Date-only differs from timestamp

Suppose the HR source sends:

~~~json
{
  "subjectId": "person-1042",
  "employmentId": "EMP-5812",
  "startDate": "2026-12-01",
  "startDateType": "LOCAL_DATE",
  "businessTimeZone": "Asia/Ho_Chi_Minh",
  "status": "CONFIRMED"
}
~~~

`2026-12-01` is only a **calendar date**; it does not specify hour or time zone. If policy requires activation at **08:00 Vietnam time** on that day, the corresponding instant is **2026-12-01T08:00:00+07:00**, i.e., **2026-12-01T01:00:00Z**. This is an example technical rule, **not a default IAM mandate**.

Depending on the organization, permitted access time may be:

- Start of the business day at the employee's location.
- Start time of a confirmed work shift.
- A unified milestone in the corporate time zone.
- A dedicated effective timestamp supplied by the HR source.

**Do not assume Start date means 00:00 UTC.** Taking "01/12" and converting it mechanically as UTC can open access hours before or after the local work schedule.

### 3.2. Defining clear data fields

A design should normally separate:

| Example field | Logical type | Meaning |
| --- | --- | --- |
| **startDate** | LocalDate / ISO 8601 date string | Effective relationship date per source. |
| **businessTimeZone** | IANA time zone | Time zone used to interpret the calendar date. |
| **activationPolicy** | Business rule ID | Rule converting calendar date into activation instant. |
| **activationAt** | Instant with offset or UTC | Timestamp computed by the system for activation. |
| **sourceUpdatedAt** | Timestamp | When the source edited the record. |
| **lastReconciledAt** | Timestamp | When actual state was verified. |

IANA time zones such as **Asia/Ho_Chi_Minh** or **Europe/Berlin** handle historical time zone rules and daylight saving transitions where applicable. For dates falling on DST transitions, systems must define how to handle **non-existent** or **ambiguous** hours rather than picking arbitrarily.

For an Employee contracted in country A while working in country B, define **which relationship's time zone is authoritative**. Never infer it from the IP or device location of a currently logged-in user.

## 4. Start date in Joiner: prepare early, activate on time

### 4.1. Two key technical phases

In the Joiner lifecycle, IAM should distinguish:

1. **Pre-provisioning:** once a record is valid, the system can create the identity and accounts, preparing devices, email, and groups per policy. These accounts may **not permit sign-in yet** or have only pre-start scope.
2. **Activation:** once the permitted milestone arrives and mandatory checks pass, the system enables authentication and grants corresponding business access.

Example schedule:

| Milestone | Event | IAM action |
| --- | --- | --- |
| **20/11** | HRIS confirms employee Minh starts on 01/12. | Verify record, obtain stable ID, create onboarding request. |
| **25/11** | Policy permits preparing six days early. | Create IdP and app accounts in pending state; reconcile and fix errors. |
| **30/11** | HR changes start date to 05/12. | Cancel old schedule, recompute new schedule; do not activate on 01/12. |
| **05/12** | Relationship takes effect and conditions are satisfied. | Enable account, grant appropriate access, require MFA/secure recovery. |
| **05/12 post-activation** | Applications respond to provisioning. | Verify actual permissions, log evidence, and resolve drift. |

Note that **account preparation date** and **permitted access time** may differ; never set an account active merely because a SCIM connector succeeded in creating it.

### 4.2. A safe activation policy

Conceptually, conditions may be:

~~~text
eligibleForActivation(employee, now):
    return
        employee.identityVerified == true
        AND employee.engagementStatus == CONFIRMED
        AND employee.startDate is valid
        AND now >= activationAt(employee.startDate, approvedPolicy)
        AND employee.engagementCancelled == false
        AND employee.hasRequiredApprovals == true
~~~

This is **illustrative pseudocode**, not an IAM standard or universal policy. In production implementations, conditions must also account for HR rules, security, mandatory training, high-risk roles, or approved exceptions.

### 4.3. Access before Start date

Some organizations need new hires to complete forms, compliance training, or device checks before day one. If preboarding exists:

- Create a **separate access scope**, restricted to resources needed for preparation; never inherit full active-Employee access.
- Allow access only after the account recipient is verified via an appropriate channel.
- Define automatic expiration of preboarding permissions upon transitioning to Active, deferral, or hire cancellation.
- Record approval basis, permitted resources, and revocation outcomes of preboarding access.

**Never grant production access or sensitive data before Start date by default** just to make onboarding smoother.

## 5. Start date across HRIS, IGA, IdP, SSO, and SCIM

~~~mermaid
flowchart LR
    HR["HRIS<br/>Start date + record status"] -->|"Versioned events"| IGA["IGA / JML workflow"]
    IGA -->|"Verify + compute activationAt"| JOB["Scheduler"]
    JOB -->|"Due + re-check conditions"| IDP["IdP / Directory"]
    IDP -->|"SSO"| APP["Business applications"]
    JOB -->|"SCIM / API provision and activate"| APP
    HR --> AUD["Audit / reconciliation"]
    IGA --> AUD
    IDP --> AUD
    APP --> AUD
    AUD -->|"Errors / state drift"| IGA
~~~

Roles to delineate:

- **HRIS** emits authoritative Start date, date changes, relationship status, and record ID.
- **IGA/lifecycle workflow** matches identity, decides appropriate status, and computes provisioning plans.
- **Scheduler** schedules jobs, cancels stale schedules, re-evaluates records when due, and manages retries.
- **IdP** enables/locks accounts, enforces authentication and MFA policies.
- **SSO** supports centralized login; yet having an SSO account does not automatically mean the application applied the right permissions.
- **SCIM/API** creates, updates, or disables accounts/groups in target systems; for systems lacking support, use appropriate integrations or compensating procedures.
- **Audit/reconciliation** verifies changes across each system, catching prematurely activated accounts or unrevoked permissions.

In OIDC-based apps, opening access must rely on IdP and application policies; apps may retain local sessions or accounts, so **locking the IdP does not guarantee every access path ceased**. When a start date is canceled or pushed back, also handle any tokens/sessions already issued if the account had ever been activated.

## 6. Changing Start date: defer, bring forward, cancel, and correct

Start dates frequently shift before work actually begins due to paperwork, visas, equipment, project needs, or hiring decisions. An automated flow that only "creates an activation schedule" without supporting **schedule modification/cancellation** will easily open access at the wrong time.

### 6.1. Deferring the start date

**Example:** HRIS initially records 01/12, then changes it to 15/12.

The IAM system must:

1. Verify the date-change event came from an authoritative source with a valid record ID/version.
2. Cancel or invalidate the old activation schedule.
3. Recalculate **activationAt** per selected time zone/policy.
4. If the account already activated on the old date, re-evaluate and **lock/restrict access** if conditions are no longer met.
5. Record before/after dates, cause, modified tasks, and target system outcomes.

**Do not merely update Start date in the database and let the old schedule fire**. Scheduled tasks must re-verify record version and conditions right before execution.

### 6.2. Bringing the start date forward

**Example:** start date moves from 15/12 up to 05/12 when 05/12 has arrived or is hours away.

The system must prioritize schedule recalculation, completing verification/approvals, account provisioning, MFA checks, and reconciliation; if security prerequisites are unmet, record the delay reason rather than bypassing controls to "make the date."

### 6.3. Canceling a hire before the start date

A canceled Joiner is a **lifecycle event with revocation impact**, even though the person never actually started work. It requires:

- Canceling scheduled activations.
- Disabling pre-provisioned accounts in the IdP and applications, handling preboarding access.
- Revoking invitation links and issued credentials/tokens if any.
- Reconciling target accounts/permissions and preserving evidence per policy.

Never just delete the HRIS record and hope accounts vanish; applications may have already created independent accounts.

### 6.4. Historical corrections and late-arriving events

HRIS may send a data correction effective in the past. IAM must distinguish:

- **Retroactive effective update:** evaluate access consequences during the relevant window and adjust current state.
- **Late-arriving stale event:** never allow it to overwrite a newer Start date.
- **Duplicate event delivery:** never create multiple accounts, duplicate activation schedules, or duplicate grants.

Use **idempotent** processing based on event ID; rely on record versions/business timelines and conflict rules rather than comparing message receipt times alone.

## 7. Start date in Mover, rehires, and multiple relationships

### 7.1. Employee Start date vs. new role start date

An Employee may join the company on **01/03/2024** and transfer to another department starting **01/12/2026**. Never overwrite **organization hire/start date** with **new role effective date**.

| Attribute | Meaning | Example |
| --- | --- | --- |
| **Employment start date** | Start date of the employment relationship. | 2024-03-01 |
| **Role assignment start date** | Effective date of current duties/role. | 2026-12-01 |
| **Project assignment start date** | Start date joining a project. | 2026-11-25 |
| **Entitlement start date** | Date an app permission is allowed to take effect. | 2026-12-01 |

In **Mover**, policy must know which date governs **granting new permissions** and which enforces **revoking old permissions**. If old-role permissions stay indefinitely after the new role begins, the Employee faces *privilege creep*.

### 7.2. Rehire

When a former worker is rehired, there may exist:

- One stable **Person ID** representing the same human.
- Two **employment/engagement IDs** corresponding to the two relationship stints.
- Two different Start dates and independent provisioning decisions.

For example, Hoa worked from 2023 to 2025 and is rehired starting 10/12/2026. IAM must verify both records belong to the same person while **not automatically restoring** all old permissions/accounts. Current access must be computed from the role, status, and approvals of the **new stint**. Old accounts may be reused per policy, provided old sessions, credentials, and residual rights are controlled.

### 7.3. Employee becoming Contractor or vice versa

Someone may end a service contract on 30/11 and become an Employee starting 01/12. These two relationships may have different authoritative sources and permission sets. Avoid equating the new relationship's Start date with **unconditional continuation** of the old relationship:

1. Verify the real person and link engagements with proper basis.
2. Clearly identify which relationship ends, which begins, and effective timestamps.
3. Revoke permissions belonging to the old relationship type, then grant new permissions per policy.
4. Reconcile applications to prevent two accounts/groups remaining active unintentionally.

## 8. Start date and RBAC/ABAC authorization

A valid Start date is a **temporal condition**; specific permissions still depend on roles, attributes, and approvals.

### 8.1. RBAC

With **Role-Based Access Control (RBAC)**, Employees may receive roles like **support-agent**, **finance-analyst**, or **developer-basic** once work-start conditions are met.

Example:

~~~text
HRIS: workerType = EMPLOYEE
      engagementStatus = CONFIRMED
      startDate = 2026-12-01
      jobCode = SUPPORT_AGENT

At approved activation time:
    => Enable IdP account
    => Assign IAM role: support-agent
    => Provision approved application entitlements
~~~

Do not apply default roles immediately when the record is created if the permitted time has not arrived.

### 8.2. ABAC

**Attribute-Based Access Control (ABAC)** can use relationship status and time in access conditions. Conceptual rule example:

~~~text
ALLOW if
    subject.workerType == "EMPLOYEE"
    AND subject.engagementStatus == "ACTIVE"
    AND request.time >= subject.approvedActivationAt
    AND subject.departmentId == resource.ownerDepartment
    AND action == "read"
~~~

This is an **illustrative pattern**, not standard syntax supported by all ABAC tools. In real deployments, control attribute trustworthiness and freshness. If Start date shifts while an application's attribute cache remains stale, logically sound policies can still make wrong decisions using old data.

**Privileged access**, sensitive data, or out-of-role access typically require heightened approval and separate effective timestamps rather than relying solely on Employee Start date.

## 9. Event-handling and activation-scheduling pattern

Suppose HRIS emits a start-date confirmation event:

~~~json
{
  "eventId": "hr-evt-9344",
  "eventType": "ENGAGEMENT_START_DATE_UPDATED",
  "subjectId": "person-1042",
  "engagementId": "EMP-5812",
  "workerType": "EMPLOYEE",
  "startDate": "2026-12-05",
  "businessTimeZone": "Asia/Ho_Chi_Minh",
  "engagementStatus": "CONFIRMED",
  "recordVersion": 12,
  "occurredAt": "2026-11-30T03:00:00Z",
  "sourceSystem": "HRIS"
}
~~~

A processing flow guarding against schedule edits and late events:

~~~text
onHrisEvent(event):
    validateTrustedSourceAndSchema(event)
    if alreadyProcessed(event.eventId): return

    engagement = resolveByStableEngagementId(event.engagementId)
    if engagement is ambiguous:
        createManualReview(event)
        return

    if event.recordVersion < engagement.latestVersion:
        ignoreStaleEvent(event)
        return

    saveAuthorizedEngagementState(event)
    invalidatePreviousActivationSchedule(engagement.id)

    if event.engagementStatus == "CANCELLED":
        deprovisionPreHireAccountsAndPrivileges(engagement)
        reconcileTargetSystems(engagement)
        return

    if not engagement.identityVerified:
        placeOnHoldForVerification(engagement)
        return

    when = calculateActivationInstant(
        event.startDate,
        event.businessTimeZone,
        approvedActivationPolicy
    )
    scheduleActivation(engagement.id, event.recordVersion, when)

onActivationDue(engagementId, scheduledVersion):
    engagement = reloadFromAuthoritativeSource(engagementId)
    if engagement.version != scheduledVersion: return
    if not allActivationConditionsSatisfied(engagement): return

    provisionOrEnableRequiredAccounts(engagement)
    provisionApprovedEntitlements(engagement)
    verifyActualTargetState(engagement)
    recordAuditEvidence(engagement)
~~~

This is pseudocode explaining the design and omits full operational details. Production systems need message authentication, transient error handling, retry counts, partial transactions, overdue task monitoring, and fallback procedures when source systems are temporarily unreachable.

**Decision point:** due jobs must **reload current valid data and verify version**, rather than relying solely on the Start date captured when the schedule was created. That prevents old schedules from activating erroneously after start dates change or cancel.

## 10. Error-prone scenarios

| Scenario | Risk | Control |
| --- | --- | --- |
| Start date is a local date yet parsed as UTC. | Activates hours too early or too late. | Specify date type, time zone, and instant-conversion policy clearly. |
| Record created before Start date auto-activates immediately. | Employee holds production access before valid date. | Separate pre-provision from activation; check status and approvals. |
| Start date deferred yet old schedule still runs. | Opens access despite postponed onboarding. | Cancel/invalidate old schedules; verify source version at runtime. |
| Hire canceled yet provisioned accounts remain. | Orphan accounts and active preboarding access. | Disable, revoke, and reconcile each application. |
| HRIS events arrive out of order. | Newer Start date overwritten by stale data. | Process idempotently using version/effective time. |
| HRIS shows valid Start date without verifying real person. | Activates wrong identity. | Require verification, stable IDs, duplicate checks. |
| Rehired employee has old permissions restored. | Holds permissions unsuitable for new role. | Create verified new relationship, recompute access. |
| App supports SSO yet keeps local accounts. | Residual access when schedule cancels. | Inventory, SCIM/API, and target account/session/token reconciliation. |
| Effective date edited retroactively in the past. | Wrong access history, hard to determine invalid window. | Retain edit history, assess impact, and reconcile current state. |

## 11. Auditing Start date: proving why an account was activated

To explain when an Employee became allowed to access systems, IAM should trace the **chain of decisions and outcomes**, not just the current Start date value.

### Evidence to preserve

1. **Source info:** HRIS/authoritative source, subject/engagement ID, old and new Start dates, relationship status, record version.
2. **Time context:** time zone used for calculation, activation policy, and technical timestamp **activationAt**.
3. **Verification conditions:** whether identity was verified, confirming source, and required approval status.
4. **Orchestration schedule:** created schedules, canceled schedules, change reason, and data version used by the job.
5. **Execution commands:** request IDs for account creation, IdP enable/disable, SCIM/API access grant/revoke.
6. **Target state:** confirmation of whether accounts are actually enabled, which permissions were granted, and reconciliation outcomes.
7. **Exceptions:** early access requests, authorized approver, expiration, and handling outcomes.

Example event sequence:

~~~text
2026-11-20  HRIS: Start date = 2026-12-01, status CONFIRMED
2026-11-21  IGA: identity verified; activation scheduled
2026-11-25  IdP: account provisioned, disabled pending start
2026-11-30  HRIS: Start date changed to 2026-12-05
2026-11-30  IGA: old schedule invalidated; new schedule created
2026-12-05  IGA: source and approvals revalidated
2026-12-05  IdP: account enabled; app role assigned
2026-12-05  Reconciliation: target access verified
~~~

Timestamps above are illustrative only; for investigations, record **exact timestamps with time zones**. A good trail answers why the account was created before the start date, why login was blocked, who changed Start date, and why activation occurred on the new date.

### Data protection and integrity

Start date and employment status are HR data and must be handled per access controls and personal data protection policies. Logs should keep sufficient IDs, timestamps, and change reasons without copying entire personnel files or authentication secrets like passwords, tokens, or OTP codes.

Restrict who can edit/delete history, standardize timestamps, store reconcilable records, and monitor missing logs. Immutable log stores protect evidence yet do not guarantee HRIS entered the right date; source verification and correction processes are still required.

## 12. Measuring Start date data quality and IAM effectiveness

| Metric | Suggested measurement | Operational goal |
| --- | --- | --- |
| **Valid Start date rate** | Records with valid date format, source, timezone/rule ÷ in-scope records. | Catch data defects before automation runs. |
| **On-time activation rate** | Joiners with verified actual access within target window ÷ total eligible Joiners. | Ensure readiness for work. |
| **Accounts activated before allowed milestone** | Count cases where accounts/entitlements took effect early outside approved exceptions. | Detect premature access risk. |
| **Fully processed Start date edits** | Start date changes with updated schedules and verified reconciliation ÷ total valid changes. | Prevent stale activation schedules and wrong permissions. |
| **Lead time for moved-up start dates** | Interval from receiving edit until access is ready per policy. | Identify provisioning pipeline latency. |
| **Canceled Joiners with active accounts** | Accounts/sessions/permissions remaining valid after cancellation and SLA window. | Measure residual access. |
| **Reconciled target system rate** | Systems with verified account/permission state ÷ total systems requiring checks. | Verify outcomes instead of command-sent logs alone. |

Each organization must set thresholds according to system sensitivity, operational agreements, and HR policies. When reporting rates, disclose system scope and how approved exceptions are handled.

## 13. Case study exercise

**Context:** a company has three records on 28/11:

| Record | HRIS data | Current IAM state |
| --- | --- | --- |
| **A – New employee** | Start date 05/12, CONFIRMED, verified. | IdP account created, locked pending start date. |
| **B – Deferred employee** | Start date changed from 01/12 to 15/12, CONFIRMED. | 01/12 activation schedule still exists. |
| **C – Canceled hire** | Start date 01/12, status CANCELLED. | Preboarding application account is active. |

**Analysis:**

- **A:** pending state aligns with pre-provision mechanisms. Ensure permissions and activation time are computed per time zone/policy, then verify when due.
- **B:** invalidate the 01/12 schedule, schedule 15/12, check whether any account or permission opened too early, and record date-change history.
- **C:** cancel activation schedules, lock/revoke the preboarding account and related access paths; then verify state at the target app.

**Follow-up question:** If B's change event to 15/12 arrives *after* the 01/12 schedule already activated the account, what must the system do? Verify the edit time and source, evaluate already-effective permissions, lock/restrict access once eligibility no longer holds, handle active sessions/tokens, and record the window of potential improper access. Updating a single Start date row in HRIS is insufficient.

## 14. Checklist for implementing Start date in HR data sources

1. Have we agreed on **which relationship's start date** Start date represents, from which authoritative source, paired with stable HR/engagement IDs?
2. Have we distinguished **calendar date**, **UTC instant**, **business time zone**, **account creation date**, and **permission activation date**?
3. Are Joiners verified, approved, and status-checked before activation?
4. Is **pre-provisioning** separated from **login/business permissions**, limiting access before Start date?
5. When Start date is deferred, brought forward, or canceled, does the system cancel old schedules, handle already-activated accounts, and update actual permissions?
6. Do due jobs reload valid data versions, guard against duplicate/stale events, and include retries/error monitoring?
7. Do Movers and rehires use the exact Start date of the role/work stint, avoiding restoring old permissions outside policy?
8. Is traceability maintained from HRIS through IGA, IdP, SCIM/API, applications, sessions/tokens, and reconciliation results?
9. Can prematurely activated accounts, active accounts for canceled hires, and residual access be detected?

**Key takeaway:** **Start date is a business timing signal from HR data sources, not a standalone provisioning command.** IAM must bind this field to the right identity and working relationship, clarify time zones and effective policies, verify prerequisites before activation, handle all date changes, and verify outcomes at the IdP/applications. Getting this right prepares Joiners on time, prevents excess permissions on Movers/rehires, and curtails residual accounts when schedules shift or cancel.
