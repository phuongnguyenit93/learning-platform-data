# Manager Change in the Mover Lifecycle: Updating Reporting Lines and IAM Access Control

In **Identity and Access Management (IAM)**, an employee may switch to reporting to a different manager while retaining the same employment contract, login account, and even job title. Nevertheless, the **manager** (direct supervisor) field frequently influences access request approval routing, access review accountability, employee data scopes a manager may view, and delegation workflows. If IAM merely changes the manager's name in a profile without inspecting related impacts, the previous manager may continue approving requests or viewing data no longer under their responsibility.

This lesson belongs to the **Mover lifecycle** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, covering the **Joiner–Mover–Leaver (JML)** identity lifecycle: verifying users, creating accounts, granting access, updating on role changes, and revoking access. The direct topic is **manager change** during the *Mover* stage; related components include HR data sources (**HRIS**), **IdP**, **SSO**, **SCIM**, **RBAC/ABAC** policies, service accounts, audit trails, and residual access controls.

After this lesson, learners will be able to:

- Explain what a manager change signifies and distinguish it from department transfers, title changes, or permission-granting role changes.
- Model the **employee → manager** relationship using stable identifiers, authoritative sources, and effective timestamps.
- Design the processing flow for a manager change event from HRIS through IAM/IGA, IdP, and SCIM applications.
- Assess impacts on **approvals**, **direct-report data viewing**, **access reviews**, and pre-existing delegations.
- Handle exceptions such as a manager lacking an account, acting managers, terminations, future-dated changes, out-of-order data, or invalid management cycles.
- Establish result verification steps, auditing, and metrics to prevent unintended persistence of old permissions.

## 1. What Is a Manager Change in IAM?

**Manager change** is an event where an authoritative source confirms that a subject (typically an Employee or Contractor) begins reporting to a different person or management position at a specified time. For example, employee An previously reported to Mai, and effective 01/12 switches to reporting to Binh.

This is a form of **Mover** because the identity's relationships and attributes are changing. However, changing managers **does not automatically imply**:

- The employee transferred departments or changed job titles.
- The employee must receive a new IdP account.
- The new manager is automatically granted all permissions over their subordinate's accounts and data.
- Past approvals must be canceled or re-approved in every case.
- The previous manager has all of their permissions revoked; normally only permissions arising from the **ended management relationship** need revocation, per policy.

A well-designed IAM system must separate **HR personnel info** from **access decisions**: `managerSubjectId` only expresses a verified link; permissions and responsibilities are computed separately from active policies.

### Distinguishing Related Concepts

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Direct manager / line manager** | Who is directly responsible for managing the employee per HR source? | An → Binh. |
| **Functional/project manager** | Who manages domain expertise or a specific project? | An still works on a project led by Mai. |
| **Approver** | Who has authority to approve a specific type of request? | Direct manager approves baseline access; data owner approves sensitive access. |
| **Role owner / application owner** | Who administers or owns a role/application? | Owner of the accounting app. |
| **IAM role** | Permission set granted to a user under RBAC. | `finance-reader`. |
| **Access reviewer** | Who is accountable for certifying whether access remains necessary? | Binh reviews An's access in the new cycle. |
| **Delegate** | Who is delegated to act on someone's behalf within a defined scope and duration? | A team lead delegated by Binh to approve while Binh is on leave. |

These roles may be held by the same individual, yet **must not automatically be treated as identical**. For instance, HRIS changing An's direct manager from Mai to Binh does not necessarily make Binh the owner of every system An uses.

## 2. Why Must IAM Process a Manager Change?

The manager relationship commonly participates in multiple workflows:

| System / Business Process | Potential Impact | Control Point |
| --- | --- | --- |
| **HRIS / org chart** | Updates reporting lines and accountable persons. | Accurate source data; no self-managing managers. |
| **IGA / access requests** | Routes approvals for new requests or reassigns pending requests. | Rules on who may approve and when changes take effect. |
| **Access recertification** | Changes the reviewer of employee permissions. | Transfers review ownership properly while preserving history. |
| **IdP / Directory** | Updates manager, org attributes, or relevant dynamic groups. | Do not turn new attributes into excessive privileges. |
| **SaaS apps via SCIM** | Syncs manager relationship for supported applications. | Map the manager's ID at the target accurately; track errors and read back. |
| **SSO / OIDC / SAML** | Apps may consume manager claims or organizational data. | Watch for tokens and sessions holding stale values. |
| **RBAC / ABAC** | Permissions tied to direct reports, department scope, or management level may change. | Recompute effective access; remove rights derived from the old relationship. |
| **Service accounts / owners** | Managers may join approval paths for owners or confirm accountability. | Service ownership is a separate relationship needing clear transfer rules. |

**Risk example:** an HR app lets managers view profiles of direct reports. After An moves to Binh, the app retains the old relationship and Mai keeps viewing An's profile. The IdP might have updated the manager correctly, yet **permissions in the target app were not adjusted**; this is residual access that reconciliation must detect.

## 3. Data Model for the Manager Relationship

### 3.1. Identifying the Manager Correctly

Do not store manager relationships using **full name**, **email**, or **username** as the primary key, because they can collide, change, or be recycled. Instead, store a stable reference to the manager's identity, combined with a source ID sufficient for verification.

An illustrative internal record:

~~~json
{
  "subjectId": "person-1420",
  "engagementId": "EMP-6104",
  "workerType": "EMPLOYEE",
  "departmentId": "OPERATIONS",
  "jobCode": "ANALYST",
  "managerSubjectId": "person-2088",
  "managerSourceRecordId": "HR-MGR-772",
  "managerRelationshipEffectiveAt": "2026-12-01T08:00:00+07:00",
  "managerRelationshipVersion": 16,
  "sourceSystem": "HRIS"
}
~~~

In this model, `subjectId` denotes An's identity, `managerSubjectId` denotes Binh's identity, and `managerSourceRecordId` traces back to the manager relationship/ID provided by HRIS. Field names are an **example model**, not mandatory field names in any IAM standard.

**One person can have multiple work engagements** (Employee, Contractor, concurrent positions). Clarify whether the manager field applies to the **person** or which **engagement**; when two concurrent engagements have different managers, a model with a single `managerSubjectId` for the entire person may be insufficient.

### 3.2. Relationship Components to Record

| Component | Purpose |
| --- | --- |
| **Subject ID** | Whose reporting line is changing. |
| **Engagement / position ID** | Which employment relationship or position is affected. |
| **Previous manager ID** | Basis for checking handover and revoking old permissions. |
| **New manager ID** | Verified new manager. |
| **Effective at / effective date** | When the new relationship takes effect under business rules. |
| **Source system, event ID, record version** | Controls trusted, duplicate, or out-of-order events. |
| **Relationship type** | Distinguishes direct manager, project manager, temporary approver. |
| **Approval/exception reference** | Tracks sensitive or out-of-band changes. |

Across different systems, "manager" may represent a **person** or a **management position**. If HRIS manages by position ID, IAM must resolve that position to the person currently occupying it at the effective time; never assume a position always maps to a fixed individual.

### 3.3. Data Constraints and Organizational Graph

Management relationships can be modeled as a directed graph:

~~~mermaid
flowchart TD
    CEO["Director: Lan"] --> M1["Manager: Mai"]
    CEO --> M2["Manager: Binh"]
    M1 -. "Before 01/12" .-> E["Employee: An"]
    M2 == "From 01/12" ==> E
~~~

Perform at minimum these checks:

1. **Manager exists and is verified:** manager ID resolves to a valid subject or position.
2. **No self-management:** `subjectId != managerSubjectId` unless a schema specifically dedicated to edge cases explicitly specifies otherwise.
3. **No policy-violating cycles:** An → Binh → An is an invalid direct reporting cycle in standard hierarchical structures.
4. **Appropriate manager status:** the manager is not terminated or lacking authority, except temporary relationships permitted by policy.
5. **Valid organizational scope:** if policy restricts cross-entity/cross-unit management, require approval or an exception.
6. **Accurate timing:** use the relationship effective at the decision time, rather than blindly picking the "latest submitted" version.

For **matrix** or **multi-line management**, maintain distinct relationship types, each bound to its own approval/access rules. Never force a project manager into the direct manager slot just because a target app only supports a single `manager` field.

## 4. Authoritative Sources and Mover Processing Chain

For employees, **HRIS is typically the authoritative source** for direct managers. For contractors, the source may be a contract management system or sponsor. For approval delegations, the source may be a workflow system owned by identity governance. **Do not conflate update authority across all relationship types.**

~~~mermaid
flowchart LR
    HR["HRIS<br/>Manager change + effective time"] -->|"Versioned event"| IGA["IGA / Lifecycle workflow"]
    IGA -->|"Verify identity, relationship,<br/>policy, and effective schedule"| DEC["Impact assessment"]
    DEC -->|"Manager attribute"| IDP["IdP / Directory"]
    DEC -->|"SCIM / API"| APPS["Target apps"]
    DEC -->|"Update approval routing"| FLOW["Workflow + recertification"]
    DEC -->|"Recalculate permissions"| PAM["RBAC / ABAC / PAM"]
    IDP --> AUD["Audit + reconciliation"]
    APPS --> AUD
    FLOW --> AUD
    PAM --> AUD
    AUD -->|"Errors/drift"| IGA
~~~

Recommended workflow:

1. **Intake:** authenticate event source, record ID, relationship type, old/new manager, effective date, and record version.
2. **Resolve identities:** map employee and source manager IDs to canonical identities; verify manager exists, is the right person, and is eligible at the effective time.
3. **Check constraints:** detect cycles, self-management, duplicate links, relationship conflicts, or missing data.
4. **Schedule effective time:** if future-dated, store pending state and stage tasks without applying permissions prematurely.
5. **Assess impact:** identify affected approval workflows, manager permissions, data scopes, access reviews, and related groups/rights.
6. **Apply changes under control:** update IdP/directory, sync applications, transfer required responsibilities, grant/revoke permissions per policy.
7. **Verify:** read back manager and entitlements at target systems; review pending approval requests and check whether old permissions remain active.
8. **Store evidence:** link HRIS event → decision → command → per-system result; open owned exceptions where incomplete.

**The goal of the process is not just "the manager field changed" but "all manager-dependent permissions and responsibilities are handled consistently."**

## 5. Effective Rules and Timely Updates

### 5.1. Business Dates Differ from Technical Timestamps

HRIS may send `effectiveDate=2026-12-01`. This is a **calendar date**, requiring rules to determine the execution instant in multi-timezone environments. For example, if policy mandates applying at **08:00 on 01/12 Asia/Ho_Chi_Minh**, the corresponding instant is **2026-12-01T01:00:00Z**. Never assume every business date equals 00:00 UTC.

Record:

- Relationship effective date confirmed by HRIS.
- Timezone or rule converting the date to an instant.
- Timestamps when source emitted, IAM received, and processing began.
- Timestamps when target systems actually confirmed updates.

For applications making access decisions based on organizational data, define **how the transition period is handled** to prevent early grants and missed revocations.

### 5.2. Early, Late, Duplicate, or Amended Events

| Case | Consequence of Naive Handling | Control |
| --- | --- | --- |
| Manager change effective next week. | New manager views data before handover date. | Store pending version; apply access at effective time. |
| Effective date postponed. | Old schedule updates manager and permissions too early. | Cancel/invalidate old schedule; re-check version at execution time. |
| Newer event arrives before older event. | Stale record overwrites new manager. | Use version/effective sequence; guard against stale events. |
| Same event sent repeatedly. | Duplicate tasks/approvals, multiple grants. | Idempotent processing by event ID and business key. |
| HRIS amends historical info. | Audit of past approvals becomes confusing. | Retain before/after history and evaluate current-time impact. |
| Manager change canceled after execution. | Old/new permissions become inconsistent. | Recalculate from authoritative source; revoke out-of-policy permissions. |

