# Approver in an Approval Workflow: Access Approvers in the IAM Identity Lifecycle

> **Chapter: Approval workflow.** In an **Identity and Access Management (IAM)** system, an **Approver** is a person or role authorized by the organization to **decide whether to approve or reject an access request within their assigned scope of authority**. An approver may be a direct manager, application owner, data owner, security officer, or privileged access approver. This role is distinct from the requester submitting the request, the beneficiary who will use the access, and the system performing provisioning. In the **Joiner–Mover–Leaver** lifecycle, determining **the right approver, right scope, right time, and right evidence** is critical to granting least privilege, adjusting access upon role changes, and preventing re-granting revoked access.

## Learning Objectives

After this lesson, you will be able to:

1. Explain what an **Approver** is and distinguish among the requester, beneficiary, approver, entitlement owner, workflow operator, and execution system.
2. Determine **who has approval authority** based on resource, action, sensitivity level, tenant, identity type, and Joiner–Mover–Leaver stage.
3. Design mechanisms for **approver resolution**, fallback, delegation, multi-level approval, quorum, timeout, and escalation without opening self-approval paths.
4. Apply **Separation of Duties (SoD)**, prevent conflicts of interest, enforce authority boundaries, and use time-bound approvals.
5. Understand that an approval decision is an **input to authorization/provisioning**, and does not itself create effective access or replace authentication and policy checks.
6. Connect approvers with **HR, IAM/IGA, IdP, SSO, SCIM, RBAC/ABAC, PAM**, service accounts, and JML events.
7. Design testing, audit logs, asynchronous edge-case handling, and reconciliation across **requested–approved–provisioned–effective access**.

## 1. What Is an Approver?

Suppose employee Lan needs read access to budget reports in the Finance application. Lan can open a form and submit a request, but **Lan needing access does not mean Lan can grant it to herself**. The workflow may route the request to the Finance data owner for review:

- **Lan** is the person who receives access if approved (**beneficiary**).
- **The form submitter** may be Lan or a support staff member acting on Lan's behalf (**requester**).
- **Finance data owner** is the **approver** authorized for that type of data.
- **The IAM/IGA workflow** manages request state and evaluates approval rules.
- **The SCIM connector or application API** executes entitlement provisioning once conditions are met.
- **The Finance application** decides and enforces permissions when Lan actually calls the API.

Therefore, an Approver **makes an authoritative business decision** in a specific workflow; they are not a component that automatically overrides security rules or directly manipulates accounts.

### A Scoped Decision

A valid approval must cover all dimensions:

| Dimension | Example | Approver's question |
| --- | --- | --- |
| **Beneficiary** | IAM:ID-LAN-2041 | Who actually receives the access? |
| **Resource** | FinanceReports in tenant-b | Which system and data does the access affect? |
| **Action/entitlement** | report.read, not report.export | Is the requested permission level necessary? |
| **Business justification** | Cost reconciliation for project P-17 | Is the purpose valid and still needed? |
| **Time window** | Dec 01–31, 2026 | When is access needed and for how long? |
| **Risk/SoD** | Sensitive financial data | Are there Separation of Duties conflicts or other risks? |
| **Approver authority** | Finance data owner for tenant-b | Is the approver truly accountable for this scope? |
| **Policy version** | policy-finance-v12 | Which policy governs this approval? |

Clicking **Approve** does not authorize every action in the same system, every tenant, or indefinitely. When scope changes materially, approval conditions must be re-evaluated.

## 2. Distinguishing Commonly Confused Roles

| Role | Responsibility | Must not do by default |
| --- | --- | --- |
| **Requester** | Creates the request and provides justification. | Self-approve simply because they created the request. |
| **Beneficiary / subject** | Identity that will use the access once granted. | Alter policy or be permitted before the workflow completes. |
| **Approver** | Approves/rejects within assigned scope; states rationale when needed. | Approve across all tenants, all permissions, or bypass hard security guards. |
| **Line manager** | Confirms job need and reporting relationship. | Automatically decide access to all sensitive data. |
| **Application owner** | Confirms access per owned application/entitlements. | Automatically verify identity proofing or approve security exceptions. |
| **Data owner** | Confirms access to datasets and classifications. | Bypass SoD, legal hold, or mandatory policies. |
| **Security/PAM approver** | Evaluates risk and scoped privileged requests. | Grant permanent full privileges for a single incident. |
| **Workflow administrator** | Configures flows, resolves errors, and manages queues. | Use admin privileges to approve on behalf of owners without delegation. |
| **Provisioning connector** | Sends account/group/role changes to the target. | Decide on its own who should receive access outside policy. |
| **Policy Decision Point (PDP)** | Evaluates runtime policy against current attributes. | Treat an old approval as Permit for every request. |
| **Policy Enforcement Point (PEP)** | Blocks/allows at the API or resource. | Skip authorization checks because the workflow reported APPROVED. |

For example: Lan's manager confirms Lan is assigned to project P-17; however, permission to **read payroll data** may still require **data owner approval** and Security policy. Two decisions evaluate **two different conditions** and cannot be arbitrarily substituted.

### Approval Differs from Access Certification

- **Access request approval:** evaluates a new or modified access request before provisioning.
- **Access certification/attestation:** periodically reviews whether **existing** access is still needed; the reviewer may differ from the initial approver.
- **Emergency approval:** decision under an emergency workflow with bounded scope, duration, and compensating controls.
- **Authorization Permit:** decision outcome when exercising a permission on a resource; must evaluate policy and context.

One person may hold multiple roles in an organization, but the system must check **functional independence and conflicts of interest** on each request.

## 3. Common Types of Approvers

| Approver type | Suitable requests | Control checkpoint |
| --- | --- | --- |
| **Manager approver** | Basic access related to employee duties. | Verify reporting relationship and current job need. |
| **Entitlement owner** | Permissions belonging to a specific application role or permission. | Understand permission semantics and granted scope. |
| **Application/system owner** | Application accounts or administrative functions. | Application and tenant scope; not necessarily all data inside. |
| **Data owner/steward** | Sensitive data access or export. | Classification level, purpose, data minimization, duration. |
| **Project/resource owner** | Access to projects, environments, repositories, or namespaces. | Correct project, expiry, and accountability. |
| **Security/IAM approver** | Privileged access, security exceptions, policy risk. | SoD, least privilege, MFA/PAM conditions, hard guards. |
| **Service/workload owner** | API permissions for bots/service principals. | Service purpose, environment, secret owner, token scope. |
| **Contractor/vendor sponsor** | Time-bound third-party access. | Valid contract, internal accountability, sponsor, endAt. |
| **Compliance/legal approver** | Access subject to regulatory or legal process constraints. | Strictly within clearly defined organizational rules. |

**There is no universal rule that the Manager is always the final approver.** Organizations must establish an **approval authority matrix** by access type and risk tier.

### Example Approval Matrix

| Request | Step 1 | Step 2 | Additional conditions |
| --- | --- | --- | --- |
| Low-risk birthright entitlement | May be auto-granted by policy. | No human approver needed if policy allows. | Valid JML, identity, and job conditions. |
| View project reports | Manager or project owner per policy. | Data owner if data is sensitive. | Scoped to project/tenant and endAt. |
| Export customer data | Manager confirms need. | Data owner approves. | Compliance conditions, export scope, and logging. |
| Production admin access | Manager/resource owner. | Independent Security/PAM approver. | SoD, JIT, strong MFA, session recording where needed. |
| Contractor access | Internal sponsor. | Application/data owner by risk tier. | Valid contract, expiry not exceeding endAt. |
| Workload production deploy | Service owner. | Platform/security owner per policy. | Workload identity, environment, pipeline approval. |
| Emergency break-glass | Pre-approved emergency process. | Post-review and policy notifications. | Scope, alerts, documentation, and strict limits. |

