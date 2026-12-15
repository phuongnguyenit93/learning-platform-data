# Department Transfer in the Mover Lifecycle (IAM)

An employee currently working in Customer Support is transferred to Finance. On the transfer date, the employee needs access to reconciliation reports to begin their new duties. However, permissions to view detailed customer information, process refunds, or edit support tickets belonging to their previous job may no longer be appropriate. If the organization only **adds permissions for the new department** and keeps the old permissions intact, the employee accumulates access over time, increasing data exposure risk and duties conflicts.

This is a classic **Mover lifecycle** problem in **Identity and Access Management (IAM)**. When an identity changes departments, the system must update organizational attributes, re-evaluate roles and access rights, approve necessary new permissions, revoke permissions that are no longer valid, and verify the actual state across applications.

This lesson focuses on the **department transfer** event within the **Joiner–Mover–Leaver (JML)** lifecycle. The material connects HR systems, IdP, SSO, SCIM, RBAC/ABAC, special privileges, service accounts, auditing, and principles for reducing **residual access**.

## 1. What Kind of Event Is a Department Transfer?

**Mover** is the stage where an identity may remain active in the organization, yet **the valid context of its access has changed**. Mover events include department transfers, job title changes, project changes, manager changes, work location changes, contract type changes, or changes in business responsibilities.

A **department transfer** is an event updating a subject's relationship from one organizational unit to another at a specified effective time. The event can entail multiple impacts:

- Updating the `department` field, unit code, organizational level, or cost center.
- Changing `managerId`, sponsor, approval routing, or owner of access requests.
- Changing business roles and access groups derived from those roles.
- Granting permissions needed for work in the new department.
- Revoking permissions from the previous department and checking special permissions that may have been granted directly.
- Reviewing data viewing permissions, transaction approval permissions, administrative accounts, and related sessions/tokens.
- Recording history and reconciliation results to explain why permissions were granted or removed.

**Core point:** the same identity may go through Mover multiple times. The process must update **target permissions according to the current state**, rather than treating every department transfer as a completely new Joiner event.

### 1.1. Distinguishing Department Transfers from Other Changes

| Event | What Typically Changes | IAM Impact to Consider |
|---|---|---|
| Department transfer | `departmentCode`, managing unit, roles, manager. | Recalculate permissions by unit, groups, data scope, and approval flow. |
| Promotion within the same department | Rank, responsibilities, approval limits. | Grant/revoke permissions by duty; check privileges and SoD. |
| Project change | Project membership, resource owner, duration. | Review project groups and related resource permissions. |
| Location/region transfer | Region, office, legal and data requirements. | Evaluate ABAC conditions and regional access restrictions. |
| Temporary secondment | Home unit and receiving unit coexist for a limited time. | Manage temporary permissions, approvals, and auto-expiration. |
| Leaver | Employment/contract status terminates. | Block sign-in and revoke all related permissions, not only one department's permissions. |

Sometimes a department transfer is purely accounting-related and does not alter responsibilities. In such cases, one should not **blindly** remove every permission, nor skip review. Decisions must rely on the attribute set and actual business policies.

### 1.2. Identity and Accounts Must Remain Consistent

An employee may have **one organizational identity**, yet multiple accounts across the IdP, CRM software, databases, source code systems, and SaaS applications. When transferring departments:

- The employee's stable identifier usually **does not change**.
- The department field and other business attributes change according to the authoritative source.
- Accounts must still map to the correct identity.
- Permissions and groups are recalculated based on current duties.
- Old permission history is retained for audit, even after old permissions are removed.

Do not create a completely new identity solely because an employee changes departments. Doing so can cause duplicate profiles, break audit history, miss permissions on old accounts, and leave the system unsure where to revoke access.

## 2. Why Updating Only the Department Field Is Not Enough

The `department` field in an IdP profile may be used to display organizational structure; in some systems, it also drives group sync or ABAC policies. However, updating one attribute **does not automatically ensure** all applications have adjusted permissions.

Consider this scenario:

1. Mai belongs to Customer Support and is granted the `support-case-operators` group.
2. Mai transfers to Finance and the system updates `department=finance`.
3. The provisioning engine additionally assigns `finance-report-readers`.
4. No process removes `support-case-operators` or equivalent permissions granted directly inside the application.
5. Mai continues to have both detailed support data access and financial report viewing.

The result is **privilege creep**: old permissions persist because revocation was not executed alongside new grants.

Consequences can include:

- **Exceeding business need:** the employee can still read/modify data no longer relevant.
- **Expanded incident blast radius:** if the account is compromised, an attacker gains access to additional systems.
- **Separation of Duties (SoD) conflicts:** permissions from two departments combined may allow both creating and approving the same business transaction.
- **Audit discrepancies:** the org chart shows one state while applications permit many old rights.
- **Harder Leaver handling:** later, the inventory of access paths is incomplete, increasing the chance of omissions.

Therefore, the success criterion for Mover must be **effective permission state aligned with policy**, rather than just a new `department` record in the profile.