For **late historical events**, beyond updating current state, it may be necessary to check who approved requests or accessed data during the period when the new relationship should already have been active.

## 6. Syncing the Manager Attribute via IdP and SCIM

### 6.1. IdP / Directory

The IdP may store `managerId`, directory manager, or a custom attribute. On change, update using a **stable identifier**, respecting system schema and write permissions. If groups or rights are dynamically computed from manager, re-evaluate them rather than just changing a display string.

Applications using SSO (OIDC/SAML) may receive the management relationship via claims, yet previously issued claims can persist inside **unexpired sessions or tokens**. Editing an attribute in the IdP does not strip old values from already-issued tokens. For sensitive access decisions, use measures such as checking current state, tuning token lifetimes, re-authentication, or session invalidation where supported.

### 6.2. SCIM Enterprise User Extension

SCIM standardizes user/group management between identity providers and applications. In SCIM 2.0's **Enterprise User extension**, the `manager` attribute may carry `value`, `$ref`, and `displayName`.

Example **conceptual representation** in a SCIM User resource:

~~~json
{
  "schemas": [
    "urn:ietf:params:scim:schemas:core:2.0:User",
    "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User"
  ],
  "userName": "an@example.test",
  "active": true,
  "urn:ietf:params:scim:schemas:extension:enterprise:2.0:User": {
    "department": "OPERATIONS",
    "manager": {
      "value": "scim-manager-id-2088",
      "displayName": "Binh"
    }
  }
}
~~~

Here, `manager.value` represents the **manager's resource ID at the target SCIM service provider itself**, not automatically the HRIS code or internal `subjectId`. `displayName` is for display only and may change; never use it as a linking key. When using `$ref`, supply a valid reference to a manager resource supported by the provider.

Depending on the application, the manager field may be unsupported, read-only, or governed separately. Inspect provider schema/capabilities and integration contracts; **SCIM does not guarantee all applications support every attribute**.

### 6.3. Manager Lacks an Account in the Target Application

If An has an account in the ERP system while Binh does not, you cannot arbitrarily write an internal ID into `manager.value` and treat it as valid.

Appropriate procedure:

1. Check if the ERP requires `manager` to be an existing SCIM User.
2. If yes, correlate or provision the manager account under least privilege, avoiding creating accounts merely to receive unneeded permissions.
3. If the provider supports temporarily blank manager state, place in a dependency queue and process once a valid link exists.
4. If uncompletable, create an owned exception; never assign a wrong manager or silently ignore.
5. Read back the attribute in the target app and evaluate affected approval flows.

### 6.4. Distinguishing HRIS Manager from Account Manager

One application may treat the manager field purely as displayed HR info, whereas another uses it to allow viewing employee data. Maintain an **attribute → behavior → in-app permission** map. Updating a data field does not prove rights were granted/revoked accurately, and an HTTP success response does not prove old tokens or sessions have been invalidated.

## 7. Approval Routing Changes and Pending Requests

This is often the hardest impact because manager changes occur while workflows are already in flight.

### 7.1. New Requests

For access requests initiated **after the effective time**, the workflow should resolve the approver from the latest **active** manager relationship alongside approval policy. If sensitive access requires application owner, security, or two-tier approval, changing managers must not bypass those steps.

### 7.2. Pending Requests

Suppose An submits a request on 28/11 to access a sensitive report; it awaits Mai's approval. On 01/12, An switches to reporting to Binh. Several valid policies exist:

| Strategy | When to Apply | Risks and Controls |
| --- | --- | --- |
| **Transfer to new manager** | Policy requires current approver at decision time. | Update recipient, notify clearly, and block Mai from approving after losing authority. |
| **Keep designated manager** | Process is designed to keep the accountable person from initiation, with clear governance basis. | Ensure the old manager is still allowed to approve this request type and has a valid deadline. |
| **Cancel and require resubmission** | Role context, risk level, or unit changed substantially. | Explain reason, retain history, avoid unnecessary disruption. |
| **Route to exception queue** | Conflicting relationships, new manager ineligible, or missing data. | Assign owner and SLA; do not auto-approve. |

There is no single universal strategy for every workflow. What matters is **pre-defined policy**, storing assignment/approval history, and handling consistently with risk level.

### 7.3. Preventing Approvals Using Stale Data

A request might sit open in Mai's UI before the manager changes. If Mai clicks "Approve" after losing authority, the system must **re-verify approval authority at execution time**, not merely trust the previously rendered approver name. Use workflow versioning, request state, and atomic updates so one request cannot be approved by two people concurrently or applied twice.

Approvals **validly completed before the manager change effective time** do not automatically become void. Even so, permissions granted from that approval must still be reviewed if An's duties or scope change.

### 7.4. Periodic Access Reviews

During **access recertification**, managers may be tasked with confirming whether subordinates' permissions remain needed. When managers change:

- New review campaigns must pick accountable reviewers per active relationships.
- Pending items must follow approved transfer or retention rules.
- Prior decisions must retain actor, timestamp, and approval status.
- If a substitute or delegate exists, enforce deadlines, scope, and corresponding evidence.

Do not skip pending review items just because a manager's direct-report list changed.

## 8. Access Impact: RBAC, ABAC, and Direct-Report Scope

### 8.1. Do Not Grant Permissions Simply Because the Manager Attribute Changed

Under **RBAC**, permissions are typically bound to IAM roles. An changing managers while keeping the same job may not alter An's permission groups. However, some applications give managers a **people-manager** role, direct-report viewing rights, or content approval rights; in that case, **Mai's and Binh's** permissions may need to change.

Under **ABAC**, a decision may evaluate the relationship between requester and data subject:

~~~text
ALLOW view_direct_report_profile if
    subject.lifecycleState == "ACTIVE"
    AND subject.hasCapability("view_direct_report_profile")
    AND resource.employee.managerSubjectId == subject.subjectId
    AND resource.classification <= subject.approvedScope
~~~

This is **illustrative policy pseudocode**. Not every manager can view all subordinate records; access depends on data classification, legal rules, roles, purpose, and approvals.

### 8.2. Computing Before/After Permission Deltas

When An moves from Mai to Binh:

| Subject | What May Change | Post-Update Check |
| --- | --- | --- |
| **An** | Access approver, notification path, or manager-dependent policies; job permissions may stay unchanged. | Not over-provisioned due to misinterpreting the event. |
| **Mai** | Loses management scope over An and viewing rights to An's data if derived solely from that relationship. | Can no longer view resources reserved for An's current manager. |
| **Binh** | Receives responsibility/ability to view An's data per policy and receives new approvals. | Holds only approved-scope rights; does not inherit An's admin rights. |
| **Delegates / backup approvers** | Related delegations may need amendment/cancellation/retention per rules. | No invalid residual delegations remain. |

If permissions are granted via **static groups** (e.g., `direct-reports-of-Mai`), update membership. If permissions are computed **dynamically** from manager relationships in a policy engine, ensure attributes are updated and caches/tokens do not retain stale relationships beyond allowed thresholds.

### 8.3. Separation of Duties and Privileges

Do not allow a manager to self-approve their own administrative privileges or conflicting rights if SoD policy forbids it. If Binh becomes An's approver while Binh is also the requester or beneficiary of the change, an alternate approval path is required.