This table illustrates assignment patterns. In practice, multiple levels may vary; do not use this table as a basis to auto-grant access unless formally approved by the organization.

## 4. Approver Authority: Authority Must Be Verified

An account named "Manager" or "Admin" does not prove approval authority. **Approval authority** is a governed relationship between an identity and a **scope of decision types**, for example:

~~~text
approverAuthority = {
    approverIdentityId,
    approvalType,
    resourceScope,
    tenantScope,
    maximumRiskLevel,
    validFrom,
    validUntil,
    delegationStatus,
    sourceVersion
}
~~~

This is a conceptual model. Authority may originate from:

- HR organizational management hierarchy.
- A governed application/data/resource owner registry.
- IGA policies, PAP assignments, or Workflow Approver roles.
- Valid, time-bound delegation decisions.
- Approved privileged/security governance processes.

### Checks Required When Clicking Approve

1. **Right identity:** the actor is authenticated and mapped to `approverIdentityId`.
2. **Active status:** the approver is not TERMINATED or SUSPENDED for approval duties.
3. **Right role and scope:** authority covers the exact entitlement, resource, tenant, and request risk.
4. **Independence per SoD:** the approver is not the beneficiary or conflicted under policy.
5. **Within validity window:** approval authority or delegation has not expired.
6. **Appropriate authentication assurance:** sensitive decisions may require re-authentication/step-up.
7. **Matching request version:** scope, beneficiary, policy, and approval route have not changed since opening the screen.
8. **Not already finalized:** request has not been cancelled, rejected, expired, or validly decided.

**Do not check authority only when creating the approval task.** While the task awaits review, a manager might transfer departments or leave; **recheck authority at decision time**.

### Identity and Account Mapping

~~~text
HR Manager        : HRIS:EMP-009
IAM Approver      : IAM:ID-009
IdP account       : issuer-a / sub-220
Workflow actor    : workflow-user-009

HR Beneficiary    : HRIS:EMP-2041
IAM Beneficiary   : IAM:ID-2041
Target SCIM user  : tenant-b / scim-user-881
~~~

These are separate namespaces. Do not compare solely by email or `displayName` to determine that "the approver is not the beneficiary": one person may have multiple admin accounts, email aliases, or linked identities.

## 5. How Are Approvers Selected? Approver Resolution

**Approver resolution** is the process of finding the right authorized person/group to receive a task based on **request type, entitlement, resource, owner, manager, risk, tenant, and current policy version**.

~~~mermaid
flowchart TD
    R["Request: beneficiary, action,<br/>entitlement, resource, tenant, endAt"] --> V["Validate identity + JML<br/>requester / beneficiary"]
    V --> P["Look up approval policy<br/>by entitlement + risk"]
    P --> S["Resolve authority<br/>manager / owner / security"]
    S --> C{"Source + mapping<br/>accurate and fresh?"}
    C -->|No| X["BLOCKED_RESOLUTION<br/>route to owner handling"]
    C -->|Yes| D["SoD, scope, active status,<br/>delegation validity"]
    D --> E{"Valid approver exists?"}
    E -->|No| X
    E -->|Yes| T["Create approval tasks<br/>with right order/quorum"]
    T --> A["Approver authenticates,<br/>decides on request version"]
    A --> G["Aggregate decisions<br/>per policy"]
    G --> F{"Approval criteria met?"}
    F -->|Yes| W["Provision per scope<br/>and run readback"]
    F -->|No| Z["DENIED / PENDING / EXPIRED<br/>do not auto-grant"]
~~~

### Approver Selection Steps

1. Identify the **resource owner** and **entitlement owner** by ID from authoritative registries.
2. Check whether the entitlement requires **manager approval**, **owner approval**, **security approval**, or a combination.
3. Resolve each role to an **eligible individual** in the proper tenant/scope.
4. Exclude the beneficiary/requester or anyone with an SoD conflict.
5. Apply valid delegation if present, without **expanding the delegator's scope**.
6. Verify the approver is ACTIVE, still holds accountability, and does not exceed risk limits.
7. Generate the task with request version, deadline, policy version, and evidence.
8. If resolution fails, **do not pick an arbitrary manager or auto-approve**.

### The Manager Chain Is Not Always a Clean Tree

HR data may contain:

- Empty Manager ID for CEOs, service accounts, or vacant positions.
- Managers who have already left (Leaver) before HR updates records.
- Management cycles `A → B → A` due to corrupted data.
- Manager and beneficiary mapped to the same identity.
- Matrix organization employees with multiple project managers.
- Managers in a different tenant/legal entity unauthorized to approve target resources.

**Cycle detection, depth limits**, source precedence, and authorized escalation paths are required. Never use the trick "if manager is empty, requester self-approves."

## 6. Approval Authority Is Not Blanket Admin Authority

An approver can **approve an access grant** without being permitted to manipulate accounts directly. Conversely, an admin can manage technical workflow configuration while **having no authority to make business approval decisions**.

For example:

~~~text
Lan requests: CRM.CustomerExport in tenant-b

Resource owner:
    may make business decision on CustomerExport access

Workflow operator:
    may edit notification configs, retry queues
    DOES NOT have default permission to Approve for resource owner

Provisioning service:
    may call SCIM/API using service credentials
    MUST NOT create a grant without approval

CRM API:
    must evaluate effective permissions and resource policy
    not trust workflow state=APPROVED alone
~~~

**The principle of least privilege** also applies to approvers: do not grant sweeping "Approve All Requests" permissions merely for operator convenience. Authority can be scoped by application, tenant, risk, action, and time.

## 7. SoD: No Self-Approval and Preventing Conflicts of Interest

**Separation of Duties (SoD)** is a set of controls preventing a single person from initiating, approving, and executing a risky action, or both creating and approving the same transaction.

### Cases to Address

| Case | Desired control |
| --- | --- |
| Beneficiary is the approver for sensitive access. | Deny self-approval; route to an independent level. |
| Requester is an approver requesting for someone else. | Decide per policy; high risk may require an independent approver. |
| Approver holds multiple accounts (normal/admin). | SoD compares against the **same IAM identity**, not username alone. |
| Approver and beneficiary are the same person via alias/tenant. | Resolve identity links and block if SoD scope forbids. |
| Approver also manually executes provisioning. | Separate duties or apply compensating/dual control per risk. |
| Manager and resource owner are the same person. | If policy requires **two independent individuals**, one person cannot count as two votes. |
| Permission allowing editing of approval system policy. | Restrict privilege escalation and tampering with routes/approvals. |

### Violation Example

~~~text
Request:
    requesterIdentity = ID-LAN-2041
    beneficiaryIdentity = ID-LAN-2041
    entitlement = GlobalAdmin

Resolved task:
    approverIdentity = ID-LAN-2041

Required:
    REJECT_APPROVER_ASSIGNMENT
    reroute to independent authorized approver
    do not treat login from admin-lan as a different human
~~~

### Static and Dynamic SoD

- **Static SoD:** prohibits holding two conflicting roles simultaneously, such as access provisioner and reviewer of all one's own privileged grants.
- **Dynamic SoD:** allows holding two roles in the organization but prohibits performing both steps **on the same request**, such as requester and approver on the same request.

Not every workflow needs two approvers. However, where policy mandates independence, **quorum must count valid independent individuals**, not clicks or accounts.

## 8. One or Multiple Approvers? Sequential, Parallel, and Quorum

A workflow may have one approver, multiple approvers in sequence, or multiple approvers concurrently.