## 3. Components Involved in Processing a Department Transfer

| Component | Role | What Must Be Verified |
|---|---|---|
| **HRIS / HR source** | Emits department, manager, role, and effective date changes. | Is the source authoritative and is the information still the latest? |
| **Identity registry** | Links employee ID to a stable identity, stores state and attributes. | Does the event belong to the right person without creating duplicate identities? |
| **IAM / IGA workflow** | Computes target access, approves, manages grant/revoke tasks, reconciles. | Do policies and approvals fit the new duties? |
| **IdP / Directory** | Manages accounts, groups, attributes, and authentication. | Do groups and attributes reflect the change yet? |
| **SSO / Federation** | Lets applications trust authentication results and claims from the IdP. | Are claims fresh enough and are they misused to grant permissions? |
| **SCIM / Connector** | Syncs accounts, Users/Groups, or permissions supported by the target app. | Were update commands actually applied? |
| **Target application / Cloud IAM** | Enforces access control and stores effective roles/groups/permissions. | Are direct roles or old tokens/sessions still present? |
| **Manager and resource owner** | Confirms duties, data scope, exception cases. | Is it the authorized person at the time of approval? |
| **Audit / SIEM** | Logs events, decisions, operations, and evidence. | Can you trace the source and every grant/revoke outcome? |

Not every enterprise has a separate product for every component. What matters is clearly assigning **which source confirms what**, **which component decides permissions**, and **which system actually enforces access**.

### 3.1. Data and Permission Flow Diagram

```mermaid
flowchart LR
    HR["HRIS / authoritative source<br/>Department change, timing"] --> IAM["IAM / IGA<br/>Compute target access, approve, reconcile"]
    IAM --> IDP["IdP / Directory<br/>Attributes, groups"]
    IDP -->|"SSO: SAML / OIDC"| APPS["Target apps<br/>SaaS / Cloud / Internal"]
    IAM -->|"SCIM / API / Connector"| APPS
    OWN["New manager / Resource owner<br/>Approve exceptions"] --> IAM
    IAM --> AUD["Audit / Monitoring"]
    IDP --> AUD
    APPS -->|"Actual access and results"| IAM
    APPS --> AUD
```

The flow above illustrates that **data synchronization** and **federated login** are two distinct mechanisms. An application may receive new SSO claims while still retaining old internal roles, or have an IdP group removed while still holding an active session.

## 4. Input Data Required to Identify a Valid Mover Event

To execute for the right person, on the right date, with the right permissions, a department transfer event typically needs:

| Field | Meaning | Notes |
|---|---|---|
| `subjectId` or source employee ID | The identity changing departments. | Must map via stable key, not solely by name/email. |
| `eventId` | Unique identifier for the event. | Supports deduplication/idempotency. |
| `eventType` | Transition type. | E.g., `DEPARTMENT_TRANSFER`. |
| `previousDepartment` | Previous department per source. | Useful for traceability; insufficient alone to deduce all old permissions. |
| `newDepartment` | New department. | Value normalized and validated against the organizational catalog. |
| `effectiveAt` | When the transfer takes effect. | Must be distinguished from event emission/receipt time. |
| `managerId` | Current manager if changed. | Needs source verification and identity mapping. |
| `newBusinessRole` | New business role, if any. | May differ from the department name. |
| `sourceVersion` | Source version or change sequence. | Helps prevent overwriting with stale events. |
| `transferType` | Permanent transfer, secondment, temporary... | Determines how exceptions and expiration dates are handled. |

**Fictional** event example:

```json
{
  "eventId": "hr-transfer-00821",
  "eventType": "DEPARTMENT_TRANSFER",
  "subjectId": "person-0451",
  "sourceSystem": "workforce-records",
  "sourceVersion": 109,
  "previous": {
    "departmentCode": "CUSTOMER_SUPPORT",
    "businessRole": "SUPPORT_AGENT",
    "managerId": "person-010"
  },
  "current": {
    "departmentCode": "FINANCE_OPERATIONS",
    "businessRole": "FINANCE_ANALYST",
    "managerId": "person-088"
  },
  "effectiveAt": "2026-12-01T09:00:00+07:00",
  "receivedAt": "2026-11-27T14:05:00+07:00",
  "transferType": "PERMANENT"
}
```

This is only an **illustrative schema**, not a mandatory event format in any specific IAM system. The `sourceVersion` field is only meaningful when the source provides versions with consistent rules.

### 4.1. Reliability of Department and Manager Data

An attribute used for access decisions must come from an **authoritative source**. If `departmentCode` can be freely edited from a personal profile page, a user could change the value to a department with higher privileges.

Authoritative sources must be defined **per attribute**:

- HRIS can confirm department and personnel status.
- A project management system can confirm someone's participation in a project.
- A data owner can approve read access to sensitive data.
- The new manager can confirm business need; they do not necessarily have authority to grant system admin rights.
- A service catalog can manage the owner of a workload or technical account.

Data from a trusted source can also be **delayed or erroneous**. The process needs to store the source, timestamp, and correction channel to avoid manual "patching" in the IdP only to have it overwritten by the source on the next sync.