For **PAM** permissions, administrative accounts and temporary privileges must follow dedicated mechanisms. A direct manager relationship does not automatically permit borrowing a subordinate's privileged account, viewing secrets, or disabling someone else's MFA.

## 9. Important Exceptions

### 9.1. Manager Resigns or Loses Validity on the Same Day

If the new manager is about to leave or is already locked, IAM must check **effective status at the transition time**. An acting manager per HRIS or an approved backup approver path may be needed. Never use a terminated manager to automatically approve new permissions.

### 9.2. Acting Managers and Delegation Rights

A team lead assigned to cover for two weeks may only need scoped/time-bound approval rights without overwriting the official direct manager in HRIS. Model separately:

- **Direct manager:** long-term or official relationship confirmed by HRIS.
- **Acting manager:** temporary management duty with start/end dates.
- **Delegated approver:** permission to approve certain request types under an active delegation.

Upon expiration, auto-revoke delegation and verify old permissions ceased; retain history to account for valid decisions made during the delegation period.

### 9.3. Unassigned Manager or Corrupt Data

`managerId=null` can mean a vacant manager slot, a deleted relationship, or unavailable data, depending on the data contract. Distinguish **field absent in PATCH**, **explicit null value**, and **non-existent ID**. For relationships critical to resolving approvers, route requests to an owned queue per policy instead of falling back to the old manager or auto-approving.

### 9.4. Legal Entity Transfer or Cross-Unit Management

When an employee switches to a manager in a different legal entity or department, certain data may be restricted by legal or contractual boundaries. Check policies on access scope and approval authority; do not assume a new manager automatically has rights to view all HR data from the previous unit.

### 9.5. One Person with Multiple Managers

Matrix management may involve a direct manager, project manager, and dotted-line manager. Depending on the app, only one relationship may sync via the SCIM manager field; others need specialized schemas or services. Decide **which relationship governs which approval type**, avoiding overloading a single attribute for every purpose.

### 9.6. Service Accounts Whose Owners Relate to a Manager

An Employee changing managers does not automatically change service account ownership. If operational workflows require a manager to approve access for a service account owned by the Employee, update the approval path and review permissions per policy. **Workload** identities must have clear application/team owners; do not confuse the owner's manager with the technical subject accessing systems.

## 10. Example Manager Change Event Processing

An illustrative message from HRIS:

~~~json
{
  "eventId": "hr-manager-20261130-052",
  "eventType": "MANAGER_CHANGED",
  "sourceSystem": "HRIS",
  "recordVersion": 16,
  "subjectSourceId": "EMP-6104",
  "previousManagerSourceId": "EMP-4021",
  "newManagerSourceId": "EMP-7720",
  "relationshipType": "DIRECT_MANAGER",
  "effectiveAt": "2026-12-01T08:00:00+07:00",
  "occurredAt": "2026-11-30T03:12:00Z"
}
~~~

A conceptual processing flow:

~~~text
onTrustedManagerChange(event):
    verifyTrustedSourceAndSchema(event)
    if alreadyProcessed(event.eventId): return

    employee = resolveEmployee(event.subjectSourceId)
    newManager = resolveEmployee(event.newManagerSourceId)
    if employee is ambiguous or newManager is ambiguous:
        raiseManualVerificationCase(event)
        return

    if isStale(event.recordVersion, employee.managerRelationVersion):
        recordIgnoredStaleEvent(event)
        return

    if selfOrCycleOrUnauthorizedRelation(employee, newManager, event):
        quarantineWithReason(event)
        return

    saveScheduledRelationVersion(event, employee, newManager)
    invalidateSupersededSchedules(employee, "DIRECT_MANAGER")
    scheduleEffectiveChange(event.effectiveAt, event.recordVersion)