| Type | How it works | Example | Risk to control |
| --- | --- | --- | --- |
| **Single approver** | One decision suffices if authority and policy pass. | Low-risk project access. | Missing owner or self-approval. |
| **Sequential** | Level 1 approves before opening Level 2 task. | Manager → data owner → Security. | Request changes between steps; later level sees stale snapshot. |
| **Parallel, all-of** | Every mandatory approver must approve. | Independent data owner and Security. | Duplicate approver; one absence stalls flow. |
| **Parallel, any-of** | One of an authorized group suffices. | One of the designated resource owners. | Must ensure all group members hold equivalent authority. |
| **Quorum N-of-M** | At least N valid, independent persons per policy. | 2 of 3 designated board members. | Counting duplicate accounts, expired authority, stale votes. |
| **Risk-based route** | Route expands as permission/risk increases. | Viewer: owner; Admin: owner + Security. | Misclassifying risk to take an easier path. |

### Sequential Approval Example

~~~mermaid
sequenceDiagram
    actor Req as Requester
    participant WF as IGA / Workflow
    participant M as Manager
    participant O as Resource Owner
    participant S as Security Approver
    participant T as Target Application
    Req->>WF: Request production database.read
    WF->>WF: Resolve authority, SoD, scope, and JML
    WF->>M: Task 1: verify business need
    M-->>WF: Approve step 1
    WF->>O: Task 2: verify data and scope
    O-->>WF: Approve step 2
    WF->>S: Task 3: review risk/privilege
    S-->>WF: Approve step 3
    WF->>WF: Revalidate policy, identity, approval versions
    WF->>T: Provision approved access
    T-->>WF: Technical status
    WF->>T: Readback effective permissions
    T-->>WF: Verified / partial failure
~~~

A multi-level workflow is only secure if it explicitly specifies **rejection rules, quorum, timeouts, delegation eligibility, and request versioning**.

### Vote Aggregation Rules

Example **all-of** policy:

~~~text
required = {managerApproval, dataOwnerApproval, securityApproval}

if any required decision == REJECTED:
    final = REJECTED
else if any required task is invalid, expired or untrusted:
    final = NOT_APPROVED
else if every required task == APPROVED:
    final = APPROVED
else:
    final = PENDING
~~~

Do not apply this algorithm to every quorum type; **any-of, N-of-M, and mandatory guards** require dedicated logic. An "Approve" vote from an unauthorized user **must not count toward quorum**.

## 9. Delegation: Scoped Approval Delegation

An approver traveling or on leave may need to **delegate** decisions to someone else. Delegation must be a **verifiable relationship**, not merely forwarding an email.

### Data of a Delegation Record

~~~json
{
  "delegationId": "delegation-028",
  "delegatorIdentityId": "IAM:ID-OWNER-51",
  "delegateIdentityId": "IAM:ID-DEPUTY-62",
  "resourceScope": "finance-reports:tenant-b",
  "approvalTypes": ["REPORT_READ_ACCESS"],
  "maxRiskLevel": "MEDIUM",
  "validFrom": "2026-12-01T00:00:00+07:00",
  "validUntil": "2026-12-10T23:59:59+07:00",
  "approvedBy": "IAM:ID-GOVERNANCE-8",
  "status": "ACTIVE"
}
~~~

This is an illustrative schema, not a SCIM standard or vendor-specific API. Time bounds, scope, and risk must be checked against an explicit contract, especially when a request's effective period extends beyond the delegation period.

### Delegation Checks

1. The delegator actually holds original authority for the request scope.
2. Delegation is permitted for **that decision type**; privileged approvals may forbid delegation.
3. The delegate is ACTIVE, verified, and does not violate SoD.
4. Grants no broader scope than the delegator's authority and does not exceed `maxRiskLevel`.
5. Within the valid window; not revoked; from an approved source/configuration.
6. Audits both **actual actor** and **original authority/delegator**.
7. Prevents recursive delegation or creating circular/self-approval chains.

**Do not assign approve tasks to everyone on a team just because the primary approver is away.** If no valid delegate exists, follow an approved escalation route.

### Delegator Leaves Mid-Delegation

When a delegator loses authority due to Mover/Leaver, the system must evaluate delegation status per policy. Never assume delegated authority persists indefinitely after the underlying authority is revoked. Similarly, a suspended/Leaver delegate cannot continue making valid decisions.

## 10. Escalation, SLA, and Missing-Approver Scenarios

An approval task may stall due to an absent manager, missing owner, IdP integration outage, or SLA breach.

### Proper Handling

| Situation | Desired behavior |
| --- | --- |
| Approver does not open task on time | Send reminders; then escalate per escalation policy. |
| Manager does not exist / HR empty | Stop auto-resolution and route to an authorized owner. |
| Resource owner has left (Leaver) | Query current owner source; do not trust stale lists. |
| Approver is SUSPENDED | Do not accept decisions; reroute per policy. |
| Delegation expired | Disallow delegate approval; validly reassign. |
| Task exceeds deadline | Expire/cancel or initiate review process per policy. |
| Requester marks urgent | Use approved emergency flow; do not skip steps arbitrarily. |
| IdP/IGA unavailable | Do not treat timeout as Approval; record failure state and recover. |

**Auto-approve on timeout** is a dangerous anti-pattern for sensitive permissions. An SLA is a processing target, not an excuse to turn the absence of a decision into approval.

### Escalation Must Not Self-Elevate Authority

For example, a manager has not approved after 48 hours. The workflow may escalate the task to a designated alternate or higher-level manager per verified HR structure. However, "higher level" **does not automatically confer authority to approve all data**. Verify **approval type, tenant, resource scope, and SoD** for the escalation recipient.

### Distinguishing Retry and Escalation

- **Retry:** re-executing a technical operation on transient error, such as sending a notification or calling an API.
- **Escalation:** changing the accountable decision maker/level per policy.
- **Reassignment:** transferring an unfinished task to another authorized approver.
- **Reapproval:** generating a new decision because request, policy, entitlement, or context changed.

Never use a retry event to fabricate a new approval vote.

## 11. Approve/Reject Decisions Must Bind to a Request Snapshot

**What the approver sees must match what the system intends to provision.** If a request changes after the approver opens the screen, the old vote must not be assumed valid.

### Fields That Must Be Bound

| Field | Role |
| --- | --- |
| **requestId, requestVersion** | Prevents confirming a modified request. |
| **beneficiary identityId** | Right identity receiving access. |
| **resourceId, tenantId, environment** | Right resource and scope. |
| **requested entitlement/actions** | Prevents granting broader access than approved. |
| **startAt/endAt** | Prevents extending duration after decision. |
| **business justification** | Provides business basis and auditability. |
| **risk classification** | Selects proper route and assurance. |
| **policyVersion/approvalRouteVersion** | Records the applied rules. |
| **actor identity, authority source** | Who decided and whence their authority derives. |
| **decision time, reason code** | Auditing and dispute resolution. |

### Example of Request Changing Between Levels

~~~text
Request version 7:
    entitlement = REPORT_READ
    tenant = tenant-b
    endAt = 2026-12-31

Manager Approves version 7.

Requester edits request:
    entitlement = REPORT_EXPORT_ADMIN
    endAt = 2027-12-31
Request version 8.

Invalid:
    reusing manager approval(version 7) for version 8.

Valid:
    re-evaluate route, risk, policy;
    require reapproval for material changes.
~~~

**Approval binding** binds the vote to the exact reviewed scope. Transaction versions, optimistic locking, and a request hash/fingerprint of critical fields can be used; avoid printing sensitive data into logs.

## 12. Approved Does Not Mean Provisioned or Effective