## 5. Determining Target Access State on Department Transfer

This is the most critical step in the Mover lifecycle.

### 5.1. Desired State vs. Actual State

**Desired state** is the permission set an identity **ought to have** based on current employment status, roles, policies, approvals, and valid exceptions.

**Actual state** is the permission set target systems **currently allow**, including direct permissions, inherited groups, cloud permissions, application accounts, and separate access paths.

Conceptually:

```text
D = Desired permissions under current policy
A = Actual effective permissions in target applications

Permissions to grant  = D - A
Permissions to revoke = A - D
Permissions already right = D ∩ A
```

The minus sign here is a **conceptual set difference**. In real systems, permissions can be inherited through multiple groups, involve conditional roles, deny policies, or differing scopes. You cannot mechanically subtract role names across two tables while ignoring what the permissions mean.

### 5.2. Sources Forming Target Permissions

An access calculation model may combine:

1. **Base access**: baseline permissions of an active employee, such as chat applications and the workplace support portal.
2. **Department-based access**: permissions for the current department, such as Finance reporting groups.
3. **Job/business role access**: permissions tied to specific duties, not purely department-based.
4. **Project/resource access**: permissions from participating in a project or resource with its own owner.
5. **Privileged access**: administrative rights requiring PAM, JIT, or additional approval.
6. **Time-bound exceptions**: permissions retained temporarily for handover, with clear owner, expiration date, and conditions.
7. **Explicit restrictions**: SoD, ABAC conditions, deny policies, and regional/data restrictions.

Do not assume someone in Finance may view **all** financial data. A role may only permit viewing reports of an assigned unit; sensitive data or payment approval rights may require separate policies and approvals.

### 5.3. Example Before-and-After Permission Matrix

Suppose Mai transfers from Customer Support to Finance Operations.

| Permission | Before Transfer | After Transfer (Target) | Action |
|---|---|---|---|
| Log in to shared workplace apps | Yes | Yes | Keep if appropriate. |
| View customer support tickets | Yes | No | Revoke. |
| Edit complaint handling status | Yes | No | Revoke. |
| View permitted financial reconciliation reports | No | Yes | Grant per policy. |
| Export sensitive transaction data | No | Not by default | Require separate approval if needed. |
| View shared project documents | Yes | Yes if still participating | Confirm project-scoped access. |
| Approve refunds | May have old exception | No | Revoke, check SoD. |
| Administrator access | No | No | Maintain no-access state; review indirect escalation paths. |

The matrix is only an **example**. In practice, actual permissions must be collected from applications, IdP groups, cloud IAM, and other permission sources to know precisely what exists.

## 6. How Do RBAC and ABAC Handle Department Transfers?

### 6.1. RBAC: Updating Role Assignments by Business Role

**Role-Based Access Control (RBAC)** assigns permissions to roles, then assigns roles to subjects or groups. On department transfer, IAM may:

- Remove roles or groups tied to previous duties.
- Grant roles for new duties after verification.
- Retain shared roles that remain valid.
- Handle directly assigned roles or roles inherited across multiple groups.

Conceptual example:

```text
Before:
  subject: person-0451
  roles:
    - employee-base
    - support-agent
    - project-orion-reader

After:
  subject: person-0451
  roles:
    - employee-base
    - finance-report-viewer
    - project-orion-reader  # keep only if still valid
```

**The `support-agent` role must be revoked**, but Mai's entire account does not necessarily need to be deleted. If the application uses groups to grant roles, both **direct group memberships and nested groups** must be inspected.

### 6.2. ABAC: Changing Attributes Can Change Authorization Outcomes

**Attribute-Based Access Control (ABAC)** uses attributes of the subject, resource, action, and context to decide allow or deny. For example:

> Only active employees belonging to the designated unit and holding a report-reader role may view that unit's financial reports.

When `departmentCode` changes, an ABAC policy can alter access outcomes automatically even without a static group to remove. However, this is only safe if:

- Attributes come from an authoritative source.
- Target systems see the **current** value.
- Old tokens/claims do not continue granting out-of-policy access beyond an acceptable window.
- Resources and scopes are mapped accurately.
- The system has defined behavior when attributes are missing, incorrect, or out of sync.

### 6.3. Combining RBAC and ABAC

In an enterprise, RBAC can determine **the type of operation** allowed, while ABAC determines the specific **object/conditions**:

```text
RBAC:
  finance-report-viewer -> reports.read

ABAC:
  Allow reports.read when:
    subject.employmentStatus == ACTIVE
    subject.departmentCode == resource.ownerDepartment
    resource.classification <= approved level
    session meets authentication policy
```

The snippet above is **pseudocode**, not policy syntax directly applicable to all products. A person changing departments may need both RBAC role changes and attribute updates for ABAC. Missing either one can result in incorrect access.

## 7. Safe Department Transfer Processing Sequence

A Mover process can be divided into controlled steps.

### Step 1 — Intake and Verify the Event

