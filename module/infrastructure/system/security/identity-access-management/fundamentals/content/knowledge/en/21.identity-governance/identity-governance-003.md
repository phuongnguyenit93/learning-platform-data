# Access Approval

## 1. What does access approval decide?

**Access approval** is the process by which an authorized person or mechanism evaluates an access request and then grants or denies it according to policy. A meaningful decision must specify **who is allowed to access which resource, what they can do, within what scope, for what reason, and until when**.

In identity governance, access approval connects business need to the accountability of the decision-maker. This workflow prevents permissions from being granted merely because the requester knows an administrator, holds a senior title, or previously held similar access.

For example, an engineer needs to view logs of the payment service to investigate an incident. That need may justify read access to logs of that exact service for a few hours. It does not automatically justify granting the engineer administrative rights to the entire production environment or permission to download all customer data.

The approval outcome should therefore not be just a word "yes." It is a decision with subjects, limits, conditions, validity periods, and evidence. Those boundaries must be translated into actual permission configurations, then revoked or re-evaluated when conditions change.

## 2. Distinguishing approval from other IAM mechanisms

| Mechanism | Primary question | Example |
|---|---|---|
| Authentication | Who is logging in? | Verifying password and MFA |
| Access approval | Is this access request approved? | Data owner approves read access for a specific project |
| Provisioning | How are permissions created or updated on the target system? | Adding an account to a group mapped to a read role |
| Runtime authorization | Is the current operation request allowed? | API checks whether the caller has permission to view the requested record |
| Access review | Is existing access still needed and valid? | Application owner periodically reviews contractor group permissions |
| Reconciliation | Does actual access match the authorized state? | Detecting an extra role added directly inside an application |

Approval does not replace authentication, and successful authentication does not prove a user is granted every permission they request. Likewise, an approved request does not mean the connector has successfully provisioned the permission.

Applications must still check permissions when users perform operations. OWASP outlines principles of least privilege, deny by default, and checking permissions on every request; an approval record in an IAM portal does not replace those checks in the enforcing system. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

## 3. An access request needs sufficient information

### 3.1. Requester and beneficiary

The **requester** is the person submitting the request. The **beneficiary** is the identity receiving the permission. Both may be the same person, or they may differ when a manager submits requests for new hires or a service owner requests permissions for a service account.

Systems must record both using stable identifiers and verify whether the requester is authorized to request on behalf of another. Do not store only display names or email text, as they are insufficient to bind decisions to the exact identity.

For partners or contractors, identify the sponsor and relationship end date. For workloads, know the business or technical owner, integration purpose, and how credentials are managed; a program cannot inherently supply governance accountability like an authorized person.

### 3.2. Resource, permission, and scope

"Requesting access to the reporting system" is too broad. A request may need to specify:

- Relevant application, resource, and business unit or tenant.
- Development, staging, or production environment.
- Specific role or actions: view, edit, export data, approve transactions.
- Data scope: a project, a region, a customer set, or the whole system.
- Bundled permissions included when assigning the requested role or group.

Role names should have understandable business descriptions. If the "Analyst" package actually includes external data downloads, approvers must know that. An overly broad permission package does not become low risk simply because its name sounds ordinary.

### 3.3. Justification and validity period

Justification must tie to a specific task, such as a project, incident ticket, or job responsibility. Phrases like "urgent," "for work," or "colleagues all have it" do not adequately explain why the exact requested permission is needed.

Three types of time must also be separated:

1. **Decision deadline:** how long the request may wait for approval.
2. **Decision validity:** under what conditions and until when the decision can still be used to initiate provisioning.
3. **Access validity window:** from when to when the permission is active.

A request waiting up to two days for approval does not mean the granted permission lasts two days. Conversely, requesting access for tomorrow does not allow the system to grant the permission today merely because it was approved early.

## 4. Basis for making a decision

### 4.1. Business need and least privilege

Approvers must determine that the work is real, the identity is relevant, and the requested permission fits that work. Then, evaluate whether a narrower scope or shorter duration can meet the need.

For example, investigating an incorrect report may require only reading aggregated data. If the request asks for both modifying source data and downloading personal information, the approver must ask for clarification or suggest a new request with an appropriate scope.

If the tool allows partial approval, the approved content must be recorded explicitly and the provisioning party must apply that exact subset. If the tool only supports full approval or denial, do not approve a broad request while writing in comments "only allowed to use read permission." Comments do not automatically restrict technical permissions.