An **APPROVED** outcome only states that approval conditions were met at evaluation time. It **does not prove** the connector granted the right role or the application permits the right scoped access.

~~~mermaid
flowchart LR
    R["REQUESTED<br/>needs access"] --> A["APPROVED<br/>decisions complete"]
    A --> P["PROVISIONING<br/>SCIM/API/PAM"]
    P --> O["OBSERVED<br/>role/group/credential"]
    O --> E["EFFECTIVE<br/>API/Resource Server"]
    E --> V["VERIFIED<br/>per policy"]
    A --> F["CANCELLED / SUPERSEDED<br/>if data changed"]
    P --> X["PARTIAL_FAILURE<br/>readback incomplete"]
    O --> X
~~~

### Four Layers to Distinguish

| Layer | Question | Failure example |
| --- | --- | --- |
| **Requested** | What did the user ask for? | Unclear request scope or wrong beneficiary. |
| **Approved** | Did authorized Approvers approve the exact scope? | Self-approval, missing second approval, expired approval. |
| **Provisioned/observed** | Was the target account/role/group updated? | SCIM timeout, wrong User mapping, duplicate grant. |
| **Effective access** | Which actions can the subject actually perform? | Local roles, stale session/token, or differing resource policy. |

Immediately after collecting all votes, the workflow must still **revalidate lifecycle state, approval validity, policy, `sourceVersion`, and SoD** before sending a grant. A Leaver taking effect while awaiting approval can invalidate prior votes from being used for provisioning.

### Do Not Confuse Approved with Permit

Someone approved for `report.read` today must still have the API check:

- Is the subject validly authenticated?
- Does the access token carry the proper audience/scope?
- Does the resource match the permitted tenant and classification?
- Is the entitlement still valid or revoked after Mover/Leaver?
- Are additional ABAC/PBAC conditions such as session assurance or expiration satisfied?

**Approval is business evidence for provisioning, not a substitute for runtime authorization controls.**

## 13. Approvers in Joiner: Right Person, Right Time

**Joiner** is the process of verifying a new person, preparing identities/accounts, and granting required access when the employment relationship takes effect. An approver may approve access **before the start date** for preparation, but creating an account and **enabling business access** occur at different times.

### Onboarding Example

~~~text
HR startAt            : 2026-12-01T09:00:00+07:00
Identity createdAt    : 2026-11-27
Access request raised : 2026-11-28
Manager approvedAt    : 2026-11-28
Data owner approvedAt : 2026-11-29

Approved grant:
    report.read tenant-b
    activation not before HR startAt
    endAt <= contract/policy boundary
~~~

In this example, valid votes may be stored before activation date, but **must not automatically enable `report.read` access starting Nov 28**. The workflow must check `startAt`, identity proofing, account binding, and policy before making the entitlement effective.

### What Must an Approver Verify?

1. The beneficiary is accurately linked to the HR identity, without colliding with someone else.
2. Manager/project owner is resolved from an authoritative source, not solely from an email typed in a form.
3. Roles and entitlements genuinely serve the **upcoming** position, rather than cloning all permissions of a predecessor.
4. Whether birthright permissions need human approval or can be auto-granted per policy; avoid unnecessary approval burden.
5. Sensitive permissions are approved by data/application/security owners for the exact scope and duration.
6. Pre-provisioning accounts does not cause applications to open access prematurely.
7. Requests are cancelled if the Joiner is rescinded, start date is delayed, or proofing fails policy.

### When the Start Date Changes

If HR pushes back `startAt`, **the approver decision may remain valid business evidence**, but activation conditions must be recalculated using the new date. If an old job still uses the previous `startAt`, the user may receive access early. Designs should carry **HR `sourceVersion`/`effectiveAt`** into provisioning conditions and recheck prior to granting.

## 14. Approvers in Mover: Both Beneficiary Access and Approval Authority Change

**Mover** does not only change the requester's department; it can change **the manager, owner, and approver authority**. Two independent axes must therefore be handled:

1. **Access a person receives:** after Mover, old entitlements may no longer be valid; new entitlements must be approved per the new role and risk.
2. **Approval authority a person holds:** an approver transferring off a team or losing ownership must not continue approving requests outside their new authority.

### Role Change Example

Lan transfers from Support to Finance at 09:00:

| Entity | Before Mover | After Mover | What workflow must do |
| --- | --- | --- | --- |
| Lan — beneficiary | Held SupportTicketAdmin. | Allowed to view FinanceReports per new role when eligible. | Revoke Support access, open Finance request via new route. |
| Lan's manager | Support Manager. | Finance Manager. | Re-resolve manager approver from active HR record. |
| Project owner | Support Project Owner. | Finance Data Owner. | Route request to the proper data owner. |
| Lan — if also a Support approver | Approved a set of Support requests. | No longer holds that duty. | Revoke authority and reassign pending tasks. |
| Old tokens/groups | Carried SupportAdmin claim or membership. | No longer justified. | Reconcile IdP/SCIM/app and verify runtime permissions. |

### Pending Approval When Manager Changes

Suppose a request was routed to the old manager at 08:00, and at 09:00 the reporting relationship changes. Before the old manager clicks Approve, the workflow must **check authority as required at that moment by policy**. Options include:

- Cancel the old task and generate a new task for the current manager.
- Retain a completed step's decision if policy allows and scope has not changed, while verifying subsequent steps.
- Require **reapproval** if job nature, owner, or risk changed.

Do not rigidly decree that every decision by a pre-Mover manager is retroactively void. **A decision valid when it occurred is historical audit data**; whether it remains sufficient to justify a new grant is a separate policy question.

### Avoid Adding Access Without Revoking Old Access

A Mover workflow that only approves FinanceReader without addressing old SupportAdmin can create **privilege accumulation**. The process should compute new **desired access**, plan revocation of inappropriate permissions, and grant new access per policy. Approvers only authorize the new scope; they cannot make stale entitlements valid again.

## 15. Approvers in Leaver: Departing Approver and Departing Beneficiary

**Leaver** has two impacts to consider separately:

- **Beneficiary Leaver:** all unprovisioned or no-longer-valid approvals must be blocked; provisioned access must be revoked per policy.
- **Approver Leaver:** revoke **approval authority**, delegations, and the ability to make new decisions; incomplete tasks must be validly rerouted.

### When the Beneficiary Leaves

~~~mermaid
flowchart TD
    L["Effective HR Leaver<br/>identityId + sourceVersion"] --> A["Mark identity no longer eligible"]
    A --> B["Cancel/supersede pending requests<br/>and block new entitlement grants"]
    B --> C["Revoke provisioned access<br/>IdP, SCIM, PAM, app API"]
    C --> D["Revoke/limit sessions<br/>tokens and credentials per policy"]
    D --> E["Readback at target<br/>and verify effective access"]
    E --> F{"Revocation boundary met?"}
    F -->|Yes| G["VERIFIED + audit"]
    F -->|No| H["PARTIAL_FAILURE<br/>owner, retry, containment"]
~~~

**Completed approvals do not outrank the Leaver guard.** A provisioning worker receiving yesterday's Approved vote must verify current status before granting access today. Residual access via JWT, cookies, PATs, or local admin accounts must be addressed separately.

### When the Approver Leaves

1. Block sign-in and revoke new approval permissions per identity lifecycle.
2. Cancel/revoke delegations dependent on lost authority per policy.
3. Locate pending tasks and transfer them to a new, authorized, independent approver.
4. Never automatically reassign tasks to the beneficiary or an arbitrary user.
5. Preserve the history of previously valid decisions for auditing.
6. For unprovisioned requests, revalidate policy, risk, owner, and approvals before granting.
7. Transfer data/application ownership and avoid orphaned queues.