Receive the `DEPARTMENT_TRANSFER` event from the HR source, check identity, integrity, effective date, and the latest source state. Do not accept an employee self-submitting a department change JSON to trigger permissions.

### Step 2 — Identify Identity and Linked Accounts

Map the personnel ID to a stable identity; list known accounts, applications, groups, and permissions. If two identities are suspected duplicates, resolve linking per procedure before automatically altering sensitive access.

### Step 3 — Compute Target Access

Combine the new role, department, manager, projects, RBAC/ABAC policies, and unexpired exceptions. Check SoD, special privileges, and environment scopes.

### Step 4 — Approve When Needed

Baseline permissions may be assigned automatically under approved policies. Sensitive data access or admin privileges usually require appropriate approval from the manager, resource owner, or security team. Do not treat a **department update** as an automatic pass to bypass all policies.

### Step 5 — Build the Grant and Revocation Action List

Compare target access against actual access. Create per-application tasks:

- Which permissions to **keep**.
- Which permissions to **grant**.
- Which permissions to **revoke**.
- Which permissions to **retain temporarily with a time limit** for handover.
- Which permissions **require manual verification** because the app lacks a suitable connector.

### Step 6 — Execute According to Timing and Business Dependencies

Apply the event at the exact effective time. Depending on the workflow, some permissions may be staged ahead of the transfer time, yet **not activated** until valid. Do not extend sensitive old access solely because new access is pending if doing so violates policy; an authorized transition decision is required.

### Step 7 — Reconcile and Record Exceptions

After dispatching grant/revoke commands, read back groups, roles, accounts, and effective permission states in each application. Log failed systems into a retry/manual handling queue with an owner and due date.

### Step 8 — Complete and Schedule Reviews

Store evidence for the Mover event, revoked old permissions, newly granted permissions, approvals, effective date, and exceptions. Set a review deadline for temporary access or high-risk cases.

### 7.1. Workflow Diagram

```mermaid
flowchart TD
    E["Receive department transfer event"] --> V["Verify source, identity, effectiveAt"]
    V --> P["Compute target access RBAC / ABAC"]
    P --> S["Check SoD, scope, and approval"]
    S --> D["Compare against actual access"]
    D --> L["Create grant / keep / revoke tasks"]
    L --> A["Execute via IdP, SCIM, API, manual"]
    A --> R{"Readback matches target state?"}
    R -->|"Yes"| OK["Store audit, complete, schedule review"]
    R -->|"Not yet / error"| F["Controlled retry, alert, handle exception"]
    F --> R
```

The diagram is conceptual. Tasks across different applications may process asynchronously; do not mark the entire Mover complete merely because a batch of commands was dispatched.

## 8. Effective Timing and Transition Period

### 8.1. Scheduling Transfers Before the Effective Date

A Mover event can be approved in advance:

- 25/11: HRIS confirms Mai will transfer on 01/12.
- 28/11: the system stages configuration or approves new access.
- 01/12, 09:00: transition access takes effect per policy.
- Afterward: IAM reads back permissions across apps and handles drift.

**Staging** differs from **activating access**. Tasks can be created ahead of time, but it must be ensured that new permissions cannot be used before the valid timestamp and old permissions are revoked at the required milestone.

### 8.2. Time-Bound Handover Access Retention

Sometimes an employee needs to support their previous department for a few days after transferring. A valid handover exception should specify:

| Field | Meaning |
|---|---|
| `exceptionId` | Unique exception identifier. |
| `subjectId` | Identity retaining the permission. |
| `resource/actions` | Specific permissions and resource scope. |
| `businessJustification` | Necessary handover reason. |
| `approvedBy` | Authorized approver. |
| `effectiveFrom/To` | Start and automatic end time. |
| `compensatingControls` | Additional controls if needed. |
| `reviewStatus` | Review status and outcome. |

Exceptions must have an **expiration time** and a revocation/monitoring mechanism. Do not let "kept for handover" become permanent access because nobody filed a removal request.

### 8.3. Old and New Permissions Can Conflict

For example, Support permissions allow creating refund requests; Finance permissions allow approving refunds. If an employee holds both simultaneously, they can create and self-approve a transaction.

This is a **Separation of Duties (SoD)** case. The system must:

- Detect the conflict **before granting** new permissions.
- Either reject one of the permissions or enforce transaction-level separation controls.
- If an exception is permitted, require an independent approver, scope, and expiration.
- Place the exception into audit and access review.

Not every SoD conflict can be justified simply because "handover is in progress."

### 8.4. Emergency Changes

If a department changes due to an emergency reassignment, incident, or organizational decision, old sensitive access may need to be restricted before the new provisioning flow finishes. Steps and authority must be pre-defined; do not create security gaps or blindly lock out all access.

The objective is to **address risk and sustain valid operations** under approved policies, with post-execution verification.

## 9. How Do IdP, SSO, SCIM, and Target Applications React?

### 9.1. IdP and Groups

The IdP may store fields such as `department`, `manager`, `employeeType`, and access groups. A group may be assigned dynamically from attributes or managed manually.