### 4.2. Eligibility conditions and mandatory limits

Before or during approval, policy may check identity status, contract type, training requirements, sponsor, existing permissions, and conflicts. Which conditions are mandatory and which have an exception workflow must be clearly defined.

A manager saying yes does not implicitly grant authority to bypass a mandatory restriction. If policy allows exceptions, the exception requires separate authority, justification, duration, and controls; it should not be hidden inside an ordinary approval comment.

### 4.3. Separation of duties

**Separation of duties** helps prevent one person from having the ability to execute an entire risky sequence of actions alone. For example, the same person should not both create a vendor and approve payments to that vendor if policy requires the two tasks to be independent.

When evaluating a request, examine existing permissions alongside new permissions, including permissions flowing through groups or inherited roles within observable scope. Each permission alone may be valid, yet their combination can create a conflict.

Separation of duties also applies to the approval workflow itself. Do not allow users to self-approve their own requests or use on-behalf-of mechanisms to turn the beneficiary into an independent approver. Policies may need to prohibit both the requester and the beneficiary from participating in certain decision steps.

## 5. Selecting approvers by responsibility

| Role | Evaluation focus | Limits to understand |
|---|---|---|
| Direct manager | Is the task necessary, and does the user belong to the executing team? | May not understand all data risks or technical permissions |
| Application or data owner | Are the permission and scope appropriate for the resources they manage? | Does not replace mandatory security restrictions |
| Security or privileged governance team | High risk, administrative permissions, conflicts, and exceptions | Does not necessarily need to join every low-risk request |
| Partner sponsor | Collaboration purpose and timeframe of external personnel | Must have sponsorship authority for the right resource and scope |
| IAM team or automated mechanism | Routing, policy checks, execution, and evidence recording | Having technical ability to grant permissions does not mean deciding business need |

Approvers must be assigned by scope. The owner of application A does not automatically have authority to approve permissions for application B. Similarly, the right to act on behalf of an approver must have an appropriate duration and delegation scope.

Approver lists must be managed as sensitive authorization data. If users can modify their own manager or add themselves to a resource owner group without proper controls, they can manipulate the routing of their own access requests.

IAM administrators should not be defaulted as final approvers for every resource just because they operate the tool. Resource owners must be clear; resources lacking an accountable party must be addressed through governance before opening standard provisioning flows.

## 6. Single-step, multi-step, and quorum approvals

**Single-step** works when one approval role has sufficient authority and information for the request's risk level. Multiple people may be assigned within one step to reduce reliance on a single individual.

**Multi-step** can separate distinct questions: the manager confirms business need, the data owner confirms scope, and an authorized team handles privileges or exceptions. Steps can be sequential or parallel depending on tools and policy.

The exact meaning of multiple approvers must be defined:

- **Any one person in the group approves:** one valid decision can complete the step.
- **All required roles approve:** each role must provide a qualifying decision.
- **Quorum:** a specified number of decisions from distinct individuals per defined rules.

These three mechanisms are not equivalent. Adding five people to the same list does not automatically require five people to approve. If two independent people are needed, it must be verified that two decisions come from two qualifying identities, not simply counting two button clicks or two accounts belonging to the same person.