**Do not delete everyone else's access solely because a past approver left.** Evaluate whether validly approved grants remain needed; verify current owners, reviews, and policies. Conversely, do not indefinitely honor old approvals to create new grants.

### Leaver with Requests Awaiting Callback

~~~text
v44: Joiner creates request REQ-7
v45: Manager approves REQ-7
v46: Leaver makes beneficiary TERMINATED

Late callback:
    Resource owner approves REQ-7 based on stale email

Required:
    request REQ-7 must not provision new access
    callback rejected/superseded or recorded as ineffective
    workflow audits v46 lifecycle decision
~~~

**Refusing provisioning after Leaver is a security condition**, not merely changing the UI request status to CANCELLED.

## 16. Special Cases: Rehire, Contractors, and Owner Changes

### Rehire

When a person is rehired, old identities and accounts may be linked per policy, but **approval history must not automatically restore access**. New role, new manager, scope, and current duration must be evaluated. Admin privileges or exceptions from a previous employment period do not automatically reactivate.

### Contractor/Vendor

For contractors or partners, an **internal sponsor** is typically accountable for justifying access needs, while application/data owners check scope. Approvers must confirm:

- The contract and sponsor remain active.
- Access applies solely to the assigned project, tenant, or data.
- `endAt` does not exceed contract duration or policy limits.
- A revocation plan exists when the sponsor changes, contractor engagement ends, or contact is lost.
- External users are individually identified without sharing unaccountable accounts.

### Owner/Manager Changes

An owner leaving a team can create an **orphan approval queue**. Systems should maintain an authoritative owner registry, version updates, and owner-transfer processes rather than relying on static group names in email notifications. If no trustworthy owner can be resolved, the status must be **RESOLUTION_BLOCKED**, not auto-approve.

## 17. Approvers for Privileged Access, PAM/JIT, and Break-Glass

Permissions such as **GlobalAdmin, ProductionDeploy, SecretRotate, and DatabaseRoot** carry higher risk than routine document reading. Approval may require:

| Control | Example |
| --- | --- |
| Resource owner approval | Platform owner confirms production operation is necessary. |
| Security/PAM approval | Confirms privileged policy, SoD, and least privilege. |
| Just-in-Time (JIT) | Activates permissions only during the required timeframe. |
| Just Enough Administration (JEA) | Permits only approved commands/actions. |
| Phishing-resistant MFA/step-up | Re-authenticates with appropriate assurance before admin sessions. |
| Session logging/recording | Provides evidence of actions, per law/policy. |
| Post-use review | Verifies permissions expired and sessions/credentials were handled. |

### Approvers Cannot Replace PAM

A decision approving GlobalAdmin for 30 minutes **does not guarantee** PAM automatically expires access after 30 minutes or invalidates issued cloud sessions. PAM/Resource Servers must enforce time bounds, revoke tokens/roles/sessions where supported, and record outcomes. Do not mark completion simply because a request was approved.

### Break-Glass

Emergency access may require a different decision flow when the IdP/PAM or standard approver flow is unavailable. However, it must be a **pre-designed and pre-approved process** with minimal scope, incident-resilient authentication, alerts, and post-event review.

**Never write a rule saying:** "If PDP or approver times out, auto-grant admin." Availability must not be bought by dropping all security constraints.

### Revoking Authority of Privileged Approvers

Someone previously authorized to approve production access who changed roles must have that authority removed, even if they still have an SSO account and belong to an old Group. The approval workflow must evaluate **effective approver authority**, not merely a role claim from an old login session.

## 18. Approvers for Service Accounts and Workload Identities

Machine identities do not have a direct HR manager like human employees. Workflows granting access to a service principal or workload must rely on **service owner, platform owner, security policy, and workload trust**.

For example, a CI pipeline wants production deployment permissions:

~~~text
Beneficiary        = workload:payments-deployer
Requester          = team:PaymentPlatform
ServiceOwner       = IAM:ID-SERVICE-OWNER
ResourceOwner      = PlatformProductionOwner
RequestedAction    = deploy.update
RequestedResource  = production/payments-namespace
Authentication     = workload federation / controlled identity
EndAt              = per service/grant lifecycle
~~~

### Questions the Approver Must Answer

1. Is the workload in the service registry and still active?
2. Is the service owner authorized and still accountable?
3. From which environment/trust source does deployment run; is there staging-to-production risk?
4. Can permissions be scoped by namespace, repository, queue, or API audience?
5. Can credentials use federation/short-lived tokens instead of long-lived secrets?
6. Is separate approval required for production deployment and Separation of Duties where needed?
7. How will permissions/credentials be revoked when the service is decommissioned?

**When a human service owner leaves**, do not automatically delete a validly running production bot; instead, transfer ownership, review grants, rotate credentials known to that person, and revoke personal permissions that are no longer eligible. The new approver must be resolved from **current service ownership**, not an HR manager for a machine account.

## 19. IdP/SSO, SCIM, RBAC/ABAC, and Approval Workflows

Access approval workflows typically integrate multiple systems; each proves only part of the picture:

| System/layer | How does it participate? | What does it NOT prove? |
| --- | --- | --- |
| **HR/source of truth** | Provides manager, status, JML effective dates. | That a manager is authorized to approve all data. |
| **IAM/IGA** | Manages identity mapping, requests, approvals, SoD, reviews. | That a Grant reached the target and permissions converged. |
| **IdP/SSO (OIDC/SAML)** | Authenticates approver, provides session/assurance. | That a signed-in user is allowed to approve any request. |
| **SCIM User/Group** | Syncs accounts and memberships in SaaS. | That the vote was properly approved or local roles expired. |
| **RBAC** | Assigns roles/permissions to approver and beneficiary. | That a right role bypasses scope, tenant, or SoD. |
| **ABAC/PBAC** | Evaluates policies, attributes, context, and hard guards. | That decisions apply to every resource without a PEP. |
| **PAM/PIM** | Manages privileged access activation and sessions. | That all old tokens/credentials revoke immediately. |
| **Resource Server/App** | Enforces permissions by token, role, and current policy. | That initial approval state suffices for all later requests. |

### Approvers Must Authenticate and Also Be Authorized

Suppose an approver signs in with SSO and MFA. The system must **verify the token/SSO session for exact issuer, subject, audience, and context** per protocol. Then check **approver entitlement/authority**, rather than relying solely on a browser-submitted claim in the request.

An OIDC ID token or SAML assertion **is not** a license to approve every entitlement. High authentication assurance protects sensitive decisions, but does not replace authority/scope.

### SCIM Does Not Carry "Approved" as a System-Wide Guarantee

Once a request is approved, a SCIM connector may add a User to a Group. However:

- The local SCIM User ID may differ from the IAM `identityId`.
- A Group may represent organizational data rather than an actual permission.
- Apps may have direct roles and local sessions outside SCIM.
- Tokens issued before Mover/Leaver may still carry stale roles.

The workflow must verify the **right beneficiary/target Group/tenant**, then reconcile permissions after provisioning instead of treating HTTP 200/204 as proof of correct access.

## 20. State Machine and Concurrency Handling for Approval Tasks

The request lifecycle and individual approval task lifecycles should be separated.