After Mover, IAM needs to verify:

- Were the new attributes stored/synced accurately?
- Are previous department groups still active?
- Have new groups been assigned with the right permissions and applications?
- Do nested groups or inherited roles grant unintended access?
- Have **directly assigned** permissions been reviewed?

Not every application uses IdP groups directly for authorization. The IdP is only one of several sources for observing effective access.

### 9.2. SSO Does Not Automatically Revoke All Permissions and Sessions

**Single Sign-On (SSO)** provides federated login, typically via SAML or OpenID Connect (OIDC). When an employee transfers departments, new tokens/claims may reflect updated attributes on the next refresh.

However:

- Existing application sessions may persist according to their own lifetime or policy.
- Already-issued tokens may retain old claims until expiration.
- Applications may maintain internal roles not synced from the IdP.
- An account may retain a local login path or separate API credentials.
- Changing groups in the IdP does not always alter permissions of all active sessions immediately.

For sensitive permissions, evaluate **revoke, refresh, session control, or forced permission re-evaluation** mechanisms supported by each system. Do not assume locking SSO or refreshing claims is sufficient.

### 9.3. SCIM and Provisioning

**System for Cross-domain Identity Management (SCIM)** provides standard structures and APIs to manage objects such as Users and Groups across supported systems. SCIM can help update attributes, membership, or account status, depending on actual provider capabilities.

For example, on a department transfer, a connector may:

1. Update the User's department attribute if supported by the target system.
2. Remove Support group membership and add Finance group membership if groups are managed via the connector.
3. Log errors or processing results per account.
4. Read back the User/Group at the target application for reconciliation.

However, SCIM **does not guarantee** that separate internal permissions, API tokens, SSH keys, or active sessions are revoked. In particular, application permissions may not map 1:1 from SCIM groups.

### 9.4. Applications Without SCIM Support

Some systems use proprietary APIs, database roles, or manual admin consoles. They still belong in the inventory and reconciliation scope.

A manual task should specify: **target identity/account, permission to remove, deadline, assignee, verification evidence, and closing status**. Submitting a ticket successfully is not proof that permissions were revoked.

## 10. Calculating Effective Access Across Multiple Grant Paths

An identity can receive the same permission through multiple sources. For example:

```text
Mai
 ├─ Group A: support-agent
 │    └─ Role: customer-record-read
 ├─ Group B: cross-team-audit
 │    └─ Role: customer-record-read
 └─ Direct grant: customer-record-read
```

If only Group A is removed, `customer-record-read` may remain effective through Group B or the direct grant. The process must understand **which permissions should exist per policy** and **which grant paths sustain the permission**.

This does not mean automatically deleting every grant source when a permission still has a valid justification in another project. Distinguish:

- **Old department entitlements:** should be revoked when no longer valid.
- **Independent project-scoped permissions:** may be kept if the project continues and the owner confirms.
- **Direct exception permissions:** must have justification, approver, expiration, and review.
- **Privileged permissions:** require stricter review, especially the ability to modify policies or grant further permissions.

An IAM/IGA system should support reporting **effective access** rather than only reporting group lists recorded in the IdP.

## 11. Mover Involving Administrator Accounts and Service Accounts

### 11.1. Administrator Accounts

If an employee leaves an administration team, beyond regular application roles, also check:

- Separate administrative accounts linked to the workforce identity.
- Global/tenant/project admin permissions.
- Eligibility to activate privileges via **Privileged Access Management (PAM)** or **Just-in-Time (JIT)**.
- SSH keys, certificates, API keys, and related personal credentials.
- Permissions to modify roles, groups, policies, trust relationships, or secrets that could enable indirect privilege escalation.
- Permissions to view/delete logs and security configurations.

For example, someone moving from cloud administration to Finance should lose eligibility to activate production admin roles, even if they did not use that role in the past month.

### 11.2. Service Accounts Belonging to the Previous Team

An employee may have created or owned a service account serving their former department's systems. When they switch teams, **do not automatically delete a legitimately running service account**, as doing so can disrupt services. Instead:

1. Inventory accounts, workloads, API keys, certificates, or secrets they previously managed.
2. Identify the new **owner team** and accountable person per the service catalog.
3. Revoke the transferring person's individual access to secrets or technical accounts no longer in scope.
4. Update provisioning/rotation permissions and assess risk for secrets they could previously access.
5. Review the service account's own permissions against workload needs; revoke if the workload is retired.
6. Record handover history and verify the service did not lose necessary permissions.

A service account can exist independently of the person who created it. **Human identity lifecycle** and **workload lifecycle** must be linked for ownership management, not conflated.

## 12. Designing Safe and Repeatable Event Processing

### 12.1. Idempotency

Integrated systems may re-send an event due to timeouts or network errors. Re-running the same event must not create duplicate accounts or accidentally re-open permissions.

Conceptual example:

```text
processTransfer(event):
  verifySourceAndSchema(event)
  if eventAlreadyApplied(event.eventId):
      return currentReconciliationStatus(event.eventId)

  latest = fetchAuthoritativeIdentityState(event.subjectId)
  if eventIsStaleComparedWith(latest):
      recordIgnoredStaleEvent(event)
      return

  desired = evaluatePolicy(latest, approvedExceptions)
  actual  = readActualEntitlements(event.subjectId)
  plan    = diffEntitlements(desired, actual)

  executeWithRetriesAndAudit(plan)
  verifyActualMatchesDesired()
```

This is **pseudocode**, not a complete algorithm for all systems. During concurrent processing, concurrency control or versioning is required so two processes do not update the same identity to two different states simultaneously.

### 12.2. Out-of-Order Events

Suppose:

- 08:30: HRIS records Mai's Mover event.
- 09:00: HRIS receives an urgent Leaver event and requests immediate lock.
- 09:05: the older Mover message arrives at IAM late due to network delay.

If IAM blindly trusts "last message arrived is latest," it could **reactivate permissions** for an identity that has already Leaver'd.

Distinguish:

- **Event timestamp:** when the event was generated.
- **Effective timestamp:** when the change takes effect business-wise.
- **Received timestamp:** when the system received it.
- **Source sequence/version:** ordering established by the authoritative source.
- **Current authoritative state:** the subject's latest actual state.

When an event is suspected stale or conflicting, check the current authoritative source and prevent unauthorized re-activation of permissions.

### 12.3. When One Application Update Fails

For example, the IdP removed the Support group, but a legacy CRM failed to remove a direct role due to a connector error. Do not mark the Mover status **COMPLETED** merely because most applications succeeded.

Each target can be tracked by status:

| Task Status | Meaning |
|---|---|
| `PENDING` | Waiting to process or waiting for effective time. |
| `APPLIED` | Command accepted/executed by target system per response. |
| `VERIFIED` | Read back and confirmed desired permission state. |
| `FAILED_RETRYABLE` | Transient error; retried per policy. |
| `MANUAL_ACTION_REQUIRED` | Requires human action because full automation is unavailable. |
| `BLOCKED_BY_POLICY` | Cannot grant access due to missing approval/policy conflict. |

These statuses are **design examples**. Distinguishing `APPLIED` from `VERIFIED` avoids mistaking an HTTP 200 or a closed ticket for complete permission removal.

### 12.4. Should You Roll Back to Old Permissions When New Grants Fail?

There is no universal answer. If Mover has taken effect and Support permissions are no longer valid, restoring all Support permissions just because Finance provisioning failed can create a **security violation**. The workflow must handle failures per policy: prioritize not retaining prohibited access, restore valid operations via approved temporary permissions where appropriate, and store exception evidence.

**Technical rollback** must not contradict the **latest business state**.

## 13. End-to-End Scenario: Transferring from Support to Finance

### 13.1. Context

Employee Lan transfers from Support to Finance Operations, effective 09:00 on 01/12/2026. Lan has one organizational identity and several application accounts.

**Pre-transfer state:**

```yaml
identityId: person-lan
status: ACTIVE
department: CUSTOMER_SUPPORT
managerId: manager-support
businessRole: SUPPORT_AGENT
entitlements:
  - employee-base
  - crm-customer-view
  - crm-ticket-edit
  - finance-report-read-exception
```

The YAML data only describes the scenario. The `finance-report-read-exception` permission was previously an approved exception for a specific project and is about to expire.

### 13.2. Target State

```yaml
identityId: person-lan
status: ACTIVE
department: FINANCE_OPERATIONS
managerId: manager-finance
businessRole: FINANCE_ANALYST
entitlements:
  - employee-base
  - finance-report-read
  - finance-reconciliation-view
```

Policy requires revoking CRM permissions that no longer serve new duties, closing the old exception if unnecessary, and granting Finance permissions within the approved scope. Payment transfer approval rights are **not granted automatically** solely because the department name contains Finance.

### 13.3. IAM Actions

| Task | Responsible System or Person | Required Evidence |
|---|---|---|
| Verify transfer event and effective date | HRIS / IAM | Event ID, source version, effective time. |
| Update department/manager/role | Identity registry / IdP | Readback of current attributes. |
| Remove old CRM groups or roles | IAM connector / CRM owner | Actual permissions no longer permit editing/viewing beyond need. |
| Grant Finance report read access | Policy / approver / Finance app | Approval and scoped permission readback. |
| Close old project exception | IGA / resource owner | Exception status and expired permission. |
| Check SoD between the two permission sets | IAM/IGA | Conflict analysis result. |
| Check sensitive sessions and tokens | Application / security operations | Revocation result or controlled expiration policy. |
| Finalize reconciliation and store audit | IAM / audit platform | Each target VERIFIED or exception with owner/deadline. |

### 13.4. Criteria for Success

The process meets requirements if:

- Lan's identity remains accurately linked to the accounts.
- Department, manager, and role reflect the current HR source.
- Finance permissions are granted per approval.
- Invalid Support permissions are removed and verified.
- No inherited groups, direct permissions, or old exceptions silently sustain out-of-policy access.
- Unverifiable systems are clearly flagged as exceptions with an assignee and closing deadline.
- Logs fully record decisions and outcomes.