onManagerChangeDue(subjectId, scheduledVersion):
    relation = reloadAuthoritativeEffectiveRelation(subjectId)
    if relation.version != scheduledVersion: return
    if not allRelationConditionsSatisfied(relation):
        openExceptionAndHoldDependentActions(relation)
        return

    before = captureRelevantApproversAndEntitlements(relation.subject)
    updateCanonicalManagerRelation(relation)
    synchronizeIdpAndSupportedTargetApps(relation)
    recalculateAffectedPermissionsAndApproverRoutes(relation, before)
    enforcePolicyApprovalsAndApplyChanges()
    verifyManagerAttributesApprovalRoutesAndAccess(relation)
    recordPerTargetOutcomesAndOpenFailures(relation)
~~~

This is pseudocode to explain the flow, not complete code. Production implementations require per-app deduplication, event ordering rules, partial failure handling, access and workflow handover policies, safe retries, and slow-task controls. **One successful update step does not prove all dependent steps finished.**

### 10.1. Safety When Updating Multiple Systems

HRIS, IGA, IdP, and SaaS typically **do not share a single atomic transaction**. Thus, it is possible that:

- The IdP recorded the new manager, yet SaaS has not received the SCIM update.
- SaaS attached Binh as manager, yet pending approval items still sit with Mai.
- The workflow switched approvers, yet Mai's data viewing permissions remain active.
- IAM dispatched revocation commands, yet app tokens/sessions still permit access.

Track **per-target state**, retry meaningfully, verify actual outcomes, and create exceptions with owners/SLAs. For sensitive systems, when inconsistent states arise, apply temporary access restriction policies or safe manual handling paths.

## 11. Traceability and Auditing of Manager Changes

An audit record must answer: **Who managed An at a given time? Who had authority to approve An's requests? Why could or couldn't Mai still view An's data? Which systems verified the switch to Binh?**

### Required Evidence

| Evidence | Content | Purpose |
| --- | --- | --- |
| **Source event** | HRIS event ID, subject/engagement, old/new manager, effective date, record version. | Confirms authoritative basis. |
| **Identity verification** | Source ID mapping to employee and manager `subjectId`; cycle check result. | Prevents misattributing people. |
| **Policy decision** | Policy ID, version, affected permissions and workflows, exceptions/approvals. | Explains why permissions/responsibilities changed. |
| **Execution** | Target account, request ID, SCIM/API commands, groups/roles, actor/process. | Identifies what commands systems received. |
| **Verification result** | Readback manager at target, before/after permissions, active approval routing. | Proves changes took effect. |
| **Error and exception handling** | Errors, accountable owner, retry count, deadline, final status. | Detects and closes residual access. |

Link steps via `traceId` or correlation ID; if an app lacks cross-system IDs, store a cross-reference table of request ID, target account, timestamp, and response. Record **occurrence time, effective time, and verification time** separately to reconstruct history.

Do not log passwords, MFA codes, access tokens, refresh tokens, or HR documents in operational logs. Logs must have access controls, tamper resistance against unauthorized modification/deletion, and retention periods aligned with data protection policies. In particular, logging "updated manager" in the IdP **does not suffice** to claim the previous manager's permissions were revoked across all apps.

## 12. Comprehensive Scenario: Manager Change Mid-Approval Cycle

**Context:** An works in Operations, reporting to Mai before 01/12. Per HRIS, starting **08:00 on 01/12** An reports to Binh. The HR management app allows managers to view a subset of direct-report data; the IGA tool uses manager for approval routing.

| Time (hypothetical, Vietnam time) | Event | What Must Be Controlled |
| --- | --- | --- |
| **28/11 10:00** | An submits a report access request, awaiting Mai's approval. | Record designated approver and workflow version. |
| **30/11 16:00** | HRIS emits event with new manager Binh, effective 01/12 08:00. | Store pending version; do not automatically grant Binh view rights to An's data yet. |
| **01/12 08:00** | IAM activates the new relationship. | Re-route new requests; handle pending requests per policy. |
| **01/12 08:02** | IdP updates An's manager. | Do not yet conclude SaaS apps are synced. |
| **01/12 08:04** | SCIM call to HR app returns transient error. | Open unverified state, retry, and monitor permissions Mai still holds. |
| **01/12 08:15** | Retry succeeds; reconciliation confirms Binh is manager and rights tied to the old relationship are gone. | Close task after checking actual state. |