### Illustrative Request States

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: Submit and validate
    PENDING_APPROVAL --> APPROVED: Sufficient valid votes / policy passed
    PENDING_APPROVAL --> REJECTED: Rejected per workflow policy
    PENDING_APPROVAL --> EXPIRED: Overdue / policy
    PENDING_APPROVAL --> CANCELLED: User/owner cancelled or Leaver
    PENDING_APPROVAL --> RESOLUTION_BLOCKED: No trusted approver found
    RESOLUTION_BLOCKED --> PENDING_APPROVAL: Valid re-resolution
    APPROVED --> PROVISIONING: Revalidate and send grant
    APPROVED --> SUPERSEDED: Request/JML/policy changed
    PROVISIONING --> VERIFIED: Readback and access meet requirements
    PROVISIONING --> PARTIAL_FAILURE: Target not converged
    PARTIAL_FAILURE --> VERIFIED: Reconcile succeeded
    PARTIAL_FAILURE --> CANCELLED: Withdraw request and handle revocation
    VERIFIED --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
    SUPERSEDED --> [*]
~~~

These names are **illustrative internal states**, not mandatory enums in an IGA product. Real systems may have deeper states such as `PENDING_REASSIGNMENT`, `POLICY_REVIEW`, or `PARTIALLY_APPROVED`.

### Concurrency Risks

| Race | Possible consequence | Control |
| --- | --- | --- |
| Two approvers click decide on the same task simultaneously. | Duplicate decisions or overwrites. | Transaction/version check, terminal state, and idempotency key. |
| Approver clicks Approve just as requester edits scope. | Approval applies to permissions different from what was seen. | Request version/hash binding; reject stale decisions. |
| Manager undergoes Mover while task is pending. | Person without authority still approves. | Revalidate JML/authority at commit time. |
| Beneficiary becomes Leaver when request nearly has enough votes. | Grant issued to departed person. | Leaver guard before grant, version checks. |
| Duplicate callback/email action. | Task counted multiple times. | Idempotent decision store, distinct identity count. |
| Async job provisions access after request was cancelled. | Access re-granted against policy. | Recheck current state and `sourceVersion` in worker. |
| API times out after granting access. | Retry creates duplicate grant or false failure. | Readback, idempotency, compensation. |

**Do not merely disable the UI Approve button** and assume races are gone. The server must protect transactions and verify actor/authority on every decision request.

## 21. Data Model, Pseudocode, and Illustrative API

### Bound Request and Decision

~~~json
{
  "requestId": "REQ-801",
  "requestVersion": 7,
  "requesterIdentityId": "IAM:ID-2041",
  "beneficiaryIdentityId": "IAM:ID-2041",
  "entitlement": "FinanceReports.Read",
  "resourceRef": "finance-reports:tenant-b:project-17",
  "startAt": "2026-12-01T09:00:00+07:00",
  "endAt": "2026-12-31T23:59:59+07:00",
  "riskLevel": "MEDIUM",
  "policyVersion": "iga-access-v12",
  "approvalRoute": [
    {"step": 1, "approvalType": "MANAGER"},
    {"step": 2, "approvalType": "DATA_OWNER"}
  ],
  "status": "PENDING_APPROVAL"
}
~~~

A decision:

~~~json
{
  "decisionId": "DEC-1901",
  "requestId": "REQ-801",
  "requestVersion": 7,
  "taskId": "TASK-902",
  "actorIdentityId": "IAM:ID-OWNER-51",
  "authorityType": "DATA_OWNER",
  "authorityRef": "finance-reports:tenant-b",
  "decision": "APPROVE",
  "reasonCode": "BUSINESS_NEED_VERIFIED",
  "decidedAt": "2026-12-01T08:45:00+07:00",
  "authenticationProfile": "APPROVED_POLICY_LEVEL",
  "correlationId": "request-801-step-2"
}
~~~

This is an **illustrative data model**, not an IAM/IGA API standard. Fields may vary in real products. Never put passwords, access/refresh tokens, cookies, or MFA secrets in decision records.

### Pseudocode for Checks When Approver Decides

~~~text
decideApproval(taskId, actorAuthn, submittedRequestVersion, action):
    actor = validateSessionAndResolveIamIdentity(actorAuthn)
    if actor is unresolved:
        return UNAUTHENTICATED_OR_DENIED

    with transactionalLock(taskId):
        task = loadCurrentApprovalTask(taskId)
        request = loadCurrentAccessRequest(task.requestId)

        if task is not PENDING or request is not PENDING_APPROVAL:
            return CONFLICT_OR_IDEMPOTENT_PRIOR_RESULT
        if submittedRequestVersion != request.version:
            return STALE_REQUEST_REAPPROVAL_REQUIRED

        beneficiary = loadTrustedLifecycle(request.beneficiaryIdentityId)
        approver = loadTrustedLifecycle(actor.identityId)
        if beneficiary is not eligible for requested access:
            cancelOrBlockRequest(request)
            return DENY
        if approver is not eligible to approve:
            reassignAccordingToPolicy(task)
            return DENY

        authority = resolveCurrentApprovalAuthority(
            actor.identityId, task.approvalType,
            request.resourceRef, request.entitlement, request.riskLevel
        )
        if not authority.validAt(now):
            return DENY
        if violatesSoD(actor, request, task.approvalPolicy):
            return DENY
        if not actorAuthn.meets(task.requiredAssurance):
            return REQUIRE_STEP_UP

        result = saveDecisionIdempotently(
            task, request.version, actor.identityId, action,
            authority.reference, policyVersion = currentPolicyVersion
        )
        updateAggregatedWorkflowState(request)
        writeImmutableAuditReference(result)
        return result
~~~

Pseudocode omits transaction isolation details, distributed locks, error specifications, or product-specific semantics. Real implementations must prevent **TOCTOU** between authority validation and decision commit; if external dependencies cannot share a transaction, use version/freshness contracts and compensating handling.

### Pseudocode for Provisioning After Sufficient Votes

~~~text
provisionApprovedRequest(requestId):
    request = loadCurrentRequestWithVersion(requestId)
    if request.status != APPROVED:
        return NO_ACTION

    current = loadCurrentTrustedLifecycle(request.beneficiaryIdentityId)
    if current is not eligible or request.endAt <= now:
        markSupersededAndBlockGrant(request)
        return DENY

    approvals = loadAllDecisionsBoundTo(request.id, request.version)
    if not quorumAndIndependentAuthoritySatisfied(approvals, request):
        return DENY
    if not allMandatorySecurityGuardsSatisfied(request, current):
        return DENY

    scope = intersect(
        request.approvedEntitlementsAndResourceScope,
        currentAllowedPolicyScope
    )
    if scope empty:
        return DENY

    outcome = applyIdempotentTargetGrant(
        beneficiaryTargetMapping = verified,
        scope = scope,
        validUntil = min(request.endAt, current.contractEndAt)
    )
    observed = readBackTargetEntitlements(outcome)
    auditWithoutSecrets(request, approvals, outcome, observed)
    return VERIFIED if observed matches scoped grant else PARTIAL_FAILURE
~~~

**Important:** If the beneficiary is a workload, replace HR lifecycle checks with **workload/service registry lifecycle** and validate approval via the service owner. Do not mechanically require an arbitrary user's `employmentStatus` for a service principal's existence.

## 22. Auditing and Approver Metrics

### Evidence to Store

| Data | Purpose |
| --- | --- |
| Request ID/version, approval task ID | Trace decisions to the exact request. |
| Requester, beneficiary, and actor identityId | Distinguish who asked, who benefited, who approved. |
| Entitlement/resource/tenant/time window | Prove the exact approved scope. |
| Approver type, authority source/version | Prove the approver held valid authority. |
| Delegator/delegate, delegation ID | Audit delegated decisions. |
| SoD/independence/quorum result | Prevent self-approval and double-counting votes. |
| Authentication assurance/reauthentication context | Establish protection level of the decision. |
| Decision, reason, decidedAt | Explain approval/rejection. |
| Policy version, approval route version | Reconstruct rules at approval time. |
| HR/JML sourceVersion, effectiveAt | Ensure decisions and grants align with lifecycle. |
| Provisioning/readback result | Measure gaps between approved and effective access. |
| Correlation ID and owner | Link events across IGA, IdP, SCIM, and applications. |