A user may observe their account still logs in normally via SSO; that **does not prove** permissions across all applications are correct.

## 14. Special Scenarios in Department Transfers

### 14.1. Transferring Departments While Retaining a Cross-Department Project

An employee moves from Support to Finance but is still asked to support a joint project for one month. Project permissions can be retained **for an independent project reason**, with a resource owner, expiration, and scope. Avoid retaining all Support permissions merely because one project document read permission is still needed.

### 14.2. Transferring Departments and Changing Managers Simultaneously

The new manager may become a participant in approving future permissions. Requests pending the old manager must be re-evaluated by effective time and policy; do not automatically route all approvals to the new manager if there is an SoD conflict or lack of authority over that resource.

### 14.3. Merged or Re-Coded Departments

A department code being renamed/regrouped does not necessarily reflect a change in duties. IAM must use **standardized organizational codes and relationships**, assess actual impact, and avoid bulk permission removal based on display string changes.

### 14.4. Temporary Transfer and Return to Previous Department

An employee is seconded for three months. If granted permissions in the receiving unit, those permissions must auto-expire or be reviewed when the secondment ends. When the employee returns, IAM must recalculate permissions based on the new state; do not automatically restore all historical permissions if policies or duties have changed.

### 14.5. Employee Holding Multiple Concurrent Positions

One person may hold two valid responsibilities across multiple units. A single-valued `department` field may then be insufficient. The organization needs to model **scoped and time-bound work relationships/roles**, check SoD, and know which role produces each permission.

### 14.6. Contractor Transferring Between Two Departments

A contractor may change **sponsor**, contract, project, or statement of work rather than undergoing an HRIS department transfer. The workflow must verify the event via the **contractor management source**, check expiration dates, and grant/revoke permissions accurately per authorized relationships. Do not keep the old sponsor's permissions when a contract transfers to another department without a valid basis.

## 15. Auditing and Measuring Mover Effectiveness

To control residual access, an organization must prove **where permissions changed, when, and who decided**.

### 15.1. Audit Record for a Department Transfer Event

A record might contain:

```json
{
  "eventId": "iam-mover-10024",
  "subjectId": "person-0451",
  "sourceEventId": "hr-transfer-00821",
  "effectiveAt": "2026-12-01T09:00:00+07:00",
  "previousDepartment": "CUSTOMER_SUPPORT",
  "currentDepartment": "FINANCE_OPERATIONS",
  "policyVersion": "access-policy-v7",
  "changes": [
    {
      "target": "customer-support-app",
      "action": "REVOKE",
      "entitlement": "crm-ticket-edit",
      "status": "VERIFIED"
    },
    {
      "target": "finance-report-app",
      "action": "GRANT",
      "entitlement": "finance-report-read",
      "status": "VERIFIED"
    }
  ],
  "reconciliationStatus": "PASS"
}
```

This is **illustrative data**, not a standard log structure for every system. Real operational logs may also need approvers, justification, processing timestamps, connector errors, exception records, and readback sources.

**Do not store passwords, secrets, or usable access tokens in audit logs.** Protect logs against unauthorized modification/deletion and restrict read access to HR data.

### 15.2. Metrics to Track

| Metric | Question to Answer |
|---|---|
| **Mover completion time** | How long from the effective time until target permissions are verified? |
| **Old entitlement removal rate** | What percentage of invalid old department permissions were revoked? |
| **Residual privilege count** | How many out-of-policy old permissions remain after the handover deadline? |
| **Cross-department SoD violations** | How many permission combinations across old/new departments create conflicts? |
| **Target reconciliation coverage** | How many applications can read back actual permission states? |
| **Manual task overdue count** | How many manual revocation tasks are past due? |
| **Temporary exception expiry rate** | How many time-bound exceptions are closed on schedule? |
| **Stale attribute rate** | How many applications or tokens still use old department attributes beyond the allowed threshold? |
| **Mover access failure rate** | How many employees lack valid permissions after transfer? |

Distinguish **event intake latency**, **permission calculation latency**, **sync latency**, and **latency until access is actually blocked**. An aggregate metric can mask a sensitive system that has not yet succeeded in revoking access.

## 16. Common Design Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Only updating department in the profile. | Old application permissions persist. | Compute target permissions and execute grants/revocations. |
| Only adding the new department group. | Privilege creep and SoD conflicts. | Remove old groups/permissions that are no longer valid. |
| Creating a new identity on department transfer. | Old history and accounts become unlinked. | Use a stable identity key and synchronize attributes. |
| Trusting self-reported department data. | Can escalate privileges via RBAC/ABAC. | Use authoritative sources and restrict edit rights. |
| Treating SCIM update success as full revocation. | Tokens, internal roles, API keys may remain. | Read back effective state and check non-SCIM access paths. |
| Ignoring direct permissions and nested groups. | Old roles continue being granted via other paths. | Calculate effective entitlements and grant provenance. |
| Skipping SoD checks when keeping handover access. | Permits conflicting operations. | Detect conflicts and govern exceptions. |
| Keeping old permissions "temporarily" with no expiration. | Residual access becomes permanent. | Time-bound exceptions and automatic revocation. |
| Ignoring admin/PAM accounts and service credentials. | Old privileged paths remain active. | Inventory, ownership handoff, privilege review. |
| Applying stale events in arrival order. | Can overwrite newer Mover or re-open access after Leaver. | Versioning/effective time, reconcile against source state. |
| Rolling back to old permissions when new grant fails. | Restores invalid access. | Handle missing access and exceptions per policy. |
| Not reconciling targets after commands. | Reports completion while permissions remain unchanged. | Readback, retry, and exception handling. |