Microsoft Entra illustrates this distinction: with multiple approvers in the same stage, only one person needs to make a decision for that stage; the product also supports multi-stage approval configurations and request or decision justifications. This is product behavior to understand when designing policies, not a universal rule across platforms. [Request and approve documentation](https://learn.microsoft.com/en-us/entra/id-governance/entitlement-management-request-approve), [approval policy configuration documentation](https://learn.microsoft.com/en-us/entra/id-governance/entitlement-management-access-package-approval-policy).

Policy must also specify how conflicting decisions are handled, such as one person approving and another denying. Do not let the arrival order of notifications accidentally dictate business meaning. If the tool supports only one handling pattern, the workflow design must accurately reflect that capability.

## 7. Processing flow from request to actual permission

```mermaid
flowchart TD
    A[Submit request with scope and duration] --> B[Validate identity and policy conditions]
    B --> C{Eligible to continue?}
    C -->|No| D[Reject or request additional info]
    C -->|Yes| E[Route to appropriate approvers]
    E --> F{Sufficient valid decisions?}
    F -->|Not yet| G[Wait, remind, or escalate per policy]
    G --> F
    F -->|Denied or expired| H[Close request, do not grant]
    F -->|Yes| I[Re-validate before provisioning]
    I --> J{Conditions still valid?}
    J -->|No| K[Stop and re-evaluate]
    J -->|Yes| L[Provision per decision]
    L --> M[Read back and verify target permissions]
    M --> N[Monitor duration, changes, and revocation]
```

Labels in the diagram are business descriptions, not mandatory software state names. An implementation might use states such as `SUBMITTED`, `PENDING_APPROVAL`, `APPROVED`, `PROVISIONING`, `ACTIVE`, `DENIED`, `EXPIRED`, `CANCELLED`, and `FAILED`.

It is crucial not to conflate **approved**, **provisioning command sent**, **partially provisioned**, and **verified full authorized permissions**. If a package contains three resources and only two have been provisioned, user notifications and operational reports must reflect the missing part.

Do not partially provision merely because an initial stage approved when policy requires all stages to complete before granting. If the business genuinely permits splitting into independently approved parts, model each part explicitly with corresponding evidence.

## 8. Binding decisions to exact request content

### 8.1. No content modification after approval

Suppose an approver grants read permission for project A for one day. If the request is later edited to application-wide administrative permission for one month, the old decision is no longer a valid basis for the new content.

A sound design binds the decision to a specific version of the request content. Fields affecting access—beneficiary identity, resource, environment, role, scope, and duration—must be under change control. On significant changes, create a new revision or request and re-run affected approval steps.

Additional comments do not necessarily change permissions, but if a comment introduces a new business condition, that condition must be represented in enforceable data. Checking merely that a request ID exists in the database does not prove the permission about to be granted is the one approved.

### 8.2. Re-validation before provisioning

Between submission, approval, and provisioning, an identity may leave the company, finish a contract, change departments, or receive another permission that creates a conflict. Resource owners and policies can also change.

Before provisioning, re-evaluate necessary conditions against current policy, confirm the decision remains valid, and verify no newer cancellation or revocation exists. A previously valid decision is not a license to override subsequent changes.

If a provisioning job must retry after an error, the retry must still check validity. Do not let an old job re-provision permissions after the user has left the organization or the request was canceled.

### 8.3. Restricting approval API permissions

Hiding the "Approve" button from unauthorized users in the UI is not enough. The API must authenticate the caller, verify their authority for the specific request, current state, revision, and anti-self-approval constraints.

The decision workflow must handle duplicate and concurrent operations, such as a user double-clicking or two approvers submitting results simultaneously. State transitions must remain consistent with quorum rules. Do not accept an approver identity solely from a client-supplied field while ignoring the authenticated session.

## 9. Example: production report read request

Mai is an analyst investigating a sales discrepancy for project `sales-q4`. Mai needs to view summary reports for two days, without modifying data or exporting detailed data.

An illustrative request payload could be:

```yaml
requestId: access-4721
revision: 1
requestedBy: person-208
beneficiary: person-208
resource: revenue-reporting
environment: production
role: report-reader
scope:
  project: sales-q4
requestedDurationHours: 48
businessJustification: Reconcile sales reports per ticket ANALYTICS-729
```

This is an illustrative structure to explain the contents, not a product configuration schema. In real implementations, start and end times must be explicitly specified with time zones, and approvers must see the time window they are approving.

Suppose organizational policy requires the direct manager to confirm the task and the data owner to confirm the production scope. The sequence could be:

1. The system verifies Mai is active, eligible to request, and the `report-reader` role truly only allows reading within the project scope.
2. The manager confirms the ticket is real and Mai is assigned to handle it.
3. The data owner confirms summary reports satisfy the need, the duration is appropriate, and detailed data download is not included.
4. The system records both decisions bound to revision 1 and re-validates conditions before provisioning.
5. The connector grants the exact role and scope; the workflow verifies permissions on the target application.
6. Upon expiration, the system executes revocation and verifies the outcome per the application's mechanism.

If the application only has a role for reading all projects and cannot restrict to `sales-q4`, the workflow must not report that actual access matches the approved scope. A narrower fulfillment method must be chosen, the request modified and re-approved, or the case handled via an authorized exception workflow.

If Mai already had read access via another role, expiration of this request does not guarantee Mai loses all read access. The system must track grant sources and effective permissions to revoke the right relationship, while detecting if other permissions are no longer valid.

## 10. Expiration, delegation, automation, and emergencies

### 10.1. No response is not consent

Requests need processing deadlines, reminders, and escalation routes per policy. If the deadline expires without sufficient decisions, the request must not automatically become approved merely to avoid delays.

Escalating to a fallback approver must preserve scope and conditions. The fallback person must have authority, satisfy independence requirements, and be recorded in history. If no suitable person is found, that is an ownership issue to resolve; do not default to the requester.

Delegation must specify who delegates, to whom, scope, duration, and revocation conditions. A generic or expired delegation is insufficient basis for a new decision.

### 10.2. Not every permission needs per-instance manual approval

An organization may automatically grant basic permissions to subjects who meet an approved policy. For example, active employees in a unit are granted access to use the internal portal.

In that case, the decision resides in the policy and eligibility rules rather than a person clicking approve for each instance. There must be accountability for the policy, change management, and the ability to explain why an automatic grant was allowed. Do not record that a manual approver existed when none actually did.

Sensitive permissions, exceptions, or out-of-role access typically need risk-aligned controls. The number of approval steps should tie to the questions needing resolution; adding steps without new information causes approvers to click through blindly.

### 10.3. Privileged access and emergency access

For privileges, **eligible for activation** and **currently active** can be separated. Being approved as eligible does not necessarily permit continuous permission use; activation may still require MFA, justification, a short duration, and a separate approval step per policy.

Emergency access needs a pre-defined workflow: who can activate, which permissions, for how long, who is notified, and how post-incident review occurs. Do not assume every emergency must wait through the same approval chain, yet do not use the word "emergency" to bypass controls without authority.

If a workflow permits access first and review afterward under a special condition, evidence must reflect that accurately. A post-event review must not be recorded as if pre-provisioning approval had occurred.

## 11. Evidence, revocation, and measurement

An approval record may need to store the following per governance requirements:

- Requester, beneficiary, resource, role, scope, and requested duration.
- Request revision and policy basis at relevant points in time.
- Approver identity, role or delegation establishing authority, decision, and justification.
- Timestamps for decisions, updates, denials, cancellations, and expirations.
- Pre-provisioning check results, provisioning operations, and target verification evidence.
- Renewal, revocation results, and active exceptions.

Logs and decision history must be protected against unauthorized modification, restricted in view access, and retained per appropriate policy. Do not put passwords, tokens, or unnecessary sensitive business data into justification fields. Approvers need enough information to evaluate, but that does not mean everyone in the chain gets to view all customer data.

Approval workflows must connect to revocation upon expiration, role transfer, termination, or when business basis ends. Renewal is a decision requiring re-evaluation per policy; do not simply copy the old approval forever.

Useful metrics include wait times by risk level, overdue requests, requests returned for missing info, blocked self-approvals, provisioned permissions mismatching decisions, and overdue revocations. Fast approval rates alone do not prove quality if most decisions lack justification or granted permissions are overly broad.

Dependency on a single approver and resources lacking owners should also be tracked. These points often explain why users seek access outside official processes.

## 12. Self-check scenarios

**The manager says "approve," but the data owner denies. Should access be granted?**

It depends on defined rules, but if both steps require approval, the conditions for granting are not met. Operators must not manually skip the denied step. If reconsideration is needed, use an appeal flow, a new request, or an appropriate exception process.

**Does adding three people to an approval group ensure all three approve?**

No. Some tools only require one person in the group to make a decision. To get multiple independent decisions, configure appropriate steps or quorum rules and verify each person's identity.

**A request was approved, but the beneficiary leaves the company before the connector processes it. Continue provisioning?**

Do not continue based solely on the old decision. Re-validate authoritative status, eligibility, and policy at provisioning time; lifecycle changes can invalidate the request.

**The approver agreed to read access, but only an admin role can be provisioned. Can it be provisioned and the user reminded to only read?**

That cannot be considered faithful execution of the decision. Either find an appropriate permission solution or place the actual scope into a request to be re-evaluated. Promises in comments do not substitute for permission limits in the application.

**Is an approval ticket enough to prove the user no longer has access after the expiration date?**

Not yet. The ticket shows the decision and validity period, whereas revocation requires execution and verification evidence across relevant systems. Permissions may persist via other groups, active sessions, or other access mechanisms depending on the application; reports must clearly state the verified scope.

An accountable approval flow must connect three things: a justified decision, permissions enforced within the right bounds, and termination of access when that justification expires.