### Audit Event Example

~~~json
{
  "eventType": "IAM_ACCESS_APPROVAL_DECISION",
  "requestId": "REQ-801",
  "requestVersion": 7,
  "taskId": "TASK-902",
  "actorIdentityId": "IAM:ID-OWNER-51",
  "beneficiaryIdentityId": "IAM:ID-2041",
  "entitlement": "FinanceReports.Read",
  "resourceRef": "finance-reports:tenant-b:project-17",
  "authorityType": "DATA_OWNER",
  "authoritySourceVersion": 33,
  "decision": "APPROVE",
  "policyVersion": "iga-access-v12",
  "sodResult": "PASS",
  "decisionAt": "2026-12-01T08:45:00+07:00",
  "correlationId": "request-801-step-2"
}
~~~

Illustrative log, not a standard schema. For HR info, access rationale, or sensitive metadata, apply **data minimization, access control, retention, and integrity protection**. Never log bearer tokens, session cookies, passwords, MFA seeds, or secrets.

### Metrics to Monitor

| Metric | Helps detect |
| --- | --- |
| **Approval turnaround time** | Which steps/approvers bottleneck requests. |
| **Overdue approval tasks** | Slow SLAs, unsuitable routes, or unavailable owners. |
| **Orphan task/owner count** | Tasks lacking valid approvers due to missing manager/owner data. |
| **SoD violation attempts** | Attempts at self-approval or non-independent reviewers. |
| **Delegation usage/expiry violations** | Expired or out-of-scope delegations. |
| **Stale authority decisions blocked** | Mover/Leaver managers/owners still attempting to approve. |
| **Reapproval rate** | Frequency of request or policy changes before grant. |
| **Approval without verified provisioning** | Approved votes where target provisioning remains unverified. |
| **Provisioned without required approval** | Entitlement grant paths bypassing the workflow. |
| **Approved access after beneficiary Leaver** | Grant commands based on stale votes post-offboarding. |
| **Privileged approval compliance** | Whether multi-level approval, SoD, and MFA/JIT were met. |
| **Residual access after revoke** | Tokens/roles/sessions still usable past revocation date. |

**A high approval rate is not a standalone quality KPI.** If every request is approved in seconds without checking need, scope, or SoD, it may indicate rubber-stamping.

## 23. Testing Approval Workflows and Approvers

A test suite must verify **authority, policy, request version, JML, conflicts, and actual provisioning**. Use test identities and environments within authorized scope rather than testing unauthorized real accounts.

### Test Matrix

| ID | Scenario | Expected |
| --- | --- | --- |
| AP-01 | ACTIVE manager, valid scope, eligible beneficiary. | Manager vote recorded on the right request version. |
| AP-02 | User without approval authority tries clicking Approve. | Rejected; does not increment quorum. |
| AP-03 | Beneficiary self-approves GlobalAdmin via secondary account. | SoD blocks by IAM identity, not username alone. |
| AP-04 | Manager and data owner are the same person; policy needs two individuals. | Cannot count as two independent votes. |
| AP-05 | Valid delegation, matching resource/tenant/time. | Delegate decides; both delegator and actor audited. |
| AP-06 | Delegation expired or delegator lost authority. | Approval disallowed; rerouted. |
| AP-07 | Owner unresolved due to missing data. | `RESOLUTION_BLOCKED`; no auto-approve. |
| AP-08 | Task past SLA without response. | Escalated/expired per policy; no auto-grant. |
| AP-09 | Request changes from read to export after first vote. | Old decision unused for new request version. |
| AP-10 | Manager undergoes Mover before deciding pending task. | Authority revalidated and reassigned if needed. |
| AP-11 | Approver becomes Leaver mid-workflow. | No new decision allowed; task rerouted. |
| AP-12 | Beneficiary becomes Leaver after receiving an Approve vote. | No new access granted; pending request blocked. |
| AP-13 | Joiner request approved before `startAt`. | No business access before valid activation date. |
| AP-14 | Mover to Finance while old SupportAdmin remains in SaaS. | Old access detected and revoked; not just granting new access. |
| AP-15 | Rehire has approval history from prior employment. | Does not auto-restore old entitlements/grants. |
| AP-16 | Contractor `endAt` precedes requested `endAt`. | Scope/time capped or rejected per policy. |
| AP-17 | Workload lacks a valid service owner. | Does not pick a random HR manager or auto-approve. |
| AP-18 | Admin access lacks Security/PAM approval. | Privileged entitlement not provisioned. |
| AP-19 | Approve votes exist, but hard SoD/tenant guard fails. | Policy-violating access neither granted nor usable. |
| AP-20 | Two identical callbacks for the same task. | Single valid decision; no duplicate vote count. |
| AP-21 | Two conflicting decisions sent in a race. | Transaction determines consistent result; terminal state not overwritten. |
| AP-22 | Request cancelled, then old provisioning job retries. | Does not re-provision entitlement. |
| AP-23 | SCIM/API reports grant success, but Group/role assigned to wrong User. | Not VERIFIED; fix mapping and revoke erroneous grant. |
| AP-24 | JWT session still carries old permissions post-Leaver. | Test effective access against revocation policy. |
| AP-25 | PDP/IdP/IGA times out during privileged approval. | Do not fall back to Permit/Approve all. |
| AP-26 | Approver uses standard MFA when policy mandates phishing-resistant step-up. | Decision disallowed until requirement is met. |
| AP-27 | Approver authorized only for tenant A tries approving tenant B. | Rejected per authority scope. |
| AP-28 | Policy version changes before provisioning. | Revalidate, reapprove, or block per policy. |

### Given–When–Then

~~~gherkin
Feature: Approver decisions are authorized and lifecycle-aware

  Scenario: Approved request is not granted before Joiner activation
    Given a verified Joiner is pending activation
    And the manager and resource owner approved a valid access request
    When the workflow attempts to provision the access
    Then no business access becomes effective before the approved start time
    And the grant is revalidated against current lifecycle

  Scenario: Beneficiary cannot approve own privileged access
    Given a user requested GlobalAdmin for the same IAM identity
    And the user signs in through a second administrator account
    When the user attempts to approve the task
    Then the decision is rejected by separation of duties
    And the task is not counted toward approval quorum

  Scenario: Leaver blocks stale approved provisioning
    Given an access request was fully approved at version 7
    And an authoritative Leaver event for the beneficiary became effective
    When an old provisioning job retries
    Then no new entitlement is granted
    And the workflow audits the lifecycle policy decision

  Scenario: Changed request requires reevaluation
    Given a data owner approved report.read at request version 7
    And the requester changed the entitlement to report.export at version 8
    When the workflow evaluates version 8
    Then the old approval cannot authorize report.export
    And the new approval route is evaluated
~~~

### Testing Does Not Stop at HTTP Status

In a test where Approve is denied, confirm:

- No valid decision is erroneously recorded toward quorum.
- No entitlement/Group/role or admin session is granted at the target.
- Logs reflect the rejection reason without leaking sensitive data.
- Job retries or late callbacks cannot turn the request into Approved.
- If a command was dispatched before blocking, reconcile and revoke unauthorized changes.

**An HTTP 403 is insufficient** if the database/workflow already recorded Approve or the connector granted permissions before returning the error.

## 24. Practical Scenarios

### Scenario A — Manager Self-Approving Own Access

**Context:** Lan manages a team and submits a GlobalAdmin request for herself. The workflow looks up Lan's `managerId`, but HR data misconfigures Lan as her own manager, so the task is routed back to Lan.