## 17. Scenario Exercises

### Scenario 1 — Employee Still Accesses CRM After Team Transfer

Mai transfers to Finance. HRIS and IdP display the new department accurately. However, Mai can still view customer information in CRM because of a directly assigned permission.

**Question:** Why didn't syncing department and IdP groups solve the issue? What data must be collected to find the remaining grant path?

**Hint:** check direct roles, nested groups, internal CRM authorization, separate accounts, active sessions, and target access policy; only mark complete after verifying effective permissions in CRM.

### Scenario 2 — Handover Access Causes an SoD Conflict

An employee moves from transaction processing to financial approval. The system plans to retain old permissions for 30 days, yet the new permissions allow approving the exact transactions the old permissions can create.

**Question:** Should both permissions be allowed? What control mechanisms are needed?

**Hint:** analyze SoD before granting new access; consider blocking the combination, segregating operations per transaction, or an exception with independent approval and suitable compensating controls. Do not treat a 30-day expiry as sufficient to resolve the conflict.

### Scenario 3 — Mover Event Arrives After Leaver

An employee leaves the company at 09:00. At 10:00, the IAM system receives a department transfer message effective the previous day. The connector prepares to add new permission groups.

**Question:** What can happen if this message is blindly applied? What data must be used to prevent re-opening permissions?

**Hint:** check source version, effective time, and current personnel status; a stale event must never reactivate a Leaver identity.

### Scenario 4 — Team Transfer While Workload Continues Running

An engineer moves from Platform to Data. They previously managed a production deployment service account for the Platform team.

**Question:** Should the service account be deleted immediately? How should the engineer's permissions and the service credentials be handled?

**Hint:** determine if the workload remains valid, transfer ownership, revoke unnecessary personal permissions, assess rotation for secrets the engineer could read, review service account permissions, and retain audit records.

### Scenario 5 — Department Renamed Without Business Changes

Due to restructuring, code `SALES_NORTH` changes to `COMMERCIAL_NORTH`; employee duties, manager, systems, and data scope remain identical.

**Question:** Should all permissions be deleted and re-granted? How do you determine changes with real impact?

**Hint:** use organizational mapping and authoritative role data; compare before/after target access. Avoid unnecessary permission churn while still logging the event and reconciling.

## 18. Department Transfer Implementation Checklist

When designing or operating a Mover flow, verify:

1. Does the department transfer event come from a trusted source with a clear **effective timestamp**?
2. Are the identity and accounts mapped via a **stable ID**?
3. Are department, manager, role, project, and contract attributes updated from valid sources?
4. Have **target permissions** been calculated from RBAC/ABAC and active approved exceptions?
5. Have **SoD**, privileged access, admin accounts, and indirect escalation paths been checked?
6. Have permissions to **grant, keep, remove, and temporarily retain with limits** been listed for each application?
7. Does handover retention have an owner, approval, scope, and expiration date?
8. Have applications using local accounts, direct roles, API keys, and separate sessions been accounted for?
9. Have SCIM/API connectors updated the objects supported by target systems accurately?
10. Have permissions granted via nested groups or multiple sources been evaluated by **effective access**?
11. Does the workflow guard against duplicate processing, out-of-order events, and overwriting newer states?
12. Is there a plan when an application cannot revoke automatically or loses connectivity?
13. Has actual state been **read back**, failures tracked, and completion withheld while wrong permissions remain?
14. Is audit stored from source event to policy decision and per-target outcome?
15. Have ownership/credentials of service accounts previously managed by the employee been reviewed?
16. Are there metrics tracking **revocation latency** and residual access after Mover?

## Conclusion

**Department transfer in the Mover lifecycle** is an IAM event that transitions an identity's permissions and responsibilities. The problem does not end by writing the new `department` to the IdP; the organization must use authoritative data to **recalculate target permissions**, grant valid access for new duties, **revoke old access**, manage handover exceptions, and check separation of duties conflicts.

**RBAC/ABAC** express policies, **IdP and SSO** support authentication and attribute distribution, **SCIM/connectors** synchronize accounts and groups, while **IAM/IGA, PAM, auditing, and reconciliation** govern permissions and prove outcomes in target systems. When every Mover event compares **target permissions against actual permissions** and resolves drift to completion, the organization reduces residual access while enabling employees to work effectively in their new departments.