**Analysis:**

1. **28/11 request:** may be transferred to Binh, kept with Mai, or sent for re-approval depending on policy. If policy mandates current manager, re-verify authority when Approve is clicked, even if the old UI still displays Mai.
2. **Viewing An's data:** if derived entirely from direct-report status, post-transfer Mai should lose that right; Binh may view only policy-permitted fields.
3. **SCIM delay:** between 08:04–08:15, do not treat the event as complete across all targets. Temporary risk-based access reduction may be needed.
4. **Audit:** must include the HRIS record, effective time, command status, SaaS readback outcome, and disposition of pending requests.

If Mai can still view An's documents the next day, investigate direct grants, old groups, local apps, unexpired delegations, or active sessions/tokens, rather than checking only `managerSubjectId` in the IdP.

## 13. Metrics for Evaluating Manager Change Processes

| Metric | Suggested Measurement | Meaning |
| --- | --- | --- |
| **Fully processed manager change rate** | Events where relationship, approval route, and related rights are verified in in-scope systems ÷ total events. | Coverage of the Mover flow. |
| **Manager update latency** | Duration from source effective time to verified value at each target; e.g., P95/P99. | Identifies slow-syncing apps. |
| **Old manager residual permission count** | Permissions based on expired relationships confirmed still active. | Controls out-of-scope data viewing risk. |
| **Policy-compliant pending request rate** | Workflows with accurate approver routes, recorded transfers, or exceptions ÷ total affected workflows. | Prevents approvals by someone who lost authority. |
| **Manager sync error/exception rate** | Overdue or unverified SCIM/API/workflow tasks ÷ total tasks requiring processing. | Surfaces integration defects. |
| **Invalid relationship count** | Non-existent managers, self-management, cycles, or expired managers. | Monitors HRIS and identity mapping quality. |
| **Events with complete audit trail rate** | Events having source → check → decision → execution → verification ÷ total auditable events. | Ensures accountability. |

Evaluation thresholds must align with application sensitivity, organizational change velocity, and enterprise policies. An "API success" metric cannot substitute for **verified actual permissions and workflows**.

## 14. Manager Change Design Checklist

1. Have you defined which **manager types** are governed by HRIS and which belong to projects/delegations?
2. Does the manager relationship use **stable identifiers**, bind to the right Employee/engagement, and store effective dates?
3. Do you check manager existence, valid status, self-management, cycles, and legal entity boundaries?
4. Are early/late/duplicate events or rescheduled effective dates handled via versioning and re-verification schedules?
5. Have you clearly identified which permissions, direct-report data, dynamic groups, delegations, and approval workflows **depend on the manager relationship**?
6. Do pending approval/recertification items have transfer rules and authority re-checks when Approve is clicked?
7. Are manager attributes in the IdP and SCIM mapped to the **manager's ID at the target system**, rather than email or display name?
8. Do you verify that the old manager's groups/permissions are scoped-revoked and the new manager does not receive excessive privileges?
9. Do you handle apps lacking SCIM, stale tokens/sessions, local accounts, and partial sync failures?
10. Do you distinguish direct managers from application/service account owners and privileged approvers?
11. Is there full traceability from HRIS event to decision, every command, post-change permissions/workflows, and unresolved exceptions?

**Key takeaway:** Manager change in the **Mover lifecycle** updates a **time-effective relationship** between an employee identity and a manager, which can trigger changes in approval routing, data scopes, and permissions. IAM must verify the exact subject, synchronize the IdP/applications, inspect RBAC/ABAC and workflows, and **reconcile actual permissions** to prevent the old manager from retaining residual access. Every change requires clear origin, timing, and audit evidence.