**Question:** How should this be handled?

**Hint:** Detect self-manager/SoD by IAM identity; disallow self-approval. Route to an independent authorized level per policy or escalate to exception review. Never allow self-approval due to corrupted manager chains.

### Scenario B — Manager Changed Right After Mover

**Context:** Minh's request was sent to the Support manager on Dec 01, but Minh transferred to Finance on Dec 02. The old manager clicks Approve on Dec 03.

**Question:** Is the vote still valid?

**Hint:** Depends on authority/`effectiveAt` and policy. Before committing, check the current manager, request scope, and route; reassignment/reapproval may be needed. Do not rely on the old reporting line solely because the task email was sent.

### Scenario C — Two Levels of Approval but Only One Person

**Context:** Policy requires independent approval from manager and data owner. The same person holds both roles and clicks Approve twice.

**Question:** Has quorum been met?

**Hint:** If policy requires two **independent individuals**, no. Workflows must count distinct verified IAM identities, not tasks/roles/accounts.

### Scenario D — Delegation Exceeding Scope

**Context:** Data owner delegates approval of `REPORT_READ` in tenant B to a deputy, but the delegate uses this delegation to approve `REPORT_EXPORT_ADMIN` in tenant A.

**Question:** Where is the flaw?

**Hint:** The delegation exceeds action, tenant, and risk bounds. Scoped authority must be validated at decision time, not merely checking that a `delegationId` exists.

### Scenario E — Approved Before HR Cancels Joiner

**Context:** A new hire was approved by both manager and app owner, but HR later cancels the start date. A provisioning job retries from the queue.

**Question:** Should access be granted from the old vote?

**Hint:** No. Revalidate lifecycle/`sourceVersion` before granting; historical approval cannot override a cancelled Joiner state.

### Scenario F — SaaS Group Updated but Permissions Remain Wrong

**Context:** The request has all approvals and SCIM returns 204, yet the CRM User still holds another directly assigned role, or the Group was added to the wrong User sharing an email.

**Question:** Can it be marked VERIFIED?

**Hint:** No. Resolve the right local User ID/tenant, read back Group and roles, and verify effective permissions. Status may be `PARTIAL_FAILURE` or `MAPPING_CONFLICT`.

### Scenario G — Approver Leaves Mid-Workflow

**Context:** A resource owner departs after approving one step; other requests remain pending in their queue.

**Question:** Should all historical approvals be deleted?

**Hint:** Do not retroactively erase valid evidence. Revoke future authority, reassign pending tasks, revalidate unprovisioned grants per policy, and update the owner registry.

### Scenario H — Machine Access Request Lacks an HR Manager

**Context:** A service account requests deployment access to a production namespace. Finding no `managerId`, the workflow picks a default IT director and creates a task.

**Question:** Is this a safe route?

**Hint:** Not if the director has not been granted authority over workloads. Use service owner/resource owner and security routing based on environment, scope, trust, and policy.

### Scenario I — Approver Deadline Ignored

**Context:** An admin request receives no response in 48 hours. An auto-approve rule is configured to meet SLA targets.

**Question:** Why is this a risk?

**Hint:** Timeout is not evidence of eligibility for privileged access. Send reminders/escalate under control or expire; never turn absence into approval.

### Scenario J — Emergency Production Outage

**Context:** The approval management system is down when operations needs to recover production.

**Question:** Should permanent GlobalAdmin be granted to all engineers?

**Hint:** No. Use a pre-approved break-glass process, designated responders, minimal scope, protected credentials/sessions, alerts, and independent post-review.

## 25. Self-Check Questions

**1. How do an approver and a requester differ?**

The requester creates the request; the approver makes the decision within delegated authority. One person may hold multiple roles, but SoD must be checked before approving.

**2. Why is a manager not automatically the approver for every entitlement?**

Managers verify business need, whereas data/application owners or Security may hold authority over specialized data/permissions.

**3. Can an approver be identified solely by email?**

No. Emails can change or collide; use `identityId`, issuer/account mapping, and trusted authority sources.

**4. Why must authority be rechecked at Approve time?**

Because a manager/owner may have undergone Mover, Leaver, suspension, or delegation expiration while the task was pending.

**5. Do two votes from two accounts always count as two independent approvers?**

No. Two accounts may belong to the same IAM identity; quorum counting independent people must check identity links and SoD.

**6. Can a delegation give the recipient broader authority than the delegator?**

No, under scoped delegation principles. Action, tenant, risk, duration, and specific approval policies must be checked.

**7. Should a task past SLA default to Approve?**

No. Overdue tasks require reminders, escalation, or expiration per workflow; elapsed time does not create authority.

**8. Why is `requestVersion` important when approving?**

To guarantee the approver confirms the exact entitlement, resource, beneficiary, scope, and duration they viewed, rather than applying it to a subsequently altered request.

**9. Does Approved prove the SCIM Group was added to the right User?**

No. Provisioning and application readback are required, matching the right local User ID and tenant.

**10. After Mover, what happens to an approver who is no longer a resource owner?**

Revoke authority outside the new scope, reroute pending tasks, revalidate new decisions, and govern historical rights per policy.

**11. What if the beneficiary becomes Leaver after the request is APPROVED but before provisioning?**

Do not grant access; apply the latest lifecycle guard, mark superseded/cancelled per policy, and remediate any grants already issued.

**12. When an approver becomes Leaver, must all approvals they ever gave be deleted?**

No. Previously valid decisions may need to be retained as evidence. However, new decision-making authority is revoked and unprovisioned grants must be re-evaluated as needed.

**13. Where should approvers for a service principal be looked up?**

From the service/workload registry, service owner, resource owner, and Security policy—not by looking up an HR manager for a machine account.

**14. Why is strong MFA not enough to let someone approve?**

MFA authenticates the user; approval also requires approval authority, scope, SoD, policy, and valid lifecycle status.

**15. What should an N-of-M quorum count?**

The number of valid, policy-independent individuals/decisions within the right scope and request version—not simply button clicks.

**16. When is reapproval needed?**

When the beneficiary, entitlement, risk, resource, duration, approval policy, or material conditions change enough that the old vote is no longer sufficient basis.

**17. Does an approver granting production access for 30 minutes automatically ensure tokens expire after 30 minutes?**

No. PAM/targets must enforce TTL, token/session controls, and readback per policy.

**18. What signs indicate a workflow is merely rubber-stamping?**

Self-approval, lack of SoD checks, approvers unaware of scope, every task auto-approved, missing authority evidence, or no verification of actual access.

## Takeaways

- An **Approver** is an identity/role authorized to **decide requests within a specific scope**, distinct from the requester, beneficiary, workflow admin, and provisioning connector.
- **Selecting the right approver** requires trusted manager/resource/data owner sources, an approval matrix, tenant, entitlement, risk, and active authority; if no owner exists, **do not auto-approve**.
- **SoD, anti-self-approval, independent quorum, scoped/time-bound delegation, and authority-preserving escalation** are core controls.
- **Decisions must bind to request version, beneficiary, entitlement, resource, duration, policy, and actor**; when material conditions change, re-evaluate instead of reusing stale votes.
- **Joiners** may be pre-approved without premature access activation; **Movers** require re-evaluating both entitlements and approver authority; **Leavers** must block new grants, revoke existing access, and reassign pending tasks.
- **IdP/SSO authenticates, IGA governs approvals, SCIM/PAM provisions, and RBAC/ABAC/PEP enforces permissions**—distinct responsibilities. **Approved does not mean Provisioned or Effective**.
- **Readback, idempotency, `sourceVersion`, auditing, and race/JML testing** keep approval decisions grounded and minimize residual access across the IAM identity lifecycle.
